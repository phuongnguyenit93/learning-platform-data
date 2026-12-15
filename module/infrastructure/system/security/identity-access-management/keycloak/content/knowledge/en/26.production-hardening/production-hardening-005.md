# Management Interface, Health, and Metrics in a Protected Network

A production Keycloak system needs observability without overly expanding its public attack surface. Health endpoints help orchestrators decide when to send traffic to an instance or when to restart a process. Metrics help detect degradation, understand load, and investigate incidents. Both require a protected access path separated from user login paths.

In the **Production Hardening** chapter, this lesson covers Keycloak's management interface, how to enable health/metrics, what each signal means, and how to organize network access for probes, Prometheus, or equivalent monitoring tools. The content applies to centralized identity management platforms in general, independent of Java or Spring.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish the management interface, Admin Console, and Admin REST API.
- Configure the path, port, and TLS of the management interface.
- Use startup, liveness, and readiness probes correctly.
- Design network access for orchestrators and metrics collection systems.
- Recognize situations where health reports healthy while login flows still fail.
- Verify that health/metrics are not exposed through public proxies or Services.

Options and checks may vary across versions. Before applying them, verify against the documentation and help output of the exact Keycloak version, as well as the Operator or orchestration platform in use. Configuration snippets below are illustrative examples, not a complete deployment.

## 2. What Does the Management Interface Serve?

Keycloak has a dedicated management interface for health and metrics. When the corresponding endpoints are enabled, the default management port is `9000`. This interface has its own options for host, port, relative path, and TLS; many values inherit from the main HTTP server unless explicitly configured. [Keycloak — Management Interface](https://www.keycloak.org/server/management-interface).

Three surfaces to distinguish:

| Surface | Purpose | Audience |
|---|---|---|
| OIDC/SAML endpoints and user UI | Login, token issuance, identity linking, account console | Users and applications |
| Admin Console and Admin REST API | Administer realms, clients, users, and policies | Authorized administrators or admin tools |
| Management interface | Health, metrics, and instance observability | Orchestrators, monitoring systems, authorized operators |

The name "management" does not mean this is the Admin Console port. There is no need to open port `9000` for administrators using browsers to manage realms. Conversely, protecting the Admin Console with MFA does not create access control for `/metrics`.

```text
Internet / applications
    → public reverse proxy
        → Keycloak service port

Authorized operations network
    ├─ kubelet / orchestrator → per-instance health
    └─ metrics collector      → per-instance metrics
                                on management interface
```

The management interface should have a smaller access scope than the public service path, while remaining reachable from the right operational sources.

## 3. Health and Metrics Answer Different Questions

| Signal | Key question | Decision typically tied to it |
|---|---|---|
| Startup | Has the required startup milestone been reached to proceed with normal monitoring? | Allow subsequent probes to operate |
| Liveness | Is the process in a state that requires replacement? | Restart or replace the instance per policy |
| Readiness | Is the instance ready to accept new requests? | Add to or remove from the serving backend pool |
| Metrics | How is the system handling load and utilizing resources? | Alerting, investigation, capacity planning |
| External flow checks | Can users or applications complete required flows? | Evaluate end-to-end experience and service availability |

A metrics endpoint can scrape successfully while the database is unavailable. A live process may also not yet be ready to serve. Using one signal for every decision often produces wrong behavior during dependency failures.

## 4. Enable Health and Metrics at the Right Time

In the optimized build model, enable required features during the build step:

```bash
bin/kc.sh build --health-enabled=true --metrics-enabled=true
```

`health-enabled` and `metrics-enabled` are build options. When using a pre-built image and running with `--optimized`, ensure they are already baked into that artifact; merely adding runtime variables does not mean an optimized image will automatically rebuild as expected. [Keycloak — Health checks](https://www.keycloak.org/server/health), [Keycloak — Metrics](https://www.keycloak.org/server/configuration-metrics).

Example of a process using HTTPS for the main service and a separate certificate for management:

```bash
bin/kc.sh start --optimized \
  --hostname=https://sso.example.net \
  --https-certificate-file=/run/service-tls/server.crt \
  --https-certificate-key-file=/run/service-tls/server.key \
  --http-management-port=9000 \
  --http-management-relative-path=/ \
  --https-management-certificate-file=/run/management-tls/server.crt \
  --https-management-certificate-key-file=/run/management-tls/server.key
```

The example assumes the artifact has health/metrics enabled, certificate files have appropriate read permissions, and database/secret configuration is provided separately. The management certificate must match the name monitoring tools use to connect and verify.

The management bind address must be chosen per environment. On VMs, a dedicated operations network address can be used; in Pods, a listener reachable by kubelet and collectors is usually needed. Binding only to loopback can prevent probes outside the process from reaching it, while binding all interfaces must be paired with proper network restrictions.

## 5. Port, Path, and TLS Form a Connection Contract

An endpoint is not just the string `/health/ready`. Probing tools need the right target, port, scheme, and prefix:

```text
https://keycloak-0.management.example.net:9000/health/ready
```

| Component | Example | What to confirm |
|---|---|---|
| Host | `keycloak-0.management.example.net` | DNS or discovery points to the exact instance |
| Port | `9000` | Listener, Service, and firewall agree |
| Scheme | `https` | Matches management listener |
| Path | `/health/ready` | Matches relative path and check type |
| TLS trust | Management CA | Client verifies certificate properly |
| Access source | Collector or probe | Permitted by network policy |

If `http-management-relative-path` is not set, the management path may inherit `http-relative-path`. For instance, a system running under `/auth` might require `/auth/health/ready` instead of `/health/ready`. Setting an explicit management relative path reduces coupling to public path changes.

Management can inherit HTTPS from the main interface; it does not automatically switch to HTTP just because it sits on a private network. The `http-management-scheme=http` option is an intentional choice to run HTTP. Use it only when network protection and transport design satisfy requirements, and update probes and collectors accordingly. [Keycloak — Management TLS and relative path](https://www.keycloak.org/server/management-interface).

Changing the port is not an access control mechanism. Non-standard ports can still be discovered and accessed if firewalls or policies permit them.

## 6. Use Health Endpoints Properly

Keycloak provides `/health/started`, `/health/live`, `/health/ready`, and `/health`. When checks succeed, responses return HTTP `200`; when failing, HTTP `503`. The JSON body describes status and may list individual checks. [Keycloak — Health check endpoints](https://www.keycloak.org/server/health).

Minimal example response:

```json
{
  "status": "UP",
  "checks": []
}
```

An empty check list does not prove all dependencies were checked. You must know which endpoint is called, which checks are enabled, and the conditions under which checks appear.

### Startup: Provide an Appropriate Startup Window

A startup probe helps avoid liveness interfering too early during startup. However, the meaning of "started" depends on the Keycloak version's bootstrap behavior. Do not use an open port or a successful startup endpoint as the sole proof that the instance can handle all traffic.

With the asynchronous bootstrap mechanism described in current documentation, HTTP/management endpoints may open while initialization is still progressing. Readiness is the signal to use when waiting for the instance to complete serving initialization. [Keycloak — Server bootstrap behavior](https://www.keycloak.org/server/configuration-production#_server_bootstrap_behavior).

### Liveness: Avoid Turning Dependency Errors into Restart Loops

Liveness serves process-replacement decisions. If the database experiences a temporary outage, continuously restarting all instances can increase connection pressure and slow recovery.

Do not point liveness to the aggregate `/health` endpoint just because the name is shorter. Nor should you use a login flow dependent on the database, LDAP, and external IdPs as the liveness check for the Keycloak process.

### Readiness: Deciding Whether to Receive New Requests

A failed readiness probe should cause the router to stop sending new requests to the instance per platform capabilities. It does not necessarily close all existing connections immediately and does not automatically mean the process should be killed.

When all instances lose a shared dependency simultaneously, readiness may fail across all of them. The load balancer needs clear behavior when zero backends are ready; do not treat every backend as healthy just to always return a connection result.

### Database Checks Require Related Configuration

According to Keycloak documentation, database health checks rely on connection pool status and require metrics to be enabled. Seeing `/health/ready` exist is therefore not enough to know database checking is active. Confirm the check actually appears and test during database failure. [Keycloak — Available health checks](https://www.keycloak.org/server/health#_available_checks).

Connection pool status also does not prove every business query, data integrity, or external integration works. Application health must also be assessed via metrics and appropriate flow checks.

## 7. Kubernetes Probe Example

The container specification snippet below illustrates three separate probes, assuming management uses HTTPS at root path and does not require a client certificate from kubelet:

```yaml
ports:
  - name: management
    containerPort: 9000

startupProbe:
  httpGet:
    path: /health/started
    port: management
    scheme: HTTPS
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 60

readinessProbe:
  httpGet:
    path: /health/ready
    port: management
    scheme: HTTPS
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /health/live
    port: management
    scheme: HTTPS
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Intervals are illustrative and should be chosen based on observed startup times, load, and real latency. A succeeding `startupProbe` allows readiness/liveness to start per Kubernetes rules; it does not transition the Pod to ready in place of the readiness probe. [Kubernetes — Startup, liveness and readiness probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

An important nuance is that kubelet's HTTP probes with `scheme: HTTPS` skip server certificate verification. A passing probe is therefore not evidence that the management certificate is trusted by collectors or other clients. Verify TLS separately with a tool that validates CA and hostname. [Kubernetes — HTTP probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/#http-probes).

If management mTLS with mandatory client certificates is required, this native HTTP probe does not supply a client certificate under the configuration above. Select another suitable probe mechanism or design a separate protected health path. Never change the mTLS policy of the entire listener without evaluating both health and metrics.

## 8. Metrics: Collecting Data Without Making Endpoints Public

When metrics are enabled, Keycloak exposes `/metrics` on the management interface as configured. Output uses OpenMetrics/Prometheus format. Specific metric groups and names depend on version, features, and enabled configuration. [Keycloak — Gaining insights with metrics](https://www.keycloak.org/server/configuration-metrics).

Useful data groups may include:

| Group | Investigation question |
|---|---|
| HTTP | Are error rates or processing times increasing? |
| Database pool | Is connection waiting occurring or is the pool nearly exhausted? |
| Cache/cluster | Are there unusual changes related to distribution or caching? |
| Process resources | Do CPU, memory, or resource pressures correlate with incidents? |
| Identity activity when enabled | Has login traffic or observable events changed? |

Do not assume every metric is available just because the endpoint returns `200`. Check the actual catalog and feature-enablement conditions. When using histograms, assess time-series and bucket cardinality costs before enabling widely.

### Why Do Metrics Still Need Access Restrictions?

Metrics can reveal versions, component names, hostnames, topology, activity volume, or load characteristics. Improperly configured metric labels can also introduce personal identifiers or sensitive data into monitoring systems.

Never use usernames, emails, tokens, session IDs, or arbitrary request strings as labels. That creates both data exposure risks and cardinality explosions. Protect the metrics store, dashboards, dashboard snapshots, and remote-write paths as well; locking down the source endpoint does not revoke data already copied into monitoring backends.

### Scraping Per Instance

Collectors should distinguish individual instances. Scraping a load-balanced address that randomly distributes to multiple nodes can cause target labels not to reflect the actual process returning data, corrupting counter interpretation or masking a failing node.

In Kubernetes, use appropriate service discovery to scrape individual Pod endpoints. On VMs or small systems, declare targets directly and maintain inventory. Service discovery policies must also cover starting or unready instances when observing those states is needed.

## 9. Example: Prometheus Scrape Over HTTPS

Assume each target has internal DNS and a valid certificate for that DNS name:

```yaml
scrape_configs:
  - job_name: keycloak-management
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 5s
    tls_config:
      ca_file: /etc/prometheus/certs/management-ca.pem
    static_configs:
      - targets:
          - keycloak-0.management.example.net:9000
          - keycloak-1.management.example.net:9000
```

If management requires mTLS, configure client certificate and key as supported by the collector, grant narrow read permissions, and plan renewal. Prometheus supports TLS configuration, target discovery, and scrape timeouts; timeout must not exceed the scrape interval. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

Do not enable `insecure_skip_verify` as a permanent fix for CA or hostname errors. Instead check SANs, DNS, certificate chain, expiration, and the CA source the collector uses.

Prometheus generates the `up` metric for target scrape outcomes. For example:

```promql
up{job="keycloak-management"} == 0
```

This expression finds targets whose scrape failed; it does not prove target readiness is `DOWN`, nor does it confirm user logins succeed. Targets vanishing from discovery also require inventory checks or missing-target alerts, since a series no longer scraped does not simply continue appearing with value `0`. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

## 10. Protected Network Design

Separating ports organizes traffic, while actual protection comes from restricting who can reach that listener.

| Source | Target | Purpose | Illustrative policy |
|---|---|---|---|
| Public reverse proxy | Main service port | OIDC/SAML and public UI | Allow per service design |
| Kubelet / orchestrator | Management health | Startup, readiness, liveness | Allow defined check path |
| Approved collector | Management metrics | Per-instance collection | Allow exact source and port |
| Internet users | Management | No normal need | Block |
| Unrelated workloads | Management | No default need | Block via network segmentation |
| Operations team | Monitoring tools or managed check path | Investigation | Grant access intentionally |

On VMs or cloud, use firewalls/security groups and appropriate bind addresses. In Kubernetes, do not create a `NodePort`, `LoadBalancer`, or public Ingress for management unless required and backed by a matching protection design.

`ClusterIP` only creates an internal Service; it does not prevent other Pods from calling the Service or Pod IPs. If the cluster allows all Pods to communicate by default, management can still be broadly accessible within the cluster.

### Restricting with NetworkPolicy

Example of an **ingress rule snippet** allowing collectors with a specified label in the `monitoring` namespace to reach the management port:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: monitoring
        podSelector:
          matchLabels:
            app: prometheus
    ports:
      - protocol: TCP
        port: 9000
```

This is not yet a complete NetworkPolicy ready to apply. It must sit inside a policy selecting the right Keycloak Pods while maintaining other necessary flows such as service traffic and cluster connections. Two selectors under the same `from` item express an AND condition; splitting them into two list items creates a different allowance scope.

NetworkPolicy requires an enforcing CNI; policies applying to the same Pod are additive, so a broad rule in another policy can still permit access. Traffic from the node running the Pod and host-networking cases also require evaluation under the real network model. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Do not test only the Service: test Pod IPs, node/host ports if any, and reverse proxy paths to confirm no bypass paths remain.

## 11. TLS, mTLS, and Access Controls Are Complementary Layers

TLS protects the channel and verifies the server when clients validate the certificate properly. One-way server TLS does not determine which collectors are authorized to read an endpoint. If every workload can reach the port and no other restriction exists, they can still request data over HTTPS.

Network segmentation can be combined with mTLS or a managed access layer. However, know precisely which layer authenticates and who holds credentials. Do not assume Admin Console login sessions apply to health/metrics.

A common pitfall is management inheriting client certificate requirements from the main interface. Probes lacking a certificate can then fail right at TLS before the health check is even invoked. Keycloak has separate options for management client authentication in supported versions; choosing `none`, `request`, or `required` must match all probe/collector sources. [Keycloak — mTLS and management client authentication](https://www.keycloak.org/server/mutual-tls).

Protection policies should avoid unnecessary circular dependencies: a probe checking whether Keycloak is ready that first must log into Keycloak itself can fail precisely when the system needs diagnosis.

## 12. Preventing Restart Loops and Noisy Alerts

Consider a two-minute database outage:

```text
Database unavailable
    → readiness may go DOWN
    → router stops sending new requests
    → process stays alive and remains observable
    → database recovers
    → readiness is re-evaluated
    → instance returns to serving
```

If liveness also depends on the same database signal and continuously kills processes, instances can restart simultaneously, creating bursts of new connections and lengthening recovery time. Each action therefore needs the right signal along with thresholds large enough to avoid reacting to brief blips.

Also avoid setting timeouts too short just to "detect fast." Under CPU contention, probes may time out even while the process can still recover. Choose periods, timeouts, and failure thresholds based on observation; test under load and during migrations, startup, or graceful shutdown.

For alerting, distinguish:

- Cannot connect to the management endpoint.
- Connectable, but readiness is `DOWN`.
- Scrape succeeds, yet service error rate or latency increases.
- One instance fails while the cluster retains sufficient capacity.
- Multiple instances fail together due to a shared dependency.

Distinguishing these cases helps route remediation to the right team without treating every issue as "Keycloak is dead."

## 13. Pre-Acceptance Verification Checks

### Check Endpoints from an Authorized Source

Use a tool with the appropriate CA, for example:

```bash
curl --fail --silent --show-error \
  --cacert /etc/operations/management-ca.pem \
  'https://keycloak-0.management.example.net:9000/health/ready'

curl --fail --silent --show-error \
  --cacert /etc/operations/management-ca.pem \
  'https://keycloak-0.management.example.net:9000/metrics'
```

When diagnosing a `503` health status, capture HTTP status and body appropriately since `--fail` may suppress displaying error bodies. Do not infer every failure from a generic exit code; TLS failures, timeouts, `404`, and health `503` have different root causes.

Check tools can run from an operations host or an authorized Pod. Do not assume minimal Keycloak images include `curl`, a shell, or utilities for running exec probes.

### Check Non-Exposure

From an external network, probe public `/health`, `/health/ready`, and `/metrics`, including any legacy prefixes or active rewrite paths. Also confirm the management port cannot be reached directly via node public addresses or load balancers.

The expected result is obtaining no health/metrics data through unauthorized paths. A `404` on the public hostname only proves that path does not return data; other direct paths must still be tested.

### Test State Transitions

In a test environment, run in a controlled manner:

1. Slow startup and confirm traffic does not enter before readiness.
2. Disrupt the database; observe checks, readiness, and restart counts.
3. Restore the dependency; verify instances return to serving.
4. Cut off the collector path; distinguish scrape failures from application errors.
5. Swap a test certificate or CA; verify the collector detects trust errors.
6. Test from an unauthorized Pod and confirm network policy blocks access.
7. Stop an instance with graceful shutdown; observe traffic draining and metrics still scraped during transition.

Never run dependency-fault tests directly against production without a corresponding operational plan.

## 14. Quick Diagnostics

| Symptom | What to check |
|---|---|
| `404` at `/health/ready` | Feature not built in, wrong interface, wrong port, or wrong prefix |
| Connection refused | Listener not open, wrong bind address, startup not yet at required stage |
| Timeout | Routing, firewall, NetworkPolicy, overload, or overly short timeout |
| TLS handshake error | Wrong scheme, CA, certificate, mTLS, or protocol |
| Readiness `UP` but missing database check | Metrics/check not enabled or version conditions mismatch |
| Kubelet probe passes but Prometheus TLS fails | HTTPS probe does not verify certificates like collector does |
| Prometheus `up=1` yet login fails | Scrape only confirms fetching metrics; check readiness and real flows |
| Many restarts during database outage | Liveness uses wrong endpoint or depends on too much |
| Management reachable from all namespaces | Internal Service lacks sufficiently tight network segmentation |
| NetworkPolicy exists yet access still works | CNI, selector, additive policies, node path, or host networking |

## 15. Design Decisions to Document

The deployment team must align on:

- Which Keycloak version and artifact has health/metrics enabled.
- Host, port, scheme, prefix, and CA of the management interface.
- Which sources are authorized to call health or scrape metrics.
- Which checks appear in readiness, especially database and cluster checks if applicable.
- Which endpoints map to startup, liveness, and readiness, plus reaction thresholds.
- How Services, Pod IPs, node ports, and proxy paths are protected.
- How collectors authenticate if required, plus certificate issuance/renewal.
- Metrics data rules, cardinality, retention, and dashboard viewing permissions.
- Test evidence for failure states, recovery, and blocking out-of-scope access.

A protected management interface keeps the system observable during incidents while keeping operational data within necessary boundaries. Using the right health signals and right access sources enables Keycloak to drain traffic, recover, and be investigated as designed.