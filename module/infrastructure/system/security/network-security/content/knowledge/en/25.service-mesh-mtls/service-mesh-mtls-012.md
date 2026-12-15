# Risks of Sidecar Proxy Bypass in a Service Mesh and mTLS

A **sidecar proxy** is an intermediary component deployed alongside an application—typically inside the same Kubernetes Pod—to handle part or all of the workload's network traffic. In sidecar-based service meshes, the proxy can enforce **mTLS, workload identity verification, access control, routing, retries, telemetry, and connection management** according to configuration pushed from the control plane. Yet a security boundary only protects flows that **actually traverse** it.

**Sidecar proxy bypass** occurs when traffic that should be governed by proxy controls follows a different path, or reaches the application without undergoing the expected proxy verification. This can stem from injection configuration, traffic interception rules, network paths, Pod lifecycle timing, host networking, port/interface exclusions, gateway topology, or out-of-sync infrastructure changes. **Not every bypass is a successful exploit**: a proxy might miss a flow while `NetworkPolicy` or the application still blocks it; and when a mandatory proxy path fails, the safe result can be **fail-closed**, meaning requests are rejected.

This lesson belongs to the **Service Mesh and mTLS** chapter in the **SECURITY_NETWORK_SECURITY** module. It connects **network segmentation, firewalls/NetworkPolicy, VPN/cloud networking, DNS, IDS/IPS, TLS/mTLS, east–west traffic observability, and threat modeling** to answer: *when a mesh sidecar sits off the path, which controls vanish, which remain active, and what evidence proves safety?*

> **Practice constraint:** all hostnames, IPs, labels, policies, and log records are educational examples. Only test inside Kubernetes sandboxes you own or are authorized to administer. Never attempt to bypass production security policies, tamper with injection webhooks, or disable proxies on other workloads. Illustrative control-intent manifests must be adapted to your real mesh/CNI/version and reviewed prior to deployment.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Map the **application → sidecar → network → sidecar → application** path, identifying where encryption, authentication, and policy enforcement occur.
2. Explain **sidecar injection, traffic capture/interception, control plane, data plane, workload identity, mTLS, and authorization policies**.
3. Distinguish **actual bypasses**, **traffic excluded from mesh capture by design**, **fail-closed blocked traffic**, and **missing telemetry where data-plane controls still enforce**.
4. Identify risks from **missing sidecars, un-reinjected legacy Pods, port/interface exclusions, same-Pod loopback, `hostNetwork`, secondary CNIs, probe/health ports, and direct-to-service paths**.
5. Analyze **STRICT/PERMISSIVE mTLS**, certificate identities, plaintext downgrades, and authorization behavior when traffic skips sidecars.
6. Assess impacts on **L7 policies, egress control, rate limiting, retries/timeouts, tracing, auditing, and incident detection**.
7. Design defense-in-depth using **Kubernetes NetworkPolicy, admission/RBAC, Pod Security, identity-aware gateways, application authentication, and cloud firewalls**.
8. Run safe **positive and negative tests**, knowing when to inspect source, destination, proxy, CNI, and application layers.
9. Use threat modeling, telemetry, and runbooks to **reduce blast radius**, remediate configuration drift, and investigate suspected bypasses.
10. Explain why an **ambient/sidecarless mesh** represents a different data-plane architecture rather than an automatic bypass vulnerability.

## 2. Where Does a Sidecar Proxy Sit in Kubernetes?

### 2.1. Same Pod, Distinct from the Application

A Pod typically runs like this:

~~~text
Pod orders-api
  Pod IP: 10.244.2.21
  Network namespace:
    lo, eth0, routes, TCP/UDP ports

  Container: orders application
    Listen: TCP/8080

  Container: mesh-proxy (e.g., Envoy)
    Inbound/outbound listeners
    mTLS credentials and policy received from mesh control plane

  Traffic capture:
    iptables/nftables/eBPF/CNI redirect per implementation
~~~

Two containers inside the same Pod **share a network namespace**, allowing the sidecar to sit between the network and the application via appropriate rules or dataplane hooks. However, **sharing a Pod does not automatically force every socket through the sidecar**. Traffic capture must be explicitly configured with a **defined scope** across protocols, destinations, interfaces, ports, and execution modes.

By default, a sidecar cannot arbitrarily read every application secret, filesystem mount, or Linux namespace. Risk here mainly comes from the **shared network stack**, any intentionally shared volumes/permissions, and local communication ports—do not equate "shared netns" with "shared full privileges."

### 2.2. Control Plane and Data Plane

| Component | Typical Responsibility | Security Conditions |
|---|---|---|
| **Mesh control plane** | Generates and distributes routes, policies, and workload certificates per product | IAM/RBAC, secure config, CA/identity trust, and auditing |
| **Sidecar data plane** | Processes connections redirected through the proxy | Listening on expected ports, latest routes/policies, availability |
| **Traffic capture layer** | Redirects sockets from app/netns into the proxy | Proper scope without unintended exclusions/bypasses |
| **Kubernetes CNI/dataplane** | Pod IPs, routing, `NetworkPolicy`; may implement mesh redirection | Never confuse routing capability with mTLS/L7 inspection |
| **Application** | Business logic, user auth, resource authorization | Never rely solely on the mesh blocking every bad call |
| **Ingress/Egress gateways** | Edge proxy boundary per topology | Actual routes must traverse the gateway with active policies |
| **CA / workload identity provider** | Issues and rotates workload certificates/identities | Prevent misissuance and credential abuse |

**The control plane never sits on every data-plane packet.** When policy changes, live traffic continues flowing through proxies or data-plane engines holding synced state. Checking that an API accepted a policy **does not prove** every Pod's sidecar is running that configuration.

### 2.3. Standard Path When Both Pods Have Sidecars

~~~mermaid
sequenceDiagram
  participant A as App A
  participant PA as Sidecar A
  participant NET as CNI/Network
  participant PB as Sidecar B
  participant B as App B
  A->>PA: Local application connection (captured)
  PA->>PA: Resolve route, outbound policy
  PA->>PB: mTLS across network via NET
  PB->>PB: Verify peer identity, inbound authorization
  PB->>B: Forward to local service listener
  B-->>PB: Application response
  PB-->>PA: Protected return traffic
  PA-->>A: Response
~~~

This depicts a **conceptual sidecar mesh with inbound/outbound interception and proxy-to-proxy mTLS**. Real paths may traverse gateways, extra hops, or TLS passthrough; meshes vary in exact sequencing. If the **application uses its own TLS**, an inner TLS session may traverse between app and sidecar or force TCP-only proxy handling; never assume sidecars always inspect plaintext HTTP.

### 2.4. Distinguishing Three Types of "Service-to-Service Encryption"

| Case | Who Verifies TLS Peer Identity? | Who Sees Plaintext? |
|---|---|---|
| **Mesh mTLS between sidecars** | Sidecars A and B verify mesh-issued identities | Applications and proxies at TLS termination/origination hops |
| **End-to-end Application TLS** | Client and server apps verify certificates directly | Primarily the two apps; TCP-passthrough proxies cannot read HTTP |
| **Application TLS nested inside mesh mTLS** | Two TLS layers with potentially distinct trust/policy domains | Depends on TLS layering and proxy mode; mesh L7 visibility is not automatic |

Key point: **Mesh mTLS does not guarantee proper application authorization.** A certificate verifies service identity, not which customer records or gRPC methods that principal may invoke.

### 2.5. Sidecars Do Not Appear Automatically in Every Pod

Sidecar injection may happen via a **mutating admission webhook**, Pod template automation, or deployment tooling depending on the mesh. Injection depends on:

- namespace or Pod labels and annotations;
- mesh revision/canary tags and target selectors;
- injection webhook availability, selector matches, and failure mode;
- Pod type and platform constraints (Linux/Windows, `hostNetwork`, privileged/system Pods);
- whether the Pod was created **before** injection was enabled;
- native sidecar vs. legacy sidecar injection mechanics by cluster/Kubernetes version.

Hence, seeing an **injection label on a namespace** does not prove every running Pod contains an active proxy. Inspect **live Pod specs, container readiness, mesh enrollment, and runtime config sync** for trustworthy verification.

## 3. What Counts as a Bypass vs. a Missing Telemetry Path?

### 3.1. Defining Conditions

A **security-relevant sidecar bypass** exists when all three hold:

1. An **intended policy or security guarantee** depends on traffic traversing the proxy (such as inbound mTLS/authz or outbound egress control).
2. Traffic **reaches the target asset without undergoing the corresponding proxy check**.
3. Remaining defense layers **fail to block or provide an equivalent guarantee**.

If a client tries a direct path and backend `NetworkPolicy` drops the packet immediately, that is a **blocked bypass attempt**, not a successful bypass. If a proxy fails closed and connections time out, that is an **availability incident**, not proof that confidentiality or authorization was bypassed.

### 3.2. Distinct Operational States

| State | Example | Accurate Conclusion |
|---|---|---|
| **Proxy-in-path** | Traffic crosses source and destination sidecars; mTLS/AuthZ run | Mesh policy likely enforced; confirm via logs and behavior |
| **Source bypass, destination proxy active** | Caller bypasses outbound capture, yet destination sidecar intercepts inbound and requires mTLS | Often blocked for missing mesh identity; verify empirically |
| **Source proxy active, destination bypass** | Outbound initiates mTLS, destination lacks matching listener/sidecar | Handshake fails or transport/policy degrades by mode |
| **Both bypassed** | Direct TCP reaches app listener outside capture scope | Risk of losing mesh mTLS, authorization, and telemetry |
| **Proxy absent, traffic blocked** | `NetworkPolicy` drops the direct flow | No unauthorized execution; defense in depth worked |
| **Telemetry gap only** | Flow traverses CNI/mTLS enforcement, but exporter fails to log | Does not prove bypass; classify as observability coverage gap |
| **Intentional exemption** | Health probes or local IPC excluded from mesh capture by design | Document scope, risk, and compensating controls |
| **Sidecarless mesh** | Traffic traverses managed node-level proxies/tunnels | Never classify as bypass solely for lacking a sidecar container |

### 3.3. Test Security Invariants, Not Container Presence

Replace "is the sidecar running?" with testable **security invariants**:

- **I1:** Every connection from an untrusted tier to a sensitive service is blocked.
- **I2:** Every allowed call to a sensitive service carries a **verified peer identity**.
- **I3:** Sensitive L7 requests validate exact principal and operation, never source IP alone.
- **I4:** No **alternate route** reaches the backend skipping mandatory enforcement points.
- **I5:** Both allowed and denied flows emit complete telemetry or flag an explicit visibility gap.
- **I6:** When a proxy or control plane fails, the system executes **defined fail-closed/fallback behavior** rather than silently downgrading mTLS to plaintext.

Checking only that a sidecar container is `Running` without testing I1–I6 leaves "the mesh protects everything" unproven.

### 3.4. Which End Can Bypass Occur On?

~~~mermaid
flowchart LR
    S["Source application"] --> O{"Outbound capture?"}
    O -- "Yes" --> P1["Source sidecar"]
    O -- "No" --> DIRECT["Alternative network path"]
    P1 --> NET["Pod / node / cloud network"]
    DIRECT --> NET
    NET --> I{"Inbound capture?"}
    I -- "Yes" --> P2["Destination sidecar\nmTLS/AuthZ"]
    I -- "No" --> APP["Destination application"]
    P2 --> APP
    C["NetworkPolicy / firewall"] -. "Can block on data path" .-> NET
~~~

**Source bypass does not automatically imply destination bypass.** A destination sidecar enforcing inbound `STRICT` mTLS alongside sound network controls rejects direct unauthenticated clients. Proving whether traffic actually bypassed enforcement requires **evidence across source, destination, and application**.

## 4. Bypasses Caused by Uneven Sidecar Injection

### 4.1. Namespace Labels Do Not Mutate Existing Pods

Suppose a team enables injection on a namespace containing live Pods. Mutating admission webhooks typically act during **Pod creation** rather than modifying already-running Pods:

~~~text
Before enabling injection:
  Pod orders-v1  → containers: [app]

After enabling injection:
  Pod orders-v1  → remains [app] until recreated
  Pod orders-v2  → containers: [app, mesh-proxy] per config

Consequence:
  A single Kubernetes Service may load-balance across
  both mesh-enrolled Pods and unproxied Pods.
~~~

If authorization or mTLS relies on proxies at the **destination Pod**, partial rollouts enforce policy on only a subset of replicas. Saying **"the Service has STRICT mTLS enabled"** without checking every endpoint is insufficient.

### 4.2. Opt-In/Opt-Out Injection and Revision Confusion

Meshes often control injection via **namespace labels, Pod annotations, or revision selectors**. Risks include:

- namespace tagged with the wrong mesh revision label;
- legacy Pod templates retaining an opt-out annotation;
- webhook object/namespace selectors failing to match new Pods;
- Helm, Kustomize, or GitOps overlays overriding Pod annotations;
- manually created Pods bypassing standard CI/CD pipelines;
- short-lived `Job`/`CronJob` Pods completing before audits spot them;
- multi-control-plane clusters attaching workloads to the wrong trust domain or revision.

**Never assume annotation names or Pod-vs.-namespace precedence are universal**; they are product- and version-specific. Inspect **admission outcomes, rendered Pod specs, and live proxy readiness**.

### 4.3. Admission Webhook Failure: Fail-Open vs. Fail-Closed?

Kubernetes mutating admission webhooks configure **`failurePolicy`**, timeouts, and selector rules. If the injection webhook is unavailable:

- **Fail-closed admission:** rejects creation of Pods requiring injection; preserves consistency at the cost of blocking deployments.
- **Fail-open admission:** allows Pods to start without expected proxy injection; preserves deployment availability, requiring independent controls to block unprotected workloads.
- **Webhook selector miss:** Pod creates cleanly from its base spec with no webhook error logged.
- **Mutation succeeds, proxy fails Readiness:** Pod spec includes the sidecar, yet the datapath never becomes ready.

Never treat `failurePolicy=Fail` as total protection: host/interface bypasses, app binding, and segmentation still require validation. Where mTLS is mandatory, pair admission with **policy validation + runtime checks + NetworkPolicy/authorization**.

### 4.4. Non-Mesh Workloads Sharing the Cluster

Clusters commonly contain:

- system namespaces excluded from sidecar injection;
- batch or maintenance Jobs running uninjected;
- third-party operators spawning special Pod specs;
- multi-tenant namespaces with differing label/annotation permissions;
- workloads migrated to **ambient** or an alternate mesh mode.

Policy must specify **which workloads are in mesh scope** and what unmeshed Pods may contact. If an unmeshed client can reach an unmeshed backend, **mesh mTLS protects none of that flow**, even inside a mesh-enabled cluster.

### 4.5. "Pod Has a Proxy Container" Is Not Enough

A proxy container may exist while:

1. it still lacks a valid **workload certificate**;
2. it cannot reach the control plane to sync configuration;
3. sidecar readiness has not passed;
4. traffic redirection rules failed to install or were altered;
5. it runs an unexpected mesh revision;
6. traffic skips capture via port/interface exclusions;
7. the application opens a **direct socket** outside interception scope.

Validation must correlate **control-plane intent, live Pod state, dataplane capture rules, and observed traffic outcomes**. Maintain a fleet inventory tracking sidecar/non-sidecar status by namespace, owner, revision, and expected posture rather than merely counting proxy containers.

## 5. Bypasses Due to Traffic Interception Scope

### 5.1. Why Does a Sidecar Need Interception?

In transparent sidecar mode, applications open sockets normally while Pod, host, or CNI rules intercept and steer packets to the proxy without app code changes. Linux packet-filtering implementations generally configure:

- **Outbound capture** from the app to destinations, redirecting to the sidecar's outbound listener;
- **Inbound capture** from the network to app ports, redirecting to the inbound listener;
- **Exclusions** for the proxy's own UID/traffic, control plane, loopback, or approved bypass ports/CIDRs;
- **Return traffic handling** via conntrack or socket metadata depending on dataplane design.

With eBPF, CNI plugins, or ambient mode, interception mechanics differ. **Never conclude capture status by reading iptables alone** if the CNI relies on eBPF or another hook.

### 5.2. Port Exclusions and Exempt Listeners

Meshes often allow **include/exclude inbound or outbound port lists**, app-port overrides, or UID exclusions to prevent proxy loops and accommodate special protocols. If a sensitive listener binds a port **outside inbound capture**, callers may bypass proxy checks where network paths allow.

Illustrative drift scenario:

~~~text
Expected:
  client → destination-sidecar → app TCP/8443
  sidecar verifies mTLS identity and authorization

Configuration drift:
  app listener changed to another port
  traffic capture policy excludes that port

Possible outcome:
  client direct flow reaches app listener
  without expected destination-sidecar authorization
  (only if routes, NetworkPolicy, app policy allow)
~~~

Seeing an excluded port does not prove exploitability on its own. Evaluate **network reachability, firewall/NetworkPolicy, application TLS, and API authorization**. Conversely, do not blindly strip all exclusions: health probes, proxy control ports, and valid outbound exemptions often depend on them.

### 5.3. IP Range, Interface, or Traffic-Class Exclusions

Meshes frequently allow **capture exclusions** for internal ranges, external CIDRs, proxy UIDs, or interfaces. Overly broad exclusions risk:

- outbound flows to private IP blocks skipping the mesh egress gateway;
- traffic over secondary interfaces escaping proxy mTLS and telemetry;
- Pods calling endpoint IPs directly instead of Service FQDNs, matching different capture scopes;
- destination migrations shifting IPs outside configured include-CIDRs;
- unaligned IPv6 vs. IPv4 capture configurations.

Defensive rule: **maintain an inventory of every bypass exception with owner, business justification, CIDR/port/protocol, expiry, and trust boundary**, testing each path explicitly. Never configure `0.0.0.0/0` or `::/0` bypass ranges without formal security review and compensating controls.

### 5.4. Localhost and Same-Pod Communication

Containers within one Kubernetes Pod **share a network namespace**, allowing one container to reach another via **`127.0.0.1`** or **`::1`**. Depending on mesh capture settings, **loopback traffic often skips outbound/inbound proxies**—commonly by design so sidecar and app can talk locally—with important consequences:

- Admin, metrics, or debug ports bound solely to localhost remain reachable by **other containers inside the same Pod**.
- A sidecar cannot isolate **co-located Pod services** from one another using L3/L4 `NetworkPolicy`.
- Local IPC / Unix-domain sockets follow OS permission models different from network mTLS.
- Trust boundaries between an application and helper/sidecar containers must never depend solely on binding to localhost.

**Never assume localhost traffic carries mesh mTLS** unless verified on the actual datapath. Protect sensitive local endpoints with **application authentication, Unix socket file permissions, Pod isolation, and RBAC/admission controls**.

### 5.5. `hostNetwork` and Privileged Workloads

Pods with **`hostNetwork: true`** share the node's network namespace rather than receiving an isolated Pod IP and netns. Traffic typically skips standard per-Pod sidecar redirection, or meshes reject injection altogether depending on implementation.

Recommendations:

- Restrict `hostNetwork` strictly to essential, approved infrastructure workloads.
- Constrain usage via **Pod Security Admission**, RBAC, capability drops, and node firewalls.
- Never allow regular services to flip on `hostNetwork` to "fix DNS or sidecar timeouts."
- Audit node ports, cloud metadata endpoints, kubelet APIs, and host-level IAM access separately.
- Enforce explicit authentication/authorization when host-networked agents call sensitive mesh services.

**Never cite a standard namespace `NetworkPolicy` as proof that `hostNetwork` traffic is isolated**, as CNI enforcement for host-networked Pods varies significantly.

### 5.6. Multiple Interfaces / SR-IOV / Secondary CNIs

A Pod may carry **`eth0`** on the primary CNI alongside **`net1`** on a secondary network. If the sidecar captures only default-interface/default-route traffic while the app binds `net1`, flows bypass mesh mTLS and policy:

~~~text
Pod:
  eth0 (default Pod network): app ↔ mesh sidecar ↔ services
  net1 (secondary network):  app ↔ special network appliance

Question:
  Is net1 traffic captured, denied by CNI/host firewall,
  or intentionally outside mesh with its own TLS/auth?
~~~

Controls include **per-interface ACLs/firewalls, CNI attachment admission restrictions, policy-based routing audits, app-layer TLS/mTLS, and flow logging**. Never assume **secondary CNIs** inherit controls configured on `eth0`.

### 5.7. UDP/QUIC and Unsupported Transport Protocols

Sidecar proxies predominantly focus on TCP/HTTP/gRPC; support for intercepting or securing **UDP/QUIC, ICMP, SCTP, raw sockets, or custom transports** varies widely by mesh, dataplane, and version. Therefore:

- Never claim "mesh mTLS encrypts all Pod traffic" if UDP flows bypass the proxy.
- For **HTTP/3/QUIC**, verify whether gateways/sidecars genuinely act as QUIC/TLS endpoints or pass traffic untouched.
- For UDP/53 DNS, many meshes offer optional DNS capture/proxying, yet **not every setup intercepts DNS by default**.
- For custom UDP protocols, enforce CNI/host/cloud firewalls, protocol authentication, or independent tunnel encryption.

**Absence of HTTP telemetry on non-HTTP protocols** is not automatically a bypass; verify which security policy was actually intended for that transport.

### 5.8. iptables/eBPF Redirection Is Not Authorization

Even when packets enter the sidecar, the proxy might perform pure **TCP forwarding** without checking HTTP authorization. A proxy running **`PERMISSIVE` mTLS** or lacking destination authorization rules will accept traffic as permitted by current config.

Therefore: **in-path ≠ authorized and encrypted**. Verify **effective transport security, verified peer identity, destination policy, app response, and audit verdicts** across every layer.

## 6. Pod Lifecycle and Sidecar Race Conditions

### 6.1. Sidecar Not Ready When Application Starts Sending/Receiving

An application container may start before the proxy is **ready with configuration, workload certificates, and bound listeners**, depending on injection mechanics, startup ordering, and readiness gates. Before capture settles, behavior varies:

- **Fail-closed:** outbound/inbound calls hang or get rejected.
- **Traffic escapes uncaptured:** only if the dataplane or fallback path permits unintercepted forwarding.
- **Proxy accepts packets without certs/routes:** TLS handshakes or routing fail.
- **Pod marked Ready prematurely:** Services send live traffic before the proxy datapath is ready.

Never treat a TCP timeout alone as proof of bypass. Conversely, an application returning HTTP 200 before its sidecar becomes Ready **demands investigation** to confirm whether traffic hit policy or skipped enforcement.

### 6.2. Safe Startup Controls

1. Configure **startup/readiness gates or app-wait hooks** supported by your mesh/platform.
2. Enforce **injection** via admission controls rather than developer convention.
3. Confirm CNI/iptables/eBPF redirection **initializes before endpoints accept live traffic**.
4. Enforce **default-deny and narrow allow `NetworkPolicy` rules** blocking unauthenticated/unintended startup flows.
5. Test behavior during **proxy restarts, certificate renewals, and sidecar revision rollouts**.
6. Tie application readiness probes to vital readiness conditions rather than simple process liveness.

Where a platform supports **native sidecar container lifecycle semantics** or dedicated node agents, use the supported mechanism for your version rather than assuming universal annotations or startup ordering.

### 6.3. Shutdown and Long-Lived Connections

During Pod termination, a sidecar may exit before **long-lived gRPC or WebSocket streams** complete if drain ordering is wrong, causing:

- HTTP 503s, resets, or timeouts unrelated to authorization changes;
- client retries triggering duplicate side effects on non-idempotent operations;
- truncated end-of-session telemetry;
- asymmetric shutdown states between app and proxy.

Do not confuse shutdown resets with security bypasses. Fix **drain policies, graceful shutdowns, `preStop`/termination grace periods, retry idempotency, and tracing**. Never strip out proxies simply to "keep connections alive" without reviewing security impacts.

### 6.4. Sidecar Crashes and Proxy Restarts

A crashed sidecar does not automatically make a Pod **fail open**. Depending on CNI capture rules, app connections commonly fail closed because sockets still redirect to the dead listener—unless fallback routes or uncaptured sockets exist.

Valid sandbox test plan observations:

| Scenario | Question | Evidence |
|---|---|---|
| Proxy not ready | Is the Pod added to Service `EndpointSlice` early? | Pod readiness / `EndpointSlice` |
| Proxy restart | Do inbound/outbound flows fail closed? | CNI drops / proxy logs, app outcome |
| Control plane unreachable | How long do cached configs/certs sustain the data plane? | xDS/cert expiry, proxy status |
| Cert rotation | Do trust-root/identity mismatches break handshakes? | TLS verification logs |
| Pod terminating | Do long-lived streams drain cleanly? | Proxy/app connection metrics |
| Network CNI race | Does capture initialize prior to application sockets? | CNI setup logs + traffic tests |

**Never disrupt production proxies to run failure tests**; use isolated sandboxes, controlled canaries, or approved test environments.

## 7. mTLS Risks During Sidecar Bypass

### 7.1. What Does Mesh mTLS Authenticate?

In mTLS-enabled meshes, proxies present **workload identity certificates** issued by the mesh CA/trust domain—often a **SPIFFE-style identity**:

~~~text
spiffe://corp.example/ns/app/sa/orders-api
~~~

This is an illustrative identity string, not a secret. Verify how your mesh binds **service account, namespace, and trust domain** during certificate issuance; a SPIFFE-formatted string alone proves nothing without cryptographic verification.

mTLS serves two goals:

- **Encrypting traffic between the two TLS endpoints.**
- **Mutually authenticating both endpoints** against CA trust bundles, SAN identities, and policy.

Authorization policies build on verified peer identities, yet **holding a valid certificate does not authorize arbitrary actions**.

### 7.2. `STRICT`, `PERMISSIVE`, and `DISABLE`: Accurate Interpretation

In meshes such as Istio, destination policies commonly choose among modes conceptually summarized as:

| Mode | Typical Behavior at Enforcement Point | Risks / Caveats |
|---|---|---|
| **`STRICT`** | Intercepted inbound listeners require mesh mTLS | Protects captured paths; **does not block uncaptured direct paths by itself** |
| **`PERMISSIVE`** | Accepts both mesh mTLS and plaintext/non-mesh where supported | Aids migration, yet leaves plaintext paths open |
| **`DISABLE`** | Does not require mesh mTLS on that endpoint | Requires independent app TLS/controls for sensitive data |
| **`UNSET`/inherit** | Inherits effective namespace or mesh-wide default | Verify effective state; never guess defaults |

Mode names and precedence rules are **product-specific examples**, not universal Kubernetes `NetworkPolicy` primitives. Verify **effective configuration and live traffic outcomes** on your mesh version.

**A `STRICT` policy helps only when inbound flows actually hit the `STRICT`-enforcing listener.** If a Pod lacks a proxy or listens on an uncaptured port, `STRICT` never executes there.

### 7.3. Three Outcomes of an Attempted Bypass

Suppose a caller lacking a mesh identity attempts to reach `orders-api`:

~~~text
Scenario A:
  Client → destination sidecar STRICT → app
  Expected: deny / failed mTLS; application not reached.

Scenario B:
  Client → app directly via unintended path
  App itself requires valid TLS + authorization.
  Expected: app denies unauthenticated request.

Scenario C:
  Client → app directly via unintended path
  App accepts plaintext or weak identity.
  Possible: missing mesh controls; high risk.
~~~

**Only Scenario C results in unauthorized access** when connectivity and weak backend controls align. Scenarios A and B demonstrate defense layers blocking the flow. Never lump every "missing sidecar trace" case into Scenario C.

### 7.4. Risk of Downgrade from Encrypted to Plaintext

If mesh mTLS is the sole encryption layer between services, bypass enables **plaintext TCP/HTTP** whenever the app and network permit it. High-risk contexts include:

- unencrypted cross-node or cross-zone traffic;
- cloud VPC peering or transit flows spanning trust domains;
- partner or on-premises links;
- node/Pod packet captures or monitoring tools with payload visibility;
- flows carrying tokens, PII, or database credentials.

Defenses:

- Enforce **required mTLS** on controlled endpoints and verify fail-closed behavior.
- Add **application-layer TLS/mTLS** on critical backends for mesh-independent protection.
- Block direct paths via `NetworkPolicy` and firewalls.
- Test certificate validation, trust roots, and **plaintext negative cases** in sandboxes.
- Track encrypted vs. unencrypted flows directly via transport telemetry rather than single HTTP status codes.

Never assume **"private VPC network = encrypted traffic."** Infrastructure encryption guarantees differ, and peer identity/authorization still require explicit verification.

### 7.5. Proxy-Hop Identity vs. End-User Identity

In microservices:

~~~text
User Alice -> Frontend -> API Gateway -> Sidecar -> Orders API
~~~

Mesh mTLS authenticates the **Gateway/Frontend workload identity**, not whether **Alice may read Bob's order**. If traffic bypasses the mesh—or even when it stays inside—the backend must still enforce:

- JWT/OIDC token validation (signature, issuer, audience, expiry);
- resource/tenant authorization (object-level access control);
- input validation, database least privilege, and audit logging;
- rejection of untrusted client-supplied `X-Forwarded-User` or `X-Authenticated-Principal` headers.

**Zero Trust** spans network routing, transport peer identity, workload identity, and business authorization.

### 7.6. Mesh Migration and Mixed-Mode Traffic

During plaintext-to-mTLS transitions, `PERMISSIVE` lets unmeshed clients keep working. Leaving `PERMISSIVE` active indefinitely without auditing peer identities exposes traffic to **unauthenticated plaintext connections**.

Migration workflow:

1. Inventory **all callers and receivers**, including batch Jobs and external gateways.
2. Measure the share of destination traffic carrying **verified mTLS peer identities**, not just proxy Pod counts.
3. Onboard remaining workloads with proper injection and identities.
4. Run failure tests using **clients without mesh identities**.
5. Flip destinations to `STRICT` once dependencies are ready.
6. Retain **`NetworkPolicy` and ingress controls** as independent boundaries.
7. Alert continuously if unexpected plaintext traffic reappears.

**Never flip production to `STRICT` without checking cross-cluster and external callers**—that causes severe outages. Equally, never keep `PERMISSIVE` indefinitely merely to avoid onboarding one legacy client.

## 8. Authorization Bypasses and L4/L7 Policy Confusion

### 8.1. `AuthorizationPolicy` Depends on the Enforcement Point

Service meshes enforce **authorization policies** against source workload identities, namespaces/service accounts, HTTP paths, methods, or custom attributes. If traffic never reaches the proxy, **it cannot inspect or block the request**. Separate four distinct concepts:

- **Policy intent:** documented/API rule intended to block a principal or path.
- **Policy delivery:** control plane pushed the config to target proxies/gateways.
- **Policy enforcement:** live traffic traverses the proxy and gets evaluated.
- **Application authorization:** backend enforces business access rules independently.

Defining a policy on the control plane does not magically turn every socket in the cluster into an enforcement choke point.

### 8.2. Identity-Based Policy Goals vs. IP Rules

Suppose `orders-api` requires:

~~~text
Allow:
  frontend workload identity -> GET /orders/summary
  reporting workload identity -> GET /reports/orders

Deny:
  untrusted-dev -> Orders API
  any caller -> /admin if not dedicated admin identity
  any unauthenticated caller -> sensitive data operations
~~~

When calls traverse the **destination sidecar** with proper L7 policy, the proxy blocks disallowed requests before reaching app code. If a **direct app port** skips that proxy, **the backend must enforce authorization itself**; otherwise business controls fail.

### 8.3. Policy-Intent Example

~~~yaml
# PSEUDO-YAML: NOT a drop-in Istio/Linkerd manifest.
security_intent:
  workload: orders-api
  permitted_sources:
    - service_identity: frontend
      methods: [GET]
      paths: [/orders/summary]
    - service_identity: reporting
      methods: [GET]
      paths: [/reports/orders]
  default_action: deny
  transport:
    require_authenticated_mtls: true
  paths_to_protect:
    - pod_ip_direct
    - service_cluster_ip
    - gateway
    - cross_namespace
    - cross_cluster
  controls:
    network_policy: allow_only_approved_peers
    mesh_destination_proxy: enforce_and_log
    application: validate_user_and_resource_permissions
~~~

**Pseudocode configures nothing.** Translating intent into real mesh manifests requires understanding product-specific inheritance, label selectors, port targeting, action precedence (`CUSTOM`, `DENY`, `ALLOW`), and inbound capture. For example, in some meshes, creating an `ALLOW` policy alters default-deny behavior only for selected workloads—leaving unselected workloads wide open. Never assume "having a policy named `deny-all` in the namespace" protects every service.

### 8.4. HTTP Policy Bypass When Traffic Is Not Classified as HTTP

Even when a proxy sits directly in path, HTTP authorization works only when the proxy:

- classifies and parses traffic as **HTTP/gRPC** per port/protocol configuration;
- inspects **method, path, and headers** via appropriate TLS termination/mode;
- attaches the policy to the active inbound listener;
- avoids routing traffic via opaque TCP passthrough outside L7 inspection.

If applications terminate end-to-end HTTPS so the proxy only sees **opaque TLS ciphertext**, the proxy may apply **L4 peer identity rules** (where mTLS wraps or outer identity exists), yet cannot inspect HTTP paths. Never expect L7 path rules to filter opaque encrypted streams.

### 8.5. Service-to-Service Allow Does Not Replace User Authorization

Even if the mesh allows `frontend` to call `orders-api`, trusting *every request coming from frontend* means any frontend bug or forged call can access another tenant's data.

Split authorization across four layers:

1. **Mesh:** Is `frontend` allowed to reach `orders-api` over this transport/port?
2. **Gateway/API:** Are the user's JWT, identity, and session valid?
3. **Backend application:** May this user/tenant access this specific order object?
4. **Database:** Do query filters, row-level policies, and audits enforce isolation?

Sidecar bypass weakens layer (1) along skipped paths; **never leave layers (2)–(4) missing out of blind trust in layer (1)**.

### 8.6. Checking Enforcement Across Every Hop

For traffic A→B:

| Location | Enforceable Controls | Key Verification Question |
|---|---|---|
| **Source sidecar A** | Outbound routes, timeouts, mTLS origination, partial egress rules | Did the source proxy actually capture the flow? |
| **Kubernetes CNI** | `NetworkPolicy` egress/ingress peers and ports | Enforced on target Pods and active interfaces? |
| **Gateway / Firewall** | Cross-zone policy, L7 checks where terminated | Does routing actually traverse the gateway? |
| **Destination sidecar B** | Peer mTLS, inbound workload authz, L7 rules if HTTP visible | Did packets arrive at the right inbound listener? |
| **Application B** | User/resource authorization, input checks, audit logs | Does it reject bad calls even if mesh is bypassed? |

**Never rely exclusively on outbound source sidecars** for server security when callers can skip outbound capture. Zero Trust pairs **destination-side enforcement + application authorization + independent network segmentation**.

## 9. Telemetry, Detection, and Forensic Risks

### 9.1. How Sidecars Lose Visibility

Sidecars emit telemetry—bytes, request counts, status codes, verified TLS peer identities, retries, latency, trace spans, and auth decisions—for traffic they handle. When a flow bypasses the proxy:

- Proxy **request counts/latency** drop while the app continues serving requests.
- **mTLS peer identity** disappears (though app TLS might still authenticate the caller elsewhere).
- **Mesh authorization deny logs** stay silent even if `NetworkPolicy` dropped connections.
- Mesh **trace spans** vanish for skipped hops while app spans keep firing.
- **Retry and circuit-breaker metrics** miss direct traffic.
- Service graph dashboards **drop edges**, distorting dependency maps.

**Absence of sidecar logs alone never proves a bypass**: collectors or exporters may be down, sampling may omit requests, traffic may be non-HTTP, or workloads may have moved to ambient/waypoint mode.

### 9.2. Telemetry Evidence Matrix

| Source | Evidence Provided | Limitations |
|---|---|---|
| Pod spec / injection audit | Presence of proxy containers, revisions, annotations | Does not prove runtime traffic interception |
| Proxy config / sync status (`xDS`, listeners, certs) | Active configuration loaded on proxy | Does not prove live requests traversed it |
| Proxy access / mTLS / AuthZ logs | Proxy-handled requests and verdicts | Misses traffic outside proxy paths |
| CNI / `NetworkPolicy` flow logs | Pod IPs, ports, network-layer allow/deny | Lacks user/resource authorization detail |
| Node / host firewall logs | Host-level network paths | May see only outer tunnel or NAT IPs |
| Ingress / Egress gateway logs | Boundary requests crossing gateways | Misses direct bypasses skipping gateways |
| Application logs | Requests reaching app code, user/action context | Rarely reports mesh mTLS status directly |
| DNS / Service / `EndpointSlice` | Name resolution and selected endpoints | DNS lookup success ≠ allowed connection |
| Kubernetes audit | Who altered Pods, labels, webhooks, or mesh policies | Does not show data-plane packets |
| Cloud VPC flow logs | L3/L4 flows on VPC/node paths per CNI | Encapsulation or SNAT may hide inner Pod IPs |
| SIEM / collector health | Exporter uptime, ingestion lag, coverage | Cannot prove presence/absence if sources failed |

### 9.3. Detecting Anomalies via App vs. Proxy Count Gaps

Compare the same workload and window:

~~~text
10:00–10:05Z
  orders-app HTTP requests received:  4,800
  destination-sidecar requests seen:   4,600
  known health/local/internal probes:    200

Interpretation:
  Discrepancy has a plausible baseline explanation.
  Not conclusive proof of bypass.
~~~

Now compare an unexplained gap:

~~~text
10:05–10:10Z
  orders-app HTTP requests received:  5,200
  destination-sidecar requests seen:   4,200
  expected exempt probes:                200
  unexplained gap:                       800
~~~

This serves as an **investigation trigger**, not standalone proof of bypass. Evaluate **metric semantics** (requests vs. TCP connections), time alignment/clock skew, sampling, retries, readiness probes, sidecar caches, exporter drops, and alternate legitimate entrypoints.

If reconciliation shows the app serving unauthorized callers with zero proxy/mesh verdict while **CNI/host flow logs show direct packets reaching an uncaptured listener**, evidence of a bypass becomes strong.

### 9.4. Missing mTLS Principal

An HTTP access log showing a source IP without a **mesh peer identity** can stem from:

- traffic not traversing an mTLS proxy;
- the service running `PERMISSIVE` mode and receiving plaintext;
- TLS terminating upstream at a gateway passing headers instead of peer certs;
- omitted log fields or trace/log sampling;
- same-Pod/localhost calls or exempted health probes;
- independent app-level TLS logged elsewhere.

Never assume every request missing a mesh principal is malicious, nor grant trust just because the source IP looks "internal." Define **authoritative identity sources** and log **unknown/missing evidence** explicitly.

### 9.5. Correlating by Pod UID and Event Time

Pod IPs get recycled rapidly. Answering "did `10.244.2.21` lack a sidecar at event time?" requires:

- **Pod UID**, namespace, `serviceAccountName`, owner references, labels, and creation/deletion timestamps;
- Pod IP(s) and host Node IP timelines;
- sidecar container/revision identity and readiness timestamps;
- CNI/IPAM allocation and release logs;
- proxy config versions and certificate serial/expiry timelines where available;
- `NetworkPolicy`/mesh policy versions, change tickets, and Git commits;
- synchronized event timestamps across app, proxy, CNI, and API audit, checking clock skew and ingest lag.

**Never join historical flow logs against the current Pod table and blame whichever Pod happens to hold that IP now.** When records are incomplete, explicitly state attribution limits.

### 9.6. Logging Sensitive Context Safely

Never ship **private keys, mTLS SDS secrets, session tickets, bearer tokens, cookies, or unredacted customer payloads** into shared SIEMs. Even proxy access logs expose paths/queries containing PII unless sanitized via **field-level redaction, bounded retention, and tenant RBAC**.

Proving control enforcement **never requires logging plaintext secrets**. Record workload identity, verified peer, normalized route, policy verdict, request ID, duration, bytes, and status without unnecessary personal data.

## 10. Egress Bypass and Direct-to-Destination Paths

### 10.1. Why Egress Paths Are Frequently Misunderstood

Meshes often deploy an **egress gateway** to govern outbound connections to the Internet, SaaS, or on-prem systems. Yet a gateway protects only flows routed through it. If a Pod reaches external or private destinations via a direct network path, traffic **skips gateway controls**:

~~~mermaid
flowchart LR
    APP["Application Pod"] --> CAP{"Outbound captured?"}
    CAP -- "Yes" --> SP["Source sidecar"]
    SP --> GW["Egress gateway\npolicy, telemetry"]
    GW --> EXT["External API"]
    CAP -- "No" --> ALT["Node NAT / VPC route\nalternate path"]
    ALT --> EXT
    NP["NetworkPolicy / Cloud firewall"] -. "Can deny alternate path" .-> ALT
~~~

### 10.2. Common Configuration Causes

- Uninjected namespaces or Pods.
- Overly broad outbound IP or port exclusions.
- App routing over secondary interfaces or `hostNetwork`.
- Egress gateway policies mismatching host, port, or protocol.
- DNS resolving new IPs not yet updated in `ServiceEntry`/egress policies.
- Direct Node NAT, VPC peering, or private endpoints bypassing the gateway.
- Sidecars forwarding opaque TCP while gateway policies match only HTTP.
- Misinterpreting an internal-only mesh configuration as enforcing global egress control.

### 10.3. `ServiceEntry` or External Registries Are Not Firewalls

Some meshes provide external service registry objects to declare external hosts and routing rules. Adding such resources guides sidecar routing, yet **neither forces unproxied Pods through proxies nor blocks direct Node/VPC egress**. If policy requires **"deny all outbound except approved destinations,"** enforce:

1. Egress **`NetworkPolicy`** or CNI security rules;
2. Cloud firewalls, security groups, and NAT policies restricting destinations;
3. Verified sidecar-to-egress-gateway routing;
4. DNS egress/gateway controls closing covert DNS tunnels or alternate resolution paths;
5. Application, IAM, and resource-policy checks at destination services.

Without independent network enforcement blocking direct paths, treat mesh external registries strictly as **routing/discovery config**, not egress isolation.

### 10.4. Data Exfiltration via Private Networks

Egress risk extends well beyond the public Internet. Pods can access **VPC peers, PrivateLink/private endpoints, on-prem VPNs, object storage APIs, or adjacent clusters** whenever routes and IAM permit. If SIEM monitors only the public Internet egress gateway, exfiltration can traverse **unmonitored private links**.

Controls:

- Network segmentation/`NetworkPolicy` covering east–west and cloud private egress.
- VPC/Transit firewalls, route-table isolation, and private-endpoint resource policies.
- mTLS, API authorization, and DLP aligned to data classification.
- Flow logs at CNI, node, VPC, and destination services—not solely egress proxies.
- Negative egress tests covering unapproved IPv4 and IPv6 targets.

**Private network reachability never implies approved data sharing**, and a sidecar never replaces cloud IAM or data-resource permissions.

### 10.5. Direct Pod IP and Service/Gateway Bypass

A backend exposed via Gateway/WAF/Service also listens on its **Pod IP** and potentially `NodePort`/`LoadBalancer` paths. Internal callers able to route directly to the Pod IP can skip the gateway depending on network policies:

- **Bypassing the Gateway** does not automatically **bypass the destination sidecar**, which may still intercept inbound traffic.
- **Bypassing the destination sidecar** occurs if the app port is excluded, the Pod lacks injection, uses `hostNetwork`, or takes an uncaptured path.
- If the Gateway runs L7 auth/WAF while the backend trusts network location alone, **direct Pod access strips critical defenses**.

Always combine **direct-origin network restrictions** with **backend application authorization**, never relying on Ingress/Gateway hostnames as your sole defense.

## 11. Ambient / Sidecarless Meshes: No Sidecar ≠ Automatic Bypass

### 11.1. Sidecars Are Not the Only Mesh Architecture

Modern meshes also run **node-level tunnels/proxies**, **ambient data planes**, **waypoint proxies**, eBPF engines, or gateway-hybrid topologies instead of injecting a proxy container per Pod. In these designs, **having zero sidecar container is expected architecture**, not a vulnerability.

Ask the right architectural questions:

1. Which mesh mode is the workload **enrolled** in?
2. Which data-plane component enforces **L4 mTLS and workload identity**?
3. Is L7 HTTP authorization routed through a **waypoint or gateway**?
4. Does that mode cover **`hostNetwork`, secondary interfaces, and direct Pod IPs**?
5. Can positive and negative tests prove enforcement **on the live traffic path**?

### 11.2. L4 and L7 Are Not Equivalent

In split ambient designs, a node-level tunnel secures **L4 transport**, while L7 routing and authorization rely on a **separate waypoint or L7 proxy**. Consequently:

- Active L4 mTLS does not guarantee HTTP path or JWT rules are enforced.
- Ambient L4 enrollment does not guarantee traffic passes through an L7 waypoint.
- Waypoints enforce policy strictly on flows routed/enrolled through them per mesh rules.
- DNS, Service routing, cross-namespace traffic, and direct IP calls all require explicit verification.
- Mixed sidecar + ambient migrations can yield uneven policy coverage if uncoordinated.

**Never apply a rigid "every Pod must contain a sidecar container" audit rule** to clusters running sidecarless data planes. Track **mesh mode, active enforcement point, and empirical test proof**.

### 11.3. Classifying Legitimate Sidecarless Modes vs. Bypasses

| Observation | Likely Nature | Required Evidence |
|---|---|---|
| No sidecar, Pod enrolled in ambient | Normal architecture | Node tunnel/waypoint status, policy tests |
| No sidecar, Pod un-enrolled | Unprotected by mesh | Admission/inventory, network/app controls |
| Sidecar present, traffic skips it | Bypass or exclusion | Proxy config, CNI paths, app/network logs |
| L4 mTLS active, L7 rules never fire | Missing waypoint/L7 path | Waypoint routing, HTTP deny tests |
| Proxy failed, direct traffic still hits app | Suspected fail-open / bypass | Trace timeline, live path, backend auth |
| Sidecar telemetry absent, CNI mTLS active | Telemetry gap or different mode | Collector health and dataplane logs |

### 11.4. Migrations Must Not Leave Gray Zones

When migrating between sidecar and ambient modes:

- Track **exactly which mode governs each Pod** using selectors/labels and versioned inventories.
- Reconcile **mTLS identity semantics**, trust domains, and certificate rotation across modes.
- Explicitly verify where **L7 authorization, ingress/egress controls, and logging** execute.
- Block direct routes bypassing both modes using network and app controls.
- Test **cross-mode flows (A→B, B→A)** plus external callers.
- Watch ALPN/protocol detection, gRPC/HTTP2 behavior, gateways, and latency.
- Decommission old sidecar policies only after confirming equivalent enforcement.

**Connectivity alone never proves equivalent security posture.** Migrations must verify **security invariants**, not just HTTP 200s and latency.

## 12. Defense in Depth: Stopping Bypasses Even When Proxies Are Off-Path

### 12.1. Layered Protection

~~~mermaid
flowchart TD
  SRC["Caller Pod / External client"] --> FW1["Source NetworkPolicy + cloud egress"]
  FW1 --> NET["CNI / VPC / transit network"]
  NET --> FW2["Destination NetworkPolicy / firewall"]
  FW2 --> MESH["Mesh data plane if enrolled\nmTLS and workload authorization"]
  MESH --> APP["Application authn / authz\nresource-level checks"]
  APP --> DB["Data service + IAM/DB permissions"]
  ADM["Admission, RBAC and Pod Security"] -. "Prevent unauthorized mesh opt-out" .-> SRC
  ADM -. "Enforce target workload posture" .-> MESH
  OBS["Audit, flow logs, proxy/app telemetry"] -. "Observe decisions" .-> NET
  OBS -. "Correlate identity and action" .-> APP
~~~

**Physical packet ordering varies**; `NetworkPolicy` does not create a proxy hop, gateways often precede destination CNIs, and checks repeat across zones. The principle is ensuring **no single failed layer collapses total trust**.

### 12.2. Kubernetes `NetworkPolicy` Must Actually Be Enforced by the CNI

Under standard Kubernetes `NetworkPolicy`:

- Policies select Pods inside a namespace via `podSelector`.
- Ingress and Egress isolation act independently per `policyTypes`.
- Allow rules across matching policies are **additive**; one broad allow policy opens access across selected Pods.
- Pod A → Pod B requires **both A's egress and B's ingress** to allow the flow when both directions are isolated.
- Creating a `NetworkPolicy` object **does not guarantee the CNI enforces it**.
- `hostNetwork`, secondary interfaces, NAT, and Service translation semantics vary by CNI.

Sample **default-deny ingress** baseline for a lab namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: baseline-deny-ingress
  namespace: mesh-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This provides **baseline isolation in `mesh-lab`** only when supported by the CNI. Explicit allow policies must accompany it for legitimate flows; **never drop this directly onto `kube-system` or production** without dependency mapping and rollback plans, and never widen rules to "allow all" just to mask a mesh failure before finding the root cause.

### 12.3. Narrow Source/Destination Selectors and Ports

Suppose `mesh-lab` contains `app=frontend` Pods and `app=orders` Pods. A narrow ingress rule for Orders:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: mesh-lab
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

This constrains **network reachability by Pod labels**, yet never proves `frontend` holds a valid mTLS identity or user token. Pair it with **admission/RBAC** so untrusted actors cannot forge `app=frontend` Pod labels, plus **mTLS and app authorization** to block spoofed principals.

**Interception note:** sidecars may listen on special inbound ports before forwarding to the app port. `NetworkPolicy` normally matches the **destination Pod/app port** per CNI ordering, though NAT, host, and gateway interactions vary—verify against live traffic rather than opening sidecar internal ports broadly.

### 12.4. Preventing Direct-to-Pod Bypasses

When gateways or sidecars act as mandatory enforcement points:

1. Restrict backend Pod ingress strictly to **approved workloads or gateway peers**.
2. Avoid exposing app admin or debug ports via `Service`, `NodePort`, or `LoadBalancer`.
3. Block direct VPC-peer or Internet origin access via **cloud security groups, NACLs, and firewalls**.
4. Constrain **egress from untrusted namespaces** toward sensitive Pod subnets and ports.
5. Add independent application TLS/mTLS and authorization where required.
6. Audit all **alternate paths**: Pod IP, Service VIP, Node IP, `hostNetwork`, IPv6, secondary interfaces, and cross-cluster private links.

Never rely on "obscure" DNS names or Service naming conventions to prevent direct access—any caller discovering the Pod IP can connect if the network route stays open.

### 12.5. Blocking Unauthorized Opt-Outs via Admission and RBAC

Developers and workload service accounts should not be permitted to arbitrarily:

- attach **opt-out** labels/annotations disabling mandatory mesh enrollment;
- change namespace-wide injection or revision labels;
- launch **`hostNetwork`, privileged, or `NET_ADMIN` Pods** without explicit approval;
- tamper with CNI or sidecar redirection rules;
- alter mesh mTLS/`AuthorizationPolicy` rules or delete proxy/gateway configs;
- spoof **privileged Pod labels** to satisfy `NetworkPolicy` selectors;
- spin up `Service`/`NodePort`/`LoadBalancer` objects creating alternate paths to backends.

Controls:

- Least-privilege Kubernetes **RBAC** across Pods, Deployments, namespaces, and mesh CRDs.
- **Validating admission policies (Gatekeeper, Kyverno, or Kubernetes ValidatingAdmissionPolicy)** blocking unauthorized opt-outs, revision edits, `hostNetwork`, and elevated capabilities.
- Clear namespace ownership and time-bounded exception approvals.
- **GitOps / policy-as-code** drift detection.
- Audit trails recording actor, changed fields, and timestamps.

Admission guards **what enters the cluster**, not runtime packet paths—so keep both runtime checks and admission enforcement active.

### 12.6. Defending Against Proxy Compromise

If a sidecar or mesh identity component is compromised, `NetworkPolicy` and application authorization help contain blast radius even though they cannot remove every risk:

- Isolate trust domains and certificate issuance scopes across tiers.
- Restrict access to SDS sockets, secret mounts, and projected identity tokens.
- Harden sidecar images, resource limits, seccomp profiles, and Linux capabilities per vendor guidance.
- Never expose proxy admin/stats ports onto external or shared Pod interfaces.
- Enforce short certificate lifetimes, rotation, and revocation plans.
- Maintain **backend resource-level authorization** so even a valid workload cert cannot access arbitrary data.

A mesh identity certificate attests workload/trust-domain membership to the CA—**not blanket access to every database**.

### 12.7. Safeguards When Ports Must Be Exempted

Ports serving health probes, metrics scraping, or bootstrap functions sometimes require capture exemptions. When unavoidable:

1. Document business and operational justification.
2. Restrict **bind address, port, and allowed source peers**—never default to allow-all.
3. Enforce tight **`NetworkPolicy`/host firewall rules** and admission guardrails.
4. Never expose administrative actions or secrets on an **unauthenticated probe endpoint**.
5. Add app TLS/authentication or an isolated proxy if identity verification is needed.
6. Separate metrics listeners from core business API ports wherever possible.
7. Log exemptions in an inventory and schedule recurring negative access tests.

**An exempt liveness port must never become a backdoor to an admin API.**

## 13. Verifying That Traffic Truly Traverses the Sidecar

### 13.1. End-to-End Verification Instead of Single Dashboards

Verification should link **three corroborating layers of evidence**:

**(A) Config intent:** which workloads, directions, ports, and identities are policies intended to protect?

**(B) Runtime state:** is the Pod enrolled in the right mesh mode, is its sidecar/capture/waypoint Ready, and have routes, certs, and policies synced?

**(C) Traffic evidence:** do positive and negative test requests produce expected outcomes and log at the **intended enforcement point**?

| Verification Layer | Positive Proof Required | Negative Proof Required |
|---|---|---|
| Admission | Mandatory workloads enroll in target mesh mode | Workloads cannot opt out without authorization |
| Runtime | Sidecar/ztunnel/waypoint holds synced config and valid certs | Unprotected Pods cannot silently join production traffic |
| Traffic capture | Valid calls reach backend through enforcement point | Alternate routes cannot skip enforcement |
| mTLS | Peer identity cryptographically verified | Unauthenticated peers blocked from sensitive endpoints |
| Authorization | Approved principal/action permitted | Disallowed principal, scope, or action denied |
| `NetworkPolicy` | Approved peer/port reachable | Unapproved namespaces/ports blocked |
| Logging | Proxy/CNI/app records correlate for the flow | Missing telemetry triggers alerts instead of passing silently |

### 13.2. Read-Only Kubernetes Commands for Authorized Operators

Run only in **authorized lab namespaces or owned workloads**:

~~~bash
# List Pods and actual running container states.
kubectl get pods -n mesh-lab -o wide

# Inspect Pod spec, annotations, service account, and container readiness.
kubectl get pod orders-api -n mesh-lab -o yaml

# Check namespace labels including mesh mode/revision tags.
kubectl get namespace mesh-lab --show-labels

# Inspect NetworkPolicy, Service, and EndpointSlice objects in namespace.
kubectl get networkpolicy -n mesh-lab -o yaml
kubectl get svc -n mesh-lab
kubectl get endpointslice -n mesh-lab

# Inspect events for scheduling, sandbox, admission, or readiness failures.
kubectl describe pod orders-api -n mesh-lab
~~~

**Note:** Pod YAML and logs can expose sensitive environment variables or metadata in misconfigured clusters; redact before pasting into public tickets. Do not enumerate cluster-wide resources if granted only namespace-level access.

### 13.3. Checking Sidecar and Proxy Membership

In Istio/Envoy sidecar deployments, operators commonly inspect status with commands like:

~~~bash
# Use only if istioctl is installed for your version and authorized by RBAC.
# Check proxy-to-control-plane sync status.
istioctl proxy-status

# Inspect proxy config for an authorized managed Pod.
# Verify exact syntax with the installed istioctl help output.
istioctl proxy-config listeners orders-api.mesh-lab
istioctl proxy-config clusters orders-api.mesh-lab
~~~

These commands illustrate **what to inspect**, not a universal syntax across every version. Linkerd, ambient deployments, and other meshes use different tools and may have **no sidecar container to inspect**. Some `proxy-config` dumps expose large or sensitive structures—filter required fields and handle output carefully.

Verify:

- Expected sidecar container or node-level proxy is active for the target mode.
- **Inbound and outbound listeners** bind the expected ports.
- **Routes and cluster endpoints** match intended services and ports.
- **mTLS policies, cert identities, and trust bundles** are loaded.
- **Authorization filters/rules** sit on the listener protecting sensitive traffic.
- Proxy readiness and sync status show zero rejected configs or expired certs.
- Counters/logs increment on authorized lab test calls.

**Valid proxy configuration alone never proves traffic did not take another route.** Combine config checks with end-to-end traffic tests and CNI/app telemetry.

### 13.4. Recording Per-Flow Evidence

~~~text
Flow ID: F-ORD-001
Source: frontend Pod UID=...
Source SA/identity: frontend
Destination: orders Pod UID=...
Method/path: GET /orders/summary
Network path: Service DNS -> backend Pod
Capture expected: source outbound + destination inbound
Transport required: mesh mTLS, verified peer identity
NetworkPolicy: allow frontend -> orders TCP/8080
Application authorization: orders:read-summary
Expected: 200 + proxy/CNI/app event correlation
Observed: ...
Deviation: ...
~~~

Negative flow record:

~~~text
Flow ID: F-ORD-002
Source: untrusted Pod UID=...
Destination: orders API
Path: direct Pod IP or approved test Service URL
Expected: connection denied by NetworkPolicy
          OR mesh/app authentication/authorization denied
          according to explicit policy
Observed: ...
Expected blocker location: ...
Evidence: ...
~~~

**Never expect every denial to return HTTP 403.** `NetworkPolicy` causes drops or timeouts; TLS mismatches fail handshakes; proxy/app authorization returns HTTP rejections. **What matters is blocking unauthorized execution**, not identical error codes.

### 13.5. Separating mTLS Verification from Application Checks

Break test results cleanly across layers:

~~~text
Network layer:
  TCP connection allowed?  yes/no
Mesh transport:
  Authenticated mTLS peer identity?  yes/no/unknown
L7 proxy policy:
  Accepted HTTP method/path?  yes/no/not-applicable
Application layer:
  Authenticated user/service?  yes/no
Authorization:
  Principal allowed action/resource?  yes/no
Telemetry:
  Source proxy, destination proxy, CNI, app logs?  complete/missing
~~~

An HTTP 200 from an API **never proves mesh mTLS is active**, because the API might return 200 over an unblocked plaintext path. Likewise, a successful TLS handshake **never proves end-user authorization**.

### 13.6. Detecting Uninjected Pods Across a Fleet

Counting containers is too crude. Build a posture inventory capturing:

| Field | Purpose |
|---|---|
| Cluster / namespace / Pod UID / owner | Identifies responsible workload team |
| Expected mesh mode | `sidecar`, `ambient`, or approved `out-of-scope` |
| Injection status / revision | Confirms workload enrolled properly |
| Sidecar / ztunnel / waypoint readiness | Confirms live data-plane health |
| Capture scope | Lists excluded ports, interfaces, or protocols |
| Effective mTLS / AuthZ | Records active endpoint enforcement posture |
| `NetworkPolicy` coverage | Confirms independent network isolation |
| Exemption owner / reason / expiry | Tracks approved exceptions |
| Last positive / negative test | Records freshest verification proof |
| Telemetry / exporter health | Confirms observability is actually intact |

Spotting an unmeshed Pod in a **sensitive namespace** calls for checking **endpoint reachability and service inclusion** before crying "compromised"—it might be a system job, a migration artifact, or injection drift.

## 14. Controlled Lab: Proving Enforcement and Detecting Bypasses

### 14.1. Goals and Prerequisites

This lab **never requires disabling production mTLS or poking holes in live clusters**. Its goal is observing **proxy-in-path**, running negative calls from an untrusted Pod, correlating logs, and confirming Pod/mesh enrollment.

Prerequisites:

- An isolated Kubernetes **sandbox** with a mesh installed per platform procedures.
- Permissions to create lab workloads inside a dedicated namespace.
- A CNI enforcing `NetworkPolicy` if testing the network segmentation layer.
- Security/platform-approved container images and tools.
- Read RBAC for Pod/proxy logs and proxy status.
- Zero production secrets or customer data in the lab.

**If your sandbox lacks a service mesh**, complete the inventory, `NetworkPolicy`, and mTLS threat-modeling sections without claiming runtime mesh verification.

### 14.2. Lab Topology

~~~mermaid
flowchart LR
  subgraph CL["Kubernetes training cluster"]
    F["frontend Pod\nmesh-enrolled"]
    U["untrusted Pod\nuntrusted identity"]
    SP["source proxy\nif sidecar mode"]
    DP["destination proxy\nif sidecar mode"]
    A["orders-api Pod\nTCP/8080"]
    F --> SP
    SP --> DP
    DP --> A
    U -. "negative test" .-> NP["NetworkPolicy\nor mesh AuthZ deny"]
    NP -. "deny" .-> A
  end
  C["Mesh control plane"] -. "config/certs" .-> SP
  C -. "config/certs" .-> DP
~~~

This depicts a **sidecar lab**; for ambient meshes, swap `SP`/`DP` for node-level tunnels and waypoints. Never attach the untrusted Pod to production routes or grant unnecessary Kubernetes RBAC/IAM.

### 14.3. Minimal Sandbox Workload Manifest

Sandbox-only namespace and test backend Pod:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: mesh-lab
  labels:
    owner: security-training
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: mesh-lab
  labels:
    app: orders
spec:
  automountServiceAccountToken: false
  containers:
    - name: orders
      image: python:3.12-alpine
      command:
        - python
        - -u
        - -m
        - http.server
        - "8080"
        - --bind
        - 0.0.0.0
      ports:
        - containerPort: 8080
          name: http
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: mesh-lab
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**This is not a production manifest**: it omits probes, resource limits, pinned image digests, app TLS/auth, HA, and real business logic. The `owner` label **does not trigger mesh injection**—platform admins must enroll `mesh-lab` or Pods per your mesh mode **before creating the Pods**, keeping Pod Security Admission intact.

### 14.4. Two Client Pods with Distinct Roles

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: mesh-lab
  labels:
    app: frontend
spec:
  automountServiceAccountToken: false
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
---
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-client
  namespace: mesh-lab
  labels:
    app: untrusted
spec:
  automountServiceAccountToken: false
  containers:
    - name: test
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
~~~

**Labeling `frontend` vs. `untrusted` demonstrates `NetworkPolicy` selectors only**, not cryptographic workload identities. Testing **mTLS source principals** requires dedicated `ServiceAccount` bindings managed by your mesh/platform rather than label swaps.

### 14.5. Baseline Network Deny/Allow

With a policy-enforcing CNI, apply **baseline default-deny ingress** plus narrow allow for `frontend` TCP/8080 inside `mesh-lab` as in Section 12:

- **Allow:** `frontend` → Orders TCP/8080.
- **Deny:** `untrusted-client` → Orders TCP/8080.
- **Dependencies:** allow strictly required DNS and mesh control-plane communications rather than opening all egress.

Note: to test **mesh mTLS/AuthZ independently of `NetworkPolicy`**, a flow blocked early by `NetworkPolicy` **never reaches the destination proxy**, so it tests CNI filtering rather than mesh AuthZ. Use a dedicated sandbox path permitted at L3/L4 up to the proxy yet denied by mesh principal/action policy without opening production services.

### 14.6. Positive Test: Request via Service

Once Pods are Ready and policies/enrollment are active:

~~~bash
# Inspect Pods, containers, and service endpoints.
kubectl get pod -n mesh-lab -o wide
kubectl get pod orders-api -n mesh-lab -o yaml
kubectl get service -n mesh-lab
kubectl get endpointslice -n mesh-lab

# Call via Service DNS from the sandbox frontend Pod.
kubectl exec -n mesh-lab frontend -- \
  wget -T 5 -qO- http://orders-api:80/
~~~

Expected outcomes:

1. Request succeeds when gateway, mesh, and app policies allow it.
2. **Request/connection telemetry appears at source and destination sidecars** when intercepted.
3. Destination sidecar records **verified peer identity** when mTLS is enforced.
4. `orders-api` logs the request; `NetworkPolicy` allows the verified caller.
5. If proxy logs are absent, investigate exporter/config/mesh mode before assuming bypass.

**An HTTP 200 from Python's server proves only HTTP reachability**, not mTLS or identity enforcement—check proxy certificates and transport logs.

### 14.7. Negative Test: Unauthorized Caller

~~~bash
# Lab command targeting only an endpoint owned by your test setup.
kubectl exec -n mesh-lab untrusted-client -- \
  wget -T 3 -qO- http://orders-api:80/
~~~

Expected behavior when `NetworkPolicy` denies: `untrusted-client` **cannot reach the app** (timing out or failing to connect per dataplane). Where `NetworkPolicy` permits L3/L4 reachability while mesh AuthZ denies, the proxy drops or rejects per protocol. **Never grant `untrusted-client` extra privileges just to make tests look tidy.**

Cross-check simultaneously:

- Does `NetworkPolicy` match the intended Orders/`frontend`/`untrusted` Pod labels?
- Is another egress `NetworkPolicy` blocking the caller?
- Did the **destination sidecar** log the call, or was it dropped earlier?
- Did the app container see any request?
- If an unapproved caller reached the app, is the fault a **`NetworkPolicy`/capture gap or an authorization rule bug**?

### 14.8. Comparing Direct Pod IP vs. Service Path in Sandbox

Test a **sandbox-owned endpoint** directly via its Pod IP read from Kubernetes. This is **not an instruction for probing production**; it proves the **direct Pod IP path enforces the same policy**.

~~~bash
# Read Pod IP of orders-api inside the lab.
kubectl get pod orders-api -n mesh-lab \
  -o jsonpath='{.status.podIP}'

# Compare Service vs. direct Pod IP behavior from the lab client.
# Substitute TEST_POD_IP with the inspected lab IP; never probe other workloads.
kubectl exec -n mesh-lab untrusted-client -- \
  wget -T 3 -qO- http://TEST_POD_IP:8080/
~~~

**Expected:** an untrusted caller denied at the Service must **never succeed via direct Pod IP** when uniform security controls are required. If results diverge, pinpoint where denial occurred: Service/gateway, CNI, sidecar, or app—never blame the sidecar blindly without checking whether the Service path traversed a Gateway skipped by direct IP calls.

### 14.9. Evaluating Missing-Sidecar Risk via Config Review

Assess **uninjected Pod risk** without damaging your sandbox:

1. Compare **Pod specs and Pod templates** against expected mesh modes.
2. Check whether any unenrolled Pods sit behind live **Service endpoints**.
3. Check whether `NetworkPolicy`, host firewalls, or cloud security groups allow untrusted callers to reach app ports.
4. Check whether the app implements independent **TLS and authentication**.
5. If live negative testing is required, run it strictly on an **isolated sandbox workload** with documented rollback.
6. Audit admission enforcement: would validating admission block unmeshed Pods in strict mTLS namespaces?

Never strip sidecars, hack iptables, or weaken production rules merely to run a training exercise.

### 14.10. Security and Availability Verification Matrix

| ID | Sandbox or Simulated Test | Expected Outcome | Evidence |
|---|---|---|---|
| M01 | App Pod enrolled per required mode | Injection/enrollment matches policy | Pod spec + proxy status |
| M02 | Injection enabled after Pod creation | Pre-existing uninjected Pod flagged | Pod UID/creation time & containers |
| M03 | Approved `frontend` → Orders Service | Allowed across `NetworkPolicy`/mTLS/AuthZ | CNI + proxy + app logs |
| M04 | `untrusted` → Orders Service | Denied per policy | Negative test, zero app execution |
| M05 | `untrusted` → Orders Pod IP directly | Denied; zero gateway/mesh bypass | Endpoint tests, CNI/proxy/app logs |
| M06 | `frontend` → Orders bad method/scope | L7 or app authorization deny | AuthZ decision & app audit |
| M07 | Caller lacks mTLS identity vs. `STRICT` | Rejected at enforced listener | TLS verification log |
| M08 | Traffic hitting `PERMISSIVE` destination | Plaintext path flagged for remediation | Peer identity / transport labels |
| M09 | Pod proxy not Ready | Blocks unsafe traffic; readiness safe | Pod events / `EndpointSlice` |
| M10 | Proxy restarted (simulated) | Fail-closed/failover behavior verified | Flow, connection, & readiness logs |
| M11 | Exempt probe/liveness port | Exposes zero admin actions | Port inventory, auth response |
| M12 | Same-Pod container calls localhost | Local path documented & controlled | App logs, local test |
| M13 | `hostNetwork` Pod (simulated) | Never assumed equivalent to CNI Pod | Pod spec, host firewall/CNI rules |
| M14 | Secondary interface flow (simulated) | Dedicated ACL/TLS or documented exception | CNI attachment route/policy |
| M15 | UDP/QUIC traffic in cluster | Mesh coverage/gap explicitly proved | CNI / protocol logs |
| M16 | Outbound skipping egress gateway | Blocked by network/cloud controls | Egress policy + flow logs |
| M17 | DNS resolves private endpoint IP | Identity and routing still verified | DNS, TLS, VPC flow logs |
| M18 | Mixed sidecar/ambient cross-traffic | Policy parity confirmed | Enrollment + mTLS/AuthZ tests |
| M19 | TLS certificate rotation | Fresh full handshakes verify peers | TLS / cert lifecycle metrics |
| M20 | Wrong mesh principal on allowed TCP port | Rejected by L7 mesh or app authz | Identity in proxy/app logs |
| M21 | Direct Pod IP skips Gateway | Mandatory WAF/AuthZ never skipped | Network deny or backend auth |
| M22 | Pod IP recycled after restart | Attributed via Pod UID + event time | IPAM/Pod/audit timeline |
| M23 | Collector/exporter down | Visibility alert fires instead of silent gap | Exporter health metrics |
| M24 | Egress over VPC peering/VPN | Strictly approved destinations + audit | CNI + cloud logs |
| M25 | CNI lacks `NetworkPolicy` enforcement (sim) | Never claim network-layer deny coverage | CNI capability tests |
| M26 | Direct HTTP carries valid app auth, lacks mTLS | Allowed only if explicitly permitted; else denied | App logs + mesh identity |
| M27 | Valid mTLS handshake, unauthorized user | Denied by application authorization | API resource-level audit |
| M28 | App returns 200, proxy telemetry blank | Coverage gap investigated, never assumed safe | Correlation & exporter health |
| M29 | Approved port exclusion | Leaks zero sensitive data/management | Exception register + negative tests |
| M30 | Rollout `PERMISSIVE` → `STRICT` | Approved traffic stays healthy; untrusted fails | Canary SLO + AuthZ/TLS metrics |

Execute **M09–M10, M13–M15, M18–M19, M23–M25, and M29–M30** solely via simulation or dedicated sandboxes under full authorization. Never kill proxies, tamper with trust roots, inject bypass routes, or break CNIs on live user-serving clusters.

### 14.11. Synthetic Consolidated Log Exercise

~~~json
[
  {
    "event_id": "LB01",
    "event_time": "2026-11-28T06:00:00Z",
    "source": "kubernetes-audit-synthetic",
    "action": "PodCreated",
    "pod": "orders-api",
    "pod_uid": "orders-v2-uid",
    "mesh_mode": "sidecar",
    "proxy_ready": true
  },
  {
    "event_id": "LB02",
    "event_time": "2026-11-28T06:01:00Z",
    "source": "destination-proxy-synthetic",
    "request_id": "req-001",
    "verified_peer": "spiffe://corp.example/ns/mesh-lab/sa/frontend",
    "policy_decision": "allow",
    "http_status": 200
  },
  {
    "event_id": "LB03",
    "event_time": "2026-11-28T06:01:05Z",
    "source": "cni-flow-synthetic",
    "src": "untrusted-client",
    "dst": "orders-api",
    "dst_port": 8080,
    "decision": "deny"
  },
  {
    "event_id": "LB04",
    "event_time": "2026-11-28T06:02:00Z",
    "source": "application-synthetic",
    "request_id": "req-004",
    "remote_ip": "10.244.1.25",
    "http_status": 200,
    "proxy_request_id": null
  },
  {
    "event_id": "LB05",
    "event_time": "2026-11-28T06:02:01Z",
    "source": "collector-health-synthetic",
    "collector": "destination-proxy-logs",
    "healthy": false
  }
]
~~~

**Accurate interpretation:**

- **LB01** confirms Pod creation in sidecar mode with proxy Ready per audit; runtime traffic capture still requires verification.
- **LB02** shows a request carrying a verified mTLS peer identity permitted at destination proxy; resource-level authorization still requires app audit review.
- **LB03** shows CNI denying an untrusted call prior to reaching the proxy.
- **LB04** shows the app logging a 200 with `proxy_request_id: null`, while **LB05** reports `destination-proxy-logs` collector unhealthy. Bypass is **not yet proven**: correlate event timestamps, exporter loss, CNI flow paths, and caller identity.

Never fabricate an identity for `proxy_request_id=null` or assume malicious activity solely because telemetry dropped out.

### 14.12. Lab Deliverable Requirements

Learners submit:

1. A diagram mapping every **TLS endpoint and sidecar/ambient enforcement point** for Frontend → Orders.
2. An audit table listing **Pod runtime states**, mesh modes/revisions, and capture exemptions.
3. **At least 10 positive/negative test records** selected from M01–M30 with source/dest, expected decision, and multi-layer evidence.
4. An analysis of **LB01–LB05**, explicitly listing **missing evidence** needed before confirming a bypass.
5. A **default-deny + allow-frontend `NetworkPolicy`** alongside why it cannot enforce L7 authorization alone.
6. An admission/RBAC control design **blocking unauthorized injection opt-outs**.
7. Sandbox verification comparing **direct Pod IP vs. Service/Gateway**.
8. An incident runbook for **missing sidecars or unready proxies**, distinguishing security incidents from availability failures.
9. A **`PERMISSIVE` → `STRICT` migration plan** with canary gates, rollbacks, and external dependency checks.
10. An architectural explanation of **sidecarless ambient mode** maintaining L4 mTLS and L7 waypoint enforcement.

**Pass criteria:** never treat HTTP 200 or proxy container counts as standalone proof; identify exact enforcement gaps, execute negative tests, supply evidence from at least two independent layers, and preserve lab isolation.

## 15. Threat Modeling: Risks of Assuming Sidecars Are Always Present

### 15.1. Assets and Trust Boundaries

Before scoring bypass risks, catalog **what proxies are protecting**:

- **Sensitive data:** PII, tokens, payment/medical records, database payloads.
- **Workload identity:** service accounts, SPIFFE IDs, mTLS certificates, and trust bundles.
- **Authorization policies:** allowed principals, namespaces, HTTP paths, and RBAC scopes.
- **Ingress/egress boundaries:** WAFs, API gateways, egress gateways, firewalls, and VPC/Transit routes.
- **Control-plane rights:** permissions to spawn Pods, edit labels, alter mesh policies, change capture rules, and touch CNI configs.
- **Observability:** proxy access logs, CNI flows, application audit trails, and collector availability.
- **Availability:** sidecar readiness, control plane uptime, IPAM/CNI health, certificate lifecycles, and graceful drains.

**Bind threat models to concrete data flows**, not raw sidecar counts. An uncaptured path into a sensitive customer-data service carries vastly higher impact than an intentionally exempted health-check endpoint.

### 15.2. Risk Matrix

| ID | Risk | Precondition | Potential Impact | Defense / Verification |
|---|---|---|---|---|
| SM-01 | Missing proxy on subset of replicas due to injection drift | Legacy Pods or selector mismatch | Partial backend unguarded by mesh policy | Per-Pod-UID inventory, strict admission |
| SM-02 | Sidecar present, listener/capture missing | Bad redirect rules or port scopes | Direct app listener skips mTLS/AuthZ | Proxy config + CNI/app traffic tests |
| SM-03 | `PERMISSIVE` mTLS left enabled indefinitely | Plaintext callers still tolerated | Unverified transport identity; downgrade risk | Canary migration to `STRICT` + negative tests |
| SM-04 | `STRICT` assumed to guard the whole Pod | App binds an uncaptured port | Policy absent on alternate port | Independent `NetworkPolicy` / app TLS |
| SM-05 | Unauthorized opt-out annotation | Loose RBAC/admission on Pod templates | New workloads run outside mesh | Validating admission deny, namespace audits |
| SM-06 | Mixed proxy revisions | Stalled rollout; diverging policy behavior | Intermittent denies or policy gaps | Revision inventory, cross-version tests |
| SM-07 | Pod startup race | App marks Ready prior to proxy/capture | Availability failures or uncaptured startup traffic | Readiness gates, network deny |
| SM-08 | Ambiguous proxy crash/restart behavior | Capture fallback behaves unexpectedly | Fail-open path or sudden outage | Controlled failure-mode tests |
| SM-09 | Unprotected localhost admin API | Shared netns across Pod containers | Helper or compromised side container hits admin | App auth, Pod isolation, loopback audit |
| SM-10 | `hostNetwork` Pod | Shares node netns outside Pod capture | Exposure to/from node and adjacent workloads | Pod Security, node firewalls, identity auth |
| SM-11 | Secondary CNI interface | `net1` bypasses default sidecar capture | Zero mesh mTLS, AuthZ, or telemetry | Per-interface firewall/TLS & flow tests |
| SM-12 | UDP/QUIC outside proxy scope | Mesh covers TCP paths only | Unmonitored or unencrypted transport | Protocol inventory, CNI/cloud policy |
| SM-13 | Source-only enforcement | Caller skips outbound capture | Egress or routing rules bypassed | Destination authz, egress `NetworkPolicy` |
| SM-14 | Absent destination enforcement | Unmeshed backend app listener | Untrusted callers reach app directly | Enforce mesh enrollment & app authz |
| SM-15 | Gateway/WAF bypass via direct Pod IP | Reachable Pod subnet + weak backend auth | HTTP calls evade WAF and gateway rules | Block direct origin paths, app auth |
| SM-16 | Egress bypass via NAT/VPC peering | Route skips egress gateway | Data exfiltration or policy evasion | CNI/VPC firewalls, route & NAT flow audits |
| SM-17 | L7 rules applied over opaque TCP/TLS | Proxy cannot read HTTP method/path | Path/method authorization silently ineffective | Protocol/TLS termination tests |
| SM-18 | Spoofed identity headers | Backend trusts client `X-Authenticated-*` | Forged user/workload impersonation | Strip/overwrite headers, verify proxy peer |
| SM-19 | Exposed sidecar admin/debug port | Overly broad listen address / ACL | Config/secret leaks or diagnostic abuse | Bind localhost only, RBAC/host firewall |
| SM-20 | Misissued mTLS credentials | Abused trust-domain or SA RBAC | Untrusted peer identity trusted by peers | CA lifecycle, strict workload attestation |
| SM-21 | Broken certificate rotation | Expired certs or stale trust bundles | Outages or panic-driven mTLS disabling | Expiry alerts, staged trust rollouts |
| SM-22 | Unenforced `NetworkPolicy` | CNI lacks support or policy agent died | Backup layer fails silently on bypass | Live deny probes, CNI agent monitoring |
| SM-23 | Selector label spoofing | Users spin up Pods with trusted labels | Broadens network reachability | Admission label locks, cryptographic mTLS |
| SM-24 | Vanishing sidecar logs | Failed exporter or over-sampling | Blindness to policy-violating traffic | Coverage heartbeats, app/CNI correlation |
| SM-25 | Sidecarless ambient flagged wrongly | Audit tool expects sidecar containers | False alarms wasting IR time | Mode-aware inventory and policy checks |
| SM-26 | Missing ambient L7 waypoint | L4 secure, L7 rules unenforced | L7 authorization bypassed by topology | Waypoint enrollment & method/path tests |
| SM-27 | Recycled Pod IP misattribution | SIEM joins old flows to current Pods | Wrong remediation or missed attacker | Join via Pod UID + IPAM timestamps |
| SM-28 | Unknown legacy/external callers | Incomplete migration inventory | Unauthorized access or outages on `STRICT` | Staged strict/permissive onboarding |
| SM-29 | Overly broad cross-cluster federation | Weak trust-domain/gateway mapping | Cross-tenant privilege escalation | Explicit trust scopes & auth checks |
| SM-30 | Retries/timeouts bypassed | Direct path skips proxy resilience | Duplicate side effects or degraded SLO | Idempotency, app timeouts, route hygiene |

**A control-plane or config flaw alone does not prove unauthorized data access.** Confirm **reachability + policy gap + app behavior** before rating breach severity, while taking proactive containment on high-value assets.

### 15.3. STRIDE per Boundary

| STRIDE | Example | Evidence | Safeguard |
|---|---|---|---|
| **Spoofing** | Forged Pod labels or headers; calling app without mTLS | Source Pod UID, peer cert, app principal | mTLS, admission locks, per-request auth |
| **Tampering** | Modifying injection tags, exclusions, or Service routes | Kubernetes audit, GitOps drift | RBAC, approvals, immutable GitOps configs |
| **Repudiation** | App executes actions with missing proxy traces/logs | App/CNI/collector timelines | Distributed tracing, audit retention |
| **Information disclosure** | Plaintext direct calls or exfil via unmonitored egress | Flow logs, TLS records, data audits | App/mesh encryption, segmentation, DLP |
| **Denial of Service** | Proxy readiness/cert failure or startup race | Pod events, handshake errors, SLOs | Graceful startup/drain, HA, safe rollbacks |
| **Elevation of privilege** | Untrusted caller hits backend admin port directly | Mesh/NP/App allow-deny discrepancies | Origin blocking, app RBAC, least privilege |

### 15.4. Control-Oriented Threat Tree

~~~mermaid
flowchart TD
  ROOT["Risk: request reaches service\nmissing expected mesh controls"] --> T{"Contributing condition"}
  T --> INJ["Unenrolled workload / injection gap"]
  T --> PATH["Capture bypass: port, IP,\ninterface, or loopback"]
  T --> POL["Policy on wrong listener\nor blind to HTTP"]
  T --> ALT["Alternate route/gateway/egress"]
  T --> MON["Telemetry/visibility gap"]
  INJ --> DEF["Admission + Pod inventory\nand runtime verification"]
  PATH --> DEF2["CNI NetworkPolicy, host firewall,\napp TLS and port restrictions"]
  POL --> DEF3["Effective mTLS/AuthZ validation\nplus app authorization"]
  ALT --> DEF4["Route/egress controls\nand direct-path negative tests"]
  MON --> DEF5["CNI/app/proxy correlation,\ncollector health"]
  DEF --> RESP["Audit, alert, contain, retest"]
  DEF2 --> RESP
  DEF3 --> RESP
  DEF4 --> RESP
  DEF5 --> RESP
~~~

This is a **defensive tree**, not an exploitation playbook. Branches often overlap: an incident can combine an injection gap, a missing L7 policy, and a stalled log exporter simultaneously.

### 15.5. Blast Radius by Trust Tier

Consider an uninjected Pod sitting inside a `Development` namespace:

- If **CNI denies `Development` → `Production`** and target apps enforce independent mTLS/authz, impact remains contained.
- If **`Development` can route straight to `Production` Pods**, security groups stay wide open, and backends rely purely on mesh authz, blast radius expands sharply.
- If that Pod holds **cloud IAM roles** reading sensitive buckets alongside bypassed egress controls, risk includes data exfiltration.
- If only a static **liveness port** lacking secrets and locked to node-local callers is exempt, risk stays low.

Never assign one flat severity to every bypass. Ask **which asset, which caller, which action, what data sensitivity, what real reachability**, and what live traffic evidence exist.

### 15.6. Proactively Minimizing Blast Radius

Priorities:

1. **Segregate trust tiers/environments** via namespaces, `NetworkPolicy`, node pools, or dedicated clusters.
2. Expose only mandatory ports on services and eliminate unnecessary Pod-local admin ports.
3. Rely heavily on **destination-side mTLS and independent application authorization**.
4. Lock down admission and RBAC against developer mesh opt-outs or privileged label spoofing.
5. Restrict outbound egress to approved targets across both public and private VPC links.
6. Harden control-plane, CA, and sidecar secret rotation.
7. Pair telemetry with **coverage monitors and response runbooks** instead of trusting single proxy dashboards.

## 16. Troubleshooting: Separating Bypass, Lost mTLS, and Network Failures

### 16.1. Start from Concrete Symptoms

Typical triggers:

- HTTP 200 returned to an unapproved source.
- HTTP 401/403 reported by app teams as "the mesh blocking legitimate traffic wrongly."
- TLS handshake failures after switching to `STRICT`.
- Unready Pods or crash-looping proxy containers.
- Partial replicas succeeding while others time out.
- Distributed traces missing destination sidecar spans.
- Gateways reporting zero requests while backend counters climb.
- Egress gateway traffic dropping after a cloud route change.

**Not every anomaly is a bypass.** Classify systematically across six layers:

1. **Control plane:** what policy, injection, and cert state is declared?
2. **Runtime:** what mesh mode governs the Pod, and have proxies/waypoints synced config?
3. **Network path:** which routes, capture hooks, and `NetworkPolicy` rules govern packets?
4. **Transport:** what peer identity and certificate status does TLS verify?
5. **Application:** what authn/authz decisions and domain results did the app record?
6. **Observability:** are all log sources healthy and aligned in UTC event time?

### 16.2. Diagnostic Decision Flow

~~~mermaid
flowchart TD
  A["Suspected sidecar bypass or request failure"] --> B{"Did request actually reach app?"}
  B -- "No" --> B1["Inspect NetworkPolicy, routes,\nTLS rejections, and proxy errors"]
  B -- "Yes" --> C{"Which mesh mode governs workload?"}
  C -- "Sidecar" --> D{"Proxy present, ready,\nconfig/capture accurate?"}
  C -- "Ambient" --> DA["Check node-level/waypoint\nL4 and L7 enrollment"]
  C -- "Out-of-scope" --> DB["Check approved exemption\nand independent controls"]
  D -- "No" --> D1["Injection/redirect/race issue;\ncheck alternate paths"]
  D -- "Yes" --> E{"Did proxy process the same request?"}
  E -- "Yes" --> E1["Check effective mTLS, AuthZ,\nprotocol, and app permissions"]
  E -- "Unclear" --> F["Correlate CNI/app logs,\ncollector health, request IDs"]
  DA --> F
  DB --> F
  D1 --> F
  F --> G{"Evidence of bypass and\nunenforced policy?"}
  G -- "Yes" --> H["Contain path + fix control;\nre-test without disabling auth"]
  G -- "Not yet" --> I["Document uncertainty;\ngather missing evidence"]
~~~

Avoid blaming one layer purely from an HTTP status code or missing log line. **A delta between app requests and proxy requests** is an important lead, once metric semantics and exporter coverage are verified.

### 16.3. Symptom-to-Verification Mapping

| Symptom | Hypothesis | Primary Checks |
|---|---|---|
| Namespace has injection label, Pod lacks proxy | Legacy Pod, selector miss/opt-out, or ambient mode | Pod UID/spec, revision, mesh mode |
| Sidecar exists, app sees unlogged traffic | Collector loss, excluded port, direct path | Proxy config + CNI/app logs + exporter health |
| Sidecar unready, app serves requests | Readiness/capture race or alternate path | Endpoints, Pod startup timeline, CNI redirect |
| Sidecar crash makes app time out | Traffic still redirects to dead listener | Pod/CNI/proxy events, fail-closed checks |
| App receives unexpected plaintext | Destination proxy bypass or `PERMISSIVE` | TLS transport logs + effective mode |
| `STRICT` breaks subset of callers | Callers lack mesh certs or trust bundles | Source identity, cert chain, caller inventory |
| Proxy returns HTTP 403 | Intended mesh/L7 deny or policy bug | Proxy AuthZ decision, principal, route |
| App returns HTTP 403 | App user/resource authorization rejection | App/gateway request IDs |
| Direct Pod IP succeeds while Gateway denies | Reachable origin bypass or unenforced backend proxy | Network reachability, app auth |
| HTTP rule fails to match | Opaque TCP, TLS passthrough, wrong listener | Protocol classification, TLS endpoint |
| Untrusted Pod holds allowed label | Label spoofing / lax RBAC | Pod/Namespace audit, RBAC/admission |
| Odd requests hit sidecar probe/metrics port | Overly broad port exemption | Listen address/port, app capabilities, CNI |
| Egress gateway sees zero outbound data | Direct NAT/peering route or exporter gap | CNI/VPC flow logs, routes, collector |
| Secondary interface lacks mesh identity | `net1` traffic outside capture | CNI attachments, interface routes |
| IPv4 policy passes, IPv6 drifts | Capture/firewall omitted IPv6 review | IPv6 PodIPs, routes, dual-stack policies |
| Mesh migration causes loops/double-proxying | Mixed modes or duplicate enrollment | Effective path, revisions, listener configs |
| mTLS certs expired | CA/rotation/SDS sync outage | Cert expiry, sidecar status |
| Wrong client IP behind Gateway | SNAT, header trust issues | Socket peer, XFF trust config, logs |
| gRPC resets during rollout | Drain/timeout/protocol tuning | Proxy connection metrics, app logs |
| One replica returns 200, sibling denies | Mixed injection or stale xDS config | Per-Pod proxy config and `EndpointSlice` |

### 16.4. Investigating Unexpected HTTP 200 Responses

Handle carefully, recognizing **HTTP 200 can come from a proxy cache or health probe** without confirming a business mutation succeeded:

1. Capture exact **hostname, IP/port, method/path, source Pod/identity, and UTC timestamp**.
2. Confirm whether the response came from the **backend app** or an intermediary gateway.
3. Inspect matching proxy AuthZ/mTLS verdicts if intercepted.
4. Inspect `NetworkPolicy`, routing, and direct-path security controls.
5. Check application audit logs to prove whether **sensitive actions/data** actually executed.
6. Snapshot injection posture, sidecar/capture/waypoint state for that Pod UID at event time.
7. Upon confirming a reachability flaw, contain via **source/port denies, route fixes, or app authorization** under change rules.

**Never disable proxies or open firewalls on production merely to reproduce an issue**; use sandboxes/canaries and preserve forensic evidence.

### 16.5. mTLS Handshake Fails While Application Looks Healthy

App containers can listen cleanly and pass liveness checks while proxy mTLS fails due to:

- `STRICT` destination sidecars rejecting callers lacking certificates/identities;
- expired workload certs, wrong trust domains, or split CA trust bundles;
- hostname/service-identity or principal policy mismatches;
- un-synced source sidecars cut off from the control plane;
- cross-cluster/gateway links lacking configured trust federation.

**Fix trust, certificates, enrollment, or traffic routing**—never downgrade `STRICT` to `PERMISSIVE` or disable verification merely to restore HTTP 200s.

### 16.6. CNI Logs Show Flow, Proxy Trace Missing

A CNI `ALLOW` flow for `source → destination TCP/8080` does not prove bypass:

- The proxy may have intercepted it while its telemetry exporter dropped logs.
- It might reflect a partially logged **same-Pod local hop**.
- L4 proxies may forward TCP without emitting HTTP spans.
- Long-lived HTTP/2 connections emit handshake/connection logs once rather than per request.
- Workloads may reside in **ambient mode**.

Reconcile **event timestamps, proxy listener counters, CNI verdicts, app request IDs, mesh mode, and collector heartbeats**. Declare a confirmed bypass only when evidence proves connections reached the target skipping mandatory enforcement.

## 17. Incident Response: Containment, Recovery, and Post-Incident Review

### 17.1. Three Detection Severities

| Severity Level | Example | Initial Response |
|---|---|---|
| **Posture drift** | Mandatory-mesh Pod runs without a sidecar | Verify owner/mesh mode, halt risky rollouts, assess reachability |
| **Suspected bypass** | App requests exceed proxy metrics (excluding probes) with missing CNI correlation | Preserve logs, audit exporters, capture rules, and routing |
| **Confirmed unauthorized access path** | Untrusted caller hits app, skips proxy mTLS/AuthZ, and executes unauthorized app actions | Immediate scoped containment, IR escalation, data-exposure audit |

**Posture drift does not equal compromise.** Still, on workloads holding secrets or PII, contain high-blast-radius gaps proactively while gathering full forensics.

### 17.2. Preserving Evidence Before Modifying Config

Within authorized RBAC boundaries, gather:

1. Timestamps, source/destination **Pod UIDs, namespaces, service accounts, Pod IPs, Node IDs**.
2. Mesh mode/revision, Pod creation timestamps, sidecar readiness, and effective proxy config.
3. Active mTLS/authorization policies and trust bundle versions.
4. Effective `NetworkPolicy`, security group, firewall, routing, CNI version, and capture exceptions.
5. Gateway/east–west routing and Service/`EndpointSlice` states.
6. Proxy, CNI, DNS, Node/VPC flow, and app/authorization audit logs.
7. Kubernetes and cloud audit logs covering recent changes.
8. Telemetry ingestion lag, coverage heartbeats, clock sync, and dropped-log counts.

**Never paste raw tokens, private keys, or full secret-bearing Envoy configs into public tickets.** Store artifacts in restricted evidence repositories.

### 17.3. Scoped Containment Options

Executed under incident-response authorization:

- **Tighten `NetworkPolicy`** ingress/egress on affected source and destination Pods.
- Restrict **cloud security groups, firewalls, or VPC routes** on non-cluster direct paths.
- Block unnecessary exposure of **sensitive app ports** at network boundaries.
- Tighten **backend application authorization** to reject unauthorized callers independently of sidecars.
- Quarantine affected **Pods/Deployments** after weighing availability and load-balancer pools.
- Block creating uninjected Pods via **admission rules** where mesh participation is mandatory.
- Lock down egress gateways and block unauthorized Internet/private egress paths.
- Upon confirmed credential exposure, rotate and revoke compromised identities per IR process.

**Never wipe out healthy mesh control planes or drop entire cluster networks** over one misconfigured port exclusion. Prefer surgical containment with safe rollbacks that preserve DNS, metrics, node agents, and service discovery.

### 17.4. Fixing Root Causes Sustainably

| Root Cause | Sustainable Fix |
|---|---|
| Missing injection | Fix labels, revisions, and webhook matching; redeploy cleanly |
| Overbroad port/interface exclusion | Narrow exclusions or enforce independent port/interface protections |
| CNI redirection / config drift | Restore supported dataplane config; audit per-node/Pod capture |
| Unnecessary `PERMISSIVE` mTLS | Execute staged migration to `STRICT` with negative tests |
| L7 policy on wrong listener | Fix protocol declarations, waypoint enrollment, or gateway routing |
| Direct Pod/Service bypass of Gateway | Block direct origin network paths and add backend app authorization |
| `hostNetwork`/privileged workloads | Segregate via Pod Security/host firewalls; remove `hostNetwork` where unneeded |
| Collector dropping logs | Fix exporters and enable heartbeat/drop alerting |
| Untrusted identity headers | Strip/overwrite untrusted headers; authenticate proxy peers |
| Mixed sidecar/ambient migration | Standardize mode inventories, routing, L4/L7 enforcement, and test plans |

Never "fix" incidents by **disabling mTLS, disabling cert checks, setting allow-all `NetworkPolicy`, or deleting `AuthorizationPolicy`** simply to turn errors into 200s. Any emergency exception requires **time-bounded risk acceptance, compensating controls, and a named owner**.

### 17.5. Post-Containment and Post-Fix Verification

After remediation:

1. **Positive test:** approved caller succeeds with verified mTLS and authorization.
2. **Negative test:** untrusted caller via Service, Pod IP, and Gateway is denied at the intended layer.
3. **Runtime test:** Pod specs, sidecars/ambient proxies, readiness, and synced policies match expectations.
4. **Capture test:** proxy, CNI, and app logs correlate for the fixed path.
5. **Network test:** `hostNetwork`, secondary interfaces, cross-node, IPv6, and private paths match design.
6. **Availability:** p95/p99 latency, 5xx rates, gRPC streams, rollouts, and cert rotation stay healthy.
7. **Audit trail:** actor, ticket, commit ID, and rollback timestamps recorded.

Never close an incident simply because **one `curl` returned 200**. Prove that **disallowed calls remain blocked**.

### 17.6. Recovering Without Stripping Security Controls

When proxy/mesh rollouts cause outages:

- Separate **proxy dataplane errors** from **application failures** using logs and health endpoints.
- Roll back strictly to an **approved proxy/policy version** that preserves mTLS and AuthZ.
- Keep CNI/`NetworkPolicy` blocks intact for untrusted peers.
- If certificate verification breaks, repair CAs/trust bundles/identities instead of disabling verification.
- On cross-region or cross-cluster failovers, verify **identity federation and gateway routing** in the standby target.
- Never punch open unproxied direct app ports to "temporarily bypass the sidecar" without formal exceptions and compensating controls.

### 17.7. Post-Incident Review

Post-mortems should answer:

- Why did policy intent fail to enforce on that path?
- Did failure stem from injection, capture, routing, mTLS, L7 rules, or telemetry?
- Which RBAC, admission, or IaC gaps permitted the undesired change?
- Do sibling namespaces or regions share the same exposure?
- Which data/resources were **actually** accessed based on verified logs?
- Which negative tests were missing?
- Which alerts stayed silent due to collector gaps?
- Who owns the fix, regression tests, exception expiration, and review schedule?

**Document remaining unknowns candidly** rather than guessing identities from absent logs or NAT IPs.

## 18. Real-World Scenarios to Recognize

### Scenario A — Single Replica Lacks a Sidecar After Rollout

`orders-api` runs 6 replicas. Five new Pods received injected proxies; one old Pod created before namespace injection was enabled lacks a sidecar and still serves traffic behind the Service.

**Analysis:** enforcement varies per replica. Audit **Pod UIDs, creation times, specs, `EndpointSlice`, and traffic** per Pod. If backend app auth is weak, the old Pod creates an exposure gap. Remediate via **controlled Pod recreation and admission guardrails**, keeping `NetworkPolicy` and app auth active throughout.

### Scenario B — `STRICT` mTLS Active While Admin Port Still Accepts Plaintext TCP

Security enforces `STRICT` mTLS on Orders, yet an exempted metrics/admin port accepts requests from a co-located namespace Pod.

**Analysis:** `STRICT` applies only to **intercepted destination sidecar listeners**; exempt ports escape it. Audit whether the exemption is valid, enforce **`NetworkPolicy`, loopback/socket binding, and app authentication**, and remove admin functions from health ports rather than casually expanding port exclusions.

### Scenario C — Pod Has a Sidecar, Yet TCP Traffic Crosses `net1`

A workload runs an SR-IOV secondary interface for high-throughput calls. The sidecar captures `eth0`, while the app calls its database unencrypted over `net1`.

**Analysis:** having a sidecar does not guarantee multi-interface coverage. Audit **routes/IP rules, secondary CNI attachments, cloud firewalls, and app TLS/mTLS**. Approved `net1` exceptions require equivalent independent encryption, ACLs, and dedicated telemetry.

### Scenario D — Stalled `PERMISSIVE` Migration

Initially enabled to tolerate legacy batch jobs, `PERMISSIVE` mTLS lingers six months later because one legacy client still lacks workload identity.

**Analysis:** migration never finished. Measure **mTLS vs. plaintext share**, onboard the remaining caller, enforce a deadline to flip `STRICT`, and run fail-closed tests rather than relying on growing proxy counts as false reassurance.

### Scenario E — API Gateway Denies Request, Direct Pod IP Returns Data

Ingress/Gateway rejects `/admin`, yet a cluster Pod learns the backend Pod IP, connects directly, and the app skips authorization.

**Analysis:** Gateway policy **does not protect direct Pod IP routes**; check destination sidecar AuthZ separately. Block direct Pod paths with **`NetworkPolicy`** and enforce app resource authorization rather than relying solely on Ingress paths.

### Scenario F — Egress Gateway Reports Zero Traffic to a New SaaS API

Teams integrate a SaaS provider; egress gateway dashboards read zero requests while the vendor confirms traffic arriving from the cluster's public NAT IP.

**Analysis:** indicates **direct egress skipping the gateway** or missing gateway telemetry. Correlate CNI/VPC NAT flows, Pod-to-NAT mappings, proxy capture scope, gateway logs, and cloud routes; block alternate routes if policy mandates gateway traversal.

### Scenario G — Proxy Crash Fails Requests Closed Rather Than Bypassing

A Pod's sidecar crashes while iptables/CNI rules still point to its listener; client calls time out instead of hitting the app uninspected.

**Analysis:** demonstrates a **fail-closed availability incident**, not a bypass. Resolve proxy crash/readiness/cert errors via runbook—never enable an open bypass path merely to restore traffic where mTLS is mandatory.

### Scenario H — Zero Sidecar Logs, Yet CNI Logs a Drop

An untrusted Pod attempts calling `orders-api`. CNI `NetworkPolicy` drops packets before reaching the destination proxy, leaving proxy logs empty.

**Analysis:** silence in proxy logs reflects **expected enforcement at an earlier layer**. Verify CNI verdicts instead of filing false logging or bypass bugs.

### Scenario I — Pod Label Forged to Match Allowed Source

Backend `NetworkPolicy` allows Pods labeled `app=frontend`. A user with namespace write RBAC launches a rogue Pod carrying `app=frontend`, passing network filtering.

**Analysis:** Pod labels are **not cryptographic identities**. Lock label creation/edits with **admission/RBAC**, and enforce mTLS peer principals plus app authorization tied to genuine service accounts.

### Scenario J — Sidecarless Ambient Workload Flagged Falsely by Legacy Audit

A namespace migrates to ambient mode, removing Envoy sidecar containers; a legacy compliance script flags 100% of Pods as "unprotected."

**Analysis:** **tooling false positive**. Validate node-level ztunnel/proxy status, waypoint routing, L4 mTLS, and L7 tests instead of requiring sidecar containers in intentionally sidecarless designs.

### Scenario K — Ambient Mesh Has L4 mTLS Without L7 Waypoint

Workloads enroll in L4 ambient transport, yet disallowed HTTP methods still succeed because teams assumed ambient enforces HTTP authz automatically.

**Analysis:** L4 identity never replaces L7 inspection. Inspect **waypoint placement/routing**, effective L7 policies, and backend authz; route traffic through waypoints or enforce rules at app/gateway boundaries.

### Scenario L — Opaque HTTPS Causes L7 Path Policy Misses

Clients speak end-to-end TLS directly to the backend, so sidecars handle opaque TCP; an L7 rule denying `/admin` fails silently.

**Analysis:** verify **TLS termination points and protocol classification**. L7 path enforcement requires HTTP visibility; if end-to-end app TLS is mandatory, enforce path authorization inside the app or an authorized terminating gateway.

### Scenario M — Pod Startup Race

The application opens port 8080 and returns 200 to readiness probes before the sidecar receives workload certificates, causing intermittent client resets.

**Analysis:** distinguish **app process health** from **secure data-plane readiness**. Use coordinated readiness gates, CNI denies for unauthenticated startup calls, and rollout/cert-rotation tests rather than assuming fail-open behavior.

### Scenario N — Helper Container Hits Localhost Admin API

A backend binds an admin port strictly on `127.0.0.1`, assuming sidecar mTLS shields it; another container inside the same Pod connects over loopback.

**Analysis:** same-Pod localhost offers no container-to-container network boundary. Isolate untrusted helpers into separate Pods, add app auth or Unix socket permissions, and do not rely on `NetworkPolicy` for loopback isolation.

### Scenario O — Untested Dual-Stack IPv6 Policy

An app listens on IPv6 inside a dual-stack cluster while tests and exclusions target only IPv4; clients resolving AAAA records traverse unreviewed IPv6 rules.

**Analysis:** verify IPv6 capture, routing, mTLS, authorization, `NetworkPolicy`, and telemetry explicitly—never assume IPv4 enforcement generalizes across address families.

### Scenario P — Cloud VPC Peering Creates a New Alternate Path

Clusters using VPC-native Pod IPs peer with a partner VPC whose firewall opens Pod subnets while backend `NetworkPolicy` omits peer isolation.

**Analysis:** **infrastructure reachability drift** opened direct non-gateway access. Audit VPC routes/security groups, CNI `NetworkPolicy`, workload identities, and app authz; never assume "internal Kubernetes Service" restricts reachability to the cluster alone.

### Scenario Q — Pod IP Reuse Corrupts Incident Attribution

At 10:00 a flow leaves Pod IP `10.244.2.21`, which is deleted and reassigned to a new workload at 10:10; dashboards blame the new workload.

**Analysis:** join telemetry using **event timestamps + Pod UID/IPAM leases**. Misattribution causes responders to quarantine innocent workloads while missing the real source.

### Scenario R — Rollback Unintentionally Downgrades mTLS

Following broken handshakes after a proxy upgrade, responders disable an authz filter or flip to `PERMISSIVE`, restoring HTTP 200s while stripping peer verification.

**Analysis:** rollbacks must preserve **security invariants**. Revert to a known-good signed proxy/policy version, fix CAs/trust domains, or isolate broken backends; emergency downgrades require time limits and compensating controls.

## 19. Illustrative Mesh Policies and Enforcement Limits

### 19.1. Sample Destination Istio `PeerAuthentication`

In an **Istio sidecar-mode sandbox** with properly enrolled `orders` workloads, an mTLS policy looks like:

~~~yaml
# ISTIO EXAMPLE — sandbox reference only; verify version compatibility.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-strict-mtls
  namespace: mesh-lab
spec:
  selector:
    matchLabels:
      app: orders
  mtls:
    mode: STRICT
~~~

Intent: traffic **entering selected mesh endpoints along intercepted listeners** must use mTLS. It **does not replace**:

- Kubernetes `NetworkPolicy` blocking untrusted Pods;
- application TLS/authorization for mesh-independent protection;
- admission controls guaranteeing Pod injection/enrollment;
- runtime checks confirming inbound packets hit the proxy listener;
- gateway, host, or cloud firewalls blocking alternate paths.

Never paste this directly into production without checking **policy precedence, namespace/workload labels, mesh mode, service accounts, ports, and version semantics**.

### 19.2. Sample `AuthorizationPolicy` Restricting Caller and HTTP Action

~~~yaml
# ISTIO EXAMPLE — illustrates sandbox intent for an HTTP app.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-allow-frontend-summary
  namespace: mesh-lab
spec:
  selector:
    matchLabels:
      app: orders
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "spiffe://corp.example/ns/mesh-lab/sa/frontend"
      to:
        - operation:
            methods:
              - GET
            paths:
              - /orders/summary
            ports:
              - "8080"
~~~

Here, the principal URI is **illustrative**. It matches only if your trust domain truly equals `corp.example`, the caller uses `ServiceAccount` `frontend`, and valid certs exist. Naming a Pod `frontend` **never automatically creates a matching `ServiceAccount`**. Never replace specific principals with wildcards to mask config bugs.

**Core takeaways:**

- An `ALLOW` policy protects requests only when handled by the **intended authorization enforcement point** under recognized protocols.
- Uninjected Pods, uncaptured ports, and misrouted waypoint flows escape enforcement.
- Without proxy **HTTP visibility**, L7 method/path checks do not work as designed.
- Destination `ALLOW` policies never replace **`NetworkPolicy`, user authz, or database RBAC**.
- Verify API versions and `DENY`/`CUSTOM`/`ALLOW` precedence per product; never treat this snippet as production-ready policy-as-code.

### 19.3. Separating mTLS Policies from Route and Network Policies

| Objective | Required Tools | Common Mistake |
|---|---|---|
| Prove caller workload identity | Mesh mTLS + peer verification | Treating Pod IPs or labels as identity |
| Block untrusted Pod network paths | CNI `NetworkPolicy` / cloud firewall | Putting `AuthorizationPolicy` on an uninjected Pod |
| Restrict HTTP paths/methods | L7 proxy/waypoint or app authorization | Expecting path enforcement over opaque TCP |
| Block direct bypass of Gateway | Backend `NetworkPolicy`/firewall + app auth | Configuring Ingress/Gateway alone |
| Constrain arbitrary outbound calls | Egress `NetworkPolicy` / CNI + cloud egress | Relying on egress gateway routes alone |
| Protect localhost admin APIs | App auth / IPC permissions / Pod isolation | Relying solely on mesh `STRICT` mTLS |
| Guarantee mesh injection | Admission + runtime enrollment inventory | Adding namespace labels without auditing Pods |

### 19.4. Expressing Fail-Closed Behavior as Testable Invariants

Sample invariant specifications:

~~~text
When frontend proxy is down:
  frontend must not silently send plaintext requests to Orders.

When Orders destination proxy is down:
  unauthorized clients must not reach Orders via direct Pod IP.

When mesh control plane is temporarily unavailable:
  existing data plane policy must not silently downgrade mTLS;
  service availability / certificate lifetime behavior is documented.

When collector is down:
  the absence of a proxy log must be marked as a coverage gap.
~~~

These are **design requirements**, not guaranteed defaults across every mesh. Validate every invariant against real versions, modes, and paths via controlled fault tests.

### 19.5. Mesh Policies Do Not Replace Cloud Security Boundaries

In cloud/hybrid architectures:

~~~text
Kubernetes Pod -> Sidecar -> Cloud VPC routing
    -> VPC peering/Transit/VPN -> Database/API
~~~

When calling an **off-mesh external destination**, only the source sidecar handles traffic—there is no **destination sidecar** authenticating mesh identities unless a proxy, gateway, or federation sits on the far side. Where server TLS authentication is needed, configure **proper TLS origination with CA/SAN verification or app TLS** paired with cloud IAM/database authorization.

**Never assume a source sidecar alone delivers end-to-end mTLS into a legacy database.** Transport guarantees must identify **exact TLS endpoints** per hop.

## 20. Design, Audit, and Acceptance Checklist

### 20.1. Inventory and Onboarding

- [ ] Every workload mapped by **cluster, namespace, Pod UID, owner, service account, and trust tier**.
- [ ] Every workload classified as **`sidecar`, `ambient/waypoint`, or approved `out-of-scope`**.
- [ ] Namespaces and Pod templates carry **exact mesh mode and revision tags**.
- [ ] Zero stale un-reinjected Pods serving sensitive traffic.
- [ ] Mutating admission webhook selectors and `failurePolicy` verified.
- [ ] **Validating admission** or equivalent guardrails block unauthorized opt-outs.
- [ ] RBAC restricts editing Pod/namespace labels, capture exclusions, `hostNetwork`, and mesh policies.
- [ ] All exceptions track **owner, rationale, scope, and expiry/review dates**.
- [ ] Audits distinguish intentional sidecarless ambient modes from unprotected Pods.

### 20.2. Capture and Path Validation

- [ ] Full capture scope documented: **inbound/outbound, TCP/UDP, IPv4/IPv6, ports, CIDRs, interfaces**.
- [ ] Proxy listeners, routes, filters, certificates, and trust bundles verified loaded.
- [ ] **Service DNS/`ClusterIP`**, direct Pod IP, Gateway, and external/peering paths tested.
- [ ] **Same-Pod localhost**, admin, debug, metrics, and exempted probe ports audited.
- [ ] `hostNetwork`, `hostPort`, `NodePort`, and secondary CNIs secured or formally exempted.
- [ ] Zero direct origin routes bypassing mandatory WAF or Gateway authorization.
- [ ] Direct egress via Node NAT, Internet, VPC peering, or private endpoints prevented outside gateway rules.
- [ ] CNI `NetworkPolicy` enforcement verified empirically, not merely checked in YAML.
- [ ] **Cross-node, cross-AZ, dual-stack, and multi-cluster** paths verified in scope.
- [ ] Verified no **silent plaintext fallback** occurs when mesh proxies restart or fail.

### 20.3. mTLS and Workload Identity

- [ ] Peer identities tied to **certificates, trust domains, and service accounts**, not Pod IPs or labels.
- [ ] Destination **`STRICT` vs. `PERMISSIVE`** mode documented per workload and port.
- [ ] Every remaining `PERMISSIVE` exemption has a retirement deadline or compensating control.
- [ ] CA, SAN, trust-domain, and certificate expiry monitored with rotation runbooks.
- [ ] Application/external TLS verified **independently of the mesh** where needed.
- [ ] Source and destination proxy roles separated; source-only enforcement never treated as sufficient.
- [ ] Gateways, sidecars, and ambient datapaths match HTTP/2, gRPC, UDP, and QUIC protocol requirements.
- [ ] TLS verification is never disabled as a routine fix.

### 20.4. Authorization, Ingress, and Egress

- [ ] Every sensitive backend enforces **independent application resource authorization**.
- [ ] Mesh L7 rules execute on listeners/waypoints with genuine **HTTP method/path visibility**.
- [ ] Default/`ALLOW`/`DENY` policy precedence checked for active mesh version.
- [ ] Unauthenticated callers **negatively tested** against sensitive operations.
- [ ] Backends reject **client-supplied identity headers** outside verified trusted proxy chains.
- [ ] Egress allowlists scope DNS, telemetry, and control dependencies strictly instead of opening the entire Internet.
- [ ] CNI ingress/egress segmentation enforces per-workload/port rules rather than relying on namespace names.
- [ ] Cloud security groups, firewalls, and routes block unapproved external/private origin access.
- [ ] End-user identities and workload service identities kept distinct in logs and policies.

### 20.5. Readiness, Failure Modes, and Resilience

- [ ] Pods stay out of Service endpoints until **security data planes reach Ready**.
- [ ] Proxy, certificate, and xDS sync failures tracked per mesh revision.
- [ ] **Graceful connection draining and termination** configured for long-lived streams.
- [ ] Failover, certificate rotation, and cross-cluster tests verify security policy parity.
- [ ] **Fail-open vs. fail-closed** proxy/control-plane failure behavior tested in sandboxes.
- [ ] Rollback plans never require disabling mTLS/AuthZ or opening wide network access.
- [ ] Deployments feature canaries, recovery owners, change tickets, and SLO gates.

### 20.6. Observability and Investigation

- [ ] Pod UID, IP leases, and mesh mode tracked by **event timestamp**.
- [ ] Proxy access, mTLS, and AuthZ logs correlated with CNI, VPC flow, and app audit logs.
- [ ] Health checks track **metrics/log exporters and ingestion lag**.
- [ ] Alerts detect large deltas between app request counts and proxy request counts outside probe baselines.
- [ ] Alerts trigger if unmeshed Pods join sensitive Service endpoints.
- [ ] Alerts flag out-of-band edits to injection tags, port exclusions, mesh policies, or CNIs.
- [ ] Runbooks separate **no traffic, denied traffic, missing telemetry, and confirmed bypass**.
- [ ] Secrets, tokens, private keys, and raw customer PII scrubbed from shared telemetry.
- [ ] Incident playbooks include containment, rollback, and negative source-verification tests.

### 20.7. Acceptance Evidence Summary

| Area | Minimum Evidence | PASS Condition |
|---|---|---|
| Mesh participation | Expected mode vs. live spec/agent state | Enrolled accurately; exceptions approved |
| Traffic capture | Proxy listeners/routes + flow tests | Protected flows hit intended enforcement points |
| mTLS identity | Verified peer cert/identity logs | Untrusted/anonymous peers rejected from sensitive backends |
| L7 authorization | Positive/negative method & path tests | Unauthorized principals denied at L7 endpoints |
| `NetworkPolicy` | CNI enforcement + allow/deny tests | Direct Pod IP and Service paths obey limits |
| External paths | Gateway/`NodePort`/VPC/cloud firewall audit | Zero unapproved public or private origin bypasses |
| Startup / rollout | Pod/sidecar readiness, `EndpointSlice`, cert status | Zero traffic served prior to mandatory enforcement |
| Egress | Gateway/CNI/VPC flow correlation | Zero unapproved direct NAT or peering bypasses |
| Telemetry | Proxy/CNI/app events + exporter health | Full scoped coverage, accurate UTC times, request IDs |
| Rollback / IR | Playbooks + canary tests + audit trail | Recovery never downgrades mTLS or AuthZ |

**Acceptance testing never ends with "sidecar injected."** Produce proof of at least one valid flow **handled correctly** and one unauthorized flow **blocked at the right layer**, corroborated across config, data plane, and telemetry.

## 21. Design Exercises and Review Questions

### 21.1. Architecture Exercise: Avoiding Mesh-Only Single Points of Failure

Assume an enterprise environment:

~~~text
Cluster: enterprise-k8s

Namespaces:
  edge      -> ingress-gateway
  web       -> frontend
  app       -> orders-api, payments-api
  data      -> database-proxy
  platform  -> DNS, CNI, telemetry

Traffic:
  Internet -> gateway -> frontend -> orders-api
  reporting VPC (peering) -> reporting gateway -> orders-api
  orders-api -> payments-api
  orders-api -> on-prem ERP via VPN

Mesh deployment:
  Most workloads use sidecar mode.
  One namespace is migrating to ambient mode.
  Several legacy Jobs were created before injection enabled.
  Health/metrics ports have controlled exemptions.

Security requirements:
  Mesh mTLS required for east-west sensitive services.
  Orders API must validate user/tenant permissions.
  Only approved workloads may reach payments/database ports.
  External SaaS egress must use controlled gateway.
  No silent downgrade to plaintext on proxy failure.
~~~

Tasks:

1. Draw a **data-flow diagram** identifying every Pod, sidecar, ztunnel, waypoint, gateway, and trust boundary.
2. Pinpoint all potential **direct-to-app routes** bypassing the ingress gateway, destination sidecar, or waypoint.
3. Identify **uninjected Pods** and check whether Services/`EndpointSlice` objects route traffic to them.
4. Design a **`NetworkPolicy` allowlist** across `edge → web → app → data` preserving DNS and telemetry.
5. Design mTLS identity rules plus **wrong-principal negative tests**.
6. Design application authorization inside `orders-api` preventing cross-tenant access even via `frontend`.
7. Add controls around **`hostNetwork`, admin/debug/probe ports, and secondary network exceptions**.
8. Identify how **UDP/QUIC, IPv6, and multi-cluster** links interact with mesh modes or independent firewalls.
9. Design an **egress gateway + cloud firewall/route setup** stopping direct SaaS and peering bypasses.
10. Draft a **canary rollout plan** moving from `PERMISSIVE` to `STRICT` with failure-mode tests.
11. Design **SIEM correlation** linking Pod UIDs, verified peer identities, CNI flows, proxy logs, and app audits.
12. Write an **incident runbook** for an unmeshed `app`-namespace Pod handling unauthorized traffic.
13. Analyze ambient L4 data-plane guarantees vs. where L7 waypoints are mandatory.
14. Write at least **10 negative tests** verifying zero direct Pod IP or external bypasses.
15. Document **owners, approved exceptions, expiry dates, and rollbacks** for each policy.

**Pass criteria:** every invariant maps to a concrete runtime enforcement point beyond control-plane YAML; backends and apps reject unauthorized principals; logs distinguish bypasses from exporter outages; sensitive data remains protected when any single proxy goes down.

### 21.2. Self-Check Questions

**Q1.** What is a sidecar proxy bypass?

*Hint:* Traffic intended for proxy enforcement follows another path and misses that control; verify both packet routes and remaining defense layers.

**Q2.** Does a `Running` sidecar container prove all application sockets are captured?

*Hint:* No. Verify listeners, capture scopes, routes, and live flow tests.

**Q3.** Does adding a namespace injection label ensure Pods created yesterday now have sidecars?

*Hint:* No. Admission typically mutates only at Pod creation; audit and recreate Pods cleanly per rollout procedures.

**Q4.** Does a source proxy bypass automatically mean the destination app accepts the call?

*Hint:* No. Destination `STRICT` sidecars, `NetworkPolicy`, or application authentication may block it.

**Q5.** Why does HTTP 200 not prove mTLS?

*Hint:* The app might answer HTTP 200 over an allowed or uncaptured plaintext path; inspect verified peer identities and endpoint TLS logs.

**Q6.** What differentiates a proxy bypass from proxy fail-closed?

*Hint:* A bypass avoids controls while still reaching the target; fail-closed stops connections whenever protection fails.

**Q7.** Is every request missing a proxy log a bypass?

*Hint:* Not necessarily—exporter outages, sampling, time-window skew, early CNI drops, or ambient mode can explain missing logs.

**Q8.** Does sidecar mTLS authenticate end-user Alice or the workload proxy?

*Hint:* Primarily the peer workload identity via cert/trust domain; user authorization happens in another layer.

**Q9.** Does destination `STRICT` mTLS protect a port excluded from interception?

*Hint:* Never assume so; audit capture scope and guard exempt ports at network and app layers.

**Q10.** Why is prolonged `PERMISSIVE` mode risky during migrations?

*Hint:* Unauthenticated plaintext callers continue slipping through while policies stay permissive.

**Q11.** Why is Pod-local `localhost` not a strong security boundary between co-located containers?

*Hint:* Containers share one network namespace, so Pod-level `NetworkPolicy` cannot isolate loopback ports.

**Q12.** Are `hostNetwork` Pods isolated like normal CNI Pods?

*Hint:* Not by default; they share the host network stack and require dedicated host/CNI controls.

**Q13.** How can a secondary interface affect sidecar protection?

*Hint:* Traffic routed over `net1` often bypasses capture hooks attached solely to the primary `eth0` interface.

**Q14.** Are UDP/QUIC flows automatically encrypted by sidecar mesh mTLS?

*Hint:* Depends on protocol and dataplane support; test explicitly instead of extrapolating from HTTP/TCP.

**Q15.** Why can a Gateway WAF fail to inspect direct Pod IP calls?

*Hint:* WAF filters run only on traffic traversing the Gateway; backends still need `NetworkPolicy` and app auth.

**Q16.** If `orders-api` enforces `AuthorizationPolicy`, do we still need API-level authorization?

*Hint:* Yes. Service workload identity never determines end-user, tenant, or record-level entitlements.

**Q17.** Can a proxy inspect HTTP paths inside opaque TLS-over-TCP passthrough?

*Hint:* Not without decrypting/classifying HTTP; enforce L7 policies at an HTTP-visible hop or inside the app.

**Q18.** How do you stop silent plaintext fallbacks when a frontend sidecar is unready?

*Hint:* Readiness/capture gates, CNI denies, destination `STRICT` mTLS/app auth, and fail-closed tests.

**Q19.** Does a control-plane outage instantly break every data-plane request?

*Hint:* No. Proxies generally serve from cached configs and active certificates up to expiry limits; verify exact product behavior.

**Q20.** Does one destination `ALLOW` policy apply to every Pod in the cluster?

*Hint:* No. Policies apply strictly to matched workload selectors and traffic traversing their enforcement points.

**Q21.** Why is CNI `NetworkPolicy` valuable defense-in-depth alongside a mesh?

*Hint:* It drops untrusted network flows before apps or proxies even when mesh capture breaks—provided the CNI enforces policies.

**Q22.** Are `NetworkPolicy` labels cryptographic workload identities?

*Hint:* No. Lock label edits via admission/RBAC and enforce mTLS/service accounts for cryptographic identity.

**Q23.** Egress gateway shows zero logs yet SaaS sees requests—name two primary hypotheses.

*Hint:* Direct NAT/alternate-route bypass or a telemetry exporter gap.

**Q24.** Can a shared NAT IP identify a single Pod cleanly?

*Hint:* No. Many Pods share NAT IPs; correlate NAT session logs, Pod UIDs, and event timestamps.

**Q25.** Is a sidecarless ambient deployment automatically an audit finding?

*Hint:* No, provided workloads are enrolled in node-level secure transport and policies enforce as designed.

**Q26.** In ambient mode, does L4 mTLS enforce HTTP method/path rules automatically?

*Hint:* No; L7 authorization requires a waypoint, gateway, or application enforcement.

**Q27.** Why avoid dropping a blind default-deny policy into production first and debugging later?

*Hint:* It breaks DNS, app dependencies, telemetry, and control-plane channels; roll out allowlists, canaries, and rollbacks cleanly.

**Q28.** If a sidecar crashes and client calls time out, was it a successful bypass?

*Hint:* No. That indicates fail-closed behavior; verify packet paths and app logs.

**Q29.** How do you prove direct Pod IP access cannot skip Gateway authorization?

*Hint:* Run sandbox negative tests from unapproved callers comparing CNI, proxy, app evidence, and backend auth checks.

**Q30.** Is every health port exempted from mesh capture a vulnerability?

*Hint:* Not if source access, bind scope, and response data are safe, compensating controls exist, and exemptions are inventoried.

**Q31.** How does Pod IP recycling skew bypass investigations?

*Hint:* Historical flows get attributed to newly scheduled Pods; correlate Pod UIDs and IPAM allocation timestamps.

**Q32.** Should responders immediately switch to `PERMISSIVE` if mTLS breaks during CA rotation?

*Hint:* Not by default. Repair trust/certs/rollout state; emergency exceptions demand approval, compensating controls, and expiry limits.

**Q33.** If the app returns HTTP 403 while proxy mTLS succeeds, which layer denied the call?

*Hint:* Likely intended application authorization, not a network or TLS failure.

**Q34.** Why monitor both source and destination proxies?

*Hint:* Source bypass does not imply destination bypass; each side enforces distinct controls.

**Q35.** When sidecar metrics drop while app metrics climb, what should you inspect?

*Hint:* Metric semantics/windows, exempt health probes, exporter health, mTLS mode, alternate routes, and CNI flows.

**Q36.** Does `NetworkPolicy` encrypt Pod-to-Pod traffic?

*Hint:* No. It restricts network reachability; TLS/mTLS or dataplane encryption secures payload confidentiality.

**Q37.** Does a valid mTLS certificate let a backend skip tenant/user checks?

*Hint:* Never. Workload identity certificates cannot substitute for business authorization.

**Q38.** Why audit capture-exclusion annotations?

*Hint:* Exclusions narrow proxy interception and can open unmonitored direct paths.

**Q39.** Beyond HTTP 200 and latency, what must sidecar-to-ambient migrations verify?

*Hint:* L4 mTLS identity, L7 waypoints, policy coverage, direct paths, gateways/egress, and telemetry parity.

**Q40.** What criteria close a confirmed bypass finding?

*Hint:* Root cause resolved, negative tests block unauthorized callers, flows hit intended enforcement points, app auth holds, and telemetry plus change records pass audit.

### 21.3. Log Analysis Exercise

Simulated timeline:

~~~text
09:00Z: Kubernetes audit: orders-v1 Pod created WITHOUT sidecar
09:05Z: Namespace injection enabled; existing orders-v1 unchanged
09:10Z: orders-v2 Pod created WITH sidecar; proxy Ready
09:15Z: Service endpoints: orders-v1 + orders-v2
09:20Z: CNI: untrusted -> orders-v1 TCP/8080, verdict ALLOW
09:20Z: App orders-v1: GET /admin HTTP 200, authn field empty
09:20Z: Destination proxy: no corresponding request on orders-v1
09:21Z: CNI: untrusted -> orders-v2 TCP/8080, verdict DENY
09:22Z: Proxy log exporter orders-v2: healthy
~~~

**Questions:**

1. Which evidence confirms a **mixed injection rollout**?
2. Can we conclude an untrusted call hit `orders-v1` skipping expected mesh enforcement? What else should be confirmed?
3. Why is HTTP 200 with an empty `authn` field a serious indicator yet insufficient alone to prove a data breach?
4. What does CNI denying the negative test to `orders-v2` tell us about `orders-v2`'s effective mesh mTLS?
5. Which additional controls eliminate single-point reliance on sidecars?
6. Why did enabling namespace injection at 09:05 leave `orders-v1` unchanged?
7. How do you remediate via controlled rollout without breaking service SLOs?
8. Post-fix, how do you verify both Service and direct Pod IP paths deny `untrusted`?

**Guided answers:**

- Two Pods under the same Service hold mismatched injection states (`orders-v1` unproxied alongside proxied `orders-v2`).
- CNI `ALLOW` + app HTTP 200 + absence of a proxy on `orders-v1` yields **strong evidence of missing destination mesh enforcement**, though confirm exact source attribution, request correlation, target endpoint, and intended auth policy—especially if any telemetry gaps exist.
- HTTP 200 on `/admin` does not prove sensitive data exfiltration by itself; inspect **app actions/audits, response classification, and data-owner reviews**.
- CNI `DENY` on `orders-v2` proves **network-layer blocking**, not `orders-v2` proxy `STRICT`/AuthZ enforcement, since packets dropped before reaching the proxy.
- Remediate via **inventory and controlled redeploy into proper mesh mode, validating admission denying unmeshed Pods, `NetworkPolicy`, backend app authz, and negative testing** while preserving healthy capacity, canaries, and secure rollbacks.

## 22. Summary

- **A sidecar proxy protects only traffic actually traversing it.** Running proxy containers, control-plane policies, or Service DNS entries never prove **mTLS and authorization enforced every path**.
- **True bypasses differ from fail-closed outages and telemetry gaps.** Prove which route skipped enforcement, whether packets reached the app, and whether backup layers blocked them.
- **Uneven injection, port/IP/interface exclusions, same-Pod localhost, `hostNetwork`, secondary CNIs, UDP/QUIC, and startup/shutdown races** create unproxied paths or availability issues.
- **`STRICT` mTLS** protects only its intercepted listener scope rather than acting as a cluster firewall. **`PERMISSIVE`** aids migration only when tracked with plaintext monitoring and strict retirement deadlines.
- **Mesh workload identity is distinct from user/resource authorization.** Backends must enforce principal, tenant, object, and action rules even when mTLS authenticates the calling service.
- **L7 policies require HTTP visibility** at the proxy, waypoint, or application; opaque TCP/TLS passthrough cannot enforce HTTP paths or JWTs.
- **`NetworkPolicy`, cloud firewalls, Pod Security, validating admission/RBAC, and application TLS/authorization** supply essential defense-in-depth when proxies are absent or bypassed.
- **Egress gateways do not force outbound traffic through themselves automatically.** Inspect direct NAT, VPC peering, private endpoints, IPv6, and cross-cluster routes—especially where sensitive data traverses private links.
- **Ambient/sidecarless meshes represent a distinct architecture**, not an automatic bypass finding; verify L4 mTLS and L7 waypoint/app enforcement explicitly.
- **Telemetry requires multi-layer correlation**: link Pod UIDs, injection state, proxy/CNI/VPC flow logs, app audits, DNS, and collector health by synchronized event timestamps rather than treating missing proxy logs as standalone proof.
- **Verify safety with security invariants and negative tests**: approved callers succeed with verified peer identities, while unauthorized callers fail across Service, Pod IP, and alternate paths.
- When investigating a suspected bypass, follow disciplined response: **inventory scope, preserve evidence, apply surgical containment, fix the root cause, re-test positively and negatively, and execute rollouts/rollbacks without downgrading mTLS or authorization**.
