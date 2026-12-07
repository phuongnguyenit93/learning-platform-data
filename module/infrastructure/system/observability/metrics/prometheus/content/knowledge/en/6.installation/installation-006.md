# Distinguishing Host Networking, Container Networking, and Localhost Addresses

You open Prometheus at `http://localhost:9090` on your laptop, yet on **Status → Targets**, a target `localhost:9100` reports **DOWN**. Meanwhile, an exporter on the very same laptop returns metrics when running `curl http://localhost:9100/metrics`. Is the configuration wrong? Possibly **not the port**, but the **network context**: your browser runs on the host, while Prometheus runs inside a separate container.

In the **Installation** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson helps determine which address to use for scraping depending on where Prometheus, exporters, and applications are deployed. This is foundational for operating time-series collection, service discovery, relabeling, checking `up`, configuring recording/alerting rules, storing TSDB, and connecting Grafana. Misunderstanding networking leaves even valid PromQL queries returning empty results because **Prometheus has not collected any samples**.

After this lesson, you will be able to:

- Explain why `localhost` or `127.0.0.1` refers to the **caller process's network environment**, not automatically the user's computer.
- Distinguish between **host network**, **container bridge network**, **internal ports**, and **published ports**.
- Write correct scrape targets when Prometheus runs **on the host**, **in Docker Compose**, or needs to reach a **host exporter from a container**.
- Diagnose DNS errors, connection refused, timeouts, HTTP status codes, `/metrics` paths, and configuration mistakes using a repeatable workflow.
- Minimize unnecessary port exposure and choose appropriate network architectures for real deployments.

## 1. Rule Number One: Addresses Are Resolved From Where the Connection Originates

In the pull model, the **Prometheus Server actively sends HTTP requests to targets**. Given:

~~~yaml
scrape_configs:
  - job_name: example
    static_configs:
      - targets: ["localhost:9100"]
~~~

Prometheus interprets this as: "From the **network environment where the Prometheus process is running**, connect to TCP port 9100 on loopback." The config does not mean "the machine of whoever is viewing the dashboard".

Core concepts:

| Term | Operational Meaning | Example |
|---|---|---|
| **Host** | Operating system running Docker Engine or applications directly; with Docker Desktop, networking also passes through a VM/backend layer | Windows/macOS laptop, Linux VM |
| **Container** | Isolated process; in standard bridge mode, it lives in its own network namespace | `prometheus` container, `exporter` container |
| **Network namespace** | Isolated scope for network interfaces, IPs, routes, and loopback | Each bridge container has its own `lo` |
| **`localhost`** | Hostname resolving to the **caller's** loopback address | `127.0.0.1` (IPv4), `::1` (IPv6) |
| **Container port** | Port an application listens on **inside** the container | `9090` for Prometheus |
| **Host port** | Port on the host forwarded by Docker to a container port when published | `19090:9090` |
| **Service name** | Internal DNS name of a service within a Docker Compose network | `blackbox:9115` |
| **Scrape target** | Endpoint address Prometheus itself must connect to for collecting samples | `api:8080`, `node-a:9100` |

A single machine can simultaneously have multiple loopbacks: host loopback, container A loopback, container B loopback, and loopback inside a VM. They commonly display as `127.0.0.1`, **yet they are not the same destination**.

### Connection Flow Illustration

~~~mermaid
flowchart LR
    B["Browser on host"] -->|"localhost:9090<br/>published port"| H["Docker host / port mapping"]
    H -->|"9090"| P["Prometheus container<br/>127.0.0.1 = Prometheus itself"]
    P -->|"blackbox:9115<br/>Compose network"| E["Blackbox exporter container<br/>127.0.0.1 = exporter itself"]
    P -.->|"localhost:9115 ❌<br/>loops back to Prometheus itself"| P
~~~

In the diagram:

- **Host browser → `localhost:9090`** works because the Prometheus container **published port 9090 to the host**.
- **Prometheus container → `blackbox:9115`** works when both services share a Compose network and the exporter listens on port 9115.
- **Prometheus container → `localhost:9115`** usually fails because it looks for port 9115 **inside the Prometheus container**, not on the exporter.

## 2. Address Selection Table by Prometheus and Exporter Location

Suppose an exporter serves HTTP `/metrics` on **internal port 9100**. The target address varies by topology:

| Where Prometheus Runs | Where Exporter Runs | Typical Target | Condition |
|---|---|---|---|
| Process directly on host A | Process on the same host A | `localhost:9100` | Exporter listens on loopback or appropriate host address |
| `prometheus` container in Compose | `node-exporter` container on same Compose network | `node-exporter:9100` | Service DNS name and in-container port |
| Host A | Exporter container on host A | `localhost:19100` | Published `127.0.0.1:19100:9100` |
| Prometheus container | Exporter process on host | `host.docker.internal:9100` | Docker Desktop or appropriate `host-gateway` config; host service must be reachable |
| Host A | Exporter on host B | `10.0.2.30:9100` or internal DNS | Network, firewall, listener, and routing permit access |
| Prometheus container on host A | Exporter container on **another Docker network** | Name/IP routed over shared network | Both containers have connectivity; service DNS applies only within appropriate networks |
| Container using `network_mode: host` on Linux | Exporter directly on the same Linux host | `localhost:9100` | Container shares host network namespace; standard bridge rules do not apply |

These are **architectural patterns**, not guarantees that every address works across all Docker Engines, OSes, or security policies. Always test actual network connectivity from **Prometheus**.

## 3. Three Familiar Addresses Commonly Misused

### `localhost`, `127.0.0.1`, and `::1`

The first two usually resolve to IPv4 loopback; `::1` is IPv6 loopback. They serve processes only within the same network scope. DNS `localhost` can resolve to both IPv4 and IPv6; if an app binds only IPv4 while the caller prefers IPv6, verify resolution and listener behavior.

When Prometheus runs in Docker Compose, the right self-scrape configuration is:

~~~yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Self-scrape** works because Prometheus itself serves `/metrics` in the same container and namespace as the scraper process. However, changing this target to another exporter container while keeping `localhost` will fail.

### `0.0.0.0`: A Bind Address, Not a Target Destination

`0.0.0.0:9100` in **listen/bind** configuration means the service accepts connections on applicable IPv4 interfaces in its environment. It does not mean "the host's real IP address" and is **not a reliable choice to put in `targets`**.

Illustrative contrast:

~~~text
Exporter listen: 0.0.0.0:9100
Prometheus scrape: node-exporter:9100       # Same Compose network
Prometheus scrape: 10.0.2.30:9100          # A remote host
~~~

Binding all interfaces can expose a service to more sources than intended. Never switch an exporter from `127.0.0.1` to `0.0.0.0` in production without proper firewalls, network restrictions, and authentication.

### Compose Service Names: More Stable Than Container IPs

On the default Compose network, a service named `blackbox` is usually reachable as `blackbox:9115`. When Docker recreates a container, its internal IP may change while the service name remains stable. Do not configure scrape targets with ephemeral bridge IPs like `172.18.0.5:9115` unless you actively manage IP assignment.

The name `blackbox` is resolved by Docker's network DNS **inside containers on the same network**. The host OS normally **does not resolve** that internal DNS name automatically; `curl http://blackbox:9115` on the host may fail even while Prometheus inside Compose scrapes normally.

## 4. Internal Ports, `ports`, `expose`, and Request Routing

Consider Docker Compose:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "127.0.0.1:19090:9090"
~~~

The <code>HOST_IP:HOST_PORT:CONTAINER_PORT</code> syntax in this example means:

| Component | Value | Meaning |
|---|---|---|
| Host IP | `127.0.0.1` | Publishes only on host loopback (where supported) |
| Host port | `19090` | Port browsers/tools on the host connect to |
| Container port | `9090` | Port Prometheus actually listens on inside the container |

Thus, on the host you open **`http://localhost:19090`**, not `localhost:9090`. Yet Prometheus **inside the container** still self-scrapes **`localhost:9090`**. Do not change self-scrape to `localhost:19090`: that is the host-published port, not Prometheus's internal port.

**`ports` and `expose` differ:**

- `ports`: tells Docker to **publish** a container port to the host, optionally specifying a bind IP to restrict scope.
- `expose`: documents ports used internally by the service; **does not publish ports to the host**.
- Containers on the same user-defined network **can connect to any port an app is listening on** even without `expose` or `ports` in Compose. `expose` is neither a firewall nor a listener creator.

If Prometheus needs to read an exporter container on the same network, you typically **do not need to publish the exporter port to the host**. Just have the exporter listen on the container network interface (e.g., `0.0.0.0:9115`) and configure Prometheus to scrape `blackbox:9115`.

If you declare `ports: ["9090:9090"]` without a host IP, Docker commonly publishes on **all host interfaces**. For Prometheus UI or exporters containing operational metadata, this can widen the attack surface. In local labs on a personal machine, `127.0.0.1:9090:9090` works well; in shared environments, place behind reverse proxies, TLS, authentication, and network policies.

## 5. Docker Compose Lab: Prometheus Scraping Itself and an Exporter Container

The example below uses two services: Prometheus and **blackbox exporter**. We scrape the exporter's own `/metrics` endpoint to demonstrate connectivity; we **do not configure probes** against external websites yet.

**Lab directory structure:**

~~~text
prometheus-network-lab/
├── compose.yaml
└── prometheus.yml
~~~

### 5.1. `compose.yaml` File

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    restart: unless-stopped

  blackbox:
    image: prom/blackbox-exporter:latest
    restart: unless-stopped

volumes:
  prometheus_data:
~~~

With default Compose behavior, both services are attached to a **project-specific bridge network** with internal DNS by service name. Service `blackbox` **does not need `ports`**, because only Prometheus on the same network accesses it.

The lab uses `:latest` to simplify syntax. For production, **pin a tested image version or digest**, track config changes across upgrades, and manage TSDB volume backups/retention.

### 5.2. `prometheus.yml` File

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: blackbox-exporter
    static_configs:
      - targets: ["blackbox:9115"]
~~~

Why are these two targets different?

- `localhost:9090` reaches the **Prometheus process itself inside the current container**.
- `blackbox:9115` reaches the **blackbox container** via Compose network DNS and the port the exporter listens on.

### 5.3. Running and Verifying

In the folder containing both files:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
~~~

On the host, open `http://localhost:9090/targets` to inspect target state, or open the Prometheus UI and select **Status → Targets**. Once both containers are running on the same network and services are ready, expect:

~~~promql
up{job="prometheus"}
up{job="blackbox-exporter"}
~~~

Both should return **1** if recent scrapes succeeded. Immediately at startup, the exporter may not yet be ready; inspect target status and specific error messages before drawing conclusions. `up=1` on `blackbox-exporter` here confirms only that the **exporter's `/metrics` endpoint was scraped**, not that an HTTP probe to any arbitrary website succeeded; blackbox probes separately produce `probe_success` when configured.

**Predicted path table in the lab:**

| Command / Address | Run From Where? | Expected Outcome |
|---|---|---|
| Browser `http://localhost:9090` | Host | Opens Prometheus UI thanks to loopback `9090:9090` publish |
| Target `localhost:9090` | Prometheus container | Self-scrape succeeds |
| Target `blackbox:9115` | Prometheus container | Scrapes blackbox exporter over Compose network |
| Target `localhost:9115` | Prometheus container | Wrong destination: searches port 9115 inside Prometheus container |
| `http://localhost:9115/metrics` | Host | Usually unreachable because blackbox **did not publish** port 9115 |
| `http://blackbox:9115/metrics` | Host | Compose DNS names are not resolved on the host by default |

When the lab is finished, run `docker compose down` to stop containers and networks. Omit `-v` if you want to keep the Prometheus volume; `docker compose down -v` deletes Compose-managed named volumes and wipes the lab's TSDB data.

## 6. Case A: Prometheus on Host, Exporter in Docker

Suppose Prometheus runs via binary directly on the host, while the exporter runs in a container listening on port 9115. Because Prometheus is not inside the Compose network, `blackbox` normally does not exist in host DNS. A common lab solution is to **publish the exporter port**:

~~~yaml
services:
  blackbox:
    image: prom/blackbox-exporter:latest
    ports:
      - "127.0.0.1:19115:9115"
~~~

Then Prometheus running on the same host can use:

~~~yaml
scrape_configs:
  - job_name: local-blackbox
    static_configs:
      - targets: ["localhost:19115"]
~~~

Note **19115 is the host port**, while **9115 is the container port**. A Prometheus running on a different server **cannot** use `localhost:19115` to reach this host: its `localhost` is that other server. Cross-host scraping requires a network address reachable by Prometheus, plus matching port and firewall policies.

On some Linux setups, the host can reach a container's bridge IP directly, though that IP is ephemeral and Docker Desktop uses a different topology. Therefore, prefer controlled port publishing or managed networking/service discovery rather than putting temporary bridge IPs in production configs.

## 7. Case B: Prometheus Container Needs to Scrape a Host Exporter

This is the most common source of confusion:

~~~text
On HOST:                 curl http://localhost:9100/metrics   -> succeeds
In Prometheus container: target localhost:9100                -> UP = 0
~~~

Both lines can be true simultaneously. Reason: in the second line, `localhost` points to the **Prometheus container**, not the host machine.

### 7.1. Docker Desktop (Windows/macOS) and the Internal Host Name

Docker Desktop provides a special DNS name `host.docker.internal` so containers can reach **services running on the host**. Update the target to:

~~~yaml
scrape_configs:
  - job_name: host-exporter
    static_configs:
      - targets: ["host.docker.internal:9100"]
~~~

For this to work, the host process must actually listen on port 9100 and be **reachable via the container → host network path**. If the service binds only to host loopback (`127.0.0.1`), depending on the OS and network backend, access via the host-gateway address may not work. Check the actual listener, firewall rules, and interface bindings; **do not blindly switch to `0.0.0.0` without security review**.

`host.docker.internal` in this context is a **name referring to the host from a container**, not another container's name, not synonymous with `localhost`, and not a public DNS name.

### 7.2. Docker Engine on Linux and `host-gateway`

On Linux Docker Engine, `host.docker.internal` may **not be configured by default**. When needed, map it using the special value `host-gateway`:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"
~~~

`prometheus.yml` can keep target `host.docker.internal:9100`. `extra_hosts` resolves the name to Docker's appropriate gateway IP; it **does not configure the exporter listener, open firewalls, or forward ports**. Ensure your Docker Engine version supports `host-gateway`, and test connectivity from a container on the actual network.

### 7.3. When Should You Move the Exporter Into the Same Compose?

If the exporter monitors a containerized service in the same project, the most reliable pattern is usually **putting the exporter and Prometheus on the same Compose network and scraping by service name**, rather than routing out through host ports and `host.docker.internal`. The path is shorter, avoids publishing ports solely for scraping, and is less platform-dependent.

Conversely, if the exporter truly observes the **host OS** (such as a host OS exporter), consider running the exporter natively on the host or configuring the container with the required host resource access. Successfully scraping an exporter container **does not prove the exporter is measuring host resources**, since resource namespaces can be isolated.

## 8. Containers on Two Different Networks: Why Can't Service Names Be Found?

A default Compose network belongs to one project. Two separate projects usually get two distinct bridge networks; a service name from project A does not resolve by default from a container in project B.

Example:

~~~text
network monitoring_default:  prometheus
network application_default: app, exporter

Prometheus -> exporter:9100    # no shared network path, likely fails
~~~

Deliberate solutions:

1. Attach Prometheus and the exporter to a **shared user-defined network** declared as external by the projects (managed as an infrastructure resource).
2. Use a published and routable internal access endpoint governed by appropriate policies.
3. In larger orchestration environments, use **service discovery** or stable internal networking rather than ephemeral container names/IPs.

Do not attach every container to a single flat bridge just to work around DNS errors; doing so can erode isolation boundaries between systems. The goal is to **connect only the components that need to communicate**.

If two containers already share a network yet still fail to connect, verify whether the exporter binds `127.0.0.1` **inside the exporter container itself**. A server listening only on container loopback serves requests from inside that container, but **rejects connections arriving over Prometheus's container network IP**.

## 9. `network_mode: host` and the Localhost Rule Exception

In standard bridge mode, a container has its own network namespace. With **host networking on Linux**, the container shares the host's network namespace. Consequently, `localhost` inside the container can reach services listening on host loopback, since the bridge network boundary is gone.

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    network_mode: host
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
~~~

Important notes:

- Do not declare `ports` when using `network_mode: host`; port publishing does not apply and Compose may report an invalid configuration.
- Compose bridge service-name DNS no longer works the same as in default mode. Switching to host mode **can fix a localhost target while breaking targets relying on service names**.
- Host networking increases exposure to the host's network stack; use only for specific requirements, never as a blanket fix for scrape errors.
- Docker Desktop supports host networking in certain versions/modes, though capabilities and limits differ from Linux host networking. Check your Docker Desktop version and current settings before applying; never assume identical behavior across OSes.

## 10. Kubernetes: A Key Difference in Loopback Scope

Docker Compose is not the only model. In Kubernetes, **containers in the same Pod share a network namespace**, so they can reach each other via `localhost:<port>` if the other container listens on that port inside the same Pod. However:

- Containers in **two different Pods** have separate loopbacks; `localhost` never reaches another Pod.
- To reach an application in another Pod, use Pod IP (ephemeral) or normally **Kubernetes Service DNS** and the designed Service port.
- A Prometheus running in a Pod cannot by default scrape an exporter on the **host node** via `localhost`; `hostNetwork` or node-level connectivity must be explicitly designed.

For example, if Prometheus and an app run in separate Pods in namespace `observability`, the target might look like `api.observability.svc.cluster.local:8080` when Service `api` exists and exposes that port. This name resolves inside Kubernetes DNS, **not as a default DNS name on a laptop**.

The consistent rule across both Docker and Kubernetes remains: **identify the network namespace and DNS of the connection originator before choosing a target**.

## 11. Isolating Scrape Failures Layer by Layer

When Prometheus fails to collect metrics, avoid immediately tweaking PromQL or increasing `scrape_interval`. Inspect from the network up to the application:

~~~mermaid
flowchart TD
    A["Target DOWN or No data"] --> B{"Target present in<br/>Status → Targets?"}
    B -->|"No"| C["Check static_configs,<br/>discovery, relabeling"]
    B -->|"Yes"| D{"Hostname resolves<br/>from Prometheus?"}
    D -->|"No"| E["Check DNS, Compose network,<br/>service name"]
    D -->|"Yes"| F{"TCP connects to<br/>the right port?"}
    F -->|"No"| G["Check listener, bind,<br/>publish, firewall, routes"]
    F -->|"Yes"| H{"HTTP /metrics and<br/>valid payload?"}
    H -->|"No"| I["Check path, scheme,<br/>TLS, auth, response"]
    H -->|"Yes"| J["Inspect specific scrape error,<br/>labels, metric relabeling"]
~~~

### 11.1. Starting from Prometheus UI and PromQL

On **Status → Targets** (or `/targets`), inspect:

- **Endpoint:** hostname, port, scheme, and metrics path Prometheus actually uses.
- **State:** whether the target is UP or DOWN.
- **Last scrape / Last error:** timestamp of the last attempt and exact error message.
- **Labels:** post-relabeling labels to see if job, instance, or environment was mislabeled.

In the expression browser:

~~~promql
# Target still configured, yet the most recent scrape failed.
up{job="blackbox-exporter"} == 0

# Scrape succeeded.
up{job="blackbox-exporter"} == 1

# No current up series exists for the job (job has no targets,
# target was dropped by discovery, or up series went stale).
absent(up{job="blackbox-exporter"})

# Scrape duration in seconds.
scrape_duration_seconds{job="blackbox-exporter"}

# Samples read before metric relabeling.
scrape_samples_scraped{job="blackbox-exporter"}
~~~

**`up=0` is not the same as missing `up`.** When a target remains in the scrape pool yet HTTP/DNS/TCP/scrape fails, Prometheus typically records `up=0`. When a target is dropped by discovery or never configured, `up` may **not exist**. A "No data" dashboard is not proof of a network error; a query might also filter wrong labels, a rule might return no series, or metrics might be dropped before ingestion.

### 11.2. Grouping Error Messages

| Target Symptom | Common Cause | Where to Check |
|---|---|---|
| `lookup blackbox ... no such host` | Service DNS name absent in current namespace/network | Are both services on the same network? Is the service name exact? |
| `connect: connection refused` | IP reachable, yet no listener on port or connection rejected | Right container/host port? Is app bound to the right interface? |
| `context deadline exceeded` / timeout | Network policy, firewall, routing, hung or overloaded exporter | Check TCP connectivity, latency, `scrape_timeout`, exporter load |
| `server returned HTTP status 404` | HTTP reached server, yet wrong `metrics_path` | Check `/metrics` or the exporter's actual path |
| `401` / `403` | Endpoint requires authentication/authorization | Configure securely managed scrape authentication |
| TLS handshake / certificate error | Wrong `scheme`, certificate, or server name | Check HTTPS, CA, SAN, server name |
| `unsupported Content-Type` / parse error | Payload is invalid metrics format or undeclared format | Inspect response body, exporter, and Prometheus version |
| `up=1` yet expected metric missing | Exporter didn't emit metric or metric relabeling dropped samples | Check `/metrics` directly, metric labels, and `metric_relabel_configs` |

Categorizing errors helps prevent a dangerous habit: opening all ports or disabling TLS whenever `up=0`. Fix the **exact failing layer** and leave unrelated security controls intact.

## 12. Verifying Addresses with the Right Tools

### 12.1. From the Host

These commands inspect published ports, running containers, and Prometheus logs:

~~~bash
docker compose ps
docker compose port prometheus 9090
docker compose logs --tail=100 prometheus
docker network ls
~~~

On Windows PowerShell, `curl` may be an alias for another cmdlet; use `curl.exe` when you need the actual curl binary:

~~~powershell
curl.exe -v http://localhost:9090/-/ready
curl.exe -v http://localhost:9090/metrics
~~~

Both commands run **on the host** and test the published Prometheus port. `/-/ready` returns readiness status; `/metrics` returns Prometheus's own metrics. They **do not directly test** whether Prometheus inside its container can reach another exporter.

### 12.2. From the Same Container Network as Prometheus

When you need to verify whether the Prometheus container can reach an exporter, test **from the same network namespace or at least the same Docker network**. Minimal Prometheus images often lack `curl` or a shell for debugging. You can run an ephemeral utility container on the **corresponding Compose network**:

~~~bash
# Replace <project>_default with the actual network name from "docker network ls".
docker run --rm --network <project>_default curlimages/curl:latest \
  -v http://blackbox:9115/metrics
~~~

This illustrates a Docker Compose network using the default project naming; `<project>_default` **must be replaced with the actual network name**, not pasted literally. A debug container on the same network approximates DNS and connectivity for Prometheus, though results can differ if Prometheus uses proxy settings, a different `network_mode`, or special network policies. For maximum fidelity, test from the Prometheus process's **own network namespace** using an authorized debugging tool.

To see which containers are attached to a network:

~~~bash
docker network inspect <actual-network-name>
~~~

Do not rely on IPs returned by `docker network inspect` as long-term target addresses: container IPs can change on every recreate.

### 12.3. Checking Listeners Before Editing `targets`

When seeing connection refused, verify the exporter's **bind address** and **actual listening port**. For example on Linux:

~~~bash
ss -lnt
~~~

Compare listeners like `127.0.0.1:9100` versus `0.0.0.0:9100` or a specific network IP. The command displays listening sockets in the namespace where it runs; if run inside a different container, its output does not represent the host or exporter container.

## 13. Security and Performance When Designing Scrape Networks

Prometheus can gather sensitive infrastructure details through metrics endpoints. A "reachable" network topology is not automatically a **secure** network topology.

- **Publish Prometheus UI only when needed:** in labs you can bind host `127.0.0.1:9090:9090`; production should use internal networks, authentication, TLS/reverse proxies, or equivalent safeguards.
- **Do not publish exporters solely for Prometheus to read:** if both share a container network, use service names and container ports to keep the attack surface small.
- **Restrict access from Prometheus to targets:** open only ports/subnets required for scraping; review firewalls, security groups, and network policies.
- **Do not treat `0.0.0.0` as the default:** bind all interfaces only after understanding which clients need access and applying proper controls.
- **Never place tokens, passwords, or credentials in metric labels:** labels are stored in TSDB and can appear in dashboards and remote receivers.
- **Keep target names stable:** prefer DNS/service discovery over ephemeral container IPs to minimize post-rollout breakages.
- **Never fix network failures by raising `scrape_timeout` indefinitely:** too many long-timing-out targets increase scrape overhead and blur network failures vs. overloaded exporters.

Scrape networking also affects the **`instance` label**. By default, Prometheus uses the post-relabel target address as `instance`. Changing `localhost:9100` to `host.docker.internal:9100` creates a different series identity, even for the same exporter. Keep this in mind for historical charts, recording rules, alerting rules, and cardinality: changing target names alters series identity unless `instance` is explicitly controlled.

## 14. Lab Exercise: Comparing Three Scenarios

### Scenario 1 — Prometheus and Exporter Both in Containers

Using the Compose lab in Section 5, verify:

1. Browser on the host accesses `http://localhost:9090`.
2. Target `localhost:9090` has `up=1` for Prometheus self-scrape.
3. Target `blackbox:9115` has `up=1` over Compose DNS.
4. Temporarily change the blackbox target to `localhost:9115` in the **lab** file and reload config using a validated workflow. Observe `up=0` and the connection error since Prometheus has no listener on port 9115. Restore `blackbox:9115` and verify recovery.

**Lesson:** both strings may use `localhost`, yet only the self-scrape target is valid.

### Scenario 2 — Prometheus on Host, Exporter in Container

Run Prometheus directly on the host with the exporter published at `127.0.0.1:19115:9115`. The sensible target is `localhost:19115`. Try entering `blackbox:9115`: if the host lacks DNS for Compose names, Prometheus fails to resolve it. Try `localhost:9115`: the host hits port 9115, **not** the published port 19115.

**Lesson:** when crossing from host into a container via port publishing, use the **host port** and host address.

### Scenario 3 — Prometheus in Container, Exporter on Host

Keep a native exporter running on the host on port 9100. Compare:

1. `curl http://localhost:9100/metrics` on the **host**.
2. Target `localhost:9100` in the **Prometheus container**.
3. Target `host.docker.internal:9100` after configuring Docker appropriately and ensuring the listener permits connections.

If (1) succeeds while (2) fails, that is expected bridge-networking behavior, not proof Prometheus is broken. If (3) still fails, check DNS resolution, network path, listener, firewall, and Docker Desktop/Linux differences before making further changes.

### Self-Check Questions

1. **Prometheus runs in container A, exporter runs in container B in the same Compose project. What should the target be?** B's service name with its container port, e.g., `blackbox:9115`, not `localhost:9115`.
2. **Host publishes `127.0.0.1:19090:9090`. Which port does a browser on the host open?** `19090`; Prometheus self-scraping inside the container still uses port `9090`.
3. **Exporter has `expose: ["9100"]` without `ports`. Can the host definitely curl `localhost:9100`?** No; `expose` does not publish ports.
4. **Does `up=0` definitely mean "the service does not exist"?** No; the target is still configured, yet the scrape failed. Check Last Error.
5. **Where does `0.0.0.0:9100` belong?** Normally as a **listen** address, not a scrape target.
6. **In Kubernetes, can two containers in the same Pod talk over `localhost`?** Yes, because they share a network namespace and the app listens on that port. Two different Pods cannot.
7. **Why shouldn't you pin a container's bridge IP in `targets`?** IPs can change on recreate, whereas service names/discovery are stable.
8. **Should you enable `network_mode: host` to fix any connection refused error?** No; it alters the network namespace, DNS behavior, and exposure scope—use only for specific needs.

## 15. Official References

- [Prometheus – Installation](https://prometheus.io/docs/prometheus/latest/installation/): running Prometheus via Docker, configuration, and TSDB volumes.
- [Prometheus – Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): self-scrape `localhost:9090` config and checking `/metrics`.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, targets, relabeling, timeouts, and HTTP/TLS.
- [Docker – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default networks, service-name DNS, host ports, and container ports.
- [Docker Desktop – Networking how-tos](https://docs.docker.com/desktop/features/networking/networking-how-tos/): connecting from containers to the host via `host.docker.internal`.
- [Docker – Compose network_mode](https://docs.docker.com/compose/how-tos/networking/#change-the-network-mode): differences between bridge and host networking.
- [Docker – Host network driver](https://docs.docker.com/engine/network/drivers/host/): capabilities and limitations of host networking.

**Concluding principle:** When configuring a scrape target, do not start by asking "what URL can my machine open?". Ask **"which network namespace is the Prometheus process running in, which DNS does it use, and which port must it traverse to reach the exporter?"**. That answer determines whether to use `localhost`, a Compose service name, a host-gateway address, or a remote host's DNS/IP. Once connectivity is right, label design, PromQL, recording/alerting rules, and Grafana have real data to operate on.
