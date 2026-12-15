# Public and Private Networks

## 1. What Are Public Networks and Private Networks?

In system architecture, **public network** typically refers to a broadly reachable network, notably the Internet; **private network** refers to a network space dedicated to an organization, environment, or group of workloads, with controlled routing and access policies. Both terms describe network reachability and topology. They **do not on their own prove that a connecting user, device, or service is trustworthy**.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, understanding the public/private network boundary helps design authentication flows from the Internet to applications, from applications to internal services, and from workloads to databases. Credentials, passwords, MFA, passkeys, certificates, tokens, and sessions must be verified at the proper components; network location is only a supplementary signal in the security model.

Example: a user on the Internet opens `https://app.example.com`. DNS may return the address of a public CDN or load balancer. The edge component forwards requests to a web tier in a private subnet; the web tier calls application services; application services reach databases over a dedicated subnet. Users neither need nor should have direct connections to the database.

An employee connects to a VPN and receives a corporate IP address. That proves the device has a tunnel into the private network under VPN policy, but does not prove the operator is the legitimate account owner, that the device is free of malware, or that the user is authorized to access payroll systems. Applications still must authenticate identity and enforce authorization.

### Two Meanings of “Public/Private” to Distinguish

1. **Network scope:** a public network is broadly connected like the Internet; a private network is an internal or managed restricted network.
2. **IP addresses:** a public IP is globally routable under Internet policies; a private IP belongs to reserved space not normally routed on the public Internet.

A host with a public IP can still be tightly restricted by firewalls. A host with a private IP can still be reached from the Internet through VPNs, peering, bastions, reverse proxies, NAT, or misconfigured routing. Therefore, **IP addresses and network locations are not identities**.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish public/private networks from public/private IP addresses.
- Identify trust boundaries as requests move from the Internet into the system and across internal networks.
- Explain why VPNs, NAT, private subnets, or IP allowlists do not replace authentication and authorization.
- Design network segmentation for web, application, identity services, and databases.
- Protect authentication flows and tokens across reverse proxies, API gateways, and service-to-service calls.
- Identify risks from ingress/egress misconfigurations, DNS, IPv6, proxy headers, and overly broad network access.

## 2. Public/Private IPs Are Neither Identity Nor Access Rights

In IPv4, standard private address ranges are reserved per RFC 1918:

| IPv4 Range | Size | Typical Usage |
|---|---:|---|
| `10.0.0.0/8` | ~16.7 million addresses | Large enterprise private networks |
| `172.16.0.0/12` | ~1.05 million addresses | Enterprise/cloud subnets |
| `192.168.0.0/16` | 65,536 addresses | Home LANs or small offices |

IPv6 defines Unique Local Addresses (ULA) within `fc00::/7`. These addresses are meant for local scope and are not globally routed like public unicast addresses. IPv6 networks also include other address types and behaviors; never assume configuring IPv4 firewall rules alone secures the entire host.

Key implications:

- Two organizations can both use `10.0.0.0/8` internally; connecting them via VPN or peering can cause **overlapping CIDR** routing conflicts.
- Private IPs are not secrets. Anyone on the same LAN, VPN, or VPC can see or reach that address if routing and firewalls permit.
- Public IPs do not imply every port is open. Firewalls, security groups, and service policies govern accepted traffic.
- NAT mainly translates addresses/ports. NAT does not replace firewalls, caller authentication, or authorization.

The crucial questions go beyond “which host has a private IP?”:

- Who is permitted to open connections to each service?
- Which component authenticates the user?
- Which component validates tokens and workload identity?
- Is identity data propagated securely across boundaries?
- Does the target service enforce permissions on actions and resources?

## 3. Where Do Trust Boundaries Lie?

A **trust boundary** is where data, requests, or control cross between zones with different trust policies. Subnets can serve as practical deployment boundaries, yet real security boundaries depend on identities, routing, firewalls, workloads, permissions, and transmitted data.

Common boundaries:

1. **Internet → public edge:** untrusted client requests hit a CDN, WAF, load balancer, or reverse proxy.
2. **Public edge → private application:** the proxy forwards requests to the app; trusted proxies, allowed headers, and request protections must be defined.
3. **User-facing application → internal API:** the app calls other services using workload identity and propagates user context through designed mechanisms.
4. **Application → database/secrets:** services access data or secrets with least privilege, dedicated auth, and restricted paths.
5. **Corporate/VPN → production:** user or admin devices enter production; user, device, and action must be verified.
6. **Cloud network → external provider:** data and tokens leave for external systems; egress limits and partner verification are required.

```mermaid
flowchart LR
    I["Internet / untrusted client"] --> E["Public edge: CDN, WAF, load balancer"]
    E --> W["Web/API ingress"]
    subgraph Private["Private application network"]
        W --> A["Application service"]
        A --> S["Internal service"]
        S --> D[("Database / data store")]
        A --> V["Identity / token validation"]
    end
    O["Admin via VPN or access gateway"] --> M["Management plane"]
    M --> A
    A --> X["External provider via egress policy"]
```

This diagram illustrates zones; real deployments may add API gateways, service meshes, private endpoints, or multiple VPCs/VNets. Every arrow is a flow needing a defined caller, destination, protocol, authentication, authorization, and network policy.

### A Boundary Need Not Match a Subnet

Two services inside the same subnet can still have different trust levels: a workload handling public data and a workload managing signing keys should never implicitly be permitted to call one another. Conversely, two workloads in separate VPCs can communicate safely over private links when identity, network policy, and application checks are engineered correctly.

Model trust boundaries by **flows and privileges**, not merely by coloring IP regions.

## 4. Public Networks: Securing Internet-Facing Entry Points

A public endpoint can receive requests from anywhere on the Internet. That does not mean it may process requests unconditionally. Login, registration, password reset, SSO callbacks, and public APIs require defense in depth.

### 4.1. Securing Connections and Endpoints

- Use HTTPS/TLS for all flows carrying credentials, tokens, cookies, or personal data. Configure certificates, TLS versions, and HTTP redirects properly.
- Restrict exposed ports and protocols; expose only services that genuinely require external reachability.
- Place reverse proxies, load balancers, or WAFs at the edge as needed; configure forwarding strictly to permitted backends.
- Apply rate limiting, bot defenses, and abuse controls on login, OTP, password reset, registration, and sensitive endpoints.
- Avoid leaking account existence via messages or timing; never write passwords, OTPs, access tokens, or session cookies to logs.
- Enforce CORS, redirect URIs, callback URLs, and host validation against explicit allowlists; avoid arbitrary wildcards in auth flows.

### 4.2. Public Login Still Requires Appropriate Strong Auth

When a login endpoint faces the Internet, a firewall cannot know whether the sender owns the account. Applications must verify credentials with sound protocols:

- Verify passwords via secure password verifiers; enforce attempt limits and credential-stuffing detection.
- Bind MFA to the right session and flow; remember OTPs can be phished in real time.
- Passkey/WebAuthn must validate challenge, origin, and RP ID; TLS alone does not replace these checks.
- Reset and recovery flows need commensurate protection so they do not become a weaker bypass than primary login.

### 4.3. Public Edge Should Not Hold All Application Secrets

A CDN, WAF, or reverse proxy can observe headers, cookies, or tokens if TLS terminates there. Understand which component decrypts TLS, who can configure it or read logs, how secrets are protected, and how the proxy-to-backend link is secured. If end-to-end encryption across tiers is required, design proxy-to-backend TLS/mTLS accordingly.

Never place private keys, client secrets, or database credentials in unprotected proxy configs. Manage secrets via secret managers with least privilege and rotation/revocation capability.

## 5. Private Networks: Shrink Attack Surface, Never Skip Auth

Private networks help limit workload routability, separate environments, and constrain access paths. Yet internal networks can still harbor compromised devices, hijacked accounts, misconfigured workloads, and over-privileged users.

### VPN Does Not Mean “Everything Is Authenticated”

A VPN creates an authenticated/encrypted tunnel into a private network per VPN policy. Once connected, however:

- The endpoint machine may already be infected with malware.
- Login sessions may be stolen.
- The user may lack permission for the target system.
- Broad network access can enable scanning or lateral movement.

VPNs should pair with user identity, MFA, device posture checks where required, network segmentation, minimal routes, and per-application authorization. Never treat a VPN IP range as sole proof for granting admin access.

### Private Services Still Need Service-to-Service Auth

Suppose `order-service` calls `payment-service` in the same VPC. Relying solely on a private source IP allows any reachable or compromised workload in that zone to impersonate the caller.

A stronger design:

- Assign a distinct identity to each workload/service.
- Authenticate services via mTLS, workload identity, or appropriate tokens.
- Scope token audience, scopes, and lifetimes.
- Verify caller identity and authorization at the target service.
- Never share one static API key across multiple services.
- Rotate and revoke credentials when workloads are compromised or changed.

### Zero Trust Is an Approach, Not a VPN Appliance

Zero Trust discourages granting trust based solely on network location. Every request is evaluated by identity, device, state, resource, action, and policy context. That does not mean prompting for passwords on every request; verified tokens/sessions with bounded lifetimes, audiences, and bindings can be used.

The core idea is that **every access requires verifiable trust grounds**, with permissions scoped to purpose.

## 6. Network Segmentation: Public Edge, Application, and Data

A common deployment pattern divides workloads into zones:

| Zone | Example Components | Allowed Ingress | Allowed Egress |
|---|---|---|---|
| Public edge / DMZ | CDN origin, reverse proxy, load balancer, WAF | Internet to required public ports | Only to designated web/API ingress or backends |
| Application | Web backend, APIs, business services | Only from permitted edge, gateway, or services | To services, identity providers, databases, and providers per policy |
| Data | Databases, caches, internal object storage | Only from authorized workloads | Only designated replication/backup/monitoring flows |
| Management | Bastion, admin gateway, CI/CD control plane | Authenticated, authorized admins/automation | Only required management endpoints |
| Shared identity | IdP, token service, secret manager | Permitted clients or workloads | Key stores, audit sinks, and required dependencies |

```mermaid
flowchart TD
    Internet["Internet"] -->|HTTPS 443| Edge["Public edge / DMZ"]
    Edge -->|Permitted routes only| App["Private application subnet"]
    App -->|DB port, service identity| DB[("Private data subnet")]
    Admin["Admin via access gateway"] -->|MFA + compliant device| Mgmt["Management subnet"]
    Mgmt -->|Scoped admin privileges| App
    App -->|Egress allowlist| External["External APIs"]
```

Segmentation can be enforced via subnets, route tables, firewalls, security groups, network ACLs, Kubernetes `NetworkPolicy`, or service meshes. Each mechanism has different evaluation scopes and precedence; verify how the platform evaluates allow/deny rules.

### Default Principles

- Expose only strictly necessary ports publicly.
- Backends must not receive direct Internet traffic without an explicit requirement.
- Databases should have no public endpoint unless unavoidable; if forced, enforce strict controls and separate review.
- Applications may reach only their required databases, caches, secrets, and providers.
- Separate the management plane from regular user traffic.
- Restrict both **ingress** (inbound) and **egress** (outbound); egress controls mitigate data exfiltration and unwanted outbound calls.
- Default-deny where platform and operations support it, opening specific flows explicitly.

### Illustrative Kubernetes Policy Example

Below is an illustration: the `orders` workload accepts traffic only from `gateway` on port `8080`. Egress rules to the database require separate policy rules. Labels, namespaces, ports, and CNI support must match the real cluster; `NetworkPolicy` takes effect only when enforced by the CNI plugin.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-ingress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: edge
          podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

`NetworkPolicy` governs network flows at the workload level; it **does not authenticate end users**, validate JWTs, or decide who may read an order. Applications still require dedicated authentication and authorization layers.

## 7. Reverse Proxies, Load Balancers, and Forwarded Headers

In common deployments, TLS terminates at a load balancer or reverse proxy. Backends receive proxied requests that may carry headers like:

- `X-Forwarded-For`: client address across the proxy chain.
- `X-Forwarded-Proto`: external protocol used by the client.
- `X-Forwarded-Host`: host requested by the client.
- `Forwarded`: standardized proxy header per RFC 7239.

These headers **can be forged by clients** unless the proxy strips or overwrites them. Backends must trust values only from configured trusted proxies, defining hop counts and chain parsing explicitly. Never blindly use `X-Forwarded-For` as identity proof or an authorization factor.

Bug example: a backend permits an admin endpoint if `X-Forwarded-For` falls inside `10.0.0.0/8`. An attacker sends an Internet request with `X-Forwarded-For: 10.1.2.3`. If the backend trusts headers from any source, the internal-IP check is bypassed.

Remediation:

1. Accept backend traffic only from permitted proxies/gateways at the network layer.
2. Have proxies strip client-provided forwarding headers and generate fresh ones per config.
3. Configure an explicit trusted proxy list in the backend—never trust all proxies or all private IPs.
4. Base admin access on verified identity, MFA/assurance, and authorization; treat IP only as a supplementary policy constraint.

Also guard `Host`/`:authority`, redirects, cookie domains/paths, and callback URLs to prevent host-header injection or token redirection to untrusted hosts.

## 8. DNS, NAT, and Private Endpoints: Common Misconceptions

### Internal DNS Is Not Authentication

Split-horizon DNS can return different addresses depending on internal vs. external clients. Private DNS aids service discovery, yet an attacker can still reach the service over another route if routing/firewalls allow. An internal domain name does not prove the caller is a valid workload.

Applications must validate TLS certificates and expected service identities. Never disable certificate checks simply because “it is an internal domain.”

### NAT Does Not Replace a Firewall

NAT allows multiple hosts to share a public IP or translates addresses across zones. Still, never assume “no direct public IP means unreachable.” Port forwarding, load balancers, proxies, tunnels, or routes can expose inbound paths. Inspect actual firewall/security group rules and active listeners.

### Private Endpoints Need Verification on Both Sides

Private endpoints/private links connect cloud services over private networks. That reduces public exposure yet still requires:

- Verifying exact hostnames and certificates.
- Authenticating workload or user identities.
- Scoping resources, grants, and permissions.
- Governing DNS, routing, endpoint policies, and endpoint creation rights.
- Monitoring configuration drift to prevent accidental public re-exposure.

### Do Not Forget IPv6

A service may remain publicly exposed over IPv6 even when IPv4 firewalls block it. Audit listeners, DNS `AAAA` records, security groups, network ACLs, and policies for both address families. Never assume hosts are IPv4-only.

## 9. Connecting Network Boundaries to Authentication and Authorization

As a request crosses multiple zones, trust context must stay intact:

1. User authenticates with the IdP or app using suitable credentials.
2. IdP/verifier issues an authentication result or session per protocol.
3. API gateway/backend verifies token/session: signature or introspection per token type, issuer, audience, lifetime, and policy-required claims.
4. If the backend calls another service, it authenticates its **workload identity**; if acting for a user, it propagates context through a designed mechanism with appropriate audience and scope.
5. Target service enforces action and resource permissions prior to execution.

Never forward a single broad-privilege bearer token across all services. A token meant for API A must not implicitly work at API B. Use specific audiences, minimal scopes, token exchange, or proper delegation where needed.

### User Identity and Workload Identity Differ

When `web-app` calls `orders-api`, at least two questions arise:

- **Which workload is calling?** Verifiable via mTLS or workload identity.
- **Which end user is represented and what permissions do they hold?** Passed via verified user token or delegation token.

Never mistake `web-app`'s mTLS certificate for proof that a user logged in. A workload certificate authenticates the transport peer under PKI policy; user permissions must be checked independently.

### Example Trust Chain

```mermaid
sequenceDiagram
    participant C as Browser
    participant I as Identity Provider
    participant G as API Gateway
    participant O as Orders API
    participant D as Database
    C->>I: Login with passkey/MFA
    I-->>C: Auth result / token
    C->>G: Request + access token
    G->>G: Verify issuer, audience, signature, expiry
    G->>O: Forward request over private network
    O->>O: Authenticate caller + authorize per order
    O->>D: Query using service identity
    D-->>O: Permitted data
    O-->>C: Response
```

This is a conceptual diagram; tokens may be validated at the gateway, the API, or both depending on deployment. Wherever validation happens, the executing service must have trustworthy grounds to enforce policy rather than relying on client-asserted headers.

## 10. Common Misconfigurations

| Misconfiguration | Why It Is Dangerous | Remediation |
|---|---|---|
| “Private IPs are trusted” | Compromised internal workloads can spoof callers | Workload auth, authorization, segmentation, and monitoring |
| Entire VPN reaches every subnet | One compromised endpoint enables lateral movement | Group segmentation, minimal routes, device posture, and app-level permissions |
| Database exposed publicly for convenience | Expands scanning and direct-attack surface | Private endpoints, bastion/admin paths, strict allowlists, and DB auth |
| NAT treated as a firewall | Port forwarding or proxies can still expose paths | Audit real firewalls, security groups, listeners, and routes |
| Backend trusts `X-Forwarded-For` from anyone | Clients can spoof internal IPs to bypass checks | Trust only specific proxies; strip/overwrite at proxy; never use IP as identity |
| Internal services skip tokens/mTLS | One compromised workload can call all internal services | Workload identity, mTLS/audience-scoped tokens, and authorization |
| Public callback/redirect URI uses wildcards | Tokens/codes can leak to unintended destinations | Exact redirect URI registration, state/nonce checks, host validation |
| Only IPv4 firewall rules configured | Endpoints can remain open over IPv6 | Audit and enforce policies across both IPv4 and IPv6 |
| Unrestricted outbound egress | Workloads can exfiltrate data or call unwanted C2/providers | Egress policies, appropriate DNS/HTTP controls, and monitoring |
| Relying on internal DNS alone | DNS can be spoofed or internal names reached via alternate routes | TLS certificate validation, service identity, and network policy |
| Private network shares one static secret | Leaking one secret exposes multiple services | Dedicated secrets, least privilege, rotation/revocation, and auditing |

Another notable flaw is **SSRF (Server-Side Request Forgery)**: a public app is tricked into sending server-side requests to private addresses or metadata endpoints. Network segmentation and egress filtering reduce blast radius; applications must also validate/allowlist destinations, block internal ranges and metadata services per architecture, and avoid trusting user-supplied URLs. Ingress firewalls alone cannot stop SSRF because the request originates from inside.

## 11. Workflow for Designing and Reviewing Public/Private Networks

When designing a new system or reviewing an existing one, follow this sequence:

1. **Inventory components and data:** browsers, IdP, edge, APIs, workers, databases, secret stores, admin plane, external providers.
2. **Map request flows:** who initiates, which proxies/gateways are traversed, protocols and ports, and final destination.
3. **Mark trust boundaries:** Internet, edge, private app, data, management, partner networks; mark TLS termination and token verification points.
4. **Identify callers:** users, workloads, admins, or providers; specify which credentials/tokens prove identity.
5. **Write ingress/egress policies:** source, destination, port, protocol, business justification, owner, and periodic review cadence.
6. **Define authorization:** which actions callers may perform on which resources; IP never replaces this decision.
7. **Review recovery and admin paths:** VPN, bastion, CI/CD, secret rotation, MFA reset, break-glass, and support operations.
8. **Test from multiple network zones:** Internet, public subnets, private subnets, VPN, IPv6, peer workloads, and admin hosts.
9. **Monitor:** log denied connections, firewall/route changes, token validation failures, anomalous access, and admin actions.

### Example Flow Matrix

| Source | Destination | Permitted | Additional Controls |
|---|---|---|---|
| Internet | Public edge | HTTPS to published hostnames/ports | TLS, WAF/rate limits, request validation |
| Internet | Database | Denied | Do not expose DB listener publicly |
| Public edge | Web/API ingress | Required flows and ports only | Trust only edge proxies; internal TLS if required |
| Web/API | Internal service | Required endpoints only | Workload identity/mTLS/token, authorization |
| Application | Database | DB port from authorized workloads only | Dedicated DB identity, minimal roles/schemas |
| Admin device | Management gateway | Authenticated admin path | Phishing-resistant MFA, compliant device, auditing |
| Application | External provider | Necessary business domains/targets only | Egress policy, TLS, partner verification |

Do not copy this matrix verbatim into production without matching your actual architecture. Every flow needs an owner, purpose, authentication method, and authorization check.

## 12. Case Study Exercise

A company deploys an HR application in the cloud:

- `hr.example.com` is a public endpoint behind a load balancer.
- Web backend and APIs sit in private subnets.
- The database sits in a private subnet accepting connections only from the backend.
- Employees use a VPN to access the admin dashboard.
- The API backend calls `payroll-service` over the private network.

An engineer proposes:

1. Allow all requests from the VPN CIDR to reach admin endpoints without MFA.
2. `payroll-service` only needs to check for a private source IP because only the internal backend calls it.
3. The backend trusts `X-Forwarded-For` to identify internal users.
4. The database can be exposed publicly temporarily because it has a strong password.

Analysis:

- Proposal 1 confuses VPN connectivity with identity and authorization. Require user authentication, risk-appropriate MFA/assurance, device checks if applicable, and authorization for every admin action.
- Proposal 2 omits workload identity. Authenticate the backend via mTLS/workload identity or proper tokens, checking audience/scope and permissions at `payroll-service`.
- Proposal 3 trusts spoofable header data. Trust only identified proxies configured to overwrite headers; identify users via verified sessions/tokens.
- Proposal 4 expands attack surface and cannot be justified by a strong password alone. Keep the DB in a private network, expose only constrained admin paths, use dedicated DB auth, and audit access.

Redraw the flow diagram and label every boundary: who can connect, who authenticates, which tokens/credentials are used, who enforces permissions, and which logs are collected.

## 13. Checklist

- [ ] Distinguish public/private networks from public/private IP addresses.
- [ ] Never treat private IPs, VPNs, NAT, or internal DNS as proof of identity.
- [ ] Expose only strictly necessary endpoints and ports.
- [ ] Protect every flow carrying credentials, tokens, cookies, and sensitive data with TLS.
- [ ] Protect login, MFA, reset, and recovery endpoints against abuse.
- [ ] Backends trust only configured proxies; proxies overwrite forwarding headers.
- [ ] Separate public edge, application, data, and management planes as needed.
- [ ] Restrict ingress and egress; assign an owner and justification to every flow.
- [ ] Service-to-service uses workload identity/mTLS/tokens and independent authorization.
- [ ] Tokens carry issuer, audience, scope, lifetime, and are verified by expected type.
- [ ] Audit both IPv4 and IPv6, routing, NAT, DNS, private endpoints, and listeners.
- [ ] Mitigate SSRF, lateral movement, and data exfiltration.
- [ ] Test from multiple network zones and monitor policy changes.

## 14. Summary

Public and private networks describe **reachability scope**, whereas trust boundaries describe where flows cross between zones with different trust policies. Private subnets, VPNs, NAT, or IP allowlists shrink the attack surface, but they do not prove who a user is, which workload is calling, or whether an action is permitted.

Secure authentication architecture combines **network segmentation, TLS, user identity, workload identity, verified tokens/sessions, service-level authorization, and monitoring**. As requests travel from the Internet into the public edge and on to private applications and data, every boundary must enforce clear policies over connectivity, authentication, authorization, and data propagation. That prevents “the internal network” from turning into an implicit trust zone.
