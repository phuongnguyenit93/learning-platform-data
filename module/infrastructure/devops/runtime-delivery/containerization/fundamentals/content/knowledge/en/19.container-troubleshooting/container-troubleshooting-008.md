# Application Running Yet Unreachable Due to Bind Address or Port Publishing

A container can be in the `running` state while users still cannot reach the application. Two common causes are the application listening only on loopback inside the container, or Docker not publishing the port properly to the host. Additionally, reversed port mappings, host port conflicts, firewalls, network modes, and IPv4/IPv6 differences can all break connectivity.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers run processes in isolated network namespaces, how Docker wires networks, and how to manage application lifecycles. This lesson provides a diagnostic workflow from the listener inside the container to the host port and external client, pinpointing exactly where traffic stops.

## 1. Distinguishing Bind Address from Port Publishing

These two settings solve two different problems:

- **Bind address** is the IP address the application process listens on inside the container's network namespace.
- **Publish port** maps a host port to a container port via Docker Engine.

For example, suppose an app listens on `0.0.0.0:8080` inside the container, and Docker publishes host port `18080` to container port `8080`:

~~~bash
docker run -d --name web -p 18080:8080 example/web:1.0
~~~

Client accesses:

~~~text
http://<host-address>:18080
~~~

Connection path:

~~~mermaid
flowchart LR
    A[Client] --> B["Host IP:18080"]
    B --> C[Docker port mapping]
    C --> D["Container IP:8080"]
    D --> E[Application listener]
~~~

If the app binds only to `127.0.0.1:8080` inside the container, traffic forwarded to the container's interface IP will not reach that listener. Publishing a port does not alter the application's bind address.

## 2. Understanding Common Bind Addresses

| Bind Address | Meaning Inside Container |
|---|---|
| `127.0.0.1` | Listens only on the container's own IPv4 loopback |
| `localhost` | Typically resolves to container loopback; IPv4 or IPv6 depending on OS config |
| `0.0.0.0` | Listens on all IPv4 interfaces of the container |
| `::1` | Listens only on the container's IPv6 loopback |
| `::` or `[::]` | Listens on IPv6 interfaces; IPv4-mapped support depends on OS configuration |
| Specific container IP | Listens only on that interface/address; IP may change on recreate |

For web apps on a container bridge network, you usually bind to `0.0.0.0` to accept connections arriving on the container's interface from other networks.

Do not confuse `0.0.0.0` inside the container with `0.0.0.0` on the host. When Docker publishes a port without specifying a host IP, the host port binds on appropriate host addresses per Engine settings. If access is only intended from the host itself, bind the host port to `127.0.0.1`.

## 3. Example: Application Binding Only to `localhost`

Suppose a Node.js app runs:

~~~javascript
const http = require("http");

const server = http.createServer((req, res) => {
  res.end("service is running");
});

server.listen(8080, "127.0.0.1");
~~~

Container started with:

~~~bash
docker run -d --name node-api -p 8080:8080 node-api:1.0
~~~

The container stays `running`, and this check succeeds from inside the container:

~~~bash
docker exec node-api node -e "fetch('http://127.0.0.1:8080').then(r => console.log(r.status)).catch(console.error)"
~~~

Yet accessing `http://localhost:8080` from the host fails because the app only listens on container loopback. Update the app to bind all IPv4 interfaces:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

Rebuild the image and recreate the container. If the app supports configuration via environment variables, use variables such as `HOST=0.0.0.0` or `BIND_ADDRESS=0.0.0.0`, depending on the framework.

Examples across frameworks:

| Framework/Command | Bind Address Typically Needed in Container |
|---|---|
| Node.js `server.listen(port, host)` | `0.0.0.0` |
| Flask `flask run` | `--host=0.0.0.0` |
| Uvicorn | `--host 0.0.0.0` |
| Spring Boot | `server.address=0.0.0.0` or verify default binding |
| .NET Kestrel | `ASPNETCORE_URLS=http://0.0.0.0:8080` |

Consult framework documentation and verify actual configuration. Not all applications share the same variable names or defaults.

## 4. What Is Port Publishing?

A container has its own network namespace. A process listening on port `8080` inside the container does not automatically make the host listen on `8080`.

Docker port publishing sets up forwarding from host to container:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

General syntax:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Examples:

| Option | Meaning |
|---|---|
| `-p 8080:8080` | Publish host port 8080 to container port 8080 |
| `-p 18080:8080` | Host 18080 forwards to container 8080 |
| `-p 127.0.0.1:8080:8080` | Bind host port only on IPv4 loopback |
| `-p 192.0.2.10:8080:8080` | Bind host port on a specific host IP if present |
| `-p 8080:80/tcp` | Publish TCP port |
| `-p 5353:53/udp` | Publish UDP port |

The order is host port first, container port second. Reversing this order is a common error—for instance, an app listening on `8080` while running `-p 8080:80`.

## 5. `EXPOSE` Is Not the Same as Publishing Ports

A Dockerfile may contain:

~~~dockerfile
EXPOSE 8080
~~~

`EXPOSE` records metadata stating the image expects to use port `8080`. It does not open any port on the host or create a port mapping.

To reach it via the host, publish the port when creating the container:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

Or publish all ports declared with `EXPOSE`:

~~~bash
docker run -d -P example/api:1.0
~~~

`-P` selects available host ports and maps them to `EXPOSE`d container ports. Check assigned ports:

~~~bash
docker port <container>
~~~

`EXPOSE` is helpful for documentation and tooling, yet never replaces explicit port publishing.

## 6. Verifying Whether the Application Is Actually Listening

First check listeners inside the container. If `ss` exists:

~~~bash
docker exec api ss -lntp
~~~

If `netstat` exists:

~~~bash
docker exec api netstat -lntp
~~~

Look for the application port, such as `8080`. Output:

~~~text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:*
~~~

shows an IPv4 listener on all interfaces. By contrast:

~~~text
LISTEN 0 4096 127.0.0.1:8080 0.0.0.0:*
~~~

shows the app binds only IPv4 loopback.

Minimal images may omit `ss`, `netstat`, and shells. When they are absent:

- Check startup logs for the bound port/address reported by the app.
- Use a health endpoint or diagnostic utility in a separate container.
- Use `docker debug` if installed and supported.
- Never install packages into production containers solely for temporary debugging.

Check processes and command:

~~~bash
docker top api
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
~~~

The app may be running before its listener initializes, bound to the wrong port, or waiting on dependencies. `running` status does not prove a port is ready.

## 7. Testing from Inside the Container

If `curl` is available:

~~~bash
docker exec api curl -v http://127.0.0.1:8080/health
~~~

For loopback checks, use `127.0.0.1` or `localhost`. `0.0.0.0` is a wildcard bind address; avoid using it as a client target. To test reachability over the container interface, connect from another container on the same network to the container IP or service name.

Inspect the container IP:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' api
~~~

From another container on the same network, test both container IP and service name:

~~~bash
curl -v http://<container-ip>:8080/health
curl -v http://api:8080/health
~~~

If loopback succeeds yet another container cannot connect, suspect localhost-only binding, mismatched networks, or blocking network policies.

## 8. Checking Docker Port Mappings

View port mappings:

~~~bash
docker port api
~~~

Or:

~~~bash
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Inspect container creation config:

~~~bash
docker inspect --format '{{json .HostConfig.PortBindings}}' api
~~~

Expected mapping example:

~~~text
8080/tcp -> 0.0.0.0:18080
~~~

This indicates host port `18080` is published to container port `8080`. Empty output or a missing port entry means the port was never published.

Verify the container runs the intended image and config:

~~~bash
docker inspect --format '{{.Config.Image}} {{.State.Status}}' api
~~~

If you just added `-p` to a deployment command while an old container remained, verify a new container was actually created. Port mappings are fixed at container creation; you cannot add mappings to a running container via `docker update`.

## 9. Checking Whether the Host Port Is Listening

On a Linux host:

~~~bash
sudo ss -lntp
~~~

Filter by port:

~~~bash
sudo ss -lntp 'sport = :18080'
~~~

Not all Docker setups display listeners identically in `ss`. Docker may use kernel NAT rules without spawning a userland proxy listener for every mapping. Therefore, cross-check `ss` output against:

~~~bash
docker port api
docker inspect --format '{{json .HostConfig.PortBindings}}' api
~~~

Check if another process occupied the host port before publishing:

~~~bash
sudo ss -lntp 'sport = :8080'
~~~

If the port is already in use, Docker reports a bind/port allocation error on creation. Choose another host port or stop the conflicting process after identifying its owner.

## 10. Binding Host IP to Restrict Access Scope

Omitting the host IP:

~~~bash
docker run -d --name api -p 8080:8080 example/api:1.0
~~~

Docker generally publishes the port across suitable host addresses, making the service reachable externally if firewalls and routing allow.

Allow access only from the host itself:

~~~bash
docker run -d --name api -p 127.0.0.1:8080:8080 example/api:1.0
~~~

External clients cannot connect directly over the host's network IP because the mapping binds only loopback.

Publish on a specific host address:

~~~bash
docker run -d --name api -p 192.0.2.10:8080:8080 example/api:1.0
~~~

`192.0.2.10` is a documentation example IP; replace it with an IP actually configured on the host. If the host lacks that IP, Docker refuses the bind.

Binding to `127.0.0.1` is good practice when only a local reverse proxy on the host talks to the backend. Publish on external interfaces only when required, paired with proper firewalling and access controls.

## 11. Configuring `ports` in Docker Compose

Compose uses `ports` to publish ports:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "18080:8080"
~~~

Clients connect to host port `18080`, while the app inside the container listens on `8080`.

Bind host loopback only:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18080:8080"
~~~

Long syntax clarifies every field:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Where:

- `target`: container port.
- `published`: host port.
- `host_ip`: host address to bind.
- `protocol`: `tcp` or `udp`.

Apply changes to `ports`:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose port api 8080
~~~

Compose typically recreates the container to update port mappings. Check `docker compose port` to verify the published host address and port.

## 12. `expose` Does Not Publish Ports to the Host

Compose supports `expose`:

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"
~~~

`expose` documents internal ports offered to other containers on the network; it does not publish ports to the host. On a user-defined bridge network, peer containers on the same network can generally reach listening ports even without `expose`.

Use `ports` when host access is required. If only peer services on the same network call the API, publishing ports to the host is usually unnecessary.

## 13. Container-to-Container Connectivity Without Host Port Publishing

Two services on the same user-defined network communicate by service name and container port:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    depends_on:
      - api

  api:
    image: example/api:1.0
    expose:
      - "8080"
~~~

`frontend` connects to:

~~~text
http://api:8080
~~~

Never use `localhost:8080` from `frontend` to reach `api`, because `localhost` inside `frontend` refers to `frontend` itself.

If the two containers sit on different networks, service DNS will not resolve and no route exists. Check:

~~~bash
docker network ls
docker inspect --format '{{json .NetworkSettings.Networks}}' frontend
docker inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Attach both services to a shared network via Compose or Docker network settings. Do not publish every service to the host merely for container-to-container communication.

## 14. Checking IPv4 and IPv6

An app may bind IPv4 only while the client or Docker mapping uses IPv6, or vice versa. Inspect listeners:

~~~bash
ss -lnt
~~~

Common patterns:

- `0.0.0.0:8080`: IPv4 wildcard listener.
- `127.0.0.1:8080`: IPv4 loopback listener.
- `[::]:8080`: IPv6 wildcard listener.
- `[::1]:8080`: IPv6 loopback listener.

Whether an IPv6 socket accepts IPv4-mapped connections or IPv6-only depends on `IPV6_V6ONLY`, OS settings, and the application. Never assume `[::]` is always equivalent to `0.0.0.0`.

Test IPv4 specifically:

~~~bash
curl -4 -v http://127.0.0.1:18080/health
~~~

Test IPv6 loopback:

~~~bash
curl -6 -g -v 'http://[::1]:18080/health'
~~~

Docker's IPv4/IPv6 publishing behavior depends on daemon, host kernel, and network configuration. Verify bind address, port mapping, and client path for each IP family.

## 15. Distinguishing Refused, Timeout, and HTTP Errors

Client errors help narrow the layer:

| Symptom | Possible Meaning | First Check |
|---|---|---|
| Connection refused | No listener at target address/port, or mapping points where nothing listens | App bind/port, mapping, container status |
| Connection timed out | Packets dropped or no route to host/container | Firewall, routing, security group, host IP |
| HTTP 404 | Reached HTTP server, yet route missing | Path, virtual host, reverse proxy |
| HTTP 401/403 | Reached app, yet rejected by auth/authorization | Credentials, auth policy |
| HTTP 502/504 from proxy | Proxy cannot reach upstream or upstream timed out | Upstream address/port, network, health |
| Works from host, fails from remote machine | Host loopback binding, firewall, or security group | Host IP bind and network policy |

Use verbose `curl`:

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18080/health
~~~

Record IP address, port, protocol, timestamp, and exact error. "Unreachable" can mean TCP, TLS, DNS, or HTTP failure; each layer requires a distinct fix.

## 16. Checking Firewalls and Network Policies

Even with valid Docker port mappings, a host firewall or cloud security group can block external traffic.

On Linux hosts, inspect firewall state with your system's tool:

~~~bash
sudo ufw status
sudo firewall-cmd --list-all
sudo nft list ruleset
~~~

Not every host installs all three tools; use whichever applies to your system.

Check:

- Does the host IP accessed by the client match the right interface?
- Was the host port published on the intended interface?
- Does the firewall allow the exact TCP/UDP port from the client's source?
- Do cloud security groups/network ACLs permit the traffic?
- Do upstream routers/NAT forward traffic to the host?
- Does a reverse proxy target the right host port or container service name?

Docker manages part of its own NAT/filter rules. Never flush or rewrite Docker-managed `iptables`/`nftables` chains blindly "to make it work"; doing so can break networking for other containers. Manage host firewalls carefully and open only needed sources and ports.

## 17. Docker Desktop Specifics

On Docker Desktop for Windows or macOS, containers typically run inside a Linux VM/backend. Docker Desktop forwards published ports from the host OS into the container environment.

Key points:

- Publish ports via `-p` or Compose `ports:` for host access.
- `localhost:<host-port>` is normally used from the machine running Docker Desktop.
- Container IPs inside the Linux VM are generally not directly routable from the host or LAN.
- Windows/macOS firewalls can block ports even when Docker mappings are valid.
- Binding host ports to loopback restricts access to the local machine, not LAN peers.

Example:

~~~bash
docker run -d --name web -p 127.0.0.1:8080:80 nginx:alpine
~~~

From the host, visit `http://127.0.0.1:8080`. Other LAN machines cannot reach it via the host's LAN IP with this loopback binding.

## 18. Host Network Mode

When running:

~~~bash
docker run --network host example/api:1.0
~~~

the container shares the host's network namespace on platforms supporting host networking. The app binds ports directly on the host; `-p` flags have no bridge-style effect and may be ignored.

With host networking:

- The app must bind appropriate host addresses.
- Ports can conflict with other host processes.
- Network isolation decreases compared to bridge mode.
- Behavior varies by platform; Docker Desktop implements host networking differently from native Linux Engine.

Never switch to host networking just to bypass port-publishing errors before identifying the root cause. Debug listeners and mappings in bridge mode first, as host networking changes the isolation model.

## 19. Common Mapping Mistakes

| Configuration | Issue |
|---|---|
| App listens on 8080, started with `-p 8080:80` | Publishes to container port 80 instead of 8080 |
| App binds `127.0.0.1:8080`, started with `-p 8080:8080` | Docker forwards to container IP, yet app only listens on loopback |
| Only `EXPOSE 8080` present | Host port not published |
| Compose sets `expose: 8080`, accessed from host | `expose` does not publish |
| Peer container calls `localhost:8080` | `localhost` resolves to the client container itself |
| Published `127.0.0.1:8080:8080`, remote client uses host IP | Host mapping bound only to loopback |
| App listens on UDP, published TCP | Protocol mismatch |
| App listens on 8080, health check hits 8081 | Health check probes wrong port |
| Container uses host network while expecting `-p` | Host mode does not use bridge port mappings |

## 20. Step-by-Step Connectivity Diagnostic Workflow

Inspect from closest to the application outward toward the client:

1. **Verify process:** confirm the container runs the right image/command and has not exited.
2. **Verify listener:** use `ss -lntp` or logs to check port and bind address.
3. **Test container loopback:** query `127.0.0.1:<container-port>` from inside.
4. **Test container IP:** from another container on the same network, query `<container-ip>:<container-port>`.
5. **Test service name:** verify internal DNS and connectivity by service name.
6. **Verify port mapping:** check `docker port` and `docker inspect`.
7. **Test from host:** query `127.0.0.1:<host-port>` or the bound host IP.
8. **Test from another host:** check host IP, firewall, routing, and security groups.
9. **Check protocols:** verify TCP/UDP and IPv4/IPv6 alignment.
10. **Check proxy/TLS:** if TCP connects yet HTTP/TLS fails, inspect upstream, hostname, certificates, and routes.

~~~mermaid
flowchart TD
    A[Client cannot reach app] --> B[Does app listener exist?]
    B -->|No| C[Check process, port, and startup]
    B -->|Yes| D[Does app bind 0.0.0.0 or right interface?]
    D -->|No| E[Fix bind address]
    D -->|Yes| F[Is host port published properly?]
    F -->|No| G[Fix -p or Compose ports]
    F -->|Yes| H[Reachable from host?]
    H -->|No| I[Check mapping, host firewall, protocol]
    H -->|Yes| J[Reachable from remote machine?]
    J -->|No| K[Check host IP bind, routing, firewall, security group]
    J -->|Yes| L[Check proxy, DNS, and application layer]
~~~

Never skip checking inside the container. If the app is not listening on the right port, tweaking firewalls or port mappings will not fix it.

## 21. Hands-On Docker CLI Example

Launch a web container publishing host port `18080` to container port `80`:

~~~bash
docker run -d --name web-lab -p 127.0.0.1:18080:80 nginx:alpine
~~~

Inspect state and mappings:

~~~bash
docker ps --filter name=web-lab
docker port web-lab
docker inspect --format '{{json .NetworkSettings.Ports}}' web-lab
~~~

Access from host:

~~~bash
curl -v http://127.0.0.1:18080/
~~~

If external network clients must connect, publish on an appropriate interface instead of loopback and configure firewall/network policies accordingly:

~~~bash
docker rm -f web-lab
docker run -d --name web-lab -p 18080:80 nginx:alpine
~~~

Never expose ports on all interfaces when only local access is required. In production, specify exact host IPs and restrict source access where possible.

## 22. Hands-On Docker Compose Example

Configuration:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      HOST: "0.0.0.0"
      PORT: "8080"
    ports:
      - "127.0.0.1:18080:8080"
~~~

`HOST` and `PORT` are illustrative; the app must read those exact variables. Check configuration:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose port api 8080
~~~

Inspect listener:

~~~bash
docker compose exec api ss -lntp
~~~

If `ss` is absent from the image, check app logs or use a diagnostic container. Access from host:

~~~bash
curl -v http://127.0.0.1:18080/health
~~~

After changing bind address or port mappings in Compose, run `docker compose up -d api` so Compose applies the changes and recreates the container if needed. Re-check `docker compose ps` and `docker compose port`.

## 23. Quick Troubleshooting Table

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Container running yet no listener | Server failed to start or wrong port config | Check logs, processes, and startup |
| Container loopback works, other containers fail | App binds only `localhost` | Bind appropriate interface, usually `0.0.0.0` |
| Other containers connect, host fails | Port unpublished or bad mapping | Add/fix `-p` or Compose `ports` |
| Host connects, remote machines fail | Host bound to loopback or firewall/route block | Check host IP binding, firewall, security groups |
| Docker reports `port already allocated` | Another process/container owns the host port | Pick another host port or stop owner cleanly |
| Reaching the wrong service | Host port mapped to wrong container port | Compare listener and `host:container` mapping |
| TCP connects yet HTTP 404 | App handles request yet route mismatches | Check path, `Host` header, reverse proxy |
| Only IPv4 or IPv6 connects | Listener/mapping IP family mismatch | Inspect sockets and test `curl -4`/`-6` |
| Compose `ports` updated yet still unreachable | Old container not recreated or app bind still wrong | Check `inspect`, `port`, and listener |
| Host network mode ignores `-p` | Host mode skips bridge port mappings | Check listeners directly on the host |

## 24. Checklist Before Concluding a Network Issue

- [ ] Container runs the intended image and command.
- [ ] Application initialized its listener.
- [ ] Bind address matches the expected connection path.
- [ ] Container port matches the port the app actually listens on.
- [ ] Host port matches the port clients target.
- [ ] TCP/UDP protocol matches.
- [ ] Port mapping appears in `docker port` and `inspect`.
- [ ] Host IP binding fits the required access scope.
- [ ] Peer containers share the right network and use service name/container port.
- [ ] Firewalls, routing, and security groups allow needed traffic.
- [ ] IPv4/IPv6 verified separately in dual-stack environments.
- [ ] Reverse proxies and health checks point to the right upstream.
- [ ] Ports are not over-exposed, and host network mode is not used to dodge debugging.

## 25. Key Takeaways

- Bind address determines which interfaces an app listens on inside its container network namespace.
- `127.0.0.1` inside a container is container loopback; web apps usually need `0.0.0.0` to accept bridge traffic.
- Port publishing maps host ports to container ports using `HOST_PORT:CONTAINER_PORT`.
- `EXPOSE` and Compose `expose` do not publish ports to the host.
- Peer containers usually connect by service name and container port, not `localhost` or host ports.
- Host ports can bind to loopback to restrict access strictly to the host.
- `docker port`, `docker inspect`, `ss`, and `curl -v` isolate where traffic fails.
- Firewalls, routing, cloud security groups, and IPv4/IPv6 can still block connections despite valid mappings.
- Host network mode alters isolation and does not use bridge port mappings.
- Troubleshoot sequentially: listener, bind address, container network, port mapping, host, then external client.

Clearly separating internal container listeners from host-published ports helps operators pinpoint whether a failure belongs to the app, Docker mappings, or external networking. Step-by-step verification fixes the right layer while keeping access scopes tightly bounded.
