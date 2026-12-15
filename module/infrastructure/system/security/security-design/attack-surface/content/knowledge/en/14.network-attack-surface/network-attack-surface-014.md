# Egress Path

## Lesson Objectives

After this lesson, you will be able to explain what an egress path is and why outbound connections form a critical part of the network attack surface; map outbound flows from workloads through DNS, proxies, firewalls, NAT, and destinations; assess risks from SSRF, cloud metadata access, data leakage, and unauthorized command channels; and design egress policies around identity, destination, protocol, and business purpose. You will also know how to govern egress in cloud, container, and Kubernetes environments, track changes, investigate anomalous connections, and test within approved scope.

## 1. What is an egress path?

An **egress path** is the network route a system, application, server, container, or workload uses to establish outbound connections beyond its network boundary or managed environment. Connections may target internal services in other networks, cloud services, partner APIs, SaaS providers, software repositories, or the Internet.

Egress is not a single firewall rule. An outbound flow typically traverses multiple components:

- The application or process initiating the connection.
- A DNS resolver or name-resolution mechanism.
- Routing tables, subnets, and network interfaces.
- Network firewalls, security groups, network ACLs, or host policies.
- NAT gateways, egress gateways, or forward proxies.
- TLS inspection, service meshes, or network security appliances if present.
- The destination, such as an API, database, object store, SaaS, or public endpoint.

```mermaid
flowchart LR
    A[Application / workload] --> B[DNS resolver]
    A --> C[Host / pod network policy]
    C --> D[Subnet route]
    D --> E[Firewall / security group]
    E --> F[Proxy / egress gateway]
    F --> G[NAT / internet gateway]
    G --> H[External destination]
    H --> I[Response path]
```

A single workload may have multiple egress paths: direct via NAT, through a proxy, through a service mesh, via a private endpoint, or across a shared gateway. Alternate paths may appear only when an application falls back, when a proxy becomes unavailable, or when DNS returns different addresses.

Egress paths belong to the attack surface because outbound connections can exfiltrate data, reach unintended internal resources, download untrusted code or configurations, or allow a compromised process to communicate with external infrastructure.

## 2. Why must outbound connections be controlled?

Many organizations focus on inbound firewalls to block external connections coming in. Yet an exploited application can leverage the workload's existing network privileges to initiate connections outward. When outbound access is unconstrained, a flaw in one service can become a stepping stone to other systems or a data exfiltration channel.

Common risks:

- **Server-side request forgery (SSRF):** an application is tricked into sending requests to internal addresses, metadata services, or control planes.
- **Data exfiltration:** sensitive data is transmitted to unapproved services, domains, or IPs.
- **Command-and-control traffic:** a compromised process establishes outbound connections to external control infrastructure.
- **Dependency compromise:** a workload pulls packages, images, scripts, or configurations from untrusted sources.
- **Credential exposure:** internal tokens or headers are accidentally sent to wrong destinations or redirects.
- **Lateral movement:** a workload connects to databases, admin APIs, or unrelated services beyond its needs.
- **Policy bypass:** an application bypasses proxies or egress gateways via direct routes, IPv6, DNS-over-HTTPS, or alternate protocols.
- **Resource abuse:** a process opens excessive connections, transfers large volumes, or retries continuously, driving up cost and degrading availability.

Controlling egress limits blast radius after workload compromise, prevents out-of-scope reachability, and keeps data flows observable, explainable, and auditable.

## 3. Egress path inventory

To govern outbound traffic, first document which workloads may connect where, over which protocols, for what purpose, and who owns the flow.

An egress record should capture:

| Field | Purpose |
|---|---|
| Flow ID | Stable identifier for the outbound flow |
| Source workload | Initiating service, pod, VM, function, or process |
| Source identity | Service account, workload identity, or principal |
| Source network | VPC/VNet, subnet, namespace, cluster, and environment |
| Destination | FQDN, IP/CIDR, private endpoint, or service reference |
| Port/protocol | TCP, UDP, HTTPS, DNS, database protocol, or other protocol |
| Purpose | API call, telemetry, package retrieval, webhook, or updates |
| Path | Direct, proxy, egress gateway, NAT, or private link |
| Data classification | Types of data permitted to leave |
| Authentication | mTLS, OAuth token, API key, or workload identity |
| Policy | Allowlists, firewall rules, proxy policies, and quotas |
| Owner | Responsible teams for source and destination |
| Evidence/last verified | Discovery source, logs, and verification timestamp |

Examples of flows to inventory:

- API backend calling a payment provider over HTTPS.
- Worker delivering webhooks to tenant-configured endpoints.
- Containers pulling packages from registries during build or runtime.
- Workloads shipping logs and metrics to telemetry collectors.
- Services calling cloud object storage over private endpoints.
- Pods querying DNS resolvers and calling services in other namespaces.
- Servers fetching OS patches from managed repositories.

Avoid a blanket "allow Internet" rule for a group of workloads simply because all require updates or API calls. Separate flows by function, owner, and sensitivity to grant only necessary permissions.

## 4. Mapping boundaries and actual paths

Logical network diagrams do not always match real packet paths. Requests can be steered through proxies by environment variables, route tables, service meshes, or library settings. Child processes may ignore proxy configs; some applications use embedded DNS resolvers.

When mapping, determine:

- Which workload initiates the connection and under which user/service identity?
- Where is DNS resolved and which resolvers are trusted?
- Is the destination specified by hostname, IP, service discovery, or tenant configuration?
- Must connections traverse a mandatory proxy or egress gateway?
- Are there direct egress routes or separate IPv6 paths?
- Which NATs, firewalls, and security groups apply?
- Do private endpoints or peering routes exist for cloud services?
- Can responses return via a different path or proxy?
- If the proxy or resolver fails, does the application fall back to direct connections?
- Do sidecars, agents, or SDKs open connections outside the primary path?

### 4.1. Direct egress vs. centralized egress

With direct egress, individual subnets or workloads exit through NAT or Internet gateways. While simple, enforcing policies by hostname, principal, and purpose is difficult without added control layers.

Centralized egress channels outbound traffic through dedicated proxies, firewalls, or egress gateways. This unifies policy, logging, and destination filtering, but demands careful design for availability, capacity, routing, and failure handling. If the gateway bottlenecks or fails open, policies can be bypassed during outages.

Not every flow needs an Internet gateway. For cloud services supporting private endpoints, private links, or service endpoints, keep traffic on private networks and restrict public routes.

### 4.2. DNS as part of egress control

Hostnames resolve to IP addresses before connections open. Hostname allowlists alone can fail if an application resolves DNS at one moment and later connects to another IP via redirects or DNS rebinding.

Identify resolvers, split-horizon DNS, DNS forwarding, cache TTLs, and how proxies perform resolution. When enforcing FQDN policies, know where enforcement occurs: at the resolver, proxy, FQDN-aware firewall, or application. Validate IPs post-resolution and prior to connecting whenever required by the threat model.

Never treat a one-time hostname check at configuration save time as permanent assurance. DNS records change; enforce validation at connection time and back it up with infrastructure network controls.

## 5. Destination allowlists and least privilege

Effective egress policies permit only destinations and protocols necessary for the workload's function. Policies can evaluate:

- Approved FQDNs or domains.
- IPs/CIDRs or private endpoints.
- Ports and protocols.
- Workload identities, namespaces, or service accounts.
- Environments, tenants, and business purposes.
- Specific proxy routes or egress gateways.
- Exception expirations and owners.

Prefer specific, stable destinations. Avoid allowing `0.0.0.0/0`, `::/0`, all ports, or all protocols when a workload needs only a few services. For providers using dynamic IPs, consider FQDN-aware proxies, private connectivity, or official prefix feeds updated automatically under control.

### 5.1. Domain allowlists

Domain allowlists must precisely specify root domains, subdomains, wildcards, and redirect handling. Allowing `*.example.com` can span numerous subdomains managed by unrelated teams. Verify domain ownership and distinguish subdomains creatable by tenants or third-party providers.

Never match domains using simple `endsWith` or `contains` string checks. Parse hostnames with standard URL parsers, normalize casing and trailing dots, handle IDN/Punycode, and compare label boundaries. For instance, `trusted.example.evil.test` does not belong to `trusted.example`.

### 5.2. IP/CIDR allowlists

IP allowlists suit services with stable ranges. Account for both IPv4 and IPv6, public/private ranges, NAT, and provider prefix shifts. Avoid securing IPv4 only while workloads possess outbound IPv6 routes.

IP lists require owners, update sources, and expiration dates. Broad ranges may encompass unrelated services; verify actual scope before permitting.

### 5.3. Workload-identity-based policies

Two workloads sharing a subnet do not necessarily require identical outbound access. Enforce policies by service account, controlled pod labels, workload identity, or proxy principal. This shrinks blast radius if a single workload is compromised.

Never rely on labels modifiable by users or untrusted pipelines. Protect permissions to edit manifests, namespaces, service accounts, and policy bindings.

## 6. Proxies and egress gateways

Forward proxies or egress gateways enforce destination policies, authenticate workloads, rate-limit requests, and capture logs. They can also support TLS inspection per policy and legal requirements, though inspection requires weighing privacy, certificate pinning, and sensitive data exposure.

Required controls:

- Allow only authorized workloads to use the proxy.
- Authenticate principals or consume identity assertions from trusted layers.
- Enforce policies by FQDN, port, protocol, category, and workload.
- Block CONNECT or tunneling to unauthorized destinations/ports.
- Enforce request size, response size, timeout, connection count, and bandwidth limits.
- Log source identity, destination, protocol, byte counts, policy outcome, and correlation IDs.
- Protect proxy management APIs and policy stores.
- Ensure HA, capacity planning, and defined handling when proxies fail.
- Prevent out-of-policy fallback to direct egress.

### 6.1. Proxy environment variables

Many tools honor `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` or equivalents. Identify which processes read these variables and where values originate. If attackers can alter proxy settings, they can divert traffic through attacker-controlled servers or bypass proxies using `NO_PROXY`.

Never place proxy credentials in environment variables or command lines if exposed via process listings, logs, or crash dumps. Use proper secret mechanisms with restricted read access.

### 6.2. TLS inspection and certificate pinning

TLS inspection lets proxies examine decrypted traffic, yet alters trust models and creates points capable of reading sensitive data. Maintain managed inspection CAs, scope intercepted traffic categories, safeguard private keys, and define exclusions for services requiring end-to-end TLS.

Client certificate pinning can break proxy inspection or cause connection rejections. Never disable certificate validation as a quick fix; design policies and trust paths properly.

## 7. SSRF and application-initiated outbound requests

Server-side request forgery occurs when an application sends requests to destinations influenced by an attacker—often via URLs, hostnames, webhooks, URL imports, image fetchers, or callbacks. Impact depends on the server's network privileges.

SSRF can enable access to:

- Loopback or services listening strictly on localhost.
- Private networks, internal subnets, or management services.
- Cloud metadata endpoints exposing workload info or credentials.
- Control planes, admin APIs, databases, or internal dashboards.
- Cross-tenant services or provider endpoints.
- Public destinations used for data exfiltration or resource exhaustion.

### 7.1. Application-layer defenses

When business logic requires user-supplied URLs:

- Allow only needed schemes, typically HTTPS.
- Parse URLs with standard libraries; reject malformed URLs or unnecessary `userinfo`.
- Enforce verified hostname or destination allowlists.
- Resolve DNS and inspect every returned IP against policies across both IPv4 and IPv6.
- Block loopback, link-local, private, multicast, unspecified, and metadata ranges per threat model.
- Re-validate destinations after redirects, or disable redirects when unneeded.
- Never forward internal credentials, cookies, or auth headers to external destinations.
- Cap ports, timeouts, redirect counts, response sizes, and content types.
- Pair with egress proxies/network policies as an independent enforcement layer.

Checking a URL string only when a user saves configuration is insufficient. DNS records shift, redirects point to new hosts, and IP addresses take alternate forms. Validate at connection time.

### 7.2. Cloud metadata endpoints

Cloud metadata services provide instance, identity, and credential data to workloads. If an app suffers SSRF and can reach metadata endpoints, attackers may extract sensitive metadata or credentials matching the instance role.

Controls include:

- Enforce the latest hardened metadata service version supported by the cloud provider, such as requiring session tokens or equivalent protections.
- Apply least privilege to instance/workload IAM roles.
- Block metadata access from workloads that do not require it via host firewalls, network policies, or proxy policies.
- Avoid issuing long-lived credentials or broad admin rights to instance profiles.
- Avoid letting URL-fetching apps run on servers holding sensitive metadata access.
- Monitor anomalous metadata queries and subsequent credential usage.

Do not rely solely on blocking a single IPv4 metadata address. Inspect platform-specific metadata mechanisms, IPv6 paths if present, live routes, and reachability from namespaces/containers.

## 8. Egress and data leakage risks

Outbound paths are where data leaves the system. A workload can transmit data over HTTPS, DNS, email, object storage, webhooks, telemetry, or abused legitimate services.

To reduce exfiltration risk:

- Classify data and define which services are authorized to transmit each data class.
- Restrict destinations by purpose and owner.
- Enforce workload identities and narrowly scoped credentials.
- Apply DLP or data inspection at appropriate points per organizational requirements.
- Cap data volume, transfer rates, connection counts, and file types where needed.
- Monitor new destinations, volume spikes, and transfer patterns diverging from baseline.
- Never ship secrets or sensitive data to telemetry, error tracking, or webhooks unnecessarily.
- Audit redirects and third-party SDKs to prevent unexpected data transmission.

Not every large transfer or new destination indicates exfiltration. Cross-check owners, deployments, change records, and business behavior before concluding. DLP and network telemetry complement each other; TLS limits payload inspection without authorized inspection points.

## 9. Command channels and anomalous connections

A compromised process may establish periodic outbound connections to external destinations to fetch commands or report status. Never assume "HTTPS-only" means outbound traffic is safe: diverse application protocols tunnel over TLS.

Signals to monitor:

- Periodic connections to new, ownerless domains or IPs.
- Destinations with newly registered domains, anomalous reputation, or sudden DNS shifts.
- Workloads connecting to ASNs or countries misaligned with their function.
- DNS query patterns or volumes diverging from baseline.
- Connections to rare ports, undeclared protocols, or unusual tunnels.
- Processes that never need Internet access initiating outbound connections.
- Sharp increases in upload volume or shifts in upload/download ratios.
- Repeated retry or beacon patterns at regular intervals.

These signals are investigative leads rather than standalone proof of compromise. Correlate network flows with processes, pods, service accounts, image digests, deployments, and change records to trace origins.

## 10. DNS egress and bypass paths

DNS is both essential infrastructure and an abusable channel. If workloads can query arbitrary resolvers, they can bypass centralized DNS policies or use DNS tunneling to move data.

Controls:

- Allow workloads to query only approved resolvers.
- Restrict outbound UDP/TCP 53 per architecture; govern DoT/DoH if centralized resolver control is required.
- Monitor newly observed domains, NXDOMAIN spikes, query volumes, label lengths, and high entropy.
- Protect DNS forwarding, resolver configs, and zone-editing permissions.
- Apply DNS filtering backed by reviewed policies and threat intelligence.
- Verify applications do not use hardcoded resolvers or private DoH to bypass policy unexpectedly.

Do not block DoH/DoT blindly if OS or application policies require them. Define approved resolvers, encryption methods, logging, and privacy impacts prior to rollout.

## 11. Egress in the cloud

Cloud networks control outbound traffic across many layers: route tables, Internet gateways, NAT gateways, firewalls, security groups, network ACLs, private endpoints, and service endpoints. A single misconfigured layer can open unintended paths.

### 11.1. VPCs/VNets and subnets

Identify public/private subnets, default routes, NATs, Internet gateways, and route propagation. Workloads lacking public inbound access can still reach the Internet outbound through NAT. "Private subnet" does not automatically mean zero Internet reachability.

### 11.2. Security groups and network ACLs

Security groups typically act statefully on network interfaces or workloads depending on the provider; network ACLs often act statelessly at subnets. Understand the actual evaluation order and scope of each layer. Never assume a security group rule protects every path if other routes or policies allow traffic.

### 11.3. NAT gateways

NAT lets private workloads initiate external connections without holding direct public IPs. NAT does not enforce hostname allowlists and does not replace egress firewalls. Monitor flow logs, quotas, routes, and destinations.

### 11.4. Private endpoints and service endpoints

Private endpoints keep traffic to cloud services off the public Internet. Restrict principals, subnets, and DNS mappings; if an endpoint exists while the service's resource policy still permits public access, data remains reachable via alternate paths. Inspect both network paths and resource policies.

### 11.5. Cloud firewalls and centralized inspection

Centralized firewalls can enforce FQDN, application protocol, and threat policies. Verify HA, route symmetry, logging, TLS inspection, and failure behavior. Prevent unintended fail-open states.

## 12. Egress in containers and Kubernetes

Containers and pods reach outbound networks via nodes, CNIs, NAT, service meshes, or egress gateways. Network policies work only when the CNI supports them and policies target the exact namespaces and pods.

### 12.1. Kubernetes NetworkPolicy

Use default-deny egress and open only required DNS, internal service, and external destination flows. Keep in mind:

- `NetworkPolicy` typically filters by pod/namespace selectors and port/protocol, not universally supporting FQDN allowlists.
- DNS must be permitted to the designated resolver; otherwise apps fail or seek alternate resolvers.
- Host networking, node-level processes, and node-originated traffic may sit outside standard pod policies.
- Exact CNI implementation dictates real behavior; inspect and test on your target platform.
- Overlapping policies combine per CNI semantics.

### 12.2. Egress gateways and service meshes

Service meshes can route outbound traffic through egress gateways to enforce identity, TLS, and logging. Verify pods cannot bypass gateways directly, sidecars cannot be skipped, and gateway policies align with service identities.

When using FQDN-based service entries, verify DNS refreshes, IP rotation, SNI, and redirects. A service entry should never implicitly authorize connections to private or link-local ranges if hostnames resolve to forbidden IPs.

### 12.3. Image pulls and package retrieval

Image pulls are normally executed by nodes or runtimes and may not follow pod egress policies. Separate registry access paths from runtime egress, use managed mirrors/private registries where suitable, pin image digests, and validate artifact provenance. Do not grant all workloads open access to arbitrary package repositories.

## 13. Egress for CI/CD and the software supply chain

Build agents and deployment pipelines routinely contact source control, package registries, artifact stores, container registries, cloud APIs, and signing services. Broad runner outbound access lets a compromised build exfiltrate source code, secrets, or artifacts.

Controls:

- Segregate runners by trust level and project; never run untrusted code on privileged shared runners.
- Allowlist required SCM, package registries, artifact stores, and cloud endpoints.
- Use short-lived, narrowly scoped tokens and workload identities.
- Pin dependencies, verify checksums/signatures, and prefer managed registry mirrors.
- Block arbitrary build scripts from accessing metadata services or management networks.
- Separate egress of untrusted pull-request jobs from production release jobs.
- Log destinations, principals, job IDs, and artifact references.
- Audit package managers, plugins, and lifecycle scripts for undeclared outbound connections.

## 14. Egress and tenant-configured webhooks/integrations

Webhooks and integrations are major outbound paths in SaaS platforms. Tenants supply URLs to receive events, yet the sending workers normally possess deeper network access than a tenant's browser.

Secure design:

- Callers configuring webhooks must hold integration permissions for that exact tenant.
- Verify destinations and intent prior to activation.
- Allow only HTTPS and policy-approved ports.
- Block loopback, private, link-local, metadata, and internal destinations outside allowlists.
- Resolve DNS and validate destinations at delivery time; re-validate after redirects or disable redirects.
- Never forward internal cookies, auth headers, or unrelated secrets.
- Issue per-tenant signing secrets and manage rotation.
- Cap timeouts, response sizes, retries, concurrency, and delivery attempts.
- Support pausing/revoking integrations and audit all changes.

Never treat a webhook URL as proof that a tenant owns the target host. When callbacks target tenant domains, require domain verification while still enforcing connection-time network destination checks.

## 15. Protecting credentials and identity on outbound connections

Outbound requests frequently carry OAuth access tokens, API keys, client certificates, or cloud workload identities. Bind credentials strictly to intended destinations and required scopes.

Principles:

- Never transmit credentials to a different host following a redirect.
- Scope tokens by audience, scope, lifetime, and resource server.
- Prefer mTLS or workload identities over long-lived secrets where supported.
- Never place credentials in URL query strings.
- Never log `Authorization` headers, cookies, private keys, or secret-bearing query parameters.
- Rotate credentials and revoke them when destinations or owners change.
- Distinguish application credentials from proxy or service mesh credentials.
- Validate destination TLS certificates and hostnames; never disable verification to bypass errors.

If a proxy performs TLS termination or inspection, identify which credentials it sees and who can access logs or decrypted traffic. Protect such proxies as sensitive-data-handling systems.

## 16. Resource controls and outbound limits

Outbound governance goes beyond destinations. A workload connecting to a legitimate host can still flood requests, exhaust sockets, or send/receive massive payloads.

Enforce suitable limits:

- Connection timeouts, request timeouts, and overall deadlines.
- Concurrent connection caps and connection pool sizes.
- Rate limits by workload, tenant, destination, and API credential.
- Upload/download size and response body caps.
- Retries with exponential backoff, jitter, and max-attempt caps.
- Circuit breakers and backpressure when destinations fail.
- Service cost and transfer volume quotas.
- Request cancellation when jobs or callers abort.

Unbounded retries can amplify partner outages or exhaust internal resources. Cap retries and monitor per-destination errors to prevent retry storms.

## 17. Monitoring and network telemetry

Detecting anomalous egress requires combining multiple telemetry layers:

- VPC/VNet flow logs or network flow records.
- Firewall, proxy, NAT, and egress gateway logs.
- DNS query logs and resolver telemetry.
- Endpoint detection or process-to-network telemetry.
- Kubernetes/CNI network policy logs.
- Service mesh access logs and workload identities.
- Cloud audit logs for route, firewall, security group, and endpoint edits.
- Application logs recording destination references, request IDs, and outcomes with secrets stripped.

Useful fields include source workload, principal, namespace, pod/VM ID, source IP/port, destination FQDN/IP/port, protocol, bytes sent/received, action, policy ID, timestamp, process or job reference, and deployment version.

### 17.1. Baselines and anomaly detection

Establish per-workload baselines: usual destinations, ports, timing, volumes, frequencies, and upload/download ratios. Alert when workloads initiate connections to new or ownerless destinations, spike in volume, or emit unusual DNS patterns.

Update baselines via change management. Do not treat every new destination as malicious; check releases, dependency updates, vendor changes, and maintenance windows before concluding.

### 17.2. Protecting logs

Egress logs can reveal internal hostnames, IPs, tenants, endpoints, and user metadata. Restrict read access, retention, and logged content to match operational needs. Avoid storing raw query strings, bodies, `Authorization` headers, or tokens if sensitive data may appear.

## 18. Egress incident response

When anomalous outbound traffic appears, trace its source and constrain the path without destroying critical evidence.

Reference workflow:

1. Identify source workload, principal, process, deployment, destination, and timeframe.
2. Check egress inventory, change records, and owners to distinguish legitimate traffic from anomalies.
3. Assess which data may have exited, which credentials may have been exposed, and which internal resources were reached.
4. Isolate the workload or block the destination per response procedures while weighing service impact.
5. Revoke potentially exposed credentials, tokens, or certificates.
6. Preserve flow, DNS, proxy, endpoint, and cloud audit logs.
7. Verify no alternate egress bypass exists via IPv6, direct routes, alternate proxies, or other protocols.
8. Recover from verified images/configs and re-verify egress policies.
9. Update inventories, detection rules, owners, and post-incident lessons.

If exfiltration is suspected, coordinate with incident response, privacy, and data owners to determine affected data, recipients, and notification duties. Never wipe logs or disable telemetry before securing evidence per procedure.

## 19. Controlled egress path testing

Testing must explicitly specify source workloads, networks, destinations, protocols, timeframes, test accounts, and traffic limits. Never scan the Internet, exfiltrate real sensitive data, or probe production metadata/control planes without authorization and isolated test environments.

Reference workflow:

1. **Confirm scope:** record sources, destination allowlists, subnets/namespaces, proxies, firewalls, and environments.
2. **Collect configs:** inspect routes, security groups, network ACLs, NATs, proxies, DNS, and `NetworkPolicy` resources.
3. **Verify path:** use flow logs or traces to confirm requests traverse intended enforcement layers.
4. **Test allow cases:** confirm workloads reach required destinations via designated proxies/private endpoints.
5. **Test deny cases:** use controlled test destinations to confirm disallowed hosts/ports/protocols are blocked.
6. **Test DNS:** verify active resolvers, IPv4/IPv6 handling, and DNS-change behavior per test plan.
7. **Test proxy failure:** confirm workloads do not fall back to out-of-policy direct egress when proxies fail.
8. **Review SSRF defenses:** use mock destinations in staging to verify URL validation, redirects, DNS resolution, and metadata blocking.
9. **Check cloud/containers:** verify platform network policies, host routes, node egress, and private endpoints.
10. **Check telemetry:** confirm allow/deny events capture source identity, destination, and policy ID.
11. **Retest:** verify after changes that no new bypass paths appeared.

Prefer configuration reviews, test harnesses, mock endpoints, and staging networks. Do not call real production metadata addresses or out-of-scope resources to prove policy enforcement. For deny tests, target organization-controlled test endpoints without generating disruptive load.

## 20. Documenting findings and prioritizing remediation

An egress finding should document source workload, principal, destination, protocol/port, path, applied policy, evidence, and impact. Never place live tokens or sensitive payloads in reports.

| Finding | Potential impact | Remediation |
|---|---|---|
| Workload has out-of-policy direct Internet egress | SSRF, exfiltration, or C2 bypass | Default-deny and enforce proxy/egress gateway |
| Domain allowlist uses overly broad wildcards | Connections to uncontrolled subdomains | Narrow domains and verify ownership |
| SSRF lacks DNS/redirect validation | Access to private or metadata endpoints | Validate at connection time and block at network layer |
| Metadata service reachable by unneeded workloads | Credential/identity leakage | Block routes, narrow IAM roles, and enforce metadata protections |
| Proxy failure allows direct fallback | Bypasses logging and destination policies | Fail closed or route via policy-enforcing backup |
| IPv6 lacks egress controls | Bypass of IPv4 rules | Inventory and enforce equivalent IPv6 policies |
| Overbroad CI runner outbound access | Source/secret exfiltration or malicious dependency pulls | Isolate runners and allowlist registries/services |
| Tenant webhooks lack destination checks | SSRF or unintended data transmission | Domain verification, DNS/redirect validation, and egress policies |
| Missing flow/DNS logs | Hinders detection and investigations | Enable baseline telemetry and assign owners |

Prioritize by workload privileges, accessible data, metadata/control-plane reachability, network scope, and bypass ease. A workload able to read sensitive data while holding unconstrained outbound access presents major risk even when inbound access is tightly locked down.

## 21. Example: egress policy for a SaaS platform

Consider a SaaS platform with three workload classes: API backend, document worker, and CI runner.

| Workload | Required outbound | Recommended controls |
|---|---|---|
| API backend | Payment API, identity provider, internal services | FQDN allowlist via egress proxy; private paths to internal services; narrow token audiences |
| Document worker | Object storage, malware scanner, conversion service | No general direct Internet; private endpoints; sandboxing and quotas |
| CI runner | Source control, package registries, artifact stores | Dedicated runners by trust tier; allowlists; short-lived tokens; artifact pinning |

Tenants can configure webhooks in the API backend. The server verifies integration permissions, validates domain control, and stores versioned configs. When workers dispatch events, the proxy checks destinations against policy, resolves DNS fresh at delivery time, disables or re-validates redirects, and strips internal headers. Flow logs record tenant reference, workload identity, and normalized destinations.

During review, the team discovers document workers hold a direct IPv6 route even though IPv4 routes through the proxy. They add IPv6 to the inventory, enforce equivalent policies, and validate using test endpoints. They also confirm that proxy unavailability does not cause workers to fall back to direct Internet paths. Post-change, they cross-check flow logs, DNS logs, and application telemetry to confirm every required flow continues operating.

## 22. Monitoring egress path changes

The egress surface shifts whenever adding services, dependencies, cloud resources, SaaS integrations, DNS records, proxies, routes, or network policies. Every change requires an owner and justification.

Monitor:

- New destinations, ports, or protocols.
- New workloads gaining direct egress or public IPs.
- Route table, NAT, firewall, security group, or `NetworkPolicy` edits.
- Changes to DNS resolvers, forwarding rules, DoH/DoT, or domain allowlists.
- Changes to proxy bypasses, `NO_PROXY`, or fallback behaviors.
- New tenant webhooks, callbacks, or integration endpoints.
- IAM/workload roles granted additional cloud service permissions.
- New private endpoints, peering links, or service mesh egress routes.
- Changes to CI runners or package registries.
- Egress volumes, destination patterns, or DNS behaviors diverging from baseline.

Integrate egress policies and cloud network diffs into CI/CD or policy-as-code. Changes expanding destinations or bypassing proxies warrant extra review. For emergency exceptions, assign expirations, owners, and pre-expiry alerts.

Useful metrics:

- Percentage of workloads with egress inventories and owners.
- Count of workloads holding out-of-baseline direct Internet egress.
- Count of destinations lacking owners or purposes.
- Count of `0.0.0.0/0` or `::/0` rules lacking justification.
- Percentage of outbound traffic traversing policy-enforcing proxies/egress gateways.
- Count of proxy bypasses or anomalous deny events.
- Count of requests blocked by SSRF/destination policies.
- Count of metadata accesses from unneeded workloads.
- Time to detect and remediate egress anomalies.

## 23. Common misconceptions

- **"Private subnets have no Internet egress."** Private subnets can exit to the Internet via NAT or proxies.
- **"Only inbound firewalls matter."** Compromised workloads can still leverage outbound paths to reach internal targets or exfiltrate data.
- **"Allowing HTTPS only is enough."** HTTPS can carry APIs, tunnels, or exfiltrated data; enforce identity, destination, and behavioral controls.
- **"Allowlisting hostnames at config save time is sufficient."** DNS and redirects shift; validate at connection time.
- **"Proxies are always used if environment variables are set."** Processes can ignore proxy settings or take direct/IPv6 paths.
- **"A NAT gateway is an egress firewall."** NAT translates addresses; it does not enforce hostname or purpose allowlists.
- **"mTLS means outbound is safe."** mTLS authenticates peers but does not govern what data exits or application permissions.
- **"Blocking the IPv4 metadata address is sufficient."** Check platform metadata mechanisms and all IPv4/IPv6 paths.
- **"Kubernetes `NetworkPolicy` always blocks every egress path."** Host networking, node traffic, and CNI capabilities can sit outside pod policies.
- **"Traffic to familiar domains is always legitimate."** Domains can be hijacked, re-pointed in DNS, or host multi-tenant services; monitor and verify.

## 24. Egress path review checklist

- [ ] Are source workloads, principals, destinations, ports, protocols, and purposes inventoried?
- [ ] Are actual DNS resolvers, routes, firewalls, NATs, proxies, and egress gateways mapped?
- [ ] Do workloads enforce appropriate default-deny or least-privilege egress?
- [ ] Are FQDN/IP allowlists precise, owned, and handling wildcards/IPv6?
- [ ] Are DNS resolution, redirects, and DNS rebinding controlled at connection time?
- [ ] Do SSRF defenses block loopback, private, link-local, metadata, and control planes?
- [ ] Is cloud metadata access restricted and do workload IAM roles follow least privilege?
- [ ] Can proxy failures cause workloads to fall back to direct egress?
- [ ] Are `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, and resolver configs protected?
- [ ] Are TLS, destination identities, and credential forwarding verified?
- [ ] Are sensitive outbound data flows governed by policies, DLP, or suitable telemetry?
- [ ] Have cloud routes, NATs, security groups, private endpoints, and firewalls been reviewed?
- [ ] Have Kubernetes `NetworkPolicy`/CNI, host networking, and service mesh egress been verified?
- [ ] Do CI/CD runners and package retrievals enforce dedicated egress scopes?
- [ ] Do tenant webhooks/integrations enforce domain verification, redirect controls, and quotas?
- [ ] Are connection timeouts, retries, bandwidth, and concurrency capped?
- [ ] Do flow logs, DNS logs, proxy logs, and process-to-network telemetry have owners?
- [ ] Does testing of allow/deny, proxy failure, and bypasses use approved test environments/targets?
- [ ] Do egress policy changes enforce versioning, approvals, expirations, and rollbacks?

## Conclusion

Egress paths define where workloads can connect, over which protocols, and what data can exit the system. By inventorying flows by source identity and destination, pairing allowlists with default deny, governing DNS/proxies/redirects, restricting metadata access, isolating workloads, protecting credentials, and monitoring live flows, teams mitigate SSRF, data exfiltration, command-channel traffic, and lateral movement across outbound connections.
