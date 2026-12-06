# Publishing Ports with -p and -P

## 1. Why Is the Container Running Yet Unreachable from a Host Browser?

A web container may already be running successfully with an HTTP process listening on port `80` **inside the container**, yet opening `http://localhost:80` on the user's machine still shows no application. The common reason: the container uses **its own network namespace**, and the port inside the container **has not been published** to an address/port on the Docker host.

Docker provides two common ways to publish ports when creating a container:

```bash
# Pick host port 8080 and forward to container port 80 (TCP).
docker run -d --name demo-web -p 8080:80 nginx:alpine

# Let Docker automatically assign host ports for ports declared with EXPOSE in the image.
docker run -d --name demo-web-auto -P nginx:alpine
```

These are syntax examples; to practice, you must use an unused container name, an available host port, and an authorized Docker Engine. When running the first command on a standard Linux Docker Engine, requests to `http://127.0.0.1:8080` **on the Docker host** typically reach the web server on `:80` in the container. With `-P`, Docker picks the host port dynamically, so you should look it up rather than guess.

This lesson belongs to the **Ports and Connectivity** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. As you learn Docker Engine, images/containers, networking, Dockerfiles/BuildKit, and Compose, you need to distinguish **declaring ports in an image**, **publishing on a host**, and **connecting between containers**. How you publish ports directly affects reachability, service exposure risk, reverse proxy configuration, testing, and operational troubleshooting.

After this lesson, you will be able to:

1. Explain the roles of **container port**, **host port**, **host IP**, and **protocol** in a port mapping.
2. Use `-p`/`--publish` to specify explicit mappings and `-P`/`--publish-all` to publish declared exposed ports.
3. Distinguish `EXPOSE` in a Dockerfile, `--expose` in `docker run`, and actual port publishing.
4. Choose a `127.0.0.1` binding to restrict access to loopback when appropriate, rather than accidentally publishing on all interfaces.
5. Inspect actual mappings with `docker ps`, `docker port`, and `docker inspect`.
6. Understand why `-p` does not replace Docker DNS / shared networks, does not fix apps bound only to loopback, and does not create a firewall or authentication.
7. Declare equivalent configurations with `ports` in Compose and distinguish it from `expose`.
8. Diagnose port-already-allocated errors, wrong addresses, wrong ports, protocol mismatches, or unready containers.

> **Scope:** Examples primarily target Docker Engine running **Linux containers**, `bridge` networks, and Docker Compose v2. Details for IPv6, rootless Docker, Docker Desktop, and host networking vary by version/driver/platform. Do not test port publishing on production hosts or disable firewalls to complete the lab.

## 2. The Forwarding Model: host IP:port → container IP:port

When you run:

```bash
docker run -d --name demo-web \
  -p 127.0.0.1:8080:80/tcp \
  nginx:alpine
```

the intended mapping is:

```mermaid
flowchart LR
    Browser["Client on Docker host\n127.0.0.1:8080"] --> Bind["Host binding\n127.0.0.1:8080/TCP"]
    Bind --> Forward["Docker port publishing\nNAT/forwarding per driver"]
    Forward --> Container["Container web\nInternal IP:80/TCP"]
    Container --> App["Nginx listening\ncontainer port 80"]
```

Each component plays a distinct role:

| Component | Example | Meaning |
| --- | --- | --- |
| **Host IP** | `127.0.0.1` | Address on the **Docker host** to which publishing is bound |
| **Host port** | `8080` | Port on the Docker host side that clients connect to |
| **Container IP** | e.g., container address on bridge | Network address assigned by Docker to the container endpoint |
| **Container port** | `80` | Port the web process listens on **inside the container** |
| **Protocol** | `tcp` | Port binding protocol, distinct from `udp` |

The mapping `8080:80` **does not reconfigure** Nginx to listen on port 8080 inside the container. Nginx still serves on port 80; Docker provides an access path from a host endpoint to that port depending on the network driver in use.

### 2.1. Port Publishing and Service Discovery Are Independent Mechanisms

Two containers on the **same user-defined network** can usually call each other via `http://web:80` through internal DNS **without `-p`**. Conversely, clients outside the Docker network generally have no `web` DNS record, so they need a host address or an appropriate reverse proxy/ingress.

| Client | Appropriate URL when web listens on port 80 | Condition |
| --- | --- | --- |
| On the Docker host, mapping `127.0.0.1:8080:80` | `http://127.0.0.1:8080` | Binding exists and the container is serving |
| Another container on the same user-defined network | `http://web:80` | Same network, DNS resolves service name, and web is listening |
| Container `client` calling `localhost:8080` | Not a route to web by default | `localhost` is the client's own network namespace |
| Machine outside the Docker host network | `http://HOST_IP:HOST_PORT` if binding/routing allows | Appropriate host IP, firewall, platform/network policy, and exposure setup |

`EXPOSE`, `-p`, and Docker DNS **do not replace one another**. A URL must also match the application protocol: HTTP differs from HTTPS, and TCP differs from UDP.

### 2.2. Port Publishing Does Not Guarantee Every Connection Succeeds

Beyond the mapping, a successful connection requires:

- The process inside the container actually listening on the declared **container port**.
- The listener binding an appropriate interface to accept requests over the container network interface, not just internal `127.0.0.1`.
- The client having a network path to the bound **host IP** or belonging to the same Docker network.
- Firewalls, network policies, and the Docker daemon/driver permitting the traffic.
- The application being ready rather than in a crash loop, timing out, misconfigured for TLS/auth, or missing dependencies.

Therefore, Docker reporting that a port is published **does not prove** the application returns HTTP 200 or is ready to handle business logic.

## 3. Detailed `-p` / `--publish` Syntax

Common syntax:

```text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
-p [HOST_IP::]CONTAINER_PORT[/PROTOCOL]
-p CONTAINER_PORT[/PROTOCOL]
--publish ...  # Long form of -p
```

This describes the common forms, not an exhaustive parser grammar for every Docker version. When the host port is omitted, Docker automatically selects an available host port; different runs will not necessarily pick the same port number.

### 3.1. Specifying Host Port and Container Port

```bash
docker run -d \
  --name ports-lesson-web \
  -p 8080:80 \
  nginx:alpine
```

Typically `-p 8080:80` maps **host port 8080/TCP** to **80/TCP in the container**. If no host IP is specified, the default binding usually applies across host addresses supported by the network/daemon, which may include `0.0.0.0` and IPv6. For security reasons, **never assume `-p 8080:80` means localhost-only**.

### 3.2. Explicitly Binding a Host Address

```bash
# Request IPv4 loopback only on the Docker host.
docker run -d \
  --name ports-lesson-local \
  -p 127.0.0.1:8080:80 \
  nginx:alpine

# Request a real IPv4 address present on the host.
docker run -d \
  --name ports-lesson-private \
  -p 192.0.2.10:8080:80 \
  nginx:alpine
```

`192.0.2.10` is an **illustrative documentation address**, not a real IP to use in the lab. Attempting to bind an address that does not belong to the host or is disallowed by the driver may fail. On real systems, use an administrator-assigned address and verify it against the Docker host's network configuration.

`127.0.0.1` is typically used to limit the endpoint to clients **on the Docker host itself**. Even so, do not treat loopback binding as the sole security mechanism: Docker Desktop, Engine versions, network routing, or special settings can influence reachability; verify empirically along with firewalls/policies for your environment.

### 3.3. Letting Docker Pick a Dynamic Host Port

```bash
# Omit host port: ask Docker to allocate an available host port.
docker run -d \
  --name ports-lesson-dynamic \
  -p 80 \
  nginx:alpine
```

Then look it up:

```bash
docker port ports-lesson-dynamic 80/tcp
```

Output may look like `0.0.0.0:49153`, where **49153 is purely illustrative**. Do not hardcode a guessed port when using `-p 80` or `-P`; retrieve the actual value from Docker.

Some Docker setups also accept `-p 127.0.0.1::80` to let Docker choose a host port while binding a specific host address. Check `docker run --help` / your version when using this syntax variant; for auditable workflows, use an explicitly allocated port or verify via `docker port`.

### 3.4. TCP and UDP Ports Must Be Distinguished

```bash
# TCP is implied when protocol is omitted.
docker run -d --name ports-lesson-tcp \
  -p 8080:80/tcp nginx:alpine

# Illustrative UDP mapping for an app that actually uses UDP.
docker run -d --name ports-lesson-udp \
  -p 127.0.0.1:5353:53/udp SOME_UDP_SERVER_IMAGE
```

The UDP example uses `SOME_UDP_SERVER_IMAGE` as a placeholder—**do not execute literally**. `-p 5353:53/udp` only publishes UDP; it does not create a DNS server or make a TCP app listen on UDP. If a service uses both TCP and UDP on the same container port, map **both protocols** or use an appropriate proxy.

### 3.5. IPv6 Binding and Bracket Notation

In Engine/driver environments supporting IPv6, bracketed IPv6 host syntax can be used:

```bash
# Illustrative; run only if Docker host/network supports IPv6 publishing.
docker run -d --name ports-lesson-ipv6 \
  -p '[::1]:8080:80' \
  nginx:alpine
```

`[::1]` is the Docker host's IPv6 loopback. IPv6 NAT behavior, userland proxy handling, and mapping to IPv4/IPv6 containers differ by network driver/daemon. **Do not** assume every image/host supports IPv6 identically, and do not summarize outputs as "open to the whole Internet" or "already secure" without inspecting host networking.

## 4. `-P` / `--publish-all`: Automatically Publishing EXPOSEd Ports

`-P` (**uppercase P**) instructs Docker to publish **the ports declared as exposed by the image/container** to host ports dynamically chosen by Docker. Unlike `-p` (**lowercase p**), you do not specify a `HOST_PORT:CONTAINER_PORT` mapping for each port on the command line.

```bash
docker run -d \
  --name ports-lesson-auto \
  -P \
  nginx:alpine

docker port ports-lesson-auto
```

Since the Nginx image includes `EXPOSE 80/tcp` metadata, Docker selects a suitable host port to publish container port 80/TCP. Read the `docker port` or `docker ps` output to learn the **actual host port**.

### 4.1. `EXPOSE` in a Dockerfile Is Metadata, Not Publishing

Example:

```dockerfile
FROM nginx:alpine
EXPOSE 80/tcp
```

`EXPOSE` documents the port/protocol the image is **intended** to serve. It does not force a program to listen on that port, does not open a firewall, and **does not create a host port mapping during build**.

This explains why:

- `EXPOSE 80` with `docker run nginx:alpine` without `-p`/`-P`: the container normally has no new host port mapping.
- `EXPOSE 80` with `docker run -P ...`: Docker attempts to publish port 80/TCP to a **dynamic host port**.
- Without `EXPOSE`, using `docker run -p 8080:8000 ...`: **still publishes** if a process actually listens on 8000/TCP on a suitable interface.
- With `EXPOSE 80`, if the program only listens on 8080: `-P` can publish 80 even though nothing listens on 80; do not infer the app runs properly from metadata.

### 4.2. `--expose` at Container Creation Adds Exposed Ports

Besides `EXPOSE` declared in the Dockerfile, Docker CLI can add exposed ports to the configuration when creating a container:

```bash
# Syntax example: --expose adds metadata, -P publishes all exposed ports.
docker run -d \
  --name ports-lesson-exposed \
  --expose 8000/tcp \
  -P \
  SOME_HTTP_SERVER_IMAGE
```

`SOME_HTTP_SERVER_IMAGE` is a placeholder: practicing requires an image with a process listening on 8000/TCP. `--expose` alone **does not** open a host port. Any pre-existing exposed metadata on the image can also be considered by `-P`, since `-P` does not look exclusively at ports added via `--expose`.

### 4.3. Comparison of Four Approaches

| Configuration | Creates host port mapping? | How is the host port chosen? | Scope evaluated |
| --- | --- | --- | --- |
| `EXPOSE 80` in Dockerfile | **No** | None | Image metadata |
| `docker run --expose 80 IMAGE` | **No** | None | Container exposed-port metadata |
| `docker run -p 8080:80 IMAGE` | **Yes** | Fixed host port **8080** | Container port **80**, with or without EXPOSE |
| `docker run -P IMAGE` | **Yes**, for exposed ports | Dynamic host port picked by Docker | Exposed ports of image/container |
| `docker run -p 80 IMAGE` | **Yes** | Dynamic host port picked by Docker | Only container port 80 specified in `-p` |

If an image **declares no exposed ports** and you do not pass `--expose`, `-P` has no ports to publish automatically. It **does not scan running processes** inside the container.

### 4.4. `-p` and `-P` Can Appear Together

Docker can accept both explicit `-p` mappings and `-P` to publish remaining exposed ports. However, when multiple mappings overlap on the same container port/protocol, behavior depends on combination and configuration; avoid ambiguous designs. In CI/CD pipelines, prefer **explicit mappings** for services needing stable host ports, and reserve `-P` mainly for multi-port testing scenarios.

**Remember:** Do not use `-P` thinking uppercase means "publish ports safely." Under default settings, Docker-allocated host ports may bind broader host interfaces than desired. If you only want localhost access, control the **host IP binding** instead of relying on random port numbers.

## 5. Inspecting Actual Mappings After Creating a Container

A successful `docker run` is not enough; verify the **actual mapping** applied by Docker Engine.

### 5.1. `docker ps` and the PORTS Column

```bash
docker ps

docker ps --filter name=ports-lesson-auto
```

In the `PORTS` column, distinguish two formats:

```text
80/tcp                       # Exposed port, not necessarily with a host binding.
0.0.0.0:49153->80/tcp        # Host port 49153 published to container 80/TCP.
127.0.0.1:8080->80/tcp       # Host loopback port 8080 published to container 80/TCP.
```

Addresses/ports shown here are **simulated output**. A system with IPv6 may also show bindings like `[::]:...`. Never assume exposed == published just because `80/tcp` appears in the column.

### 5.2. `docker port` for Quick Lookups

```bash
docker port ports-lesson-auto
docker port ports-lesson-auto 80/tcp

docker port ports-lesson-web 80/tcp
```

`docker port CONTAINER [PRIVATE_PORT[/PROTO]]` reports host bindings for a published private port. `ports-lesson-web`/`ports-lesson-auto` are lab names; if not yet created, the command will report container not found.

Especially when using `-P` or `-p 80`, obtain the dynamic host port **from this command's output** before sending external requests.

### 5.3. `docker inspect` for Configuration and Network State

```bash
docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lesson-auto

docker inspect --format \
  '{{json .HostConfig.PortBindings}}' \
  ports-lesson-auto

docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  nginx:alpine
```

- `.NetworkSettings.Ports`: actual mapping state or exposed ports keyed by container port/protocol.
- `.HostConfig.PortBindings`: requested port bindings stored in the container's host configuration.
- `.Config.ExposedPorts` on the image: ports declared via image metadata; not proof of host publishing.

For network endpoint/IP details, check `.NetworkSettings.Networks`. Do not rely on `.Config.ExposedPorts` to conclude a container is reachable from the Internet.

## 6. Lab 1: Publishing a Fixed Port with `-p`

This lab uses `nginx:alpine`, a dedicated host port for the exercise, and simple HTTP requests. Run only on an authorized lab Docker Engine, and never use names/ports serving other applications.

### 6.1. Verify Docker Engine and the Image

```bash
docker context ls
docker version

docker image pull nginx:alpine

docker image inspect \
  --format '{{json .Config.ExposedPorts}}' \
  nginx:alpine
```

Typically the metadata includes `80/tcp`. If the image tag updates or versions differ, rely on actual output rather than documentation assumptions. If Docker CLI connects to a **remote daemon**, published ports belong to the **remote Docker host**, not the laptop acting purely as client.

### 6.2. Publish Only on Host IPv4 Loopback

```bash
docker run -d --rm \
  --name ports-lab-fixed \
  -p 127.0.0.1:18080:80/tcp \
  nginx:alpine
```

In this command:

- Host `127.0.0.1:18080` is the lab HTTP endpoint on the Docker host.
- The container receives requests on port `80/tcp`, where Nginx is configured to listen.
- `--rm` automatically removes the **container** after it stops, without deleting the image.
- There is no `-v`, avoiding mounting host volumes/paths outside the lesson.

If host port 18080 is already taken, **pick another free lab port**, update the run/curl commands consistently, or stop **only a lab container** you own if it caused the conflict. Do not stop other applications or change firewalls just to reclaim a host port.

### 6.3. Verify the Mapping and Connect from the Docker Host

```bash
docker ps --filter name=ports-lab-fixed
docker port ports-lab-fixed 80/tcp

docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lab-fixed
```

In a lab environment running Docker CLI **on the Docker host itself**, test with:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/
```

Expected output contains the default Nginx HTML page. When using Docker Desktop, forwarding between the desktop host and Linux VM typically permits reaching published ports via `localhost`, though you should verify per version. If Docker CLI points to a **remote Docker daemon**, `127.0.0.1` on the laptop does not point to the remote server's loopback; in that case you cannot test via laptop localhost as on a local daemon host.

Do not conclude HTTP works solely because `docker ps` displays a mapping: if requests fail, check container logs and the application before changing ports.

### 6.4. Stop Only the Lab Container

```bash
docker stop ports-lab-fixed
```

After `docker stop`, `--rm` deletes this container. Host port 18080 is freed while the Nginx image remains cached. There is no need to run `docker system prune` or delete networks to clean up one lab container.

## 7. Lab 2: Letting Docker Assign a Host Port with `-P`

Purpose: clearly see that **`-P` picks a dynamic port**, unlike `-p 127.0.0.1:18080:80` which uses a fixed port.

### 7.1. Create a Container with Publish-All

```bash
docker run -d --rm \
  --name ports-lab-auto \
  -P \
  nginx:alpine
```

The Nginx image normally has `EXPOSE 80/tcp`, giving Docker a port to publish. On default networks/daemons, the host port may be bound broadly rather than only to loopback. **Run only in an authorized lab environment**, verify host firewalls/network policies, and stop after testing; do not use `-P` for sensitive services just because the assigned port number appears random.

### 7.2. Look Up the Mapping Assigned by Docker

```bash
docker ps --filter name=ports-lab-auto
docker port ports-lab-auto
docker port ports-lab-auto 80/tcp

docker inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  ports-lab-auto
```

Output may resemble:

```text
80/tcp -> 0.0.0.0:49155
80/tcp -> [::]:49155
```

Addresses, ordering, and ports are **illustrative**. A Docker host might show IPv4 only, or include IPv6 with another port depending on setup. Note your machine's **actual host port** and access it—for example, if the output is `49155`:

```bash
# Run only if the actual port has been verified as 49155.
curl --fail --silent --show-error \
  http://127.0.0.1:49155/
```

On the host running the Docker network, the loopback endpoint can normally reach a `0.0.0.0` binding. If your machine is a remote Docker client, remember that the client's `127.0.0.1` and the Docker host's are not the same.

### 7.3. Do Not Turn Dynamic Host Ports into Fixed Configuration

Suppose Docker assigned 49155 on this run; when you stop/remove and recreate the container, the next run may get a different host port. Therefore, `-P` suits quick tests, automated test harnesses that **query the dynamic port**, or development setups that do not need fixed URLs.

For a public API needing a stable address, use explicit `-p` mappings with fixed host port/binding, or place an appropriate reverse proxy/load balancer/ingress in front of the service. Do not hardcode a one-off `docker port` output into long-term release configurations.

Clean up just this container:

```bash
docker stop ports-lab-auto
```

### 7.4. A Container with Multiple EXPOSE Ports

Example image declaring two ports:

```dockerfile
FROM alpine:3.21
EXPOSE 8080/tcp
EXPOSE 5353/udp
CMD ["sh", "-c", "sleep 600"]
```

This is purely a **metadata demonstration Dockerfile**, as `sleep` does not listen on 8080/TCP or 5353/UDP. If you build and run it with `-P`, Docker can allocate host bindings for both ports/protocols even though **no service** accepts connections. Distinguish "publish succeeded" from "a listener exists and handles requests."

## 8. Lab 3: `-p` Works Even When the Dockerfile Has No `EXPOSE`

In practice, not every image declares `EXPOSE`. This **does not prevent Docker from publishing** a container port explicitly passed via `-p`.

### 8.1. HTTP Server Dockerfile Without EXPOSE

Create a separate exercise directory and a `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /srv/site
RUN printf '<h1>Port publishing without EXPOSE</h1>\n' > index.html

# No EXPOSE; Python opens TCP port 8000 at runtime.
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

With a typical base image that does not pre-declare exposed ports, this Dockerfile produces a working web server on `8000/tcp` without `EXPOSE 8000`. If a base image carries other exposed metadata, check `docker image inspect` instead of assuming `ExposedPorts` is always empty.

### 8.2. Build the Image and Run with Explicit Mapping

```bash
# Run inside the lab directory containing the Dockerfile from section 8.1.
docker build -t ports-lab-python:1.0 .

docker image inspect \
  --format 'exposed={{json .Config.ExposedPorts}}' \
  ports-lab-python:1.0

docker run -d --rm \
  --name ports-lab-python \
  -p 127.0.0.1:18081:8000/tcp \
  ports-lab-python:1.0
```

On the corresponding Docker host, verify:

```bash
docker port ports-lab-python 8000/tcp
curl --fail --silent --show-error http://127.0.0.1:18081/
```

Expected output contains `Port publishing without EXPOSE`. This is experimental proof: **`-p` does not require a prior `EXPOSE 8000`**, because `docker run` explicitly specifies the container port to publish.

### 8.3. Why `-P` Will Not Automatically Detect Python's HTTP Port

In this lab, the image has no `EXPOSE 8000`. If you run:

```bash
# Lab only; -P may publish other ports exposed by the base image.
docker run -d --rm \
  --name ports-lab-python-auto \
  -P ports-lab-python:1.0

docker port ports-lab-python-auto
```

Docker inspects **exposed-port metadata** only; it does not silently scan processes to detect Python listening on 8000. Thus, if neither image nor runtime declares 8000 as exposed, there will be **no automatic host binding for 8000**.

To let `-P` publish that port, you can add `EXPOSE 8000/tcp` to the Dockerfile and rebuild, or pass `--expose 8000/tcp` when creating the container. Neither causes Python to start listening; that remains the job of `CMD`/the application.

Clean up only the objects you created:

```bash
docker stop ports-lab-python
docker stop ports-lab-python-auto

docker image rm ports-lab-python:1.0
```

If one of the containers was not created because a prior command failed, `docker stop` may report it missing; ignore missing lab names and do not touch non-lab applications.

## 9. Publishing Ports in Compose: `ports` vs. `expose`

Docker Compose provides corresponding declarative settings so service groups run consistently.

### 9.1. Using `ports` with Host IP and Fixed Port

Example `compose.yaml` in a separate test project:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18082:80"
```

Run:

```bash
docker compose config
docker compose up -d
docker compose ps

docker compose port web 80
```

`127.0.0.1:18082:80` in `ports` corresponds to `docker run -p 127.0.0.1:18082:80`: bind host IPv4 loopback port 18082, forwarding to container 80/TCP.

Test on the appropriate Docker host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18082/
```

Clean up only the lab project with `docker compose down` after verifying the project directory. Do not use `down -v` since there is no need to remove volumes.

### 9.2. Why Quote Port Mapping Strings in YAML?

Write:

```yaml
ports:
  - "127.0.0.1:18082:80"
  - "8443:443"
```

Rather than relying on how a YAML parser interprets colon-separated strings. Quoting makes the intent as a **port mapping string** explicit and avoids parser/formatting discrepancies.

### 9.3. `expose` Does Not Publish Ports to the Host

```yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

`expose` documents ports the service opens **within the container/network scope** and is generally treated similarly to exposed-port metadata. It is **not equivalent to `ports`** and does not create a host binding. On a Compose user-defined network, `probe` can still access `http://web:80` **even if you omit `expose`**, provided Nginx listens on port 80 and the network allows it.

Test in a Compose project containing only those two services:

```bash
docker compose up -d
docker compose exec probe wget -qO- http://web:80
docker compose ps
```

The `PORTS` column may display `80/tcp` **without `HOST:PORT->`**, indicating no host port is published.

### 9.4. Compose Long Syntax for Protocol and Host Binding

When explicitness is needed:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "18082"
        host_ip: 127.0.0.1
        protocol: tcp
```

Fields:

- `target`: **container port**.
- `published`: **host port** (string, 18082 in the example).
- `host_ip`: **host binding** address.
- `protocol`: `tcp` or `udp` depending on the application.

Compose also supports additional attributes/modes depending on orchestrator and version; do not assume a Swarm/cluster attribute behaves identically on standalone bridge networks.

### 9.5. `docker compose run` Differs from `docker compose up` for Host Ports

A surprise when testing a Compose service:

```bash
docker compose run --rm web
```

By default, `docker compose run` for one-off tasks **does not automatically publish service ports** defined in `ports` unless flags such as `--service-ports` or `-p` are passed. This prevents port conflicts with an already-running service.

If you want to use declared port mappings in the lab, use `docker compose up -d` or check `docker compose run --service-ports` in an appropriate environment. Do not guess mappings of a one-off container from `compose.yaml` alone; verify with `docker ps`/`docker port`.

## 10. TCP/UDP, Multiple Ports, and Limits of Port Publishing

### 10.1. Each Port/Protocol Is a Distinct Mapping

An application with HTTP and an independent UDP endpoint may need:

```bash
# Syntax example; requires a real image with both listeners.
docker run -d \
  -p 127.0.0.1:18080:8080/tcp \
  -p 127.0.0.1:19000:9000/udp \
  SOME_MULTI_PROTOCOL_IMAGE
```

This is not a runnable image verbatim. Two mappings **do not** create two listeners. TCP/UDP use separate sockets and semantics; an HTTP command like `curl http://...` does not test a UDP service.

`-p 8080:80` implies TCP when no protocol is stated. If an application serves UDP, specify `/udp` explicitly. If a service like DNS needs both TCP and UDP on the same port, declare both mappings appropriately and test both protocols.

### 10.2. `-P` Can Allocate Multiple Dynamic Host Ports

If an image declares `EXPOSE 80/tcp` and `EXPOSE 443/tcp`, `-P` can allocate **two host ports**; if it also has `EXPOSE 53/udp`, it can add a UDP binding. Host port numbers **do not necessarily match** container ports or follow predictable offsets.

Look them up:

```bash
docker port TEN_CONTAINER
docker inspect --format '{{json .NetworkSettings.Ports}}' TEN_CONTAINER
```

Replace `TEN_CONTAINER` with the actual container name/ID before running. When multiple protocols share the same container port number, specify `80/tcp` or `53/udp` in `docker port` to avoid ambiguity.

### 10.3. Host Ports Can Collide; Container Ports Need Not

Two different containers can both listen on `80/tcp` **in their own namespaces**. They do not conflict merely by using the same container port 80. However, both **cannot simultaneously bind the same host IP + host port + protocol** under normal exclusive binding.

Example:

```text
Container A: 127.0.0.1:18080  ->  A:80/tcp
Container B: 127.0.0.1:18081  ->  B:80/tcp
```

Both bindings can coexist if the ports are free. If both A and B attempt to publish `127.0.0.1:18080:80/tcp`, the second container normally fails because the host port is already allocated.

### 10.4. `-p` Does Not Convert TCP to UDP or HTTP to HTTPS

Publishing only creates network/transport-level forwarding according to the driver. Docker does not automatically:

- Encrypt HTTP into HTTPS.
- Generate TLS certificates or verify client identity.
- Turn a TCP service into a UDP service.
- Add authentication, access control, or rate limiting.
- Ensure HTTP paths, gRPC methods, or database protocols are valid.
- Start a server if `CMD`/`ENTRYPOINT` is not running one.

If you need TLS termination, path-based routing, authentication, or load balancing, design a dedicated reverse proxy/ingress or application layer.

## 11. Choosing `-p`, `-P`, or Not Publishing

No single configuration fits every container. First determine **who needs to connect**, **whether the address/port must be stable**, and **what exposure level is acceptable**.

| Scenario | Suggested choice | Reason |
| --- | --- | --- |
| Local dev on Docker host accessing web via browser | `-p 127.0.0.1:18080:80` | Fixed host port, bound to IPv4 loopback |
| Automated tests needing many temporary containers | `-P` or `-p 80` paired with `docker port` | Avoids host port collisions; test harness reads dynamic mapping |
| Public website behind a reverse proxy | Publish at proxy endpoint or place proxy on same Docker network | Centralizes TLS, routing, auth, and entry point |
| API calling database on same user-defined network | **Do not publish database** | Use `db:5432` directly over the Docker network |
| Admin/metrics serving only the host | Intentional loopback bind with verification | Avoids broad exposure to LAN/Internet |
| Production needing a stable URL | Explicit `-p`/Compose `ports` host port, or ingress/load balancer | Avoids depending on per-container dynamic ports |
| Batch job container receiving no requests | **Do not publish** | Avoids opening unnecessary entry points |
| `--network host` mode (when supported) | Configure listener on host network | Does not use bridge port forwarding |

**Principle:** Do not add `-p` out of habit for every service. Each opened host port increases exposure and may require dedicated security, firewall, and operational processes.

## 12. Diagnosing Port Publishing at the Right Layer

When connectivity fails, separate these cases:

1. **No mapping:** container was not published, `-P` saw no exposed port, or you are inspecting the wrong daemon.
2. **Mapping exists, but no process is listening:** container exited, listens on the wrong port, or binds only internal loopback.
3. **Listener exists, but traffic does not reach the host binding:** wrong host IP called, remote daemon, firewall/network routing, Docker Desktop, or rootless forwarding.
4. **HTTP/TCP connects, but app errors:** wrong protocol, TLS, path, authentication, dependency, or readiness.

### 12.1. Six-Step Diagnostic Workflow

**Step 1 — Check Docker daemon and container state.**

```bash
docker context ls
docker version
docker ps
docker ps -a
```

If using Compose:

```bash
docker compose config
docker compose ps
```

Confirm the container is running, not in a crash loop or exiting due to faulty `CMD`/`ENTRYPOINT`. Select the right Docker context before interpreting results.

**Step 2 — Inspect actual host bindings.**

```bash
docker port ports-lab-fixed
docker inspect --format '{{json .NetworkSettings.Ports}}' ports-lab-fixed
```

`ports-lab-fixed` is the lab name from Section 6; replace with your container's name/ID. If there is no `80/tcp` mapping, check `-p`, `-P`, `EXPOSE`, and container recreation.

**Step 3 — Check the process inside the container.**

```bash
docker logs --tail 100 ports-lab-fixed

# This command only works if the image includes wget.
docker exec ports-lab-fixed \
  sh -c 'wget -qO- http://127.0.0.1:80/'
```

If even a request to **the web container's own** loopback fails, the cause is usually in the app/listener before host publishing is involved. If the image lacks `wget`/`curl`, that is a debug-tool limitation rather than proof the service is broken; use a test container on the same network or check logs/healthchecks.

**Step 4 — Verify port and bind address.** An application bound only to `127.0.0.1:8000` **inside the container** normally does not receive requests arriving at the container IP via a bridge. When network clients need access, configure the listener on `0.0.0.0:8000` or an allowed interface; do not confuse this with broad host publishing.

**Step 5 — Target the right host endpoint.** If `127.0.0.1:18080` is bound on a remote Docker server, `127.0.0.1` on your laptop does not point to it. Verify context and host routing, and use only administrator-approved access paths. Do not widen host bindings by trial and error.

**Step 6 — Read application errors.** If TCP succeeds and HTTP returns `401`/`403`/`500` or TLS handshake fails, troubleshoot at the app/auth/TLS/dependency layer. Host port mapping does not provide readiness or authorization.

### 12.2. Common Errors Table

| Symptom | Likely cause | How to check / fix |
| --- | --- | --- |
| `port is already allocated` or `address already in use` | Host IP/port/protocol already claimed | `docker ps`, identify port owner, choose another port |
| `docker ps` shows only `80/tcp` | Exposed metadata only; no host port published | Recreate container with `-p` or `-P` |
| `-P` creates no host binding for 8000 | Image/container lacks `EXPOSE 8000` | `docker image inspect .Config.ExposedPorts` or `--expose 8000` |
| Used `-P` but URL is unknown | Dynamic host port | `docker port CONTAINER`, read actual IP and port |
| Published `8080:80`, but app listens on 3000 | Wrong **container port** | Update target mapping to 3000 or adjust listener |
| `localhost:8080` inside client container misses web | `localhost` is the client container itself | Use `http://web:80` on a shared network |
| Bound loopback on Docker server, laptop cannot reach localhost | Remote host differs from client host | Verify Docker context; use approved secure access path |
| DNS resolves `web`, but HTTP is refused | Wrong listener interface/port or app not ready | Check logs, bind address, healthcheck |
| Timeout calling host port | Firewall/route, external DNS, proxy, or hung app | Verify host IP, network path, policy, and resources |
| `curl http://...` cannot test `/udp` port | Protocol mismatch | Use an actual UDP/protocol client |
| Compose uses `expose`, host cannot reach it | `expose` does not publish to host | Use `ports` if host access is required |
| `docker compose run web` lacks port mapping | One-off run does not auto-publish service ports | Use `up` or `run --service-ports` as appropriate |
| Edited Compose `ports` then restarted, mapping unchanged | Port bindings are set at container creation | Recreate via Compose, re-inspect |
| `-p` ignored with `--network host` | Host networking does not use bridge port publishing | Check network mode and process listeners on host |
| Port mapped, yet external clients cannot reach it | Loopback binding, IPv4/IPv6 mismatch, or firewall/driver | Verify `HostIp`, client origin, and access policy |
| Service exposed on LAN when intended for local dev only | Omitted host IP, leading to broad host binding | Set explicit host IP; check version/routes/firewall |
| HTTP returns 401/403/500 | Port forwarding may be working; app/auth error | Investigate logs, config, tokens, and logic |

### 12.3. Why Changing Mappings Requires Recreating the Container

Port bindings are configured when Docker **creates the container**. Changing Compose from `"18080:80"` to `"18082:80"` and merely running `docker compose restart web` will not make the old container pick up the new mapping.

Use a recreate workflow via `docker compose up -d` with the updated config and confirm with `docker compose ps`/`docker compose port`. Do not use `docker restart` or edit `EXPOSE` in a Dockerfile expecting to alter an existing container's port mapping.

## 13. Cases That Differ from Default Bridge Publishing

### 13.1. `--network host`

Syntax example, **do not run casually on hosts serving live workloads**:

```bash
docker run --network host -p 18080:80 nginx:alpine
```

In host networking mode on supported platforms, the container process uses the host network stack rather than an isolated bridge network namespace. Docker typically warns that published ports are ignored; `-p` does not create bridge-style host→container forwarding. The process must listen directly on an appropriate port on the host stack and can collide with host processes.

Host mode also changes isolation boundaries, so do not use it just to avoid diagnosing bridge issues. On Docker Desktop, support and limitations depend on version and configuration.

### 13.2. `--network none`

A container using the `none` network has no normal bridge connectivity. A publish flag cannot create missing internal networking; if a workload must serve HTTP, pick an architecturally appropriate network mode and endpoint.

### 13.3. Rootless Docker

A rootless daemon may use a separate forwarding/helper layer, affecting permissions to bind low host ports, performance, and debugging tools. If host port 80/443 cannot be published, check rootless configuration and privileged/low-port policies instead of running the daemon/containers with elevated privileges indiscriminately.

### 13.4. Docker Desktop and Remote Docker Engine

Docker Desktop usually runs a Linux Engine inside a VM and forwards ports to the desktop host. Requests to `localhost` on the desktop work via this mechanism; **do not assume** any remote Docker Engine automatically forwards server-localhost back to your laptop.

### 13.5. IPv4/IPv6, Firewalls, and Bridge Gateway Modes

`0.0.0.0` is IPv4 all interfaces, `127.0.0.1` is IPv4 loopback, `[::]` and `[::1]` are IPv6 addresses. The effect of publish flags depends on daemon default binding settings, network driver, IPv6, NAT/routed gateway mode, and userland proxy settings.

Docker can manage iptables/nftables rules on a Linux host; therefore, **do not rely on a single standard firewall rule alone to assume Docker-published traffic is blocked**. Verify from a client at the expected origin and consult system network policies. In some routed/direct-routing modes, access paths can differ from basic host-port NAT.

## 14. Security and Minimal Publishing Principles

### 14.1. Do Not Forget the Host IP

Compare:

```bash
# Restricts to Docker host IPv4 loopback in typical configurations.
docker run -p 127.0.0.1:18080:80 nginx:alpine

# Host IP omitted; may bind multiple interfaces.
docker run -p 18080:80 nginx:alpine
```

For databases, Redis, metrics, admin APIs, or debug tools, do not publish broadly just for convenience. If only host-local access is needed, choose loopback binding and **verify exposure empirically**.

Different Docker versions and network setups can have exceptions regarding reachability of loopback-bound ports, particularly in older versions and certain same-L2 network scenarios. Thus, when network isolation is critical, verify both Engine version and firewall/network policies in addition to binding.

### 14.2. Random Host Ports Are Not a Security Control

`-P` assigns dynamic ports that are hard to remember or predict, yet **provides no authentication or encryption**. When a dynamic port is published on a reachable host interface, other clients can still connect if routing/firewalls permit.

Never protect an admin endpoint merely by running `-P` and "hiding the port number." Protection must rely on host binding, firewalls, authentication, TLS, authorization, and monitoring.

### 14.3. Publish Only Services Needed Outside the Network

```mermaid
flowchart LR
    External["External users"] --> Entry["Host port 443 / ingress"]
    Entry --> Proxy["Reverse proxy\nfrontend network"]
    Proxy --> API["API\nfrontend + backend"]
    API --> DB["Database\nbackend network"]
    Unknown["Unauthorized client"] -. "Do not publish DB port to host" .-> DB
```

The `api` application can call `db:5432` over the shared Docker network **without `-p 5432:5432`** on the database. Unnecessarily publishing host ports for internal-only services creates avoidable exposure.

### 14.4. Additional Controls

- Run containers with least-privilege users and appropriate capabilities.
- Use TLS/mTLS, authentication, and reverse proxies where needed.
- Verify host firewalls, routing, Docker bridge policies, and IPv6/IPv4 bindings.
- Do not mount the Docker socket just to inspect ports from inside a container.
- Do not bake secrets into Dockerfiles, image configs, or `docker run` commands stored in shell history.
- Document owner, environment, host IP, host port, protocol, container port, and deployed release.
- Use logs, readiness/healthchecks, rate limiting, and monitoring; a published port does not prove app health.

## 15. Scenarios, Review Questions, and Checklist

### 15.1. Scenario A — Fixed Port Needed on Development Machine

An application listens on `8080/tcp` inside the container and must be reachable at `http://127.0.0.1:18080` on the Docker host.

**Task:** Write `-p 127.0.0.1:18080:8080/tcp`, explain why the process must listen on an appropriate interface inside the container, and name two commands to verify the mapping.

### 15.2. Scenario B — `-P` Misses the HTTP Server

A Python image runs `python -m http.server 8000 --bind 0.0.0.0` without `EXPOSE 8000`. The operator runs `-P` and gets no host port for 8000.

**Task:** Explain why Docker does not inspect processes to discover ports; propose `-p 127.0.0.1:18081:8000` or adding `EXPOSE 8000`/`--expose 8000` before using `-P`. Which choice provides a stable host port?

### 15.3. Scenario C — Two Containers Both Use Internal Port 80

Container A already publishes `127.0.0.1:18080:80`. B also listens internally on 80 and tries to publish the same mapping as A.

**Task:** Why is there no container port conflict, yet a host port conflict occurs? Have B use `18081:80` or another approved host endpoint; do not delete Container A outside the lesson scope.

### 15.4. Scenario D — Compose `expose` Cannot Be Reached by the Host

```yaml
services:
  web:
    image: nginx:alpine
    expose:
      - "80"
```

**Task:** Distinguish `expose` from `ports`. For Docker host access only, add `ports: ["127.0.0.1:18082:80"]`. From container `probe` on the same Compose network, does `http://web:80` require `ports`?

### 15.5. Scenario E — Docker Engine Running on a Remote Server

Docker CLI on a laptop points to a Linux server. A container publishes `127.0.0.1:18080:80` **on the server**, but opening `127.0.0.1:18080` on the laptop fails.

**Task:** Explain that the two loopback addresses belong to two different machines. Propose approved access options (testing on the server, SSH forwarding, or a policy-governed reverse proxy) instead of dropping the host IP and accidentally widening exposure.

### 15.6. Scenario F — Correct Port Mapping, HTTP Refused

Docker reports `0.0.0.0:18080->8000/tcp`, yet the app in the container only listens on `127.0.0.1:8000`.

**Task:** Distinguish container loopback from the container network interface, and explain why the listener must bind `0.0.0.0:8000` or a suitable interface when connections originate outside the network namespace.

### 15.7. Self-Check Questions

1. What are host IP, host port, container port, and protocol in `-p`?
2. Does `-p 8080:80` make the process inside the container listen on port 8080?
3. Why does `-p 127.0.0.1:18080:80` have a different scope than `-p 18080:80`?
4. How do `-p` and `-P` differ regarding fixed vs. dynamic host ports?
5. Does `EXPOSE 80` automatically open a host port binding?
6. Can an image without `EXPOSE` be used with `-p`?
7. When does `-P` have no container ports to publish?
8. What does `--expose` do, and is it equivalent to `-p`?
9. Why is `docker port CONTAINER` needed when using `-P`?
10. What two kinds of information do `.Config.ExposedPorts` and `.NetworkSettings.Ports` report?
11. Can two containers both listen internally on port 80? When do host ports conflict?
12. Why must TCP and UDP on the same port number be checked as separate mappings?
13. Should another container on the same user-defined network call `web:80` or `localhost:8080`?
14. Do Compose `ports` and `expose` differ regarding host publishing?
15. Why does `docker compose run web` usually not publish service ports automatically?
16. After editing Compose `ports`, is `docker compose restart` alone enough?
17. With a remote daemon, whose loopback is `127.0.0.1` in `-p`?
18. Why might an app listening only on `127.0.0.1` inside a container fail to receive published connections?
19. Is `-P` with a dynamic host port an authentication mechanism?
20. Does `-p` perform bridge-style forwarding under `--network host`?
21. What steps help distinguish timeout, refused, and HTTP 500?
22. Why does an internal-only database normally not need `-p`?

### 15.8. Checklist Before Publishing a Port

- [ ] Docker context/daemon and intended host IP confirmed.
- [ ] Process inside container actually listens on the right container port and protocol.
- [ ] Listener binds an interface reachable via the Docker network.
- [ ] Identified whether clients are on the Docker host, LAN, Internet, or same-network containers.
- [ ] Chose explicit `-p`/Compose `ports` when a stable host port is needed.
- [ ] Used `-P` only when dynamic host ports and exposure scope are approved.
- [ ] For host-local only, used loopback binding and verified reachability per version/network.
- [ ] Did not confuse `EXPOSE`, `--expose`, or Compose `expose` with published ports.
- [ ] Checked `docker ps`, `docker port`, or `docker inspect` to see the real mapping.
- [ ] Verified no host port collisions and checked TCP/UDP and IPv4/IPv6 differences.
- [ ] Avoided publishing host ports for containers sharing a network via service names.
- [ ] Tested firewalls/routes/network policies from the actual client location.
- [ ] Added logs, healthchecks/readiness, and error handling for unready apps.
- [ ] Did not publish databases, queues, or admin APIs without clear justification.
- [ ] Applied TLS/authentication and access controls at published endpoints.
- [ ] Recreated containers and re-checked bindings whenever changing port mappings.

**Key takeaway:** **`-p`** configures an explicit mapping from **host IP/host port to container port/protocol**, whereas **`-P`** automatically publishes **ports declared as exposed** to dynamic host ports. `EXPOSE` is metadata only and does not open a host port; `-p` still works when an image lacks `EXPOSE`. To operate reliably and safely, verify with `docker port`/`docker inspect`, distinguish host ports from container ports, and publish only services that genuinely need access via the Docker host.
