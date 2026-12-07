# Restricting Network Access to Metric Endpoints, Exporters, and Ingestion Receivers

## 1. Real-World Scenario: Metrics Work, Yet Network Doors Are Wide Open

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics using a time-series model: scraping exporters, service discovery and relabeling, storing in TSDB, querying with PromQL, running recording/alerting rules, and integrating Grafana. Metric paths are often dismissed as "just technical numbers," so many teams leave `/metrics`, the Prometheus UI, or exporters listening on all interfaces without restricting access sources.

A security review uncovers:

- The checkout application exposes `http://app:8080/metrics` to **all namespaces** instead of only monitoring.
- Node exporter on port `9100` is reachable from untrusted networks, exposing hostnames, filesystems, and machine configurations.
- Blackbox exporter `/probe?target=...` lets arbitrary clients trigger probes toward other addresses.
- Prometheus HTTP API `9090` allows querying full labelsets, pulling large datasets, and exposing internal addresses.
- Remote Write/OTLP receivers were enabled without sender authentication or rate limits.
- A rushed deny-egress rule broke DNS/Kubernetes service discovery for Prometheus, triggering a flood of `up=0` alerts.

**Lesson objective:** design network boundaries by **traffic direction and trust level**, not merely "closing ports." The solution must block unauthorized access while keeping required collection paths intact, verifiable, and reversible without blinding observability.

### Learning Outcomes

After this lesson, you will be able to:

1. Classify **metric exposure**, **scrape**, **query/admin**, **push ingest**, and **alerting** endpoints.
2. Draw a source → destination → protocol/port/path matrix for Prometheus, exporters, the Kubernetes API, Grafana, and receivers.
3. Use Kubernetes `NetworkPolicy` to default-deny and allow **specific Pods/namespaces**.
4. Explain `NetworkPolicy` limitations around DNS, node traffic, `hostNetwork`, Service DNAT, and L7 paths.
5. Protect endpoints using TLS/mTLS, reverse proxies, token/basic auth, and proper secrets.
6. Reduce risks from Blackbox/SNMP exporters, Pushgateway, Federation, Remote Write, and OTLP.
7. Protect ingestion against series spoofing, high cardinality, and request resource exhaustion.
8. Evaluate configurations using lab canaries, positive/negative tests, self-monitoring, and runbooks.

> **Safety scope:** Namespace names, ports, CIDRs, tokens, and hostnames in this lesson are **hypothetical lab fixtures**. Never apply a deny-all NetworkPolicy to production without a dependency inventory, management access path, and rollback plan. Never test endpoints you are not authorized to access, and never run destructive or data-deleting commands.

## 2. Two Sides of Observability: Metrics Providers and Metrics Receivers

Prometheus plays multiple roles on the network:

```mermaid
flowchart LR
    AP["Application Pod<br/>/metrics :8080"] -->|"HTTP response"| PM["Prometheus :9090"]
    PM -->|"GET /metrics :8080"| AP
    PM -->|"GET /metrics :9100"| NE["Node exporter"]
    PM -->|"GET /probe :9115"| BB["Blackbox exporter"]
    PM -->|"K8s API :443"| K["Kubernetes API"]
    GF["Grafana"] -->|"PromQL query :9090"| PM
    PM -->|"Alertmanager API :9093"| AM["Alertmanager"]
    PM -->|"Remote Write push TLS :443"| RB["Remote backend"]
    OT["OTel Collector"] -->|"OTLP/HTTP POST :9090"| PM
```

The diagram shows **optional flows**, not flows that must all be opened. The Application → Prometheus arrow represents the **HTTP response body** of a scrape connection initiated by Prometheus; the application does not initiate outbound connections to Prometheus merely by being scraped.

### Four Endpoint Groups

| Group | Examples | Who Initiates Calls? | Risks |
| --- | --- | --- | --- |
| **Metrics exposure** | `/metrics` on apps, node exporter, kube-state-metrics | Prometheus/Collector scraper | System topology leak, exporter overload |
| **Prometheus query/management** | `/api/v1/query`, `/api/v1/targets`, `/-/reload`, `/api/v1/admin/...` | Grafana, SRE, automation | Full TSDB leak, query DoS, data modification/deletion if admin enabled |
| **Ingest receiver** | `/api/v1/write`, `/api/v1/otlp/v1/metrics`, Pushgateway | Prometheus sender/Collector/SDK or batch jobs | Data poisoning, cardinality/TSDB pressure |
| **Control/notification** | Alertmanager API/UI, webhooks | Prometheus, operators, notification systems | Creating/silencing alerts, notification metadata leak |

**One port can serve multiple routes.** Prometheus commonly uses web port `9090` for UI, API, `/metrics`, plus OTLP/Remote Write if enabled. L3/L4 `NetworkPolicy` **cannot distinguish** `/api/v1/query` from `/api/v1/admin/...` on the same TCP port; an authentication and URL-control layer (L7) is required when serving multiple user groups.

## 3. Start with a Threat Model, Not with YAML

The [Prometheus Security Model](https://prometheus.io/docs/operating/security/) states clearly that metrics/API/debug endpoints should not be exposed to the public Internet without appropriate controls. Metrics can reveal details about the server and systems they monitor.

| Asset | Who Must Be Blocked | Consequence |
| --- | --- | --- |
| Exporter `/metrics` | Unauthorized users/Pods | Metadata leak, CPU-heavy scrape spam |
| Prometheus query UI/API | Unauthorized tenants or attackers | All series/labels exposed, query resource exhaustion |
| Debug `/debug/pprof` | Untrusted callers | Runtime detail leaks, resource consumption |
| Pushgateway/OTLP/Remote Write ingest | Arbitrary senders | Fake metrics ingested, label injection, disk exhaustion |
| Blackbox/SNMP exporter | Callers picking arbitrary probe targets | Trick exporter into connecting to unauthorized addresses/devices |
| Alertmanager API/UI | Unauthorized users | Creating silences, altering alert state |
| Scrape/remote-write credentials | Compromised Pods/logging | Reading private metrics or writing to backends |
| Kubernetes discovery | Over-privileged ServiceAccount | Inventory leaks, out-of-scope watches |

### Three Minimum Investigation Questions

1. **Who needs to connect to this component?** Which Pods, namespaces, nodes, VPNs, gateways, or external backends?
2. **For what purpose?** GET `/metrics`, PromQL queries, sending OTLP/Remote Write, webhooks, or health probes?
3. **If the caller is compromised, what is the maximum impact?** Reading metadata, issuing probes, writing samples, deleting TSDB data, silencing alerts, or leaking tokens?

Do not merely write "monitoring namespace allowed." Inventory **source identity, destination identity, port, direction, hostname, and auth** for every trust boundary.

## 4. Sample Network Matrix Before Writing NetworkPolicy

Assume a cluster has namespaces `monitoring`, `apps`, `observability-gateway`, and `kube-system`.

| Source | Destination | L4 | HTTP Path/Purpose | Policy |
| --- | --- | --- | --- | --- |
| Prometheus Pod `monitoring` | App Pod `apps` | TCP 8080 | GET `/metrics` | Allow |
| Prometheus Pod `monitoring` | Node exporter | TCP 9100 | GET `/metrics` | Only from monitoring; handle `hostNetwork` separately |
| Prometheus Pod `monitoring` | kube-state-metrics | TCP 8080 | GET `/metrics` | Allow |
| Prometheus Pod | Kubernetes API | TCP 443 | Discovery/watch | Allow explicitly per cluster topology |
| Prometheus Pod | DNS service | UDP/TCP 53 | Resolve service names | Allow |
| Grafana Pod | Prometheus query gateway | TCP 443 | Query API | Allow after auth |
| Prometheus Pod | Alertmanager | TCP 9093 | Submit alerts | Allow |
| Prometheus Pod | Remote Write backend | TCP 443 | Push samples | Allow approved backends only |
| OTel Collector Pod | Ingest gateway | TCP 443 | OTLP/HTTP metrics | Allow by identity |
| Push job | Pushgateway | TCP 9091 | Mutating metrics API | Identified batch jobs only |
| Internet/unknown Pod | Metrics/exporter/API/ingest | Any | No valid use case | **Deny** |

**Ports and paths are examples only.** TLS reverse proxies may use 443, `kube-state-metrics` may use different port names, and the `kube-apiserver` endpoint may be a VIP distinct from Pod IPs. Measure/read actual manifests before copying a table into policies.

## 5. Network Rules Must Follow Connection Initiation Direction

For scraping:

```text
Prometheus Pod ──TCP GET──> Exporter Pod
Prometheus Pod <──HTTP body── Exporter Pod
```

For Remote Write:

```text
Prometheus Pod ──HTTPS POST──> Remote backend
Prometheus Pod <──status────── Remote backend
```

For OTLP push:

```text
Collector Pod ──HTTPS POST──> Receiver gateway
Collector Pod <──status──────── Receiver gateway
```

Kubernetes `NetworkPolicy` must address **egress at the source** and **ingress at the destination** when Pods are isolated. Responses on permitted connections are **normally implicitly allowed** under stateful NetworkPolicy semantics, requiring no separate reverse initiation rule just to return HTTP responses.

## 6. Default Deny Is a Foundation, Not a Cluster-Wide Toggle

Standard NetworkPolicy operates as an **additive allowlist**:

- When no policy selects a Pod in a direction, that direction is usually **non-isolated**.
- Once a policy selects a Pod and declares `Ingress` or `Egress`, that direction becomes isolated; only flows permitted by **at least one policy** pass.
- Multiple policies combine as a **union of allows**, with no priority order and no explicit deny rule that overrides another allow.
- Both source Pod egress and destination Pod ingress (when isolated) must permit the flow.

### Default Deny for a Lab Namespace

```yaml
# Strictly for a lab namespace with verified inventory.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: monitoring-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This **does not automatically apply** to the `apps` namespace or cluster-wide. Before applying, create/verify matching allow policies—especially DNS, API server, scrapes, Alertmanager, remote backends, Grafana, and probes.

### Two Prerequisites

1. The CNI/network plugin **must enforce NetworkPolicy**; the Kubernetes API may accept YAML while an unsupported CNI silently ignores it.
2. Account for **`hostNetwork`, node traffic, and Service IP NAT**; standard NetworkPolicy does not guarantee protection across every path the way host firewalls or L7 proxies do.

Consult [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) to confirm semantics.

## 7. Allowing Metrics Only from Prometheus Pods in the Monitoring Namespace

Goal: an application exporter labeled `app: checkout` in namespace `apps`; only Pods labeled `app.kubernetes.io/name: prometheus` inside namespace `monitoring` may GET port `8080`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-metrics-from-prometheus
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 8080
```

**Both selectors sit inside a single `from` array item**, requiring **simultaneously** `namespace=monitoring` **AND** `Pod label=prometheus`. Writing them as **two separate `from` items** turns the condition into **OR**: any Pod in `monitoring` **or** any Pod matching the label in the target namespace is allowed—far too permissive.

### Limitations of This Policy

- If the checkout Pod lacks egress isolation, it can still initiate outbound calls anywhere.
- If Prometheus has egress isolation, a separate allow is needed **from Prometheus to the app**.
- The policy restricts only **TCP 8080** and cannot separate `/metrics` from `/admin` on the same listener/port.
- Kubelet/node and `hostNetwork` traffic have CNI-specific exceptions and are not guaranteed to be blocked by this policy.

## 8. Allowing Egress from Prometheus to the Application Exporter

When egress is denied on Prometheus Pods in `monitoring`, add:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-checkout-metrics
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: apps
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 8080
```

Combining sections 7 and 8: the Prometheus Pod can call `checkout:8080`, and the checkout Pod accepts Prometheus. **Never** open `namespaceSelector: {}` across all namespaces just to fix one `up=0` target.

### Never Trust Labels Until Verified

With Prometheus Operator, generated Pod labels may differ from examples. Fetch labels read-only and verify exact selectors. If a selector matches zero Pods, the policy **provides no expected protection**.

## 9. Namespace Labels vs. Pod Labels: Two Different Selector Sets

In Kubernetes:

- `namespaceSelector` selects namespaces by **Namespace object labels**, not Pod labels.
- `podSelector` (nested alongside `namespaceSelector` inside `from`/`to`) selects Pods within those namespaces.
- The top-level `podSelector` under `spec` selects **the Pods governed by the policy in the NetworkPolicy's own namespace**.

```text
spec.podSelector                   -> who does the policy apply to? (target/source Pod)
ingress[].from.namespaceSelector   -> which namespace does the peer belong to?
ingress[].from.podSelector         -> which Pod is the peer?
egress[].to...                     -> analogous for egress direction
```

**Using `namespaceSelector` without narrowing `podSelector`** permits every Pod in the selected namespace to reach that port (if its egress allows). In shared multi-team namespaces, that trust boundary is overly broad.

## 10. Re-Opening DNS After Egress Deny: Base It on Actual DNS

Applying `default-deny-egress` blocks DNS, preventing Prometheus from resolving Service/exporter names even though Service discovery lists them. An example matching CoreDNS Pods labeled `k8s-app: kube-dns` in namespace `kube-system`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-allow-dns
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Not every cluster uses these labels.** Some use NodeLocal DNSCache on node IPs or a custom DNS provider; the CNI may inspect traffic to the Service IP before or after DNAT. Inspect `/etc/resolv.conf`, DNS Deployments/DaemonSets, service IPs, and plugin behavior before applying.

### Why Both UDP and TCP?

DNS primarily uses UDP 53, yet falls back to TCP for large responses or client retries. Allowing only UDP causes intermittent resolution failures on large record sets that are hard to reproduce.

## 11. Kubernetes API Discovery: Open the Right Path Without Guessing Endpoint IPs

Prometheus Kubernetes SD reads API objects depending on `role` (Pod/Service/Endpoints/EndpointSlice/Node). Distinguish:

1. **RBAC** determines which objects the ServiceAccount may read.
2. **Network** determines whether the Prometheus Pod can reach API server port `443`.

A ServiceAccount with `list/watch pods` whose NetworkPolicy blocks egress to the Kubernetes API → discovery fails. Conversely, opening port `443` on the network does not grant Kubernetes RBAC.

### Why Not Provide a Sample CIDR IP for `kube-apiserver`?

The Kubernetes API may sit behind a control-plane VIP, node IP, external managed endpoint, or Kubernetes Service `kubernetes.default.svc`. NetworkPolicy `ipBlock` combined with `Service ClusterIP`/DNAT behaves **differently depending on CNI and NAT ordering**; no single CIDR works across all clusters.

**Proper approach:** inventory the actual API endpoint and network path, use platform-specific CNI features (FQDN/Service-aware egress if available) or managed IP allowlists, and test connectivity and watch streams in staging before enforcing deny-egress.

### Opening 443 Alone Is Not Enough

With `kubernetes_sd_configs`, also verify target identity, ServiceAccount mounts, RBAC, and token rotation. Never escalate permissions to `cluster-admin` when hitting `connection timed out`; that is a network error, not an authorization error.

## 12. Prometheus Egress to Alertmanager and Remote Backends

Beyond scraping, Prometheus initiates outbound connections to Alertmanager and Remote Write receivers.

### Allowing Alertmanager in Namespace `monitoring`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-alertmanager
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: prometheus
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app.kubernetes.io/name: alertmanager
      ports:
        - protocol: TCP
          port: 9093
```

If Alertmanager also has ingress isolation, allow **the source Prometheus Pod** on Alertmanager's ingress side. NetworkPolicies only permit flows matched by selectors on both isolated ends.

### Remote Write Backend Outside the Cluster

```text
Prometheus Pod → DNS/proxy → backend metrics.example.invalid:443
```

Standard Kubernetes NetworkPolicy **does not filter by hostname/FQDN**; never hardcode SaaS backend IPs that change via DNS. Use an egress gateway/CNI policy with FQDN support, or a service mesh/network firewall per platform contract, combined with TLS server name verification and dedicated credentials.

Never open the entire Internet `0.0.0.0/0:443` as a default workaround. If temporarily opened for debugging, require a ticket, expiration time, and telemetry confirming it can be tightened back.

## 13. NetworkPolicy Does Not Replace TLS, Authentication, or HTTP Authorization

A policy allowing `TCP 9090` **does not inspect HTTP paths**. That single port can serve:

- `GET /api/v1/query`: reading metrics.
- `POST /-/reload`: reloading process config when `--web.enable-lifecycle` is on.
- `POST /api/v1/admin/tsdb/delete_series`: deleting series when `--web.enable-admin-api` is on.
- `POST /api/v1/otlp/v1/metrics`: pushing data into TSDB when the OTLP receiver is on.

Therefore, L3/L4 NetworkPolicy cannot allow Grafana only to GET queries while blocking the same caller from posting OTLP or calling admin APIs on the same port. You need an **L7 API gateway/reverse proxy** controlling paths/methods/identities, and keep unnecessary HTTP features disabled.

**`--web.config.file`** provides TLS and basic auth, but is **not a per-route RBAC/tenant isolation engine**. An HTTP basic-auth user may enjoy broad API access. Design query, ingest, and admin permissions separately.

## 14. Choosing Bind Addresses and Service Types by Network Boundary

Prometheus listens on `0.0.0.0:9090` unless changed via flag, making it reachable on multiple interfaces depending on firewalls.

### Loopback-Only Lab

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.listen-address=127.0.0.1:9090
```

In Kubernetes, this loopback lives **inside the Pod's network namespace**, not the Grafana Pod's localhost. If Grafana in another Pod needs to query it, Prometheus must bind a reachable interface guarded by network protections.

### Production

- Prefer `ClusterIP` over public `NodePort`/`LoadBalancer` when unneeded.
- Restrict Pod IP and Service access with NetworkPolicy/CNI/host firewalls.
- Route users through an auth/query gateway without exposing debug/admin URLs.
- Split endpoints by gateway role when different HTTP methods/paths need separate checks.
- Do not mistake `ClusterIP` for an ACL: any Pod can connect if the network lacks isolation.

## 15. TLS and mTLS for the Prometheus HTTP Web Listener

Prometheus supports a separate web config file via `--web.config.file`. Example:

```yaml
# web.yml -- certificate/key paths are illustrative only.
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key
  client_auth_type: RequireAndVerifyClientCert
  client_ca_file: /etc/prometheus/tls/trusted-client-ca.crt
```

Launch:

```bash
prometheus \
  --config.file=./prometheus.yml \
  --web.config.file=./web.yml \
  --web.listen-address=0.0.0.0:9090
```

With `RequireAndVerifyClientCert`, clients must present certificates signed by the trusted CA. The server cert must carry a SAN matching the hostname clients call; hostname mismatches must be fixed in chains/SANs, **never masked with `insecure_skip_verify: true`**.

### Notes

1. TLS/mTLS protects the connection; it **does not enforce per-tenant or per-API-route authorization**.
2. If Grafana, Federation, and Collectors share one listener, those callers need valid certificates or must pass through a gateway.
3. If TLS terminates at Ingress, the **Ingress → Prometheus** hop and direct Pod-IP bypass paths still need protection.
4. `web.yml` and `prometheus.yml` have different schemas; never put `tls_server_config` at the root of `prometheus.yml`.

Source: [Prometheus HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/).

## 16. Basic Authentication and Its Limitations

```yaml
# web.yml -- placeholder is NOT a valid bcrypt hash.
basic_auth_users:
  dashboard_reader: "<bcrypt-hash-from-secret-manager>"
```

Generate bcrypt hashes using approved secret management tools and never commit plaintext or real hashes to repositories. Basic Auth must run **only over TLS**, otherwise credentials can be read on the wire.

### Two Distinct Validation Commands

```bash
promtool check web-config ./web.yml
promtool check config ./prometheus.yml
```

The `web.yml` template above **will not pass** until the placeholder is replaced by a valid bcrypt hash. `promtool check config` does not replace `promtool check web-config`.

Basic Auth alone lacks per-route RBAC, token expiry/tenant isolation, rate limits, and Pod allowlists. Those require proxies/gateways and additional policies.

## 17. Scraping HTTPS Exporters Using Client Certificates and Tokens

```yaml
scrape_configs:
  - job_name: checkout-private
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["checkout-metrics.apps.svc.cluster.local:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-ca.crt
      cert_file: /etc/prometheus/certs/prom-client.crt
      key_file: /etc/prometheus/certs/prom-client.key
      server_name: checkout-metrics.apps.svc.cluster.local
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-read-token
    follow_redirects: false
```

Verify the exporter/gateway actually listens on HTTPS 9443, the server cert SAN matches the hostname, client cert/CA align, the token is scoped read-only, and secrets are mounted read-only. mTLS and Bearer can be combined if required by the target, though not every deployment needs both.

**`follow_redirects: false`** reduces the risk of Prometheus following unexpected redirects; it does not replace firewalls or target allowlists. Credential files must exist before startup, and token values must never be written into text configs.

## 18. Protecting Credentials and Certificate Lifecycles

- Kubernetes Secrets need tight RBAC, encryption at rest, and auditing; Secret objects **do not provide end-to-end encryption on their own**.
- Only Prometheus/Collectors should have permission to read the credentials they use; application workloads must not `list/get` all Secrets in `monitoring`.
- ServiceAccount JWTs for Kubernetes API discovery require proper scopes, token rotation, and valid audiences.
- Certificates must rotate ahead of expiry, with exporters/gateways monitoring TLS handshake failures.
- Never place tokens in query strings, label values, Grafana panels, alert annotations, or ticket logs.
- On credential leaks, revoke and rotate per incident process; editing a NetworkPolicy alone does not invalidate an exposed token.
- Use separate credentials for scraping, remote write, query UI, and administration.

**Test credentials without exposing secrets**: never print raw `Authorization` headers via `curl -v` into shared logs.

## 19. Node Exporter: Port 9100 and `hostNetwork` Carry Special Risks

Node exporter typically runs as a DaemonSet reading host metrics and may use `hostNetwork: true` or bind node addresses depending on the chart. It exposes CPU, filesystems, network interfaces, mountpoints, and host metadata; even though read-only, this data is valuable to unauthorized actors.

```text
Prometheus Pod --GET :9100/metrics--> Node exporter on node IP
```

When Node exporter runs on `hostNetwork`:

- Kubernetes NetworkPolicy `podSelector`/`namespaceSelector` **may not control** node-IP traffic depending on the CNI.
- Node security groups/firewalls, `hostPort`, `NodePort`, or network perimeters determine where the endpoint is reachable from.
- Combine **host firewalls**, cloud network ACLs/SGs, or CNI host endpoint policies, and test from untrusted networks.

**Never apply a NetworkPolicy to `monitoring` alone and declare port 9100 locked down.** Inspect actual listeners, node addresses, and paths from user VPNs/offices/the Internet.

## 20. `kube-state-metrics` Can Also Expose Kubernetes Topology

`kube-state-metrics` can expose:

```promql
kube_pod_info
kube_deployment_status_replicas
kube_persistentvolumeclaim_info
```

Series/labels reveal namespaces, object names, deployment shifts, and storage. Restrictions:

1. Use a `ClusterIP` Service allowing inbound only from Prometheus/approved scrapers.
2. Grant the `kube-state-metrics` ServiceAccount read-only RBAC for required resources only.
3. Review label/annotation allowlists before exposing unnecessary metadata.
4. Never expose `/metrics` to the Internet for direct Grafana access; Grafana must query Prometheus/backends.
5. Monitor sample counts and high-cardinality labels after Kubernetes changes.

**Kubernetes API read access and KSM HTTP access are two separate boundaries.** Narrowing API permissions does not restrict who can read already-collected metrics.

## 21. Blackbox Exporter: `/probe?target=...` Is an Outbound Request Vector

```text
Prometheus -> blackbox-exporter:9115/probe?target=https://service.example.invalid
             |
             +--> Blackbox itself calls https://service.example.invalid
```

If a caller can supply an arbitrary `target`, Blackbox can be abused to probe addresses/endpoints the caller cannot reach directly. Per [Prometheus security model](https://prometheus.io/docs/operating/security/), Blackbox/SNMP exporters accepting targets via URL parameters also risk using configured credentials against unintended destinations.

### Layered Defense

- Allow exporter ingress only from Prometheus/approved controllers; block direct end-user access.
- Restrict **egress from Blackbox itself** to approved test targets, never opening all RFC1918 space or the control plane.
- Provision modules/credentials strictly for approved targets.
- If using an L7 gateway, validate `target`/`module` query parameters as well.
- Set timeouts/concurrency and response-size caps to prevent overload.
- Govern permissions to edit Prometheus scrape configs, Kubernetes SD metadata, and relabel policies, because indirectly altering targets also steers where the exporter connects.

**A target allowlist in `scrape_configs` does not replace the exporter's network egress policy.**

## 22. Configuring Blackbox for a Fixed Target List

```yaml
scrape_configs:
  - job_name: blackbox-approved
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://status.example.invalid/health
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox.monitoring.svc.cluster.local:9115
```

Prometheus calls Blackbox on HTTP port 9115, and Blackbox calls the test endpoint on 443. Check **both** paths, plus DNS egress for Blackbox if resolving via DNS. Never grant Blackbox unrestricted egress to secret-bearing network endpoints.

### Hostname Limits and Redirects

A target URL that looks safe at config time can resolve to a different IP or redirect to another host; real blocking requires checking **destination IPs after DNS** and module/proxy behavior. String-matching hostnames in docs or relabeling alone is insufficient when SSRF is in the threat model.

## 23. SNMP Exporter: Device Management Networks and Secrets

SNMP exporter can accept `target` via HTTP query and contact devices over UDP (typically `161`). Design:

- Only Prometheus may call the SNMP exporter HTTP endpoint.
- SNMP exporter may egress only to **approved management subnets/devices**.
- Use SNMPv3 authentication/privacy when supported; never send community strings across untrusted networks.
- Module credentials must be narrowly scoped and never reused to query arbitrary hosts.
- Tune scrape intervals/concurrency so network appliances are not overloaded.
- Account for firewalls outside the cluster if devices sit outside CNI network policies.

**Never open UDP 161 to the entire Internet** to fix `up=0` on a single device. If SNMP requests time out, inspect routing/firewalls/device ACLs and separate authorization.

## 24. Pushgateway Is a Write Endpoint, Not Just Read-Only `/metrics`

```mermaid
flowchart LR
    J["Approved batch jobs"] -->|"POST /metrics/job/..."| PG["Pushgateway :9091"]
    P["Prometheus"] -->|"GET /metrics"| PG
    U["Unknown Pods"] -. "DENY" .-> PG
```

Pushgateway lets batch jobs push metric groups for Prometheus to scrape. Callers reaching the Pushgateway API can **create, modify, or delete metric groups**, making it a write surface.

| Caller | Permitted | Prohibited |
| --- | --- | --- |
| Specific batch writer | POST/PUT data for authorized jobs | Writing another team's metrics |
| Prometheus scraper | GET `/metrics` | DELETE/mutation |
| Grafana | Query Prometheus/backend | Calling Pushgateway directly |
| Unknown Pods | None | Everything |

**NetworkPolicy on TCP 9091 does not distinguish GET from POST.** To enforce read/write separation, add an L7 proxy/gateway checking Service paths/identities. Pushgateway is also commonly scraped with `honor_labels: true`; uncontrolled callers can **spoof `job`/`instance` labels** to misattribute data.

## 25. Federation `/federate`: Read-Only Yet Not Harmless

Federation lets a parent Prometheus GET `/federate?match[]=...` from a leaf Prometheus. It can expose:

- Service/cluster labels, IPs, and instance names.
- Series matching caller-supplied `match[]`.
- High-volume queries with broad selectors consuming CPU/RAM/network.

### Principles

1. Only approved parent Prometheuses may call a leaf's `/federate`.
2. Use TLS/auth and constrain incoming queries via gateway in multi-tenant setups.
3. Parents must use an agreed **metric allowlist**.
4. Do not rely on `match[]` on the parent as a defense for the leaf against another permitted client.
5. Limit request concurrency/size and monitor source query pressure.
6. Never open the leaf's full query API to callers needing only a small set of federated metrics.

Because Prometheus serves `/federate`, queries, and admin on the same web port, **separate L7 routing/auth** whenever federation rights differ from dashboard viewer rights.

## 26. Prometheus Query UI/API: Both Data and Resources Have Value

When `/api/v1/query` or `/api/v1/query_range` is exposed:

- Callers can view series, labels, metadata, and target topology.
- PromQL can read deep into retention that another user should not see.
- Broad regexes and long range queries can cause resource exhaustion.
- `/debug/pprof` and status endpoints can reveal runtime/host details.
- Unescaped user input embedded into query strings can lead to **PromQL injection** in custom applications.

**Protecting queries requires more than "read-only."** Enforce identity-based access, proper backend namespace/tenant separation, query concurrency/size/time limits, and gateway rate limits. Grafana permissions can restrict dashboards, but do not replace API authorization if Prometheus is directly reachable.

### Avoid

```text
Internet -> LoadBalancer:9090 -> Unauthenticated Prometheus UI/API
```

### Use Instead

```text
Approved users/VPN -> Query gateway (auth + roles + rate limits)
                    -> Prometheus ClusterIP (NetworkPolicy allows gateway)
```

If real row/series-level PromQL multi-tenancy is required, use a backend/query architecture supporting tenant isolation rather than assuming Prometheus basic-auth filters labels.

## 27. Administrative Endpoints: Off by Default, Enabled Under Change Control

Key flags:

```text
--web.enable-admin-api              # default false
--web.enable-lifecycle              # default false
--web.enable-remote-write-receiver  # default false
--web.enable-otlp-receiver          # default false
```

### Permission and Action Classification

| Route | Role | Control |
| --- | --- | --- |
| `/api/v1/query` | Read | Auth + query limits |
| `/-/healthy`, `/-/ready` | Health | Platform probes/authorized peers only |
| `/-/reload` | Config mutation when lifecycle enabled | Disable except for authorized controllers |
| `/-/quit` | Shutdown process when lifecycle enabled | Block from all callers except operator |
| `/api/v1/admin/tsdb/delete_series` | Delete series | Admin API disabled by default |
| `/api/v1/admin/tsdb/snapshot` | Snapshot impacting storage | Admin API disabled by default; authorized workflow |
| `/api/v1/write` | Remote Write ingest | Enable only with controlled use case |
| `/api/v1/otlp/v1/metrics` | OTLP/HTTP metrics ingest | Enable only with controlled use case |

**Never enable admin/lifecycle just to "check if it works" in production.** For reloads, use coordinated `SIGHUP`/config reloaders; if HTTP lifecycle is enabled, isolate the route via gateway, authenticate, and audit.

## 28. Remote Write Receiver: Ingest Gate Needs a Sender Allowlist

Prometheus supports a Remote Write receiver via `--web.enable-remote-write-receiver` (since 2.33). Default endpoint:

```text
POST /api/v1/write
```

This **is not** a Prometheus scrape target, and Prometheus documentation notes this receiver is not intended as an efficient replacement for scraping at large scale.

### Threat Model

- Authorized yet compromised sender → writes forged series.
- Unauthenticated sender → creates high-cardinality metrics, filling TSDB.
- Multiple HA senders using identical labelsets/timestamps → duplicate/out-of-order errors.
- Receiver disk full/OOM → disrupts both queries and local scraping.

### Guardrails

1. Leave **disabled** by default unless needed.
2. L7 gateway/mTLS/tokens to distinguish senders; network allowlist by Pods/namespaces/egress proxies.
3. Rate limits and request body caps per SLO.
4. Standardize `cluster`/`replica`/tenant identity labels; never trust labels instead of authentication.
5. Monitor ingest rate, TSDB head series, WAL, errors, and disk.
6. For high-scale ingestion, consider backends purpose-built for remote write rather than a single Prometheus server.

## 29. OTLP Receiver: Different Endpoint, Similar Security Requirements

Prometheus's native OTLP Metrics receiver (since 2.47) uses:

```text
--web.enable-otlp-receiver
POST /api/v1/otlp/v1/metrics
```

It accepts **OTLP/HTTP metrics**, not OTLP/gRPC 4317 or traces/logs. With a Collector:

```text
OTel SDK -> Collector OTLP/gRPC :4317
        -> Collector OTLP/HTTP exporter
        -> Prometheus :9090/api/v1/otlp/v1/metrics
```

**Same as Remote Write:** authenticate senders, keep the endpoint on private networks, cap ingest rate/body size, filter high-cardinality resource attributes, and watch Collector queues and receiver CPU/RAM/TSDB.

### Do Not Treat "Opening Port 9090 Once" as Sufficient

If Grafana is already allowed to reach Prometheus on port 9090, a default NetworkPolicy does not stop Grafana from POSTing to the receiver when the flag is on. Use **L7 gateway policies** or split query/ingest access across enforced control layers.

## 30. Untrusted Scrape Targets Can Corrupt Label Identity

Prometheus's security model assumes targets may be untrusted. Default scrape labeling helps prevent targets from claiming another object's `job`/`instance`; however:

```yaml
honor_labels: true
```

gives target labels precedence on collision with scraper-attached labels, serving special cases like Federation and Pushgateway. If misused on untrusted exporters:

- A source can claim another target's `job`/`instance`.
- Label contracts break, misrouting dashboards/alerts.
- Series identity collisions become hard to untangle.

**Do not enable `honor_labels: true` on all scrape jobs out of habit.** Keep it off by default for ordinary exporters and enable only with clear need and verified sources/labels.

### Service Discovery Is a Trust Boundary

If a user can edit Pod/Service annotations and Prometheus derives `__address__`/`__metrics_path__` from them, that user can steer where Prometheus connects. Separate Kubernetes resource edit rights, constrain discovery namespaces/labels, allowlist relabels, enforce network egress, and scope credentials.

## 31. Do Not Turn Kubernetes Relabeling into an Open Network Proxy

An annotation-selection example:

```yaml
scrape_configs:
  - job_name: app-discovery
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["apps"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

This config selects only Pods in `apps` with matching annotation and port name. **It provides no built-in security isolation**: anyone allowed to edit Pods in that namespace can alter annotations/ports/host networking depending on policy.

### Defense in Depth

- Admission policies/Pod Security Admission govern `hostNetwork`, privileged Pods, and host ports.
- RBAC restricts who can create/modify Pods, Services, and annotations.
- NetworkPolicy egress lets Prometheus reach only approved namespaces/Pods/ports.
- Ensure `__address__`, scheme, path, and port names never come from arbitrary user data when credentials are attached.
- Use separate scrape credentials per job/namespace rather than sharing one high-privilege token across all discovered targets.

**Target relabeling selects/transforms targets; it is neither a firewall nor strong authentication.**

## 32. Allowing OTLP Collector Access to a Dedicated Ingest Gateway

Goal: only Pods labeled `app=otel-collector` in namespace `telemetry` can reach the **ingest gateway** `app=metrics-ingest` in namespace `monitoring` on 8443.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: metrics-ingest-from-collectors
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      app: metrics-ingest
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: telemetry
          podSelector:
            matchLabels:
              app: otel-collector
      ports:
        - protocol: TCP
          port: 8443
```

**Important:** this policy applies only to the **gateway Pods**, not directly to Prometheus Pods. Add another policy allowing only the gateway to connect to Prometheus's internal port `9090`, while blocking direct ingress to Prometheus from Collectors and other workloads. The gateway still needs AuthN/AuthZ, method/path allowlists, TLS, and rate limits. If Collector egress is isolated, add a matching allow from `telemetry` to the gateway.

### Splitting Permissions by Path

```text
Gateway query:
  GET/POST /api/v1/query, /api/v1/query_range -> Grafana identities

Gateway ingest:
  POST /api/v1/otlp/v1/metrics -> OTel Collector identities
  POST /api/v1/write            -> Remote Write identities

Gateway admin:
  deny /api/v1/admin/*, /-/quit, /-/reload from normal clients
```

HTTP paths are **illustrative policy**; the gateway must reflect the exact allowed routes/methods of your running version. Reverse proxies must block direct bypasses, not just protect the public hostname.

## 33. Benefits of Separating the Query Gateway from the Ingest Gateway

```mermaid
flowchart LR
  G["Grafana / SRE"] -->|"AuthN, query-only"| Q["Query gateway :443"]
  C["OTel / Remote writers"] -->|"mTLS + quotas"| I["Ingest gateway :443"]
  Q -->|"Private API query"| P["Prometheus Server :9090"]
  I -->|"Private API ingest"| P
  P --> T["TSDB / WAL"]
  U["Unknown Pods/Internet"] -. "DENY" .-> P
```

Separating gateways means:

- Query clients never hold write tokens.
- Ingest clients never gain full-TSDB read access.
- Ingestion can enforce different request body caps/rate limits.
- Debug/admin paths can be blocked independently.
- The internal Prometheus web listener accepts only **gateway identities** and platform probes.

**If one Prometheus server handles both queries and ingestion, both workloads still contend for CPU/RAM/TSDB.** Splitting gateways improves access control, not database-level resource isolation.

## 34. Prometheus Self-Scrape and Monitoring Loops

When Prometheus scrapes itself at `127.0.0.1:9090/metrics`:

```yaml
scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Loopback within the same Pod/network namespace **behaves differently** from Pod-to-Pod traffic. Once HTTPS/mTLS is enabled across the web listener, plain HTTP self-scraping fails; update `scheme`, TLS config, and auth, or use an appropriately protected runtime route/listener.

### Independent Monitoring Remains Essential

If the Prometheus server crashes or loses all network access via a bad deny rule, it **cannot send its own final alert**. Another Prometheus or platform monitor must scrape/query server health independently, with proper permissions and network allows.

## 35. Alertmanager Has Separate HTTP and Gossip Ports

Prometheus sends alerts to Alertmanager over its HTTP API, typically TCP `9093`. In Alertmanager HA, replicas also exchange state via cluster gossip (commonly **9094 TCP/UDP** by default, configurable by flags).

```text
Prometheus -> Alertmanager:9093/TCP      (alert delivery)
SRE/Grafana -> Alertmanager API/UI       (auth/query/silence policy)
Alertmanager peer <-> peer:9094/TCP+UDP  (HA gossip if enabled)
Alertmanager -> SMTP/Slack/Pager service (notification egress)
```

If default-deny opens only `9093`, an HA Alertmanager cluster loses gossip and notification egress even while Prometheus successfully submits alerts. **Never open `9094` cluster-wide/to the Internet**; only approved peers need that traffic.

## 36. Remote Backends, Object Storage, and Sidecars Need a Network Inventory

When using Thanos/Mimir/Cortex, Remote Write, Agent, or object storage:

- Prometheus/Agent → remote write receiver needs TLS/authorization + egress.
- Sidecar → object storage needs dedicated egress and credentials, not a wildcard 443 rule.
- Query frontend/gateway → stores may use deployment-defined HTTP/gRPC ports.
- Ruler/Alertmanager/notification webhooks have their own dependencies.
- Object storage endpoints can change IPs; FQDN-based egress needs CNI/gateway support.

**The network matrix must match actual architecture.** Do not open ports 10901 or 4317 in production if your deployment does not run those components.

## 37. Service Discovery and `kube-apiserver` Are Sensitive Control Paths

Kubernetes SD relies on watch/list APIs. When the network blocks the API, Prometheus stops seeing new targets, fails to update rescheduled Pod IPs, or serves stale discovery caches.

### Diagnostic Steps

1. Inside an authorized Pod/ServiceAccount, verify DNS for `kubernetes.default.svc`.
2. Distinguish **connection timeout/refused** from HTTP `401/403`.
3. Inspect ServiceAccount mounts, tokens, and `list/watch` RBAC for the right resources.
4. Check CNI egress policies and API endpoint location.
5. Inspect Prometheus service discovery logs/targets and relabel output.
6. After opening network access, verify new targets update—not merely `kubectl get pods` succeeding from a laptop.

**Reading the Kubernetes API from a laptop does not prove the Prometheus Pod can connect.** Test from the protected namespace/network identity.

## 38. NetworkPolicy Exceptions for Nodes and `hostNetwork`

Per [Kubernetes docs](https://kubernetes.io/docs/concepts/services-networking/network-policies/), traffic from the Pod's own node has exceptions, and behavior with `hostNetwork` Pods is **implementation-specific**. Additionally:

- Kubelet probes originate from the node along paths NetworkPolicy may not block like regular Pod traffic.
- `hostNetwork` Pods may appear as node-IP traffic rather than Pod label identities.
- `ipBlock` combined with ClusterIP/NodePort/DNAT behaves according to plugin/datapath details.
- Creating a NetworkPolicy object does not guarantee enforcement if the CNI lacks support.
- Connections already established before a policy change may persist briefly depending on implementation.

For node exporter, host metrics, and node administrative APIs, pair with **host firewalls/cloud security groups/CNI host policies** and test from untrusted network zones.

## 39. Standard NetworkPolicy Does Not Support FQDNs, TLS Identities, or HTTP Methods

Basic NetworkPolicy selects peers via `namespaceSelector`, `podSelector`, and `ipBlock` with `port`/`protocol`. The following fields are **INVALID pseudocode**:

```yaml
# DO NOT APPLY: illustrates things standard NetworkPolicy does not understand.
to:
  - fqdn: metrics.example.invalid
allowedPaths:
  - /api/v1/query
requireTLSClientSAN: grafana
```

FQDN filtering, L7 methods/URLs, TLS identities, and service-aware egress require CNI extensions, gateways, or service meshes whose versions/behaviors vary. Never paste pseudocode into real YAML.

## 40. DNS, Redirects, and Service IPs Change Destinations

When Prometheus scrapes a hostname:

1. DNS resolution to the resolver must be permitted.
2. TLS certificate SAN/CA must match the configured server name.
3. Egress policies must apply to the final IP resolved through CNI, including Service DNAT.
4. `follow_redirects: false` in scrape config reduces unintended redirect hopping.
5. If using a proxy, credentials must never forward automatically to hosts outside the allowlist.
6. Monitor target/hostname changes, redirect errors, and DNS failures before widening rules.

**TLS server verification and destination network allowlists answer two different questions.** A server presenting a valid certificate does not mean every HTTPS destination is authorized.

## 41. Guardrails for Untrusted Scrape Endpoints

Even a network-restricted endpoint can fail or be compromised and emit massive payloads.

```yaml
scrape_configs:
  - job_name: user-managed-exporters
    scrape_interval: 30s
    scrape_timeout: 10s
    metrics_path: /metrics
    sample_limit: 10000
    body_size_limit: 16MB
    label_limit: 40
    target_limit: 100
    honor_labels: false
    follow_redirects: false
    static_configs:
      - targets:
          - demo-exporter.apps.svc.cluster.local:8080
```

**Values are illustrative.** Verify Prometheus version/schema before use. Exceeding `sample_limit` causes the **entire scrape to fail**, with no guarantee of ingesting the first 10,000 samples.

| Guardrail | What It Caps | What It Does Not Replace |
| --- | --- | --- |
| `sample_limit` | Post-metric-relabel samples exceeding threshold | Network access restrictions |
| `body_size_limit` | Overly large scrape bodies | Exporter authentication |
| `label_limit` | Too many labels on a sample | Label identity verification |
| `target_limit` | Too many targets post-relabel | SD edit permissions |
| `scrape_timeout` | Slow/hanging exporters | Data completeness guarantees |
| `honor_labels: false` | Prevents source overriding scraper identity | All poisoning defenses |

**Do not raise limits as a first reaction** when an exporter emits abnormal data. Measure payload sizes, rates, series counts, and contact the owner first.

## 42. Never Put Secrets/PII into Labels or Instrumentation

```text
Dangerous:
http_requests_total{user_email="person@example.invalid"}
http_requests_total{session_token="SECRET"}
http_requests_total{request_id="unique-every-request"}

Safer:
http_requests_total{service="orders",route="/orders/{id}",code="200"}
```

### Dual Risk

- **Security:** labels can be read via Prometheus API, Grafana, snapshots, alert annotations, and remote backends.
- **Performance:** dynamic values explode time-series cardinality, TSDB RAM, and WAL size.

Filter at instrumentation/SDKs first; metric relabeling runs **after the body is scraped**, and write relabeling runs **after local ingestion**. Dropping at `remote_write` **does not prevent** sensitive data from traversing the exporter and local Prometheus TSDB.

When discovering a metric containing a secret, stopping scrapes **does not erase already-ingested history**. Rotate the secret, locate copies across TSDB/remote/backups, and follow incident policy; never call Admin API delete without change approval.

## 43. Lab A — Drawing a Network Matrix Before Blocking Traffic

**Goal:** avoid designing denies by guesswork. The lab uses four components:

```text
Namespace monitoring-lab:
  prometheus-lab (TCP 9090)
  blackbox-lab   (TCP 9115)

Namespace apps-lab:
  checkout-lab   (TCP 8080, GET /metrics)

Namespace telemetry-lab:
  collector-lab  (OTLP HTTP egress)
```

### Tasks

1. Identify callers for each endpoint.
2. Document initiated flows and HTTP response directions.
3. Specify permissions for **Prometheus → checkout**, **Prometheus → blackbox**, **Blackbox → approved target**.
4. Determine whether Grafana actually exists in the lab; if not, do not open the query port for Grafana.
5. Document DNS/API server egress and who owns exceptions.
6. Populate the table:

| Source Identity | Destination Identity | Protocol/Port | Purpose | Expected Result |
| --- | --- | --- | --- | --- |
| prometheus-lab | checkout-lab | TCP 8080 | Scrape | ALLOW |
| prometheus-lab | blackbox-lab | TCP 9115 | Probe | ALLOW |
| blackbox-lab | approved endpoint | TCP 443 | Outbound probe | ALLOW |
| unknown-pod | checkout-lab | TCP 8080 | None | DENY |
| unknown-pod | prometheus-lab | TCP 9090 | Unauthorized query/ingest | DENY |

**Principled answer:** the matrix records only flows with valid use cases. Never open "monitoring namespace to every Pod/port" when only `checkout:8080` needs scraping.

## 44. Lab B — Verifying Policy Selectors Before Applying

**Prerequisites:** `monitoring-lab` and `apps-lab` namespaces with dedicated Pod labels in an authorized lab cluster.

### Read-Only Checks

```bash
kubectl get namespaces --show-labels
kubectl -n monitoring-lab get pods --show-labels
kubectl -n apps-lab get pods --show-labels
kubectl -n apps-lab get networkpolicies
```

### Observations

If a policy specifies `namespaceSelector.kubernetes.io/metadata.name: monitoring` while the actual lab namespace is `monitoring-lab`, the rule **misses the namespace**. If `spec.podSelector` fails to match the checkout Pod, the policy **fails to isolate that Pod**, which is more dangerous than an overly strict deny rule.

### Client-Side Structural Validation on a Lab File

```bash
# Client-side parse/validate only; creates no resources.
kubectl apply --dry-run=client -f networkpolicy-lab.yaml
```

**YAML validation does not test CNI enforcement.** Runtime positive/negative tests remain mandatory.

## 45. Lab C — AND vs. OR in NetworkPolicy Peers

### AND Case: Correct for Matching Both Pod and Namespace

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: monitoring-lab
    podSelector:
      matchLabels:
        app: prometheus
```

One element in `from` holds **both selectors**. Only `app=prometheus` Pods in `monitoring-lab` are allowed.

### OR Case: Broader Than Intended

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: monitoring-lab
  - podSelector:
      matchLabels:
        app: prometheus
```

Two `from` elements form an **OR**: allowing every Pod in `monitoring-lab` OR every `app=prometheus` Pod in **the policy's namespace**. Many readers mistakenly interpret this as AND.

### Exercise

The policy lives in namespace `apps-lab`. Can a Pod labeled `app=frontend` in `monitoring-lab` connect?

**Answer:** With the OR configuration, **yes**, because the `namespaceSelector` branch matches the entire namespace even though the Pod lacks `app=prometheus`. With the AND configuration, **no**.

## 46. Lab D — Running Positive/Negative Traffic Tests Without Harming Production

**Strictly inside a lab cluster** whose CNI enforces policies, use an approved debug Pod with `curl`/`wget`. Never use production containers as network test tools.

### Positive Test

From a Pod with the **Prometheus lab** identity, GET the exporter:

```bash
# Substitute real Service name and authorized lab Pod.
curl -fsS --connect-timeout 3 --max-time 6 \
  http://checkout-metrics.apps-lab.svc.cluster.local:8080/metrics
```

### Negative Test

From a Pod **outside the allowlist**, try the same TCP port. Expect the connection to fail to establish or be blocked by the CNI/gateway. Do not treat an HTTP `403` as proof of NetworkPolicy denial—`403` usually comes from an **application/proxy that already received the request**, whereas NetworkPolicy blocks at L3/L4.

### Why Test DNS Separately?

If `nslookup` is blocked while a direct Pod TCP IP is reachable, DNS egress is denied rather than app ingress. If TCP times out from an allowed Pod while DNS resolves, inspect ingress/egress policies, CNI logs, and Service endpoints.

### Results to Save

| Test | Expected | Observed | Interpretation |
| --- | --- | --- | --- |
| Approved Pod → exporter:8080 | Allow | HTTP 200 metrics | Scrape path intact |
| Unapproved Pod → exporter:8080 | Deny | Timeout/reject | CNI policy enforced |
| Prometheus → DNS:53 | Allow | Resolves cleanly | DNS not broken |
| Prometheus → Kubernetes API:443 | Allow | TLS/HTTP auth response | Network path open; RBAC tested separately |

**Never send high-volume traffic** to "stress-test the firewall"; the lab needs only small targeted requests.

## 47. Lab E — Distinguishing NetworkPolicy Denials from HTTP 401/403

Review these symptoms:

| Observation | First Likelihood | Next Check |
| --- | --- | --- |
| DNS timeout | DNS egress denied | DNS targets, UDP/TCP 53, NodeLocal cache |
| TCP connect timeout | L3/L4 block, routing, app not listening | NetworkPolicy, CNI flows, target port |
| TLS handshake failed | Certificate/SNI/CA/mTLS | Server SAN, client cert, TLS settings |
| HTTP 401 | Missing or invalid authentication | Token/Basic Auth/gateway logs |
| HTTP 403 | Identity present yet unauthorized | L7 authorization or Kubernetes RBAC |
| HTTP 404 | Wrong path/proxy rewrite or disabled route | URL, process flags, gateway policy |
| HTTP 429 | Rate limit/quota | Gateway counters, sender throughput |
| HTTP 5xx | Receiver/exporter/proxy error | Resource pressure and backend logs |

### Question

If `up=0` and scrape logs show `403 Forbidden`, should you add `0.0.0.0/0` to egress?

**No.** HTTP `403` shows the request reached an HTTP component and was denied, so inspect tokens/permissions/gateway logic first. Widening network rules will not fix the cause and increases attack surface.

## 48. Lab F — Protecting Pushgateway with Two Distinct Permission Levels

A batch job needs to push metrics, and Prometheus needs to scrape `/metrics`.

### Sample Threat Review

```text
Writer identity: batch-job-orders
Action: POST/PUT /metrics/job/orders
Scope: orders job only; cannot delete other teams' jobs

Reader identity: prometheus-server
Action: GET /metrics

Unknown identity: DENY
```

NetworkPolicy can allow both identities to Pushgateway port 9091, but **cannot distinguish HTTP methods**. For real read/write separation, add an L7 proxy/gateway checking paths/methods/tokens or an equivalent architecture.

### Negative Test in Lab

Attempt **GET `/metrics`** from an identity outside the allowlist to verify network denial. Never test `DELETE` on real metric groups or push fake metrics to production Pushgateways.

## 49. Lab G — Blackbox Exporter and Path Restrictions

**Goal:** prove that blocking only inbound Blackbox traffic is insufficient.

Given a probe module for HTTPS `approved.example.invalid` (hypothetical target). Three paths are required:

```text
1) Prometheus -> Blackbox HTTP :9115
2) Blackbox -> DNS resolver :53
3) Blackbox -> approved HTTPS target :443
```

Blocking path 1 causes Blackbox scraping (`up`) to fail. Blocking only path 3 leaves Blackbox reachable while `probe_success` drops to 0. Allowing all outbound destinations lets anyone able to alter targets use Blackbox as an unintended proxy.

### Answer

Allow ingress only from Prometheus **and** egress only to approved destinations/DNS; protect permissions to modify probe target lists, modules, and credentials. Never use private subnet wildcards when only specific peers are needed.

## 50. Lab H — Reviewing a Policy That Looks Tight Yet Is Insufficient

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-monitoring-namespace
  namespace: apps-lab
spec:
  podSelector:
    matchLabels:
      app: checkout
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring-lab
      ports:
        - port: 8080
          protocol: TCP
```

### Reading the Risks Correctly

1. Any Pod in `monitoring-lab` can call `checkout:8080`, not just Prometheus.
2. If `8080` serves `/admin`, NetworkPolicy does not block that HTTP path.
3. If checkout receives calls from node/`hostNetwork`, CNI exceptions apply.
4. If the CNI lacks enforcement, the API still accepts the YAML.
5. If another NetworkPolicy allows broader access, rules **union** rather than narrowing.
6. If Prometheus egress is isolated, matching source allows are needed.

**Design fix:** add `podSelector` inside the same `from` element, split metrics onto a dedicated listener/port or add L7 auth, inspect all policies selecting the Pod, and test from both approved and unapproved Pods.

## 51. Runbook A — Mass Exporter `up=0` After Default-Deny

**Symptoms:** immediately after a NetworkPolicy change, targets in namespace `apps` simultaneously drop to `up=0`.

### Triage

1. Confirm policy rollout time and list of affected targets.
2. Check `/targets`/`/api/v1/targets` on Prometheus: timeout, connection refused, 401/403, or invalid metrics?
3. Inspect `kubectl get networkpolicies -A` for all policies selecting Prometheus and exporters.
4. Compare actual namespace labels and Pod labels, especially `namespaceSelector` + `podSelector`.
5. Check both source egress and destination ingress. Allowing one side fails if the other side is isolated.
6. Verify exporter listen address/port and Kubernetes Service endpoints.
7. If service names fail to resolve, shift investigation to DNS.
8. If one job fails while another succeeds, compare target ports/namespaces rather than rolling back everything blindly.
9. Cross-check positive tests in lab; never widen broad CIDRs by guesswork.
10. On recovery, verify fresh data points arrive and alerting rules remain intact.

### Useful PromQL

```promql
up{job=~".*exporter.*"} == 0
sum by (job) (up == 0)
scrape_duration_seconds{job=~".*exporter.*"}
```

**`up=0` does not distinguish NetworkPolicy blocks from exporter crashes.** Combine HTTP/scrape error reasons, network flow logs, and Pod events.

## 52. Runbook B — Blocking Egress Breaks Prometheus DNS

**Symptoms:** hostname-based targets fail en masse with `no such host`/`lookup timed out`, while direct Pod IP tests succeed.

### Checks

1. Check `/etc/resolv.conf` on a lab debug Pod (avoid reading secrets in production).
2. Identify DNS implementation: CoreDNS Service, NodeLocal DNSCache, or another provider.
3. Verify DNS resolver IP and actual Pod/DaemonSet labels.
4. Ensure both UDP **and** TCP 53 are allowed from Prometheus when egress is isolated.
5. Check NetworkPolicy CNI and DNAT behavior for DNS ClusterIP.
6. Check DNS health/latency from an authorized source.
7. Allow only the exact resolver, never all egress to `kube-system`.

### What Not to Do

Never convert all `targets: ["10.x.x.x:port"]` from DNS to hardcoded IPs as a permanent fix. Dynamic Pod IPs break monitoring on rescheduling; fixing the DNS policy solves the root cause.

## 53. Runbook C — Kubernetes SD Returns 403 or Times Out

**Symptoms:** Prometheus logs report Kubernetes API forbidden or cannot list/watch Pods.

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| TCP timeout | Egress/network route/firewall | Check API endpoint, CNI/egress policy |
| TLS x509 error | CA/server name/clock | Fix TLS trust and token mount |
| HTTP 401 | Bad/expired/wrong-audience SA token | Check token lifecycle |
| HTTP 403 | RBAC missing `list/watch` | Check scoped Role/ClusterRole/Binding |
| HTTP 200 yet empty targets | Discovery selectors/relabeling | Check namespace selectors and relabel output |

### Checking RBAC with Proper Identity (Only When Impersonation Is Permitted)

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prometheus \
  -n apps
```

If you lack impersonation rights, the command fails due to **impersonate permission**, not necessarily because the ServiceAccount lacks `list pods`. Use the platform team's approved identity verification workflow.

**Never grant `cluster-admin` to fix a network timeout.**

## 54. Runbook D — Exporter `/metrics` Exposed Publicly or Reachable Unintentionally

**Symptoms:** an authorized network scan detects TCP 9100/8080 or an HTTPS metrics endpoint on a public IP/ingress.

### Response

1. Identify the exposure vector: LoadBalancer, NodePort, Ingress, `hostPort`, `hostNetwork`, or firewall.
2. Assess exposure duration, reachability scope, exposed labels/metadata, and access logs.
3. For host/node listeners, fix security groups/node firewalls or port bindings/publishing.
4. For Pods/Services, fix Service type, Ingress routes, namespace/Pod policies, and CNI enforcement.
5. If the endpoint carried secrets/PII, trigger the incident process and rotate affected secrets; closing the public route **does not erase already-read data**.
6. Re-test from both approved and unapproved networks; keep secret-free evidence.
7. Confirm Prometheus continues scraping cleanly after narrowing exposure.

**Never delete the exporter and consider it fixed** if the root cause is a wildcard firewall or public Ingress route.

## 55. Runbook E — TLS/mTLS/Auth Causes Exporter to Return 401/403

**Symptoms:** after enabling TLS or proxy auth, Prometheus scrapes fail.

### Checks

1. Verify full URL components: `scheme`, `host`, `port`, `metrics_path`.
2. Confirm the reverse proxy routes `GET /metrics`.
3. Verify TLS CA/server SAN and valid client cert/private key.
4. Verify Bearer token/Basic Auth mount path and file read permissions.
5. Check whether the gateway policy matches client identity, audience, and path.
6. Check logs for `401` (authentication), `403` (authorization), or handshake failure.
7. Check token/cert rotation and clocks; never log tokens.
8. After fixing, verify `up=1` and data freshness.

### Do Not Do

Never disable TLS verification, turn off authentication, or create a shared `admin` token across all exporters as a workaround.

## 56. Runbook F — Query API Reachable Beyond Intended Policy

**Symptoms:** a workload outside Grafana/monitoring can read `/api/v1/query` or `/api/v1/targets`.

### Investigation

1. Determine whether the caller used Pod IP, ClusterIP, Ingress, NodePort, port-forward, or a proxy route.
2. Inspect all NetworkPolicies selecting Prometheus Pods; did an old policy **union-allow** extra traffic?
3. Check whether a direct Service/Ingress to the Pod bypasses the query gateway.
4. Verify CNI enforcement on the live traffic path.
5. Check load balancers/cloud SGs, `hostNetwork`, and node traffic.
6. Check Prometheus web auth and L7 gateway authorization—do they separate user queries from ingest?
7. Narrow flows, re-test with an unauthorized identity, and monitor query availability.
8. Search for signs of out-of-scope queries and open an incident review if needed.

**Port-only NetworkPolicy is insufficient** when query callers share a port with receiver/admin routes; audit L7 path policies.

## 57. Runbook G — Blackbox/SNMP Exporter Used to Probe Out of Scope

**Symptoms:** exporter logs/egress flow records show probes hitting subnets/hosts outside approved inventory.

### Action

1. Identify which caller invoked `/probe` and who can edit targets/modules.
2. Restrict inbound strictly to approved Prometheus/automation identities.
3. Restrict exporter egress to approved subnets/ports or an egress gateway.
4. Check whether probe modules hold sensitive credentials/authorization.
5. Revoke/rotate any credentials potentially sent to unintended endpoints.
6. Audit redirect/DNS resolution/HTTP proxy behaviors.
7. Enforce ownership and allowlist change control for new targets.
8. Monitor exporter probe volumes/targets and unexpected egress.

Do not edit only `scrape_configs`, because the exporter API itself may remain directly reachable.

## 58. Runbook H — OTLP or Remote Write Receiver Causing Abnormal Series Growth

**Symptoms:** after enabling an ingest endpoint, Prometheus RSS/WAL/PVC grow, queries slow down, or `429/5xx` appear.

### Checks

1. Verify which flag is enabled: `--web.enable-otlp-receiver` or `--web.enable-remote-write-receiver`.
2. Audit which source identities can actually reach the ingress gateway.
3. Inspect request rates/body sizes, HTTP statuses, batches/retries, and sender queues.
4. Check `prometheus_tsdb_head_series` and series creation/removal rates.
5. Inspect uncontrolled resource/metric labels (request IDs, Pod UIDs, self-assigned tenants).
6. Check duplicate/OOO errors from multiple senders sharing labelsets.
7. Tighten source allowlists/quotas and label transforms at the Collector/SDK.
8. If sustained ingest exceeds receiver capacity, scale the backend or change ingest architecture.
9. On recovery, verify query correctness and ensure data gaps remain within SLO.

**Never fix by deleting the WAL or raising queues indefinitely.** Fix the traffic source and ingestion budget.

## 59. Runbook I — Alertmanager Has Alerts Yet Fails to Send Notifications

**Symptoms:** Prometheus evaluates alerting rules cleanly and Alertmanager receives alerts, yet on-call receives no pages.

### Diagnose Three Flows

1. **Prometheus → Alertmanager :9093**: can it reach the API?
2. **Alertmanager ↔ Alertmanager :9094 TCP/UDP** (if HA): are gossip/cluster peers healthy?
3. **Alertmanager → notification provider**: do DNS, TLS, SMTP/HTTPS egress, tokens, and quotas work?

`/-/ready` on one Alertmanager replica does not prove external webhook/mail delivery works. Check notification failed/retried counters, provider status, silences/route configs, and access controls.

### Do Not Open Blindly

Never allow all TCP/UDP egress to fix a `403` webhook; verify certificates, token/tenant permissions, and exact destinations.

## 60. Runbook J — NetworkPolicy Exists Yet Traffic Still Passes

**Symptoms:** YAML policy exists, yet negative tests from an unauthorized Pod still connect.

### Cause Checklist

1. Does the CNI actually enforce NetworkPolicy, or only store the API object?
2. Is the policy in the right `namespace`, and does `spec.podSelector` match the target Pod?
3. Does **another** NetworkPolicy allow that traffic (union of allows)?
4. Were `namespaceSelector` and `podSelector` split into two OR elements?
5. Did the caller traverse the Pod network or a host/node/`hostNetwork`/Ingress path?
6. Did traffic hit Pod IP, ClusterIP, or node IP via DNAT?
7. Did the test reuse a pre-existing connection? Open a fresh connection to test.
8. Has the CNI finished programming rules (eventual enforcement delay)?
9. Do NodeLocal DNS/cache or kubelet paths have exceptions?
10. Did you check CNI flow logs/host firewalls instead of relying solely on `kubectl get networkpol`?

**Conclusion:** Kubernetes API acceptance of a NetworkPolicy is not proof that a path is blocked. Only negative tests and data-plane logs prove enforcement within the tested scope.

## 61. Security Observability: Monitoring Policies, Traffic, and Data Together

Locking down the network while losing `/metrics` blinds operations. Measure **security** and **observability** simultaneously.

| Layer | Telemetry | Purpose |
| --- | --- | --- |
| Network/CNI | Allowed/denied flows by source/destination/port | Are policies taking effect? |
| DNS | DNS query success, latency, failures | Did egress deny break service discovery? |
| TLS/Auth | TLS handshakes, 401/403, and cert expiry | Credential or gateway policy errors? |
| Prometheus scrape | `up`, `scrape_duration_seconds` | Are targets scraping cleanly? |
| SD | Discovered/active target counts, Kubernetes watch errors | Did targets vanish due to network/RBAC? |
| Prometheus web | HTTP requests by route/status/duration | Anomalous query/ingest/admin access? |
| TSDB | `prometheus_tsdb_head_series`, append rate, WAL/disk | Is ingest causing cardinality pressure? |
| Remote Write | Pending, send retries/failures, timestamp lag | Is remote backend egress failing? |
| Collector/OTLP | Accepted/rejected metric points, exporter queue | Is the push pipeline healthy? |
| Alertmanager | Delivery failures, gossip peers, silences | Is the notification path clear? |
| Independent monitor | API endpoints/heartbeats/expected targets | Did Prometheus itself lose alerting ability? |

### Reference Queries

```promql
# Failing scrape targets.
sum by (job) (up == 0)

# Active TSDB series (watch cardinality).
prometheus_tsdb_head_series

# Churn: series created in 15 minutes.
increase(prometheus_tsdb_head_series_created_total[15m])

# Target scrapes exceeding sample limit (version-dependent).
increase(prometheus_target_scrapes_exceeded_sample_limit_total[15m])

# Blackbox targets failing probes (if job has this metric).
probe_success{job="blackbox-approved"} == 0
```

**Self-metric names vary by version and config.** An empty query does not automatically mean 0; inspect actual `/metrics`, scrape sources, and rule selectors.

### Sample Alert When Multiple Exporters Fail Together

```yaml
groups:
  - name: monitoring-network-health
    interval: 1m
    rules:
      - alert: MultipleExporterScrapesFailed
        expr: |
          sum by (job) (up{job=~".*exporter.*"} == 0) > 5
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Multiple exporters in one job failed scraping simultaneously"
```

This is **an example only**; adjust the threshold of 5 for target count and maintenance schedules. If Prometheus itself goes down, it will not evaluate this rule—keep independent monitors and CNI/gateway signals.

## 62. Rollback-Capable Network Hardening Process

```mermaid
flowchart TD
  A["Inventory endpoints, owners, ports, identities"] --> B["Draw traffic matrix and SLOs"]
  B --> C["Choose CNI support, policies, and L7 gateway"]
  C --> D["Validate YAML + labels + namespaces"]
  D --> E["Canary in lab namespace/Pod"]
  E --> F["Positive + negative tests"]
  F --> G{"Scrape + query + alerts all healthy?"}
  G -->|No| H["Rollback policy in source-of-truth"]
  G -->|Yes| I["Roll out by namespace group"]
  I --> J["Monitor traffic denies and missing metrics"]
```

### Pre-Rollout

1. Assign an owner and change window; ensure emergency access still works if Prometheus loses network access.
2. Inventory all app exporters, node exporters, KSM, Blackbox/SNMP, Pushgateway, Prometheus, Grafana, Alertmanager, Kubernetes API, DNS, Remote Write/OTLP, and active sidecars.
3. Record **source/destination Pod labels/namespace labels**, ports/protocols, URL paths, and permission groups.
4. Verify CNI policy support, `hostNetwork` behavior, and network topology.
5. Design default-deny **first**, then add use-case allows, **never applying production deny before verifying all required allows**.
6. Validate with `kubectl --dry-run` and approved policy linters/admission tools.
7. Prepare dashboards for scrape target counts, CNI denies, DNS/API failures, and rollback triggers.

### Staged Rollout

1. Apply to a **lab** namespace with synthetic targets.
2. Run positive tests from approved callers and negative tests from unapproved callers.
3. Canary in one authorized real workload namespace rather than the entire fleet at once.
4. Observe across multiple scrape cycles and SD refreshes, not just a single `up=1`.
5. Confirm recording/alerting rules lose no series and Grafana queries and Alertmanager notifications remain stable.
6. Confirm Remote Write/OTLP queues do not grow after restricting/opening egress.
7. Document test results and any exceptions with owners and expiry dates.
8. Roll out remaining scopes via GitOps/change management.

### Rollback

Roll back to the **approved policy revision** in source-of-truth rather than randomly deleting NetworkPolicies in production namespaces. If a deny policy interrupts monitoring, preserve logs via an independent channel to verify the cause. Restoring network paths does not backfill samples missed while exporters were unreachable; document data gaps and SLO impact.

## 63. Self-Assessment Exercises with Answers

### Exercise 1 — Can Exporter `/metrics` Be Public Just Because It Is Read-Only?

**Answer:** No. Metrics/labels expose infrastructure details and risk resource exhaustion under rapid scraping. Only trusted scrapers should have access, protected by network/auth/TLS per threat model.

### Exercise 2 — Which Direction Does a Prometheus Scrape Connection Go?

**Answer:** Prometheus **initiates** the connection to the exporter (TCP GET), and the exporter replies over that connection. NetworkPolicy requires source egress and destination ingress when Pods are isolated.

### Exercise 3 — Does Blocking Prometheus Ingress Block Exporter Scraping?

**Answer:** Not necessarily. Prometheus is the **source** of scrapes; protecting exporters requires destination ingress controls and Prometheus egress controls, not just locking down Prometheus's own HTTP API.

### Exercise 4 — What Is the Default `NetworkPolicy` State When a Namespace Has No Policies?

**Answer:** Pods are normally **non-isolated** in any direction not selected by a policy. The CNI must enforce NetworkPolicy for rules to take effect.

### Exercise 5 — Does an Explicit Deny Rule Override Allow Rules in NetworkPolicy?

**Answer:** Not in standard NetworkPolicy. Allows from policies selecting the same direction form a **union**; you must edit/remove the unwanted allow source.

### Exercise 6 — What Do `namespaceSelector` and `podSelector` in the Same `from` Element Mean?

**Answer:** **AND**: both the namespace and the Pod must match simultaneously.

### Exercise 7 — What Do `namespaceSelector` and `podSelector` in Two Separate `from` Elements Mean?

**Answer:** **OR**: one branch matches the entire namespace, the other matches Pods in the policy's default scope. This can unintentionally widen access.

### Exercise 8 — When Blocking Prometheus Egress, What Breaks First?

**Answer:** DNS, Kubernetes API discovery, exporters, Alertmanager, and remote storage. Inventory every dependency.

### Exercise 9 — Is Opening Only UDP 53 Enough for DNS?

**Answer:** Not guaranteed. DNS may fall back to TCP, and NodeLocal DNSCache/Service IPs require accurate identity/topology matching.

### Exercise 10 — Kubernetes ServiceAccount Has Enough RBAC, Yet API Discovery Times Out?

**Answer:** Likely a network/CNI/firewall issue; RBAC does not fix timeouts. Check API endpoint egress, DNS, and routing first.

### Exercise 11 — Kubernetes API Returns `403 Forbidden`; Should You Open All Ports?

**Answer:** No. HTTP 403 proves traffic reached an HTTP component yet lacked authorization; inspect Roles/RoleBindings/identities.

### Exercise 12 — Why Is Allowing TCP 9090 Alone Insufficient for Access Control?

**Answer:** Port 9090 serves query/admin/ingest routes together. NetworkPolicy cannot filter HTTP paths/methods. Use an L7 gateway and disable unneeded routes.

### Exercise 13 — Should `--web.enable-admin-api` Be Enabled Publicly?

**Answer:** No. It enables data-deleting administrative APIs; leave disabled by default and enable only under approved workflows with strict access controls.

### Exercise 14 — What Does `--web.enable-lifecycle` Affect?

**Answer:** Enables `/-/reload` and `/-/quit` over HTTP; restrict path/method access or keep disabled if unneeded.

### Exercise 15 — Is `--web.config.file` the Normal Prometheus YAML Config?

**Answer:** No. It is a **separate web config** for TLS/basic auth validated with `promtool check web-config`; `prometheus.yml` is validated with `promtool check config`.

### Exercise 16 — Does TLS/mTLS Replace NetworkPolicy?

**Answer:** No. TLS verifies/encrypts connections, whereas NetworkPolicy governs Pod/IP/port flows and L7 auth/ACLs govern path/method permissions. Combine the layers.

### Exercise 17 — Does `insecure_skip_verify: true` Fix x509 Errors Safely?

**Answer:** It skips server verification and weakens security; do not use it. Fix CA bundles, certificate SANs/hostnames, clocks, and trust chains.

### Exercise 18 — Node Exporter Uses `hostNetwork`; Is a Pod-Only NetworkPolicy Enough?

**Answer:** Not guaranteed. CNIs may treat `hostNetwork` as node traffic; pair with node firewalls, SGs/ACLs, CNI host policies, and negative tests.

### Exercise 19 — What Is the Risk of Blackbox Exporter Taking `target` from a URL?

**Answer:** Callers allowed to invoke it can make the exporter connect to unintended destinations; restrict ingress, egress, target allowlists, modules, and credentials.

### Exercise 20 — Must SNMP Exporter Be Protected in Both Directions?

**Answer:** Yes. Prometheus → SNMP exporter HTTP and SNMP exporter → devices UDP/161 both need policies/ACLs; never allow arbitrary devices.

### Exercise 21 — Is Pushgateway Strictly for GET Metrics?

**Answer:** No. It supports pushing/mutating metric groups; writers and readers need distinct L7 permissions. Port-based NetworkPolicy cannot distinguish POST from DELETE.

### Exercise 22 — Why Is `honor_labels: true` Risky?

**Answer:** It lets exporter labels override scraper labels on collision; untrusted exporters can spoof `job`/`instance` identities. Use deliberately only for Federation/Pushgateway.

### Exercise 23 — Is Read-Only Federation `/federate` Completely Harmless?

**Answer:** No. It can expose series/labels and incur heavy query/serialization load; enforce auth, source allowlists, and budgets.

### Exercise 24 — What Enables the Remote Write Receiver?

**Answer:** `--web.enable-remote-write-receiver` on endpoint `POST /api/v1/write`. Leave disabled by default unless there is a clear use case.

### Exercise 25 — Does the OTLP Metrics Receiver Share the Same Protocol as Remote Write?

**Answer:** No. OTLP/HTTP metrics use `POST /api/v1/otlp/v1/metrics` with `--web.enable-otlp-receiver`; Remote Write uses a different payload/route.

### Exercise 26 — Should You Open 443 to `0.0.0.0/0` to Fix a Remote Write 403?

**Answer:** No. HTTP 403 indicates authorization/quota/gateway denial. Opening the entire Internet widens the attack surface without fixing the cause.

### Exercise 27 — Does `sample_limit: 10000` Keep the First 10,000 Samples?

**Answer:** Do not assume that. Exceeding the limit can fail the **entire scrape**; inspect logs and fix metric sources/cardinality properly.

### Exercise 28 — CNI Has a NetworkPolicy, Yet an Unauthorized Pod Still Connects?

**Answer:** Check CNI support, selectors, other union-allowing policies, `hostNetwork`/node traffic, DNAT, and open a fresh connection after enforcement settles.

### Exercise 29 — Why Does Stopping Scrapes Not Erase Secrets Already in Labels?

**Answer:** Labels persist in local TSDB, remote stores, snapshots, and backups; execute incident response, rotate secrets, and follow authorized retention/deletion workflows.

### Exercise 30 — What Evidence Proves a Default-Deny Rollout Succeeded?

**Answer:** **Positive tests** from approved callers continue scraping/querying/notifying, **negative tests** from unauthorized callers fail, CNI flow logs confirm enforcement, DNS/API SD stay healthy, and no target/series gaps exceed SLO.

## 64. Acceptance Checklist for Prometheus Network Restrictions

### Inventory and Trust Boundaries

1. Identified **who acts as exporter, scraper, query client, and ingest sender**?
2. Diagrammed source → destination → TCP/UDP port/HTTP path for all real flows?
3. Assigned an owner and business justification for every allow rule?
4. Distinguished scrape responses from initiated outbound connections?
5. Inventoried exporters on Pod networking separately from `hostNetwork`/host ports?
6. Listed Grafana, Alertmanager, DNS, Kubernetes API, Remote Write, OTLP, and sidecars?
7. Classified metric metadata as public/internal/confidential?
8. Restricted access to `/metrics`/`/debug/pprof`/Prometheus UI/API?
9. Replaced broad network allows with specific source/target identities?
10. Assigned change review/expiry/owners for firewall exceptions?

### Kubernetes NetworkPolicy

11. Verified the CNI actually **enforces** NetworkPolicy rather than merely storing API objects?
12. Defined default-deny per namespace/Pod scope before rollout?
13. Accounted for default non-isolated state when no policy selects a Pod/direction?
14. Accounted for multi-policy **allow unions** and absence of explicit deny priority?
15. Confirmed `spec.podSelector` matches **intended protected Pods** without mis-targeting?
16. Confirmed `namespaceSelector` matches **actual namespace labels**, not guessed from Pod labels?
17. Placed `namespaceSelector` + `podSelector` in the **same element** when AND is intended?
18. Eliminated accidental OR peers that open access too broadly?
19. Allowed both **source egress + destination ingress** when both sides are isolated?
20. Avoided `namespaceSelector: {}` across all namespaces unless strictly required?
21. Allowed DNS UDP/TCP 53 to the exact resolver/NodeLocal implementation?
22. Verified Kubernetes API/Service discovery egress against the real endpoint?
23. Avoided assuming opening TCP 443 grants Kubernetes API RBAC?
24. Checked Service IP/Pod IP/NodePort/DNAT behavior for your CNI?
25. Accounted for node traffic, kubelet, and `hostNetwork` exceptions?
26. Paired host firewalls/cloud SGs/CNI host policies for node exporter?
27. Tested both query gateway ingress and direct Pod-IP bypass paths?
28. Recorded both positive **and** negative test results across Pods/networks?
29. Tested using **fresh connections** created after policy enforcement?
30. Inspected CNI flow logs/observability rather than reading YAML alone?

### TLS, Credentials, and L7 Authorization

31. Protected Prometheus web listener with auth/TLS or an internal private gateway?
32. Ensured Basic Auth (if used) runs over HTTPS with passwords stored as bcrypt hashes?
33. Validated `promtool check web-config` and `promtool check config` separately?
34. Verified TLS CA/certificate SAN/`server_name`/mTLS identities properly?
35. Confirmed `insecure_skip_verify: true` is absent from production configs?
36. Mounted secrets/tokens/client certificates only for needed ServiceAccounts?
37. Enforced **separate permissions** for query, ingest, and admin by path/method/identity?
38. Blocked direct bypass paths to the Prometheus web port?
39. Disabled `--web.enable-admin-api` when unneeded?
40. Disabled `--web.enable-lifecycle` or restricted it to authorized controllers only?
41. Bounded query client concurrency/time/rate per SLO?
42. Configured HTTP proxies to protect `Authorization` headers and omit credentials from logs?

### Exporters and Ingestion

43. Restricted application `/metrics` to trusted scrapers, never open to the Internet?
44. Protected Node exporter TCP 9100/`hostNetwork` at the proper host/network layer?
45. Verified `kube-state-metrics` RBAC and HTTP access do not leak unwanted topology?
46. Restricted Blackbox exporter inbound and controlled outbound target lists?
47. Prevented SNMP exporter from probing devices outside management inventory?
48. Separated Pushgateway writer and reader permissions at L7?
49. Enabled `honor_labels: true` only for trusted sources with clear justification?
50. Restricted Federation `/federate` to trusted parent queries with cardinality budgets?
51. Kept Remote Write receiver `/api/v1/write` disabled unless needed?
52. Kept OTLP receiver `/api/v1/otlp/v1/metrics` disabled unless needed?
53. Verified sender allowlists/mTLS/tokens/quotas/rate limits for ingestion?
54. Avoided confusing OTLP/HTTP with OTLP/gRPC or Prometheus Remote Write?
55. Sized `sample_limit`, `body_size_limit`, and `label_limit` from real workloads?
56. Audited risks of dynamic `__address__`/SD metadata steering scrape destinations?
57. Kept secrets, request IDs, and raw user identifiers out of metric labels?
58. Established incident procedures for sensitive data appearing in TSDB/backups?

### Operational Readiness and Acceptance

59. Monitored CNI/DNS/Kubernetes API, scrape `up`, Alertmanager delivery, and remote queues?
60. Deployed independent monitoring in case Prometheus/monitoring networking breaks?
61. Prepared runbooks for DNS timeouts, 401/403, 404, node/`hostNetwork` bypass, and public exporters?
62. Prepared runbooks for Blackbox/Pushgateway/OTLP/Remote Write/Alertmanager failures?
63. Built change plans with canary, positive/negative tests, and source-of-truth rollback?
64. Tested rollback **without deleting data or secrets**?
65. Observed multiple scrape cycles and data freshness after changes?
66. Measured series cardinality, TSDB WAL/disk, and query load after enabling ingest?
67. Confirmed alerting/recording rules lost no input series due to NetworkPolicy?
68. Audited label privacy across Grafana, APIs, remote stores, and snapshots?
69. Assigned owners, reasons, and expiration dates to any temporary network exceptions?
70. Accepted only when **authorized traffic succeeds and unauthorized traffic is blocked**?

## 65. Summary: Securing the Entire Metrics Path Without Blinding Monitoring

**Restricting network access to metric endpoints, exporters, and ingestion receivers** solves both **connectivity paths** and **endpoint usage rights**:

```text
Trusted Prometheus
   -> approved exporter /metrics                (pull, read)
   -> Kubernetes API / DNS                      (discovery/control)
   -> Alertmanager                              (notification/control)
   -> remote storage                            (push, write)

Approved SDK/Collector
   -> ingest gateway -> OTLP/Remote Write       (push, write)

Approved Grafana/SRE
   -> query gateway -> Prometheus API           (query, read)

Untrusted workloads / external networks
   -X-> exporter /metrics
   -X-> Blackbox/SNMP probe target selection
   -X-> Pushgateway write API
   -X-> Prometheus admin/lifecycle APIs
   -X-> OTLP/Remote Write ingest
```

Three principles to maintain:

1. **Right identity, right path, right permission:** NetworkPolicies/host firewalls restrict sources, destinations, and ports; TLS/mTLS verifies channels; L7 gateways handle authentication, path/method authorization, and rate limits. No single layer replaces all others.
2. **Enforce with verification:** Kubernetes NetworkPolicy uses **additive allowlists**, carries node/`hostNetwork` exceptions, and depends on the CNI. Always verify source egress + destination ingress, DNS/API discovery, Service DNAT, and **negative tests** alongside positive tests.
3. **Protect without blinding observability:** After tightening networks, Prometheus must still scrape exporters, evaluate rules, send alerts, serve Grafana queries, and push to backends where configured. Track `up`, data freshness, network flow denies, TSDB series/churn, and receiver queues, backed by independent monitoring when monitoring itself is disrupted.

A successful rollout ends with proof: **approved clients operate within their use cases; unapproved clients cannot read, write, or trigger out-of-scope probes; sensitive endpoints are non-public; credentials stay protected; and observability SLOs remain intact**.

### Official Reference Documentation

- [Prometheus — Security Model: Prometheus, exporters, Blackbox/SNMP, Pushgateway, Alertmanager](https://prometheus.io/docs/operating/security/)
- [Prometheus — HTTPS and Authentication: TLS, mTLS, web.config.file, Basic Auth](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus — Basic Auth guide: bcrypt and promtool check web-config](https://prometheus.io/docs/guides/basic-auth/)
- [Prometheus — Configuration reference: scrape, authorization, tls_config, limits, relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — CLI reference: web listener, admin/lifecycle, OTLP, Remote Write flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — HTTP API: query, admin, OTLP, Remote Write receiver](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Using Prometheus as OpenTelemetry backend](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — Federation: source permissions and honor_labels](https://prometheus.io/docs/prometheus/latest/federation/)
- [Prometheus — Query security and limits](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Remote Write tuning and risks](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Alertmanager HTTPS and Authentication](https://prometheus.io/docs/alerting/latest/https/)
- [Prometheus — Pushgateway best practices](https://prometheus.io/docs/practices/pushing/)
- [Prometheus — Blackbox exporter configuration](https://github.com/prometheus/blackbox_exporter)
- [Prometheus — SNMP exporter documentation](https://github.com/prometheus/snmp_exporter)
- [Kubernetes — Network Policies: default deny, selectors, stateful replies, hostNetwork, and limitations](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Declare Network Policy tutorial](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Service networking and Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
