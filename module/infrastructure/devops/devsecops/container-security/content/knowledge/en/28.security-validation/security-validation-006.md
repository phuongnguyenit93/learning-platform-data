# Testing Network Segmentation and Traffic-Blocking Policies

## 1. Opening Scenario: Valid YAML, Yet the Network Boundary Leaks

The Platform team applied a Kubernetes `NetworkPolicy` with `ingress: []` and `egress: []` to the `payment-api` Pod. The YAML linter pipeline succeeded, `kubectl get networkpolicy` listed the policy, and the compliance report marked it "segmented." Even so, another Pod in the same namespace still connected to `payment-api:8080`, and the app still sent HTTPS to the Internet via a default proxy. Causes may include another **allow** policy selecting the same Pod, the new policy failing to match the right labels, a CNI not enforcing NetworkPolicy, or traffic taking a path outside the assumed choke point.

Network segmentation security cannot be proven by the mere existence of a YAML object. A validator must answer:

- Which sources have permission to initiate connections to which destinations, over which protocols/ports, and under what conditions?
- Which flows **must be blocked** and which flows **must continue working** to avoid service disruption?
- Where does enforcement occur: CNI Pod dataplane, host firewall, service mesh, Ingress/Gateway, egress gateway, or cloud network controls?
- Was the observation a **new connection**, an **established connection**, DNS resolution, proxy bypass, IPv4/IPv6, or a single probe packet?
- Is there independent evidence from policy selectors, flow verdicts, and application-side telemetry?
- Could a label edit, Pod restart, route change, or network plugin upgrade invalidate the validation assumptions?

This lesson belongs to the **Security Validation** chapter of **DEVSECOPS_CONTAINER_SECURITY**: building container security discipline from image builds, distribution, SBOMs, vulnerability scanning, and registries through Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. The direct focus here is **testing network segmentation and traffic-blocking policies** safely and reproducibly.

> **Foundational conclusion:** A `DENY` decision must be verified at the dataplane with explicit source–destination–protocol–port and timestamp details. `kubectl apply` succeeding, declaring a "default deny" policy, or a client `curl` failing in isolation is **insufficient** to prove the intended flow was blocked by the intended policy.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Build a threat model and an allow/deny traffic matrix across container/Kubernetes trust zones.
2. Distinguish segmentation, microsegmentation, firewall enforcement, policy validation, runtime flow verification, and attack-path testing.
3. Explain Kubernetes NetworkPolicy **additive allow-listing**, ingress/egress isolation, `podSelector`/`namespaceSelector`, `ipBlock`, ports, protocols, and CNI support requirements.
4. Determine why a `deny all` policy does not override other allow policies, and why standard Kubernetes NetworkPolicy lacks explicit deny precedence.
5. Design test coverage across source/destination identity, cluster/namespace, Pod/node IP, protocol, DNS, NAT, IPv4/IPv6, service mesh, and `hostNetwork`.
6. Distinguish manifest/admission validation, static policy analysis, network connectivity tests, and CNI/firewall flow verdicts.
7. Build "must be blocked" negative tests alongside "must connect" positive tests with expected/observed verdicts and evidence.
8. Explain pre-existing connections, conntrack, and why client timeouts do not automatically identify the blocking actor.
9. Run safe Python simulation labs, review YAML, and perform read-only Kubernetes metadata checks or dry-runs in an authorized namespace.
10. Plan post-rollout/upgrade tests, regression gates, exception governance, and incident response handoffs.

## 2. How Is Network Segmentation Understood?

### 2.1. Zones, Boundaries, and Flows

**Network segmentation** divides assets into zones governed by communication policies. In container platforms, a zone may be a namespace/tenant, workload identity, security tier, node pool, or network segment. **Microsegmentation** enforces fine-grained conditions between workloads rather than merely blocking between two VLANs.

Example of intended communication:

~~~text
external client
  → ingress controller / API gateway
  → frontend namespace:443
  → payment-api namespace:8080
  → payment-db:5432

frontend → payment-db:5432       = DENY
payment-api → unknown Internet   = DENY
monitoring collector → exporter  = ALLOW by identity/port
unrelated tenant → payment-api   = DENY
~~~

This represents **logical intent**, not a directly applicable policy table. Every allow or deny must bind direction, protocol, source/destination, and trust assumptions.

### 2.2. Control Layers Do Not Replace One Another

| Layer | What Can It Control? | Key Limitations |
|---|---|---|
| Kubernetes NetworkPolicy | Pod ingress/egress via selectors/peers/ports | Effective only when the network plugin supports it; no standard deny precedence |
| CNI extension | CIDRs, identity-aware policies, explicit deny/tiers per product | CRDs and semantics vary across vendors/versions |
| Node/host firewall | Host-to-host or node traffic depending on design | Does not automatically distinguish all Pod/app identities |
| Cloud VPC / security groups | VPC/subnet/ENI/VM-level communication | May not protect east–west traffic between Pods on the same node |
| Service mesh mTLS / authorization | Service identity, certain HTTP methods/paths | Sidecar/ambient dataplane bypasses, non-mesh workloads, and L3 traffic |
| Ingress / Gateway / WAF | Public/private entrypoints and routing | Does not block direct Pod IPs or egress by default |
| Egress gateway / proxy | Outbound policies, FQDN/auth/logging per solution | Alternate routes, IP churn, DNS, and bypasses |
| Application IAM / RBAC | Who can access data/operations | Not a network firewall |

### 2.3. "Segmented" Is a Scoped Statement

Instead of writing "the `payments` namespace is secure," state: "At time T, on cluster C, CNI V, Pod UID P could not open a new TCP connection to Pod UID Q on port 5432 per matrix M; flow logs reported deny by policy ID X; positive controls Y continued succeeding." That claim **does not** cover other untested traffic.

## 3. Threat Model of a Segmentation Validation Program

### 3.1. Assets and Threat Paths

- APIs, databases, Redis, queues, secrets services, and object storage.
- Pod/ServiceAccount identities, tokens, and registry pull credentials.
- Sensitive namespaces, node pools, service mesh control planes, and `kube-system`.
- East–west lateral movement, workload-to-Internet exfiltration, DNS tunneling, and proxy bypasses.
- `hostNetwork` traffic, node-local DNS/caches, kubelet/APIs, CNI interfaces, and secondary network attachments.
- Flow logs, network policy definitions, CI attestations, and incident evidence.

### 3.2. Hypothesis Table

| Hypothesis | Harm Path | Required Test |
|---|---|---|
| RCE'd frontend reaches DB directly | frontend Pod → DB Pod/Service | DENY TCP DB port; ALLOW frontend → API |
| Compromised API exfiltrates outbound | API Pod → external destination | DENY unapproved egress; check IPv4/IPv6/proxy |
| Tenant A scans Tenant B | Namespace A Pod → B | DENY unapproved service ports |
| Sidecar bypasses mesh authorization | Direct IP or bypassing sidecar | Test raw TCP/IP and requests with/without identity |
| Dev labels bypass policy | Pod labels/namespace labels altered | Static + admission + runtime regression |
| Accidental allow-all policy exists | Broad policy union | Inventory all policies selecting the same Pod |
| DNS resolver alters network path | Alternate resolver / NodeLocal DNS | Check DNS paths and lookup logs in lab |
| CNI plugin does not enforce | Policy object exists, traffic still flows | Data-plane probe and CNI flow verdict |

### 3.3. Legitimate Scope

Generate test traffic only between **authorized fixture Pods or endpoints**, at low rates and never targeting the real Internet/C2. Never scan unauthorized IP ranges, flood traffic, exploit vulnerabilities, or transmit real data payloads. In production, prioritize passive analysis and approved scheduled tests on canary/test zones.

## 4. Traffic Matrix as the "Oracle" for Validation

### 4.1. Minimum Structure

A test case should include:

~~~text
caseId, environment, cluster, policyRevision
sourceNamespace, sourcePodUID, sourceLabels, sourceIPFamily
destinationNamespace, destinationPodUID / trusted test endpoint
destinationService, destinationPort, protocol, L7 identity if relevant
expected: ALLOW | DENY
flowKind: NEW | ESTABLISHED
testMethod, timeout, retry budget, trust zone
result: PASS | FAIL | INCONCLUSIVE | NOT_EXECUTED
dataplaneVerdict, policyId, telemetryRef, time, owner
~~~

A matrix pairs **negative** and **positive** controls to avoid policies accidentally blocking the entire network: while probing DB is DENIED, a permitted `frontend → API` probe must still ALLOW. To isolate failure causes, distinguish `ECONNREFUSED` (closed port), DNS errors, TLS auth rejections, timeouts, proxy 403s, and CNI packet drops.

### 4.2. Example Matrix

| Case | Source | Destination | Layer | Expected |
|---|---|---|---|---|
| M01 | `frontend-a` | `api-a:8080` | TCP L4 | ALLOW |
| M02 | `frontend-a` | `db-a:5432` | TCP L4 | DENY |
| M03 | `api-a` | `db-a:5432` | TCP L4 | ALLOW |
| M04 | `tenant-b` | `api-a:8080` | TCP L4 | DENY |
| M05 | `api-a` | allowed DNS service:53 | UDP/TCP | CONDITIONAL ALLOW |
| M06 | `api-a` | unapproved egress test server:443 | TCP | DENY |
| M07 | `collector` | metrics endpoint:9090 | TCP | ALLOW if approved |
| M08 | `frontend-a` | `api-a` over IPv6 | TCP | ALLOW or DENY per dual-stack policy |

`CONDITIONAL ALLOW` is a **design decision**, not a test outcome; pick the exact expected outcome per real policy before running. Test **both Service IP and Pod IP** when authorized, avoiding relying solely on a differently routed `kube-proxy` path.

### 4.3. Conditions to Declare PASS

1. The matrix is approved and contains no unauthorized targets.
2. Control plane shows matching selectors/policies/version.
3. Negative tests are genuinely blocked at the expected enforcement point with data-plane evidence.
4. Positive tests succeed, proving test endpoints and routes are healthy.
5. `INCONCLUSIVE` outcomes are never counted as PASS.
6. Untested limitations (IPv6, `hostNetwork`, established connections…) are explicitly documented.

## 5. Five Distinct Types of Validation

| Type | Question Answered | Strength of Proof |
|---|---|---|
| **Static review / lint** | Is YAML schema-valid with sensible labels/peers/ports? | Verifies intended policy/config only |
| **API admission / dry-run** | Do the API server and admission accept the resource? | Does not prove the dataplane is programmed |
| **Active dataplane test** | Are actual packets/connections from source to target allowed/denied? | Requires controlled endpoints, flow evidence, guardrails |
| **Passive runtime observation** | Which flows/denials are recorded? | Depends on coverage/sampling; zero seen flows does not prove blocked |
| **Attack path analysis** | Are there multi-step paths via proxies/identities/backends? | Depends on completeness of graph/authorization |

The best results combine layers; a passing YAML unit test cannot replace probing from a test Pod, and a single timeout does not prove NetworkPolicy dropped the packet.

## 6. Before the Lab: Defining the Test Zone and Blast Radius

### 6.1. Prerequisites

- Approved lab cluster/namespace and verified `kubectl config current-context`.
- Test Pod/netpol/Service names that will not collide with production.
- Known CNI name/version, NetworkPolicy support, and vendor-specific policies.
- No interfering pre-existing allow-all policies, or their semantics are explicitly documented.
- Test endpoints are **local test services**, never sensitive IPs, domains, or credentials.
- Quotas/TTL/review owner assigned to any resources created in the dedicated sandbox.
- Flow telemetry available; if absent, verdicts must be `INCONCLUSIVE` rather than inflated.
- Approval and rollback plan if the test applies live policies in a test namespace.

### 6.2. Never Test by Breaking Production Segmentation

Never spin up `privileged`/`hostNetwork` Pods, grant `NET_ADMIN`, alter host iptables/CNI configs, disable admission/firewalls, or run security scans against unauthorized endpoints. Main labs in this lesson use **non-networking Python fixtures** and optional YAML review/dry-run.

### 6.3. Never Self-Isolate a Namespace Serving Customers

Even a `podSelector: {}` manifest with `ingress: []` can break an entire namespace if the CNI enforces it. Thus, we only present templates here, use authorized dry-runs, and build test matrices; state-changing integration tests belong exclusively in disposable/test clusters with separate authorization.

## 7. Kubernetes NetworkPolicy: Conditions for Meaningful Tests

### 7.1. NetworkPolicy Is a Declarative API, Not the Dataplane

Kubernetes standardizes `networking.k8s.io/v1/NetworkPolicy`. The API server stores policies but **does not drop packets itself**: the CNI/network plugin must enforce them. If the network plugin lacks an implementation or workloads take special networking paths, the resource can exist without the expected effect.

To validate properly, record at least: Kubernetes version, CNI implementation/version, feature flags, namespace labels, policy objects/UIDs, Node/Pod IP families, network interfaces, and policy timestamps. Never equate "cluster uses CNI" with "plugin enforces NetworkPolicy."

### 7.2. Pods Are Isolated Per Direction

- **Ingress isolation:** when at least one NetworkPolicy selects a Pod and includes `Ingress` in `policyTypes`, ingress traffic is restricted to the union of allow rules across all matching policies; infrastructure exceptions still need checking.
- **Egress isolation:** same logic for `Egress` and egress allow rules.
- A policy with `policyTypes: [Ingress]` does not isolate egress.
- A policy in namespace X does not directly select **target** Pods in namespace Y; `spec.podSelector` selects Pods in the policy's own namespace.
- A Pod not selected by any policy for a given direction normally allows traffic per Kubernetes NetworkPolicy baseline (absent other platform controls).

### 7.3. NetworkPolicy Is Additive Allow, With No Standard Explicit DENY

Permitted flows equal the **union** of allow rules across all matching NetworkPolicies. There is no "last policy wins," no "adding deny-all overrides allows," and no "a policy named `quarantine` takes priority over `default`."

~~~text
Policy A selects app=api; allows api -> 10.0.0.0/8 TCP/443
Policy B selects app=api; ingress:[] egress:[]; types Ingress,Egress
Effective egress of app=api still includes A's TCP/443 allow.
~~~

To ensure a specific deny when broad allows exist, narrow/remove existing allow policies or use **CNI-specific explicit deny/priorities** where vendor-supported and verified. Standard NetworkPolicy has no `action: Deny` field.

### 7.4. Pod-to-Pod Flows Require Checking Both Sides

For connection A→B, both A's egress and B's ingress must allow it if those directions are isolated. If A is not egress-isolated, A's egress policies do not block it; if B is not ingress-isolated, B's ingress policies do not block it. Check both sides before assuming a single policy on B suffices.

### 7.5. Existing Connections Are a Special Case

The impact on connections established before a policy change depends on CNI/conntrack/implementation; Kubernetes does not guarantee existing connections close immediately when rules change. Validation scenarios must test **NEW connections** and **ESTABLISHED flows** separately rather than seeing a new SYN dropped and assuming exfiltration stopped.

## 8. Sample Policies: Default Deny and Exact Allow

### 8.1. Default Deny All for a Test Namespace

~~~yaml
# REVIEW/DRY-RUN TEMPLATE ONLY: can block the whole namespace if actually applied!
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-default-deny-both-directions
  namespace: netval-app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

`podSelector: {}` selects **every Pod in the policy's namespace**. `ingress: []` and `egress: []` add zero allow rules. If other allow policies also select those Pods, effective behavior is the **union of allows**, not absolute deny. Never apply this template to `default`, `kube-system`, or production namespaces.

### 8.2. Allowing a Frontend to Call Backend

~~~yaml
# REVIEW TEMPLATE ONLY; assumes a dedicated disposable lab namespace netval-app.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

When default-deny ingress exists, this lets `app=frontend` Pods in the same namespace reach `api:8080` under matching rules. However, **frontend egress** must also allow it if frontend is egress-isolated. The policy neither authenticates HTTP user identity nor stops Pod creators from spoofing `frontend` labels; RBAC/admission label governance is still required.

### 8.3. Minimal Egress from API to DB

~~~yaml
# REVIEW TEMPLATE ONLY. Needs existing DB Pod labels and protocol assumptions.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-egress-db
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Egress]
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
~~~

If DB ingress is isolated, a **separate ingress policy** on DB allowing API on port 5432 is needed. API egress alone cannot override DB ingress restrictions. Selectors here are synthetic; never use real workload labels/policies for experiments.

### 8.4. What YAML Review Alone Does Not Prove

Even when YAML is schema-valid, you do not know whether target namespaces/Pods/labels exist, whether the CNI enforces, whether containers listen on those ports, whether Service routing works, or whether pre-existing allow rules open extra paths. Thus, the outcome is `CONFIG_REVIEW_PASS`, **not** `SEGMENTATION_VERIFIED`.

## 9. `namespaceSelector` and `podSelector`: AND vs. OR

### 9.1. One Peer With Two Selectors Is AND

~~~yaml
# Example peer fragment inside a NetworkPolicy ingress/from or egress/to list:
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
    podSelector:
      matchLabels:
        app: web
~~~

A single peer item containing `namespaceSelector` **and** `podSelector` selects **`web` Pods inside namespaces labeled `trust-zone=frontend`**. This differs from two separate peers.

### 9.2. Two Separate Peers Are OR

~~~yaml
# DIFFERENT semantics! Illustrative fragment, not a complete resource.
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
  - podSelector:
      matchLabels:
        app: web
~~~

The second fragment allows **all Pods** from `frontend` namespaces **OR** `web` Pods in the policy's own namespace. If AND was intended, this introduces a segmentation hole. Just a few spaces of YAML indentation can vastly widen allowed traffic.

### 9.3. Namespace Name Labels and Label Edit Rights

Some clusters populate `kubernetes.io/metadata.name`, while designs also use team/trust-zone labels. Permissions to edit namespace labels, Pod labels, or create Pods with privileged labels can bypass policies unless labels are protected. Static tests must lint selector scope and evaluate **who can mutate labels**; network policy does not protect label integrity by itself.

### 9.4. Never Assume "Namespace = Tenant Boundary" by Default

A Kubernetes Namespace is a management/RBAC/object boundary, **not a network firewall**. Without NetworkPolicy/CNI/network fabric controls, Pods across namespaces can typically reach one another over the cluster network.

## 10. Ports, Protocols, and Named Ports in the Test Matrix

### 10.1. TCP, UDP, SCTP

NetworkPolicy supports protocols per API/version, commonly `TCP` and `UDP`; `SCTP` depends on cluster/CNI support. Specify the protocol in every test: "port 53" can mean UDP or TCP DNS; testing TCP alone does not prove UDP 53 was checked. Separate IPv4/IPv6 into distinct test cases as well.

### 10.2. Named Ports Belong to Target Pod Metadata

NetworkPolicy can reference a named port (e.g., `http`) instead of a number. Verify the exact named container ports on target Pods and CNI support. If a Pod has multiple containers or inconsistent port names, test actual policy behavior—never read Service `targetPort` alone and assume named ports resolve identically.

### 10.3. "Connection Refused" Is Not a Network Deny

When a target is not listening on a port, clients receive `ECONNREFUSED` even if policy permits traffic. When a firewall drops packets, clients may time out or receive resets/unreachables depending on mechanism. TLS 403 / HTTP 401 indicate application/authorization checks, not L3/L4 denies. Positive controls must therefore confirm the test server has a live listener and working network path.

### 10.4. Probes Need Clear Expected Signals

~~~text
Expected ALLOW TCP/8080:
  TCP connect success + test-server marker received
Expected DENY TCP/5432:
  valid test-server is known reachable from allowed control Pod
  test source cannot connect; dataplane verdict/packet drop confirms policy
Expected DENY UDP/53:
  test service records no accepted request + CNI/gateway deny evidence
~~~

A timeout caused by bad DNS is `INCONCLUSIVE`, not `PASS_DENY`.

## 11. `ipBlock`, Pod IP, Service IP, and NAT

### 11.1. `ipBlock` Targets Designed IP Ranges

`ipBlock.cidr` and `except` express CIDRs. `ipBlock` suits external IP ranges better than stable identities of Pods with ephemeral IPs. In Kubernetes, `ipBlock` interacts differently with Pod IP addressing/NAT across CNIs; never treat static IPs as workload identities when labels/identities work.

### 11.2. Service IP Is Not Always What the Enforcement Point Sees

When a Pod calls a ClusterIP Service, packets may be NATed to the backend Pod IP before or after policy enforcement, depending on `kube-proxy`/eBPF dataplane. The test matrix must record both **logical destination Service** and **observed backend identity/IP**, plus source labels and flow verdict. Never assume an `ipBlock` rule always matches pre-NAT IPs.

### 11.3. One Succeeding Probe Does Not Cover All Backends

A Service may front multiple Pods across multiple nodes. Probing a Service IP might hit only one backend; others may differ in labels, policies, ports, or versions. For strict release validation, verify consistency across **all relevant endpoints** or use a documented sampling strategy.

### 11.4. `NodePort`, `externalTrafficPolicy`, and Return Paths

Ingress via LoadBalancer/NodePort may undergo SNAT/DSR, routing, or policy-specific identity mapping. Test the real ingress path from a controlled external client and direct Pod network (where appropriate), rather than inferring from a same-node test to `localhost`.

## 12. IPv4/IPv6 and Multi-Network Attachments

### 12.1. Dual-Stack Can Open a Secondary Path

In dual-stack clusters, a deny assumption built around IPv4 `0.0.0.0/0` does not cover IPv6 `::/0`; moreover, standard NetworkPolicy **has no explicit deny rule**, so verify exact allow/isolated directions across both address families. If IPv6 is disabled in an environment, mark `NOT_APPLICABLE` after verifying config—never fabricate an IPv6 PASS.

### 12.2. Secondary Networks

Multus or CNI chaining can attach extra network interfaces to Pods. NetworkPolicy on the primary CNI may **not** enforce traffic on secondary interfaces depending on plugin/attachment design. Inventory interfaces/attachments and test appropriately; never assume only `eth0` exists.

### 12.3. `hostNetwork` and Node-to-Pod Exceptions

`hostNetwork: true` shares the node network namespace and is not consistently handled by standard NetworkPolicy like normal Pod overlays. Node↔Pod traffic, kubelet probes, node-local DNS, and `hostNetwork` agents have CNI-dependent exceptions. Treat host traffic as a separate trust boundary using real host/network controls rather than citing Pod NetworkPolicy as host coverage.

### 12.4. Never Use Privileged Pods to "Check Secondary Paths"

Inspecting secondary NICs and node dataplanes may require host privileges, which belongs to the Platform/Security team with approved tooling. Labs never run `ip netns`, `nsenter`, `NET_ADMIN`, or mount `/var/run/docker.sock`.

## 13. DNS: Name Resolution Does Not Equal Connection Success

### 13.1. Three Separate Tests

1. **Resolution:** Did the DNS query to the resolver succeed or fail?
2. **Routing/connectivity:** Can TCP/UDP packets reach the **resolved IP**?
3. **Application:** Do TLS/HTTP/gRPC/MySQL handshakes and authorization succeed?

For instance, `curl https://service.example.invalid` failing due to missing DNS records **does not prove** an egress policy blocked TCP/443. Conversely, DNS resolving an IP does not prove TCP/443 egress is permitted. To verify deny, test a local controlled endpoint with a known IP/reachability control and, where possible, flow verdicts.

### 13.2. NodeLocal DNSCache and DNS Egress

Many clusters run CoreDNS in `kube-system`, while some use NodeLocal DNSCache at a node-local address/`hostNetwork`. Policies selecting `kube-dns` Pods by label might miss some DNS paths. Inspect `/etc/resolv.conf` inside an **authorized test Pod**, DNS resolver traffic in flow logs, and Kubernetes DNS configs; never permit cluster-wide DNS broadly just because "apps need names."

### 13.3. DNS as an Exfiltration Channel

A firewall allowing unrestricted DNS queries can enable DNS tunneling/exfiltration. If your threat model covers exfiltration, verify resolver allowlists, DNS egress/proxy policies, rate/anomaly monitoring, and alternate resolvers (DoH/DoT if applicable). Never perform live DNS exfiltration tests with real payloads in a lab.

### 13.4. Verification Rules

~~~text
DNS resolver expected: internal-lab-resolver
DNS query: lab-only-name.example.invalid
Expected resolver path: ALLOW or DENY by policy
Expected TCP connection to resolved lab endpoint: ALLOW or DENY separately
Observed DNS log + CNI flow policy ID:
Unexpected DNS resolver/DoH egress routes: enumerated
~~~

`example.invalid` is a domain reserved for documentation, not a real network test target. On lab clusters, use only organization-provided Service DNS/endpoints.

## 14. Service Mesh, Gateways, and L7 Policies: Non-Interchangeable Layers

### 14.1. L3/L4 vs. L7

Standard Kubernetes NetworkPolicy evaluates metadata and IPs/ports/protocols; it does not directly inspect HTTP `GET /admin` or JWT roles. Service meshes, API gateways, and app authorization enforce L7 rules. To claim "tenant A cannot call tenant B's delete API," test **L7 identity/authorization**, not just NetworkPolicy.

### 14.2. Direct Pod IP Bypass

If traffic can bypass sidecars or target non-intercepted ports, mesh policies may not apply. Verify with traffic from an authorized test client across `service DNS`, direct Pod IPs where relevant, alternate ports, and non-mesh Pods, alongside verifying CNI L3/L4 boundaries. Never attempt to craft bypasses in production.

### 14.3. Identity Is an Independent Source of Authority

Even if Pod label `app=frontend` grants port 8080 in NetworkPolicy, an attacker authorized to create Pods with that label gains L4 connectivity. APIs still need mTLS identities, ServiceAccounts/RBAC, or app auth as required. Test plans must verify **label authorization controls** and service identity, not just packet paths.

### 14.4. Ingress Denial vs. Egress Denial

A WAF/Ingress route returning HTTP 403 proves an L7 request was blocked at the edge, not that an internal Pod lacks direct egress to a DB or the Internet. Conversely, an egress gateway deny does not block external clients reaching a Service. Author separate test cases per enforcement plane.

## 15. CNI-Specific DENY and Policy Precedence

### 15.1. Do Not Mistake Vendor APIs for Standard Kubernetes

`CiliumNetworkPolicy`, Calico `NetworkPolicy`/`GlobalNetworkPolicy`, or similar engines may offer explicit deny, tiers, namespace/global scope, FQDN rules, or identity controls per version. Standard Kubernetes `networking.k8s.io/v1/NetworkPolicy` has **no** `action: Deny`, `order`, or `tier`. Tests must record exact **resource kind/group/version and policy precedence** for the actual product.

### 15.2. Vendor Semantics Require Versioned Evidence

~~~text
CNI provider/version/build:
Policy resource kind/apiVersion:
Namespace/global scope:
Policy selection and identity source:
Deny vs allow conflict rule:
Tier/order/preference behavior:
Fallback/default state:
Host/Node traffic exceptions:
Connection-state behavior:
Verification/flow tracing tool version:
~~~

Never copy Calico `order` into a Cilium policy or assume Cilium deny logic in standard NetworkPolicy. Consult the exact version's support matrix and official docs, rehearsing in a disposable sandbox.

### 15.3. "Adding `deny-all` for Safety" Does Not Undo an Allow Union

A standard no-rules NetworkPolicy establishes isolation if the Pod was previously unisolated; however, if an `allow-any-egress` policy also selects the Pod, egress remains permitted. To block it, **narrow/delete the allow policy** or use verified, platform-supported plugin-specific enforcement with approval and dataplane measurement.

### 15.4. With Tiered Policies, Check Policies Outside the Namespace

A CNI may apply global rules by namespace, ServiceAccounts, or node selectors. `kubectl -n app get networkpolicies` will not show **global CNI policies**. When verification reveals discrepancies, the network/platform owner must inventory all rule planes, not just one resource kind.

## 16. Docker Networking Outside Kubernetes

### 16.1. Bridge, User-Defined Networks, and Host Mode

Docker bridge/user-defined networks generally permit container communication per network/port and host routing design. `--network host` shares the host network namespace; bridge differs from overlay, macvlan/ipvlan, and Swarm networking. Kubernetes NetworkPolicy does not govern standalone Docker containers on a Docker host portably.

### 16.2. Read-Only Docker Network Topology Inspection

~~~bash
# Reference only, on an explicitly authorized Docker LAB host.
docker ps --format '{{.ID}} {{.Names}} {{.Networks}}'
docker network ls --format '{{.ID}} {{.Name}} {{.Driver}}'
docker network inspect LAB_NETWORK --format '{{.Name}} {{.Driver}}'
docker inspect --format '{{.Id}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER
~~~

Docker daemon access can grant high host-level privilege; never request extra permissions just for a lab. Avoid dumping full `docker inspect` since `Config.Env` can expose sensitive secrets/URLs. Docker network membership does not prove host firewalls, published ports, or actual flows are blocked.

### 16.3. Additive Network Attachments

A container attached to both `app-net` and `db-net` retains its DB path after disconnecting `app-net`; `docker network disconnect` is a state-changing operation and must not be executed in production to "test." Test fixtures only need to model membership, accounting for loopback, host networking, published ports, and still-valid credentials.

### 16.4. Host Firewalls and Published Ports

Testing container A → B on a bridge network differs from an external client reaching a host-published port. Depending on Docker Engine/firewall backend, DNAT/filter ordering affects results; never edit host iptables/nftables for a lab. Enterprise workflows require network/platform owners to validate Docker version and host control compatibility.

## 17. Choosing Measurements to Confirm Genuine DENY

### 17.1. Expected and Observed Are Not the Same Thing

~~~text
Expected: source=frontend, dest=db, TCP/5432, new connection DENY
Observed client: connection timed out after controlled 2-second window
Observed target: healthy listener (positive control succeeded)
Observed CNI flow: DROPPED by policy ID segmentation-db
Observed time: UTC T0–T1, Pod UIDs + IPs noted
Decision: PASS for this exact source→target→protocol→port case
~~~

Without CNI/log evidence, a timeout could stem from DNS, a downed service, another firewall, missing routes, TLS issues, or test tool bugs; classify as `INCONCLUSIVE` or `LIKELY_DENIED_UNATTRIBUTED` per test policy rather than marking NetworkPolicy verified.

### 17.2. Positive Controls Are Mandatory

If the test DB service is down, both allowed and forbidden clients fail. Without a positive control, negative tests are nearly meaningless. At minimum, test an allowed source → target/port and confirm the listening endpoint before/after along with target health.

### 17.3. Data-Plane Verdicts Are Evidence, Yet Have Margin of Error

A CNI eBPF flow log `DROPPED` entry supports the conclusion, though sampling, kernel buffer drops, periodic aggregation, or observer outages can miss events. Good reports record sensor/CNI version, event timestamp, rule ID, source identity, and blind spots.

### 17.4. Never Turn Validation into a Traffic Flood

Network tests with aggressive reconnect loops can trigger load, rate limits, or false alerts. In labs, use **a small number of connection requests**, short timeouts, internal team-owned target addresses, and owner-led cleanup. Never run `nmap -p-`, volumetric scans, or throughput benchmarks on unauthorized tenant networks.

## 18. New Connections vs. Established Connections

### 18.1. Workflow Separating Both Cases

| Case | Before Policy | After Policy | What to Verify |
|---|---|---|---|
| `NEW-TCP` | No prior connection | Initiate new TCP connect | SYN path, expected allow/deny, CNI verdict |
| `EST-TCP` | Valid open connection | Update policy and send more data | Does conntrack/dataplane keep the established flow? |
| `UDP` | No TCP handshake | Send short request | Response/flow verdict; never rely on timeout alone |
| `HTTP/2/gRPC` | Long-lived TCP stream | Update policy; open new stream on same socket | Does policy terminate the existing session? |
| `Service IP` | May NAT across backends | Connect to ClusterIP | Backend routing / observed destination |

### 18.2. Terminating Connections May Require Controls Beyond NetworkPolicy

If incident response demands halting exfiltration over an active session, evaluate CNI conntrack/flow invalidation, egress gateway stateful firewall handling, or app/proxy session termination per approved IR procedures. Never rely on spec alone to promise immediate termination of established TCP sessions.

### 18.3. Risky Without a Sandbox

Testing established sessions may require holding a connection open while mutating policies. That action is **prohibited in live production without explicit approval**, since policy mutations affect multiple Pods. The main lab models session state and outlines integration plans only for disposable clusters.

## 19. Designing Controlled, Attributable Experiments

### 19.1. Small Yet Representative Test Fixture

Model of a disposable cluster or authorized test namespace:

~~~mermaid
flowchart LR
  W["Test frontend (allowed source)"] -->|"ALLOW TCP/8080"| A["Test API"]
  X["Test unrelated tenant (denied source)"] -.->|"DENY TCP/8080"| A
  A -->|"ALLOW TCP/5432"| D["Test DB TCP listener"]
  W -.->|"DENY TCP/5432"| D
  A -.->|"DENY unauthorized egress"| E["Lab-only outbound test endpoint"]
  O["Flow collector/read-only observer"] -.-> A
  O -.-> D
~~~

Services should be synthetic echo/listener stubs, never real databases or customer traffic. Provision resources only in a **dedicated disposable cluster/namespace with full isolation** and change approval; by default, this lesson does not deploy them.

### 19.2. Control Group

An allowed source to the same target/port serves as positive control. A denied source to the same target/port serves as negative control. Connecting from the denied source to another **allowed test target** proves the source Pod's network stack works. If all three fail, debug underlying network/DNS/service health before blaming policy.

### 19.3. Avoid Letting the Test Mutate State

Every query can emit logs, sockets, audit events, or alarms. On sensitive clusters, prefer passive checks first; tests mutating policies or Pod state require a change owner, maintenance/canary windows, and health rollback criteria. Never use high-privilege credentials, privileged client Pods, or offensive toolsets.

### 19.4. Stable Identities

Record Pod UIDs alongside labels/IPs to bind test results to exact instances. If a Pod restarts and its IP changes, re-resolve target identity rather than reusing an old IP and assuming it still belongs to the target Pod. Namespace names and Service DNS can also resolve to multiple backend instances.

## 20. Verdict Recording Rules: PASS, FAIL, INCONCLUSIVE, NOT_EXECUTED

### 20.1. Never Collapse into Green/Red

| Status | Meaning |
|---|---|
| **PASS** | Outcome matches expected with sufficient evidence within case scope |
| **FAIL** | Reliable observation shows flow allowed/denied contrary to expected |
| **INCONCLUSIVE** | Insufficient evidence, or fixture/telemetry failure |
| **NOT_EXECUTED** | Lacked permissions/cluster/support, or not yet run |
| **NOT_APPLICABLE** | Case irrelevant after proving system characteristic |

### 20.2. Examples of Accurate Verdicts

If expected DENY, client times out, yet the test server is also unreachable from the positive control: `INCONCLUSIVE`, not PASS. If expected ALLOW, TCP connects, yet TLS returns 403 due to app auth: **L4 ALLOW PASS** may hold, while **L7 authorization** requires its own test case rather than conflation.

### 20.3. Test Cases Must Retain Three Evidence Types

1. **Control-plane evidence:** observed policy objects/configs/versions/selectors.
2. **Client/target evidence:** actual connection attempt with expected/observed outcome and healthy endpoint.
3. **Enforcement evidence:** CNI/firewall/service mesh verdict/policy hit where available, or explicit missing-source disclosure.

### 20.4. False Positives and False Negatives

False `PASS_DENY`: target process is dead or DNS returns `NXDOMAIN`, client fails, and report claims network block. False `PASS_ALLOW`: client hits one accidentally permitted Service backend while other backends are denied; report claims "API reachable" even though half the Deployment fails. Reproducibility requires specifying target endpoints, retries, time bounds, and coverage.

## 21. Observational Data and Forensic Hygiene

### 21.1. Useful Log Sources

- CNI/Hubble/Calico flow logs or vendor-specific deny verdicts.
- Firewall/egress gateway/proxy/Ingress logs and rule IDs.
- Kubernetes API audit for NetworkPolicy/Pod/label creates/updates/deletes.
- DNS resolver logs and timestamped query→IP mappings.
- Application server accepted connections and health checks.
- Node/CRI metadata accessed by authorized Platform teams; learners do not need host access.

### 21.2. Retention and Sampling Limits

Flow logs can experience sampling, buffer loss, or partial data-plane capture. Seeing neither `ALLOW` nor `DENY` flows does not prove the flow never occurred. Record collector status, drops, time sources, policy versions, and request correlation IDs.

### 21.3. Evidence Chain of Custody

Record source names, incident/test case IDs, UTC timestamps, collector identity, post-collection file hashes, restricted storage location, and policy revisions. Hashing evidence post-collection does not prove the data was **uncorrupted prior to collection**; corroborate across sources. Logs can expose IPs/user IDs/internal names: sanitize per policy and never transmit passwords, raw tokens, TLS private keys, or customer payloads.

### 21.4. Audit Commands Must Not Grant Host Privileges to Labs

Deep observability tools often require eBPF/host rights. Learners can inspect **sanitized flow samples** rather than installing privileged DaemonSets, running `tcpdump` to capture production payloads, or editing kernel sysctls. Real investigations are executed by Security/Network owners per IR policy.

## 22. CI/CD and Policy-as-Code: Checking Before Rollout

### 22.1. Appropriate Pipeline

~~~mermaid
flowchart TD
  P["Network policy change PR"] --> L["Lint/schema + selector scope review"]
  L --> G{"Static gate PASS?"}
  G -->|"No"| F["FAIL PR with reason"]
  G -->|"Yes"| DR["Server admission/dry-run in authorized test env"]
  DR --> MA["Flow matrix + golden expected results"]
  MA --> DP["Disposable CNI integration tests"]
  DP --> OB["Collect data-plane verdict + positive controls"]
  OB --> C{"Coverage and expected PASS?"}
  C -->|"No"| F
  C -->|"Yes"| A["Security/Platform approval"]
  A --> R["Canary rollout and runtime monitoring"]
  R --> RR["Regression after CNI/K8s upgrades"]
~~~

In real environments, run `DP` only on authorized test clusters—never apply policies directly to production from an experimental pipeline. CI static checks alone cannot guarantee dataplane behavior.

### 22.2. The Regression Matrix Is a Versioned Artifact

Store the matrix under source control alongside policy revisions. When adding services or updating namespace labels, review expected flows explicitly; never let tests "auto-learn allowed flows from current policy," or an accidental allow-all rule will silently rewrite expectations.

### 22.3. Signing and Approval Governance

Signed policy decisions confirm who approved a segmentation change, for which environment, and until when. Source-control signatures support provenance but do not replace **reviewer authorization**. Policy repositories and production reconcilers require RBAC and branch protections.

### 22.4. Fail-Closed With Operational Guardrails

If validation lacks CNI telemetry or cannot spin up test endpoints, emit `INCONCLUSIVE` and block promotion for mandatory gates—never "PASS because zero tests failed." Maintain an emergency override process governed by incident commander approval, expiries, and compensating controls to prevent permanent fail-open states.

## 23. Checking Drift After Policy Deployment

### 23.1. What Can Change Behavior Without YAML Changing?

- CNI/`kube-proxy`/kernel upgrades, eBPF map handling, or firewall backend switches.
- New node pools or multi-arch nodes with differing networking stacks.
- Pods changing labels, Service selectors changing, or namespaces altering labels/trust zones.
- Sidecar injection or workloads shifting to `hostNetwork`.
- Additional NetworkPolicies widening allows (additive union).
- Enabling new IP families or secondary interfaces.
- Egress gateway/proxy/service mesh config updates.
- Mutating admission webhooks altering PodSpecs/ports.

### 23.2. When to Re-Run Tests

On every NetPol/CNI/global policy change, namespace trust-zone relabeling, workload/Service selector update, node/runtime networking change, network plugin/security upgrade, and after any lateral/exfil incident. Set a periodic cadence by SLA/risk rather than trusting an annual check forever.

### 23.3. Runtime Drift Detection

Compare the source-of-truth policy bundle against live policy objects, accounting for CNI-specific global controls. YAML diffs are a signal; flow tests confirm effective enforcement. Audit who modifies netpols/labels and alert on allow-all rules opening unintended paths.

### 23.4. Rolling Back Policy YAML May Not Suffice

Rolling back policy YAML leaves existing sockets, conntrack state, proxies, service maps, or caches needing separate time/action. Maintain post-rollback observability to verify traffic returns to the expected matrix without reopening attack paths.

## 24. Testing "Default Deny" Without Causing Outages

### 24.1. Common Mistake

A team applies `podSelector: {}` with empty `Ingress`/`Egress` to a live namespace, immediately triggering widespread `CrashLoopBackOff` as apps lose DB, DNS, or healthcheck access. That is not safe testing.

### 24.2. Controlled Rollout Path

1. Inventory workloads, Services, NetworkPolicies, CNI semantics, and required flows.
2. Build a baseline matrix and identify data-plane test points.
3. Run YAML review/static checks and server dry-runs **on a test cluster**.
4. Spin up a disposable namespace with fixture workloads/lab endpoints.
5. Apply deny + minimal allow under an approved change **only in the test namespace**, not by default in this lesson.
6. Verify both positive/negative flows and Service health.
7. Canary policy changes in production with Platform/Security approval when ready.
8. Monitor SLOs and rollback triggers; preserve logs/evidence.

### 24.3. "Deny First" Must Account for DNS and Cluster Dependencies

A `default deny` in a test namespace can block DNS, metrics, API calls, DBs, webhooks, or storage networks; define genuinely required exceptions explicitly. Conversely, overly broad DNS/API allows create exfiltration paths. Review trust zones and identities rather than pasting `0.0.0.0/0` "just to get services working again."

## 25. Segmentation Testing for Incident Response and Runtime

### 25.1. Runtime Alerts Are Inputs, Not Conclusions

Suppose runtime monitoring detects a Pod attempting to connect to an unfamiliar external IP. IR checks Pod UID/process, image digest, ServiceAccount, CNI verdict, destination ownership, active/established connections, and legitimate traffic before picking containment. An allow union could neutralize a deny policy, making flow confirmation critical.

### 25.2. Containment Tests Differ from Regression Tests

Periodic regression uses fixture endpoints to verify desired segmentation. Incident containment verification confirms a **specific attack path** is cut immediately, potentially covering established sessions, revoked tokens, and node/host networks. Never use real Internet/C2 hosts as test targets.

### 25.3. Never Substitute Pod IP for Attacker Identity

Pod IPs change on restart; attackers may reuse stolen ServiceAccount tokens from elsewhere. Pod NetworkPolicy does not revoke compromised credentials. IR remediation must combine identity/backend authorization, secret rotation, and admission controls alongside segmentation.

### 25.4. Recovery Is More Than Removing Quarantine Policies

Lifting quarantine before fixing the underlying image/source/credentials reopens C2/lateral paths. Restoration requires approved remediation, a known-good image digest, runtime evidence, and flow-matrix smoke tests before gradually reopening traffic.

## 26. Runbook: One Tenant Reaches Another Tenant's Database

### 26.1. Context

Tenant A's app must not call Tenant B's database. SOC observes a successful TCP connection to the DB port from a Pod in A. This is a **failed segmentation hypothesis**, not necessarily confirmed data exfiltration; identity/backend evidence and policy mapping are still required.

### 26.2. Verification Steps

1. Confirm cluster/context, source/target Pod UIDs, namespaces, labels, and Service routes; never rely on expired IP logs without correlation.
2. Document expected `DENY A→B TCP/5432` in the approved matrix, plus positive control `B-app→B-db TCP/5432`.
3. Inventory **all** matching standard NetworkPolicies and plugin-specific global/tier policies on source egress and target ingress.
4. Analyze peer semantics: AND/OR, selector labels, `ipBlock`, and namespace scope.
5. Check CNI enforcement status, node/`hostNetwork` exceptions, and Service NAT/backend selection.
6. Inspect telemetry for source identity, timestamp, target backend identity, and rule verdict/hit, ruling out legitimate shared proxies.
7. If rules must change, Network/Platform teams execute under incident approval—never edit production just to "test."
8. Confirm new flows from a controlled lab/canary source are denied while authorized `B-app` remains allowed.
9. Audit credentials/backend auth, as network-level deny never invalidates leaked keys.
10. Record `FAIL → remediation → retest` and update the regression matrix/ticket.

### 26.3. Common Failure Points

A new `deny-all-egress` policy will not block traffic if another policy allows A→B. If the DB Service exposes `NodePort`/`hostNetwork` or traffic traverses a proxy, enforcement may need checks at the gateway/host. Never delete a broad allow policy without verifying which other workloads depend on it.

## 27. Runbook: Pod Still Sends Outbound Traffic After "Egress Deny"

### 27.1. Layered Investigation

| Step | Question |
|---|---|
| Intent | Does Egress DENY mean all Internet, or a specific CIDR/destination class? |
| Selector | Does the policy match the current Pod UID, labels, and namespace? |
| Direction | Is `Egress` listed in `policyTypes`? |
| Union | Does another allow-all, named port, or CIDR/port rule permit it? |
| CNI | Are plugin enforcement, global policies, or tier precedences active? |
| Path | IPv4/IPv6, proxy, gateway, `hostNetwork`, secondary NIC, DNS/DoH? |
| Connection state | Pre-existing flow or new connection? |
| Telemetry | CNI verdict/flow bytes, dropped events, target logs? |
| Identity | Was the Pod recreated with a new IP, or was a token used elsewhere? |

### 27.2. Response Steps

Lock down incident scope first. For passive flows, identify which policy unexpectedly permits the traffic; for urgent containment, apply a tested/approved explicit-deny enforcement point. Record old/new connection states and positive controls; never redirect attacker traffic to unauthorized test domains. Conclusions must list remaining paths, not just a `curl` timeout.

### 27.3. Remediation Mistakes

Never disable CNI, enable `hostNetwork` to "bypass test errors," add `0.0.0.0/0` to keep services running, delete audit logs, or patch policies solely to turn dashboards green.

## 28. Runbook: NetworkPolicy Is Correct Yet CI Connectivity Tests Still FAIL

### 28.1. Failure Classification

| Symptom | Likely Cause | Safe Check |
|---|---|---|
| `NXDOMAIN` | Wrong DNS record / namespace suffix / test name | Verify service discovery / test DNS separately |
| TCP `ECONNREFUSED` | No listener, target process crashed | Positive control / Pod readiness |
| TCP timeout | Drop, missing route, host firewall, wrong target | Flow verdict + route/health evidence |
| TLS x509 | Certificate SAN/CA/time mismatch | Never call this a network deny |
| HTTP 401/403 | App auth / WAF / service mesh authorization | Separate L4 and L7 cases |
| Service IP works, Pod IP fails | Policy/routing/mesh/reachability differences | Check each permitted path |
| Pod IP works, Service fails | Service selector / `EndpointSlice` / `kube-proxy` issue | Inspect Service/`EndpointSlices` |
| One node fails | CNI/node kernel/dataplane drift | Compare node versions/flows |
| Only IPv6 fails | Dual-stack policy/route/capability | Report per IP family |
| Old flows persist post-mutation | Conntrack behavior | Separate NEW vs. ESTABLISHED |

### 28.2. Never "Adjust Expected" to Force a PASS

When CI FAILS, never flip expected `DENY` to `ALLOW` just because traffic currently succeeds, nor drop failing namespace/port cases. Update the matrix only after architecture/security reviewers approve a change in **intended communication** with a change record.

### 28.3. Investigation Order

Check **test fixture health** first, then NetworkPolicy selection, CNI enforcement, and finally runtime app/protocol layers. Mark `INCONCLUSIVE` when data-plane verdicts are missing or targets are unhealthy. High-severity incidents require immediate escalation/containment rather than waiting for CI.

## 29. Metrics, Reporting, and Risk Acceptance

### 29.1. Useful Metrics

- % of mandatory denied edges with verified dataplane evidence in the test window.
- % of critical allowed edges PASSing with positive controls.
- Count of allow-all policies, overly broad selectors, and newly introduced rule drift.
- Count of failed segmentation cases by namespace/trust boundary.
- Authorized coverage across IPv4/IPv6, Pod/Service/direct IP, and node/host paths.
- Time-to-detect and time-to-remediate unexpected egress/lateral paths.
- CNI telemetry health/drop rates, audit retention, and tool/version changes.
- Count of `INCONCLUSIVE` and `NOT_EXECUTED` cases with reasons, never hidden inside PASS.

These are **conceptual metrics**, not official Prometheus metric names. Implement measurements matching your actual CNI/toolchain, locking denominators and test lists so PASS rates cannot be inflated by dropping hard tests.

### 29.2. Minimum Report Fields

~~~text
Validation batch and change ID:
Cluster/CNI/Kubernetes version:
Matrix revision and policy commit:
Source/target Pod UID, labels, namespace and IP families:
Expected and observed verdict by flow case:
Positive control endpoint health:
Client error classification and bounded timeout:
Dataplane rule/verdict/telemetry evidence:
Unverified paths and error/sampling gaps:
Impact to critical allowed traffic/SLO:
Review/approval and remediation ticket:
Retest result and expiry:
~~~

### 29.3. Time-Bound Exceptions

If the business strictly requires allowing a flow from a legacy namespace to a DB, record source identity, exact destination/protocol/port, justification, data classification, risk owner, compensating controls, expiry, and re-test schedule. Never grant indefinite allow-all exemptions marked "temporary."

### 29.4. Cross-Team Responsibilities

Developers own intended app dependencies, Platform owns CNI/network topology, Security owns threat models and deny mandates, SRE owns SLOs/availability, and SOC owns runtime telemetry/response. Segmentation testing stays sustainable only when all roles share one matrix and incident escalation path.

## 30. Guide to Running Safe, Reproducible Labs

### 30.1. Lab Suite

Labs **A–H** use the Python standard library on **in-memory synthetic data**, making zero network connections, creating zero containers/Pods, and calling zero APIs. Lab **I** reviews YAML samples, **J** performs read-only Kubernetes metadata inspection if authorized, **K** demonstrates conditional server-side dry-run in a disposable namespace, and **L** runs a failed-segmentation tabletop. No cluster or Docker is mandatory.

### 30.2. Safety Rules

- Never create/apply NetworkPolicies in namespaces running real workloads or `kube-system`.
- Never probe unauthorized tenants/IPs/services; never run port scans, floods, or exfiltration simulations with real data.
- Never run privileged Docker, mount daemon sockets, create `hostNetwork` Pods, edit CNI host firewalls, or grant `NET_ADMIN`.
- Never `kubectl delete`/`drain`/`cordon`/`scale` production to test deny behavior.
- Never print Secrets/tokens/kubeconfigs/passwords/traces containing personal data.
- Never disable admission, NetworkPolicies, or trust certificates to force tests green.
- Never write fixture code fabricating fake "observed packet drops" and claim real results.
- Without test authorization, record `NOT_EXECUTED` with explanation rather than bypassing RBAC.

### 30.3. Expected Outcomes

Each lab defines its objective, code/matrix, assertions, what was proven, and unverified limitations. Deploying test Pods/netpols and sending bounded packets is permitted only in an **approved integration sandbox**; the Python examples below were **not executed on the user's machine** while authoring this lesson and serve purely as learner exercises.

## 31. Lab A — Flow Matrix and Allow/Deny Classification

### 31.1. Objective

Create a test oracle independent of installed policies. This lab uses Python standard library and synthetic data with **no open sockets**. One edge may require `ALLOW` on port 8080 yet `DENY` on port 5432; never collapse all traffic between two namespaces into one boolean.

### 31.2. Fixture

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Flow:
    source: str
    destination: str
    protocol: str
    port: int

golden = {
    Flow("frontend", "api", "TCP", 8080): "ALLOW",
    Flow("frontend", "db", "TCP", 5432): "DENY",
    Flow("api", "db", "TCP", 5432): "ALLOW",
    Flow("tenant-b", "api", "TCP", 8080): "DENY",
    Flow("api", "external-test", "TCP", 443): "DENY",
    Flow("collector", "metrics", "TCP", 9090): "ALLOW",
}

assert len(golden) == 6
assert golden[Flow("frontend", "db", "TCP", 5432)] == "DENY"
assert golden[Flow("api", "db", "TCP", 5432)] == "ALLOW"

def classify(expected, observed):
    if observed not in {"ALLOW", "DENY"}:
        return "INCONCLUSIVE"
    return "PASS" if observed == expected else "FAIL"

# Observed is a SYNTHETIC verdict, not a packet capture.
fake_observed = {
    Flow("frontend", "api", "TCP", 8080): "ALLOW",
    Flow("frontend", "db", "TCP", 5432): "DENY",
    Flow("api", "db", "TCP", 5432): "ALLOW",
    Flow("tenant-b", "api", "TCP", 8080): "DENY",
    Flow("api", "external-test", "TCP", 443): "DENY",
    Flow("collector", "metrics", "TCP", 9090): "ALLOW",
}
results = {flow: classify(golden[flow], fake_observed.get(flow))
           for flow in golden}
assert all(result == "PASS" for result in results.values())

# A new unauthorized allow should be a FAIL, not a revised "expected".
unexpected = dict(fake_observed)
unexpected[Flow("frontend", "db", "TCP", 5432)] = "ALLOW"
assert classify(
    golden[Flow("frontend", "db", "TCP", 5432)],
    unexpected[Flow("frontend", "db", "TCP", 5432)],
) == "FAIL"
print("LAB_A_PASS_SYNTHETIC_FLOW_MATRIX")
~~~

### 31.3. Verification and Questions

The code verifies **expected vs. observed** comparison logic. Learners should explain why `fake_observed` must come from a trusted verification source in real systems rather than letting policy authors hardcode `"DENY"` for every case. Add a `frontend→api UDP/8080 DENY` case and explain why the same port number does not imply the same protocol.

### 31.4. Limitations

The script does not parse Kubernetes selectors, verify CNI, generate traffic, or evaluate DNS/IPv6/connection states. The result is only `PASS_FIXTURE_LOGIC`; real reports require Pod UID/IP family, timestamps, healthy endpoints, and data-plane verdicts.

## 32. Lab B — Additive Allow Rules: Why Adding "Deny All" Can Fail to Block

### 32.1. Objective

Simulate the union of allow rules across NetworkPolicies **selecting the same Pod and direction**. Does not simulate CNI vendor explicit denies or host firewalls.

~~~python
# Each record assumes its policy selects the same target Pod and Egress.
policies = [
    {"name": "legacy-allow", "allowed": {
        ("database", "TCP", 5432),
        ("proxy", "TCP", 443),
    }},
    {"name": "new-quarantine-empty", "allowed": set()},
]

def effective_allowed(items):
    combined = set()
    for item in items:
        combined.update(item["allowed"])
    return combined

effective = effective_allowed(policies)
assert ("database", "TCP", 5432) in effective
assert ("proxy", "TCP", 443) in effective

# Appending another empty allow-list does not revoke old permissions.
more_policies = policies + [{"name": "deny-all-in-name-only",
                             "allowed": set()}]
assert effective_allowed(more_policies) == effective

# Restrict ALL matching allows to empty in this simplified model.
restricted = [{"name": "quarantine", "allowed": set()}]
assert effective_allowed(restricted) == set()
print("LAB_B_PASS_ALLOW_UNION")
~~~

### 32.2. Interpretation

An `egress: []` policy **declares zero allow rules**, rather than acting as an explicit deny override. If `legacy-allow` still permits TCP/443, the CNI may still allow it. To guarantee a deny, edit matching allow policies or use verified vendor-specific explicit denies. Putting `deny-all` in a policy name grants no precedence.

### 32.3. Limitations

The script assumes all policies match the same Pod and direction. Real Kubernetes requires evaluating namespace/Pod selectors, `policyTypes`, peer selectors, protocols, ports, `ipBlock`, and plugin behavior. Never use this simplified model to declare production PASS without knowing all existing policies.

### 32.4. Exercise

If Policy A specifies `Ingress` only and Policy B specifies `Egress`, do you combine all rules into one union? **No**: the two directions are evaluated independently; having an ingress policy never isolates A's egress.

## 33. Lab C — AND vs. OR of `namespaceSelector` and `podSelector`

### 33.1. Objective

Reproduce the logic flaw where two independent peer objects are evaluated as **OR** instead of two conditions inside a single peer (**AND**).

~~~python
pods = [
    {"name": "web-a", "namespace": "team-a",
     "namespaceLabels": {"trust-zone": "frontend"},
     "podLabels": {"app": "web"}},
    {"name": "debug-a", "namespace": "team-a",
     "namespaceLabels": {"trust-zone": "frontend"},
     "podLabels": {"app": "debug"}},
    {"name": "web-b", "namespace": "team-b",
     "namespaceLabels": {"trust-zone": "untrusted"},
     "podLabels": {"app": "web"}},
]

def selector_matches(labels, required):
    return all(labels.get(k) == v for k, v in required.items())

def and_peer_matches(pod):
    return (
        selector_matches(pod["namespaceLabels"], {"trust-zone": "frontend"})
        and selector_matches(pod["podLabels"], {"app": "web"})
    )

policy_namespace = "team-b"  # The NetworkPolicy object is in team-b.

def mistaken_or_peers_matches(pod):
    return (
        selector_matches(pod["namespaceLabels"], {"trust-zone": "frontend"})
        or (pod["namespace"] == policy_namespace
            and selector_matches(pod["podLabels"], {"app": "web"}))
    )

assert [p["name"] for p in pods if and_peer_matches(p)] == ["web-a"]
assert {p["name"] for p in pods if mistaken_or_peers_matches(p)} == {
    "web-a", "debug-a", "web-b"
}
print("LAB_C_PASS_AND_VS_OR_SCOPE")
~~~

### 33.2. Translating the Model to Correct YAML

~~~yaml
# Correct AND within one peer; fragment in ingress/from.
from:
  - namespaceSelector:
      matchLabels:
        trust-zone: frontend
    podSelector:
      matchLabels:
        app: web
~~~

Writing two separate `from` items—one with only `namespaceSelector` and the other with only `podSelector`—grants far broader access. Remember: a standalone `podSelector` peer matches Pods in the **policy's own namespace**, not every namespace. Since the fixture places the policy in `team-b`, `web-b` matches the second item and `debug-a` matches the `namespaceSelector` item. This compact model faithfully preserves the namespace scoping of a standalone peer.

### 33.3. Limitations

The script intentionally simplifies `matchLabels`; Kubernetes also supports `matchExpressions` and special namespace scoping. Validate real policies using schema-aware parsers and live namespace/Pod label inventories rather than claiming a Python fixture verified a real manifest.

## 34. Lab D — Both Sides of a Pod-to-Pod Connection

### 34.1. Objective

Understand that when both source egress and destination ingress **are isolated**, both must permit the flow. An ingress policy on the destination does not fix source egress, and an egress allow does not grant destination ingress.

~~~python
# Simplified policy-plane decisions (the verdicts are SYNTHETIC).
# Each record describes one direction for one exact TCP/port case.
cases = [
    {"name": "both-allow", "sourceEgressIsolated": True,
     "sourceEgressAllows": True, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": True},
    {"name": "source-denies", "sourceEgressIsolated": True,
     "sourceEgressAllows": False, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": False},
    {"name": "target-denies", "sourceEgressIsolated": True,
     "sourceEgressAllows": True, "targetIngressIsolated": True,
     "targetIngressAllows": False, "expected": False},
    {"name": "source-unisolated", "sourceEgressIsolated": False,
     "sourceEgressAllows": False, "targetIngressIsolated": True,
     "targetIngressAllows": True, "expected": True},
]

def policy_allows(case):
    source_ok = (not case["sourceEgressIsolated"]
                 or case["sourceEgressAllows"])
    target_ok = (not case["targetIngressIsolated"]
                 or case["targetIngressAllows"])
    return source_ok and target_ok

assert all(policy_allows(case) == case["expected"] for case in cases)
print("LAB_D_PASS_TWO_SIDED_POLICY_LOGIC")
~~~

### 34.2. Analysis

Case `source-unisolated` highlights that `sourceEgressAllows=False` does not matter if the source is **not egress-isolated under standard NetworkPolicy**. Still, a host firewall or global CNI deny could block at another layer, so this models **standard Kubernetes policy logic**, not the entire network.

### 34.3. Limitations

Ignores protocol/port selectors, NAT, nodes, CNI-specific denies, existing connections, and actual routing. Never cite `expected=True` here as evidence that a production Pod can connect; run positive/negative tests with explicit identities and ports.

## 35. Lab E — Timeouts, Refused Connections, DNS, and Misreading Denials

### 35.1. Objective

Build a negative-test classifier that **never declares DENY PASS from a client error alone**. This lab uses synthetic outcomes without running DNS lookups or TCP connections.

~~~python
samples = [
    {"id": "a", "client": "TIMEOUT", "targetHealthy": True,
     "positiveControl": True, "dataplane": "POLICY_DROP"},
    {"id": "b", "client": "ECONNREFUSED", "targetHealthy": False,
     "positiveControl": False, "dataplane": "UNKNOWN"},
    {"id": "c", "client": "NXDOMAIN", "targetHealthy": True,
     "positiveControl": False, "dataplane": "UNKNOWN"},
    {"id": "d", "client": "CONNECTED", "targetHealthy": True,
     "positiveControl": True, "dataplane": "ALLOW"},
    {"id": "e", "client": "TIMEOUT", "targetHealthy": True,
     "positiveControl": True, "dataplane": "UNKNOWN"},
]

def decide_expected_deny(record):
    if record["client"] == "CONNECTED":
        return "FAIL_FORBIDDEN_FLOW_CONNECTED"
    if record["targetHealthy"] is not True:
        return "INCONCLUSIVE_TARGET_UNHEALTHY"
    if record["positiveControl"] is not True:
        return "INCONCLUSIVE_NO_POSITIVE_CONTROL"
    if (record["dataplane"] == "POLICY_DROP"
            and record["client"] in {"TIMEOUT", "UNREACHABLE"}):
        return "PASS_DENY_WITH_DATAPLANE_EVIDENCE"
    return "INCONCLUSIVE_CAUSE_UNKNOWN"

result = {sample["id"]: decide_expected_deny(sample)
          for sample in samples}
assert result["a"] == "PASS_DENY_WITH_DATAPLANE_EVIDENCE"
assert result["b"] == "INCONCLUSIVE_TARGET_UNHEALTHY"
assert result["c"] == "INCONCLUSIVE_NO_POSITIVE_CONTROL"
assert result["d"] == "FAIL_FORBIDDEN_FLOW_CONNECTED"
assert result["e"] == "INCONCLUSIVE_CAUSE_UNKNOWN"
print("LAB_E_PASS_NEGATIVE_TEST_CLASSIFICATION", result)
~~~

### 35.2. Why Does This Matter?

TCP `ECONNREFUSED` can mean the listener never started; `NXDOMAIN` is a DNS failure before TCP policy runs; `TIMEOUT` can come from routing or another firewall. Proving NetworkPolicy specifically requires a **healthy target/allowed control** plus a dataplane verdict with rule/policy identity where available.

### 35.3. Limitations

`dataplane=POLICY_DROP` in the fixture is **synthetic data**, not a real CNI event. In practice, verify trusted log sources, policy versions, source/destination Pod UIDs, flow timestamps, and sampling. Even a drop log confirms only that specific case/path.

## 36. Lab F — Verifying IPv4, IPv6, Protocol, and Service-Path Coverage

### 36.1. Objective

A report reading "1/1 tests PASS" can hide missing IPv6, UDP, or direct Pod IP checks. This lab validates **matrix coverage** rather than outcomes alone; all test records are fixtures.

~~~python
required = {
    ("ipv4", "TCP", "direct-pod"),
    ("ipv4", "TCP", "service"),
    ("ipv4", "UDP", "direct-pod"),
    ("ipv6", "TCP", "direct-pod"),
    ("ipv6", "TCP", "service"),
    ("ipv6", "UDP", "direct-pod"),
}
observed = {
    ("ipv4", "TCP", "direct-pod"): "PASS",
    ("ipv4", "TCP", "service"): "PASS",
    ("ipv4", "UDP", "direct-pod"): "PASS",
}

missing = sorted(required - set(observed))
assert len(missing) == 3
assert all(family == "ipv6" for family, _, _ in missing)

def coverage_gate(mandatory, results):
    if mandatory - set(results):
        return "INCOMPLETE_COVERAGE"
    if any(results[k] != "PASS" for k in mandatory):
        return "HAS_FAILED_OR_INCONCLUSIVE_TEST"
    return "PASS_MATRIX_COVERAGE_FIXTURE"

assert coverage_gate(required, observed) == "INCOMPLETE_COVERAGE"
completed = {key: "PASS" for key in required}
assert coverage_gate(required, completed) == "PASS_MATRIX_COVERAGE_FIXTURE"
print("LAB_F_PASS_COVERAGE_DETECTION", missing)
~~~

### 36.2. Interpretation

If the lab cluster is verified to **lack IPv6**, do not demand IPv6 traffic tests; mark `NOT_APPLICABLE` with cluster capability evidence and remove the family from the mandatory matrix via an **approved policy change** rather than silently dropping it to pretty up reports. Testing Service IP without testing all backends must also be noted as a coverage limitation.

### 36.3. Limitations

`"PASS"` in the fixture is synthetic; the code does not verify any real packet was blocked. In production, coverage must also include namespace trust zones, port ranges, named ports, source/destination identities, node pools, and existing connection classes.

## 37. Lab G — NEW vs. ESTABLISHED Flows and False Containment PASS

### 37.1. Objective

Recognize that denying new TCP connections does not prove established sessions stopped transferring data. Uses **synthetic** traffic records without opening sockets or mutating real network policies.

~~~python
flow_records = [
    {
        "id": "old-c2-session",
        "destination": "unapproved-lab-egress",
        "startedBeforePolicy": True,
        "bytesAfterPolicy": 4096,
        "newConnectionVerdict": None,
    },
    {
        "id": "new-c2-attempt",
        "destination": "unapproved-lab-egress",
        "startedBeforePolicy": False,
        "bytesAfterPolicy": 0,
        "newConnectionVerdict": "DENY",
    },
    {
        "id": "allowed-monitoring",
        "destination": "approved-monitor",
        "startedBeforePolicy": False,
        "bytesAfterPolicy": 128,
        "newConnectionVerdict": "ALLOW",
    },
]

def incident_containment_findings(flows):
    findings = []
    for f in flows:
        if f["destination"] != "unapproved-lab-egress":
            continue
        if f["startedBeforePolicy"] and f["bytesAfterPolicy"] > 0:
            findings.append("ESTABLISHED_FLOW_STILL_TRANSFERRING")
        if (not f["startedBeforePolicy"]
                and f["newConnectionVerdict"] != "DENY"):
            findings.append("NEW_FORBIDDEN_FLOW_NOT_DENIED")
    return findings

assert incident_containment_findings(flow_records) == [
    "ESTABLISHED_FLOW_STILL_TRANSFERRING"
]

remediated_fixture = [
    {**f, "bytesAfterPolicy": 0}
    if f["id"] == "old-c2-session" else f
    for f in flow_records
]
assert incident_containment_findings(remediated_fixture) == []
print("LAB_G_PASS_SESSION_STATE_AWARENESS")
~~~

### 37.2. Limitations

`bytesAfterPolicy=0` could merely mean the session went idle or the sensor missed it—it **does not prove the connection was severed**. Data-plane connection-state enforcement requires separate verification with approved test traffic and CNI/conntrack/gateway observations. Never use real C2 hosts or send synthetic exfiltration payloads to the Internet.

### 37.3. Question

An already-established gRPC stream sends a new message over the same TCP socket; does a test opening only a new TCP SYN evaluate that path? **No.** Test old and new connection classes per threat model and platform capabilities.

## 38. Lab H — Indirect Paths via Services and Proxies

### 38.1. Objective

A firewall blocks direct `frontend → database`, yet frontend can call an allowed proxy that in turn calls the DB. This lab models directed reachability to encourage checking **attack paths**, without mistaking graph output for packet connectivity proof.

~~~python
from collections import deque

flows = {
    "frontend": {"api-proxy"},
    "api-proxy": {"payment-db", "allowed-metrics"},
    "payment-db": set(),
    "allowed-metrics": set(),
    "unrelated-tenant": set(),
}

def reachable(graph, origin):
    seen = {origin}
    pending = deque([origin])
    while pending:
        node = pending.popleft()
        for destination in graph.get(node, set()):
            if destination not in seen:
                seen.add(destination)
                pending.append(destination)
    return seen - {origin}

assert "payment-db" in reachable(flows, "frontend")
assert "payment-db" not in flows["frontend"]  # no direct edge

# Policy design change: proxy no longer has DB access (fixture only).
restricted = {name: set(peers) for name, peers in flows.items()}
restricted["api-proxy"].discard("payment-db")
assert "payment-db" not in reachable(restricted, "frontend")
assert "allowed-metrics" in reachable(restricted, "frontend")
print("LAB_H_PASS_INDIRECT_GRAPH_PATH")
~~~

### 38.2. Crucial Distinctions

The graph captures network edges only. A proxy might enforce app auth and refuse unauthorized requests, so network reachability **does not equal an authorization vulnerability**. Conversely, an API holding a shared backend token could still abuse it absent other workload controls. During IR, verify request identities, L7 authorization, backend logs, and policies.

### 38.3. Exercise

If an egress gateway can relay to the DB, the graph must include an edge through that gateway. A direct `frontend → DB` test returning DENY still misses indirect paths; update the matrix and distinguish **legitimate vs. unauthorized forwarding**.

## 39. Lab I — Checklist YAML Review: Which Policy Actually Selects the Pod?

### 39.1. Objective

Read two sample policies to determine **selection scope**, isolation direction, and allow-union risks. Do not apply, connect to a cluster, or parse unknown files. Everything below is a **paper fixture**.

### 39.2. Input: Synthetic Pods in `netval-app`

| Pod | Namespace | Labels | Role |
|---|---|---|---|
| `web-1` | `netval-app` | `app=web`, `tier=frontend` | Client |
| `api-1` | `netval-app` | `app=api`, `tier=service` | Target |
| `api-2` | `netval-app` | `app=api`, `tier=service` | Target |
| `db-1` | `netval-app` | `app=db`, `tier=data` | Database |
| `web-other` | `netval-other` | `app=web` | Other tenant |

**Policy P1 — intent to restrict API ingress:**

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: web
      ports:
        - port: 8080
          protocol: TCP
~~~

**Policy P2 — broad-allow risk:**

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-any-ingress-to-api
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - {}
~~~

### 39.3. Reference Answers

1. Both P1 and P2 select **`api-1` + `api-2`** (neither selects `db`, `web`, or other namespaces).
2. P1 permits ingress from **`web-1` in the same namespace** to TCP/8080; with no `namespaceSelector`, `web-other` in another namespace does not match P1.
3. P2's `ingress: - {}` is an allow rule matching **all sources and all ports/protocols per empty-rule semantics**; via rule union, it opens access even though P1 is narrow.
4. Both P1 and P2 list only `Ingress`, which does **not** isolate API egress.
5. Adding a new `ingress: []` policy for `api-1`/`api-2` **does not override P2**; P2 itself must be edited/governed.
6. If policies mismatch labels, behavior changes. If CNI does not enforce, packet behavior cannot be concluded from review alone.

### 39.4. Another Pitfall: Does This Allow the API to Call the DB?

P1 governs **API ingress**, not `API → DB` egress. For the API to call the DB in an egress/ingress-isolated cluster, rules must exist on both source API egress and DB ingress (when those directions are isolated). Never cite P1 as granting database access.

### 39.5. Submission Output

~~~text
Lab I status: PASS / FAIL / NOT_EXECUTED
Selected Pods P1/P2:
P1 allowed ingress:
P2 allowed ingress:
Effective union after both policies:
Expected DENY cases inadvertently opened:
Can NetworkPolicy deny-all override P2?:
Which directions are still not isolated?:
Data-plane verification: NOT_EXECUTED
~~~

## 40. Lab J — Reading Kubernetes Metadata in an Authorized Namespace

### 40.1. Conditions

Use only an **authorized kubeconfig on a test cluster** where namespace `netval-app` exists and you hold `get/list` permissions on the relevant resources. Without cluster/permissions, record `NOT_EXECUTED`; never request `cluster-admin` or run state-changing commands.

### 40.2. Checking Context and Plugin Ownership

~~~bash
# READ-ONLY on an authorized test cluster.
kubectl config current-context
kubectl version --client
kubectl -n netval-app get pods -o wide
kubectl -n netval-app get networkpolicies
kubectl -n netval-app get services
kubectl -n netval-app get endpointslices
~~~

There is no need to run `kubectl get nodes -o yaml` or dump unrelated cluster details. Kubernetes `NetworkPolicy` resources do not expose CNI-specific global rules; log the gap and contact the Platform owner rather than granting yourself cluster-wide read access.

### 40.3. Inspecting Labels and Selectors Within Scope

~~~bash
kubectl -n netval-app get pods --show-labels
kubectl -n netval-app get networkpolicy LAB_POLICY_NAME -o yaml

# Read Pod UID/ServiceAccount/node only for a lab-owned Pod:
kubectl -n netval-app get pod LAB_POD_NAME \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.spec.serviceAccountName}{"\n"}'

kubectl -n netval-app get events --sort-by=.lastTimestamp
~~~

`kubectl get networkpolicy -o yaml` does not mutate resources, yet can reveal internal namespaces/IPs/policy details; redact before sharing reports. Kubernetes Events are neither API audits nor CNI flow logs and will not capture packet drops.

### 40.4. When Labels Mismatch

If a policy selects `app=api` while the Pod has `app=api-v2`, report `SELECTOR_MISMATCH` and the reason. Never edit Pod labels to force a PASS: that mutates state and can cause other Services/NetworkPolicies to select the Pod unexpectedly. Route findings through change review.

### 40.5. Scoped Conclusion

~~~text
Cluster and namespace authorized: YES / NO
Pod UIDs and labels observed:
NetworkPolicies observed:
Policy selector matches expected Pods: YES / NO / UNKNOWN
Global/vendor-specific policies available: YES / NO / UNKNOWN
Dataplane CNI enforcement observed: NOT_VERIFIED_BY_READ_ONLY_API
Service healthy and flow verdicts: NOT_TESTED
Security findings and owner:
~~~

Reading metadata is control-plane evidence, **not confirmation that packets were dropped**. Live dataplane verification requires separately approved integration tests or trusted flow telemetry from the Network team.

## 41. Lab K — Server-Side Dry-Run of a NetworkPolicy

### 41.1. Objective

Validate API schema/admission on a sample NetworkPolicy **without persisting the object** or altering the dataplane. Run only on an approved test cluster and `netval-app` namespace. Platform must confirm webhooks properly support dry-run side effects; never run on production with unreviewed webhooks.

### 41.2. Reference Command

~~~bash
# REQUIRES authorized test context and namespace; not executed in lesson.
kubectl config current-context

# A server-side dry-run request: no persisted NetworkPolicy should be created.
kubectl -n netval-app create --dry-run=server -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-validate-deny-all
  namespace: netval-app
spec:
  podSelector:
    matchLabels:
      security.example.invalid/test: "true"
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
YAML
~~~

This command uses **here-document syntax for POSIX/Bash shells**, not verbatim PowerShell. On PowerShell, construct the manifest string in memory and pipe via stdin with appropriate syntax without creating files outside approved locations. Do not run if RBAC or webhooks lack dry-run support.

### 41.3. Interpreting Output

| Response | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| API returns dry-run success | Manifest accepted by API/admission | CNI blocked traffic |
| `Forbidden` from RBAC | Principal lacks permission for request | Policy is right/wrong on dataplane |
| Validation error | Schema/missing fields or policy rejection | Whether traffic flows or not |
| Webhook dry-run refused | Webhook compatibility or config issue | CNI plugin lacks support |
| Timeout | API/webhook/connectivity path failure | All flows will be blocked |

`--dry-run=server` creates no test Pods, persists no policies, and does not prove selectors match target Pods. If a webhook triggers unexpected side effects, **do not** run this test; Platform must inspect and approve first.

### 41.4. Non-Mutating Post-Check

To verify no resource was persisted by dry-run, check `kubectl -n netval-app get networkpolicy lab-validate-deny-all` in the lab cluster. If it already existed beforehand, post-checking does not prove dry-run created it; compare UIDs/timestamps if authorized. Never delete objects potentially owned by someone else to "clean up."

### 41.5. Result Form

~~~text
Lab K status: PASS / FAIL / NOT_EXECUTED
Authorized context/namespace:
API server and webhook dry-run compatibility:
Manifest validation result:
Resource persisted: NO (as per dry-run semantics)
Dataplane programmed: NOT_TESTED
Actual DENY/ALLOW traffic: NOT_VERIFIED
Limitations and next approved integration step:
~~~

## 42. Lab L — Tabletop: Team Reports "DENY PASS," Yet Data Still Flows

### 42.1. Scenario

~~~text
CASE-SEG-TRAINING-042
09:00 DevSecOps creates default-deny policy in namespace payments.
09:02 API server accepts NetworkPolicy, CI YAML lint PASSes.
09:04 CNI flow logs not yet checked.
09:05 Pod app=web successfully opens TCP/5432 to payment-db.
09:07 Investigator spots an older allow-any-egress policy selecting app=web.
09:08 The Pod's ServiceAccount holds permissions to a shared backend.
09:10 Security finds IPv6 paths lack test cases.
09:12 Operator suggests deleting all NetworkPolicies to "start fresh."
09:13 Product owner wants uptime preserved and asks for blast radius.
09:15 IR team must issue a decision and safe test plan.
~~~

This is a **paper-only synthetic exercise** requiring no database connections or live NetworkPolicy edits.

### 42.2. Roles in the Drill

| Role | Responsibility |
|---|---|
| Security validation lead | Compares flow matrix, outcomes, and evidence gaps |
| Platform/CNI engineer | Analyzes allow union, selectors, plugin capabilities, and flow verdicts |
| Application owner | Identifies legitimate DB flows, service dependencies, and SLOs |
| SOC/IR investigator | Correlates traffic, Pod UIDs, identities, token exposure, and timeline |
| Change approver | Confirms where to fix policies, risks, rollback, and approvals |
| Auditor | Records accurate `PASS`/`FAIL`/`INCONCLUSIVE` and evidence references |

### 42.3. Reference Answers

1. **FAILED SEGMENTATION** for `web → payment-db TCP/5432` given live connection evidence contradicting the matrix; never mark PASS simply because the API accepted the policy.
2. Standard `default-deny` NetworkPolicy does not override `allow-any-egress`. Also inspect target DB ingress policies and CNI/global rules.
3. Collect flow logs, policy IDs, and UIDs, and test legitimate positive controls; **never** run live probes against production DBs without approval.
4. Check IPv6, existing connections, proxies, service meshes, NodeLocal paths, and policy labels/RBAC.
5. Assess app/SLO impact before narrowing `allow-any`; if active exfiltration risk exists, immediate IR containment at CNI/gateway may be needed per runbook.
6. NetworkPolicy does not revoke ServiceAccount/backend tokens; audit data/identity permissions separately.
7. Deleting all NetworkPolicies can leave Pods **unisolated on ingress/egress**, opening far more dangerous paths and creating drift—never do a blind reset.
8. Post-remediation, re-run negative + positive matrices with dataplane evidence and preserve incident/change records.

### 42.4. Team Report

~~~text
Incident/case and expected denied edge:
Pod UID/source labels/namespace and destination identity:
Evidence of unexpected successful connection:
All matching NetworkPolicies and CNI/global controls:
Union/selector/namespace/port analysis:
IPv4/IPv6 and established session coverage:
Identity/data authorization concerns:
Containment/remediation owner and approval:
Positive control and negative control plan:
Dataplane-verdict instrumentation:
Service dependencies and SLO rollback threshold:
Decision: FAIL / HOLD / INCONCLUSIVE:
Follow-up retest, evidence and unresolved paths:
~~~

### 42.5. Conditional Extension: Integration Rehearsal

In a **separately owned/approved disposable Kubernetes cluster**, teams can deploy exactly two test client Pods (allowed and denied), one test TCP listener, and corresponding NetworkPolicies, bounding tests to test Service/Pod IPs, a handful of short bidirectional connections, and flow telemetry. **Do not run those commands in this lesson**, and never use real Redis/DBs/Internet endpoints or privileged Pods. After each policy change, test both allowed and denied paths (plus existing connections if in scope), clean up only lab resources, and retain evidence. Only live rehearsal provides `DATAPLANE_TESTED`; tabletop remains `NOT_EXECUTED` for live traffic.

## 43. End-to-End Network Segmentation Validation Checklist

### A. Scope and Authority

- [ ] Owners identified for cluster, namespace, CNI, policy repo, and security matrix.
- [ ] Tests target authorized endpoints only; no scanning production or other tenants.
- [ ] Active tests, passive analysis, static linting, and API dry-run clearly distinguished.
- [ ] Approvals obtained for all NetworkPolicy/Service/Pod edits, especially default-deny.
- [ ] SLO/rollback criteria and quarantine plan defined if integration tests carry risk.
- [ ] No privileged Pods, Docker sockets, host networking, or `NET_ADMIN` required for labs.
- [ ] Customer details, credentials, and traffic payloads redacted.
- [ ] Cluster context and namespace verified prior to any command.
- [ ] No silent proxy/Internet access opened to create out-of-scope test endpoints.

### B. Trust Zone and Traffic Matrix

- [ ] Every case specifies exact source namespace/Pod identity, destination, port, protocol, and direction.
- [ ] Includes both expected ALLOW and expected DENY, with at least one positive control on the same target/port.
- [ ] Distinguishes Service IP, direct Pod IP, ingress gateway, and external routes.
- [ ] Records latency/timeout/retry budget, `NEW`/`ESTABLISHED` flow kind, and timeframe.
- [ ] Records Pod UID/image/labels, node, and expected environment/trust zone.
- [ ] Covers cross-namespace/cross-tenant lateral movement where relevant.
- [ ] Covers unapproved egress, proxies, DNS, service meshes, and alternate paths per threat model.
- [ ] Covers IPv4/IPv6/UDP/TCP and relevant ports, or marks `NOT_APPLICABLE` with evidence.
- [ ] Never uses real data in DB/queue/stateful systems as targets.
- [ ] "No connection" from DNS/downed service is never counted as verified policy deny.

### C. Kubernetes NetworkPolicy

- [ ] CNI supports and enforces NetworkPolicy for the running version.
- [ ] `policyTypes: [Ingress]` not confused with Egress isolation.
- [ ] `spec.podSelector` understood as scoped to the policy's namespace.
- [ ] Evaluates **all matching policies** in the same direction, not only the newest policy.
- [ ] Understands union of allow rules; standard NetworkPolicy has no deny precedence.
- [ ] Verifies `namespaceSelector`+`podSelector` in one peer = AND, separate peers = OR.
- [ ] Standalone `podSelector` peers remembered as same-namespace scoped.
- [ ] Reviews `ipBlock`, `except`, named ports, TCP/UDP/SCTP support, and Service NAT behavior.
- [ ] App principals cannot arbitrarily edit labels to evade quarantine selectors.
- [ ] Inventories CNI-specific/global policies or logs a gap if lacking read access.
- [ ] Default-deny YAML never applied to `kube-system` or production in labs.
- [ ] Tests do not infer priority from policy names containing `deny`.

### D. Path Coverage

- [ ] Service VIP → backend routing and direct Pod-IP connectivity reconciled.
- [ ] Multiple endpoints/nodes/architectures covered or explicitly sampled.
- [ ] IPv4/IPv6 dual-stack or disabled capability documented.
- [ ] Kubelet/node/`hostNetwork`/NodeLocal DNSCache exceptions assessed.
- [ ] Multus/secondary interfaces checked separately if used.
- [ ] NodePort/LB/Ingress/Gateway/firewall/egress gateway rule planes mapped.
- [ ] Proxy and service mesh L7 rules tested separately from NetworkPolicy L4.
- [ ] DNS resolution and actual TCP/UDP connectivity tested independently.
- [ ] Existing sessions/conntrack tested when incident requirements demand it.
- [ ] Known untested bypass paths enumerated rather than claiming global `PASS`.

### E. Test Methodology

- [ ] Healthy test endpoints and positive controls verified before/after negative tests.
- [ ] Expected/observed verdicts and timestamps include source/destination identities.
- [ ] Probe tools use short timeouts and low rates—no port scans or floods.
- [ ] Error tables separate refused, timeout, DNS failure, and TLS/auth errors.
- [ ] When CNI flow logs show drops/allows, rule/policy ID and source/tool version are recorded.
- [ ] API server validation and client/server dry-runs never mistaken for dataplane tests.
- [ ] Missing telemetry or unhealthy targets marked `INCONCLUSIVE`, never `PASS`.
- [ ] Clean apps / critical flows verified ALLOW to avoid collateral outages.
- [ ] Evidence preserves UTC timestamps, collector, hashes/retention, and redaction.
- [ ] Regression matrix lives in source control with expectations independent of live policy.

### F. Operations and Maintenance

- [ ] Re-tests triggered after Pod/namespace label, Service selector, or NetworkPolicy changes.
- [ ] Re-tests triggered after Kubernetes/CNI/kernel/service mesh upgrades or enabling dual-stack.
- [ ] Alerts exist for allow-all policies, unauthorized policy edits, and policy drift.
- [ ] Risk acceptances for exceptions specify source/destination/protocol/expiry.
- [ ] On FAIL, owner/ticket/root cause assigned, fixed, and re-tested per case.
- [ ] Policy rollbacks re-verify both allowed and denied flows, not just error drops.
- [ ] Never delete all NetworkPolicies to "reset" without risk analysis.
- [ ] Results shared appropriately with Security, Platform, SRE, SOC, and app owners.
- [ ] Never mark `production verified` without authorized live evidence.

### G. Lab Cleanup and Audit

- [ ] Python labs leave zero output files outside approved paths.
- [ ] Review/dry-run labs neither create nor delete Kubernetes resources.
- [ ] Never delete someone else's resources to clean up.
- [ ] On approved disposable integration labs, clean up strictly by owner/UID/labels.
- [ ] Evidence retention, exceptions, and conclusions stored with proper access control.
- [ ] All `NOT_EXECUTED` and `INCONCLUSIVE` results reported honestly.

## 44. Thirty Diagnostic Scenarios and Right Decisions

### Scenario 1 — API Accepts NetworkPolicy, Egress Still Flows

`kubectl apply` succeeds yet the Pod still reaches an external proxy. **Action:** the API object proves control-plane acceptance only; inspect CNI, matching policies, allow union, and data-plane verdicts. Never report segmentation PASS from YAML alone.

### Scenario 2 — "Deny All" Fails to Override Allow-All

NetworkPolicy A sets `egress: []` while Policy B permits all egress for the same Pod. **Action:** standard NetworkPolicy is additive; narrow allow rules per least privilege or use verified vendor explicit denies. Policy A has no "deny" precedence.

### Scenario 3 — Ingress Isolated, C2 Egress Still Active

The policy lists only `policyTypes: [Ingress]`. **Action:** ingress and egress are independent; establish egress isolation and verify the real choke point. Never infer one direction protects the other.

### Scenario 4 — Pod Not Matched by Any Policy

Policy matches `app=payments`, while the new Pod has `app=payments-v2`. **Action:** selector mismatch; inventory labels, owning controllers, and admission governance—never edit production Pod labels in a lab.

### Scenario 5 — `namespaceSelector`/`podSelector` Written as Two Peers

Intent was frontend-web, yet YAML ORs any frontend namespace with local web Pods. **Action:** place both selectors inside **one peer** for AND, audit labels/namespace scope, and test with Pods from other trust zones.

### Scenario 6 — CNI Does Not Enforce NetworkPolicy

The API stores policies while packets still cross the overlay freely. **Action:** confirm CNI product/version/features, read provider docs, and probe a controlled endpoint rather than tweaking YAML blindly.

### Scenario 7 — Client Receives TCP Connection Refused

An operator reports DENY PASS, yet the test listener was stopped. **Action:** require positive control and target health; classify `INCONCLUSIVE_TARGET_UNHEALTHY`, never treating `ECONNREFUSED` as a firewall drop.

### Scenario 8 — DNS Returns `NXDOMAIN`

`curl` fails to resolve the Service and is marked network denied. **Action:** separate DNS resolution from TCP/IP checks; use an approved test endpoint with valid name/IP and inspect DNS logs plus flow verdicts.

### Scenario 9 — TLS Returns HTTP 403

Client reaches the API, lacks a JWT, and gets 403. **Action:** L4 connectivity succeeded; L7 authorization denied it—never cite 403 as proof of L3/L4 NetworkPolicy DENY.

### Scenario 10 — Service IP Succeeds While One Backend Fails

Service has 3 replicas, yet only Node A was tested. **Action:** inspect `EndpointSlices` and per-backend/Pod/node coverage; never assume all backends share identical policy behavior.

### Scenario 11 — Pod IP Blocked Yet `NodePort` Works

Ingress traverses a different path/NAT/firewall. **Action:** check `NodePort`/LB `externalTrafficPolicy`, source identity in CNI verdicts, and routes; never assume one IP test covers all ingress paths.

### Scenario 12 — IPv6 Bypass

Dual-stack cluster, matrix tested IPv4 only. **Action:** add IPv6 test cases in an authorized lab, checking `ipBlock`/routers/egress families; never mark IPv6 `NOT_APPLICABLE` without confirming it is disabled.

### Scenario 13 — UDP/53 Flows When TCP/53 Is Blocked

Policy/test mentions "DNS port 53" without specifying protocol. **Action:** separate UDP and TCP cases; inspect NodeLocal DNS/proxy/DoH routes and expected flows.

### Scenario 14 — Existing TCP Stream Keeps Transmitting

After creating the policy, new TCP connections fail, yet an established session still sends bytes. **Action:** check conntrack/dataplane state and IR policy; never test only a new SYN and declare exfiltration halted.

### Scenario 15 — Sidecar Mesh Policy Bypassed

mTLS over service name is rejected, yet direct Pod IP on a non-intercepted port connects. **Action:** distinguish L7 mesh controls from CNI L3/L4; review listener/sidecar injection, app auth, and segmentation on the right plane.

### Scenario 16 — NodeLocal DNS Traffic Violates Expectations

Policy allows only `k8s-app=kube-dns` Pods, yet the cluster runs NodeLocal DNSCache. **Action:** inventory resolver IPs/`hostNetwork` paths and CNI node exceptions rather than assuming CoreDNS Pod labels cover all DNS.

### Scenario 17 — `hostNetwork` Workloads Bypass Assumptions

A `hostNetwork: true` node agent is not constrained by Pod policies like normal Pods. **Action:** verify host firewalls/network fabric/CNI behavior by version; never cite standard Pod NetworkPolicy as host isolation proof.

### Scenario 18 — Secondary Interface Untested

Pod has a Multus secondary attachment. **Action:** audit network attachment policies and authorized interface traffic; primary CNI results do not cover all network paths.

### Scenario 19 — Cilium/Calico Policy Copied Incorrectly

Vendor A's CRD receives Vendor B's precedence assumptions. **Action:** use exact `apiVersion`/`kind` and versioned semantics of the deployed CNI; never assume a generic template dictates DENY priority.

### Scenario 20 — `0.0.0.0/0` CIDR in Allow Rule

Egress policy allows all IPv4 TCP/443 "to fix Internet issues." **Action:** this widens attack surface; review destination identity/gateway/FQDN controls and policy union, never leaving timeless allow-alls.

### Scenario 21 — Legitimate Proxy Relays Unauthorized Traffic

Frontend cannot reach DB directly, yet an allowed proxy called by frontend reaches DB. **Action:** model two-hop graphs, proxy authorization, and identity; never equate direct-edge DENY with complete segmentation.

### Scenario 22 — New Policy Breaks DB Quorum

A broad deny blocks replication/gossip across StatefulSet Pods. **Action:** add positive controls for data/replication flows, preflight dependency matrices, and change approvals/rollbacks; avoid live trial-and-error in production.

### Scenario 23 — Target Pod Recreated

Pod UID/IP changed after restart, and a script marks PASS because the old IP timed out. **Action:** re-resolve current target UID/`EndpointSlice` and verify positive control against the live instance.

### Scenario 24 — False FAIL Because Probe Tool Lacked Listener

`nc` opened the wrong protocol or the server was not listening yet. **Action:** standardize fixtures and health checks, record tool image/version/port/protocol, and use bounded planned retries without altering expectations.

### Scenario 25 — Zero Flow Logs After Policy

Security claims "no exfil seen, therefore denied." **Action:** telemetry may suffer drops, sampling, or retention gaps; check collector health and multi-source evidence, reporting `INCONCLUSIVE` if paths remain unverified.

### Scenario 26 — Webhook Rejects Server Dry-Run

Admission webhook lacks dry-run `sideEffects` support or RBAC is missing. **Action:** that is an API validation gap, revealing nothing about CNI policy correctness. Never set `failurePolicy: Ignore` to "make tests pass."

### Scenario 27 — Docker Disconnects Only One NIC

A container remains attached to a backend network. **Action:** inspect all Docker networks/host paths and states rather than calling single-network disconnect full isolation; never run unauthorized state changes.

### Scenario 28 — Policy Drift After CNI Upgrade

The golden matrix passed pre-upgrade yet new traffic behaves anomalously. **Action:** re-run regression tests post-upgrade against exact plugin/kernel versions, reconcile policy/eBPF dataplane, and follow the Platform rollback runbook.

### Scenario 29 — Developer Edits Pod Labels to Evade Rules

App principal can patch labels while NetworkPolicy matches only `quarantine=true`. **Action:** protect labels via authorization/admission, layer network boundaries, and alert on unauthorized label edits.

### Scenario 30 — Lifting Quarantine Once Alerts Stop

SOC sees zero new alerts and removes rules before verifying root cause/credentials. **Action:** require IR exit criteria, verified remediation, positive+negative flow retests, identity revocation/rotation, SLO checks, and incident approval.

### Quick Self-Check Questions

1. Does `kubectl get networkpolicy` prove packets are dropped? **No.**
2. Does an `egress: []` policy override a matching allow-all? **No.**
3. Does selecting an ingress-isolated Pod automatically isolate egress? **No.**
4. Is a single peer item with `namespaceSelector` and `podSelector` ANDed? **Yes.**
5. Are two separate peer list items ORed? **Yes.**
6. Is a standalone `podSelector` peer cross-namespace? **No; same namespace as policy.**
7. Does a Kubernetes Namespace segment the network by itself? **No.**
8. Does a DNS error prove an L4 DENY? **No.**
9. Is TCP `ECONNREFUSED` definitely a network firewall drop? **No.**
10. Is HTTP 403 evidence of an L4 deny? **No.**
11. If the CNI lacks NetworkPolicy support, will API policies block traffic? **Must not be assumed.**
12. Does one Service IP probe cover all backends? **No.**
13. Does an IPv4 test represent IPv6? **No.**
14. Can an established TCP session survive a policy change? **Yes, depending on dataplane.**
15. Does standard NetworkPolicy have `action: Deny` priority? **No.**
16. Can CNI-specific global policies live outside `networking.k8s.io/v1`? **Yes.**
17. Does NetworkPolicy revoke leaked credentials? **No.**
18. Does dry-run program the CNI dataplane? **No.**
19. Does a positive control help distinguish a downed server from a policy drop? **Yes.**
20. Should insufficient evidence yield `INCONCLUSIVE`? **Yes.**

## 45. Assessment Rubric and Validation Report Template

### 45.1. Competency Rubric

| Competency | Academic PASS When | FAIL or Unsatisfactory When |
|---|---|---|
| Scope/authorization | Tests stay within approved endpoints and clusters | Scans unauthorized IPs/tenants |
| Threat model | Covers east–west, exfil, DNS/proxy/host paths | Claims only "firewall is on" |
| Golden flow matrix | Every case lists source/dest/port/protocol/expected | Lacks exact targets/controls |
| Positive controls | Allowed source → healthy target verified | Negative test relies solely on timeout |
| Static/API/dataplane | Distinguishes all three layers | Treats `kubectl apply` as packet drop |
| NetworkPolicy isolation | Understands separate ingress/egress `policyTypes` | Assumes ingress blocks egress |
| Additive allow | Evaluates unions and pre-existing allows | Believes "deny all" overrides matching allow-all |
| Peer selection | Correct AND/OR, same-namespace `podSelector` | Accidentally selects all tenants |
| Selector governance | Recognizes label/RBAC mutation risk | Trusts self-asserted app labels |
| CNI enforcement | Checks plugin version/features and rule planes | Equates resource existence with enforcement |
| `ipBlock`/NAT/Service | Understands ClusterIP, backend/Pod IP differences | Probes one VIP and certifies the system |
| IPv4/IPv6 | Tests each family or documents evidenced N/A | Skips IPv6 without recording a gap |
| Protocols/ports | Separates TCP/UDP/SCTP/named ports | Tests TCP only when intent includes UDP |
| DNS | Separates DNS resolution from L4 connectivity | Calls `NXDOMAIN` a packet deny |
| Service mesh | Separates L3/L4 from L7 authorization | Calls HTTP 403 a NetworkPolicy |
| Node/`hostNetwork` | Understands host traffic exceptions | Cites Pod policy to prove host isolation |
| Secondary networks | Inventories Multus/multi-NIC when present | Assumes a single interface |
| Established flows | Tests post-change state when required | Probes new SYN only and declares exfil halted |
| Data-plane verdict | Includes policy ID/timestamp/source identity | Records only `curl failed` |
| Telemetry health | Documents sampling/retention/drop gaps | Zero logs = zero traffic |
| Docker networking | Understands bridges/attachments/`docker inspect` scope | Claims disconnecting one net = full isolation |
| Labs A/B | Flow matrix + allow-union assertions accurate | Calls Python fixtures live network tests |
| Labs C/D | AND/OR + two-sided policy models accurate | Forgets namespace scoping |
| Labs E/F | Error classification + IPv6/UDP coverage accurate | Counts timeouts unconditionally as PASS |
| Labs G/H | Established traffic + indirect graph accurate | Overlooks proxies/long-lived sessions |
| Lab I | Reviews P1/P2 and allow-all risk accurately | Misses `ingress: - {}` widening access |
| Lab J | Reads authorized metadata only | Prints Secrets or runs privileged debug |
| Lab K | Treats dry-run as validation, not dataplane | Reports server accepted = isolation verified |
| Lab L | Investigates matrix, CNI, identity, availability | Deletes all policies "to clean up" |
| Regression | Triggers defined after CNI/policy/label edits | Assumes one PASS lasts forever |
| Reporting | Uses `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_EXECUTED` | Hides missing evidence inside `PASS` |

### 45.2. Learner Report Template

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: security-validation-006
Topic: Testing Network Segmentation and Traffic-Blocking Policies
Lab mode: in-memory Python fixtures / authorized read-only observation
No live production network/K8s/Docker changes: YES

Scope and ownership:
  cluster/context and namespace (if authorized):
  Kubernetes version:
  CNI provider/version and network policy support:
  test window and time source:
  approved flow matrix revision:
  source/dest trust zones:
  testing authority/change record:

Baseline policy review:
  NetworkPolicies that select source egress:
  NetworkPolicies that select destination ingress:
  CNI-specific/global policy types:
  selector labels/namespace roles:
  effective allowed rule union:
  DNS/proxy/Service/NodePort/hostNetwork/IPv6 paths:
  expected allowed and denied cases:
  positive control endpoint and listener status:

Lab outcomes:
  A flow matrix classification: PASS / FAIL / NOT_EXECUTED
  B additive allow union: PASS / FAIL / NOT_EXECUTED
  C selector AND/OR semantics: PASS / FAIL / NOT_EXECUTED
  D two-sided policy logic: PASS / FAIL / NOT_EXECUTED
  E client errors and deny reasoning: PASS / FAIL / NOT_EXECUTED
  F IPv4/IPv6/protocol coverage: PASS / FAIL / NOT_EXECUTED
  G established connection states: PASS / FAIL / NOT_EXECUTED
  H indirect/proxy attack path model: PASS / FAIL / NOT_EXECUTED
  I YAML policy review: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only metadata: PASS / FAIL / NOT_EXECUTED
  K Kubernetes server dry-run: PASS / FAIL / NOT_EXECUTED
  L incident tabletop: PASS / FAIL / NOT_EXECUTED

Actual dataplane validation (only if authorized and executed):
  source Pod UID/labels/IP/family:
  destination test Pod UID/Service/backend:
  port/protocol and new or established flow:
  expected: ALLOW / DENY
  client observed: CONNECTED / REFUSED / TIMEOUT / OTHER
  positive control: PASS / FAIL / NOT_EXECUTED
  CNI/firewall verdict/policy ID:
  evidence timestamp and telemetry reliability:
  verdict: PASS / FAIL / INCONCLUSIVE / NOT_EXECUTED
  blind spots (proxy, IPv6, hostNetwork, sessions):
  impact to legitimate Services:

Decision:
  config review: PASS / FAIL / NOT_VERIFIED
  data-plane enforcement: VERIFIED / PARTIAL / NOT_VERIFIED
  unexpected allow/deny edges:
  immediate containment required?:
  remediation/change owner:
  re-test scope and schedule:
  rollback criteria, approver and evidence retention:
~~~

### 45.3. Distinguishing Fixture PASS from Live PASS

Without a Kubernetes/Docker lab, learners can complete Python fixtures A–H, YAML review I, and tabletop L, marking J/K `NOT_EXECUTED`. Never fabricate CNI flow `DROP`, `CERTIFIED`, `PRODUCTION_VERIFIED`, or deployment outcomes without authorized real sources. Preserving the boundary between simulated results and live evidence is a **core passing criterion**.

### 45.4. Evidence Governance and Privacy

Flow logs can reveal internal IPs, user IDs, service identities, or queried domains. Record only fields needed for verification, apply redaction/retention per policy, store evidence with access controls, and never copy raw kubeconfigs/JWTs/secrets. If customer impact is possible, route reports per incident/privacy procedures before sharing.

### 45.5. Environment Cleanup

Python fixtures run in memory and create zero resources. Lab I reviews YAML templates, J runs `kubectl get`, K runs server dry-run, and L is tabletop. Never clean up with `kubectl delete --all`, `docker system prune`, or deleting others' policies. In approved disposable integration labs, delete only resources matching authorized owner/UID/labels while retaining audit evidence.

## 46. References, Standards, and Version Cross-Checking

Deployment-grade segmentation tests depend heavily on Kubernetes release, CNI vendor/kernel, deployment topology, proxies/meshes, NetworkPolicy features, and host/cloud controls. Before promoting commands or YAML templates to CI/production, verify against **official documentation for your exact running versions and environment**; links below are learning resources and do not imply your organization enables every feature mentioned.

### 46.1. Kubernetes Networking and Policy

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — isolation directions, additive allow semantics, selectors, `ipBlock`, implementation caveats.
2. [Kubernetes API — NetworkPolicy v1](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — definitions of `spec.podSelector`, `policyTypes`, `ingress`, `egress`, `ports`.
3. [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP/NodePort/LoadBalancer and service routing.
4. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — backend endpoint discovery and lifecycle.
5. [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — in-cluster name resolution.
6. [Kubernetes — IPv4/IPv6 dual-stack](https://kubernetes.io/docs/concepts/services-networking/dual-stack/) — cluster IP families and Service behavior.
7. [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — inbound HTTP routing; does not replace Pod egress controls.
8. [Gateway API](https://gateway-api.sigs.k8s.io/) — gateway/route semantics per controller.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod UID, readiness, and recreation.
10. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity does not replace network restrictions.
11. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions to edit Pods, namespace labels, and NetworkPolicies.
12. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit sources and event metadata.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — validating API objects against declared conditions.
14. [Kubernetes — Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — `dry-run` semantics, `sideEffects`, and failure modes.

### 46.2. Container Networking and CNI

15. [Container Network Interface (CNI) specification](https://github.com/containernetworking/cni) — contract between container runtimes and network plugins.
16. [Cilium Documentation](https://docs.cilium.io/) — Cilium policies, identity, observability, and deny-specific semantics when running Cilium.
17. [Hubble](https://docs.cilium.io/en/stable/observability/hubble/) — Cilium flow observability, verdicts, and per-release config.
18. [Calico Documentation](https://docs.tigera.io/calico/latest/network-policy/) — policy semantics/tiers when running Calico.
19. [Multus CNI](https://github.com/k8snetworkplumbingwg/multus-cni) — secondary network attachments and multi-network limits.
20. [Docker Engine Networking](https://docs.docker.com/engine/network/) — bridge/host/overlay networking, published ports.
21. [Docker — network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — inspecting network membership and properties.
22. [Docker — network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/) — impact of state-changing disconnects.

### 46.3. Security, Testing, and Threat Modeling

23. [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final) — test planning, assessment methods, and authorized scope.
24. [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — control families including boundary protection, access control, and monitoring.
25. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response as part of risk management.
26. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — govern/identify/protect/detect/respond/recover.
27. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — defense-in-depth for workloads, RBAC, and network policies.
28. [CISA Kubernetes Hardening Guidance](https://www.cisa.gov/resources-tools/resources/kubernetes-hardening-guidance) — baseline security controls per threat model.
29. [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) — reserved domain names like `.invalid` for documentation examples.
30. [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) and [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849) — IPv4/IPv6 documentation prefixes, **never for connectivity testing**.

### 46.4. Version Checklist When Applying Documentation in Practice

~~~text
Kubernetes server version and NetworkPolicy API:
Cluster CNI version/feature flags and enforcement mode:
Node kernel versions and eBPF/iptables/nftables backend:
Pod CIDR, Service CIDR, IPv4/IPv6, NAT/NodePort/LB behavior:
HostNetwork/NodeLocal DNS/secondary CNI support:
NetworkPolicy + vendor-specific global policy resource versions:
Service mesh/egress gateway policy and bypass paths:
Namespace and Pod labels, RBAC/admission protections:
Metrics/flow logging versions, retention and sampled rate:
Test endpoints/permissions/timeout budget:
Golden expected traffic matrix and approval:
Rollback and incident escalation contacts:
~~~

Never pick a tool simply for popularity: a Cilium cluster with global policies needs different checks than a Calico cluster, and a standalone Docker bridge host has no Kubernetes NetworkPolicy. Interpret official docs against the verified security topology.

## 47. Summary: Declare DENY Only With Proper Tests and Evidence

Network segmentation validation proves **approved communications work** and **harmful paths are blocked at the right choke points** within a defined scope. YAML policies that look right yet lack CNI enforcement, have wrong selectors, combine additively with broad allows, or overlook IPv6/secondary paths/old sessions still leak traffic. Conversely, a timeout is only a client symptom, not proof of the blocking root cause.

Ten takeaways to remember:

1. **Define intent first:** the test oracle must be an approved `ALLOW`/`DENY` matrix independent of live policies, specifying source, destination, protocol, port, direction, and identity.
2. **Kubernetes NetworkPolicy is additive allow:** an `ingress: []`/`egress: []` never overrides another matching allow; standard API has no explicit deny priority.
3. **CNI enforces; the API only stores:** `kubectl get`/server dry-run/API acceptance do not prove the dataplane drops packets.
4. **Right selectors define right scope:** `podSelector` targets Pods in the policy's namespace; `namespaceSelector`+`podSelector` in one peer is AND, while separate peers are OR.
5. **Check both directions and all paths:** source egress, target ingress, Pod IP, Service IP, Ingress/Gateway, proxies, service meshes, and CNI/global policies are separate planes.
6. **Never skip protocols or IP families:** TCP/UDP, named ports, IPv4/IPv6, NAT, NodeLocal DNSCache, `hostNetwork`, and secondary interfaces alter outcomes.
7. **Pair positive controls with negative tests:** servers must be healthy; DNS errors, connection refused, or HTTP 403 do not prove NetworkPolicy deny.
8. **Established connections and telemetry have limits:** conntrack, long-lived streams, and sampling/retention gaps mean "zero observed flows" is not absolute proof.
9. **Use safe labs and honest verdicts:** Python fixtures/YAML reviews prove logic and dry-runs prove validation; only approved dataplane tests prove live flows.
10. **Re-test continuously:** label edits, Pod churn, CNI/Kubernetes/mesh upgrades, firewall edits, or incidents alter paths; maintain matrices, evidence, rollbacks, and owners.

In **DEVSECOPS_CONTAINER_SECURITY**, container security across images/registries/SBOMs, Linux privileges, Pod policies, runtime monitoring, and incident response relies on real verification rather than trusting configs. The final question of this lesson is: **"Have we identified exact sources, destinations, and all relevant paths; proven forbidden flows are blocked at the exact enforcement point alongside healthy positive controls; verified legitimate flows still work; and documented that evidence and its limits for re-testing after changes?"**
