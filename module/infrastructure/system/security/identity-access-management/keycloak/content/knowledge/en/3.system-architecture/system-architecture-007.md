# Trust Boundaries Between Public and Administrative Networks

Keycloak must accept logins from users and applications, yet identity administration functions do not need the same network reachability. Trust boundaries define who may connect to which functions, through which components, and with what credentials. Proper boundary design limits blast radius when a public device, an application, or an account is compromised.

A secure deployment must combine network controls with authentication and authorization inside Keycloak. A private network does not automatically make an admin account trustworthy; conversely, having an admin login screen does not mean all administrative endpoints should be exposed to the Internet.

This lesson focuses on architecture and operations shared across application types, independent of the integrating system's language or framework.

## 1. What Is a Trust Boundary?

A trust boundary is where a request crosses between two zones with different security assumptions. For example, a request from a browser on the Internet entering the organization's reverse proxy crosses a boundary. From the reverse proxy into the Keycloak process is another boundary, because Keycloak may trust certain information supplied by the proxy.

In an identity management system, consider at least the following zones:

| Zone | Typical actors | Data or functions to protect |
| --- | --- | --- |
| Public network | Browsers, mobile apps, external clients | Login, OIDC/SAML protocols, token endpoint |
| Administrative zone | Administrators, authorized operational tools | Admin Console, Admin REST API, realm administration |
| Service zone | Keycloak nodes, proxies, APIs, identified integrations | Inter-component traffic, client authentication |
| Data and cluster zone | Database, cache/cluster communication, secret stores | Identities, session state, keys, and configuration |
| Observability zone | Monitoring systems, load balancers, operators | Health, readiness, metrics, and logs |

These are logical zones. They may be implemented using different networks, ingresses, connection policies, and workload identities. Each zone does not strictly have to be a separate physical network, but you must specify which mechanism enforces the separation.

## 2. Separating the Public Surface from the Administrative Surface

### 2.1. Functions Typically Requiring Public Reachability

Depending on architecture, users and applications may need to access:

- Realm login, logout, and token issuance endpoints.
- OIDC discovery, public keys, and required protocol endpoints.
- SAML endpoints if SAML clients exist.
- Callbacks for identity provider federation and corresponding authentication flows.
- Login UI assets such as pages, stylesheets, and scripts.
- User account features if the organization allows user self-service account management.

These endpoints must still authenticate or validate requests per function. "Public" here means reachable from the network scope being served, not that callers can bypass protocol and policy checks.

The token endpoint typically needs application access and is not an administrative endpoint merely because it issues tokens. Conversely, an access token carrying admin privileges can be used against the Admin REST API. Therefore, network segmentation must work alongside token identity and permission controls.

### 2.2. Administrative Functions Requiring Restriction

The Admin Console and Admin REST API can create, modify, or delete users, clients, roles, authentication flows, and realm configurations. With sufficient privileges, a change can directly impact the security posture of every application trusting that realm.

Administrative paths typically live under `/admin/`, though actual policies must be grounded in the deployed version, context path, and configuration. Do not treat an example string in a lesson as an exhaustive list for every environment.

Two common mistakes are:

- Blocking only the admin UI page while still allowing direct calls to the Admin REST API.
- Blocking an administrative hostname while leaving the same endpoints reachable via the public hostname or backend addresses.

The goal is restricting reachability to administrative functions across every entry path, not merely making paths harder to guess.

## 3. Reference Topology

```mermaid
flowchart TB
    Internet[Users and apps on the Internet]
    Admin[Administrators / Admin automation]
    Access[Admin access gateway: VPN or controlled access mechanism]
    Public[Public ingress: id.example.com]
    Private[Admin ingress: id-admin.internal.example.com]
    KC[Keycloak nodes]
    Data[(Database and data stores)]
    Monitor[Internal monitoring]
    Management[Health / Metrics per config]
    Internet -->|HTTPS and allowed routes| Public
    Admin -->|Authenticated access| Access
    Access -->|HTTPS| Private
    Public -->|Permitted traffic only| KC
    Private -->|Controlled admin traffic| KC
    KC --> Data
    Monitor --> Management
    Management --- KC
```

In this topology, both ingresses may forward to the same Keycloak cluster. Separation is enforced by ingress policies and backend networking. Having two domain names does not create two security zones if both permit every route from the Internet.

Properties to verify:

1. Public ingress serves required login flows while denying administrative routes.
2. Admin ingress is reachable only through authorized access mechanisms.
3. Backends cannot be called directly to bypass both ingresses.
4. Database, cluster communication, and observability endpoints are not exposed on ordinary public routes.
5. Keycloak still enforces administrative authentication and authorization at the application layer after requests pass the network gate.

Other patterns are possible, such as a proxy layer enforcing path-based policies or an identity-aware administrative access layer. Regardless of approach, outcomes must be verified from actual network locations.

## 4. An Admin Hostname Is Not a Firewall

Configuring a separate admin URL helps Keycloak generate UI URLs and administrative routing properly. However, the advertised URL and whether an endpoint actually accepts requests are two different matters.

Do not assume setting an admin hostname automatically stops admin endpoints from working over the public hostname. Apply restrictions at the reverse proxy, load balancer, firewall, or network policy layer, and test actual reachability.

For example, if both of the following requests are forwarded by proxies to administrative functions, the boundary goal has not been met:

```text
https://id-admin.internal.example.com/admin/...
https://id.example.com/admin/...
```

Similarly, hiding DNS so users cannot easily discover the admin name does not stop someone who knows the IP address from sending a request with the matching `Host`. Internal DNS supports routing, not caller authentication.

### 4.1. Context Paths and URL Normalization

Suppose Keycloak is deployed under the `/identity` context path. A rule blocking only `/admin/` at root might fail to block the actual path `/identity/admin/`.

Proxies and applications may also treat repeated slashes, URL encoding, or unusual path forms differently. You do not need to write a custom URL parser if the proxy product provides appropriate mechanisms, but you must test rules against how the proxy normalizes and forwards requests.

Policies should be tested for both allowed paths and paths that must be denied. Overly broad blocking can break logins, callbacks, or UI assets; overly narrow blocking can expose administrative functions.

## 5. Designing an Access Matrix

An access matrix translates an architectural diagram into verifiable policy.

| Source | Target | Intended connectivity | Additional controls |
| --- | --- | --- | --- |
| Internet | Public login ingress | Only needed public functions | HTTPS, rate limiting, protocol validation |
| Internet | Admin Console / Admin REST API | Deny | Edge blocking and no backend bypass paths |
| Authorized admin devices | Admin ingress | Allow via admin access gateway | MFA, device posture, Keycloak permissions |
| Automated admin tools | Needed admin endpoints | Allow from identified identities and network scopes | Dedicated credentials, least privilege, audit logging |
| Public ingress | Appropriate Keycloak HTTP listener | Allow | Restricted connection sources, controlled proxy headers |
| Arbitrary host on internal network | Keycloak backend | Deny by default outside required sources | Network policy and workload identity |
| Keycloak nodes | Database | Allow per deployment config | DB authentication, transport protection, and secret controls |
| Cluster nodes | Cluster communication | Only authorized members | Network segmentation, supported cluster protection |
| Monitoring systems | Observability endpoints | Allow per need | Source restrictions and limited exposed information |
| Internet | Database, cluster, health, internal metrics | Deny | Do not publish ports or public routes |

This matrix states architectural requirements, not configuration syntax for a specific network product. Implementation depends on the deployment environment and supported features.

## 6. Reverse Proxies Are Part of the Trust Chain

When placing Keycloak behind a proxy, the backend may need to know the original scheme, hostname, or client source address. This information typically comes from hostname configuration and forwarded headers supported by the deployment.

If Keycloak trusts headers supplied arbitrarily by callers, an attacker can influence how the system interprets requests. Consequences may affect generated URLs, origin checks, cookies, logs, or IP-based policies.

### 6.1. Principles for Handling Forwarded Headers

- Trust forwarded information only from proxies inside the trust chain.
- Edge proxies must strip, overwrite, or reconstruct relevant headers per policy; never pass untrusted raw values from the Internet straight through.
- Keycloak configuration must match the exact header format the proxy uses.
- Do not allow clients to connect directly to the backend and impersonate a proxy.
- When multiple proxies exist, agree on which proxy adds which information and how the original client address is determined.

Headers such as `Forwarded` or `X-Forwarded-*` are not self-authenticating security proofs. Trust comes from who is allowed to send them to the backend and how the backend is configured to interpret them.

### 6.2. Where Does HTTPS Terminate?

TLS can be terminated at the reverse proxy and continued to Keycloak over a connection protected per internal policy. Alternatively, the proxy-to-backend leg can be re-encrypted.

What must be clarified is which boundaries carry eavesdropping or spoofing risks and which controls protect each hop. Do not use the label "internal network" to assume every workload is trustworthy. When using TLS to the backend, verify certificates and target names properly instead of disabling verification to silence configuration errors.

At the same time, public hostname and scheme configurations must stay consistent so issuers, redirect URIs, and cookies never point to backend addresses or unintended protocols.

## 7. Closing Bypass Paths

An ingress policy is ineffective if callers can bypass it. Commonly overlooked paths include:

- Backend ports exposed directly on host machines.
- An older load balancer still pointing at the same cluster.
- Service addresses or node ports reachable from wider network zones than intended.
- Secondary hostnames, default routes, or wildcard ingresses forwarding all paths to Keycloak.
- IPv6 having different policies than IPv4.
- Staging environments or standby clusters holding sensitive data behind weaker edge controls.
- Port-forwarding tools or operational accounts capable of opening access outside controlled processes.

Do not test only the "canonical" URL from deployment docs. Inventory all addresses, ports, and routes that actually reach the service.

One valuable test originates from a host having only Internet-user privileges, probing known entry points. Another test originates from an ordinary internal workload to confirm it does not implicitly have backend or administrative access.

## 8. Protecting Administrative Identities

Network separation reduces who can reach endpoints. Administrative authentication and authorization determine what those who can reach them are allowed to do.

### 8.1. Accounts and Permissions

Use admin accounts with clear individual ownership and permissions aligned to responsibilities. Do not share a single global admin account across everyone or all automated tasks.

Realm-level administrative permissions should be scoped to actual need. Administering identities for one application does not inherently require platform-wide admin rights. `master`-realm privileges and cross-realm privileges require heightened protection per deployment model.

Separate administrative accounts help keep high privileges out of routine daily sessions. MFA for administration is a critical layer; where supported, prefer phishing-resistant methods appropriate to the organization.

### 8.2. Administrative Devices and Sessions

If the organization manages devices, the admin access gateway can require healthy device posture. Administrative network access must also be revoked when personnel change roles.

Session timeouts, re-authentication requirements, and session termination must balance operations and risk. Allowing long-lived admin sessions on unmanaged devices can erode the benefits of a dedicated access gateway.

An external authenticating proxy must also be compatible with redirects, callbacks, and admin tools. Do not place an extra blocking layer in front and assume all API automation keeps working; test user flows and machine flows separately.

### 8.3. Automated Administration

Tools creating users or updating configurations should have dedicated identities, least privilege, and managed secrets. Never embed administrative credentials in public apps or browser-executed code.

When using admin access tokens, protect them like high-privilege credentials. Placing admin endpoints on a private network does not render a stolen token harmless: an attacker may attempt to use it from a compromised workload within an allowed zone.

Consider both where tokens are obtained and where they are used. Blocking Admin REST API from the Internet does not prevent someone holding admin credentials from interacting with public authentication endpoints if flows and policies permit it.

## 9. Separating Observability and Internal Communication

Health, readiness, and metrics serve operational purposes. They can reveal deployment state, traffic patterns, or dependency details. Exposure scope should be limited to those who need it.

Depending on version and configuration, Keycloak may serve observability endpoints via a separate management interface or port. Verify actual configuration; never assume public application ports and observability ports are always separate or always share identical protections.

Practical principles:

- Load balancers only need access to appropriate health probes, not identity admin privileges.
- Monitoring systems should access only required metrics sources.
- Observability endpoints should not be published to the Internet merely for convenience from personal laptops.
- Cluster and database communication need dedicated policies rather than falling under an "internal allow-all" rule.

If a public status page is needed, publish curated information via an appropriate mechanism instead of exposing raw operational endpoints at the edge.

## 10. Scenario: VPN Exists, Yet Admin API Remains Public

An enterprise places the Admin Console at `id-admin.internal.example.com` and requires administrators to connect via VPN. The application login page remains at `id.example.com`. Both ingresses route to the same Keycloak.

The deployment team concludes administration is protected because the internal domain is unreachable from the Internet. However, the public ingress still forwards all paths to Keycloak. A request to `/admin/realms/...` through the public domain still reaches the Admin REST API.

### 10.1. The Real Problem

The boundary was applied to a domain name, while administrative functions had a second entry path. Requiring an admin token at the API is necessary, yet the network reachability restriction goal was missed.

### 10.2. Remediation Steps

1. Identify the set of public routes needed for active protocols and features.
2. Enforce administrative denial rules on the public ingress, covering both the UI and REST API.
3. Ensure the admin ingress accepts traffic only from authorized access gateways.
4. Restrict backend connectivity so only valid sources can forward requests.
5. Re-test the public hostname, admin hostname, direct IPs, and secondary routes.
6. Re-verify login, logout, broker callbacks, UI assets, and automated integrations.

No application permission changes are needed to fix this routing gap, while full administrative authentication and authorization must remain intact. The two layers solve different parts of the problem.

## 11. Post-Deployment Boundary Verification

Testing from multiple network vantage points confirms diagrams have become real behavior.

| Check | Expected outcome |
| --- | --- |
| Internet user starts registered OIDC flow | Completes login per policy |
| Internet user calls Admin Console routes via public hostname | Blocked by edge policy |
| Internet user calls Admin REST API directly | Cannot reach admin functions across public edge |
| Internet user sends `Host` of admin name to public IP | Cannot bypass access policy |
| Client sends forged forwarded headers | Cannot alter trusted attributes outside policy |
| Host outside allowed zones connects to backend IP and port | Denied |
| Admin enters right gateway without Keycloak privileges | Cannot perform administrative actions |
| Admin has required permissions and appropriate MFA | Performs authorized actions |
| Automated tool with narrow admin permissions | Performs needed tasks and is blocked outside scope |
| Internet host accesses health, metrics, database, or cluster ports | Denied |
| Unrelated internal workload accesses cluster communication | Denied |
| New deployment or scaling additional nodes | New nodes inherit exact boundaries without opening bypasses |

Unusual URL forms and alternate HTTP methods should also be checked when validating proxy rules. The goal is not enumerating infinite variants, but ensuring policies rely on trustworthy routing and normalization mechanisms.

For public-network admin probes, distinguish errors returned by Keycloak from blocks at the edge. A `401` from the Admin REST API may indicate the request reached administrative functions; that is not evidence that the network isolation goal was achieved.

## 12. Monitoring and Maintaining Boundaries

Boundaries can drift when adding hostnames, upgrading ingress, enabling features, or deploying new environments. Store policies alongside deployment configuration and re-verify on relevant changes.

Signals worth monitoring include:

- Requests to administrative paths on the public ingress.
- Attempts to access backends from sources outside policy.
- Unexpected changes to hostnames, redirects, proxy settings, or routes.
- Admin logins from unusual locations, devices, or times.
- Changes to admin privileges, privileged clients, and authentication flows.
- New automation credentials created or used outside expected scope.

Proxy logs and admin event logs should be correlatable by timestamp, actor, and trace identifiers. Never log passwords, OTP codes, authorization codes, or full tokens for troubleshooting.

Maintain a protected and periodically tested emergency access mechanism. If the admin access gateway fails, do not react by opening the entire Admin API to the Internet and forgetting to close it. Emergency procedures must define clear scope, accountability, and revocation steps.

## 13. Design Sign-Off Questions

A boundary design can be validated through concrete answers:

- Which endpoints must serve users and applications from the Internet?
- Where are all entry paths to administrative functions restricted?
- Knowing the backend IP, can a caller bypass ingress?
- Who is allowed to supply forwarded headers that Keycloak trusts?
- How are administrative network access and Keycloak admin permissions revoked?
- Which credentials do automated tools hold, and which realms can they affect?
- Are health, metrics, database, and cluster communications inside their intended zones?
- Which test evidence verifies these boundaries after the most recent deployment?

These answers turn "separating the admin network" into an operable control system: publicly exposing only necessary login functions, allowing administration only via controlled paths, protecting backend communication, and sustaining authentication and authorization across every relevant layer.
