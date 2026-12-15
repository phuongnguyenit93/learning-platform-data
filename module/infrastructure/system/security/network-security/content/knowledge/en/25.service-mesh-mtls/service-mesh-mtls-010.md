# Certificate Rotation in a Service Mesh

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Service Mesh and mTLS  
> **Objective:** Understand, design, and operate **certificate rotation** in a service mesh to maintain workload authentication, encrypted connections, and system availability. Topics connect to network segmentation, firewalls, VPNs, DNS, IDS/IPS, PKI, Kubernetes, and cloud networking.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish between **workload/leaf** certificates, **intermediate CA/issuer** certificates, **root CA/trust anchor** certificates, and **trust bundles**; understand why each category requires a different rotation plan.
2. Explain the mTLS handshake, TLS identity validation, X.509 SAN/SPIFFE, and private key lifecycle.
3. Explain the roles of the control plane, CA, identity provider, service account, xDS/SDS, sidecar proxy, and ambient datapath in certificate issuance, distribution, and renewal.
4. Design **automated leaf certificate renewal** ahead of expiration with a buffer for failures, clock skew, and long-lived connections.
5. Build a **zero-downtime root/issuer rotation** procedure by distributing the trust bundle first, switching the signer, maintaining an overlap window, and retiring the old trust anchor once no dependencies remain.
6. Handle cross-cluster/multi-mesh scenarios, ingress/egress gateways, workload restarts, segmented networks, and control plane/CA outages.
7. Build metrics, alerts, runbooks, and tests proving that mTLS still works, peer identities are still verified accurately, and the mesh never fails open to plaintext.
8. Distinguish routine rotation from a **key compromise/credential incident**, and understand the limits of revocation and pre-established connections.

## 1. Why Is Certificate Rotation a Network Security Problem?

A service mesh typically places proxies/data planes between workloads to enforce **mutual TLS (mTLS)**, identity-aware access, and telemetry. Unlike public HTTPS connections that authenticate only the server, mTLS requires **both client and server to prove their identities** using cryptographic material that matches policy.

Certificates do not live forever. They have validity periods and are bound to a CA chain, a trust domain, and a private key. If they are not renewed in time:

- Proxies reject mTLS handshakes because of **expired certificates**.
- Workloads switch to a new issuer while peers **do not yet trust the new CA**.
- A proxy receives a new certificate but **has not yet received the new trust bundle**, or vice versa.
- Gateways, sidecars, or control-plane components only load certificates at startup and fail after running for a long time.
- An identity that is no longer authorized still holds an unexpired certificate; policy must handle that separately.
- When a CA private key is compromised, keeping the old CA in the trust bundle for too long creates major risk.
- A segmented network cut off from the CA/control plane cannot renew even while existing data-plane connections may still remain active.

**Certificate rotation** is the controlled process of replacing **certificates, keys, and/or trust material** before the old material expires or when risk arises, while maintaining **accurate identity, proper authorization, and encrypted transport**.

Unlike simply "replacing a PEM file," rotation is a problem of **configuration distribution, trust synchronization, timing, partial failure, and datapath observability**.

## 2. The mTLS Model in a Service Mesh

```mermaid
flowchart LR
    subgraph C["Namespace frontend"]
      APP1["Client application"]
      PROXY1["Client sidecar / data plane"]
      APP1 --> PROXY1
    end
    subgraph S["Namespace payments"]
      PROXY2["Server sidecar / data plane"]
      APP2["Payments service"]
      PROXY2 --> APP2
    end
    CA["Mesh CA / identity control plane"]
    ID["Workload identity attestation"]
    CA -->|"Workload cert + chain + trust bundle"| PROXY1
    CA -->|"Workload cert + chain + trust bundle"| PROXY2
    ID --> CA
    PROXY1 <-->|"mTLS: verify chain + SAN identity"| PROXY2
```

A data path can look like this:

1. The frontend application sends a request to the payments service.
2. The data plane/proxy establishes a mutually authenticated TLS channel.
3. Each peer verifies the certificate chain, validity period, CA constraints, and the permitted **peer identity**.
4. Authorization policies decide whether the caller's identity is allowed to call the service/operation.
5. The control plane/CA manages issuing and renewing certificates according to each workload's identity.

**A successful TLS handshake ≠ successful business authorization.** A valid certificate proves an identity attested by the CA; permission to call an API must come from a separate policy, not "having a cert = allowed to call all services."

### NetworkPolicy and Firewalls Still Matter

mTLS does not make a subnet safe if proxies can be bypassed. **Firewalls, Kubernetes NetworkPolicy, VPN segmentation, and egress gateways** restrict where workloads can connect. mTLS protects **identity and the channel** along allowed paths. IDS/IPS/NDR must be positioned properly to observe metadata and mTLS health without assuming encrypted payloads can always be inspected.

## 3. Distinguishing Four Types of Trust Material

| Type | Role | Typical Rotation | Specific Risks |
|---|---|---|---|
| **Workload leaf certificate** | Represents the Pod/service/proxy identity, used during handshake | Short-lived, renewed automatically and frequently | Expiration, wrong identity assignment, private key loss |
| **Issuing/intermediate CA** | Signs leaf certificates under a chain trusted by the root | Planned issuer rollover | Peer chain mismatch, old signer still active |
| **Root CA/trust anchor** | Trust anchor used to verify certificate chains | Infrequent, high risk | Mesh-wide trust split, root key compromise |
| **Trust bundle** | Set of root/intermediate CAs accepted by a peer per deployment | Can contain **both old and new** during overlap | Uncontrolled trust expansion; removing old CA too early |

### Two Independent Rotation Directions

- **Issuing a new certificate:** replacing the certificate/key a proxy **presents** to peers.
- **Updating the trusted CA list:** replacing the material a proxy uses to **verify** peer certificates.

A proxy may **present a new cert** while still **trusting the old root**, or **trust both roots** while still presenting an old cert. Therefore, rotation cannot be reduced to "restart all Pods."

### Leaf vs. CA Signing Key

Rotating a leaf key is not the same as rotating a root key. A CA can sign many generations of leaf certificates. When an **issuer key** is compromised, rotating leaf certificates for a few workloads under that compromised issuer may **fail to contain the risk** because the attacker can still forge certificates. When a **root key** is compromised, a migration and trust-removal plan under incident procedures is required.

## 4. X.509 Certificates and Essential Fields to Inspect

An X.509 certificate typically contains:

- **Subject / SAN:** the asserted identity. In a service mesh, this may use a URI SAN formatted as a SPIFFE ID.
- **Issuer:** the CA that signed the certificate.
- **Serial number:** certificate identifier assigned by the issuer; not the workload identity.
- **Not Before / Not After:** the valid time window.
- **Public key / signature algorithm:** the public key material and how the CA signed it.
- **Key Usage / Extended Key Usage (EKU):** permitted certificate uses per profile/validator; mTLS client and server roles require compatible configuration.
- **Basic Constraints / path length:** distinguishes CA from end-entity certificates and sets chain depth limits.
- **Authority Key Identifier / Subject Key Identifier:** helps link the chain depending on the profile.
- **Certificate chain:** leaf → intermediate(s) → root/trust anchor according to how the trust engine builds the path.

**Not every mesh uses the same certificate profile.** Some meshes use URI SAN/SPIFFE, while others have different trust domains/certificate policies and identity schemes. Always derive the schema from the active CA/trust domain rather than forcing CN or DNS SAN as the sole identity source.

### Three Separate Validation Checks

| Check | Purpose | Failure Example |
|---|---|---|
| **Cryptographic chain** | Certificate is signed by a trusted CA chain | Unknown authority / missing intermediate |
| **Time validity** | Current time falls within the certificate's valid window | Expired / not yet valid |
| **Peer identity & authorization** | SAN/URI/identity matches an authorized service | Valid cert, wrong namespace/service account |

**Never fix expiration errors by disabling verification or accepting all certificates.** Doing so turns an availability incident into a service spoofing vulnerability.

## 5. SPIFFE ID, Trust Domains, and Identity Policies

In many service mesh designs, workload identity can be represented by a SPIFFE ID:

```text
spiffe://cluster.local/ns/payments/sa/payments-api
spiffe://cluster.local/ns/storefront/sa/frontend
```

These strings are **examples** and do not imply every mesh uses the `cluster.local` trust domain or the same path format. A SPIFFE ID is typically a URI describing a workload principal belonging to a specific trust domain.

### Authentication Questions to Verify

1. **Who issues the identity?** How does the control plane/identity provider rely on Kubernetes ServiceAccounts, tokens, and workload attestation?
2. **Who is authorized to sign certificates for this identity?** Does the CA restrict tenants/trust domains?
3. **Which trust domains does a peer accept?** Local mesh, remote cluster, partner mesh?
4. **Does authorization distinguish ServiceAccount/namespace?** Trusting a root CA alone does not ensure the caller has permission.
5. **Can replay/identity reuse happen during rollout?** Old workloads may still hold valid certificates.
6. **When a ServiceAccount is deleted or renamed, how are old certificates handled?** Short TTLs, updated policies, and incident procedures are needed; certificates do not vanish on their own.

### Trust Domain Changes Can Look Like Identity Migrations

If `spiffe://old-domain/...` changes to `spiffe://new-domain/...`, even if the CA/trust bundle is valid, **authorization policies** may still reject the new identity. Therefore, trust-domain rotation must verify **both certificate chains and policy principal matching**.

## 6. mTLS Handshake with Renewed Certificates

```mermaid
sequenceDiagram
    autonumber
    participant A as Client proxy
    participant B as Server proxy
    participant CA as Mesh CA/control plane
    A->>CA: Obtain/renew workload certificate
    CA-->>A: New leaf + key material or signing response + trust bundle
    B->>CA: Obtain/renew workload certificate
    CA-->>B: New leaf + trust bundle
    A->>B: TLS ClientHello
    B-->>A: Server certificate chain
    A->>A: Verify CA, validity, SAN/peer identity
    B->>A: Request client certificate (mTLS)
    A-->>B: Client certificate/proof of private key possession
    B->>B: Verify CA, validity, client identity
    A<-->>B: Encrypted application traffic
```

This is a **conceptual** mTLS model, not a byte-level TLS 1.3 packet trace. Actual handshake message order varies by TLS version/protocol; certificates are issued by having the CA **sign a CSR** or by the control plane distributing keys/certificates depending on the mesh. Never assume the control plane sees the private key when the design generates keys locally.

### Verification Checks During Rotation

- When the client presents a new leaf certificate, does the server have the trust chain to verify it?
- When the server presents a new leaf certificate, does the client have the trust chain to verify it?
- Does the certificate contain a valid SAN/URI identity?
- Is mTLS policy actually strict and rejecting plaintext fallback?
- Are new connections using the new certificate, or are connection pools reusing old TLS sessions/connections?
- If SNI/TLS origination occurs at an egress gateway, which certificate trust store is being used?

**Tests must open new TLS connections** (not merely read an HTTP response over a pooled connection) and inspect peer certificates/identities from an authorized datapath vantage point.

## 7. Certificate Issuance and Distribution Architecture

A service mesh may use:

- **CA/root/issuer:** signs CSRs or issues certificates to workloads.
- **Identity attestation:** confirms Pod/service account/token/namespace or workload selector.
- **Control plane:** distributes configuration and identity-related settings.
- **xDS/SDS (Secret Discovery Service):** in some Envoy-based architectures, proxies dynamically receive TLS secrets/certificates from the control plane; exact mechanisms and resource names are product-dependent.
- **Filesystem/Secret watch:** in other implementations, a sidecar/agent reads certificates and keys from the filesystem and reloads them.
- **Agent-based issuance:** a node/Pod agent requests and provisions workload identities using the appropriate protocol.
- **Trust-bundle distribution:** ensures peers receive the CAs/trust domains permitted by policy.

```mermaid
flowchart TD
    SA["Kubernetes ServiceAccount / workload attestation"]
    CA["CA or external PKI signer"]
    CP["Mesh identity / control plane"]
    SDS["SDS/agent or certificate distribution"]
    P1["Client data-plane proxy"]
    P2["Server data-plane proxy"]
    TB["Trust anchors / bundle"]
    MON["Telemetry / expiry alerts"]
    SA --> CP
    CP -->|"Validated CSR / issuance request"| CA
    CA -->|"Signed leaf + chain"| CP
    CP --> SDS
    TB --> SDS
    SDS --> P1
    SDS --> P2
    CA -. "Issuance/CA status" .-> MON
    P1 -. "Active TLS and expiry metrics" .-> MON
    P2 -. "Active TLS and expiry metrics" .-> MON
```

### Do Not Equate Control-Plane Health with Certificate Health

The control plane may be **Running/Ready** while proxies fail to receive new certificates due to network policy, certificate errors, SDS subscription issues, missing service account permissions, or clock skew. Conversely, some **existing data-plane connections** can keep carrying traffic while the CA is temporarily unavailable; do not infer from that that **new connections and workload restarts** will still succeed.

## 8. Leaf Certificate Lifecycle

A typical leaf lifecycle:

1. **Bootstrap:** Pod/sidecar attests its identity to request a certificate.
2. **Issuance:** The CA issues a leaf certificate and chain with a validity window.
3. **Active:** The proxy uses the leaf certificate as its peer identity for TLS handshakes.
4. **Renewal window:** Before expiration, the agent requests a new certificate.
5. **Validation & activation:** The proxy receives the new certificate, verifies the key pair, and activates it for **new handshakes**.
6. **Overlap:** Connections/TLS sessions established with the old certificate may still exist; planning should handle them via TTL/draining.
7. **Expiry / retirement:** The old certificate is no longer used to initiate handshakes past `NotAfter`.
8. **Incident rotation:** Upon key compromise, rotate immediately, restrict trust/identity, and handle existing sessions per policy.

```mermaid
stateDiagram-v2
    [*] --> Bootstrap
    Bootstrap --> Active: Certificate issued and verified
    Active --> RenewalDue: Renewal threshold reached
    RenewalDue --> Active: New certificate activated
    RenewalDue --> RetryWithBackoff: Temporary CA/transport failure
    RetryWithBackoff --> Active: Issuance succeeds
    RetryWithBackoff --> ExpiryRisk: Deadline approaches
    ExpiryRisk --> Incident: Expired or identity invalid
    Incident --> Active: Approved recovery and tests pass
```

**There is no single renewal timestamp applicable to every mesh.** Intervals, jitter, and behavior when certificates/keys change depend on vendor/configuration; measure from real certificates rather than assuming an old default value.

## 9. Automated Leaf Rotation: Design Requirements

A safe renewal system should:

- Start renewing **significantly before** certificate expiration.
- Implement **retry with backoff and jitter**, avoiding thundering herds where all workloads call the CA simultaneously.
- Account for clock skew between nodes and the CA rather than waiting close to `NotAfter`.
- Ensure identity attestation and CSR issuance match the proper ServiceAccount/trust domain.
- Generate or manage private keys according to approved profiles and storage locations.
- Verify that the new certificate **matches its key**, chain, SAN, EKU, validity, and algorithm policy.
- Distribute leaf certificates and bundles over channels with authentication and access control.
- Activate new material atomically/consistently; avoid cert/key **mismatches** when updating separate files.
- Keep policy STRICT and never fall back to plaintext when issuance fails.
- Emit metrics for **certificate receipt time**, **proxy activation time**, and **handshake success**.

### Notes on Long-Lived Connections

TLS normally verifies certificates at **handshake time**. A long-lived HTTP/2/gRPC connection may keep using a session established before certificate rotation. Swapping files/certificates inside a proxy **does not automatically terminate all existing connections or force peers to re-verify**.

If a compromised identity/key must be revoked quickly, evaluate **connection draining/termination, policy denial, and service account containment** based on impact, rather than simply waiting for certificate expiration.

## 10. How Does Root CA Rotation Differ from Leaf Rotation?

Root CA rotation replaces the **trust anchor** or root signing key that proxies use to verify chains. It is a high-risk operation because all workloads may currently rely on the same old root.

Critical mistake: **switching the issuer to sign leaves under the new root before peers know/trust the new root**. Handshakes will fail asymmetrically depending on who has received the updated trust bundle.

### Safe Mental Procedure

1. Prepare the new root `R2` and a trust bundle permitting `R1 + R2` during migration.
2. **Distribute the trust bundle first** to all relevant verifiers; measure coverage.
3. Once peers can validate the new chain, switch the issuer/signer to issue new certificates under `R2`.
4. Renew/roll over leaf certificates on appropriate workloads and gateways; verify **new mTLS** traffic.
5. Wait for or manage old certificate expiration and drain affected connections per policy.
6. Once **no valid certificate chains depend on R1**, remove `R1` from the bundle and decommission the old issuer.
7. Verify zero authn errors, TLS errors, or trust-bundle splits; monitor post-rollout.

```mermaid
flowchart LR
    OLD["Old root R1"]
    NEW["New root R2"]
    BUNDLE["Trust bundle R1 + R2"]
    C["Client proxy"]
    S["Server proxy"]
    SIGN["Issuer signs new leaves with chain to R2"]
    OLD --> BUNDLE
    NEW --> BUNDLE
    BUNDLE --> C
    BUNDLE --> S
    SIGN --> C
    SIGN --> S
```

**Trust overlap is not a reason to keep R1 forever.** Every added root expands the set of acceptable issuers. Establish an owner, a deadline, and evidence before removing the old root.

### On Cross-Signing

Some PKIs use **cross-signing/alternate chains** to assist root transitions; this is a specialized technique with strict prerequisites and does not remove the need to understand the **actual trust path**. Never assume certificates under R2 will automatically be trusted by peers that only hold R1.

## 11. Intermediate/Issuer Rotation vs. Root Rotation

If the root CA remains `R1`, while the intermediate issuer switches from `I1` to `I2`, both chains can verify under `R1` **provided that** the chain, key usage, name constraints, certificate policies, and relevant PKI conditions are valid.

### Potentially Simpler Than Root Rotation, but Not Automatically Safe

- Workloads must present the **correct intermediate chain** alongside new certificates.
- If proxies pin an intermediate/issuer identity or custom bundle, update those first.
- The control plane must have signing permissions/configuration for `I2` and prevent issuing non-compliant leaf profiles.
- Active leaves under `I1` may remain valid until expiration; a compromised issuer is a separate emergency scenario.
- Do not immediately delete the `I1` private key/issuer if recovery or verification is still needed; equally, **do not let the old issuer continue signing unintended certificates**.
- Multi-cluster meshes may use distinct issuers `I1`/`I2` even when sharing a root; verify acceptance per trust domain.

**Comparison:** Leaf rotation changes a workload's certificate/identity material; issuer rotation changes the signing system; root rotation changes the trust foundation. Blast radius and rollback plans differ for each.

## 12. Trust Bundle Overlap: Why Ordering Is Vital

In a planned Root CA migration, the trust bundle transitions like this:

```text
T0: trust = {R1}; signer = issuer under R1
T1: trust = {R1, R2}; signer still under R1
T2: trust = {R1, R2}; signer gradually switches to R2
T3: trust = {R2}; all serving chains have moved to R2
```

### When Migration Goes Out of Order

| Wrong Order | Possible Consequence |
|---|---|
| Sign new leaves under R2 before trust bundle R2 is distributed | Peers trusting only R1 reject the new certificates |
| Remove R1 while workloads still present R1 leaf/chains | New TLS handshakes fail |
| Trust bundle R1+R2 but forget identity policies | Chain passes, authorization still denies |
| Roll new certificates but proxies fail to reload | Workloads keep presenting old certs and risk expiration |
| Two trust domains lack proper mapping | Cross-cluster/federated handshakes or identity checks fail |
| Test only one direction of TLS | Client verifies server fine, but server rejects client, or vice versa |
| Check only existing connections | New TLS handshakes fail while pooled health endpoints report OK |

### Measuring Transition State

Track **how many proxies have received bundle R2**, **how many proxies are presenting certs under R2**, **how many flows still use R1** (where telemetry permits), and **mTLS handshake failures** in both directions. Do not treat "ConfigMap applied" as sufficient evidence.

## 13. Time Windows: Calculating the Renewal Buffer

Let:

- `T`: total leaf certificate lifetime.
- `R`: lead time **before expiry** when renewal starts.
- `D`: worst-case measured distribution/activation delay.
- `O`: maximum acceptable clock skew between nodes and the CA.
- `F`: contingency buffer for control plane/network outages and retries.
- `M`: remaining safety margin after renewal.

A useful design condition:

```text
R > D + O + F + M
```

**This is a planning inequality**, not an RFC guarantee or vendor formula. Real deployments require safety factors and probability distributions: major incidents can cause `D` and `F` to spike sharply.

### Numerical Example

Assume leaf lifetime `T=24h`. Renewal begins before expiry at `R=8h`. Buffer components:

- Expected propagation/reload deadline: `D=20 minutes`.
- Clock skew budget: `O=5 minutes`.
- CA/network outage + retry budget: `F=3 hours`.
- Additional safety margin: `M=1 hour`.

Total: `20 minutes + 5 minutes + 3 hours + 1 hour = 4 hours 25 minutes`. Since `8 hours > 4 hours 25 minutes`, the budget **meets the assumed scenario**, though it would not survive an outage exceeding 3 hours. Always verify real timings, latency percentiles, and the actual rotation settings enforced by the mesh.

### Renewal Jitter

If thousands of Pods renew at the exact same timestamp, the CA can suffer sudden load spikes. Spread requests using jitter and capacity planning, and **avoid synchronizing mass Pod restarts** within a narrow window unless necessary.

## 14. System Time, NotBefore, and NotAfter

Certificate validity depends on the verifier's system clock:

- **Forward clock skew:** may treat a certificate as expired prematurely.
- **Backward clock skew:** may treat a new certificate's `NotBefore` as not yet valid.
- **CA issue-time differs from node time:** causes uneven failures across nodes.
- **NTP/chrony failures in isolated networks:** cause specific nodes to report mTLS certificate errors even though certificates are valid.
- **Host clock** typically governs containers sharing the kernel; a container image lacking an NTP client does not maintain an independent clock.

### Investigation

1. Compare UTC timestamps across nodes, control plane, and CA instead of ambiguous timezone logs.
2. Inspect actual `NotBefore`, `NotAfter`, and proxy activation timestamps.
3. Distinguish `certificate expired` from `certificate not yet valid`.
4. Do not arbitrarily alter production node clocks ad hoc; manage time synchronization via change control.
5. Monitor clock drift continuously before a PKI incident occurs.

**Never schedule renewal right against expiry and hope every clock stays perfectly synchronized.** Time and recovery headroom must be built into rotation design.

## 15. Trust-Bundle Updates and Workload-Certificate Updates Can Drift

A mesh may distribute TLS secrets independently, for example:

- workload certificate/chain + private key;
- validation context/trusted CA bundle;
- authorization identities and peer matching policies.

If the trust bundle and certificate update in separate transactions, a **transition gap** exists. That is not necessarily a bug if the rollout is engineered properly like root overlap.

### What Must Be Guaranteed?

- Proxies never pair a **new certificate with an old key**, or vice versa.
- The validation context never loses the old CA before migration completes.
- Secret distribution channels enforce authentication and access controls.
- On update failure, proxies do not switch to "trust-all" or plaintext fallback.
- Telemetry signals **last successful SDS/secret update**, not merely last attempted update.
- Certificates actually presented on **new handshakes** are measured rather than assuming disk files were loaded.
- If any proxies miss the bundle update, migration **must halt before the signer switch**.

**Distinguish policy intent from applied state.** Applying a CRD/ConfigMap does not guarantee every proxy has updated its validation context.

## 16. Long-Lived Connections, Session Reuse, and Cert Rotation

HTTP/2 and gRPC typically keep connections open for long durations. TLS certificates are checked during handshake; an already-open connection does not **automatically re-verify peer certificates on every request**. An application can appear to work over an old pooled connection even while certificates presented to new connections are broken.

### Accurate Testing

- Establish a **new** TLS connection after rotation.
- Initiate connections from **both client and server** sides representing relevant trust domains.
- Verify **peer identity** enforcement properly; do not rely solely on HTTP 200.
- After rolling out R2, drain/close old connections where required to cut reliance on R1.
- Upon certificate compromise, evaluate terminating active sessions and rotating keys immediately per containment policy.
- Measure handshake-rate increases during draining to avoid CPU spikes or thundering herds.

### Session Resumption

TLS session resumption and proxy implementations may skip full certificate exchanges on resumed connections compared to fresh handshakes. Details vary by TLS stack. When strict post-rotation identity proof is required, use a **test harness that performs fresh full handshakes** or an appropriate testing mode rather than relying on a client session cache.

## 17. Revocation: Certificate Rotation Does Not Instantly Revoke Access

There are several ways to manage a certificate that must no longer be accepted:

- **Natural expiration:** short-lived leaves eliminate indefinite trust.
- **Authorization deny:** block the principal/operation in policy even while the cert has not yet expired.
- **CRL/OCSP revocation:** depends on profile, CA, and TLS implementation; never assume a mesh checks revocation endpoints automatically.
- **Remove trust anchor/issuer:** broad blast radius requiring careful rollout and impact handling.
- **Terminate active connections:** necessary if already-established channels must be severed.
- **Revoke attestation/ServiceAccount/issuer rights:** prevent issuing new certificates for an invalidated identity.

### Upon Key Compromise

Simply waiting for expiration may be unacceptable. Incident response typically requires **rotating private keys, denying affected identity/service paths, revoking credentials/roles, disabling a compromised issuer where needed, closing sessions**, and assessing data exposure. Urgency depends on evidence and effective privileges.

**Never claim a revocation mechanism automatically terminates all existing connections.** That behavior must be verified against the specific mesh and TLS stack.

## 18. Protecting Private Keys During Rotation

The private key is the most sensitive asset of a peer identity. A CA attests a workload's public key, but if the private key leaks, an attacker can impersonate that workload within the limits of its certificate, identity, and policies.

### Principles

- Generate keys locally in the workload/agent when supported by the design, avoiding unnecessary private key transit over the network.
- If the mesh/control plane provisions keys too, use an authenticated, TLS-encrypted, authorized, and audited distribution channel.
- Restrict read access to key files/Secrets/memory; never mount keys into sidecars or applications that do not need them.
- Never place private keys in logs, support tickets, telemetry, core dumps, or CI/job artifacts.
- Never reuse one private key across multiple workload identities.
- Consider **key rotation alongside certificate rotation** in line with CA profile/mesh support rather than extending `NotAfter` indefinitely with the same key.
- Verify key algorithms and sizes against policy; do not downgrade cryptography for compatibility without approval.
- Destroy/retire old keys once migration completes and rollback using potentially exposed material is no longer permitted.

### Cert Rollover vs. Key Rollover

**Reissuing a certificate with the same key** updates metadata/validity but does not mitigate prior exposure of the old private key. A **new key pair** limits the lifetime of a single key; during incidents, investigate both the issuer and credential paths. Distinguish the two before reporting "rotated successfully."

## 19. Identity Attestation: How Do Kubernetes ServiceAccounts Fit In?

In Kubernetes-integrated meshes, the CA/identity controller typically relies on workload metadata validated by the API server, tokens, or node agents before issuing a certificate for a given identity.

### What Must Be Checked?

- Which identity is a ServiceAccount allowed to represent?
- Are tokens bound to audience, expiration, and Pod when supported by the platform?
- Does the CA/controller validate genuine tokens and Kubernetes namespaces/serviceAccounts rather than trusting user-supplied headers?
- Could a workload spoof an identity from another namespace via overly broad Kubernetes API/RBAC permissions?
- Does deleting a ServiceAccount or revoking rights prevent **new issuance**?
- Old certificates survive until expiry, so are authorization denies or connection drains also required?
- Can agents reach the CA/control plane across allowed network segmentation?

### Boundaries

NetworkPolicy restricts traffic paths but does not prove Kubernetes ServiceAccount cryptographic identity. Conversely, a valid identity does not automatically grant access to every service. **Service mesh mTLS + workload RBAC/IAM + namespace policies + application authorization** are distinct defense layers.

## 20. Istio/Envoy: Conceptual Application to Rotation

In some Istio implementations built on Envoy, proxies can dynamically receive workload certificates and trusted CA information via SDS/xDS mechanisms. The control plane/CA verifies identities and issues certificates according to mesh configuration. Endpoint/resource names, credential providers, and certificate TTLs **depend on version and deployment profile**.

### Four Operational Questions

1. Has the proxy received the new leaf certificate via SDS/secret delivery?
2. Has the proxy received the updated trust bundle?
3. Which certificate chain are new TLS handshakes using?
4. Do `AuthorizationPolicy`, `PeerAuthentication`, and `DestinationRule` still preserve strict mTLS and identity rules?

**Do not assume "Istiod running" = all certificates were just renewed.** Measure proxy secret status, certificate expiry, last update timestamps, handshake errors, and chains/identities across workload groups.

### Why TLS Traffic Mode Matters

If a workload accepts both mTLS and plaintext during rollout, the system may look "healthy" even while the **mTLS security invariant has been degraded**. Sensitive zones require strict mTLS policy consistent with mesh capabilities plus negative tests against plaintext traffic.

## 21. Ecosystem Differences: Istio, Linkerd, Consul, SPIRE

Service mesh implementations differ in **identity issuers**, root distribution mechanisms, and certificate renewal mechanics:

| Ecosystem | Conceptual Model | Version-Specific Checks |
|---|---|---|
| **Istio/Envoy** | Workload identity, mesh CA or external CA, SDS/secret delivery, authorization policies | CA provider, root bundle rollout, cert TTL, proxy status, ambient/sidecar |
| **Linkerd** | Identity trust anchors and issuer certificates, proxies receive workload identities | Issuer lifetime, trust anchors, renewal automation, proxy identity metrics |
| **Consul service mesh** | Connect CA, intentions/identity, and sidecar/native integrations | CA provider, root rollover procedures, intentions/peer trust |
| **SPIFFE/SPIRE** | Workload attestation and SVID issuance, trust bundles for trust domains | X.509-SVID TTL, Workload API, bundle federation, agent/server renewal |
| **Cloud-managed mesh** | Provider control plane/CA integration and managed data plane | Who can change trust anchors/issuers, SLAs, logging, rollback |

**Never copy rotation instructions from Product A onto Product B.** For example, `istioctl` does not apply to Linkerd, and updating Linkerd's issuer Secret differs from Istio's SDS delivery. Always consult the **official documentation for your running version** and inspect actual certificates and trust bundles.

### Standard Workload Identity vs. Product Implementations

SPIFFE/SVID defines identity concepts, but a specific mesh may run its own CA/controller. A service mesh may use URI SANs or SPIFFE-style identities without exposing every SPIRE API. Verify **actual interoperability** rather than assuming identical SAN strings imply mutual trust.

## 22. Multi-Cluster, Multi-Mesh, and Trust-Domain Federation

Inside a single cluster, workloads can share one trust anchor and trust domain. When connecting **multiple Kubernetes clusters, regions, VPCs, partners, or different meshes**, the architecture must define **who trusts whom, within what scope, and with what verification**.

### Connection Patterns

- **One root CA, multiple issuers:** clusters operate separate issuing CAs chaining up to a shared root.
- **Multiple roots in one bundle:** a cluster accepts identities issued under approved roots.
- **Trust-domain federation:** each domain runs its own PKI/identity system; peers exchange trust bundles and enforce per-domain recognition policies.
- **Cross-mesh gateways:** traffic traverses gateways with hop-by-hop mTLS; end-to-end identity may be translated or re-authorized at the gateway.
- **Third-party APIs:** clients may connect using public PKI or an enterprise CA separate from the mesh CA; trust stores and policies must remain segregated.

### Rotation Risks

| Scenario | Consequence |
|---|---|
| Cluster A trusts R2, Cluster B does not yet | A↔B connections fail depending on which cert role is presented |
| Root R2 is accepted, but authz only recognizes identities from the old trust domain | Chain passes, requests still return 403/deny |
| Gateway A presents a new cert, Gateway B holds an old validation context | mTLS handshake failure on cross-cluster links |
| Offline cluster misses a trust bundle update | Split-brain trust; partial outage |
| Federated trust bundle adds an insufficiently constrained CA | Expands the set of issuers/principals that can be accepted |
| Public TLS certificates on the Internet confused with mesh workload certs | Wrong expectations on SANs, CAs, key usage, and policy |

### Best Practices

1. Inventory **trust domains**, CA roots/issuers, workload identities, and cross-cluster traffic flows.
2. Build a **cert-presented / cert-verified matrix** at every hop (source sidecar, local gateway, remote gateway, remote sidecar).
3. Distribute trust bundles per domain prior to signer migration.
4. Verify namespace/ServiceAccount principal mappings, federation policies, SANs, and authorization rules.
5. Test **bidirectional** connections using **fresh handshakes** across representative paths.
6. Monitor segmented networks, VPN/peering routes, and control-plane/CA reachability for every cluster.
7. Remove old roots from **all clusters and gateways** only after proving old leaves are no longer in use.

**Never treat federation as "trust every identity under a partner CA."** A trust chain proves issuer provenance; policy must constrain allowed callers, services, and actions.

## 23. Ingress, Egress, and Mesh Certificate Rotation Are Separate Domains

A mesh deployment often manages multiple concurrent TLS contexts:

1. **Internal service-to-service mTLS:** workload certificates issued by the mesh CA.
2. **Ingress edge TLS:** certificates for public application hostnames, often issued by a public CA, cert-manager, or external secret manager.
3. **Egress TLS origination:** outbound HTTPS to SaaS, using public trust stores or dedicated client certificates.
4. **Gateway-to-gateway mTLS:** inter-cluster or VPN/network links with distinct chains and authorization rules.
5. **Control-plane/webhook serving TLS:** certificates for API/Webhook/control-plane endpoints with independent lifecycles.

### Matrix of Update Locations

| Path | Certificate Presented | Trust Store Checked | Policy Enforcer |
|---|---|---|---|
| Client sidecar → server sidecar | Mutual workload mesh leaf certs | Mesh trust roots / identity policy | Mesh data plane + authz |
| Browser → ingress gateway | Ingress server certificate | Browser / public CA store | Ingress / LB / WAF + app auth |
| Ingress gateway → backend sidecar | Gateway workload leaf and backend leaf | Mesh trust store | Mesh mTLS + app authz |
| Egress gateway → external SaaS | External server cert; client cert if mTLS required | External / WebPKI / partner private CA | Egress proxy + SaaS |
| API server → admission webhook | Webhook server cert | Kubernetes webhook CA bundle | Kubernetes API client / extension |
| Control plane → data plane config channel | Control-plane serving identity / certs | Mesh-specific mutual trust | xDS / SDS authenticated channel |

**An expired ingress certificate** is not necessarily tied to the mesh leaf CA. Conversely, clients seeing a valid public TLS endpoint may still fail behind the ingress due to a mesh-to-backend root trust mismatch. Pinpoint the **failing hop** instead of rotating CAs blindly.

## 24. Control Plane, Webhook, and CA API Rotation

Beyond workload certificates, control components rely on other certificates:

- **Control-plane serving certificates** for configuration/TLS channels depending on implementation.
- **Admission/injection webhook certificates** and the `caBundle` used by the Kubernetes API server to trust webhooks.
- **CA signing certificates/keys** for issuing workload certs.
- **Agent-to-server mutual authentication credentials**.
- **Kubernetes API server/etcd certificates** managed by the platform control plane, which do not necessarily share a lifecycle with mesh PKI.

### Specific Risk of Webhook Rotation

If a webhook server presents a new certificate before the API server's `caBundle` includes the corresponding CA chain, admission requests can fail. With a strict failure policy, workload deployments/updates can stall; with an overly permissive failure policy, admission/security guarantees may be bypassed.

**These are two separate decisions**: service mesh workload mTLS rotation and Kubernetes webhook serving certificate rotation. Although both use X.509, they have **different clients/servers, CA stores, owners, and blast radii**.

### Principles

- Inventory each certificate's purpose, owner, issuer, trust consumers, and reload mechanism.
- Update trust material on **consumers** before rotating servers/signers where required.
- Test application protocols, webhook admission, and workload rollouts alongside the mTLS datapath.
- Never "fix" webhook TLS errors by disabling verification or turning off admission security policies without approval.
- Automated controllers may manage webhook CA bundle updates, but verify actual behavior and version behavior.

## 25. External CA, cert-manager, and Issuer Management

An organization may run:

- a built-in mesh CA/issuer;
- an enterprise/private PKI;
- Kubernetes `cert-manager` for specific certificate/issuer resources;
- cloud certificate management / managed CAs;
- HSM/KMS-backed signing services;
- SPIRE server or another identity control plane.

### Boundaries to Clarify

`cert-manager` creates and renews Kubernetes `Certificate` resources and Secrets when configured, but that **does not mean every mesh automatically pulls workload mTLS keys from those Secrets**. Each mesh defines specific **integration points** with external CAs/issuers and data-plane certificate distribution.

### Integration Questions

1. Who actually signs **workload leaf** certificates and who holds the private keys?
2. Is a cert-manager Issuer used directly by the mesh, or only for gateway/intermediate issuer certificates?
3. Which controller pushes updated root/trust bundles to proxies?
4. Who validates CSR identity? Is the external CA aware of Kubernetes ServiceAccounts?
5. Are constraints enforced on certificate templates, SANs, EKUs, lifetimes, path constraints, and signer permissions?
6. Are CA keys stored inside Kubernetes Secrets? Are encryption-at-rest, RBAC, and backups properly secured?
7. If an issuer automation fails, do proxies retry and emit expiration alerts?
8. Does root rotation require changing `Issuer`, `ClusterIssuer`, CA Secrets, workload chains, or all of them?
9. Is there a safe rollback mechanism if new certificates have already been issued under the new root?
10. Are controls in place to prevent issuing identities across unauthorized namespaces or trust domains?

**Never place root/issuer private keys into ConfigMaps or commit them to Git.** When checking status, inspect public certificate metadata or issuer status conditions; avoid printing Secret data.

## 26. Secure PKI / Profile Configuration

Certificate rotation quality depends not only on timing, but also on **certificate profiles and issuance permissions**.

| Attribute | Goal |
|---|---|
| Identity/SAN | Certificate contains exact approved workload principal and trust domain |
| CA constraints | Leaf certs lack CA privileges; intermediate/root certs have appropriate constraints |
| Key Usage/EKU | Supports required mTLS client/server roles expected by verifiers |
| Validity | TTL short enough to limit exposure while matching renewal and outage budgets |
| Key algorithm/size | Complies with crypto policy, compatible with clients and CAs |
| Randomness/key storage | Generated and stored securely with least privilege |
| CSR authorization | Prevents Pods from requesting identities belonging to other Pods |
| Issuer scope | Each issuer can only sign within its permitted scope |
| Trust distribution | Bundle distributed ahead of migration |
| Audit | Issuance logs record identity, serial, and timestamp without exposing keys |

### Is an Ultra-Short TTL Always Better?

Shorter TTLs reduce the validity window of stolen certs/keys, but they increase:

- CA request rate and signing/CPU load;
- frequency of SDS/secret updates;
- outage risk if the CA or control plane becomes unreachable;
- sensitivity to clock synchronization drift;
- alerting and capacity planning demands.

Design a **risk-based TTL**: weigh blast radius, identity privileges, renewal reliability, workload count, target CA outage tolerance, and SLOs. "Shortest possible TTL" is rarely optimal if renewal paths are fragile.

## 27. Root Migration Scenario by Timeline

Assume a mesh currently uses root `R1` and plans to migrate to `R2` without disrupting mTLS for active workloads. This is a **conceptual runbook**; exact technical commands depend on your mesh and CA version.

```mermaid
sequenceDiagram
    autonumber
    participant O as Platform owner
    participant CA as Mesh CA / issuer
    participant A as Proxy in cluster A
    participant B as Proxy in cluster B
    participant V as Verification / SLO
    O->>CA: Prepare R2, signer, issuance policies
    O->>A: Distribute trust bundle R1 + R2
    O->>B: Distribute trust bundle R1 + R2
    A-->>V: Confirm active bundle includes R2
    B-->>V: Confirm active bundle includes R2
    V-->>O: Bundle coverage PASS
    O->>CA: Approve signer switch to R2
    CA-->>A: Renew leaf chaining to R2
    CA-->>B: Renew leaf chaining to R2
    A<->>B: Fresh mTLS handshake verifies both identities
    V-->>O: R2 new connections and authorization PASS
    O->>O: Wait for R1 leaf retirement and connection drain
    O->>A: Remove R1 from trust after evidence PASS
    O->>B: Remove R1 from trust after evidence PASS
    V-->>O: R2-only steady state verified
```

### Stage Gate Criteria

| Stage | Entry Criteria | Exit Criteria |
|---|---|---|
| **0. Baseline** | R1 healthy; inventory complete | Backups/config snapshots; owner & rollback approved |
| **1. Distribute** | R2 prepared; signer still R1 | All verifiers trust R2, no significant update failures |
| **2. Signer switch** | Bundle overlap deployed | New leaves under R2 issued and validated cleanly |
| **3. Workload rollover** | CA/issuance healthy | Client/server/gateway groups present R2, identity policies pass |
| **4. Retire R1** | No leaves/sessions depend on R1 past deadline | R1 removed, new handshakes PASS, no unexpected trust |
| **5. Steady state** | R2-only evidence OK | Audited closure and continuous monitoring |

### Rollback by State

- **Before signer switch:** Deployment can pause while staying on R1, though verify the trust bundle distribution state safely.
- **During signer switch:** Rolling back the signer to R1 while bundles trust both R1/R2 may be feasible if CA keys are uncompromised and policy permits; verify identity/TTL implications.
- **After removing R1:** Re-adding R1 expands **trust scope** rather than performing a harmless rollback; if R1 was compromised, this may be unacceptable.
- **After key compromise:** Never roll back to a compromised key or issuer solely to restore traffic. Prioritize containment and trusted identities.

**There is no "free" rollback in PKI.** Re-introducing an old root alters the set of trusted identities and chains.

## 28. Planned Rotation vs. Emergency Rotation

| Attribute | Planned Rotation | Compromise / Emergency Rotation |
|---|---|---|
| Objective | Prevent expiry, rotate PKI/keys periodically | Eliminate impersonation or unauthorized access capability |
| R1+R2 Overlap | Generally helpful to prevent outages | May need to **shorten or drop** compromised R1 trust immediately |
| Session draining | Follows migration schedule and capacity | May require rapid termination |
| Old issuer | Kept temporarily to issue/verify by phase | Stop signing immediately if issuer key is compromised |
| Backward compatibility | Important during transition | May prioritize security over availability |
| Monitoring | Expiry, handshake rates, rollout coverage | Misissuance, unauthorized identity, data access, abuse |
| Rollback | Constrained, usually has a fallback path | Never reintroduce compromised keys/roots |
| Governance | Change request, canary, maintenance window | Incident command, evidence preservation, containment |

**If a root CA is compromised**, you may have to drop the old root before all services finish migrating, accepting controlled disruption as a risk decision. The standard periodic overlap pattern **cannot be applied mechanically** during a root compromise.

### STRIDE Threat Model for Certificate Rotation

| STRIDE Category | Service Mesh Scenario | Primary Controls |
|---|---|---|
| **Spoofing** | CA/agent issues wrong SPIFFE ID or leaf key leaks, enabling workload impersonation | Attestation, CSR authorization, identity policy, key rotation, and revocation |
| **Tampering** | Trust bundle, CA chain, or SDS/secrets modified outside approved workflow | RBAC, authenticated distribution, integrity checks, GitOps audit |
| **Repudiation** | Unable to identify who switched signers, added a root, or altered mTLS policy | Issuance logs, CA fingerprints, change ID, principal, and timestamp |
| **Information Disclosure** | Private keys appear in logs, dumps, or Secrets with overly broad read RBAC | Secret isolation, encryption-at-rest, access audits, telemetry redaction |
| **Denial of Service** | Mass leaf expiration, trust split, or CA overload during a renewal storm | Early renewal, jitter, CA HA, trust-first rollout, synthetic probes |
| **Elevation of Privilege** | Unprivileged workload obtains a cert bearing a privileged identity or broad trust domain | Least-privilege signers, workload attestation, per-principal/action authorization |

**Sample threat statement:** A node agent can read another workload's service-account token while the issuer lacks validation binding CSRs to genuine namespaces and service accounts. The agent may attempt to request a certificate bearing an unauthorized identity; normal rotation will not fix this issuance flaw. You must secure attestation, issuer authorization, and token access while verifying principals at destination services.

## 29. Observing Certificate Health: Three Sources of Evidence

To confirm rotation succeeded, gather evidence across at least three layers:

1. **Issuer/CA:** did it issue a new certificate with the expected identity, issuer, and expiry?
2. **Proxy/data plane:** were the new certificate and trust bundle **received and activated**?
3. **Network/application:** do **new mTLS handshakes** with valid identities and authorization succeed over live routes?

```mermaid
flowchart TD
    CA["CA issuance and signer metrics"]
    SDS["SDS/secret status at data plane"]
    PEER["Peer certificate chain / trust validation"]
    FLOW["mTLS handshake outcomes and latency"]
    APP["Application authorization and business SLO"]
    TIME["Time sync / node health"]
    COR["Correlation by workload, cluster, trust domain, cert generation"]
    SOC["SRE/SOC runbook and alerts"]
    CA --> COR
    SDS --> COR
    PEER --> COR
    FLOW --> COR
    APP --> COR
    TIME --> COR
    COR --> SOC
```

### Suggested Metrics

| Metric / Signal | Meaning | Notes |
|---|---|---|
| **Certificate expiry seconds** | Time remaining until `NotAfter` of the active leaf | Separate active leaf vs. file on disk |
| **Trust bundle generation/version** | Whether the proxy has received R2 | Never log private keys |
| **Issuer/CA errors** | Rejected CSRs, signing failures, capacity exhaustion | Group by identity/cluster |
| **Certificate update success** | SDS/agent reload succeeded | Update attempted ≠ applied |
| **TLS handshake failures** | Chain mismatch, expired, not yet valid, unknown CA | Check both client and server sides |
| **mTLS connection share** | Fraction of connections using mutual TLS per telemetry | Exact definition varies by mesh |
| **Plaintext fallback count** | Detects unencrypted paths violating policy | Can indicate a critical security incident |
| **Peer principal mismatch** | Valid cert, wrong SAN/identity | Do not ignore; 403 may reflect new policy enforcement |
| **Time synchronization drift** | Risk of `NotBefore`/`NotAfter` errors | Per node / CA |
| **Active long-lived connections** | Old connections that may outlive cert rollover | Track draining and fresh-handshake checks |

Never rely on a mesh/vendor metric without reading its definition. Some metrics count TCP connections, others count HTTP requests or config pushes; **identical names like "mTLS success" do not always share the same unit**.

## 30. Deadline-Based Alerting and Renewal Budgets

A solid alerting strategy separates **approaching failures** from **active incidents**:

- **Info:** Leaf enters its renewal window; renewal begins.
- **Warning:** Multiple proxies fail to renew after retry intervals; remaining lifetime approaches the safety buffer.
- **Critical:** Remaining time falls below estimated response + renewal + rollout duration; or trust bundles are out of sync ahead of a scheduled signer migration.
- **Incident:** Certificates have expired, new mTLS handshakes fail, service SLOs degrade, or plaintext bypass occurs.

### Threshold Example

Assume:
- Workloads use leaf certificates with roughly a `24h` TTL.
- Renewal begins 8 hours prior to expiry.
- Warning fires if fewer than 4 hours remain and the active cert has not changed.
- Critical fires if fewer than 2 hours remain and issuance/activation still fails.
- Root/issuer certificates require **far longer lead-time alerts** aligned with mesh-wide trust rollout plans, not 2-hour leaf thresholds.

These are **examples only** and must be tuned to actual TTLs, CA incident recovery times, cluster count, and rollout speed. For ultra-short leaf TTLs, these numbers would not apply.

### A Practical Rule

If `remaining_validity < measured_recovery_time + required_safety_margin`, alert **before** waiting for SLO failure. For root migrations, monitor **trust-bundle coverage** and **old-chain dependencies**, not merely days until expiry.

## 31. Synthetic mTLS Probes and PASS Criteria

Monitoring `/healthz` over a connection pool can report OK even when certificates presented to **fresh handshakes** are broken. Controlled probes are essential:

- Establish **fresh TLS connections** from test workloads carrying valid identities.
- Verify expected peer SAN, trust domain, and certificate generation.
- Verify **bidirectional mTLS** and service authorization.
- Test mixed generations during overlap: client R1 ↔ server R2.
- Test new connections after R1 removal.
- Test that invalid identities, unknown roots, and expired certificates are **denied** without fallback.
- Test multi-cluster, VPN, and egress gateway paths if business-critical.
- Ensure probes **do not impact production security endpoints** and remain rate-limited.

### Three Tiers of "Success"

| Level | Evidence |
|---|---|
| **Configuration applied** | SDS/secret/trust bundle state on proxies reflects target generation |
| **Cryptographic validity** | Fresh handshake verifies peer cert/chain, identity, and mTLS policy |
| **Business availability** | Service responds validly, authorization holds, and latency/error SLOs pass |

Only when all three tiers align can a rollout be declared successful; an HTTP 200 over a cache or stale pooled connection is **not enough**.

## 32. Planned Leaf Rotation Runbook

### Pre-Change

- Confirm CA, control plane, agents, and secret distribution are healthy.
- Confirm workload inventory, identities, TTLs, and root chain.
- Verify time sync and network reachability from proxies to the CA/identity control plane.
- Confirm SDS/xDS channels and mTLS policies match strict expectations.
- Prepare fresh-handshake tests and identify rollback/incident owners.

### During Automated Renewal

1. Monitor issuance requests, identity/CSR checks, and signed cert chains.
2. Verify new certificates carry valid `NotBefore`/`NotAfter` and correct URI SAN/EKU/issuer.
3. Confirm proxies **activated** the new certs and rotated private keys if policy requires.
4. Run fresh mTLS handshakes against representative peers.
5. Watch handshake errors, authz denials, latency, and error budgets.
6. Do not restart the entire cluster just to "force a reload"; verify dynamic reload first.

### Post-Change

- Percentage of proxies actively presenting the new cert generation meets target.
- Zero expired certificates or neglected workload groups remain.
- Trust bundles still contain only approved CAs.
- DNS, NetworkPolicy, cloud routes, mesh routing, and ingress/egress gateways function normally.
- Record policy version, timestamp, owner, metrics snapshot, and any exceptions.

**For hourly/daily automated renewals**, runbooks should operate as automated telemetry, synthetic tests, and alerts rather than manual per-Pod procedures.

## 33. Root/Issuer Rotation Runbook

### Phase A — Inventory and Preparation

1. Record old/new CA fingerprints, subject/key IDs, issuer paths, and trust domains.
2. Inventory **all consumers**: sidecars, ambient agents, gateways, cross-cluster peers, external integrations, and webhook certs if applicable.
3. Define signer migration strategy, trust bundle overlap, fallback bounds, and sunset deadlines.
4. Verify owner approvals, CA key handling, HSM/KMS controls, audit logging, and backups.
5. Rehearse root rollover in staging with a **matching cluster topology**.

### Phase B — Trust First

1. Publish the R2 root/public certificate and distribute the R1+R2 trust bundle.
2. Update proxies/agents/gateways without granting direct read access to the root signer.
3. Wait for telemetry confirming **effective trust contexts** contain R2.
4. Run negative tests for unauthorized roots/identities to ensure adding R2 opens no unintended access.
5. Halt rollout if any cluster/agent fails to update.

### Phase C — Signing Shift

1. Switch the issuer to sign new certificates chaining to R2 once trust coverage meets threshold.
2. Renew leaf certificates in controlled waves; avoid hitting the CA from all workloads at once.
3. Test fresh mTLS across old and new leaf generations in both client and server roles.
4. Monitor ServiceAccount identities, authorization policies, and source/destination routing.
5. If the new signer malfunctions, evaluate rollback inside the trust overlap window **against the risk model**.

### Phase D — Sunset

1. Ensure leaves under R1 are no longer needed within the active acceptance set.
2. Drain or terminate old connections per migration deadlines and security requirements.
3. Remove R1 from trust bundles across all consumers and disable signing on the old issuer.
4. Verify fresh R2-only handshakes across all representative paths.
5. Audit and retire/destroy old CA keys per organizational policy; avoid leaving keys in broadly accessible backups.
6. Update PKI records and schedule the next certificate rotation.

**Note:** Exact sequencing can vary when using cross-signed chains, federation, or provider-managed CAs. Always verify which components **actually enforce trust paths** and confirm preflight checks prior to switching signers.

## 34. Incident 1 — Leaf Expiration Due to CA/Control Plane Unavailability

**Simulated context:** Mesh workload certs have short lifetimes. Due to a new network policy blocking CA/SDS connectivity or a control plane outage, several proxies fail to fetch new leaves. Existing mTLS connections continue operating, while new connections begin failing.

### Signals

- Multiple proxies show `NotAfter` dangerously close or already passed.
- CA issuance errors, retries, or SDS update failures climb.
- Error rates spike during deployments or connection-pool churn.
- Fresh-handshake probes fail even while some long-lived gRPC streams remain up.
- Errors cluster along specific nodes, namespaces, or network zones.

### Response

1. Confirm whether the failure is **leaf expiry** or a root/issuer trust mismatch.
2. Verify node/CA system clocks and signed certificate validity periods.
3. Inspect network paths from affected proxies/agents to the CA/control plane, firewall/CNI policies, and DNS.
4. Restore properly authorized issuance/reloading; **do not enable plaintext fallback**.
5. Confirm proxies load new certs and fresh handshakes pass with valid peer identities.
6. Monitor business SLOs; avoid mass Pod restarts while the CA is still overloaded.
7. Review renewal buffers, alerting thresholds, and capacity to prevent recurrence.

**Never conclude the CA is compromised solely from certificate expiration**; it may simply be a reachability or automation failure.

## 35. Incident 2 — Root Rotation Causing a Trust Split

**Simulated context:** Part of Cluster A has the R1+R2 bundle; Cluster B still holds only R1. The signer switched to R2, and some workloads present new leaves. A↔B traffic fails asymmetrically.

### Diagnosis

- Compare peer signer chains and active roots/trust bundles across each proxy and gateway.
- Run fresh handshakes for both A→B and B→A rather than testing HTTP over pooled connections.
- Distinguish unknown authority errors (client vs. server side) from SAN principal denials.
- Check offline clusters, SDS caches, and cross-cluster trust-domain federation sync.
- Inspect SNI, ALPN, and TLS contexts if gateways serve multiple listeners.

### Controlled Recovery

- Pause signer migration and halt additional leaf changes if safe.
- Push R2 to missing peers and confirm applied state.
- If R1 is uncompromised and policy approves rollback, evaluate temporarily issuing leaves under R1 as needed; do not improvise without authorization.
- Run probes and watch mTLS failure rates.
- Only remove R1 once all dependencies have migrated.

**Lesson:** "Published R2 to a ConfigMap" does not prove every proxy and cluster trusts R2.

## 36. Incident 3 — Misissued Identity or Compromised Private Key

**Simulated context:** A faulty issuance policy allows a workload to receive a certificate bearing another service's identity, or a workload private key is copied outside its authorized boundary.

### Distinguishing the Two Cases

- **Misissuance:** The CA issued a certificate with an unauthorized SAN/workload principal, typically due to broken attestation or CSR authorization.
- **Key compromise:** The certificate matches its profile, but an unauthorized party holds the private key and can impersonate the workload until expiry.

### Incident Actions

1. Isolate the misbehaving issuance path and halt certificate issuance for the affected principal/issuer.
2. Preserve CA signing logs, CSR identities, ServiceAccount/RBAC records, proxy session logs, and policies.
3. Assess the identity's permissions, accessed services, and potentially exposed data.
4. Deny affected principals/service paths and narrow network reachability if required.
5. Rotate leaf certificates **and private keys**, revoking/disabling the issuer if signing keys were also exposed.
6. Terminate/drain existing sessions per security decision; do not assume expiry severs live connections.
7. Fix attestation, namespace/service account permissions, and signing policies.
8. Run negative identity tests and restore services under approval.

**Never re-add a compromised root/issuer key to the trust chain merely to restore availability.** Accept controlled downtime and prioritize new trusted material.

## 37. Safe Inspection Commands for X.509 and Kubernetes

The following examples inspect only **public certificates** or Pod metadata within authorized environments. Never use them to dump private keys, SDS secret payloads, or Kubernetes Secrets. Never execute against unauthorized systems.

### Inspecting Metadata of Authorized Certificate Files

```bash
# Inspect only authorized public certs; never pass private keys.
openssl x509 -in workload.crt -noout -subject -issuer -dates -serial
openssl x509 -in workload.crt -noout -ext subjectAltName
openssl x509 -in issuer.crt -noout -text

# Check fingerprints to compare root generations (public cert).
openssl x509 -in root-r1.crt -noout -fingerprint -sha256
openssl x509 -in root-r2.crt -noout -fingerprint -sha256
```

**Do not confuse certificate fingerprints with secrets or tokens.** Fingerprints help identify certificate generations, but they do not replace chain validation. If `issuer.crt` contains sensitive material beyond public certificates, handle it under policy.

### Kubernetes Object Inspection — Without Touching Secrets

```bash
# Inspect mesh workloads, namespace/service-account bindings, and Pod status.
kubectl get pods -n payments -o wide
kubectl get serviceaccounts -n payments
kubectl get networkpolicy -n payments

# Inspect identity fields on PodSpec without retrieving tokens.
kubectl get pod payments-api-demo -n payments \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}{.spec.nodeName}{"\n"}'

# Check namespace admission constraint labels per policy.
kubectl get namespace payments --show-labels
```

**Only reference Pods and namespaces that actually exist in your lab.** Never paste full YAML manifests containing sensitive environment variables or projected token paths into public tickets.

### On Mesh-Specific Diagnostic Tools

Mesh tools provide commands to inspect certs, SDS, and proxy status; some admin flags can expose **private keys, CA bundles, or tokens**. Use only commands/flags showing metadata such as expiry, issuer, and SAN without dumping raw keys, strictly within RBAC limits. **Never dump full secret configs and paste them into chat or tickets**.

## 38. Sample Policy for Operational Rotation (Vendor-Neutral)

This example expresses **control objectives**, not a manifest meant for direct ingestion into Istio, Linkerd, Consul, cert-manager, Cilium, Envoy, or Kubernetes.

```yaml
policyId: MESH-MTLS-ROTATION-010
service: SECURITY_NETWORK_SECURITY
moduleTopic: "Certificate rotation in a service mesh"
scope:
  namespaces: ["payments", "frontend"]
  trustDomains: ["cluster.local"]
identity:
  issuerAuthorization: "verify-bound-workload-identity"
  requireUriSanIdentity: true
  restrictCrossNamespaceImpersonation: true
crypto:
  requireMutualTls: true
  disallowPlaintextFallback: true
  privateKeyRotation: "follow-approved-mesh-profile"
lifecycle:
  leafTtlExample: "24h"
  renewalBeforeExpiryExample: "8h"
  retryWithJitter: true
  enforceClockSync: true
  alertBeforeExpiration: true
caRotation:
  mode: "trust-first"
  stages:
    - prepare-new-trust-anchor
    - distribute-old-and-new-trust-bundle
    - verify-active-trust-coverage
    - switch-issuing-chain
    - renew-leaf-certificates
    - verify-fresh-mtls-handshakes
    - retire-old-leaves-and-connections
    - remove-old-trust-anchor
  rollbackRequiresSecurityApproval: true
observability:
  monitorLeafAndRootExpiry: true
  monitorAppliedTrustGeneration: true
  monitorFreshHandshakeFailures: true
  monitorPeerIdentityAuthorization: true
  redactPrivateKeysAndTokens: true
failureHandling:
  noTrustAllOrInsecureSkipVerify: true
  doNotSwitchToPlaintext: true
  preserveEvidenceAndNotifyOwners: true
```

**Values like 24h/8h are educational examples only.** Do not treat them as vendor defaults; real values must align with CA scale, control-plane availability, and incident recovery times.

## 39. Istio Example: STRICT mTLS Policy Is a Separate Control

In Istio deployments supporting these APIs, `PeerAuthentication` can enforce inbound mTLS at the namespace level.

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: default
  namespace: payments
spec:
  mtls:
    mode: STRICT
```

**This is a conceptual security configuration example**; it does not execute root/leaf rotation and does not guarantee every mesh/ambient/gateway path has been validated. Verify mesh revision/version, active traffic policies, sidecar injection/ambient enrollment, and proxy reachability.

### Common Mistakes

- Assuming STRICT issues or renews certificates: **no**, it governs peer TLS acceptance; renewal belongs to the identity/CA lifecycle.
- Leaving PERMISSIVE mode enabled long-term as a "fix" for cert mismatches without a sunset deadline: allows unapproved plaintext traffic.
- Verifying client→server while forgetting **server verification of client identity**.
- Enabling mTLS without `AuthorizationPolicy`/app authz: any CA-trusted identity may still connect more broadly than business intent allows.
- Leaving direct Pod paths that bypass proxies/PEPs: proxy TLS policies do not protect unintercepted paths.

### Value of Negative Testing

A client lacking an approved identity or using an untrusted CA must **not** find an alternate plaintext or direct-Pod fallback path inside strict zones. Test against lab mock endpoints rather than probing production admin services.

## 40. Safe Lab: Simulating Two Root CA Generations

The goal of this lab is understanding trust-update ordering, **not generating real production certificates**. Roots, workloads, and trust bundles are simulated objects or test certificates managed by your organization.

### Context

- Old root `R1`; new root `R2`.
- Client proxy `C` and server proxy `S` in a lab cluster.
- Both C and S carry distinct URI SAN identities under a test trust domain.
- Strict TLS; no plaintext fallback.
- Test harness verifies CA chain, validity, and expected principal.

### State Matrix

| Test | C Trusts | S Trusts | C Presents | S Presents | Expected Result |
|---|---|---|---|---|---|
| A: Baseline | R1 | R1 | R1 | R1 | mTLS PASS if identity authorized |
| B: Trust update | R1+R2 | R1+R2 | R1 | R1 | PASS; R2 not yet used |
| C: New server cert | R1+R2 | R1+R2 | R1 | R2 | PASS if both verify chain and identity |
| D: Both new | R1+R2 | R1+R2 | R2 | R2 | PASS |
| E: Remove R1 too soon | R2 | R1+R2 | R1 | R2 | FAIL on one/both sides depending on TLS roles/peer validation |
| F: Correct retirement | R2 | R2 | R2 | R2 | PASS |
| G: Rogue CA | R2 | R2 | Not under R2 | R2 | FAIL; no fallback |
| H: Wrong identity | R2 | R2 | R2 with wrong identity | R2 | **Authz DENY** even if chain validates |

**Separate "TLS verify fail" from "authorization deny."** In test H, an implementation may reject inside identity-aware connection policy or at a post-TLS authorization layer; attach evidence to the right layer.

### Outage Experiments

1. When the CA/control plane goes unavailable **before the renewal deadline**, existing connections may remain operational.
2. Verify proxies retry and alerts trigger as expiration approaches.
3. Once old certificates expire, fresh handshakes must be rejected by certificate validation.
4. Once the CA recovers, certificates renew and activate **without disabling TLS verification**.
5. Measure traffic SLOs and CA request volume when many workloads renew concurrently.
6. Audit source node time and policy/firewalls if failures affect only one cluster subset.

**Never send test probes to cloud metadata endpoints, kubelets, or production CA admin endpoints** for lab exercises. Use TLS mock services and test CAs with simulated identities.

## 41. Gherkin — Testing Certificate Rotation in a Service Mesh

The scenarios below target **authorized lab/staging environments** with mocked CAs/trust bundles or test mesh configurations.

```gherkin
Feature: Service mesh certificate rotation preserves mutual TLS and identity

  Scenario: Leaf renews before expiry without plaintext fallback
    Given a workload certificate is inside its configured renewal window
    And the identity CA is healthy
    When the mesh agent requests a new certificate
    Then the proxy activates a valid certificate before the old one expires
    And new connections still require mutual TLS

  Scenario: A new certificate retains the authorized workload identity
    Given a service account has an approved workload identity
    When its proxy receives a renewed certificate
    Then the certificate chain validates under approved trust anchors
    And its URI SAN matches the intended workload identity

  Scenario: Certificate and private key must match during reload
    Given a proxy has active TLS material
    When a certificate update is delivered
    Then the proxy does not activate a certificate with an unrelated private key
    And an invalid update does not disable TLS verification

  Scenario: Trust bundle is distributed before root signer migration
    Given mesh peers currently trust root R1
    And a new root R2 is prepared
    When the platform performs a planned root rotation
    Then all required verifying peers accept R2 before leaf issuance under R2 begins
    And the rollout blocks on incomplete trust coverage

  Scenario: Mixed leaf generations work only during approved trust overlap
    Given client and server trust R1 and R2
    When one peer presents an approved R1 leaf and the other an approved R2 leaf
    Then a fresh mutual TLS handshake succeeds if both identities are authorized
    And peer authorization remains unchanged

  Scenario: Removing a root before leaf retirement causes a detectable failure
    Given one peer still presents a certificate under root R1
    And another peer trusts only root R2
    When they initiate a fresh TLS connection
    Then trust-path verification fails as designed
    And the system does not retry with plaintext

  Scenario: Old root is removed after verified migration
    Given all required peers have valid certificates chaining to R2
    And old R1 sessions have been handled according to policy
    When the platform removes R1 from all trust bundles
    Then fresh mutual TLS handshakes continue to succeed
    And certificates under unauthorized R1 are rejected

  Scenario: A certificate can be trusted but not authorized
    Given a client holds a valid certificate under an approved CA
    And its workload principal is not allowed to call the protected API
    When the client requests the protected operation
    Then service authorization rejects the operation
    And network trust alone does not grant resource access

  Scenario: Long-lived connections do not replace fresh handshake tests
    Given an existing gRPC connection was created before certificate renewal
    And the proxy now presents a new certificate on new handshakes
    When a synthetic test opens a fresh TLS connection
    Then the new peer certificate and identity are validated
    And success of the old gRPC connection is not counted as renewal proof

  Scenario: Clock skew does not produce silent bypass
    Given a node clock is outside the allowed skew budget in a simulated environment
    When the proxy validates a not-yet-valid or expired certificate
    Then validation fails according to time constraints
    And an alert identifies the node or time synchronization issue

  Scenario: Issuer rotation remains compatible with approved root
    Given old and new issuing CAs chain to the approved root
    And both intermediates meet certificate profile requirements
    When workloads begin presenting new issuer certificates
    Then peer trust and identity validation remain successful
    And unsupported or incomplete certificate chains are rejected

  Scenario: Control plane interruption does not force insecure downgrade
    Given an isolated proxy temporarily cannot reach its certificate issuer
    When a certificate renewal attempt fails
    Then the proxy retries with policy-approved backoff and alerts
    And it does not disable verification or accept plaintext as a workaround

  Scenario: Multi-cluster federation maintains explicit trust-domain authorization
    Given two clusters have authorized cross-domain traffic
    When a root or issuer is rotated in one cluster
    Then the remote cluster receives required trust updates before signer change
    And service policies still reject unapproved principals

  Scenario: Sensitive key material is not revealed during diagnostics
    Given an operator needs to inspect proxy certificate expiry
    When a certificate rotation investigation is performed
    Then only approved public certificate metadata and status are collected
    And private keys, bearer tokens and raw TLS secrets are not logged

  Scenario: Compromised issuer does not reenter trust as a rollback
    Given an issuer signing key is confirmed compromised
    When the incident team migrates identities to a new trusted issuer
    Then the compromised signing path is disabled
    And recovery does not restore insecure issuer trust for availability

  Scenario: Egress and ingress gateway rotations are classified separately
    Given an application uses mesh mTLS and a public ingress TLS certificate
    When the public ingress certificate expires
    Then the incident is attributed to the ingress certificate lifecycle
    And unrelated mesh workload CAs are not rotated without evidence
```

### PASS Criteria

- Every new certificate has the right chain, URI SAN, EKU, time validity, and key pair.
- Trust bundles are active on **all required verifiers** prior to signer switch.
- Fresh handshakes succeed bidirectionally with approved identities.
- Invalid, expired, and untrusted certificates are denied; zero plaintext fallback.
- Zero authorized business requests fail post-rollout.
- Observability covers issuer, proxy, datapath, and application evidence.
- Zero private key or token exposure in test artifacts.
- Rollback and emergency procedures never re-accept a compromised CA.

## 42. Common Misconceptions

**"Mesh certificates auto-renew so we don't need TLS checks."** False. Renewals can stall in the control plane/SDS or fail to activate on proxies.

**"Just set a very long TTL and the problem disappears."** False. Long TTLs extend exposure windows if keys leak and do not solve identity or authorization bugs.

**"Root rotation just means replacing the root Secret once."** No. You must update **trust consumers**, switch the signer, renew leaves, and verify removal of old trust.

**"Presented certificates and trusted CA bundles are the same thing."** No. They are two distinct categories of TLS material.

**"Once every Pod is Ready, the mesh definitely trusts R2."** No. Readiness probes may not check fresh TLS handshakes or trust bundle generations.

**"Adding R2 to the bundle and immediately signing under it is always safe."** Not guaranteed. You must verify **effective distribution** across all proxies and gateways.

**"Keeping R1+R2 forever is safer."** No. Broader trust preserves acceptance of an old issuer that should be retired.

**"Leaf rotation always generates a new private key."** Not guaranteed by default. Behavior depends on the mesh/CA profile and must be verified.

**"Renewing a cert with the old key resolves key compromise."** No. An attacker holding the leaked key can still use it.

**"Certificate expiration automatically closes active gRPC connections."** Never assume this. TLS validation typically happens at handshake time; connection lifecycles must be managed explicitly.

**"If a root CA is compromised, run standard overlap migration."** Not always appropriate. Emergency rotation may prioritize rapid trust removal even with controlled disruption.

**"The mesh CA is also the public TLS CA for browsers."** No. Public ingress TLS and internal workload mTLS normally have separate trust stores, owners, and lifecycles.

**"Installing cert-manager in the cluster means all sidecars use cert-manager."** No. Explicit integration with the mesh CA/identity subsystem is required.

**"A valid trust anchor proves the caller can invoke any API."** No. Principal authorization is still mandatory.

**"A TLS error always means an expired certificate."** No. It may be a chain mismatch, missing intermediate, wrong SAN, not-yet-valid window, client authz rejection, SNI mismatch, or CA trust issue.

**"Restarting all Pods fixes certificate rotation."** No. It can amplify CA load and cause outages; diagnose certificate distribution state first.

**"Control plane Ready means leaf rotation works."** No. Reachability, attestation, SDS delivery, and proxy activation must be verified independently.

**"Mesh mTLS automatically encrypts every byte inside the application process."** Not guaranteed. Sidecar-based mTLS typically secures **proxy-to-proxy** hops rather than app-to-sidecar localhost traffic; threat models must separate those boundaries.

**"mTLS replaces firewalls and NetworkPolicy."** No. mTLS authenticates the channel and peer; firewalls segment network reachability.

**"An HTTP 200 proves the new certificate is being used."** Not if the HTTP client reused a TLS session/connection or received a cached response.

**"One proxy log covers every path."** No. Mesh bypasses, direct node paths, or external ingress/egress flows may fall outside proxy telemetry.

## 43. Safe Certificate Rotation Implementation Checklist

- [ ] Inventory leaf, intermediate, root, trust bundle, and control-plane/webhook/ingress/gateway certificates by purpose.
- [ ] Identify CA/issuer owners, signer key locations, approvers, and recovery contacts.
- [ ] Ensure every workload certificate carries the expected URI SAN/identity, EKU/profile, issuer chain, and TTL.
- [ ] Ensure CSR/attestation prevents ServiceAccounts from claiming unauthorized identities.
- [ ] Protect private keys; never log, recklessly export, or reuse keys across identities.
- [ ] Set renewal lead times safely above CA outage, network latency, clock skew, retry, and rollout budgets.
- [ ] Configure jitter and backoff to prevent CA signing storms.
- [ ] Monitor clock synchronization across control plane, nodes, and agents.
- [ ] Track Secret/SDS reloads using **applied success** metrics rather than attempted counts alone.
- [ ] Ensure cert/key activation is atomic or consistent per implementation.
- [ ] Confirm proxies never fall back to disabled TLS verification, trust-all, or plaintext on renewal errors.
- [ ] Enforce **trust-first** root rotation with bundle overlap and gated signer switches.
- [ ] Collect proof that every proxy/gateway/cluster consumer trusts R2 before R2 signs production leaves.
- [ ] Test mixed leaf generations using fresh client and server handshakes during overlap.
- [ ] Verify authorization principal mappings continue working across trust-domain or issuer transitions.
- [ ] Drain/retire old-chain leaves and long-lived sessions before removing R1.
- [ ] Enforce deadlines on trust overlap; remove R1 from all bundles once migration is verified.
- [ ] Never roll back to a compromised signer or trust anchor after root/issuer compromise.
- [ ] Assign owners, trust scopes, and cross-cluster tests for multi-cluster/federation policies.
- [ ] Separate ingress TLS, egress SaaS TLS, mesh mTLS, and webhook serving certificate lifecycles.
- [ ] Verify external CA/cert-manager integrations actually provision the intended consumers.
- [ ] Keep strict mTLS alongside network segmentation and egress gateway policies enforced.
- [ ] Maintain least privilege across Kubernetes RBAC, Pod Security, firewalls, and workload IAM.
- [ ] Restrict CA/control-plane reachability to required DNS/VPN/NetworkPolicy paths instead of allowing all destinations.
- [ ] Build synthetic probes that always force fresh TLS handshakes and check peer identities.
- [ ] Include negative tests for unknown CA, wrong identity, expired cert, NotBefore skew, and plaintext.
- [ ] Ensure CNI, host, and mesh telemetry detect potential bypass paths.
- [ ] Base alerts on **active** certificates, renewal failures, trust bundle generations, and handshake errors.
- [ ] Size alert thresholds with recovery margin ahead of `NotAfter` instead of copying thresholds from different TTLs.
- [ ] Distinguish leaf expiry, root trust splits, misissuance, and private-key compromise incidents.
- [ ] Maintain playbooks for CA outages, clock drift, failed root migrations, and credential incidents.
- [ ] Never test against unauthorized production root keys, metadata endpoints, or kubelets.
- [ ] Manage all CA/trust bundle changes via versioned IaC/GitOps, change review, and canary waves.
- [ ] Bound rollbacks under security-owner approval rather than arbitrarily broadening trust.
- [ ] Re-verify secret distribution, TLS stack, issuer, and policy compatibility after deployments or mesh upgrades.
- [ ] Evaluate latency, TLS handshake CPU overhead, CA capacity, and SLOs during planned rotations.
- [ ] Collect post-rotation evidence: new chain, R2-only root bundle, fresh handshakes, authorization, and business health.

## 44. Conclusion and References

**Certificate rotation in a service mesh** sits at the intersection of **PKI trust, workload identity, TLS session lifecycle, distributed configuration, and network operations**. An unexpired certificate does not guarantee every service holds the right identity, and storing a new root CA in a cluster does not guarantee every proxy trusts it yet.

Decisive distinctions:

- **Leaf rotation** maintains individual workload identities and typically relies on automation with short lifetimes, retry/jitter, and safe secret activation.
- **Intermediate rotation** swaps the issuer while still chaining to the existing root if policies and chains stay valid.
- **Root rotation** replaces the mesh-wide trust anchor, requiring **trust bundle distribution prior to signer switch**, bounded overlap, mixed-generation testing, and old-root removal once dependencies end.
- **Compromise rotation** prioritizes purging exposed issuers/keys and cutting sessions/access over rolling back to untrusted material.
- **mTLS** authenticates peers and encrypts traffic along the datapath scope, but **does not replace firewalls, Kubernetes NetworkPolicy, VPN segmentation, IDS/IPS, cloud IAM, or API authorization**.

A successful procedure must verify **(1) valid certificate/trust at the issuer**, **(2) material applied on proxies**, **(3) fresh TLS handshakes and exact peer identities**, and **(4) secure business traffic meeting SLOs**.

### Further Reading

- **RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** validity, chains, extensions, and revocation concepts.
- **RFC 8446 — TLS 1.3:** handshakes, peer authentication, session semantics, and channel security.
- **SPIFFE standards:** workload identity, SPIFFE IDs, X.509-SVIDs, and trust bundles/federation per relevant specification version.
- **Envoy documentation:** Secret Discovery Service, dynamic TLS certificates, validation contexts, and active connection behavior.
- **Istio documentation:** security architecture, workload identity, certificate management/CA integration, root CA rotation, PeerAuthentication, and AuthorizationPolicy.
- **Linkerd documentation:** identity trust anchor/issuer lifecycle, certificates, automatic rotation, and version-specific health checks.
- **Consul service mesh documentation:** Connect CA providers, intentions, and CA root rotation.
- **cert-manager documentation:** Certificate/Issuer/ClusterIssuer resources, renewals, and trust-manager integrations where deployed.
- **Kubernetes documentation:** Services, NetworkPolicy, ServiceAccounts, RBAC, Secrets, Pod Security, and admission webhooks.
- **NIST SP 800-57:** key management lifecycle; **NIST SP 800-207:** zero trust workload identity; **NIST SP 800-190:** container security.
- **Cloud provider managed mesh/PKI documentation:** CA ownership, root rotation procedures, KMS/HSM usage, and audit logging for your environment.

**Applicability limits:** Resource names, default certificate TTLs, secret reload mechanics, xDS/SDS support, multi-cluster federation, cert-manager integrations, and rollback capabilities **vary by mesh, CNI, and cloud provider version**. Always validate against your actual version using staging environments, synthetic fresh handshakes, and applied-state telemetry; never treat an illustrative YAML snippet or conceptual runbook as a universal rollout recipe.
