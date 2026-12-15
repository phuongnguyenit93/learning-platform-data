# Load Balancer

A load balancer is a component that distributes connections or requests across multiple backends to maintain availability, scale capacity, and control traffic. It may operate at the network/transport layer (Layer 4), the application layer (Layer 7), or combine multiple layers. In modern architectures, load balancers frequently serve as Internet entry points, TLS termination points, reverse proxies, service routing gateways, or traffic management boundaries between network zones.

In network attack surface management, a load balancer is a critical trust boundary. Listener configurations, routing rules, TLS settings, header forwarding, health checks, access controls, and the control plane determine which requests are accepted, which backends are reachable, and how client identity is propagated to applications. Misconfigurations can expose internal backends, bypass gateway controls, introduce request smuggling/desynchronization, spoof source IPs, expose management interfaces, or route sensitive traffic over unprotected hops.

The goal is to inventory all load balancers and listeners, map request flows and trust boundaries, manage configurations under least privilege, protect the control plane, verify TLS and proxy behavior, restrict backend exposure, monitor changes, and conduct scoped testing. Inventories must link each listener/rule to its hostname, protocol, certificate, backend, owner, environment, network policy, health check, and verification evidence.

## 1. What is a load balancer?

A load balancer accepts connections or requests at a representative address and distributes them across one or more backends. Backends may be web servers, API services, containers, VMs, database proxies, ingress controllers, or services inside an internal network.

Common objectives:

- **Availability:** shift traffic away from unhealthy backends and support multiple instances.
- **Scalability:** distribute load across multiple backends or regions.
- **Traffic management:** route by host, path, header, protocol, weight, or rule.
- **TLS termination:** decrypt TLS at the edge or proxy to inspect/route requests.
- **Policy enforcement:** apply access control, rate limiting, WAF, logging, or mTLS.
- **Service abstraction:** provide a stable endpoint even as backends change.

Load balancers may be physical appliances, virtual appliances, cloud services, software reverse proxies, Kubernetes ingresses/gateways, or service mesh gateways. Product names vary, but core security questions remain constant: who can send traffic, where traffic is distributed, which data proxies trust, who can alter configurations, and whether backends can be reached via alternate paths.

## 2. Where do load balancers sit in the network attack surface?

Load balancers often sit between trust zones and can become shared entry points for multiple applications.

| Placement | Examples | What to review |
|---|---|---|
| Internet edge | Public application load balancer | Listeners, TLS, WAF, host/path rules, backend exposure |
| Internal application tier | Internal load balancer between services | Network reachability, identity, mTLS, authorization |
| API gateway tier | Reverse proxy ahead of API services | Header normalization, auth policies, routing, rate limits |
| Kubernetes ingress | Ingress controller or Gateway API | Class/controller, annotations, namespace isolation, service exposure |
| Service mesh gateway | East-west or north-south traffic | Workload identity, mTLS, authorization policies |
| Database/protocol proxy | TCP proxy ahead of databases or message brokers | Source restrictions, protocol handling, authentication |
| Global traffic manager | DNS-based or anycast traffic distribution | Health policies, failover, geo rules, control plane |
| Management plane | Admin APIs, consoles, metrics, stats endpoints | Authentication, network isolation, privileged access |

An application request may traverse DNS/global traffic managers, CDNs, edge load balancers, WAFs, internal load balancers, and ingress controllers before reaching a backend. Each hop can alter headers, terminate TLS, or affect how requests are parsed. Map the entire path rather than inspecting only the first Internet-facing device.

## 3. Types of load balancers: Layer 4 and Layer 7

### Layer 4

A Layer 4 load balancer distributes connections using transport-layer metadata such as IP address, port, and TCP/UDP protocol. It normally does not parse HTTP content. Some implementations perform NAT or TCP proxying; client and backend connection handling varies by deployment mode.

Security characteristics:

- Can forward diverse protocols beyond HTTP.
- Does not typically inspect URLs, cookies, or application headers.
- HTTP policies like path routing, header validation, or WAF usually require another layer.
- Requires checking source IP preservation, SNAT, connection tracking, and network ACLs.
- Can expose TCP services or backend ports if listeners and target groups are overly broad.

### Layer 7

A Layer 7 load balancer understands application protocols like HTTP/HTTPS and can route by host, path, header, method, or cookie. It typically terminates TLS, injects headers, inspects requests, and enforces policies.

Security characteristics:

- Offers finer-grained routing and HTTP metadata control.
- Serves as a request parsing, normalization, and protocol translation point.
- Requires managing request smuggling/desynchronization risks across proxies/backends.
- May log URLs/headers; avoid storing credentials and sensitive data.
- If backends trust headers inserted by the load balancer, ensure only traffic from trusted proxies can reach backends.

| Criterion | Layer 4 | Layer 7 |
|---|---|---|
| Routing inputs | IP, port, protocol, connection | Host, path, method, header, cookie, HTTP metadata |
| HTTP inspection | Typically no | Yes |
| TLS termination | Possible depending on product/mode | Common in reverse proxies |
| WAF/application rules | Requires additional layer | Can be integrated or paired |
| Specific risks | Port exposure, source IP/NAT, connection state | Header trust, parser discrepancy, routing bypass, request desync |

Neither type is inherently more secure. Choose based on protocol needs and threat model, then lock down listeners, backends, and administrative privileges accordingly.

## 4. Traffic flows and trust boundaries

When analyzing load balancers, trace both client-to-backend requests and configuration management flows.

```mermaid
flowchart LR
    C[Client / Internet] --> D[DNS / Global Traffic Manager]
    D --> E[CDN / WAF]
    E --> L[Edge Load Balancer]
    L --> I[Internal Load Balancer / Ingress]
    I --> B[Application Backend]
    B --> S[(Data Services)]
    A[Admin / CI-CD Identity] --> M[Load Balancer Control Plane]
    M --> L
    L -. health checks .-> H[Backend Health Endpoint]
```

Boundaries to document:

- **Client-to-edge:** clients control requests, TLS negotiation, hosts, and certain headers.
- **Edge-to-proxy:** CDNs/WAFs may terminate TLS, normalize requests, or inject headers.
- **Proxy-to-backend:** proxies may use separate TLS connections, dedicated identities, or internal networks.
- **Health-check-to-backend:** health checkers send periodic probes and may reach dedicated endpoints.
- **Control-plane-to-data-plane:** configurations are pushed to listeners, target groups, and routing rules.
- **Operator/CI-to-control-plane:** identities holding permissions to alter traffic or certificates.

Never assume internal networks are implicitly trustworthy. If backends accept requests directly from clients or unauthorized workloads, load balancer controls can be bypassed.

## 5. Listeners, protocols, and port exposure

A listener defines the address, port, and protocol on which a load balancer accepts connections. Unneeded listeners expand the attack surface, particularly if an internal listener is inadvertently attached to a public interface or accepts unmanaged protocols.

Review:

- Are any listeners open on unnecessary ports or protocols?
- Do listeners bind to the intended public/internal addresses and subnets?
- Are TCP/UDP wildcard listeners overly permissive?
- Do HTTP listeners strictly redirect to HTTPS or do they still serve content?
- Are admin, stats, metrics, or debug listeners exposed on public interfaces?
- Are there legacy ports or listeners lacking active backends/owners?
- Do security groups, firewalls, or network ACLs restrict sources appropriately?
- Do IPv4 and IPv6 share equivalent policies, or has one been overlooked?

Build inventories per listener rather than only by load balancer name. A single load balancer can host multiple listeners with differing exposure levels and policies.

## 6. Routing rules and backend exposure risks

Routing rules can dispatch requests by hostname, path, method, header, query, cookie, or weight. Overly broad rules or unclear precedence can send requests to the wrong backend, bypass policies, or accidentally expose internal services.

Points to inspect:

- Are hostnames and path patterns specific to requirements?
- Are wildcard hosts/paths broader than intended?
- Is rule precedence explicit and free from shadowing by catch-all rules?
- Does the default action safely reject unmatched requests?
- Do admin/internal routes enforce appropriate source networks or identities?
- Do backend targets match the right service, environment, and tenant?
- Are legacy, test, debug, or staging routes still active?
- Can backends be accessed directly outside the load balancer?
- Is path normalization consistent between proxies and backends?

Never rely on obscure route names as a security control. Sensitive routes require authentication, authorization, and backend network controls. When the load balancer enforces WAF or access policies, verify direct backend paths cannot bypass that layer.

## 7. TLS termination and inter-hop encryption

TLS may terminate at the load balancer with downstream traffic sent to backends over HTTP or a separate TLS connection. This choice governs data confidentiality and integrity across every hop.

Models:

- **TLS passthrough:** load balancer forwards encrypted connections; backends handle TLS.
- **TLS termination:** load balancer decrypts TLS and processes HTTP.
- **TLS re-encryption:** load balancer decrypts at the edge and initiates a new TLS connection to backends.
- **mTLS:** clients and/or proxies/backends verify certificates bidirectionally per design.

Review:

- Do TLS versions and cipher suites comply with current baselines?
- Do certificates match hostnames, remain valid, and undergo managed rotation?
- Are private keys stored in appropriate secret/certificate managers?
- Do backend hops carry sensitive data requiring TLS/mTLS?
- Does the load balancer validate backend certificates instead of skipping validation?
- Do HTTP listeners serve sensitive content or accept credentials?
- Are SNI and `Host` checked consistently?
- Are TLS policies consistent across IPv4/IPv6, listeners, and deployment regions?

Never assume traffic between private subnets may travel in plaintext. Evaluate the threat model, network access privileges, and data sensitivity; for traffic needing end-to-end protection, use TLS to backends with strict certificate validation.

## 8. Certificate and private key lifecycle

Load balancers often hold certificates for many hostnames or applications. Weak certificate management risks outages, wrong-host certificate usage, or private key exposure.

Controls:

- Obtain certificates from approved CAs and issuance workflows.
- Bind certificates to specific hostnames/listeners; avoid broad wildcards when unnecessary.
- Store private keys in protected key/certificate management systems.
- Restrict who can read, replace, or export private keys.
- Automate renewals and monitor expiration dates.
- Revoke and replace certificates upon suspected key compromise.
- Log audit events whenever certificates or TLS policies change.
- Verify SNI/default certificates to prevent returning the wrong certificate.
- Remove unused certificates from listeners following defined procedures.

Test certificate rotation before broad rollout. Expired or misbound certificates cause outages; certificates applied to wrong hostnames disclose info or weaken server authentication.

## 9. Proxy headers and source IP trust

Reverse proxies commonly add or forward headers so backends know the client address, protocol, host, and original request metadata. Common headers include `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`.

These headers are client-spoofable data if proxies fail to strip client-supplied values and rewrite them from trusted observations. If a backend trusts unauthenticated headers, attackers can falsify logs, bypass IP allowlists, manipulate generated URLs/redirects, or subvert security logic.

Principles:

- Trust proxy headers only from identified proxy hops restricted via network policies.
- Edge proxies strip or normalize client-supplied header values before appending trusted metadata.
- Define the exact proxy chain and hop count; parse headers per standard rather than arbitrarily taking the first or last value.
- Backends must reject `X-Forwarded-*` from direct connections bypassing authorized proxies.
- Never use forwarded IPs as the sole factor for authentication or authorization.
- Log client IPs using verified logic while retaining proxy hop details for investigations.
- Normalize `Host` and scheme from trusted sources; never build password-reset links or absolute URLs from arbitrary headers.

Across multi-CDN/proxy topologies, define which hop inserts headers and which hop strips untrusted values. An overly broad trusted proxy list undermines all downstream assumptions.

## 10. Host headers, SNI, and routing consistency

HTTP `Host` (or `:authority` in HTTP/2) and TLS SNI can drive virtual host, certificate, and routing selection. If layers validate inconsistently, a request may be handled under a different hostname than the one authenticated during TLS.

Review:

- Does the listener enforce an allowlist of served hostnames?
- Is SNI compatible with the selected certificate?
- Are `Host`/`:authority` validated and normalized?
- Does the default virtual host reject unrecognized hosts?
- Do backends trust `Host`/`X-Forwarded-Host` when constructing absolute URLs?
- Do wildcard-host routes direct traffic toward sensitive backends?
- Do redirects, canonical URLs, and password-reset links use statically configured hostnames?
- Are there discrepancies among HTTP/1.1 `Host`, HTTP/2 `:authority`, and proxy metadata?

Never use arbitrary `Host` headers to decide trusted origins or construct security-sensitive links. Enforce configured domain allowlists at both the edge and the application.

## 11. Request smuggling and HTTP desynchronization

Request smuggling/desynchronization occurs when two components along the path interpret request boundaries differently. For example, a proxy and backend may disagree on `Content-Length`, `Transfer-Encoding`, duplicate headers, or protocol translation, causing requests to merge, split, or misroute.

Load balancers/reverse proxies play a central role because they often parse HTTP on one side and issue new requests or forward raw bytes to backends.

Points to review:

- Are proxy and backend versions supported and properly patched?
- Are duplicate or conflicting framing headers consistently rejected or normalized?
- Do parsers exhibit quirks with whitespace, casing, line endings, or header folding?
- Is HTTP/2-to-HTTP/1.1 translation updated and tested?
- Does the proxy reuse backend connections safely?
- Can backends receive bytes differently than parsed by the proxy?
- Does error handling close connections upon invalid framing?

Controls:

- Keep proxies and backends updated and configured per vendor hardening guides.
- Reject requests with conflicting framing or malformed headers.
- Normalize requests at a single trusted boundary and avoid forwarding raw ambiguity.
- Align protocol policies between edge and backends.
- Test using dedicated suites in approved staging/lab environments.
- Monitor anomalies in response queues, request timeouts, and backend connection reuse.

Never run desync payloads against production systems or out-of-scope services. Parser discrepancy testing requires isolated test environments with observable, recoverable backends.

## 12. Health checks and failover behavior

Health checks determine whether backends are eligible to receive traffic. Weak health checks, wrong endpoints, or checks unrepresentative of real readiness can send traffic to broken backends or pull healthy ones out of rotation.

Review:

- Do health endpoints check only required state without disclosing sensitive info?
- Are health endpoints publicly reachable outside the load balancer?
- Do health checks use HTTP, HTTPS, or TCP, and validate certificates when using TLS?
- Are intervals, timeouts, thresholds, and recovery settings appropriate?
- Do health checkers transmit headers or credentials?
- Can backends report healthy simply by returning a success code while critical dependencies fail?
- Can health checks generate excessive load or be abused?
- Can failover divert traffic to unapproved regions or backends?

Health checks should evaluate readiness without turning into debug endpoints. Never return versions, environment variables, database details, or unnecessary internal metadata. If authentication is required, use product-supported mechanisms without embedding easily leaked secrets into configs or logs.

## 13. Session affinity and state management

Session affinity (sticky sessions) attempts to route a client's requests to the same backend over a window of time. It can support apps storing session state in local memory, while introducing tight coupling to specific backends.

Risks and questions:

- Are affinity cookies signed or integrity-protected?
- Can clients tamper with cookies to steer backend selection?
- Does affinity degrade load balancing or create hotspots?
- When a backend becomes unhealthy, are sessions migrated safely?
- Does session state reside in a shared store instead of local process memory?
- Do affinity cookies enforce `Secure`, `HttpOnly`, and `SameSite` appropriately?
- Do cookies expose backend identifiers or internal topology?

Never treat session affinity as authorization. Backends must verify sessions/tokens and permissions on every request. Where feasible, use shared session stores or controlled stateless session designs to eliminate single-backend dependencies.

## 14. WAF, rate limiting, and traffic policies

Some load balancers integrate WAF or traffic policies. These provide defense-in-depth layers, not replacements for input validation and authorization in applications.

Review:

- Is the WAF attached to the right listeners, hostnames, and routes?
- Do any routes or listeners bypass the WAF?
- Are rule exceptions overly broad or ownerless?
- Are rate limits scoped appropriately by client identity, account, route, or resource?
- When identifying client IPs, is the proxy chain trusted?
- Do policies differ between IPv4 and IPv6 or across regions?
- Is logging sufficient for investigation without storing credentials or sensitive bodies?
- Is the WAF's fail-open/fail-closed behavior on failure explicitly approved?

IP-only rate limiting can impact users behind NAT or be evaded across multiple addresses. Choose dimensions aligned with business risk, combine account/session/API key limits where possible, and ensure backends enforce protective limits as well.

## 15. Backend exposure and network segmentation

A load balancer provides no security boundary if backends remain directly reachable from the Internet or unrelated subnets.

Check:

- Do backends accept traffic solely from authorized load balancers/proxies?
- Do security groups/firewalls/network policies restrict sources and ports?
- Are unnecessary public IPs or public listeners present on backends?
- Do routes exist from user networks, build agents, or untrusted workloads to backends?
- Do backends enforce independent authentication and authorization rather than trusting load balancer passage?
- Are health check, admin, and debug ports overly exposed?
- Is network segmentation preserved across production, staging, and development?
- Do IPv6 paths or alternate DNS names expose backends?

Apply defense in depth: load balancers control ingress, network policies restrict backend connectivity, and applications still enforce authentication and authorization. Never treat proxy source IPs as sole proof of user or workload identity.

## 16. Control plane and administrative privileges

The control plane lets operators create listeners, alter routing rules, swap certificates, update backends, modify health checks, and adjust network policies. Anyone controlling the control plane can reroute traffic and potentially intercept, divert, or observe data.

Controls:

- Restrict administration to identity providers and MFA per policy.
- Enforce separate roles for read-only, operator, network admin, and security admin.
- Scope privileges by account, project, subscription, region, or resource.
- Avoid shared admin accounts or long-lived access keys when short-lived identities exist.
- Protect admin APIs/consoles with private access, VPN, bastion, or privileged access workflows.
- Log audit events for changes to listeners, routes, targets, certificates, policies, and logging.
- Periodically review IAM permissions and service principals.
- Enforce approvals/change management for sensitive production changes.
- Monitor drift between declarative configs and runtime state.

Never conflate a public data plane with the control plane. A load balancer serving Internet traffic does not require its admin console/API to be public.

## 17. Management, metrics, and debug interfaces

Some proxies expose stats pages, admin sockets, metrics endpoints, health dashboards, or debug interfaces. These interfaces can disclose hostnames, backends, request rates, errors, versions, connection state, or configs.

Review:

- Are management interfaces bound to loopback/private interfaces?
- Do they require authentication and authorization rather than relying solely on the internal network?
- Are they reachable via public listeners or wildcard routes?
- Do metrics include sensitive labels such as full URLs, user IDs, or tenants?
- Is debug mode enabled in production?
- Can admin sockets or APIs modify configs?
- Are product versions and banners unnecessarily exposed?
- Are access and changes logged in audit trails?

Expose metrics only to authenticated collectors over restricted networks. Never leave stats endpoints on public routes assuming obscure URLs protect them.

## 18. Logging, observability, and data protection

Load balancers observe IP addresses, hosts, paths, headers, timestamps, status codes, and TLS metadata. Logs are invaluable for investigations yet risk becoming repositories for credentials or personal data.

Events to log:

- Listener and routing rule modifications.
- Backends added, removed, or marked unhealthy.
- TLS handshakes, certificate selection, and backend verification errors.
- Accepted/rejected requests, status codes, route IDs, and backend targets.
- WAF/rate-limit actions and policy versions.
- Health check outcomes, failovers, and zone/region shifts.
- Admin API/console access and privileged modifications.
- Config drift, deployments, and rollbacks.
- Protocol errors or parser anomalies.

Never log `Authorization` headers, cookies, session tokens, API keys, or sensitive bodies. URL queries may carry tokens; redact them or log path templates per policy. Restrict log read access, retention, and SIEM exports, and protect logs against unauthorized tampering.

Useful metrics:

- Request/connection rates and backend distribution.
- TLS handshake failures, certificate expiry, and protocol versions.
- Healthy/unhealthy target counts.
- 4xx/5xx rates, timeouts, resets, and connection queues.
- WAF/rate-limit actions.
- Control-plane change counts and config drift.
- Direct-access attempts against backends.
- Health check latency/failures.

## 19. Cloud load balancers and environment configuration

Cloud providers offer application/network/classic load balancers, gateways, global accelerators, and managed ingresses. Even when providers manage physical infrastructure, configuring listeners, certificates, backends, IAM, logging, and network exposure remains the organization's responsibility under shared responsibility.

Points to review:

- In which account/project/subscription is the load balancer deployed?
- Is the scheme internet-facing or internal?
- Are subnets, security groups, firewalls, and route tables accurate?
- Are listeners, target groups, backend ports, and health checks appropriate?
- Where can cross-zone load balancing and failover send traffic?
- Are access logs, connection logs, and audit logs enabled and stored securely?
- Where are certificates sourced and who can attach them?
- Do resource policies, IAM roles, and service-linked roles follow least privilege?
- Are there orphaned, test, or ownerless public load balancers?
- Are configurations managed via IaC with drift detection?

Never infer security simply because a service is managed. Inspect runtime configurations and documentation for the exact product/version in use.

## 20. Kubernetes ingress and gateway controllers

In Kubernetes, Ingress or Gateway API resources configure controllers fronting Services and Pods. Controllers may hold permissions to read across namespaces, provision cloud load balancers, or alter routing depending on implementation.

Review:

- Which controller handles Ingress/GatewayClass and what version is running?
- Who can create or edit Ingress, Gateway, HTTPRoute, and annotations?
- Can one namespace/team create routes pointing to sensitive services in another namespace?
- Which annotations for snippets, rewrites, auth bypass, or custom configs are permitted?
- Does the controller hold broader cloud/IAM permissions than necessary?
- Are controller admin/metrics ports exposed?
- Are TLS secrets namespace-scoped with restricted read access?
- Are default backends and wildcard hosts configured securely?
- Do NetworkPolicies restrict backend Pods to receiving traffic only from authorized controllers?

Annotations and custom resources can alter proxy behavior drastically. Enforce admission policies, RBAC, and config reviews rather than letting every team set arbitrary options.

## 21. Configuration as code, change control, and drift

Load balancers can change rapidly via consoles, APIs, IaC, or controllers. Manual out-of-band changes create drift, expose listeners publicly, or alter backends without code review visibility.

Controls:

- Manage listeners, rules, certificate bindings, target groups, and security policies via IaC where appropriate.
- Review changes like code; require owner, justification, scope, and rollback plans.
- Run CI checks for public listeners, wildcard routes, weak TLS, public backends, and admin exposures.
- Use policy-as-code to reject baseline-noncompliant configurations.
- Detect drift between desired state and runtime.
- Restrict direct console mutations; document emergency exceptions.
- Tag/label owners, applications, environments, data classifications, and expirations.
- Audit orphaned resources and unused rules.
- Verify live listeners and backends after deployment rather than checking IaC files alone.

IaC improves repeatability and reviewability but does not inherently ensure secure content. Inspect shared modules, provider versions, state access, and pipeline permissions.

## 22. Designing a load balancer inventory

The inventory must record both resources and individual listeners/rules because a single load balancer can serve multiple applications and trust zones.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identity | LB ID, provider/resource ID, application ID | Asset linkage |
| Ownership | Business owner, technical owner, platform team | Accountability |
| Exposure | Internet-facing/internal, IP family, region/zone | Reachability assessment |
| Listener | Address, port, protocol, TLS policy | Reception points |
| Routing | Host/path/method rules, default action, priority | Backend selection |
| Backend | Target group, service, port, subnet, direct exposure | Path to application |
| TLS | Certificate ID, expiry, SNI, backend TLS/mTLS | Encryption governance |
| Proxy trust | Forwarded header policy, trusted hops, normalization | Source metadata validation |
| Health | Protocol, path, interval, timeout, threshold | Failover assessment |
| Security | WAF, rate limit, ACL, security group, network policy | Control tracking |
| Control plane | IAM roles, admin endpoints, CI/CD identities | Admin protection |
| Logging | Access logs, audit logs, metrics, retention | Monitoring |
| Lifecycle | Active, deprecated, orphan, exception, review date | Change tracking |
| Evidence | Config source, scan/test date, observed_at | Traceability and freshness |

Example record:

```yaml
load_balancer_id: customer-edge-prod
application: customer-portal
exposure: internet_facing
region: primary-region
listeners:
  - port: 443
    protocol: HTTPS
    hostnames:
      - portal.example.test
    tls_policy: approved-modern-policy
    certificate_ref: cert-customer-portal
    routing:
      default_action: deny
      backend: customer-portal-service
    waf_policy: customer-edge-baseline
  - port: 80
    protocol: HTTP
    action: redirect_to_https
backend:
  network_scope: private
  direct_public_access: denied
  tls_to_backend: enabled
proxy_trust:
  trusted_proxy_hops: 1
  client_supplied_forwarded_headers: stripped
health_check:
  protocol: HTTPS
  path: /health/ready
  response_detail: minimal
control_plane:
  admin_access: private
  privileged_change_audit: enabled
owner: customer-platform
lifecycle_status: active
```

Values are illustrative only. Never store private keys, credentials, cookies, or tokens in the inventory. Use references to certificate managers, secret managers, and IAM systems.

## 23. Scoped load balancer testing

Testing must explicitly define resources, listeners, hostnames, backends, network zones, and change permissions. Prefer configuration reviews and observable traffic analysis; send active traffic strictly within approved bounds.

Test plans should record:

- Load balancer ID, account/project, region, and environment.
- In-scope hostnames, listeners, ports, protocols, and routes.
- Backend targets and service owners.
- Permitted source IP ranges and excluded assets.
- Test accounts, roles, and authentication methods.
- Request rate, connection count, duration, and testing window limits.
- TLS, header, health check, WAF, and routing behaviors to verify.
- Stop conditions, contacts, and rollback plans.
- Storage locations for evidence, log references, and config snapshots.

Safe verification steps:

1. Reconcile resource inventories against runtime configs and IaC.
2. Verify public/internal exposure, IPv4/IPv6, and unneeded listeners.
3. Verify TLS versions, certificate bindings, SNI, and backend TLS per policy.
4. Send valid requests for in-scope hostnames/paths to verify routing and default actions.
5. Verify backends cannot be reached directly from out-of-scope sources.
6. Confirm proxy headers are stripped/overwritten and backends trust only authorized proxies.
7. Confirm health checks disclose no sensitive info and failover matches design.
8. Confirm admin/metrics interfaces are reachable only from authorized networks and identities.
9. Cross-check access/audit logs, rate limits, WAF, and alerts.
10. Inspect config drift and IAM permissions able to modify the load balancer.
11. Repeat checks after remediation and update the inventory.

Never execute stress tests, floods, protocol desynchronization payloads, or production listener/route changes without separate explicit approval and impact controls. Use staging/labs and test harnesses for request parsing, TLS downgrade, or failover edge cases.

## 24. Remediation and risk response

When a listener, route, or control plane exhibits risky configuration, identify affected resources, traffic paths, backends, and owners before making changes.

Response workflow:

1. Document load balancer ID, listener, rule, backend, timestamp, and discovery source.
2. Identify impacted traffic and applications; check dependencies and change windows.
3. For severe exposures, apply emergency mitigations such as source restrictions, closing listeners, or blocking routes.
4. Verify backends have no remaining direct access paths bypassing policy.
5. Fix TLS, certificates, proxy headers, routing, health checks, or control-plane IAM based on root cause.
6. Inspect logs, certificate/key events, config changes, and network flows for signs of abuse.
7. Revoke credentials/certificates if compromise is evidenced.
8. Deploy changes with rollback readiness and verify the data plane post-deployment.
9. Update inventories, owners, exceptions, alerts, and evidence.

Do not fix only an edge listener if the backend remains public or another load balancer shares the same rule. Locate shared configurations, IaC modules, and sibling environments using the same deployment pattern.

## 25. Common mistakes

- **Treating a load balancer as a simple network device:** overlooks TLS, HTTP parsing, header trust, and control planes.
- **Assuming private backends are safe enough:** overlooks direct access from other subnets or workloads.
- **Trusting `X-Forwarded-For` from any source:** lets clients spoof IPs or bypass IP-based policies.
- **Checking IPv4 only:** misses IPv6 listeners or backend exposure.
- **Using overly broad wildcard hosts/paths:** accidentally exposes internal services on public routes.
- **Default action allowing forwarding:** unmatched requests reach unintended backends.
- **TLS protecting the edge only:** sensitive data travels in plaintext between proxy and backend without assessment.
- **Skipping backend certificate validation:** encryption exists without authenticating the target server.
- **Health checks returning excessive details:** leaks topology, versions, or dependencies.
- **Exposing stats/admin endpoints on public interfaces:** leaks operational data or admin privileges.
- **WAF present but bypassable:** creates an illusion of protection while direct backend paths remain open.
- **Ignoring request parsing across hops:** misses request smuggling/desync.
- **Managing via console only:** creates config drift and unreviewed changes.
- **Missing audit events:** makes it hard to identify who changed traffic or certificates.
- **Using sticky sessions as authorization:** backends must still verify identity and permissions.

## 26. Practical example: reviewing a public application load balancer

A customer portal uses a public application load balancer at the edge forwarding traffic to internal services. The security team reviews listeners, routing, TLS, headers, and backend network policies.

| Observation | Risk | Remediation |
|---|---|---|
| HTTP listener still forwards requests | Credentials or data may traverse HTTP | Redirect strictly to HTTPS or reject |
| Default rule forwards to a generic service | Unrecognized hosts/paths hit unintended backends | Enforce default deny and explicit rules |
| Backend public IP remains open | Allows bypassing WAF/load balancer | Remove public exposure; allow proxy sources only |
| Backend trusts client `X-Forwarded-For` | IP logs and policies can be spoofed | Edge strips client headers and writes trusted values |
| Admin metrics share public interface | Exposes topology and operational data | Move to private endpoint requiring identity |
| Logs capture full query strings | May store tokens or personal data | Redact and log path templates only |

The owner implements default deny, restricts HTTP listeners, configures TLS re-encryption, locks down backend security groups, normalizes forwarded headers, and moves metrics to the management network. The team verifies from test sources that backends are not directly reachable, invalid host requests are rejected, and logs no longer contain tokens. The inventory is updated with listeners, certificates, backends, owners, and policies.

This example shows that securing a load balancer requires covering the edge, backends, and control plane together. TLS on a listener is insufficient if backends are public, header trust is broken, or admin interfaces are exposed.

## 27. Load balancer management checklist

- [ ] All load balancers, listeners, hostnames, ports, and protocols are inventoried.
- [ ] Internet-facing and internal exposures are distinguished, including IPv4/IPv6.
- [ ] Unnecessary, debug, admin, and metrics listeners are removed or restricted.
- [ ] Routing rules are explicit; default actions reject unrecognized requests.
- [ ] Backends accept traffic only from authorized proxies/load balancers.
- [ ] TLS policies, certificates, SNI, and private key lifecycles are managed.
- [ ] Backend hops use TLS/mTLS when security requirements dictate.
- [ ] Forwarded headers are stripped/overwritten at trust boundaries and backends trust only verified proxies.
- [ ] `Host` and `:authority` are validated consistently with SNI and allowed hostnames.
- [ ] Request parsers/proxies/backends are patched and checked for framing discrepancies.
- [ ] Health checks are minimal, disclose no sensitive details, and fail over per policy.
- [ ] Session affinity is never used in place of authorization.
- [ ] WAF/rate limits are applied to the right listeners/routes with owners for exceptions.
- [ ] Control planes enforce MFA, least privilege, and auditing.
- [ ] Metrics/admin endpoints sit on management networks with authentication.
- [ ] Access logs do not store tokens, cookies, or unnecessary sensitive data.
- [ ] Cloud/Kubernetes controllers, IAM, and network policies have been reviewed.
- [ ] IaC, policy-as-code, and drift detection cover critical configurations.
- [ ] Testing defines scope, rate limits, stop conditions, and rollback.
- [ ] Changes to listeners, routes, certificates, and backends have owners and verification evidence.

Load balancers act as both traffic control points and elements of the attack surface. When every listener, routing rule, trusted header, TLS hop, backend, health check, and control plane is inventoried—and configurations are reviewed, monitored, and tested within scope—organizations reduce the risk of service exposure, metadata spoofing, request parsing discrepancies, and unauthorized traffic shifts.
