# Internal API: Attack Surface of Internal Interfaces

An **internal API** is a programming interface designed for components inside an organization or system to call one another. Callers may be backend services, workers, administrative applications, cloud workloads, service meshes, pipelines, or integration systems on a private network. Internal APIs typically process business data, identities, configurations, and operational actions, meaning unauthorized access or abuse can have severe impact.

The word "internal" describes intended usage scope, not proof that an API is secure. An API exposed only inside a VPC, VLAN, cluster, or VPN can still be reached when a workload is compromised, an internal account is taken over, DNS or service discovery is misconfigured, or a public application is exploited to send requests into the internal network. Attackers can move laterally from an initial foothold to other services if APIs overly trust one another.

In network attack surface management, internal APIs must be inventoried alongside callers, service identities, routes, protocols, data, permissions, network paths, upstream dependencies, and owners. Determine which APIs should be called only by specific workloads, which serve employees or administrators, which are reachable across VPNs, peering, or partner links, and which are exposed more broadly than intended.

## Where do internal APIs sit in the architecture?

Internal APIs typically connect application and infrastructure layers:

- Frontends or backends-for-frontends calling business services.
- Business services calling identity, payment, inventory, notification, or data services.
- Workers and schedulers calling APIs to execute jobs, reports, or periodic tasks.
- Control planes and management services handling configurations, deployments, secrets, and resources.
- Monitoring systems calling health, metrics, and diagnostic endpoints.
- Admin applications or support tools calling internal APIs for privileged actions.
- Cloud workloads calling metadata, identity, or resource-management APIs per assigned roles.

~~~mermaid
flowchart LR
    USER[Users] --> EDGE[Public API / edge]
    EDGE --> BFF[Backend for frontend]
    BFF --> ORDER[Order API]
    BFF --> CUSTOMER[Customer API]
    ORDER --> INVENTORY[Inventory API]
    ORDER --> PAYMENT[Payment adapter]
    WORKER[Background worker] --> ORDER
    WORKER --> NOTIFY[Notification API]
    ADMIN[Admin console] --> MGMT[Management API]
    IDP[Identity provider] --> AUTH[Internal auth service]
    ORDER --> AUTH
    CUSTOMER --> AUTH
    MESH[Service mesh / policy] -. identity and traffic policy .-> ORDER
    MESH -. identity and traffic policy .-> INVENTORY
    OBS[Logs / metrics / traces] -. observe .-> ORDER
~~~

Diagrams should be adapted to actual architecture. Some systems use a service mesh to authenticate workloads and encrypt east-west traffic; others use internal gateways, private load balancers, or direct connections. What matters is identifying real request flows, where policies are enforced, and which paths might bypass enforcement points.

## How do internal APIs differ from public APIs?

The primary differences typically lie in intended callers, exposure methods, network boundaries, and operational policies. Foundational security principles such as authentication, authorization, validation, logging, and lifecycle management still apply.

| Aspect | Public API | Internal API |
|---|---|---|
| Callers | External users, applications, or partners | Workloads, services, employees, or admin tools |
| Network exposure | Internet or public networks | Private networks, clusters, VPNs, peering, or private endpoints |
| Identity | User identity, client identity, API key, or OAuth client | Workload identity, service account, mTLS, user identity, or delegated identity |
| Authorization | Scope, role, tenant, object, and action | Service-to-service policy, workload role, object/tenant, and action |
| Threat sources | Internet users, bots, partners, compromised clients | Compromised workloads, insiders, leaked credentials, SSRF, and lateral movement |
| Discovery | Public DNS, docs, gateways, and client apps | Service registries, internal DNS, IaC, cluster configs, code, and telemetry |
| Monitoring | Edge gateways, WAF, API analytics | Service mesh, east-west telemetry, application logs, and cloud flow logs |
| Governance | Developer portals, public contracts, partner onboarding | Service catalogs, owners, dependency maps, workload policies, and change management |

Internal APIs may have fewer callers than public APIs, yet each caller frequently holds deeper privileges. An internal API authorized to read entire customer datasets or modify system configurations can pose greater risk than a public endpoint returning filtered data.

## Classifying internal APIs by purpose and trust level

Do not lump all internal APIs into a single trust zone. Classifying by function and impact helps determine appropriate policies.

| Category | Examples | Security concerns |
|---|---|---|
| Business service APIs | Order, customer, inventory, billing | Tenant/object permissions, sensitive data, business impact |
| Platform APIs | Service discovery, configuration, feature flags | Configuration changes, routing, multi-service blast radius |
| Management APIs | Deployment, cluster administration, cloud resource control | High privileges, MFA, approvals, auditing |
| Identity APIs | Token exchange, user/group lookups, policy decisions | Credentials, issuers, audiences, roles, identity data |
| Data APIs | Database proxies, search, analytics, object stores | Broad data access, exports, tenant isolation |
| Observability APIs | Metrics, traces, logs, profiling, diagnostics | Leakage of tokens, PII, topology, internal info |
| Worker/control APIs | Job submission, schedulers, queue administration | Job injection, resource abuse, task execution |
| Partner/private integration APIs | Connections between organizations and vendors | Inter-org trust boundaries, credentials, egress |
| Health/debug APIs | Health checks, readiness, diagnostics, debug | Disclosure of configs, internal states, or non-standard actions |

An API may span multiple categories. For instance, a deployment endpoint is both a management API and a control-plane API. Document actual capabilities and privilege levels rather than relying on service names alone.

## Network boundaries do not equal trust boundaries

VPCs, subnets, VLANs, Kubernetes namespaces, security groups, or VPNs can constrain transmission paths, but they do not verify caller identity or permissions. A workload inside the same network can still be compromised via application flaws, malicious dependencies, leaked credentials, or misconfigurations.

Assumptions to avoid:

- Requests from internal IPs are implicitly trustworthy.
- Services in the same cluster can call every endpoint.
- Pods or VMs in private subnets require no authentication.
- VPN users can access every API on the network.
- APIs with internal-only DNS cannot be discovered or reached.
- East-west traffic needs no encryption because it does not cross the Internet.
- Shared service accounts safely represent multiple workloads.

Design around per-request verification and caller-scoped permissions. Network policies reduce connectivity; workload identity establishes which service is calling; authorization determines what that service may do; application logic enforces permissions on specific data and actions.

## Workload identity and service-to-service authentication

Internal APIs must know precisely which workload is calling. IP addresses are rarely durable identifiers: pods get recreated, VMs change IPs, NAT masks multiple callers, and addresses get reused.

Common mechanisms:

- **Workload identity:** identities issued to services or workloads via cloud platforms, orchestrators, or identity providers.
- **mTLS:** client and server verify each other's certificates while encrypting the connection.
- **OAuth 2.0 client credentials:** services obtain scoped access tokens using client identity to call APIs.
- **Signed service tokens:** short-lived tokens issued by trusted issuers and validated for issuer/audience/expiry.
- **API keys:** usable in some integrations, provided they enforce least privilege, distinct consumer identifiers, rotation, and revocation.
- **Service mesh identity:** meshes issue workload identities and enforce policies on east-west connections.

Never share a single static secret across multiple services. If one workload is compromised, shared credentials allow attackers to impersonate multiple callers. Prefer per-workload, short-lived, automatically issued/revoked credentials with strict audience scoping.

### Verifying service-to-service tokens

When an API receives an access token or signed token, verify:

- Signature using trusted keys and permitted algorithms.
- Issuer matching the configured authority.
- Audience targeting the exact receiving API.
- Expiration and temporal claims.
- Scopes, roles, or claims required for the operation.
- Client/workload identity permitted to use the API.
- Absence of revocation or risk flags where the architecture supports status checking.

Never simply decode a JWT and trust its claims. Never accept arbitrary issuers or JWKS URLs from requests. APIs must reject tokens issued for other services when the audience does not match. For sensitive actions, additionally verify tenant, delegated user context, or transaction state.

### mTLS and certificate lifecycle

mTLS authenticates both client and server at the connection layer. Certificates must bind to explicit workload identities, carry appropriate lifetimes, and come from trusted CAs. Track:

- Which CAs and trust bundles are used.
- Which Subject/SAN or SPIFFE ID represents the workload.
- How certificates are issued, rotated, and revoked.
- Where private keys reside and who can read them.
- How gateways, sidecars, and backends validate certificates.
- Behavior when certificates expire or CAs change.

mTLS does not replace authorization. A service presenting a valid certificate should still be permitted to call only operations and resources allowed by policy.

## Authorization for internal APIs

Authentication answers who the caller is; authorization answers what the caller may do. Internal APIs often involve widely varying privileges among callers, so never grant blanket access merely because a service was authenticated.

Permission layers to evaluate:

- **Service-level:** whether service A may call service B.
- **API/operation-level:** which endpoints or methods service A may call.
- **Object-level:** which records, files, or resources the caller may access.
- **Tenant-level:** within which tenants or workspaces the caller may act.
- **Property-level:** which data fields the caller may read or modify.
- **Contextual:** permissions dependent on transaction state, time, environment, or approval conditions.

For example, a Notification API may read order statuses without modifying payment amounts. A reporting worker may read aggregated data without downloading full identity records. A Management API may allow a deployment service to update a single application without granting cluster-wide admin rights.

Enforce authorization at the backend close to the resource. Never rely solely on an internal gateway having authenticated a service or a network policy having permitted the connection.

## Service discovery, DNS, and internal routing

Internal APIs are commonly located via private DNS, service registries, Kubernetes Services, cloud service discovery, internal load balancers, or service mesh configurations. While supporting routing, these mechanisms introduce governance surfaces and confusion risks.

Inventory questions:

- Who can register or modify service records?
- Can callers select arbitrary hostnames or target addresses?
- Are internal DNS zones separated by environment and tenant?
- Are there legacy services, aliases, or ownerless records?
- Do gateway/mesh routes point to the right upstreams?
- Do wildcard or default routes expose unintended services?
- Do backends verify identity even when requests arrive through legitimate service discovery?
- Are DNS responses and service registries protected against unauthorized tampering?

Service discovery is not an authorization mechanism. Knowing a service's hostname does not confer permission to call it. Conversely, services omitted from documentation can still be discovered through DNS, configs, logs, or traffic.

## SSRF and accessing internal APIs

Server-Side Request Forgery (SSRF) can turn a public feature into a relay sending requests to internal addresses. Features such as image URL imports, webhook testers, URL previews, PDF renderers, or integration callbacks can be abused to make servers connect to internal APIs if target URLs are unconstrained.

Internal APIs become reachable via SSRF when:

- APIs rely solely on internal network placement without caller authentication.
- Workloads running URL-fetching features possess overly broad network access.
- Internal APIs accept default credentials or headers that can be forwarded.
- Metadata or management endpoints are reachable from workloads that do not need them.
- Proxies, redirects, or DNS resolution allow changing targets after validation.

Risk mitigations:

- Prohibit user-supplied arbitrary URLs when business functionality does not require them.
- Enforce allowlists for schemes, hostnames, and ports; prefer fixed destination lists.
- Resolve DNS and validate target addresses against policy, re-validating after redirects and prior to connecting.
- Block connections to loopback, link-local, private ranges, and metadata endpoints unless backed by a verified need.
- Scope egress by workload and route; do not grant broad internal network access to fetch services.
- Internal APIs still enforce workload identity, authentication, and authorization.
- Never forward user cookies, bearer tokens, or internal auth headers to unintended destinations.

Blocking SSRF at one layer does not replace internal authentication. If an endpoint can be reached from multiple workloads, it still needs explicit per-caller policies.

## Lateral movement through internal APIs

Lateral movement is expanding privileges or pivoting from a compromised system to others. Internal APIs become pivot paths when services over-trust each other or a workload's credentials carry excessive privileges.

Illustrative scenario:

1. A file-processing application is compromised.
2. The attacker uses the workload's network access to reach an internal API.
3. The target API checks only internal IPs or accepts a shared credential, so it allows the request.
4. The target service holds broad data-read permissions or calls a management API.
5. Impact spreads to additional data or systems.

No single catastrophic flaw is needed; multiple unconstrained minor permissions can chain into a major attack path.

To limit lateral movement:

- Issue distinct identities per workload.
- Allow services to call only required dependencies.
- Scope permissions by operation and object/tenant.
- Segment networks by service or functional group.
- Restrict egress and metadata access.
- Avoid sharing secrets across workloads.
- Monitor anomalous service-to-service calls and permission changes.
- Maintain procedures to revoke identities/certificates/tokens when a workload is compromised.

## Administrative internal APIs and special endpoints

Certain internal endpoints hold extensive power yet often go uninventoried because they sit outside normal business flows:

- Endpoints toggling feature flags, configurations, or routing.
- APIs creating, stopping, or deploying workloads.
- Endpoints managing queues, schedulers, jobs, or batches.
- APIs accessing secrets, certificates, keys, or identity mappings.
- Debug, profiling, heap dump, thread dump, or diagnostic endpoints.
- Health/readiness endpoints returning more detail than necessary.
- Metrics and tracing endpoints exposing sensitive labels, paths, or data.
- Backup, restore, export, and data migration APIs.

Not every health endpoint requires heavy authentication like a management API, yet content and network scope must still be constrained. Readiness/liveness generally need only minimal status; detailed diagnostics belong on separate access-restricted endpoints.

Management APIs should enforce:

- Dedicated admin identities and MFA for human interaction.
- Workload identities for automation rather than shared user credentials.
- Least-privilege permissions per resource and action.
- Approvals or separation of duties for high-impact actions.
- Immutable auditing or strong integrity protection for config changes.
- Network and endpoint restrictions; never expose publicly unless required.
- Controlled break-glass mechanisms with expirations and post-use review.

## Network segmentation and east-west policies

Network segmentation reduces available connection paths if a workload is compromised. Segmentation can rely on subnets, security groups, firewalls, Kubernetes NetworkPolicies, service mesh authorization, or cloud policies.

An east-west policy should define:

| Element | Question |
|---|---|
| Source workload | Which workload is allowed to initiate connections? |
| Destination service | Which service is allowed to receive connections? |
| Port/protocol | Which ports and protocols are genuinely required? |
| Identity | Is the caller verified by workload identity, mTLS, or token? |
| Operation | Which methods or routes may the caller invoke? |
| Data | What data may be exchanged and at what sensitivity? |
| Environment | Are rules scoped to dev/staging/prod? |
| Logging | Where are denied connections and policy changes recorded? |

Do not open all traffic between subnets or namespaces simply to avoid connection errors. Start from inventoried dependencies, apply least-privilege policies, and observe denied traffic before expanding rules. Policies must be managed alongside service changes to prevent drift.

## Encryption and data protection in east-west traffic

Internal traffic may cross multiple nodes, hosts, proxies, overlay networks, and cloud zones. When sensitive data traverses the network, evaluate encryption in transit and target authentication.

- Use TLS for HTTP/gRPC and supported protocols.
- Use mTLS when authenticating both client workloads and servers.
- Verify server hostnames, SANs, or workload identities.
- Never skip certificate verification to work around deployment issues.
- Manage CAs, trust bundles, and certificate rotation.
- Avoid transmitting tokens, secrets, or personal data in URLs or logs.
- Protect message brokers and queues with distinct identities, TLS, and authorization.
- Determine where TLS terminates and whether gateway-to-backend hops remain encrypted.

Encryption does not replace authorization or endpoint protection. An authorized caller can still access excessive data if policies are overly broad.

## Logging, telemetry, and anomaly detection

Internal APIs generate substantial inter-service traffic. Logging must support investigations without capturing raw credentials or sensitive payloads.

Useful metadata:

- Timestamp and request/correlation ID.
- Source workload identity and destination service.
- API route, operation, method, and version.
- Tenant or resource ID in a form compliant with data policies.
- Authentication result and authorization decision.
- Status code, latency, timeout, retry, and quota.
- Network zone, cluster, environment, or gateway/mesh identity.
- Changes to policies, certificates, token audiences, or service registrations.

Do not log bearer tokens, API keys, private keys, cookies, passwords, or unnecessary sensitive payloads. Synchronize clocks, restrict log read access, enforce retention, and protect telemetry endpoints. Gateway, service mesh, application, and cloud flow logs should share correlation IDs to trace requests across layers.

Alert signals:

- Workloads calling services never recorded as dependencies.
- Service identities invoking operations outside declared scopes.
- Spikes in rejected requests or authentication failures.
- One workload calling many services within a short timeframe.
- Administrative APIs called from unexpected identities or environments.
- Unusual changes to service discovery, routes, security groups, or NetworkPolicies.
- Workload connections to metadata endpoints or unneeded network ranges.
- Expiring, revoked, or abnormally reused tokens or certificates.

## Designing an internal API inventory

Internal APIs require records in a service catalog or inventory linking endpoints, callers, identities, network paths, and owners.

| Field | Details to record |
|---|---|
| API ID | Stable identifier of the internal API |
| Service name | Service or business domain name |
| Owner | Technical, business, and operational contacts |
| Environment | Development, staging, production, or other |
| Exposure | Cluster-only, VPC/private, VPN, peering, partner-private, or management |
| Host / route | DNS name, listener, path, port, and upstream |
| Protocol | HTTP/HTTPS, REST, GraphQL, gRPC, WebSocket, or message protocol |
| Operations | Methods, RPCs, topics, actions, or routes |
| Consumers | Permitted workloads, users, partners, or automation |
| Workload identity | Service account, SPIFFE ID, client ID, or identity reference |
| Authentication | mTLS, OAuth token, signed identity, API key, or other mechanism |
| Authorization | Service policies, scopes, roles, object/tenant, and operation permissions |
| Network policy | Source, destination, port, protocol, egress, and segmentation rules |
| Data classification | Inbound/outbound data, sensitivity level, and purpose |
| Dependencies | Upstreams, downstreams, databases, queues, and external providers |
| TLS / certificate | TLS termination, CA, certificate owner, and rotation |
| Rate / resource limit | Quotas, concurrency, timeouts, and payload limits |
| Logging / monitoring | Auditing, metrics, traces, alerts, and retention |
| Lifecycle | Proposed, active, deprecated, sunset, or retired |
| Evidence / last verified | IaC, gateway export, service registry, tests, and verification date |

Never store secrets, tokens, private keys, or certificate private material in the inventory. Use references to secret managers or identity issuance systems. For APIs with multiple operations and consumers, document permissions per operation rather than one broad service-wide entry.

## Discovery and assessment workflow for internal APIs

### 1. Define scope and network zones

List in-scope cloud accounts/projects, VPCs, subnets, clusters, namespaces, VPNs, peering, private endpoints, and environments. Identify service groups, administrators, partners, and owners. Separate production traffic from test/dev.

### 2. Gather configuration sources

Reconcile service catalogs, API specifications, gateways, ingresses, service meshes, DNS zones, cloud load balancers, Kubernetes Services, NetworkPolicies, security groups, and IaC. Record sources, environments, and collection timestamps.

### 3. Observe traffic and dependencies

Use logs, traces, service mesh telemetry, cloud flow logs, and application metrics to identify callers, destinations, operations, and frequencies. Combine traffic observation with source code and configs so low-traffic services are not mistaken for nonexistent ones.

### 4. Identify owners and consumers

For each API, record the owning team, calling workloads, purpose, data, and dependencies. APIs lacking clear owners or consumers must be verified; never shut down an endpoint merely because traffic was unobserved over a brief window.

### 5. Verify identity and authorization

Inspect workload identities, token issuers/audiences, mTLS, certificates, API keys, scopes, and policies. Use test callers to confirm services can invoke only required APIs/operations and cannot access out-of-scope objects or tenants.

### 6. Inspect network paths and bypasses

Compare gateway/mesh paths against direct backend connections. Check public listeners, private load balancers, routes, egress, metadata endpoints, and cross-zone links. Confirm backends do not treat internal IPs or client-supplied headers as proof of identity.

### 7. Assess administration and monitoring

Inspect management APIs, debug endpoints, health/metrics, log access, certificate lifecycles, service registrations, and policy modification privileges. Identify privileged actions needing approvals, auditing, and alerts.

### 8. Document, prioritize, and update inventory

Record APIs, routes, owners, consumers, identities, dataflows, network paths, policies, evidence, and priorities. Update whenever adding services, changing dependencies, rotating identities, altering routes, or retiring endpoints. Re-verify live configurations after remediation.

## Example: Order API calling internal Inventory API

An e-commerce platform runs an Order API and an Inventory API inside the same cluster. The Order API reads stock counts and reserves inventory during order creation. Neither API is Internet-public, yet both still require workload verification and authorization.

| Component | Design |
|---|---|
| Caller | Dedicated Order API workload identity |
| Destination | Inventory API service identity |
| Network | NetworkPolicy allows Order API to connect only to the required Inventory API port |
| Authentication | mTLS or workload token with exact issuer/audience |
| Authorization | Separate `inventory.read` and `inventory.reserve` scopes |
| Object/data | Operates only on SKUs and warehouses within permitted tenant/region |
| Resource limit | Per-caller timeouts, concurrency caps, and quotas |
| Audit | Logs principal, operation, order reference, result, and request ID |
| Revocation | Revoke identity/certificate/token if Order API is compromised |

The Inventory API must never accept requests merely because the source IP belongs to the cluster. It verifies the Order API's identity, checks operation scopes, and validates tenant/warehouse boundaries. Other workloads in the cluster cannot reserve stock without explicit policy grants.

### Scenarios to verify

| Scenario | Expected outcome |
|---|---|
| Order API invokes authorized operation | Permitted per policy and audited |
| Unrelated cluster workload calls Inventory API | Rejected when identity lacks permission |
| Token carrying audience for a different service | Rejected |
| Order API invokes inventory admin operation | Rejected unless granted dedicated admin permission |
| Caller accesses SKU belonging to another tenant | Rejected at business layer |
| Certificate or identity revoked | Connection/request rejected per revocation mechanism |
| Direct access to Inventory API outside network policy | Connection blocked or rejected by backend due to missing identity |

## Prioritizing internal API risks

Factors to weigh when ranking:

- APIs holding admin, config-modification, credential-issuance, or workload-deployment privileges.
- APIs handling personal data, financial records, identities, or secrets.
- Callers lacking distinct identities or sharing credentials.
- Authorization based solely on network/IP without workload identity.
- APIs reachable via SSRF or from workloads with broad egress.
- Backends directly reachable to bypass gateways or meshes.
- Service accounts holding permissions beyond their tasks.
- Missing owners, dependency maps, auditing, or revocation mechanisms.
- Legacy APIs, debug endpoints, or routes lacking known consumers yet remaining active.

| Priority | Indicators | Action |
|---|---|---|
| Critical | Admin or sensitive-data APIs reachable by unauthorized workloads; leaked credentials or signs of lateral movement | Restrict access per incident procedures, revoke credentials, and assess impact scope |
| High | Internal APIs trusting IPs/networks only, holding broad privileges, or allowing backend bypass | Add workload identity, operation-level authorization, and network policies |
| Medium | Owned APIs with incomplete inventory, logging, quotas, or lifecycle tracking | Schedule remediation with clear deadlines |
| Low | Clear callers/owners, least-privilege identity/permissions, restricted network paths, and monitoring | Maintain periodic reviews |

Prioritization must reflect impact, reachability, effective permissions, and evidence. An internal API with zero public traffic can still pose high risk if a compromised workload can invoke it with broad privileges.

## Controlled internal API testing within approved scope

Testing requires an approved list of services, hosts, ports, operations, workload identities, accounts, environments, and testing windows. For partner or vendor services, confirm corresponding scope. Never scan networks or call endpoints out of scope.

Test cases:

- Requests lacking identity or presenting wrong identity are rejected.
- Tokens with wrong issuer, audience, scope, or expiry are rejected.
- Certificates that are wrong, expired, or from unauthorized workloads are rejected.
- Services can invoke only explicitly authorized operations.
- Cross-scope object/tenant access is rejected.
- Workloads excluded from network policies cannot connect to listeners.
- Backends reject unauthenticated requests even when arriving from private networks.
- Direct connections cannot bypass required gateway/mesh policies.
- SSRF-prone fetchers cannot reach internal endpoints or metadata endpoints outside allowlists.
- Management/debug endpoints are reachable only from approved identities and networks.
- Rate limits, timeouts, and concurrency limits protect backends.
- Logs and traces capture caller, destination, and decision without storing tokens/secrets.
- Revoking a workload identity or certificate terminates access within required timeframes.

Use test workloads, test namespaces, and synthetic data. Never attempt lateral movement exploitation in production or use another workload's credentials. If an out-of-scope sensitive API is discovered accessible, halt testing and report via incident procedures.

## Maintaining internal APIs across their lifecycle

Internal APIs evolve as teams add services, split microservices, migrate clusters, switch cloud accounts, onboard partners, or change identity providers. Update the inventory when:

- Adding or removing routes, operations, listeners, or protocols.
- Adding consumers, workload identities, or service accounts.
- Changing issuers, audiences, scopes, certificates, or trust bundles.
- Changing network policies, security groups, routes, peering, or egress.
- Moving backends, databases, queues, or object storage.
- Adding management/debug endpoints or altering admin privileges.
- Changing service discovery, DNS, gateways, or service meshes.
- Discovering SSRF paths, backend bypasses, credential reuse, or lateral movement.

Embed API and dependency declarations into design/release workflows. Changes require reviewed owners, purposes, consumers, permissions, data classifications, and network paths. When retiring a service, revoke identities/credentials, remove routes and DNS records, update policies, and confirm no valid consumers remain.

Useful metrics include the percentage of internal APIs with owners, percentage using distinct workload identities, percentage of operations with explicit authorization, count of IP-only APIs, count of backends bypassing gateways/meshes, count of consumerless routes, count of uncontrolled management endpoints, and post-incident identity revocation time.

## Common misconceptions

- **"Internal APIs are safe because they lack public IPs."** SSRF, compromised workloads, VPNs, and peering still create access paths.
- **"Same VPC or cluster means same trust level."** Workloads hold distinct identities, privileges, and risk profiles.
- **"Internal IPs are service identities."** IPs change, get reused, or represent multiple workloads.
- **"mTLS alone handles permissions."** mTLS authenticates peers and encrypts connections; authorization must still restrict operations and data.
- **"Service discovery controls who can call an API."** Discovery merely locates targets; APIs must verify callers and permissions.
- **"Internal APIs do not need rate limits."** Bugs or compromised workloads can generate heavy load and impact sibling services.
- **"Health/debug endpoints are harmless."** Endpoints can leak topology, configurations, stack traces, or sensitive data.
- **"One shared service account is easier to manage."** Shared credentials widen blast radius and hinder caller attribution.
- **"Internal gateways protect every backend."** Backends may expose direct listeners or routes bypassing gateways.
- **"East-west traffic does not need TLS."** Private networks still contain boundaries and eavesdropping or spoofing risks in many environments.
- **"Zero traffic means an API is unused."** Periodic jobs or rare dependencies must be confirmed with owners before decommissioning.

## Self-check

1. How do internal APIs differ from public APIs? Why does "internal" not equal "trusted"?
2. Distinguish network segmentation, workload identity, and authorization.
3. Why are internal IPs unreliable as service identities?
4. What does mTLS protect, and which controls does it not replace?
5. How can SSRF create an access path to internal APIs?
6. How does lateral movement occur when services share broad credentials or permissions?
7. Which fields belong in an Internal API inventory?
8. Which changes should trigger a re-review of internal APIs and dependency maps?

## Conclusion

Internal APIs are a critical segment of the network attack surface because they connect workloads, data, and operational capabilities across the system. Private networks limit connectivity; they neither verify callers nor enforce permissions. Secure management requires inventorying services, routes, consumers, workload identities, authentication, authorization, dataflows, network paths, and owners. Combining distinct identities, least-privilege permissions, east-west segmentation, TLS/mTLS, egress restrictions, logging, and lifecycle governance helps reduce SSRF, backend bypass, and lateral movement. Reconciling internal APIs against service discovery, configurations, and observed traffic gives organizations visibility into internal paths and limits the blast radius when a workload is compromised.
