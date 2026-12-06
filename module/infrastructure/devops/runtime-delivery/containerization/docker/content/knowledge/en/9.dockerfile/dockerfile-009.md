# EXPOSE Documents Ports Without Publishing Them to the Host

When packaging an HTTP application in a Dockerfile, we often see `EXPOSE 80` or `EXPOSE 8080`. Beginners often mistakenly assume that instruction makes the application immediately reachable from the host at `http://localhost:8080`. **In reality, `EXPOSE` only publishes metadata about the port the image intends to use; it creates no port mapping from the container to the host**. To reach the application through a host port, you must configure **port publishing** when running the container, such as `docker run -p 8080:8000`, or the `ports` attribute in Docker Compose.

This lesson belongs to the **Dockerfile** chapter of the Docker module, connecting directly to Docker Engine architecture, network namespaces, image metadata, Docker Compose, and secure service operations. Understanding EXPOSE accurately helps you read Dockerfiles, troubleshoot unreachable containers, design internal networks, and avoid accidentally exposing an administrative service to the Internet.

> **Scope:** Examples build a small HTTP server in a **Linux container** using Docker Engine or Docker Desktop. Practice on a machine where you are permitted to use Docker, pick unused host ports, and do not expose test services to public networks.

## 1. Key learning outcomes

After this lesson, you will be able to:

1. Explain where `EXPOSE` is stored and what it **does not** do.
2. Distinguish **container listening port**, **published host port**, and **image-declared port**.
3. Use `docker run -p` and `docker run -P` accurately, including TCP/UDP and bind IP addresses.
4. Prove that containers on the same Docker network can connect over internal ports **without publishing** and even without EXPOSE.
5. Inspect with `docker ps`, `docker port`, `docker inspect`, and resolve common networking errors.
6. Distinguish Dockerfile `EXPOSE` from Docker Compose `expose` / `ports`, tied to deployment security requirements.

## 2. Three concepts you must distinguish

An application running inside a container belongs to that container's **network namespace**. It can open a listening socket on an IP address and port inside that namespace. Docker can create mappings from a **host** IP/port to the container's IP/port via network configuration.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Application listening** | HTTP server binds `0.0.0.0:8000` *inside the container* | An actual process has opened a socket on port 8000 |
| **Dockerfile EXPOSE** | `EXPOSE 8000/tcp` | Records metadata: image expects to use port 8000 over TCP |
| **Publish port** | `docker run -p 127.0.0.1:8080:8000` | Instructs Docker to forward traffic from **host loopback 8080** to **container port 8000** |

```mermaid
flowchart LR
    B["Browser on host<br/>127.0.0.1:8080"] -->|"Published via -p"| H["Host port 8080"]
    H -->|"Docker port forwarding"| C["Container port 8000<br/>HTTP server listening"]
    E["Dockerfile<br/>EXPOSE 8000/tcp"] -.->|"Metadata only<br/>creates no connection path"| C
    P["Another container<br/>same Docker network"] -->|"Calls :8000 directly<br/>no -p needed"| C
```

**Two independent facts:** Having `EXPOSE` with no listening server gives no active service. Having a listening server without `EXPOSE` is still reachable over Docker networks or properly published host ports.

## 3. What does EXPOSE actually do?

Dockerfile syntax:

```dockerfile
EXPOSE 8000
EXPOSE 8000/tcp
EXPOSE 5353/udp
EXPOSE 53/tcp 53/udp
```

- `EXPOSE 8000` defaults to **TCP**, equivalent to `EXPOSE 8000/tcp`.
- To document a UDP service, write `/udp` explicitly. You can declare the same port number for both protocols, e.g., `53/tcp` and `53/udp`.
- Multiple ports can be declared in a Dockerfile, on separate lines or within one instruction.
- EXPOSE is **image metadata**, readable via `docker image inspect` in `.Config.ExposedPorts`.
- EXPOSE creates no listener, alters no `CMD`/`ENTRYPOINT`, opens no host firewall, grants no network privileges, and **never adds a host → container port mapping automatically**.
- The `docker run -P` option can use the list of EXPOSEd ports to decide which ports to publish automatically; thus EXPOSE acts as a **network interface contract description** for the image.

**Never write `EXPOSE 8080:8000` in a Dockerfile:** the `HOST_PORT:CONTAINER_PORT` syntax belongs to `docker run -p` or `ports`, not EXPOSE. A Dockerfile only declares ports expected **inside the container**.

### 3.1. Why use EXPOSE if it doesn't open ports?

EXPOSE tells readers of the Dockerfile which ports/protocols the service expects to use; tooling and packaging pipelines can inspect that metadata for documentation, validation, or `-P` support. When an image uses multiple ports (HTTP, metrics, debug), explicit declarations also prevent mixing up application ports.

However, it is strictly **descriptive**, not an enforced check. Docker does not stop an app from listening on a port other than the EXPOSEd one, nor does it guarantee a process is listening on an EXPOSEd port. Wrong metadata can cause `-P` to publish the wrong port.

### 3.2. EXPOSE does not mean "only then can other containers connect"

On a user-defined bridge network, containers on the same network can generally connect to any port where a target container process is **actually listening on a reachable address**, regardless of whether the Dockerfile declared EXPOSE. Docker networks control connectivity at the network layer; EXPOSE is **not a firewall rule or allowlist**.

Connections from container A to B do not require publishing B's port to the host either. Therefore, ports used for internal service-to-service communication and ports published to the host/external users are two separate decisions.

## 4. Lab 1 — EXPOSE without publishing to the host

Let's create an HTTP server with static output for easy observation. In a **dedicated empty directory** on the machine running the Docker CLI, create `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /site
RUN printf 'Hello from EXPOSE demo\n' > index.html

# Port the application expects to use (TCP)
EXPOSE 8000/tcp

# HTTP server listening on all interfaces INSIDE the container
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Build the image:

```bash
docker build -t expose-lab:1 .
docker image inspect --format '{{json .Config.ExposedPorts}}' expose-lab:1
```

Output for `ExposedPorts` typically looks like:

```json
{"8000/tcp":{}}
```

Next, run **without `-p`**:

```bash
docker run -d --name expose-lab-unpublished expose-lab:1
docker ps --filter name=expose-lab-unpublished
docker port expose-lab-unpublished
```

`docker ps` may show `8000/tcp` in the `PORTS` column, indicating the port is declared in metadata but **has no host mapping**. `docker port expose-lab-unpublished` lists no host mappings (some CLI versions print nothing or return a different exit code when no ports are published).

Inspect the container configuration:

```bash
docker inspect --format '{{json .Config.ExposedPorts}}' expose-lab-unpublished
docker inspect --format '{{json .NetworkSettings.Ports}}' expose-lab-unpublished
```

In `NetworkSettings.Ports`, an unpublished port may have value `null` or no host-mapping entry. This differs from `Config.ExposedPorts`, which only shows declared ports.

**Experimental conclusion:** the image has EXPOSE and the container runs an HTTP server, yet no host port mapping exists. If another service on the host happens to listen on port 8000, `curl localhost:8000` might hit **that other service**, rather than proving Docker published the container port.

## 5. Lab 2 — Publishing a port with -p

Create another container, this time instructing Docker to publish host port 8080 to container port 8000:

```bash
docker run -d --name expose-lab-published \
  -p 127.0.0.1:8080:8000 \
  expose-lab:1

docker ps --filter name=expose-lab-published
docker port expose-lab-published
curl http://127.0.0.1:8080/
```

Expected HTTP response:

```text
Hello from EXPOSE demo
```

`docker port` shows the binding between host IP/port and container port, such as `8000/tcp -> 127.0.0.1:8080`. This is proof of **port publishing**, unlike a bare `8000/tcp` entry in the PORTS column.

### 5.1. Reading -p syntax accurately

```text
-p HOST_PORT:CONTAINER_PORT
-p HOST_IP:HOST_PORT:CONTAINER_PORT
-p HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL
```

| Example flag | Meaning |
| --- | --- |
| `-p 8080:8000` | Publishes container TCP 8000 to host 8080 on Docker's default bind address |
| `-p 127.0.0.1:8080:8000` | Publishes only on host IPv4 loopback (usually suitable for local labs) |
| `-p 192.0.2.10:8080:8000` | Binds to a specific host IP, only when that IP exists on the host and is supported by Docker/network |
| `-p 5353:53/udp` | Publishes container UDP 53 to host UDP 5353 |
| `-p 5353:53/tcp` | Publishes container TCP 53 to host TCP 5353 |

`-p 8080:8000` normally binds to **all host addresses** per daemon/network defaults (often `0.0.0.0`, and possibly IPv6). This can make the port reachable from other machines, depending on firewalls, routing, Docker Desktop, and network settings. **Never bind all interfaces for an internal service when exposure isn't intended.**

`127.0.0.1` on the **host side** differs from `127.0.0.1` bound **inside the container**. Here, the HTTP server binds `0.0.0.0:8000` inside the container so it can receive traffic forwarded by Docker.

### 5.2. EXPOSE is not required to use -p

`docker run -p` can publish a port **even if the image has no matching EXPOSE**. The real prerequisites are that the process inside the container listens on the right address/port/protocol and network/firewall rules permit traffic.

Conversely, `EXPOSE 8000` cannot make an app listening only on `127.0.0.1:8000` inside the container reachable across a bridge network. Docker can create the mapping cleanly, yet connections arriving at the container's network interface find no listening socket because it bound internal loopback. When troubleshooting, inspect the **application's bind address**, not just EXPOSE and `-p`.

### 5.3. Host port collisions are not caused by EXPOSE

Multiple containers can share the same **port 8000 inside their containers** because each container has its own network namespace. However, two containers cannot simultaneously publish the same conflicting **host IP + host port + protocol** mapping.

For example, if a container already uses `127.0.0.1:8080/tcp`, trying to create an identical mapping fails with a message like `port is already allocated`. Pick another host port like `8081`, or stop the service holding the port once authorized.

## 6. -P: Auto-publishing EXPOSEd ports

The Docker CLI distinguishes **`-p` (lowercase)** from **`-P` (uppercase)**:

| Option | Mechanism | When suitable |
| --- | --- | --- |
| `-p 8080:8000` | Maps chosen host port to container port | When a predictable host port is needed |
| `-p 127.0.0.1:8080:8000` | Same, while restricting host bind IP | Local practice or local-only services |
| `-P` / `--publish-all` | Auto-picks host ports for image EXPOSE ports and `--expose` runtime ports | Quick launches when specific host ports aren't required |
| Neither `-p` nor `-P` | No container-to-host port publishing requested | Internal services on Docker networks |

Hands-on:

```bash
docker run -d --name expose-lab-auto -P expose-lab:1
docker port expose-lab-auto
docker port expose-lab-auto 8000/tcp
```

Example output (actual port picked by Docker):

```text
0.0.0.0:49183
```

Depending on Docker version, `docker port` may list one or more IPv4/IPv6 addresses. **Never hardcode `49183`**: Docker picks an available ephemeral port per container creation, which can change on delete/recreate.

Key point: **`-P` is what uses EXPOSE metadata to pick ports to auto-publish**; the EXPOSE instruction itself creates no mapping. If an image declares no exposed ports and `--expose` isn't passed at run time, `-P` has no ports to publish.

In environments requiring restricted access, `-P` may be unsuitable because Docker binds ports using default network/daemon addresses. Prefer `-p 127.0.0.1:HOST:CONTAINER` for local access labs, or configure networks/gateways per deployment policy.

## 7. Container-to-container: no port publishing needed

To test **internal** networking, attach the unpublished container from section 4 to a user-defined bridge network:

```bash
docker network create expose-lab-net
docker network connect expose-lab-net expose-lab-unpublished
```

On the same `expose-lab-net` network, run a temporary BusyBox utility container:

```bash
docker run --rm --network expose-lab-net busybox:1.36 \
  wget -qO- http://expose-lab-unpublished:8000/
```

Expected output is still `Hello from EXPOSE demo`. There is **no contradiction** with having no published host port:

- The client resolves `expose-lab-unpublished` via built-in DNS on the **user-defined Docker network**.
- The HTTP server in the target container is actively listening on port 8000 in its network namespace.
- Traffic stays inside the Docker network; no host port `8080` is needed.
- EXPOSE is not an allowlist. Even if you delete `EXPOSE 8000` from the Dockerfile, rebuild, and run with the same network setup, service-to-service connections still work.

```mermaid
flowchart TD
    A["Host outside Docker network"] -->|"To enter via host: needs publish, route, or configured networking"| B["Host / Docker networking"]
    B -.-> C["Container web:8000"]
    D["Client container on same bridge network"] -->|"http://web:8000<br/>no -p needed"| C
    E["EXPOSE 8000"] -.->|"Metadata only"| C
```

Do not assume every container on every network can connect: separate networks, isolation policies, firewalls, rootless runtimes, or overlay/custom drivers can restrict access. With Docker Compose, services on the default network can connect to each other using **service names**.

## 8. Docker Compose: expose vs. ports

Docker Compose has two similarly named attributes with distinct roles:

| In `compose.yaml` | Meaning | Creates host port? |
| --- | --- | --- |
| `expose: ["8000"]` | Documents ports for internal service connectivity; does not publish to host | **No** |
| `ports: ["8080:8000"]` | Publishes host port 8080 to container port 8000 | **Yes** |
| `ports: ["127.0.0.1:8080:8000"]` | Publishes on host loopback | **Yes, with specified bind IP** |

Example configuration:

```yaml
services:
  web:
    build: .
    expose:
      - "8000"
    ports:
      - "127.0.0.1:8080:8000"
```

The Compose directory must contain the Python Dockerfile from section 4. You can run:

```bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8080/
docker compose down
```

Here, `ports` declares the host port; `expose` only documents the internal port. On Compose's default network, another service container can call `http://web:8000` even if `expose` is removed, provided the app is listening and both share an allowed network.

**Distinguish Dockerfile and Compose:** Dockerfile `EXPOSE 8000` states which port the image expects to use; Compose `expose` documents internal ports at the service level; Compose `ports` actually requests port publishing. Once `ports` is configured, adding EXPOSE is not required for publishing to work.

## 9. Verifying from metadata down to live connectivity

Effective troubleshooting checks **layer by layer**, rather than stopping after seeing EXPOSE in a Dockerfile:

```mermaid
flowchart TD
    A["Service unreachable"] --> B{"App running and listening on target port?"}
    B -->|"No"| C["Check container logs, command, bind address, and app errors"]
    B -->|"Yes"| D{"Client and server on same Docker network?"}
    D -->|"Yes"| E["Check service-name DNS, IP/port, and network policy"]
    D -->|"Client via host"| F{"Port published?"}
    F -->|"No"| G["Add -p or Compose ports and recreate container"]
    F -->|"Yes"| H["Check host IP:port, firewall, Docker Desktop, and routing"]
```

### 9.1. Useful inspection commands

```bash
# Image metadata: ports declared by image
docker image inspect --format '{{json .Config.ExposedPorts}}' expose-lab:1

# List containers, status, and port mappings
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# View specific mappings of a container
docker port expose-lab-published
docker inspect --format '{{json .NetworkSettings.Ports}}' expose-lab-published

# Read HTTP server logs
docker logs --tail 30 expose-lab-published

# View networks connected to the container
docker inspect --format '{{json .NetworkSettings.Networks}}' expose-lab-published
```

**Reading outputs accurately:**

- `.Config.ExposedPorts` showing `8000/tcp` confirms metadata only.
- `.NetworkSettings.Ports` containing `HostIp` and `HostPort` reflects active Docker mappings.
- `docker ps` displaying `8000/tcp` does not mean published. Entries formatted like `127.0.0.1:8080->8000/tcp` indicate host mappings.
- `docker logs` shows whether the app started or crashed; `docker port` neither proves a process is listening nor proves readiness.

### 9.2. Typical troubleshooting table

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `EXPOSE 8000` exists yet `localhost:8000` fails | Port not published, or host doesn't map port 8000 | `docker port`, `docker ps` |
| `docker ps` shows only `8000/tcp` | Container has EXPOSE metadata without host mapping | Add `-p` or Compose `ports` if host access is genuinely needed |
| `-p 8080:8000` set yet connections fail | Server crashed, bound `127.0.0.1` inside container, or runs on another port | Check logs, app config, listener, and `NetworkSettings.Ports` |
| `port is already allocated` error | Host IP/port/protocol already taken | Pick another host port or resolve confirmed conflict |
| Works from host yet fails from another machine | Bound to loopback, firewall, routing, or Docker Desktop/network policy | Check `HostIp`, firewall, network path, and access rules |
| Used `-P` and don't know the host port | Docker picked an ephemeral host port | Run `docker port CONTAINER` to look it up |
| Used `-P` and wrong port got published | EXPOSE mismatches actual listening port | Compare `Config.ExposedPorts` and server config |
| Container A cannot reach container B by name | Not on same user-defined network or wrong DNS name | `docker network inspect`, check network and service/container names |
| UDP fails despite `EXPOSE 53/udp` | `/udp` not published, UDP firewall, or app not listening UDP | Check `-p .../udp` mapping, protocol, and listener |
| Added `-p` in Dockerfile and build fails | Confused runtime CLI flag with Dockerfile instruction | Use EXPOSE in Dockerfile; `-p` in `docker run` or `ports` in Compose |

### 9.3. Why does changing -p normally require recreating the container?

Port mappings are part of **container-creation** networking config. If a container was created without published ports, `docker restart` keeps its old configuration. Standard practice is to **remove and recreate the container with the desired `-p` flags** (or update `ports` in Compose and let Compose recreate the service).

When replacing a container holding important data, store data on appropriate volumes/bind mounts and plan controlled downtime. Never delete production containers hastily just to test ports without checking backups, rollbacks, and user impact.

## 10. Security when publishing ports

**EXPOSE is not a firewall.** *Omitting* EXPOSE does not stop another container on the same network from connecting to a listening socket; conversely, writing EXPOSE opens no external network access. Security policy must govern **who can connect via networks, bind addresses, firewalls, reverse proxies, and application authentication**.

Recommended practices:

- For labs, prefer `-p 127.0.0.1:8080:8000` instead of binding all interfaces unnecessarily. Mind Docker Engine/network version specifics; loopback binding does not replace full firewall controls.
- For databases, queue admin UIs, or internal metrics endpoints, **avoid publishing to the host**; place them on private networks and enforce inter-service access policies.
- When external traffic is genuinely required, place a reverse proxy/gateway with TLS, authentication, and access controls in front of the service; obscurity of port numbers is not security.
- Store port configurations in version-controlled Compose files or manifests so staging/production stay consistent. Do not rely on `-P` when deployments require stable host ports.
- Verify both IPv4/IPv6 and actual Docker Desktop/host networking behavior. In some setups, port publishing can interact with host firewalls differently than assumed.
- When isolating multi-tenant or untrusted workloads, combine network policies/segmentation and runtime hardening; EXPOSE never blocks communication between containers that have network reachability.

## 11. Practice checklist and resource cleanup

### 11.1. Port verification checklist

| Step | How to check | Pass criterion |
| --- | --- | --- |
| 1. Image | `docker image inspect ...Config.ExposedPorts` | Know which ports/protocols the image declares |
| 2. Process | `docker logs` and in-container/network checks | App is running and listening on expected IP/port |
| 3. Internal network | `docker network inspect` and call from same-network container | Internal services connect where policy allows |
| 4. Host mapping | `docker port`, `NetworkSettings.Ports` | Host IP/port mapping exists if host access is required |
| 5. Host access | `curl http://127.0.0.1:8080/` | Expected application and response |
| 6. Security | Check bind addresses, firewall, and access rules | No accidental public exposure of internal services |

### 11.2. Clean up lab objects

After finishing the steps and confirming these are only objects **created by this exercise**, stop/remove containers and remove the network:

```bash
docker rm -f expose-lab-unpublished expose-lab-published expose-lab-auto
docker network rm expose-lab-net
docker image rm expose-lab:1
```

If any container was skipped during experiments, `docker rm` will say "No such container"; list only the containers you created. If you ran Docker Compose under a different project name, run `docker compose down` inside the project directory before removing the image. Never use `docker system prune` on a shared host to clean up this exercise.

## 12. Self-assessment questions

1. Why does `EXPOSE 8000` in a Dockerfile **not** allow a host browser to access `http://localhost:8000`?
2. Distinguish `EXPOSE 8000/tcp`, `-p 8080:8000`, and an HTTP server listening on `0.0.0.0:8000` inside a container.
3. If an image lacks EXPOSE, can you run `docker run -p 8080:8000 IMAGE`? What remaining condition is required for requests to succeed?
4. Why can two containers on the same user-defined bridge communicate via `web:8000` without publishing ports to the host?
5. What is the difference between `docker run -p` and `docker run -P`? Which is used when stable host ports are required?
6. An application binds `127.0.0.1:8000` inside a container. Why can host port mapping look valid while bridge connections still fail?
7. In Compose, why doesn't `expose` replace `ports` when host browsers need access?
8. What risk does `-p 8080:8000` introduce on a public server compared to `-p 127.0.0.1:8080:8000`?
9. If `docker ps` displays `8000/tcp`, can you conclude the port is published? What additional evidence is required?
10. Why does editing EXPOSE and rebuilding the image not automatically update port mappings of an existing container?

**Extension exercise:** Change the Dockerfile in section 4 to `EXPOSE 9000/tcp` **while keeping the server listening on port 8000**. Build a new image and test both `-p 127.0.0.1:8081:8000` and `-P`. Predict which approach reaches the HTTP server and which publishes the wrong port due to mismatched metadata. Explain using `docker port` and application logs.

## References

- [Dockerfile reference — EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): EXPOSE as metadata, TCP/UDP, and difference from publishing.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `-p`, `-P` / `--publish-all`, and `--expose`.
- [Docker CLI — docker container port](https://docs.docker.com/reference/cli/docker/container/port/): inspecting actually published ports.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `Config.ExposedPorts`, `NetworkSettings.Ports`.
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): exposing vs. publishing with network examples.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): internal networking and port publishing.
- [Docker Compose file reference — services](https://docs.docker.com/reference/compose-file/services/): `expose` and `ports` in Compose.
