# Architecturally Separating Management Networks from Artifact Access

> **Chapter:** Networking and TLS
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Designing network segmentation and TLS for Sonatype Nexus Repository. This lesson focuses on separating the management plane from the artifact access plane, ingress/egress flows, reverse proxies, firewall rules, DNS/certificates, Docker routing, and operational testing.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Distinguish the management network, artifact access network, outbound network, and data/storage network.
2. Diagram north-south and east-west traffic flows for self-hosted Nexus.
3. Design ACLs/firewalls by source, destination, port, protocol, and purpose.
4. Place reverse proxies/load balancers at the right trust boundaries and configure TLS securely.
5. Manage Nexus's inbound certificates and outbound certificate trust.
6. Protect the UI/REST API, registry endpoints, and CI/developer access paths.
7. Handle Docker connectors or path-based routing suited to the topology.
8. Verify connectivity, TLS, routing, proxy caching, and auditability after network segmentation.

**Principle:** administrative traffic carries privileges to change configuration and access control; artifact traffic primarily handles browsing/reading/publishing per policy. Both traffic types may traverse the same Nexus cluster, yet they should be controlled separately via subnets, hostnames, listeners, reverse proxies, ACLs, and identities.

## 2. Why Separate the Management Plane and Artifact Access Plane?

Nexus Repository typically serves diverse user groups: developers, CI runners, deployment systems, repository administrators, security teams, and upstream registries. If every client reaches the same endpoint from the same network zone, risks increase:

- Developers or runners can reach admin UI/API paths even when they only need to download packages;
- A vulnerability on a client-facing endpoint could open a path to management services;
- Overly broad firewall rules expose reverse proxies/Nexus/databases/storage to unnecessary subnets;
- Admin credentials and publish credentials are more easily misused on lower-trust workloads;
- It becomes harder to distinguish download/upload traffic from changes to roles, repositories, proxies, or cleanup policies;
- Incident investigation struggles to identify which client modified configuration versus merely downloaded artifacts.

Network segmentation does not replace authorization. ACLs restrict network paths; Nexus roles/privileges restrict actions once requests reach the application. Both layers are needed.

### 2.1. Four Common Network Zones

| Zone | Components | Goal |
| --- | --- | --- |
| **Management** | Admin workstations, bastions, privileged access workstations, management proxies | Access UI, admin REST API, and operational SSH/console per policy |
| **Artifact access** | Developer networks, CI runners, deployment nodes, consumers | Access repository endpoints to resolve, upload, or pull per role |
| **Service/egress** | Nexus outbound, proxy gateways, DNS, NTP, LDAP/SSO, SMTP, IQ Server | Connect to backing services and required upstreams |
| **Data/storage** | Blob stores, databases, shared storage, backup targets | Store artifacts and state data, restricting access by topology |

This is a logical segmentation model. Depending on the environment, it can be implemented using VLANs/subnets, security groups, Kubernetes network policies, firewall zones, or private endpoints.

### 2.2. The Management Plane Is Not Only the UI

The management plane may include:

- Web UI and REST API endpoints used to create/edit repositories, roles, privileges, realms, and settings;
- Administrative endpoints of the reverse proxy or load balancer;
- Operational SSH/console access to hosts/containers where permitted;
- Backup/restore control planes;
- Monitoring/logging interfaces containing sensitive data.

Not every REST API is an admin API: package clients also use HTTP repository endpoints. You cannot block all REST paths without breaking Maven/npm/Docker. API operations must be controlled through authentication/authorization, dedicated hostnames, or appropriate ingress routes.

## 3. Reference Architecture

### 3.1. Overall Network Segmentation

```mermaid
flowchart TB
    subgraph ADMIN[Management zone]
        ADM[Admin workstation / Bastion]
        MGMT[Management ingress / VPN]
    end
    subgraph CLIENTS[Artifact access zone]
        DEV[Developer clients]
        CI[CI runners]
        CD[Deployment nodes]
        ART[Artifact ingress / reverse proxy]
    end
    subgraph SERVICES[Service and egress zone]
        NX[Nexus Repository]
        IQ[IQ Server / security integrations]
        DNS[DNS / NTP / identity / SMTP]
        EPROXY[Outbound proxy / egress gateway]
        UP[Upstream package registries]
    end
    subgraph DATA[Data zone]
        DB[(Nexus database)]
        BLOB[(Blob store)]
        BK[(Backup target)]
    end
    ADM --> MGMT --> NX
    DEV --> ART --> NX
    CI --> ART
    CD --> ART
    NX --> IQ
    NX --> DNS
    NX --> EPROXY --> UP
    NX --> DB
    NX --> BLOB
    DB --> BK
    BLOB --> BK
```

The diagram illustrates trust zones; it does not imply every deployment uses an external database or identical backup paths. Embedded databases, HA clusters, cloud object storage, and Kubernetes alter data flows according to actual architecture.

### 3.2. Separating Hostnames and Ingresses

A deployment may use two distinct hostnames:

```text
Management:
https://nexus-admin.example.internal

Artifact access:
https://repo.example.internal
```

The management ingress accepts traffic only from VPN/bastion/management subnets. The artifact ingress accepts developer/CI/deployment subnets and routes only permitted repository endpoints. Both can forward to the same Nexus service while enforcing different ACLs, logging, authentication, and policies.

If separating hostnames is not feasible, a single hostname can be used with management routes restricted at the network layer or reverse proxy policy. Exercise extra caution since package clients and REST APIs may share a context path.

### 3.3. Single Nexus Instance or Multiple Instances?

Separating ingresses reduces the access surface, though it does not create full workload isolation. Consider separate instances when:

- Business units have different sensitivity levels or trust boundaries;
- One group requires distinct policies, maintenance windows, or availability SLAs;
- External workloads must upload without reaching internal release repositories;
- Impact from plugins, formats, storage, or administrators must be isolated;
- Compliance mandates a separate data plane.

On the other hand, multiple instances increase licensing/operational overhead, backups, upgrades, monitoring, and replication. Base the decision on threat models and ownership, not simply subnet count.

## 4. Network Flows to Distinguish

### 4.1. Inbound: Clients to Nexus

| Source | Destination | Illustrative port/protocol | Purpose |
| --- | --- | --- | --- |
| Admin subnet/VPN | Management ingress | TCP 443 HTTPS | Admin UI and REST API |
| Developer subnet | Artifact ingress | TCP 443 HTTPS | Dependency downloads |
| CI runner subnet | Artifact ingress | TCP 443 HTTPS | Dependency resolution and authorized publishes |
| Deployment subnet | Artifact ingress | TCP 443 HTTPS | Artifact/image pulls |
| Reverse proxy | Nexus application listener | TCP 8081 internal HTTP or HTTPS per design | Forward requests to the application |
| Monitoring subnet | Approved metrics/health endpoint | Configured port | Health/monitoring |

Ports 443 and 8081 are examples. Use actual ports from load balancers, reverse proxies, and application configurations. Never expose 8081 directly to all clients if the architecture designates controlled ingress.

### 4.2. Outbound: Nexus to Upstreams and Backing Services

| Source | Destination | Common port/protocol | Purpose |
| --- | --- | --- | --- |
| Nexus | Upstream package registry | TCP 443 HTTPS | Proxy repository fetches |
| Nexus | Corporate outbound proxy | Configured proxy port | Centralized egress |
| Nexus | DNS resolver | UDP/TCP 53 or matching DNS service | Hostname resolution |
| Nexus | NTP | UDP 123 or provided time service | Time synchronization |
| Nexus | LDAP/LDAPS/SSO integration | Per identity provider | Integrated authentication |
| Nexus | IQ Server | Configured HTTPS endpoint | Lifecycle/Firewall integration if used |
| Nexus | SMTP relay | Configured port, TLS per policy | Email notifications/resets if used |
| Nexus | Object storage/backup endpoint | HTTPS/API or storage protocol | Blobs/backups per deployment |

Allow only genuinely required destinations. If egress goes through a corporate proxy, configure the Nexus outbound proxy and appropriate trust chain; never give Nexus unrestricted Internet access that bypasses egress controls.

### 4.3. East-West: Internal Services

In HA or distributed deployments, traffic flows between Nexus nodes, databases, shared storage, load balancers, monitoring, and backups. Use the exact ports/protocols specified in the architecture documentation for your topology. Never open the entire data subnet to developers/CI.

## 5. Designing ACLs and Firewall Rules

### 5.1. Principles

1. Default deny between zones.
2. Allow explicitly by source, destination, port, protocol, and business purpose.
3. Never use `any-any` rules for Nexus or blob/database tiers.
4. Admin ingress accepts traffic only from the management zone or approved ZTNA/VPN.
5. Artifact ingress access does not mean every user may publish; Nexus still enforces authorization.
6. Nexus egress reaches only approved upstreams/proxies/services.
7. Record an owner and review date for every rule.
8. Log critical denies and monitor firewall changes.

### 5.2. Reference Rule Matrix

| Rule | Source | Destination | Service | Action |
| --- | --- | --- | --- | --- |
| NET-001 | Admin subnet | Management ingress | TCP/443 | Allow |
| NET-002 | Developer subnet | Artifact ingress | TCP/443 | Allow |
| NET-003 | CI subnet | Artifact ingress | TCP/443 | Allow |
| NET-004 | Deployment subnet | Artifact ingress | TCP/443 | Allow |
| NET-005 | Artifact ingress | Nexus app subnet | TCP/8081 or configured listener | Allow |
| NET-006 | Nexus subnet | Corporate outbound proxy | Assigned proxy port | Allow |
| NET-007 | Nexus subnet | DNS/NTP/Identity/IQ services | Specific ports/services | Allow |
| NET-008 | Developer/CI subnet | Nexus host direct listener | TCP/8081 | Deny if ingress is mandatory |
| NET-009 | Internet/untrusted subnet | Management ingress | TCP/443 | Deny |
| NET-010 | Client subnets | Database/blob backend | Data ports | Deny |

This is a template. Adapt it depending on whether the reverse proxy is co-located or separate, Kubernetes ingress, HA, storage, and identity management. Rule NET-008 does not apply if clients are intentionally designed to call the listener directly; in that case, constrain access tightly by subnet and purpose.

### 5.3. Network Policies for Kubernetes

When running Nexus in Kubernetes:

- The ingress controller routes only published hostnames/paths;
- `NetworkPolicy` restricts pod ingress to the ingress controller/management components;
- Nexus pods allow egress only to required DNS, upstream proxies, IQ, identity, storage, and monitoring;
- Databases/object storage use private endpoints and dedicated security groups;
- Do not expose NodePort/LoadBalancer services publicly unless required;
- Separate Kubernetes RBAC from Nexus users/roles; both layers require least privilege.

A `NetworkPolicy` takes effect only when the deployed CNI enforces its semantics. Verify that policies are actively enforced, not merely accepted on apply.

## 6. Reverse Proxies and TLS Termination

Sonatype widely recommends placing a reverse proxy in front of Nexus to handle HTTPS, certificates, and application server protection. The reverse proxy can sit in a DMZ or ingress zone while the Nexus listener accepts only internal traffic.

### 6.1. TLS Termination

Common flow:

```text
Client -- HTTPS/TLS --> Reverse proxy -- Internal HTTP --> Nexus
```

Advantages: centralizes certificate lifecycles, reduces Nexus keystore setup, and allows ingress/WAF/rate-limit policies. Limitation: if the network between the proxy and Nexus is untrusted, internal HTTP can expose payloads/credentials.

In sensitive environments, use re-encryption:

```text
Client -- HTTPS --> Reverse proxy -- HTTPS/mTLS --> Nexus
```

Choose TLS termination versus re-encryption based on trust zones, compliance, certificate management capability, and topology. Edge HTTPS alone does not protect an unencrypted internal hop.

### 6.2. Reverse Proxy Responsibilities

A reverse proxy/ingress typically needs to:

- Terminate TLS with a certificate whose SAN matches the client hostname;
- Forward `Host`/forwarded headers accurately and preserve context paths;
- Allow large request bodies and responses for package/image layers;
- Configure timeouts suitable for long uploads/downloads;
- Support HTTP methods required by package clients;
- Avoid path rewrites that break repository endpoints;
- Avoid caching private artifacts at the edge outside policy;
- Log request IDs, statuses, upstream timings, and source identities/IPs;
- Restrict admin hostnames/paths to the management zone;
- Forward auth headers/cookies in a controlled manner.

Do not blindly enable reverse proxy caching across all URLs just for speed. Package metadata, token responses, and private content have distinct semantics and `Cache-Control` requirements.

### 6.3. Forwarded Headers

When Nexus sits behind a reverse proxy, forwarded headers help the application recognize external scheme/host/client origin metadata. Sonatype notes that the **HTTP Forwarded Headers** capability must remain enabled behind a reverse proxy; if disabled, Nexus ignores proxy-supplied forwarded headers when determining request origin.

Trust forwarded headers only from trusted proxies. Proxies must overwrite external client values rather than appending spoofed headers. Prevent clients from hitting the Nexus listener directly to bypass trusted proxies if the application relies on forwarded identity/origin.

### 6.4. Base URL and Context Path

If the proxy exposes Nexus under a subpath, such as `/nexus`, configure the context path and Base URL/capability accordingly per version docs. Mismatches can cause broken redirects, bad email links, failed auth callbacks, or invalid client repository URLs.

Verify:

- UI URLs after login/redirects;
- Repository URLs copied from the UI;
- REST API links and pagination;
- Docker registry host/path;
- Callback/SSO host headers if used;
- Email/password-reset links if SMTP is enabled.

## 7. TLS Certificates and Trust Stores

### 7.1. Inbound TLS Certificates

Certificates for client-facing hostnames must have:

- SANs matching the exact hostnames; never rely solely on legacy Common Names;
- Chains reaching a CA trusted by clients/runners;
- Valid expiration dates and appropriate key usages;
- Private keys secured at the proxy or Nexus;
- Planned rotation with overlap to avoid breaking CI/dev clients;
- Expiration alerting/monitoring.

Wildcard certificates are appropriate only when hostname scope and policy permit. Never reuse a single broad wildcard across management and artifact hostnames if those two zones have distinct trust boundaries without assessing risk.

### 7.2. Outbound TLS: Nexus Trusting Upstreams

Nexus acts as a TLS client when proxy repositories connect to HTTPS remotes. When upstreams use public CAs, the JVM/runtime typically includes them; for internal CAs or TLS-inspecting proxies, administrators may need to add certificates to the Nexus trust store per product docs.

Nexus Repository provides UI management for outbound trust certificates under Settings → SSL Certificates. For HTTPS proxy repositories, depending on configuration, you can enable the Nexus Repository Truststore and manage remote certificates there.

Never modify JVM `cacerts` or disable hostname/certificate verification indiscriminately. The trust store must contain verified CAs/certificates, not unverified certificates captured off arbitrary failing connections.

### 7.3. TLS Inspection Proxies

If the organization decrypts outbound TLS at a proxy, Nexus must:

1. Connect through the designated corporate proxy.
2. Trust the CA signing certificates issued by the TLS inspection proxy.
3. Validate hostnames/chains per the TLS inspection architecture.
4. Document policies governing which traffic is inspected.
5. Test remote repositories after certificate changes.

If the CA is missing, Nexus may encounter `SSLException` or proxy repositories will fail to fetch. Never resolve this by disabling TLS checks.

### 7.4. Direct Inbound TLS on Nexus

Nexus can be configured to serve HTTPS directly, provided you follow the runtime/SSL documentation for your release. Sonatype notes Nexus Repository 3.81 and later use Jetty 12; this change may require configuration adjustments on instances serving HTTPS directly. Before upgrading, inspect existing SSL configs and release notes instead of copying legacy Jetty configs verbatim.

## 8. Docker Registry Routing and Port Connectors

Docker registries have unique endpoint requirements. A single Nexus instance can host multiple Docker repositories; routing must remain consistent across the reverse proxy and clients.

### 8.1. Two Primary Models

| Model | Routing approach | Considerations |
| --- | --- | --- |
| Port connectors | Each Docker repository uses a dedicated port connector | Easy to map, yet increases listeners/ports/firewall rules |
| Reverse proxy routing | Proxy maps ports/subdomains/paths to repository paths | Reduces connectors, yet routing lives in proxy and requires clear governance/debugging |

Sonatype recommends limiting port connectors—current documentation suggests fewer than 20 connectors/repositories per instance to avoid overhead. Docker path-based routing was introduced in Nexus Repository 3.83.0; use it only when your version/deployment supports it.

### 8.2. Port Connectors

Illustrative example:

```text
https://nexus.example.internal:18443  -> docker-hosted
https://nexus.example.internal:18444  -> docker-proxy
https://nexus.example.internal:18445  -> docker-group
```

Ports must be uniquely configured per repository without colliding with other processes/repositories. Network/firewall rules must route those ports to Nexus. Port connectors are not supported on Nexus Repository Cloud per current Docker documentation.

### 8.3. Reverse Proxy Path/Subdomain Routing

Subdomain mapping example:

```text
https://docker-push.example.internal
  -> http://nexus.internal:8081/repository/docker-hosted

https://docker-pull.example.internal
  -> http://nexus.internal:8081/repository/docker-group
```

Path-based routing embeds the repository name inside the Docker image path per the version's feature rules. Do not manually prepend Maven-style `/repository/<name>/` paths to arbitrary image references; follow Sonatype's exact guide for your chosen Docker routing method.

Use only one routing method at a time per product limits; do not mix port connectors with reverse proxy routing on the same setup unless explicitly documented. Test login, token challenges, manifests, blob uploads/downloads, and image paths.

### 8.4. Docker TLS and Bearer Tokens

Docker clients must trust the certificate for the registry hostname. When a reverse proxy terminates TLS, it must accurately forward auth/token requests and required headers. Hostnames used for the registry and the token realm must align; broken proxy rewrites can allow login to succeed while push/pull fails.

## 9. DNS, Naming, and Certificate Lifecycle

### 9.1. DNS Separation

Use separate hostnames for management and artifact access whenever architecture allows. Internal DNS can return private IPs; apply split-horizon DNS only with clear ownership and testing to prevent clients from resolving unexpected addresses.

Example:

```text
nexus-admin.example.internal -> management ingress private IP
repo.example.internal        -> artifact ingress private IP
```

Do not publish admin hostnames in public DNS without strong justification and matching controls. If CI runners reside in another cloud/VPC, provision private connectivity or controlled endpoints rather than exposing Nexus broadly to the Internet.

### 9.2. Certificate Inventory

Maintain an inventory tracking:

- Hostname/SANs;
- Certificate issuer and serial/fingerprint;
- TLS termination location;
- Owner/private-key location;
- Not-before/not-after dates;
- Client trust dependencies;
- Renewal automation;
- Rollback certificates and change records.

### 9.3. Zero-Downtime Renewal

1. Generate the new certificate before expiry.
2. Verify SANs, chain, and key pair.
3. Install on staging/standby reverse proxy.
4. Test from developer/CI/deployment networks.
5. Deploy certificates via rolling/reload procedures.
6. Monitor TLS handshakes, 4xx/5xx, and client errors.
7. Remove the old certificate after an overlap window once no clients rely on it.

Avoid abrupt root CA swaps if runners/JVMs/container images have not yet updated their trust stores.

## 10. Outbound Proxies and Remote Repositories

Nexus proxy repositories must reach upstreams. A centralized outbound proxy enforces egress control, logging, and domain allowlists.

### 10.1. Outbound Configuration

In Nexus, HTTP/HTTPS proxy settings are configured under Settings → HTTP (UI labels may vary by release). Settings may include proxy host/port, authentication, and bypass lists. The proxy host field accepts a hostname/IP, not a full URL if the UI asks for host.

Allow only needed upstreams, such as Maven Central, the npm registry, or approved container registries. Domain lists must account for package ecosystems, redirects/CDNs, and upstream certificate lifecycles.

### 10.2. Proxy Repository TLS Trust

If outbound requests hit `SSLException`:

1. Confirm Nexus resolves the correct upstream host/port.
2. Check whether proxies/firewalls perform TLS inspection.
3. Inspect the certificate chain and hostname.
4. Check the Nexus trust store.
5. Re-test remote fetching using an uncached package.

Cached packages may continue serving during upstream outages; cache hits do not prove outbound TLS works.

### 10.3. Proxy Auto-Blocking

Nexus proxy repositories feature blocked/auto-blocking behavior. When a remote becomes unavailable and auto-blocking is enabled, the proxy may automatically block outbound requests while continuing to serve local cache. Investigations must distinguish:

- Cached artifacts: may still succeed;
- Uncached artifacts: require upstream access and may fail;
- Blocked proxy: Nexus stops querying the remote until the blocking condition is resolved.

Never change DNS/proxy/remote URLs in production merely to bypass an outage without a change record.

## 11. Security Controls at Ingress

A reverse proxy/WAF can enforce:

- IP allowlists for management ingress;
- Appropriate rate limiting on login/API endpoints;
- Request size/timeouts sized for large packages/layers;
- Blocking unnecessary protocols/methods once client compatibility is verified;
- TLS policies and certificate renewals;
- Access logs capturing request IDs and upstream timings;
- Header normalization and trusted proxy chains;
- Alerts when admin requests arrive from unfamiliar subnets.

Do not block `OPTIONS`/`PUT`/`POST`/`PATCH`/`DELETE` globally without checking which methods package formats and REST APIs require. Clients need `PUT`/`POST` to publish; administrators need API methods to manage configuration. ACLs must evaluate route/identity/scope, not just HTTP method.

### 11.1. Management Ingress Policy

Management ingress should:

1. Allow only VPN/ZTNA/bastions or approved admin subnets.
2. Require strong authentication and MFA at the identity layer where supported.
3. Never cache UI/API responses containing sensitive data.
4. Log actor/source/request ID.
5. Avoid exposing health/debug/admin endpoints on the artifact ingress unless required.
6. Enforce timeouts/session policies suited to admin operations.

### 11.2. Artifact Ingress Policy

Artifact ingress should:

1. Permit only authorized developer/CI/deployment networks.
2. Expose only required repository paths/endpoints.
3. Rely on Nexus authorization per identity.
4. Support large uploads/downloads and streaming.
5. Never cache private packages outside policy.
6. Log requests and statuses without logging credentials.

## 12. Lab Exercise: Designing Segmentation and TLS

### Lab Prerequisites

- A self-hosted Nexus Repository on a private subnet;
- Ability to configure separate reverse proxies or ingresses;
- One management client, one developer client, and one test CI runner;
- Internal DNS and lab CA/certificates;
- Representative hosted/proxy/group repositories;
- Lab firewall/security-groups or an approved staging environment.

Never apply lab firewall/TLS changes to production without change approval.

### Step A — Diagram the Current Topology

Document zones/subnets, ingress hostnames, listeners, data services, upstream proxies, and management endpoints. Mark which clients require read, publish, admin, or outbound access.

### Step B — Design Separate Ingresses

Proposal:

```text
Management zone -> nexus-admin.example.internal:443
Artifact zone   -> repo.example.internal:443
Reverse proxy   -> Nexus app listener:8081 (private)
Nexus egress    -> corporate-proxy:3128
```

Ports/hostnames are examples; confirm against your exact lab topology.

### Step C — Configure TLS

1. Install certificates with SANs for management and artifact hostnames.
2. Configure reverse proxy TLS termination.
3. Forward `Host`/forwarded headers accurately.
4. If required by the threat model, enable HTTPS/mTLS on the proxy→Nexus hop.
5. Verify trust chains from admin, developer, and CI clients.

### Step D — Draft the Firewall Matrix

Populate source/destination/port/protocol/action/owner. Add explicit denies from the Internet to management and from client subnets to database/blob ports. Open Nexus egress only to the outbound proxy, DNS, NTP, IQ/identity, and required storage.

### Step E — Test Flows

| Test | Source | Expected result |
| --- | --- | --- |
| Admin UI via management hostname | Admin subnet | Succeeds |
| Admin UI from developer subnet | Developer subnet | Blocked by design |
| Dependency download | Developer subnet | Succeeds via artifact ingress |
| Publish test package | CI publisher | Succeeds into authorized hosted repo |
| Publish from consumer | Consumer | Rejected by Nexus |
| Nexus fetches uncached dependency | Nexus egress | Succeeds via corporate proxy |
| Client accesses DB/blob directly | Client subnet | Blocked |
| HTTPS with mismatched hostname cert | Test client | TLS verification fails |

### Step F — Verify TLS and HTTP Headers

Certificate check example:

```bash
openssl s_client -connect repo.example.internal:443 -servername repo.example.internal -showcerts
```

Endpoint check example:

```bash
curl -I https://repo.example.internal/
curl -I https://repo.example.internal/repository/maven-public/
```

`401`/`403` responses may be normal depending on endpoint/auth. Never use `curl -k` during TLS acceptance testing; the goal is verifying that clients validate chains and hostnames.

### Step G — Test Docker Routing (If Used)

Test login/pull/push against the configured Docker endpoint. Verify `/v2/`, token challenges, manifests, and blob uploads/downloads. Document whether port connectors or reverse proxy path/subdomain routing is in use.

### Acceptance Sheet

| Item | Status | Evidence |
| --- | --- | --- |
| Management network separated from client networks | PASS/FAIL | Firewall rules/diagram |
| Artifact ingress exposes only required endpoints | PASS/FAIL | Proxy routes/configs |
| Nexus listener cannot be bypassed by clients | PASS/FAIL | Network test |
| TLS certificate/SAN/chain valid | PASS/FAIL | `openssl`/client output |
| Forwarded headers trusted | PASS/FAIL | Proxy/Nexus logs |
| Nexus egress traverses allowlist/proxy | PASS/FAIL | Egress logs |
| Upstream TLS trust works | PASS/FAIL | Uncached package fetch |
| Docker routing accurate if applicable | PASS/FAIL | Docker client results |
| Data services unreachable from clients | PASS/FAIL | Network deny test |
| Auditing/monitoring records requests | PASS/FAIL | Log reference |

**Completion criteria:** management is accessible only from approved zones; developers/CI reach only needed artifact endpoints; Nexus egress reaches only permitted dependencies/services; TLS is verified on every hop per the trust model.

## 13. Network and TLS Troubleshooting

| Symptom | Possible cause | Investigation approach |
| --- | --- | --- |
| UI redirects to wrong host or HTTP | Wrong forwarded headers/Base URL/context path | Check `Host`, `X-Forwarded-Proto`/`Host`, and Base URL |
| Client reports unknown CA | Client trust store missing CA | Install proper CA chain on runner/host |
| Nexus proxy `SSLException` | Outbound CA/proxy/TLS inspection | Check Settings → SSL Certificates and outbound proxy |
| 502/504 from reverse proxy | Nexus upstream down, timeout, or large upload/download | Proxy logs, Nexus health, timeout/body limits |
| 413 on publish | Request body limit too low | Raise limit per policy and test large upload |
| Docker login works, pull fails | Wrong token path/forwarded headers/routing | Check `/v2/`, challenge, hostname, and connector |
| Docker port connector not listening | Port collision/firewall or unapplied config | Check listener and repository connector |
| Cached dependencies work, new ones fail | Egress/proxy/upstream issue | Test uncached package and check proxy blocked state |
| DNS returns different IPs across subnets | Split-horizon/stale records | Compare DNS answers, TTL, and resolvers |
| CI fails while developer workstation works | Different ACLs, DNS, CAs, or identities | Test from runner subnet with exact CA/credentials |
| Client times out downloading large artifacts | Idle timeout/buffering/streaming | Check proxy/LB timeouts and backend |
| Admin UI blocked from bastion | ACL or routed to wrong ingress | Check source zone, DNS, and firewall logs |

### 13.1. Isolation Procedure

1. Identify request source, destination, DNS answer, and port.
2. Verify TCP handshake to the expected ingress/listener.
3. Inspect TLS certificate, SAN, chain, and hostname.
4. Inspect reverse proxy routes, `Host`, and forwarded headers.
5. Correlate Nexus request/audit logs.
6. If a proxy repository fails, check outbound proxy, DNS, trust store, and remote status.
7. Use an uncached artifact to prove the egress path truly works.
8. Test with the actual client/identity and save the request ID.
9. Modify firewalls, certificates, or proxy configs only after pinpointing the failing layer.

Never fix errors by opening `any-any` firewalls, disabling TLS verification, or allowing clients direct Internet access outside policy.

## 14. Network/TLS Change Runbook

Before the change:

- Record topology, DNS, hostnames, ports, and current certificate fingerprints;
- Export proxy/ingress/firewall configurations per change control;
- Identify affected client groups and CI pipelines;
- Prepare CA trust rollouts if changing issuers;
- Define health checks and rollback triggers.

During the change:

1. Apply rules/routes in staging or on a single ingress node.
2. Verify HTTPS UI and artifact endpoints.
3. Test read, test-artifact publish, and readback.
4. Test outbound proxy with an uncached dependency.
5. Test admin access from the designated management subnet.
6. Monitor 4xx/5xx, TLS failures, latency, and client errors.

After the change:

- Update network diagrams, firewall rule owners, and certificate inventories;
- Retire old routes/ports after the overlap period;
- Verify no direct listener bypass paths remain;
- Document results, incidents, and follow-up tasks;
- Set reminders for certificate renewals and ACL reviews per operational cadence.

## 15. Production Architecture Checklist

- [ ] Management plane and artifact access plane have clear trust boundaries.
- [ ] Admin UI/API accessible only from approved VPN/bastion/management zones.
- [ ] Developers/CI/deployments reach only needed artifact ingresses.
- [ ] Nexus application listener is not publicly exposed contrary to design.
- [ ] Database/blob/storage accept traffic only from required service identities/subnets.
- [ ] Nexus outbound routes through egress proxy/allowlist.
- [ ] DNS/NTP/LDAP/SSO/IQ/SMTP/storage flows are inventoried.
- [ ] Firewall rules specify source/destination/port/protocol and have owners.
- [ ] Client-facing TLS has valid SAN/chain/expiry.
- [ ] Internal TLS/re-encryption aligns with the trust model.
- [ ] Nexus trust store holds verified upstream/internal proxy CAs.
- [ ] Forwarded headers are trusted only from controlled reverse proxies.
- [ ] Base URL/context path match ingress routing.
- [ ] Docker routing clearly uses connectors or reverse proxy path/subdomain mapping.
- [ ] Request sizes, timeouts, and streaming support large packages/layers.
- [ ] Private artifacts are not edge-cached outside policy.
- [ ] Logs include request IDs and never expose `Authorization` headers/tokens.
- [ ] Tested from each source zone with real clients/identities.
- [ ] Config backups, rollback plans, and owners exist for each ingress/certificate/rule.
- [ ] Monitoring alerts on certificate expiry, TLS errors, 4xx/5xx, and upstream failures.

## 16. References

Cross-check Sonatype documentation for your exact Nexus Repository release:

1. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): reverse proxies, TLS termination, forwarded headers, and routing.
2. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound TLS and trusting certificates.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port, context path, and runtime properties.
4. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound proxies, retries, and timeouts.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker path-based routing and port connectors.
6. [Sonatype — Docker Repository Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): Docker port, host, and path mapping.
7. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): SSL truststore and proxy configuration.
8. [Sonatype — Capabilities](https://help.sonatype.com/en/capabilities.html): Base URL and instance capabilities.

Sonatype currently notes that Nexus Repository 3.81+ uses Jetty 12 and Docker path-based routing arrived in 3.83.0; verify release notes when upgrading or changing connectors. Example configs/ports in this lesson do not replace real-world network designs.

## 17. Summary

Separating the management plane from the artifact access plane limits which sources can reach administrative UI/APIs and reduces the chance of routine clients touching data zones or backing services. Effective architecture classifies inbound, outbound, and east-west traffic; defines ACLs by source/destination/port; places reverse proxies at proper trust boundaries; manages TLS across every hop; and enforces role-based authorization inside Nexus.

Do not stop at enabling HTTPS. Verify DNS, certificate chains, forwarded headers, repository routing, outbound trust stores, Docker endpoints, and firewall denies using real clients from every subnet. When ingress, egress, management access, and storage paths all have clear owners and evidence, Nexus can serve artifacts to developers/CI while keeping administration and data firmly inside controlled zones.