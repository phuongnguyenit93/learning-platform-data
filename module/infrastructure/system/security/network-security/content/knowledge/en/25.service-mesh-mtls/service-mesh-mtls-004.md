# Workload Identity in a Service Mesh

> **Chapter:** Service mesh and mTLS  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Multi-layered secure network design spanning segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Kubernetes, and cloud infrastructure.  
> **Focus:** Binding a **verifiable cryptographic identity** to a workload, conveying that identity over mTLS connections in a service mesh, and using it to enforce least-privilege communication policies; governing issuance, rotation, revocation, trust-domain federation, and incident investigation.

## 1. What Is Workload Identity in a Service Mesh?

In microservices/Kubernetes environments, an application can run across dozens of Pods, continuously rescheduled or autoscaled. **Pod IPs are unstable**, one node can host many workloads, and two workloads can share NAT, a VPN, or a network subnet. Relying solely on IP addresses to decide which service can call which service easily breaks when topology changes.

**Workload identity** is the **logical identity of a process/service or replica group** verified by a trusted system and bound to cryptographic proof, typically a short-lived X.509 certificate. In a service mesh, proxies or agents can use this identity in **mutual TLS (mTLS)** so both sides authenticate each other and encrypt the transmission channel.

Example:

- Workload **orders** runs under Kubernetes ServiceAccount **orders** in namespace **shop**.
- The mesh issues a corresponding identity, e.g., **`spiffe://cluster.local/ns/shop/sa/orders`** in an Istio setup using trust domain **`cluster.local`**.
- When **orders → payments**, the proxy proves the `orders` identity with a certificate and verifies the `payments` identity.
- A policy on the `payments` side permits only the **`orders`** identity on approved ports/routes.
- If another Pod on the same subnet carrying identity **`debug`** attempts to connect, mTLS may still authenticate `debug`; **`AuthorizationPolicy` must deny it** because `debug` is not on the allowlist.

**Do not equate identity with permission:** mTLS proves *who you are within a trust domain*, whereas authorization decides *what you are allowed to do at the destination service*. Both steps matter.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **IP/node/Pod/namespace/ServiceAccount identity, user identity, and workload identity**.
2. Explain **SPIFFE ID, trust domain, SVID, workload attestation, and trust bundle** models.
3. Trace the lifecycle **bootstrap → workload verification → certificate issuance → mTLS → authorization → rotation/revocation**.
4. Understand differences between **Istio sidecar, Istio ambient ztunnel/waypoint, Linkerd, and SPIRE**.
5. Author illustrative **`PeerAuthentication` and `AuthorizationPolicy`** rules and recognize L4/L7 scope.
6. Explain risks of **shared ServiceAccounts, proxy bypass, `PERMISSIVE`, cross-cluster trust, and key compromise**.
7. Combine **Kubernetes RBAC, NetworkPolicy, admission, IAM, TLS, PKI, and observability** in a Zero Trust architecture.
8. Test authorized ALLOW/DENY flows, read logs, and execute runbooks when mTLS/identity fails.

## 2. Why Is an IP Address Not Enough as a Service Identity?

| Attribute | How can it change/be spoofed? | What is it used for? |
|---|---|---|
| **Pod IP** | Pod recreation/reschedule, CIDR changes, NAT | Routing/flow diagnostics |
| **Node IP** | One node runs many workloads; nodes have multiple interfaces | Infrastructure and host policies |
| **Source IP** | SNAT via LB, sidecar, egress gateway, or NAT | Supporting network evidence |
| **DNS/Service name** | Resolves to other endpoints, may not reflect caller | Service discovery and expected server name |
| **Namespace** | Kubernetes resource grouping, does not isolate traffic on its own | Organization/RBAC scope |
| **ServiceAccount** | Kubernetes identity assigned to workloads by binding | Key input for mesh workload verification |
| **SPIFFE ID** | Logical string in a trust domain verified via SVID | Peer authentication, authorization |
| **JWT user subject** | End-user identity authenticated by IdP | User-level authorization, not a replacement for workload identity |
| **Workload instance ID** | Pod UID, VM ID, or replica incarnation | Forensics, not equivalent to service-level principal |

A source IP might belong to **orders at 10:00** and belong to a different workload after rescheduling; IP-based firewalls remain useful for controlling paths, but **do not replace policies based on verified identity** when distinguishing services.

### 2.1. Service identity is not instance identity

Multiple **`orders`** replicas can receive individual certificates sharing the **same workload principal**, such as **`spiffe://cluster.local/ns/shop/sa/orders`**. This is convenient because authorization follows function rather than Pod IP.

Consequence: if one replica is compromised or a malicious Pod runs under the **same ServiceAccount**, principal-based policies **cannot distinguish the two replicas**. Protect **Pod creation rights, ServiceAccount assignment, admission, node/runtime security, and supply chain**.

### 2.2. Workload identity is not user identity

A checkout request may be submitted by **user A** via the frontend, while the service-to-service call **frontend → orders** is mTLS-authenticated as the **frontend workload**. The backend must still verify **whether user A has rights to the order** via valid tokens/delegation/app logic. Never allow all user actions simply because the frontend has an mTLS identity.

## 3. Multi-Layer Identity Model

~~~mermaid
flowchart TD
    U[End user identity / OAuth2 JWT] --> F[Frontend application]
    K[Kubernetes ServiceAccount / Runtime Metadata] --> A[Workload attestation]
    A --> CA[Mesh CA / SPIRE / Identity Control Plane]
    CA --> CERT[X.509 workload certificate + trust bundle]
    CERT --> P1[Frontend proxy/agent]
    P1 -->|mTLS peer identity| P2[Orders proxy/agent]
    P2 --> AUTH{Authorization policy}
    AUTH -- ALLOW --> O[Orders application]
    AUTH -- DENY --> D[Reject + security event]
    U -. User token/delegation if designed .-> O
~~~

Four controls serve distinct goals:

1. **Workload authentication:** the caller proves its service/proxy identity via mTLS.
2. **Peer authorization:** policy permits which workload principals may connect/call the target service.
3. **End-user authorization:** the application decides which user/tenant may operate on data.
4. **Network reachability:** CNI NetworkPolicy, firewalls, VPNs, and routing restrict which paths can reach an endpoint.

No single layer protects completely. **mTLS does not block traffic bypassing the proxy if bypass paths are allowed**; NetworkPolicy does not verify users; Kubernetes API RBAC does not govern HTTP route permissions.

## 4. SPIFFE: Portable Workload Identity

**SPIFFE** (Secure Production Identity Framework for Everyone) defines a standard way to represent workload identity and verifiable proof, overcoming limits of tying permissions to static IPs, VM names, or cloud accounts.

### 4.1. SPIFFE ID structure

~~~text
spiffe://<trust-domain>/<workload-path>

Illustrative examples:
spiffe://prod.example.com/ns/shop/sa/orders
spiffe://prod.example.com/ns/shop/sa/payments
spiffe://staging.example.com/ns/shop/sa/orders
~~~

Per SPIFFE, the **scheme** is **`spiffe`**, **trust domain** is the authority component, and **path** describes identity per the issuing system's rules. **There is no mandatory rule that every SPIFFE ID contain `ns`/`sa`**; that is simply a convention used by Istio/Kubernetes in certain configurations.

### 4.2. What does a trust domain indicate?

A trust domain defines the **trust boundary tied to an identity issuer and verification keys**. Two strings with the same path under different trust domains are **not automatically the same identity**:

~~~text
spiffe://prod.example.com/ns/shop/sa/orders
spiffe://dev.example.com/ns/shop/sa/orders
~~~

If production and development require separate authorities, **do not place them in the same trust domain just because ServiceAccount names match**. Cross-domain trust decisions must be explicit, with an owner, policy, and testing.

### 4.3. SPIFFE ID is not a login token

A SPIFFE ID is an **identifier/identity string** that other parties can know. Authentication proof is a **verifiable SVID** and possession of the associated private key/cryptographic proof, not merely placing a SPIFFE ID string in an HTTP header.

## 5. SVID: Proof to Verify a SPIFFE ID

An **SVID** (SPIFFE Verifiable Identity Document) carries a SPIFFE identity in a cryptographically verifiable document. Two key forms:

| Form | Proof | Best suited for | Risks / notes |
|---|---|---|---|
| **X.509-SVID** | X.509 certificate with SPIFFE ID in URI SAN, bound to private key | Workload-to-workload mTLS | Protect keys, chains, validity, SANs, and trust bundles |
| **JWT-SVID** | Signed JWT for a workload identity, with audience and validity | Cases where direct mTLS cannot be used or crossing suitable boundaries | Bearer/replay risk if stolen; verify issuer/audience/time and protect tokens |

**In service mesh mTLS**, the common model is **X.509 certificates** bound to workload identity, automatically issued and rotated by the mesh CA/issuer.

### 5.1. Fields to verify when using X.509-SVID

- Trust chain up to an allowed **trust bundle** for the trust domain.
- **URI SAN** containing the exact expected SPIFFE ID, not merely checking a valid signature.
- **`notBefore`/`notAfter`** timestamps, synchronized clocks, and acceptable clock skew bounds.
- Key usage/extended key usage and X.509/mTLS constraints per the mesh implementation.
- **Trust domain, workload principal, and application scope** policies.
- Signature verification during handshake: the cert presenter must **possess the corresponding private key**.

### 5.2. A valid chain does not mean permission to call a service

A CA may issue certificates to **`orders`, `inventory`, and `admin-job`**. Payments should allow only authorized identities in policy. The **trust anchor** states who is authenticated, whereas **`AuthorizationPolicy`** states which identity may invoke a specific operation.

### 5.3. Never transmit X.509 private keys in logs

Do not push certificate private keys, raw SVID JWTs, service account bearer tokens, or SDS secrets to tickets or central logs. Keep only **fingerprints/serials where needed, verified SPIFFE principals, expiry, issuer references, and policy decisions** under administrative access control.

## 6. SPIRE: Registering and Attesting Real Workloads

**SPIRE** is an implementation of SPIFFE, typically comprising a **SPIRE Server** and **SPIRE Agents**. SPIRE issues workload identities based on **node attestation** and **workload attestation**.

~~~mermaid
flowchart TB
    SR[SPIRE Server + Registration Entries] --> AG[SPIRE Agent on Node]
    AT[Node attestation / selector] -. Verifies node .-> AG
    W[Workload process / Pod] --> API[Local SPIFFE Workload API]
    API --> AG
    AG --> WA[Workload attestation: process / K8s metadata]
    WA --> ID{Match selectors / registration?}
    ID -- Yes --> S[X.509-SVID/JWT-SVID + trust bundle]
    ID -- No --> DENY[No matching identity]
    S --> W
~~~

### 6.1. Node attestation

The agent must prove it belongs to an authorized node/instance, depending on the environment via **Kubernetes, cloud instance identity, or another supported method**. If an untrusted agent/node still obtains SVIDs, all downstream mTLS rests on **misplaced trust**.

### 6.2. Workload attestation

The agent identifies **which process/Pod is calling the Workload API** via trusted OS/Kubernetes metadata, rather than trusting a self-declared text header. Registration selectors can include **namespace, ServiceAccount, Pod attributes, or process UID/GID** depending on plugins.

**Risk:** if someone has permission to create a Pod with a highly privileged ServiceAccount, they can obtain the **same workload identity**. Combine **Kubernetes RBAC, admission, node hardening, runtime isolation, and workload admission restrictions**.

### 6.3. The Workload API is a local trust boundary

The SPIFFE Workload API is typically exposed over a **local endpoint/socket** for workloads to fetch identities/trust bundles. Socket access, host filesystem mounts, and attestation metadata must be protected. **Never expose the Workload API publicly to the Internet** or mount the socket broadly into unauthorized containers.

### 6.4. SPIRE and Istio are not necessarily one system

Istio can use its **own CA/identity mechanism** or integrate with SPIRE/external CAs by design. SPIFFE is a **standard**, SPIRE is **one implementation**; service meshes such as Istio and Linkerd have their own identity mechanisms—do not assume every product runs a SPIRE agent.

## 7. Kubernetes ServiceAccount: Input to Workload Identity

A Pod may specify **`spec.serviceAccountName`**, or use **`default`** if omitted. In many Kubernetes-deployed meshes, service proxy identity is tied to **namespace + ServiceAccount**, not directly to Kubernetes Service names or Pod IPs.

Example:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: shop
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders
      containers:
        - name: orders
          image: registry.example.invalid/orders:v1
          ports:
            - containerPort: 8080
~~~

The manifest above **illustrates identity binding only**, not a production deployment: it lacks probes, resource limits, image signatures, NetworkPolicy, `securityContext`, rollout settings, and a sample app. It **does not automatically enable Istio injection or mTLS**.

### 7.1. Do not share one ServiceAccount across all workloads

If `orders`, `payments`, and debug Pods all run under the **`default` ServiceAccount**, identity-based mesh policies cannot easily distinguish them. Use **dedicated ServiceAccounts per trust/permission boundary**—not necessarily one SA per replica if replicas share the exact same function and permissions.

### 7.2. Kubernetes RBAC permissions differ from mesh permissions

Kubernetes RBAC grants **API verbs/resource permissions** to a ServiceAccount, e.g., reading ConfigMaps or listing Pods. Mesh mTLS identity derived from that ServiceAccount **does not automatically grant Kubernetes API rights**; conversely, a ServiceAccount with high Kubernetes API rights should not automatically be allowed to call every service.

**Sharing a ServiceAccount links risks:** a Pod using an SA with broad API rights or broad mesh roles can impact both control plane and data plane if compromised.

### 7.3. Projected ServiceAccount tokens

Mesh/identity control planes can use **time-bounded, audience-scoped service account tokens** as part of bootstrapping and attestation. Never log tokens, share them arbitrarily across containers/namespaces, or treat Kubernetes SA JWTs as end-user credentials. Protect **`automountServiceAccountToken`, token audiences, RBAC, and issuer validation** as needed.

## 8. Workload Identity Lifecycle from Startup to Rotation

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Workload Pod
    participant A as Proxy / Local Agent
    participant I as Mesh Identity Control Plane / CA
    participant D as Destination Proxy
    P->>A: Starts running with ServiceAccount
    A->>I: Node/workload attestation + request identity issuance
    I->>I: Validate attestation, identity, and policy
    I-->>A: Short-lived certificate / trust bundle
    A->>D: mTLS handshake, present workload certificate
    D-->>A: Server certificate + mutual authentication
    D->>D: Verify peer identity and authorization policy
    D-->>P: Communicate with backend if ALLOWED
    A->>I: Renew/rotate before certificate expiry
    I-->>A: New certificate / trust updates
~~~

### 8.1. Bootstrapping is the most sensitive step

To issue a certificate, the identity provider needs **initial proof** that the workload is genuinely running on the expected node/namespace/SA. If an attacker can self-declare "I am payments" and receive a cert, all subsequent mTLS verification trusts the wrong party.

Arbitrary **trust-on-first-use** or a long-lived shared bootstrap secret mounted on every Pod is a major weakness. Require platform attestation, audience-scoped service account tokens, and policies workloads cannot arbitrarily alter.

### 8.2. Rotation limits abuse windows but does not replace revocation

Short-lived certificates that **renew/rotate automatically** shorten how long a stolen credential stays valid. However:

- Once a private key is leaked, an attacker can impersonate the workload while the credential/trust remains valid and reachable.
- Not every mesh supports **Internet-PKI-style X.509 CRL/OCSP revocation**; practical mechanisms may rely on short-lived certs, halting new issuance, policy revocation, or trust bundle rotation.
- **Deleting a Pod/ServiceAccount does not instantly invalidate already-issued certificates** across all peers.
- Plan how to **invalidate sessions/long-lived connections, rotate issuers/roots, and revoke access** in incident playbooks.

### 8.3. Control plane outage

If the mesh identity CA or distribution service goes down:

- Workloads holding valid certs/trust may continue briefly, depending on implementation and TTL.
- New workloads or those past rotation deadlines may lose mTLS connectivity.
- Never fix this by **disabling verification/`STRICT`** across the mesh in production.
- Monitor **remaining cert lifetime, CA availability, xDS/SDS updates, and issuance failures**, with tested recovery procedures.

## 9. PKI and Trust Bundles: The Foundation of mTLS Identity

A mesh PKI model may comprise **root/trust anchors, intermediate/issuer CAs, workload leaf certificates, and trust bundles**.

| Component | Responsibility | Risk |
|---|---|---|
| Root/trust anchor | Anchor for validating certificate chains | Root key compromise has massive blast radius |
| Issuer/intermediate CA | Signs workload certs per policy | Compromised issuer can mint fake identities |
| Workload leaf cert | Proves SPIFFE/mesh identity in mTLS | Leaf key leak impacts that workload principal |
| Private key | Proves possession of identity | Protect from logs, bad mounts, or memory dumps |
| Trust bundle | List of CA/trust anchors peers trust | Overbroad or mis-synced bundles cause cross-trust |
| Certificate validity | Window where cert is accepted | Clock skew, rotation errors, or overly long TTLs |
| Identity control plane | Verifies workloads and issues certs/bundles | Attestation bypass, overly broad RBAC, or unavailability |

### 9.1. Distinguishing trust from authorization

If `payments` receives a certificate from `orders` signed by the **right issuer**, `payments` knows the caller belongs to the trust domain and holds identity **`orders`**. It must still check whether `orders` is authorized to call the **`payments` API**. A rule **allowing all authenticated callers** enables lateral movement where narrower tenant/role boundaries are needed.

### 9.2. Trust bundle rotation cannot simply be swapped once at the server

When changing roots/intermediates or migrating CAs, plan proper **trust anchor overlap**, distribute updates to proxies, and only then retire the old CA per procedure. If the caller presents a new CA while the receiver trusts only the old CA, widespread mTLS handshakes fail.

### 9.3. Do not merge dev and prod permissions just because SA names match

Production should verify the **full trust domain and principal**. A shared trust bundle or `trustDomainAliases` can make identities from another environment trusted; unless business requirements demand interoperability, separate trust roots/domains and restrict federation.

## 10. Mutual Verification in mTLS: Handshake and Policy Flow

~~~mermaid
sequenceDiagram
    participant O as Orders Proxy
    participant P as Payments Proxy
    participant A as Payments Application
    O->>P: TLS ClientHello
    P-->>O: Server certificate / TLS handshake
    O->>O: Verify server chain, identity, trust domain
    O->>P: Client certificate + proof of key
    P->>P: Verify client chain, identity, validity
    P->>P: Check authorization allowlist/policy
    alt Caller allowed
        P->>A: Forward request to app
        A-->>P: Application response
        P-->>O: Response
    else Caller denied
        P-->>O: Deny / connection failure per layer
    end
~~~

This is a **conceptual diagram**, not the exact order of every TLS 1.3 handshake message. The key takeaway is that **mTLS supports mutual peer identity verification**, after which policy decides whether application traffic is admitted.

### 10.1. Securing the proxy ↔ application segment

A service mesh can encrypt **proxy-to-proxy**, while **app container → local proxy** or **proxy → app** may be plaintext inside the Pod/host network depending on implementation. Capture this in the threat model, especially regarding **compromised Pods, host access, sidecar bypass, or egress outside the mesh**.

### 10.2. Containing lateral movement

If an attacker compromises a **frontend** Pod, they can use the valid `frontend` identity to call services `frontend` is allowed to reach. Mesh identity cannot stop an attacker from exercising the valid rights of a compromised workload. Enforce **least privilege at target services, network segmentation, app authorization, rate limits, and anomaly detection**.

## 11. Istio: Mapping ServiceAccounts to Workload Principals

In Istio/Kubernetes, a workload is typically identified from **namespace + ServiceAccount + trust domain**, e.g.:

~~~text
spiffe://cluster.local/ns/shop/sa/orders
spiffe://cluster.local/ns/shop/sa/payments

Principal format used in many Istio AuthorizationPolicies:
cluster.local/ns/shop/sa/orders
cluster.local/ns/shop/sa/payments
~~~

Here **`cluster.local`** is an **example trust domain**, not an immutable rule. Istio can use another trust domain or aliases as configured. **Principals in `source.principals`** are typically written **without the `spiffe://` prefix** per Istio API formatting; do not paste full URIs where a different format is required by your version.

### 11.1. Istio certificate provisioning

In a standard Istio sidecar model:

1. A Pod has a Kubernetes ServiceAccount and an injected/configured agent/proxy.
2. The Istio agent gathers granted info/tokens and sends a **CSR + credentials** to the identity/CA service as configured.
3. The control plane verifies credentials against Kubernetes and mesh attestation policies.
4. The CA returns a **signed workload identity certificate** and trust bundle.
5. The Envoy proxy receives material via **Secret Discovery Service (SDS)** and uses it for mTLS.
6. The agent/mesh monitors **expiry and renewal**, updating proxies when certs/trust bundles change.

**Do not assume an Istio certificate is a Kubernetes Secret readable via `kubectl get secret`.** In many SDS configurations, certificates/keys are managed by the agent and delivered directly to the proxy. Avoid dumping SDS secrets as they may contain confidential material.

### 11.2. ServiceAccount aliases and mesh permissions

Pods running under the same **`shop/orders`** SA typically share the same workload principal even if Deployment/Service names differ. **Never rely on a Deployment display name as an authenticated identity** unless the mesh cryptographically binds that name in verified policies.

## 12. Istio Sidecar vs. Ambient: Where Is Identity Enforced?

| Aspect | Istio sidecar | Istio ambient |
|---|---|---|
| Typical data plane | Envoy sidecar running with Pod | **ztunnel** on node for secure L4 overlay |
| Workload identity | Proxy/agent holds workload-bound credentials | ztunnel manages mTLS and identity on behalf of enrolled workloads |
| mTLS transport | Sidecar ↔ sidecar or matching mesh connection | ztunnel ↔ ztunnel via **HBONE/mTLS** for ambient traffic |
| L4 authorization | Envoy policy at workload sidecar | Destination ztunnel |
| L7 authorization | Envoy sidecar with HTTP parsing | L7 **waypoint** proxy when present and traffic traverses it |
| Identity source | Kubernetes ServiceAccount/mesh identity | Kubernetes ServiceAccount/mesh identity |
| Policy targeting | Selector/namespace per policy | L4 selector at ztunnel; L7 **`targetRefs`** at waypoint |
| Bypass risk | Traffic skipping sidecar, unmeshed workloads, exceptions | Unenrolled/uncaptured traffic, waypoint bypass |
| Debugging focus | Sidecar injection, SDS, xDS, proxy status | Ambient enrollment, ztunnel, HBONE, waypoint and policy target |

### 12.1. A sidecar is not an absolute protective layer

If an app/Pod uses **`hostNetwork`, bypass ports, proxy exclusions, direct-to-Pod paths skipping the sidecar**, or misses mesh injection, some traffic may escape sidecar enforcement by design or accident. Enabling **`PeerAuthentication STRICT`** on captured targets rejects plaintext inbound traffic, yet **CNI/network policy and unmeshed-zone controls** remain necessary.

### 12.2. Ambient: ztunnel enforces L4, waypoint enforces L7

**ztunnel does not parse HTTP methods/paths/JWTs to make L7 decisions.** If a policy relying on HTTP methods/paths sits at an L4 ztunnel point, it may **not enforce as expected**; Istio documentation specifies differing ALLOW/DENY behavior when L7 conditions hit ztunnel. For L7 security, deploy a properly scoped/`targetRefs` waypoint and **block direct-to-workload paths bypassing the waypoint** if L7 policies are mandatory.

### 12.3. Waypoints have their own identity

When traffic traverses a waypoint, **the destination workload's ztunnel may see the waypoint's mTLS principal**, not the original client's principal. To enforce original caller identity, place policies at the **waypoint**; simultaneously, place an L4 policy at the destination **allowing only the waypoint** to prevent bypass. Do not look at the principal at ztunnel and mistake it for the end user or original caller.

## 13. Istio `PeerAuthentication`: Requiring Inbound mTLS

**`PeerAuthentication`** defines peer mTLS requirements for **inbound traffic** to workloads. An illustrative namespace-level policy:

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: catalog
spec:
  mtls:
    mode: STRICT
~~~

### 13.1. `STRICT`, `PERMISSIVE`, and `DISABLE`

| Mode | General meaning | Risks / use cases |
|---|---|---|
| **STRICT** | Inbound traffic to policy-covered workloads requires mTLS | Safe migration target; unmeshed plaintext callers must be handled first |
| **PERMISSIVE** | Accepts both mTLS and plaintext in sidecar environments; ambient permits un-mTLS traffic from outside mesh | Migration phase, yet leaves a door open for unauthenticated traffic |
| **DISABLE** | Disables peer mTLS within applied scope per supported semantics | Unsuitable for meshes needing strong auth; **unsupported in ambient ztunnel** |

### 13.2. `STRICT` does not specify who is allowed to call

If `payments` enforces `STRICT` and both `orders` and `debug` hold valid mesh certificates, **both can complete authentication**, so **`AuthorizationPolicy`** is still needed to deny `debug`. `STRICT` is an **mTLS requirement**, not a per-principal allowlist.

### 13.3. Scope and rule inheritance

Policies can exist at mesh/root namespace, namespace, or workload scope depending on version/provider rules. Inspect **the actual effective policy** rather than assuming all Pods inherit the same policy. When applying `STRICT` in a namespace with unmeshed health checks or special agents, test valid flows first rather than leaving production on `PERMISSIVE` indefinitely.

## 14. Istio `AuthorizationPolicy`: Allowing Only Approved Workloads

Example allowing only **`shop/orders`** to access `payments` on TCP/8080. This policy is **L4** and uses a selector targeting destination Pods:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-allow-orders
  namespace: shop
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/shop/sa/orders
      to:
        - operation:
            ports:
              - "8080"
~~~

### 14.1. Why select the exact principal?

- **`source.principals`** comes from the verified **peer certificate** under mTLS; the example follows **`trust-domain/ns/namespace/sa/service-account`**.
- Never extract principals from self-declared HTTP headers like **`X-Service-Name`** or **`X-User`**.
- Another Pod with principal **`shop/debug`** does not match the rule and is denied when the ALLOW policy is properly scoped/enforced.
- A Pod intentionally using **`ServiceAccount orders`** without being blocked by Kubernetes admission/RBAC receives the same principal and could be allowed; protect issuance boundaries.

### 14.2. An `ALLOW` rule does not rule out other `DENY` policies

Istio `AuthorizationPolicy` supports actions such as **`CUSTOM`, `DENY`, `ALLOW`, `AUDIT`** with engine evaluation precedence. **Do not look at one ALLOW manifest and declare the final decision** when other `DENY`/`CUSTOM` policies or overlapping target scopes exist. Check the complete active policy list, xDS config, and traffic tests.

### 14.3. Why target the backend port instead of the Service port?

In the example, a Service might map **port 80 → `targetPort` 8080**; policy enforcement occurs at the destination workload where the actual port may be **8080**, not the frontend Service port 80. Verify **service, service-port mapping, proxy view, and `targetPort`** per deployment; never copy ports blindly.

### 14.4. Start with a narrow scope

A policy scoped to **`app=payments`** is easier to review than a mesh-wide policy for a single caller. Once verified, expand to namespace/platform baselines. Every new policy must be tested for **intended caller ALLOW** and **out-of-scope caller DENY** before production rollout.

## 15. Istio `AuthorizationPolicy` and the Default-Deny Principle

An important rule: **having no applicable ALLOW policy** usually means the policy engine permits by default within the Istio `AuthorizationPolicy` layer, not "mesh-wide default deny."

When an **ALLOW policy selects a workload**, requests not matching any valid allow rule for that workload are typically denied, subject to other policies/enforcement. A namespace policy with **`action: ALLOW` and empty rules** can deny all requests in scope before adding narrow allow rules:

~~~yaml
# Illustrates the deny behavior of an ALLOW policy with empty rules.
# PRACTICE ONLY in a lab namespace with a rollout plan.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: deny-by-default
  namespace: shop
spec:
  action: ALLOW
  rules: []
~~~

**Warning:** this policy selects workloads across the namespace by default and can block management traffic, DNS, or health checks depending on path and implementation, causing an outage. Never apply to production or the whole mesh as a "quick test." Also watch for **other ALLOW rules** creating exceptions; **Istio policies do not replace Kubernetes NetworkPolicy**.

## 16. Linkerd: ServiceAccount-Based Identity and mTLS

Linkerd also uses workload identities, typically derived from **Kubernetes ServiceAccounts**, to issue **short-lived proxy certificates**. Its identity representation and policy API **differ from Istio**; do not assume an Istio SPIFFE URI works identically as a Linkerd identity.

### 16.1. Linkerd identity issues certificates to proxies

A typical flow:

1. A Linkerd proxy starts alongside a meshed workload.
2. The proxy generates a private key/certificate signing request and presents the appropriate **Kubernetes ServiceAccount credential** to the identity control plane.
3. The Linkerd identity service validates the SA token and signs a certificate using an **issuer** backed by the configured trust anchor.
4. The proxy uses **automatically rotated short-lived certificates** for mTLS to other proxies.
5. When calling another service, the client proxy verifies the **expected destination identity** and trust anchor.

**Exact certificate lifetimes, algorithms, and rotation behavior depend on the Linkerd version running.** Linkerd docs describe short-lived proxy certificates (e.g., 24 hours in a given release), while the issuer/trust anchor follows an independent rotation schedule.

### 16.2. Linkerd identity does not guarantee all traffic is mTLS

Linkerd automatically applies mTLS to traffic **between meshed Pods handled by proxies**; traffic to/from **unmeshed Pods** or **skipped ports/bypasses** may not receive mTLS. Default inbound policies may still permit plaintext from unmeshed sources. To accept only authenticated callers, configure **appropriate policies**, maintain injection/HA, and inspect live traffic.

### 16.3. Linkerd authorization policies

Linkerd uses concepts such as **`Server`, `HTTPRoute`/`GRPCRoute`, `MeshTLSAuthentication`, `NetworkAuthentication`, and `AuthorizationPolicy`** depending on CRD version and default inbound policy. Logical example:

~~~text
Target: payments port 8080
Authentication: peer mTLS identity belonging to ServiceAccount shop/orders
Authorization: only the above authentication allowed to target
Enforcement: Linkerd proxies injected, matching CRD policy versions
Validation: requests from shop/orders ALLOW, shop/debug DENY
~~~

This is a **logical design**, not an apply-ready CRD. Never apply **Istio `AuthorizationPolicy`** YAML to a Linkerd cluster or vice versa: API groups, identity formats, and enforcement mechanisms differ.

## 17. Designing Identity Boundaries: Least-Privilege Principle

Good workload identities should be **stable enough for applications to operate** yet **never lump workloads with different privileges** into one principal.

### 17.1. One ServiceAccount per security boundary

| Assignment approach | Advantages | Drawbacks / risks |
|---|---|---|
| One SA for every Pod in namespace | Easy to operate | Cannot distinguish `orders`, `payments`, `debug` |
| One SA per workload group sharing rights | Clear policies, rollout-friendly | Requires ownership and policy governance |
| One SA per Pod replica | High theoretical granularity | Identity churn; not always needed or ergonomic in meshes |
| One SA per environment/tenant | Separates permissions and trust boundaries | More identities/policies, requires solid lifecycle |
| Using Pod/Service name instead of SA when mesh does not attest | Looks simple | May be an easily changed label/name, not a verified principal |

**Do not assume namespace separation alone isolates tenants.** If multiple tenants share a namespace/ServiceAccount or CA/trust domain, authorization must be scoped more tightly—sometimes requiring **separate clusters/trust domains, workload identity policies, and end-user tenant claims**.

### 17.2. Who can run under a ServiceAccount?

Kubernetes typically allows anyone permitted to create workloads in a namespace to reference any ServiceAccount in that namespace, unless restricted by additional admission/permission governance. Therefore, **Pod/Deployment creation rights** in sensitive namespaces directly control **who can obtain mesh identities**.

Required controls:

- Separate namespaces by owner/trust boundary and restrict create/patch workload rights.
- Admission checks on **`serviceAccountName`**, image provenance, `securityContext`, and namespace ownership.
- Prevent app teams from arbitrarily placing **`payments`' ServiceAccount** onto a `debug` Deployment.
- Restrict editing **Pod labels and related workload identity mappings**.
- Protect mesh CA credentials/control plane and the identity controller's namespace.
- Review service account token projection and Workload API/socket mount rights where applicable.

### 17.3. Kubernetes API permissions and mesh permissions can differ

A workload allowed to read Secrets from the Kubernetes API **should not automatically** be allowed to call the payments API. Conversely, a caller allowed by mesh policy to call payments **does not automatically need** rights to modify ConfigMaps/Pods. Restrict privileges in **both Kubernetes RBAC and mesh `AuthorizationPolicy`**, and check escalation paths via IAM/CI.

## 18. Practical Certificate Issuance and Rotation Workflows

Identity does not stop at a SPIFFE name. Security depends on the entire verification and key-custody pipeline.

### 18.1. Trusted chain of actions

~~~mermaid
flowchart TD
    A[Pod / VM launched by scheduler] --> B[Runtime identity and node attestation]
    B --> C{Attestation / ServiceAccount token valid?}
    C -- No --> DENY[Do not issue SVID]
    C -- Yes --> D[CA checks CSR and identity binding]
    D --> E[Issue short-lived certificate]
    E --> F[Deliver cert/key via SDS/Workload API per design]
    F --> G[mTLS peer verification + AuthorizationPolicy]
    G --> H[Renew before expiry]
    H --> D
    G --> I[Logging, rotation monitoring, trust review]
~~~

### 18.2. Distinguishing key generation and distribution

In many deployments, the proxy/agent **generates the private key locally**, submits a CSR, and receives a signed certificate; the CA **never needs the workload's private key**. Exact properties depend on the provider/SDS/agent: verify where keys are stored, who can read them, and whether they live on Pod/host filesystems, in memory, or in an HSM.

### 18.3. Never share a static leaf certificate across all Pods

A shared certificate allows **one compromised Pod to impersonate the entire fleet** and complicates rotation/forensics. Workload principals can be shared across replicas of the same ServiceAccount, while **private keys/cert instances** should be provisioned/distributed/rotated by the mesh rather than baked as PEMs into container images.

### 18.4. Balancing TTLs

Overly long certificate lifetimes widen exposure after compromise; overly short ones increase dependency on the identity control plane and outage risk from clock/rotation glitches. Monitor **remaining lifetime, rotation success, CA health, bundle consistency, and node clock skew** rather than blindly picking the smallest TTL.

### 18.5. Certificate expiration does not sever all connections immediately

Established mTLS sessions may persist until closed, depending on TLS implementation/connection lifecycle. When revoking access or investigating compromise, review **session draining, connection reuse, and proxy restarts** per runbook; never assume leaf cert expiry immediately resets every open socket on the second.

## 19. Revocation and Responding to Workload Identity Compromise

An incident may involve a **compromised Pod, stolen Kubernetes SA token, leaked X.509-SVID private key, or compromised CA issuer**. Each level requires a different response.

| Affected component | Trust scope | Primary response |
|---|---|---|
| One Pod/process | Current runtime | Isolation, forensics, replace image/node, inspect roles |
| One workload SA/token | Workloads able to claim SA | Revoke permissions/tokens/sessions, review admission and RBAC |
| One leaf certificate/key | Identity proved during validity window | Block principal abuse, rotate key/cert, restrict connectivity |
| Issuer/intermediate CA | Can mint fake identities for many workloads | CA incident plan, trust update, reissuance, and revocation strategy |
| Root/trust anchor | Broadest trust boundary | Emergency trust rotation, federation review, and impact assessment |
| SPIRE Agent/node | Attests many workloads on node | Isolate node, revoke registrations, re-attest, and reissue |
| Control plane policy | Many workloads/namespaces | Audit config, roll back, test deny/allow, and harden control plane |

**Never assume deleting a Kubernetes Secret or ServiceAccount revokes all issued certificates.** Verify your mesh's real revocation mechanisms, trust bundle TTLs/sizes, currently granted permissions, and active connections.

### 19.1. If only one workload is compromised

You can block it immediately via **target `AuthorizationPolicy`**, tighten NetworkPolicy/egress, isolate the Pod/node per procedure, rotate workload tokens/leaf certificates, and audit image release pipelines. Rotating the entire root CA immediately is not necessarily the first step without evidence of issuer compromise.

### 19.2. If the issuer is compromised

Plan to **replace the issuer/root, distribute a new trust bundle, reissue certificates, and retire old trust**. Avoid uncoordinated trust rollouts that break the entire mesh's mTLS, yet minimize how long the compromised issuer remains trusted according to severity.

### 19.3. Registration entries and selectors

With SPIRE, updating **registration entries/selectors** can stop new issuance. **Do not equate blocking new issuance with immediately invalidating all existing SVIDs.** Combine expiry, trust/authorization updates, and session management.

## 20. Multi-Cluster, Multi-Cloud, and Trust-Domain Federation

A platform may span **production cluster A, production cluster B, and staging cluster C**, with a mesh bridging Kubernetes, VMs, or cloud providers.

~~~mermaid
flowchart LR
    A[Cluster A / trust domain prod-a] -->|mTLS + policy| B[Cluster B / trust domain prod-b]
    A --> T[Trust bundle / Federation config]
    B --> T
    C[Staging / trust domain staging] -. Not automatically trusted .-> T
~~~

### 20.1. Shared trust domain or separate trust domains?

- **Shared trust domain:** convenient under a unified mesh authority, yet risks **identical namespace/ServiceAccount names** becoming equivalent identities across clusters without extra constraints.
- **Separate trust domains:** cleaner authority separation, requiring **cross-domain federation/aliases/bundle trust** when domains must call each other.
- **Dev and prod:** evaluate separating trust roots/domains by risk; never treat dev callers as equivalent to prod principals by default.

### 20.2. Federation does not mean trusting every partner principal

Exchanging trust bundles enables **verifying certificates from another domain**; authorization must still allow **only exact principals/routes**. Never allow an entire partner trust domain when only one partner workload needs one API.

### 20.3. Routing and identity must move together

Cloud–on-prem links, VPNs, private endpoints, east-west gateways, and cross-cluster DNS require verifying:

1. **The network channel** has routes and firewalls to the expected endpoint.
2. **Server identity** matches the configured target, not merely any valid CA.
3. **Client identity** matches the expected cluster/trust domain and service.
4. **Source principal policies** are not overly broadened via aliases.
5. **Ingress/egress gateways** do not alter caller principals outside design.
6. **Audit logs** record source/destination identities, trust domains, and policy decisions.

### 20.4. SVIDs do not automatically replace cloud IAM

An mTLS-verified SPIFFE ID **does not automatically grant** rights to call cloud APIs, read secret stores, or create load balancers. When using workload identity federation with cloud IAM, configure explicit issuer/audience/trust mappings and narrow cloud roles. Avoid letting a service with an mTLS identity assume a cloud admin role merely due to matching names.

## 21. JWT-SVID and User JWT: Two Different Entities

| Attribute | JWT-SVID | OAuth/OIDC user access token |
|---|---|---|
| Subject | Workload/service identity | User/client authorization context per token |
| Issuer | SPIFFE-compatible issuer | Identity provider/authorization server |
| Proof | Signed JWT for SPIFFE ID, audience/time | JWT/opaque token per OAuth/OIDC profile |
| Purpose | Workload authentication at non-mTLS boundaries | User/application authorization |
| Risk | Bearer replay if stolen | Token theft, audience confusion, scope overreach |
| Verification | Trust domain, issuer, audience, signature, time | Issuer, audience, signature/introspection, exp, scopes |
| Replaces mTLS? | Not necessarily | No |

### 21.1. Never use untrusted headers as workload identity

A client can send **`X-Workload-Identity: orders`** or **`X-SPIFFE-ID: spiffe://...`**. That is plain text, not proof. To pass verified principals from a gateway to a backend, use **internal mTLS, signed assertions, or metadata injected by a trusted proxy over a protected channel**, and block direct-to-backend bypass.

### 21.2. Audience and token exchange

JWT-SVIDs must be issued and validated for the **appropriate audience**. A token scoped to service A is not automatically valid for service B; similarly, never swap user tokens for service tokens or vice versa simply because both are JWTs. Never log bearer tokens while debugging identity.

## 22. mTLS and Authorization: Zero Trust Principles in the Mesh

A Zero Trust architecture is not just setting **`mTLS=on`**; it requires:

- **Verifying peer identity** via certificate chains, SANs, and trust domains.
- **Permitting only specific principals** for destination services/ports/routes.
- **Verifying user and object/tenant permissions** in the application where required.
- **Constraining network reachability** via CNI NetworkPolicy, firewalls, security groups, and egress controls.
- **Monitoring certificates, policy changes, and denied requests**.
- **Evaluating real security endpoints** (Pods, VMs, gateways, waypoints), not just Service names.

### 22.1. L4 authorization and L7 authorization

| Layer | Can decide based on | Does not solve alone |
|---|---|---|
| L3/L4 NetworkPolicy/firewall | IP/CIDR, Pod/namespace selectors, port/protocol | User identity, URL paths, JWT claims |
| Mesh mTLS peer auth | Certificate, verified workload principal/trust domain | Business permissions, BOLA |
| Mesh L4 AuthZ | Peer principal, namespace/port, supported L4 attributes | HTTP method/path without an L7 proxy |
| Mesh L7 AuthZ | Peer principal, validated JWT claims, supported method/path/headers | Comprehensive backend object/tenant ownership |
| Application AuthZ | User, tenant, resource, business action, and data state | Blocking network bypass paths without network controls |

### 22.2. L7 policy does not replace backend AuthZ

A policy allowing **`orders → GET /payments/status`** lets the `orders` service call that route, yet the backend must still verify **which order belongs to which tenant**, amounts, and payment state. The mesh only sees application details the proxy is configured to inspect and verify.

### 22.3. Protect bypass paths

If an app exposes **`hostPort`, `NodePort`, `externalIPs`, public LB, `hostNetwork`, direct Pod IP, or an unmeshed proxy path** outside capture, requests can arrive without hitting L7 authZ. Designs need admission, CNI NetworkPolicy, security groups, gateway protections, and **tests confirming bypasses are blocked**.

## 23. Istio Ambient Waypoints: Never Bypassing L7 Policy

In ambient mode, **ztunnel handles L4 only**; waypoints handle L7 when configured and traversed by traffic. A policy attached to a waypoint via **`targetRefs`** can distinguish HTTP methods/paths, yet fails to protect if clients hit Pod/VM IPs or take routes skipping the waypoint.

~~~mermaid
flowchart LR
    C[Orders workload] --> Z1[Source ztunnel]
    Z1 --> W[Waypoint L7: AuthZ by caller + HTTP path]
    W --> Z2[Destination ztunnel]
    Z2 --> P[Payments workload]
    C -. Direct path bypassing waypoint must be denied .-> Z2
~~~

### 23.1. Destination L4 policy allowing only the waypoint

One way to curb bypass is placing an L4 policy at the destination ztunnel **permitting only the waypoint's principal**, once legitimate flows are confirmed to route via the waypoint. A caller attempting a direct path will fail to match the waypoint identity.

**Warning:** if **sidecar** workloads still exist during migration, they may connect directly to ztunnel without traversing the waypoint. Applying a "waypoint-only" policy prematurely can cause an outage. Roll out in phases with coverage tests.

### 23.2. Never place an HTTP DENY policy on ztunnel assuming it takes effect

Istio clearly documents that **L7 attributes are not processed by ztunnel**. A **DENY rule containing only HTTP conditions** at ztunnel may be ignored, admitting unintended traffic. An **ALLOW rule containing L7 conditions** at L4 may fail to match and block all traffic. Therefore **target the right enforcement point**, check analyzer/status outputs, and test ALLOW/DENY with concrete HTTP methods.

### 23.3. Avoid namespace-only policies

If namespace **`shop`** holds `payments`, `debug`, and notebooks, an "allow all `shop` namespace" policy is overbroad. Use exact **service account principals** and restrict Pod/ServiceAccount creation rights; since waypoints carry their own identity, distinguish caller identity at the waypoint from proxy identity at ztunnel.

## 24. Comparing Istio Sidecar, Ambient, Linkerd, and SPIRE by Trust Boundary

| Question | Istio sidecar | Istio ambient | Linkerd | SPIRE |
|---|---|---|---|---|
| Identity issuer/coordinator | Istio agent/CA or integrated CA | Istio identity control plane with ztunnel | Linkerd identity service | SPIRE Server/Agent |
| Workload-bound identity | Typically K8s SA → SPIFFE-like ID | Typically K8s SA → SPIFFE-like ID | K8s SA → Linkerd proxy identity | SPIFFE ID per registration/attestation |
| Automatic mTLS? | On meshed traffic per policy | HBONE mTLS in secure overlay | Between meshed proxies | Issues SVIDs; app/proxy consumes |
| L4 enforcement | Envoy | ztunnel | Linkerd proxy | Depends on integrated app/proxy |
| L7 enforcement | Envoy | Waypoint | Linkerd proxy with policy support | Does not provide an L7 proxy itself |
| Certificate rotation | Mesh agent/control plane | Mesh control plane/ztunnel | Proxy + identity issuer | Agent/Server per SVID |
| Out-of-mesh traffic | Potential plaintext/bypass | Unenrolled/bypass must be controlled | Unmeshed/skip ports need policy | Depends on consuming app/mesh |
| Authorization | Istio AuthorizationPolicy | L4 ztunnel, L7 waypoint | Linkerd Server/AuthorizationPolicy | Relying party or external policy |
| Trust federation | Trust domain config/aliases per mesh | Similar with gateway care | Multicluster trust anchor/identity per version | SPIFFE federation/trust bundles |

**No single security policy YAML is portable across all four.** When deploying, choose **version, CNI, data-plane mode, identity issuer, and trust model** before writing policies.

## 25. NetworkPolicy, Firewalls, and Mesh Identity Complement Each Other

### 25.1. Traffic allowed by network yet denied by identity

A NetworkPolicy allowing `orders` Pods to reach `payments` TCP/8080 proves only that the **L4 path from that Pod group** is open. If a `debug` Pod with matching selector labels is not blocked, the network policy allows connection; mesh `AuthorizationPolicy` should still **DENY** because the `debug` principal does not match.

### 25.2. Identity allowed yet network denied

An `orders` caller holds a valid certificate and sits on `payments`' allowlist, yet a **CNI egress NetworkPolicy deny** blocks it before the handshake; mesh logs may show no `AUTHZ_DENIED` because requests never reach the target proxy. Inspect **CNI flow logs, Istio/Linkerd proxy logs, and app logs** together.

### 25.3. Example Kubernetes NetworkPolicy for a backend

~~~yaml
# Allows ingress to Payments Pods only from Orders Pods in the same shop namespace.
# Requires a CNI supporting NetworkPolicy and an existing shop namespace.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-ingress-orders
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8080
~~~

**Limitation:** standard NetworkPolicy filters Pod labels/ports and **cannot read SPIFFE principals**. Someone permitted to create Pods labeled **`app: orders`** satisfies that network rule; admission/RBAC and mTLS peer AuthZ remain essential. Under ambient/HBONE, **encrypted paths and ports/capture** can differ; never copy this L4 template without testing on your actual CNI/mesh.

### 25.4. `hostNetwork` and node-level traffic

Traffic from nodes, kubelet, agents, health checks, or `hostNetwork` follows different semantics than Pod-to-Pod NetworkPolicy. **Do not claim standard NetworkPolicy blocks all node-originated traffic.** Control host firewalls, cloud security groups, kubelet authorization, and cluster CNI policies where required.

## 26. Security Risks in Workload Identity

| Risk | Condition | Control |
|---|---|---|
| **Identity spoofing via untrusted header** | App trusts client-sent `X-SPIFFE-ID` | Peer certificate verification, proxy trust boundary |
| **ServiceAccount impersonation** | Rights to create Pods with privileged SAs | RBAC/admission, namespace isolation |
| **Certificate/key theft** | Host filesystem/socket/key material readable | Node hardening, least privilege, short-lived certs |
| **CA/issuer compromise** | CA secrets/permissions compromised | HSM/secret governance, rotation/incident response |
| **Trust-domain confusion** | Dev and prod share overly broad aliases/roots | Separate trust domains and scoped federation |
| **Sidecar bypass** | Traffic skips proxy | STRICT, interception checks, NetworkPolicy |
| **Waypoint bypass** | Direct Pod calls or routes skipping waypoint | L4 waypoint-only policy, route inventory |
| **Overbroad ALLOW policies** | Allowing entire namespaces/trust domains | Exact service account principals/ports/routes |
| **Unmeshed plaintext traffic** | PERMISSIVE/Linkerd default allows unmeshed sources | STRICT/authenticated inbound policy, migration plan |
| **Revocation gap** | Old certs remain trusted by peers | Rotation, principal deny, session handling |
| **Control plane outage** | Certificates fail to renew | HA, TTL SLO, monitoring, and rollback plan |
| **Compromised authorized workload** | Attacker runs inside valid `orders` Pod | App authZ, egress, rate limits, runtime detection |
| **Federation overtrust** | Shared bundles without per-service allowlists | Principal-specific authorization |
| **Mesh drift/version issues** | Policies applied on only some proxies/regions | xDS/SDS health, admission, audits, regressions |
| **Plaintext proxy-app hop** | Pod/node compromised or capture bypassed | Node/pod isolation, app-level TLS when needed |

### 26.1. Trusting a service is not trusting its callers

If `frontend` is allowed to call `orders`, **external users do not automatically gain permission for every `orders` API**. Never collapse user permissions into `frontend`'s workload identity; check user tokens, tenants, request-level policies, and audits.

### 26.2. Credential theft vs. policy escalation

An attacker may not need to steal a private key: modifying **`AuthorizationPolicy`** to allow all or having permission to **create a Pod using `payments`' SA** achieves escalation. Protecting the control plane and CI/IaC is **equal in priority** to protecting certs/keys.

## 27. Logging and Identity Observability in a Mesh

| Source | Useful information | What must not be inferred |
|---|---|---|
| Mesh proxy access/decision logs | Source/dest principals, peer mTLS, policy decision, route/port, status | Not automatically end-user identity |
| Mesh CA/SDS/identity logs | Cert issued/renewed, expiry, trust bundle, error category | Does not mean requester may call the app |
| Kubernetes API audit | Who changed SA/Deployment/`AuthorizationPolicy`/`PeerAuthentication` | Does not prove the data plane received the policy simultaneously |
| CNI/flow logs | L3/L4 allow/deny, node/IP/port, NAT context | Does not reliably prove SPIFFE principal without correlation |
| App logs/traces | Business authorization, JWT user, object-level outcome | Blind to requests blocked before reaching the app |
| Cloud IAM/network audit | LB, SG, VPN, route changes, controller activity | Does not prove app authZ |
| Metrics | mTLS coverage, denied connections, cert expiry, CA health, proxy readiness | Never put trace IDs into high-cardinality metric labels |

### 27.1. Sample security event JSON

~~~json
{
  "event_time": "2026-11-28T10:15:14.220Z",
  "event_type": "MESH_AUTHZ_DENIED",
  "mesh": "istio",
  "dataplane_mode": "sidecar",
  "environment": "production",
  "cluster": "cluster-a",
  "source_principal": "spiffe://cluster.local/ns/shop/sa/debug",
  "destination_principal": "spiffe://cluster.local/ns/shop/sa/payments",
  "destination_service": "payments.shop.svc.cluster.local",
  "destination_port": 8080,
  "peer_mtls": true,
  "policy_id": "payments-allow-orders",
  "decision": "DENY",
  "request_id": "e7a4dd1c5b3b4a3d8e9e7cc142aa0b57",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "reason_code": "CALLER_PRINCIPAL_NOT_ALLOWED"
}
~~~

This is a **lesson-proposed schema**, not default Istio/Linkerd output. A denied TCP connection may lack **`request_id`/`trace_id`**; in practice capture **timestamp, source/destination workload, policy, proxy response flags, and network context** when L7 metadata is absent.

### 27.2. Never log credentials

Never emit raw **SVID/JWT/tokens, private keys, bound Kubernetes SA tokens, Workload API responses, or SDS secrets**. Restrict read access to security events because namespace/SA identities reveal internal architecture.

### 27.3. Instrumentation blind spots

Proxy logs may be absent if traffic is blocked by NetworkPolicy before reaching the proxy, a Pod lacks sidecar injection, a waypoint is bypassed, health checks use host networking, or collectors lose connectivity. Check **Kubernetes events, CNI logs, cloud audits, and collector health** before concluding a connection never happened.

## 28. SIEM Queries Correlating Principals, Policies, and mTLS Failures

Examples assume a **`normalized_mesh_security_events`** table; adapt SQL to your actual data platform and schema. Query only authorized logs.

### 28.1. Principals denied at payments

~~~sql
SELECT event_time, source_principal, destination_service,
       destination_port, policy_id, reason_code, cluster
FROM normalized_mesh_security_events
WHERE event_type = 'MESH_AUTHZ_DENIED'
  AND destination_service = 'payments.shop.svc.cluster.local'
  AND event_time >= TIMESTAMP '2026-11-28 10:00:00'
ORDER BY event_time;
~~~

### 28.2. Certificate issuance failure statistics

~~~sql
SELECT cluster, trust_domain, error_code,
       COUNT(*) AS issuance_errors
FROM normalized_mesh_identity_events
WHERE event_type IN ('SVID_ISSUE_FAILED', 'SVID_ROTATE_FAILED')
  AND event_time >= TIMESTAMP '2026-11-28 00:00:00'
GROUP BY cluster, trust_domain, error_code
ORDER BY issuance_errors DESC;
~~~

### 28.3. Policy changes overlapping connection denials

~~~sql
SELECT event_time, actor_identity, resource_name,
       action, old_version, new_version, change_id
FROM normalized_kubernetes_audit
WHERE resource_kind IN ('AuthorizationPolicy', 'PeerAuthentication')
  AND event_time >= TIMESTAMP '2026-11-28 09:30:00'
  AND event_time < TIMESTAMP '2026-11-28 11:00:00'
ORDER BY event_time;
~~~

**Warning:** the same principal may connect repeatedly, and retries/fan-out generate multiple events. **`COUNT(*)` counts events**, not necessarily user requests. If an incident requires counting requests, use normalized `request_id`/traces and source semantics; never use high-cardinality principals/`request_id` as metric labels.

## 29. Read-Only Diagnostics and Policy Verification

The following commands only **inspect configurations** in an authorized Kubernetes/Istio cluster without mutating resources. Choose the right kubeconfig/context; metadata about namespaces, principals, and policies can still be sensitive.

### 29.1. Confirm context, Pods, and ServiceAccounts

~~~bash
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get serviceaccounts -n shop
kubectl get deploy orders -n shop -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl get deploy payments -n shop -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

If the output is **`default`/empty**, inspect the Pod's effective ServiceAccount; a Pod may run under **`default` SA** when the Deployment template omits it. Inspect actual Pod specs rather than guessing from Deployment names.

### 29.2. Inspect Istio policy objects

~~~bash
kubectl get peerauthentications.security.istio.io --all-namespaces
kubectl get authorizationpolicies.security.istio.io --all-namespaces
kubectl describe peerauthentication require-mtls -n shop
kubectl describe authorizationpolicy payments-allow-orders -n shop
~~~

Output shows **desired Kubernetes API objects** only. Check policy scope and whether xDS/dataplanes received the config. **Do not treat a `STRICT` YAML as proof all traffic uses mTLS** if unenrolled Pods or bypass paths exist.

### 29.3. Inspect proxy connections/control plane

~~~bash
# If istioctl is available and read access is authorized:
istioctl proxy-status

# Read Pod metadata only if checking container presence.
kubectl get pod -n shop -l app=orders -o wide
kubectl describe pod ORDERS_POD_NAME -n shop
~~~

Never dump **`istioctl proxy-config secret -o json` or raw SDS** into tickets/chats: it can contain certificate/private key material or sensitive data. For Linkerd, use **`linkerd check`** and version-appropriate read commands within authorized scope; never copy commands blindly across versions.

### 29.4. Check NetworkPolicy and who can modify policies

~~~bash
kubectl get networkpolicies -n shop
kubectl auth can-i get authorizationpolicies.security.istio.io -n shop
kubectl auth can-i create authorizationpolicies.security.istio.io -n shop
kubectl auth can-i patch peerauthentications.security.istio.io -n shop
kubectl auth can-i create pods -n shop
~~~

**`kubectl auth can-i`** answers **Kubernetes API authorization**, not which mTLS identities are allowed to connect. Verifying mesh authorization requires inspecting policies plus ALLOW/DENY traffic tests.

### 29.5. When test requests are needed

Use a prepared test Pod with an approved identity to call a **lab health endpoint**; never brute-force or probe another tenant's services. Never disable TLS verification or share production tokens. Evaluate behavior across **NetworkPolicy/CNI, mesh proxy, and application response**.

## 30. Secure Workload Identity Deployment Runbook

### Step 1 — Inventory identities and trust boundaries

List **namespaces, ServiceAccounts, workloads/VMs, trust domains, mesh modes, mesh identity issuers, CA roots/intermediates, LBs/ingress/egress gateways, CNIs, and cloud connections**. Identify prod/dev zones, cluster-to-cluster/partner links, and user→workload boundaries.

### Step 2 — Design principals and permissions

Each critical workload gets its **own ServiceAccount per security boundary**. Build a matrix of **source principal → destination principal → port/route → action**, confirmed by application owners. Never allow all namespaces or all trust domains by default.

### Step 3 — Secure bootstrapping and issuers

Check **SA token audience/rotation, Kubernetes RBAC, Pod creation rights, admission, CA/SPIRE Server/Agent permissions, node attestation, Workload API sockets, and SDS access**. Restrict who can issue identities or modify trust bundles.

### Step 4 — Deploy/assess the data plane

Verify **sidecar injection or ambient enrollment, ztunnel coverage, waypoint routes**, control-plane HA, and interoperability with CNI/NetworkPolicy. Never enable STRICT in production before accounting for legitimate non-mesh clients and health checks.

### Step 5 — Configure peer authentication

Apply **inbound mTLS policies** in small scopes, checking handshakes and plaintext sources. Migrate intentionally from **`PERMISSIVE` → `STRICT`** (or mesh equivalent), avoiding indefinite `PERMISSIVE` mode.

### Step 6 — Configure exact-identity authorization

Start with destination policies allowing **exact ServiceAccount principals and ports**; for L7 use **sidecar Envoy or waypoints** as applicable, ensuring no bypass exists. Review policy precedence and cross-namespace trust.

### Step 7 — Positive and negative testing

For every target service, test **allowed principal, denied principal, unmeshed plaintext source, wrong trust domain, and expired/untrusted certificates in the lab**, verifying egress/ingress NetworkPolicy, status codes, and logs. An ALLOW and DENY test is meaningful only if **traffic actually traversed the enforcement point**.

### Step 8 — Canary and observability

Roll out per namespace/cluster; monitor **mTLS coverage, cert renewal, trust distribution, xDS/SDS lag, 4xx/5xx/connection errors, and app latency**. Alert ahead of cert expiry, CA unavailability, and unauthorized policy edits.

### Step 9 — Rotation and recovery drills

Rehearse **issuer/root rotation, expired certs, node compromise, policy rollbacks, and mesh outages**. Assign owners, approvals, expiry, and verify logs/traffic; never store private keys in runbooks.

### Step 10 — Ongoing governance

Review role/RBAC grants, especially permissions to **create Pods using privileged ServiceAccounts**, edit `AuthorizationPolicy`, `PeerAuthentication`, CA secrets, trust domain aliases, or admission webhooks. Track patch levels against security bulletins for your mesh version.

~~~mermaid
flowchart TD
    A[Inventory workload + trust domains] --> B[Least-privilege ServiceAccount design]
    B --> C[Secure attestation / CA / bootstrap]
    C --> D[Enroll sidecar/ambient or mesh proxies]
    D --> E[Peer mTLS requirement]
    E --> F[Exact peer AuthorizationPolicy]
    F --> G[Staging ALLOW + DENY tests]
    G --> H{mTLS, identity, bypass, app auth valid?}
    H -- No --> I[Fix policy/route/issuer/CNI]
    I --> D
    H -- Yes --> J[Canary rollout + telemetry]
    J --> K[Rotation, incident drills, periodic review]
~~~

## 31. mTLS and Workload Identity Incident Response Runbook

### 31.1. Scenario A — Services begin experiencing mTLS handshake failures

**Symptoms:** `orders` previously called `payments`, then after a mesh/CA rollout requests hit connection failures, TLS handshake failures, 503s from proxies, or workloads fail to obtain fresh SVIDs.

**Safe investigation steps:**

1. Identify **cluster, namespace, source/destination workloads, mesh mode, policy/issuer versions, and timestamp**.
2. Separate **network reachability/CNI deny** from **TLS cert validation failure** and **AuthZ denied**; each produces distinct evidence.
3. Check **proxy/ztunnel readiness, istiod/identity service health, certificate expiry metadata, node clock sync, and trust bundle mismatches**.
4. Correlate **CA/issuer rotations and namespace `PeerAuthentication`/`AuthorizationPolicy` changes** in the same window.
5. For ambient, trace the real **`ztunnel–waypoint–workload`** path; do not debug L7 at an L4-only ztunnel.
6. Check endpoints, service discovery, and sidecar enrollment; empty endpoints or network denies can masquerade as mTLS issues.
7. Using an authorized test Pod/identity, test **valid caller ALLOW and unauthorized caller DENY**.

**Remediate root cause:** fix trust bundle/rotation, restore the identity controller, correct mis-scoped policies, restore DNS/CNI, or roll back an evidenced change. **Never disable verification or enable mesh-wide `PERMISSIVE`** to hide the root cause.

### 31.2. Scenario B — A workload is issued an out-of-scope identity

**Symptoms:** audits show a `debug` Pod running with **`ServiceAccount payments`** or holding a SPIFFE ID meant solely for `payments`, even though the Deployment does not belong to the payments team.

**Phase 1 — Confirm:**

- Inspect **Pod UID/namespace/`spec.serviceAccountName`, creator audit logs, admission events, SA bindings**, and cert issuance time.
- Cross-check **workload registration/attestation** or protected identity agent metadata.
- Verify a real cert/identity was issued rather than a spoofed log line.
- Check target service policies to see whether that principal can access sensitive assets.

**Phase 2 — Contain:**

- Restrict the suspected workload's source via **NetworkPolicy/mesh authZ** at targets and block Pod/SA impersonation paths.
- Consider revoking/rotating issuer/leaf credentials commensurate with compromise scope.
- Preserve logs and audit trails; avoid destroying evidence by hastily deleting the Pod.
- Identify other workloads sharing that SA and any API privileges it holds.

**Phase 3 — Recover:** fix **namespace RBAC, admission, SA ownership, image policies, node/runtime isolation, and CI permissions**; confirm authorized requests succeed while unauthorized identity requests are denied.

### 31.3. Scenario C — Root/issuer CA compromise

**Assumption:** the issuer can sign fraudulent workload certificates. This is a **trust infrastructure** incident, not a single-Pod bug.

**Actions:** trigger the CA incident plan, isolate the issuer, secure/rotate signing keys, design a **new trust bundle and certificate reissuance**, and manage trust overlap/retirement based on urgency; coordinate cross-cluster federation. Evaluate **client/server certificate validation, long-lived sessions, and granted permissions**, rather than swapping a single Kubernetes Secret.

### 31.4. Safe rollback planning

Rolling back an outage-causing policy may be needed, yet rollback never means **ALLOW all**. Keep reviewed policy backups and IaC artifacts; roll back per namespace/workload while monitoring **allow/deny tests, cert rotation, route health, CNI connectivity, and business SLIs**. If state is uncertain, isolate the affected zone with narrow network controls rather than disabling protections globally.

### 31.5. Incident report summary

A useful report captures **timeline, affected principals/trust domains, certificate issuer/version, control-plane changes, network paths, actual requests, blocked attempts, data impact evidence, uncertainty, remediation, and owner**. "Having a valid cert" does not rule out intrusion; "seeing a TLS error" does not prove a certificate was stolen.

## 32. Twelve Real-World Scenarios

### A — Orders and Debug share the `default` ServiceAccount

**Symptom:** mesh `AuthorizationPolicy` allows only source **`default`** to reach `payments`; the `debug` Pod also gets in.

**Cause:** both workloads share the same ServiceAccount-derived identity, making the rule too coarse. Issue **dedicated ServiceAccounts per security boundary**, protect SA assignment rights, and test `debug` DENY.

### B — `STRICT` breaks an out-of-mesh health check

**Symptom:** after switching `PeerAuthentication` to `STRICT`, a non-mTLS health checker cannot reach the app and the LB marks it unhealthy.

**Solution:** map the health check path, migrate the legitimate probe/source, or configure an appropriate health mechanism. Never switch all of production to `PERMISSIVE` indefinitely; design minimal owner-backed exceptions only if needed.

### C — mTLS succeeds yet the API returns 403

**Symptom:** proxy peer identity is verified, yet requests get 403.

**Explanation:** either **mesh `AuthorizationPolicy`** rightly denied the caller/route or **application authorization** denied the user/object. Check **decision source**, source principal, policy matches, and application logs; never disable certificate verification.

### D — Cross-cluster connects yet policy rejects the principal

**Symptom:** `orders` in cluster A calls `payments` in cluster B; the cert chain validates after federation, yet policy still denies.

**Possibilities:** different trust domain, wrong principal string, `AuthorizationPolicy` missing the source, or traffic traversing an east-west gateway that swaps identity by design. Compare the **verified peer principal** against policy scope rather than adding domain-wide wildcards by default.

### E — Dev workload reaches a production service

**Symptom:** service identity with matching namespace/SA is accepted via shared trust domain/aliases.

**Cause:** over-trusting identity equivalence between dev and prod, or authorization checking only SA names. Separate trust boundaries, CA/federation, principal policies, and network reachability.

### F — Waypoint L7 policy is bypassed

**Symptom:** `GET` requests going through the waypoint are checked, whereas direct calls to the workload IP skip L7 deny.

**Cause:** the waypoint is not the enforcement point on direct workload paths. Apply **destination L4 allow-only-waypoint**, verify routing, capture, and mixed sidecar/ambient migration to avoid outages.

### G — Istio ztunnel configured with HTTP-method DENY

**Symptom:** a policy denies `DELETE`, yet `DELETE` requests still reach an ambient workload backend.

**Explanation:** ztunnel does not process L7. Use a waypoint with proper `targetRefs`, verify policy enforcement, and block waypoint bypass if required. Never assume L7 denial simply because a CRD was created.

### H — Linkerd workloads use mTLS yet unmeshed Pods still connect

**Symptom:** two meshed Pods communicate over mTLS, yet an unmeshed health/debug Pod sends plaintext to the service.

**Cause:** default/inbound policies for unmeshed traffic may still allow it, or ports are skipped. Configure **Linkerd policies requiring authenticated clients**, check injection coverage, and review legitimate probes.

### I — Certificate rotation fails after a control plane outage

**Symptom:** older workloads continue running, while new Pods or restarted proxies fail to establish mTLS.

**Analysis:** valid existing certificates keep working while the identity service cannot mint new ones. Restore the issuer/CA/agent and verify trust distribution—never copy one leaf key across Pods as a "fix."

### J — Exposed Workload API socket or private key

**Symptom:** an untrusted container can mount the SVID-issuing socket or read sensitive service key material.

**Response:** review node/Pod mount isolation and attestation, reduce privileges, rotate potentially exposed credentials, and investigate which SVIDs were used. Never let arbitrary sidecars/containers read identity resources unnecessarily.

### K — Mesh policy allows yet NetworkPolicy blocks

**Symptom:** `orders` is on Istio's allowlist, yet requests time out with no mesh authZ deny event.

**Explanation:** CNI egress/ingress may block before the handshake; inspect denied flows, Service endpoints, port mappings, and data-plane capture. Never open all NetworkPolicies in production just to "test."

### L — Missing sidecar after a rollout

**Symptom:** a new Deployment misses sidecar injection, causing outbound traffic to lack mTLS or inbound traffic to be rejected by `STRICT`.

**Cause:** namespace enrollment/injection annotations, admission webhooks, Pod security/`hostNetwork`, or rollout config. Inspect actual Pod containers and proxy status; add **fail-safe admission, proxy coverage alerts, and regressions**.

## 33. Matrix of 40 Workload Identity/mTLS Tests

**Test only within authorized namespaces, clusters, service identities, and endpoints.** Never steal/forge real certificates, send harmful requests, or disable production policies to test.

| ID | Scenario | Expected result | Evidence |
|---|---|---|---|
| **T-01** | `orders` Pod uses ServiceAccount `orders` | Identity maps to exact namespace + SA | Pod spec, mesh principal |
| **T-02** | `payments` Pod uses dedicated SA | Principal differs from `orders` | Identity telemetry |
| **T-03** | Two `orders` replicas share SA | Same logical principal, distinct keys per issuance design | Cert metadata/identity mapping |
| **T-04** | Debug Pod uses SA `debug` | Principal is not `orders` | Peer identity log |
| **T-05** | Valid attestation | SVID/cert issued per policy | Identity issuer event |
| **T-06** | Invalid attestation in lab | Privileged SVID denied | SPIRE/CA denial |
| **T-07** | Wrong CSR/identity mapping in lab | Issuer rejects or issues only authorized identity | CA/attestation audit |
| **T-08** | X.509-SVID URI SAN matches | Peer verifies exact identity | TLS/proxy verified principal |
| **T-09** | Trust bundle lacks test signer CA | TLS handshake rejected | mTLS error reason |
| **T-10** | Out-of-validity cert in lab | Peer rejects cert | Certificate validation log |
| **T-11** | Skewed clock in test | Failure detected; NTP remediation | Node clock/PKI metrics |
| **T-12** | Successful certificate rotation | Within-SLO continuity; new cert active | Expiry/issuer/proxy metrics |
| **T-13** | Identity service temporarily unavailable | Alerts fire and behavior follows TTL/HA design | Issuance failure/health |
| **T-14** | `orders → payments` with right mTLS identity | ALLOW within approved scope | Mesh log + app request |
| **T-15** | `debug → payments` with another valid mTLS identity | DENY per mesh `AuthorizationPolicy` | AuthZ denial |
| **T-16** | Unmeshed plaintext → `STRICT` destination | Rejected per policy | Peer auth logs |
| **T-17** | `PERMISSIVE → STRICT` transition in staging | Legitimate flows use mTLS, unmeshed sources caught | Migration coverage |
| **T-18** | `PeerAuthentication` targets wrong namespace | Test catches scope mismatch | Policy inventory |
| **T-19** | L4 `AuthorizationPolicy` on port 8080 | Only approved principals/ports | Endpoint/proxy logs |
| **T-20** | L7 path rule in HTTP-parsing sidecar | Exact HTTP method/path enforced | L7 proxy log |
| **T-21** | L7 policy misplaced on ambient ztunnel | Gap detected | Negative HTTP tests |
| **T-22** | L7 policy properly attached to waypoint | ALLOW/DENY per principal + route | Waypoint logs |
| **T-23** | Direct workload path bypassing waypoint | Blocked by destination L4 policy when required | Ztunnel deny |
| **T-24** | Mixed sidecar/ambient migration | No unintended drop of valid traffic | Waypoint/ztunnel/source audit |
| **T-25** | Waypoint identity vs. original caller | Policies placed at exact enforcement point | Proxy verified identity |
| **T-26** | Linkerd meshed → meshed | mTLS authenticated, cert rotation OK | Linkerd identity/metrics |
| **T-27** | Unmeshed → Linkerd target with strict policy | Denied per expected default/Server policy | Linkerd policy logs |
| **T-28** | Linkerd skip port in lab | Bypass detected, port list adjusted | Proxy configuration |
| **T-29** | Pod spoofs `orders` label using `debug` SA | Mesh denies even if NetworkPolicy allows | Peer principal event |
| **T-30** | Principal attempts Pod creation using `payments` SA | Admission/RBAC blocks unauthorized use | Kubernetes API audit |
| **T-31** | NetworkPolicy denies before mesh | CNI event present, mesh deny not required | CNI flow log |
| **T-32** | Pod in another namespace calls ClusterIP | Mesh AuthZ denies if SA not in allowlist | AuthZ event |
| **T-33** | Staging trust domain calls production | Denied unless approved federation/allow policy | Trust and AuthZ logs |
| **T-34** | Lab trust bundle rotation | Old/new cert overlap works without overtrust | Trust distribution metrics |
| **T-35** | `AuthorizationPolicy` changed via CI | Change has owner/actor/version, traffic regression checked | Kubernetes audit + tests |
| **T-36** | Workload identity cert/key leak tabletop | Runbook blocks principal/rotates/preserves forensics | Incident drill evidence |
| **T-37** | Direct-to-Pod/NodePort bypasses Ingress | Mesh/network policies protect properly | Network reachability test |
| **T-38** | Valid user JWT lacking tenant permission | App denies despite mesh mTLS allow | Application AuthZ event |
| **T-39** | Collector loses mesh authZ logs | Telemetry gap alert fires; requests not assumed gone | Pipeline heartbeat/lag |
| **T-40** | Policy rollback after canary | Positive ALLOW and negative DENY remain accurate | Regression/rollback report |

### 33.1. PASS criteria

A passing test needs **decision evidence at the exact enforcement point**, not merely HTTP 200/403. For example, a `debug` request timing out due to NetworkPolicy **does not prove mesh AuthZ deny worked**; test a flow separately that has network reachability yet lacks an authorized identity.

### 33.2. Negative testing is not out-of-scope penetration testing

Create untrusted identities/certificates **in an authorized lab**; never brute-force/impersonate prod tokens or attack production SPIRE/CA. Without an isolated mutation sandbox, rely on **static policy checks, simulation, and tabletop exercises**.

## 34. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| **"With mTLS, every workload in the mesh can call every other."** | mTLS only authenticates peers; principal-based `AuthorizationPolicy` is required. |
| **"Pod IP is workload identity."** | IPs change and undergo NAT; service identity ties to cryptographic proof. |
| **"Kubernetes Service name is the default SPIFFE ID."** | Many meshes tie identity to namespace/ServiceAccount, not the Service resource. |
| **"Namespaces automatically isolate cross-namespace traffic."** | NetworkPolicy/mesh authZ are required; namespaces are primarily administrative scopes. |
| **"Two replicas sharing a principal must share the same private key."** | Logical principals may match while keys/certs should be provisioned separately and rotated. |
| **"Anyone knowing a SPIFFE ID string can impersonate the service."** | Must present an SVID and prove key possession/issuer trust. |
| **"SPIFFE is the SPIRE product."** | SPIFFE is the standard; SPIRE is an implementation. |
| **"Every mesh uses Istio's SPIFFE format."** | Linkerd and other meshes have their own identity formats/policies. |
| **"A cert signed by a valid CA grants permission to call payments."** | Exact subject/SAN/trust domain and authorization must still be verified. |
| **"STRICT is the caller allowlist."** | STRICT mandates mTLS, without restricting which principals can call. |
| **"PERMISSIVE still guarantees all requests use mTLS."** | It can accept plaintext from unmeshed sources; monitor migration. |
| **"Ambient ztunnel enforces all L7 policies."** | L7 needs a waypoint; ztunnel understands L4 attributes only. |
| **"Having a waypoint makes bypass impossible."** | Direct workload paths can skip the waypoint unless controlled. |
| **"With an L7 policy on the waypoint, destination ztunnel still sees original caller."** | Destination may see the waypoint identity; caller checks belong on the waypoint. |
| **"ServiceAccount tokens and user JWTs are the same."** | Workload bootstrap tokens are not end-user access tokens. |
| **"An `X-SPIFFE-ID` header is proof."** | Untrusted HTTP headers can be spoofed; peer certificate verification is required. |
| **"Deleting a Pod/SA revokes all certs immediately."** | Leaf certs/trust and active sessions follow separate lifecycles. |
| **"Short-lived certs make incident response unnecessary."** | Compromise still leaves a validity window and lateral movement risk. |
| **"Same trust anchor means same permissions."** | Federation/trust enables authentication only; policies must still allow narrowly. |
| **"Enabling NetworkPolicy replaces mesh identity."** | NetworkPolicy controls L3/L4 by Pod/IP/port without verifying service principals. |
| **"Enabling a mesh replaces application authorization."** | BOLA and tenant/object rights require application checks. |
| **"RBAC `create serviceAccount` decides who runs under an SA."** | Workload create/patch permissions and `serviceAccountName` admission must also be protected. |
| **"Zero deny logs means zero unauthorized requests."** | Traffic may be blocked by CNI, bypass the proxy, or hit collector outages. |
| **"Switching the whole mesh to STRICT is always safe."** | Inventory unmeshed clients, probes, waypoints/multi-cluster, and roll out carefully. |
| **"Root rotation just means swapping one PEM file in one place."** | Trust bundle rollout and issuer/cert reissuance across the mesh are required. |
| **"mTLS traffic stays encrypted all the way into the app process."** | Proxy–app hops may be plaintext inside the Pod/host depending on implementation. |

## 35. Pre-Production Security Checklist

- [ ] Inventory exists for workloads, namespaces, ServiceAccounts, mesh modes, and trust domains.
- [ ] Workloads with different privilege levels do not arbitrarily share ServiceAccounts.
- [ ] Create/patch rights for Pods, Deployments, ServiceAccounts, identity-bindings, and labels are controlled.
- [ ] Admission validates `serviceAccountName`, namespace ownership, and Pod security.
- [ ] Identity issuer verifies node/workload attestation, never trusting self-declared text headers.
- [ ] TLS private keys, SVID/JWTs, SA tokens, and Workload API sockets are protected.
- [ ] Trust root/intermediate CAs and cert signing have owners, backups, and audits.
- [ ] Workload leaf certs are sufficiently short-lived, with renewal monitoring and TTL SLOs.
- [ ] Rotation/compromise procedures exist for leaf, issuer, root, and trust bundles.
- [ ] Peer certificate verification checks chain, validity, URI SAN/identity, and trust domain.
- [ ] Destination services verify **exact server identity**, not just any valid CA signature.
- [ ] Only mTLS-verified source identities are used in `AuthorizationPolicy`.
- [ ] `PeerAuthentication STRICT` is applied in appropriate scopes post-migration.
- [ ] `PERMISSIVE` is not left indefinitely without owner, expiry, and telemetry.
- [ ] `AuthorizationPolicy` restricts exact ServiceAccount principals and required ports/routes.
- [ ] Whole namespaces/trust domains are not allowed if sensitive internal boundaries exist.
- [ ] Istio policies target exact selectors/namespaces/root namespaces.
- [ ] Sidecar injection/ambient enrollment is genuinely active on running Pods.
- [ ] Envoy/ztunnel identity/certificate distribution is monitored and verified across restarts.
- [ ] Ambient L4 policies are enforced at ztunnel; L7 policies at waypoints.
- [ ] L7 waypoint security is protected against direct-to-Pod/route bypass.
- [ ] Mixed sidecar/ambient migration is verified before locking down to waypoint-only.
- [ ] Linkerd authenticated inbound policies are configured when blocking unmeshed plaintext.
- [ ] Skip ports, `hostNetwork`, `hostPort`, `NodePort`, ingress, and egress bypasses are inventoried.
- [ ] CNI NetworkPolicy blocks unlisted lateral paths without cutting legitimate dependencies.
- [ ] DNS, service discovery, ingress gateways, and health checks have scoped policies.
- [ ] TLS/mTLS is assessed across both proxy-to-proxy and proxy-to-app segments.
- [ ] Applications continue enforcing user, tenant, and object-level authorization.
- [ ] Cross-cluster/cloud federation uses narrow trust bundles and principal allowlists.
- [ ] Dev/staging do not implicitly inherit production rights from matching SA names.
- [ ] Kubernetes API RBAC restricts editing mesh policies, mesh controllers, and CA secrets.
- [ ] Cloud IAM restricts mesh gateway/controller roles and identity federation.
- [ ] IaC/CI security policies enforce reviews, branch protection, owners, and rollbacks.
- [ ] Logs capture CA/agent, proxy authorization, K8s audit, CNI, and app events as needed.
- [ ] Logs exclude raw tokens, SVID secrets, certificate private keys, and unneeded PII.
- [ ] Dashboards track mTLS coverage, cert expiry, renewal failures, and CA/control plane health.
- [ ] Alerts fire on broadened policies, authorization deny spikes, issuer failures, and log gaps.
- [ ] Tests cover ALLOW valid identity, DENY wrong identity, plaintext, trust domains, and bypasses.
- [ ] Positive tests confirm health checks, APIs, and business workflows continue operating.
- [ ] Runbooks exist for expired certs, identity issuer outages, key compromise, and CA rotation.
- [ ] Security bulletins for exact Istio/Linkerd/SPIRE versions are reviewed regularly.
- [ ] Connections and principals are tested strictly within approved cluster/test scopes.

## 36. Self-Check Questions

**1. How does workload identity differ from Pod IP?**  
Pod IPs handle routing and can change; workload identity is a logical identity verified by cryptographic proof such as an X.509-SVID, remaining stable across replicas.

**2. Is a SPIFFE ID a certificate?**  
No. A SPIFFE ID is an identifier URI; an **SVID** is the verifiable document carrying that identity.

**3. What is SPIRE?**  
SPIRE is an implementation of the SPIFFE standards supporting node/workload attestation and issuing SVIDs via Server/Agent/Workload API.

**4. Does a trust domain replace application permissions?**  
No. A trust domain defines trusted identity sources; caller→destination permissions still require separate authorization policies.

**5. Why do ServiceAccounts affect mesh identity?**  
Many meshes tie workload identity to platform-verified namespace/ServiceAccount pairs; anyone permitted to run Pods with that SA can obtain the same identity.

**6. Should all services in a namespace share one ServiceAccount?**  
No, when privileges differ. The mesh cannot distinguish callers and blast radius grows if one workload is compromised.

**7. How does X.509-SVID differ from JWT-SVID?**  
X.509-SVID binds to a keypair/certificate for mTLS; JWT-SVID is a signed bearer token with audience/validity requiring theft/replay defenses.

**8. What does mTLS protect?**  
Peer authentication and integrity/confidentiality of mesh-covered channels; it does not automatically check user/object permissions or bypassed traffic.

**9. Does `PeerAuthentication STRICT` equal default-deny across service identities?**  
No. `STRICT` mandates inbound mTLS; authorized identities must be restricted via `AuthorizationPolicy`.

**10. Why should `X-SPIFFE-ID` sent by an HTTP client never be trusted?**  
Headers can be forged. Only verified principals from certificates or identity-aware trusted proxies serve as reliable proof.

**11. What format do Istio `source.principals` typically use?**  
Typically **`trust-domain/ns/namespace/sa/serviceaccount`** per Istio API, without the leading `spiffe://` scheme.

**12. How does ambient mode differ from sidecar mode in enforcement points?**  
ztunnel enforces L4 identity/mTLS policies; waypoints enforce L7 route/JWT/path policies when designed and traversed by traffic.

**13. Why can an L7 DENY on ztunnel be dangerous?**  
ztunnel does not read HTTP attributes, so rules may be ignored; L7 waypoints and bypass protections are needed.

**14. Which principal might destination ztunnel see when a waypoint is used?**  
ztunnel may observe the **waypoint's** identity; original caller policies belong on the waypoint, and destination L4 policies may allow only the waypoint.

**15. Does successful cert rotation mean a previously leaked private key is immediately unusable?**  
Not guaranteed. Old certs and long-lived sessions may remain valid per TTL/trust/connection semantics; incident controls and explicit denies are needed.

**16. If a caller holds a valid mesh identity yet cannot reach a service, what should be inspected?**  
CNI/NetworkPolicy, DNS/routing, mTLS certs/trust, authorized principals/ports, waypoints, app authorization, and observability gaps.

**17. Why separate dev and prod trust?**  
To avoid weaker environments' matching namespace/SA names being treated as production identities; federate only when genuinely needed.

**18. Does SPIFFE federation automatically allow every workload from another trust domain?**  
No. It allows verifying cross-domain identity credentials; `AuthorizationPolicy` must still permit exact principals.

**19. Does deleting a Pod automatically revoke all its certificates?**  
Not by default. Credential validity, trust distribution, and active connections exist partially independently; practical rotation and revocation controls are needed.

**20. What minimum testing is required before promoting an mTLS identity policy to production?**  
Authorized caller **ALLOW**, wrong caller **DENY**, unmeshed/plaintext handled properly, bypasses blocked, certificate rotation working, and apps meeting SLOs.

## 37. References

- [SPIFFE — Standard Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): portable workload identity architecture, SPIFFE IDs, and SVIDs.
- [SPIFFE — Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/): trust domains, SVIDs, and Workload API.
- [SPIFFE — SPIFFE ID Specification](https://spiffe.io/docs/latest/spiffe-specs/spiffe-id/): SPIFFE ID URI formatting and validity.
- [SPIFFE — Workload API](https://spiffe.io/docs/latest/spiffe-specs/spiffe_workload_api/): interface delivering SVIDs/trust bundles and security requirements.
- [SPIFFE — Working with SVIDs](https://spiffe.io/docs/latest/deploying/svids/): using X.509-SVID and JWT-SVID.
- [SPIRE — Concepts](https://spiffe.io/docs/latest/spire-about/spire-concepts/): node attestation, workload attestation, and selectors.
- [Istio — Security Concepts](https://istio.io/latest/docs/concepts/security/): workload identity, mTLS, certificate rotation, and authorization.
- [Istio — Security Model](https://istio.io/latest/docs/ops/deployment/security-model/): trust/peer verification and enforcement layers.
- [Istio — PeerAuthentication Reference](https://istio.io/latest/docs/reference/config/security/peer_authentication/): STRICT, PERMISSIVE, and ambient notes.
- [Istio — AuthorizationPolicy Reference](https://istio.io/latest/docs/reference/config/security/authorization-policy/): principals, `source.serviceAccounts`, ports, and action precedence.
- [Istio Ambient — Layer 4 Policy](https://istio.io/latest/docs/ambient/usage/l4-policy/): ztunnel enforcement and L7 attribute limitations.
- [Istio Ambient — Waypoint Proxies](https://istio.io/latest/docs/ambient/usage/waypoint/): L7 proxies, traffic redirection, and bypass controls.
- [Istio Ambient — Enforce Authorization Policies](https://istio.io/latest/docs/ambient/getting-started/enforce-auth-policies/): policy patterns with ztunnel/waypoint.
- [Istio — Security Bulletins](https://istio.io/latest/news/security/): checking mesh versions against current security advisories.
- [Linkerd — Automatic mTLS](https://linkerd.io/docs/features/automatic-mtls/index.html): proxy identity, trust anchors, certificate rotation, and caveats.
- [Linkerd — Authorization Policy](https://linkerd.io/docs/features/server-policy/): inbound policies, meshTLS auth, and route/server authorization.
- [Linkerd — Automatically Rotating Control Plane TLS Credentials](https://linkerd.io/docs/tasks/automatically-rotating-control-plane-tls-credentials/index.html): issuer and trust anchor lifecycle.
- [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount-based workload identity.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): reducing impersonation and privilege escalation risks.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): L3/L4 complement to mesh identity.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): auditing identity and policy mutations.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): distinguishing trust, identity, least privilege, and continuous verification.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): runtime, cluster, node, and policy controls.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): RBAC, network policy, secrets, and workload security.

**Remember:** **Workload identity** in a service mesh is a **cryptographically verified** service identity—never a Pod IP, namespace, or self-declared service name. **SPIFFE/SVID and ServiceAccount-based identities** enable mTLS peer authentication; **`AuthorizationPolicy`** must decide which callers may perform which connections/operations. Effective protection requires **trustworthy attestation, key/certificate rotation, trust-domain isolation, exact enforcement points (Istio sidecar/ambient waypoint, Linkerd), Kubernetes RBAC/admission, CNI NetworkPolicy, hop-by-hop TLS/mTLS, cloud firewalls, and app-level AuthZ**. Always test **ALLOW/DENY and bypasses**, and prepare plans for **issuer outages, certificate compromise, and trust-bundle rollovers**.
