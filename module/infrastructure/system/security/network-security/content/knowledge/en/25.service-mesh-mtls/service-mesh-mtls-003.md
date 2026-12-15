# Workload-to-Workload mTLS: Authenticating Connections and Building Trust Boundaries in a Service Mesh

Suppose an e-commerce platform has a **checkout** service calling **inventory**, **payment**, and **identity** inside the same Kubernetes cluster. All reside on a private network, yet a compromised Pod or misconfigured workload could still attempt to connect to other services' addresses. A private network and resolving the right Service DNS do not prove **who the caller is**, **whether the callee matches the expected identity**, or **that data in transit is protected**.

**Mutual Transport Layer Security (mTLS)** uses TLS so that **both sides authenticate each other**, typically via X.509 certificates and proof of private key possession, while protecting confidentiality and integrity of data on the encrypted connection segment. In a **service mesh**, functions such as short-lived certificate issuance, trust bundle distribution, mTLS connection setup, and traffic telemetry can be orchestrated automatically by the **control plane** and enforced by the **data plane** (sidecars, shared proxies, or other models). However, **mTLS does not replace authorization by service, method, or business resource**.

Within the **SECURITY_NETWORK_SECURITY** module, this lesson belongs to the **Service mesh and mTLS** chapter; the topic connects with network segmentation, firewalls, VPNs, PKI, TLS, DNS, Kubernetes, IDS/IPS, monitoring, and Zero Trust network design. The goal is to understand **workload identity, trust boundaries, certificate lifecycles, mTLS enforcement modes, bypass controls, and ALLOW/DENY verification workflows** across specific network paths.

> **Core principle:** Having TLS does not guarantee mTLS; having mTLS does not mean the caller may invoke every RPC; seeing a "mesh enabled" badge does not prove every path is protected. Verify **both identities, exact TLS termination points, effective policies, routes, and business outcomes**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **plaintext TCP/HTTP, server-authenticated TLS, and mTLS**.
2. Explain **handshakes, certificate chains, SANs, trust anchors, private keys, CertificateVerify, TLS sessions**, and the role of mutual authentication.
3. Describe **workload identity, SPIFFE IDs, X.509-SVIDs, trust domains, trust bundles, and service accounts** without confusing them with IPs/hostnames.
4. Understand how the **control plane issues/rotates identities** and how the data plane establishes mTLS in **sidecar** or non-sidecar models.
5. Distinguish **peer authentication** from **authorization**, especially when deploying **STRICT/PERMISSIVE** modes in supporting systems.
6. Design **least-privilege service-to-service access** combining NetworkPolicy, service identity, L4/L7 policies, and application authorization.
7. Identify **plaintext bypasses, policy gaps, port exclusions, hostNetwork, ingress/egress gateways, external dependencies**, and multi-cluster risks.
8. Design workflows for **identity bootstrapping, certificate rotation, CA rollovers, investigating expired/untrusted certificates**, and handling control-plane disruptions.
9. Identify required observability data: **TLS/mesh telemetry, principals, workloads, routes, authorization decisions, and HTTP/gRPC statuses** without leaking secrets.
10. Apply **safe labs, runbooks, and positive/negative test matrices** before declaring workload connections protected.

## 2. How Do One-Way TLS and mTLS Differ?

With **standard TLS**, the client typically authenticates the server's identity via certificate. The server does not necessarily authenticate the client's identity via a TLS certificate; the application may use tokens, sessions, OAuth, or other means to authenticate callers at a higher layer.

**mTLS** adds the step where the server requests and verifies the client's certificate (or corresponding TLS mechanism) so that **both sides** hold transport-layer authentication proof. Both TLS and mTLS require properly configured CA/trust policies, verification, ciphers/protocols, and private-key protection.

| Model | Server authenticated by client? | Client authenticated by server via TLS certificate? | Data encrypted on the hop? |
|---|---|---|---|
| **Plaintext TCP/HTTP** | Not via TLS | No | Not via TLS |
| **Server-authenticated TLS** | Yes, if identity/trust checks are correct | Usually no | Yes, on the TLS hop |
| **mTLS** | Yes | Yes | Yes, on the TLS hop |
| **mTLS + application authorization** | Yes | Yes | Yes, plus business permission decisions |

**Encryption does not equal complete authentication.** A TLS connection configured to skip certificate validation or accept an overly broad CA can reach the wrong destination. Likewise, mTLS with a trusted CA but **without binding to expected SANs/identities** can authenticate "some workload" without verifying the intended service.

### What does mTLS protect?

- **Confidentiality in transit** for TLS application data between defined termination points.
- **Integrity**: detecting tampering of TLS-protected data on the hop.
- **Peer authentication** based on valid certificates/keys and trust policies.
- **Foundation for workload-identity-based policies** and audit attribution.

### What does mTLS not automatically protect?

- **Object/tenant authorization** or business actions.
- **Segments after TLS termination** if a proxy forwards plaintext onward.
- **Compromised endpoints**, where post-decryption data and private keys can be abused.
- **Protocols outside the mTLS data plane** or ports excluded from the proxy.
- **DDoS/resource exhaustion** from workloads that already hold valid identities.
- **Correctness of routing/identity-mapping policies** when misconfigured.

## 3. Distinguishing IP/Network Identity from Workload Identity

In cloud/Kubernetes environments, a workload may continuously change **Pod IP, node, deployment zone**, or replica. A NetworkPolicy allows sources by Pod/namespace labels, whereas mTLS verifies a **cryptographic identity** bound to the workload by policy.

~~~text
Workload checkout
  namespace: shop
  serviceAccount: checkout-sa
  Pod IP today: 10.244.1.20
  Pod IP after rollout: 10.244.3.18
  Mesh workload identity (illustrative):
    spiffe://cluster.local/ns/shop/sa/checkout-sa

Workload inventory
  namespace: catalog
  serviceAccount: inventory-sa
  Mesh workload identity:
    spiffe://cluster.local/ns/catalog/sa/inventory-sa
~~~

This is an **identity model example**; not every mesh/cluster issues identities with the exact same format and trust domain. The value **`cluster.local`** in the illustrative SPIFFE string is a trust domain name; do not confuse it with Kubernetes Service DNS **`.svc.cluster.local`** even if they share text.

### Each attribute answers a different question

| Attribute | Meaning | Limitation |
|---|---|---|
| **Pod IP** | Where packets can be routed at a given moment | Ephemeral, subject to NAT/proxying |
| **Namespace label** | Grouping Pods/resources via Kubernetes API | Can be modified if RBAC is too broad |
| **ServiceAccount** | Kubernetes principal attached to a Pod | Assignment rights, tokens, and identity bootstrap must be protected |
| **SPIFFE ID / workload identity** | Logical identity name for workload authentication within a trust domain | Requires accurate issuance, validation, and policy |
| **TLS certificate SAN** | Name/identity attested by the certificate | Must match expected identity, not just a valid chain |
| **Application user ID** | End user inside the request | Not automatically equal to a gateway's workload identity |

**Having a network path to an IP does not mean the caller holds an authorized service identity; an authenticated service identity also does not replace user authentication in the application.**

## 4. Threat Modeling East–West Traffic

**East–west traffic** consists of service/workload flows inside a data center or cloud, such as API→DB, gateway→backend, or service→broker. Calling it "internal" does not mean peers are trustworthy.

~~~text
                 Internet / User
                        |
                    Edge Gateway
                        |
              Shop namespace
                 Checkout
                   /   \
           inventory   payment
            (catalog)  (finance)
                |           |
           Catalog DB   Ledger DB

          Untrusted workload / compromised Pod
                      |
                 tries lateral access
~~~

| Threat | If relying only on IP/"private network" | How does mTLS help? | What is still needed? |
|---|---|---|---|
| **Service spoofing** | Wrong DNS/route/proxy or spoofed target | Server identity validation | Discovery policy, SAN match, DNS safeguards |
| **Caller spoofing** | Another workload on the same subnet calls API | Client identity validation | AuthorizationPolicy, application auth |
| **On-hop eavesdropping** | Cleartext traffic in overlay/VPC | TLS encryption | Protecting proxy endpoints, logs, and keys |
| **Lateral movement** | Compromised Pod calls other Pods | mTLS-identity-based policies | NetworkPolicy, least privilege, segmentation |
| **Workload compromised** | Legitimate service is hijacked | Identity still identifies that service | Runtime isolation, EDR, behavior/rate limits |
| **Cross-tenant data access** | Valid RPC requests another tenant's object | Does not block automatically | Object-level authorization |
| **Availability attack** | Flood of connections/streams causes overload | Does not solve automatically | Rate/concurrency limits, circuit breakers, DDoS defense |
| **Rogue certificate issuance** | Wrong identity issued a certificate | mTLS can be fooled by a compromised CA | CA security, attestation, trust governance |

**Threat model conclusion:** mTLS is a **hop authentication/encryption control**, not proof that a workload cannot cause harm once itself compromised.

## 5. TLS Handshake and Mutual Authentication at a Conceptual Level

Exact flows vary by **TLS 1.2/TLS 1.3**, session resumption, and libraries. For a TLS 1.3 full handshake with client certificate authentication:

~~~text
Client workload                        Server workload
       |                                       |
       | ---- ClientHello / supported TLS ---> |
       | <--- ServerHello / handshake keys --- |
       | <--- server CertificateRequest* ----- |
       | <--- server Certificate + proof ----- |
       | <--- server Finished ---------------- |
       |                                       |
       |   Verify server certificate and ID   |
       |                                       |
       | ---- client Certificate* -----------> |
       | ---- client CertificateVerify* -----> |
       | ---- client Finished ---------------> |
       |                                       |
       | ===== authenticated TLS data ======= |

* Summary of client certificate authentication;
  exact order/format follows the TLS version in use.
~~~

**In TLS 1.3, many handshake messages after ServerHello are encrypted with handshake keys; the diagram above does not depict every byte/frame.** The **`CertificateVerify`** message proves the respective party possesses the private key matching the certificate; seeing a certificate set in logs alone does not prove authentication completed.

### What do both sides actually verify?

1. **Certificate chain** up to an allowed trust anchor, meeting path validation conditions.
2. **Validity interval** (`notBefore`/`notAfter`) with sufficiently synchronized clocks.
3. **Certificate signature, key usage, Extended Key Usage**, algorithms, and related constraints.
4. **SAN/identity** permitted for server or client under mesh/SPIFFE rules.
5. **Possession of private key** proved during the handshake when using certificate auth.
6. **Trust domain, issuer, and policy** matching, not merely "signed by any CA installed on the host."
7. **Connection state and handshake outcome** at the verified TLS endpoint.

### Trust is a conditional relationship

A certificate signed by a valid CA only states **that CA attests to a set of identity attributes**; it **does not grant permission to invoke `DeletePayment`**. The system must still decide **which services/methods that principal may call and on which data**.

## 6. X.509, SAN, and Workload Certificates

A service mesh can issue short-lived X.509 certificates to workloads. Key fields include:

| Attribute | Security significance |
|---|---|
| **Subject / Issuer** | Subject and issuing entity/certificate; for SPIFFE, primarily read the SAN |
| **Serial number** | Certificate identifier from the CA; used in inventory/revocation |
| **Not Before / Not After** | Validity window; tied to rotation and clocks |
| **Subject Alternative Name (SAN)** | Holds identities, e.g., **URI SAN** for a SPIFFE ID |
| **Key Usage / EKU** | Key purpose: TLS server/client authentication per policy |
| **Public key / signature algorithm** | Basis for certificate verification and handshake |
| **Certificate chain** | Trust chain through intermediates to root/trust anchor |

In the SPIFFE X.509-SVID model, **the SPIFFE ID is represented in a URI SAN**, not solely in the Common Name. An implementation may use an appropriate URI SAN instead of a DNS hostname; **checking a hostname via DNS SAN criteria is not equivalent to checking a SPIFFE ID**.

### A certificate is not a private key

- **Certificate/public key** can be distributed for other parties to verify.
- **Private key** must remain secret, with restricted read access and lifecycle controls.
- **Trust bundle** holds trust anchors/CA certificates to verify peers, and must not be treated like a private key.
- **SVID** is a workload identity credential; an **X.509-SVID** consists of a certificate chain and matching private key, while trust bundles used to verify SVIDs are distributed/managed separately per the identity mechanism.

**Never write private keys, bootstrap tokens, or SVID material into logs, traces, or public artifacts.** If a workload is compromised and has access to the active private key, mTLS will still authenticate that workload under its issued identity; host/runtime security and incident response procedures are required.

## 7. SPIFFE ID, SVID, and Trust Domain

**SPIFFE** (Secure Production Identity Framework for Everyone) defines a uniform workload identity representation. A SPIFFE ID typically uses a URI form:

~~~text
spiffe://<trust-domain>/<workload-identity-path>

Examples:
spiffe://cluster.local/ns/shop/sa/checkout-sa
spiffe://cluster.local/ns/catalog/sa/inventory-sa
~~~

In the example, **trust domain = `cluster.local`**. The path portion is a system-specific convention mapping workload identity; SPIFFE does not require every organization to use **`/ns/.../sa/...`**. Systems using SPIRE or another mesh can construct workload selectors/paths following approved conventions.

### SPIFFE and SVIDs

| Term | Meaning |
|---|---|
| **SPIFFE ID** | URI-formatted workload identifier within a trust domain |
| **SVID** | Verifiable credential proving a SPIFFE identity |
| **X.509-SVID** | Certificate chain with SPIFFE ID in URI SAN and matching private key; trust bundle provides verification anchors via separate distribution |
| **JWT-SVID** | JWT-formatted SPIFFE credential with different verification semantics from TLS certificates |
| **Trust domain** | Governance scope of identity and defined trust anchors |
| **Trust bundle** | Set of CA certificates/trust anchors to verify corresponding SVIDs |
| **Workload attestation** | Mechanism determining which workload is entitled to an identity |

**Do not equate JWT-SVID with mTLS.** A JWT-SVID is typically used as an authentication token with appropriate audience/verification; mTLS uses TLS certificate authentication. The two can work together in an architecture, without substituting each other's verification rules.

### A trust domain does not necessarily match a Kubernetes cluster

A mesh may share one trust domain across multiple clusters, or use separate trust domains across regions or partners. This decision heavily impacts **namespace/ServiceAccount policies**, trust sharing, and blast radius if a CA or identity bootstrap is compromised.

## 8. Identity Bootstrap: How Does a Workload Obtain Its Certificate?

**Bootstrapping** is the hardest step in any identity system: a brand-new workload lacks a trusted mTLS certificate yet, so how does the CA/identity service verify what identity to issue?

~~~text
      Kubernetes Pod starts
               |
       Workload/node attestation
       ServiceAccount / runtime evidence
               |
               v
        Mesh identity agent
          or sidecar proxy
               |
       CSR / identity issuance
               |
               v
         Mesh CA / issuer
               |
        X.509 certificate
        + chain/trust bundle
               |
               v
        Data plane mTLS
~~~

### Design requirements

1. **Authenticate the bootstrap source**: tokens/attestation must be validated for issuer, audience, expiry, and matching identity.
2. **Never let Pods freely pick any service identity** by submitting an arbitrary name in a CSR unbound by workload evidence.
3. **Restrict ServiceAccount assignment rights**: not every tenant may create Pods with privileged ServiceAccounts.
4. **Restrict CA/issuer privileges**: workloads cannot issue certificates on behalf of other services.
5. **Protect the distribution channel** for certificates/keys via agent, SDS, or equivalent mechanism.
6. **Bind trust domain and namespace** to issuance policies to prevent cross-cluster spoofing.
7. **Audit issuance** and monitor newly created identities and certificate lifetime/rotation errors.

**Automatic certificate issuance does not ensure accurate identity** if bootstrapping or workload creation permissions are overly permissive.

## 9. Mesh Control Plane and Data Plane

A service mesh typically separates:

- **Control plane**: coordinates routing configs, policies, trust, workload discovery, and certificate/secret distribution per product.
- **Data plane**: proxies/agents that actually accept connections, authenticate/encrypt, route, and collect telemetry.

~~~text
                  Mesh Control Plane
           Configuration + identity + CA
                /               \
               v                 v
         Data plane A        Data plane B
         [Checkout] ======= [Inventory]
             |        mTLS       |
             |                   |
         Application         Application
             |                   |
         Network/CNI/Cloud routing
~~~

Not every mesh **transports every data packet through the control plane**. Usually the control plane handles orchestration and certificates, while **the data plane conducts direct network connections**. If the control plane goes down briefly, already-distributed connections and configurations **may** continue running depending on TTLs, proxy state, and architecture, though **rotation/reconfiguration/scale-out** can be impacted.

### Questions to verify

| Layer | What to check |
|---|---|
| **CA / issuer** | Who is authorized to issue identities? Where are root/intermediate/trust domains? |
| **Config distribution** | Which proxies received the policy, at what time and version? |
| **Certificate distribution** | Does the SDS/agent/mount protect private keys? |
| **Data plane** | Which connections truly use mTLS, and which TLS version? |
| **Sidecar injection/enrollment** | Which Pods are enrolled in the mesh, and which are excluded? |
| **Telemetry** | Are both successful and denied peer identities visible? |
| **Failure handling** | When the CA/control plane fails, do proxies fail-open to plaintext? |

## 10. Sidecar, Shared Proxy, and Ambient Data Plane

In a **sidecar architecture**, a proxy (such as Envoy in some meshes) runs alongside the Pod or close to the workload, steering traffic via redirect/proxy rules. The application may still communicate in plaintext with the **local proxy inside the same network namespace**, while the proxy establishes **mTLS on the hop to the peer proxy**.

~~~text
Pod A                            Pod B
+-------------------+            +-------------------+
| Application       |            | Application       |
|   | local hop     |            |    ^ local hop    |
|   v               |            |    |              |
| Sidecar proxy A   |============| Sidecar proxy B   |
+-------------------+   mTLS     +-------------------+
                encrypted/authenticated mesh hop
~~~

**The mTLS termination point is the proxy**, not necessarily the application process itself. For threat models requiring end-to-end encryption to the application, continue analyzing the **local plaintext hop**, host trust, and consider app-level TLS/mTLS.

### Not every mesh uses a per-Pod sidecar

Some architectures use **shared per-node proxies or an ambient data plane**:

~~~text
Pod A app
   |
Node-level secure tunnel proxy
   |========= mTLS ========|
                     Node-level proxy
                            |
                         Pod B app
~~~

In these models, **L4 mTLS and L7 routing/authorization** may be delivered by different components. For example, Istio's ambient model separates the L4 tunnel component from a **waypoint proxy** serving L7 needs. Do not assume HTTP method policies are enforced at the same point as L4 identity without verifying the data path.

### Model comparison

| Model | Typical advantages | Risks or conditions to evaluate |
|---|---|---|
| **Sidecar per Pod** | Policy/telemetry close to workload, L7 support when configured | Sidecar injection/port exclusions, resource overhead, app→proxy local hop |
| **Shared/ambient L4 proxy** | Reduces sidecar footprint and enables node/workload-level mTLS | Host/data-plane boundary, waypoint for L7, namespace/node coverage |
| **Application-native mTLS** | TLS endpoint sits inside the application, direct identity control | In-app cert/rotation management, SDK and operational complexity |
| **Gateway-mediated TLS** | Centralized control at ingress/egress | Hops behind the gateway may not share the same policy |

**No model is inherently more secure in every system.** Understand mTLS termination points, proxy privileges, and where application authorization is enforced.

## 11. Service Mesh vs. Firewalls, VPNs, and NetworkPolicy

| Tool | Solves well | Does not solve alone |
|---|---|---|
| **Firewall / SG / NACL** | Controls addresses, ports, directions, zones | Workload identity or fine-grained business permissions |
| **Kubernetes NetworkPolicy** | L3/L4 access by Pod/namespace/CIDR via CNI | Certificate identity and HTTP methods |
| **VPN/IPsec** | Protects tunnels/paths between networks/sites | Authenticating individual workloads inside the tunnel without another layer |
| **Server-authenticated TLS** | Client verifies server and encrypts hop | Peer client certificate identity |
| **Service mesh mTLS** | Peer workload identity, encryption, telemetry on mesh paths | User/object permissions without other policies |
| **AuthorizationPolicy/API gateway** | Permits callers/services/methods by identity and conditions | Does not guarantee all traffic traverses the enforcement point |
| **Application authorization** | Permissions on objects/tenants/transactions | Does not replace L3/L4 segmentation and tunnel protection |

**Defense-in-depth:** a valid request must typically simultaneously **have a route**, **be permitted by firewall/NetworkPolicy**, **authenticate its peer via mTLS**, **be permitted by service policy**, and **pass application data authorization**.

## 12. Peer Authentication: Enforce mTLS or Accept Plaintext?

Meshes may provide modes controlling **how servers accept connections**. In Istio, common **PeerAuthentication** modes include:

- **STRICT:** accepts only traffic with valid mTLS per the applied policy.
- **PERMISSIVE:** supports transitions where both mTLS and plaintext callers exist on permitted paths; enforcement and downgrade risks must be reviewed.
- **DISABLE:** disables mTLS in the selected scope per implementation behavior.
- **UNSET:** does not set a mode directly at that level; effective behavior depends on inherited policies and configuration/version.

These are **Istio terms**, not a universal mTLS list across all products. Some dataplane modes restrict `DISABLE` or policy types; verify **API version, mode, scope, and effective enforcement** on the cluster.

### STRICT does not mean only one caller is allowed

Suppose the catalog server sets **STRICT mTLS**. Another workload holding a valid certificate from the mesh trust domain can still **complete the mTLS handshake**, even if it has no business reason to call catalog, unless an appropriate authorization policy exists.

~~~text
Pod X in trust domain
        |
        | valid mTLS identity
        v
Catalog proxy: peer authenticated
        |
        | AuthorizationPolicy?
        |
     Allowed or Denied
        |
     Catalog application
~~~

**Peer authentication answers "who is talking and over what channel?"; authorization answers "what is that peer allowed to do?"** Enabling STRICT alone does not implement least privilege between workloads.

## 13. Example Istio Namespace-Level PeerAuthentication STRICT

In an **Istio mesh configured to support this CRD**, an illustrative example:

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

In an appropriate Istio sidecar model, this policy intends to **require mTLS for inbound traffic to applicable workloads** in the `catalog` namespace. This is an **educational example, not a deployment file for every version/mode**.

### Checks before applying

1. Has the cluster installed **Istio CRDs/control plane** with matching API version and namespace?
2. Are target workloads actually **enrolled in the mesh** and is the data plane enforcing the policy?
3. Are there **mesh-wide, workload, or port-level PeerAuthentications** with relevant precedence/overrides?
4. Do all valid clients have an **mTLS-compatible data plane**?
5. Are there flows from an **Ingress Gateway, legacy VM, health checker, or external service** needing an explicit migration path?
6. Do **port exclusions/hostNetwork/direct service routes** bypass the enforcement point?
7. Which tests will verify **plaintext DENY** and **authorized mTLS caller ALLOW**?

**Never flip an entire namespace from PERMISSIVE to STRICT in production without verifying every caller.** Legacy systems using cleartext HTTP to Pods can lose connectivity; onboarding, canarying, metrics, and rollback plans are required.

### Namespace-wide vs. workload-specific

A namespace policy affects multiple services in that namespace. When a specific service requires a different mode, make an explicit risk decision and migration plan; **do not open plaintext exceptions across an entire namespace just because one dependency has not been upgraded**.

## 14. Authorization by Workload Principal

After peer authentication via mTLS, proxies or applications can bind principals to policies. In Istio, **`AuthorizationPolicy`** can specify caller identities, methods/paths/ports, and other conditions depending on mode, protocol, and enforcement point.

### Example allowing only checkout to call inventory TCP/8080

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-checkout-to-inventory
  namespace: catalog
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/shop/sa/checkout-sa"
      to:
        - operation:
            ports:
              - "8080"
~~~

**Example scope:** syntax illustrates an **Istio sidecar** workload in **`catalog`** labeled **`app=inventory`**, using trust domain **`cluster.local`**. Some Istio principal styles omit the **`spiffe://`** prefix in authorization fields; never add or strip prefixes without checking API documentation.

### Why is this policy still not enough?

- It permits the principal on **port 8080**, without restricting a specific **`GetInventory`** RPC.
- If the application receives requests from a gateway acting on behalf of a user, principal **`checkout-sa`** still does not reveal the **end-user ID**.
- The policy may not apply to traffic not passing through an appropriate proxy/waypoint.
- If **other policies** or mesh-wide policies apply, effective outcome follows Istio evaluation semantics.
- In **ambient mesh**, placement of L4/L7 authorization policies and **`targetRefs`/waypoint** configuration may differ from the sidecar selector above.

**Do not copy manifests verbatim into production without knowing the dataplane mode.** In L4-only proxy models, HTTP details are unavailable to enforce method/path rules; waypoints/gateways or application-layer controls are needed.

### Options for gRPC services

For gRPC, a typical method has an HTTP/2 path formatted as:

~~~text
/inventory.v1.InventoryService/GetItem
~~~

L7 authorization can match identity + gRPC method/path if the proxy actually parses HTTP/2 and gRPC on that hop. Still, the application must check **permissions for `item_id` or tenant**. Never infer admin roles simply because a service caller holds a valid certificate.

## 15. IAM / Workload Authorization Matrix Model

Policy design should start from **required business flows**:

| Caller | Target | Network | mTLS | Service authorization | Business authorization |
|---|---|---|---|---|---|
| **shop/checkout-sa** | **catalog/inventory-sa** | TCP/8080 | Required | ALLOW GetItem/Reserve | Only items/tenants matching caller context |
| **shop/checkout-sa** | **finance/payment-sa** | TCP/8443 | Required | ALLOW CreatePayment per policy | Idempotency, user/transaction rights |
| **catalog/inventory-sa** | **data/catalog-db** | TCP/5432 | Per app/mesh/proxy | Inventory workload only | DB roles and schema permissions |
| **sandbox/test-sa** | **finance/payment-sa** | TCP/8443 | Authenticated if reachable | **DENY** | Does not reach business logic |
| **monitoring/collector-sa** | **catalog/inventory metrics** | TCP/9090 | Per design | ALLOW metrics only | Mask sensitive data |
| **unknown client** | **catalog/inventory-sa** | TCP/8080 | No trusted identity | **DENY** | Does not reach business logic |

### Distinguishing ALLOW across layers

A flow **permitted by NetworkPolicy** yet **rejected at the mTLS handshake** is a meaningful security outcome when the caller lacks a certificate. A flow where **mTLS succeeds** yet **AuthorizationPolicy DENYs** can also be the right outcome when the principal lacks permission. A flow passing both where **the application returns `PERMISSION_DENIED`** may still be correct due to object-level authorization.

**Do not use a single `success=true` field in a dashboard to summarize all layers.** Record **which layer failed** and which identity was verified.

## 16. ServiceAccount Identity and Workload Creation Permissions

In Kubernetes, ServiceAccounts form a critical part of workload identity in many meshes. Consequently, permissions on **who can create Pods using which ServiceAccount** and **who can edit labels/namespaces** directly impact PKI bootstrap security.

### Common risks

1. Every Deployment uses the **`default` ServiceAccount**, over-sharing identity.
2. Dev teams have rights to deploy Pods using a **production service's privileged ServiceAccount** in the same namespace.
3. Permissions allow modifying labels so a workload gets selected into an unintended traffic/policy group.
4. The mesh issuer **fails to bind CSRs to real identity** from workload attestation.
5. Sidecar injection is skipped on new Pods while older routes still allow plaintext.
6. Some workloads run **`hostNetwork`/privileged**, creating control paths hard to cover with standard NetworkPolicies.

### Countermeasures

- Give each sensitive service its **own ServiceAccount**; avoid sharing identities without justification.
- Use RBAC/admission to restrict who can **create/update Pods/Deployments/ServiceAccounts** and security labels.
- Disable auto-mounting ServiceAccount tokens when apps do not need the Kubernetes API, subject to mesh bootstrap needs.
- Do not equate **Kubernetes API RBAC** with **HTTP call permissions between services**.
- Validate **token audience, issuer, and lifecycle** when tokens bootstrap identity.
- Monitor certificates issued **for new principals** and changes to related policies.

**Attaching a `checkout` label to a Pod is not cryptographic proof it is `checkout`.** If network policies trust labels, protect label editing rights; if authorization relies on mTLS identity, protect issuance and private keys.

## 17. Protecting Private Keys and Distributing Certificates

In some meshes, proxies obtain certificates/private keys via **Secret Discovery Service (SDS)** or a local agent instead of the application loading certs from static files.

~~~text
Identity issuer / CA
         |
    certificate/key material
         |
    authorized agent / SDS
         |
    proxy memory / secured storage
         |
    TLS connection handshake
~~~

### Constraints to verify

| Risk | Measure |
|---|---|
| **Private key leaked via filesystem/secret** | Restrict mounts/permissions, avoid logs/debug dumps |
| **Unauthorized agent connection** | Secure Unix socket/API and authenticate workload |
| **Key reuse across services** | Issue identities and keys per workload as required |
| **Old certificates persist too long** | Short-lived SVIDs, rotation, and expiry alerts |
| **CA signing key compromised** | Issuer isolation, key management, audit, incident response |
| **Clock drift** | Time synchronization and monitoring `notBefore`/`notAfter` |
| **Wrong trust bundle** | Configure proper trust domains/roots, test cross-cluster |

**Never instruct a Pod operator to dump a private key to the terminal to "verify mTLS."** Use read-only metadata, certificate subject/SAN/expiry from authorized inspection points, or mesh metrics without exposing private keys.

## 18. Certificate Issuance, Rotation, and CA Rollover

A service mesh typically uses **short-lived** workload certificates and automatically **renews/rotates** them before expiry, shrinking the usability window of a leaked credential and avoiding manual steps.

### Typical lifecycle

~~~text
Workload scheduled / starts
           |
    Identity attested
           |
    Short-lived SVID issued
           |
    Proxy establishes mTLS
           |
    Periodic renewal
           |
    New certificate/key loaded
           |
    New connections use current identity
           |
    Old material expires / is discarded
~~~

### Rotation points to watch

- **`NotAfter`:** alert well ahead of expiry for operators/rollback windows.
- **Renewal errors:** unavailable issuer, rejected CSRs, permission drift.
- **Trust bundle synchronization:** verifiers must trust the right root/intermediate during transitions.
- **Existing connections:** when certificates change, active sessions may persist per TLS/proxy semantics; old connections do not necessarily drop immediately.
- **Canary/new Pods:** new Pods may hit bootstrap errors while existing Pods continue running normally.
- **Key protection:** rotation must not leak private keys via debug logs/CI artifacts.

### Root/intermediate CA rollover

~~~text
Phase 1: All verifying peers trust CA-old
Phase 2: Distribute trust: CA-old + CA-new
Phase 3: Start issuing identities under CA-new
Phase 4: Verify all workloads have migrated
Phase 5: Remove CA-old from trust bundle safely
~~~

This sequence is an **explanatory model**; real procedures can be more complex with intermediate rotation, trust domain federation, and certificate chains. **Do not remove CA-old before clients/servers still using the old chain finish migrating**, and do not keep two trust anchors indefinitely if one anchor is no longer trusted/controlled.

### Revocation and short-lived certificates

Meshes using short-lived certificates often rely on **expiry/rotation and policy updates** rather than per-connection CRL/OCSP checks. Actual revocation capabilities **depend on the product, credential type, and proxy**. If a key is suspected compromised, trigger **incident response and restrict/isolate the workload immediately**, rather than waiting for the certificate to expire naturally.

## 19. Control Plane/CA Outage: How Does the System Respond?

If the mesh CA or control plane is disrupted, **existing established mTLS connections may continue**; however, new Pods needing certificates, new connections, rotations, policy pushes, and endpoint updates can fail.

### Scenarios to test in the lab

| Scenario | Potential impact |
|---|---|
| Proxy serving traffic, control plane down for minutes | May continue using cached/current config |
| New Pod starts while CA cannot issue certificates | Cannot bootstrap mTLS identity |
| Certificate nearing expiry while renewal fails | New handshakes may fail after expiry |
| Trust bundle rollout half-complete | Peers trust different CAs, causing connection failures |
| Policy change misses a subset of proxies | Inconsistent enforcement across replicas |
| Simultaneous recovery of many Pods | Issuer/load burst, requiring capacity/rate limiting |

**Never enable automatic plaintext fallback to "preserve availability" when mTLS is mandatory.** For sensitive data protection, connections that **fail peer authentication** must be rejected per policy. Any degraded mode must be pre-approved from the threat model, never improvised during firefighting.

### Criteria for selecting HA solutions

- Do the control plane/CA have **replicas**, health checks, backups, and tested failover?
- Does trust/key issuance have an **availability/rate SLO**?
- Are new workloads accounted for in certificate bootstrap capacity during rolling upgrades?
- Do proxies provide **observability** when policies/secrets grow stale?
- Are node/VM clocks reliable enough for TLS validation?
- Does recovery testing verify **no plaintext downgrade**?

## 20. Ingress Gateway and Where TLS Terminates

Traffic from the Internet or partners may use **server-authenticated TLS, client mTLS, or another protocol** to an edge gateway; the gateway then initiates a separate connection to a workload inside the mesh.

~~~text
Browser / Partner
       |
       | TLS or external mTLS policy (Hop A)
       v
Ingress Gateway
       |
       | Mesh mTLS (Hop B)
       v
Workload inventory
       |
       | app-level authorization
       v
Business data
~~~

**TLS Hop A is not TLS Hop B.** An external user/partner's certificate and identity differ from the **gateway's workload identity** when calling a backend. Backends must not treat **`gateway-sa`** as the end user and grant blanket permissions to all requests.

### Controls needed

1. The edge validates **server name, TLS policy, and client token/mTLS** if required by contract.
2. The gateway verifies/propagates **end-user identity** via trusted mechanisms (tokens with audience, signature, TTL).
3. The backend mesh verifies **gateway workload identity** and **AuthorizationPolicy**.
4. The backend application verifies **user/tenant/resource authorization**.
5. Traffic between gateway and backend protects the right hop, never relying on "internal network is safe."
6. Do not trust **`X-Forwarded-User` or custom headers** from external clients unless the gateway strips/overwrites them and secures the source.

## 21. Egress Gateway, External Services, and Where mTLS Stops

When a workload calls an API outside the mesh, the remote service may lack a **mesh SPIFFE identity** and not share the same CA/trust domain. You cannot assume **end-to-end mTLS to every Internet host** merely because the app has a sidecar.

~~~text
Mesh workload
     |
  mTLS to egress gateway (internal hop)
     |
  Egress gateway
     |
  TLS/mTLS per external provider contract
     |
  Third-party API
~~~

### Points to analyze

| Connection segment | Identity/trust to verify |
|---|---|
| Workload → egress proxy | Mesh workload identity, caller → gateway policy |
| Egress proxy → external API | DNS/SNI, public/private CA, hostname/SAN or external client cert |
| External response → proxy → workload | Correct origin, content validation, authorization |
| External private link/VPN | Routing/firewall and TLS; VPN identity does not replace workload identity |

If the proxy **passes TLS through** instead of terminating, the data plane may lack L7 metadata to decide by URL/method. If the proxy **terminates and re-encrypts**, check **both TLS hops**. Mesh **`ServiceEntry`/egress policies** affect discovery, but do not automatically prove the external API authenticated the caller.

**Do not treat an egress gateway as the sole anti-exfiltration control.** Network segmentation, destination policies, DNS governance, monitoring, and minimal app/secret privileges are required.

## 22. HTTP/2, gRPC, TCP, and How mTLS Applies

mTLS protects the **transport channel**; authorization and telemetry above it depend on how well the proxy understands the **application protocol**.

| Traffic | What the data plane can see | What to check |
|---|---|---|
| **Opaque TCP** | Source/destination workload, port, bytes, connection status | Cannot automatically see business operations in payload |
| **HTTP/1.1** | Method, path, headers when proxy decrypts/parses | L7 policies and header trust boundaries |
| **HTTP/2** | Streams and HTTP semantics when supported | Per-stream identity/request context, gRPC status |
| **gRPC** | Service/method, status/trailers when proxy is gRPC-aware | AuthZ by method and in-message resources |
| **Database protocol** | TCP identity/port; optional protocol filters per product | DB authentication/roles remain mandatory |
| **Message broker** | Peer connection, some filter metadata | ACL/topic/consumer group authorization |
| **UDP/QUIC** | Depends on proxy/mesh/CNI and connection mode | Do not assume TCP mTLS policy covers UDP |

### TLS origination and protocol detection

If the application **already uses its own internal TLS**, the sidecar may see only **TCP/TLS encrypted payload**, unable to read HTTP methods unless aligned with TLS termination architecture. Conversely, plaintext from app to sidecar lets the proxy inspect/control L7 before initiating mesh mTLS. Distinguish:

- **Application TLS**: TLS terminating in the application or earlier.
- **Mesh mTLS**: TLS terminating at the mesh data plane between proxies/agents.
- **End-to-end TLS**: a term requiring **specific endpoints** to be defined, not just looking at a padlock icon on a dashboard.

Do not enable transparent proxying or L7 filters without verifying **HTTP/2, gRPC streaming, WebSockets, TCP databases, and TLS passthrough** are properly supported.

## 23. Direct Access, Excluded Ports, and Data Plane Bypasses

A major risk is traffic taking a path **uncontrolled by proxy/mTLS policies**.

~~~text
Authorized intended path:
  Checkout App -> Proxy A == mTLS ==> Proxy B -> Inventory App

Possible unintended path:
  Untrusted Pod ------------ direct TCP ------------> Inventory App
                      (only if routing/listener/policy permits)
~~~

### Potential causes of bypass

1. A Pod is **not injected/enrolled** into the mesh yet still has a route to the backend.
2. **Inbound/outbound port exclusions** omit service or management ports from redirection.
3. **`hostNetwork` or node-originated traffic** takes a different execution path than normal Pod networking.
4. A **`privileged`/`NET_ADMIN`** container has capabilities or configs altering traffic redirection.
5. A load balancer/Service routes to a **secondary listener** outside mTLS policy.
6. The network permits **direct Pod IP** connections and the app lacks protection when the proxy does not intercept.
7. The sidecar/agent is not ready, yet **the app starts serving** in an unapproved fallback mode.
8. An uncataloged debug/metrics endpoint runs plaintext without authorization.

### Verifications to perform

| Path | Expectation under mandatory mTLS/least-privilege policy |
|---|---|
| Authorized workload → Service DNS | mTLS PASS and business request ALLOW |
| Authorized workload → Pod IP | Does not bypass authZ/mTLS per architecture |
| Workload without mesh identity → service port | DENY at the appropriate layer |
| In-mesh workload with unauthorized principal | mTLS may PASS; authorization must DENY |
| hostNetwork/legacy client → service | DENY or traverse approved mTLS gateway/bridge |
| Untrusted workload → admin/metrics/debug | DENY; never leave open simply because of a different port |

**Never test by disabling sidecars/mTLS in production.** Use staging and **approved test workloads**, limit request counts, audit, and stop if impact is observed.

## 24. Namespaces and NetworkPolicy Remain Necessary With mTLS

Kubernetes networking **does not automatically prevent Pods across namespaces from calling each other**. Enabling STRICT mTLS alone still allows a workload within the trust domain holding a valid certificate to reach a service it has no business calling, unless additional policies exist.

### Combining two control axes

~~~text
        Source Pod in shop namespace
                     |
           K8s NetworkPolicy egress
                     |
              Mesh mTLS connection
                     |
         Destination NetworkPolicy ingress
                     |
           Mesh workload authorization
                     |
             Application authorization
~~~

| Policy | Used to restrict |
|---|---|
| **Kubernetes NetworkPolicy** | Source/destination Pod/namespace/IP/port per CNI |
| **Mesh PeerAuthentication** | Whether inbound channels require mTLS/identity |
| **Mesh AuthorizationPolicy** | Which service/port/method a workload principal can call |
| **Application policy** | Data/actions allowed for a user or tenant |
| **RBAC/admission** | Who may alter trust/policy/Pod/label configs |

**NetworkPolicy is a complementary blocking layer**, though not all CNIs enforce identical paths. In some meshes, proxy traffic, gateway NAT, or ambient routing can affect **policy enforcement points**; testing on the real cluster is mandatory.

## 25. Multi-Cluster, Multi-Network, and Trust Domain Federation

When two clusters across regions or cloud providers call each other, mTLS can extend via a governed **shared trust domain**, **trust-domain alias**, or **federation** model. Each choice alters the scope of trusted identities.

~~~text
Cluster A / Region A                  Cluster B / Region B
Trust domain: corp-a.test             Trust domain: corp-b.test
       |                                       |
  Checkout identity                         Inventory identity
       |                                       ^
       |           VPN / private link          |
       +---- gateway == authorized mTLS ======+
                   trust federation
~~~

**`corp-a.test`/`corp-b.test` are descriptive placeholders**, not configured systems. Cross-domain authentication must have approved **trust bundles, certificate path validation, SPIFFE ID mapping, and authorization**.

### Key decisions

1. **Trust boundary:** should the other cluster issue identities with **equal privileges** to the local cluster?
2. **Root/CA trust:** trust the partner cluster's entire root or only specific issuers/identities?
3. **Alias/canonicalization:** can principals be renamed across trust domains, and where?
4. **Namespace collision:** if both clusters have namespace `shop`/ServiceAccount `checkout-sa`, could they be mistaken for the same workload?
5. **Routing and gateways:** where are termination points, and which source identity does the backend observe?
6. **Revocation/incident response:** if a partner CA is suspected compromised, who has authority to sever trust?
7. **Network controls:** do peering/VPN/Transit Gateway/firewalls restrict exact sources/destinations?
8. **Telemetry:** do logs preserve **trust domain/cluster identity** sufficiently for investigations?

**An identical `/ns/shop/sa/checkout-sa` string across two clusters is not automatically the same trusted identity.** Authorization policies must account for trust domain/issuer and the federation contract.

## 26. Using mTLS with VMs, Bare Metal, and Legacy Workloads

Not every workload is a Kubernetes Pod with a ServiceAccount. A VM, batch worker, on-prem service, or network appliance may also need to join a trust domain or traverse a gateway.

### Architectural options

| Option | Protection method | What to examine |
|---|---|---|
| **Identity agent on VM** | Attestation/SVID issuance for VM workloads | Node identity, agent permissions, key storage |
| **Mesh gateway bridge** | Terminates TLS/mTLS then calls mesh service | Does gateway identity accurately represent caller? |
| **Application-native mTLS** | App validates certs/workload identities directly | Library support, rotation, SAN validation |
| **VPN + TLS/mTLS** | Protects WAN path and workload identity | Tunnel does not replace client identity |
| **Temporary legacy exception** | Narrowly permitted by IP/port during transition | Owner, expiry, risk acceptance, rollback |

**Never leave a "legacy exception" in place indefinitely**, turning it into a plaintext path around sensitive services. Set an end date, measure traffic, plan mTLS migration, and test before removing it.

## 27. Performance, Resource Limits, and Availability

mTLS incurs costs in **handshakes, cryptographic CPU, proxy memory, certificate verification, and telemetry**. Overhead can often be reduced via connection reuse, TLS session mechanisms, and proxy tuning, but **never disable verification to boost performance** when security policy requires it.

### Points to benchmark

- Handshake latency and new connections/s across client types.
- In-flight connections/HTTP/2 streams, proxy CPU/memory, connection pools.
- p50/p95/p99 API latency before/after enabling mTLS.
- Certificate renewal, config pushes, and concurrent rollouts.
- Retry amplification if TLS handshakes fail or endpoints flap.
- Proxy buffer/queue saturation and impact on app SLOs.
- Streaming/long-lived connections during cert rotation or Pod draining.

### Failure classification

| Result | Possible cause | Do not do |
|---|---|---|
| **TLS handshake failure** | Untrusted CA, identity mismatch, expired cert, TLS protocol issue | Disable verification just to make it work |
| **mTLS PASS, HTTP 403** | Mesh/app authorization denied | Open service to all to fix permissions |
| **mTLS PASS, HTTP 503/gRPC UNAVAILABLE** | Unhealthy backend, routing/proxy/circuit breaker | Immediately blame PKI |
| **Proxy timeout** | Network path, overload, response queue, policy | Increase timeouts indefinitely |
| **Client certificate renewal fails** | CA/control plane outage, bootstrap/RBAC | Switch to plaintext outside change control |
| **Valid certificate, denied principal** | Identity lacks permission for method/service | Arbitrarily change certificates |

**Availability and security must be tested together.** A change that raises ALLOW rates by dropping mTLS may improve raw uptime metrics while breaking security requirements.

## 28. Measuring mTLS Coverage and Policy Enforcement

"mTLS enabled" in a config or dashboard is only **one signal**. Concluding true coverage requires defining the **expected traffic set**, observation scope, and percentage of connections actually encrypted/authenticated.

### Key measurement layers

| Layer | Observation needed |
|---|---|
| **Workload inventory** | Which Pods/VMs/services are in the mesh, identity, owner, and env |
| **Certificate inventory** | SPIFFE IDs/SANs, issuer, trust domain, expiry, rotation success |
| **Data plane connections** | TLS/mTLS mode, peer identities, handshake outcomes |
| **Policy distribution** | Which proxies hold the current policy/trust bundle |
| **Authorization** | Allowed/denied principals by service/method, reason |
| **Network** | Route/path, Pod IP/gateway/NAT, NetworkPolicy drops |
| **Application** | HTTP/gRPC status, tenant authorization, resource outcome |
| **Exceptions** | Out-of-mesh services, excluded ports, legacy HTTP exceptions |

### Designable KPIs

- **Expected-mTLS coverage:** percentage of **mTLS-required** flows with mTLS evidence at the right hop.
- **Unknown/unclassified rate:** ratio of traffic with undetermined peer identity or TLS mode.
- **Unauthenticated attempts:** count/sources of connections blocked for lacking certificates against baseline.
- **Unauthorized principal attempts:** requests with valid mTLS identities yet disallowed from calling the service.
- **Certificate health:** share of certs nearing expiry, failed renewals, CA/trust drift.
- **Policy convergence lag:** time until new configs reach data planes and take effect.
- **User-facing SLO:** business request success rate and latency after rotation/rollout.

### Measurement limitations

An out-of-mesh NIDS may see only **TCP/IP flows or TLS metadata**, unable to read service identities/SPIFFE SANs once TLS starts or inspect HTTP/gRPC payloads. Combine **proxy telemetry, CNI flow records, cert inventory, and app logs**; never conclude traffic does not exist just because a sensor cannot see plaintext.

## 29. Logging, Tracing, and Alerting Without Leaking Data

### Redacted event example

~~~text
timestamp=2026-11-28T13:30:00+07:00
environment=staging
cluster=shop-cluster-a
source_service=checkout
source_identity=spiffe://cluster.local/ns/shop/sa/checkout-sa
destination_service=inventory
destination_identity=spiffe://cluster.local/ns/catalog/sa/inventory-sa
transport_security=mutual_tls
tls_version=TLSv1.3
trust_domain=cluster.local
policy=allow-checkout-to-inventory
policy_decision=ALLOW
http_method=POST
rpc=/inventory.v1.InventoryService/GetItem
grpc_status=OK
trace_id=example-trace-001
client_private_key=[NOT_COLLECTED]
authorization_token=[REDACTED]
~~~

This is a **simulated log**, not fixed output from any mesh. Some proxies log only **peer principal** or TLS security level without automatically logging destination identity; applications/mesh exporters must be configured accordingly. Never add sensitive data to logs just for forensic detail.

### Events requiring alerts

| Signal | Why it matters |
|---|---|
| **Sudden spike in handshake failures** | CA/trust drift, cert expiry, policy migration, or client errors |
| **Unknown principal on sensitive service** | Unenrolled workload, proxy bypass, or attribution gap |
| **Plaintext traffic on mTLS-required listener** | Path violating mTLS policy |
| **Policy DENY from unusual service** | Lateral access attempt or misconfigured rollout |
| **Certificate nearing expiry / rotation failure** | Risk of widespread synchronized outage |
| **Unexpected issuer/trust bundle change** | Supply chain/CA governance risk |
| **New service account identity** | New workload may alter default permissions |
| **Unexpected port exclusions** | May create paths bypassing the data plane |
| **Policy version skew** | Some proxies may enforce inconsistent permissions |
| **L7 authz errors after mesh change** | Trust/route changes can affect identity propagation |

### Telemetry protection principles

- Never store **private keys, full certificate key material, bootstrap tokens, Authorization headers, or cookies**.
- Restrict principal lists and traces via **RBAC/retention**; identities can reveal internal architecture.
- Separate **policy decisions** from **transport handshake results** for accurate investigation.
- In tracing, **trace IDs are not identities** and can be client-supplied in some cases.
- Monitor **missing log data** as a coverage gap, rather than assuming "zero DENYs means safe."

## 30. Incident Triage Runbook for Workload-to-Workload mTLS

### Step 1 — Identify scope and trust boundary

1. Gather **time, source/destination workloads, namespace, cluster, ServiceAccount, Pod/VM, node/region, port**.
2. Determine if the client connected via **Pod IP, Service DNS, mesh gateway, external address**, or another path.
3. Check **error semantics**: DNS failure, TCP timeout/refused, TLS alert/handshake failure, policy DENY, HTTP/gRPC status.
4. Review **recent changes**: cert rotation, CA rollover, injection, deployments, mesh upgrades, trust domains, NetworkPolicy, routes/VPN.
5. Assign owners across **PKI, mesh control plane, app, and network** based on the failure point.

### Step 2 — Locate the failing layer

~~~text
Cross-workload RPC failed
             |
        DNS resolves?
         /        \
        No        Yes
        |          |
    DNS egress   TCP path reachable?
                 /           \
                No            Yes
                |              |
          Route/CNI/SG       TLS handshake passes?
                             /             \
                            No             Yes
                            |               |
                   CA/SAN/EKU/clock     Authz policy allows?
                   cert/mesh mode         /           \
                                        No            Yes
                                        |              |
                                    Principal/       App business
                                    policy           result/timeout
~~~

### Step 3 — Inspect certificates without leaking private keys

- Validity **`notBefore`/`notAfter`**, issuer, URI SAN, and trust domain.
- Does the client possess proper certificate material and does the server **actually request/verify client certs**?
- Do peer identities match the authorized ServiceAccount/cluster/trust domain?
- Does the data plane hold the **latest policy/trust bundle version**?
- Was any certificate issued with the wrong identity, unintended duplicates, or bulk expiry?

### Step 4 — Controlled containment

1. If an unauthorized principal appears, apply corresponding **deny-by-default AuthorizationPolicy/NetworkPolicy** under approved change control.
2. If certs are near expiry, restore **issuer/rotation** instead of disabling verification.
3. If a CA rollover is out of sync, fix trust bundles/issuance per a rollback-capable procedure—never add arbitrary CAs.
4. If sidecar injection/bypass is misconfigured, fix **admission/redirects/excluded ports** and verify the live path.
5. If a gateway propagates user identity insecurely, fix **token validation and header sanitization** before restoring routes.
6. If CA/private key compromise is suspected, execute **incident response, identity isolation, and key rotation**, preserving evidence per policy.

### Step 5 — Post-verification

Declare resolution complete only when all are simultaneously observed:

- **Authorized caller → right service**: mTLS PASS, identity match, service authZ ALLOW, correct business outcome.
- **Caller without cert/unenrolled**: cannot bypass using plaintext.
- **Caller with valid mTLS but no permission**: service authZ DENY.
- **Caller permitted method but lacking object/tenant rights**: app DENY.
- **Direct Pod IP/hostNetwork/legacy paths** create no unintended bypass.
- **Certificate rotation and trust** continue working after deploy/failover.
- **Telemetry and audits** sufficiently prove every layer was enforced.

## 31. Case Study 1: Switching PERMISSIVE to STRICT Disrupts a Service

**Hypothetical scenario:** Operations enabled the service mesh for most Pods in the **`catalog`** namespace. An older batch worker running on a VM connects directly to **`inventory:8080`** over VPN using cleartext HTTP. After enabling **PeerAuthentication STRICT** on `catalog`, the batch worker starts timing out or seeing connection errors while mesh-native Pods continue succeeding.

### Simulated timeline

~~~text
09:00  Mesh control plane healthy, inventory available.
09:05  Apply STRICT policy to namespace catalog.
09:06  Mesh-native checkout -> inventory: mTLS OK.
09:07  Legacy VM -> inventory: connection/handshake fails.
09:10  App dashboard: inventory health PASS, batch import FAIL.

Changes:
  PeerAuthentication: PERMISSIVE -> STRICT
  VM client: not onboarded to mesh identity
~~~

### Hypotheses to verify

1. The VM lacks an approved **client identity** to establish mesh mTLS.
2. Routes/VPN to inventory changed simultaneously, unrelated to policy.
3. The VM uses TLS but with the **wrong trust domain/client cert**.
4. The strict policy was scoped too broadly across a namespace with diverse callers.
5. A gateway forwards VM traffic without **originating mTLS** to the backend.

### Verification steps

- Check **peer identity and handshake errors** in the data plane, not just HTTP logs.
- Verify **policy scope, version/config convergence** on inventory proxies.
- Run an authorized test **from a staging test VM**, without altering production firewalls arbitrarily.
- Confirm mesh-native callers use proper mTLS and remain authorized.

### Remediation options

1. Prefer **onboarding the VM with an identity agent** or routing it through a gateway with explicit **client/peer authentication**.
2. If a transition period is required, use the **narrowest exception**, isolating port/workload with an owner, expiry, telemetry, and risk approval.
3. Never switch all sensitive workloads to PERMISSIVE just to rescue one batch job.
4. Re-verify **plaintext DENY** on non-exempt services, **mTLS ALLOW** for valid callers, and user-level authorization.

**Lesson:** mTLS migration must inventory callers and trust boundaries before switching to STRICT; a legacy connection losing service does not prove STRICT is wrong—it highlights a dependency not yet brought into the identity model.

## 32. Case Study 2: CA Rollover Prevents New Workloads from Handshaking

**Hypothetical scenario:** A mesh prepares to rotate its intermediate CA. A group of proxies/agents receives the new certificate chain yet fails to receive the updated **trust bundle** due to a config distribution error on one node. Existing Pods hold open sessions so the system looks mostly healthy; when autoscaling spins up new Pods, gRPC calls to some backends fail.

### Symptoms

~~~text
Region A:
  Existing proxy connections: mostly healthy
  New pod handshakes: failing for subset of destinations

Proxy certificate:
  SAN: spiffe://cluster.local/ns/catalog/sa/inventory-sa
  Issuer: intermediate-new
  Validity: within NotBefore/NotAfter

Some verifying peers:
  Trust bundle: old CA chain only

Observed:
  TLS trust/path validation errors
~~~

### Why port 8443 is not the root cause

TCP routes and firewalls pass packets; **certificate chain validation fails** during TLS before service policies process requests. Opening NACLs/SGs or disabling hostname/identity validation will not fix the root cause and introduces vulnerabilities.

### Remediation

1. Inspect issuer/chain/trust bundles from **authorized public certificate sources**, without downloading private keys.
2. Correlate exact **proxy config versions/secret distribution**, nodes/clusters, and rollover timestamps.
3. Restore the **trust-new-before-issue-new** sequence per approved CA rollover procedure.
4. Maintain recovery capacity for new Pods and verify automatic certificate renewals.
5. Never keep a suspected compromised CA merely to boost handshake success rates; if compromised, follow incident response.
6. Test across **new Pods, existing sessions, rolling restarts, and regional failover**, not only long-lived connections.

**Lesson:** Time-valid certificates are insufficient; peers must also trust the right **issuer/trust chain** and verify the exact **SPIFFE identity/trust domain**.

## 33. Case Study 3: Completely Valid mTLS Yet Lateral Access Occurs

**Hypothetical scenario:** Microservices in the **`shop`** namespace share the **`default`** ServiceAccount, giving them the same workload identity under mesh conventions. Inventory sets STRICT mTLS but lacks an AuthorizationPolicy restricting callers. A compromised test processor can invoke inventory methods impersonating checkout.

### Misleading result

~~~text
Caller:
  shop/test-processor
  ServiceAccount: default
  Mesh principal: cluster.local/ns/shop/sa/default

Target:
  catalog/inventory
  PeerAuthentication: STRICT
  AuthorizationPolicy: no restrictive policy on target

Transport:
  mTLS handshake succeeds

Business:
  potentially unintended API operation reached
~~~

### Where did the failure occur?

**mTLS is performing authentication properly**, but **the identity is too broad** and **authorization does not restrict methods/sources**. If inventory also trusts a client-supplied `tenant_id`, the flaw escalates to **object-level authorization**.

### Ordered remediation

1. Assign **dedicated ServiceAccounts** to checkout and test-processor; protect Pod creation/ServiceAccount assignment rights.
2. Require inventory to accept only the **`checkout-sa`** principal on approved routes/ports.
3. Use NetworkPolicy to block unapproved Pods from reaching inventory at L3/L4.
4. In the application, validate **user/token/tenant/resource** independently of mesh identity.
5. Verify **unapproved workloads with valid certificates** are **DENIED by AuthorizationPolicy**.
6. Test an authorized caller accessing an out-of-scope object to prove **app DENY**.

**Lesson:** mTLS does not enforce authorization on behalf of the application. Coarse identities (sharing one ServiceAccount across many services) degrade audit value and least-privilege policies.

## 34. Case Study 4: Trust-Domain Alias Widens Trust Scope Beyond Design

**Hypothetical scenario:** Clusters A and B share identical namespace and service account names. To unify quickly, the team configures a broad alias/federation mechanism, and policies in Cluster A match only the **`/ns/shop/sa/checkout-sa`** portion without distinguishing trust domain or issuer.

~~~text
Cluster A:
  spiffe://corp-a.test/ns/shop/sa/checkout-sa

Cluster B:
  spiffe://corp-b.test/ns/shop/sa/checkout-sa

Risky interpretation:
  treating both as "same checkout" without formal federation scope.
~~~

### Controls

- Bind **trust domain/issuer/cluster identity** strictly per the federation contract.
- Alias only specific required identities/groups; never trust an entire partner cluster by default.
- Define who can provision same-named ServiceAccounts and edit policies.
- Measure **verified principals** at the backend rather than inferring from Kubernetes namespace names.
- Drill **revoking partner cluster trust** if a CA or admin boundary is compromised.
- Verify NetworkPolicy/cloud gateways on each side; federation is only one layer.

**Lesson:** Altering trust domain config can affect the **entire set of trusted principals**, not merely one URL.

## 35. Safe Lab: Observing mTLS and Policies in an Authorized Environment

This lab aims to prove **mTLS peer identity and authorization** via low-impact tests in a **staging/isolated cluster**. Never disable TLS, remove sidecars, extract private keys, or alter production default mesh policies just to demonstrate.

### 35.1. Prepare the caller matrix

~~~text
Namespace: shop
  Checkout test Pod:
    ServiceAccount checkout-sa
    Intended call: inventory GetItem

Namespace: catalog
  Inventory test Pod:
    ServiceAccount inventory-sa
    Allowed caller: checkout-sa

Namespace: sandbox
  Unapproved test Pod:
    ServiceAccount sandbox-sa
    Intended outcome: DENY inventory

Policy target:
  Require mTLS
  Allow only approved workload identity
  Preserve application object-level auth
~~~

For real HTTP/gRPC services, use an **authorized read-only health/test method** and lab accounts/tokens. Never use real payment data or customer secrets.

### 35.2. Inspect Kubernetes resource state

~~~bash
# Select an authorized context; these commands only read API state.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n shop -o wide
kubectl get pods -n catalog -o wide
kubectl get serviceaccounts -n shop
kubectl get serviceaccounts -n catalog
kubectl get networkpolicies -n shop
kubectl get networkpolicies -n catalog
~~~

These commands show workloads/labels/SAs/network policies, yet **do not prove mTLS is active**. Never print ServiceAccount tokens or Kubernetes Secrets into reports.

### 35.3. Inspect Istio policies if supported by the cluster

~~~bash
# Use only on clusters with these Istio CRDs installed.
kubectl get peerauthentications.security.istio.io -A
kubectl get authorizationpolicies.security.istio.io -A

# Inspect target policies and verify principals/selectors.
kubectl get peerauthentications.security.istio.io -n catalog -o yaml
kubectl get authorizationpolicies.security.istio.io -n catalog -o yaml
~~~

**Absence of these CRDs does not mean the cluster lacks mTLS**: another mesh, application-native mTLS, or another mode may be used. Conversely, resource presence does not prove the data plane received and enforces the policy properly.

### 35.4. Inspect public X.509 certificates issued for the lab

If the service owner provides a **public certificate copy** and **public trust bundle** for the lab:

~~~bash
# No private key is used in this inspection.
openssl x509 -in workload-public.crt \
  -noout -subject -issuer -dates \
  -ext subjectAltName

# Verify chain against approved CA/intermediates.
openssl verify \
  -CAfile trust-bundle.pem \
  -untrusted intermediates.pem \
  workload-public.crt
~~~

**`openssl verify` PASS proves only one aspect of path validation per the flags used**, insufficient to conclude the workload completed **mTLS client/server authentication**, matched the **SPIFFE URI SAN**, received the right identity, or enforces L7 authorization. If a certificate contains a URI SAN, match the URI using an identity-aware mechanism rather than treating DNS-style **`-verify_hostname`** as a SPIFFE check.

**Use only files supplied for the lab; never run commands to read Secrets/private keys of real workloads.** If public certificates or intermediate chains are unavailable, record **NOT_TESTED** rather than hunting for credentials out of scope.

### 35.5. Verify from an authorized caller

If a test Pod is prepared and includes **`curl`**, call a read-only endpoint:

~~~bash
# Hostname and pod are examples; replace with authorized lab assets.
kubectl exec -n shop checkout-test -- \
  curl --connect-timeout 2 --max-time 5 \
  --silent --show-error \
  http://inventory.catalog.svc.cluster.local:8080/health
~~~

In a **sidecar mesh**, the HTTP URL from app to sidecar may be plaintext on the local hop while proxies use **mTLS over the network hop** to the backend. **A successful `curl` does not prove mesh mTLS succeeded** without checking proxy identity/transport telemetry along the path; inspect the actual data plane and route.

### 35.6. Authorized negative tests

From a **`sandbox-test` Pod** (if authorized to test), send a similar read-only request to inventory. Expectations:

- If sandbox lacks mesh identity on an mTLS-required path: **transport authentication fails** or network layers block it.
- If sandbox holds a valid mTLS identity yet **lacks authorization**: **policy DENY**.
- If the API requires user identity: **application denies** when permissions are absent, even if mTLS peer authenticated.

Exact error shapes (timeout, reset, 403, gRPC `PERMISSION_DENIED`, etc.) **depend on proxy, network path, and application**. Never treat a single HTTP status as the universal signature of every DENY type.

### 35.7. Result sheet

~~~text
Lab ID:                MESH-MTLS-001
Environment:           authorized staging / isolated lab
Cluster/trust domain:  [cluster and expected domain]
Source namespace/SA:   [verified]
Destination ns/SA:     [verified]
Source IP/route:       [observed]
Destination IP/port:   [observed]
Mesh data plane:       [sidecar/ambient/native/other]
Enforced policy:       [PeerAuthentication equivalent]
Client identity:       [expected and observed]
Server identity:       [expected and observed]
Certificate issuer:    [public metadata only]
Certificate validity:  [metadata; no secret]
Trust bundle version:  [approved version]
Transport outcome:     [mTLS PASS/FAIL/NOT_OBSERVED]
Authorization result:  [ALLOW/DENY/NOT_OBSERVED]
Business result:       [correct/denied/not tested]
Bypass path checked:   [PodIP/legacy/gateway/other]
Negative test:         [method and expected result]
Telemetry evidence:    [trace/proxy logs, redacted]
Verdict:               [PASS/FAIL/INCONCLUSIVE]
Owner/change record:   [responsible team/ticket]
~~~

**INCONCLUSIVE** is the accurate verdict if you only have manifests without knowing the enforcement point, lack handshake/peer identity telemetry, or have not verified the real route. Never claim "100% mTLS coverage" from a single service test.

## 36. Workload-to-Workload mTLS and Authorization Testing Matrix

The table below describes **objectives and expected outcomes**; these are not exploit commands or load tests. Execute in **lab/staging with service owners and stop conditions**. Cases disrupting CA, proxies, VPNs, or altering trust in production require separately approved changes/drills.

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **MTLS-01** | Checkout with valid identity calls authorized inventory | mTLS PASS, authZ ALLOW, API returns expected result |
| **MTLS-02** | Client without certificate hits mTLS-required listener | Transport DENY per policy |
| **MTLS-03** | Client presents certificate signed by untrusted CA | Handshake/peer validation FAIL |
| **MTLS-04** | Server certificate identity is not inventory | Client rejects identity mismatch |
| **MTLS-05** | Chain-valid certificate past `NotAfter` | Validation FAIL; expiry alert fires |
| **MTLS-06** | Certificate prior to `NotBefore` due to clock skew | Validation FAIL, clock/time remediated |
| **MTLS-07** | Valid issuer yet mismatched URI SAN | Identity validation FAIL |
| **MTLS-08** | Workload sends cert lacking proper client EKU/policy | TLS verification enforces key purpose |
| **MTLS-09** | In-mesh workload with unauthorized principal calls inventory | mTLS may PASS; authZ DENY |
| **MTLS-10** | Checkout allowed `GetItem` but not `DeleteItem` | L7 method policy/app DENY |
| **MTLS-11** | Checkout has method ALLOW yet requests another tenant's item | Object-level authorization DENY |
| **MTLS-12** | Namespace `catalog` switches to STRICT in staging | Valid callers succeed, plaintext clients rejected |
| **MTLS-13** | Unenrolled legacy workload | No plaintext fallback outside approved exceptions |
| **MTLS-14** | PeerAuthentications at same scope with different configs | Effective mode and precedence verified per product |
| **MTLS-15** | AuthorizationPolicy selects wrong labels/targetRefs | Policy gap detected and fixed |
| **MTLS-16** | Pod lacks sidecar injection/enrollment | No bypass path to sensitive backends |
| **MTLS-17** | Service port listed in excluded ports | Plaintext/unprotected path detected |
| **MTLS-18** | Client calls Pod IP directly instead of Service DNS | Does not bypass mesh authN/authZ |
| **MTLS-19** | `hostNetwork` or node-originated client | Node/host exception controlled, does not cross trust boundary |
| **MTLS-20** | App→sidecar local hop is plaintext | Threat model documents TLS termination points |
| **MTLS-21** | L4-only ambient model needing gRPC method authZ | Verified waypoint/app L7 enforcement present |
| **MTLS-22** | Client uses long-lived HTTP/2/gRPC streaming | Stable mTLS, appropriate deadlines/rotation/drain |
| **MTLS-23** | Opaque TCP database through mesh | Valid peer identity, DB auth/roles still enforced |
| **MTLS-24** | UDP or protocol outside mesh capabilities | Coverage gap identified and protected separately |
| **MTLS-25** | Sidecar/proxy restart in staging | No automatic plaintext downgrade; SLO recovers |
| **MTLS-26** | Proxy misses new policy/secret | Config version skew detected and remediated |
| **MTLS-27** | Temporary CA disruption in lab | Existing vs. new workloads assessed separately |
| **MTLS-28** | Cert renews before expiration | Rotation succeeds without out-of-SLO disruption |
| **MTLS-29** | CA rollover with dual trust bundle | Trust distribution/issuance sequenced properly |
| **MTLS-30** | Remove CA-old after all workloads migrate | No remaining handshake failures from CA-old |
| **MTLS-31** | Incident of suspected certificate private key leak | Identity isolation/rotation/audit executed, not just waiting for expiry |
| **MTLS-32** | Ingress Gateway receives user, calls backend | Backend sees gateway identity and separately verified user identity |
| **MTLS-33** | External API via egress gateway | Both mesh hop and external TLS/SAN/trust verified |
| **MTLS-34** | Multi-cluster shared trust domain | Identities not equated solely by identical namespace names |
| **MTLS-35** | Multi-domain federation | Only approved issuers/principals trusted |
| **MTLS-36** | VPN/transit route loss in hybrid setup | Classified as network outage without disabling mTLS |
| **MTLS-37** | IPv4/IPv6 in dual-stack cluster | No v6 path bypasses policy |
| **MTLS-38** | Untrusted namespace holds valid mesh certificate | Cannot use valid identity to call arbitrary services |
| **MTLS-39** | Shared ServiceAccount across workloads | Identity collision/sprawl detected and privileges separated |
| **MTLS-40** | Unauthorized Pod/namespace label change | Admission/RBAC protects membership and policy |
| **MTLS-41** | Mesh policy set to ALLOW yet CNI denies | Triage distinguishes network, handshake, and authZ |
| **MTLS-42** | HTTP 403/gRPC `PERMISSION_DENIED` after mTLS PASS | Dashboard accurately classifies authorization failure |
| **MTLS-43** | Telemetry missing on a traffic path | Coverage marked UNKNOWN, not declared encrypted |
| **MTLS-44** | Logs/traces contain dummy credentials | Keys/tokens redacted, principal metadata controlled |
| **MTLS-45** | Valid load test in staging within budget | TLS overhead, CPU, p95/p99, resource limits meet SLO |
| **MTLS-46** | Post-rollout policy canary in production | Positive and negative tests pass with defined rollback |

### Evaluation rules

- **PASS**: evidence from exact endpoints and data planes proves authentication, authorization, and business outcomes match expectations.
- **FAIL**: an unauthorized plaintext/bypass path is proved, an unauthorized caller is permitted, or an authorized caller is rejected against policy.
- **INCONCLUSIVE**: missing TLS identity telemetry, wrong observation point, undetermined trust domain/CA, lacking CNI coverage, or no permission to test the relevant path.
- **NOT_APPLICABLE**: architecture lacks that item (e.g., cluster does not use ambient or IPv6), with scope clearly noted.

**A failing negative test alone does not prove mTLS is blocking**: wrong DNS or a stopped service can also cause timeouts. Always confirm **the exact denial type and enforcement point**.

## 37. Common Misconceptions and Mistakes

| Misconception | Why it is wrong | Accurate understanding |
|---|---|---|
| "Internal networks don't need TLS" | Workloads can be compromised; cloud/VPN boundaries are complex | Authenticate/encrypt per threat model |
| "TLS and mTLS are the same" | Standard TLS may authenticate only the server | mTLS requires mutual authentication |
| "HTTPS at gateway means backend has mTLS" | TLS can terminate and forward plaintext | Verify every hop |
| "Valid cert chain means right service" | Exact SAN/URI identity and trust domain are also needed | Validate expected peer identity |
| "Common Name is always the SPIFFE identity" | X.509-SVID uses URI SAN | Verify exact SAN/identity |
| "SPIFFE ID is a Pod IP" | SPIFFE ID is decoupled from network addresses | Authenticate immutable role-based identity |
| "ServiceAccount name is cryptographic proof" | Issuance/attestation/handshake are required | Verify SVID and CA |
| "JWT-SVID itself is mTLS" | A JWT token is not a TLS client certificate | Distinguish credential mechanisms |
| "Having a sidecar makes all traffic mTLS" | Injection, exclusions, host paths, mesh modes affect coverage | Run inventory/route coverage tests |
| "STRICT allows only authorized services to call" | STRICT mandates mTLS, not authorization | Use AuthorizationPolicy/least privilege |
| "PERMISSIVE is definitely as safe as STRICT" | Can accept plaintext during transition | Onboard callers and migrate to STRICT properly |
| "Having AuthorizationPolicy means every path is protected" | Enforcement points can be bypassed | Test direct Pod IP, port/host paths |
| "Valid mTLS peer may read every tenant" | Service identity differs from user identity | Enforce object-level authorization |
| "Sharing one ServiceAccount for all Pods is convenient and safe" | Loses principal distinction and increases blast radius | Separate ServiceAccounts/rights |
| "Every proxy in the mesh has the new policy right upon YAML apply" | Config propagation can lag or fail | Monitor version convergence |
| "Trusting the new CA on one node suffices for rollover" | Peers still use old trust bundles | Distribute trust before issuance |
| "Short-lived certs solve revocation immediately" | Leaked certs stay valid until blocked or expired | Isolation/incident response |
| "A new cert automatically drops all old sessions" | TLS sessions/connection lifecycles differ from renewal | Check session lifetimes and draining |
| "Control plane failure stops the data plane instantly" | Cached configs/existing connections may continue | Separate existing/new/rotation behaviors |
| "If the control plane breaks, auto-enable plaintext" | Destroys security during availability incidents | Fail closed per policy |
| "TLS passthrough still lets proxies read every HTTP method" | L7 payload may stay encrypted inside app TLS | Check termination and parsing |
| "NetworkPolicy is unnecessary once mTLS exists" | mTLS does not stop all identified sources or DoS | Maintain L3/L4 segmentation |
| "VPN protects WAN so service authentication is unneeded" | VPN authenticates tunnels, not every workload | mTLS/service identity complements |
| "Trust domain = Kubernetes namespace" | Trust domain is an independent identity scope | Distinguish cluster, namespace, SA |
| "Same SA path in two clusters means same principal" | Issuer/trust domain/cluster boundaries still differ | Governed federation |
| "Gateway identity equals end user" | Gateway calls on behalf of users | Separate end-user tokens/context |
| "Mesh mTLS protects calls out to external Internet services" | External hops have different TLS/trust | Check egress boundaries |
| "mTLS also protects private keys inside app memory" | Compromised endpoints can use active keys | Runtime security and key protection |
| "gRPC 200 proves API permissions are right" | `grpc-status` and resource authorization are separate | Measure transport/status/business |
| "IDS sees no HTTP so there is no traffic" | TLS hides payloads prior to TLS termination | Use proxy/app telemetry |
| "All meshes share the same PeerAuthentication API" | CRDs, defaults, and modes differ | Follow product/version docs |
| "Expired certificates affect only new Pods" | New handshakes or renewals fail across many places | Track lifecycle and connection state |
| "Testing only the happy path is enough" | Plaintext and unauthorized peers may still pass | Run positive + negative tests |

## 38. Self-Check Questions

1. At which authentication step does server-authenticated TLS differ from mTLS?
2. Over which connection segment does mTLS protect confidentiality and integrity? Why must **TLS termination points** be explicitly stated?
3. How does certificate chain validation differ from matching **expected SAN/identity**?
4. What role does `CertificateVerify` play in certificate-based authentication?
5. What is a SPIFFE ID? How does it differ from a Pod IP and Kubernetes Service DNS?
6. Where does an X.509-SVID store the SPIFFE ID? Why not inspect only the Common Name?
7. How does a trust domain differ from a namespace? Why is the same namespace/SA path in two clusters not automatically the same identity?
8. What is workload attestation used for during certificate issuance?
9. Why is allowing a Pod to self-declare any identity in a CSR dangerous?
10. What different responsibilities do the mesh control plane and data plane have?
11. Where does a sidecar architecture place the mTLS termination point? Does the app process necessarily use TLS on the local hop?
12. How do ambient L4 proxies and L7 waypoints differ in the types of information/policies they can enforce?
13. What does Istio `STRICT` mTLS ensure, and what does it **not** automatically ensure?
14. Where is a client with valid mTLS blocked if it lacks permission to invoke `DeletePayment`?
15. Why does sharing the `default` ServiceAccount across multiple apps weaken identity policy precision?
16. What role do RBAC/admission play regarding ServiceAccount/label assignment and certificate issuance?
17. Why can an uninjected Pod become a security gap?
18. How would you verify port exclusions and direct Pod IP paths without impacting production?
19. Beyond `NotAfter`, what factors must certificate rotation monitor?
20. How should CA rollover coordinate trust bundle and issuance phases?
21. If a private key leaks, why can you not simply wait for a short-lived certificate to expire?
22. What can happen when the control plane stops responding while proxies hold cached configs?
23. How does an ingress gateway's identity differ from an end-user identity?
24. When a gateway terminates TLS and calls a backend, which hops must be verified?
25. Why does mesh mTLS not automatically provide trusted client certificates for external APIs?
26. Can an HTTP/gRPC policy work properly on opaque TCP or app-native TLS?
27. How do NetworkPolicy and mTLS combine to limit lateral movement?
28. Why can proxy metrics report an authenticated peer while a database remains vulnerable to unauthorized access?
29. When an mTLS handshake fails, how do you distinguish CA trust, URI SAN, expiry, routing, and authorization?
30. In the STRICT migration case study, how should the legacy VM be restored without opening plaintext across the whole namespace?
31. In the CA rollover case study, why did existing sessions stay healthy while new Pods failed?
32. In the shared ServiceAccount case study, which policies must be adjusted to stop lateral access?
33. Which trust-domain federation assumptions can break a principal policy?
34. Why does a timeout from an unauthorized Pod not prove NetworkPolicy or mTLS DENY worked properly?
35. Which telemetry fields are needed to prove **exact client identity, exact server identity, valid mTLS, and matching AuthorizationPolicy**?
36. List at least four traffic types to test for discovering mesh bypass paths.
37. How would you handle a CA/control plane failure during a rollout while preserving security policy?
38. Design a test matrix for **checkout → inventory ALLOW**, **sandbox → inventory DENY**, and **checkout → tenant B object DENY**.

## 39. Key Takeaways

**Workload-to-workload mTLS** is a TLS mechanism that authenticates **both sides** and encrypts data on properly deployed connection segments. In a service mesh, identities are typically managed via **PKI, X.509/SPIFFE/SVID, trust domains, issuance, and rotation**, and enforced by **data plane proxies/agents** configured by the **control plane**. A valid certificate holds value only when **chain, validity period, SAN/identity, trust domain, and private key possession** are properly verified.

**Peer authentication is not authorization.** **STRICT** mode rejects non-mTLS clients without limiting other workloads holding valid certificates. Combine **L3/L4 NetworkPolicy/firewall segmentation, mesh AuthorizationPolicy by principal/service/method, application-level user/tenant/object authorization, and RBAC/admission protecting identity**. Watch for **uninjected sidecars, excluded ports, direct Pod IPs, hostNetwork, ingress/egress gateways, legacy VMs, multi-cluster setups, IPv6, and proxy TLS termination**.

To operate safely, define **the set of workloads requiring mTLS, where TLS starts/ends per hop, policies at the right data plane, certificate inventories, and trust bundles**, alongside **rotation/CA rollover, resilience during control plane outages, and redacted telemetry**. Acceptance requires **positive/negative tests**: authorized callers succeed, callers lacking certificates fail authentication, callers with certificates yet lacking permissions are blocked, and object/tenant permissions remain verified by the application. **Never claim complete protection merely because mTLS is enabled in config; require evidence on real paths as well as potential bypass paths.**
