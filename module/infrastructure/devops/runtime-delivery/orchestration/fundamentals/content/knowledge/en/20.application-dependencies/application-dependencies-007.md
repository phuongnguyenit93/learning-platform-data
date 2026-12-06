# Distinguishing Platform-Managed Dependencies from External Systems

A workload on Kubernetes rarely operates in isolation. An application may need DNS for service discovery, CNI for networking, CSI to mount volumes, Secrets for credentials, a database for persistence, a message broker for asynchronous processing, and external APIs to complete business workflows. When a dependency fails, a Pod may still appear `Running` while requests fail, latency spikes, or functionality works only partially.

For reliable design and operations, distinguish dependencies managed by the cluster platform from systems outside the cluster. This boundary clarifies who owns lifecycle, configuration, security, capacity, updates, and incident response. Network location is only one factor: a database running inside the cluster may be managed by the application team; an external cloud service may have its contract and connectivity managed by the platform team. Do not infer ownership solely from whether an endpoint sits inside or outside the cluster.

## Classifying dependencies by location and ownership

A dependency should be described across at least four questions:

1. **Where does it run?** Inside the cluster, on cloud infrastructure within the same organization, in another data center, or on the Internet/SaaS.
2. **Who owns its lifecycle?** Platform team, application team, data team, cloud provider, or partner.
3. **Who operates the connectivity layer?** Kubernetes Service/DNS, CNI, CSI, Gateway, firewall, private link, VPN, proxy, or public DNS.
4. **Who is responsible for service quality?** Who monitors SLOs, grants quotas, rotates credentials, handles maintenance, and manages recovery.

These responsibilities can overlap. For example, PostgreSQL running in a Pod is an internal dependency by location, yet its data is managed by the application team; an out-of-cluster managed database is an external dependency whose network path and identity integration may be managed by the platform team.

| Dependency group | Examples | Typical responsibilities |
|---|---|---|
| Cluster platform services | DNS, CNI, kube-proxy or equivalent dataplane, CSI node plugin, ingress/gateway controller, metrics pipeline. | Platform team or Kubernetes provider manages installation, upgrades, and platform health. |
| Shared Kubernetes resources | Service, EndpointSlice, ConfigMap, Secret, PVC, StorageClass, NetworkPolicy, ServiceAccount. | Platform provides mechanisms and policies; application teams declare how workloads use them. |
| Application-operated in-cluster services | Databases, caches, brokers, search engines, internal APIs running via Deployment/StatefulSet/Operator. | Owning application or data team manages configuration, data, backups, and versions; platform supports scheduling/storage/networking. |
| Out-of-cluster systems | Managed databases, object storage, SaaS, identity providers, payment APIs, SMTP, data center systems. | Application team and external service owner coordinate; platform manages network paths, policies, and certain infrastructure integrations. |

Deploying a component via Helm or an Operator does not automatically make it "Kubernetes-managed." Kubernetes reconciles the installed objects and controllers; operational responsibility for the software, data, and service contract still rests with the designated owner.

## Dependencies provided by the Kubernetes platform

The cluster platform provides capabilities shared across many workloads. If a platform component fails, multiple applications can be impacted simultaneously, even when each Deployment still has full replicas.

### DNS and service discovery

CoreDNS or an equivalent DNS implementation provides in-cluster service naming. For regular Services, applications typically access them via a DNS format such as:

```text
<service>.<namespace>.svc.cluster.local
```

For example, an API in namespace `production` can call `orders-db.data.svc.cluster.local` if a Service named `orders-db` resides in namespace `data` and the cluster domain is `cluster.local`. DNS lets applications use stable names instead of changing Pod addresses.

DNS is a platform dependency; the database discovered via DNS may still be managed by a different team. Separate name resolution failures from TCP connection, TLS, or authentication failures. A successful DNS query does not prove the target service is healthy.

### Pod and Service networking

CNI provides Pod network connectivity and often integrates routing, policies, or encapsulation depending on the plugin. Services provide logical addresses and backend sets for applications. Service traffic forwarding may be handled by kube-proxy or the platform's equivalent dataplane.

When an application cannot reach a Service, the cause may lie in the Pod network, Service selector, EndpointSlice, NetworkPolicy, routing, or the target application. Do not blame "the Service is broken" for every connection error before inspecting each layer.

### Storage and volumes

CSI drivers, StorageClasses, PersistentVolumes, and PersistentVolumeClaims provide volume provisioning, attachment, and mounting. The platform may manage CSI controller/node plugins and storage policies; the storage provider manages the backend; the application team manages data consistency and backups per database requirements.

A `Bound` PVC does not guarantee a Pod can mount the volume. Errors can occur in topology, attachment limits, node plugins, filesystems, or permissions. When a dependency holds persistent state, clarify who owns snapshots, backups, restores, and recovery testing.

### Ingress, Gateway, and system observability

An Ingress controller or Gateway implementation provides cluster entry paths. Metrics, logging, and tracing pipelines provide shared observability. These components are usually managed by the platform team, while routes, dashboards, alerts, and how applications emit telemetry are typically configured by application teams.

A Gateway failure can make the entire API unreachable externally even when Pods remain Ready. A log collector failure may drop logs without necessarily stopping the application from serving. Classify the criticality of each dependency rather than treating all platform components as having equal impact.

## Out-of-cluster systems

External systems typically have independent lifecycles and failure domains. Examples:

- Managed databases or databases in another data center.
- Object storage, backup services, and data warehouses.
- Centrally operated message brokers or streaming platforms.
- Identity providers, OAuth/OIDC, LDAP, or certificate authorities.
- Payment, shipping, email, SMS APIs, and SaaS services.
- External DNS, proxies, firewalls, VPNs, private endpoints, or security services.

These systems are not automatically recreated by Kubernetes when Pods restart. Kubernetes can manage connection configuration and the workloads consuming them, whereas restoring a database, raising SaaS quotas, rotating API keys, or handling provider outages requires separate procedures.

An out-of-cluster dependency typically has attributes that should be documented:

- Official endpoint and DNS name.
- Protocol, port, TLS mode, and CA trust.
- Identity mechanism, credentials, and access permissions.
- Network path: public egress, NAT, proxy, VPN, peering, or private link.
- Quotas, connection limits, rate limits, and payload limits.
- Availability zones/regions, maintenance windows, and provider SLOs.
- Owner, support channels, escalation procedures, and degradation plans.

Never embed endpoints, tokens, or sensitive credentials directly in container images. Endpoints can be placed in ConfigMaps or deployment values; credentials should be fetched from a secret manager or appropriate workload identity mechanism.

## Internal does not mean platform-owned

A database running inside the cluster may use a StatefulSet and PVCs, yet the application team still owns schemas, replication, backups, and upgrades. Conversely, an out-of-cluster database service may be provisioned by the platform team via a shared cloud account while the data team manages the instance and data.

Separate three ownership layers:

| Layer | Question to answer | Examples |
|---|---|---|
| Runtime/platform | Who maintains the cluster, DNS, CNI, CSI, ingress, and policies? | Platform team or Kubernetes provider. |
| Service/data | Who manages service versions, data, backups, quotas, and SLOs? | Data team, application team, or SaaS owner. |
| Integration/consumer | Who configures endpoints, credentials, timeouts, retries, and application error handling? | Workload development team. |

An ownership matrix must list specific team names or points of contact in the organization's operational docs. Without clear owners, incidents bounce between teams while the dependency stays disrupted.

## Connecting to out-of-cluster services from Pods

Pods typically call external services using provider-published hostnames and ports. The connection path may traverse DNS resolvers, CNI, NetworkPolicies, node routing, NAT gateways, firewalls, proxies, or private endpoints before reaching the destination.

Example application configuration:

```yaml
env:
  - name: PAYMENTS_API_BASE_URL
    value: "https://payments.example.net"
  - name: PAYMENTS_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: payments-credentials
        key: token
```

The URL is non-sensitive configuration; the token is referenced from a Secret. In production environments, credentials can be retrieved from an external secret manager or workload identity to avoid storing long-lived tokens inside the cluster.

NetworkPolicies can restrict egress if the CNI supports enforcement. When applying default-deny egress, allow required destinations such as DNS, databases, identity providers, proxies, or external APIs. Allowing only the TCP port while omitting DNS leaves Pods unable to resolve hostnames. If DNS works while firewalls/NAT block the target, connections still fail.

### Representing external services with Services and EndpointSlices

Some applications want to use an internal Service name to call an endpoint outside the cluster. You can create a selectorless Service and manage its corresponding EndpointSlice. Kubernetes does not automatically discover external backends; operators must maintain endpoint addresses and update them when addresses change.

Illustrative example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-db
  namespace: production
spec:
  ports:
    - name: postgres
      port: 5432
      protocol: TCP
      targetPort: 5432
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: legacy-db-1
  namespace: production
  labels:
    kubernetes.io/service-name: legacy-db
    endpointslice.kubernetes.io/managed-by: platform-team
addressType: IPv4
ports:
  - name: postgres
    protocol: TCP
    port: 5432
endpoints:
  - addresses:
      - "10.20.30.40"
    conditions:
      ready: true
```

Address `10.20.30.40` is an example and must be replaced with an IP routable from Pods. A selectorless Service does not automatically create an EndpointSlice; the EndpointSlice needs the `kubernetes.io/service-name` label matching the Service name and must be updated when the backend changes address. The EndpointSlice here only describes the endpoint; it does not check whether the database accepts queries successfully.

Applications can call `legacy-db.production.svc.cluster.local:5432`. Actual routing must still permit connectivity to the destination IP. Avoid static IPs if the provider can change addresses; in that case, use an automated controller or process to update EndpointSlices.

### ExternalName is not a proxy

A `type: ExternalName` Service creates a DNS CNAME alias pointing to an external hostname:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-db
  namespace: production
spec:
  type: ExternalName
  externalName: reports-db.vendor.example
```

Kubernetes DNS returns an alias to the specified hostname. This Service creates no ClusterIP proxy, creates no backend EndpointSlice, and performs no endpoint health checks. Clients connect directly to the target hostname after DNS resolution.

Some applications can run into issues when using an alias Service if TLS certificates, SNI, or HTTP `Host` headers expect the provider's official hostname. Check which hostname the client uses for TLS verification and application headers. If endpoint, port, health, or routing control is needed, consider a selectorless Service with an EndpointSlice or a dedicated proxy/gateway.

## Analyzing the request path

When a Pod calls an external API, the logical path may include:

```mermaid
flowchart LR
    A[Application container] --> B[DNS resolver]
    B --> C[Pod network / CNI]
    C --> D[NetworkPolicy / egress rule]
    D --> E[Node routing / NAT / proxy / private link]
    E --> F[Firewall or provider edge]
    F --> G[External service]
    G --> H[Response and TLS validation]
    H --> A
```

Not every cluster includes every component in the diagram. For instance, egress may go directly through NAT or through a proxy; private endpoints may bypass the public Internet. Map the actual path according to your network architecture and identify the owner of each hop.

Errors can be separated by layer:

| Layer | Common symptoms | What to check |
|---|---|---|
| DNS | `NXDOMAIN`, resolution timeouts, or stale addresses returned. | DNS name, resolver, CoreDNS, upstream DNS, and TTL. |
| Pod/CNI | Pod cannot reach network destinations despite valid DNS. | Pod IP, routes, CNI health, and node conditions. |
| NetworkPolicy | Egress blocked for only one namespace or Pod. | Pod-selecting policy, namespace selector, egress rules, and CNI enforcement. |
| Node egress/NAT/firewall | Connections time out or reset across multiple Pods on the same node/zone. | Routes, NAT capacity, firewall rules, proxies, and provider path. |
| TCP/service | `Connection refused`, timeouts, or closed ports. | Host/port, listener, security groups, and backend health. |
| TLS | Handshake errors, hostname mismatch, or unknown CA. | SNI, certificate SAN, CA bundle, expiration, and system clock. |
| Authentication/authorization | HTTP `401`/`403` or database permission denied. | Credential source, token expiration, scopes, roles, and audits. |
| Quota/application | HTTP `429`, `5xx`, rising latency, or rejected requests. | Provider status, quotas, rate limits, concurrency, and payloads. |

A single error can span multiple layers. For example, `Connection timeout` can result from egress policies, routes, firewalls, an unresponsive backend, or an exhausted connection pool. Inspect outward from the Pod and cross-reference logs/metrics at the target service.

## Assessing dependency criticality

Not every dependency requires stopping the application when unreachable. Classifying by criticality helps design appropriate startup, readiness, fallback, and alerting behavior.

| Level | Characteristics | Examples | Failure behavior |
|---|---|---|---|
| Critical | Core functions cannot execute without it. | Primary transaction database, mandatory auth system. | Reject dependent request types; report clear errors and recover cleanly. |
| Degraded/important | Some features lose quality while core functionality continues working. | Search index, recommendation API, cache. | Use fallback or limited mode; monitor degradation quality. |
| Optional | Not required for core requests. | Analytics, secondary telemetry, async notifications. | Queue/buffer or drop per policy; never fail liveness. |

Classification must align with each business flow. An email service may be optional when invoices can be sent late, yet critical for a one-time verification flow with no backup channel. Avoid applying a single label across the entire system indiscriminately.

### Startup dependencies vs. runtime dependencies

An application may need a dependency at startup without calling it on every request. For example, an application reads schemas/configs from a service registry at startup and serves requests from a local cache afterward. Conversely, an API may start even if the database is not ready yet, accepting requests only once connectivity is established.

Determine:

- Which dependencies are mandatory for the process to initialize configuration?
- Which dependencies are needed only for specific routes or Jobs?
- Can the application start in degraded mode when a dependency is temporarily unavailable?
- Can the application reconnect and self-recover without restarting?
- When a dependency drops, should it fail closed, fail open, return stale data, or enqueue work?

Do not include all dependencies in liveness probes. If an out-of-cluster service suffers an outage, liveness probes across all Pods could fail simultaneously and trigger a restart storm. Readiness can reflect inability to serve certain request types, though consider whether routes independent of the failing system can still be served.

## Designing timeouts, retries, and circuit breakers per dependency

Each dependency should have tailored connection and request timeouts. Never use a single shared timeout for DNS, database queries, synchronous APIs, and object storage operations because latencies and semantics differ.

Core principles:

- Set finite connect timeouts and request/read timeouts.
- Share remaining deadlines across call hops instead of letting each layer wait its own full maximum.
- Retry only likely transient errors; use exponential backoff, jitter, and attempt limits.
- Respect `Retry-After` or provider quota policies when present.
- Use idempotency keys or deduplication for operations with side effects.
- Use circuit breakers to stop calling dependencies undergoing prolonged failures.
- Bound connection pools and concurrency to protect target systems.
- Separate authentication/configuration errors from transient errors so invalid credentials are not retried.

If an external API returns `429`, scaling up Pods or retrying immediately can worsen quota exhaustion. Instead, reduce concurrency, respect rate limits, and queue work for later processing where possible. If an external database disconnects, the API can keep running while returning controlled errors for database-dependent routes; do not restart all Pods just because the connection dropped.

## Managing endpoint and credential configuration

Endpoints and credentials have different lifecycles:

- Endpoints/ports/regions are configuration and can live in ConfigMaps or deployment values.
- Passwords, API tokens, private keys, and certificate private keys are secrets requiring Secrets or a secret manager.
- CA bundles and hostname verification belong to trust configuration; plan updates and overlap windows when rotating CAs.
- Short-lived credentials can be issued via workload identity instead of storing static keys.

Never embed credentials in images, command lines, or logs. Never hardcode Pod IPs or backend IPs if endpoints can change. Use stable DNS names or service discovery published by the owner.

When rotating endpoints or credentials, determine when the application reads configuration. Environment variables sourced from Secrets are typically loaded only at container startup; updating a Secret does not automatically update environment variables in a running process. Secret volumes update via projection, yet the application must re-read files to pick up new values. Perform controlled rollouts or reloads and verify old credentials are revoked after clients switch over.

## Managing versions and changes of external dependencies

External services can change endpoints, certificates, API versions, schemas, quotas, or maintenance windows independently of your application releases. Manage dependency contracts:

- Track provider maintenance notices and API changelogs.
- Use versioned APIs and contract tests before upgrading clients.
- Check backward compatibility of schemas and events.
- Maintain overlap windows when rotating DNS, certificates, or credentials.
- Do not rely on static IPs if the provider publishes stable hostnames.
- Have fallbacks or feature toggles if an external service degrades.
- Document approvers and support contacts on both sides.

For managed databases, understand maintenance schedules, failover behavior, post-failover DNS endpoints, connection limits, and restore procedures. For SaaS, monitor quotas, rate limits, API deprecations, and data policies. For data center systems, monitor VPN/private links, firewall changes, and routing.

## Availability and failure domains

An application can run many replicas inside the cluster while still relying on a single external endpoint. If that endpoint lives in one region or one failure domain, adding API replicas does not increase dependency availability.

When assessing availability, check:

- Is the dependency multi-zone or multi-region?
- Does failover change DNS/IP or require endpoint updates?
- Do clients reconnect after failover and refresh connection pools?
- What replication and consistency model does the data use?
- Is there a cluster-wide connection limit or shared quota?
- When disconnected, can the application continue serving independent features?
- Can traffic fail over to a backup provider or region?

If all Pods call the same managed database, scaling the API from 5 to 50 replicas increases total connections to the database. Calculate the cluster-wide connection budget, not just per-Pod limits. Likewise, a single NAT gateway or proxy can become a shared bottleneck even when nodes span multiple zones.

## Dependency maps and operational contracts

For each critical workload, maintain a minimal dependency table:

| Field | Information to record |
|---|---|
| Dependency name | Name of the service or capability used by the application. |
| Location | Namespace/Service, another cluster, private network, region, or Internet. |
| Owner | Responsible team and escalation contact. |
| Criticality | Critical, degraded, or optional by business flow. |
| Endpoint/protocol | DNS name, port, protocol, TLS, and API version. |
| Identity | ServiceAccount, workload identity, Secret reference, or auth mechanism. |
| Network path | CNI, NetworkPolicy, proxy, NAT, VPN, firewall, or private link. |
| Capacity/quotas | Connection limits, request rates, storage, throughput, and quotas. |
| Reliability policy | Timeouts, retries, deadlines, circuit breakers, fallbacks. |
| Health/observability | Relevant metrics, logs, traces, alerts, and health endpoints. |
| Recovery | Backup/restore, failover, DR, RPO/RTO, and contact procedures. |

Dependency diagrams should cover both synchronous and asynchronous flows. Synchronous arrows highlight latency chains; queues/events decouple processing time while introducing dependencies on brokers, retention, schemas, and consumer lag.

## Example: in-cluster API using a database and an external payment service

An e-commerce system might include:

- `orders-api` running as a Deployment in namespace `production`.
- `orders-db` running as a StatefulSet in namespace `data`, with dedicated PVCs operated by the data team.
- CoreDNS, CNI, CSI, and Gateway operated by the platform team.
- A Payment API as an external SaaS accessed through an egress gateway and TLS.
- A secret manager issuing payment tokens to the workload via an approved integration.

The order processing flow might look like:

```mermaid
flowchart TD
    A[Client] --> B[Gateway / Ingress]
    B --> C[orders-api Deployment]
    C --> D[CoreDNS + Service discovery]
    D --> E[orders-db Service]
    E --> F[Database StatefulSet + PVC]
    C --> G[Workload identity / Secret]
    G --> H[Egress policy / NAT / proxy]
    H --> I[External payment API]
    C --> J[Message broker]
    J --> K[Notification worker]
```

In this architecture, a CoreDNS failure can affect both the database Service and the payment hostname. A CNI or egress gateway failure can make the payment API unreachable even while the internal database stays healthy. The database may be ready yet out of connections; the payment API may return `429` due to quotas. Each failure must be diagnosed and handled at its corresponding layer.

The platform team owns cluster DNS, CNI, Gateway, egress, and policies. The data team owns the database, backups, replication, and capacity. The application team owns queries, connection pools, timeouts, idempotency, and payment failure handling. The payment provider owns availability and quotas per contract; the application team needs escalation contacts and business fallbacks.

## Diagnosing dependencies layer by layer

When an application fails to reach a dependency, start from the Pod and work outward. Never dump Secrets or entire environments while gathering evidence.

```bash
# View Pods, nodes, and container statuses
kubectl get pods -n production -o wide

# View Pod events
kubectl describe pod <pod-name> -n production

# View Service and EndpointSlice of an internal dependency
kubectl get svc -n data
kubectl get endpointslices -n data

# Check NetworkPolicies applied in the namespace
kubectl get networkpolicy -n production

# Check platform DNS Pod status
kubectl get pods -n kube-system -l k8s-app=kube-dns

# View recent events
kubectl get events -n production --sort-by=.metadata.creationTimestamp
```

CoreDNS label selectors may vary by cluster distribution; verify actual labels before filtering. To test DNS/TCP/TLS from a Pod, use an approved diagnostic tool or a restricted ephemeral container. Never install ad-hoc tools into production images.

A practical diagnostic workflow:

1. Identify the affected dependency and business flow; check whether errors affect all Pods or only one node/namespace.
2. Verify configured hostnames and ports match the environment.
3. Check DNS resolution and TTL; distinguish `NXDOMAIN` from timeouts.
4. Check Pod/Service/EndpointSlice if the target is a Kubernetes service.
5. Inspect NetworkPolicy, CNI, routes, egress gateway, NAT, firewalls, or proxies along the path.
6. Check TCP handshake, TLS hostname/CA/expiration, and system clock.
7. Check credentials, token expiration, roles, and quotas.
8. Correlate target dependency metrics/logs, connection pools, latency, and rate limits.
9. Apply fallbacks or load shedding per runbook; engage the owner for each layer.

`Connection refused` typically indicates the destination responded but no matching listener exists or the port rejected the connection. Timeouts may indicate dropped packets, routing, firewalls, or an unresponsive backend. `401`/`403` usually point to identity/permissions; `429` points to quotas/rate limits. These are clues to narrow scope, not absolute conclusions.

## Runbook for out-of-cluster dependency disruptions

When an external service fails:

1. Determine scope: one Pod, one node, one zone, the whole cluster, or just one dependency.
2. Check the provider's status page/alerts and maintenance notices.
3. Verify DNS, egress routes, NAT/proxies, firewalls, and TLS from the affected environment.
4. Check quotas, rate limits, connection limits, and credential expiration.
5. Reduce concurrency, apply backoff with jitter, circuit breakers, and load shedding per policy.
6. Disable optional features or serve cached/stale data if business rules permit.
7. Queue work that can be processed later; ensure idempotency and sufficient retention.
8. Avoid restarting all Pods simultaneously if processes can recover and the root cause is a shared dependency.
9. Coordinate with the external service owner to confirm recovery and rate-limit traffic during reconnection.
10. Ramp traffic back up in stages while checking backlogs, duplicate/lost transactions, and SLOs.

If the dependency is critical with no fallback, communicate degraded status clearly to clients and avoid returning false success. If the dependency is optional, the application can continue serving independent functionality and record deferred work.

## Common mistakes

- Assuming every service running inside the cluster is owned by the platform team.
- Assuming external endpoints have nothing to do with Kubernetes even though traffic depends on DNS, CNI, NetworkPolicies, or egress gateways.
- Thinking `ExternalName` Services proxy traffic or check endpoint health.
- Using Pod IPs or static backend IPs instead of stable service names when addresses can change.
- Assuming DNS success means TCP/TLS and the target application are healthy.
- Putting all dependencies into liveness probes and causing restart storms when an external service drops.
- Retrying infinitely or scaling up replicas while a provider returns `429`/`503`.
- Bounding connection pools per Pod without calculating total cluster-wide connections.
- Failing to document owners, SLOs, quotas, maintenance windows, and escalation contacts.
- Updating Secrets/CAs without verifying applications loaded the new values.
- Skipping drills for failover, egress outages, or dependency recovery.

## Summary

Platform-managed dependencies typically include DNS, CNI, Service routing, CSI, ingress/gateways, and shared cluster capabilities. Out-of-cluster systems include managed databases, object storage, SaaS, identity providers, and partner APIs. An in-cluster service may still be owned by an application or data team; an external service may still depend heavily on network paths managed by the platform team.

Document location, owner, criticality, endpoint, protocol, identity, network path, quota, SLO, and recovery for every dependency. When troubleshooting, trace the path DNS → Pod/CNI → policy/route/egress → TCP/TLS → authentication → quota/application. Design timeouts, retries, circuit breakers, and fallbacks per dependency; never let an external failure trigger mass restarts or scale-ups inside the cluster.
