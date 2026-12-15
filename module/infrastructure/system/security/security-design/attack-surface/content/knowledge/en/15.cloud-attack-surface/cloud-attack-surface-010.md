# Load Balancer Rule

A load balancer distributes traffic to one or more backends according to listener, frontend, target group, health check, and routing rule configurations. In cloud environments, a single rule can determine which requests reach an application, which ports are open, which hostnames are accepted, which paths reach which services, and where TLS terminates. A minor change to rule order, match conditions, or backend targets can expose an internal service, bypass a control layer, misroute tenants, or send sensitive traffic to an inappropriate backend.

A **load balancer rule** is a configuration specifying how a load balancer handles connections or requests based on listener, protocol, port, hostname, path, header, query, source range, or other conditions. Rules can select backends, modify headers, redirect, rewrite, reject requests, or forward to another service. The attack surface encompasses both the data plane processing traffic and the control plane where users or automation create, modify, or delete rules.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying load balancer rules clarifies which rules expose services, which conditions trigger them, which backends receive requests, who holds permission to change configurations, and which logs prove actual behavior. The goal is to keep routing within scope, protect backends, restrict configuration rights, prevent rule shadowing or bypasses, and detect unexpected changes.

## 1. Load balancers and configuration components

Load balancers can operate at layer 4 or layer 7. Layer 4 typically distributes connections based on IP address, protocol, and port. Layer 7 understands HTTP or application protocols to route by hostname, path, header, or request attributes.

Common components:

- **Frontend address:** IP address or hostname to which clients connect.
- **Listener:** port and protocol on which the load balancer accepts connections, such as HTTP, HTTPS, or TCP.
- **TLS policy/certificate:** encryption configuration, ciphers, certificates, and SNI.
- **Rule:** match conditions and actions executed when a request matches.
- **Default action:** action applied when no rule matches.
- **Backend pool/target group:** set of target servers, pods, instances, or endpoints.
- **Health check:** probe checking whether a backend is eligible to receive traffic.
- **Routing policy:** distribution algorithm, session affinity, failover, and deployment zones.
- **Network policy:** security groups, firewalls, subnets, routes, and access controls surrounding the load balancer.
- **Logging/metrics:** access logs, connection logs, health status, request metrics, and configuration audits.

Terminology differs across cloud providers and products. When inventorying, map concepts accurately to the platform in use rather than assuming all load balancers share identical structures.

## 2. How do load balancer rules belong to the attack surface?

A rule can create or alter access paths to backends. For example, a public HTTPS listener can route a hostname to a production API; a path rule can send admin paths to an administration service; a default rule can forward unmatched requests to an internal backend; or a temporary rule can open a debug port.

Key risks:

- Internal services exposed via new listeners or rules.
- Rules with overly broad conditions routing requests to sensitive backends.
- Higher-priority rules blocking or overriding protective rules.
- Default actions unintentionally forwarding unwanted requests.
- Host/path/header conditions spoofable or inconsistently normalized.
- TLS terminating at the wrong layer or backends receiving data over unprotected channels.
- Backend pools containing stale targets, wrong environments, or unowned targets.
- Health checks marking unready backends as healthy.
- Source IP restrictions relying on client-controllable headers.
- Redirect rules producing untrusted URLs or leaking information.
- Overly broad control plane rights allowing routing changes and service exposure.
- Inadequate logging to trace requests or rule modifications.

Load balancers are often convergence points for multiple applications. A single misconfiguration can impact multiple hostnames, services, or tenants, requiring assessment of both direct impact and blast radius.

## 3. Load balancer classifications and scope

| Type | Characteristics | Points to inspect |
|---|---|---|
| Network load balancer | Distributes TCP/UDP or connections at layer 4 | Listeners, ports, source ranges, targets, and health checks |
| Application load balancer | Understands HTTP/HTTPS and routes at layer 7 | Host/path/header rules, TLS, redirects, and default actions |
| Internal load balancer | Designed strictly for internal networks or workloads | Private subnets, routes, identities, and segmentation |
| External/public load balancer | Accepts traffic from the Internet or external networks | Public IP/DNS, TLS, WAF, exposure, and backend isolation |
| Gateway/API load balancer | Routes APIs or traffic via a gateway | Authentication, policies, headers, quotas, and routes |
| Global load balancer | Coordinates traffic across regions or sites | Failover, geo policies, DNS, health, and data residency |
| Kubernetes ingress/gateway | Maps hosts/paths to services in a cluster | IngressClass/Gateway, controllers, namespaces, and RBAC |
| Service mesh gateway | Coordinates traffic entering/leaving a mesh | mTLS, service identities, virtual services, and egress |

A system may combine multiple layers, such as DNS/global routing, public load balancers, WAFs, ingress controllers, and internal service meshes. Inventories must capture the entire chain to pinpoint where TLS terminates, where policies enforce, and where requests can be altered.

## 4. Listeners, frontends, and reachability

Listeners specify the ports and protocols a load balancer accepts. Frontends can be public IPs, private IPs, hostnames, or platform-provisioned endpoints.

Questions to answer:

- Is the listener public or internal?
- Does it use IPv4, IPv6, or both?
- Are ports and protocols limited to need?
- Are there legacy listeners or listeners without owners?
- Are HTTP listeners solely redirecting to HTTPS?
- Does the listener allow unsupported protocols or ciphers?
- Are frontends placed in appropriate subnets, zones, or network segments?
- Do firewalls/security groups constrain sources reaching the listener?
- Is the listener shared across multiple applications or tenants?

### Principles

- Open only necessary listeners and ports.
- Separate public and internal frontends when trust levels or purposes differ.
- Prefer HTTPS for HTTP traffic and enforce current TLS configurations.
- Never serve administrative backends on public listeners merely for operational convenience.
- Remove unused listeners and frontends after verifying dependencies.
- Inspect DNS, IPv6, and alternative endpoints alike.

Marking a listener as internal does not replace application authentication. Workloads or users inside the internal network still need proper permissions to call backends.

## 5. Hostname, SNI, and routing conditions

Layer 7 load balancers often select backends using hostnames. Hostnames can arrive via the HTTP `Host` header or `:authority` pseudo-header; SNI is used during the TLS handshake to select the appropriate certificate or TLS settings.

Common risks:

- Disallowed hostnames still getting routed.
- Default virtual hosts returning unexpected applications or backends.
- `Host` headers used to construct URLs or determine tenants without validation.
- SNI and `Host` mismatches handled ambiguously.
- Overly broad wildcard hostnames covering unmanaged subdomains.
- Stale DNS records still pointing to changed load balancers or frontends.

Controls:

- Maintain an allowlist of permitted hostnames per listener.
- Configure safe default actions for invalid or unmanaged hostnames.
- Define explicit handling when SNI and `Host` do not match.
- Never use the `Host` header as authentication evidence or for tenant authorization.
- Use canonical base URLs from trusted configuration when generating redirects or links.
- Track DNS records, certificates, and listeners under the same owner.
- Review wildcards and subdomains after organizational or application changes.

SNI selects certificates during the TLS handshake; it does not replace verifying `Host` or application-layer authorization. A valid TLS connection can still send requests targeting disallowed hostnames if routing policies fail to check.

## 6. Path, method, header, and query rules

Layer 7 rules can match on paths, methods, headers, queries, or combinations thereof. Configurations must mirror exact API contracts and avoid unintentionally broad conditions.

### Path rules

- Define allowed path prefixes or patterns.
- Normalize URLs and percent-encoding consistently between edge and backend.
- Account for trailing slashes, repeated separators, case sensitivity, and encoded paths.
- Avoid wildcards covering administrative routes or sensitive APIs.
- Ensure more specific rules take appropriate precedence.
- Prevent path traversal or rewrites from delivering a different route to the backend than what policy checked.

### Method rules

- Allow only methods required per route.
- Never let GET/HEAD accidentally trigger state-changing actions.
- Restrict PUT, PATCH, POST, DELETE, or extended methods per API contract.
- Check preflight and OPTIONS when CORS is enabled.
- Synchronize method policies across load balancers, gateways, and backends.

### Header and query rules

- Use only normalized headers from trusted sources.
- Never rely on client-supplied `X-Forwarded-For` as sole source evidence.
- Avoid routing on arbitrary headers without purpose and allowlists.
- Define handling for duplicate headers or multi-value headers.
- Prevent client-controlled query parameters from bypassing authorization.
- Avoid placing secrets in query strings or logs.

Load balancers can filter or route based on conditions, yet user, tenant, and object authorization still belongs in applications or policy-enforcing API gateways.

## 7. Rule priority, ordering, and shadowing

Many load balancers evaluate rules by priority or configuration order. Specific rules should precede general rules; if ordered wrongly, a broad rule can intercept requests first and prevent protective rules from ever executing.

Conceptual example:

| Order | Condition | Action | Notes |
|---:|---|---|---|
| 10 | `Host = api.example.test` and path starts with admin path | Forward to admin pool | Requires appropriate authentication and access source |
| 20 | `Host = api.example.test` | Forward to API pool | More general route |
| Default | No match | Fixed response or reject | Should never point to sensitive backends |

If the general rule sits ahead of the admin rule, requests can hit the wrong backend. Priority evaluation must follow exact provider semantics; never assume all platforms use identical rules.

### Controls

- Review rule order and overlapping conditions before deployment.
- Identify rules that never match or are shadowed by others.
- Check whether new rules alter traffic routed by existing rules.
- Use test cases covering match, non-match, and overlap.
- Record rationale and owners for rules with broad conditions.
- Avoid redundant rules or accumulating exceptions.
- Use reject or fixed-response default actions where appropriate.

Rule shadowing may be a logic defect rather than an exploitable vulnerability. Demonstrate which requests route wrongly and the impact of the destination backend before rating severity.

## 8. Default actions and handling unmatched requests

The default action processes all requests matching no explicit rule. It is an important part of the attack surface because unfamiliar hostnames, unexpected paths, or requests missing headers fall into the default branch.

Options may include:

- Fixed response or reject.
- Redirect to a statically configured endpoint.
- Forward to a default backend.
- Platform-specific actions.

Principles:

- Prefer fixed responses or rejections when no valid route matches.
- Never use sensitive production backends as default targets merely to avoid 404s.
- If a default site is required, serve minimal content revealing no internal details.
- Never construct redirects from unverified `Host` or scheme values.
- Monitor the rate of requests hitting the default action.
- Test behavior against invalid hostnames, paths, and protocols.

## 9. Backend pools and target registration

Backend pools define where requests are forwarded. An accurate rule still creates risk if the target group holds inappropriate servers, pods, or IPs.

Check:

- Do backends belong to the right service, environment, and owner?
- Are there stale targets, reused IPs, or decommissioned instances?
- Are there targets in unexpected subnets or accounts?
- Are backend ports and protocols correct?
- Do backends require authentication or mTLS from the load balancer?
- Can backends be reached directly from the Internet or user networks?
- Does target registration automatically enroll all instances via overly broad tags?
- Is there verification for destination workload artifacts/versions?

### Backend isolation

- Allow traffic to backend ports exclusively from identified load balancers or proxies.
- Enforce security groups/firewalls or network policies by source identity/network.
- Do not expose backends publicly when traffic must transit the load balancer.
- For HTTP, validate load-balancer-generated forwarded headers and configure backends to trust only identified proxies.
- Use TLS or mTLS to backends when security requirements and architecture warrant it.
- Separate target groups by environment, application, and sensitivity.

Hiding backend IPs is not a sufficient security control. Network policies and authorization are required to block direct access or access from unauthorized workloads.

## 10. Health checks and backend state

Health checks tell the load balancer whether targets can receive traffic. Misconfigurations can route requests to unready backends, wrongly pull healthy backends, or expose diagnostic endpoints to unwanted sources.

Attributes:

- Protocol and port.
- Path or probe operation.
- Expected status codes/responses.
- Intervals, timeouts, and thresholds.
- `Host` header or SNI used.
- Network source of the health checker.
- Access permissions to the health endpoint.

### Controls

- Use minimal health endpoints that reveal no sensitive configurations or data.
- Separate liveness and readiness if supported by the platform.
- Never let health endpoints perform state-changing actions.
- Restrict health check sources reaching backends.
- Tune timeouts and thresholds to application capacity.
- Avoid single endpoints depending on too many downstream services, which can cascade failures.
- Monitor target flapping and abnormal health changes.

A passing health check indicates only that the endpoint returned an expected response; it does not prove the backend is patched, enforces proper authorization, or serves only right data.

## 11. TLS termination, certificates, and backend encryption

TLS may terminate at the load balancer, pass through untouched, or re-encrypt toward backends. Each choice establishes a different trust boundary.

### TLS termination at the load balancer

The load balancer decrypts client connections and forwards traffic to backends. Determine:

- Does client-to-load-balancer enforce current TLS?
- Do certificates match hostnames with managed lifecycles?
- Do backends receive data over controlled private networks?
- Does sensitive data require continuing TLS to backends?
- Are headers indicating original scheme overwritten by the load balancer?

### TLS re-encryption or end-to-end TLS

If the load balancer initiates fresh TLS toward backends:

- Verify backend certificates and hostnames/SANs.
- Enable certificate chain validation per policy.
- Manage rotation and expiration.
- Use mTLS if mutual authentication is needed.
- Never skip certificate validation merely to bypass connection errors.

### Certificate lifecycle

- Inventory certificates by listener, hostname, and owner.
- Track expiration dates and renewal workflows.
- Revoke certificates upon suspected private key exposure.
- Restrict read and usage permissions on private keys.
- Never share certificates/private keys more broadly than needed.

## 12. Forwarded headers and client origin

Load balancers commonly inject or update headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, or `Forwarded` to convey original request details to backends.

Risk arises if backends trust client-supplied headers before the load balancer sanitizes them, or if multiple proxies parse header chains differently.

Controls:

- At the edge, strip or overwrite client-supplied forwarded headers per policy.
- Backends trust only proxies/load balancers with verified identities or network sources.
- Standardize multi-hop parsing and client address extraction.
- Never use unverified forwarded headers as the sole factor for authorization or rate limits.
- Use actual network-layer source IPs where appropriate.
- Document proxy chains in inventories and flow diagrams.

## 13. Redirects, rewrites, and response headers

Load balancers can redirect HTTP to HTTPS, redirect legacy hostnames to new ones, or rewrite paths before forwarding to backends.

Risks:

- Redirect targets built from `Host` headers or untrusted data.
- Rewrites altering paths so backends interpret them differently from policies.
- Response headers added, removed, or overwritten inconsistently.
- Security headers stripped as responses traverse multiple layers.
- Redirect loops or chains via unintended hosts.
- Redirect rules leaking queries or tokens.

Controls:

- Use fixed redirect destinations or host/scheme allowlists.
- Never reflect arbitrary request URLs into `Location`.
- Review rewrite rules alongside backend API routes.
- Verify path normalization before and after rewrites.
- Assign clear layer responsibility for HSTS, CSP, `nosniff`, and cache headers.
- Never embed tokens or signed URLs in redirects/queries unnecessarily.
- Test redirect loops, protocol downgrades, and invalid hostnames.

## 14. WAF, rate limiting, and supplemental protections

Load balancers may integrate with or sit beside WAFs, DDoS protections, bot controls, and rate limiting. These layers add defense without replacing application authorization and validation.

Evaluate:

- Is the WAF bound to the right listeners and hostnames?
- Do any listeners or alternate paths bypass the WAF?
- Do rule exclusions have owners and expirations?
- Are rate limits enforced by IP, identity, route, or tenant?
- Are NAT, proxies, and IPv6 handled properly?
- Does DDoS protection cover both frontends and origins?
- Are request body/header sizes capped?
- Do WAF logs and load balancer logs share correlation IDs?

Do not assume every request through a load balancer was inspected by the WAF. Verify associations, processing order, and direct-to-origin access paths.

## 15. Session affinity and traffic distribution

Session affinity (sticky sessions) pins a client or session to the same backend for a duration. While sometimes needed for legacy stateful apps, it introduces management points:

- Do affinity cookies carry appropriate `Secure`, `HttpOnly`, and `SameSite` flags?
- Does affinity lifetime align with application sessions?
- Are cookies shared across applications or hostnames?
- How are sessions handled if a backend fails?
- Is session state stored in a shared backend store or only in memory?
- Does affinity skew load or pin clients to stale backends after deployments?

Prefer shared session stores or stateless designs when feasible. If sticky sessions are required, specify cookies, TTLs, failover, and revocation behavior.

## 16. HTTP/2, HTTP/3, WebSocket, and gRPC

Load balancers may terminate multiple protocols or translate protocols between clients and backends. Document how listeners, proxies, and applications parse requests.

- **HTTP/2:** inspect TLS/ALPN, pseudo-headers, stream limits, and behavior when downgraded to HTTP/1.
- **HTTP/3/QUIC:** inspect UDP listeners, certificates, policies, and fallback paths.
- **WebSocket:** constrain upgrade routes, origins, idle timeouts, and connection lifetimes.
- **gRPC:** inspect method/service routing, TLS, metadata/headers, and message sizes.
- **TCP pass-through:** recognize the load balancer may not inspect application semantics; enforce policies at backends or appropriate layers.

Do not assume HTTP layer 7 rules apply identically to TCP pass-through or all protocols. Inventories must record actual protocols at both frontends and backends.

## 17. Control plane permissions and rule changes

Load balancer rules can be created or edited via cloud consoles, APIs, CLIs, IaC, Kubernetes controllers, or deployment pipelines. Anyone able to modify rules can expose services, swap backends, bypass WAFs, or redirect traffic to alternative targets.

### Permissions to inventory

- Who can create/delete listeners?
- Who can add, edit, delete, or reprioritize rules?
- Who can change certificates or TLS policies?
- Who can edit target groups and health checks?
- Who can alter security groups, routes, or frontend exposure?
- Who can change WAF associations and logging?
- Which service principals or pipelines hold permissions to deploy configurations?
- Are there cross-account/project or cross-subscription administrative permissions?

### Controls

- Use separate roles for read-only, rule management, and network administration.
- Apply least privilege and JIT for sensitive changes.
- Separate creator, reviewer, and approver for high-impact changes.
- Use IaC with reviews, plans, and policy checks.
- Audit all control plane changes.
- Protect pipelines and state files containing sensitive data.
- Maintain rollbacks and procedures to restore known-good configurations.

Never grant permissions to edit the entire network just so an application team can update a path rule. Scope permissions by resource and operation where supported by the platform.

## 18. Infrastructure as Code and config drift

Load balancer rules are frequently managed with Terraform, CloudFormation, ARM/Bicep, Pulumi, Kubernetes manifests, or equivalents. IaC aids reviews and reproducibility, yet does not guarantee runtime configurations always match source.

Scenarios to watch:

- Manual console edits not committed back to repositories.
- Controllers overwriting operator-edited configurations.
- Out-of-sync state files or overly broad state access permissions.
- Modules using wildcards or overly broad default rules.
- Hardcoded secret/certificate references.
- Newly created rules lacking owners or expirations.
- Rollbacks failing to restore exact priorities, targets, or policy associations.

Controls:

- Maintain a single authoritative configuration management source.
- Review plans/diffs prior to applying.
- Run policy checks for public listeners, broad sources, default forwards, and backend exposure.
- Periodically compare desired state against actual state.
- Detect drift and require owners to remediate.
- Version rules, certificate references, and backend mappings.
- Retain approval evidence and deployment outcomes.

## 19. Logging, monitoring, and change detection

Load balancers must log both traffic and configuration changes. Access logs show how requests were handled; audit logs show who altered rules or listeners.

### Traffic logs

Useful fields:

- Timestamp, request/connection ID, and listener.
- Frontend hostname, protocol, and port.
- Method, normalized path, and status code (if layer 7).
- Matched rule ID or selected action if provided by the platform.
- Backend target/pool and upstream status.
- Source address and verified forwarded info.
- TLS version, cipher, or certificate metadata as needed.
- Bytes sent/received, latency, and cache/WAF outcomes.
- Health status and retries/failovers.

### Control-plane audits

- Principal executing the change.
- Modified resource and rule ID.
- Before/after values or configuration diffs.
- Timestamp, source IP/session, and change ticket.
- Apply outcome, errors, and rollbacks.

Never write `Authorization`, cookies, tokens, or queries holding secrets into access logs. Restrict log read permissions and set retention per sensitivity.

### Alerts

- New public listeners or new ports appearing.
- New rules with wildcards or broader conditions than baseline.
- Default action changing to forward.
- New backend targets outside known accounts/subnets/service catalogs.
- Rule priority changes or protective rules shadowed.
- WAF associations, TLS policies, or logging disabled.
- Security groups opening broad sources to listeners/backends.
- Health check flapping or traffic hitting unintended targets.
- Spikes in requests falling into the default action.
- Runtime configurations diverging from IaC baselines.

## 20. Inventory for load balancer rules

Every rule must link to its listener, backend, owner, and management source.

| Field | Content to record |
|---|---|
| Rule ID/name | Unique identifier and recognizable name |
| Load balancer | Name, type, region/zone, and account/project |
| Frontend/listener | Hostname/IP, protocol, port, and exposure |
| Match conditions | Host, path, method, header, query, source, or protocol |
| Priority/order | Evaluation order and potentially overlapping rules |
| Action | Forward, redirect, rewrite, fixed response, or reject |
| Backend pool | Target group, service, port, and environment |
| Health check | Protocol, path, thresholds, and probe source |
| TLS/certificate | Policy, certificate ID, expiry, and owner |
| WAF/rate limit | Associations, policies, and exclusions |
| Network policy | Security groups, firewalls, routes, and source scope |
| Identity | Principals permitted to modify the rule |
| IaC source | Repository, module, version, and deployment pipeline |
| Logging | Access logs, audit logs, metrics, and alerts |
| Business purpose | Rationale and service owner |
| Lifecycle | Created date, review date, expiry, and status |
| Evidence | Config snapshots, diffs, tests, and verification timestamp |

### Discovery sources

- Cloud load balancer inventories and APIs.
- Listener, rule, target group, and health check configurations.
- DNS, certificate inventories, and TLS policies.
- Security groups, firewalls, routes, and subnets.
- WAF, DDoS, rate limit, and CDN configurations.
- IaC repositories, state, and deployment logs.
- Kubernetes Ingress/Gateway and controllers.
- Access logs, flow logs, health events, and cloud audit trails.
- CMDB/service catalogs and owner mappings.

Reconcile desired configurations, actual configurations, and runtime traffic. A rule can exist while receiving no traffic; a route can receive traffic through another listener; a backend can be reachable directly outside the load balancer.

## 21. Controlled load balancer rule testing

Test only frontends, hostnames, backends, accounts, and environments with approval. Prefer staging or test listeners; never alter production rules or generate heavy load without explicit authorization.

Verification steps:

1. Reconcile listeners, frontends, and rules against the inventory.
2. Verify valid requests match the expected rule and backend.
3. Verify invalid hostnames/paths/methods fall into a safe default action.
4. Inspect rule order, overlaps, and rule shadowing.
5. Check consistent handling of `Host`/SNI and forwarded headers.
6. Verify HTTP redirects use fixed destinations and HTTPS policies are accurate.
7. Inspect TLS certificates, protocols, and backend encryption per policy.
8. Confirm backends accept traffic solely from authorized sources.
9. Verify health checks leak no data and unhealthy targets receive no traffic.
10. Inspect WAF, rate limit, and logging associations across all relevant listeners.
11. Compare actual configs against IaC baselines.
12. Verify test changes roll back cleanly and audit thoroughly.

### Completion criteria

- Every listener and rule has an owner, purpose, and verified backend.
- Rule conditions and priorities create no unintended routes.
- Default actions never forward to sensitive backends out of policy.
- Backends cannot be accessed directly outside design.
- TLS, certificates, WAF, and network policies are properly applied.
- Control-plane permissions have appropriate scope.
- Logs suffice to identify rule/action/backend and who changed configurations.
- Desired state and actual state are reconciled.

## 22. Common configuration errors

| Error | Risk | Control |
|---|---|---|
| Public listener opening unneeded ports | Widens service reachability | Keep only needed listeners and restrict sources |
| Default action forwarding to production backend | Unrecognized hosts/paths hit application | Fixed response or reject |
| Broad rule placed ahead of specific rule | Protective rule is shadowed | Review priorities and test overlaps |
| Host rule using overly broad wildcards | Unmanaged subdomains get routed | Hostname allowlists and safe default hosts |
| Trusting client-supplied forwarded headers | IP/scheme/host spoofing | Edge overwrites and backends trust only proxies |
| Backends accepting direct connections | Bypasses WAF/load balancer policies | Network isolation and source restrictions |
| Health endpoints leaking information | Exposes state or dependencies | Minimal responses and source restrictions |
| Backend TLS validation skipped | Connects to unverified targets | Enable certificate validation |
| WAF bound to only one listener | Other listeners bypass policy | Inventory and verify all listener associations |
| Overly broad control-plane roles | Can alter routing and exposure broadly | Least privilege, JIT, and approvals |
| Console edits not synced back to IaC | Config drift and broken rollbacks | Drift detection and single source of truth |
| Access/audit logs disabled | Cannot trace requests or changes | Enable logging and alert when disabled |

## 23. Risk prioritization

Evaluate based on reachability, match conditions, backends, data, and configuration modification rights.

| Scenario | Potential impact | Priority |
|---|---|---|
| Public listener routing to admin/debug backend | Exposes privileged interface | Critical |
| Default action forwarding to sensitive backend | Unclassified requests still hit service | High |
| Backend allowing direct Internet access | Bypasses load balancer/WAF policies | High |
| Rule priority shadowing deny/admin rule | Requests hit wrong backend | High |
| Control-plane role able to alter listeners and targets | Can alter access paths broadly | High |
| WAF missing from public listener | Lacks expected inspection layer | High depending on service |
| Health check returning internal info | Exposes metadata or topology | Medium depending on data |
| Legacy rule with zero traffic still present | Clutters config and risks accidental changes | Monitor and retire |

Do not conclude a rule is dangerous solely because it uses a wildcard or public listener. Examine the backend, actual conditions, authorization, WAF, network policies, and business purpose.

## 24. Rule lifecycle and change management

Rules need a clear lifecycle from request to retirement.

| Stage | Required actions |
|---|---|
| Request | Record hostname, path, method, backend, owner, and rationale |
| Design | Define listener, conditions, priority, TLS, WAF, and default action |
| Review | Check overlaps, backend exposure, identity, and logging |
| Approval | Owners and administrators confirm impact level |
| Deploy | Apply via pipeline/IaC or audited workflow |
| Verify | Test match/non-match, backends, TLS, and policies |
| Monitor | Track traffic, health, drift, and changes |
| Retire | Remove rule/listener/backend bindings and update DNS/certificates if needed |

Temporary rules need expirations and automated revocation or owner reminders. Never let port openings, broad source ranges, or test backends linger after projects conclude.

## 25. Applied example: separating public API and admin backend

A SaaS system has a public API and an internal administration interface. Both share an application load balancer with an HTTPS listener. Initially, a wildcard host/path rule forwards requests to the same backend pool; the application then handles routing internally.

The review team discovers that the admin route is reachable via a secondary hostname absent from official DNS lists, and the default action forwards unmatched requests to the API backend. The team redesigns the setup:

| Component | Design | Controls |
|---|---|---|
| Public listener | Accepts only approved API hostnames | Host-matched certificates, WAF, and rate limits |
| Admin frontend | Dedicated internal listener | Private subnet, VPN/ZTNA, and identity policy |
| Host/path rules | Specific rules per host and route | Priority reviews, allowlists, and overlap tests |
| Default action | Fixed response | Never forward unmatched requests |
| API backend | Dedicated target group | Accepts traffic solely from load balancer |
| Admin backend | Dedicated target group and network zone | Accepts traffic solely from internal listener |
| Control plane | IaC pipeline with approvals | Separated roles, auditing, and drift detection |

The team adds SNI/Host checks, edge overwriting of forwarded headers, TLS validation toward backends, and WAF bindings across all public listeners. Old rules are checked against access logs prior to removal; change records and rollback plans are retained.

Staging tests confirm API hostnames route to the right pool, unfamiliar hostnames receive fixed responses, admin backends are unreachable from the public listener, and backends refuse direct connections from user networks. The team also confirms priority changes are audited and actual configurations match IaC.

This example illustrates that route separation by hostname/path must pair with frontend, backend, network, and identity boundaries. No single rule can substitute for the remaining control layers.

## 26. Tracking metrics

Useful metrics:

- Count of load balancers, listeners, and rules by environment/account/region.
- Percentage of rules with verified owners, purposes, and backends.
- Count of public listeners and ports lacking approved exceptions.
- Count of default-forward, wildcard, or broad-condition rules.
- Count of detected overlapping/shadowed rules.
- Count of backends allowing direct access bypassing load balancers.
- Percentage of listeners compliant with TLS, WAF, and logging policies.
- Count of expiring or unowned certificates.
- Count of control-plane changes outside IaC pipelines.
- Count of overdue temporary rules.
- Time from change to drift detection.
- Count of requests hitting default actions and abnormal backend health.

Explicitly define denominators and data sources. For instance, the percentage of rules with owners is meaningful only if the inventory covers rules created by consoles, APIs, IaC, and controllers alike.

## 27. Self-check list

Before considering load balancer rules governed, verify:

1. Are load balancers, frontends, listeners, protocols, and exposures inventoried?
2. Does every rule have an owner, purpose, condition, priority, action, and backend?
3. Are hostnames, SNI, and default virtual hosts verified?
4. Are path, method, header, and query conditions narrow and consistently normalized?
5. Are rule priorities and overlaps checked for shadowing?
6. Does the default action reject or return a fixed response when no valid route matches?
7. Do backend pools match the right service, environment, port, and owner?
8. Are backends blocked from unintended direct access?
9. Are health checks minimal, free of data leaks, and restricted to valid sources?
10. Do TLS, certificate lifecycles, and backend encryption follow policy?
11. Are forwarded headers sanitized by the load balancer and do backends trust only identified proxies?
12. Do redirects, rewrites, WAF, and rate limits cover all necessary listeners?
13. Are HTTP/2, HTTP/3, WebSocket, gRPC, and TCP pass-through evaluated per actual protocol?
14. Are control-plane roles, IaC pipelines, approvals, and drift detection managed?
15. Are access logs, audit logs, alerts, and rollbacks traceable?

If any answer is missing, record the listener, rule, backend, control-plane identity, and person accountable for verification. A useful load-balancer-rule inventory tells you which requests are accepted, which conditions select backends, who can alter paths, and which controls prevent a single bad rule from exposing or misrouting services.
