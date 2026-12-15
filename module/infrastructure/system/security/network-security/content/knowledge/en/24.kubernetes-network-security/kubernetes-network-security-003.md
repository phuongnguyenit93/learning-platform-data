# Ingress Controller and Trust Boundaries: Protecting Kubernetes Entry Points

## 1. Why Is the Ingress Controller a Critical Trust Boundary?

In Kubernetes, many applications run in Pods with internal IP addresses and are accessed via **Services**. When exposing HTTP/HTTPS applications to users outside the cluster, systems commonly use an **Ingress controller** or an equivalent gateway as the entry point that receives, processes, and routes traffic. This is where a request crosses from a **low-trust zone** (the Internet, partner networks, or user networks) into a **zone hosting workloads and data**.

A common example:

~~~text
Internet client
  -> CDN / WAF (if present)
  -> Public cloud load balancer
  -> Ingress controller
  -> Kubernetes Service
  -> Application Pod
  -> Database / internal services
~~~

**An Ingress controller does not automatically make an application secure.** It can select backends by hostname/path, terminate TLS, and enforce certain policies, yet **identity authentication, business authorization, NetworkPolicy, firewalls, DNS, secret protection, and egress control** remain separate responsibilities. If headers are improperly trusted, Ingress can pass a spoofed IP address to the application. If permissions to configure Ingress are overly broad, one tenant can affect another tenant's entry routes. If traffic from the controller to the backend travels over HTTP, HTTPS in the browser **does not prove** traffic is encrypted all the way to the Pod.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **Ingress resource**, **IngressClass**, **Ingress controller**, **Service**, **EndpointSlice**, and **cloud load balancer**.
2. Diagram **trust boundaries** from users to Pods and pinpoint where data and identity must be verified.
3. Analyze TLS termination, TLS passthrough, re-encryption, SNI, `Host`, and digital certificates at each hop.
4. Identify the risks of trusting `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Forwarded`, or CDN-specific headers.
5. Design **NetworkPolicy**, cloud firewalls, trusted client IP handling, and protections against paths bypassing Ingress.
6. Apply least-privilege permissions for creating/editing Ingresses, annotations, TLS Secrets, IngressClasses, and controller components.
7. Compare the Ingress API and **Gateway API**, particularly in multi-team / multi-tenant environments.
8. Build positive/negative test suites, inspect logs, and investigate routing, TLS, WAF, or policy failures.

This topic belongs to the **Kubernetes Network Security** chapter in module **SECURITY_NETWORK_SECURITY**: spanning segmentation, firewalls, VPN, IDS/IPS, DNS, connection authentication, TLS channel protection, container networking, and cloud infrastructure.

> **Safety scope:** Examples use `*.lab.example.test`, documentation IPs like `192.0.2.10` and `198.51.100.24`, and lab namespaces. Only observe or send authorized requests to environments you manage. Illustrative YAML can **alter live traffic** if applied; never run `kubectl apply`, modify load balancers, open firewalls, or test bypass attacks on production clusters outside formal change control.

## 2. How Does the Ingress API Differ from the Ingress Controller?

Kubernetes provides an API resource named **Ingress**, but **an Ingress object does not process packets on its own**. An **Ingress controller** component watches the resources it manages and configures a data plane (reverse proxy, cloud gateway, load balancer, or appropriate system) to execute routing.

| Concept | Role | Do Not Confuse With |
|---|---|---|
| **Ingress** (`networking.k8s.io/v1`) | Declares HTTP/HTTPS rules from host/path to backend Services | A firewall, WAF, or running proxy |
| **IngressClass** | Specifies the controller class and related config per provider mechanism | Automatic tenant isolation |
| **Ingress controller** | Watches the API and reconciles the data plane handling traffic | Kubernetes API server or backend application |
| **Ingress data plane** | The proxy/gateway/LB that actually accepts and forwards requests | Always an Nginx Pod; some providers integrate cloud LBs |
| **Service** | Provides a stable address/path to backend Pods via selector/Endpoints | NetworkPolicy or authentication |
| **EndpointSlice** | Endpoint metadata routed to by a Service | An access control list of permitted users |
| **LoadBalancer Service** | Integrates an LB mechanism with external/internal entry points per controller/cloud | Automatically public in every cluster |
| **NetworkPolicy** | L3/L4 allow rules supported and enforced by the network plugin | HTTP method/path authorization |
| **Gateway API** | API with clearer role/scope separation for routes and gateways in many scenarios | A single specific implementation |

### 2.1. Two Separate Planes Requiring Protection

**Control plane**: users/CI or controllers create and update Kubernetes resources; the controller watches the API, detects changes, and configures the proxy/LB. **Data plane**: live requests travel from clients to the gateway, Service, and Pod.

~~~mermaid
flowchart TD
    DEV["Platform admin / App team / CI"] -->|"Kubernetes API + RBAC"| API["Kubernetes API server"]
    API -->|"Watch Ingress, Service, EndpointSlice, Secret"| CTRL["Ingress controller reconciliation"]
    CTRL -->|"Configure/reconcile"| PROXY["Ingress data plane"]
    USER["Client request"] --> LB["External or internal LB"]
    LB --> PROXY
    PROXY --> SVC["Service / dataplane routing"]
    SVC --> POD["Application Pod"]
~~~

Someone permitted to **edit Ingresses or annotations** can alter how the data plane processes traffic without ever accessing the proxy directly. Conversely, a proxy itself may be properly hardened yet still become insecure if the controller accepts untrusted configs or the controller's service account holds overly broad API permissions.

### 2.2. Ingress Is Not a Universal Protocol API

Standard Kubernetes Ingress primarily describes **HTTP/HTTPS routing** by host/path. Arbitrary TCP/UDP forwarding, TLS passthrough, raw SNI routing, or advanced L7 features **are not always part of the standard Ingress API**; many controllers expose them via custom configuration, CRDs, or Gateway API.

Do not copy one controller's annotations to another controller and assume semantics and security stay identical. **IngressClass only binds the resource to the chosen controller**, while policies, TLS, and network exposure depend on the implementation and environment.

## 3. Request Path and Six Boundaries to Inspect

~~~mermaid
flowchart LR
    U["Internet client"] --> CD["CDN / WAF"]
    CD --> LB["Cloud LB"]
    LB --> ING["Ingress controller"]
    ING --> SVC["Kubernetes Service"]
    SVC --> API["API Pod"]
    API --> DB["Data service"]
~~~

At every arrow, ask: **Who is allowed to send requests across this boundary? Does the receiver authenticate the sender's identity? Is the data encrypted? Which component is trusted to supply client IP, hostname, and scheme information?**

| Boundary | Source → Destination | Typical Risks | Controls |
|---|---|---|---|
| **TB-1** | Internet → CDN/WAF or public LB | DDoS, malicious requests, spoofed hostname | Edge policy, WAF, DDoS mitigation, TLS, rate limiting |
| **TB-2** | CDN → cloud LB/Ingress | CDN bypass, spoofed client IP headers | Origin allowlist/authentication, managed CIDRs, XFF normalization |
| **TB-3** | LB → Ingress proxy | Source IP SNATed, wrong TLS endpoint, direct node access | LB policy, firewalls, Service type, PROXY protocol trust |
| **TB-4** | Ingress → Service/Pod | Plaintext HTTP, cross-tenant misrouting, unintended Pod | Upstream TLS where needed, service routing, NetworkPolicy, backend identity |
| **TB-5** | App Pod → DATA/internal service | Lateral movement, overly broad egress | Default-deny with allowlist, mTLS, DB auth, least privilege |
| **TB-6** | Kubernetes API → controller config | Malicious route configs, annotation injection, TLS Secret leakage | RBAC, admission, class/namespace isolation, audit, controller hardening |

**There is no single fixed trust order across all clusters.** A deployment might omit a CDN, use an internal LB, include service mesh sidecars, or rely on a controller managing a cloud gateway outside the cluster. During threat modeling, **replace the sample diagram with the real path** and locate every TLS termination, packet inspection, and policy point.

### 3.1. Network Endpoint of a Request Is Not Its Business Trust Boundary

An API Pod inside a private subnet/Pod CIDR can still process requests sent by Internet users via Ingress. "The Pod has no public IP" does not mean "the app is not Internet-facing." Conversely, an internal LB connected via VPN/peering may still be reachable by many partner networks per routes and policies.

That is why you must verify **reachability** (whether a path exists), **authentication** (who is calling), **authorization** (what they may do), and **confidentiality/integrity** (how content is protected).

## 4. Roles of DNS, SNI, Host, Path, and Service Selection

### 4.1. One URL Passes Through Multiple Selection Steps

Suppose a browser requests:

~~~text
https://api.lab.example.test/v1/orders
~~~

Multiple components may evaluate it:

1. **DNS** resolves the hostname to an LB/CDN address; a CNAME to an edge does not change the HTTPS identity the client expects.
2. **TLS SNI** helps the first TLS endpoint select the configuration/certificate for `api.lab.example.test` when sent.
3. **Certificate SAN** is checked by the client against the expected hostname, along with chain, validity, and proof of key possession.
4. **HTTP `Host` or HTTP/2 `:authority`** carries the authority identity for proxy virtual-host selection.
5. **Path `/v1/orders`** is matched according to the controller/API rule types and precedence.
6. **Backend Service** is targeted by Ingress, after which the dataplane selects an eligible endpoint/Pod.
7. **Application** authenticates the user, checks order permissions, and writes audit logs.

~~~mermaid
flowchart TD
    URL["https://api.lab.example.test/v1/orders"] --> DNS["DNS selects address"]
    DNS --> TLS["TLS SNI and certificate validation"]
    TLS --> HOST["HTTP Host / :authority"]
    HOST --> PATH["Ingress host + path rules"]
    PATH --> SVC["Service port / backend mapping"]
    SVC --> POD["EndpointSlice → Pod"]
    POD --> AUTH["Application authentication + authorization"]
~~~

### 4.2. Host/Path Misconfigurations Create Broken Boundaries

| Situation | Risk |
|---|---|
| Rule omits `host` or uses an overly broad wildcard | Routes unintended hostnames to the application |
| Default backend serves sensitive content | Unknown hostnames expose protected content |
| Unverified `ImplementationSpecific` path | Match/regex behavior differs from expectation |
| Uncontrolled controller URL path rewrite | Bypasses middleware or routes differently from API policy |
| Untrusted `X-Forwarded-Host` header | Corrupts absolute links, redirects, and password reset URLs |
| CDN and Ingress normalize URLs differently | WAF inspects one path while backend processes another |
| Two Ingresses share host/path on one controller | Conflicts or implementation-dependent precedence |

In the `networking.k8s.io/v1` Ingress API, `pathType: Exact`, `Prefix`, and `ImplementationSpecific` have distinct semantics. `Prefix` matches **by path elements** as defined in the spec and must not be treated as an arbitrary regex. Rewrite/regex annotations and merge precedence across multiple Ingresses are **controller-specific** and must be tested per version.

### 4.3. Unknown Hosts Need Explicit Policy

A well-configured edge defines behavior when clients request a hostname **not in the allowlist**—for example returning `404`/`421` or a safe policy response rather than routing into a default app hosting an admin portal. Ingress `defaultBackend` is a fallback routing mechanism depending on configuration; **it is not a deny rule by itself**.

Every public route needs an owner, environment, hostname, backend, TLS/certificate, authentication policy, and review. Never use a name like `internal-api` to excuse a hostname that a public LB actually exposes to the Internet.

## 5. TLS Termination and the Truth About "End-to-End HTTPS"

TLS authenticates endpoint identity and protects payload **between the endpoints of each individual TLS connection**. In an Ingress architecture, TLS termination may happen at a CDN, cloud LB, Ingress proxy, service mesh, or the application itself. Understand the common models:

| Model | Communication Path | What to Check |
|---|---|---|
| **TLS termination at Ingress** | Client ↔ HTTPS Ingress; Ingress → Pod may be HTTP | Valid frontend TLS does not protect the upstream hop |
| **TLS termination at CDN/LB** | Client ↔ CDN/LB; LB → Ingress/Pod is a separate connection | Next segment must be protected and authenticated per threat model |
| **TLS re-encryption** | Client ↔ TLS edge; Ingress ↔ HTTPS backend | Ingress must verify CA, SAN/hostname, and backend certificate |
| **TLS passthrough** | Proxy forwards TLS stream without decrypting application payload at that hop | Host/path HTTP routing and L7 WAF at the proxy may not work |
| **Upstream mTLS** | Proxy and backend mutually authenticate via PKI/workload identity | Client cert, trust store, cert rotation, independent authorization |

~~~mermaid
flowchart LR
    C["Browser"] <-->|"TLS #1"| EDGE["Edge / CDN"]
    EDGE <-->|"TLS #2 or HTTP"| IG["Ingress"]
    IG <-->|"TLS #3 / mTLS or HTTP"| APP["Application Pod"]
    APP <-->|"TLS #4 if policy requires"| DATA["Internal data service"]
~~~

**Each numbered TLS represents a separate channel.** If the CDN terminates TLS #1, the CDN sees plaintext HTTP before initiating TLS #2. If Ingress terminates TLS #2, Ingress sees plaintext before forwarding. Never label a system unconditionally "end-to-end encrypted" when termination points read plaintext in the middle.

### 5.1. Frontend Certificates and SAN

A client requesting `https://api.lab.example.test` must verify the certificate of **the TLS endpoint it connects to** for that hostname, including a matching **Subject Alternative Name (SAN)**, trust chain, validity window, and proof of private-key possession in the TLS handshake.

`tls.secretName` in an Ingress typically references a Kubernetes Secret of type `kubernetes.io/tls` **in the same namespace as the Ingress**. Even a properly typed Secret with a mismatched SAN or wrong SNI selection by the controller will cause handshake/certificate verification failures.

Common failures:

- Expired TLS Secret or missing intermediate chain.
- Certificate SAN does not match `rules.host` or the hostname requested by the browser.
- SNI falls back to the controller's default certificate.
- CDN and Ingress hold different certificates across two TLS hops.
- Automated renewal updates the Secret, yet the proxy fails to reload as expected.
- Credentials/private keys get logged, exported, or exposed to other workloads via overly broad RBAC.

### 5.2. Backend TLS Is Not Fully Defined by the Ingress API Alone

The standard Ingress object defines HTTP routing and incoming TLS, **not that the backend protocol will be HTTPS** simply because `spec.tls` is present. For many controllers, connections to backend Services default to **plaintext HTTP**; enabling HTTPS to the origin often requires controller-specific configuration/annotations and trusted certificates.

Even naming a Service port `https` **does not mean** the controller validates the upstream certificate. Inspect **live connections, upstream TLS settings, CA trust, SNI, and hostname validation**. If a proxy enables an option to skip upstream cert verification, "encrypting without peer authentication" weakens protection against MITM attacks.

### 5.3. Tradeoffs of TLS Passthrough

TLS passthrough forwards the encrypted stream to the backend without the Ingress proxy decrypting the application payload at that hop. Consequently, the intermediary proxy may inspect SNI or visible handshake metadata, but **cannot apply HTTP method/path/header/body rules as it could after terminating TLS**.

Passthrough is typically **controller-specific**, not an automatic effect of setting `tls` on an Ingress. If WAF, an authentication gateway, or URL-path rate limiting is required, determine **which component is permitted to observe plaintext and enforce policy**.

## 6. Trusted Client IP: X-Forwarded-For Is Not Proof by Itself

Behind multiple proxies, a Pod typically sees the Ingress proxy as its socket peer rather than the external client. Common HTTP forwarding headers include:

~~~http
X-Forwarded-For: 198.51.100.24, 203.0.113.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.lab.example.test
X-Real-IP: 198.51.100.24
~~~

**Primary risk:** clients can send any of those headers themselves. If Ingress or the application reads the leftmost entry of `X-Forwarded-For` for allowlists, rate limits, or admin privileges, an attacker can **forge any IP**. Header names carry no cryptographic signature and do not prove a trusted proxy wrote the value.

### 6.1. Chain of Trust Model

~~~text
Client socket peer at Internet edge: 198.51.100.24
Client self-supplies X-Forwarded-For: 10.9.9.9  (untrusted)

Trusted CDN edge:
  Strips or overwrites client-supplied XFF
  XFF after edge: 198.51.100.24

Trusted LB:
  Appends CDN socket peer 203.0.113.10
  XFF after LB: 198.51.100.24, 203.0.113.10

Ingress:
  Actual socket peer: LB internal IP
  XFF: must validate hop chain against topology

Application:
  Uses client IP computed by trusted ingress per policy;
  does not naively parse XFF from unverified sources.
~~~

A standard algorithm **starts from the real socket peer**, consults XFF only when the immediate peer is in the trusted-proxies list, and walks **right to left** through trusted hops to find **the nearest address outside the trust boundary**. Still, correctness relies on **the contract each proxy implements** (overwrite vs. append, canonical header, IPv6 and duplicate header handling). Never hand-roll a naive parser for production.

### 6.2. Other Headers That Also Introduce Risk

| Header / Mechanism | Purpose | Risk If Trusted from Wrong Source |
|---|---|---|
| `X-Forwarded-For` | Passes chain of IP hops | IP spoofing, skewing rate limits, audits, geo/IP allowlists |
| `X-Real-IP` | Single client IP by proxy convention | Address spoofing if not set by trusted proxy |
| `X-Forwarded-Proto` | External scheme `http`/`https` | Misleads redirect, cookie, and URL security logic |
| `X-Forwarded-Host` | Public hostname requested by client | Host poisoning, corrupted password reset/redirect links |
| `Forwarded` (RFC 7239) | Standardized `for`, `by`, `proto`, `host` | Same spoofing risk if accepted from untrusted clients |
| Provider CDN headers | Client IP/geo/identity supplied by CDN | Can be forged by clients if origin allows direct paths |
| PROXY protocol | Carries transport peer metadata outside HTTP headers | Metadata spoofing if listener accepts untrusted sources |

**PROXY protocol has no built-in authentication**; sender and receiver must be configured consistently and accept metadata only from trusted LBs/sources. A public listener accepting PROXY preambles from anywhere cannot trust the claimed client IP.

### 6.3. Rules at the Internet-Facing Edge

1. **Never trust forwarding headers from unverified clients**; strip/overwrite them at the outermost edge.
2. With a CDN in front, trust only verified CDN egress IPs updated per provider notices; block origin bypass.
3. Forward a single **canonical normalized client IP** with clear provenance instead of recalculating differently at every tier.
4. Bound XFF length/element count and handle IPv4/IPv6 and duplicate headers using trusted libraries.
5. Log **socket peer, verified client IP, ingress ID, and request ID** separately; label raw headers as untrusted.
6. Never use IP as the sole business authorization factor; NAT/VPN/mobile IPs do not uniquely identify users.

### 6.4. `externalTrafficPolicy: Local` and Source Addresses

A Kubernetes `LoadBalancer` or `NodePort` Service can use `externalTrafficPolicy: Local` to **help preserve client source IPs on certain network paths**, depending on cloud/CNI/LB/host path behavior. However, this option alters traffic distribution, health checks, endpoint locality, and availability.

**Do not enable `Local` solely to fix XFF logs** without evaluating topology, traffic imbalance, nodes lacking local endpoints, and failover. Measure the **actual socket source IP** at Ingress and provider NAT behavior rather than inferring from one YAML field.

## 7. Public LB, Internal LB, and Paths Bypassing Ingress

An IngressClass named `internal` **does not guarantee the LB is private**. Whether an LB is Internet-facing or internal depends on **controller configuration, cloud provider settings, subnet annotations, and actual public/private IPs, routes, and firewalls**.

### 7.1. Classify Exposure Using Evidence

| Design | Questions to Verify |
|---|---|
| **Internet-facing Ingress** | Does the LB have a public/external address? Which ports are open? Where are WAF/rate limit/TLS? |
| **Internal Ingress** | Is the LB truly on a private address? Which VPN/peering/on-prem networks have routes to it? |
| **Multiple ingress controllers** | Which IngressClass is selected? Could another controller handle the same host? |
| **Ingress behind CDN** | Does the origin allow only the CDN or authenticated sources, or is a direct path open? |
| **Standalone LoadBalancer Service outside Ingress** | Does it create a public path bypassing Ingress and WAF? |
| **NodePort/hostPort/hostNetwork** | Is a node listener exposed externally by cloud firewalls? |
| **Admin/metrics endpoints** | Are they public or mounted on the same host as external apps? |

### 7.2. Direct-to-Origin Bypass

~~~mermaid
flowchart LR
    USER["Internet client"] --> CDN["CDN / WAF"]
    CDN --> ORIGIN["Origin LB / Ingress"]
    ORIGIN --> API["API Pod"]
    USER -. "Direct path if origin is open" .-> ORIGIN
~~~

If the CDN enforces WAF rules and normalizes XFF while the origin still accepts all Internet sources, clients knowing the public address/host can hit the origin directly and skip the CDN. This undermines **request filtering, rate limiting, bot protection, and IP provenance**.

Defenses: firewalls/security groups/CIDR allowlists or **origin authentication/mTLS** where supported; never rely on DNS alone, as DNS is not a security boundary. Pair authorized lab direct-to-origin tests with checks of **effective cloud LB addresses, routes, and ACLs**.

### 7.3. Other Public Paths Matter Just as Much

Even when an app has only one approved public Ingress, a new `Service type: LoadBalancer` or a `hostPort` on a node with a public IP can open **an alternate entry path**. Audits must cover **all Services, NodePorts, `hostNetwork` Pods, ingress controllers, and cloud security groups**, not only Ingress resources.

**Do not treat `ClusterIP` as a firewall.** Pods in other namespaces can call a ClusterIP if routes and network policies permit. An internal Service can also back a public Ingress without holding its own public IP.

## 8. Sample Ingress Manifest: Understanding What YAML Declares

A standard HTTP/HTTPS Ingress resource can be defined as:

~~~yaml
# ILLUSTRATIVE: do not apply to production clusters.
# Service api-svc and Secret api-tls must exist in namespace team-app.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: api-public
  namespace: team-app
  labels:
    app.kubernetes.io/part-of: orders
spec:
  ingressClassName: public-edge
  tls:
    - hosts:
        - api.lab.example.test
      secretName: api-tls
  rules:
    - host: api.lab.example.test
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: api-svc
                port:
                  number: 8080
~~~

### 8.1. Meaning of Each Field

| Field | What It Asserts | What It Does Not Assert |
|---|---|---|
| `ingressClassName: public-edge` | Binds resource to an IngressClass per controller mechanism | That a public LB is active or WAF is enabled |
| `tls.hosts` / `secretName` | Requests controller to serve TLS per capabilities | Valid certificate, auto-renewal, or consistent frontend TLS across all nodes |
| `rules.host` | Matches HTTP hostname per controller and Ingress API | That the client is authenticated or authorized |
| `path: /v1`, `pathType: Prefix` | Path-prefix routing | WAF/authorization across all API paths |
| `backend.service.name` | Targets a Service in the same namespace per standard Ingress API | Healthy backend Pods or active NetworkPolicy |
| `port.number: 8080` | Backend Service port targeted by the controller | That Ingress→backend uses HTTPS or mTLS |

`api-tls` and `api-svc` must be provisioned in **namespace `team-app`** for this Ingress resource. This snippet does not create the Secret, Service, or controller; it cannot function alone without them. For controllers using custom annotations, the security posture depends on the **controller version and configuration**, not just these standard API fields.

### 8.2. A Backend Service with Private IPs

~~~yaml
# ILLUSTRATIVE: Internal Service targeting app=api Pods.
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: team-app
spec:
  type: ClusterIP
  selector:
    app: api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
~~~

A `ClusterIP` Service does not authenticate callers or encrypt traffic. For sensitive APIs, enforce **network segmentation and application authentication/authorization**. An Ingress for `api.lab.example.test` can deliver Internet requests into this Pod even though neither the Service nor the Pod holds a public IP.

### 8.3. Minimum Checklist for an Ingress Manifest

Before deploying, ask:

1. Does this hostname have an owner and approval to be Internet-facing?
2. Does IngressClass `public-edge` map to the intended controller and LB?
3. Does the TLS Secret have a matching SAN, complete chain, protected private key, and rotation schedule?
4. Is there a safe default backend for unmatched hosts, and are there unintended paths?
5. Is Ingress-to-backend HTTP or HTTPS? If policy requires TLS, who validates the upstream certificate?
6. Do Service endpoints have matching Pod labels, healthy backends, and the right `targetPort`?
7. Does NetworkPolicy permit ingress→app on the exact port while denying unauthorized Pods?
8. Does the API enforce independent authn/authz, rate limits, and structured logging?

## 9. NetworkPolicy: Restricting Ingress Controller Access to Specific Backends

**Kubernetes NetworkPolicy** sets L3/L4 restrictions on Pod traffic **when actually supported and enforced by the network plugin**. It does not mean containers in the same Kubernetes namespace are isolated from one another by default. A backend Pod can be reached directly via Pod IP or ClusterIP from another Pod if no appropriate policy exists.

### 9.1. First Step: Default-Deny for the Application Namespace

~~~yaml
# Lab example: alters network policy if applied.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-by-default
  namespace: team-app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

This policy isolates Pods in namespace `team-app` in both directions **within the CNI's NetworkPolicy enforcement scope**. It contains no allow rules. If applied directly, **DNS, monitoring, ingress, and dependency connections can break**; pair it with proper allow rules and a canary rollout.

### 9.2. Allow Only the Ingress Controller to API TCP/8080

~~~yaml
# Lab: namespace and controller Pod selectors are illustrative.
# Verify real labels and traffic sources after NAT/hostNetwork.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-from-ingress
  namespace: team-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-controller
      ports:
        - protocol: TCP
          port: 8080
~~~

**Two selectors inside the same `from` list item mean both namespace and Pod conditions must match simultaneously.** Splitting `namespaceSelector` and `podSelector` into two separate list items gives **OR** semantics, which can broaden allowed sources substantially.

| Syntax | Meaning |
|---|---|
| One `from` item containing `namespaceSelector` **and** `podSelector` | Only Pods with matching labels inside selected namespaces |
| Two `from` items, one with `namespaceSelector`, one with `podSelector` | Allows a set of namespaces **or** a set of Pods per corresponding semantics |
| Only `podSelector` | Selected Pods in the same namespace as the policy |
| Only `namespaceSelector` | Pods in any namespace matching the selector, unrestricted by Pod label |

**Verify your plugin:** some Ingress controllers run with `hostNetwork`, use node-local proxies, or rely on cloud LB data planes; the source IP/identity seen by the CNI at the backend may not correspond directly to the controller's Pod labels. The example above applies only when **the controller Pod → API Pod path is actually identified and enforced by the CNI via selectors**.

### 9.3. Egress from Controller and API Must Also Be Considered

If the namespace hosting the Ingress controller is egress-isolated, a policy must permit **controller → backend**. If the app is egress-isolated, policies must permit **API → DB**, DNS, identity services, and necessary destinations. A flow between two Pods isolated in both directions requires **source egress allow and destination ingress allow**. Furthermore, cloud/host policies may still block traffic.

**Standard Kubernetes NetworkPolicy allow rules are additive**; creating multiple policies selecting the same Pod does not create a "high-priority deny overriding an allow" as in traditional firewall ACLs. For L7, FQDN, host endpoints, and global tiers, many CNIs provide custom CRDs; do not assume they are portable APIs.

### 9.4. Do Not Equate NetworkPolicy with Cryptographic Identity

A Pod labeled `app: ingress-controller` is not a cryptographic identity. If a tenant can alter Pod labels or create Pods with matching labels in a trusted namespace, evaluate the risk of **label spoofing** against policies. Use **RBAC, admission, namespace ownership, service account identity, TLS/mTLS, and backend authorization** to mitigate this risk.

## 10. Where Do WAF, Authentication, and Authorization Belong?

An Ingress controller may support authentication, request size limits, IP filtering, or WAF via extensions/controller settings. However, these features **do not appear automatically** just by creating an Ingress resource.

### 10.1. Separation of Responsibilities

| Enforcement Point | Typical Role | Cannot Replace |
|---|---|---|
| **CDN/WAF** | DDoS mitigation, bot/challenge handling, edge rules | Deep business authentication/authorization |
| **Ingress controller** | TLS, host/path routing, header normalization, request limits, optional auth gateway | API RBAC, per-record authorization |
| **API gateway / policy proxy** | Token verification, quotas, API version/schema controls per design | Backend business logic checking data permissions |
| **Service mesh** | Workload mTLS, inter-service policies per capability | HTTP object-level authorization unless configured |
| **Application** | Session/token auth, user/role, action/resource permissions, CSRF | Firewalls or cloud network security |
| **Kubernetes NetworkPolicy** | Pod L3/L4 segmentation | User authentication, HTTP payload inspection |

Example: a `GET /orders/1234` request carries a valid token, passes the WAF, and traverses the right Ingress, yet the user does not own order `1234`. **The application must deny it**; TLS and NetworkPolicy do not prove a user is authorized to read that record.

### 10.2. Forward Authentication and Identity Headers

Some architectures configure Ingress to call an identity service before forwarding, then inject user info into headers like `X-Authenticated-User`. This is a **particularly sensitive contract**:

- The edge must **strip client-supplied identity headers** before inserting verified values.
- The backend must trust those headers only from a trusted ingress/mTLS peer; direct Pod/Service bypasses must be impossible.
- The auth service must **fail closed** per policy when unavailable rather than "skipping auth to preserve uptime."
- Tokens/sessions must be fully validated: issuer, audience, signature, expiry, and scopes per token type.
- Never log bearer tokens, cookies, or unmasked session data.

**A header `X-User: admin` is not authentication.** If clients can supply it directly or the proxy fails to overwrite it, the system is vulnerable to **identity spoofing**.

### 10.3. Security Headers and the Application

Ingress can inject response headers such as HSTS and browser security headers where appropriate. However:

- HSTS requires working HTTPS and affects hostname/subdomain scope.
- CORS is a browser policy, not server-side authorization.
- `X-Forwarded-Proto` does not prove the Pod itself is speaking HTTPS directly.
- HTTP headers do not sanitize business logic against injection or SSRF.
- A WAF may need to decrypt HTTPS to inspect paths and bodies fully.

### 10.4. Rate Limiting and Key Sources

An API may rate limit by **verified client IP**, account, API key, or a combination of signals. If the controller trusts a client-supplied leftmost XFF, attackers can manipulate rate limits with spoofed IPs. If the controller sees only the CDN/LB IP, all users may share one bucket. Align **source IP policies across CDN/LB/Ingress/app** and test NAT and IPv6.

## 11. Governing Ingress Configuration Permissions in Multi-Tenant Environments

Multiple teams often share a cluster with **different trust levels**. Ingress resources are not harmless YAML: they control routing, TLS certificates, proxy headers, authentication, and sometimes controller behavior.

### 11.1. Roles to Separate

| Role | Needed Permissions | Permissions to Restrict |
|---|---|---|
| Platform administrator | Manage controller deployment, classes, RBAC, global config | Do not broadly distribute admin secrets |
| Application owner | Create/edit Ingresses for own apps in approved namespaces | Cannot modify controller ConfigMaps/classes of other tenants |
| PKI/certificate operator | Issue, renew, and manage TLS Secrets within scope | Cannot read all Secrets across all tenants |
| Security reviewer | Read policies, route exposure, audit logs | No arbitrary write permissions across resources |
| CI automation | Deploy specific objects per pipeline | Never use shared `cluster-admin` tokens |
| Ingress controller service account | Watch/reconcile needed resources, update status per implementation | Do not grant Kubernetes API permissions beyond real need |

**Namespace RBAC does not inherently restrict hostnames** because `host` is a string in the spec, not a resource with built-in namespace ownership. A team permitted to create Ingresses in its own namespace could declare another tenant's hostname or configure wildcard routes; **hostname ownership** requires admission/policy controls.

### 11.2. Additional Controls

1. Specify **explicit `IngressClass`**, preventing ambiguous resources from being picked up by an unintended default controller.
2. Restrict who can create/edit Ingresses in sensitive namespaces.
3. Enforce admission policies covering **hostname allowlists, IngressClass, annotations, backend references, and TLS configuration**.
4. Separate public and internal controllers/credentials when trust isolation is required.
5. Prevent tenants from editing global ConfigMaps, admission webhooks, controller Deployments, or controller ServiceAccounts.
6. Scope TLS Secrets by namespace and PKI owner; prevent controllers or tenants from reading unnecessary Secrets.
7. Audit changes to Ingresses, IngressClasses, Secrets, Services, EndpointSlices, and permissions.

### 11.3. A Shared Controller Is a Shared Failure Domain

A controller or data plane shared across teams can suffer from:

- Resource/route conflicts across tenant hostnames;
- One bad config causing controller reloads to fail;
- DoS from a tenant with traffic spikes;
- An annotation extension altering proxy behavior beyond a single app's scope;
- Leaked logs/headers containing user data or internal topology;
- Controller vulnerabilities impacting far more than a single application Pod.

When tenants have differing trust levels, consider **separate controllers, dedicated namespaces/IngressClasses, quotas, admission, and RBAC**, and test that isolation is truly enforced. Running another controller in a separate namespace is insufficient if it still watches all classes/hosts or shares credentials indiscriminately.

## 12. Annotations, Template Expansion, and Dynamic Configuration Risks

Annotations let Ingress controllers enable extra features such as upstream protocol, path rewrites, canary routing, authentication, or request buffering. However, **annotation names and semantics are controller-specific** and can change across versions.

### 12.1. Why Can Annotations Be Sensitive?

Controllers often translate Ingress annotation values into reverse-proxy configurations. Allowing low-trust users to supply **arbitrary proxy configuration snippets** can lead to:

- Unauthorized alterations to headers, authentication, redirects, or upstream routing.
- Exposure of request/response data or proxy configurations.
- Cross-tenant impact via shared proxy configuration.
- Invalid configs breaking proxy reloads.
- Exploitation of parsing/configuration vulnerabilities in a specific controller version.

**Not every annotation carries the same risk.** Risk depends on **controller, version, admission validation, and permission scope**, though features allowing **custom proxy snippets** require particular governance.

### 12.2. Recommended Controls

- **Disable or strictly restrict arbitrary snippets** by default in multi-tenant environments unless reviewed and protected.
- Maintain an **annotation allowlist** by class, namespace, and application owner.
- Use admission to reject configs referencing unauthorized backends, hostnames, or custom proxy directives.
- Track controller versions, apply patches, and ship changes within controlled change windows.
- Review the generated/effective controller config where supported, not solely the Ingress YAML.
- Use canaries and rollbacks whenever annotations modify request processing.

**There is no portable "enable WAF" annotation across all controllers.** Do not adopt sample configs from a different implementation without verifying actual behavior.

### 12.3. Never Let High-Privilege Pipelines Trust Unreviewed Input

A GitOps/CI workflow permitted to create Ingresses, Secrets, or controller configs is a **control-plane mutation source**. If a pipeline applies configs from an unprivileged pull request without review or admission checks, an attacker could hijack entry routes or expose public resources. Enforce branch protection, least-privilege credentials, review policies, and audit trails.

## 13. Gateway API: Splitting Responsibilities Between Gateway Owners and Route Owners

**Gateway API** is a set of Kubernetes APIs offering a clearer role-oriented model for many routing scenarios. It defines resources such as **GatewayClass**, **Gateway**, and **HTTPRoute** in supported profiles. Not every cluster has Gateway API CRDs/controllers installed; **Ingress and Gateway API are not interchangeable simply by renaming resources**.

### 13.1. Role-Based Model

~~~mermaid
flowchart TB
    ADMIN["Platform team"] --> GC["GatewayClass / controller"]
    ADMIN --> GW["Gateway: listener, TLS, allowedRoutes"]
    APP["Application team"] --> RT["HTTPRoute: host, path, backendRef"]
    GW -->|"Allows route attachment per policy"| RT
    RT --> SVC["Backend Service"]
    INTERNET["Client"] --> LB["Gateway data plane"]
    LB --> SVC
~~~

| Resource | Typical Owner | Control Point |
|---|---|---|
| **GatewayClass** | Platform/network team | Controller implementation and class parameters |
| **Gateway** | Infra/security team | Listener addresses, ports, TLS, and route attachment conditions |
| **HTTPRoute** | Application team | Hostname/path/header matching, backend references per API |
| **ReferenceGrant** | Owner of namespace holding the target object, when required by API | Authorizes specific cross-namespace references |

**Not every Route can attach to any Gateway.** Listeners enforce constraints such as `allowedRoutes` and API rules; permission to create a route in an app namespace **does not automatically permit** attaching that route to a public Gateway owned by another team.

### 13.2. Cross-Namespace References: Understand Both Permissions

1. **HTTPRoute in namespace A attaching to a Gateway in namespace B**: governed by the listener's `allowedRoutes` and Gateway API route-attachment rules; knowing the Gateway name is not enough.
2. **HTTPRoute referencing a backend Service in another namespace**: typically requires a **`ReferenceGrant`** in the target backend's namespace under Gateway API rules.

Do not confuse **`ReferenceGrant`** with the entire route-attachment mechanism, nor assume it replaces NetworkPolicy. Even when an HTTPRoute is allowed to reference a Service, **the data plane still needs L3/L4 connectivity to the backend**, and the application still needs authentication and authorization.

### 13.3. Why Is Gateway API Helpful for Trust Boundaries?

When the platform team owns listeners and app teams only manage routes within approved boundaries, permission scopes become **easier to model and test**. Still, **RBAC, admission, class/controller-specific policies, and host ownership** remain critical; an overly permissive `allowedRoutes` or uncontrolled wildcard hostname can still break tenant boundaries.

**There is no universal Gateway API product**: before replacing Ingress, verify controller support, conformance, CRD versions, TLS modes, route matching, extensions, and supported policy attachments. Never assume all implementations handle redirects, headers, or cross-namespace references identically.

## 14. Protecting the Ingress Controller as a Privileged Component

An Ingress controller is typically an **infrastructure workload** authorized to watch Kubernetes resources, accept external traffic, and generate configs affecting many applications. It is a higher-value target than a single application Pod.

### 14.1. Attack Surface Across Three Layers

| Layer | Surface Examples | Controls |
|---|---|---|
| **Public data plane** | HTTP parser, TLS stack, header logic, request limits | Patching, WAF, product fuzz/security testing, hardening |
| **Control-plane integration** | API watch, credentials/service account, annotations, admission | Least-privilege RBAC, auditing, admission/validating webhooks |
| **Node/runtime layer** | `hostNetwork`, `hostPort`, privileged mode, filesystem, secrets | Pod security, drop capabilities, root filesystem controls, node isolation |

Never grant `cluster-admin` to a controller just to avoid permission errors without inspecting its actual RBAC needs. Many implementations need read/watch on Services, EndpointSlices, IngressClasses, and Secrets, plus status/event updates; exact permissions must follow **approved documentation and manifest versions**.

### 14.2. Recommended Controls

- Run the controller under a **dedicated identity/service account**; separate public and internal deployments when the threat model demands it.
- Scope **Secret read access** to the controller's domain and the TLS certificates it must serve.
- Enforce policies preventing unnecessary pod privileges or host namespace sharing.
- Keep **images, OS, and TLS libraries updated**, pin versions, and verify image provenance.
- Protect dashboards, metrics, status endpoints, admission webhooks, and health ports: **never expose them publicly without justification**.
- Separate permission to alter **controller configuration and Ingress annotations** from routine app deployment permissions.
- Configure appropriate resource requests/limits, replicas, and availability; prevent one bad config/route from taking down all tenants.
- Log controller config changes and events without logging private keys, cookies, or tokens.

### 14.3. Admission Webhooks Are Another Trust Boundary

Some controllers include a **validating admission webhook** to check configs on resource creation/modification. Webhooks defend against invalid configs, yet they also become a **Kubernetes API dependency** governed by failure policy and availability.

Verify:

- Which resources the webhook inspects, and whether it truly blocks dangerous annotations and host-ownership violations.
- Who can modify `ValidatingWebhookConfiguration` or policies.
- Whether the webhook is configured **fail-closed or fail-open** when unreachable, and the resulting availability impact.
- Whether config rejections trigger telemetry/alerts and whether canary/rollback procedures exist.

Never assume **having an admission webhook solves every Ingress risk**. A webhook might validate syntax while failing to check hostname ownership or unconfigured controller-specific fields.

## 15. Backend Services, Readiness, and Gateway-Bypass Paths

Ingress backend routing relies on **Services** and endpoints selected by the dataplane. As new Pods spin up, Pod IPs, nodes, and readiness states change.

### 15.1. Verify the Right Backend

| Field | If Misconfigured | Evidence |
|---|---|---|
| Service `selector` | Selects Pods other than the intended application | Service spec, Pod labels, EndpointSlices |
| Service `port` / `targetPort` | TCP connection refused, 502/504, or wrong service port | Service + Pod listener + proxy logs |
| Endpoint readiness | Requests hit unready Pods depending on controller behavior | EndpointSlice conditions, Pod readiness |
| Namespace | Backend Service is not in the Ingress resource's namespace | Ingress/service namespace and controller reconciliation |
| `hostNetwork`/node routing | Connection source differs from expected Pod identity | CNI/host network path |
| Service account/identity | Routing succeeds, but authorization fails or wrong workload identity | mTLS/JWT/DB authentication logs |

**A Service name is a routing reference, not proof of identity.** If a selector is altered or a service account can modify endpoints broadly, traffic can be diverted to another workload. Kubernetes RBAC, admission, and audits must protect **Services, labels, EndpointSlices, and backend references**, not just Ingress objects.

### 15.2. Ingress Does Not Block Requests Bypassing the Gateway

~~~mermaid
flowchart LR
    CLIENT["Internet"] --> LB["Public LB"]
    LB --> IG["Ingress"]
    IG --> SVC["Service"]
    SVC --> API["API Pod"]
    OTHER["Other untrusted Pod"] -. "Direct Pod IP / ClusterIP" .-> SVC
~~~

Without NetworkPolicy protection, another Pod can call **`ClusterIP` or Pod IP directly**, bypassing Ingress authentication, WAF, and rate limiting. Therefore:

1. APIs **must never trust identity headers** just because "requests normally arrive through Ingress."
2. Block bypass paths with **NetworkPolicy, cloud/node firewalls, and mTLS/peer identity**.
3. Never grant Service/EndpointSlice/label modification rights beyond the owner.
4. When user-level control is required, enforce it at the API itself or ensure an unbypassable identity layer with concrete evidence.

### 15.3. Health and Readiness Are Security Concerns

If Ingress routes traffic to a Pod whose security configs/policies have not finished loading, the system can run **two different security postures** mid-rollout. Readiness probes, config reloads, and canaries must ensure Pods receive traffic only once **TLS, authn/authz, and critical dependencies** are active.

Conversely, health probes are often partially exempt from authentication, so ensure they **never leak sensitive data or grant business privileges**, and never open an administrative port to the whole Internet just for LB health checks.

## 16. Observing Trust Boundaries with Telemetry Instead of Just Reading YAML

For a request to `api.lab.example.test`, you should be able to correlate events across:

~~~text
Client -> CDN -> LB -> Ingress -> Service -> Pod -> Data service

Per hop:
  UTC timestamp
  request/trace ID
  socket peer IP and source provenance
  verified client IP (if available)
  TLS protocol / termination point
  SNI, HTTP Host/:authority, processed method/path
  Kubernetes namespace, IngressClass, Ingress name
  backend Service, EndpointSlice, Pod UID
  authentication result, authorization decision
  HTTP status, latency, WAF/policy action
~~~

### 16.1. Never Treat Raw Headers as Facts

| Log Field | Source | Proper Use |
|---|---|---|
| `socket_peer_ip` | Observed connection peer | Hop tracing; may be an LB |
| `verified_client_ip` | Trusted-proxy algorithm or edge contract | Abuse/rate limiting within policy scope |
| `raw_x_forwarded_for` | Header that clients can forge | Analysis only; never use directly for allowlists |
| `ingress_name`/`namespace` | Routing resource applied by controller | Identify owner and config revision |
| `backend_service`/`pod_uid` | Maps request to workload | Investigate misrouting and Pod churn |
| `tls_handshake_result` | Log from actual TLS endpoint | Distinguish cert errors from HTTP errors |
| `auth_subject`/`policy_action` | Identity and authorization layer | Permission analysis without logging tokens |

### 16.2. Metrics Worth Tracking

- TLS handshake success/failure rates, certificate expiry, SNI mismatches.
- Request volume by hostname, IngressClass, 4xx/5xx status, and latency.
- Changes in counts of **public LoadBalancers, NodePorts, and Ingress routes**.
- Config rejections by controller/admission and reload failures.
- WAF/rate-limit blocks and discrepancies between raw XFF and verified IPs.
- Request volume hitting unknown hosts / default backends.
- NetworkPolicy deny flows from unauthorized Pods toward API/DATA.
- Controller CPU/memory, request queues, healthy replicas, and webhook availability.

**Absence of logs does not mean absence of traffic.** The CNI may forward via eBPF, traffic may bypass Ingress, or logs may be sampled; correlate **controller logs, LB logs, CNI flow telemetry, app traces, and Kubernetes audit events**.

### 16.3. Privacy and Sensitive Data

Do not write authorization headers, cookies, tokens, private keys, or sensitive request bodies into access logs. Restrict retention, read access, and usage of IP/user identifiers. If HTTP payloads must be inspected at a WAF/Ingress, account for TLS termination and organizational data-protection policies.

## 17. Availability Is a Distinct Operational Security Risk

Because Ingress concentrates traffic, a failure in **certificates, admission webhooks, controller reloads, LBs, routes, or DNS** can take down many applications simultaneously, even without an attacker.

### 17.1. Failure Domains

| Failure Domain | Symptoms | Mitigation |
|---|---|---|
| CDN/LB outage | Public endpoints unreachable | Multi-zone HA, architectural DNS/LB failover |
| Controller Pod/node failure | 502/503/timeouts, lost capacity | Multiple replicas, anti-affinity/topology spread, health checks |
| Config generation/reload failure | Routes fail to update or gateway breaks | Validation, canaries, rollbacks, auditing |
| Expired TLS cert / wrong SAN | Browser/client TLS errors | PKI rotation, expiry alerts, SNI tests |
| Ingress Service/EndpointSlice missing backends | 503/502 or no healthy endpoints | Pod readiness, labels, service discovery |
| Authentication dependency outage | 401/403/5xx or auth bypass if wrongly fail-open | Fail-closed policy, HA identity service, degradation testing |
| Default-deny missing DNS/identity allow | Ingress reaches backend, but app fails | Dependency allowlists and positive/negative tests |
| Public LB source-IP change | Broken network allowlists, wrong verified IP | Provider CIDR management, route telemetry |
| Underlay/overlay MTU mismatch | Small connections work, large payloads time out | MTU/PMTUD, CNI/underlay observability |

### 17.2. Avoid "Fixing" Outages by Weakening Trust

When a service becomes unreachable, **never "fix" it by enabling `hostNetwork`, opening `0.0.0.0/0` firewalls, disabling TLS verification, trusting arbitrary XFF, turning off authentication, or deleting NetworkPolicies**. Those shortcuts restore traffic by punching holes through trust boundaries.

The proper workflow isolates **DNS → TLS → LB → Ingress routing → Service/EndpointSlice → CNI policy → backend application**, fixes the true root cause, and re-runs negative tests afterward.

## 18. Read-Only Observation Commands for Ingress and Trust Boundaries

The examples below apply to **authorized clusters/labs**. They mainly use `kubectl get`, `describe`, and scoped test requests. Verify your kubecontext, namespace, and resource names. Output may include internal IPs, domain names, TLS Secret references, and service paths; do not post them publicly.

### 18.1. Inspect Cluster Context and Ingress Classes

~~~bash
# Check active context to avoid accidentally querying a production cluster.
kubectl config current-context

# List IngressClasses and controller identifiers.
kubectl get ingressclasses
kubectl describe ingressclass public-edge

# Inventory Ingress resources and external addresses/status.
kubectl get ingress -A -o wide
~~~

**Caution:** the `ADDRESS` status on an Ingress does not always reflect total public exposure. A controller may front an internal LB, multiple IPs, a cloud LB hostname, or lag on status updates. Verify the controller's Service, cloud LB, effective routes, and firewalls.

### 18.2. Read the Ingress Resource and Effective Rules

~~~bash
# Ingress in lab namespace team-app.
kubectl describe ingress api-public -n team-app

# Read YAML: check host/path, class, TLS secret, and annotations.
kubectl get ingress api-public -n team-app -o yaml

# List Services in the same namespace and verify backend name/port.
kubectl get services -n team-app -o wide
kubectl describe service api-svc -n team-app

# Inspect endpoints the modern Kubernetes way.
kubectl get endpointslices -n team-app
~~~

Valid Ingress YAML **does not prove the controller accepted or applied the config**. Check controller events/logs, backend health, default-host behavior, and live requests. `spec.ingressClassName` does not automatically deploy an ingress controller.

### 18.3. Inspect NetworkPolicy, Labels, and Host Networking

~~~bash
# NetworkPolicy objects and source/destination Pod labels.
kubectl get networkpolicies -A
kubectl describe networkpolicy api-allow-from-ingress -n team-app
kubectl get pods -n team-app -o wide --show-labels
kubectl get pods -n ingress-system -o wide --show-labels
kubectl get namespaces --show-labels

# Inspect controller Pod spec if exact name is known.
kubectl get pod INGRESS_POD -n ingress-system \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.status.podIP}{"\n"}{.spec.nodeName}{"\n"}'
~~~

**The existence of a NetworkPolicy does not prove it is enforced.** Confirm CNI support, verify selectors match the intended Pods, check how traffic source identity interacts with node/`hostNetwork` semantics, and collect positive/negative connectivity evidence.

### 18.4. Inspect Controller Services and Public Exposure

~~~bash
# List Services that may create entry points into the cluster.
kubectl get services -A -o wide

# Inspect a controller Service in the lab namespace.
kubectl describe service edge-controller -n ingress-system

# Check workloads to inspect deployments, replicas, and readiness.
kubectl get deployments -n ingress-system
kubectl get pods -n ingress-system -o wide
~~~

To verify whether a Service is **Internet-facing or internal**, never rely solely on `type: LoadBalancer` or a name containing `internal`. Inspect the ingress IP/hostname, cloud LB public/private type, routes, security groups/firewalls, IPv4/IPv6, and any NodePort/`hostPort` paths.

### 18.5. Check TLS Certificates Without Exporting Private Keys

~~~bash
# On a lab host with valid DNS and CA trust.
# Open a test TLS connection and verify hostname without -k/--insecure.
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -brief < /dev/null

# Test a lab endpoint at a specific IP while keeping SNI/URL hostname.
curl --head --verbose \
  --resolve api.lab.example.test:443:192.0.2.10 \
  --connect-timeout 3 --max-time 10 \
  https://api.lab.example.test/health
~~~

`--resolve` only forces the target connection address in the **lab**; it does not disable hostname verification. To test internal CAs, provide an **approved CA bundle / trust store** instead of adding `-k` or skipping validation. A successful frontend TLS handshake does not prove the Ingress→Pod hop also uses TLS.

### 18.6. Negative Test for Forwarded Headers in a Test Environment

~~~bash
# Send a single authorized test request to a lab endpoint.
# Goal: verify the edge overwrites/ignores spoofed headers without tripping rate-limit floods.
curl --head --verbose \
  --resolve api.lab.example.test:443:192.0.2.10 \
  --header "X-Forwarded-For: 10.9.9.9" \
  --header "X-Forwarded-Proto: http" \
  --header "X-Forwarded-Host: unexpected.lab.example.test" \
  --connect-timeout 3 --max-time 10 \
  https://api.lab.example.test/health
~~~

**What to observe:** socket peer at the edge, normalized client IP in controller/app, hostname/scheme trusted by the backend, request ID, rate-limit key, and response. Never rely solely on HTTP 200/403; inspect logs at the ingress point and validation logic.

### 18.7. Never Dump TLS Secrets Just to Check Routing

`kubectl get secret ... -o yaml` outputs certificate data alongside **base64-encoded private keys**, so it should never be a routine check and must never appear in reports. Operators can verify hostnames and expiry using **Secret metadata, the public certificate served during a TLS handshake, and authorized PKI inventory** without exposing private keys.

## 19. Ingress Controller and Trust Boundary Test Matrix

Every test must specify **source → destination, protocol/port, hostname, timestamp, TLS endpoint, enforcement point, and expected result**. The matrix below is a lab cluster test design, not executed results.

| Test ID | Control to Prove | Test Procedure | PASS When |
|---|---|---|---|
| **EXPO-01** | Public hostname routes only to intended LB | Cross-check DNS, LB addresses, and ingress rules | Public entry points match approved inventory |
| **EXPO-02** | Internal Ingress is not unexpectedly public | Inspect cloud LB/firewalls/effective routes | No unapproved direct Internet path exists |
| **EXPO-03** | No CDN/WAF bypass path | Inspect origin source allowlist and test direct lab request | Origin accepts only trusted edge / origin-auth peers |
| **EXPO-04** | Standalone NodePort/hostPort/LB does not bypass Ingress | Inventory Services, Pod specs, and cloud firewalls | No public entry points exist outside allowlist |
| **ROUTE-01** | Valid host routes to right Service | HTTPS request to `api.lab.example.test/v1/...` | Controller targets `team-app/api-svc` on exact port |
| **ROUTE-02** | Unknown host does not reach sensitive app | Lab request with unregistered hostname | Safe default behavior per policy |
| **ROUTE-03** | Out-of-scope path does not misroute | Lab request with unmatched path | Sensitive backend inaccessible outside rules |
| **ROUTE-04** | No cross-tenant host/path conflict | Audit all Ingresses sharing controller/class | Host ownership enforced; conflicts handled safely |
| **TLS-01** | Valid frontend TLS identity | OpenSSL/cURL verify SAN, chain, expiry | Client receives valid cert for hostname |
| **TLS-02** | SNI and default cert cause no confusion | Test valid and invalid hosts in lab | Wrong domain cert/route never accepted |
| **TLS-03** | Upstream TLS verified when policy requires | Inspect proxy upstream config and handshake evidence | Ingress verifies backend certificate identity |
| **TLS-04** | TLS passthrough does not drop WAF/authn unexpectedly | Inspect live mode, TLS endpoints, and rule support | Passthrough used only where policies run at proper point |
| **XFF-01** | Client cannot spoof trusted IP | Send lab request with forged XFF | Verified client IP unaffected by forged prefix |
| **XFF-02** | Proto/Host headers normalized | Send bogus forwarded headers in lab | App never builds redirects/links from forged values |
| **XFF-03** | PROXY/vendor headers trusted only from LB/CDN | Review peer restrictions and test from untrusted lab source | Spoofed metadata from untrusted peers ignored/rejected |
| **AUTH-01** | Backend enforces real authentication | Send request without valid credentials | API returns no sensitive data |
| **AUTH-02** | Identity headers cannot be spoofed by client | Send forged user header through lab edge | Edge strips/overwrites; backend grants no privilege |
| **AUTH-03** | Auth service outage does not open access | Controlled dependency-failure drill | Fails closed per policy with logs/alerts |
| **NP-01** | Ingress Pod → API allowed on right port | Request via controller from right source | Connects cleanly to expected backend identity |
| **NP-02** | Other Pods → API cannot bypass | Test from unauthorized Pod in lab | Blocked by CNI/network policy per design |
| **NP-03** | Controller→backend egress not blocked | Review source/dest policies and run positive test | Required app flows succeed |
| **NP-04** | Direct Frontend→DATA blocked | Negative test from unauthorized Pod | No lateral path to DB |
| **RBAC-01** | App owner cannot alter controller config | Test `can-i` with lab identity | No permissions beyond assigned role |
| **RBAC-02** | Tenant cannot claim another tenant's hostname | Test lab manifest against admission | Host ownership policy rejects it |
| **ANNO-01** | Dangerous annotations/snippets controlled | Admission dry-run/review in lab | Out-of-allowlist configs rejected |
| **SECRET-01** | TLS Secrets not broadly exposed | RBAC/Secret owner audit without exporting keys | Readable only by authorized identities |
| **GATEWAY-01** | Cross-namespace route attachment controlled | Inspect `allowedRoutes` and ReferenceGrant | No unauthorized attachment or cross-ns backend access |
| **LOG-01** | Accurate provenance and tracing | Compare CDN/LB/controller/app logs | Peer/verified IP/request ID never confused |
| **REG-01** | Policies hold after controller/cert upgrades | Re-run positive and negative tests | No new routes or bypasses opened post-rollout |
| **HA-01** | Controller outage/rollout does not fail open auth | Canary, readiness, and identity dependency tests | HA/SLO and deny controls remain intact |

### 19.1. PASS / FAIL / INCONCLUSIVE

- **PASS:** sufficient evidence at **the exact trust boundary**; e.g., legitimate requests flow CDN→Ingress→Pod while direct-to-origin requests are dropped by firewall; out-of-allowlist Pods are denied by CNI while allowed Pods connect.
- **FAIL:** unintended public path or out-of-policy route exists, spoofed headers affect authorization/rate limits, backend fails to validate upstream TLS, or a tenant has cross-scope API privileges.
- **INCONCLUSIVE:** missing logs or test failed due to DNS/cert/server downtime; a request timeout alone does not prove NetworkPolicy worked. Add a **positive control** showing the endpoint works before evaluating negative tests.

### 19.2. Sample Test Evidence

~~~yaml
test_id: XFF-TRUST-LAB-01
environment: isolated-authorized-cluster
ingress_namespace: team-app
ingress_name: api-public
ingress_class: public-edge
requested_host: api.lab.example.test
path: /health
source: authorized-lab-client
source_supplied_xff: 10.9.9.9
observed_edge_socket_peer: pending
expected:
  frontend_tls_hostname_validation: pass
  forwarded_ip_spoofing_prevented: true
  public_host_allowlist_enforced: true
  origin_direct_bypass: denied
  application_health: success
evidence_required:
  - timestamp-utc-and-request-id
  - lb-and-ingress-peer-data
  - normalized-client-ip-provenance
  - kubernetes-resource-revision
  - app-authorization-and-http-result
result: pending-execution
~~~

Never record access tokens, session cookies, private keys, or sensitive user data inside test evidence. The `result` field marks **not yet executed**.

## 20. Case Study 1: Trusting Spoofed XFF and Bypassing CDN/WAF

### 20.1. Hypothetical Context

A team deploys an API behind this chain:

~~~text
Browser
  -> CDN/WAF
  -> Public cloud load balancer
  -> Ingress controller
  -> api-svc
  -> API Pod
~~~

The CDN applies rate limiting and bot analysis; the backend API also enforces IP-based rate limiting. However:

- The public origin load balancer **is not restricted to accept only the CDN**.
- Intermediate proxy layers pass through client-supplied XFF headers.
- The API middleware reads the **leftmost XFF** entry as the IP for rate-limit buckets.
- Logs at the CDN and application record different "client IPs."

This is an **educational trust-boundary failure scenario**. You do not need high-volume floods or rate-limit evasion runs to spot the flaw; one authorized probe and config/log review suffice.

### 20.2. Inconsistent Trust Map

~~~mermaid
flowchart LR
    U["Untrusted client"] --> CDN["CDN + WAF"]
    CDN --> ORIGIN["Origin LB"]
    ORIGIN --> ING["Ingress"]
    ING --> API["API"]
    U -. "Direct path possible if origin is public" .-> ORIGIN
    U -. "Client-supplied XFF can be wrongly trusted" .-> API
~~~

The broken boundary is not simply a "wall between two IP subnets," but the **invariant that only the CDN/Ingress may supply trusted client metadata and enforce request controls before reaching the API**.

### 20.3. Layer-by-Layer Breakdown

| Layer | Hypothetical Misconfiguration | Consequence |
|---|---|---|
| Cloud LB | Permits all Internet sources to origin | Enables bypassing CDN/WAF |
| CDN/Ingress headers | Inconsistent overwrite/append behavior | Client-supplied XFF survives |
| API middleware | Picks first element of XFF | Uses forged IP as rate-limit key |
| Audit | Fails to record socket peer and provenance | Hard to determine true path |
| NetworkPolicy | Permits Ingress→API but cannot stop Internet→Ingress | Backend policy does not solve CDN bypass |
| Authorization | Risk of using IP for privilege decisions | Severe risk if system relies on IP alone |

### 20.4. Remediation Path

1. Inventory **public origin addresses** and all entry points, including standalone NodePorts/LoadBalancers.
2. Lock down the origin to accept only **verified CDN egress** or equivalent origin authentication/mTLS.
3. At the Internet-facing edge, **strip/overwrite** client-supplied XFF, `Forwarded`, vendor IP headers, and untrusted identity headers.
4. Configure Ingress trusted proxies using **exact peers and specific CIDRs**. Never trust `0.0.0.0/0` or all of RFC1918 just because an LB exists.
5. Backend uses the **verified client IP** from trusted middleware/edge policy; base authentication and authorization on identity/tokens/roles, never XFF.
6. Correlate client IP and request ID across CDN, LB, controller, and application; avoid logging raw headers or personal data unnecessarily.
7. Run **positive controls** via CDN and negative controls on direct origin paths in the lab without exceeding traffic thresholds.

### 20.5. Expected Outcome (Not Yet Executed)

~~~text
Case: TRUSTED-FORWARDED-IP-LAB

BEFORE (hypothetical):
  Direct-to-origin: potentially reachable
  Client-provided XFF: 10.9.9.9
  App client IP result: 10.9.9.9
  Rate-limit key: derived from untrusted data
  Security result: FAIL

AFTER (test target):
  Direct-to-origin from untrusted network: DENY
  CDN -> origin: ALLOW via authenticated path
  Client-provided XFF is ignored/normalized
  Verified client IP: based on approved CDN/LB provenance
  Application authz: independent of client IP header
  CDN and app request IDs: correlated
  Status: PENDING validation
~~~

**Conclusion:** NetworkPolicy protects Pods only within CNI enforcement scope; it cannot fix **a public origin exposed outside a CDN** or middleware trusting forged XFF. **Every hop in the trust chain** must be secured.

## 21. Case Study 2: Different Namespace Altering Another Tenant's Ingress Route

### 21.1. Hypothetical Context

A cluster runs a shared Ingress controller serving two tenants:

~~~text
Kubernetes namespace team-payments:
  payments-api
  Ingress host payments.lab.example.test

Kubernetes namespace team-analytics:
  analytics-api
  permission to create/edit Ingresses within its own namespace

Platform:
  Single public controller/class shared across both namespaces
  No hostname ownership admission policy
~~~

A pull request from the analytics tenant proposes an Ingress claiming **hostname `payments.lab.example.test`** pointing to the analytics backend. Depending on the controller, this could trigger config conflicts, unintended precedence, controller rejection, or altered routing. Never assert which tenant "wins" without **checking the exact implementation and version**, yet allowing another app team to even propose **colliding with the payments tenant's hostname** is already a trust-boundary governance flaw.

### 21.2. Missing Boundary

~~~mermaid
flowchart TD
    PAY["Payments team"] --> PING["Ingress host payments.lab.example.test"]
    ANA["Analytics team"] --> AING["Ingress declares duplicate host payments"]
    PING --> CTRL["Shared Ingress controller"]
    AING --> CTRL
    CTRL --> ROUTE{"Actual route/config merge per controller"}
    ROUTE --> PAPP["Payments API"]
    ROUTE --> AAPP["Analytics API"]
~~~

**Kubernetes namespaces** isolate API resource scopes and RBAC, yet public hostnames can **collide across namespaces** on a shared proxy/controller. RBAC permitting `create ingress` in a namespace **does not restrict which hostnames may be declared**.

### 21.3. Threat Model and Consequences

| Issue | Risk |
|---|---|
| Unverified host ownership | Tenant claims a service name outside its authority |
| Controller-specific merge/conflict behavior | Can cause misrouting, rejections, or outages |
| Overly broad wildcard hosts | One route captures unintended names |
| Dangerous snippets/annotations enabled | Can alter how the proxy processes traffic or configs |
| Misused TLS Secrets | Certificate mismatch or wrong identity routing |
| Over-privileged controller API role | Controller compromise impacts many tenants |
| Missing admission/auditing | Hard to detect abnormal routing changes |

Not every host conflict causes data exposure; **actual impact depends on the effective config, request routing, and application logs**.

### 21.4. Defensive Design

1. Bind **hostname ownership** to teams/namespaces or approved platform policies.
2. Separate **IngressClasses/controllers** for groups with distinct trust levels where required.
3. Use admission to block unauthorized hostnames, unnecessary wildcards, and unapproved snippets/annotations.
4. Restrict RBAC: app teams cannot edit global controller configs, cross-namespace TLS Secrets, or shared IngressClasses.
5. With Gateway API, enforce **listener `allowedRoutes` and proper `ReferenceGrant` placement** to constrain attachment and cross-namespace backend references.
6. Check for duplicate host/path conflicts in CI and audit all effective Ingress routes.
7. Run canary/negative tests: tenant A cannot hijack tenant B's hostname even with deploy permissions.

### 21.5. Target Result Template

~~~text
Case: TENANT-HOST-OWNERSHIP-LAB

Tenant team-payments:
  Allowed public hostname: payments.lab.example.test
  Ingress class: payments-public
  Backend: payments-api

Tenant team-analytics:
  Allowed public hostname: analytics.lab.example.test
  Attempt to claim payments.lab.example.test: DENY by policy
  Request to change shared controller config: DENY by RBAC
  Dangerous proxy snippets: DENY unless specifically approved

Traffic:
  payments host -> payments backend: PASS
  analytics host -> analytics backend: PASS
  unknown host -> safe default route: PASS

Status: PROPOSED; not executed
~~~

**Lesson:** Ingress trust boundaries also govern **who may declare routes for which hostnames**, not just TCP connections entering from the Internet.

## 22. Layer-by-Layer Ingress Troubleshooting

### 22.1. Symptom and Hypothesis Matrix

| Symptom | Possible Cause | What to Check |
|---|---|---|
| DNS hostname fails to resolve | Wrong DNS records, zone, or split-view | Query DNS from real client, check Ingress status |
| TCP to public LB times out | Routes, cloud firewall/SG, LB listener, or node paths | Effective LB exposure, source IP, ACLs |
| TLS hostname mismatch | Wrong SAN, SNI hits default cert, wrong Secret | OpenSSL hostname verify, Secret metadata, controller logs |
| TLS handshake OK, HTTP 404 | Unmatched host/path or default backend | Ingress rules, `pathType`, `Host`, URL |
| Path returns another tenant's backend | Duplicate host/path, rewrite annotation, default route | Audit all Ingress/controller configs |
| HTTP 502/503 | No healthy endpoints, wrong service port, upstream error | EndpointSlice, readiness, Service, proxy logs |
| HTTP 504 or timeout behind Ingress | NetworkPolicy/route/firewall deny, overloaded app, timeouts | CNI flows, Pod listener, upstream metrics |
| Direct Service/Pod works, Ingress fails | Host/path/TLS/controller issue | Compare URL host and request headers |
| Ingress works, app links redirect to HTTP | Incorrect `X-Forwarded-Proto` or public base URL | TLS termination, trusted headers, redirect logic |
| Password reset link shows foreign domain | Unallowlisted `Host` / `X-Forwarded-Host` | Host ownership, URL generation, proxy sanitizer |
| Logged client IP is always LB IP | SNAT or unconfigured trusted proxy | Socket peer, LB mode, trusted CIDRs |
| Logged client IP is attacker-spoofed IP | App/controller reads raw XFF | Edge overwrite, parser/trusted chain |
| Internal clients hit backend skipping auth gateway | ClusterIP/Pod IP bypass, missing NetworkPolicy | CNI policies, backend authentication |
| Policy exists yet traffic isn't blocked | CNI unsupported/unenforced, wrong selector, `hostNetwork` | Pod labels, source/destination, CNI capability |
| Auth service down yet API serves data | Fail-open auth or direct backend bypass | Auth proxy config, app authn, internal paths |
| Controller config stops updating | Watch/RBAC/admission error, reload failure | Controller reconciliation logs/events |
| Some requests fail after cert rotation | Edge nodes serve mixed certs, stale cache/reload | Per-node SNI, serial/expiry, and logs |
| IPv4 works while IPv6 fails | Different v6 AAAA/LB/SG/routes and policies | Dual-stack networking and certs |
| Only large payloads fail | Body size limits, proxy buffering, MTU/PMTUD | Proxy settings, CNI/underlay, HTTP logs |
| Unexpected new LB Service appears | CI/RBAC/admission gap | Service inventory and cloud audit |
| Webhook breaks all Ingress deploys | Admission webhook down, `failurePolicy` | Webhook events/logs/HA, rollback |
| WAF sees no HTTP body | TLS passthrough or TLS terminated elsewhere | Data-plane mode, TLS termination |

### 22.2. Non-Destructive Investigation Sequence

1. **Identify the request:** URL, method, hostname, path, port, DNS resolver, UTC timestamp, request/trace ID.
2. **DNS:** which CDN/LB does the hostname resolve to? Is the client using IPv6?
3. **Transport/TLS:** TCP/QUIC reachability, SNI, certificate chain/SAN, TLS termination point.
4. **Cloud LB:** listeners, public/internal exposure, firewalls, source IP/NAT, health checks.
5. **Ingress controller:** IngressClass, resource spec, admission, annotations, default backend, effective config.
6. **Service/EndpointSlice:** right namespace, backend port, Pod labels, healthy endpoints.
7. **CNI/network:** NetworkPolicy, source/dest Pods, node/`hostNetwork`, ingress/egress, return route.
8. **Application:** listener, authentication, authorization, HTTP status, dependencies.
9. **Logging:** compare socket peer vs. verified client IP, CDN/proxy/app logs, config revisions.
10. **Regression:** after fixing, re-verify both permitted and denied requests.

### 22.3. Interpreting Connection Errors Correctly

**Timeouts** can stem from firewall drops, missing routes, overloaded backends, or PMTUD; never assume "NetworkPolicy blocked it properly." **Connection refused** may indicate no listener or an active proxy refusal. **HTTP 401/403** is an authentication/authorization response at one hop, not proof of flawless host/path routing or network segmentation. **HTTP 502/503/504** can originate from proxy, Service, or backend; check details to locate the emitter.

To prove a **DENY** by NetworkPolicy, include a **positive control** from an authorized source to the same live service plus policy-enforcement evidence. Never use a stopped DB to mark "Internet→DB deny PASS."

## 23. Controlled Ingress Deployment and Change Runbook

### Step 1 — Classify Exposure and Ownership

For each host:

~~~text
Hostname: api.lab.example.test
Application owner: team-app
Traffic scope: public Internet or internal VPN
IngressClass/controller: public-edge
Front TLS endpoint: Ingress / CDN / LB per topology
Backend Service: team-app/api-svc:8080
Authentication: OAuth/OIDC/session and API authz per design
Trusted upstream proxies: verified explicit list
Data classification: internal / confidential / public
Dependencies: DB, DNS, identity provider, cloud APIs
~~~

Identify **who is permitted to publish hostnames**, which network zones may connect, which endpoint terminates TLS, and who owns the certificate/Secret. Even a resource without a domain or public DNS can receive requests via a public IP and spoofed `Host` header; verify cloud exposure.

### Step 2 — Map True Trust Boundaries

List CDN, WAF, LB, Ingress, proxy/service mesh, Service, Pod, DB, and Kubernetes API. For each hop document:

1. IP/hostname, port, protocol, and route.
2. Who administers sender and receiver.
3. TLS/mTLS, CA/trust stores, and plaintext inspection points.
4. Forwarded headers generated/overwritten and from which socket peers.
5. Where network allowlists, WAF, authentication, and authorization are enforced.
6. Logs, trace IDs, and failure modes.

If **two entry paths** exist (e.g., public CDN and internal VPN), diagram both separately; never assume identical hop counts or XFF policies.

### Step 3 — Secure the Control Plane Before Letting Teams Deploy

- Separate **public/internal IngressClasses** as needed and verify actual controllers.
- Bind ownership to hosts/paths and review wildcards.
- Restrict RBAC for creating/editing Ingresses, Secrets, and global configs.
- Enforce admission checks for annotation allowlists, backend ownership, public exposure, and class selection.
- Govern **cross-namespace references** (Gateway API where used).
- Protect the controller's service account and validating webhooks.
- Store configs in IaC/GitOps with reviews, audits, and rollbacks.

### Step 4 — Engineer the Data Plane

- Restrict public traffic to required LBs, listeners, and hostnames only.
- Origins behind CDNs must **accept only authenticated/approved sources**.
- Configure TLS termination and upstream TLS/mTLS where required; validate backend certificates/identities.
- Normalize `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, XFF, or `Forwarded` at **the exact trusted edge**.
- Set body size limits, request timeouts, header limits, and rate limits without harming legitimate availability.
- Enforce **NetworkPolicy** restricting Ingress→backend, backend→DB, and egress; verify CNI support.
- Never let backends blindly trust "all requests from the proxy" if ClusterIP/Pod IP bypass paths exist.

### Step 5 — Canary and Negative Testing

In authorized test environments or deployment windows:

- **Positive:** valid hostname/SAN; right API route; valid frontend and upstream TLS; app auth/responses work; healthy DNS/backends.
- **Negative:** unknown host, out-of-scope path, wrong cert, unauthenticated user, forged XFF/Proto/Host, unauthorized namespace Pod, direct origin.
- **Control plane:** another tenant cannot claim the same hostname; dangerous annotations are rejected by policy.
- **Resilience:** cert rotation, controller/LB failover, and identity provider degradation remain fail-closed.

**Observe both app behavior and blocked policies**; "route returns 200" alone never proves a security boundary works.

### Step 6 — Rollout and Rollback

~~~mermaid
flowchart TD
    A["Inventory + host ownership"] --> B["Map trust boundaries"]
    B --> C["RBAC/admission/NetworkPolicy/TLS design"]
    C --> D["Lab: positive & negative tests"]
    D --> E{"Security controls and app SLO pass?"}
    E -- "No" --> F["Fix design / config"]
    F --> D
    E -- "Yes" --> G["Canary single host/namespace"]
    G --> H["Monitor TLS, errors, routes, CNI denies"]
    H --> I{"Regression or bypass?"}
    I -- "Yes" --> J["Controlled rollback"]
    J --> F
    I -- "No" --> K["Rollout + audit + periodic tests"]
~~~

Every change should include **approver, IngressClass/hostname scope, expected route changes, UTC timestamp, metrics, positive/negative test evidence, before/after configs, and rollback plan**. When modifying a shared controller, assess impact on **all tenants** it serves, not only the app submitting the pull request.

### Step 7 — Post-Check and Drift Detection

Monitor:

- New Ingress/HTTPRoute objects, duplicate or out-of-owner hostnames/wildcards.
- New `LoadBalancer` Services, `NodePort`, `hostPort`, `hostNetwork`.
- Expiring TLS Secrets, invalid SANs, controller reload errors.
- Changes in cloud LB public/internal exposure and trusted CDN CIDRs.
- NetworkPolicy selector/label changes and CNI enforcement regressions.
- Spikes in 4xx/5xx/unknown-host responses, WAF bypasses, or unexpected source traffic.
- RBAC/admission mutations and Secret access events.

Do not wait for an incident to verify: **periodically re-run negative tests** and reconcile live state (effective configs/routes/policies) against intended configuration.

## 24. Self-Check Exercises and Applied Scenarios

### Exercise 1 — Ingress Object and Controller

An admin creates valid Ingress YAML, yet the cluster lacks a matching Ingress controller. Can you conclude the service will accept HTTPS from the Internet?

*Suggested answer:* no. Ingress is declarative; an active controller, data plane, LB, TLS, routing, and healthy backends are required.

### Exercise 2 — Private Pod, Public API

A Pod runs at `10.244.1.20` behind a `ClusterIP` Service, routed by a public Ingress. Is the application Internet-facing?

*Hint:* yes, it can have a **public entry point via Ingress**, even without a Pod public IP. Review external LBs, authentication, authz, WAF, and NetworkPolicy.

### Exercise 3 — Frontend TLS

The browser validates the Ingress's HTTPS certificate cleanly. Ingress talks to the backend over HTTP. Can all hops be called encrypted?

*Answer:* no. Client→Ingress TLS protects only that hop; protecting Ingress→backend requires separate TLS/mTLS or an appropriate mechanism.

### Exercise 4 — TLS Passthrough

A team enables TLS passthrough so the backend keeps the private key, while the WAF at Ingress still needs to inspect HTTP bodies. What conflicts?

*Hint:* Ingress cannot decrypt payloads in passthrough mode, so it cannot read HTTP bodies there. Place the WAF where plaintext is available or redesign TLS termination as required.

### Exercise 5 — Client-Supplied XFF

A client sends `X-Forwarded-For: 10.9.9.9`; the application uses the first element for an IP allowlist. What is the risk?

*Answer:* the IP can be spoofed. Require trusted immediate peers, edge normalization, provenance-aware parsing, and independent application authentication/authorization.

### Exercise 6 — Choosing Proxy Trust CIDRs

An Ingress sits behind a CDN and LB. Should trusted proxies be set to `0.0.0.0/0` for convenience?

*Answer:* no. Trust only specific proxy sources verified by socket peer and network enforcement, handling CIDR updates and bypass paths.

### Exercise 7 — X-Forwarded-Host

Password reset emails from an app behind Ingress contain a domain outside the allowlist. What components should be checked?

*Hint:* `Host`, `X-Forwarded-Host`, trusted proxy policy, public base URL, host allowlist, and URL generation logic. Never build sensitive links/tokens from unvalidated headers.

### Exercise 8 — Backend NetworkPolicy

An app namespace has default-deny ingress and a rule allowing only the Ingress controller Pod to API TCP/8080. Can another Pod with a different label in the same namespace connect?

*Hint:* not under the described policy, provided the CNI enforces it, no other allow policy exists, and traffic follows the modeled path. Standard NetworkPolicy allows are additive; audit all policies and host paths.

### Exercise 9 — `AND` vs. `OR` Selectors

What is the difference between placing `namespaceSelector` and `podSelector` in the **same** `from` list item vs. two separate `from` items?

*Answer:* same item means **AND** across namespace and Pod; two items mean **OR**, potentially broadening allowed sources.

### Exercise 10 — `internal` IngressClass

An IngressClass is named `internal`, yet the controller Service shows an external public LB address. Can you assume the hostname is internal?

*Answer:* no. Inspect the real LB type, public IPs, cloud routes, firewalls, DNS, and VPN/peering links; a class name creates no private network boundary.

### Exercise 11 — Tenant Hostname Hijacking

Tenant A can create an Ingress in namespace A and sets `host` to Tenant B's domain. Does namespace-scoped Kubernetes RBAC prevent this?

*Hint:* not necessarily. Hostname ownership/admission and IngressClass/controller separation are needed; test actual conflict behavior.

### Exercise 12 — Gateway API

How does an HTTPRoute in namespace A referencing a backend Service in namespace B differ from attaching route A to Gateway B?

*Hint:* cross-namespace **backend references** typically require a `ReferenceGrant` in the target namespace; route attachment to a Gateway is governed by listener `allowedRoutes` and Gateway API rules. Neither replaces NetworkPolicy.

### Exercise 13 — Auth Bypass via ClusterIP

Ingress enforces external authentication, yet other Pods can call the API ClusterIP directly and the API performs no identity check. Where is the gap?

*Answer:* direct calls bypass the auth gateway. Enforce NetworkPolicy, mTLS/service identity, and authorization on the API or an unbypassable enforcement layer.

### Exercise 14 — Upstream TLS

Ingress proxies to `https://api-backend` with certificate verification disabled. Why is this still problematic?

*Hint:* the channel is encrypted, but peer identity is unverified, increasing MITM risk. Configure proper CA/trust stores, SNI/hostname, and certificate validation.

### Exercise 15 — Controller Secret RBAC

A shared controller has permission to read all cluster Secrets while managing only a few TLS hosts. How can this be improved?

*Hint:* scope permissions to controller needs, enforce namespace isolation, least-privilege ServiceAccount, Secret ownership, access audits, and controller separation where needed.

### Exercise 16 — Diagnosing 503

An app returns HTTP 503 via Ingress. Should you immediately open ingress NetworkPolicy cluster-wide to test?

*Answer:* no. Inspect controller logs, Service ports, EndpointSlice readiness, upstream routes, source/dest policies, and app health; use positive/negative controls and fix the exact issue.

### Exercise 17 — SNI and HTTP Host

DNS points to the right cloud LB, yet TLS returns a default certificate for another host while the API Pod is running. What should you investigate?

*Hint:* IngressClass/controller routes, SNI virtual hosts, same-namespace TLS Secrets, SAN/expiry/chain, and config reloads. Never disable cert verification.

### Exercise 18 — Comprehensive Design

Design an architecture with a **public CDN, Ingress controller, frontend/API Pods, and DATA**, where only CDN reaches origin, only Ingress calls API, and only API calls DATA. List **three ALLOW flows, four DENY flows**, enforcement points, and one negative test per trust boundary.

*Hint:* ALLOW Internet→CDN HTTPS, CDN→origin via authenticated path, Ingress→API; API→DATA is an additional ALLOW. DENY Internet→origin direct, unrelated Pod→API, frontend→DATA, unauthenticated user→sensitive order. Check identity, TLS, NetworkPolicy, cloud firewalls, authz, log provenance, and HA.

## 25. Ingress Controller and Trust Boundary Protection Checklist

### 25.1. Routing and Public Exposure

- [ ] Inventoried **all public/internal Ingresses, IngressClasses, Gateways, LoadBalancer Services, NodePorts, `hostPort`s, and `hostNetwork`s**.
- [ ] For each hostname, recorded **owner, namespace, environment, LB, controller, frontend TLS endpoint, and backend Service**.
- [ ] Verified public/internal exposure via **cloud LB addresses, routes, IPv4/IPv6, and firewalls**, not just IngressClass names.
- [ ] Unknown hosts and unmatched paths are handled safely; never routed to dashboards/admin apps or another tenant.
- [ ] No unapproved host/path conflicts, overly broad wildcards, or leaking default backends exist.
- [ ] Direct-to-origin bypasses around CDN/WAF are blocked by **network allowlists or origin authentication**.
- [ ] No other Services or node listeners quietly expose the same backend outside approved entry points.

### 25.2. TLS, Headers, and Identity

- [ ] Frontend certificates have valid **SAN/hostnames, chains, expiry, and SNI routing** across nodes/regions.
- [ ] Every **TLS termination point and plaintext HTTP hop** is documented; backend TLS is verified when policy requires.
- [ ] **Skip certificate verification** is never enabled to work around backend TLS errors.
- [ ] TLS passthrough is used only when WAF/auth/policies run where visibility exists.
- [ ] `X-Forwarded-For`, `Forwarded`, and vendor IP headers are trusted **only after verifying the immediate peer and trust chain**.
- [ ] `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host`, and public base URLs/schemes are normalized and allowlisted.
- [ ] Origins reject identity headers such as `X-User` unless originating from a trusted authenticator/ingress.
- [ ] Authentication and **per-resource authorization** run in the application or an unbypassable enforcement layer.
- [ ] Verified client IPs carry **provenance**; raw XFF is never the sole basis for admin allowlists or rate limits.

### 25.3. Kubernetes Control Plane and Data Plane

- [ ] Controller ServiceAccount holds **least-privilege RBAC**, never routine `cluster-admin`.
- [ ] App teams create/edit Ingress/HTTPRoute **only within approved scope** with host ownership enforcement.
- [ ] Dangerous annotations, proxy snippets, and global configs undergo **admission validation/review**.
- [ ] TLS Secrets have clear owners and are readable only by needed identities; private keys are never dumped in logs/tickets.
- [ ] Controller runtime is hardened: updated images/libraries, dropped capabilities, restricted privileged/`hostNetwork` use.
- [ ] Metrics/admin/status/admission endpoints are not unintentionally public.
- [ ] Ingress→API and API→DATA are restricted via **NetworkPolicy/CNI and cloud firewalls**, tested against direct Pod bypasses.
- [ ] Checked **service selectors, ports, EndpointSlices, source egress, and destination ingress**.
- [ ] With Gateway API, `allowedRoutes`, `ReferenceGrant`, and backend references are properly scoped.

### 25.4. Testing and Operations

- [ ] **Positive controls** verify valid traffic, healthy backends, DNS, TLS, and identity dependencies.
- [ ] Negative tests cover **direct origin access, wrong host/path, spoofed XFF, Host/Proto poisoning, cross-namespace Pods, tenant host ownership, and unauthenticated requests**.
- [ ] IPv6, CDN failover, and multi-zone routes maintain parity with IPv4/primary paths.
- [ ] Auth dependencies are verified **fail-closed** with controller availability/rollback meeting SLOs.
- [ ] Telemetry tracks **request ID, socket peer, verified client IP, hostname/path, Ingress revision, backend Pod UID, and policy decisions**.
- [ ] Logs never expose credentials, session cookies, authorization tokens, private keys, or unauthorized sensitive content.
- [ ] Rollouts use canaries, version pinning, admission checks, config diffs, audits, alerts, and rollbacks.
- [ ] Changes to CDN, LB, controller, CNI, certs, or Gateway API trigger **allow/deny regression tests**.

**Conclusion:** Ingress trust boundaries sit on **both sides of the same system**. On the data plane sits the request path through CDN/LB, TLS, headers, controller, Service, and Pod. On the control plane sits **who can define routes for which hostnames, reference Secrets/backends, and alter controller configs**. Securing Kubernetes network architecture requires protecting **both the path and the power to define the path**, verifying channels and identities at the right hops, enforcing NetworkPolicy/authorization against bypasses, and proving every boundary with positive and negative test evidence.

### References

- [Kubernetes Documentation — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): Ingress API, host/path routing, and TLS.
- [Kubernetes Documentation — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/): controller models and deployments.
- [Kubernetes Documentation — IngressClass](https://kubernetes.io/docs/concepts/services-networking/ingress/#ingress-class): associating Ingress resources with controllers.
- [Kubernetes Documentation — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, LoadBalancer, and endpoints.
- [Kubernetes Documentation — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress isolation and selector semantics.
- [Kubernetes Documentation — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): managing endpoints for Services.
- [Kubernetes Documentation — Role-Based Access Control](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): read/write permissions in the control plane.
- [Kubernetes Documentation — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): validating and controlling resource mutations.
- [Kubernetes Gateway API — Concepts](https://gateway-api.sigs.k8s.io/concepts/api-overview/): GatewayClass, Gateway, routes, and role separation.
- [Kubernetes Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/api-types/referencegrant/): governing specific cross-namespace references.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): `Forwarded` header and trust limitations of proxy metadata.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): channel authentication, handshakes, and record protection.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): hostname/service identity verification in TLS.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): access control practices and attack-surface reduction.
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): security-related HTTP header controls.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): structured logging and untrusted data handling.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container platform and workload risks.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): verification and controls across trust boundaries.
