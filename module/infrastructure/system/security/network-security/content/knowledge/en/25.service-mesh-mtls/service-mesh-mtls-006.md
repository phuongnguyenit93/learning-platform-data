# Service-to-Service Authorization Policy: Identity-Based Access Control in a Service Mesh

## 1. Why Are Authorization Policies Still Needed After Enabling mTLS?

In a microservices architecture, a single request typically traverses multiple components: frontend calls an API, the API calls a payment service, an order service calls an inventory store, a worker calls a message broker. Services may live in the same Kubernetes cluster, the same VPC, or span multiple clusters. Simply using private IP addresses, running in separate namespaces, or enabling **mutual TLS (mTLS)** does not mean **every service should be allowed to call every other service**.

**mTLS** primarily enables two connection endpoints to **authenticate each other's identity** and protect the **confidentiality/integrity of data in transit**. **Authorization policies** decide **which identity** may perform **which action** on **which service/resource**, under which conditions. A fully encrypted and authenticated connection can still be an **unauthorized** connection.

For example, `frontend` and `billing` both hold valid workload certificates issued by the same mesh CA. That proves only that they are mesh-authenticated workloads, **not that `frontend` is permitted to call `billing`'s refund API**. Without authorization policies, a compromised service can leverage valid mTLS channels to move laterally.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **authentication**, **mTLS peer identity**, **authorization**, and **auditing** in service-to-service communication.
2. Explain the provenance, scope, and trustworthiness of **workload identities** such as SPIFFE IDs/Kubernetes ServiceAccounts.
3. Identify the real **policy enforcement point** in sidecars, ambient meshes, gateways, and applications.
4. Model **subject–action–resource–context** decisions for internal APIs under least privilege.
5. Understand Istio's **`AuthorizationPolicy`** model and its relationship with **`PeerAuthentication`**, **`RequestAuthentication`**, and NetworkPolicy.
6. Analyze how **`ALLOW`, `DENY`, `CUSTOM`, and `AUDIT`** combine, including precedence and risky rule patterns.
7. Write policy templates restricting **service principal, namespace, HTTP method/path, and port**; distinguish L4 vs. L7 controls.
8. Spot risks from plaintext bypasses, unenrolled workloads, `hostNetwork`, shared service accounts, unrequired JWTs, and cross-cluster trust.
9. Test policies from **authorized and unauthorized sources**, backed by proxy, CNI, and application evidence.
10. Establish rollout, monitoring, incident response, and safe rollback runbooks when new policies cause errors.

Within the **Service mesh and mTLS** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic connects **segmentation, firewalls, VPNs, IDS/IPS, DNS, cloud/container networking, and transport protection** to **service-identity-based access decisions**. Mesh policies form one layer in a Zero Trust architecture and do not replace other defensive layers.

> **Example scope:** uses lab cluster `shop-lab`, services `frontend`, `orders`, `billing`, and simulated data. Istio configurations below are educational only and must be validated against your actual **Istio version, data plane mode, and CRDs** before deployment. Never apply `default-deny`, `STRICT`, or `DENY` policies to production without a change window, positive controls, rollback plan, and approval; never send test traffic to systems you do not control.

## 2. Four Distinct Questions: Connectivity, Authentication, Authorization, Auditing

Suppose service A calls `POST /v1/refunds` on service B:

| Control layer | Question | Example mechanism | What can be concluded? |
|---|---|---|---|
| **Network reachability** | Does A have a TCP path to B? | Routing, DNS, CNI NetworkPolicy, cloud firewall | A permitted network path exists or does not |
| **Transport authentication** | Which workload is B talking to? | mTLS certificates and identity validation | Peer holds an authenticated workload identity |
| **Authorization** | Is that peer allowed `POST /v1/refunds`? | Mesh `AuthorizationPolicy`, API gateway, app RBAC | Action is allowed/denied per policy |
| **Application/business authorization** | Are the specific user and transaction allowed to refund? | API tokens, user roles, record ownership, approval workflows | Permission on exact data/operation |
| **Audit/monitoring** | Who decided, where, and when? | Proxy decision logs, traces, app audit, policy revision | Evidence and investigability exist |

**Authentication does not grant permission.** Both `frontend-sa` and `payments-sa` can hold valid workload certificates, yet only `payments-sa` may call the refund endpoint. Conversely, allowing an IP or port does not prove which service is actually calling.

### 2.1. Which connection does mTLS protect?

~~~mermaid
flowchart LR
    subgraph A["Pod frontend"]
        FA["Application A"]
        PA["Mesh proxy / dataplane A"]
    end
    subgraph B["Pod orders"]
        PB["Mesh proxy / dataplane B"]
        OB["Application B"]
    end
    FA -->|"Local hop"| PA
    PA <-->|"mTLS: peer authentication + encryption"| PB
    PB -->|"Local hop"| OB
    POLICY["Authorization decision"] -. "Enforced at appropriate receiver" .-> PB
~~~

The diagram illustrates a **sidecar-style data plane**. Local app↔proxy hops are not necessarily TLS. In **ambient mesh**, enforcement points may be **ztunnel and/or waypoints**, with differing L4/L7 capabilities. Never treat a "mesh-enabled" label as proof that all flows traverse TLS/proxies and are governed.

### 2.2. AuthN and AuthZ require proper logical order

If a policy requires principal `cluster.local/ns/shop-lab/sa/frontend-sa`, the enforcement point must receive an **authenticated** peer identity—never inferred from arbitrary headers like `X-Service-Name: frontend`. Only with a valid identity source should it be matched against allowed principals.

If the service accepts plaintext along another path, mTLS identity may **not exist** there. A principal-based authorization policy must handle missing identities by **granting no special privilege**; meanwhile, **bypass paths** must be closed with network controls and accurate mesh config.

## 3. Subject – Action – Resource – Context Model

An easily reviewable policy should answer four questions:

| Element | Example | What to avoid |
|---|---|---|
| **Subject** | SPIFFE workload principal of `frontend-sa` | Trusting Pod names, ephemeral IPs, or spoofable HTTP headers |
| **Action** | `GET`, `POST`, gRPC method, or TCP connect to specific port | Allowing all HTTP methods or all ports unnecessarily |
| **Resource** | `orders` API `/v1/orders/*` or data service port | Applying one overly broad policy to all Pods |
| **Context** | Namespace, trust domain, verified JWT claims, request path, source namespace | Using unverified data or attributes absent on raw TCP |

**Lab business intent:**

~~~text
Frontend workload identity:
  cluster.local/ns/shop-lab/sa/frontend-sa

Orders workload identity:
  cluster.local/ns/shop-lab/sa/orders-sa

Billing workload identity:
  cluster.local/ns/shop-lab/sa/billing-sa

Desired:
  frontend -> orders  GET /v1/orders/*        ALLOW
  frontend -> billing POST /v1/refunds       DENY
  orders   -> billing POST /v1/charge        ALLOW
  unrelated workload -> orders              DENY
  orders   -> database via approved port    ALLOW by separate policy
~~~

This states **policy intent**, not an enforced configuration yet. Network routing might still let Pods reach each other's IPs; **mesh policies must decide allow/deny at the exact destination enforcement point**. If paths exist outside mesh proxies, CNI/host firewalls and the application must still defend them.

### 3.1. Applying least privilege

Never write a policy "every Pod in namespace `shop-lab` may call all `billing` endpoints" if only `orders` needs `POST /v1/charge`. A namespace can hold jobs, debugging Pods, legacy deployments, and various service accounts. **A namespace is an administrative scope**, not a sufficiently granular service identity for all tasks.

**Preferred approach:** allow only the exact workload principal, exact destination, exact port, and exact action. Inside the app, continue verifying user/business permissions (specific order, amount, refund eligibility).

### 3.2. From theoretical policy to real enforcement point

A YAML policy helps only when:

1. It is **accepted by the API server** in the appropriate namespace/scope.
2. Controllers/control plane **translate the policy** accurately to the data plane.
3. Requests **actually traverse a policy enforcement point** capable of evaluating the rule.
4. Workload identity is **cryptographically proved** via the required mechanism.
5. Rules **match** exact protocols, ports, methods, paths, and available attributes.
6. No **other ALLOW rule**, bypass path, or unintended permission model defeats the goal.
7. **Negative tests and telemetry** prove the outcome.

## 4. Workload Identity: What Makes a Service Trustworthy?

In a service mesh, certificates used for mTLS typically carry a **workload identity**, often modeled on **SPIFFE**. Example SPIFFE URI:

~~~text
spiffe://cluster.local/ns/shop-lab/sa/frontend-sa
~~~

This path represents an identity in **trust domain** `cluster.local`, tied to Kubernetes namespace `shop-lab` and service account `frontend-sa` per common Istio/Kubernetes convention. Mesh identity is **issued and verified** across a chain of components: workload enrollment, service account/token/attestation, CA, certificate distribution, and proxy TLS handshakes.

### 4.1. Certificates and identity

| Concept | Meaning |
|---|---|
| **Trust domain** | Identity scope and accepted trust anchors |
| **SPIFFE ID** | Workload identity URI, often encoding namespace/service account per deployment |
| **SVID** | Verifiable SPIFFE identity document, typically X.509-SVID; JWT-SVID also exists in SPIFFE |
| **CA / trust bundle** | Issues and verifies certificates per policy |
| **Workload attestation / enrollment** | How the platform binds identity to legitimate workloads |
| **Certificate rotation** | Renewing/replacing credentials to avoid expiry or prolonged misuse |
| **Policy principal** | Identity value compared by the authorization engine against allow/deny rules |

In Istio examples, `source.principals` generally omits the **`spiffe://`** prefix:

~~~yaml
principals:
  - cluster.local/ns/shop-lab/sa/frontend-sa
~~~

Do not confuse **SPIFFE URI syntax inside certificates** with **principal formatting in a specific product's policy API**. Verify exact syntax for your mesh/controller version.

### 4.2. A ServiceAccount does not uniquely identify a single Deployment

If two Deployments both run with `serviceAccountName: frontend-sa`, they can receive the same **workload principal** under standard Istio models. Service-account-based authorization **will not distinguish** them based on different Pod names or labels.

This is why you should:

- Assign **dedicated service accounts per workload/trust boundary**, avoiding sharing `default` across sensitive services.
- Restrict RBAC permissions to **create Pods or edit `serviceAccountName`** so unauthorized workloads cannot "assume" privileged identities.
- Protect node admission, service account tokens, CA/trust bundles, and certificate issuance.
- Assess whether identity issuance across multiple clusters/trust domains shares policies.

### 4.3. An authenticated principal is not an end-user identity

When `frontend` calls `orders`, mTLS authenticates the **`frontend` workload**; it does not directly prove which user is clicking in the browser. If the API needs user-level permissions, add **verified JWT/OIDC/session or identity context**; never forward user identity via unverified `X-User: admin` headers without a trusted authentication chain.

### 4.4. Trust domain aliases and multi-cluster

In multi-cluster or migration scenarios, two meshes/trust domains may require **federation or trust-domain aliases** depending on implementation. Expanding trust bundles lets a new set of workloads authenticate. Principal policies containing trust-domain strings must be reviewed so you do not inadvertently **trust an entire foreign domain** just to connect one service.

**Avoid wildcard principals across trust domains** when only one caller is intended. Designs must specify trust anchors, source identities, namespaces/service accounts, and how destinations verify them.

## 5. Threat Model: Which Services Could Abuse Valid Connections?

### 5.1. Trust boundary diagram

~~~mermaid
flowchart LR
    U["Internet user"] --> ING["Ingress gateway"]
    ING --> FE["Frontend workload"]
    FE --> ORD["Orders workload"]
    ORD --> BILL["Billing workload"]
    ORD --> DB["Data service"]
    UN["Unapproved Pod"] -. "Must not call Orders" .-> ORD
    FE -. "Must not call refund directly" .-> BILL
    P["Mesh identity / authorization"] -. "Enforced on data plane" .-> ORD
    P -. "Enforced on data plane" .-> BILL
    N["CNI / cloud firewall"] -. "Restrict bypass paths" .-> UN
~~~

Boundaries to examine:

1. **User → Ingress**: browser identity, WAF, public TLS, JWT/session.
2. **Ingress → Frontend**: ingress gateway principal and which auth context propagates.
3. **Frontend → Orders**: `frontend-sa` service identity verified by mTLS.
4. **Orders → Billing**: only `orders-sa` calls approved API/port per policy.
5. **Application → Database**: mesh policy if mesh supports that protocol, combined with network/database authentication.
6. **Control plane → data plane**: who can modify `AuthorizationPolicy`, `PeerAuthentication`, `ServiceAccount`, mesh config.
7. **Bypass paths**: uninjected Pods, `hostNetwork`, `NodePort`, external LBs, health probes, direct Pod IPs.

### 5.2. Threats and relevant policy controls

| Threat | Why mTLS alone is insufficient | Required controls |
|---|---|---|
| `frontend` calls refund endpoint | Frontend has a valid cert yet no right to refund | Destination authZ by principal + method/path; app-level authZ |
| Unrelated workload calls `orders` | Every mesh workload may hold a valid identity | Default deny + minimal ALLOW |
| Pod impersonates critical service account | Shared account or rights to deploy under another account | ServiceAccount ownership, RBAC/admission, workload identity |
| Unmeshed Pod calls backend directly | Lacks peer principal / skips proxy | STRICT mTLS where applicable, CNI/network firewalls, bypass tests |
| Valid JWT with insufficient scope | JWT authenticates user without granting business rights | Claims validation, scope/role policies, app authorization |
| GET-only API permits POST | Rule checks only service identity/port | L7 method/path rules where dataplane supports |
| TCP protocol treated like HTTP | Methods/paths do not exist on raw TCP | L4 port/principal policies, port-specific DENY |
| Compromised proxy/gateway | Proxy holds broad identity/permissions | Hardening, separation, least privilege, logs |
| Overbroad multi-cluster trust | Workloads in foreign domains also authenticate | Scoped federation/trust aliases, explicit principals |
| Mesh policy not pushed to proxy | API object exists yet dataplane lacks update | Control-plane sync telemetry, policy inspection, canary |
| Another policy re-opens access | Additive ALLOW rules or namespace/root policies | Audit all applicable policies, test combinations |
| Overbroad Internet egress | Out-of-mesh targets lack inward mesh policies | CNI/cloud egress firewalls, gateways, DNS controls |

**Defensive goal:** contain **blast radius** when a workload is compromised, even if the attacker possesses a valid service certificate. Authorization policies do not eliminate all risk, yet cut unnecessary lateral paths.

## 6. Policy Enforcement Point: Where Is Policy Enforced?

A **Policy Enforcement Point (PEP)** receives authenticated attributes and enforces allow/deny decisions on traffic. In a mesh, the PEP can be:

- **Destination sidecar proxy** for inbound traffic to a workload.
- **Ingress/egress gateway** for boundary traffic.
- **Ambient dataplane** such as ztunnel (certain L4 controls) and waypoint (L7 controls when configured) per version and feature support.
- **Application** for per-resource business authorization.
- **CNI/firewall** for L3/L4 connection restrictions.

### 6.1. Data plane path and decision points

~~~mermaid
flowchart TD
    REQ["Request from workload A"] --> T{"Does request traverse PEP?"}
    T -- "No" --> GAP["Mesh policy may not apply"]
    T -- "Yes" --> ID{"Required identity/attributes verified?"}
    ID -- "No" --> NO["Grant no special rights / deny per policy"]
    ID -- "Yes" --> MATCH{"Does policy permit action and target?"}
    MATCH -- "No" --> DENY["DENY + telemetry"]
    MATCH -- "Yes" --> APP["Forward to application workload"]
    APP --> AUTHZ["Application authz on specific data"]
~~~

**Critical:** a destination proxy policy cannot guard a path **that bypasses the destination proxy**. Verify **workload enrollment, iptables/eBPF redirection, ambient interception, host networking, VMs/non-Pod targets, direct traffic**, and port/protocol exceptions.

### 6.2. Sidecar and ambient are not fully equivalent

| Criterion | Typical sidecar mesh | Ambient mesh per supported design |
|---|---|---|
| Interception point | Sidecar proxy co-located with Pod | L4 node proxy/ztunnel and optionally L7 waypoint |
| Identity source | Workload cert/mTLS via mesh CA | Workload identity with secure transport per ambient mechanism |
| L4 authorization | Enforced at supporting dataplane | Enforced at ztunnel/L4 point |
| HTTP L7 authorization | Destination sidecar/gateway seeing decrypted HTTP | Needs supporting L7 waypoint and proper policy attachment |
| Policy targeting | Namespace/workload selectors and control-plane config | May use different attachments/`targetRefs` per version |
| Bypasses to check | Uninjected Pods, excluded ports, host networking | Uncaptured traffic, waypoint enrollment, direct paths |

**Never assume an `AuthorizationPolicy` with `methods`/`paths` will automatically be enforced by L4 ztunnel.** In ambient mode, know whether a rule is L4 or L7 and whether a waypoint handles that traffic. Features and `targetRefs` syntax evolve across versions; always check documentation and capabilities of your exact dataplane.

### 6.3. Application-layer permissions remain mandatory

Even when the destination proxy lets `orders-sa` call `POST /v1/charge`, the billing app must verify:

- Is token/user/order context valid and authenticated?
- Is the order in a valid state to be charged?
- Do tenant, currency, amount, and idempotency key match?
- Is the caller permitted to refund or cancel that specific record?

Mesh authorization **does not understand full business rules** without an application/policy engine. Writing an HTTP `POST` rule does not replace resource-owner checks.

## 7. Identity Sources and Request Attributes

| Data source | How obtained | Where to use in policy | Risk |
|---|---|---|---|
| **mTLS source principal** | Verified from peer cert/mesh identity | Service-to-service allowlists, workload-level policies | Absent on plaintext or unmeshed workloads |
| **Source namespace** | Derived from mesh identity per implementation | Limiting workload groups/zones | Broader than a single service account |
| **ServiceAccount** | Principal mapping per workload identity | Least privilege by service identity | Shared accounts merge privileges |
| **Source IP** | Peer IP at PEP | Supporting network rules, network logs | NAT/proxies alter source; IP spoofing/trust boundaries |
| **HTTP method/path** | Parsed from request by L7 PEP | HTTP/gRPC L7 authorization | Absent on raw TCP; normalization differs from app |
| **JWT request principal** | Verified from JWT when authN configured | End-user/client token checks at gateway/destination | Does not prove workload mTLS; requires explicit requirement |
| **JWT claims** | Attributes from verified token | Scoped/role/tenant policy hints | Overbroad claims, token forwarding, or wrong audience |
| **SNI/Host** | TLS/HTTP routing attributes | Hostname routing and certain gateway policies | Host header is client-supplied, differs from cert identity |
| **Custom identity headers** | Emitted by ingress/auth proxy per contract | Only with proven source and no bypass | Spoofed headers if clients connect directly |

### 7.1. Two identity levels cannot substitute for each other

An HTTPS request from a browser via ingress to an API may carry:

~~~text
Transport peer at API:
  principal = cluster.local/ns/ingress-system/sa/ingress-gateway-sa

Application user:
  JWT subject = user-12345, verified issuer/audience

Requested action:
  GET /v1/orders/987
~~~

The mesh principal is the **ingress gateway**, not `user-12345`. You need **both a policy letting the ingress gateway call the API** and **user authorization to access order 987**. Never copy JWT `sub` into a mesh principal or treat mTLS as proving browser identity.

### 7.2. Do not substitute IP addresses or headers for cert identity

Traffic traversing Services, sidecars, NAT, CNIs, and egress gateways changes observed source IPs. HTTP headers like `X-Forwarded-For`, `X-Service-Identity`, or `X-Authenticated-User` can be spoofed if edges fail to normalize them. For service-to-service meshes, **mTLS-derived principals** are far stronger than unauthenticated header strings. Use trusted headers only with **clear contracts and zero bypass**, never as default trust.

### 7.3. Verify trust domains and audiences separately

A workload certificate trusted by the mesh CA does not make a JWT from any issuer valid. Likewise, a validly signed JWT does not prove it matches **the right audience and purpose** unless authorization checks. Reason about both trust systems independently, then combine per policy requirements.

## 8. How to Read Istio `AuthorizationPolicy`

Istio exposes the `AuthorizationPolicy` custom resource in its security API. Key fields include:

| Field | Meaning | Common pitfall |
|---|---|---|
| `metadata.namespace` | Owning namespace | Scope may follow **mesh root namespace** rules or special attachments |
| `spec.selector` | Selects workloads by Pod labels per policy semantics | Labels are not cryptographic identity; inapplicable to some ambient waypoints |
| `spec.targetRefs` | Attaches policy to supported objects like Service/Gateway per version/implementation | Not directly equivalent to `selector`; check release/support |
| `spec.action` | `ALLOW`, `DENY`, `CUSTOM`, `AUDIT` per function | Order is never determined by YAML file order |
| `spec.rules` | One or more matchable conditions | **No rules** differs completely from an empty rule `{}` |
| `from.source` | Source identity and origin conditions | `principals`, `namespaces` require trusted identity |
| `to.operation` | Ports, HTTP methods/paths/hosts depending on protocol | HTTP attributes absent on raw TCP |
| `when` | Extra attribute conditions, e.g., verified JWT claims | Helpful only when the attribute exists and is trustworthy |

### 8.1. Rule structure: AND vs. OR

A helpful mental model:

~~~text
Policy:
  rules: [rule1, rule2]                  -> rule1 OR rule2

Inside a rule:
  from: [source1, source2]              -> source1 OR source2
  to: [operation1, operation2]         -> operation1 OR operation2
  when: [condition1, condition2]       -> condition1 AND condition2

Matching a rule requires:
  matching source AND operation AND any when conditions
  (the fields that are present in that rule)
~~~

**A multi-value array within the same property** such as `methods: ["GET", "HEAD"]` matches any value in the list. Fields prefixed with `not...` perform exclusions per schema; avoid overly complex negation logic before testing.

### 8.2. Policy evaluation: `CUSTOM`, `DENY`, `ALLOW`, and `AUDIT`

In Istio's authorization model, the practical evaluation order is:

1. Applicable **`CUSTOM`** policies may invoke an external authorization provider; if denied, the request is denied per extension semantics.
2. If an applicable **`DENY`** policy matches, the request is denied regardless of any ALLOW rules.
3. If **no ALLOW policy applies**, the request is not blocked by the ALLOW layer by default (it may still be blocked by mTLS/DENY/CUSTOM/firewall/app).
4. If **at least one ALLOW policy applies**, the request must match at least one ALLOW rule to pass the ALLOW layer; otherwise it is denied.
5. **`AUDIT`** marks matching requests for auditing per dataplane/telemetry capabilities, **without blocking** traffic.

~~~mermaid
flowchart TD
    R["Request arrives at PEP"] --> C{"Applicable CUSTOM policy allows?"}
    C -- "No" --> X["Reject"]
    C -- "Yes / not applicable" --> D{"Any DENY rule matches?"}
    D -- "Yes" --> X
    D -- "No" --> A{"Any ALLOW policy applies?"}
    A -- "No" --> OK["Not blocked by ALLOW layer"]
    A -- "Yes" --> M{"Matches at least one ALLOW rule?"}
    M -- "No" --> X
    M -- "Yes" --> OK
    OK --> APP["App continues business authn/authz"]
~~~

**`AUDIT` is not a sequential allow/deny gate in the flowchart.** Logging/telemetry can run alongside depending on product capabilities. Actual outcomes also depend on other layers and dataplane/version settings.

### 8.3. Empty policies: two completely different forms

~~~yaml
# Example Istio ALLOW policy with no rules:
# Within selected workload scope, zero ALLOW rules match from this policy.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: default-deny-example
  namespace: shop-lab
spec: {}
~~~

When **only this ALLOW policy applies**, requests match zero rules and are blocked by the ALLOW layer. However, if **another ALLOW policy** also targets the workload and matches, that rule still allows traffic because ALLOW rules are **additive**. Never mistake a default-deny ALLOW policy for a vetoing DENY.

Conversely:

~~~yaml
# ANTI-PATTERN: rule {} generally matches every request in policy scope.
# DO NOT APPLY in production.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: allow-all-example
  namespace: shop-lab
spec:
  action: ALLOW
  rules:
    - {}
~~~

The second policy contains one **empty rule**, matching every request within that policy's scope; misusing it opens wide access. Likewise, a `DENY` policy with `rules: - {}` can **deny all requests** in scope. Code reviews and tests must catch these distinctions rather than guessing from resource names.

## 9. `PeerAuthentication STRICT`: Securing the Transport Authentication Layer

Istio `PeerAuthentication` configures inbound mTLS mode for workloads within scope. A lab example:

~~~yaml
# LAB: can break all non-mesh/non-mTLS callers.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: shop-lab
spec:
  mtls:
    mode: STRICT
~~~

In supported Istio sidecar/workload configs, `STRICT` requires inbound mesh-dataplane connections to **use valid mTLS**. This ensures policies referencing `source.principals` have verified peer identities, without **creating an allowlist** per service.

### 9.1. Distinguishing mTLS modes

| Mode | Intent | Things to watch |
|---|---|---|
| **STRICT** | Accepts only inbound mTLS per dataplane/policy support | Unmeshed callers or invalid TLS fail |
| **PERMISSIVE** | Accepts both mTLS and plaintext contextually | Plaintext requests **lack peer principals** |
| **DISABLE** | Disables mTLS within applied scope | Unsuitable for identity-based mTLS authZ lacking another auth source |
| **UNSET** | Inherits policy from appropriate parent scope | Must check inherited policies and effective mode |

### 9.2. `STRICT` does not replace authorization policies

~~~text
Frontend        -> Orders : mTLS OK
Unknown mesh SA -> Orders : mTLS OK, identity still valid

If Orders has no ALLOW restriction / suitable DENY:
  Unknown workload can pass mesh to application.

If Orders ALLOWs only frontend-sa:
  Unknown workload is blocked despite holding a valid mTLS certificate.
~~~

This is the difference between **"I know who is calling"** and **"I permit that identity to perform this."**

### 9.3. Compatibility during `STRICT` rollout

Before migrating from `PERMISSIVE` to `STRICT`:

- Inventory callers: meshed workloads, gateways, batch jobs, probes, VMs, cross-cluster clients.
- Verify **client TLS origination** and trust bundles; a destination cannot force an unmeshed caller to speak Istio mTLS.
- Classify traffic excluded from mesh interception, special ports, and health probes.
- Test positive flows from trusted services and negative flows from non-mTLS callers.
- Prepare canary/rollback; monitor TLS handshake errors, 503/connection resets, and SLOs.
- Verify policies apply to the **exact workload mode**; in ambient, verify L4 behavior and version limits.

Never apply namespace-wide STRICT in production just to "turn security on fast." It can sever dependencies if callers are incompatible.

## 10. `AuthorizationPolicy ALLOW` by Principal, Port, and Action

Assume namespace `shop-lab` runs HTTP workload `orders` on port 8080, and `frontend` uses dedicated service account `frontend-sa`. Intent: only that service may send `GET` to the orders API.

### 10.1. First set a policy baseline

~~~yaml
# LAB: ALLOW policy with no rules - establishes ALLOW-layer isolation for namespace.
# Do not apply to production before allow rules exist for valid dependencies.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: namespace-default-deny
  namespace: shop-lab
spec: {}
~~~

When a workload in this namespace matches no applicable ALLOW rule, requests fail at the authorization layer. However, **this is not a vetoing DENY**: other ALLOW policies can still open flows. Check **root-namespace policies, selectors, and `targetRefs` policies** across data planes.

### 10.2. Allow one workload principal to call a set of routes

~~~yaml
# LAB ONLY: sidecar-style Istio AuthorizationPolicy example.
# Verify controller/version, workload labels, mesh identity, and real ports.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-allow-frontend-read
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/shop-lab/sa/frontend-sa
      to:
        - operation:
            methods:
              - GET
            paths:
              - /v1/orders
              - /v1/orders/*
            ports:
              - "8080"
~~~

**Read conditions carefully:**

- `selector.matchLabels.app: orders` selects **destination workloads** with matching labels in namespace scope per supported sidecar model.
- `source.principals` requires an **mTLS-verified peer identity** matching `frontend-sa`, not a Pod merely named `frontend*`.
- `methods: GET` restricts HTTP methods without allowing `POST`, `PUT`, or `DELETE`.
- `paths` restricts **HTTP paths** per Istio/proxy normalization/matching; test percent-encoding, slashes, and path transforms.
- `ports: ["8080"]` is the **destination workload port at the PEP**, not necessarily the Service port/public LB port.

If the orders API uses `Service port 80 → targetPort 8080`, evaluate rules by the **destination port observed by Envoy/PEP**, rather than copying Ingress port 443. Never guess internal ports from port names.

### 10.3. Separate policy for Billing

~~~yaml
# LAB: only orders-sa may call POST /v1/charge on Billing.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: billing-allow-charge-from-orders
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: billing
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/shop-lab/sa/orders-sa
      to:
        - operation:
            methods:
              - POST
            paths:
              - /v1/charge
            ports:
              - "9090"
~~~

**Expected outcome:** a properly mTLS-authenticated `orders-sa` workload can call this endpoint, while `frontend-sa` cannot because no ALLOW rule permits it on billing. Still, **check all other ALLOW policies targeting billing**; an existing broad rule can defeat least privilege.

### 10.4. Health probes, monitoring, and debugging

Never default to opening `GET /healthz` to **every principal** just to keep readiness working. Kubelet probes, sidecars, node agents, and monitoring follow different paths/enforcement points depending on mesh/CNI/Pod. Check **probe rewrites, excluded ports, and monitoring identities** to create exact exceptions rather than disabling authorization.

### 10.5. In ambient mesh, policy attachment differs

For workloads handled via **ambient ztunnel/waypoint**, L7 policies must attach to the **right waypoint/Service/target** per version semantics. Using the sidecar `selector` example above **does not guarantee** methods/paths are enforced by an L4-only ztunnel. Test against the real mode rather than matching YAML against sidecar templates.

## 11. `DENY` Policies: A Veto Layer for Prohibited Actions

While default-deny plus explicit ALLOW rules effectively achieve least privilege, some environments need **explicit DENY** for admin ports, sensitive methods, or banned sources to stop another ALLOW policy from opening them by mistake. In Istio, a **matching DENY rule overrides** ALLOW rules.

### 11.1. Example blocking an admin port on an API workload

~~~yaml
# LAB: DENY traffic to port 9000 on orders.
# Port 9000 is hypothetical; verify real ports before use.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-deny-admin-port
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: DENY
  rules:
    - to:
        - operation:
            ports:
              - "9000"
~~~

This policy **denies requests traversing `orders`' PEP to port 9000** per supported implementation without inspecting HTTP content. Never place a port serving live business APIs into DENY without impact review and testing.

### 11.2. Why can `DENY` on HTTP paths break raw TCP?

Attributes like `methods` and `paths` do not exist on **raw TCP**. Per Istio semantics, when a **`DENY` policy** uses HTTP attributes on a TCP request lacking those attributes, missing fields can be **treated as matching in a DENY context**. That can make a DENY far broader than intended.

~~~yaml
# ANTI-PATTERN: DENY on HTTP method WITHOUT scoping ports.
# Can unintentionally impact raw TCP connections; do not apply.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: unsafe-deny-post-without-port
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: DENY
  rules:
    - to:
        - operation:
            methods:
              - POST
~~~

If your target is strictly HTTP port 8080, **scope the port explicitly** and test across all workload listeners/protocols:

~~~yaml
# LAB: scope DENY to the port designed for HTTP.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-deny-post-on-http-port
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: DENY
  rules:
    - to:
        - operation:
            ports:
              - "8080"
            methods:
              - POST
~~~

**Important:** the last sample blocks **every HTTP POST to `orders:8080`**, including legitimate POSTs, and must be tailored to real requirements. Do not copy verbatim as a production policy. For other TCP ports, test that they **are not unintentionally blocked**.

### 11.3. Relationship with `ALLOW` policies

~~~text
Rule ALLOW:
  frontend-sa -> orders GET /v1/orders/* : ALLOW

Rule DENY:
  * -> orders port 9000                 : DENY

Evaluation:
  frontend-sa GET on 8080  : May ALLOW if no other policy denies
  frontend-sa to port 9000 : DENY even if another broad ALLOW exists
  unknown-sa GET on 8080   : DENY when applicable ALLOW policies exist
~~~

Policy evaluation must inspect **all effective policies**, not a single manifest. Root namespaces, namespace-local rules, `selector`/`targetRefs`, and attachment semantics can alter effective scope from what a reviewer expects.

## 12. JWT Request Authentication Differs from Peer mTLS Identity

For APIs needing to verify **user or client tokens**, Istio provides `RequestAuthentication` to validate JWTs on requests at selected workloads. However, **configuring JWT validation alone does not force every request to carry a token**.

### 12.1. `RequestAuthentication` example for an endpoint accepting user tokens

~~~yaml
# LAB: issuer/JWKS are hypothetical URLs with no live service.
# JWTs must be issued by an issuer with valid keys/trust.
apiVersion: security.istio.io/v1
kind: RequestAuthentication
metadata:
  name: orders-jwt
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  jwtRules:
    - issuer: https://id.lab.example.test/
      jwksUri: https://id.lab.example.test/.well-known/jwks.json
      audiences:
        - orders-api
~~~

When a JWT is supplied where policy looks for it and fails signature, expiry, issuer, or audience checks, the dataplane rejects per authentication rules. Yet **requests presenting no JWT at all** can still pass `RequestAuthentication` without a rule mandating JWTs.

### 12.2. Requiring a verified JWT for a route

~~~yaml
# LAB: require BOTH ingress workload principal and JWT request principal
# on HTTP GET /v1/orders/*; depends on actual ingress/backend topology.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-require-ingress-and-jwt
  namespace: shop-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/ingress-system/sa/ingress-gateway-sa
            requestPrincipals:
              - "*"
      to:
        - operation:
            methods:
              - GET
            paths:
              - /v1/orders/*
            ports:
              - "8080"
~~~

In the example, both **mTLS workload principal** and **JWT request principal** must be present for the rule to match. However:

- `requestPrincipals: ["*"]` proves mainly that **some configured JWT was validated**; it does not show the user may read every order.
- Another **ALLOW policy** targeting `orders` could admit the same request **without requiring a JWT**. To consider a route "JWT-mandatory," audit **all ALLOW policies** and bypass/PEP paths.
- JWT issuer/JWKS must be real, with controlled key rotation/availability and audiences; the example uses a placeholder domain.
- An ingress may **authenticate users first** and pass identity differently; do not mix two architectures without an explicit design.

### 12.3. When to use claim-based authorization?

A policy can evaluate verified claims, e.g., `request.auth.claims[role]`, depending on dataplane support and token structure. However:

- Role/scope claims may not capture **permission on a specific order**.
- Multi-tenant APIs must check tenant ID from a trusted source mapped to real resources.
- Tokens for a different audience must never substitute for workload certificates.
- User JWTs forwarded across services need propagation and replay controls per threat model.

If policies need dynamic logic—amounts, per-order roles, transaction states—the **application or an external authorization service** fits better than simple method/path matching.

## 13. `CUSTOM` and `AUDIT`: Extending Decisions Without Dropping Trust Boundaries

### 13.1. `CUSTOM` external authorization

Istio's `CUSTOM` action integrates a pre-configured **external authorization provider** in the mesh (such as a token/permission verification service in supported setups). It is not generic syntax to call arbitrary URLs directly from `AuthorizationPolicy` without provider configuration.

~~~mermaid
flowchart LR
    C["Caller"] --> P["Destination proxy/PEP"]
    P -->|"Authorization check"| EXT["Configured external authorization provider"]
    EXT -->|"Allow/Deny"| P
    P -->|"If permitted across all layers"| APP["Backend application"]
~~~

When using external authZ, check:

1. **Provider identity and connection:** how does the proxy call the provider, and are TLS/mTLS and CA trust enforced?
2. **Data exposure:** which methods/paths/headers/identities does the provider see, and could credentials leak?
3. **Never trust spoofed headers:** the external service must separate verified mTLS/JWT identities from self-declared values.
4. **Timeouts/circuit breaking:** when the provider is slow or down, does it fail-open or fail-closed as designed?
5. **Caching:** token/claims and resource permissions change; set proper TTLs/invalidation.
6. **Rate/availability:** external authZ can become a central bottleneck; maintain HA, metrics, and service protection.
7. **Policy combination:** `CUSTOM` allowing does **not override** a matching `DENY` policy; evaluate the entire chain.

**Never apply** a `CUSTOM` YAML referencing a nonexistent provider expecting the mesh to create one automatically. Exact configs vary by Istio release/extension provider and dataplane type.

### 13.2. `AUDIT` is not "DENY but log only"

An `AUDIT` policy **marks matching requests for auditing** per configured dataplane/logging support. It **does not deny** requests like `DENY` and provides no protection if YAML is added while telemetry is off.

During rollout simulation, **telemetry and audit policies** can measure candidate requests before tightening ALLOW, yet **should not be mistaken for a complete shadow-mode equivalent** of complex DENY rules unless explicitly supported. Verify log evidence and rule matching.

### 13.3. Decisions go beyond allow/deny

Beyond the verdict, systems should record:

- Verified source workload identity, not just IP.
- Destination service, port, route, and policy name/revision.
- Which layer denied: mTLS handshake, mesh authorization, CNI, external authZ, or application.
- Token user principal where logging is permitted, **never logging raw tokens**.
- Cross-hop trace/request IDs, UTC timestamps, and data confidence.

**Seeing HTTP 403 does not prove Istio `AuthorizationPolicy` denied it.** 403s can originate from Envoy, external auth services, or backend apps. Pinpoint the PEP and exact log/response metadata.

## 14. L4 and L7: Controlling TCP Differs from HTTP/gRPC

### 14.1. L4 policy

At L4, attributes can include verified peer principal, namespace, and destination port. Flows like PostgreSQL, Redis, Kafka, or proprietary TCP protocols **lack HTTP methods/paths**, unless handled by a protocol-aware proxy supporting corresponding attributes.

For instance, allowing only `orders-sa` to reach database TCP/5432 is an **L4/mTLS identity policy**, yet the database still needs **account authentication, SQL permissions, and its own TLS**. Never protect a TCP port with an HTTP path rule merely because both sit inside the mesh.

### 14.2. L7 policy

For HTTP/HTTP2, proxies can inspect `method`, normalized `path`, `host`, selected headers, and verified token claims. This permits constraints like:

~~~text
frontend-sa -> GET /v1/orders/*     ALLOW
frontend-sa -> POST /v1/refunds     DENY
orders-sa   -> POST /v1/charge      ALLOW
~~~

Yet L7 matching does not replace resource-level app authorization: `GET /v1/orders/987` may be a valid endpoint, yet only the authorized user may read order 987.

### 14.3. gRPC method names and routes

gRPC typically runs over HTTP/2, encoding methods into paths such as:

~~~text
/package.Service/Method
~~~

An L7 HTTP/2-capable mesh can enforce authorization by matching paths or metadata. However, **gRPC method/path parsing**, HTTP transcoding, gateway rewrites, and traffic classification depend on proxy/data plane behavior. If the proxy misclassifies traffic as raw TCP, `methods`/`paths` rules fail to match or trigger unexpected denials.

### 14.4. Path normalization and L7 mismatches

Proxies may normalize percent-encoding, slashes, dot segments, or case per config, while apps/frameworks parse paths under different rules. When matching path rules, test:

- Trailing slashes, empty segments, prefixed vs. unprefixed paths.
- URL encoding/decoding, special characters, Unicode where present.
- Reverse proxy path rewrites, gRPC transcoding, and HTTP/2 `:path`.
- Port classification as HTTP, HTTP2/gRPC, or TCP.

**Never build an allowlist with a broad wildcard path assuming controller and backend parse identically.** Test at actual runtime rather than reading YAML alone.

## 15. Policy Scope, Tenancy, and Who Can Modify Policies

A policy is only as safe as **who can create and edit it**, and whether the right data plane receives and enforces it. In Kubernetes, `AuthorizationPolicy` is a custom resource; mutation rights belong to **Kubernetes RBAC/admission**, not the mesh authorization rules themselves.

### 15.1. Namespace policy vs. mesh-wide policy

Istio supports different policy scopes:

- Policies in an app namespace with matching selectors typically target **selected workloads**.
- Policies in the **mesh root namespace** can apply mesh-wide per implementation semantics.
- `selector` and `targetRefs` have different behaviors, selected targets, and support levels, notably with **gateways/ambient waypoints**.
- Multi-scope policies stack; final decisions cannot be inferred from **one** YAML object in isolation.

**Never treat a policy's namespace as proof it applies to only one Service.** Check target workloads, labels, root namespace, controller version, and pushed dataplane configs.

### 15.2. Who holds what permissions?

| Actor | Required permissions | Permissions to restrict |
|---|---|---|
| **Platform/mesh administrator** | Manage mesh CA, control plane, trust domain, global policies, gateways | Do not grant by default to app developers |
| **Security policy owner** | Define baseline denies, exceptions, policy reviews | No blanket rights to modify all workload code unnecessarily |
| **Application team** | Propose ALLOWs for team-owned workloads | Cannot modify other tenants' policies, root namespace, or trust configs |
| **CI/GitOps pipeline** | Deploy to scoped namespaces/objects after approval | Never use shared `cluster-admin` tokens |
| **Workload** | Use only its own service account/identity | Cannot update `AuthorizationPolicy`/`PeerAuthentication` |
| **Auditor/SOC** | Read effective policies, logs, and change history | Never needs private keys or raw JWT secrets |

### 15.3. Specific risk of Pod deployment permissions

If team A can create a Pod with `serviceAccountName` belonging to an identity team B is allowed to call, principal-based mesh policies **cannot separate the two Deployments**. Kubernetes RBAC and admission must restrict **privileged service account usage** by design, and avoid shared service accounts granting broad access across trust boundaries.

**Never treat `metadata.labels.app: orders` as an identity certificate.** Labels select which workloads receive a policy; peer identity must be verified via mTLS or an accepted mechanism. Any actor able to edit labels can alter **which policy scope applies** unless checked by admission/ownership.

### 15.4. Do not infer effect from resource names

A policy named `deny-all` may hold broad ALLOW rules; one named `only-frontend` may fail to match due to label changes. Assess based on **`spec`, `selector`, `targetRefs`, `action`, `rules`, and effective dataplane config**, never YAML names or descriptive annotations.

## 16. Ingress Gateways, External Callers, and Propagated Identity

### 16.1. An API's caller may be the gateway, not the frontend

In a flow:

~~~text
User browser
  -> Public CDN/WAF
  -> Ingress gateway
  -> Orders API
~~~

Orders' destination proxy may see the mTLS peer as the **ingress gateway service account**, if ingress→Orders uses mesh mTLS and the gateway holds that identity. It **does not automatically see** the browser's SPIFFE identity or frontend's identity if frontend is not on that hop.

Policies letting Orders accept gateway traffic must:

- Put the **gateway principal** in scope for the right routes.
- Validate **user JWT/session** at gateway/Orders per design and prevent header spoofing.
- Block **gateway-bypassing paths** from other Pods via NetworkPolicy or backend authorization.
- Never grant user A's rights to user B merely because both share the ingress principal.

### 16.2. Forwarded identity headers and trust boundaries

Some ingress/authentication gateways forward `X-Authenticated-User`, `X-User-Id`, or custom headers. Those values are **plain HTTP data** unless:

1. The gateway authenticated the user via a trusted source (token/session).
2. The gateway **strips/overwrites** client-supplied headers.
3. The backend accepts connections only from the **mTLS-verified gateway identity** or an unbypassable path.
4. The backend has no alternate path accepting forged headers.
5. The system scopes user claims and enforces app-level authorization.

Without all five, clients can impersonate users by injecting familiar header names.

### 16.3. External auth service pattern

If the gateway calls an external auth service to validate users before forwarding to APIs, secure **gateway→auth service** with appropriate policy/TLS and define failure behavior. **Permitting the auth service to make decisions** does not mean **every request passing the gateway may access every resource**. Verify gateway routing, API authorization, and connections to the auth service itself.

## 17. Mesh Bypass Paths: Networking Remains a Mandatory Defense Layer

`AuthorizationPolicy` acts only where traffic is **actually intercepted and policies execute**. Paths to audit:

| Path | Why mesh policies may not fully protect | Required controls |
|---|---|---|
| Pod lacking mesh enrollment/injection | No proxy or secure dataplane in path | Admission, STRICT at destination, CNI firewall |
| Pod with `hostNetwork: true` | Network path differs from normal Pod networking | Node firewalls, CNI host policies, restrict `hostNetwork` |
| Port excluded from interception | Traffic reaches app directly | Review excluded ports, app auth, NetworkPolicy |
| Sidecar/waypoint out of sync | Policy remains in control plane, proxy lacks update | Sync status, config inspection, canaries |
| Ambient lacking proper waypoint | L4-only PEP cannot enforce HTTP method/path as expected | Proper enrollment/`targetRef`, L7 tests |
| Direct Pod IP/ClusterIP from other workloads | Skips ingress gateway, may lack edge auth layer | Destination mesh policy, CNI policy, app authZ |
| Alternate NodePort/public LoadBalancer | Bypasses intended route/WAF | Cloud SG/NSG, LB inventory, gateway authN |
| Out-of-mesh VM/legacy service | Lacks SVID/compatible mesh transport | Workload enrollment, dedicated gateway, network ACLs |
| Local app→sidecar/loopback | Many local hops skip TLS | Pod trust model, app/process isolation, least privilege |
| Direct Internet egress | External targets run no mesh PEP | Egress firewall/proxy, DNS policy, identity |

### 17.1. CNI NetworkPolicy and mesh authorization complement each other

**Kubernetes NetworkPolicy** restricts Pod-level ingress/egress when enforced by the CNI. **Mesh `AuthorizationPolicy`** restricts **workload principals and HTTP methods/paths** at the right PEP. **Application authorization** protects users and concrete resources.

~~~mermaid
flowchart TD
    A["Caller Pod"] --> N{"CNI / network policy allows flow?"}
    N -- "Deny" --> X["No connection"]
    N -- "Allow" --> T{"mTLS authenticates peer?"}
    T -- "No" --> X
    T -- "Yes" --> M{"Mesh authz allows action?"}
    M -- "No" --> X
    M -- "Yes" --> B{"App authz allows user/resource?"}
    B -- "No" --> X
    B -- "Yes" --> OK["Execute operation"]
~~~

This diagram shows **logical conditions to satisfy**, not fixed packet-processing order across all CNIs/meshes. Firewalls may drop before TLS, or proxies may sit elsewhere.

### 17.2. Intended database policy

~~~text
Network layer:
  Only orders Pod/service identity may reach DB TCP/5432.

Mesh layer (if DB traffic traverses a supporting PEP):
  Only mTLS principal orders-sa may connect to DB listener.

Database layer:
  Valid DB authentication, role limited to required SQL permissions.

Operational layer:
  TLS hostname/CA, query/role audits, secrets rotation, and flow logs.
~~~

When a DB is a managed cloud service **outside the mesh**, a destination mesh policy **does not exist**. Place egress restrictions at source/gateway/network, and verify TLS/database credentials to the cloud endpoint.

### 17.3. Egress policies do not automatically block all Internet paths

Declaring a service registry, `ServiceEntry`, or egress gateway **does not guarantee all Pod traffic traverses the gateway** if apps have direct Internet routes or bypass interception. Preventing exfiltration requires combining:

- CNI egress deny/allowlists and host/cloud firewalls.
- Routing outbound traffic through properly designed egress gateways/proxies.
- DNS policies, private endpoints, and NAT/source IP inventory.
- Service identity and TLS certificate validation to partners.
- Positive/negative tests from real Pods and nodes, across both IPv4/IPv6.

**An egress gateway is a dataplane component, not magic that eliminates all network bypasses.**

## 18. Multi-Cluster, Federation, and Failover Authorization

When services span multiple clusters/regions, authorization must preserve **least privilege** even as identities and network paths shift:

~~~mermaid
flowchart LR
    A["Orders / Cluster A"] --> EG["East-west gateway"]
    EG --> WG["Ingress / Cluster B"]
    WG --> B["Billing / Cluster B"]
    I["Trust bundle / identity federation"] -. "Authenticates per policy" .-> WG
    P["Authorization at destination"] -. "Principal + action + port" .-> B
~~~

### 18.1. Three potentially distinct identities

- **Caller workload identity:** `Orders` in Cluster A.
- **Gateway identity:** east-west gateway if it terminates/re-originates TLS.
- **Destination workload identity:** `Billing` in Cluster B.

Know **which identity the destination PEP actually sees** under your topology. Never assume cross-cluster calls always preserve the original principal vs. showing the gateway principal. If a gateway terminates TLS and opens a new connection, authentication and assertion forwarding responsibilities must be explicitly designed.

### 18.2. Does an expanded trust bundle widen the trust surface?

Potentially. When Cluster B accepts Cluster A's CA/trust domain, more identities can authenticate. **Never grant access to an entire trust domain just because one workload in A needs to call B.** Authorization must specify exact principals and owned namespaces/service accounts, paired with issuer/CA constraints and rotation.

### 18.3. Policies during failover

When traffic shifts to Cluster B/DR region:

1. Does the destination PEP have the exact right policies?
2. Do DR gateways/proxies hold matching mTLS identities and CA trust?
3. Do service accounts/principals change across clusters/trust domains?
4. Do CNI/firewall return paths allow valid flows and block unauthorized sources?
5. Are JWT issuers/JWKS and external auth providers reachable?
6. Is there any **fail-open** fallback when an identity provider is unreachable?
7. Do audit logs correlate request IDs and policy revisions across clusters?

**An HTTP 200 from a DR region does not prove authZ still holds.** Re-run negative tests: unapproved principals, wrong methods/paths, missing JWTs, gateway bypass, and cross-namespace callers.

## 19. Observing Effective Policy with Read-Only Tools

**Principle:** an `AuthorizationPolicy` existing in the Kubernetes API **does not mean** workloads received and enforce it properly. Inspect **Pod identities, dataplane enrollment, policy resources, proxy config/sync, and decision logs**. Commands below illustrate **authorized lab clusters**, not runs on real systems.

### 19.1. First check kubecontext and workload identities

~~~bash
# Read-only: verify you are in the right lab cluster/namespace.
kubectl config current-context
kubectl get namespaces
kubectl get pods -n shop-lab -o wide --show-labels
kubectl get serviceaccounts -n shop-lab

# Inspect serviceAccountName and Pod UID to distinguish real workloads.
kubectl get pod ORDERS_POD -n shop-lab \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.serviceAccountName}{"\n"}{.metadata.labels}{"\n"}'

# Inspect Services/EndpointSlices rather than guessing from Service names.
kubectl get services -n shop-lab -o wide
kubectl get endpointslices -n shop-lab
~~~

Replace `ORDERS_POD` with an approved lab Pod. Output can reveal namespaces, nodes, Pod IPs, labels, and internal architecture; do not share publicly.

### 19.2. Read Istio security policies

~~~bash
# Read-only: requires matching Istio CRDs installed in cluster.
kubectl get authorizationpolicies.security.istio.io -A
kubectl get peerauthentications.security.istio.io -A
kubectl get requestauthentications.security.istio.io -A

# Inspect target policy and declared rules/selectors/ports.
kubectl describe authorizationpolicy orders-allow-frontend-read \
  -n shop-lab
kubectl get authorizationpolicy orders-allow-frontend-read \
  -n shop-lab -o yaml

# Inspect lab namespace PeerAuthentication.
kubectl get peerauthentication require-mtls -n shop-lab -o yaml
~~~

If CRDs are absent or the mesh uses **another product**, commands may fail with `the server doesn't have a resource type`; that is not automatically a CNI/network fault. Likewise, policies in other namespaces or root policies must be read together to determine **effective scope**.

### 19.3. Check whether the data plane received policies

On clusters running **Istio sidecar mode with a compatible CLI**:

~~~bash
# Read-only, depends on Istio/data-plane version:
# Check sync between control plane and proxies.
istioctl proxy-status

# Inspect listeners/configs on the lab Orders Pod proxy.
istioctl proxy-config listeners ORDERS_POD -n shop-lab
istioctl proxy-config clusters ORDERS_POD -n shop-lab
~~~

Options vary by version, permissions, and dataplane structure. For **ambient**, `proxy-config` on sidecarless Pods **may not apply**; use ztunnel/waypoint tools matching your exact version. **Never conclude a policy is enforced** merely because `istioctl proxy-status` looks synced; test allow/deny.

### 19.4. Check Kubernetes RBAC for policy editing rights

~~~bash
# SelfSubjectAccessReview: read-only check of current access rights.
kubectl auth can-i get authorizationpolicies.security.istio.io \
  -n shop-lab

# Check create/edit policy rights of the current lab identity.
kubectl auth can-i create authorizationpolicies.security.istio.io \
  -n shop-lab
kubectl auth can-i patch authorizationpolicies.security.istio.io \
  -n shop-lab
~~~

`kubectl auth can-i` **neither creates nor modifies policies**; it queries the API server about permissions. To check another CI identity's rights, use official impersonation/authorization mechanisms; never borrow tokens or bypass RBAC.

### 19.5. An HTTP test from the authorized caller Pod

~~~bash
# LAB ONLY, Pod already has curl and a read-only test endpoint.
# Request originates with the frontend Pod's identity/network context.
kubectl exec -n shop-lab FRONTEND_POD -- \
  curl --silent --show-error --max-time 5 \
  --output /dev/null --write-out '%{http_code}\n' \
  http://orders.shop-lab.svc.cluster.local:8080/v1/orders/test-only
~~~

Interpret results against **service, GET method, `frontend-sa` principal, TLS origination, endpoint readiness, and application behavior**. If HTTP 200 returns, verify via logs/proxy evidence that the request passed with the right identity rather than a bypass path. On 403/503, do not immediately assume a DENY rule: separate **mesh authZ, proxy upstream, CNI, mTLS, and application**.

### 19.6. Testing from an unauthorized caller

~~~bash
# LAB ONLY: UNAPPROVED_POD belongs to a ServiceAccount outside ALLOW.
kubectl exec -n shop-lab UNAPPROVED_POD -- \
  curl --silent --show-error --max-time 5 \
  --output /dev/null --write-out '%{http_code}\n' \
  http://orders.shop-lab.svc.cluster.local:8080/v1/orders/test-only
~~~

**PASS when** the destination PEP rejects due to principal mismatch with proxy/mesh telemetry proof. If the network or app is down, the result is only **INCONCLUSIVE**, unless proven directly at the enforcement point.

### 19.7. Commands that are NOT read-only

`kubectl apply`, `kubectl patch`, `kubectl delete`, `kubectl rollout restart`, changing `PeerAuthentication`, or removing sidecars all **mutate state**, risking outages or opening security boundaries. Run only under approved deployments with config diffs, canaries, tests, and rollbacks.

## 20. Service-to-Service Authorization Testing Matrix

Tests must prove both that **authorized services work** and **unauthorized callers fail due to the right policy**, not a down backend. Table entries are **proposed criteria**, not executed live runs.

| Test ID | Control | Method in authorized lab | PASS when |
|---|---|---|---|
| **IDN-01** | Source mTLS principal matches service account | Call from `frontend-sa` Pod, check proxy identity | Identity verified accurately |
| **IDN-02** | Wrong service account cannot impersonate | Call from `unapproved-sa` | Does not gain `frontend-sa` rights |
| **IDN-03** | ServiceAccounts not shared outside design | Audit Pod specs and RBAC | Each sensitive workload has an appropriate account |
| **TLS-01** | Destination enforces `STRICT` mTLS | Call from approved mesh caller | Valid mTLS channel, app receives properly |
| **TLS-02** | Plaintext caller rejected | Controlled unmeshed caller test | Blocked at right enforcement point |
| **TLS-03** | Invalid cert/trust rejected | Lab policy/trust validation | Wrong peer identity rejected |
| **ALLOW-01** | Frontend GET orders allowed | `GET /v1/orders/test-only` from `frontend` | Exact ALLOW rule matches |
| **ALLOW-02** | Unapproved Pod GET orders blocked | Same path from unapproved identity | Denied by authZ, positive control OK |
| **ALLOW-03** | Frontend cannot call billing | Controlled request to lab billing API | No matching ALLOW rule |
| **ALLOW-04** | Orders calls billing charge per policy | Sandbox test handler with no real money movement | Service identity and action allowed |
| **DENY-01** | Admin port protected | Connection test to lab admin port | DENIED despite other ALLOWs |
| **DENY-02** | DENY does not block out-of-scope TCP | Independent TCP service test | No unintended match |
| **DENY-03** | ALLOW and DENY precedence accurate | Combined policy review + test | DENY overrides when matched |
| **HTTP-01** | Disallowed method blocked | GET vs. POST on read-only test route | HTTP method rule enforces properly |
| **HTTP-02** | Disallowed path blocked | Host/path tests outside allowlist | Route not wider than policy |
| **HTTP-03** | Path normalization aligns with app | Slash/encoding tests in lab | Proxy/app path parsing cannot bypass |
| **JWT-01** | Missing JWT rejected when mandatory | Tokenless request | Denied despite valid mTLS peer |
| **JWT-02** | Bad signature/issuer/audience JWT rejected | Intentionally invalid lab token | No trusted request principal created |
| **JWT-03** | Valid user lacking resource rights rejected | App-level test on another tenant's order | API authZ denies record |
| **CUSTOM-01** | External auth service renders decision | Authorized test via provider | Accurate allow/deny and audit |
| **CUSTOM-02** | Provider failure follows fail policy | Lab outage simulation | No policy-violating fail-open |
| **BYPASS-01** | Unmeshed Pod cannot bypass | Traffic from unmeshed lab Pod | Cannot reach backend unauthorized |
| **BYPASS-02** | Direct Pod IP/ClusterIP keeps authZ | Call API bypassing gateway | PEP/app rejects unapproved callers |
| **BYPASS-03** | NodePort/`hostNetwork` cannot bypass | Listener/network review + restricted test | No path outside enforcement |
| **SCOPE-01** | Root/namespace policies do not widen ALLOW | Audit all applicable ALLOW policies | Least-privilege effective rules hold |
| **SCOPE-02** | Tenants cannot hijack principals/policies | RBAC/admission checks | Cannot abuse deploy rights for identity |
| **AMB-01** | Ambient L4 policy runs at ztunnel | Test real ambient capture path | L4 deny/allow by identity |
| **AMB-02** | Ambient L7 policy has matching waypoint | Verify attachment + method/path test | Never confuse L4 with L7 |
| **DR-01** | Failover preserves authZ | Repeat allow/deny in DR cluster | No trust/principal bypass |
| **OBS-01** | AuthZ logs include provenance | Correlate PEP logs/identity/policy revision | Source and verdict traceable |
| **OBS-02** | Logs do not expose credentials | Audit artifacts/log access | No tokens/keys/secrets printed |

### 20.1. Verdict rules

- **PASS:** evidence **simultaneously** shows positive flows reach the right app, negative flows are blocked by the **right PEP/policy**, source identity is verified, and no bypass paths exist.
- **FAIL:** an unlisted principal succeeds, wrong method/path succeeds, an unmeshed path bypasses, a DENY policy fails as designed, or another ALLOW opens excess access.
- **INCONCLUSIVE:** backend unready, DNS fails, missing certs, test ran from wrong account/namespace, missing logs, or cloud firewall dropped packets before reaching the PEP under test.

A **`curl` timeout** alone never proves mesh authorization `DENY`. A **`403`** response alone is also insufficient: determine whether Envoy, an external auth service, or the backend app emitted it.

### 20.2. Negative test evidence template

~~~yaml
test_id: ALLOW-02
environment: authorized-isolated-mesh-lab
time_utc: pending
source:
  namespace: shop-lab
  service_account: unapproved-sa
  pod_uid: pending
destination:
  service: orders
  port: 8080
  request:
    method: GET
    path: /v1/orders/test-only
expected:
  mTLS_identity: unapproved_service_account
  mesh_authorization: deny
positive_control:
  source_service_account: frontend-sa
  mesh_authorization: allow
evidence_required:
  - source-and-destination-pod-uid
  - effective-authorization-policies
  - mtls-peer-identity
  - proxy-authorization-decision-and-response-code
  - cni-flow-status
  - positive-control-application-result
result: pending-execution
~~~

This is an **educational template**, not collected evidence. Record only verification data; never store access tokens, raw JWTs, private keys, or sensitive user content.

## 21. Case Study 1: Shared ServiceAccount Expands Lateral Movement Scope

### 21.1. Hypothetical scenario

An organization operates `frontend`, `orders`, `reporting`, and `billing` in the same Kubernetes cluster. The service mesh has mTLS enabled for managed Pods. The team wants only `orders` to call `billing`'s `POST /v1/charge` endpoint.

However, to simplify manifests, `orders` and `reporting` were deployed with the **same Kubernetes ServiceAccount `shared-business-sa`**. `billing`'s policy permits principal `cluster.local/ns/shop-lab/sa/shared-business-sa` on port 9090.

~~~text
Frontend Pod:
  serviceAccountName: frontend-sa

Orders Pod:
  serviceAccountName: shared-business-sa

Reporting Pod:
  serviceAccountName: shared-business-sa

Billing policy:
  ALLOW principal shared-business-sa on POST /v1/charge
~~~

**Problem:** the mesh authenticates both Orders and Reporting under the **same principal**. Relying solely on that principal, Billing **cannot distinguish** requests from the two Deployments by name or labels. `reporting` has no business need to charge yet receives access from overly broad identity config.

### 21.2. Cause diagram

~~~mermaid
flowchart LR
    O["Orders Pod"] -->|"SA: shared-business-sa"| ID["Same mesh principal"]
    R["Reporting Pod"] -->|"SA: shared-business-sa"| ID
    ID -->|"ALLOW POST /v1/charge"| BILL["Billing API"]
    POL["AuthorizationPolicy at Billing"] -. "Cannot distinguish deployments by Pod name" .-> BILL
~~~

**You do not need to assume an attacker already compromised Reporting to spot this flaw.** Comparing `serviceAccountName` across the two Pods, issued mTLS identities, and Billing's policy suffices to show **unintended access** exists. To verify live enforcement, run a negative lab test using a read-only/non-financial request.

### 21.3. Why do Kubernetes namespaces or Pod labels not solve this?

| Single measure | Why insufficient |
|---|---|
| `orders` and `reporting` have different Pod labels | Destination mTLS peer principal remains identical with a shared ServiceAccount |
| Different Deployments | Deployment names do not automatically appear in SPIFFE IDs in this model |
| Same private subnet | IP routing does not separate charging permissions |
| Valid certificate from mesh CA | Both certificates are valid; **mTLS does not grant authorization** |
| Billing has an `AuthorizationPolicy` | Policy permits the shared principal, keeping scope overly broad |
| NetworkPolicy lets the whole namespace call Billing | Namespace-level allows can exceed business need |

### 21.4. Redesign and testing

1. Provision **dedicated ServiceAccounts**: `orders-sa` for Orders and `reporting-sa` for Reporting.
2. Restrict RBAC/admission so the Reporting team cannot arbitrarily launch Pods with `orders-sa`.
3. Renew/rotate identities across Pod lifecycles and verify the mesh issues **distinct principals**.
4. Update Billing's ALLOW policy to accept only `cluster.local/ns/shop-lab/sa/orders-sa` on the approved route/port.
5. Remove the `shared-business-sa` rule after a canary migration with rollback.
6. Audit **all applicable ALLOW policies** to ensure no equivalent privilege remains.
7. Retain application/database authorization: valid POSTs from Orders must still satisfy business rules and prevent duplicate transactions.

### 21.5. Before/after matrix

| Flow | Before (hypothetical risk) | After (target) |
|---|---|---|
| Orders → Billing POST test route | ALLOW via shared identity | ALLOW via `orders-sa` |
| Reporting → Billing POST test route | Potentially ALLOW via same principal | DENY per mesh policy |
| Frontend → Billing POST test route | DENY if no other ALLOW exists | DENY |
| Orders → Billing GET on admin route | Depends on broad policy | DENY unless in allowlist |
| Reporting attempts using `orders-sa` | Check Pod creation rights | Denied by Kubernetes RBAC/admission |

**Mark PASS only when:** Reporting is genuinely rejected **due to wrong identity**, Orders still reaches the test API, and no bypass paths exist. Never hit real financial endpoints to test policy correctness; use **lab test handlers/mocks**.

### 21.6. Key takeaway

**Mesh identity underpins authorization, yet identities must be sufficiently narrow.** When two workloads share one principal, principal-based policies grant unintended cross-access. Pair **dedicated service accounts, RBAC/admission, mesh authorization, and application controls**.

## 22. Case Study 2: L7 Policy Lacks an Appropriate Enforcement Point

### 22.1. Hypothetical scenario

A platform team migrates a group of workloads from sidecar mode to **ambient mesh**. Previously, Orders had an `ALLOW` policy permitting only `frontend-sa` to use `GET /v1/orders/*`. Assuming old YAML keeps the same meaning, the team skips checking waypoints or policy attachment.

In the new setup, some traffic traverses **L4 ztunnel**, yet the HTTP L7 policy was never bound to a matching **waypoint** on the request path. Depending on version and policy semantics, methods/paths may **not enforce where expected** or configs may be rejected/unapplied for that scope. This is a **gap requiring verification**, rather than assuming every ambient mesh bypasses L7.

~~~mermaid
flowchart LR
    FE["Frontend workload"] --> Z1["Ambient L4 dataplane"]
    Z1 --> Z2["Destination L4 dataplane"]
    Z2 --> APP["Orders app"]
    WP["Waypoint L7 / if properly attached"] -. "Can enforce HTTP method/path" .-> Z2
    RULE["HTTP AuthorizationPolicy"] -. "Must target exact L7 enforcement point" .-> WP
~~~

### 22.2. Observable symptoms

- HTTP `GET` from `frontend` works, yet there is no evidence `POST` is blocked by an **L7 PEP**.
- Istio resources exist in the API yet have no effect on the tested endpoint.
- Test scripts fail to find Orders' Envoy sidecar because the workload runs ambient while tests run `istioctl proxy-config` on application Pods.
- Direct Pod IP tests take a different routing path than tests via a waypoint-bound Service.
- L4 identity checks work, yet method/path rules are unproven.

### 22.3. Remediation workflow

1. Inventory which Pods/Services joined **ambient**, namespace labels, and captured paths.
2. Check **Istio version/feature support**, waypoint deployment/enrollment, and policy attachment (`targetRefs` or supported mechanisms).
3. Distinguish where L4 policies at ztunnel vs. L7 policies at waypoints **differ in scope**.
4. Test every access path: from `frontend`, unapproved Pods, Service DNS, and direct Pod IPs where permitted.
5. If missing an L7 PEP, deploy the proper waypoint/policy attachment via **change control** rather than assuming YAML rules suffice.
6. Run positive/negative tests: GET from right principal ALLOW; POST/wrong path or wrong source DENY.
7. Inspect logs from the exact ztunnel/waypoint and application to confirm **which PEP made the decision**.
8. Keep NetworkPolicy/host firewalls and application authorization as mandatory layers.

### 22.4. Desired outcome

~~~text
Topology: ambient mesh in authorized lab

Expected:
  frontend-sa GET /v1/orders/test-only    : ALLOW by intended L7 policy
  frontend-sa POST /v1/orders/test-only   : DENY by intended L7 policy
  unapproved-sa GET /v1/orders/test-only  : DENY by identity policy
  unmeshed plaintext caller              : DENY by boundary controls
  bypass gateway / direct path           : No unauthorized access
  policy owner, waypoint, target, version : Verified

Status: PENDING independent validation
~~~

### 22.5. Key takeaway

**Policy YAML is not an enforcement point.** Whenever changing data-plane modes, verify **whether traffic traverses the right PEP, which attributes that PEP supports, and whether policy attachment is valid**. Concluding solely from "Istio resource exists" or "GET works" is insufficient.

## 23. Troubleshooting: Why Are Requests Blocked or Wrongly Permitted?

### 23.1. Symptoms, hypotheses, and evidence

| Symptom | Possible cause | Observe before changing anything |
|---|---|---|
| HTTP 403 from gateway | JWT/auth service rejected, mesh DENY/ALLOW, or app 403 | Status origin, Envoy logs, app logs, auth provider |
| HTTP 503 after enabling `STRICT` | Caller lacks mTLS, cert trust mismatch, no healthy upstream | TLS handshake, proxy peer identity, endpoints |
| Empty source principal | Plaintext/`PERMISSIVE`, unmeshed caller, or dataplane sees no identity | `PeerAuthentication`, TLS mode, PEP logs |
| `frontend-sa` not ALLOWED | Wrong principal string/trust domain, wrong SA or port | Pod SA, cert identity, source principal, destination listener |
| Still callable with no ALLOW policy | Istio has no applicable default deny, or request bypasses PEP | All applicable policies, dataplane enrollment, network path |
| Default-deny present yet caller passes | Another ALLOW matches, root/target policy, bypass | Full policy inventory and proxy config |
| DENY blocks all TCP requests | DENY uses HTTP attributes absent on TCP or overbroad scope | Protocol classification, `ports`, rule matches |
| GET blocked despite right URI | Path normalization, route rewrite, port/protocol mismatch | Proxy HTTP path, method, actual workload port |
| POST permitted when only GET specified | L7 policy unenforced, another broad ALLOW, or alternate path | Effective L7 PEP, applicable policies, and request logs |
| `RequestAuthentication` present yet missing JWT passes | JWT validation does not equal JWT requirement | ALLOW rule with `requestPrincipals`, full policy set |
| Valid JWT yet accesses wrong tenant | Token authN succeeded, app-level authZ missing | Verified token claims, resource ownership |
| Source IP unexpected | NAT, ingress gateway, CNI/mesh proxy, LB | Socket peer, verified client IP, traffic path |
| Identical ServiceAccount on two Deployments | Identity too coarse to distinguish workloads | Pod specs, mesh principals, SA ownership |
| Sidecar misses new policy | Control plane config unsynced, wrong selector/namespace | Istio status, labels, effective config |
| Ambient ztunnel does not block paths | L4 PEP cannot parse HTTP paths; missing waypoint/target policy | Ambient enrollment, waypoint, `targetRefs`, L7 tests |
| Cross-cluster caller denied | Different trust domain, CA bundle, identity mapping | Peer cert chain, gateway identity, policy principals |
| Same principal from DR has excess rights | Overbroad trust aliases/federation or wildcard policy | Trust config, identities, and rule scope |
| External authZ provider timeouts | Provider unavailable, TLS, timeout/circuit settings | Provider health, proxy logs, fail behavior |
| CNI denies yet mesh logs are empty | Packets dropped **before reaching** mesh PEP | CNI flow logs, policy source/destination |
| Network flow OK yet API returns 401/403 | AuthN/authZ error inside app or token | Backend app logs and user permissions |
| Egress still hits Internet bypassing gateway | Direct route/interception bypass, open network egress | Cloud routes/NAT, CNI policy, node paths |
| Newly created Pod retains old rights | Pod uses shared service account or broad label policy | Pod SA, policies, admission rules |
| Subset of replicas behave differently | Stale proxy config, mixed-version rollout | Per-Pod proxy sync, labels, policy revisions |
| No audit logs despite `AUDIT` policy | Telemetry/audit sink disabled, policy mismatched | Audit config and observed events |
| Still failing after rollback | Mesh config caching, root policy, DNS/endpoint, or app state | Actual effective config, propagation, service readiness |

### 23.2. Ten-step layered diagnostic workflow

1. **Identify request:** UTC timestamp, source Pod UID/ServiceAccount, destination, port, method/path, request ID.
2. **Check network:** DNS, Service/EndpointSlice, routes, CNI NetworkPolicy, and firewalls; separate TCP connect failures from HTTP responses.
3. **Verify mTLS:** peer cert, trust domain, trust CA, `STRICT`/`PERMISSIVE`, and handshake outcome at destination.
4. **Locate PEP:** sidecar, ztunnel, waypoint, ingress gateway, or application; did the request actually pass through it?
5. **Inspect all policies:** namespace/root policies, `selector`/`targetRefs`, `ALLOW`/`DENY`/`CUSTOM`/`AUDIT`, config revision.
6. **Compare actual attributes:** principal, destination port, HTTP method, normalized path, JWT principal/claims.
7. **Check external authZ:** if used, provider availability, timeouts, identity chain, and fail mode.
8. **Check application:** user/resource permissions, app 401/403, DB authorization, business validation.
9. **Run controlled tests:** positive from approved caller and negative from unapproved caller, exact route and port.
10. **Remediate and post-verify:** policy diff, rollout/canary, deny logs, SLOs, revert option, audit.

### 23.3. Interpreting common signals

A **TCP timeout** can stem from routing, firewalls, CNI, down services, MTU, or blackholes; it does not prove mesh DENY. A **TLS handshake failure** differs from an **HTTP 403** returned by an authorization proxy. **HTTP 401** may be the app demanding credentials; **HTTP 403** may come from proxies, external auth, or apps; **HTTP 503** may come from unreachable upstreams, TLS mismatches, or missing endpoints.

Conclusions must name **which layer made the decision**, which policy, and which identity was used. Never "fix" by disabling `STRICT`, skipping certificate verification, or adding `ALLOW rules: - {}` before finding the cause.

### 23.4. Why is a positive control critical?

Suppose a test from `unapproved-sa` to Billing fails. If Billing Pods are in `CrashLoopBackOff` or the port is wrong, the mesh policy might still be **inactive**. To prove authorization is protecting the service, demonstrate **an authorized caller** succeeds on the same endpoint while the unauthorized caller is blocked at the **exact PEP**—not by an accidentally broken infrastructure layer.

## 24. Service-to-Service Authorization Design and Deployment Runbook

### Step 1 — Inventory flows and blast radius

Catalog services by **namespace, owner, Kubernetes ServiceAccount, mesh identity, port, protocol, dependencies, and data sensitivity**. Break down:

~~~text
Source identity  -> Destination     Action                 Purpose
frontend-sa      -> orders          GET /v1/orders/*       Read user orders
orders-sa        -> billing         POST /v1/charge        Request payment
orders-sa        -> db              TCP/5432               Data access with DB auth
reporting-sa     -> billing         DENY                   No business need
unapproved-sa    -> orders          DENY                   No permission
~~~

For every source/destination, verify **real network paths and PEPs**, rather than trusting old documentation diagrams. Inventory shared service accounts, legacy VMs, non-mesh Pods, and cross-cluster gateways.

### Step 2 — Standardize identity and trust

Verify:

- CA/trust bundles, SPIFFE/trust domains, service account identities.
- Are workloads enrolled in mTLS with expected cert rotation?
- Which Pods/teams hold permissions to use privileged ServiceAccounts?
- Which gateways terminate/re-originate mTLS, and which principal does the destination see?
- Do cross-cluster federation/trust aliases widen trusted identities?
- Do external clients present JWTs/sessions, and which layer verifies them?

**Never roll out identity-based least-privilege policies before proving identities are issued accurately and not unintentionally shared.**

### Step 3 — Diagram trust boundaries and write policy-as-intent

~~~yaml
# Expresses intent for review; NOT an apply-ready Kubernetes/Istio CRD.
environment: shop-lab
service: billing
destination_workload: app=billing
workload_port: 9090
default: deny_unlisted_sources_and_actions
trusted_callers:
  - principal: cluster.local/ns/shop-lab/sa/orders-sa
    actions:
      - POST /v1/charge
unauthorized_callers:
  - cluster.local/ns/shop-lab/sa/frontend-sa
  - cluster.local/ns/shop-lab/sa/reporting-sa
business_authorization:
  - validate_order_and_tenant
  - validate_amount_and_idempotency
required_controls:
  - destination_mtls_identity
  - matching_l7_policy_at_actual_pep
  - cni_network_segmentation
  - application_authentication_and_authorization
  - audit_and_regression_tests
~~~

Ensure every policy specifies an owner, business justification, source principal, destination, port, HTTP method/path where supported, and exception/expiry date if needed. "Allow whole namespace" policies are typically too broad for sensitive services.

### Step 4 — Select the right PEP and enforcement model

- **Sidecar:** identify destination sidecars/ingress gateways and applicable policies.
- **Ambient:** separate **L4 ztunnel** and **L7 waypoints**; check enrollment, policy attachment/`targetRefs`, and supported features.
- **TCP:** use appropriate principal/port policies; do not demand HTTP methods/paths without an L7 parser.
- **External services:** identify egress gateways, network firewalls, private endpoints, and application auth.
- **Legacy/unmeshed:** build migration strategies or compensating network/app controls to prevent bypasses.

### Step 5 — Design least-privilege policies

1. Establish a **default-deny** baseline in appropriate scopes, remembering ALLOW policies are **additive**.
2. Add ALLOWs for **exact principals, destinations, ports/actions**, avoiding unnecessary wildcards.
3. Use DENY for critical reviewed prohibitions, **scoping ports** especially when matching HTTP attributes alongside mixed TCP.
4. Where JWTs are needed, configure `RequestAuthentication` **and** `AuthorizationPolicy` requiring request principals/claims.
5. Where dynamic business rules are needed, use application/external authZ with explicit **fail behavior** and HA.
6. Audit root namespaces/`targetRefs` and existing rules so no other ALLOW broadens access.

### Step 6 — Staging and canaries before `STRICT`/default deny

Choose a pilot destination or lab namespace. Capture traffic baselines with provenance; verify certs/mTLS, service accounts, CNI support, and dependencies. When applying policy:

- Positive tests: genuine services reach approved endpoints.
- Negative tests: wrong principal, wrong method, wrong path, missing token, direct path.
- Non-HTTP: TCP targets are not unintentionally blocked by overly broad DENY rules.
- Availability: probes, DNS, ingress, identity providers, and external auth services remain healthy.
- Rollback: prior manifests/revisions ready, designated owner, authorized revert path.

### Step 7 — Production rollout under change control

~~~mermaid
flowchart TD
    I["Inventory flows, identities, PEPs"] --> P["Least-privilege policy design"]
    P --> S["Security review + static checks"]
    S --> L["Lab allow/deny + positive control"]
    L --> G{"Security and app SLOs met?"}
    G -- "No" --> F["Fix policy/scope/identity"]
    F --> L
    G -- "Yes" --> C["Canary destination / namespace"]
    C --> O["Monitor mTLS, authz, CNI, app"]
    O --> R{"Regression or bypass?"}
    R -- "Yes" --> B["Controlled rollback"]
    B --> F
    R -- "No" --> M["Wider rollout + periodic audit"]
~~~

During changes, log **UTC timestamp, ticket ID, policy diff, source/destination identities, affected versions, expected denied flows, exceptions, and rollback instructions**. Never treat fail-open default-allow as a "safe" rollback if it widens permissions; rollbacks must balance availability and security.

### Step 8 — Post-verification and drift control

Monitor these signals:

- Newly added shared service accounts or new Pods holding privileged principals.
- Edits to `ALLOW`/`DENY`/`CUSTOM`/`AUDIT` policies, root namespaces, or global trust.
- Unknown source principals or rising requests lacking mTLS identity.
- Deny rates by service, HTTP method/path, and policy/PEP type.
- JWT issuer/JWKS errors, external auth provider latency, and certificate rotation.
- Sidecar/ztunnel/waypoint policy sync and version mismatches.
- New routes/NetworkPolicies introducing bypass paths.
- Multi-cluster changes altering trust domains or true request origins.
- Traffic to admin endpoints, database ports, or unlisted egress targets.

**Periodic reviews** should also prune **permissions no longer needed**, not merely approve new ALLOWs for new services. Revoke excess access and verify zero regression.

## 25. Practice Exercises

### Exercise 1 — mTLS and authorization

Two workloads both hold valid mTLS certificates from the same mesh CA. Can you conclude workload A is authorized to call every endpoint on workload B?

*Suggested answer:* no. mTLS authenticates peer identity and secures the channel; `AuthorizationPolicy`/application authorization decide which endpoints/actions are allowed.

### Exercise 2 — Identifying the subject

Orders and Reporting share ServiceAccount `shared-business-sa`. A policy ALLOWs only that account's principal. Which Deployments can match?

*Hint:* both share the same mesh principal; policy cannot distinguish Deployments by name if checking only service accounts. Provision separate accounts and restrict deployment rights to that account.

### Exercise 3 — No ALLOW policies

A workload has no applicable `AuthorizationPolicy` ALLOW, and no blocking DENY/CUSTOM policy. Is it automatically denied at the mesh authorization layer?

*Suggested answer:* under standard Istio semantics, **with no applicable ALLOW policy**, the ALLOW layer does not create a default deny. mTLS, network firewalls, and the application may still block traffic.

### Exercise 4 — Default deny and another ALLOW

A namespace has an `AuthorizationPolicy` with `spec: {}` plus another ALLOW policy letting `frontend-sa` send GETs to Orders. Can the second ALLOW policy let requests through?

*Suggested answer:* yes, if it applies and matches, because ALLOW policies are additive. An empty ALLOW policy is not a vetoing DENY.

### Exercise 5 — DENY priority

An ALLOW rule lets `frontend-sa` hit all ports, while a DENY rule blocks port 9000. Is a request from `frontend` to port 9000 allowed?

*Suggested answer:* no, if DENY matches at the right PEP. DENY overrides matching ALLOWs in Istio's model.

### Exercise 6 — DENY on HTTP attributes

A DENY policy uses `methods: POST` without scoping ports on a workload serving both HTTP/8080 and TCP/5432. What risk must be assessed?

*Hint:* HTTP attributes do not exist on TCP; DENY on missing attributes can match broadly under Istio semantics. Scope exact ports and test TCP/live behavior.

### Exercise 7 — Principals and `spiffe://`

A workload has SPIFFE URI `spiffe://cluster.local/ns/shop-lab/sa/frontend-sa`. Can you copy that exact URI string into every mesh policy engine?

*Suggested answer:* no. In Istio, `source.principals` typically uses `cluster.local/ns/shop-lab/sa/frontend-sa` without `spiffe://`; other products have distinct schemas. Check the real API.

### Exercise 8 — `STRICT` is not enough

Billing enables `STRICT` mTLS yet has no ALLOW or other authZ restrictions. Can an unauthorized workload holding a valid mesh cert send requests?

*Hint:* it can pass mTLS authentication; destination authorization and app-level permission checks are still needed.

### Exercise 9 — `PERMISSIVE` and identity sources

Orders uses `PeerAuthentication` `PERMISSIVE`, and a non-mTLS caller sends plaintext over a permitted path. Is a source principal guaranteed to exist?

*Suggested answer:* no. Never grant special privileges from an unproven principal; close bypass paths and tighten mTLS per rollout plans.

### Exercise 10 — JWT not mandatory

A workload has `RequestAuthentication` validating valid JWTs yet no ALLOW rule requiring `requestPrincipals`. Are tokenless requests automatically rejected?

*Suggested answer:* not automatically. `RequestAuthentication` does not require every request to carry a JWT; `AuthorizationPolicy`/app policies must enforce authentication on protected routes.

### Exercise 11 — End user vs. ingress principal

The ingress gateway uses mTLS identity `ingress-gateway-sa` to call Orders on behalf of many users. Can Orders infer user IDs from the gateway principal?

*Suggested answer:* no. Gateway workload principal differs from end-user identity. Verified JWT/sessions and per-record authorization are needed.

### Exercise 12 — Pod IP bypass

An API checks only the `X-Authenticated-User` header inserted by ingress. An internal Pod can call the API's ClusterIP directly and spoof that header. What should be fixed?

*Hint:* the API must not trust headers lacking trusted-origin proof; use destination mTLS policies and NetworkPolicy to stop direct calls, and have the app verify tokens/auth context or unbypassable gateway provenance.

### Exercise 13 — CNI vs. mesh

NetworkPolicy drops Pod A→Pod B before traffic reaches the sidecar. Can you mark an Istio DENY rule as working solely from the timeout?

*Answer:* no. Packets may be dropped at the CNI. A positive control and logs from the exact PEP are needed to prove mesh authorization.

### Exercise 14 — Ambient L7

A team uses ambient L4 ztunnel yet wants to restrict `GET /v1/orders/*`. Which enforcement point must be checked?

*Hint:* the L7 waypoint and how policies attach/target per Istio version; L4 ztunnel does not inherently provide full HTTP method/path enforcement.

### Exercise 15 — External authorization

An external auth provider stops responding on a sensitive API. Can operations switch it to allow-all unilaterally to preserve uptime?

*Answer:* never make unapproved privilege-widening changes. Follow pre-defined fail-mode, HA, timeout policies, alerts, and safe rollbacks per business requirements.

### Exercise 16 — Cross-cluster

Orders in Cluster A calls Billing in Cluster B. Billing sees the east-west gateway's principal, not Orders'. Can the old principal policy be reused unchanged?

*Hint:* only if the design proves the destination sees the original workload identity. If the gateway re-originates TLS, identify the new peer identity and appropriate delegation model instead of assuming source Pod names.

### Exercise 17 — TLS and DB authorization

Orders holds a valid mTLS identity and can open TCP/5432 to the database. Does it automatically gain permission to `DROP TABLE`?

*Answer:* no. Database authentication/SQL authorization remain a separate layer alongside network segmentation and mTLS.

### Exercise 18 — Removing unneeded permissions

An ALLOW rule letting Reporting call Billing is no longer needed. Why remove it even if no abuse has been seen?

*Hint:* shrinks blast radius, prevents abuse if Reporting is compromised, keeps policies aligned with least privilege, and reduces compliance risk.

### Exercise 19 — Comprehensive design

Design policies for `frontend`, `orders`, `billing`, and `reporting`, where only `frontend` reads Orders; only Orders calls charge; Reporting never calls Billing; Internet clients must use ingress; and APIs require user JWTs to read orders. Specify **three ALLOW flows, four DENY flows**, enforcement points, separate ServiceAccounts, and testing.

*Hint:* ALLOW `frontend→Orders` GET; `Orders→Billing` POST charge; `ingress→public API` per approved principal; also allow DNS/identity dependencies per architecture. DENY `Reporting→Billing`, `unapproved-sa→Orders`, `frontend→Billing`, `unauthenticated user→order`. Specify JWT validation + request principals, mesh/cross-hop identities, CNI default deny, ingress exposure limits, and negative tests with positive controls. The API must verify order ownership per user.

## 26. Service-to-Service Authorization Design Checklist

### 26.1. Identity and trust

- [ ] Every sensitive workload has a **dedicated ServiceAccount/mesh identity**, never sharing `default` or shared accounts unintentionally.
- [ ] SPIFFE/trust domain, CA, certificate rotation, and peer identity are **verified at the destination**.
- [ ] **Workload mTLS identity** is separated from **end-user JWT/session identity**; never converted via self-declared headers.
- [ ] Permission to launch Pods with privileged ServiceAccounts is controlled by **RBAC and admission**.
- [ ] Multi-cluster federation/trust aliases are reviewed so foreign trust domains do not gain blanket access.
- [ ] Unmeshed callers are inventoried with a migration plan instead of leaving `PERMISSIVE` indefinitely.

### 26.2. Policy decisions

- [ ] A **subject–action–resource–context** matrix matches business needs, owners, and data sensitivity.
- [ ] Each protected destination has **minimal ALLOW policies** or clear default-deny baselines within verified scope.
- [ ] ALLOW rules do not grant namespace/wildcard breadth when specific service accounts suffice.
- [ ] DENY rules are reviewed against missing HTTP attributes on TCP and include **port scoping**.
- [ ] Interactions across **`CUSTOM`, `DENY`, `ALLOW`, and `AUDIT`** are tested rather than inferred from YAML names.
- [ ] `spec: {}` and `rules: - {}` are clearly distinguished in code reviews.
- [ ] Policy scope covers **namespaces, root namespaces, selectors, `targetRefs`**, all applicable policies, and effective dataplane configs.
- [ ] Ports in rules match **workload destination ports**, never confused with LB/Ingress/Service ports.
- [ ] HTTP methods/paths, gRPC routes, URL normalization, and proxy versions are verified.
- [ ] JWT authentication is paired with **explicit token requirements** when needed; issuer, audience, and claims are constrained.
- [ ] Applications continue checking **per-user, per-tenant, per-resource authorization** and business rules.

### 26.3. Enforcement and anti-bypass

- [ ] Every flow's PEP is known: **sidecar, ztunnel, waypoint, ingress/egress gateway**, or application.
- [ ] In ambient mode, L7 policies attach to **valid waypoints/supported objects**, never assuming ztunnel reads HTTP paths.
- [ ] `PeerAuthentication STRICT`/`PERMISSIVE` aligns with callers and is verified with plaintext/mTLS tests.
- [ ] Non-mesh Pods, `hostNetwork`, excluded ports, direct Pod IPs/ClusterIPs, and NodePorts are checked against bypass.
- [ ] CNI NetworkPolicy/cloud firewalls restrict east–west, egress, and unintended direct paths.
- [ ] Egress gateways/`ServiceEntry` are not treated as firewalls by default; direct Internet paths from workloads are tested.
- [ ] External auth services enforce TLS/identity, timeouts/HA, and approved **fail behavior**.
- [ ] Gateway mTLS identity is never confused with original callers or end users.

### 26.4. Operations, monitoring, and regression

- [ ] **Positive tests** prove authorized services continue working and dependencies are healthy.
- [ ] **Negative tests** verify wrong principals, wrong methods/paths, wrong ports, missing JWTs, unmeshed callers, and bypasses.
- [ ] Separate HTTP and TCP tests exist, plus IPv4/IPv6, cross-node, and cross-cluster/DR where used.
- [ ] DENY results tie to the **exact PEP**, never mistaking timeouts or app 403s for mesh policy passes.
- [ ] Logs capture UTC timestamps, workload principals, destinations, actions, policy revisions, and trace IDs without secrets.
- [ ] Proxy/control-plane config sync, cert expiry, external auth latency, and deny spikes are monitored.
- [ ] CI/GitOps and app teams have least-privilege permissions on mesh policies, `PeerAuthentication`, and trust configs.
- [ ] Rollouts use canaries, config diffs, approvers, rollbacks, and guards against accidental fail-open.
- [ ] Any service account, mesh mode, ingress/gateway, policy API, or topology change triggers regression tests.
- [ ] Periodic reviews **revoke unneeded permissions** and refresh threat models.

**Conclusion:** protecting service-to-service communication is far more than "turning on mTLS." First **issue exact workload identities and authenticate peers**, then **authorize only exact subjects, actions, and services** at the **real enforcement point along the network path**. Finally, pair with NetworkPolicy, gateway controls, and application authorization to shut down bypass paths. **The strongest proof** comes from tests confirming both sides: legitimate services work, while unauthorized callers are **denied by the exact policy at the exact layer**.

### References

- [Istio — Security concepts](https://istio.io/latest/docs/concepts/security/): workload identity, authentication, and authorization in the mesh.
- [Istio — AuthorizationPolicy reference](https://istio.io/latest/docs/reference/config/security/authorization-policy/): `ALLOW`, `DENY`, `CUSTOM`, `AUDIT`, matching, and semantics.
- [Istio — PeerAuthentication reference](https://istio.io/latest/docs/reference/config/security/peer_authentication/): mTLS modes and scopes.
- [Istio — RequestAuthentication reference](https://istio.io/latest/docs/reference/config/security/request_authentication/): JWT validation and request identity.
- [Istio — HTTP traffic authorization](https://istio.io/latest/docs/tasks/security/authorization/authz-http/): HTTP policy examples and testing.
- [Istio — Ambient mesh architecture](https://istio.io/latest/docs/ambient/architecture/): ztunnel, waypoints, and dataplane model.
- [Istio — Ambient L4 policy](https://istio.io/latest/docs/ambient/usage/l4-policy/): ambient L4 control capabilities.
- [Istio — Ambient L7 features](https://istio.io/latest/docs/ambient/usage/l7-features/): waypoints and L7 requirements.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identities and SPIFFE IDs.
- [SPIRE — Overview](https://spiffe.io/docs/latest/spire-about/overview/): SPIFFE issuance/attestation implementation.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): service account identities and rights.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): L3/L4 Pod network isolation.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): resource and policy modification rights.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshakes and connection authentication.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing JWT misuse.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): authentication, authorization, and least privilege.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes platform policies and workload hardening.
