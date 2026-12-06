# Mapping Connectivity Flows, Ports, and Network Access

Before promoting a service to production, the team needs to know exactly which components connect to the service, where the service calls out, which protocols and ports are used, which control layers traffic traverses, and which identities are authorized to access it. An architecture diagram with boxes and arrows is a starting point; an operational profile must go further by describing each connectivity flow, its purpose, owner, access permissions, and verification evidence in the actual deployment environment.

Within the scope of **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, a connectivity map serves as input for evaluating a service's operational readiness. The module examines ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore, the team must understand traffic paths to anticipate dependencies, identify the attack surface, verify observability, and prepare for network incident handling. An Operational Readiness Review (ORR) must rely on evidence that required flows work properly and unnecessary flows are blocked.

A service may run fine in a test environment yet fail to start in production due to a missing DNS record, route, firewall rule, security group permission, certificate, or permission to call a downstream dependency. Conversely, an overly permissive network rule may allow the service to function while creating an unnecessary access surface. A connectivity map helps the team catch both classes of issues before release.

## 1. Objectives and Scope of a Connectivity Map

A connectivity map describes the data paths a service requires to perform its business and operational behaviors. Each connectivity path must answer:

- Which source component initiates the connection, and which destination component receives it?
- In which direction does the connection travel, and across which networks or trust boundaries?
- Which protocol, port, hostname, DNS, and encryption mechanism are used?
- Which identity is authenticated, and what permissions are granted?
- Which network control layer allows or blocks the traffic?
- How are timeouts, retries, connection pools, and rate limits configured?
- Who owns both ends of the connection, and who is responsible when the link fails?
- Which data source proves the connection is functioning and controlled?

The scope must include the following flows:

| Flow group | Description | Examples |
|---|---|---|
| North-south ingress | Traffic entering from outside the environment boundary | Client → CDN/WAF → Load Balancer → API |
| North-south egress | Traffic leaving the environment to external systems | Service → Payment Provider |
| East-west | Communication between workloads or services inside the environment | API → Database, Service A → Service B |
| Control plane | Connections for infrastructure administration, control, or configuration | Cluster → API server, agent → control endpoint |
| Operations/management | Connections for operators and operational tooling | Bastion/VPN → Admin endpoint |
| Data/replication | Connections for data transfer, synchronization, or backup | Database primary → replica, workload → object storage |
| Observability | Connections sending metrics, logs, traces, or receiving monitoring config | Agent → telemetry collector |

Do not overlook infrequent flows such as backups, certificate renewal, DNS, identity providers, secrets managers, health checks, telemetry export, or emergency access. These flows may not lie on the normal request path but are necessary for the service to operate and recover.

## 2. Identifying Network Boundaries and Trust Zones

Before listing ports, determine where the service is deployed and which boundaries separate zones with different trust levels. Boundaries may be VPCs/VNets, subnets, security zones, namespaces, clusters, network segments, public/private zones, or boundaries between the organization and providers.

### 2.1. Common Zones

| Zone | Typical components | Questions to clarify |
|---|---|---|
| Internet/public edge | CDN, WAF, public load balancer, API gateway | Which endpoints are public? Where does TLS terminate? |
| DMZ/edge subnet | Reverse proxy, ingress controller, gateway | Which backends is traffic forwarded to? |
| Application/private subnet | API, worker, internal services | Which workloads are allowed to call one another? |
| Data subnet | Database, cache, broker, storage endpoint | Only which workloads are allowed to connect? Is there a private endpoint? |
| Management zone | Bastion, VPN, admin tools, control plane | Who can access it, and are all actions audited? |
| Shared platform zone | DNS, identity, secrets, observability, artifact registry | Which shared endpoints does the service depend on? |
| External provider zone | Payment, email, SaaS, partner API | Does it connect over the internet, private link, or VPN? Who owns the allowlist? |

This is a conceptual zoning scheme. Zone names, subnetting, and isolation mechanisms depend on the platform. A single VPC is not automatically the sole trust boundary; workloads in the same VPC may still require separate network policies and authentication.

### 2.2. Zone and Connectivity Flow Diagram

The diagram should show network zones, trust boundaries, control points, and traffic directions. Conceptual example:

```mermaid
flowchart LR
    U[External Client] -->|HTTPS 443| EDGE[Public Edge / WAF]
    EDGE -->|HTTPS 443| GW[API Gateway / Ingress]
    GW -->|HTTPS 8443| APP[Application Service]
    APP -->|TLS DB 5432| DB[(Private Database)]
    APP -->|TLS Broker 9093| MQ[(Message Broker)]
    APP -->|HTTPS 443 egress| EXT[External Provider]
    APP -->|HTTPS 4317| OBS[Telemetry Collector]
    OPS[Operator via VPN] -->|HTTPS 9443| ADMIN[Management Endpoint]
```

Ports in the diagram are illustrative examples, not mandatory defaults. When creating real documentation, use ports and protocols verified from deployment configurations. If TLS terminates at the edge and is re-established to the backend, draw two separate connection segments and note clearly where encryption terminates and starts.

### 2.3. Trust Boundaries and Sensitive Data

Mark where traffic crosses organizational boundaries, the internet, providers, or zones with different administrative privileges. State clearly what type of data is transmitted over each flow: public data, business data, personal data, authentication credentials, or secrets. Do not include real secrets, private keys, tokens, or personal data in diagrams or inventory tables.

Sensitive data flows require appropriate controls such as TLS, service identity authentication, authorization, certificate management, secure logging, and access restrictions. Network segmentation reduces reachability but does not replace application-layer authentication and authorization.

## 3. Cataloging Each Connectivity Flow

Every arrow on the diagram must correspond to a verifiable record. Do not merely write "Application connects to Database"; specify source, destination, direction, protocol, port, purpose, permissions, and owner.

### 3.1. Minimum Information Fields

| Field | Content |
|---|---|
| `flow_id` | Stable identifier for the flow |
| Name/purpose | Business or operational function requiring the connection |
| Source | Initiating workload, subnet, namespace, account, or user group |
| Destination | Receiving service, hostname, IP range, endpoint, or system |
| Direction | Ingress, egress, or east-west; connection initiation direction |
| Protocol | TCP, UDP, HTTP, HTTPS, gRPC, DNS, SSH, or specialized protocol |
| Port | Destination port and source port range if specially required |
| DNS/endpoint | FQDN, service discovery name, private/public endpoint |
| Encryption | TLS/mTLS, version/policy, and where TLS terminates |
| Authentication | Workload identity, certificate, token, or equivalent mechanism |
| Authorization | Required role, scope, policy, or resource permission |
| Network control | Firewall, security group, ACL, route, network policy, WAF, or proxy |
| Timeout/retry | Connect timeout, request timeout, retry, and backoff |
| Capacity | Connection limit, concurrency, rate limit, and bandwidth if needed |
| Owner | Teams owning source, destination, and network rules |
| Criticality | Impact level if the flow stops working |
| Evidence | Configuration, connection logs, tests, dashboards, and verification date |

A flow may require multiple records if it traverses multiple hops or has different policies. For example, Client → WAF and WAF → Gateway are two separate connections. Do not merge them into a single row like "Client accesses API" if encryption, owner, or firewall policy differs.

### 3.2. Determining Connection Direction

Record the direction by who initiates the connection, not merely by the direction of response data. A TCP connection opened by an application to a database is egress from the application and ingress into the database; the database's response returns over the same session. With stateful firewalls, rules for initiated connections and return traffic may be handled differently.

For callbacks or webhooks, determine which side actually opens the connection. If a provider calls the service's webhook endpoint, that is ingress from the provider. If the service polls the provider, that is egress from the service. This distinction directly affects firewall rules, allowlists, TLS, and operational responsibility.

## 4. Protocol and Port Inventory

A port identifies a service's receiving point on a transport protocol. TCP and UDP ports are two separate spaces; the same port number can be used by different applications on the two protocols. A port record must be tied to a specific source, destination, protocol, and purpose.

### 4.1. Common Ports

| Common port/protocol | Common use | Operational notes |
|---|---|---|
| TCP 80 | Unencrypted HTTP | Typically used only for redirects or within policy-controlled networks |
| TCP 443 | HTTPS | Verify TLS, hostname, certificate, and TLS termination point |
| UDP/TCP 53 | DNS | UDP is typically used for queries; TCP is also needed for certain responses/transfers depending on config |
| TCP 22 | SSH | Restrict source access; prefer bastion/VPN and auditing |
| TCP 25/465/587 | SMTP or submission per configuration | Depends on provider and encryption/authentication method |
| TCP 5432 | Common PostgreSQL default | Open only from workloads needing access; may be customized |
| TCP 3306 | Common MySQL default | Verify actual configuration and TLS |
| TCP 6379 | Common Redis default | Do not expose publicly directly; verify ACL/TLS if supported by platform |
| TCP 5672/5671 | Common AMQP, 5671 typically for TLS | Verify listener, vhost, authentication, and TLS |
| TCP 9092/9093 | Common Kafka listener in some configs | Listener/port depends on config; check advertised listener and TLS |
| TCP 4317/4318 | Common OpenTelemetry OTLP gRPC/HTTP | Verify protocol, endpoint, and telemetry transmission policy |

These port numbers are common conventions, not proof that the system uses them. A service may use different ports, and proxies or service meshes may alter paths. Always obtain values from runtime configuration, manifests, service catalogs, or endpoint documentation confirmed by the owner.

### 4.2. Destination Ports and Ephemeral Source Ports

In a typical client-server connection, the client picks an ephemeral source port and connects to the server's destination port. Stateful firewalls usually permit return traffic for an established session, whereas stateless ACLs may require explicit return-direction rules.

Do not open the entire source port range as destination service ports. Specify the destination port to allow and how return traffic is handled according to the firewall type. If the application needs inbound callbacks on a separate port, that is a distinct listener and must be inventoried as an ingress point.

### 4.3. Listener Ports, Container Ports, and Service Ports

In container/orchestrator environments, distinguish between:

- **Container/listener port:** the port the process actually binds inside the container or host.
- **Service port:** the port exposed through the service abstraction or load balancer.
- **Target port:** the destination port to which the service forwards traffic on the workload.
- **NodePort/host port:** the port exposed on the node or host if used by the architecture.
- **External port:** the port visible to external clients.

These ports can differ. For example, a client connects via HTTPS to external port 443, the load balancer forwards to service port 443, and then to target port 8443 inside the container. Recording only a single value of 443 is insufficient for debugging if the target port is misconfigured.

## 5. DNS, Service Discovery, and Routing

Connections usually start with a service name, not a static IP. DNS or service discovery resolves the name to a destination address and can vary by environment, region, health, or topology.

### 5.1. Items to Document

- FQDN or service name used by the caller.
- DNS zone and resolver used.
- Public or private DNS, and split-horizon if present.
- TTL, caching behavior, and convergence time when records change.
- CNAME, A/AAAA records, or related discovery mechanisms.
- Actual endpoints returned per environment/region.
- Route tables, NAT gateways, proxies, or private endpoints along the path.
- Behavior when DNS fails to resolve or returns an invalid address.

Do not hard-code IPs if endpoints can change due to load balancers, autoscaling, or failover, unless required by the architecture with an update process in place. If using provider IP allowlists, know the actual egress IPs after NAT and the process for updating them when they change.

### 5.2. Routing and Intermediaries

Diagram significant hops such as CDN, WAF, load balancer, ingress, reverse proxy, service mesh sidecar, NAT, firewall, VPN, or private link. Document whether each hop alters the source IP, terminates TLS, rewrites headers, applies policies, or enforces rate limits.

```mermaid
flowchart LR
    C[Client] --> DNS[DNS Resolution]
    DNS --> W[WAF / Edge]
    W --> LB[Load Balancer]
    LB --> ING[Ingress / Gateway]
    ING --> S[Service Workload]
    S --> NAT[NAT / Egress Gateway]
    NAT --> P[External API]
```

If proxies, service meshes, or NAT are present, logs on either end may show different source IPs. The map must state NAT/proxy locations and the headers or identities used to trace the caller. Do not trust client-provided headers such as `X-Forwarded-For` without identifying which trusted proxies are permitted to set or overwrite them.

## 6. Network Access Control

Network controls determine which sources are permitted to open connections to which destinations. Apply the principle of least privilege: permit only purposeful flows, restricting source, destination, protocol, and port; block all other flows by policy.

### 6.1. Common Control Layers

| Control layer | Role | Items to verify |
|---|---|---|
| Firewall/network ACL | Allow or block traffic by IP, protocol, port, and direction | Rules, precedence order, stateful/stateless, deny logs |
| Security group | Policy attached to cloud workloads/interfaces/resources | Inbound/outbound source/destination and ports |
| Route table | Determines the next hop for traffic | Default route, peering, NAT, gateway, and blackhole routes |
| Network policy | Isolates workloads/pods/namespaces inside a cluster | Selectors, ingress/egress policies, and default deny |
| WAF/API gateway | Controls HTTP/API traffic at the application layer | Host/path, method, authentication, rate limit, payload rules |
| Proxy/egress gateway | Controls outbound traffic and observes called destinations | Allowed domains, TLS policy, identity, and audit |
| VPN/private link | Establishes private connectivity between zones or organizations | Peers, routes, encryption, failover, and owner |
| Service mesh policy | Controls service-to-service communication | mTLS, workload identity, authorization policy |

A flow may traverse multiple control layers. Do not merely write "firewall opened"; identify specific rules and how to test from source to destination. A permissive security group does not guarantee a route exists, DNS resolves correctly, or the application is listening on that port.

### 6.2. Allowlist Rules

A network rule should include:

- Specific source: approved workload identity, security group, subnet, or CIDR.
- Specific destination: service, resource, hostname, or IP range with an owner.
- Required protocol and port.
- Direction and business/operational justification.
- Requester, approver, and rule maintenance owner.
- Creation date, review period, or expiration condition.
- Testing evidence and allow/deny logs.

Avoid `0.0.0.0/0` or `::/0` rules for management ports, databases, brokers, or internal endpoints. If an endpoint requires public access, restrict it to the exact listener, apply TLS, authentication, and WAF/rate limiting, and verify administrative routes are not exposed on the same host.

### 6.3. Ingress and Egress

**Ingress** is traffic entering a workload or network zone. Inventory public/internal endpoints, permitted sources, TLS termination, authentication, request limits, and health checks. Verify the load balancer forwards only to healthy backends and does not unintentionally expose internal ports.

**Egress** is traffic initiated outward by the workload. List every dependency such as API providers, DNS, identity, telemetry, secrets, package/artifact registries, time services, and storage. Hostname-based egress allowlists may require a proxy or gateway supporting DNS-aware policies; IP-only firewalls must account for address changes and CDNs.

Overly broad egress increases the chance a workload can be abused to reach unintended destinations. Define the required destination list and how new dependencies are handled when added. If a service needs general internet access, there must be clear justification, controls, and monitoring.

## 7. Protecting Connections with TLS and Identity

Network reachability only proves packets can reach an endpoint. It does not prove the caller is valid or authorized to perform an operation.

### 7.1. TLS

For each flow, specify:

- Whether it is encrypted in transit.
- Whether TLS terminates at the CDN, load balancer, ingress, proxy, or application.
- Whether traffic is re-encrypted on the next hop.
- How certificates are issued, stored, distributed, and renewed.
- Whether the hostname matches the certificate and the trust chain is valid.
- Where TLS version and cipher policies are managed.
- Which alerts detect expiring certificates or handshake failures.

If mTLS is used, identify both server and client certificates, issuing authorities, rotation mechanisms, identity mapping, and authorization policies. mTLS authenticates workload identity at the connection layer; resource access still needs policy-based restrictions.

### 7.2. Authentication and Authorization

Common models include workload identity, client certificates, OAuth2 access tokens, signed requests, or platform-managed credentials. Do not put tokens or private keys into the connectivity map; record only credential type, issuer, rotation method, and owner.

Verify separately:

- Where network policies allow connections from.
- How authentication confirms who the caller is.
- How authorization decides what the caller may do.
- How audit logs record who accessed what and which action occurred.

The first three layers answer different questions. A service in a private subnet can still be accessed by an inappropriate workload if internal policies are overly broad. Nor should a valid token be granted permissions beyond the required scope.

## 8. Connectivity in Container and Kubernetes Environments

For workloads running in Kubernetes or similar container platforms, map both cluster-level connectivity and actual pod/service-to-service connectivity.

### 8.1. Components to Distinguish

- Pod/container listener port.
- Service port and `targetPort`.
- Ingress/Gateway and external load balancer.
- NodePort or `hostNetwork` if used.
- CoreDNS or cluster DNS resolver.
- NetworkPolicy ingress/egress.
- CNI and routes between nodes/pods.
- Service mesh sidecar, proxy ports, and mTLS policy.
- Connections from workloads to databases, brokers, and external systems.

For example, a Service may expose port 80 and forward to container port 8080; Ingress receives HTTPS 443 and forwards to the Service. When debugging, check each segment: DNS, load balancer, ingress rules, service selector/endpoints, pod readiness, `targetPort`, network policy, and container listener.

### 8.2. NetworkPolicy Example

The YAML below illustrates the concept of allowing API pods to receive connections only from the ingress namespace on TCP 8080 and allowing egress to the DNS resolver. Labels, namespaces, DNS ports, and dependencies must be adapted to the actual cluster; NetworkPolicy takes effect only if the CNI enforces it.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-restricted-traffic
  namespace: application
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
      ports:
        - protocol: TCP
          port: 8080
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

This example does not yet permit the API to connect to databases, brokers, telemetry, or external providers. Those flows must be added according to verified dependencies. A policy that selects pods without matching rules can block legitimate traffic; test both allowed and blocked paths before applying to production.

## 9. End-to-End Connectivity Verification

Having a configuration in a repository does not prove connectivity works. Test from the proper source, in the proper environment, and with the proper identity.

### 9.1. Verification Layers

| Layer | Common tools/methods | What to confirm |
|---|---|---|
| DNS | `dig`, `nslookup`, resolver logs | Name resolves to expected endpoint |
| Route | Route table, `ip route`, flow logs | Valid next hop and path exist |
| TCP reachability | `nc`, `Test-NetConnection`, connection test | Can open TCP connection to destination port |
| UDP reachability | Protocol-specific probe, packet/flow logs | UDP traffic reaches right endpoint and gets expected response |
| TLS | `openssl s_client`, client handshake logs | Certificate, hostname, chain, and TLS policy are valid |
| HTTP/API | `curl`, integration test, synthetic probe | Endpoint, status, auth, and response contract are correct |
| Application | Application logs, traces, dependency metrics | Request is actually processed with expected result |
| Policy | Firewall/security group/network policy logs | Only approved flows are permitted |

The commands are examples; use tools available and permitted in the environment. A successful TCP connect does not prove the API has correct authentication, the database query is authorized, or the application handles business logic properly. Verify across multiple layers.

### 9.2. Positive and Negative Testing

- **Positive test:** from a valid source, connecting to an approved destination and port must succeed.
- **Negative test:** from an invalid source, connecting to a disallowed port or endpoint must be blocked.
- **Identity test:** valid caller authenticates; wrong or missing credentials are rejected.
- **Authorization test:** valid identity lacking permissions cannot access out-of-scope resources.
- **Failover test:** when primary endpoint or route fails, backup path works as designed.
- **Rotation test:** certificates/credentials renew or rotate without exceeding acceptable disruption.

Negative testing is critical. Testing only allowed connections demonstrates functionality, not that policies properly block unintended paths.

### 9.3. Recording Evidence

Record the environment, source workload, destination, timestamp, protocol/port, identity used, result, configuration version, and executor. If a test fails, note the exact failure layer: DNS, route, firewall, TLS, authentication, authorization, or application. Avoid attaching packet captures or logs containing credentials or sensitive payloads to review records.

## 10. Designing Timeouts, Connection Pools, and Traffic Limits

Network connectivity may work yet fail to handle production load if timeouts, pools, and limits are misconfigured.

For each critical flow, review:

- DNS resolution timeout and caching.
- TCP connect timeout and TLS handshake timeout.
- Request/read/write timeout.
- Keep-alive, idle timeout, and connection lifetime.
- Maximum connection pool and server-side connection limits.
- Concurrency, queueing, and rate limits.
- Retries, backoff, jitter, and overall deadline.
- Circuit breakers and behavior when dependencies are unavailable.
- MTU, fragmentation, and payload limits if relevant.

Timeouts across clients, proxies, load balancers, and servers must be compatible. For example, a load balancer closing a connection before the server finishes can produce 502/504 errors or uncertain outcomes. Too small a connection pool causes queueing; too large a pool can exhaust database connections. Set values based on load testing, dependency limits, and latency budgets.

Do not retry all network errors unconditionally. For write operations, connection resets can occur after the server has already committed. Use idempotency keys or status lookup mechanisms to retry safely. Multi-layer retries need a shared budget to avoid load amplification when a dependency degrades.

## 11. Frequently Overlooked Network Dependencies

When inventorying egress and platform dependencies, do not list only business APIs. Several supporting endpoints are essential for startup, authentication, operations, and recovery.

| Dependency | Purpose | Consequence of losing connectivity |
|---|---|---|
| DNS/resolver | Resolve service names and external hostnames | Cannot locate dependencies even when target services are healthy |
| Identity provider/JWKS | Validate tokens or fetch signing keys | Requests rejected or token validation fails |
| Secrets manager | Retrieve credentials and certificates | Workloads fail to start or cannot rotate secrets |
| NTP/time service | Synchronize time | Tokens/certificates and timestamps may become invalid |
| Telemetry collector | Send metrics/logs/traces | Loss of observability or telemetry buffer exhaustion |
| Artifact/package registry | Pull images/packages during deploy or scale | Deployment/scale-out fails |
| Certificate authority | Issue/renew certificates | TLS connections may disrupt upon certificate expiration |
| Backup/object storage | Store backups and recovery data | Unable to perform backup/restore as planned |
| License/config/control endpoint | Fetch config or check entitlements | Certain features or workloads cannot operate |
| External provider | Payments, email, partner APIs | Dependent business capabilities degrade |

For each dependency, document endpoint, DNS, port, protocol, owner, criticality, timeout, fallback, alerts, and runbook. If the dependency has multiple endpoints per region or failover, map both primary and backup paths.

## 12. Firewall and Access Change Management

Network rules often outlive application changes if there is no review process. Every request to open connectivity should carry a purpose and an owner so it can be revoked when no longer needed.

Reference change process:

1. Requester specifies source, destination, direction, protocol, port, and business justification.
2. Destination service owner and network owner confirm the flow is required.
3. Security reviewer evaluates trust boundaries, data, and permission scope.
4. Rule is deployed via reviewed configuration management/IaC workflows.
5. Positive and negative tests run from the appropriate environment.
6. Change record, rule ID, approver, and evidence are saved.
7. Review date or expiration is set for temporary rules.

Do not open wide rules just to "get things running" and forget to revoke them. For diagnostics, use flow logs, firewall logs, or scoped, time-boxed tests. Emergency rules must have an owner, an expiration, and a post-change review.

## 13. Connectivity Matrix Example

The table below illustrates how to document an ordering service. Hostnames, ports, and subnets are hypothetical placeholders to show structure; replace them with verified values in the real system.

| ID | Source | Destination | Protocol/port | Purpose | Key controls |
|---|---|---|---|---|---|
| NET-01 | Internet client | `orders.example.test` / public edge | TCP 443 HTTPS | Call order API | WAF, TLS, rate limit, OIDC |
| NET-02 | Edge gateway | Order API service | TCP 8443 HTTPS | Forward requests | Private route, backend TLS, service identity |
| NET-03 | Order API workload | Order database | TCP 5432 TLS | Read/write orders | Workload allowlist, DB auth, TLS |
| NET-04 | Order API workload | Message broker | TCP 9093 TLS | Publish events | Egress policy, broker ACL, certificate |
| NET-05 | Notification worker | Email provider endpoint | TCP 443 HTTPS | Send notifications | Egress proxy, provider credentials, domain allowlist |
| NET-06 | Workload namespace | Cluster DNS | UDP/TCP 53 | Service discovery | DNS policy and resolver monitoring |
| NET-07 | Workload | Telemetry collector | TCP 4317 gRPC/TLS | Send telemetry | Namespace policy, collector auth |
| NET-08 | Operator via VPN | Admin endpoint | TCP 9443 HTTPS | Controlled operations | VPN group, MFA, RBAC, audit |

### 13.1. YAML Template for a Flow Record

```yaml
network_flows:
  - id: NET-03
    purpose: "Order API reads and writes order data"
    source:
      workload: order-api
      environment: production
      zone: application-private
    destination:
      service: order-database
      endpoint: "[private database endpoint]"
      zone: data-private
    direction: egress_from_source
    transport:
      protocol: TCP
      destination_port: 5432
      application_protocol: PostgreSQL
      encryption: TLS
    identity:
      authentication: workload_or_database_identity
      authorization: least_privilege_database_role
    controls:
      - source_security_group_or_network_policy
      - destination_firewall_or_security_group
    timeout:
      connect: "[approved value]"
      query: "[approved value]"
    owner:
      source_team: "[application owner]"
      destination_team: "[database owner]"
      network_team: "[network rule owner]"
    evidence:
      config: "[IaC or policy reference]"
      test: "[connectivity and authorization test]"
      verified_at: "[timestamp]"
```

This is a documentation template, not a deployment configuration. Never store passwords, tokens, private keys, or secret connection strings in inventory files.

## 14. Bringing the Connectivity Map into Operational Readiness Review

Reviewers need to confirm the map matches configuration and runtime, and that every critical flow has an owner, controls, and failure handling.

| ORR question | Evidence to inspect |
|---|---|
| Are critical ingress/egress/east-west flows listed? | Network flow inventory, architecture diagram, service catalog |
| Are source, destination, protocol, and port accurate? | Deployment config, listener config, DNS records, and endpoint owners |
| Do network rules follow least privilege? | Firewall/security group/network policy/IaC and review records |
| Are management endpoints protected? | VPN/bastion, MFA, RBAC, audit logs, and negative tests |
| Are TLS and certificates managed? | TLS config, certificate inventory, rotation tests, and expiry alerts |
| Do DNS and routes support failover? | DNS/route config, resolver tests, failover exercises |
| Is egress to providers controlled? | Egress allowlist/proxy logs, provider endpoint list, and owner |
| Can network failure layers be isolated? | Flow logs, firewall deny logs, DNS/TLS/application metrics |
| Have both allowed and denied flows been tested? | Positive/negative connectivity tests and change records |
| Are timeouts, capacity, and alerts appropriate? | Connection pool config, load tests, timeout metrics, and runbooks |
| Is the map updated upon changes? | Change process, IaC reviews, and verification dates |

Findings should be classified by impact. A database port exposed to the internet, an admin endpoint lacking strong authentication, or an essential dependency without a backup path may block release. An un-expired temporary rule may require an owner and remediation deadline. Any exception must have an authorized risk acceptor, mitigations, and a review deadline.

## 15. Connectivity Incident Runbook

Network runbooks must help on-call engineers isolate the failure layer and restore the service safely. Never start by indiscriminately opening firewall rules.

A common investigation sequence:

1. Identify affected user behavior, start time, and environment/region scope.
2. Check SLIs, error rates, latency, timeouts, and dependency health to gauge impact.
3. Verify DNS: does the hostname resolve to the expected endpoint?
4. Check routes, NAT, VPN, peering, or private endpoints along the path.
5. Check firewall/security group/network policy and allow/deny logs.
6. Check TCP/UDP reachability, listeners, and service endpoints.
7. Check TLS handshake, certificate expiry, hostname, and trust chain.
8. Check authentication/authorization and credential rotation.
9. Check proxies, load balancers, service meshes, and health checks.
10. Verify with a business request or synthetic test after recovery.

Runbooks should list platform-appropriate commands or dashboards, required permissions, escalation paths, and rule/config rollback steps. Record all network changes in incident/change records. If a temporary change resolves an incident, set a revocation deadline and post-incident review.

### 15.1. Scenarios to Prepare For

| Scenario | Symptoms | Investigation/remediation direction |
|---|---|---|
| DNS resolution failure | Unknown host, NXDOMAIN, timeout | Resolver, zone, record, TTL, upstream DNS |
| Connection refused | Host reachable but no listener or actively rejected | Service health, target port, listener, load balancer targets |
| Connection timeout | No response within timeout window | Route, firewall drop, NAT, endpoint health, network path |
| TLS handshake failure | Certificate/handshake error | Expiry, hostname, CA chain, protocol/cipher, mTLS identity |
| 502/503/504 at gateway | Backend unhealthy, upstream error, or timeout | Gateway route, health check, backend latency, pools, and dependencies |
| Intermittent packet loss | Flaky errors, fluctuating latency | Network telemetry, MTU, congestion, zone/region paths |
| Egress blocked | Provider or telemetry endpoint unreachable | Egress policy, proxy, DNS, NAT IP allowlist |
| Expiring certificate | Rising TLS errors or expiry alerts | Rotation, CA reachability, secret mount/reload |
| Connection exhaustion | Too many connections, rising pool wait | Pool sizing, leaks, server limits, concurrency, and retries |
| Unexpected rule change | Flow log denies or new access paths appearing | IaC/change history, rule owner, rollback, and audit |

## 16. Maintaining the Map Across the Service Lifecycle

The connectivity map must be updated whenever changes affect paths or access permissions, including:

- Adding/removing APIs, listeners, ports, hostnames, or webhooks.
- Changing subnets, VPCs/VNets, routes, NAT, firewalls, or network policies.
- Changing load balancers, ingress controllers, proxies, service meshes, or DNS zones.
- Adding/removing dependencies, providers, private endpoints, or VPN peers.
- Changing TLS termination, certificates, identities, or authorization policies.
- Changing deployment topology, namespaces, node pools, or regions.
- Changing backup, telemetry, secrets, or control plane procedures.

Tie map updates to pull request/IaC reviews, change requests, and release checklists. Partially automating collection from cloud inventories, Kubernetes services/ingresses/network policies, firewall rules, DNS zones, and flow logs reduces omissions; owners still need to confirm purpose, necessity, and access rights.

Periodically reconcile the map against live configuration and runtime observations. Look for unused rules, undocumented listening ports, newly appearing destinations, or unusual denied traffic. Do not delete a rule simply because no traffic appeared in a short window; confirm with the owner and usage cadence, especially for backups, disaster recovery, and scheduled jobs.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Drawing only service diagrams without ports/protocols | Cannot deploy rules or debug accurately | Maintain a flow inventory tied to each hop |
| Listing only ingress and ignoring egress | DNS, providers, telemetry, or secrets endpoints get blocked | Inventory outbound and shared platform dependencies |
| Documenting default ports | Misconfiguration when actual listeners change | Verify at runtime and distinguish service/target/external ports |
| Not identifying the initiator | Wrong-direction firewall rules or missed callbacks | Record source, destination, and direction by connection initiator |
| Opening overly broad CIDRs/ports | Increases attack surface | Least privilege, allowlists, and rule expirations |
| Treating a private network as sufficient security | Internal workloads can access each other overly broadly | Combine network policy, identity, and authorization |
| Skipping DNS/TLS checks | TCP works yet requests still fail | Verify layer by layer from name resolution to application |
| Skipping negative path tests | Unknown whether policy properly blocks unauthorized traffic | Run negative connectivity and authorization tests |
| No owner for rules | Nobody knows who can confirm or revoke | Assign source/destination/network owners and expiration |
| Not updating after changes | Drift between map and production | Link inventory to IaC/change/release processes |
| No connectivity runbook | On-call tries opening firewalls indiscriminately | Define investigation sequence, escalation, and rollback |

## 18. Connectivity Map Completion Criteria

The map is ready for ORR when the following conditions are met:

1. Network boundaries, trust zones, and control points are documented.
2. Critical ingress, egress, east-west, management, data, and observability flows are inventoried.
3. Every flow has source, destination, direction, protocol, destination port, DNS/endpoint, and purpose.
4. TLS, authentication, authorization, and network policies are documented at each relevant boundary.
5. Firewalls/security groups/routes/network policies have owners, justification, scope, and evidence.
6. DNS, identity, secrets, time, telemetry, backup, and provider dependencies are accounted for.
7. Positive tests, negative tests, and critical TLS/identity checks have recorded results.
8. Timeouts, connection pools, capacity, retries, and failover are evaluated for critical flows.
9. Dashboards, flow logs, alerts, and runbooks support connectivity incident investigation.
10. Processes exist to update, review, and revoke rules when architecture or needs change.

When each connectivity flow has a purpose, owner, least-privilege access, and verification evidence, the team can deploy the service consistently across environments, detect missing dependencies early, and troubleshoot incidents layer by layer. This provides the foundation for ORR to evaluate networking and access traceably before the service enters production.
