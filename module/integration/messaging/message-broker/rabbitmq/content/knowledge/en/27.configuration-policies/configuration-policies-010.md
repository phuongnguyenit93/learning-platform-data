# Managing Plugins and Verifying Features Are Truly Enabled

## 1. Scenario: Plugin Enabled, Yet the Feature Still Does Not Work

A development team wants to inspect RabbitMQ using the Management UI, collect metrics via Prometheus, and try RabbitMQ Streams. They see `rabbitmq_management`, `rabbitmq_prometheus`, and `rabbitmq_stream` in the plugin list and assume everything is active. Yet the app still cannot reach the management API, Prometheus cannot scrape metrics, and the Stream client gets connection errors.

The issue is that **a plugin existing on disk**, **being marked enabled**, **running inside the node**, and **the feature being usable by clients** are **distinct states**. A plugin may not be enabled; enabled in config without a node restart; running while its listener binds the wrong address; or listening while blocked by firewalls, TLS, permissions, or client configuration.

This lesson belongs to the **Configuration and Policies** chapter of `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Throughout this module, you build asynchronous messaging with RabbitMQ—understanding exchanges, queues, bindings, routing, Java/Spring AMQP send/receive, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. Plugin management is an essential operational skill: **never rely on a single indicator to declare a feature ready**.

After this lesson, you will be able to:

1. Identify RabbitMQ plugins and distinguish **installed**, **enabled**, **running**, and **usable** states.
2. Use `rabbitmq-plugins` and `rabbitmq-diagnostics` to manage and inspect plugins on the **right node**.
3. Enable, disable, and verify common plugins such as `rabbitmq_management` or `rabbitmq_prometheus` in a test environment.
4. Distinguish plugins from **feature flags**, policies, queue types, and broker configuration.
5. Verify a feature end-to-end: plugin runtime, listener/port, network path, TLS, authentication, and real API/client outcomes.
6. Design rollouts, rollbacks, and risk controls for Docker, Kubernetes, and multi-node clusters.

## 2. Four-Layer Verification Model

```mermaid
flowchart TD
    A[Plugin package present on node] --> B{Plugin enabled?}
    B -->|No| X[Feature cannot be used yet]
    B -->|Yes| C{Plugin application running?}
    C -->|No| Y[Check startup / version / dependencies]
    C -->|Yes| D{Listener or service endpoint ready?}
    D -->|No| Z[Check config, port, and network]
    D -->|Yes| E{Client authorized and using right protocol?}
    E -->|No| W[Check TLS / credentials / permissions]
    E -->|Yes| F[Run real operation and observe outcome]
```

| Verification Tier | Typical Evidence | What Is **Not Yet** Proven |
| --- | --- | --- |
| **Installed** | `rabbitmq-plugins list` lists the plugin. | Plugin is enabled or running. |
| **Enabled** | `rabbitmq-plugins list -e` or `enabled_plugins` list. | Runtime application started cleanly and opened a listener. |
| **Running** | Runtime state in `rabbitmq-plugins list`/`rabbitmq-diagnostics status`. | Clients can reach it from outside the node. |
| **Reachable** | `rabbitmq-diagnostics listeners`, TCP/TLS/HTTP probe from client location. | Caller can authenticate, authorize, and execute operations. |
| **Functional** | HTTP API/metrics/native protocol or suitable end-to-end action. | Entire cluster matches configuration or meets production SLA. |

These checks build on each other without substituting for one another. For instance, `curl` to the HTTP port returning `401 Unauthorized` proves an endpoint requires auth—it does **not** prove the operations account can call the API. Conversely, HTTP 200 from a reverse proxy does not guarantee requests reached the intended RabbitMQ node.

## 3. Plugins, Core Features, and Feature Flags Are Not the Same

RabbitMQ delivers core features through the broker, additional features via bundled plugins, and extensions via third-party plugins. Common examples:

| Name / Group | Purpose | Practical Verification |
| --- | --- | --- |
| `rabbitmq_management` | Management HTTP API and web admin UI. | Plugin running, HTTP listener up, API authenticates properly. |
| `rabbitmq_prometheus` | Exports metrics for Prometheus. | Metrics HTTP listener/endpoint up and Prometheus scrapes cleanly. |
| `rabbitmq_stream` | Supports native Stream Protocol and related components. | Plugin/runtime running, protocol listener up, Stream client connects. |
| `rabbitmq_shovel` | Transfers messages between brokers/clusters per Shovel definitions. | Plugin running **and** Shovel worker/definition operates cleanly. |
| `rabbitmq_shovel_management` | Adds Shovel management to Management UI/API when supported. | Management API exposes section; Shovel itself still requires configuration. |
| `rabbitmq_federation` | Federation integration for linking broker flows. | Plugin and upstream/policy/links configured with expected link status. |
| `rabbitmq_federation_management` | Adds Federation views to Management UI/API. | Does not replace verifying actual Federation link status. |
| Auth backend plugins | Integrates external authentication/authorization backends. | Plugin running, backend configured, real accounts log in per policy. |
| Community/third-party plugins | Adds specialized capabilities. | Exact RabbitMQ/Erlang version compatibility, provenance, and dedicated testing. |

**Do not confuse:**

- **Feature flags:** RabbitMQ's upgrade/compatibility capability mechanism, managed via separate commands and rules; **not equivalent** to enabling a plugin. Use `rabbitmqctl list_feature_flags` (when supported by version) to inspect.
- **Queue type:** classic, quorum, or stream is a RabbitMQ topology/capability choice; do not infer that "enabling the Management plugin" alters queue types or upgrades existing queues.
- **Policy:** behavioral config for resource groups, such as DLX/TTL/queue limits. An existing policy **does not** enable a missing plugin.
- **Spring AMQP starter:** a Java application dependency; adding `spring-boot-starter-amqp` does not install or enable plugins on the RabbitMQ broker.

Concrete example: to use the Management HTTP API, the service needs `rabbitmq_management` enabled on the **broker** with its HTTP listener exposed properly. Setting `spring.rabbitmq.host` in Java only configures AMQP client connectivity and does not turn on the Management plugin.

## 4. Listing Plugins via CLI

On a host where RabbitMQ CLI targets the desired node, run:

```bash
# All plugins visible to the CLI environment.
rabbitmq-plugins list

# Enabled plugins (including implicitly enabled dependencies).
rabbitmq-plugins list -e

# Explicitly enabled plugins.
rabbitmq-plugins list -E

# Usage and flags supported in the running version.
rabbitmq-plugins help
```

In full `rabbitmq-plugins list` output, markers typically denote **explicitly** enabled, **implicitly** enabled as dependencies, and **running**. Illustrative example—do not assume these exact statuses on your system:

```text
[E*] rabbitmq_management           x.y.z
[e*] rabbitmq_management_agent     x.y.z
[e*] rabbitmq_web_dispatch         x.y.z
[  ] rabbitmq_shovel               x.y.z
```

In this notation, `E` typically indicates enabled explicitly, `e` enabled implicitly, and `*` running. Exact symbol layout can vary by CLI version, so read the legend printed by the CLI alongside the output. **Never conclude "running" merely because a name appears in `list`.**

### Plugin Dependencies and Node Scope

When enabling `rabbitmq_management`, RabbitMQ automatically handles dependent plugins such as `rabbitmq_management_agent` or `rabbitmq_web_dispatch`. That does not mean the operator enabled each dependency manually. Disabling the parent plugin can stop dependencies no longer required by any other enabled plugin.

CLI commands must target the **exact node**, right config path, and proper permissions. In a cluster, plugin status on node A **does not prove** nodes B/C match. Never run commands from an administrative container assuming it holds the listener you intend to verify.

## 5. Enabling the Management Plugin in a Lab Environment

### 5.1. Pre-Enable Checks

1. Identify the RabbitMQ version and running node.
2. Run `rabbitmq-plugins list` to confirm `rabbitmq_management` is present in the distribution.
3. Check whether Management is already enabled/running and whether the HTTP port is free.
4. Ensure you hold change permissions and a rollback plan; use a test node/vhost and avoid disabling production Management UI while users rely on it.

```bash
rabbitmq-diagnostics status
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

### 5.2. Enable and Observe Results

```bash
# While the node is running and online CLI control is available.
rabbitmq-plugins enable rabbitmq_management

# Inspect enable status and runtime state.
rabbitmq-plugins list -e
rabbitmq-plugins list

# Verify actual HTTP listener.
rabbitmq-diagnostics listeners
```

In compatible versions and environments, `rabbitmq-plugins enable` can activate plugins online without restarting the entire RabbitMQ node. Still, **do not assume every plugin hot-enables safely in every version**: some plugin/dependency/config changes require a planned restart or affect active connections. If a command errors, read the message and startup logs instead of immediately restarting the entire cluster.

Typically the Management HTTP listener binds port `15672` once enabled unless configured otherwise. This listener is **not** the AMQP listener `5672`; Spring AMQP apps still connect via AMQP per their client config.

### 5.3. Verify HTTP Actually Works

From the **host or container that needs the API**, test the Management API endpoint after preparing authorized credentials:

```bash
# Example using a secured .netrc (avoid putting passwords in commands).
# Account needs appropriate tags/permissions for the API endpoint.
curl --netrc --fail --silent --show-error \
  http://127.0.0.1:15672/api/overview
```

This example assumes the request runs in a network namespace able to reach `127.0.0.1:15672`. From another host, use the broker's real hostname/network path or authorized proxy. `.netrc` must have strict permissions, contain curl-format credentials, and never be committed. An endpoint returning 401/403 means checking authentication/authorization—**never disable security** just to make a test "pass."

Your verification chain should be:

1. `rabbitmq-plugins list` shows the plugin enabled **and running**.
2. `rabbitmq-diagnostics listeners` shows the Management HTTP listener on the expected port/bind address.
3. From the client location, HTTP/TLS connectivity actually reaches the endpoint.
4. The API responds cleanly with an appropriately authorized account, confirmed to hit the **intended broker/node**.

Stopping at step 1 does not prove the UI/API is ready to serve operational tools.

## 6. Online Enable, Offline Enable, and the `enabled_plugins` File

RabbitMQ persists enabled plugin lists via its startup/configuration mechanism (typically in the `enabled_plugins` file). Distinguish changing the enable configuration file from **runtime** state.

| Command | Meaning | What to Do Afterward? |
| --- | --- | --- |
| `rabbitmq-plugins enable rabbitmq_management` | Attempts to enable the plugin via CLI/version default, which may talk to the running node. | Check command output, verify running, listener, and API. |
| `rabbitmq-plugins enable --offline rabbitmq_management` | Updates the plugin list for the next appropriate node boot; does not require the plugin to run immediately. | Start/restart the node as planned, then verify runtime. |
| `rabbitmq-plugins disable rabbitmq_management` | Disables the plugin and may stop associated endpoints/features. | Assess dependent users; re-check plugins and listeners afterward. |
| `rabbitmq-plugins list -e` | Lists enabled plugins per CLI/config source state. | Verify runtime state and test functionality. |

Never hand-edit `enabled_plugins` on a live production node as a "quick disable." CLI, image builds, or operators should govern changes; hand-edited files require exact Erlang syntax and matching startup paths. A successful `--offline` command **does not prove** the running node picked up the change. On a live node, mixing online/offline edits can leave disk config out of sync with runtime until restart.

### Why Do Paths Matter?

The location of `enabled_plugins` and the plugin directory varies by OS, package, Docker image, and environment variables. Running CLI from the host or a sidecar that modifies a different file than the one the node actually reads causes surprises after restart. Use diagnostics and startup config from the **exact deployment environment** to confirm paths rather than guessing from a local dev machine.

## 7. Second Example: Enabling and Verifying `rabbitmq_prometheus`

The Prometheus plugin clearly illustrates the gap between "plugin running" and "monitoring system receiving data."

### 7.1. Enable on a Test Broker

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-plugins list -e
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

The Prometheus plugin typically exposes metrics on HTTP port `15692` unless reconfigured. Always confirm the exact port via `listeners` and active config; never assume enabling a plugin opens ports through firewalls or Kubernetes Services automatically.

### 7.2. Probe the Metrics Endpoint from the Scrape Location

```bash
# Test in a non-prod environment from a network permitted to reach the listener.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

Success is not merely "curl exit code 0"; verify valid Prometheus-formatted metric lines and labels matching the monitored node. You may filter output during hands-on work, yet never paste raw production metrics into tickets because labels/names can expose internal details.

**Security caution:** the metrics endpoint may be served **without authentication in common default configs**, depending on version/deployment. Never expose this port publicly. Restrict scrape sources with firewalls, Kubernetes NetworkPolicy/Service/Ingress, and an authentication layer if required by architecture.

### 7.3. Plugin Running Does Not Mean Prometheus Is Scraping

To confirm monitoring works, verify further:

1. Prometheus target points to the exact node and `/metrics` endpoint.
2. Network path from the **Prometheus server** to the broker is permitted; port/TLS/path match.
3. Scrape status is healthy with no 404/timeout/TLS errors.
4. Expected labels and metric names for dashboards/alert rules actually appear.
5. In clusters, verify whether the collection strategy scrapes every node or aggregates, ensuring no node is missed.

An empty dashboard can result from wrong queries, unscraped targets, or version changes in metric names even while `rabbitmq_prometheus` runs normally on a node.

## 8. Stream, Shovel, and Federation: Checking Operational Configuration Too

### 8.1. Stream Plugin

If your system uses the **RabbitMQ Stream Protocol** via a supporting client such as the Java Stream client, verify the plugin and Stream protocol listener:

```bash
rabbitmq-plugins enable rabbitmq_stream
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
```

The typical default TCP port for Stream Protocol is `5552`, though it can be changed or wrapped in TLS depending on version/config. **Never treat the HTTP Management port** or AMQP port `5672` as speaking the same protocol.

To prove Streams work, connect **using a Stream client over the right protocol** and test creating/using a stream in an authorized vhost. A bare TCP connect to `5552` proves only that the port is open; it does not verify protocol handshake, user permissions, or topology.

The `rabbitmq_stream` plugin and the **stream queue type** are related concepts whose exact capabilities depend on RabbitMQ and AMQP client versions. Never treat a "plugin enabled" flag as proof every API/queue feature works in a given Java library.

### 8.2. Shovel

`rabbitmq_shovel` supports definitions that transfer messages between endpoints. Enable it in a test environment:

```bash
rabbitmq-plugins enable rabbitmq_shovel
rabbitmq-plugins list -e
```

Next, create Shovel definitions via your version's supported mechanism (runtime parameters, definitions, or config)—never assume "enabling automatically moves messages from broker A to broker B." Inspect Shovel worker status, source/destination permissions, topology, and a test message with a unique ID at the destination.

For Management UI/API visibility, consider `rabbitmq_shovel_management` alongside `rabbitmq_management` per version compatibility. Enabling a management UI plugin **does not replace** the core functional plugin or the transfer definitions.

### 8.3. Federation

`rabbitmq_federation` links message flows across brokers. Confirming the feature actually works requires:

- Plugin and dependencies running on the designated broker/nodes.
- Upstream definitions and policies/links matching the desired vhost, exchanges/queues, and routing.
- Valid credentials, TLS, and network reachability between brokers.
- Links showing expected connected state and a test message arriving at the target.

`rabbitmq_federation_management` only exposes inspection/management in UI/API where supported; it neither creates upstreams nor fixes DNS, TLS, or permission errors.

## 9. Bundled Plugins vs. Third-Party Plugins

Many RabbitMQ plugins ship inside the standard distribution, so `rabbitmq-plugins enable <name>` suffices to start. Third-party plugins usually demand more steps:

1. Select a **plugin release** matching your exact RabbitMQ, Erlang/OTP, and dependency versions.
2. Verify download source, signatures/checksums, and licensing policy; avoid untrusted plugin binaries.
3. Place the plugin package (commonly an `.ez` archive depending on packaging) into the node's scanned plugins directory.
4. Ensure the RabbitMQ process has read permissions while denying broad write permissions to the service user.
5. Enable the plugin via CLI or your approved build/deployment pipeline.
6. Confirm the plugin runs, feature endpoints/behaviors work, and rollback is feasible.

In production, never manually hot-drop new plugins onto individual nodes without version control. Missing a plugin on one node at startup causes node divergence or boot failures, while plugins dropped during a RabbitMQ upgrade can break definitions relying on them.

**Community plugin example:** some delayed messaging mechanisms historically relied on third-party plugins such as delayed message exchange. Supportability, compatible versions, and retry/delay strategies evolve over time. Before adopting one for critical systems, verify documentation and maintenance lifecycle for your **exact version**, rather than assuming community plugins are guaranteed or preinstalled everywhere.

## 10. Docker: Enabling Plugins via Immutable Configuration

In containers, a clean way to avoid manual post-startup commands is baking enabled plugins into a controlled image.

Illustrative `Dockerfile` for a **test environment**:

```dockerfile
# Tag is illustrative; pin exact version/digest approved by operations.
FROM rabbitmq:4.1-management

# Update the plugin list inside the image for when the node boots.
RUN rabbitmq-plugins enable --offline rabbitmq_prometheus
```

At build time, `--offline` updates the plugin list for future container startup—it **does not mean** a Prometheus listener runs during image build. After deploying, still verify layer by layer: `rabbitmq-plugins list` → `rabbitmq-diagnostics listeners` → scrape from Prometheus's real network location.

### Container Deployment Notes

- `enabled_plugins` can come from the image, a mount, or an operator; check whether another volume/config overwrites it.
- Plugin code/packages must exist inside the image; copying only an `enabled_plugins` list does not supply missing plugin binaries.
- Exposing a container port does not publish it to the host or route it via a Kubernetes Service.
- Do not add `rabbitmq_prometheus` to an image and accidentally expose `/metrics` to the internet.
- When upgrading images/RabbitMQ versions, re-check plugin compatibility and node state persistence.
- Container restarts must preserve data via appropriate volumes/StatefulSets; never delete volumes to "fix a plugin not running."

### Kubernetes / RabbitMQ Cluster Operator

In Kubernetes, declare plugins via the **operator/Helm chart configuration mechanism**, rather than `kubectl exec` into a pod to edit manually. Plugin declaration APIs/schemas vary across operator releases; check CRDs or chart values used in your deployment.

After rollout, check each pod/node:

1. Running image and actual enable/config files match desired state.
2. Plugins run on the intended pods with no dependency errors.
3. Pods/Services expose right ports, and NetworkPolicies/Ingress permit authorized client sources.
4. APIs/metrics/protocols work from outside the pod over the real network path.
5. StatefulSet/Operator rollouts preserve quorum, data, and availability within bounds.

Never treat "Pod Ready" as proof every plugin works: readiness probes may check only a different signal, such as the broker process or AMQP listener.

## 11. Clusters: Plugin State Can Differ Across Nodes

A RabbitMQ cluster comprises multiple Erlang nodes. Plugin management is largely **per-node**, whereas certain metadata, topology, and feature flags follow cluster coordination rules. Distinguish accordingly:

| Subject | Scope to Consider | Consequence |
| --- | --- | --- |
| Plugin package on disk | Per image/node. | A node missing the package cannot run the plugin even if marked enabled. |
| Enabled/running plugin | Per node and deployment method. | Enabling on node A does not prove B/C run the same plugin. |
| HTTP/metrics/Stream listeners | Per node/network endpoint. | A load balancer may route to a node lacking the feature. |
| Cluster feature flags | Cluster/upgrade mechanism in RabbitMQ. | Enabling plugins does not replace checking feature flags. |
| Policies/topology | Applied on vhost/metadata across cluster. | Does not guarantee all plugin listeners match across nodes. |

### How to Verify Across Multiple Nodes

1. List cluster nodes using proper admin tools rather than viewing a single Management UI.
2. On every node hosting the plugin, check `rabbitmq-plugins list` and running status.
3. Check each node's listeners directly: management, metrics, Stream, or target protocol.
4. From client locations, test individual endpoints and through any load balancer to ensure traffic never hits a node missing the plugin.
5. Run an end-to-end functional check and inspect metrics/logs/status for the exact cluster/node.

If a plugin serves critical traffic, never upgrade/change the whole cluster at once. Plan rolling rollouts, functional health checks, cross-version compatibility, and rollback procedures.

## 12. Java/Spring AMQP Connecting Successfully Does Not Prove Plugins Work

A Spring Boot application can connect to RabbitMQ via AMQP cleanly:

```yaml
# Client-side application.yml, NOT broker config.
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    virtual-host: /
```

This configures only the **AMQP client**. It does not enable `rabbitmq_management`, `rabbitmq_prometheus`, or `rabbitmq_stream` on the broker. The AMQP listener can work normally even while the HTTP Management listener is completely disabled.

| What to Verify | Meaningful Test | Evidence Obtained |
| --- | --- | --- |
| Java Client/Spring AMQP | Connect via AMQP, publish/consume message with unique ID. | Application AMQP protocol, auth, and routing work. |
| Management | Call HTTP API `/api/overview` with valid credentials/permissions. | Admin endpoint serves authorized requests. |
| Prometheus | Scrape `/metrics` from Prometheus's real network. | Metrics are collectible and target is healthy. |
| Stream | Connect with native Stream client to the Stream listener. | Protocol handshake and authorized stream operations succeed. |
| Shovel/Federation | Check link/worker state and send a test message to destination. | Integration feature is active, not just plugin loaded. |

An AMQP health check must never substitute for a "Management plugin health check." Conversely, the Management UI loading a dashboard does not mean publishers/consumers handle exchanges, queues, bindings, routing keys, or acknowledgements properly.

### End-to-End Verification Flow

```mermaid
sequenceDiagram
    participant O as Operator / Test
    participant CLI as RabbitMQ CLI
    participant B as Broker node
    participant NET as Network / TLS
    participant CLIENT as Real client
    O->>CLI: list enabled + running
    CLI-->>O: Plugin runtime state
    O->>B: diagnostics listeners
    B-->>O: Bind address / port
    O->>NET: Connect from client location
    NET-->>O: Reachability / TLS outcome
    O->>CLIENT: Test API / metrics / protocol
    CLIENT-->>O: Actual functional result
```

Health test names should state the **capability**: "Management API responds from node A" or "Prometheus scrapes target B," rather than just "plugin present."

## 13. Disabling Plugins, Rollback, and Dependency Assessment

Disabling a plugin can remove HTTP endpoints, metrics, broker links, or protocols that clients rely on. On production brokers, disabling is an **infrastructure change**, not a harmless toggle.

### Safe Sequence

1. Identify all services, monitoring, API clients, and dependent plugins relying on it.
2. Record pre-change state: enabled/running, version, listeners, config, metrics, dependencies.
3. Prepare replacement access/monitoring paths, alert thresholds, and rollback.
4. Test in an isolated environment, recording impact on endpoints and data.
5. Apply in production following an approved rolling plan, monitoring each node and client.

Run the command below only on a test broker:

```bash
rabbitmq-plugins disable rabbitmq_management
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

A disable operation can affect dependencies depending on your version's plugin mechanics. **Never disable the Management plugin if it is your sole admin/monitoring channel** without an alternative in place.

When rolling back via `enable`, still re-verify packages, config, listeners, ports, TLS, permissions, and live traffic. If a plugin holds separate state/definitions like Shovel/Federation, enabling alone may not restore full operation.

## 14. Security and Plugin Supply Chain Risks

Every plugin can add ports, protocols, APIs, Erlang VM code, or external integrations. Key principles:

- **Minimal plugin footprint:** enable only features with a clear purpose and operational owner.
- **Network restriction:** open Management API, Prometheus metrics, and Stream listeners only to authorized clients; never expose blindly to the internet.
- **Authentication/authorization:** scope users/tags and vhost permissions by role; never grant `administrator` to apps that only publish/consume.
- **TLS:** validate certificate chains, hostnames, and protocol versions; never disable TLS verification just to bypass test errors.
- **Secret management:** use secret managers/RBAC/file permissions; never hard-code cookies/passwords/tokens in Git, images, or logs.
- **Third-party plugins:** verify provenance, checksums/signatures if provided, RabbitMQ/Erlang compatibility, and maintenance schedule.
- **Monitoring:** track plugin startup failures, link disconnections, listener availability, HTTP errors, scrape failures, and load impact.

The Prometheus endpoint may be served **without authentication in common configs**; that does not mean it is safe to expose publicly. NetworkPolicies/firewalls and scrape-path controls are real requirements.

## 15. Diagnosing "Enabled Yet Unusable"

| Symptom | Common Causes | Resolution |
| --- | --- | --- |
| Plugin listed in `list` but doesn't work | Installed only, not enabled. | Check `list -e`, `list -E`, runtime state. |
| `list -e` shows plugin, not running | Offline-enabled without restart; startup error; version incompatibility. | Check logs, node status, and startup plan. |
| CLI cannot find plugin | Package absent from image or wrong plugin path/name. | Check distribution, package source, and dependencies. |
| Enable fails to contact node | Wrong nodename, Erlang cookie, network, or node down. | Check target node, cookie, logs, connectivity. |
| Management UI times out | HTTP listener down, wrong bind IP, port mapping, firewall. | `rabbitmq-diagnostics listeners` and probe from client network. |
| Management API returns `401` | Authentication failure. | Check secret and auth config; do not disable security. |
| Management API returns `403` | User lacks needed tag/permissions. | Grant minimal required permissions for the endpoint. |
| Prometheus scrape times out | Wrong port/TLS/path, missing Service route, or network policy block. | Check target from Prometheus, listeners, logs. |
| Prometheus target up, dashboard empty | Mismatched query/metric/label; missed cluster node. | Inspect raw metrics output and per-target scrape status. |
| Stream client cannot connect | Wrong protocol/port, plugin not running on node, TLS, or vhost permissions. | Use proper Stream client protocol and verify listeners. |
| Shovel enabled, messages don't move | Missing definition, broken link, lacking permissions, or bad routing. | Check worker/link state and test message with tracking ID. |
| Federation plugin running, no links | Missing upstream/policy or unable to reach peer broker. | Check definitions, DNS, TLS, permissions. |
| Works on node A, fails on node B | Image/package/plugin config inconsistent across nodes. | Check per node, not just behind a load balancer. |
| Plugin "vanishes" after restart | Edited manually inside container; file replaced by operator/image. | Move desired state into declarative config. |
| Node fails to boot after installing plugin | Incompatible plugin version, missing dependency, or bad config. | Inspect startup logs; roll back package/config per plan. |

Never use one symptom as a shortcut for the whole chain: a plugin can be running while clients hit permission/network failures, or a proxy can reply with HTTP errors while the backend plugin is down.

## 16. Local/CI Test Matrix

Only disable plugins, change ports, or simulate network failures on your own test broker; never disrupt someone else's connections.

| Case | Action | Expected Result |
| --- | --- | --- |
| **T1 — Plugin state** | Compare `rabbitmq-plugins list`, `list -e`, and `list -E`. | Distinguish installed, explicitly/implicitly enabled, running. |
| **T2 — Management** | Enable plugin, inspect listeners, call authenticated API. | HTTP API works from the intended client location. |
| **T3 — Offline** | Run `enable --offline` then start test node. | Do not treat file edit as running before restart. |
| **T4 — Network block** | Apply test firewall/network policy. | Plugin runs yet client cannot reach it; diagnose right layer. |
| **T5 — Missing permissions** | Call API with under-privileged account. | Distinguish authn/authz errors from disabled plugin. |
| **T6 — Prometheus** | Scrape `/metrics` from test Prometheus. | Valid endpoint, healthy target, expected metrics appear. |
| **T7 — Stream** | Connect native Stream client. | Handshake and authorized stream operations succeed. |
| **T8 — Cluster** | Inspect nodes A, B, C individually. | Detect plugin/listener missing on one node. |
| **T9 — Rollback** | Disable/re-enable test plugin. | Endpoints toggle as expected; dependencies verified. |
| **T10 — Restart** | Restart image/config declaring plugins. | State stays aligned with desired state across restart. |

### Checklist to Confirm a Feature Is Truly Enabled

- [ ] Identified exact plugin name, RabbitMQ version, node, and target environment.
- [ ] Plugin package exists and matches the running RabbitMQ/Erlang/OTP versions.
- [ ] Enabled list matches expectations, including required dependencies.
- [ ] Runtime status confirms the plugin is running on the target node.
- [ ] Listener/endpoint or plugin worker started cleanly.
- [ ] Clients from the real network zone reach the endpoint with valid TLS handshake.
- [ ] Authentication/authorization adheres to least-privilege policy.
- [ ] Performed an **end-to-end** test proving the feature genuinely works.
- [ ] Relevant cluster nodes share compatible configuration.
- [ ] Plugin state is declared persistently in image/operator/config rather than ad-hoc edits.
- [ ] Rollback plan, logs, health metrics, and alerts exist for loss of availability.

## 17. Self-Check Questions

1. Why isn't seeing `rabbitmq_management` in `rabbitmq-plugins list` enough to prove the Management UI works?
2. Which two enabled groups do `list -e` and `list -E` distinguish?
3. If `enable --offline` succeeds while the node has not restarted, can you claim the plugin is running?
4. What does `rabbitmq-diagnostics listeners` prove that `rabbitmq-plugins list -e` does not?
5. Are HTTP `401 Unauthorized` and `403 Forbidden` evidence that the plugin is disabled?
6. Does a successful AMQP connection from `RabbitTemplate` prove Prometheus metrics are ready?
7. How do you confirm Prometheus truly scrapes the node after enabling `rabbitmq_prometheus`?
8. Does the native Stream Protocol have to use AMQP port `5672`?
9. Why doesn't enabling the Shovel plugin alone guarantee messages move between two brokers?
10. Why doesn't a plugin enabled on node A prove the entire cluster is uniform?
11. Are plugins, feature flags, and queue policies the same thing?
12. When updating a RabbitMQ image, why must third-party plugin compatibility be checked?
13. Which tools/operations teams can be disrupted by disabling the Management plugin in production?
14. In Kubernetes, why is declaring plugins via operator/image better than editing manually inside a pod?

**Exercise:** on a test broker, enable `rabbitmq_management` and `rabbitmq_prometheus`; document three layers of evidence: (1) enabled/running, (2) listeners and network reachability, and (3) live HTTP API/metrics results. Then intentionally introduce a permission error or network restriction **in an isolated environment** to demonstrate the plugin stays running even though the client cannot use it. Record node, plugin, version, endpoint, test run, and failure cause.

**Completion criteria:** can manage plugins via CLI or controlled deployment config, **distinguish installed–enabled–running–usable**, verify Management, Prometheus, Stream, or equivalent features via real tests, distinguish plugins from feature flags/policies, and maintain security, rollout, rollback, and per-node verification plans for RabbitMQ clusters serving Java/Spring AMQP apps.
