# Enabling the Management Plugin and Verifying Node Readiness

> **Chapter:** Lab Environment  
> **Lab:** Enabling the Management Plugin and Verifying Node Readiness  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ; practicing exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and operations.

## 1. Objectives and Acceptance Criteria

By the end of this lab, you will be able to:

1. Enable the `rabbitmq_management` plugin on an installed RabbitMQ instance or launch a container with the plugin bundled.
2. Open the Management UI, log in with an authorized account, and distinguish the HTTP port from the AMQP port.
3. Verify the node is running, HTTP and AMQP listeners are active, no resource alarms exist, and query readiness via the HTTP API.
4. Interpret `200`, `401`, `403`, `503`, and connection errors; recognize when a node is not yet ready for Java/Spring AMQP clients to connect.
5. Record lab completion evidence and explain security considerations for multi-node deployments.

**Completion criteria:** you can access the Management UI over HTTP, inspect the AMQP listener, query the HTTP API with a valid account, and get `200 OK` from `ready-to-serve-clients`. Meanwhile, diagnostics report no resource alarms on the checked node. This prepares the environment for publisher/consumer labs.

## 2. What Does the Management Plugin Do—and Not Do?

`rabbitmq_management` is a plugin included in the RabbitMQ distribution that provides:

- **Management UI:** a web interface to view connections, channels, exchanges, queues, bindings, publish/deliver/ack rates, nodes, and alarms.
- **HTTP API:** authenticated endpoints for querying status, monitoring, administration, and certain resource operations.
- **Operational insights:** traffic charts, queue statistics, and node/cluster health—useful when practicing message routing, publisher confirms, retries, and dead-lettering.

The plugin **does not replace the RabbitMQ broker**. Java or Spring AMQP producers and consumers still exchange messages via AMQP over the broker's AMQP listener. Reaching the web UI does not guarantee workers can receive messages if the AMQP listener is broken or the node is under resource pressure.

| Component | Default Port | Protocol | Purpose |
|---|---:|---|---|
| Non-TLS AMQP | `5672` | AMQP 0-9-1 and AMQP versions enabled on the node | Java client and Spring AMQP sending/receiving messages |
| Management UI/HTTP API | `15672` | HTTP | Browser, `curl`, dashboard, API |
| AMQP over TLS | `5671` | AMQP over TLS | Secure client connections when configured |
| Management HTTPS | `15671` | HTTPS | UI/API over TLS when configured |
| Inter-node/CLI | Often `25672` and related ports | Erlang distribution | Cluster/CLI communication; never expose to the Internet |

Ports can be changed in configuration. These values are common defaults and do **not** guarantee those ports are open on your machine.

```mermaid
flowchart TB
    subgraph App["Client / Dev Machine"]
        U["Browser / curl"]
        C["Java / Spring AMQP"]
        D["rabbitmq-diagnostics"]
    end
    subgraph Node["RabbitMQ node"]
        HTTP["Management UI + HTTP API\n:15672"]
        AMQP["AMQP listener\n:5672"]
        B["Broker\nexchange / queue / binding"]
        HTTP --> B
        AMQP --> B
    end
    U -->|"HTTP + auth"| HTTP
    C -->|"AMQP + auth"| AMQP
    D -.->|"CLI to node"| B
```

## 3. Environment Preparation

You can use **either** of the two methods below: RabbitMQ installed directly on your OS, or a Docker container for the lab. Do not run both simultaneously if they will contend for the same `5672` and `15672` ports.

Before starting:

- Have a running RabbitMQ Server, or Docker Engine/Docker Desktop ready.
- Have permission to run `rabbitmq-plugins` and `rabbitmq-diagnostics` on the node or inside the container.
- Have a valid RabbitMQ account with a user tag permitting Management UI access (such as `management`, `monitoring`, or `administrator`).
- Have a browser and an HTTP client such as `curl` / `curl.exe`.
- Keep the lab environment exposing required ports only locally; never expose the management port publicly.

**Address assumption:** RabbitMQ is accessed from the same development machine via `127.0.0.1`. If using a VM, remote host, Docker bridge, or Kubernetes, adjust the address and port publishing/forwarding to match the actual network path.

### Option A — RabbitMQ Installed Natively

Open a terminal on the **machine running RabbitMQ**. On Linux/macOS with RabbitMQ CLI tools on `PATH`:

```bash
# 1. Verify the CLI can contact the node
rabbitmq-diagnostics -q ping

# 2. Verify the RabbitMQ application on the node is running
rabbitmq-diagnostics -q check_running

# 3. Enable the plugin while the node is running
rabbitmq-plugins enable rabbitmq_management

# 4. Verify the plugin is enabled
rabbitmq-plugins list -e

# 5. Check which ports the node is listening on
rabbitmq-diagnostics -s listeners
```

On Windows, the equivalent commands are `rabbitmq-diagnostics.bat` and `rabbitmq-plugins.bat`, typically located in RabbitMQ Server's `sbin` folder; run them from a terminal matching the permissions of the RabbitMQ process:

```powershell
rabbitmq-diagnostics.bat -q ping
rabbitmq-diagnostics.bat -q check_running
rabbitmq-plugins.bat enable rabbitmq_management
rabbitmq-plugins.bat list -e
rabbitmq-diagnostics.bat -s listeners
```

**Expected result:** the plugin list shows `rabbitmq_management` enabled, and the listener list includes an HTTP API entry on port `15672`, alongside the AMQP listener on `5672` if unchanged. Per RabbitMQ docs, enabling the plugin this way **does not require restarting the node**.

> If `rabbitmq-diagnostics ping` fails before enabling the plugin, fix the RabbitMQ node/CLI issue first. Enabling the web UI will not fix a stopped broker. If the CLI reports a mismatched node name or Erlang cookie, align the node name, OS account, and CLI environment with the running process; do not ignore the error and proceed.

### Option B — Using a Docker Image with the Management Plugin Built In

With Docker, the `-management` image variant already has the plugin installed/enabled. The command below starts **a dedicated lab node**. It uses demo account `lab-admin` and a local-only password; change the password if keeping the container longer than a practice session.

```bash
docker run -d --name rabbitmq-lab \
  -e RABBITMQ_DEFAULT_USER=lab-admin \
  -e RABBITMQ_DEFAULT_PASS=LabOnly_ChangeMe_2026 \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management
```

**Windows PowerShell:** use the single-line form to avoid mixing Bash and PowerShell line-continuation syntax.

```powershell
docker run -d --name rabbitmq-lab -e RABBITMQ_DEFAULT_USER=lab-admin -e RABBITMQ_DEFAULT_PASS=LabOnly_ChangeMe_2026 -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:4-management
```

Continue verifying **inside** the container:

```bash
docker ps --filter name=rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-plugins list -e
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q check_running
docker exec rabbitmq-lab rabbitmq-diagnostics -s listeners
```

If the image/tag is not yet cached locally, Docker will pull it. When reproducing environments across machines accurately, pin a **specific RabbitMQ version** instead of a major-branch tag.

**If a container already exists:** you can enable the plugin via `docker exec <container> rabbitmq-plugins enable rabbitmq_management`. However, if the container originally **did not publish port 15672 to the host**, enabling the plugin inside **will not automatically add a port mapping**. You must reconfigure/recreate the container or reach it over an allowed network/container while preserving any data you need to keep.

**Security note:** `RABBITMQ_DEFAULT_PASS` in the example command can appear in terminal history and container metadata; never supply secrets this way in real deployments. Use secrets and TLS suited to your environment.

## 4. Verifying the Management UI Works

Open on your development machine:

**http://127.0.0.1:15672/**

Sign in with a user permitted to access the Management UI. For a fresh container in Option B:

- User: `lab-admin`
- Password: `LabOnly_ChangeMe_2026` (demo password, local lab machine only)

For a native installation in Option A, use the **configured account**. The default `guest/guest` account (if present) is normally restricted to loopback connections. Do not unlock remote `guest` access; create a separate account with a strong password and least-privilege permissions.

### Areas to Inspect

| Where to Check in the UI | What to Look For | Meaning |
|---|---|---|
| **Overview** | Overall status, message rates, total connections/channels/queues, resource warnings | Shows the UI fetches metrics from the broker and flags visible anomalies |
| **Nodes** | Node presence, node name, version, RAM/disk, running status | Confirms you are observing the right node/cluster |
| **Connections / Channels** | Connected clients, channel states | Additional evidence after running Java/Spring AMQP tests |
| **Exchanges / Queues** | Lab topology and ready/unacknowledged counts | Preparation for upcoming routing, retry, and dead-letter labs |

**Avoid misinterpretation:** the web UI opening only proves the HTTP listener and account authentication; you still need to check the **RabbitMQ application status**, **AMQP listener**, and **health/readiness** in the next step.

## 5. Checking the Node with the RabbitMQ CLI

Run these commands on the target node (or prepend `docker exec rabbitmq-lab` when using a container). Minimal check suite:

```bash
# Does the node respond to the CLI?
rabbitmq-diagnostics -q ping

# Is the RabbitMQ application actually running?
rabbitmq-diagnostics -q check_running

# Are there no local memory/disk alarms?
rabbitmq-diagnostics -q check_local_alarms

# Is the broker listening for AMQP?
rabbitmq-diagnostics -q check_port_listener 5672

# Is the Management listener present?
rabbitmq-diagnostics -q check_port_listener 15672

# View all listeners and each port's purpose
rabbitmq-diagnostics -s listeners

# Extra details for troubleshooting when failures occur
rabbitmq-diagnostics status
```

On native Windows, replace the leading command with `rabbitmq-diagnostics.bat`.

**How to read results:** the `check_*` commands are CLI health checks; on success they exit with code `0`, and on failure they typically return a **non-zero exit code** along with error details. Because `-q` produces minimal or empty output, inspect the process exit code rather than relying solely on printed text.

```bash
rabbitmq-diagnostics -q check_running
echo "exit code: $?"
```

```powershell
rabbitmq-diagnostics.bat -q check_running
Write-Host "exit code: $LASTEXITCODE"
```

| Check | What PASS Indicates | What It Does Not Prove |
|---|---|---|
| `ping` | CLI can connect/talk to the target Erlang node | That the RabbitMQ app started or queues/AMQP work |
| `check_running` | The RabbitMQ application is running on the target node | That external AMQP ports are reachable |
| `check_local_alarms` | Node reports no local resource alarms | That every other node in the cluster is alarm-free |
| `check_port_listener 5672` | Node has a listener on port 5672 | That clients can reach it through firewalls/proxies and authenticate |
| `check_port_listener 15672` | Node has a listener on port 15672 | That UI/API permissions exist for a specific user |
| `listeners` | Shows which listeners are actually configured | That the node can handle the current processing load |

If your deployment uses custom ports, substitute the actual ports shown by `listeners` for `5672` and `15672`. You can also run `rabbitmq-diagnostics check_port_connectivity` to attempt TCP connections to the node's listeners, though this is **not** an AMQP handshake or application authentication check.

### In a Multi-Node Cluster

Each RabbitMQ node has its own running state, listeners, and alarms. Checking one node **does not prove the whole cluster is healthy**. Run diagnostics on every relevant node and use:

```bash
rabbitmqctl cluster_status
```

to view cluster members, running nodes, and overall cluster state. If using quorum queues, a single node's readiness does not guarantee queues have quorum and a leader serving traffic; inspect queue/quorum state when moving to cluster operations.

## 6. Checking via the HTTP API

Once the Management Plugin is active, the API defaults to `http://127.0.0.1:15672/api/`. Common endpoints **require authentication**, so receiving `401 Unauthorized` without credentials does not mean the plugin is broken.

### 6.1 Overview Endpoint

Using `curl` on Linux/macOS; this example prompts interactively for the password instead of embedding it in the command:

```bash
curl -i --user lab-admin http://127.0.0.1:15672/api/overview
```

In **Windows PowerShell**, call `curl.exe` to avoid PowerShell's `curl` alias:

```powershell
curl.exe -i --user lab-admin http://127.0.0.1:15672/api/overview
```

In Option A, replace `lab-admin` with a valid Management UI account. On success, the response includes **`HTTP/1.1 200 OK`** (or an equivalent status line) and JSON with broker overview information.

### 6.2 Readiness Endpoint: Node Ready to Serve Clients

```bash
curl -i --user lab-admin \
  http://127.0.0.1:15672/api/health/checks/ready-to-serve-clients
```

In PowerShell:

```powershell
curl.exe -i --user lab-admin http://127.0.0.1:15672/api/health/checks/ready-to-serve-clients
```

Interpretation:

- **`200 OK`:** the node has booted, is in service, has a suitable AMQP/AMQPS listener, and has not hit the AMQP connection limit checked by this readiness probe.
- **`503 Service Unavailable`:** the node failed at least one readiness condition above; inspect node state, AMQP listeners, connection limits, or whether the node is marked out of service.
- **`401 Unauthorized`:** HTTP credentials are wrong or missing.
- **`403 Forbidden`:** authenticated, but lacks permission for the API call.
- **TCP connection failed / timeout:** check the plugin, HTTP listener, Docker port mapping, address, firewall, proxy, and network path.

This endpoint **does not mean** all queues are healthy, all consumers are receiving messages, or a cluster holds quorum. Nor does it replace `check_local_alarms` or testing an actual AMQP connection from the application.

### 6.3 Distinguishing Liveness and Readiness

| Question | What to Check With | Operational Effect |
|---|---|---|
| Is the Erlang node responding? | `rabbitmq-diagnostics ping` | Control-plane reachability to the node |
| Is the RabbitMQ application running? | `rabbitmq-diagnostics check_running` | Application-layer liveness check |
| Is the node ready to serve AMQP clients? | `GET /api/health/checks/ready-to-serve-clients` | Readiness; do not route new traffic to a node returning 503 |
| Is the HTTP UI/API working? | `GET /api/overview` or UI access | Verifies the management plane specifically |
| Does the node have resource alarms? | `rabbitmq-diagnostics check_local_alarms` | Signals the broker may block publishers due to resource pressure |
| Can messages really be sent and received? | A real AMQP publish/consume test via Java or Spring AMQP | End-to-end verification, added after this lab |

**Do not use `/api/aliveness-test` as a readiness criterion:** this legacy endpoint is deprecated and in newer RabbitMQ versions does not perform a genuine health check.

## 7. Hands-On Exercises: Observing Failures and Recovery

### Experiment 1 — Separating HTTP and AMQP Ports

1. After opening the UI on `15672`, inspect `rabbitmq-diagnostics -s listeners`.
2. Confirm there is an `amqp` listener on `5672` and an `http` listener on `15672`.
3. Explain why pointing Java AMQP to `127.0.0.1:15672` is wrong and why opening `http://127.0.0.1:5672` in a browser does not display the UI.

**Expected result:** use `15672` for Management UI/API and `5672` for non-TLS AMQP (under default config).

### Experiment 2 — Omitting Credentials

Run:

```bash
curl -i http://127.0.0.1:15672/api/overview
```

Because the endpoint requires authentication, the response is `401 Unauthorized`. Repeat with a valid account and observe `200 OK`. This test only reads the API; do not modify queues or delete messages.

### Experiment 3 — Measuring Readiness

Run sequentially:

```bash
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_port_listener 5672
```

Then call `GET /api/health/checks/ready-to-serve-clients`. Record the HTTP status, timestamp, and checked node. If any check reports FAIL, trace the root cause before marking the lab complete.

### Experiment 4 — Recognizing Signals in the Management UI

On the **Overview** or **Nodes** page, check the number of running nodes, alarm state, connections, and queues. When no producer/consumer apps are running yet, seeing zero connections or message rates **is completely valid**; readiness does not require active message traffic.

> Do not intentionally trigger alarms by filling up disk space or exhausting RAM just to observe a 503. You can study the failure branches through the explanation tables and documentation without impacting your host environment.

## 8. Common Troubleshooting

| Symptom | Common Causes | How to Verify and Fix |
|---|---|---|
| `Connection refused` on `15672` | Plugin not enabled, listener not running, wrong host/port, or container didn't publish port. | Check `rabbitmq-plugins list -e`, `rabbitmq-diagnostics -s listeners`, `docker ps`, and `15672:15672` mapping. |
| UI login fails | Wrong username/password, user missing, or using `guest` remotely. | Check user list/access rules; use a dedicated account without disabling `guest` loopback limits. |
| HTTP API returns `403` | Missing management tag or insufficient permissions. | Check `rabbitmqctl list_users`, tags, and vhost permissions; grant only required permissions. |
| CLI `ping` fails while UI works | CLI targeting wrong node or mismatched Erlang cookie/OS account. | Align node name, CLI environment, and node permissions; use `docker exec` for containers. |
| `check_running` fails | RabbitMQ application not started or stopping. | Inspect `rabbitmq-diagnostics status` and RabbitMQ/container logs. |
| `check_local_alarms` fails | Memory or disk alarm is active. | Check free disk, memory watermark, backlog size, and load-limiting policies. |
| `ready-to-serve-clients` returns `503` | Node not in-service, no matching AMQP/AMQPS listener, or connection limit reached. | Verify `check_running`, `listeners`, connection limit config, and node drain/maintenance state. |
| UI works, but Java/Spring AMQP fails | AMQP port unpublished, wrong TLS/hostname/vhost/credentials, or connection limit. | Check from app's network location, use `5672`/`5671`, verify auth and vhost permissions. |
| UI unreachable from another machine | Firewall, reverse proxy, DNS, or bind interface mismatch. | Check network path; if remote access is genuinely needed, use HTTPS/VPN and IP restrictions. |
| Multi-node cluster shows only one node | Connected to wrong broker/node or cluster membership issue. | Check `rabbitmqctl cluster_status` and each node's status; check management plugin on the entry point. |

### Docker-Specific Notes

- `127.0.0.1` **inside a container** is the container's loopback, distinct from `127.0.0.1` on the host. Thus checks from the host and inside the container have two different network viewpoints.
- Running `docker exec rabbitmq-lab ...` executes the CLI directly inside the node/container, usually avoiding host-side node discovery issues.
- `docker logs rabbitmq-lab` is essential when RabbitMQ fails to start; `docker ps -a` shows whether the container exited or is running.
- Never delete a container or volume holding important lab data just to troubleshoot a port error; verify port mappings first.

## 9. Lab Acceptance Checklist

Fill in actual observed results; never mark `PASS` without running the command:

| Item | Evidence to Capture / Record | Result |
|---|---|---|
| Management Plugin | `rabbitmq-plugins list -e` includes `rabbitmq_management` | PASS / FAIL |
| HTTP Listener | `listeners` includes HTTP API on actual port (usually `15672`) | PASS / FAIL |
| AMQP Listener | `listeners` includes matching AMQP/AMQPS (usually `5672`) | PASS / FAIL |
| Node running | `check_running` exit code 0 | PASS / FAIL |
| No local alarms | `check_local_alarms` exit code 0 | PASS / FAIL |
| UI login | Browser displays Overview/Nodes with valid account | PASS / FAIL |
| Overview API | `GET /api/overview` returns 200 with valid credentials | PASS / FAIL |
| Readiness API | `GET /api/health/checks/ready-to-serve-clients` returns 200 | PASS / FAIL |
| Reference metadata | Node name, host, AMQP/HTTP ports, check timestamp | Recorded / Not recorded |

**Short report template:**

```text
Check date:
Environment: Native / Docker
Node name:
RabbitMQ version:
Management port:
AMQP port:
Management plugin enabled: PASS / FAIL
check_running: PASS / FAIL
check_local_alarms: PASS / FAIL
GET /api/overview: HTTP ...
GET /api/health/checks/ready-to-serve-clients: HTTP ...
Conclusion: READY / NOT READY
Notes:
```

To conclude **READY** within this lab, every technical item on the checklist must pass—especially `check_running`, the AMQP listener, `check_local_alarms`, and HTTP readiness returning 200. Any failed check must be explained clearly rather than glossed over as a success.

## 10. Review Questions

1. Why can the UI open on `15672` while a Java client still fails to connect to the broker?
2. How do `rabbitmq-diagnostics ping` and `check_running` answer two different questions?
3. When the readiness endpoint returns `503`, which three groups of conditions should you check first?
4. Does a single cluster node returning `200` prove every quorum queue on other nodes is ready?
5. Why shouldn't you use `guest` for remote login or expose the HTTP Management UI to the Internet?
6. If you enabled the plugin inside a container yet the host still cannot open `15672`, which Docker step should you inspect?
7. When there are no consumers and all queues are empty, can the node still be considered ready? Explain.

**Answer hints:** (1) Two different listeners and two different protocols. (2) Erlang node responsiveness differs from the RabbitMQ application running. (3) In-service state, AMQP/AMQPS listener, connection limit. (4) No, check individual nodes and quorum/queue health. (5) Default credentials and administrative surface need protection. (6) Port publishing / bind IP. (7) Yes, readiness verifies capacity to serve clients, not the presence of backlog or consumers.

## 11. Official Documentation

- [RabbitMQ Management Plugin](https://www.rabbitmq.com/docs/management) — enabling the plugin, UI, HTTP listener, permissions, and TLS.
- [RabbitMQ HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference) — `/api/overview` and health/readiness endpoints.
- [Monitoring](https://www.rabbitmq.com/docs/monitoring) — distinguishing status checks, metrics, and readiness layers.
- [rabbitmq-diagnostics manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8) — `ping`, `check_running`, `check_local_alarms`, `listeners`, and port checks.
- [Authentication and Access Control](https://www.rabbitmq.com/docs/access-control) — users, vhost permissions, tags, and `guest` restrictions.
- [Networking](https://www.rabbitmq.com/docs/networking) — listener types and network ports.

> **Connection to the next lesson:** once the broker is confirmed ready, use the verified AMQP endpoint to configure `ConnectionFactory` in the Java client or Spring AMQP, then test sending/receiving messages and observe queues, consumers, publish rates, and unacknowledged messages in the Management UI. This separates **RabbitMQ environment** issues from **routing and business processing** bugs.
