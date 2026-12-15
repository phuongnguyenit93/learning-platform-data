# Root CA, Intermediate CA, and Trust Store: Building Digital Certificate Chains of Trust in Networks

## 1. Big Picture

**Public Key Infrastructure (PKI)** is the collection of components, processes, and policies used to issue, distribute, verify, renew, and revoke **digital certificates** binding a public key to an identity or privilege. In networked systems, PKI supports TLS server authentication, device/user authentication in mTLS, EAP-TLS in enterprise Wi-Fi, certain VPN solutions, API gateways, and workload-to-workload connections.

Three core concepts:

- **Root Certificate Authority (Root CA):** the issuing entity/function at the top of a PKI hierarchy. A root certificate is typically *self-signed* and serves as a **trust anchor** when trusted by the verifying party per policy.
- **Intermediate CA (Issuing/Subordinate CA):** a subordinate CA whose certificate is signed by a higher CA and is authorized to issue further certificates **within the bounds** permitted by the certificate chain and policy. The root typically signs intermediates, while intermediates issue certificates to servers, clients, or further subordinate CAs.
- **Trust store:** the repository of **trust anchors or trust configurations** that software, devices, or operating systems consult when building and validating certificate chains. The same certificate can be trusted by application A yet rejected by application B because they use different trust stores.

In the **PKI and Certificates for Networks** chapter of **SECURITY_NETWORK_SECURITY**, understanding these three components underpins **connection protection**, VPN deployment, Wi-Fi 802.1X, firewalls, WAFs, DNS protection, network segmentation, and intrusion monitoring. An encrypted tunnel that authenticates the wrong server, or an application that trusts an unintended CA, still risks connecting to an untrusted endpoint.

**Example:** a client connects to a TLS VPN server at an approved domain name. The server presents a TLS certificate signed by an intermediate CA. The client validates signatures and constraints along the chain up to a configured trusted root, while verifying the **hostname** and certificate restrictions. If the client sees a validly signed certificate but fails to verify the hostname or lacks a suitable trust anchor, the connection does not satisfy server authentication requirements.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **root CA, intermediate CA, leaf/end-entity certificate, and trust anchor**.
2. Explain **certificate chains**, signature validation, *certification path* construction, and target identity verification.
3. Understand the meaning of **Basic Constraints, Key Usage, Extended Key Usage, SAN, AKI/SKI, pathLenConstraint, and Name Constraints**.
4. Distinguish **OS root stores, browsers, JVMs, containers, and application-specific CA bundles**.
5. Diagnose TLS failures caused by missing intermediates, wrong hostnames, expiration, wrong trust stores, or certificate revocation.
6. Design internal PKI operations: protecting root keys, separating issuing CAs, managing trust distribution lifecycles, rotation, revocation, and monitoring.
7. Apply chain-of-trust thinking to VPNs, 802.1X/EAP-TLS, mTLS, and network services without bypassing TLS verification.

## 2. What Is an X.509 Certificate?

An X.509 certificate is a data structure containing a **public key** and attributes digitally signed by a CA. Verification software uses the CA signature together with security rules to evaluate the validity of a certificate chain. The private key corresponding to a server/client's public key must be protected; **public certificates do not contain private keys**.

### 2.1. Common Fields

| Field | Meaning | What to Verify |
| --- | --- | --- |
| **Subject** | Name of the entity described by the certificate | Do not assume Subject CN alone is a valid TLS name |
| **Subject Alternative Name (SAN)** | DNS/IP or other identity types per profile | Must match target identity and connection method |
| **Issuer** | Identity of the signing CA | Only a hint to locate the CA; does not prove a valid signature |
| **Subject Public Key Info (SPKI)** | Subject's public key and algorithm | Key strength, algorithm, purpose constraints |
| **Signature algorithm/value** | How and what value the CA signed over the certified content | Verify using the appropriate issuer's public key |
| **Not Before / Not After** | Interval during which the certificate is accepted | Clock, timezone, validity across the entire chain |
| **Basic Constraints** | Whether the certificate may act as a CA | `CA:TRUE` for CAs, `CA:FALSE` for normal leaves |
| **Key Usage (KU)** | Permitted cryptographic key uses, if extension is present | CA signing certificates need `keyCertSign`; TLS leaves need appropriate KU |
| **Extended Key Usage (EKU)** | Extended purposes, such as `serverAuth`/`clientAuth` | Matches server/client profile per validation policy |
| **Authority Key Identifier (AKI)** | Aids identifying the upper-level CA key | Helps select the issuer when multiple certificates exist |
| **Subject Key Identifier (SKI)** | Identifies the subject's public key | Aids chain building; does not replace signature checks |
| **CRL Distribution Points / AIA** | Info for status lookup or locating the issuer | Revocation/chain fetching support depends on the client |
| **Certificate Policies** | Policy OIDs and issuance scope | Effective only if the verifier enforces policies |

A certificate with **Issuer = “Example Root CA”** does not prove it was truly issued by that root; **signature, issuer key, and trust chain** must be verified. Similarly, a matching CN is insufficient if the TLS profile requires SAN and the SAN does not match.

### 2.2. Leaf, Intermediate, and Root

| Certificate Type | Signed By? | Can Sign Other Certificates? | Where Typically Placed? |
| --- | --- | --- | --- |
| **Leaf / end-entity** | Intermediate CA or authorized CA by design | Normally **no**, `CA:FALSE` | VPN/TLS servers, websites, clients, devices |
| **Intermediate CA** | Root CA or higher-level intermediate | **Yes**, if CA/KU/path constraints and policy allow | CA issuing service, CA cert store, server chain |
| **Root CA certificate** | Usually **self-signed** | Can sign intermediates/other CAs within authority | Trust store or approved trust anchor distribution source |

**Self-signed** does not mean **trusted**. A self-signed certificate created by an unknown party does not automatically become a system-trusted CA. Trust begins when the verifier **configures a trust anchor**, not because Subject equals Issuer.

### 2.3. Distinguishing Digital Signing from Encryption

The CA uses the **CA private key** to sign certificates. The client uses the **CA public key** to verify the signature. This is distinct from TLS session keys protecting data in transit, or the server's private key used to prove key possession during TLS.

You do not need—and must never—send a root/intermediate private key to clients just so clients “trust” a certificate. Clients only need the **appropriate public certificate/trust anchor** and chain verification capability.

## 3. The Root → Intermediate → Leaf Hierarchy

~~~mermaid
flowchart TD
    ROOT["Root CA<br/>Trust anchor configured by client"]
    ICA["Intermediate / Issuing CA<br/>Signed by Root, CA:TRUE"]
    LEAF1["Leaf: vpn.lab.example<br/>SAN, serverAuth, CA:FALSE"]
    LEAF2["Leaf: radius.lab.example<br/>SAN, serverAuth, CA:FALSE"]
    LEAF3["Leaf: client or workload<br/>Matching clientAuth profile"]
    ROOT -->|"Signs subordinate CA cert"| ICA
    ICA -->|"Issues"| LEAF1
    ICA -->|"Issues"| LEAF2
    ICA -->|"Issues"| LEAF3
~~~

This diagram **illustrates the top-down issuance relationship**. When a client validates a TLS connection, it typically **builds a chain upward from the leaf through upper CAs to a trust anchor**.

### 3.1. Step 1 — Root CA as the Trust Anchor

The Root CA holds a highly sensitive private key: if compromised, an attacker could construct certificate chains potentially trusted by many systems, depending on where the root is deployed. In internal PKI, the root is typically kept **offline or minimally online**, protected by key management hardware/processes, and used only for rare events such as issuing/revoking intermediates.

A **trust anchor** may be represented by a self-signed root certificate, yet in the trust model it is a **configured starting point of trust**, not the result of “proving the root by its own signature.” Verifying a root's self-signature checks internal consistency, but **does not generate trust** in that root.

### 3.2. Step 2 — Intermediate CA Receives Bounded Authority

The root issues a CA certificate to an intermediate. An intermediate certificate typically carries:

- **Basic Constraints: `CA:TRUE`**, usually marked critical.
- **Key Usage: `keyCertSign`**, and `cRLSign` when the CA uses that key to sign CRLs.
- **Path length constraint** if the organization restricts subordinate CA depth.
- Optionally **Name Constraints** or **Certificate Policies** to scope issuance under compatible designs.
- Policy-compliant validity period, identifiers, and algorithms.

Intermediates issue certificates to services/devices; separate intermediates may exist for **VPN, 802.1X/EAP-TLS, server mTLS, workloads**, or production/lab environments according to risk. Separating CAs helps bound operational blast radius and issuance privileges, yet **if applications trust the root broadly and policies do not restrict them, any allowed intermediate in the chain can still produce certificates accepted by clients within scope**. Creating multiple intermediates alone does not technically narrow authority.

### 3.3. Step 3 — Leaf Authenticates Services/Devices

A leaf should normally carry **`CA:FALSE`** and matching key usages. For a TLS server, **SAN** records the DNS name or IP address the client connects to; EKU **`serverAuth`** is usually required under TLS server profiles. For an EAP-TLS client certificate, EKU **`clientAuth`** and its binding to an identity/account must follow RADIUS/IdP and policy.

**A properly signed certificate is not enough**: you must verify exact identity, purpose, validity, revocation status per policy, and trust chain. A valid `clientAuth` certificate should not be accepted as a web server certificate if the validation profile forbids it.

## 4. Certificate Chains and the Verification Process

Network service example:

~~~text
Client wants to connect: https://vpn.lab.example

Server sends:
  [0] Leaf: SAN DNS:vpn.lab.example
      Issuer: Internal Issuing CA
  [1] Intermediate: Internal Issuing CA
      Issuer: Internal Root CA

Client holds in trust store:
  [T] Root: Internal Root CA

Expected validation path:
  Leaf → Intermediate → Root (trust anchor)
~~~

**The server usually sends the leaf and required intermediates**, and does not need to send the root because the client must already trust the root; sending an arbitrary root from the server **does not make the client trust it**. Some applications can obtain intermediates from cache or an AIA URL, yet **you should not rely on every client being able to auto-download intermediates**.

### 4.1. Key Checks

For a standard TLS connection, a verifier typically checks:

1. **Issuer path:** can the leaf be linked to the right issuer and then to a permitted trust anchor?
2. **Signatures:** is each certificate signed by the private key matching its issuer's public key?
3. **Time validity:** are all certificates in the path within their respective Not Before/Not After windows?
4. **Basic Constraints and path length:** do CA certificates have signing authority, and is CA depth within constraints?
5. **Key Usage and Extended Key Usage:** is each key/certificate used for its permitted profile function?
6. **Name Constraints, policies, and critical extensions:** does the path obey constraints the client must enforce?
7. **Revocation:** does the client/policy check CRL or OCSP and handle the result?
8. **Endpoint identity:** does the leaf's SAN match the actual hostname or IP being connected to per applicable standards?
9. **Application policy:** are there specific CA, mutual TLS, pinning, minimum algorithm, or device-identity requirements?

These steps are a **conceptual framework**, not a guarantee of identical execution order in every TLS library. RFC 5280 defines PKIX path validation; TLS name verification is standardized in documents such as RFC 9525. OSes/browsers/applications may enforce additional rules.

### 4.2. Valid Signature but Untrusted Root

Suppose a leaf and intermediate have valid signatures, lifetimes, and SANs, yet the client's trust store **lacks the matching trust anchor**. The connection may fail with errors like *unknown CA*, *unable to get local issuer certificate*, or path construction failure, depending on the library.

Do not fix this by **disabling certificate validation**. If this is an organization-approved internal PKI, deploy the right **root trust anchor** via MDM/GPO/device management while preserving name and chain checks.

### 4.3. Root Trusted but Server Missing Intermediate

A client trusting the root does not mean the client **automatically knows every intermediate signed by that root**. When a server sends only the leaf, the client may lack the intermediate certificate to verify the signature and build a path.

Some clients find the intermediate in cache or fetch it via **Authority Information Access (AIA)**; others do not or cannot reach the download location. Therefore, TLS server configurations should serve the **complete required chain (leaf + intermediates)**. The preferred fix is completing the server's chain, not “installing intermediates into the root store” across all devices.

### 4.4. Name/SAN and Authentication Purpose

If a leaf only contains **SAN DNS:api.lab.example** while the client connects to **vpn.lab.example**, the signature and root may still be valid yet **hostname verification must fail** under proper TLS server policy.

Similarly, a certificate with a hostname SAN when an application connects directly by **IP address** usually needs a matching **`iPAddress` SAN**, not a DNS SAN containing an IP-like string. **Subject Common Name (CN)** is not a reliable modern replacement for SAN in TLS DNS validation.

Do not use wildcards arbitrarily across multiple domain levels; wildcard matching rules are constrained by standards and implementations. A certificate issued for **`*.lab.example`** is not valid for **`a.b.lab.example`**.

### 4.5. Basic Constraints and Key Usage

A certificate with a valid public key and signature that is not permitted to be a CA **cannot validly sign subordinate certificates**. Path validation must respect **`CA:TRUE`**, **`keyCertSign`**, and related constraints.

Example:

~~~text
Root CA:
  Basic Constraints: CA:TRUE, pathlen:1
  Key Usage: keyCertSign, cRLSign

Intermediate CA:
  Basic Constraints: CA:TRUE, pathlen:0
  Key Usage: keyCertSign, cRLSign

Leaf VPN server:
  Basic Constraints: CA:FALSE
  Key Usage: digitalSignature (per TLS profile)
  Extended Key Usage: serverAuth
  SAN: DNS:vpn.lab.example
~~~

**`pathLenConstraint`** limits the number of **non-self-issued intermediate CAs** permitted beneath that CA in a certification path, not the number of issued leaf certificates. For example, an intermediate with **`pathlen:0`** can still issue **many leaf certificates**, but cannot validly create another ordinary intermediate beneath it during path validation.

### 4.6. EKU: `serverAuth` and `clientAuth`

| Profile | Purpose | Risk When Checked Too Loosely |
| --- | --- | --- |
| **serverAuth** | TLS server authentication | Accepting certificates not meant for servers |
| **clientAuth** | TLS client authentication | Accepting certificates from the wrong role or user group |
| **Code signing** | Authenticating signed code/software | Confusing code-signing certificates with TLS certificates |
| **Other specialized EKUs** | Per specific standards and applications | Key privileges misused out of context |

Not every environment uses the exact same EKU in every certificate, and EKU path validation varies by profile. A secure design must **specify the issuance purpose and how the verifier checks that purpose**, rather than merely checking “signed by a CA.”

## 5. Trust Store: Where Trusted CAs Are Decided

An application verifying TLS must have a **set of allowed trust anchors** and an appropriate validation policy. This set may be controlled by the OS, browser vendor, JVM/runtime, application, or enterprise administrators.

**Core takeaway:** *installing a root CA on a machine* **does not mean** *every application on that machine trusts that root*. Conversely, an application with its own trust store may trust a CA that the OS does not.

### 5.1. Trust Store vs. Server-Sent Certificate Chain

| Component | Managed By? | Typical Contents | Role |
| --- | --- | --- | --- |
| **Server certificate chain** | TLS server/LB/VPN gateway owner | Leaf + required intermediates | Supplies certificates for the client to build a path |
| **System trust store** | OS vendor and device admins | Approved roots/anchors | Trusts or rejects CAs at OS scope |
| **Browser trust store** | Browser, OS, or coordinated per product/config | Roots/CAs per browser policy | Validates TLS used by the browser |
| **JVM truststore** | Java runtime, app, and admins | Configured trust anchors, often via `cacerts` or custom store | Used by corresponding Java TLS clients |
| **Application CA bundle** | Application/library/packaging | Custom root bundle or CA list | Verifies per application configuration |
| **Mutual TLS trust config** | Server/API gateway/app | CAs authorized to issue client certificates | Authenticates clients, not just servers |
| **Certificate/key store** | Service using a private key | Leaf + private key, sometimes chain | Proves identity when acting as server/client |

**Trust stores** and **keystores** can share file formats (PEM, PKCS#12, JKS depending on platform) yet serve **different roles**. A store holding a private key is not automatically a trust anchor store, and a trust bundle of public certificates does not need to hold CA private keys.

### 5.2. Operating Systems and Browsers

- **Windows:** has certificate stores divided into **Local Machine** and **Current User**, alongside trust groups like Trusted Root Certification Authorities, Intermediate Certification Authorities, or enterprise policies. Installation scope determines which applications receive the anchor.
- **Linux:** distributions manage **CA bundles/certificate directories** via distinct mechanisms. File paths and update commands differ across distros, container images, and TLS libraries.
- **macOS/iOS:** have system trust settings and profile/MDM mechanisms; trust status may depend on purpose, device policy, and explicit trust options.
- **Android:** versions, app policies, and trust configurations vary. Do not assume an Android app trusts every user-installed root CA.
- **Browsers:** some browsers use their **own root program/store**, while other browsers or versions integrate with the OS or enterprise policy. You cannot infer all browsers on the same machine yield identical validation outcomes.

These are **deployment principles**, not a guarantee that a given browser always uses one fixed store across all OSes/versions. When troubleshooting, identify **the exact application and TLS backend trust source**.

### 5.3. Java, Server Applications, and Containers

A Java application may use the JVM's default truststore such as **`cacerts`**, a custom truststore specified in configuration, or a library with another TLS stack. If a team adds a root to the OS trust store yet the Java app still reports **PKIX path building failed**, the JVM may **not be using the bundle that was modified**.

Similarly, a container running in Kubernetes has its own filesystem/CA bundle. A root trusted on the **host node** does not automatically appear inside containers, especially minimal images. Even if a service mesh provides its own mTLS channel, the application may still make HTTPS calls to external services using its own trust bundle.

### 5.4. Public CA vs. Private CA

| Aspect | Publicly Trusted CA | Private/Internal CA |
| --- | --- | --- |
| Who controls trust anchors? | OS/browser root trust programs and policies | Organization actively distributes to authorized devices/apps |
| Typical scope | Public websites and services for unmanaged clients | Internal VPN, 802.1X, mTLS workloads, devices |
| External client rollout | Usually no manual root install if clients are up to date | Needs managed trust distribution or another approach |
| Issuance process | Follows public trust program standards and rules | Follows internal PKI policy, not automatically equivalent to public WebPKI |
| Distinct risks | Root program/browser scope, public cert logs, CA operations | Over-broad root install, uncontrolled root distribution, CA private key compromise |

**“Internal CA” does not mean zero risk.** Once an internal root is added as a trust anchor across devices, its trust scope opens up. If an issuing CA beneath it can issue certificates for any hostname applications accept, misissuance or key compromise can impact connections far beyond the intended application scope.

### 5.5. Trust Stores and Certificate Pinning

**Certificate/public-key pinning** is a mechanism an application can use to bind trust more tightly to specific certificates or keys. It **differs from** installing a root CA into a trust store. Pinning can block certificates valid under a CA yet absent from the app's allowed set, but can also break connectivity when a leaf/key rotates without updating pins.

Do not **import a leaf into the Trusted Root store** as an ad-hoc “pinning” technique. Trust anchor rules, EKU checks, pinning, and key rotation must be supported properly by the app/platform with a backup/rotation plan.

## 6. Who Needs to Trust Which CA in Network Models?

### 6.1. TLS / SSL VPN

When a user connects to a VPN gateway over TLS:

1. The **gateway** presents its server certificate and required intermediates.
2. The **VPN client** validates the chain to an allowed trust anchor and checks the **configured gateway name**.
3. If the VPN supports **mTLS/device certificates**, the gateway also verifies the client certificate under its own trust policy.
4. Post-TLS authentication may involve **IdP/MFA, posture, authorization, and VPN profile assignment**.

The Root CA for the **VPN client to authenticate the gateway** need not be the Root CA for the **gateway to authenticate client certificates**. The two trust sets can differ and should be designed explicitly.

**Risk:** merely installing a root without enabling hostname verification can allow a client to trust another server holding a valid certificate from the same CA. Configure the expected server name/identity rather than selecting “Accept any certificate issued by our CA.”

### 6.2. Wi-Fi WPA-Enterprise / EAP-TLS

In enterprise Wi-Fi, the endpoint (*supplicant*) authenticates the **EAP/RADIUS server** according to the EAP method and certificate chain, typically via a configured trusted CA plus **expected server identity**. With EAP-TLS, the server side also validates the **client certificate** and maps identity/privileges per policy.

~~~mermaid
sequenceDiagram
    participant C as Supplicant / laptop
    participant A as Access point / authenticator
    participant R as RADIUS / EAP server
    C->>A: Connect to 802.1X SSID
    A->>R: Forward EAP messages per system mechanism
    R-->>C: Server certificate chain over EAP/TLS
    Note over C: Verify chain to allowed CA and server name
    C-->>R: Client certificate / TLS proof for EAP-TLS
    Note over R: Verify client chain, EKU, identity, and policy
    R-->>A: Authentication/authorization result
    A-->>C: Grant network access per policy if successful
~~~

This diagram simplifies the EAP/TLS handshake and AP–RADIUS relationship; **the AP is not inherently the TLS server authenticated by the supplicant**. When a Wi-Fi device is set to “trust any RADIUS server certificate,” it may be tricked into interacting with a rogue server under suitable attack conditions. Manage both the **CA and expected EAP server identity**, not just the SSID.

### 6.3. Mutual TLS Between Workloads/APIs

In **mTLS**, both peers may present certificates:

- The client verifies the **server** certificate using server-side trust roots and target name/identity.
- The server verifies the **client** certificate using its allowed truststore, EKU/client identity, and authorization.
- A service mesh may manage short-lived CAs, workload identity, and automatic certificate rotation.

**mTLS ensures identity per certificate and validation policy**, not blanket authorization across all APIs. After authentication, the application still needs authorization by workload, endpoint, and action.

### 6.4. Reverse Proxy, WAF, and Ingress

For an HTTPS service behind a WAF/reverse proxy:

- The client checks the certificate chain of the **public-facing TLS termination point**.
- The proxy may open **a separate TLS connection** to the backend and must have matching truststore/hostname verification.
- If the proxy requires mTLS from clients, it needs a separate trust set to verify **client certificates**.

A “green” HTTPS padlock in a browser **does not prove** the proxy → backend connection is verified properly. The architecture must define **both TLS edges** and each edge's trust boundary.

### 6.5. DNS over TLS and Other Services

Connections for **DNS over TLS (DoT)**, HTTPS APIs, syslog over TLS, or LDAP over TLS all need matching server identities and trust sources. When an application connects to a service name absent from the current SAN, a hostname error cannot be safely solved merely by adding more CAs to the trust store.

### 6.6. TLS Inspection and Internally Distributed CAs

Some organizations operate managed HTTPS inspection systems requiring devices to trust a **dedicated inspection CA** per policy. Because that CA can issue certificates trusted by clients for domains traversing the inspection point, the risk scope and privacy impact are significant.

Design **authorization, scope, separation of duties, key protection, auditing, legal/regulatory exceptions, and trust lifecycle**. Never use an unrestricted root CA for all purposes, ask unmanaged devices to install unfamiliar CAs, or instruct users to ignore certificate warnings.

## 7. Name Constraints, Path Length, and Delegation Scope

A secure PKI model must control **which CA may sign for which identities**.

### 7.1. `pathLenConstraint` Does Not Limit Leaf Count

Suppose a Root CA has **`pathLenConstraint = 1`**; it can issue one ordinary intermediate CA, which in turn can issue many leaves. If an intermediate has **`pathLenConstraint = 0`**, it cannot create another ordinary subordinate intermediate on a valid path (aside from standard-defined self-issued exceptions).

Path length constraints do not by themselves limit:

- The number of leaf certificates issued.
- The list of DNS SANs in a leaf.
- Which servers or users receive certificates.
- Which applications accept that CA as a trust anchor.

Restricting issuance scope requires **issuance policies, Name Constraints where compatible, and application authorization**.

### 7.2. Name Constraints

A subordinate CA can carry **Name Constraints** to restrict permitted names in downstream certificates, such as DNS names strictly under an allowed namespace. This is a PKIX mechanism with detailed rules regarding **permitted/excluded subtrees**, name forms, and applicability.

**Do not think of “Name Constraints for `lab.example`” as a simple string filter**: examine DNS/IP name semantics, path validation, and the clients your organization uses. Clients that fail to support critical constraints properly may reject paths; inconsistent configuration can cause outages.

### 7.3. Purpose-Separated CA Hierarchy

| Suggested Hierarchy | Function | Reason |
| --- | --- | --- |
| **Offline Root CA** | Signs intermediates and manages root lifecycle | Minimizes use of the root private key |
| **VPN / RADIUS issuing CA** | Issues certificates for VPN servers or EAP infrastructure | Separates access-infrastructure policy, key access, and lifecycle |
| **Client/device issuing CA** | Issues `clientAuth`/device certificates | Ties to MDM, identity, and device revocation |
| **Workload/service issuing CA** | Issues short-lived mTLS certificates | Fits workload automation and frequent rotation |
| **Dedicated Lab/test PKI** | Testing environments | Prevents test roots from being broadly trusted in production |

This is an organizational pattern, not a rigid architecture. If all intermediates share the same issuance scope and are equally trusted by clients, splitting branches aids operations without **technically restricting trust at the relying party**. Issuance authority must be paired with real enforcement at the CA and verifier.

## 8. Cross-Signing and Multiple Path-Building Routes

An intermediate may have **multiple certificates** containing the same public key/subject signed by different upper CAs. This often arises in **cross-signing**, root transitions, or supporting clients with differing trust stores.

~~~mermaid
flowchart TD
    OLD["Old Root CA<br/>In legacy client trust store"]
    NEW["New Root CA<br/>In modern client trust store"]
    IC1["Intermediate CA<br/>Cert signed by Old Root"]
    IC2["Intermediate CA<br/>Cert signed by New Root"]
    LEAF["Service Leaf<br/>Signed by intermediate"]
    OLD --> IC1
    NEW --> IC2
    IC1 -. "Same issuer identity/key per design" .-> LEAF
    IC2 -. "Alternate path" .-> LEAF
~~~

When multiple valid paths exist, **path building** may choose a chain to whichever root the client trusts. The outcome depends on the chain-building algorithm, stores, available intermediate data, constraints, revocation, and runtime policy.

### 8.1. Why Do Two Clients Get Different Results for the Same Server?

Suppose:

- Client A trusts only **Old Root**.
- Client B trusts only **New Root**.
- The server sends an intermediate version signed by **Old Root**.
- Client B lacks the corresponding intermediate certificate signed by **New Root**.

Client A can build a path, while B may error even though the service's leaf/public key is unchanged. Some clients may locate the alternate intermediate via cache/AIA; do not rely on this in operations.

### 8.2. Do Not Diagnose Chains by Subject/Issuer Alone

In cross-signing scenarios, Subject and Issuer strings may look identical or fail to distinguish multiple certificates. Inspect **fingerprint, SPKI, AKI/SKI, signatures, validity, trust anchors, and the exact chain chosen by the verifier**.

One “expired” certificate in the server-sent list does not automatically mean every client fails if a client has an **alternate valid path**; conversely, clients without that alternate path will fail. Inspect the final path evaluated by that specific application.

## 9. Certificate Revocation and Trust Status

PKI does not merely issue certificates and wait for expiration. Sometimes trust must be **revoked** prior to Not After—for example, private key compromise, misissued identity, decommissioned device/user, or intermediate incident.

### 9.1. CRL

A **Certificate Revocation List (CRL)** is a list of revoked certificates, typically signed and published per policy by the CA or an authorized component. Verifiers can download/check the CRL from an address in the certificate or an internal configured source.

Check:

- Is the CRL signed by the proper issuer?
- Are **`thisUpdate` / `nextUpdate`** timestamps and data sufficiently fresh?
- Is the certificate serial number revoked?
- Is the verifier allowed network reachability to the CRL Distribution Point?
- Are delta CRLs/indirect CRLs supported by the stack if used?

### 9.2. OCSP

**Online Certificate Status Protocol (OCSP)** queries a certificate's status through a standard responder. Some TLS servers supply an **OCSP stapled response** when supported and properly configured.

Do not assume every browser, API client, or network device **hard-rejects** when OCSP/CRL is unreachable. **Soft-fail, hard-fail, caching, and revocation policies** differ across platforms, profiles, and environments. Any system requiring timely revocation must test **actual behavior**, not just check a “Check revocation” box.

### 9.3. Revoking Leaf, Intermediate, and Root Differ

| Event | Typical Measures Needed | Key Considerations |
| --- | --- | --- |
| **Leaf private key compromised** | Revoke leaf, issue new leaf/key, update server/client | Assess all systems that used that certificate |
| **Intermediate CA compromised** | Halt issuance, revoke CA cert if supported, replace CA/leaves, coordinate trust and revocation | Impacts many services/devices; requires migration plan |
| **Root CA compromised or untrusted** | Push **distrust/remove trust anchor** policy, migrate chains to new root, handle subordinate CAs | Cannot rely on a “root revoking itself” for clients to drop trust |
| **Certificate expired** | Reissue/renew and redeploy complete valid chain | Simultaneously check private key, SAN, policy, and constraints |

For a root, **trust store update/distrust** is essential because root trust is granted by verifier configuration. Revoking a certificate in a repository does not replace managing root trust anchors installed on thousands of devices.

### 9.4. Certificate Transparency and Internal PKI

**Certificate Transparency (CT)** is an important public logging mechanism in **WebPKI**, especially under public trust programs for TLS websites. It gives visibility into issued certificates and helps detect mistakes.

**Private PKI** is not required to follow the exact CT rules of public root programs; however, it still needs **issuance auditing, asset inventory, anomalous issuance detection, and policy reviews**. Do not treat CT as a revocation mechanism or a substitute for signature and trust-store checks.

## 10. Key and Certificate Lifecycle in PKI Architecture

A sound PKI does not just work on initial issuance; it must stay secure when **keys are suspected compromised, CAs expire, devices are decommissioned, applications rename hostnames, or roots rotate**.

### 10.1. Managing the Root Private Key

The root private key is the most sensitive asset in most hierarchical PKIs. Common governance practices include:

1. **Offline root** or strict restriction on when the private key can be used.
2. **Key ceremonies** for generating or using the root key, with authorized personnel lists and audit records.
3. **HSM or suitable key protection**, ensuring backups/recovery never expose the key in plaintext.
4. **Separation of duties:** resource owners, issuance approvers, and system operators should not share identical unrestricted privileges.
5. **CP/CPS documentation** or equivalent policies covering issuance, revocation, key algorithms, certificate profiles, and lifetimes.
6. **Recovery drills** in an appropriate environment; an HSM backup never tested for restore remains an operational risk.

The root private key **never needs to reside** on a VPN gateway, web server, Wi-Fi controller, or user device. Servers only use their corresponding **leaf private key**.

### 10.2. Protecting Intermediate CAs

Issuing CAs operate far more frequently than roots. If an intermediate is compromised, an attacker can issue certificates allowed by the CA chain, subject to constraints and client policies.

Required measures:

- Protect the signing key, OS, APIs, and admin accounts of the issuing CA.
- Separate **approve** and **issue** privileges; restrict arbitrary template issuance.
- Restrict SAN/DNS/URI/IP and subjects per policy; never trust CSR inputs without verifying name/device ownership.
- Log all issuances/revocations with serial, requester, CA identity, and ticket.
- Maintain a runbook to **disable issuance**, revoke the intermediate if needed, distribute a replacement chain, and re-verify clients.

**A CA certificate with `CA:TRUE`** does not automatically enforce business policies; both issuance systems and verifiers must enforce intended constraints.

### 10.3. Calculating CA and Leaf Lifetimes

CA certificates live longer than leaves, yet **there is no single mandatory lifetime ratio across all organizations**. Some workloads use very short-lived certificates via automation; hard-to-update IoT devices may need specialized strategies with matching revocation/rekey options.

Key points:

- Leaves should not be issued with lifetimes exceeding CA policy and attestation capability.
- **A path is valid only while every required certificate on it remains acceptable**; a valid leaf cannot save a chain whose intermediate has expired under policy.
- Never wait until just before Not After to reissue: leave time for rollout, cache refresh, restarts/reloads, and offline devices.
- For short-lived certificates, **automated renewal** cuts operational errors only if enrollment identities and private keys are protected.

### 10.4. ACME, EST, and Automated Issuance Mechanisms

Some environments use **ACME (RFC 8555)** to automate certificate management for compatible use cases; enterprise/device systems may use **EST (RFC 7030)** or other enrollment protocols. These handle issuance/renewal lifecycles but **cannot enforce proper issuance authorization if enrollment policies are wrong**.

For instance, if a service account can request certificates for hostnames it does not own, automation will **misissue faster**. Authenticate requesters, constrain allowed SANs, bound scope, and audit every issuance.

## 11. Zero-Downtime CA Rotation and Trust Store Distribution

### 11.1. Rotating Leaf Certificates

A common workflow:

1. Verify hostname/SAN, algorithm, EKU, private key policy, and active clients.
2. Create a CSR or enroll via an approved method, **never sending private keys over insecure channels**.
3. The issuing CA signs the new leaf and provides the proper chain.
4. Configure the service with **new leaf + matching private key + required intermediates**.
5. Test from real or lab-equivalent clients: hostname, trust path, TLS, and backend mTLS if applicable.
6. Deploy via canary/phased rollout, monitoring handshake errors and rollback readiness.
7. Revoke/retire the old key per policy, avoiding leaving old private keys unprotected in config backups.

**There is no need to change roots on every device** just because a leaf is renewed under the same still-trusted intermediate/chain, unless the goal of the change is a trust anchor migration.

### 11.2. Rotating Intermediate CAs

When an issuing CA approaches expiration or rotates to a new key:

1. Prepare the new issuing CA with matching profile/constraints.
2. Enable enrollment systems to issue leaves from the new CA as planned.
3. Distribute the new **intermediate chain** on servers or to clients where truly required; do not place intermediates into the root store automatically.
4. Test across diverse clients: OSes, JVMs, browsers, Wi-Fi supplicants, VPN clients, and containers.
5. Monitor leaves still signed by the old CA, un-updated workloads, and revocation status.
6. Disable issuance on the old CA, revoke/retire old certificates as planned, and manage the transition period.

A **root trust anchor** can remain unchanged while the intermediate changes. However, chain-binding policies, pinning, caches, and revocation may still break some clients; measure before rollout.

### 11.3. Rotating Root CAs

**Root rollover** is more complex because trust anchors must be distributed to verifiers. A controlled approach:

~~~mermaid
flowchart LR
    A["1. Root A exists<br/>Devices trust it"] --> B["2. Distribute Root B<br/>While still trusting Root A"]
    B --> C["3. Build new chains/issuance<br/>Test across clients"]
    C --> D["4. Shift services to Root B chain<br/>Via phased rollout"]
    D --> E["5. Verify all critical clients<br/>and revocation handling"]
    E --> F["6. Remove Root A from trust<br/>When safe and approved"]
~~~

During the **overlap** phase, clients trust both old and new roots. This risk must be governed: the longer the overlap, the longer both roots' trust scopes persist.

**Never delete the old root first** while services and clients have not finished migrating: offline apps, printers, IoT devices, JVMs with custom `cacerts`, or off-network VPN clients may lose access. Conversely, do not retain the old root indefinitely once it should no longer be trusted.

### 11.4. Updating Trust Stores: “File Updated” vs. “App Using It”

After updating a CA bundle or truststore:

- Applications may require a **reload/restart** to pick up new trust.
- Older containers may need **rebuild/redeploy**; updating the host trust store is insufficient.
- Different browsers/profiles may behave differently.
- Offline devices may not yet have received MDM/GPO policies.
- Applications using certificate pinning need updated pins/backup pins before rollout.

Do not mark “root trust deployed” based solely on a management tool status. Verify from **specific endpoints and applications** using authorized test connections.

## 12. Common PKI Errors and How to Distinguish Them

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| **unknown ca / untrusted issuer** | Trust anchor absent or disallowed | Identify the app's actual truststore and required root |
| **unable to get local issuer certificate** | Missing intermediate, wrong chain, missing trust anchor | What server sends, AKI/issuer, what chain client builds |
| **hostname mismatch** | SAN lacks the identity the client connected to | Inspect DNS/IP SAN, SNI, FQDN, proxy/redirect |
| **certificate has expired** | Leaf/intermediate expired, client clock drift | Print NotBefore/NotAfter of full chain and time sync |
| **certificate not yet valid** | Before NotBefore or clock skew | Check UTC/time sync and issuance time |
| **unsupported certificate purpose** | KU/EKU or profile mismatch | `serverAuth`/`clientAuth`, path constraints, policy |
| **invalid CA / basic constraints failure** | Intermediate lacks CA permission, `pathLen` exceeded | Basic Constraints, `keyCertSign`, actual chain |
| **certificate revoked** | CRL/OCSP/policy reports revoked | Serial, issuer, responder, timestamps, policy |
| **unable to check revocation** | CRL/OCSP unreachable or invalid data | Network, DNS, firewall, proxy, fail policy |
| **chain works on some clients** | Different trust stores, AIA/cache, cross-signing, algorithms | Test per runtime, actual path, intermediates |
| **mTLS client rejected** | Server untrusts client CA, wrong EKU/client identity | Server-side truststore and authorization mapping |
| **EAP-TLS Wi-Fi authentication fails** | Server cert name/trust wrong or client cert/policy rejected | Supplicant, RADIUS/EAP logs, device profile |
| **VPN TLS fails after rotation** | Old/new gateway nodes serve different chains, missing root rollout | Gateway cluster nodes, client trust, SAN, intermediates |

### 12.1. A Chain Error Does Not Automatically Mean an Attack

Users seeing a certificate warning after a CA change may be experiencing an incomplete chain deployment, un-updated client trust stores, or clock skew. Yet it **could also** mean traffic is being redirected to another service or tampered with.

Because the cause cannot be known immediately, **never tell users to click “Proceed anyway”** or enable verification bypasses. Collect the **actual hostname, presented certificate chain, fingerprint, network path, and error message**, then troubleshoot systematically.

### 12.2. Distinguishing OS Root Trust from App Trust Policy

A CA may be trusted in the OS store, yet a VPN or Wi-Fi client may be configured to **trust only a specific CA/issuer or server name**; it will then reject a new certificate even if the root is in the OS store.

This is usually an **intended security safeguard** of strict policy. On CA change, update the policy from an approved source rather than stripping identity constraints just to make connections succeed.

### 12.3. Incomplete Chain on One Cluster Node

Behind multiple load balancers, VPN gateways, or WAF instances, one node may serve the new leaf while another still serves the old leaf/chain. Clients hitting nodes in rotation will experience **intermittent failures affecting only some requests**.

When investigating, test each individual endpoint/node over the network path with proper SNI/hostname and compare **fingerprint, serial, validity, and chain**. Never assume a single test against a VIP reflects all nodes.

## 13. Hands-On Certificate Chain Inspection with OpenSSL

This section uses **read-only/inspection commands** on **authorized lab** certificates. Assume the lab administrator provided:

~~~text
root-ca.pem           # Public certificate of trusted Root CA
issuing-ca.pem        # Public certificate of Intermediate CA
vpn-server.pem        # Public leaf certificate for vpn.lab.example

Lab TLS target: vpn.lab.example:443
~~~

These files and service names are **examples**, not present in the reader's workspace. Never use root or issuing CA private keys for path validation exercises; never paste private keys into chat, reports, or verification commands.

### 13.1. Viewing Subject, Issuer, Validity, and Fingerprint

~~~bash
# Inspect public metadata of the server certificate.
openssl x509 -in vpn-server.pem -noout -subject -issuer -dates -serial -fingerprint -sha256

# Inspect extensions such as SAN, EKU, KU, and Basic Constraints.
openssl x509 -in vpn-server.pem -noout -text

# Inspect Intermediate and Root.
openssl x509 -in issuing-ca.pem -noout -subject -issuer -dates -text
openssl x509 -in root-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
~~~

**Interpreting output:**

1. Does the leaf have a SAN for **`vpn.lab.example`**?
2. Does the leaf have appropriate EKU/key usage for a TLS server?
3. Does the intermediate carry **`CA:TRUE`** and **`keyCertSign`**?
4. Does the intermediate's issuer match the expected root?
5. Are all certificates valid at the verification time?
6. Does the root's fingerprint match **the root info provided over a trusted administrative channel**?

**Never use Subject name alone to confirm the right CA.** Fingerprints must be compared against an approved reference obtained over an independent trusted channel; printing a fingerprint from a file does not prove the file itself is authentic.

### 13.2. Verifying Chain and Hostname

~~~bash
# Root is the approved trust anchor; Intermediate aids
# path building and must not be promoted to trust anchor.
openssl verify \
  -CAfile root-ca.pem \
  -untrusted issuing-ca.pem \
  -purpose sslserver \
  -verify_hostname vpn.lab.example \
  vpn-server.pem
~~~

If the path and target name pass the checks enforced by your OpenSSL version/command, expected output may look like:

~~~text
vpn-server.pem: OK
~~~

**Note:** **`OK`** does not cover every check of a **production TLS client**: applications may also enforce revocation checks, policies, CT, pinning, or authorization. Default OpenSSL checks should also be verified for your exact version and flags.

### 13.3. Inspecting Certificate Chain from a Lab Service

If the lab host has DNS and an active TLS service:

~~~bash
# Substitute hostname/port strictly with an authorized lab service.
# Provide custom root trust anchor since this is a private PKI example.
openssl s_client \
  -connect vpn.lab.example:443 \
  -servername vpn.lab.example \
  -verify_hostname vpn.lab.example \
  -verify_return_error \
  -CAfile root-ca.pem \
  -showcerts < /dev/null
~~~

Distinguish:

- **The certificate chain sent by the server** (a list of public certificates).
- **The path built by OpenSSL for verification** (which may draw from configured trust/certificate stores).
- **The verification outcome**, including hostname checks and reported errors.

If the server sends a chain missing an intermediate, the primary fix is **configuring the server to send the complete proper intermediate chain**, not adding unverified third-party roots to clients.

### 13.4. Inspecting Trust Stores on Windows

On a Windows host you are authorized to view, PowerShell can list certificate stores:

~~~powershell
# List public certificates in the machine Trusted Root store.
Get-ChildItem Cert:\LocalMachine\Root |
  Select-Object Subject, Thumbprint, NotAfter

# List Current User Root store.
Get-ChildItem Cert:\CurrentUser\Root |
  Select-Object Subject, Thumbprint, NotAfter

# List machine intermediate certificates.
Get-ChildItem Cert:\LocalMachine\CA |
  Select-Object Subject, Thumbprint, NotAfter
~~~

These commands only show data in the **specified Windows stores**. A browser, VPN client, or Java app may use a different trust source or enforce separate CA/hostname restrictions. Read access **does not authorize** adding or removing trust anchors in production.

### 13.5. Inspecting a Java Truststore

With a supporting Java runtime, inspect the JVM's default truststore:

~~~bash
# Read-only command; may prompt for truststore password.
keytool -list -cacerts

# If the app uses a custom truststore and the admin provided the path:
keytool -list -keystore /path/to/approved-truststore.p12 -storetype PKCS12
~~~

The second path is **only a placeholder**. Never put truststore passwords in public CLI arguments, shell history, or docs. Never assume a JVM uses **`cacerts`** if the application or TLS library specifies a custom truststore.

### 13.6. Negative Test Cases to Run in the Lab

| Controlled Test Condition | Expected Result |
| --- | --- |
| Valid leaf, full chain, right trust root, matching SAN | Verification passes per profile |
| Client does not trust the appropriate root | Verification fails due to missing trust anchor/path |
| Server omits intermediate and client has no fallback | Verification fails due to missing issuer/path |
| Leaf SAN differs from connected hostname | Verification fails due to hostname mismatch |
| Leaf expired or not yet valid | Verification fails due to validity time |
| Intermediate lacks CA permission per profile | Verification fails due to path constraints |
| Leaf uses wrong EKU for client profile | Verification fails due to purpose/policy |
| CA revoked and client enforces matching revocation check | Revoked path is rejected |
| Server sends unfamiliar root not in client trust | Client still rejects root despite server sending it |
| Client uses custom truststore separate from OS | Differing outcomes between two apps can be expected per config |

Negative tests should be built using **prepared lab/test configs and certificates**. Do not intercept real users' TLS, spoof Wi-Fi, or alter production trust stores to demonstrate concepts.

## 14. A Systematic TLS/PKI Troubleshooting Workflow

~~~mermaid
flowchart TD
    A["Client reports certificate error"] --> B{"Target name and SAN match?"}
    B -->|No| C["Check FQDN/IP, SNI, SAN, DNS/Proxy"]
    B -->|Yes| D{"Leaf and intermediates unexpired?"}
    D -->|No| E["Check NotBefore/NotAfter, clock, rotation"]
    D -->|Yes| F{"Server sends required intermediates?"}
    F -->|No| G["Fix server full chain; do not add unknown CA"]
    F -->|Yes| H{"App has permitted trust anchor?"}
    H -->|No| I["Verify root and deploy via management"]
    H -->|Yes| J{"KU/EKU/constraints and revocation valid?"}
    J -->|No| K["Check profile, policy, CRL/OCSP"]
    J -->|Yes| L["Check app truststore, pinning, mTLS, and runtime"]
    C --> M["Retest from the actual client"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

In practice, multiple faults can coincide—such as a **wrong SAN and an expired intermediate**. This flowchart structures investigation steps and does not replace application-specific logs/diagnostics.

### 14.1. VPN Error: Failing Only on Personal Devices

**Context:** VPN client works on corporate laptops, while BYOD laptops report unknown CA.

**Possibility:** internal root was pushed via MDM only to managed devices; BYOD lacks the trust anchor or the VPN client enforces separate policy. Do not solve this by emailing a root file over an unauthenticated channel and telling users to install it blindly.

**Resolution:** confirm BYOD policy; if BYOD is allowed, use an approved onboarding channel to verify root fingerprint, push profiles, and enforce server-name checks. If BYOD is disallowed, block per policy and provide an authorized access method.

### 14.2. EAP-TLS Error: CA Present Yet Authentication Still Fails

**Context:** device already trusts the root used for the RADIUS server, yet 802.1X still denies access.

**Possibilities:** server SAN misses expected name, server sends incomplete chain; client certificate missing/expired/lacks proper EKU; RADIUS cannot map identity, NAC policy denies, or revocation check fails.

**Resolution:** check **both authentication directions**, supplicant and RADIUS/EAP logs, profile state, and user/device policy. Never disable RADIUS server validation to “fix” a client certificate issue.

### 14.3. mTLS Error: Reverse Proxy Trusts Root Yet Backend Rejects

**Context:** proxy verifies the backend, yet the backend returns a TLS error when the proxy presents its client certificate.

**Possibilities:** backend **does not trust the issuing CA that signed the client cert**, wrong EKU, leaf identity unauthorized, or proxy's certificate chain omits an intermediate. The proxy's truststore for **verifying the backend server** is not the backend's truststore for **verifying the proxy client**.

**Resolution:** identify the exact TLS edge and validation direction, read alerts/logs on both sides, and check `clientAuth` EKU, SAN/identity, and trust policy.

### 14.4. Failure After Intermediate CA Change

**Context:** some Java containers begin reporting `PKIX path building failed` while employee browsers continue connecting.

**Possibilities:** JVM/container has its own truststore and intermediate cache; server sends a chain suited to browsers but not another runtime; or cross-signed paths exist and Java picked another route.

**Resolution:** inspect the actual server-sent chain, the **real** JVM/container truststore, CA bundle version, validity, and policy. Fix the chain/trust distribution in the proper place rather than disabling TLS verification in the app.

## 15. Architecture Acceptance Criteria for Root CA, Intermediate CA, and Trust Stores

| Item | Acceptance Question | Appropriate Evidence |
| --- | --- | --- |
| Root key | Is the root private key protected, access-controlled, and properly backed up? | Key management policy, audit, and recovery drill results |
| Root trust | Is the root distributed to the **right** client groups per policy? | MDM/GPO/runtime inventory and test connections |
| Issuing CA | Does the intermediate have proper `CA:TRUE`, `keyCertSign`, and path constraints? | Certificate inspection and validator tests |
| Issuance policy | Does the CA issue only authorized SANs/identities? | Templates/policy, enrollment authn/authz, and audit |
| Certificate profile | Do leaf SAN/KU/EKU match server/client workloads? | Profiles and verified sample certs |
| Server chain | Do all nodes send leaf + required intermediates? | SNI tests from multiple points |
| Hostname | Do clients consistently verify the right target name? | App/VPN/EAP profile config and negative tests |
| Truststore inventory | Do we know which trust sources OS/browser/JVM/container/apps use? | Runtime map, config, and test outputs |
| Revocation | Do CRL/OCSP operate per policy with known fail behavior? | Negative tests and checker logs |
| Rotation | Are expiry calendars, reissue, canary, and rollback defined? | Runbooks, alerts, and test runs |
| Root rollover | Is controlled overlap and old-root removal planned? | Timeline, telemetry, and trust policy |
| mTLS | Are authentication and authorization verified in **both directions**? | Two-sided logs, unauthorized EKU/identity tests |
| Wi-Fi/VPN | Do EAP/VPN clients verify both CA and server identity? | Device policies and wrong-server-name tests |
| Observability | Are handshake errors, issuance, revocation, and trust changes logged? | SIEM, CA logs, alert owners |
| Incident readiness | Are intermediate/root key compromise and distrust plans ready? | Approved tabletop/runbook |

## 16. Comprehensive Practice Questions

**Scenario:** an enterprise operates Root CA **Company Root**, Intermediate **Network Issuing CA**, and three services:

- VPN gateway: **vpn.lab.example**, using a TLS server certificate.
- RADIUS EAP-TLS: **radius.lab.example**, requiring clients to check server name.
- A backend API using mTLS for managed workloads.

All use certificates issued by the issuing CA under separate profiles. Operations plans to rotate the intermediate after discovering it nears expiration. Devices include MDM-managed Windows laptops, containerized Java services, and some external customer machines.

### 16.1. Questions

1. Is a self-signed root certificate automatically trusted by clients? If not, who decides?
2. Why should a TLS server send the intermediate but usually not the root?
3. When a leaf is validly signed yet its SAN omits **vpn.lab.example**, what should the client do?
4. If an intermediate has `CA:TRUE, pathlen:0`, can it issue leaves? Can it issue an ordinary subordinate intermediate?
5. Does installing Company Root in Windows Local Machine Root guarantee a containerized Java app trusts it?
6. Why is pushing the CA to Wi-Fi supplicants without configuring expected RADIUS server identity insufficient?
7. Does a proxy successfully validating a backend server mean the backend validates the proxy's client certificate?
8. If the issuing CA is revoked, why is renewing leaves on a single server insufficient to recover the system?
9. When planning a Root CA rotation, why must clients trust the new root **before** services switch chains?
10. If a client reports unknown CA even though the server sends the root certificate, what could be missing?
11. Why might a browser work while a Java app fails with `PKIX path building failed`?
12. When a root CA private key is suspected compromised, why is waiting for the root to expire risky?
13. Why should a certificate with `clientAuth` EKU not be used by default as a TLS server certificate?
14. Why is `openssl verify ... OK` insufficient to prove all production apps are secure?

### 16.2. Suggested Answers

**(1)** Trust anchors must be configured by the OS, application, administrator, or applicable trust program. **(2)** Clients need intermediates to build the path, yet must already trust the root per policy. **(3)** Reject hostname verification and fix the certificate/SNI/config properly without bypassing. **(4)** Yes for leaves if other conditions hold; no ordinary subordinate intermediate is allowed when `pathLen=0`. **(5)** No; Java/containers can use separate truststores. **(6)** One CA can issue certs for many servers; the expected server must be constrained. **(7)** No; each side has its own truststore/policy. **(8)** All leaves under the old CA must move to an authorized chain and trust/revocation must be updated. **(9)** If clients do not yet trust the new root, the new chain will be rejected. **(10)** Missing/untrusted trust anchor on client or wrong chain/path/policy. **(11)** Different runtime/store or path/chain building behavior. **(12)** A compromised root can sign fraudulent certificates trusted by clients; planned distrust is required. **(13)** Key usage and identity do not fit the TLS server profile. **(14)** Applications also enforce policies for revocation, pinning, hostname, CT, truststores, and authorization.

## 17. Monitoring Changes and Detecting PKI Anomalies

PKI can fail **without any direct network intrusion indicator**: a root misinstalled on a device, a server issued a certificate for an unauthorized hostname, an expired intermediate, or a gateway with an un-updated chain. Monitor **issuance, trust changes, and connection verification**, not only successful TLS sessions.

### 17.1. Events to Monitor

| Event / Indicator | Risk to Detect | Investigation Direction |
| --- | --- | --- |
| New root appears in a device group's trust store | Unapproved trust anchor | Check MDM/GPO, fingerprint, owner, reason for change |
| Mass removal of an old trust anchor | Loss of ability to verify services on old root | Cross-check rollover plan and client impact |
| Intermediate issues unusually high cert volume | Abused issuance policy or malfunctioning automation | Check requester, SAN, template, approvals, CA logs |
| New cert carries SAN for out-of-scope network/service | Improper identity issuance | Verify name control and certificate policy |
| Spike in TLS handshake failures | Chain/hostname/expiry/revocation or client change | Classify by error, node, runtime, policy, and time |
| Critical certificate nearing expiration | Downtime risk | Owner, renewal job, deployment per gateway/node |
| Leaf/intermediate revoked | Loss of trust or key compromise incident | Dependency scope, chain replacement, rollout status |
| Unscheduled CA private key access | Risk of key misuse | HSM/CA audit, auth logs, incident response |
| Client/EAP truststore set to “accept all” | Loss of server identity validation | Audit policy, remediate via device management |
| Java/containers retain stale trust bundle | Partial workload failure or overly broad trust | Image inventory, deployment, pinning, rolling updates |

### 17.2. Consistency Between Logs and Assets

Correlate data across:

- **Certificate inventory:** serial, SAN, Subject, Issuer, fingerprint, SPKI, NotAfter, expected CA chain, owner.
- **Issuance logs:** requester, account/device, template, approval, CA, issuance timestamp.
- **Deployment logs:** which leaf and intermediates are active on each gateway/ingress/AP/RADIUS or service version.
- **Trust inventory:** which devices/apps/JVMs/containers trust which roots, policy source, update date.
- **TLS errors:** client, hostname, verification error, timestamp, network path.
- **Revocation logs:** CRL/OCSP status, update timestamps, certificate rejection events.

Protect this data from unauthorized access. **Certificates are generally public data**, yet internal SAN lists, device relationships, and issuance logs can expose architecture; **private keys and enrollment tokens** must be kept strictly confidential.

### 17.3. Distinguishing Operational Incidents from Malicious Activity

A new root on a host may come from a legitimate OS/MDM update or an unauthorized install. An intermediate issuing many certs may reflect scheduled automated leaf rotation or a compromised issuance account.

Do not declare **Confirmed compromise** from certificate volume changes alone. Correlate tickets, signers, requester identities, chains, policies, devices receiving trust updates, and pre/post-change behavior.

## 18. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “A self-signed root certificate is inherently trusted.” | Self-signed does not create trust; a properly configured trust anchor is required. |
| “The CA named in Issuer proves that CA signed the certificate.” | Signature and chain to an allowed root must be verified. |
| “Installing a Root CA in Windows makes every program trust it.” | Browsers/JVMs/containers/apps may use separate trust stores and policies. |
| “If the server sends the root, the client must trust it.” | Trust anchors are never dictated solely by server-sent data. |
| “If an intermediate is missing, import it as a root.” | Prefer having the server send the right chain; do not expand trust arbitrarily. |
| “A valid certificate signature suffices to authenticate a website.” | Also need SAN/hostname, KU/EKU, validity, constraints, revocation/policy. |
| “A matching Subject CN is enough.” | Modern TLS DNS identity requires SAN checks per standard and policy. |
| “The Trusted Root store should hold the CA private key.” | Verifiers need only public trust material; CA root private keys must be protected. |
| “An intermediate with `pathlen:0` can issue only one leaf.” | `pathLen` limits subordinate CAs, not leaf counts. |
| “A separate intermediate guarantees only internal hostnames are issued.” | Actual constraints and issuance/verifier policies are required. |
| “Once mTLS authenticates, the client can access every API.” | Authentication and authorization remain two distinct steps. |
| “A compromised root is fixed simply by revoking it.” | Must coordinate distrust/trust-anchor removal and chain migration. |
| “If OCSP fails, every client automatically blocks.” | Soft/hard fail and revocation checking methods vary. |
| “CT logs replace revocation.” | CT aids issuance visibility, not status checking or CA authorization. |
| “Rotating a root only requires changing the server certificate.” | Clients must receive and trust the new root beforehand; rollback is needed. |
| “Changing a leaf does not affect the intermediate.” | The server must serve a chain compatible with clients' trust paths. |
| “No need to check server name in Wi-Fi EAP-TLS.” | Supplicant must verify EAP server identity and CA per policy. |
| “Because server TLS is safe, WAF → backend traffic is also safe.” | Each TLS edge and truststore must be checked separately. |
| “One `verify OK` guarantees every device/app works.” | Clients vary in runtimes, truststores, revocation, and policies. |

## 19. Summary

The **Root CA** forms the root of a hierarchical CA system; when selected by a client as a **trust anchor**, it anchors chain verification. An **Intermediate CA** is signed by a higher CA and issues certificates within appropriate constraints, reducing use of the root private key. The **trust store** represents the **verifier's** trust anchors and policies—not a list of certificates sent by a server asking to be trusted.

Authenticating a network connection combines **certificate chain + signatures + validity/constraints/KU/EKU + SAN/exact identity + revocation per policy + application authorization**. Safe operations involve protecting CA keys, controlling trust distribution, enforcing policy-based issuance, configuring servers to send required intermediates, automating lifecycles, monitoring, and planning root/intermediate rollovers.

Within **SECURITY_NETWORK_SECURITY**, PKI authenticates endpoints for **VPN, Wi-Fi EAP-TLS, mTLS, API gateways, WAFs, management connections, and network services**. It complements firewalls, segmentation, IDS/IPS, DNS security, and identity controls. An encrypted channel only meaningfully defends against endpoint spoofing when **the peer is properly verified, trust anchors are authorized, and private keys remain secure**.

### References and Further Reading

- **RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile:** certificate structure, Basic Constraints, Key Usage, Name Constraints, certificate path validation, and CRLs.
- **RFC 9525 — Service Identity in TLS:** TLS client service identity rules and verification.
- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** TLS authentication and secure channel setup.
- **RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP):** certificate status checking.
- **RFC 3647 — Internet X.509 Public Key Infrastructure Certificate Policy and Certification Practices Framework:** framework for building CP/CPS policies.
- **RFC 8555 — Automatic Certificate Management Environment (ACME):** certificate management automation.
- **RFC 7030 — Enrollment over Secure Transport (EST):** client/device certificate enrollment over a protected channel.
- **RFC 5216 / RFC 9190 — EAP-TLS and EAP-TLS 1.3:** EAP-TLS authentication in 802.1X environments.
- **NIST SP 800-57 — Recommendation for Key Management:** cryptographic key lifecycle management and protection.
- **NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations:** TLS configuration design.
- **NIST SP 800-153 — Guidelines for Securing Wireless Local Area Networks:** WLAN protection and authentication approaches.
- **Official documentation for OpenSSL, OSes, JVMs, and VPN/WLAN vendors:** verify exact validation flags, truststores, and version-specific support.
