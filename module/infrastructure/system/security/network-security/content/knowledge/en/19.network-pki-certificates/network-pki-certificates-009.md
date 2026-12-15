# Certificates for Devices and Workloads

> **Chapter:** PKI and Certificates for Networks  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Securing connections and machine identities across network architectures involving segmentation, firewalls, VPNs, NAC, Wi-Fi, IDS/IPS, DNS, cloud, and distributed services.  
> **Focus:** X.509 certificates for devices (device identity) and workloads (service identity): lifecycle design, issuance, validation, mTLS, key and privilege governance, monitoring, and incident response.

## 1. Why Do Devices and Workloads Need Certificates?

In an enterprise network, **human users** are not the only entities needing authentication. A laptop joining Enterprise Wi-Fi, an IoT sensor connecting to a broker, a VPN server proving its identity, or a microservice calling an internal API must all answer:

1. **Who is on the other side?** Is it genuinely an organization-trusted device or service?
2. **What is the peer allowed to do?** Join which SSID, open which VPN, call which API, or manage which component?
3. **Is the channel secure?** Is TLS properly configured, is the private key protected, and is the endpoint verified accurately?
4. **Is the identity still valid?** Was the device revoked, the workload retired, or the certificate expired?

A **digital certificate** lets an entity present a **public key bound to an identity/attributes**, signed by an issuing authority or corresponding trust mechanism. In X.509 PKI, a **Certificate Authority (CA)** signs the certificate after applying appropriate validation policies.

Examples:

- A laptop receives a **device certificate** via endpoint management to authenticate over **EAP-TLS/802.1X** when joining Wi-Fi or wired networks.
- An industrial machine receives a dedicated certificate to authenticate to a gateway via **mTLS**, replacing a shared password across all devices.
- Service **orders** running in Kubernetes receives a workload identity and uses **mTLS** when calling service **inventory**.
- A reverse proxy or API gateway needs a **server certificate** so clients verify the exact service name before exchanging tokens/data.

**Core takeaway:** A certificate helps prove an endpoint **possesses the private key corresponding** to the certificate's public key and links that to a verifier-trusted identity. **Certificates do not grant access rights**, replace IAM/authorization, fix network segmentation, or guarantee a device/workload has not been compromised.

### Learning Objectives

After this lesson, learners will be able to:

1. Read X.509 components: public key, SAN, issuer, validity, Key Usage, Extended Key Usage, and chains.
2. Distinguish **device identity**, **workload identity**, **user identity**, **server certificate**, and **client certificate**.
3. Understand **mTLS**, **802.1X EAP-TLS**, VPN client certificates, and service-to-service authentication.
4. Design models for **CAs, trust domains, issuance, attestation, rotation, renewal, revocation, and audit**.
5. Understand how **SPIFFE/SPIRE**, Kubernetes, and cloud workload identity reduce reliance on static credentials.
6. Analyze certificate limits against **private-key compromise, rogue CAs, wrong SAN/EKU, expiry, and trust store drift**.
7. Diagnose, test, and respond to incidents without exposing private keys.

## 2. Essential Terminology

| Term | Meaning | Design Note |
|---|---|---|
| **PKI (Public Key Infrastructure)** | System of policies, CAs, certificates, key governance, and identity verification | PKI is an operational system, not just a signing server |
| **X.509 certificate** | Signed structure binding a public key to an identity/attributes | Certificates never contain private keys |
| **Private key** | Secret used to prove key possession/sign or perform crypto operations | Protect strictly and restrict access; keep out of logs/CI |
| **Public key** | Public counterpart inside the certificate | Shareable for others to verify |
| **CSR** | Certificate Signing Request carrying public key and requested attributes | CSR holds no private key; CA must verify request authority |
| **Root CA / trust anchor** | Root of a trust chain installed in trust stores | Over-broad trust anchors widen blast radius |
| **Intermediate CA** | Subordinate CA signing certificates within delegated scope | Separates duties and limits use of root keys |
| **Leaf/end-entity cert** | Certificate of a device, server, or workload | Must never be configured as a CA to sign others |
| **SAN (Subject Alternative Name)** | DNS, IP, URI, or matching identifier in a certificate | Clients must validate the exact expected identity type |
| **KU/EKU** | Key Usage / Extended Key Usage | Constrains certificate purpose |
| **TLS / mTLS** | TLS protects the channel; mTLS requires both peers to verify certs per config | Channel authentication does not replace business authorization |
| **Attestation** | Verifying provenance/state evidence of a machine or workload per mechanism | Not every certificate issuance performs strong attestation |
| **Rotation / renewal** | Replacing keys/certs or extending cert validity per policy | Renewal does not imply generating a new key by default |
| **Revocation** | Invalidating trust in a certificate prior to expiry | Verify whether relying parties actually check revocation |
| **Trust bundle** | Set of CAs/trust anchors used to verify an identity group | Distribute and update in a controlled manner |

## 3. Distinguishing Certificates, Identity, Authentication, and Authorization

### 3.1. What Kind of Identity Does a Certificate Represent?

A certificate may carry a server **DNS name**, a workload **URI**, or other attributes verified under issuance policy. In modern TLS, applications must know **which identifier type is expected** and validate accordingly.

| Entity | Common Identity | Use Cases |
|---|---|---|
| **Web/API server** | DNS SAN e.g., `api.example.com` | TLS server authentication |
| **Managed laptop** | Device ID/subject/SAN per internal PKI | EAP-TLS, VPN, NAC |
| **IoT/OT device** | Device ID tied to serial/inventory per policy | Authenticating to IoT gateway or broker |
| **Workload on VM** | Service identity provisioned by host/agent/identity platform | mTLS to backends |
| **Kubernetes workload** | Service identity or URI SAN like SPIFFE ID | Service-to-service mTLS |
| **Human user** | User principal per IAM/PKI infrastructure | User certs in select models; distinct from device certs |

**A device certificate does not prove who is sitting at the laptop.** An authenticated machine can still be operated by someone else or infected with malware. Where user authorization is required, check **user sessions, MFA, roles, and resource permissions** separately.

### 3.2. Four Independent Steps

~~~mermaid
flowchart TD
    A[Endpoint presents certificate] --> B[Verify chain, expiry, SAN/EKU, policy]
    B --> C{Certificate and proof of possession valid?}
    C -- No --> X[Reject authentication]
    C -- Yes --> D[Map verified identity]
    D --> E{Does identity have resource permission?}
    E -- No --> Y[Deny access per ACL/IAM]
    E -- Yes --> F[Allow exact service and action]
    F --> G[Monitor sessions, logs, expiring rights]
~~~

**Proof of possession** means the endpoint proves it can use the matching private key, such as during a TLS handshake. **Never inspect a static certificate file alone** and conclude the endpoint holds the private key.

## 4. Structure of an X.509 Certificate

An X.509 certificate typically contains these fields:

| Field | Purpose | What to Check |
|---|---|---|
| **Version, serial number** | Structure version and CA-assigned certificate ID | Serial aids audit/revocation; not globally unique across all CAs |
| **Issuer** | Issuing CA name | Must chain to an accepted trust anchor |
| **Subject** | Subject details | Never replace SAN when matching hostnames/service identities |
| **Validity: Not Before/After** | Certificate effective interval | Clocks, lifetimes, and overlap grace windows during rotation |
| **Subject Public Key Info (SPKI)** | Subject's algorithm and public key | Algorithm strength/key size compliance per policy |
| **Signature algorithm** | Algorithm used by CA to sign the cert | Reject weak/non-compliant signature algorithms |
| **Basic Constraints** | Indicates whether cert may act as CA | Leaves usually require `CA:FALSE`; CAs need proper limits |
| **Key Usage** | Key uses like `digitalSignature`/`keyCertSign` | Must fit role; CA `keyCertSign` differs from leaves |
| **Extended Key Usage (EKU)** | Extended purposes like `serverAuth`/`clientAuth` | Policy must check the matching role |
| **Subject Alternative Name (SAN)** | DNS/IP/URI/email/`otherName` per profile | Match against **expected identity** for the connection |
| **Authority/Subject Key Identifier** | Assists chain building/key identification | Does not replace signature and trust verification |
| **CRL Distribution Points / AIA** | Hints for fetching CRLs, issuers, or OCSP per profile | Reachability alone is insufficient; verifier must enforce |

### 4.1. Certificate Metadata Example

~~~text
Certificate (simulated example)
  Subject: CN=orders-workload
  Issuer: CN=Workload Issuing CA
  Validity:
    Not Before: 2026-11-28T00:00:00Z
    Not After : 2026-11-29T00:00:00Z
  Public Key: EC P-256
  Basic Constraints: CA:FALSE
  Key Usage: Digital Signature
  Extended Key Usage: TLS Web Client Authentication
  Subject Alternative Name:
    URI:spiffe://prod.example/ns/orders/sa/orders-api

Trust:
  Workload Issuing CA -> Internal Root CA -> Trusted Bundle
~~~

Names and timestamps above are **strictly educational**. Real workload certs may use URI SANs, DNS SANs, or other identifiers per product. **`CN=orders-workload`** does not substitute for validating the URI SAN if policy mandates a specific SPIFFE ID.

### 4.2. Leaf and CA Profiles Must Differ

Root/intermediate CAs hold certificate-signing privileges; server/client leaves must never receive unintended CA authority. Misconfiguring **Basic Constraints, KU/EKU, or trust stores** can widen trust boundaries and magnify impact if a private key leaks.

## 5. Certificate Chains and Trust Anchors

In a standard PKI flow:

1. **Root CA** is the trust anchor installed or distributed into trust stores.
2. **Intermediate CA** is signed by the root or a higher CA and issues within policy scope.
3. **Leaf certificate** is signed by the intermediate for a device or workload.
4. The verifier constructs a **valid certification path**, checking signatures, timestamps, constraints, EKU, identity, and policy rules.

~~~mermaid
flowchart TD
    R[Root CA / Trust Anchor] --> I1[Device Issuing CA]
    R --> I2[Workload Issuing CA]
    I1 --> D1[Laptop 802.1X certificate]
    I1 --> D2[VPN device certificate]
    I2 --> W1[orders workload certificate]
    I2 --> W2[inventory workload certificate]
    D1 --> V1[Authenticator/RADIUS validates chain + identity + policy]
    W1 --> V2[Workload peer validates chain + service identity]
~~~

**The Root CA need not sign leaves directly.** Splitting intermediates by purpose and trust domain bounds responsibility. Yet separating issuing CAs **does not isolate completely** if all workloads trust every root/chain or verifiers fail to check SAN/EKU/authorization.

### 5.1. Installing a Root Grants Broad Trust Authority

If a device trusts a root CA capable of issuing **`serverAuth` certs for arbitrary hostnames** and applications accept any cert from that root without strict identity checks, trust boundaries collapse. Distribute only purpose-fitted trust anchors; govern issuance privileges, SAN policies, issuer constraints, auditing, and validation conditions.

### 5.2. Private CA vs. Public Web PKI

- **Public Web PKI** serves public DNS names via CAs trusted by browsers/OSes under public root programs.
- **Private PKI** serves internal identities for devices, services, VPNs, Wi-Fi, IoT, or private hostnames where clients have managed trust.
- **Self-signed leaves** work for lab learning, yet production demands managed trust distribution and lifecycles; **never rely on `-k`/`--insecure` for routine operations**.

Never treat a **public server hostname certificate** as a **device identity**; the two differ in profiles, issuance, and authorization.

## 6. Device Certificates: Which Devices Need Authentication?

**Device identity** binds a logical identity to a managed device or instance. Issuance sources include **MDM/UEM, enrollment tokens, TPMs, Secure Enclaves/elements, inventories, or factory-provisioned hardware identities**.

### 6.1. Use Cases

| Device | Certificate Purpose | Paths to Restrict |
|---|---|---|
| **Laptop/desktop** | EAP-TLS Wi-Fi/LAN, VPN device assurance | Only VLANs/roles matching posture and user |
| **Mobile** | Enterprise Wi-Fi, mTLS to internal services, VPN | MDM compliance, hardware-backed keys if supported |
| **Router/switch/firewall** | Management API, device/controller mTLS, syslog TLS | Management subnet only, admin identities |
| **IoT sensor** | mTLS to MQTT broker/ingestion | Only authorized broker and control endpoints |
| **Camera/OT device** | Authenticating to NVR/gateway, provisioning | Isolated IoT/OT network, service allowlists |
| **Gateway/edge node** | Node identity connecting cloud/on-prem | Fleet/site trust conditions |

**Serial numbers or MAC addresses are merely descriptive attributes**, not cryptographic identity proof. A CSR claiming `CN=printer-001` **never obligates** issuance for `printer-001`: the CA/enrollment service must verify **authority to claim that identity**.

### 6.2. Device Certificate vs. User Certificate

A device passing EAP-TLS proves it is a **managed machine**, while accessing applications still requires **user SSO/MFA**. Some environments issue **user certificates** to authenticate people, or combine machine and user authentication. Define clearly which credentials control **network, device, and application** access.

## 7. Workload Certificates: Authenticating Services, Not Just Hosts

A **workload** is a running software unit: a VM process, container, Kubernetes pod, serverless function, or edge agent. Two workloads can share one host, a workload can reschedule onto another machine, and IP addresses change constantly.

Consequently, never treat **IP/MAC/physical hostname** as an application's sole identity. Workload identity can encode **service and deployment scope**, e.g.:

~~~text
spiffe://prod.example/ns/orders/sa/orders-api
spiffe://prod.example/ns/inventory/sa/inventory-api
spiffe://staging.example/ns/orders/sa/orders-api
~~~

In SPIFFE, these are **SPIFFE IDs**—URIs anchored in a trust domain. These are **identity examples**, not browser URLs.

### 7.1. Workload Identity Does Not Represent User Intent

Service **orders** holding a valid certificate does not mean every user request flowing through orders may access inventory data. **mTLS authenticates the service**; the application must enforce user, tenant, object, and business authorization.

### 7.2. Why Issuing Certs by Pod IP Is Fragile

Pod IPs shift on rescheduling, scaling, and restarts. Authorization keyed to IPs breaks or misassigns access when IPs are reused. Bind workload identities to **attested deployment/service context** with short lifetimes reissued when instances change.

## 8. EAP-TLS and 802.1X for Enterprise Wi-Fi or LAN

**802.1X** enforces network access control at switches/APs. In **EAP-TLS**, the client and EAP server execute certificate-based authentication inside TLS per protocol profile; the **AP/switch** acts as authenticator relaying EAP between supplicant and AAA (typically RADIUS).

~~~mermaid
sequenceDiagram
    autonumber
    participant D as Laptop / Supplicant
    participant A as AP/Switch / Authenticator
    participant R as RADIUS / EAP-TLS Server
    participant P as PKI / Trust Data
    D->>A: Request 802.1X connection
    A->>R: Forward EAP over AAA transport
    R-->>D: EAP-TLS server certificate via authenticator
    D->>D: Verify server identity/chain per policy
    D-->>R: Client certificate + proof of possession
    R->>P: Check chain/profile/status per policy
    R->>R: Map device/user identity and authorization
    R-->>A: AAA decision and access attributes
    A-->>D: Grant or deny access, role/VLAN/ACL
~~~

This diagram is a **conceptual model**, not an exact packet-by-packet EAP-TLS/TLS trace. **Crucially:** the client must validate the **EAP server's certificate and expected name/identity**, rather than “trusting any CA” before sending device credentials. Weak server verification exposes devices to rogue authentication infrastructure.

### 8.1. Segmentation Remains Essential After EAP-TLS

| Control | Objective |
|---|---|
| Valid client cert and proof-of-possession | Proves device identity via PKI |
| EAP server cert validation | Device confirms authentic Wi-Fi/LAN auth server |
| RADIUS/NAC policy | Assigns role/VLAN/ACL by user/device/posture |
| DHCP snooping, ARP/ND protections | Mitigates local link spoofing |
| Firewall/segmentation | Restricts paths to Apps, DBs, Management |
| Endpoint/MDM security | Reduces risk of compromised cert-bearing devices |
| Logging | Correlates identity–port/AP–VLAN–session over time |

**Never grant Management access just because a host holds a valid device certificate.** Certificates are only one input to access decisions.

## 9. Certificates in VPNs and Remote Access

VPN gateways can use:

- **Server certificates:** client authenticates the genuine VPN gateway.
- **Client/device certificates:** gateway authenticates the device or peer.
- **User authentication/MFA:** independent or combined user verification.
- **IAM/authorization:** defines which networks, services, and ports users reach once the tunnel connects.

### 9.1. Holding a Cert Does Not Grant Full Network Reachability

~~~mermaid
flowchart LR
    D[Managed Device + Client Cert] --> V[VPN Gateway]
    U[User SSO/MFA] --> V
    V --> F[Firewall / ZTNA Policy]
    F -->|Employee Role: HTTPS| A[Private App]
    F --x M[Management]
    F --x B[(Direct Database)]
    V -. Logs .-> S[SOC]
~~~

Certificates can be **stolen or abused if private keys leak**, and an authenticated device can still run malware. Pair them with **MFA, posture checks, short session lifetimes, source/role bindings, revoke/rotate, and per-app authorization**.

### 9.2. Distinguishing TLS Client Certs from IPsec Credentials

Some VPNs use TLS client certificates, others use **IKEv2/IPsec certificate authentication**, and others use distinct public-key identities or credentials. They do **not share identical config formats or EKU/SAN semantics**. Follow the exact protocol, client profile, ID payloads, trust anchors, and vendor guidance in use.

## 10. mTLS for Workload-to-Workload Connections

**Mutual TLS (mTLS)** configures TLS so **both client and server authenticate with certificates**; protocol role (client vs. server) determines exact messages and checks.

Example **orders** calling **inventory**:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders Workload
    participant I as Inventory Workload
    participant T as Trust Bundle / Policy
    O->>I: Open TLS to inventory service
    I-->>O: Server cert + handshake proof
    O->>T: Validate chain + inventory identity
    I-->>O: Request client certificate (mTLS)
    O-->>I: Orders client cert + proof of possession
    I->>T: Validate chain + orders identity
    I->>I: Authorization: is orders permitted to call this API?
    I-->>O: TLS established / API response per policy
~~~

**Ordering is simplified** to highlight security decisions; TLS 1.2/1.3 and libraries vary in exact message flows. Exact timing of certificate exchange, policy lookups, and handshake validation depends on implementation.

### 10.1. What Does a Valid mTLS Connection Require?

1. **Server identity:** client knows the expected `inventory` identity and checks chain, validity, EKU, and SAN.
2. **Client identity:** server requests and verifies `orders` certificate, proof of possession, and allowed trust bundle.
3. **Authorization:** server or proxy confirms **`orders` is permitted to invoke `inventory`** via allow/deny rules.
4. **Data plane:** firewalls/segmentation permit only required flows; mTLS does not replace routing policy.
5. **Lifecycle:** certificates are issued, renewed, distributed, and reloaded without service interruption.

### 10.2. If the Server Checks Only “Cert Signed by Internal Root”

A **staging** workload might hold a cert from the same root and gain access to **production** if the server omits checking **SAN/SPIFFE ID, trust domain, EKU, and authorization**. This is **over-broad trust**. Verify the **exact caller/target identity**, never assuming sharing a CA suffices.

## 11. SPIFFE and SPIRE: IP-Independent Workload Identity

**SPIFFE (Secure Production Identity Framework for Everyone)** standardizes workload identity via **SPIFFE IDs**, **SVIDs** (SPIFFE Verifiable Identity Documents), and trust bundles. **SPIRE** is an implementation issuing and managing SPIFFE identities after executing matching attestation/registration checks.

### 11.1. SPIFFE ID

A SPIFFE ID is a URI:

~~~text
spiffe://prod.example/ns/orders/sa/orders-api
~~~

Here **`prod.example`** is the example trust domain. The path reflects organizational naming; SPIFFE **does not inherently mandate** that `ns/orders/sa/orders-api` means a Kubernetes namespace/service account everywhere. That is a common convention interpreted by registration and authorization systems.

### 11.2. X.509-SVID vs. JWT-SVID

| Type | Purpose | Notes |
|---|---|---|
| **X.509-SVID** | X.509 certificate carrying SPIFFE ID in URI SAN; ideal for mTLS | Manage private key and chain; peer must verify exact ID |
| **JWT-SVID** | JWT carrying SPIFFE identity for select auth flows | Not an X.509 cert/mTLS automatically; verify signature, audience, expiry |
| **Trust bundle** | CAs/trust roots validating identities in a trust domain | Distribute/rotate cleanly; bundles do not authorize API calls |
| **Workload API** | Local interface letting workloads fetch identities and trust bundles | Guard socket/API access so one workload cannot steal another's identity |

### 11.3. Node and Workload Attestation

An issuance system like SPIRE verifies the **node** and then the **workload** using trusted selectors (e.g., process, namespace, service account, cloud instance metadata) per registration rules. Overly permissive agent configs, bootstrap credentials, or registration rules allow unauthorized workloads to claim wrong identities.

**Attestation does not measure software security**: an attested workload can still suffer runtime exploitation. Combine with admission policies, image provenance, runtime hardening, network policies, and app authorization.

### 11.4. Trust Domain Federation

When two organizations/clusters must verify identities across distinct trust domains, **federation** exchanges trust bundles/policies. However, adding a partner's trust bundle **must never create allow-all access** between systems; specify **which exact identities may call which services**.

## 12. Kubernetes: Certificates for Services, Ingress, and Control Plane

Kubernetes uses many certificate types with **very different roles**:

| Location | Certificate Purpose | Do Not Confuse With |
|---|---|---|
| **Ingress/Gateway** | HTTPS server identity for app hostnames | Identity of backend pods |
| **Service-to-service mTLS** | Workload authentication, often via sidecar/ambient/agent or app | Not automatic merely because pods share a cluster |
| **Kubelet/client/control-plane** | Cluster management channels per Kubernetes PKI design | End-user web app certificates |
| **Admission webhook** | TLS server cert so API server trusts the webhook | Webhook authorization |
| **Service account token** | Kubernetes service account bearer token | Not an X.509 client cert by default |
| **`cert-manager`** | Automates requesting, renewing, and storing TLS Secrets via Issuer/ClusterIssuer | Does not ensure every workload hot-reloads certs safely |
| **SPIRE/SPIFFE** | Issues attested workload identities | Does not automatically create NetworkPolicies or app ACLs |

### 12.1. Why Creating a TLS Secret Is Not Enough

A `Secret` holding certs/keys can be read by over-privileged accounts, baked into images/logs, or mounted across unrelated workloads. Enforce **Kubernetes RBAC**, admission controls, encryption at rest where appropriate, scoped service accounts, controlled Secret mounts, audits, and **reload/rollout** automation on cert rotation.

### 12.2. `cert-manager` and Issuers

An Issuer/ClusterIssuer can integrate ACME or internal CAs per config. An **overly broad Issuer** or unrestricted CertificateRequest lets one namespace obtain certs for identities it does not own. Constrain **namespaces, DNS names/SANs, roles, Secret access, and approvals**.

### 12.3. SPIFFE with Service Mesh

A service mesh can automate short-lived certs and mTLS, yet you must verify:

- **Mode:** permissive vs. strict mTLS, checking where plaintext traffic remains permitted.
- **Authorization policies:** preventing service A from calling every service B merely because both carry certificates.
- **Ingress/egress, namespaces, multi-cluster trust domains**, and any paths bypassing the mesh.
- **Zero-outage rotation** across proxies and workloads.

## 13. Issuing Certificates: From Identity Bootstrap to Issuance

A certificate is trustworthy only if the **issuance workflow** blocks entities from claiming identities they do not own.

### 13.1. Typical Flow

~~~mermaid
flowchart TD
    A[Device or workload initialized] --> B[Generate private key securely]
    B --> C[Create CSR or identity request with proof of possession]
    C --> D[Enrollment/Identity service]
    D --> E{Verify attestation + identity authorization}
    E -- No --> X[Reject + audit]
    E -- Yes --> F[CA/Issuer signs matching certificate profile]
    F --> G[Distribute chain/cert/trust bundle]
    G --> H[Client/server verifies certificate + exact identity]
    H --> I[Rotate/renew and monitor]
    I --> J[Revoke/expire/decommission when needed]
~~~

This is a generalized model; systems vary in CSR generation, validation, issuance, renewal, and key storage. **A CSR containing `SAN=admin.example.com` never entitles issuance**: verify requester authority over every claimed name/identity.

### 13.2. Enrollment Mechanisms

| Mechanism | Typical Target | Risks to Control |
|---|---|---|
| **MDM/UEM-integrated issuance** | Laptop/mobile fleets | Device attestation, profile permissions, private key protection, deprovisioning |
| **EST (RFC 7030)** | Device certificate enrollment over TLS | Bootstrap trust, enrollment authorization, client authentication |
| **SCEP** | Devices/MDM in supporting ecosystems | Challenge/authorization, profiles, deployment limits |
| **ACME (RFC 8555)** | Automated issuance via identifier challenges, esp. TLS server certs | Never use DNS validation to claim arbitrary workload identities |
| **Kubernetes CSR/`cert-manager`** | Cluster/system/service certs via controllers/issuers | RBAC, approval, SAN scope, Secret access |
| **SPIRE Workload API** | Workload X.509-SVID/JWT-SVID | Node/workload attestation, selectors, socket access |
| **Cloud workload identity** | Workloads obtaining platform credentials/identities | Many emit tokens rather than certs; distinguish clearly |
| **Factory provisioning/secure element** | IoT/OT with factory keys | Supply-chain trust and fleet onboarding workflows |

**No single protocol fits every scenario.** Choose according to threat model, device manageability, workload churn, hardware support, and operational constraints.

## 14. Private Keys: Identity's Most Sensitive Asset

**Certificates are relatively public data**, whereas **private keys** require strict protection. An unexpired certificate whose private key leaked allows unauthorized parties to authenticate as that identity unless blocked by other controls.

### 14.1. Where to Store Keys?

| Location | Use Case | Required Controls |
|---|---|---|
| **TPM / hardware-backed key store** | Compatible laptops/servers | Non-exportable keys where possible, binding, lifecycle management |
| **Secure element / HSM** | IoT gateways, CA signing keys, appliances | Export blocking, signing command authorization, auditing |
| **OS keystore** | Desktop/mobile/server | Access permissions, profile isolation, protected backup/recovery |
| **Kubernetes Secret/volume** | Workloads without HSM/agent memory | RBAC, encryption at rest, narrow mount scope, safe reload |
| **Workload identity agent memory/API** | Short-lived X.509-SVIDs | Protect Unix socket/API, process boundaries, fast rotation |
| **Application file** | Legacy setups | Tight file permissions; keep out of images/git/logs |

### 14.2. Never “Copy One Certificate Across All Devices”

When multiple devices share **one private key and certificate**, losing one device compromises the whole fleet and logs cannot tell devices apart. Issue **unique identities** per asset/workload instance or designed scope so individual peers can be isolated/revoked cleanly.

### 14.3. Dangerous Mistakes

- Committing **`.key`, `.p12`/`.pfx` with private keys** to git or container images.
- Printing private keys, enrollment tokens, or passphrases in logs, CI artifacts, or tickets.
- Granting world-readable filesystem permissions to private keys.
- Sharing one identity across multiple workloads “to avoid writing policies.”
- Leaving unencrypted key backups or forgetting key deletion on decommission.
- Disabling peer certificate verification to silence chain errors.

**Public keys/certificates may be shared for inspection; private keys must never accompany CSRs to a CA in standard workflows.**

## 15. EKU, SAN, and Purpose-Specific Certificate Profiles

Certificates must match both **identity type** and **intended usage**.

| Profile | Common SAN/Identity | Typical Appropriate EKU | Verifying Party |
|---|---|---|---|
| **Web/API server** | `DNS:api.example.com` | `serverAuth` | Browser, HTTP client, API gateway |
| **mTLS client** | Service URI ID or DNS per policy | `clientAuth` | Server/proxy enforcing client cert |
| **EAP-TLS device/client** | Device identity per PKI | `clientAuth` per profile | EAP server/RADIUS |
| **VPN TLS server** | `DNS:vpn.example.com` | `serverAuth` per profile | VPN client |
| **VPN client/peer** | Device/user identity per VPN policy | Depends on protocol/profile, often `clientAuth` | VPN gateway |
| **Intermediate CA** | CA identity | `CA:TRUE`, `keyCertSign`, proper constraints | Path-building verifier |
| **Code signing** | Signer identity per policy | `codeSigning` | Code/package verifier |

**Avoid reusing the same leaf cert across `serverAuth`, `clientAuth`, EAP-TLS, code signing, and VPN.** Purposes and security boundaries differ and often justify separate issuing CAs, trust bundles, and lifecycles. Deliberate **dual-use certificates** are valid in select designs when intentionally scoped and audited, never as a lazy default.

### 15.1. SAN Hostname Is Mandatory in Modern Clients

When a client connects to **`api.example.com`**, confirm the cert contains a matching **DNS SAN** per proper name-validation rules. Relying on **`Subject CN`** alone violates modern TLS practice.

When a client expects a **SPIFFE URI ID**, it must match the exact **URI SAN**. A cert carrying the right URI SAN from an unauthorized trust domain must still be rejected.

## 16. Lifecycle: Issuance, Renewal, Key Rotation, Revocation, and Retirement

Mature PKIs run **automated lifecycles** rather than reacting manually near expiration.

~~~mermaid
flowchart LR
    A[Identity approved] --> B[Generate key + CSR]
    B --> C[Issue certificate]
    C --> D[Distribute + activate]
    D --> E[Monitor expiry + usage]
    E --> F[Renew or rotate before expiry]
    F --> G[Overlap old/new trust where required]
    G --> D
    E --> H[Revoke/expire/decommission]
    H --> I[Invalidate access + remove key/trust]
~~~

### 16.1. Renewal vs. Key Rotation

- **Renewal** may issue a new cert for the existing public key or a fresh key, depending on platform/policy.
- **Key rotation** creates and activates a new key pair, limiting exposure of aging keys.
- **Trust bundle rotation** swaps/updates CAs trusted by clients; requires **trust overlap** and scope control.
- **Certificate expiration** ends time validity, yet never replaces active incident response for **compromised credentials** prior to expiry.

### 16.2. Why Are Short-Lived Certs Helpful?

Short-lived workload certificates cap how long a leaked credential remains usable—**provided** issuance, policies, and clients operate reliably. However, short lifetimes increase issuance frequency and demand:

1. Highly available CAs/issuers with capacity and tuned rate limits.
2. Clients/sidecars hot-loading new certs **before expiry** without disruptive restarts.
3. Accurate clocks across components and rotation overlap buffers.
4. Early alerts on issuance/rotation failures.
5. Synchronized trust bundle and permission updates.

No single TTL suits all environments: offline IoT devices, powered-off laptops, managed servers, and ephemeral pods have very different constraints.

## 17. Revocation: CRL, OCSP, and Short-Lived Certificates

**Revocation** declares a certificate untrusted prior to expiration—e.g., lost device, deleted identity, or suspected private-key leak.

### 17.1. Common Mechanisms

| Mechanism | Role | Limitations |
|---|---|---|
| **CRL (Certificate Revocation List)** | CA publishes list of revoked serials/certs | Clients need fresh CRLs; large lists or offline nets pose challenges |
| **OCSP** | Queries certificate status per supported protocol | Network/reliability, caching, failure behavior when responder errors |
| **OCSP stapling** | Server supplies signed status response in TLS where supported | Client support/requirements vary; does not replace all revocation checks |
| **Short-lived certificates** | Limits exposure window without instant revocation | Does not fully replace incident response or session termination |
| **Identity deny/revoke at CA/agent/gateway** | Blocks reissuance and cuts access | Must be enforced at the right systems and active sessions |

**Never assume all TLS clients automatically check CRL/OCSP.** Many libraries and workload stacks check only chain/expiry/SAN without online revocation checks by default. Evaluate products, network paths, **fail-open/fail-closed** risk trade-offs, and cert lifetimes.

### 17.2. Revocation Does Not Immediately Cut Open Sessions

Established mTLS connections can persist until disconnected or re-evaluated by policy/runtime. On key compromise, combine **identity/cert revocation/denial, session termination, key rotation, IAM revocation, and active connection audits** as supported by your platform.

### 17.3. Offline Devices

IoT/OT or mobile devices may stay offline, missing updated trust bundles or CRLs. Specify explicit offline-duration limits, certificate TTLs, secure bootstrap recovery, and failover policies—never disable checks “so devices always stay online.”

## 18. CA and Trust-Domain Rotation Workflow

Botched root or intermediate CA rotations can break **all EAP-TLS/VPN/mTLS connections simultaneously**. Separate the steps cleanly:

1. **Distribute the new trust anchor/bundle** to verifiers first.
2. **Pilot issuing leaves from the new CA** across diverse platforms and zones.
3. **Shift issuance** to the new CA in phases, keeping overlap where policy allows.
4. **Monitor chain building, PKIX validation, and mTLS failures** on clients and servers.
5. **Retire trust in the old CA** only after all leaves/devices migrate, except during emergency compromise.

### 18.1. Risks of Inconsistent Trust Bundles

| Component | Potential Failure |
|---|---|
| EAP-TLS laptop | OS/MDM lacks new CA, failing to verify RADIUS server |
| VPN client | Profile trusts only old CA, failing gateway connect |
| Service mesh sidecar | Desynced trust bundles break mTLS between old and new pods |
| Offline IoT | Misses new intermediate/root; needs dedicated recovery path |
| Cloud public endpoint | Regions serve mismatched chains, causing regional client errors |
| API gateway | Over-broad trust bundle or weak SAN check accepts unintended workloads |

**Cross-signing and multiple trust paths** ease transitions in some PKIs while raising complexity. Never assume every client builds the exact same chain.

## 19. Threat Modeling Device and Workload Certificates

| Asset | Risk | Countermeasures |
|---|---|---|
| **Root/intermediate CA key** | Compromise enables forged certificates | HSM, least privilege, offline root where fit, key ceremonies, audit |
| **Enrollment token/credential** | Requesting certs for unauthorized identities | Short-lived bootstrap credentials, attestation, approval, rate limits |
| **Device private key** | Device impersonation if key copied | TPM/secure element, non-exportable keys where supported, deprovisioning |
| **Workload private key/Secret** | Service spoofing, lateral movement | RBAC/namespace/agent isolation, short-lived certs, rotation |
| **SAN/EKU policy** | Over-privileged multi-purpose/multi-ID certs | Issuance constraints, approvals, profile linting |
| **Trust bundle** | Unauthorized CA injected, trust domain widened | Signed/config-controlled rollout, inventory, drift monitoring |
| **mTLS authorization** | Accepting any client cert under shared root | Exact service identity check + service ACLs |
| **Time/revocation** | Expired/revoked certs used improperly | NTP, revocation strategy, session revocation |
| **Application endpoint** | Valid cert yet user/API unauthorized | Application authorization, tokens, least privilege |
| **Network segmentation** | Valid-cert workload still reaches unneeded DB/Mgmt | Firewalls, security groups, microsegmentation, NAC |

### 19.1. System-Level STRIDE

- **Spoofing:** attacker uses leaked private key or flawed enrollment to assume a valid identity.
- **Tampering:** altering trust bundles, CA configs, CSR approvals, or identity validation policies.
- **Repudiation:** missing issuance/revocation logs obscure who requested or approved a cert.
- **Information disclosure:** `.key`/PFX in backups/logs; unprotected user/device metadata.
- **Denial of service:** simultaneous cert expirations, CA outages, clock drift, downed revocation backends.
- **Elevation of privilege:** leaf issued CA privileges or overly broad authorization roles.

Not every failure stems from an attacker; **misconfiguration, expiration, or broken automation** can produce identical outages.

## 20. Layered Architecture for Device/Workload Certificates

Example enterprise using Enterprise Wi-Fi for staff, admin VPN, cloud Kubernetes, and APIs:

~~~mermaid
flowchart TB
    ROOT[Offline/Protected Root CA] --> ICA1[Device Issuing CA]
    ROOT --> ICA2[Workload Issuing CA]
    ICA1 --> MDM[MDM/UEM Device Enrollment]
    MDM --> DEV[Laptop / Mobile / IoT]
    DEV --> WIFI[802.1X AP + RADIUS]
    DEV --> VPN[VPN Gateway + MFA]
    ICA2 --> WA[Workload Identity Agent / Issuer]
    WA --> O[Orders service]
    WA --> I[Inventory service]
    O -->|mTLS + service authorization| I
    WIFI --> FW[Network Segmentation / Firewall]
    VPN --> FW
    FW --> API[Approved Internal APIs]
    FW --x DB[Direct DB / Management access]
    ICA1 -. issuance/revocation audit .-> SOC[SOC / SIEM]
    ICA2 -. rotation/validation audit .-> SOC
    WIFI -. NAC decisions .-> SOC
    VPN -. VPN/Auth decisions .-> SOC
~~~

### 20.1. Design Principles

1. **Separate identities by purpose:** device CAs, workload CAs, public HTTPS CAs, and admin certs should not share privileges by default.
2. **Segment networks:** guest Wi-Fi, employees, IoT, APIs, DBs, and management reside in appropriate zones.
3. **Assign every cert an owner:** asset, workload, service, or team with a defined rotation cadence.
4. **Scope verifier trust:** accept only necessary issuers, SANs, EKUs, and policies.
5. **Authentication is not authorization:** after mTLS/EAP-TLS passes, NAC/firewalls/IAM/apps still decide access.
6. **Ensure changes have rollbacks:** especially CA roots, profiles, and central issuers.
7. **Maintain observability:** issuance failures, expired certs, cert validation, anomalous identity use, revocations.

### 20.2. Limits of a Hierarchical CA Tree

A CA tree alone does not guarantee secure enforcement. If an API server trusts the root without inspecting identities, **every valid cert from every intermediate under that root** becomes an accepted client. Enforce trust policies and authorization **at every relying party**, not just on architecture slides.

## 21. Policy-as-Code Sample for Device and Workload Identity

~~~yaml
# Design pseudocode; not direct config syntax for CA, SPIRE, or WLC.
pki_identity_policy:
  owner: "Network Security / Platform Security"
  trust_domains:
    devices: "devices.example"
    production_workloads: "prod.example"
    staging_workloads: "staging.example"

  issuing_profiles:
    device_eap_tls:
      issuer: "Device-Issuing-CA"
      key_origin: "hardware-backed-when-supported"
      eku: ["clientAuth"]
      san_source: "verified-device-inventory"
      enrollment: "MDM/UEM-with-approval"
      unique_identity_per_device: true
    workload_mtls:
      issuer: "Workload-Issuing-CA"
      key_origin: "controlled-workload-agent"
      eku: ["clientAuth", "serverAuth"]
      identity_source: "attested-workload-registration"
      san_type: "URI"
      rotation: "automatic-before-expiry"
      unique_identity_per-service-scope: true

  validators:
    eap_tls:
      trusted_issuers: ["Device-Issuing-CA"]
      require_expected_device_identity: true
      map_to_nac_role: true
      default_access: "deny"
    inventory_api:
      trusted_domain: "prod.example"
      require_client_mtls: true
      allowed_callers:
        - "spiffe://prod.example/ns/orders/sa/orders-api"
      default_access: "deny"

  key_management:
    export_private_keys_by_default: false
    never_store_keys_in_source_control: true
    audit_key_access: true

  lifecycle:
    alert_before_expiration: true
    automatic_rotation: true
    revocation_and_session_termination_runbook: true
    trust_bundle_overlap_during_planned_rollover: true

  operations:
    log_certificate_issuance: true
    test_revocation_behavior: true
    review_trust_anchor_scope: true
    require_change_approval: true
~~~

**Note:** In X.509, a workload profile acting as both TLS server and TLS client may require **EKU `serverAuth` + `clientAuth`** per product and policy. In SPIFFE/X.509-SVID systems, enforce EKU and validation details per the SPIFFE spec; never copy pseudocode tables verbatim as rigid mandates for every CA.

## 22. Read-Only Certificate Inspection with OpenSSL

Run these commands on public certificate files or authorized endpoints. **Never export private keys or disable certificate validation.**

### 22.1. Inspecting a Leaf Certificate

~~~bash
# leaf.crt is an authorized public PEM certificate for a device/service.
openssl x509 -in leaf.crt -noout -text

# Check expiration dates
openssl x509 -in leaf.crt -noout -dates

# Check issuer, subject, serial, and fingerprint
openssl x509 -in leaf.crt -noout -issuer -subject -serial -fingerprint -sha256

# Check SAN if OpenSSL version supports -ext
openssl x509 -in leaf.crt -noout -ext subjectAltName
~~~

A **SHA-256 fingerprint** identifies a certificate file in logs/records, **not an authorized application identity**. Verify chain and SAN/role; avoid relying on manual fingerprints as the sole authorization check without lifecycle management.

### 22.2. Checking Chain and Purpose

~~~bash
# Lab-prepared trust bundle root-ca.pem and intermediate-ca.pem.
# -purpose sslclient/sslserver follows OpenSSL PKIX semantics.
openssl verify -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem -purpose sslclient leaf.crt

openssl verify -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem -purpose sslserver server.crt
~~~

This checks only **part of certificate chain/purpose** and does not prove expected app identity. For HTTPS servers, validate **hostname**; for SPIFFE, validate **URI SAN and trust domain** in supporting libraries/policies.

### 22.3. Testing TLS Server and Hostname

~~~bash
# Observe TLS server certificate with SNI and hostname validation.
# Replace service.example.com with an authorized hostname.
openssl s_client -connect service.example.com:443 \
  -servername service.example.com \
  -verify_hostname service.example.com \
  -verify_return_error </dev/null
~~~

**Never use** `-verify 0`, `-k`, or trust-all configs to report success. On failure, troubleshoot hostname, certificate chain, system time, trust store, and TLS config—never disable validation.

## 23. Testing mTLS Flows Without Exposing Private Keys

Real mTLS clients need both a certificate **and** private key to complete handshakes. Never copy production keys onto an investigator's laptop or chat to run tests. Instead:

1. Use a **test workload** granted its own test identity.
2. Inspect **client/server TLS termination logs**: peer identity, chain status, SAN/EKU, authorization decision.
3. Run **identity-aware platform/mesh clients** or integration tests invoking keys inside agents/HSMs without export.
4. Test both **allowed callers and denied callers** on test endpoints.
5. Correlate session IDs/request IDs between TLS handshakes and API authorization.

### 23.1. Test Scenarios

| Caller | Server | Certificate | Expected Result |
|---|---|---|---|
| `orders/prod` | `inventory/prod` | Valid X.509-SVID, expected ID | mTLS passes; API allows per role |
| `reporting/prod` | `inventory/prod` | Valid cert yet absent from allowlist | TLS may authenticate; **authorization denies** |
| `orders/staging` | `inventory/prod` | Valid cert in staging trust domain | Rejected unless production explicitly trusts/allows it |
| `orders/prod` | `inventory/prod` | Expired leaf | TLS validation fails |
| `orders/prod` | `inventory/prod` | Wrong EKU/SAN per profile | Validation/identity check fails |
| No client certificate | `inventory/prod` | Server enforces mTLS | Handshake/authentication fails |

**Never inject bad certificates or attack handshakes in production to test**; use authorized staging/lab environments and organization-owned devices.

## 24. Windows, macOS, Mobile, and Device Certificate Stores

### 24.1. Windows

Windows Certificate Stores divide into **CurrentUser** and **LocalMachine**. Read-only PowerShell commands:

~~~powershell
# List certificates in the local machine Personal store
Get-ChildItem Cert:\LocalMachine\My |
  Select-Object Subject, Issuer, Thumbprint, NotBefore, NotAfter

# View system trusted roots (without adding or removing CAs)
Get-ChildItem Cert:\LocalMachine\Root |
  Select-Object Subject, Thumbprint, NotAfter

# Filter certificates expiring soon
$cutoff = (Get-Date).AddDays(30)
Get-ChildItem Cert:\LocalMachine\My |
  Where-Object { $_.NotAfter -lt $cutoff } |
  Select-Object Subject, NotAfter, Thumbprint
~~~

**Note:** seeing a certificate in the store **does not prove its private key remains usable**, its EKU fits, or NAC permits the device's role. Check enrollment status, key permissions, and system authentication logs.

### 24.2. macOS / iOS / Android

These platforms maintain **keychains/keystores** and dedicated certificate tools. MDM pushes certificate/trust profiles, often generating keys on-device or in hardware where supported. **Never ask users to export private keys** to debug Wi-Fi/VPN; inspect diagnostics/MDM logs and profile states per procedure.

### 24.3. Device Identity Should Not Rely on One Subject CN Field

Profiles may place machine or user names in Subject CN, yet admins must verify **authorized issuer, SAN/profile, ownership, asset ID, and enrollment state**. Hostnames/serials change and devices get reassigned; sync lifecycles with inventory.

## 25. Cloud and Workload Identity: Avoiding Long-Lived Secrets

Clouds offer **managed identities / workload identities / instance roles / service-account federation**. Not all emit X.509 certificates; many issue **short-lived tokens** for calling cloud APIs.

### 25.1. Combining PKI and Cloud Identity

For example, a cloud workload may:

- Use **cloud-native workload identity** to access a secret manager or cloud APIs.
- Use an **mTLS certificate** when calling other internal services.
- Enforce **application authorization** for end-user requests.
- Enforce **network segmentation/security groups** to bound data and routes.

**Never treat cloud tokens as TLS certificates** or paste tokens into SAN/Subject fields. Each credential type has distinct verifiers and threat models.

### 25.2. Metadata/Identity Endpoint Risks

If a workload suffers SSRF or a container gains unauthorized reachability to the node's metadata/identity endpoint, it can steal unintended credentials via misconfiguration. Enforce **IMDS hardening, workload isolation, least privilege, and IAM policies**. Certificates/mTLS authenticate services, yet cannot fix broken cloud IAM permissions.

### 25.3. Multi-Account/Multi-Cluster

When clusters or cloud accounts share a CA/trust domain, specify explicitly which identities are trusted and which actions are permitted. Never turn a shared root into a **blanket cross-cluster access pass** for all workloads.

## 26. IoT/OT: Certificates for Long-Lived, Intermittently Connected Devices

IoT/OT devices have long lifespans, limited compute, and may stay **offline for weeks or months**. Unlike Kubernetes pods living minutes, they struggle to receive fresh CA bundles or certificates.

### 26.1. Design Decisions

| Decision | Considerations |
|---|---|
| **Factory identity** | Does the manufacturer provision a birth identity? Is the supply chain trusted? |
| **Secure element** | Can private keys be generated/stored non-exportably? |
| **Bootstrap** | How does the device onboard initially without a shared password? |
| **Certificate TTL** | Online/offline cycles, maintenance SLAs, auto-renewal capability |
| **Trust rollover** | Can the device receive new trust anchors before old roots expire? |
| **Recovery** | If a cert expires offline, how does it recover securely with scoped privileges? |
| **Decommission** | When sold/transferred, are keys wiped and identities revoked? |
| **Network restrictions** | Can the device reach only authorized brokers and management services? |

### 26.2. Never Share One Device Cert Across a Production Line

One shared certificate/key across an entire fleet prevents revoking a single stolen or compromised unit. If legacy limits force sharing, document **residual risk, network compensating controls, replacement timelines, and ownership**, never treating it as an ideal state.

### 26.3. Network Defenses Remain Mandatory

In OT/IoT, mTLS never replaces **segmented firewalls, NAC, IDS/IPS, DNS policies, and anomaly monitoring**. A camera with a valid certificate must still be blocked from reaching HR databases or management subnets.

## 27. PKI Monitoring and Auditing

### 27.1. Telemetry Sources

| Source | Data to Track | Objective |
|---|---|---|
| **CA/Issuer** | Issuance/denials, CSR approvals, requested SANs, serials, profiles, operators | Catch misissuance or unauthorized certs |
| **MDM/NAC/RADIUS** | Device certs, EAP-TLS failures, role/VLAN, revocations, posture | Track network-admitted devices |
| **VPN** | Certificate auth, user MFA/sessions, peer identities | Correlate device and user roles |
| **Service mesh/SPIRE** | SVIDs issued/rotated, workload selectors, trust bundle state | Measure identity lifecycle and drift |
| **TLS proxy/API gateway** | Cert validation results, peer identities, policy allow/deny | Audit mTLS and authorization |
| **Kubernetes** | CSR/`cert-manager` events, Secret lifecycles, RBAC/audit | Catch unauthorized cert issuance/mounts |
| **Cloud IAM** | Workload token roles, instance identities, service permissions | Separate cloud identity from TLS identity |
| **Firewall/NDR/IDS** | Source/dest, lateral flows, anomalous egress | Monitor network paths beyond mTLS |
| **Inventory/IPAM/CMDB** | Asset owners, service owners, lifecycle states | Catch orphaned unowned certs |

### 27.2. Key Metrics and Alerts

- **Expiring certificate counts** by owner, issuer, environment, and app; warn ahead of required action lead time.
- **Renewal/rotation failure rates** and issuance-to-activation lag.
- **mTLS handshake failures** broken down by expired, unknown CA, wrong SAN/EKU, missing client cert, or policy deny.
- **Identity mismatches** between requested SPIFFE IDs and attested workload selectors.
- **CA/issuer modifications, unauthorized issuance, trust bundle drift**.
- **Revocation latency** from revocation decision to enforcement points denying connections.
- **Rate of endpoints accepting wrong identities** in negative tests.
- **EAP-TLS/VPN auth errors** paired with user-facing network availability.
- **Share of workloads/devices using shared keys/certs against policy**.

**Low TLS errors do not prove sound policy**: a server **skipping client cert checks** or **trusting any cert under one CA** produces few errors while leaving major security gaps.

### 27.3. Avoid Sensitive Data Leaks in Logs

Never log private keys, passphrases, bootstrap tokens, PKCS#12 files containing private keys, JWTs, or CSR secrets. Log only needed metadata: **issuer, serial, fingerprint, approved SAN identity, expiry, policy decision, and session ID** under organizational retention and access rules.

## 28. Device and Workload Certificate Deployment Runbook

### Step 1 — Inventory and Classify

Inventory devices, workloads, services, TLS endpoints, CAs, trust stores, profiles, owners, lifecycles, environments, secret storage, and network zones. Separate public Web PKI, device EAP-TLS/VPN, and workload mTLS.

### Step 2 — Define Trust Boundaries

Select distinct CAs/trust domains per risk tier, define **exact permitted identities**, and specify SAN/EKU rules. Only authorized principals may register hostnames, device IDs, or SPIFFE IDs.

### Step 3 — Design Bootstrap and Issuance

Pick MDM/EST/SCEP/ACME/`cert-manager`/SPIRE per target class. Protect private keys on endpoints, enforce suitable attestation/approvals, and scope CA rights.

### Step 4 — Configure Verifiers and Authorization

On Wi-Fi/VPN, clients/servers validate exact identities and chains; NAC/gateways assign roles. On workloads, mTLS peers verify **exact service identities**, then proxies/APIs enforce authorization. Apply matching firewalls/microsegmentation.

### Step 5 — Pilot with Negative Testing

Test valid certs with **authorized roles** and valid certs with **unauthorized roles/trust domains**. Test expired certs, missing client certs, wrong server hostnames, untrusted CAs, and rotations. Keep test credentials out of production unless explicitly approved.

### Step 6 — Canary/Rollback Deployment

Roll out trust bundles, certs, and verifier policies in an order preserving safe overlap. Monitor EAP-TLS, VPN, mTLS handshakes, request success, error budgets, and IAM decisions.

### Step 7 — Automate and Audit

Establish automated renewal/rotation, revocation, trust bundle rollovers, decommissioning, key-compromise drills, owner reviews, and audits. Re-test regressions after upgrading meshes, clouds, CAs, MDMs, VPNs, or gateways.

~~~mermaid
flowchart TD
    A[Inventory + roles + trust domains] --> B[Issuance policy + key protection]
    B --> C[Deploy trust bundles + enrollment]
    C --> D[Test chain/SAN/EKU + positive/negative authorization]
    D --> E{All critical clients work and unauthorized clients denied?}
    E -- No --> F[Fix profile/issuer/verifier; rollback if needed]
    F --> C
    E -- Yes --> G[Canary rollout + monitoring]
    G --> H[Auto renewal/rotation + incident drills]
    H --> I[Decommission, audit, drift review]
    I --> A
~~~

## 29. Runbook for Compromised or Misissued Certificates

### Hypothetical Scenario

The SOC detects a **workload identity** potentially used from a node outside its authorized runtime zone. Meanwhile, service inventory spots a certificate-valid caller outside the service group permitted to call a sensitive API.

### Phase 1 — Verify and Scope

1. Identify **issuer, serial, SAN/SPIFFE ID, key ID (if any), timestamps, workload/host**, and owner.
2. Review CA/issuer logs, node attestation, workload registration, API gateway, and mTLS session logs.
3. Determine if the cert is unexpired, copied, HSM/access key compromised, or merely a **broken authorization policy**.
4. List sessions/flows using that identity without assuming every call accessed data.
5. Preserve evidence per procedure, **never copying suspected compromised private keys onto investigation hosts**.

### Phase 2 — Stop Credential Reuse

- **Isolate affected workloads/devices** as narrowly as possible without causing broad outages.
- **Revoke or deny the identity/certificate** at issuer/gateway/authorization layers as supported.
- **Block reissuance** caused by faulty attestation/enrollment policies.
- **Rotate private keys/certificates** to fresh keys and update trust/policies as required.
- **Terminate sessions** or force reauthentication where supported.
- If an intermediate/root CA is suspected compromised, trigger the **CA compromise plan**, not merely a leaf revocation.

### Phase 3 — Verify

Verify **authorized identity flows succeed**, wrong-identity certs fail, old certs are blocked per revocation strategy, and service SLIs remain healthy. Confirm endpoints/mTLS proxies do not **fail open** or skip client cert checks if the identity control plane drops.

### Phase 4 — Post-Incident Review

Pinpoint failures across **key exposure, insecure Secrets, issuance privileges, registration selectors, SAN checks, overly broad trust bundles, or app authz**. Assign owners and deadlines; add negative tests, rotation checks, and audits.

## 30. Real-World Diagnostic Scenarios

### Scenario A — Laptop Has Cert Yet Fails Wi-Fi EAP-TLS

**Symptom:** laptop received device cert from MDM, yet RADIUS logs auth failure.

**Investigation:** check cert expiration, private key usability, `clientAuth` EKU and SAN/profile, laptop trust of EAP server, RADIUS trust of device CA, revocation status, and NAC authorization. **Never disable server certificate validation** to make it connect.

### Scenario B — Service Has Right CA Cert Yet API Denies Access

**Symptom:** `orders` holds a cert under the workload CA, TLS handshakes succeed, and the `inventory` API returns 403.

**Analysis:** This may be a **proper authorization deny**: `orders` is missing from the caller allowlist or lacks permission for that action. Verify exact SPIFFE ID, environment, and API policy before opening rules.

### Scenario C — Pods Restarting or Failing Post-Rotation

**Symptom:** `cert-manager`/SPIRE issued a fresh certificate, yet app pods keep serving the old cert until expiration.

**Analysis:** Check volume update mechanics, proxy reloads, app TLS context caching, file watchers, and the gap between updated Secrets on disk and **processes holding old certs/keys in memory**. Fix rotation integration and test pod scaling/failover.

### Scenario D — Staging Trust Bundle Leaked into Production

**Symptom:** production API accepts mTLS calls from staging workloads.

**Analysis:** Audit trust bundles and authorization. **Sharing a CA or passing chain validation is never sufficient** for staging to call production; isolate trust domains and enforce exact service identities.

### Scenario E — Unexpired Cert Yet Client Reports Unknown CA

**Symptom:** certificate dates are valid, yet browsers/meshes warn of an untrusted issuer.

**Analysis:** New root/intermediate has not rolled out to clients or the server omits intermediates; alternatively, the client rightly rejects an out-of-policy CA. Check chain and trust store rather than “trusting all certificates.”

### Scenario F — IoT Device Lost with Months Left on Certificate

**Symptom:** a camera/IoT unit leaves management custody while its device cert remains unexpired.

**Analysis:** Revoke/deny at the broker, drop active sessions, update inventory, lock re-enrollment, and check key compromise scope—never simply wait for expiry.

### Scenario G — Two Microservices Share One Private Key

**Symptom:** to simplify CI, an app team mounts the same PFX across two environments.

**Analysis:** Services cannot be distinguished by certificate, and compromising one compromises both. Split into distinct identities, automate issuance, lock down Secret RBAC, rotate the shared key, and revoke per policy.

### Scenario H — mTLS from Trusted Client Yet Unauthorized User

**Symptom:** API verifies only the mTLS client certificate, then serves any user's records.

**Analysis:** Workload mTLS authenticates the **calling service**, not user/tenant/object authorization. Enforce end-user auth and data-level permissions at the app layer to prevent BOLA/IDOR vulnerabilities.

### Scenario I — New RADIUS Server Cert Breaks Some Laptops

**Symptom:** RADIUS receives a fresh certificate and a subset of laptops drop off Wi-Fi.

**Analysis:** Device profiles pin/trust only the old issuing CA, expected server name changed, or the chain omits an intermediate; roll out updated trust bundles and accurate server names ahead of cutover. Never weaken server validation across the fleet.

### Scenario J — Very Short-Lived Certs Yet CA Unavailable

**Symptom:** workloads fail renewal in unison and mTLS errors spike as certs expire.

**Analysis:** Short-lived certs curb key-misuse duration while increasing issuer dependency. Engineer CA HA, monitor renewal lead times, configure retries/backoff, and maintain controlled emergency recovery—never accept expired certs via trust-all.

## 31. Safe Testing Matrix

All tests must use **labs or organization-owned, approved assets and test identities**. Never request certificates for others' identities, export production private keys, or turn off TLS validation to force “green” results.

| ID | Context | Expected Outcome | Evidence |
|---|---|---|---|
| **T-01** | Device EAP-TLS with valid profile-compliant cert | Authenticates cleanly; NAC assigns proper VLAN/role | RADIUS/MDM/port logs |
| **T-02** | Expired device cert | Rejected as invalid identity | EAP-TLS validation error |
| **T-03** | EAP server cert wrong name/trust | Client rejects server per policy | Supplicant logs |
| **T-04** | Revoked device, fresh session | Rejected per revocation strategy | Gateway/CA logs |
| **T-05** | Valid VPN client cert yet missing MFA | Access denied per MFA policy | IdP/VPN logs |
| **T-06** | Valid Employee VPN device reaching Management | Denied by network authorization | Firewall logs |
| **T-07** | `Orders/prod` → `Inventory/prod` mTLS | Mutual auth passes; authorized API allowed | Mesh/API logs |
| **T-08** | `Reporting/prod` valid cert yet unauthorized for API | Authorization denies | Exact identity/policy log |
| **T-09** | `Orders/staging` → `Inventory/prod` | Denied absent explicit trust/allow | Trust domain + deny log |
| **T-10** | Client cert missing/wrong EKU | Verification fails per profile | TLS/server logs |
| **T-11** | Server cert wrong DNS SAN | Client rejects hostname | TLS verification error |
| **T-12** | Workload URI SAN mismatches expected identity | Peer rejects | Peer identity validation |
| **T-13** | Server uses wrong trust bundle | Fails closed without trust-all fallback | Proxy/app logs |
| **T-14** | Certificate rotated before expiry | Zero downtime; new cert loaded cleanly | Issuer, proxy/app logs |
| **T-15** | New cert issued yet process serves old cert | Alert triggers or reload fixes cleanly | Process TLS state, cert expiry |
| **T-16** | Root/intermediate migration with overlap | Legacy/modern clients keep working during cutover | Trust bundle diff + handshakes |
| **T-17** | CA rotated before clients receive new trust | Detected and stopped before outage | Canary failure and rollback |
| **T-18** | Revoked cert with open session | Session terminated per IR runbook | Session termination/audit |
| **T-19** | Attempt requesting out-of-scope cert in lab | Issuer/approver rejects | Request/approval audit |
| **T-20** | Workload fails required attestation | Denied SVID/credential | Attestation failure logs |
| **T-21** | Pod tries reading another pod's Secret | RBAC denies | Kubernetes audit |
| **T-22** | Simulated CA/issuer outage in lab | Early alert; services hold within SLO per runbook | Issuance metrics |
| **T-23** | Dual-stack IPv4/IPv6 against same mTLS endpoint | Identity verified consistently across IPs | TLS logs, routing, network policy |
| **T-24** | Partner trust domain federation | Only approved partner identities allowed | Trust/authorization logs |
| **T-25** | Device decommission | Keys/certs/trust revoked per policy | CMDB/MDM/CA audit |
| **T-26** | Out-of-policy shared certificate/key | Inventory/alert catches it; split planned | Fingerprint + owner audit |
| **T-27** | Unauthorized CA added to trust store | Drift detection alerts | Trust store inventory |
| **T-28** | Valid mTLS yet user lacks data permission | App returns 403/deny properly | User/tenant authz log |
| **T-29** | Renewal tested under lab clock skew | Time fault surfaced; validation kept intact | NTP, `notBefore`/`notAfter` |
| **T-30** | Network policy between workloads | Only required flows reach endpoints | Firewall/service mesh flow logs |

### 31.1. Test Both Allow and Deny

Never test only a valid certificate connecting successfully. **Negative tests**—such as “valid cert yet wrong role,” “valid CA yet wrong URI SAN,” and “service absent from allowlist”—catch **trust-all-under-root** policies and missing authorization.

### 31.2. Never Conclude from `openssl verify OK` Alone

Passing chain validation in OpenSSL **does not verify exact app identity, EKU, hostname, trust domain, or authorization**. Measure directly at the **real verifier** and network/app logs.

## 32. Common Misconceptions

| Misconception | Correction |
|---|---|
| **“Certificates contain the private key too.”** | Certificates hold the public key; private keys are kept separate. |
| **“Having an internal CA cert grants access to all services.”** | Must verify exact identity and authorization. |
| **“A device cert means the human user is authenticated.”** | Device and user are distinct identities. |
| **“Verifying the chain proves it's the right server.”** | Still need SAN/expected hostname/URI and matching purpose. |
| **“CN is the sole modern TLS name check.”** | SAN is central to modern hostname/identity verification. |
| **“mTLS replaces API authorization.”** | mTLS authenticates endpoints/services, not business data privileges. |
| **“One cert can be shared across every pod.”** | Shared keys widen blast radius and prevent per-pod revocation. |
| **“Short-lived certs need no session revocation.”** | Leaked keys work until expiry and open sessions persist. |
| **“Every TLS library checks CRL/OCSP automatically.”** | Verify actual client/server capabilities and policies. |
| **“Renewing a cert forces apps to reload it.”** | Processes/proxies often hold old certs in memory. |
| **“Rotating a CA only requires issuing new leaves.”** | Distribute trust bundles and test verifiers first. |
| **“Whatever SAN is in the CSR gets signed by the CA.”** | CAs/enrollment services must verify identity ownership. |
| **“Kubernetes service accounts are always X.509 certs.”** | Service accounts normally use tokens; X.509 workload identity requires dedicated tooling. |
| **“Cloud managed identity always issues TLS certs.”** | Many cloud services issue API tokens instead. |
| **“A SPIFFE ID in URI SAN lets the service call anywhere.”** | Trust domain validation and explicit service authorization remain required. |
| **“EAP-TLS only needs a client cert; server cert doesn't matter.”** | Supplicants must verify the exact EAP server identity/certificate. |
| **“If PKI works, firewalls/NAC aren't needed.”** | PKI is an authentication layer, not segmentation or access policy. |
| **“Zero TLS errors means everything is secure.”** | The system may simply be skipping peer checks or missing mTLS. |

## 33. Production Readiness Checklist for Device/Workload Certificates

- [ ] Classify **device certificates, workload identities, server TLS, VPN, EAP-TLS, and public/private PKI**.
- [ ] Assign owners to every CA, issuing profile, certificate, service, and device fleet.
- [ ] Document **trust anchors, intermediates, trust bundles, and allowed SAN identities** per verifier.
- [ ] Protect root/intermediate keys in HSMs/hardware or equivalent controls with auditing.
- [ ] Enforce profile-compliant **Basic Constraints, KU/EKU, SAN, and signature algorithms** on leaves.
- [ ] Never issue certs from unverified CSR claims; enforce attestation/approvals.
- [ ] Bind device enrollment to MDM/UEM/inventory without shared fleet certs.
- [ ] Enforce **EAP server cert/name checks** on laptops and exact client identity checks on RADIUS.
- [ ] Pair VPN device/user certs with MFA/posture per risk; never grant whole-network access post-TLS.
- [ ] Enforce exact service identity/URI SAN matching in workload mTLS, never chain-only trust.
- [ ] Isolate production/staging/partner trust domains; govern federation with explicit owners.
- [ ] Enforce service-to-service authorization at proxies/APIs with negative tests.
- [ ] Keep certs/private keys out of git/images/logs/tickets; lock down keystores/Secrets with RBAC.
- [ ] Review Kubernetes/`cert-manager`/SPIRE issuance scopes and identity registrations.
- [ ] Enable **automated renewal/rotation** and verify apps actually reload new certs before expiry.
- [ ] Alert on expiration, issuance failures, handshake errors, and trust bundle drift.
- [ ] Define clear revocation strategies for offline devices, CA outages, short-lived certs, and open sessions.
- [ ] Plan CA/trust bundle rotations with overlap, canary waves, rollback, and multi-platform tests.
- [ ] Maintain device decommissioning, workload deletion, role revocation, and key destruction workflows.
- [ ] Enforce network segmentation/firewalls/NAC/IDS across zones.
- [ ] Never use `-k`/`--insecure` or trust-all to mask production TLS errors.
- [ ] Log issuers, serials/fingerprints, identities, policy decisions, owners, and timestamps.
- [ ] Audit issuance rights, trust anchors, private-key access, and scheduled exceptions.
- [ ] Test both **allowed paths and must-deny identities/certs**, including IPv4/IPv6 and failover.
- [ ] Maintain incident runbooks for key compromise, revoked devices, cert outages, and CA compromise.

## 34. Self-Check Questions

**1. Does an X.509 certificate contain the private key?**  
No. Certificates hold the public key and signed attributes. Private keys are stored separately and protected by the endpoint.

**2. How does a device certificate differ from a user certificate?**  
A device certificate authenticates a machine/instance per enrollment policy; a user certificate authenticates a human principal under a distinct profile. An authenticated device does not mean the human user is authorized.

**3. Is a chain to a trusted root CA enough for mTLS?**  
No. You also need validity, matching KU/EKU, expected SAN/identity, proof-of-possession, and **authorization** for the caller/destination.

**4. Why must an EAP-TLS supplicant verify the RADIUS/EAP server certificate?**  
To avoid sending authentication exchanges to a rogue/untrusted server. Checks must cover both trust anchors and expected server identity.

**5. Why decouple service identity from pod IPs?**  
Pods/IPs shift and get reassigned, whereas identity represents the attested service/role context.

**6. What is a SPIFFE ID?**  
A URI identifying a workload within a trust domain, commonly carried in an X.509-SVID URI SAN or JWT-SVID per spec.

**7. Does SPIRE decide which services can call one another?**  
No. SPIRE issues attested identities, while service meshes, API proxies, or apps enforce authorization per policy.

**8. `cert-manager` renewed the Secret, yet the service still fails with expiry—why?**  
The app/proxy failed to reload the new cert/key into memory, or the Secret is not mounted/updated as expected.

**9. Do short-lived certificates eliminate revocation?**  
No. They bound credential lifetime, yet do not cut existing sessions or block reissuance of compromised identities.

**10. Do all TLS clients check CRL/OCSP automatically?**  
No. Check library/product behavior, network reachability, and fail-open/fail-closed policies.

**11. Why can rotating a root CA trigger massive outages?**  
Verifiers lacking the new trust anchor reject new leaves/chains; follow bundle distribution, overlap, and canary order.

**12. Why avoid one shared client cert across an IoT fleet?**  
Compromising one key compromises all units and prevents isolating/revoking single devices.

**13. Valid cert yet API returns 403—is TLS broken?**  
Not necessarily. TLS likely authenticated cleanly while application authorization denied access due to missing permissions.

**14. Can public HTTPS certs and workload certs be swapped interchangeably?**  
Not by default. Verifiers, SANs, EKUs, CAs, and lifecycles differ; maintain dedicated profiles and trust policies.

**15. Upon private-key compromise, what actions matter most?**  
Contain, revoke/deny identity per policy, rotate to new keys, cut active sessions if needed, block rogue issuance, investigate access scope, and fix exposure root causes.

## 35. References

- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): structure, chain/path validation, Basic Constraints, SAN, KU/EKU, and CRLs.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3, certificate authentication, and channel protection.
- [RFC 5216 — The EAP-TLS Authentication Protocol](https://www.rfc-editor.org/rfc/rfc5216): classic EAP-TLS concepts.
- [RFC 9190 — EAP-TLS 1.3: Using the Extensible Authentication Protocol with TLS 1.3](https://www.rfc-editor.org/rfc/rfc9190): EAP-TLS 1.3 client/server authentication model.
- [RFC 7030 — Enrollment over Secure Transport (EST)](https://www.rfc-editor.org/rfc/rfc7030): certificate enrollment over TLS.
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555): automated issuance/renewal via validation challenges.
- [RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP)](https://www.rfc-editor.org/rfc/rfc6960): querying certificate status.
- [RFC 8894 — Simple Certificate Enrolment Protocol (SCEP)](https://www.rfc-editor.org/rfc/rfc8894): SCEP certificate enrollment.
- [SPIFFE — Concepts](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity, SPIFFE ID, SVID, and trust bundles.
- [SPIRE — Documentation](https://spiffe.io/docs/latest/spire-about/spire-concepts/): node/workload attestation, Workload API, and issuance.
- [Kubernetes — Certificates and Certificate Signing Requests](https://kubernetes.io/docs/reference/access-authn-authz/certificate-signing-requests/): CSRs, approvers/signers, and cluster certificate management.
- [cert-manager — Documentation](https://cert-manager.io/docs/): automated issuance, renewal, and management via Issuers.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycles and protection.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity, access policies, and eliminating implicit network trust.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): reference governance for access control, audit, and key management.

**Takeaway:** Device and workload certificates automate machine authentication, yet remain secure only when **issuance verifies the rightful entity, private keys are guarded, verifiers enforce chain/SAN/EKU/trust-domain rules, and authorization limits service access**. Treat PKI as a **lifecycle system** spanning enrollment, renewal, rotation, revocation, auditing, and decommissioning, paired with **mTLS, EAP-TLS/VPN, NAC, firewalls, microsegmentation, IAM, and monitoring** for defense in depth.
