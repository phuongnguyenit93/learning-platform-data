# Relying on IP Instead of Identity — A Mistake in Modern Network Security

A company allows `10.20.0.0/16` to access its database because "that is the application team's network." Several months later, that subnet also holds CI machines, Kubernetes Pods, test hosts, and a compromised workstation. The firewall still allows the entire range to TCP/5432, even though only the `orders-api` service has a business need. When anomalous access occurs, logs record only the NAT gateway's source IP; investigators cannot tell **which workload** opened the connection.

In another example, an enterprise mandates "only the office IP can access the admin portal." Remote employees must traverse a VPN with a shared egress address; a stolen account using the same VPN exit IP also passes through the firewall. Simultaneously, a legitimate employee switches Wi-Fi networks and gets denied despite passing MFA successfully. **IP-based rules can be both too broad and block the wrong people.**

The core mistake is **treating a routing address as proof of identity or access rights**. IP addresses are useful for packet forwarding, network segmentation, anomaly detection, and pre-authentication controls; however, an IP **does not prove who is using the device, which application opened the connection, whether the account is authorized, or what the request is allowed to do**.

Within the **Common Mistakes** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson helps design defense-in-depth: keeping firewalls/ACLs, VPNs, network segmentation, DNS protection, IDS/IPS, cloud networking, and logging, while adding **verified user/device/workload identity, per-resource authorization, least-privilege policies, and continuous monitoring**.

> **Key Principle:** **IP answers "where traffic came from / is going at an observation point"; verified identity helps answer "which principal"; authorization answers "what that principal is allowed to do to which resource, under what conditions."** These three questions complement one another and cannot substitute for each other.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why **IP is not identity**, while remaining an important component of security telemetry and network enforcement.
2. Distinguish **network address, hostname, user identity, device identity, workload identity, service account, tenant, role, resource identity**, and **request context**.
3. Analyze risks introduced by **NAT/CGNAT, VPNs, proxies, load balancers, DHCP, IPv6, dual-stack, cloud IP reassignment, containers, Kubernetes, and CDNs** to IP allowlisting.
4. Understand trust boundaries of **TLS/mTLS, certificates/SANs, SPIFFE/SVID, OIDC/OAuth tokens, MFA, 802.1X/NAC, and device posture**.
5. Design **least-privilege policies** around subject, resource, action, and context instead of inferring privileges from subnet membership.
6. Explain how to coordinate **L3/L4 firewalls, microsegmentation, workload identity, identity-aware proxies/Zero Trust Network Access, and application authorization**.
7. Identify cases where **`X-Forwarded-For`, HTTP `Host`, TLS SNI, DNS names, and source IPs** must not be treated as verified identities.
8. Plan phased **migrations** from broad IP allowlists to identity-aware access with safe fallbacks and rollback.
9. Build an **audit/correlation chain** from principal → device/workload → session → flow → resource/action to investigate accurately behind NAT and proxies.
10. Apply threat models, positive/negative test matrices, runbooks, and checklists across on-premises, cloud, and Kubernetes environments.

## 2. Network Addresses, Identities, and Permissions Are Three Separate Layers

### 2.1. Questions the System Must Answer

| Question | Appropriate Data/Controls | What Is Insufficient |
|---|---|---|
| Where do packets go? | IP, route, FIB, NAT, zone, VPN tunnel | Email/user ID cannot help routers forward packets without addresses |
| From which point did the connection arrive? | Source IP:port, interface, VRF, NAT mappings, flow logs | One IP behind NAT does not uniquely identify a client |
| Who is logging in? | IdP authentication, session, MFA, principal, token validation | Office IP or VPN exit IP |
| Which device? | Managed device identity, certificate, enrollment, posture signal | LAN IP, self-reported hostname, MAC on untrusted networks |
| Which workload? | Workload identity certificate/SVID, service account, cloud workload principal | Pod IP can change or share egress |
| What is permitted? | Authorization policy by resource/action/tenant/attributes | Successful TLS handshake, shared subnet |
| Is it safe to grant access now? | Risk signals, session freshness, revocation, policy checks | Merely "logged in earlier" |
| Who executed the action? | App audit, principal/session/request ID linked to flow/process | Firewall IP log or ASN alone |

**Identity** is not an arbitrary username sent by a client. Security-grade identity requires **cryptographic/trusted verification, an authoritative issuer, lifecycle controls, and sufficient context for authorization**.

### 2.2. Diagram from Network Locator to Action

~~~mermaid
flowchart LR
    U["User / Workload"] --> A["Authentication: IdP / mTLS / attestation"]
    A --> P["Verified principal + attributes"]
    P --> Z["Authorization: resource, action, context"]
    Z --> R["Application / Database"]
    U --> N["IP / routing / NAT / firewall path"]
    N --> R
    T["Telemetry: identity + flow + decision + request"] -.-> A
    T -.-> Z
    T -.-> N
~~~

The live data path still requires networking, yet **packets reaching the right IP** and **a request being authorized** are two distinct control steps. A firewall can block early before authentication; an application still must check permissions once the network path opens.

### 2.3. Identity Is Not a Single Field

Enterprise environments typically distinguish at least:

- **Human identity:** IdP-managed user account; subject, groups, entitlements.
- **Device identity:** enrolled device holding an appropriate credential/certificate and management state.
- **Workload identity:** service/container/VM authenticated via SPIFFE, cloud IAM, service account, or PKI.
- **Service/resource identity:** API, database, queue, or server whose identity is verified by the client.
- **Application/tenant identity:** rights scoped to a tenant, project, customer, or organization.
- **Session/request identity:** current authentication context bound to a specific request, not merely network origin.

A valid user on a **non-compliant device** can be denied access to sensitive data. A valid workload using mTLS can still be denied a data-deletion action due to lacking application-layer authorization.

## 3. Why Do "Allow IP X" Rules Easily Mislead?

### 3.1. An IP Is a Locator/Context with a Lifecycle

An IP address can be:

- Reassigned by DHCP to another device after lease expiration.
- A private IP overlapping across two independent VPCs/VNets or VRFs.
- A public egress NAT shared by thousands of users, servers, or Pods.
- A proxy, ZTNA gateway, CDN edge, or load balancer rather than the origin.
- Changed during cloud scaling, failover, rolling deployments, or pod rescheduling.
- Present in parallel IPv4/IPv6 stacks; IPv6 privacy addresses rotate periodically.
- Reclaimed by a cloud provider and allocated to another tenant after release.
- Spoofed in certain packet/UDP contexts or via untrusted client-supplied headers.

Therefore, an IP must be bound to **timestamp, observation vantage, network zone/VRF, NAT translation, and owner**; even with all of those, an IP still does not verify user permissions.

### 3.2. One IP Representing Many Principals (Many-to-One)

~~~mermaid
flowchart LR
    A["Developer laptop"] --> NAT["VPN / NAT gateway"]
    B["Compromised endpoint"] --> NAT
    C["CI runner"] --> NAT
    NAT -->|"Public source 203.0.113.50"| FW["Destination firewall: IP allowlist"]
    FW --> API["Internal API"]
~~~

If the firewall checks only `source IP = 203.0.113.50`, all three sources are treated identically. Untrusted accounts and endpoints can exit through the same gateway.

**Connection volume from a NAT IP does not prove a single user**, and a destination IP allowlist does not prove MFA/device posture was checked.

### 3.3. One Principal Having Many IPs (One-to-Many)

An employee moving from the office to home Wi-Fi to cellular data cycles through multiple source IPs. A Kubernetes workload rescheduling receives a new Pod IP, and outbound connections SNAT behind a Node IP or NAT gateway IP.

When access is tightly coupled to IPs, organizations commonly commit two opposite mistakes:

1. **Over-widening allowlists** to "avoid constant updates"—increasing blast radius.
2. **Blocking valid workloads/users** when addresses change—hurting availability and driving risky exceptions.

### 3.4. Same Destination IP Does Not Mean Same Application

One CDN/load balancer IP can serve many domains and tenants, routing virtual hosts by TLS SNI, HTTP `Host`, or routing rules. Allowlisting that IP **does not distinguish tenants** and can expose unintended endpoints.

Conversely, one application hostname can resolve to multiple A/AAAA records, CNAME chains, anycast edges, and private endpoints. **A single IP lookup is neither reliable service identity nor a permanent record.**

### 3.5. IP Spoofing Has Limits—Do Not Overstate It

In standard TCP connections over the Internet, blind one-way source-IP spoofing is usually **insufficient** to complete the handshake and receive replies unless the attacker controls the routing path. However:

- Connectionless protocols like UDP can suffer source spoofing if the network fails to filter it.
- An actor on the same network segment or controlling routing paths may spoof or poison traffic depending on conditions.
- Proxy headers such as `X-Forwarded-For` can be forged by clients if the gateway fails to sanitize them.
- Compromised VPN accounts/endpoints use a **real permitted IP**, needing no IP spoofing.

**The big mistake is not solely IP spoofing**, but treating an observed network address as cryptographic proof of identity and authorization.

## 4. Four Control Layers That Must Work Together

| Layer | Controls | Value | Limitations |
|---|---|---|---|
| **Network isolation** | VLANs/VRFs, routing, firewalls, security groups, NetworkPolicy | Shrinks reachable surface and blocks early | Usually lacks user/resource identity |
| **Connection/device auth** | VPN/ZTNA, 802.1X/EAP-TLS, device certificates/posture | Authenticates endpoints/devices per policy | Does not grant granular per-API/object rights |
| **Workload/server auth** | TLS/mTLS, SPIFFE/SVID, cloud workload identity | Authenticates peers/services when verified properly | Does not prove a workload is uncompromised |
| **Application authorization** | IAM roles, scopes, RBAC/ABAC/ReBAC, tenant isolation | Enforces per-action/resource decisions | Does not replace network DoS controls or routing |

These are **complementary layers**, not a contest between "IP or identity."

### 4.1. Control Model for an API

~~~text
1. Router/FW:
   Permits traffic toward approved gateway/service;
   blocks obvious lateral paths.

2. TLS endpoint:
   Verifies certificate/hostname/server identity
   and peer workload identity if mTLS is used.

3. Application gateway:
   Validates token/session, issuer, audience, lifetime, scopes.

4. API/DB:
   Enforces authorization per operation, tenant, and object.

5. Monitoring:
   Joins principal/session/request IDs with flow/NAT context.
~~~

If step 1 permits the connection, **steps 3–4 can still deny**. If steps 3–4 permit while Internet traffic bypassed a mandatory firewall, the architecture may still violate defense-in-depth requirements.

## 5. Examples Learners Frequently Misunderstand

### 5.1. "Office IPs Are Trusted"

An office IP describes only a **network exit point**. Malware-infected laptops or guest devices on misconfigured Wi-Fi may share the exit range if segmentation is weak. Administrative privileges require **human identity, MFA, device trust, per-resource authorization, and audit**.

### 5.2. "Joining the VPN Means Permission for Everything"

A VPN creates an encrypted network/identity tunnel per product capability, yet **VPN connectivity is not application authorization**. Never grant full subnet reachability to all VPN users when they need only a few apps. Use per-resource ZTNA/identity-aware access or verified role/asset ACLs.

### 5.3. "A Server's IP Equals the Service's Identity"

One VM can host multiple services; Pod IPs change; a compromised process can send requests through the valid host's network stack. Require **workload identity credentials and API/service-level authorization**, plus process/host integrity monitoring.

### 5.4. "DNS Hostnames Are More Trustworthy Than IPs, So They're Enough"

Hostnames provide logical naming, yet **DNS answers, HTTP `Host`, and TLS SNI are routing hints or client-supplied metadata**, not proof the remote server holds the private key or the caller is authorized. HTTPS requires **hostname validation and certificate chains**, while APIs require application authorization.

### 5.5. "Having mTLS Means the App Is Completely Safe"

mTLS lets two peers verify identities under a trust model, yet **does not stop a valid workload from being compromised**, replace resource-level access control, or authenticate end users across every proxy setup. Each identity needs **scoped permissions**, revocation/rotation, and auditing.

### 5.6. "IP Allowlists Are Easier Than Managing Identities"

In tiny systems, IP allowlists look simple initially. With cloud autoscaling, NAT, remote users, and multiple tenants, exception overhead, stale rules, and audit costs quickly mount. Well-designed systems balance **identity-aware policy** with **operational simplicity, availability, and verifiability**, without turning an IdP into an unrecoverable single point of failure.

## 6. Which Identities Must Be Verified Where?

An architecture often involves multiple principals simultaneously:

~~~mermaid
flowchart LR
    HUMAN["Alice: human principal"] --> DEV["Managed laptop: device identity"]
    DEV --> GW["ZTNA / reverse proxy"]
    GW --> SVC["orders-api: workload principal"]
    SVC --> DB["orders-db: resource/server identity"]
    IDP["IdP: authentication / attributes"] -.-> HUMAN
    NAC["NAC/posture provider"] -.-> DEV
    PKI["Workload CA / SPIFFE trust"] -.-> SVC
    AUTH["Authorization policies"] -.-> GW
    AUTH -.-> SVC
    AUTH -.-> DB
~~~

Alice's login, laptop management posture, `orders-api`'s credential, and the DB server's identity are **separate pieces of evidence**. They combine into multi-condition policies and should never be collapsed into a bare username string or IP.

### 6.1. Human Identity

Humans authenticate via SSO/IdP using passwords, passkeys, MFA, or organization-approved methods. Controls must check:

- Stable principal ID with **issuer/namespace**, avoiding username collisions.
- Session age, MFA assurance, and device/risk context as required by policy.
- Group/role membership from an **authoritative source** with timely refresh.
- Disabled accounts, recently revoked roles, and lingering sessions.
- Permissions on the exact application/resource—not merely "VPN access."

MFA lowers risks of many credential-theft attacks, yet **does not guarantee the active session isn't hijacked** or the endpoint isn't compromised.

### 6.2. Device Identity

Device identity relies on enrollment, protected keys/certificates, MDM/endpoint management, or attestation mechanisms. However:

- Holding a certificate **does not prove posture is currently compliant**.
- Posture checks may verify disk encryption, OS patches, EDR health, and policy state.
- Client-supplied values like hostname, MAC, or HTTP `User-Agent` **are insufficient** without a trust mechanism.
- A managed device does not automatically grant permissions to every user logged into it.

Device identity strengthens sensitive access decisions, rather than replacing user identity.

### 6.3. Workload Identity

Workload identity answers **which app/service is calling**, implemented via:

- **X.509 mTLS certificates** with PKI-issued URI SAN/service identity.
- **SPIFFE ID / SVID** issued and verified via a workload identity system.
- Cloud provider IAM/workload federation binding roles to VMs, services, or Pods.
- Kubernetes ServiceAccounts serving as identity sources under a configured trust model.
- Signed identity tokens with validated issuer/audience and cryptographic verification.

Never use **Pod IPs** as long-term identifiers: rescheduled Pods change IPs; IPs get reused; Node/NAT egress IPs represent many workloads.

### 6.4. Resource Identity

Clients must also verify they talk to the **right server**. With TLS:

- Verify the chain up to an authorized trust anchor.
- Verify hostname/server identity in SAN per standard rules.
- Check certificate validity and key usage/EKU per policy.
- Never disable verification with `--insecure` equivalents or skip hostname checks.
- With private PKI/service meshes, verify trust domains and identity mappings.

**Reaching the right destination IP does not prove server identity** in the presence of NAT, shared hosting, DNS poisoning, or proxy TLS termination.

## 7. How Do Authentication and Authorization Differ?

### 7.1. A Mental Formula

\[
\text{Access decision} =
f(\text{verified subject},\ \text{resource},\ \text{action},\ \text{context},\ \text{policy})
\]

This is a conceptual framework, not an arithmetic formula. **IP can act as a context attribute**, yet must never replace `verified subject`.

### 7.2. Flawed Policy vs. Better Policy

**Flawed:**

~~~yaml
# PSEUDO-POLICY DO NOT USE IN PRODUCTION.
when: "sourceIp in 10.20.0.0/16"
then: "allow all database actions"
reason: "all machines in app subnet are trusted"
~~~

**Better alternative:**

~~~yaml
# Policy model for discussion, NOT executable syntax.
subject:
  type: workload
  identity: spiffe://prod.example/ns/orders/sa/orders-api
  authenticatedBy: trusted-workload-pki
resource:
  service: orders-db
  database: orders
action:
  - connect
  - execute-approved-queries
conditions:
  environment: production
  sourceZone: application
  targetZone: data
  tlsPeerValidated: true
  sessionNotRevoked: true
  additionalBusinessAuthorization: required
decision: allow-only-matching
default: deny
owner: orders-platform-security
~~~

**Do not blindly deploy** this syntax into firewalls or meshes. It expresses policy requirements; each enforcement platform supports **different attribute/decision sets**, and applications/databases still must perform their own authorization checks.

### 7.3. Authentication Does Not Imply Full Authorization

Example:

1. Client holds a valid certificate inside the corporate trust domain.
2. mTLS handshake passes; peer is authenticated as `billing-worker`.
3. Client sends a request to delete another tenant's order.
4. The application must **deny** because the peer lacks permission on that object, even though TLS/authentication succeeded.

**Identity privileges** require scope, specific actions, resources, tenants, and timeframes; never treat "inside the internal network" as permission for every operation.

### 7.4. RBAC, ABAC, and ReBAC

| Model | Decision Basis | Example | Limitation |
|---|---|---|---|
| **RBAC** | Roles assigned to principals | Support may only view tickets | Role explosion / over-broad grants |
| **ABAC** | Attributes of subject/resource/context | Workload in prod env, resource in same tenant | Attribute sources must be trusted and fresh |
| **ReBAC** | Relationships between subject and resource | User is a member of project owning secret | Requires consistent graph and permission checks |
| **Network zone policy** | Subnet/zone/port/protocol | App zone reaches DB/5432 only | Insufficient for end-user/object authorization |

Models combine cleanly: **RBAC for roles**, **ABAC for device posture/tenants**, **network policies to reduce reachable surface**, and **application permissions** for business operations.

## 8. Tokens and Sessions: Decoding Claims Is Not Verification

### 8.1. OAuth 2.0 / OIDC in an Identity-Aware System

For API access:

- **OIDC** authenticates users to applications and issues ID tokens per standard flows.
- **OAuth 2.0 access tokens** carry delegated authorization for APIs per trust model; **access tokens may be JWT or opaque**, depending on the issuer.
- **ID tokens** must not be repurposed as access tokens to call APIs merely because they contain a `sub` field.
- **Session cookies** must be validated per application, lifecycle-managed, and paired with CSRF controls where needed.

What matters is not whether a token "looks valid" when Base64-decoded, but whether **the server verifies signature, issuer, audience, lifetime, authorization semantics, or introspection properly**.

### 8.2. Frequently Forgotten Checks

| Check | Why Needed |
|---|---|
| **Signature / issuer** | Confirms token came from trusted authority, not self-forged JSON |
| **Audience** | Was the token issued for this specific API? |
| **Expiry / not-before / clock skew** | Is the token currently valid per policy? |
| **Scopes / permissions** | Grants rights for the requested operation |
| **Tenant / resource ID** | Prevents cross-organization/cross-tenant data access |
| **Token type/use** | ID tokens, access tokens, and refresh tokens serve distinct purposes |
| **Revocation/session state** | Accounts for recently revoked rights and old sessions |
| **Proof-of-possession / channel binding** | Lowers bearer-token replay risk where supported |
| **Trusted gateway-to-backend hop** | Prevents trusting client-injected headers |

Never write raw bearer tokens, refresh tokens, private keys, or cookies into firewall/SIEM logs just to enrich identity context.

### 8.3. Stolen Bearer Tokens Need No IP Spoofing

If an application checks only whether the source IP sits in an allowlist, an attacker who compromised a laptop or VPN account arrives from **the same permitted IP**. With a bare bearer token lacking session binding/revocation/resource authorization, the attacker can replay the token while it remains valid.

Defense-in-depth combines **short-lived tokens, MFA, device/session context, least-privilege scopes, anomaly detection, revocation, and proof-of-possession** as appropriate—no single control eliminates all risk.

## 9. Workload Identity, SPIFFE, and mTLS

### 9.1. A Structured Workload Identifier

Example:

~~~text
spiffe://prod.example/ns/orders/sa/orders-api
  \______/ \__________/ \_______/ \__/ \________/
   scheme   trust domain   namespace    workload identity path

Illustrative identity format; trust domain/path conventions
must be defined by the issuing system and organizational policy.
~~~

**SPIFFE ID** names a workload within a trust domain. **SVID** is the X.509 or JWT credential proving that identity, issued and validated through a trust mechanism. A string starting with `spiffe://` **has zero authentication value** without validating credentials, trust bundles, and issuers.

### 9.2. Service-to-Service Model

~~~mermaid
sequenceDiagram
    participant A as Orders workload
    participant C as Workload identity provider
    participant P as Service mesh proxy / TLS endpoint
    participant D as Billing service
    A->>C: Obtain short-lived workload credential (authorized)
    C-->>A: Identity material via secured mechanism
    A->>P: Call billing service
    P->>D: mTLS with peer verification
    D-->>P: Validated server identity
    Note over P,D: AuthZ policy checks caller principal and resource
    P-->>A: Response or deny per policy
~~~

This diagram is conceptual: in practice credentials may be issued directly to a proxy/agent, and TLS termination/authorization duties vary across sidecars, ambient meshes, gateways, or application-level TLS.

### 9.3. Minimum Trust Conditions

- Credentials are issued to the **exact workload** via a protected bootstrap/attestation mechanism.
- Private keys are protected per platform capability; certificate/key lifecycles include **rotation and revocation**.
- Peers verify chains, trust domains, SANs, or corresponding claims.
- Identity-to-permission policies are reviewed and **default-deny** where suitable.
- Cloud/Kubernetes identities are never granted wildcard rights simply for sharing a namespace.
- Logs record **verified principals** alongside verdicts, not only IPs and SNI.
- Contingency plans exist when the identity issuer/CA/control plane is unavailable.

**mTLS authenticates endpoints of a TLS connection** under a trust model; it does not automatically authenticate end users or prove a workload is free from attacker control.

### 9.4. Common Mistake: Mixing Up Server Certs and Client Certs

In ordinary HTTPS, clients validate the **server certificate**; there is no client certificate by default. Under mTLS, both sides authenticate with dedicated credentials. Still:

- A server certificate with SAN `api.example.test` **does not authenticate callers**.
- A workload client certificate does not automatically grant all API permissions.
- When TLS terminates at an ingress gateway, backend services need a **trusted principal-propagation mechanism** and must enforce operation/tenant checks themselves.
- TLS 1.3 certificate handshake messages are encrypted; passive PCAPs typically cannot extract peer certs solely by packet decoding.

## 10. Device Identity and 802.1X/NAC

### 10.1. Why Are MAC/IP Allowlists Weak on Access Networks?

Ethernet MACs can be spoofed in many contexts and generally hold meaning only on a local link/segment; IP addresses are reassigned by DHCP. Assigning network policies solely on either attribute fails to prove the device is enterprise-managed.

Where supported, **802.1X/EAP-TLS** authenticates devices/users at the access edge across switch/AP, supplicant, and authentication server. NAC can then enforce dynamic VLANs/ACLs/roles based on auth outcome and device posture.

### 10.2. 802.1X Does Not Replace Application IAM

A laptop authenticated onto the corporate network does not automatically hold rights to read customer databases. You still need **user login, application authorization, and resource-specific controls**.

A device holding a valid certificate can still be stolen, suffer key compromise, or fall out of posture compliance. Maintain **lifecycle/revocation, inventory, posture, network segmentation, and monitoring**.

### 10.3. Fallback Options for Legacy Equipment

Not every IoT/OT/printer device supports 802.1X/EAP-TLS. Options include:

- Isolated VLANs/VRFs and **narrow allowlists** to exact required services.
- Inventory/owners, lifecycle tracking, and passive telemetry.
- Time-bounded NAC exceptions, physical port controls, and monitoring.
- Gateways/proxies authenticating on the device's behalf where architecture permits, noting assurance limits.

**MAC Authentication Bypass (MAB)** can accommodate devices lacking 802.1X, yet **a MAC is not cryptographic proof of possession**; treat it as a weak signal requiring segmentation and risk review, never equivalent to EAP-TLS.

## 11. Proxies, Load Balancers, and Trusted Headers

### 11.1. Application Source IP May Just Be the Proxy

~~~mermaid
flowchart LR
    C["Client 198.51.100.50"] --> CD["CDN / WAF"]
    CD --> L["Load balancer / reverse proxy"]
    L -->|"Source IP = proxy address"| APP["Application"]
    I["Verified user/workload principal"] -.-> APP
    H["Forwarded client-IP metadata"] -.-> L
~~~

If the app checks only `REMOTE_ADDR` or TCP peer IP, it typically sees the **load balancer/proxy**. That identifies neither human, device, nor origin workload. Auditing requires multi-hop correlation plus verified application-level principals.

### 11.2. `X-Forwarded-For` Is Not Verified Identity

Headers like `X-Forwarded-For`, `Forwarded`, or `X-Real-IP` pass **client network addresses along proxy chains**. However, an Internet client can inject those exact headers itself. If an application trusts client-supplied values prior to trusted-gateway normalization, attackers can cause the system to:

- Log forged source IPs, corrupting incident attribution.
- Bypass IP-based rate limits or allowlists if the app uses headers for security decisions.
- Introduce parsing ambiguities across multiple proxies, private ranges, and address families.
- Create mismatches between WAF, gateway, and backend enforcement.

**Right design:** trust metadata emitted only by **configured trusted proxies/hops**; gateways must strip/overwrite untrusted headers, enforce explicit trusted-hop lists, and block direct network paths to backends. Forwarded metadata assists **source attribution**; it never replaces user/workload authentication.

### 11.3. HTTP `Host` and TLS SNI Are Also Not Caller Identity

- **HTTP `Host` / `:authority`** names the requested virtual host, yet is client-supplied and usually inside TLS encryption.
- **TLS SNI** is the hostname declared by the client in ClientHello when visible, guiding certificate/route selection.
- **ECH** can encrypt inner SNI; the outer name need not match the target.
- **Certificate SAN** lists identities a certificate can verify when properly validated; it does not prove the caller is authorized.
- **HTTP path** is likewise client-requested, not verified action authorization.

A request targeting a host named "internal" **is neither automatically internal nor trusted** without authentication and trust boundaries.

### 11.4. Model for Propagating Verified Identity Through a Proxy

~~~text
Client → Trusted gateway (authenticates user)
         ↓ signed/context-bound identity propagation
Backend (accepts identity only from gateway + verifies trust)
         ↓ checks operation, resource and tenant
Database/resource policy

Do not trust:
  "X-User: admin" sent directly by an Internet client.

Insufficient:
  "X-Forwarded-For: 10.20.1.7" and inferring the caller is an employee.
~~~

"Signed/context-bound" is a **design requirement**, realized via signed tokens, mTLS-bound identity, internal gateway authentication, or another trusted mechanism. Avoid inventing custom cryptographic headers when standard platform mechanisms exist; validate **issuer, audience, key rotation, expiry, and backend trust**.

## 12. Network Identity Correlation Across NAT and Multiple Hops

### 12.1. Even IP and Port Require Timestamps

Example:

~~~text
Client workstation:
  user:     alice@example.test
  private:  10.30.10.25:50120

VPN edge:
  authenticated session: vpn-session-734
  tunnel source: 10.200.10.8

Cloud NAT:
  translated source: 203.0.113.50:62004

Destination firewall:
  observed source: 203.0.113.50:62004
  destination: 198.51.100.20:443

Application:
  request-id: req-lab-012
  verified principal: Alice's IdP subject
  authorization: DENY for resource tenant-B
~~~

Addresses and identities are illustrative; **timestamps, trust provenance, and logs** are essential to join events. Seeing `203.0.113.50` alone cannot prove which request Alice initiated.

### 12.2. Correlation Chain

~~~mermaid
flowchart LR
    AUTH["IdP authentication event"] --> SESSION["Verified session ID"]
    SESSION --> APP["App request ID + resource/action"]
    END["Endpoint/process event"] --> FLOW["Private 5-tuple"]
    FLOW --> NAT["NAT translation ID + time"]
    NAT --> EDGE["Public flow: IP/port/time"]
    EDGE --> APP
    POLICY["Authorization decision"] -.-> APP
~~~

**Correlation edges require evidence**, not merely close timestamps. Sources can suffer clock drift, NAT ports get reused, and request IDs do not always propagate through every hop.

### 12.3. Minimum Log Fields

| Log Type | Suggested Fields | Note |
|---|---|---|
| **Authentication** | Issuer, principal ID, auth method/assurance, session ID, time | Never log credentials/OTPs/tokens |
| **Device/posture** | Stable device ID, attestation/posture verdict/time | Never treat raw MAC/IP as proof |
| **Workload identity** | Verified trust domain/principal, cert/key version, time | Do not confuse self-reported SAN/subject with verified peer |
| **Firewall/flow** | Source/dest IP+ports, protocol, interface/zone, action, time | Know pre/post-NAT vantage |
| **NAT** | Pre/post translation, ports, time range, translation ID | Without NAT logs, attribution is bounded |
| **Proxy/gateway** | Trusted client context, upstream ID, TLS/auth outcome, request ID | Sanitize forwarded headers |
| **Application** | Principal, tenant/resource/action, authz verdict, correlation ID | Apply privacy/data minimization |
| **Security detection** | Rule, confidence, event/ingest timestamps, sensor source | Never assume silent rules mean zero traffic |

A client-chosen ID (e.g., `X-Request-ID`) can aid tracing if normalized by the gateway and never used as security proof. **Security principals must be verified independently.**

### 12.4. IP Attribution Remains Useful

IPs/source subnets are still valuable for:

- Identifying network paths, routing, zones, and firewall enforcement placement.
- Spotting traffic anomalies, scans, DDoS, and connection counts.
- Mapping back to assets via NAT/flow logs when context suffices.
- Temporary IR containment before identity-based enforcement can engage.

Yet concluding **"user X accessed data Y"** demands application/identity audit evidence—never extrapolate from an IP alone.

## 13. When Are IP-Based Policies Still Right?

**Not every IP rule is wrong.** Valid examples:

| Scenario | Why IP Remains Valuable | What Must Be Added |
|---|---|---|
| **Blocking L3/L4 traffic pre-auth** | Routers/firewalls lack application principals before TLS opens | Least privilege, protocol/service scope, logs |
| **Edge DDoS/rate limiting** | Protects resources before app auth runs | NAT/shared-IP fairness, multi-signal checks, avoid collateral blocks |
| **Subnet/VRF segmentation** | Restricts reachability and lateral movement | App/workload auth on critical services |
| **Restricted OOB management network** | Shrinks control-plane exposure | MFA, AAA, RBAC, device auth, audit |
| **Partner egress allowlisting** | Partner system supports only IP filtering | Contract, lifecycle/owner, mTLS/tokens where available |
| **OT/legacy equipment** | Lacks SSO/mTLS support and hard to upgrade | Isolation, narrow ACLs, gateways, monitoring |
| **Bootstrap trust** | Initial routing/firewall paths to reach IdP/PKI | Strict trust anchors, least privilege, recovery |
| **Network forensic filtering** | Efficient 5-tuple slicing | Correlate principal/process/NAT |

### 13.1. IP Is an Additional Signal, Not the "Master Key"

A sound policy looks like:

~~~text
Allow request WHEN:
  authenticated principal is orders-api
  AND destination resource is orders-db
  AND action is permitted
  AND workload identity credential is valid
  AND connection arrives via approved network zone/path
  AND risk/session policy allows

Network zone/IP is a constraint.
It is NOT the sole proof of caller identity.
~~~

On platforms unable to check every condition inside one PEP, **distribute responsibilities**: firewalls constrain network paths, gateways verify principals, applications check objects/tenants, and telemetry joins decisions.

### 13.2. Why Not Discard All IP Controls?

- Identity providers can become **unavailable** during outages; L3/L4 service protection remains needed.
- Authentication/authorization occur **after initial network exchanges**; pre-auth DoS needs network controls.
- Legacy services/protocols may lack identity-aware authentication.
- Firewalls/segmentation block compromised workloads from reaching unrelated assets.
- Network routes/NAT/vantage points remain essential for auditing and forensics.

**Zero Trust does not mean no segmented networks or no firewalls.** It means network location **never grants implicit trust**.

## 14. Designing Zero Trust Network Access (ZTNA)

### 14.1. From "VPN Grants Subnet Access" to "Access to Specific Approved Apps"

~~~mermaid
flowchart LR
    USER["User + managed device"] --> PEP["ZTNA policy enforcement point"]
    IDP["IdP + MFA + session status"] --> PDP["Policy decision point"]
    MDM["Device posture source"] --> PDP
    PDP -->|"Allow/deny for resource"| PEP
    PEP --> APP["Approved application"]
    APP --> DATA["Resource-level authorization"]
    LOG["Access/audit telemetry"] -.-> PDP
    LOG -.-> PEP
~~~

Architectures name **policy engine/decision/administration/enforcement** components differently. The roles shown illustrate flow logic, not a mandate for a specific vendor product.

### 14.2. Decision Workflow

1. Client requests a specific application/resource.
2. Trusted access service verifies **principal** and session authentication.
3. Policy evaluates device posture, role, group, tenant, resource sensitivity, and context.
4. Grants only the required path/operation when **authorized**, rather than exposing an entire network.
5. Access events log principal + device/resource + decision.
6. When privileges are revoked or risk shifts, sessions and policies re-evaluate per designed revocation mechanisms.

### 14.3. Avoid Treating "Continuous Verification" as Magic

Some platforms re-evaluate only upon session/token refresh, using caching with propagation delays. Do not assume revoking rights instantly terminates all active TCP sessions across every platform.

When designing:

- Choose **session lifetimes/revalidation** matching sensitivity and availability.
- Test how **token revocation, group changes, and device quarantine** affect existing open sessions.
- Maintain **break-glass/OOB** for controlled handling of IdP outages.
- Prevent ZTNA services from becoming a single point of failure for monitoring/recovery.
- Verify fail-open/fail-closed semantics and never disable enforcement just to "fix connectivity."

## 15. Microsegmentation and Identity-Based Workload Policy

### 15.1. Why Is "App Subnet → DB Subnet" Too Broad?

Subnets rarely hold homogeneous roles: they often mix APIs, CI runners, debug VMs, test workloads, and potentially compromised nodes. Only **one** service needs the DB. Identity-aware policies **narrow permitted principals** even among co-located workloads.

### 15.2. Three Policy Tiers

| Tier | Example | Limitations |
|---|---|---|
| **L3/L4 subnet/zone** | App zone → DB zone TCP/5432 | All actors in zone may be lumped together if overly wide |
| **Workload-level L3/L4** | Pods with exact labels/tags reach DB port | Labels/tags must be protected; not cryptographic identity themselves |
| **Service-to-service L7/identity** | Verified workload principal `orders-api` calls `orders-db` | Requires PKI/IdP trust, proxy/PEP coverage; app still checks data permissions |

Strong architectures deploy **all three**, not just one. CNI policies shrink network exposure; mTLS/meshes or apps verify principals; DBs/apps enforce request authorization.

### 15.3. Kubernetes Labels and ServiceAccounts Differ

In Kubernetes:

- **Labels** are metadata used to select Pods/Namespaces; if an actor can edit labels, label-based policies can be subverted.
- **ServiceAccounts** act as workload identity objects under configured mechanisms; tokens/certificates authenticate per trust model.
- **Namespaces** organize RBAC/resources but do not isolate network traffic by default.
- **Standard NetworkPolicies** stack allowed ingress/egress additively across policies selecting a Pod; there is no overriding explicit deny.
- **CNIs must support/enforce NetworkPolicies**; API object acceptance does not prove dataplane blocking.

Identity-aware meshes can derive workload identity from ServiceAccounts, yet must verify **issuers, namespace/cluster trust, and credential propagation** rather than trusting a bare `serviceAccountName` string.

### 15.4. Identity-Aware Cloud Controls

Cloud security groups/NSGs typically inspect network metadata: protocols, ports, CIDRs, resource/interface attachments, or SG references per platform capability. Even when referencing **resource SGs/tags** instead of static IPs:

- It bounds network scope better than broad CIDRs.
- Yet **does not necessarily equal mTLS workload authentication**.
- Rules and attachments can span multiple instances/services.
- Cross-VPC/region/account behavior differs by provider; read platform semantics/limits.
- Application IAM/RBAC still must enforce business authorization.

**Never call a "tag-based firewall" a cryptographic identity-based policy** if the condition rests solely on controller-assigned metadata.

## 16. Kubernetes Example: Narrow Network Path Before Adding Workload Identity

Lab scenario:

- Namespace `orders` runs Pods labeled `app=orders-api`.
- Namespace `data` runs database Pods `app=orders-db` listening on TCP/5432.
- Goal: permit network ingress only from Orders API to DB on TCP/5432.

Lab NetworkPolicy example:

~~~yaml
# LAB ONLY — DO NOT kubectl apply directly to production.
# CNI must enforce NetworkPolicy; other policies still additively allow.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-db-allowed-sources
  namespace: data
spec:
  podSelector:
    matchLabels:
      app: orders-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

**What this NetworkPolicy accomplishes:** In compliant clusters/CNIs, when selecting DB Pods, it adds one allowed ingress flow from Pods matching the namespace and Pod selectors on TCP/5432.

**What it does not accomplish on its own:**

- Does not verify `orders-api` certificates or application tokens.
- Does not guarantee blocking other sources if **other NetworkPolicies** also allow DB Pods.
- Does not authenticate end users/tenants or SQL operations.
- May not apply identically to `hostNetwork` traffic, nodes, service meshes, or special datapaths; verify per CNI.
- Does not ensure labels belong to a trusted principal if RBAC/admission policies are overly broad.
- Does not restrict egress from `orders-api` to other targets; egress isolation is a separate rule set.

### 16.1. Read-Only Lab Checks Before Modifying Policies

~~~bash
# Read-only inspection on authorized lab cluster; alters no resources.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get networkpolicy -n data
kubectl get pods -n data -o wide --show-labels
kubectl get pods -n orders -o wide --show-labels
kubectl get serviceaccounts -n orders
~~~

Having a ServiceAccount in the API **does not prove** the workload uses issued credentials securely or that authorization policies enforce. Confirm via **workload configs, certificate/token issuance, mTLS handshake/PEP logs, and live flow tests**.

### 16.2. Next Step: Verifying Workload Principal

With platforms supporting mTLS service identity, policy at the DB/gateway endpoint can require:

~~~text
IF verified peer SPIFFE identity is
   spiffe://cluster.local/ns/orders/sa/orders-api
AND target service is
   orders-db
AND network path and port are approved
THEN allow the connection.

DEFAULT: deny connections that cannot satisfy policy.
~~~

This represents **logic**, not a universal manifest. Without an mTLS proxy or policy enforcement point protecting the database, an identity string in YAML enforces nothing on its own.

### 16.3. Illustrative Mesh AuthorizationPolicy (In Compatible Istio Labs)

~~~yaml
# LAB ILLUSTRATION ONLY: check Istio version/trust domain/proxy mode.
# Policy ALLOWs matching peer principals toward workload app=orders-db.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-db-allow-orders-api
  namespace: data
spec:
  selector:
    matchLabels:
      app: orders-db
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - spiffe://cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            ports:
              - "5432"
~~~

Key **prerequisites**:

1. Istio/workload networking mode and version must actually **enforce** the policy along the traffic path; ambient mode splits L4/L7 coverage and may require waypoints/gateways for L7 attributes.
2. Caller principal must derive from **verified mTLS peer identity**, not a self-declared header.
3. Trust domain `cluster.local` here must match actual identity design, never copied blindly across clusters.
4. Adding an ALLOW policy targeting a workload alters default behavior for incoming requests under Istio semantics; review **all DENY/ALLOW/CUSTOM policies**, selectors/`targetRefs`, and namespace/root policies.
5. If the DB lacks proxy/mesh enrollment, API-accepted manifests **still fail to control traffic**.
6. Before enforcing strict mTLS or narrowing principals, verify legitimate clients do not break and prepare rollback; **never test broadly in production**.
7. Applications/DBs must still verify database identities, accounts, and corresponding SQL rights.

**Proper assessment:** combine **network boundaries** at CNI/firewalls, **workload identity enforcement** at mesh/app, and **resource authorization** at the database. Never replace these layers with one IP allowlist.

## 17. From IP ACLs to Identity Policies: Migration Plan

A common rollout mistake is **deleting all IP allowlists the moment an IdP turns on**. If PEPs/identity sources miss certain paths, outages or bypasses ensue. Migrate business flow by business flow with verification.

### 17.1. Phased Migration Model

~~~mermaid
flowchart TD
    I["Inventory current IP rules + actual usage"] --> O["Map owners, users, devices, workloads"]
    O --> E["Establish trusted identity issuance and enforcement"]
    E --> S["Shadow evaluation of identity policy"]
    S --> C["Canary group / service"]
    C --> T{"Positive + negative tests PASS?"}
    T -->|"Yes"| P["Expand rollout + narrow IP rules"]
    T -->|"No"| R["Rollback/repair with evidence"]
    P --> D["Remove stale broad exceptions"]
    D --> A["Drift/revocation/session monitoring"]
~~~

### 17.2. Step 1 — Inventory IP Controls

List:

- CIDR/host/IP allowlists, sources/destinations, protocols/ports.
- Owners, tickets, business justifications, and review/expiry dates.
- Live flows matching each rule, including IPv4/IPv6.
- NAT, VPNs, proxies, load balancers, split-horizon DNS, and cloud egress.
- "Temporary" exceptions never removed.
- Legacy/OT/partner API equipment unable to support identity-aware access.

Never delete rules solely for **low hit counts**: scheduled backup/DR flows occur rarely yet remain critical. Consult owners and check real dependencies.

### 17.3. Step 2 — Bind Principals to Flows

Design the linkage chain:

~~~text
human user / managed device / workload principal
          ↓ authenticated session or credential
application or proxy request ID
          ↓ bound to source process/connection
5-tuple at host and before NAT
          ↓ translation metadata
5-tuple after NAT
          ↓ resource and action in application logs
authorization verdict
~~~

Without complete evidence, mark **"IP-only attribution"** with clear limits rather than guessing usernames from a shared subnet.

### 17.4. Step 3 — Establish Trust Anchors, Issuance, and Revocation

An identity platform requires:

- Secure enrollment/attestation and initial credential issuance authority.
- Key protection, trust anchors/issuers, rotation, and revocation.
- Stable principals and namespaces/trust domains preventing collisions.
- Identity-to-resource policies, owners, and approvals.
- Availability, backups, break-glass, and defined behavior during IdP/CA/control-plane outages.
- Auditing sufficient to prove **who was issued, who used, and which rights were granted**.

If **identity issuance** itself cannot be trusted, replacing IPs with strings of tokens/certs simply swaps one flaw for another.

### 17.5. Step 4 — Shadow Mode and Canary

Before enforcing denies:

1. Evaluate identity policies in **report-only/shadow mode** where supported by the platform; never assume every product supports it.
2. Reconcile logged principals against current IP rules to discover unmanaged clients and service dependencies.
3. Pilot with **one user/workload group** having an owner and rollback.
4. Positive: authorized users/services still reach intended resources.
5. Negative: a source on the same IP with a **different principal** is denied unintended access.
6. Test session revocation, certificate rotation, IdP outages, and dual-stack.
7. Watch SLOs, error rates, TLS handshake failures, and audit pipelines.
8. Expand scope only once enforcement behavior is verified.

### 17.6. Step 5 — Progressively Shrink Broad IP Rights

Once identity-aware enforcement works:

- Narrow IP allowlists to **approved proxies/PEPs/network paths** instead of whole subnets.
- Block direct-origin access bypassing the identity gateway.
- Delete stale CIDRs/object groups via approved changes.
- Enforce least-privilege ingress/egress on cloud workloads.
- Keep IP controls needed for bootstrap/DoS/legacy with explicit owners/expirations.
- Monitor **policy drift** and asset churn; never assume a one-time migration finishes the job.

### 17.7. Migration Rollbacks Must Not Restore Broad Access Indefinitely

If a canary suffers an IdP/CA outage:

- Prioritize **fixing the trust/availability fault** or narrowing fallback scope under control.
- When fallback is unavoidable, restrict it to exact services, principals, owners, and time bounds with auditing.
- Never open `0.0.0.0/0` to management/DB just to "restore connectivity."
- Preserve active revocations and security fixes.
- Re-verify both positive and negative tests post-rollback.

**A good rollback restores a safe state**, not merely network reachability at all costs.

## 18. Dynamic Identity Policies: New Failure Modes That Can Emerge

Moving from IP to identity lowers one risk class while introducing new dependencies. Threat-model:

| Component | Failure Mode | Control |
|---|---|---|
| **IdP** | Outage, compromised admin, wrong group assignment | HA, constrained rights, break-glass, audit |
| **Workload issuer/CA** | Wrong SVID issued, trust bundle drift | Attestation, short lifetimes, rotation, review |
| **Device posture** | Stale posture, report-only bypass | Freshness policies and quarantine |
| **Policy engine** | Fail-open / mis-mapped attributes | Fail-safe defaults, deny and fallback tests |
| **PEP/proxy** | Direct-origin bypass route | Network isolation and ingress restrictions |
| **Token verification** | Wrong audience/issuer, expired tokens accepted | Standards-based validation and negative tests |
| **Role attributes** | Stale group/tenant membership | Revocation propagation / session re-checks |
| **Service mesh** | Policy unenforced in one datapath mode | Workload coverage, gateway/waypoint tests |
| **Logs** | Identity unlinked from flow due to NAT | Trusted principal logging, NAT mapping |
| **Secret handling** | Long-lived credential leaks | Rotation, vaults, no secrets in logs |
| **Break-glass** | Permanent unreviewed bypass | Scope, expiry, oversight, access audit |

### 18.1. Fail-Closed, Fail-Open, and Cached Decisions

No single choice fits every service:

- For admin/secret systems, **fail-closed** when identity cannot be verified better prevents unauthorized access, though an IdP outage can cause downtime.
- For safety-critical/availability-sensitive systems, design explicitly—**never default to open access**; consider local verified credentials, redundancy, or controlled break-glass.
- Cached identity/authorization decisions need **TTLs, freshness, revocation bounds, and auditing**.
- Test **existing sessions** when a principal is disabled; blocking new logins may not sever established TCP/TLS sessions.

A policy saying "allow if IdP times out to avoid downtime" can create a **security bypass**. Any special exception requires formal risk acceptance, minimal scope, monitoring, and expiration.

### 18.2. Clock/Time and Certificate Expiry

Identity certificates/tokens carry `NotBefore`, `NotAfter`, or equivalents. Clock skew can cause cluster-wide authentication failures, pressuring teams to turn on bypasses. Ensure you:

- Maintain NTP/time sync and alert on drift.
- Drill certificate rotation and trust-bundle rollovers.
- Test failure handling for expired, revoked, or wrong-audience tokens/certs.
- Prepare service recovery procedures that never disable certificate validation.

### 18.3. Key Compromise and Workload Identity Laundering

An attacker stealing `orders-api`'s credential appears to the PEP as the valid workload while that credential remains active. Therefore:

- Keep keys/tokens out of images, logs, env dumps, and CI artifacts.
- Shorten lifetimes, rotate, and revoke based on risk.
- Restrict principal permissions; never grant wildcard database rights.
- Monitor process/workload integrity, runtime behavior, and application authorization.
- Combine with network anomaly detection even when identity checks PASS.

**Identity-aware** does not mean immune to credential theft or supply-chain compromise.

## 19. Threat Model: 30 Mistakes When Equating IP with Identity

| ID | Risk | Consequence | Verification Control/Observation |
|---|---|---|---|
| I01 | **Trusting office IP range as valid users** | Compromised/guest hosts gain equal privileges | MFA, per-user AuthZ, segmentation |
| I02 | **Trusting VPN egress IP as user identity** | One stolen account reaches all apps | VPN identity + per-app authorization |
| I03 | **Shared NAT across multiple principals** | Misattribution or overly broad allow rules | Pre/post-NAT mapping + session IDs |
| I04 | **Dynamic DHCP/cloud IP reassignment** | Reallocated IP retains stale permissions | Ownership/time bounds, policy reviews |
| I05 | **Pod IP changes on reschedule** | App loses connectivity or allowlists widen | Workload identity + CNI controls |
| I06 | **Shared CDN/load-balancer target IP** | Exposes unintended services/tenants | Hostname validation, L7 resource controls |
| I07 | **Inspecting IPv4 only** | IPv6 bypasses policy | Dual-stack mapping and tests |
| I08 | **Treating proxy IP as real client** | Wrong attribution, blind app audits | Trusted proxy context and session linkage |
| I09 | **Trusting Internet `X-Forwarded-For`** | IP ACL/rate-limit bypass via forged header | Strip/overwrite at trusted edge |
| I10 | **Using HTTP `Host`/SNI as principal** | Confuses virtual host with caller identity | mTLS/IdP-authenticated subject |
| I11 | **DNS records as authentication** | DNS poisoning/misrouting hits wrong endpoint | TLS hostname validation/trust |
| I12 | **Server cert used as client identity** | Lets any TLS-capable caller into app | Separate TLS roles, require caller auth |
| I13 | **mTLS PASS = all API actions ALLOW** | Authorized workload accesses wrong tenant | Resource/action-level AuthZ |
| I14 | **Overly broad groups/roles** | Identity permissions become the new allow-all | Least privilege, owner/review |
| I15 | **Unchecked token issuer/audience** | Tokens meant for other apps get accepted | Standards-based token validation |
| I16 | **ID token used instead of access token** | Broken security semantics | Enforce OAuth/OIDC token purpose |
| I17 | **Exposed bearer tokens** | Attackers replay with principal's permissions | Short lifetimes, PoP, revocation |
| I18 | **Device identity without posture checks** | Compromised managed device retains access | Fresh posture and runtime monitoring |
| I19 | **MAB/MAC as cryptographic proof** | Impersonation at access edge | 802.1X/EAP-TLS or isolated legacy zones |
| I20 | **Mutable Kubernetes labels** | Workload impersonates permitted group | RBAC/admission, trusted identity |
| I21 | **Another NetworkPolicy still allows** | Narrow rule removed yet traffic stays open | Policy union + CNI dataplane tests |
| I22 | **Calling cloud tags/SG refs user auth** | Network metadata mistaken for user identity | Add mTLS/app authorization |
| I23 | **Mesh policy unenforced on one path** | Bypass via node/ambient/alternate ingress | PEP coverage and flow verification |
| I24 | **IdP outage triggers fail-open** | Grants access without verification | Fail-safe/recovery design, audit |
| I25 | **Stale credentials/cached sessions** | Revoked principal retains access | Session revocation/freshness tests |
| I26 | **Workload CA/attestation mis-issues identity** | Impersonation with valid credential | Issuance policies, trust audit |
| I27 | **Direct origin bypasses ZTNA** | Skips MFA/posture/policy gateway | Origin firewall allows PEP only |
| I28 | **Audit records only IPs** | Cannot identify who touched which object | Verified principal+request+NAT correlation |
| I29 | **Removing all IP controls** | Pre-auth DoS/exposure/lateral reachability | Layered L3/L4 + identity controls |
| I30 | **Migration rollback reopens any-any** | Security exception lives forever | Scoped recovery, owner/expiry, tests |

### 19.1. Which Risks Are Typically Most Severe?

Depends on the environment:

- **Admin plane:** allowlisting only office IPs can grant unauthorized access to devices controlling routing/firewalls.
- **Databases/multi-tenant APIs:** collapsing principals behind NAT or subnets can enable cross-tenant data access.
- **Kubernetes/cloud:** constant Pod IP churn drives teams toward overly broad allowlists.
- **OT/legacy:** devices cannot run MFA/mTLS directly, making segmentation and gateway identity crucial.
- **Workload PKI compromise:** identity looks clean on paper while stolen private keys require rotation and detection.

Never assign severity from ID numbers alone; evaluate **exposure, asset value, exploitability, blast radius, and existing controls**.

## 20. Positive and Negative Testing Matrix

All tests should execute in **labs/staging or authorized assets** with owners, scope, timeframes, test identities, and rollback. These tests validate **policy decisions**, never brute-forcing accounts or attacking external third-party services.

| ID | Scenario | Expected | Evidence |
|---|---|---|---|
| P01 | Alice logs in via valid IdP+MFA | Authenticated principal recorded | IdP/session audit |
| N01 | Unauthenticated user on same office IP | DENY resource access | PEP/authz verdict |
| N02 | Revoked VPN user via same exit IP | Zero application permissions | VPN/app authorization log |
| P02 | Compliant managed device and authorized user | ALLOW exact app/resource | Device+user claims verified |
| N03 | Unmanaged device behind same public IP | DENY per posture policy | PEP device decision |
| N04 | Device posture turns noncompliant | Session handled per recheck policy | Posture/session events |
| P03 | Orders workload with valid mTLS identity | Peer auth PASS | Workload trust/handshake logs |
| N05 | Different workload in same Pod subnet | DENY DB per identity policy | Authz + network verdict |
| N06 | Valid principal calls API for wrong tenant | DENY resource/action | App/DB audit |
| N07 | Untrusted client cert / invalid SAN | TLS verification FAIL | TLS endpoint logs |
| P04 | Access token with valid issuer/audience/expiry | API validates token and rights | Verification+authz evidence |
| N08 | Wrong-audience token | DENY | Token validation error |
| N09 | Expired or not-yet-valid token | DENY | Clock-aware validation |
| N10 | ID token presented where access token required | DENY | Token type/use check |
| N11 | Unsigned/forged token or bad signature | DENY | Cryptographic validator |
| N12 | Recently revoked bearer token with active session | Gap detected/bounded | Revocation/session logs |
| P05 | Valid EAP-TLS device credential | Network access per NAC policy | RADIUS/NAC logs |
| N13 | Spoofed MAC matching valid device without credential | Denied EAP-TLS privileges | NAC auth result |
| P06 | Firewall shrinks untrusted-zone reachability | DENY network path | Firewall verdict |
| N14 | Cloud SG broader than policy | Flagged by semantic review | Effective SG/route inventory |
| N15 | CNI accepts NetworkPolicy yet dataplane unenforced | Do not mark network isolation PASS | Flow verifier |
| N16 | Secondary NetworkPolicy still allows DB | Detect additive union | Full policy inventory + deny test |
| P07 | App request principal linked to network flow | Attributed to right user/workload/time | Request ID+NAT/EDR |
| N17 | Multiple users sharing NAT egress IP | Do not blame all traffic on one user | Translation/session evidence |
| N18 | Client sends forged `X-Forwarded-For` | Gateway ignores raw header | Header sanitization |
| N19 | Client sends `X-User=admin` | Backend rejects as unauthenticated | Gateway/app auth checks |
| N20 | Internal-looking HTTP SNI/Host from unknown caller | Authz DENY | TLS/app logs |
| P08 | Valid TLS server identity matching hostname | Client validation PASS | Trust/hostname result |
| N21 | DNS points to rogue proxy IP, cert mismatch | Client rejects | TLS verification result |
| N22 | IPv4 policy denies while IPv6 path stays open | Gap detected | Dual-stack probes/flow |
| P09 | Edge IP rate limiting in approved lab | Pre-auth resource pressure reduced | Rate metrics and fairness |
| N23 | Blocking shared NAT IP causes collateral damage | Monitoring detects/triggers rollback | Per-identity error rates |
| P10 | Scoped emergency legacy exception | Clear owner/expiry/logging | Exception register |
| N24 | Temporary any-any rule missing expiry | Blocked by policy governance | Change review |
| P11 | Valid workload certificate rotation | Permitted sessions recover cleanly | CA/peer audit |
| N25 | Reused revoked/expired workload cert | DENY | mTLS validation |
| N26 | IdP timeout on admin endpoint | Follows fail-safe policy, no silent allow-all | Decision/incident logs |
| P12 | Approved break-glass workflow | Narrow access, audited, reviewed | Privileged access logs |
| N27 | Shared break-glass credential used daily | Policy violation flagged | AAA/secret access audit |
| P13 | Cloud/mesh policy targets exact resource | Verified principal only | PEP/flow logs |
| N28 | Direct origin bypassing identity proxy | Network deny | Origin firewall logs |
| N29 | Source changes cloud IP after reschedule | Identity policy holds | Workload/cert evidence |
| N30 | Old static IP reassigned to another tenant | Stale allowlist reviewed/deleted | Allocation/change logs |
| P14 | Post-migration security negative tests | Forbidden principal denied | Multi-layer enforcement evidence |
| N31 | Rollback reopens subnet-wide DB access | Rollback gate fails | Semantic diff + deny test |
| N32 | SIEM sees IP only without principal | Audit gap reported accurately | Sensor/schema coverage |
| P15 | Monitoring correlation holds UTC and identity | Incident timeline reconstructable | Auth/app/NAT/flow records |
| N33 | App logs self-declared "username" without auth | Not treated as verified identity | Audit provenance |
| N34 | Service A passes mTLS yet lacks action AuthZ | Unauthorized operation still DENIED in app | API test |
| P16 | Default-deny / resource-specific recovery | Valid flows ALLOW, unauthorized DENY | Business+security controls |

**50 test scenarios:** 16 positive (P01–P16) and 34 negative (N01–N34). Not all need to run on every edit; select by threat model, scope, and platform. Still, the **essential control comparison** is two subjects **sharing the same source IP yet holding different privileges** receiving opposite verdicts matching their verified identities and authorizations.

### 20.1. Defining "Identity-Based Policy PASS"

A test passes only when:

1. Principal is authenticated via **appropriate source/trust model**, not bare self-declared username/header/IP.
2. Policy conditions match the **exact resource/action/tenant/context**.
3. Authorized principals are ALLOWED and unauthorized principals are **DENIED at the expected PEP**.
4. Zero **alternate/bypass paths** reach the origin/data plane.
5. Network controls still shrink the reachable surface.
6. Telemetry joins identity decisions with flows/sessions/requests.

### 20.2. Negative Evidence Requires a Positive Control

If an unauthenticated client times out calling the DB, the cause might be broken DNS or a blackhole route rather than proper mTLS AuthZ. Include an **allowed client proving the endpoint is healthy**, policy verdicts, and enforcement-point evidence.

If a client gets HTTP `403`, it might come from an app gateway deny or resource RBAC deny; check **trusted decision logs** rather than status codes alone.

### 20.3. Testing Revocation and Existing Sessions

A principal may be disabled while **existing VPN, TLS, proxy, or database sessions** keep running depending on product semantics. Tests must check:

- New logins/connections are rejected per policy.
- Whether existing sessions terminate/re-check within target SLAs.
- Documented token/cache lifetimes and policy propagation delays.
- Compensating controls/containment and incident procedures when limits fall short of requirements.

**Never claim revocation is "immediate"** without testing platform/session lifecycles.

## 21. Case Study: Valid NAT IP Yet Unauthorized Caller

### 21.1. Fictional Model

~~~mermaid
flowchart LR
    A["Orders API workload"] --> NAT["Egress NAT 203.0.113.50"]
    B["Compromised CI runner"] --> NAT
    NAT --> FW["Firewall: allow 203.0.113.50 to DB"]
    FW --> DB["Customer DB / API"]
    IAM["IdP/PKI/Workload issuer"] -.-> A
    IAM -.-> B
    APPAUTH["Resource-level authz"] -.-> DB
~~~

Both Orders API and the CI runner sit behind the same cloud NAT gateway. The firewall allows public source IP `203.0.113.50` to reach the DB gateway. The CI runner has network reachability yet **zero business reason** to call the DB.

### 21.2. Investigative Clues

| Fact | What Can Be Concluded | Insufficient to Conclude |
|---|---|---|
| DB firewall log: source `203.0.113.50` | Flow arrived via egress NAT IP | That Orders API was the sole caller |
| NAT mapping shows source `10.2.4.17` | An internal host/Pod created the translation | Real user/process without endpoint logs |
| CNI record binds IP to workload `ci-runner` | Flow likely relates to the CI runner | Whether credentials were stolen |
| DB gateway log lacks verified principal | Authorization identity was not observed | Cannot conclude data was read |
| App log records SQL actions and valid principal | Adds evidence of data access | Does not prove caller wasn't compromised |

### 21.3. Design Flaws

- Security decision rested on **post-NAT source IP**.
- That source IP was shared by workloads with different privileges.
- DB/app failed to enforce full workload identity or had overly broad policies.
- Logs could not join egress flows back to request identities.

### 21.4. Architectural Remediation

1. Inventory source workloads and dependencies rather than blindly deleting rules.
2. Build narrow network paths/segmentation, plus dedicated DB gateways/private endpoints if needed.
3. Issue service-account/PKI workload identities; enforce mTLS or an identity-aware gateway.
4. App/DB grant permissions strictly to the exact principal/service and approved operations.
5. Run positive test for Orders API and negative test for CI runner **from the same NAT IP**.
6. Verify pre/post-NAT mappings and app auth logs for incident attribution.
7. Roll out via canary, preserve safe rollback, and narrow the broad IP allowlist.

### 21.5. Evidence-Backed Conclusion

> "The shared egress NAT IP gave the CI runner a network path to the DB gateway. This demonstrates that network-based policy lacked workload differentiation, though it is not sufficient alone to prove data was extracted. Request/DB audits and credential usage must be verified. The new design ensures only verified Orders workload principals perform approved DB operations, while CI runners are denied even behind the identical IP."

**Do not equate exposure with a confirmed data breach.** If real compromise indicators appear, escalate to incident response with data/app owners and preserve lawful evidence.

## 22. Runbook A — Narrowing an IP Allowlist for an Admin Portal

### 22.1. Before the Change

An admin portal currently checks only `sourceIp in office-egress-addresses`. Target architecture:

~~~text
Verified human identity
  + MFA assurance
  + managed/compliant device (if policy requires)
  + specific admin role
  + resource-level authorization
  + network access strictly via trusted gateway
  + complete audit trail
~~~

**Preflight:**

- Confirm owners for portal, network policy, and IdP.
- Map legitimate flows from office, VPN, remote users, and automation.
- Verify proxy/cloud firewall placement and whether the portal has **direct-origin bypasses**.
- Confirm IdP issuer, MFA policy, device posture, and role mappings are authoritative.
- Prepare break-glass/OOB for IdP outages, independent of the portal being modified.
- Prepare config backups, security positive/negative tests, and a change window.

### 22.2. Phased Testing

| Test | Source | Expected |
|---|---|---|
| A1 | Admin with MFA and compliant device, in office | ALLOW exact resource |
| A2 | Same admin on permitted cellular network | ALLOW unless policy mandates office network |
| A3 | Non-admin from same office IP | DENY admin actions |
| A4 | Revoked admin over VPN exit IP | DENY |
| A5 | Client injects `X-Forwarded-For` = office IP | Grants zero privileges |
| A6 | Direct path to origin IP skipping proxy | DENY |
| A7 | Identity provider loses connectivity | Follows safe fallback policy, never silent allow |

### 22.3. Completion

1. Enable identity enforcement on a canary group/portal first.
2. Monitor auth failures, SLOs, and source/role mismatches.
3. Restrict origin firewall strictly to the trusted PEP or approved paths.
4. Remove broad IP allowlist once all gates PASS and owners approve.
5. Keep auditing active and review fallback accounts, session expiry, and revocation.

**Do not close the ticket** if remote admins can connect while non-admins on the same office IP still succeed at admin actions.

## 23. Runbook B — Migrating Kubernetes API→DB to Workload Identity

### 23.1. Initial Architecture

~~~text
source: app-subnet /16
destination: db-subnet /24
port: TCP/5432
policy: allow
caller identity: not checked at network gateway
~~~

One subnet mixes Orders API, CI runners, and debug Pods. To migrate:

1. Inventory Pods/namespaces/ServiceAccounts/owners and real flows.
2. Verify CNI/NetworkPolicy capabilities and check additive policies.
3. Design a **network policy restricting DB access strictly to Orders API** under RBAC/admission-protected labels.
4. Issue short-lived workload identities backed by trusted PKI/trust domain.
5. Enforce mTLS peer authentication and **workload principal authorization** where enforceable.
6. DB/app verify operation/resource permissions instead of granting blanket SQL rights.
7. Run positive test from Orders workload and negative test from CI runner **in the same subnet behind the same NAT gateway**.
8. Test HA/failover, Pod rescheduling, certificate rotation, and IdP/CA outages.
9. Shrink broad app-subnet allowlists with rollback scoped strictly to approved bounds.
10. Record provenance: Pod UID, ServiceAccount, verified SPIFFE ID, NAT flow, and authorization verdict.

### 23.2. Non-Negotiable Checks

- **New Pod IPs** do not break principals if identity bootstrapping is sound.
- **Label or ServiceAccount name** alone is insufficient if workloads can spoof labels or receive mis-issued credentials.
- **Ingress traffic** from nodes/`hostNetwork`/mesh gateways can have different semantics.
- **STRICT mTLS** can cause outages if unenrolled clients remain; roll out via canary.
- **Database accounts** still need least privilege—never share a superuser.
- **NetworkPolicy denies** do not replace application cross-tenant authorization.

### 23.3. Rollback Safety

If the identity issuer fails:

- Never immediately restore `any app-subnet → DB any`.
- Inspect CA/issuer health and use still-valid trusted cached credentials per policy if available.
- If an emergency exception is required, scope strictly to Orders source, exact DB, exact port, expiration, and named owner.
- Verify CI runners/guest workloads remain denied, including existing connections.

## 24. Runbook C — Responding When Logs Show Only a Shared NAT IP

### 24.1. Scenario

The SOC observes anomalous egress volume from `203.0.113.50` to an external API. That IP is a NAT gateway shared across many workloads. Never declare "Orders API exfiltrated data" merely because it is the most prominent app in the subnet.

### 24.2. Evidence-Based Investigation

1. Preserve firewall/flow logs with **5-tuples and UTC timestamps**.
2. Pull NAT translation logs across matching source/dest ports and time windows if authorized.
3. Correlate private source IP/Pod UID/node/ENI/process from CNI/EDR.
4. Check corresponding verified workload identities, service accounts, and session IDs.
5. Match proxy/app request IDs and authorization outcomes while redacting sensitive data.
6. Evaluate DNS/SNI/Host/certificate context, **never treating them as caller identity**.
7. If evidence confirms compromise, coordinate scoped containment with the incident commander.
8. Measure false positives from shared IPs, CDNs/multi-tenancy, and resource ownership.

### 24.3. When Telemetry Is Missing

Never guess a principal to fill in "unknown." State:

> "Observed flow from public NAT IP on sensor X at timestamp T; available logs are insufficient to map conclusively to a specific workload/user. NAT/EDR/application identity evidence is needed to determine source and impact."

This honesty surfaces **observability gaps** instead of publishing false attribution.

## 25. Troubleshooting Identity-Aware Access

| Symptom | Possibilities to Distinguish | What to Verify |
|---|---|---|
| Valid user switches Wi-Fi and gets denied | Legacy IP allowlist remains in chain | Policy gates by IP vs. identity |
| Disabled user still enters via same VPN exit IP | App checks IP only; session unrevoked | Authz/session/PEP logs |
| Orders API fails after reschedule | Stale IP allowlist vs. identity issuer fault | Pod identity and network flows |
| mTLS passes yet API returns 403 | Resource authorization denial | App decision, role/tenant |
| Proxy XFF differs from firewall IP | Untrusted headers or NAT/proxy chain | Trusted proxy topology |
| Cloud source tags match yet wrong principal | Network metadata is not mTLS proof | Token/cert identity |
| Group membership revoked yet old session works | Cache/token/session lifetime | Revocation propagation |
| Server cert SAN valid yet client rejected | Bad client credential vs. app RBAC | Separate TLS and authz logs |
| Valid workload cert fails trust check | CA rotation/chain/trust domain | Issuer/keys/clock and trust bundle |
| Decodable token still denied by API | Bad signature/audience/expiry/scopes | Standards-based validation |
| IPv4 source denied yet traffic continues | IPv6/alternate route/VPN/peering | Dual-stack flow inventory |
| NetworkPolicy applied yet traffic passes | Missing CNI enforcement, other allow rules, `hostNetwork` | Dataplane verdict and selectors |
| ZTNA proxy denies yet origin reachable | Direct-origin/public IP bypass | Origin firewall and paths |
| Admin portal fails when IdP goes down | Single point of failure / fail-closed | HA, constrained break-glass |
| NDR reports source IP with no principal | NAT/proxy/identity log gap | Correlation provenance |
| TLS SNI hostname shifts | ECH/proxy/virtual hosting | Not caller identity; endpoint logs |
| Valid device cert fails posture | Management state changed, stale attestation | Device posture timestamp/source |
| IP rate limit blocks valid users | CGNAT/shared proxy | Multi-signal/user-scoped quotas |
| Migrated policy still allows CI runner | Broad IP rule left behind, PEP bypass | Effective policy and negative test |

### 25.1. Never Force HTTP 200 by Disabling Authentication

When mTLS/tokens/IdP fail:

- Never disable certificate validation, audience checks, or MFA to silence errors.
- Never apply "allow-all" and forget to remove it.
- Never substitute raw `X-User` or `X-Forwarded-For` for verified principals.
- Never flush all active sessions or reboot production without impact review.
- Never paste raw access tokens or private keys into tickets.

Trace root causes across **identity issuance, trust validation, policy mapping, enforcement coverage, network paths, and application authorization**, then recover using the proper runbook.

## 26. Metrics for Assessing IP-Dependence Risk

| Metric | Suggested Definition | Interpretation |
|---|---|---|
| **IP-only privileged paths** | Count/% of sensitive assets guarded solely by source IP | Requires scope/owner and risk ranking |
| **Shared-IP trust exposure** | Count of differently privileged principals sharing one allowlisted NAT IP | Needs identity correlation |
| **Stale IP allowlist entries** | Rules referencing IPs/resources no longer owned by target | Reassignment/expiry review |
| **Identity enforcement coverage** | % critical resources enforcing verified principal + authz verdict | More meaningful than counting IdP users |
| **Negative test pass rate** | % unauthorized principals denied at PEP | Must probe real bypass paths |
| **Cross-tenant denial coverage** | % multi-tenant API ops enforcing authz checks | Measures data-isolation risk |
| **Device posture freshness** | Age of posture check at decision time | Caches can go stale |
| **Workload credential rotation** | Health of issuance/rotation/revocation cycles | Having certs does not prove healthy lifecycles |
| **Session revocation delay** | Time from disable/revoke until access ends | Must measure active sessions |
| **Identity-to-flow correlation** | % high-value flows joining trusted principal to 5-tuple | Do not mark IP guesses as "verified" |
| **Direct-origin bypass count** | Paths skipping the identity gateway | Needs effective route/SG checks |
| **IdP/PEP availability & recovery** | SLOs and break-glass drills | Never trade security arbitrarily for uptime |
| **Overdue emergency exceptions** | Expired IP-only bypasses | Owner/review/cleanup |
| **IP-blocking false positives** | Valid users harmed by CGNAT/shared IP blocks | Tune rate/deny by principal/context |

### 26.1. Avoid the KPI "Fewer IP Rules Is Always Better"

An organization could cut IP rule counts by replacing them with one huge `any-any` rule—hardly an improvement. Another system may legitimately maintain many narrow IP rules for DDoS or OT. Good metrics track **effective reachability, principal authorization, negative test coverage, incident attribution, and operational recovery**.

### 26.2. Do Not Just Count Users with MFA

100% of employees having MFA does not mean 100% of workloads authenticate, DBs enforce cross-tenant authorization, or source-IP logs attribute users cleanly. Measure by **critical assets and risk flows**, not account lists alone.

## 27. Applied Exercise: Comparing Two Architectural Approaches

### 27.1. Option A — Office IP Only

~~~text
Admin portal:
  Public IP: 198.51.100.20
  Firewall allow source: 203.0.113.50 (office NAT)
  Application auth: shared admin password
  MFA: disabled
  Device posture: not evaluated
  Authorization: all admins have full access
  Logs: source IP + HTTP status only
~~~

Strengths: simple network rule, adds one pre-app blocking layer, coarsely shrinks exposure.

Weaknesses: NAT IP fails to separate employees or devices, shared passwords destroy accountability, lacks MFA and resource authorization; any internal host exiting via office NAT can reach login and attack the account.

### 27.2. Option B — Identity-Aware and Layered

~~~text
Admin portal:
  Origin network: reachable only from approved ZTNA gateway
  User auth: trusted IdP + MFA
  Device trust: managed / posture requirements
  Policy: admin role AND specific resource/action
  Session: expiry/revocation and high-risk recheck
  Emergency: controlled, auditable break-glass
  Logs: principal + device ID + request/action + proxy/flow
  Network controls: restricted gateway and management paths
~~~

Strengths: users sharing one NAT IP receive distinct permissions; remote workers need not originate from a single office IP; audits capture principal and resource/action.

Trade-offs: depends on IdP/PEP/PKI, higher policy complexity, device enrollment, and operational recovery planning. If the ZTNA proxy suffers a direct-origin bypass or fails open, Option B fails its goals despite a long feature checklist.

### 27.3. Discussion Questions

1. If the office NAT IP gets reassigned, what risk does Option A face?
2. Can a valid employee on a non-compliant laptop use the admin portal under Option B?
3. Under Option B, how should **direct origin** access be blocked at the network layer?
4. Why is an access token with valid issuer/audience still insufficient when a user tries editing another tenant's resource?
5. If the IdP breaks, is switching to allow-all a sound availability strategy?
6. What data is required to investigate who deleted an admin user?
7. What control value can a simple IP/port firewall still contribute in Option B?
8. If an IP allowlist must remain for a legacy partner, what compensating controls and review cadence should be added?
9. Which positive/negative tests prove two users behind the same IP receive different permissions?
10. Does a rule referencing a cloud tag instead of a CIDR prove the workload possesses a private key?

### 27.4. Reference Answers

Design B is preferred for privileged access when backed by **real enforcement**, origin protection against direct bypasses, governed sessions/credentials, and recovery plans. Never discard L3/L4; firewalls can restrict traffic strictly to gateways or approved management networks while IdP/PEP/apps handle **user identity/RBAC**. **Trust decisions must be proven via tests**, not diagrams alone.

## 28. Exercise: Designing a Non-Exploitative Test Lab

### 28.1. Lab Objective

Build a simulated environment (without running commands against production) featuring:

- Two workloads `orders-api` and `ci-runner` sharing one NAT egress IP.
- A DB gateway/HTTP test service behind firewall or mesh policies.
- Distinct identity credentials for the two workloads.
- Identical destination IP/port for both clients.
- A policy allowing only `orders-api` to execute a specific operation.
- Logging capturing **verified identity**, session/request ID, and firewall 5-tuple.

**Hypothesis:** IP-only policy cannot separate the two workloads, whereas identity-aware policy ALLOWs `orders-api` and DENYs `ci-runner` despite identical NAT IPs.

### 28.2. Expected Sample Outcomes Table

| Source | Post-NAT IP | Verified Principal | Network Reachability | App/Service Authorization |
|---|---|---|---|---|
| Orders API | `203.0.113.50` | `orders-api` | ALLOW | ALLOW approved operation |
| CI runner | `203.0.113.50` | `ci-runner` | May reach PEP depending on policy | DENY protected operation |
| No credential | `203.0.113.50` | Unknown | May reach PEP depending on policy | DENY |
| Revoked Orders API token | `203.0.113.50` | Revoked | May reach PEP | DENY per revocation policy |
| Orders API targeting wrong tenant | `203.0.113.50` | `orders-api` | ALLOW network | DENY outside resource boundary |

**Network reachability** and **application authorization** verdicts are distinct outcomes. In architectures enforcing mTLS right at the gateway, credential-less connections may be rejected **before reaching HTTP**.

### 28.3. Mandatory Controls

1. Confirm Orders API uses issued credentials and the DB/test service is healthy.
2. Confirm CI runner lacks permission for the protected operation—**never use DNS/route errors as proof**.
3. Vary lab source IP within scope without changing identity—identity-driven policy should not grant unexpected rights.
4. Change identity while keeping the same NAT IP—policy must produce different verdicts.
5. Test expired/revoked/wrong-audience credentials.
6. Test TLS hostname/chain validation without disabling security to make tests PASS.
7. Test direct-origin bypasses, IPv6, and alternate paths if part of design.
8. Confirm logs omit raw tokens/private keys while capturing valid attribution.

### 28.4. Out-of-Scope Actions to Avoid

Never brute-force accounts, forge tokens against production, scan public CIDRs/CDNs, exploit legacy gear, disable certificate verification, or open broad firewall rules "for testing." Use strictly test identities, lab endpoints, and authorized scope.

## 29. Interview Questions and Common Reasoning Traps

### 29.1. Questions

1. Is an IP address an identity or a network locator? Can it serve as an attribute in authorization policy?
2. Why can the same NAT IP represent many principals?
3. Why can a user change IPs without losing identity?
4. Distinguish source IP, HTTP `Host`, TLS SNI, verified client certificate SAN, and authenticated principal.
5. When does IP allowlisting remain necessary?
6. Why is an FQDN allowlist not workload authentication?
7. If a certificate expires while a connection stays established, how does the server behave? What must be verified per platform?
8. Can a verified `orders-api` workload read every tenant's data?
9. How does an OAuth ID token differ from an access token in API authorization?
10. Why does decoding a JWT not prove the token is valid?
11. Which claims/proofs must an API verify before accepting a token?
12. What does a SPIFFE ID represent? Is merely seeing a `spiffe://` string secure?
13. Is a Kubernetes ServiceAccount name equivalent to verified workload identity?
14. Why can't standard NetworkPolicy express a prioritized explicit deny like certain vendor firewalls?
15. How do two NetworkPolicies selecting the same Pod combine?
16. Why does a cloud security-group reference not prove end-user MFA?
17. Which technologies support device authentication on enterprise wired/Wi-Fi? What are MAC filtering's limits?
18. How do you stop a client from sending `X-Forwarded-For: 10.0.0.1` to bypass an allowlist?
19. If an app sees only the proxy IP, how should identity logging be designed?
20. How do you investigate a source workload behind NAT when public source IPs are shared?
21. Why does fail-open on IdP failure create major risk?
22. When a principal is disabled, do existing sessions terminate instantaneously?
23. Why does mTLS not prove a workload has not been compromised?
24. Which test proves two principals sharing one IP still receive distinct permissions?
25. How do you measure progress reducing IP reliance beyond simply counting remaining ACLs?

### 29.2. Key Answer Guidance

- **IP is a locator/context:** shrinks reachability yet cannot replace authenticated principals.
- **NAT/CGNAT:** many hosts/users share one IP; requires translation/session/identity auditing.
- **Zero Trust:** never grant trust solely by location; combine PEPs, IdPs, device/workload identities, and per-resource AuthZ.
- **mTLS/SPIFFE:** authenticates peers via credentials/trust chains; does not replace object authorization or runtime integrity.
- **OAuth/OIDC:** enforce token purpose, issuer/audience/signature/lifetime/permissions; never trust raw JSON.
- **Kubernetes:** NetworkPolicy labels are matchers and CNIs must enforce; ServiceAccount identity requires trust plumbing, and additive policies can open unintended paths.
- **Proxies:** trust forwarded metadata only from trusted/sanitizing proxies; client-supplied headers are never identity.
- **Fail-safe:** plan IdP/CA HA, constrained break-glass, and session-revocation tests; avoid broad fail-open.
- **Testing:** run same-IP/different-principal positive/negative controls, not merely ping/curl success.

## 30. Checklist to Avoid "Relying on IP Instead of Identity"

### 30.1. Policy Design

- [ ] Separate **network location** from authenticated user/device/workload principals.
- [ ] Identify owners, resources, actions, tenants, sensitivity, and security boundaries.
- [ ] Use IP/subnet rules for **network scope**, never to grant blanket application rights.
- [ ] Do not treat office/VPN IPs or proxy/CDN IPs as trusted users.
- [ ] Inventory NAT/CGNAT, VPNs, proxies, cloud gateways, IPv4/IPv6, and IP lifecycles.
- [ ] Account for DHCP/cloud/Pod IP churn and reassignment.
- [ ] Do not treat DNS/CNAME/HTTP `Host`/SNI as cryptographic identity.
- [ ] Pair appropriate human IdP+MFA, device identity/posture, and workload identity.
- [ ] Enforce per-action/tenant authorization at the resource/API layer where needed.
- [ ] Do not equate mTLS or VPN success with access to every database/object.
- [ ] Keep L3/L4 controls blocking unneeded paths and pre-auth DoS.
- [ ] Ensure direct origins/alternate routes cannot bypass identity enforcement points.

### 30.2. Authentication and Authorization

- [ ] Validate **issuer/trust, audience, validity, and intended use** on tokens/certificates.
- [ ] Never use ID tokens as access tokens or decode JWTs in place of signature verification.
- [ ] Never accept raw user/role/IP headers from the Internet as verified claims.
- [ ] Verify trusted proxies strip/overwrite headers and backends enforce gateway trust.
- [ ] Manage SPIFFE trust domains/SVIDs/key rotations under accountable owners.
- [ ] Do not confuse device identity with current posture or human user rights.
- [ ] Protect Kubernetes ServiceAccounts/labels with RBAC/admission; never treat as cryptographic proof without trust plumbing.
- [ ] Confirm CNI/service mesh/PEP enforce across all relevant data paths.
- [ ] Scope RBAC/ABAC/ReBAC policies by principal/resource/action/context.
- [ ] Enforce session freshness, credential revocation, rotation, and cache TTL policies.
- [ ] Prepare IdP/PKI/PEP outage plans rather than defaulting to allow-everything.
- [ ] Constrain break-glass with least privilege, MFA/oversight where feasible, auditing, and expiry.

### 30.3. Migrating Off IP-Based Access

- [ ] Inventory owners and real hit/flow usage of existing allowlists.
- [ ] Address legacy/OT/partner dependencies to avoid abrupt outages.
- [ ] Establish trusted identity issuance and resource policies before cutting IP rules.
- [ ] Run shadow evaluation/canaries where supported rather than guessing.
- [ ] Run positive/negative tests with distinct principals **behind the same NAT IP**.
- [ ] Test IPv4/IPv6, direct origins, shared proxies, VPNs, and cloud routes.
- [ ] Test certificate rotation, revoked principals, and IdP outages.
- [ ] Prepare safe-state rollback and monitoring; never widen to `any-any` on error.
- [ ] Narrow legacy IP rules to PEP/source paths and delete expired exceptions.
- [ ] Reconcile desired/running/effective configs and assign drift owners.

### 30.4. Monitoring and Incident Response

- [ ] Logs capture **verified principals** and issuers/sources, not bare self-reported usernames.
- [ ] Capture source/destination 5-tuples and NAT translations over time/ports.
- [ ] Capture request/session/resource IDs and authorization verdicts from apps/PEPs.
- [ ] Normalize clocks/timezones and event vs. ingest timestamps.
- [ ] Enforce privacy: omit bearer tokens, private keys, passwords, and excess PII.
- [ ] Separate **same-IP correlation** from hard proof attributing a user/workload.
- [ ] Monitor for certificate expiration, IdP/PEP outages, and revocation failures.
- [ ] If an anomalous flow has only an IP, report **attribution uncertainty** instead of guessing the actor.
- [ ] Maintain incident runbooks for compromised credentials or verified unauthorized access.
- [ ] Verify remediation using business ALLOW and security DENY tests at exact enforcement points.

## 31. Decision Summary for Architects

Before approving an "allow IP X" rule, ask:

1. **Who owns this address at what time, and is it shared via NAT/proxy/CDN?**
2. **Is the rule governing network reachability, or accidentally acting as user/workload authentication?**
3. **Is the intended subject a human, device, workload, or tenant/resource?**
4. **How are credentials/identities issued, verified, rotated, and revoked?**
5. **Where is authorization enforced for operations and data objects?**
6. **Can IPv6/VPN/peering/direct-origin paths bypass the PEP?**
7. **What happens if the IdP/CA/PEP fails, a user is revoked, or source IPs change?**
8. **Can logs trace a post-NAT flow back to a verified principal and action?**
9. **Have you tested same-IP-different-privileges and different-IP-same-identity?**
10. **Why is the IP control retained (L3/L4/DoS/legacy), and who owns its review?**

**Key Takeaway:** **An IP address is not a verified identity.** IPs remain essential for routing, segmentation, firewalls, pre-auth exposure reduction, and network forensics, yet **must never serve as the sole condition granting users or workloads access to sensitive resources**. Sound architecture pairs **verified human/device/workload identity, least-privilege resource authorization, L3/L4 segmentation, certificate/token lifecycles, trusted proxy handling, session revocation, cross-layer telemetry, and both ALLOW and DENY testing**. When one NAT IP serves principals with different privileges, **access decisions must rest on verified identity and evidence-backed actions—not where packets happened to appear**.
