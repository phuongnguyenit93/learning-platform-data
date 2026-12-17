# Preventing Direct Connections That Bypass Gateway or Proxy Authentication

A gateway or reverse proxy often serves as the centralized control point for incoming service connections. This component can verify client certificates, validate tokens, enforce access policies, rate-limit, filter requests, and log activity. However, if downstream systems remain directly reachable, a client can bypass gateway controls and send requests straight to the origin or backend.

**Placing authentication at a gateway is meaningful only when all access paths to the resource traverse that policy enforcement point, or the backend enforces equivalent authentication and authorization.** You must protect network paths, gateway-to-origin identities, client identity forwarding, and secondary endpoints. Never assume that an internal IP address, proxy-sent header, or position behind a firewall by itself proves a request is trustworthy.

This lesson explains how to identify bypass paths, design network boundaries, authenticate between gateway and origin, forward identities securely, protect backends, and test alternative access paths. The content falls under general security principles, applicable to certificate authentication and diverse deployment architectures, independent of programming languages and platforms.

## 1. Roles of Gateway, Proxy, and Origin

A common architecture consists of clients, a gateway/proxy, and one or more downstream services:

~~~text
Client
  |
  | HTTPS / mTLS
  v
Gateway or reverse proxy
  - Verify client
  - Map identity
  - Apply policy
  - Rate-limit requests
  - Write logs
  |
  | Authenticated connection to origin
  v
Origin / Backend service
  - Process business logic
  - Check resource permissions
  - Access data
~~~

Roles:

- **Client:** user, device, application, or workload initiating requests.
- **Gateway / reverse proxy:** ingress point that may terminate TLS and enforce centralized access controls.
- **Origin:** target service actually providing content or functionality.
- **Backend service:** business-logic component behind the gateway; may be one origin or multiple services.
- **Policy Enforcement Point (PEP):** component enforcing allow or deny decisions. The gateway can act as a PEP, yet the backend may also need its own PEP.
- **Policy Decision Point (PDP):** component evaluating policies and returning decisions when architectures separate this responsibility.

Labels such as gateway, proxy, ingress, load balancer, or API gateway do not automatically determine protection levels. Know precisely which component terminates TLS, which verifies peers, which maps principals, and which enforces permissions.

### Bypassed Controls When Origin Is Directly Reachable

Suppose a gateway requires a client certificate and allows only registered principals to call an API. If the backend also exposes a port directly to external networks or to a broad internal network, clients can send requests to the backend without passing through the gateway.

In that case, the backend may not receive a verified identity, may skip rate limits, may fail to write standard audit logs, or may fail to enforce policies the gateway normally handles. Some backends might accept requests simply because the source sits inside a private network. This creates a bypass path around the intended authentication boundary.

## 2. Threat Model and Common Bypass Paths

Bypass paths can arise from network configuration, deployment, operations, or how applications trust metadata.

| Bypass Path | Example | Risk |
|---|---|---|
| Public origin address | Backend has a public IP or separate DNS record | Client connects directly without traversing gateway |
| Alternate ports | Service also listens on admin or legacy app ports | Controls apply only on the standard gateway port |
| Unfiltered IPv6 | IPv4 is restricted while IPv6 remains open | Bypasses firewalls or ACLs configured only for IPv4 |
| Secondary load balancer | An old listener or endpoint points straight to backend | Alternative entry path skips policies |
| Overly broad internal network | Hosts in the same subnet can call backend | A compromised workload can bypass the gateway |
| VPN or peering links | Partners reach origin over private links | Trusts network location instead of authentication |
| Alternate DNS or hostnames | Origin has another known hostname | Client discovers a direct access path |
| Spoofed headers | Client self-sends identity headers normally added by gateway | Backend trusts self-declared identity |
| Secondary endpoints | Health, debug, metrics, or admin ports | Leaks data or executes out-of-policy operations |
| Alternate protocols | HTTP is protected while TCP or other protocols remain open | Bypasses controls attached only to one listener |
| Unintended TLS passthrough | A path skips the verification component | Backend receives unverified connections |
| Emergency configs | Firewall temporarily opened during incident and left open | Bypass persists long-term |

Threat models must account for external clients, compromised internal workloads, abused operator accounts, misconfigurations, and untrusted intermediaries. Never assume attackers exist only on the public Internet.

### Questions to Answer

- Knowing the origin's IP address or hostname, can a client connect directly?
- If the gateway goes down, does any fallback path inadvertently skip authentication?
- Under what identity can an internal workload call the backend?
- Does the backend accept identity headers from any source?
- Do admin, health check, and metrics ports share the same protection boundary?
- Are there uninventoried IPv6, UDP, or legacy port listeners?
- Is the connection between gateway and backend authenticated separately?

## 3. Defining Trust Boundaries and Permitted Connection Flows

Before altering network or TLS configurations, inventory permitted flows. Each flow needs explicit source, destination, protocol, identity, and purpose.

Example:

| Source | Destination | Purpose | Authentication Mechanism |
|---|---|---|---|
| External client | Public gateway | Call APIs | TLS server auth, client auth as required |
| Gateway | Origin API | Forward requests | mTLS or verified workload identity |
| Origin API | Data service | Access data | mTLS/service identity and separate authorization |
| Monitoring system | Metrics endpoint | Collect telemetry | Dedicated monitoring identity and read-only rights |
| Operations system | Admin endpoint | Administration | Dedicated admin network and strong auth |
| Health checker | Health endpoint | Check health | Least privilege, no business data access |

Flows absent from the inventory must be denied under default-deny principles. When new needs arise, service owners must approve source, destination, purpose, and authentication method before opening connectivity.

### Flow and Enforcement Point Diagram

~~~mermaid
flowchart TD
    C[Client] -->|Authenticated connection| G[Gateway / PEP]
    G -->|Verified gateway identity| O[Origin]
    O -->|Service identity authentication| B[Backend service]
    C -.->|Direct path blocked| O
    C -.->|Direct path blocked| B
    G --> P[Policy service]
    O --> A[Resource-based authorization]
~~~

Diagrams must reflect administrative, health check, monitoring, synchronization, and backup connections. Mapping only the primary request path leaves side paths exposed as unintended entry points.

## 4. Restricting Origin Reachability at the Network Layer

The foundational control is ensuring the origin accepts connections only from approved sources. If the gateway is the sole entry point, the backend should have no independent public access path.

Common controls:

- Place the origin inside a private network or zone lacking direct public routing.
- Omit public addresses from backends unless required.
- Use firewalls, network ACLs, security groups, or network policies to allow only appropriate gateway sources.
- Block inbound by default and open only required protocols, ports, and sources.
- Restrict egress from the gateway to approved origins and ports.
- Separate management, monitoring, and business traffic networks.
- Verify both IPv4 and IPv6.
- Audit routes across VPNs, peering, private connectivity, and failover networks.
- Test post-deployment configurations from the perspective of different network zones.

### Private Networks Do Not Equal Authenticated

Placing a backend in a private subnet reduces Internet exposure, yet does not prove every workload in the subnet is trustworthy. An internal host may be compromised, an operator account may be abused, or a new route may widen reachability.

Thus, network restrictions must be paired with cryptographic authentication between gateway and origin. If a connection slips past a firewall due to misconfiguration, the backend must still verify peer identity.

### Do Not Rely Solely on Source IP Addresses

IP addresses help constrain network sources, yet should not be the sole proof of gateway identity. NAT, load balancing, shared addresses, infrastructure changes, and routing setups can prevent IPs from accurately reflecting workloads.

Use IP allowlists as a layer to reduce attack surface; use mTLS or workload identity mechanisms to verify the component actually connecting.

## 5. Authenticating Gateway-to-Origin with mTLS

When a gateway terminates client TLS and opens a new connection to the origin, the origin sees the gateway as the direct TLS peer. To confirm requests originate from an authorized gateway, require the gateway to present its own client certificate when connecting to the origin.

Flow:

1. Gateway establishes TLS to origin.
2. Origin presents server certificate for gateway verification.
3. Origin requests the gateway's client certificate.
4. Gateway presents a certificate representing the gateway workload or role.
5. Origin verifies chain, status, SAN, EKU, and proof of key possession.
6. Origin maps the gateway certificate to a principal authorized to forward requests.
7. Origin checks the original client identity and business permissions per policy.

### Dedicated Profiles for Gateways

Issue separate identities per gateway or gateway group by environment and scope. Profiles can constrain:

- Accepted issuers or trust anchors.
- SAN/URI identifying the gateway workload.
- EKU suited for client authentication.
- Allowed validity periods and algorithms.
- Environment: test, staging, or production.
- Origin services the gateway is permitted to call.

Do not use one generic admin certificate for every gateway and purpose. If one gateway is compromised, shared credentials enlarge the blast radius.

### Verifying the Origin Server Is Also Necessary

The gateway must verify the origin's server certificate, including trust chain, validity, purpose, and expected identifier. If the gateway fails to verify the origin, an attacker can redirect connections to a rogue server.

mTLS authenticates both ends of the gateway-origin connection. It does not by itself prove the original client was authenticated at the gateway or that the request is authorized.

## 6. Separating Gateway Identity from Original Client Identity

When TLS terminates at the gateway, the backend does not directly receive the original client's TLS handshake. The backend sees the gateway as the TLS peer. These two identities must stay distinct:

- **Gateway identity:** which component is connecting directly to the origin.
- **Original client identity:** which user, device, or workload connected to and was verified by the gateway.
- **Application principal:** canonical identity used by the backend in policy.
- **Delegation context:** within what scope the gateway is authorized to forward identities or act on behalf of clients.

If the backend sees only the gateway certificate and treats the gateway as the actor for every operation, audits lose the original client identity. If the backend trusts a client-sent header, clients can spoof principals.

Verify the gateway is an authorized forwarder, then verify the integrity and scope of the original client identity metadata.

## 7. Securely Forwarding Client Identity

The gateway can transmit verified identity to the backend via metadata or assertions. The chosen method must resist spoofing, bind audience, and limit lifetime.

### Gateway-Controlled Headers

If using headers, the gateway must:

1. Strip all corresponding identity headers supplied by the client.
2. Recreate values from the verified identity rather than copying blindly.
3. Pass headers over an authenticated and protected gateway-origin connection.
4. Ensure the backend accepts traffic only from authorized gateways.
5. Prevent untrusted intermediate proxies from modifying or adding metadata.

A header name may follow an internal convention such as `X-Verified-Principal`, yet header names do not create trust. The backend may accept it only when the request source and header-writing process are authenticated.

### Signed Assertions or Tokens

In distributed or multi-hop systems, the gateway can mint a signed assertion for the backend to verify. Assertions may include:

- Issuer: gateway or delegated identity service.
- Subject: verified client principal.
- Audience: specific backend or target service.
- Issuance and expiration timestamps.
- Credential context or required assurance level.
- Authorized scope of actions or resources.
- Unique identifier to support replay detection if required by profile.

The backend must verify signature, issuer, audience, timestamps, and policy. Never accept tokens solely because they are well-formed. Overly broad audiences or long lifetimes allow tokens to be replayed at other services.

### Do Not Forward Private Keys or Authentication Secrets

The gateway must never forward client private keys, passphrases, or unlock secrets to the backend. If the backend needs to verify client identity, use approved verified assertions or metadata. Client proof of key possession is already handled during the gateway handshake; identity forwarding is a separate delegation relationship.

## 8. Backends Must Still Enforce Authorization

Even when the backend accepts connections only from the gateway and client metadata is protected, the backend must still decide resource permissions.

Questions:

- Does the principal exist and remain active?
- Is the gateway authorized to forward this principal?
- Is the principal allowed to invoke the specific action?
- Which tenant or administrative domain owns the resource?
- Does the assertion match the audience and remain valid?
- Were permissions revoked since the gateway verified the client?
- Does the request meet business conditions and data limits?

The gateway can enforce coarse policies such as authentication, rate limits, and path blocking. The backend holds business context to check permissions on specific records, tenants, or operations. Both layers must align responsibilities so neither leaves gaps assuming the other checked.

### Least Privilege Between Gateway and Origin

A gateway should be permitted to call only necessary origins and endpoints. If a gateway is compromised, a credential authorized to call all internal services creates severe risk. Separate identities by service group, environment, or purpose.

The backend should also constrain actions permitted to the gateway identity. Being allowed to open a connection does not mean the gateway can read all data or call admin APIs.

## 9. Handling Untrusted Headers and Routing Metadata

Several headers are commonly used to forward metadata:

- Host or authority.
- Forwarded or X-Forwarded-For.
- X-Forwarded-Proto.
- User or client identity headers.
- Tenant, role, or scope headers.
- Tracing and request ID headers.

These headers can be useful yet are not inherently authentic. Clients can send fake values before reaching the gateway. The gateway must define which headers may be accepted, which must be stripped, and which must be overwritten.

### Safety Rules

- Never trust identity headers from external connections.
- Strip or overwrite internal headers before forwarding.
- Trust forwarded details only from proxies in a verified proxy chain.
- Limit hop counts and header-parsing rules.
- Never use self-declared tenant or role headers to grant permissions.
- Backends must verify forwarding origin and assertions, not merely header names.
- Log both gateway identity and original principal clearly without confusion.

When multiple proxies exist, every hop needs explicit rules for adding, removing, or signing metadata. Avoid arbitrarily concatenating header strings and leaving backends to guess which values are trustworthy.

## 10. Protecting Secondary Endpoints and Alternate Listeners

A gateway may protect the main API while the backend leaves other endpoints exposed. These endpoints are often overlooked during design.

| Endpoint or Listener | Risk | Control |
|---|---|---|
| Health check | May leak version, dependencies, or sensitive state | Return minimal data; restrict sources |
| Readiness/liveness | May be abused to induce load or infer state | Separate endpoints and restrict access |
| Metrics | May expose service names, resources, labels, or ops data | Restrict to authenticated monitoring systems |
| Debug/diagnostic | May expose configs, memory, or sensitive actions | Disable in production or restrict to admin network |
| Admin API | High privilege and broad impact | Dedicated admin network, mTLS, and strong authorization |
| Legacy ports | May retain weak auth configurations | Close unused listeners and re-verify |
| Unencrypted protocols | May permit access or eavesdropping | Disable or protect with proper auth channels |
| Upload/download endpoints | May bypass checks on main API | Apply identical authentication boundary and policies |
| Callback/webhook | May provide a separate entry path | Verify origin and payload, restrict endpoints |

Health checks should typically be minimal. They should not return stack traces, environment variables, certificate details, internal paths, or user data. If health checkers connect outside the gateway, create a dedicated flow with constrained identity and permissions rather than opening the entire origin.

## 11. CDNs, Load Balancers, and Multi-Tier Proxies

A system may span CDNs, edge gateways, load balancers, reverse proxies, and backends. Determine which components terminate TLS and which are permitted to forward traffic.

Example:

~~~text
Client
  |
  | TLS
  v
CDN / Edge
  |
  | Authenticated connection
  v
Gateway
  |
  | mTLS
  v
Origin
  |
  | mTLS or workload identity
  v
Backend
~~~

Points to verify:

- Origin accepts connections only from approved CDNs or gateways.
- If the CDN can connect directly to the origin, the origin verifies CDN identity via an appropriate mechanism.
- The gateway verifies the origin's certificate or identity.
- Each hop has its own trust store, profile, and credential lifecycle.
- Original client metadata is forwarded across the proxy chain via protected mechanisms.
- No secondary hostname or listener bypasses the edge.
- All nodes and deployment regions share identical policies.

If TLS passthrough is used, the gateway may not inspect TLS contents or perform client certificate validation in the usual termination way. The architecture must clarify who performs final verification and how downstream layers obtain verified identities.

## 12. DNS and Hiding the Origin

Using a private hostname for an origin reduces discoverability, yet DNS is not a security boundary. An unpublished hostname can still be discovered through configs, certificates, logs, DNS history, documentation, or traffic observation.

Never rely on "nobody knows the origin address" as access control. Combine:

- No public routes unless required.
- Firewalls allowing only gateway sources.
- Gateway-to-origin mTLS.
- Authentication and authorization at the backend.
- Governance over DNS and alternate endpoints.
- Audits covering IPv4, IPv6, and connected network zones.
- Monitoring for DNS, route, and listener changes.

If an origin requires a public address for operational reasons, enforce cryptographic authentication and policies at the origin itself. Filtering solely by hostname or Host header is insufficient; clients can connect directly by IP or send matching Host headers.

## 13. Separating Management Networks from Business Access Paths

Backend administration typically requires higher privileges than business requests. Do not expose admin ports on the same public path or grant business gateways admin rights merely because they sit in front of the origin.

You can separate:

- Business network for gateways and backends.
- Management network for operators and admin tools.
- Monitoring network for metrics and health collection.
- Backup or recovery network as needed.

Each network needs approved identities, permissions, and flows. Administrative access should require strong authentication, role-based access, logging, and potentially additional approval for sensitive operations.

Never use debug endpoints as fallback paths when the gateway fails. If break-glass access is necessary, the procedure must require an approver, time limit, scope, monitoring, and verified closure.

## 14. Handling Failures and Fallback Modes Without Opening Bypass Paths

When gateways or authentication systems fail, operations teams face pressure to expose backends directly to restore service. Such changes can dismantle security boundaries.

Principles:

- Never automatically open the origin to all sources when the gateway is unavailable.
- Deploy redundant gateways or failover regions enforcing identical authentication requirements.
- Maintain fallback endpoints with equivalent identities and policies.
- If break-glass must be triggered, bound sources, users, duration, and actions.
- Log approvals and every request during the exception window.
- Close exceptions automatically or manually on schedule.
- Re-verify firewalls, routes, and listeners after recovery.

### Fail Closed and Availability

Fail-closed behavior prevents bypassing authentication when policy engines or gateways are unavailable, though it can impact availability. Highly available designs should provide redundant enforcement points rather than dropping controls.

If a policy service is temporarily unreachable, gateways or backends should rely only on cached decisions within assessed bounds. Never switch to accepting arbitrary direct connections.

## 15. Phased Rollout

A reference rollout workflow:

1. **Map flows:** list clients, gateways, origins, backends, listeners, ports, protocols, and admin paths.
2. **Identify TLS termination points:** document which components verify server certificates and client certificates.
3. **Classify data and risk:** determine which resources demand strict controls.
4. **Design permitted flows:** specify source, destination, identity, and permissions per connection.
5. **Narrow network exposure:** move origins into private zones and restrict routes and firewalls.
6. **Issue gateway identities:** use dedicated credentials per environment or scope.
7. **Enable gateway-origin mTLS:** mutually authenticate and verify SAN/EKU/profiles.
8. **Design identity forwarding:** strip untrusted headers and mint secure metadata or assertions.
9. **Enable backend authorization:** check principal, action, resource, and context.
10. **Close secondary listeners:** clean up legacy, debug, admin ports, and unnecessary protocols.
11. **Test direct paths:** probe from diverse network zones and identities to confirm the origin denies access.
12. **Roll out in groups:** monitor errors and expand once valid flows succeed.
13. **Post-deployment reconciliation:** audit firewalls, routes, DNS, listeners, certificates, and policies.
14. **Periodic review:** check infrastructure changes and expired exceptions.

During migration, observation mode can discover existing traffic sources before blocking. However, observation mode must not be mistaken for complete protection. Every out-of-inventory flow needs an owner and resolution decision.

## 16. Monitoring and Audit Evidence

Monitor both blocked connections and permitted connections.

Useful events:

- Client connections to gateway and authentication results.
- Gateway identity when connecting to origin.
- Verified origin server certificate and identifier.
- Forwarded original client principal.
- Assertion or metadata validation outcomes.
- Requests rejected for direct access or missing gateway identity.
- Connections to secondary listeners or unapproved ports.
- Changes to firewalls, routes, DNS, and security policies.
- Break-glass activation and closure.
- Certificate rotation, expiration, and revocation.

Logs must distinguish:
- Whether the direct TLS peer was the gateway or a client.
- Who the original client verified by the gateway was.
- Which principal the backend mapped.
- Which request was allowed or denied.
- Which enforcement point made the decision.

Do not log private keys, passphrases, secret tokens, or full sensitive request payloads. Use appropriate reference IDs, public fingerprints, and correlation IDs for investigation.

### Metrics to Track

- Count of rejected direct connections to origin.
- Count of requests arriving from sources outside allowed flows.
- Gateway-origin mTLS handshake success/failure rates.
- Count of origin nodes with mismatched firewall or trust bundle versions.
- Count of open secondary endpoints outside inventory.
- Time to detect and close a bypass path.
- Count of active break-glass exceptions and remaining lifetimes.

## 17. Example: Protecting an API Behind a Reverse Proxy

An organization provides APIs to partners. A reverse proxy verifies client certificates, maps SANs to principals, and enforces rate limits. The API backend runs in the same deployment environment but initially keeps a public listener open.

### Before Remediation

~~~text
Partner
  | HTTPS + client certificate
  v
Reverse proxy ----> API backend
                         ^
                         |
              Direct access path
              from Internet or other network
~~~

An attacker knowing the backend address can call the listener directly. The backend does not require mTLS and trusts principal headers when present. Direct requests bypass client verification, rate limits, and proxy auditing.

### After Remediation

~~~text
Partner
  |
  | mTLS
  v
Reverse proxy
  - Verify client certificate
  - Map principal
  - Enforce policy and rate limit
  |
  | mTLS with gateway identity
  v
API backend
  - Accept connections only from allowed gateways
  - Verify gateway certificate
  - Verify principal assertion
  - Check resource permissions
~~~

Key changes:

1. The backend no longer accepts direct connections from public networks.
2. Firewalls allow only identified gateways to reach business listeners.
3. The gateway uses a dedicated client certificate to authenticate to the backend.
4. The backend verifies the gateway and accepts assertions issued only by approved sources.
5. The backend independently checks authorization by action, resource, and tenant.
6. Debug and admin listeners are separated from business paths.
7. Tests from the Internet, internal networks, and non-gateway workloads confirm direct paths are denied.

If the reverse proxy is compromised, gateway-origin mTLS still identifies the gateway yet does not stop the gateway from abusing permissions. Therefore, constrain gateway permissions by endpoint and principal, monitor behavior, maintain gateway credential revocation, and validate requests at the backend.

## 18. Anti-Bypass Testing Matrix

Tests must verify both legitimate flows and all unauthorized direct access paths.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Client via valid gateway | Client authenticates properly; gateway-origin mTLS valid | Request processed per policy |
| Client calls origin via public IP | Attempt direct connection from external network | No route or denied by firewall |
| Client calls origin via secondary hostname | Use DNS or legacy hostname | Blocked as direct access |
| Access via IPv6 | Attempt origin's IPv6 address | Blocked under policy equivalent to IPv4 |
| Non-gateway internal workload | Same network zone without gateway identity | Origin rejects handshake or connection |
| Gateway missing client certificate | Connects to origin without credential | Origin denies if mTLS mandatory |
| Gateway certificate wrong SAN/EKU | Presents non-conforming profile cert | Origin denies |
| Gateway certificate expired or revoked | Credential no longer valid | Origin denies |
| Client spoofs principal header | Sends self-declared identity header via gateway | Gateway strips/overwrites; backend rejects fake value |
| Direct backend call with valid-looking header | Bypasses gateway while forging header | Backend rejects due to invalid source and assertion |
| Assertion wrong audience | Token intended for another service | Backend rejects |
| Assertion expired or bad signature | Invalid metadata | Backend rejects |
| Debug or admin port | Probe from business network | Blocked or requires dedicated admin controls |
| Health endpoint | Called from unauthorized source | Reveals minimal data or denied |
| Legacy listener | Probe previous port | Listener absent or blocked |
| Failover gateway | Switch to standby node | Still authenticates and enforces equivalent policy |
| Gateway unavailable | Test fallback paths | Origin never opens to arbitrary sources |
| Break-glass | Activate approved exception | Bounded sources, actions, duration, and audited |
| TLS passthrough | Connection traverses proxy without termination | Final verifying endpoint matches design |
| Multi-hop proxies | Metadata traverses multiple proxies | Backend trusts only verified hops and assertions |
| Backend calls other services | Origin initiates downstream internal connection | Uses separate service identity and authorization |

Run tests from multiple vantage points: external networks, internal networks, partner networks, management networks, and unprivileged workloads. Being blocked from the Internet does not prove the origin cannot be reached from another subnet or route.

## 19. Common Implementation Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Protecting only the gateway, leaving origin public | All gateway controls can be bypassed | Close public paths and restrict network |
| Relying solely on IP allowlists | IPs do not prove workload identity | Pair with mTLS or workload identity |
| Assuming a private subnet suffices | Compromised internal workloads can still connect | Cryptographically authenticate every hop |
| Backend trusts all principal headers | Clients can self-impersonate | Strip incoming headers and validate assertions |
| Gateway uses shared admin credentials | One compromised gateway causes wide impact | Separate credentials per service and environment |
| Gateway-origin encrypts without authenticating gateway | Backend accepts connections from unintended peers | Use mTLS or equivalent peer authentication |
| Skipping origin server verification at gateway | Data can be sent to rogue endpoints | Verify server certificate and identifier |
| Forgetting IPv6 or secondary ports | Bypass via unfiltered listeners | Inventory every interface and protocol |
| Leaving health/debug/admin broadly open | Data leakage or sensitive operations | Isolate networks, authenticate, and apply least privilege |
| Treating secret DNS as security | Origin can still be discovered | Control routes, firewalls, and identities |
| Exposing backend during gateway failures | Creates persistent bypass paths | Deploy controlled redundant gateways |
| Testing only valid paths | Bypasses remain undetected | Include negative tests from multiple network zones |
| Failing to review after infra changes | New routes or listeners reopen old paths | Periodic reconciliation and config audits |

## 20. Design and Operations Checklist

Before placing a gateway/proxy architecture into production, confirm:

1. All gateways, proxies, load balancers, origins, and backends are identified.
2. All listeners, ports, protocols, IPv4, and IPv6 are inventoried.
3. Origins have no direct access paths outside approved scope.
4. Firewalls and routes permit only necessary flows.
5. Private networks are paired with cryptographic authentication, never treated as identity proof.
6. Gateways verify origin server identity.
7. Origins verify gateway identity via mTLS or equivalent.
8. Gateway certificates have dedicated profiles, SAN, EKU, and lifecycles.
9. Client-sent headers are never used as trusted identities.
10. Forwarded metadata or assertions carry proper source, signature, audience, and lifetime.
11. Backends enforce authorization by principal, action, resource, and context.
12. Gateway-to-origin permissions are scoped by service and endpoint.
13. Health, metrics, debug, and admin endpoints are isolated and protected separately.
14. CDNs, multi-hop proxies, and TLS passthrough have clear verification boundaries.
15. Failover paths and break-glass procedures never bypass authentication.
16. Direct connection attempts, new listeners, and route/firewall changes are monitored.
17. Bypass tests run across multiple network zones and identity types.
18. Procedures exist to revoke gateway credentials, close connections, and recover post-incident.
19. Every network exception has an owner and expiration date.
20. Actual configurations are periodically reconciled against approved flows.

## Conclusion

A gateway or proxy is a trustworthy authentication point only when the origin cannot be invoked via an uncontrolled alternate path. Narrow network reachability, authenticate gateways to origins, verify origins from gateways, and protect forwarded client identities. Backends must still enforce authorization by principal, action, and resource, because gateway identity does not replace original client identity.

A robust architecture combines network restrictions, inter-hop mTLS, authenticated assertions or metadata, least privilege, and negative testing from multiple zones. Securing secondary endpoints, IPv6, admin ports, standby proxies, and break-glass procedures ensures direct access paths cannot undermine gateway controls.
