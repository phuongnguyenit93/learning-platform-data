# Creating an Egress Policy for a Workload

## 1. Lab Context and Objectives

**Egress** is traffic leaving **out of a workload** toward another workload, an internal service, a DNS resolver, the Internet, or management infrastructure. An application that only needs to call a Payment API does not need arbitrary permission to connect to every host on the network or any address on the Internet. An **egress policy** restricts the destinations, protocols, and ports a workload may reach; combined with identity, network segmentation, firewalls, VPN, IDS/IPS, and logging, it limits blast radius if a workload is misconfigured or compromised.

In the **Network Security Lab Project** chapter of the **SECURITY_NETWORK_SECURITY** module, this lab guides you through designing, deploying, and verifying an egress policy using **default deny + explicit allow**. The primary environment is **Kubernetes NetworkPolicy**, a clear way to practice dynamic workload isolation. The end of the lesson also shows how to map requirements to VMs, cloud security groups, egress firewalls, and proxies when hostname-based control is needed.

**Hypothetical scenario:** Pod **lab-client** is an order-processing workload permitted only to call **approved-api** on TCP/8080 and perform necessary DNS resolution. Another service, **unapproved-api**, runs in the same cluster yet **must not accept connections from lab-client**. Both services are simulated lab endpoints containing no real data.

After completing this lab, learners can:

1. Identify **permitted egress flows**, forbidden flows, and easily overlooked background services.
2. Create a NetworkPolicy selecting only the exact source Pod rather than accidentally blocking an entire namespace.
3. Configure **default deny egress**, then open only DNS and an approved API.
4. Explain **namespaceSelector + podSelector** semantics, TCP/UDP ports, and the additive behavior of multiple NetworkPolicies.
5. Execute **positive tests, negative tests, DNS checks, log inspection, and drift checks**.
6. Recognize NetworkPolicy limitations: CNI enforcement required, NodeLocal DNS nuances, standard API lacks FQDN matching, and L3/L4 does not replace application authorization.
7. Prepare a safe production rollout plan, rollback, acceptance evidence, and final report.

**Safety boundary:** deploy only on a lab cluster or namespace/assets authorized by the owner. Never apply default deny egress directly to a live production namespace without full dependency inventory and recovery plans.

## 2. What Does an Egress Policy Protect—and Not Protect?

| Capability | What Standard Egress NetworkPolicy Can Do | What It Cannot Solve Alone |
| --- | --- | --- |
| Restrict source Pod | Select Pods by labels inside the policy's namespace | Authenticate the end user calling the API |
| Restrict destination | Pod/namespace selectors, CIDR/IP blocks per CNI capability | Dynamic domain allowlists by FQDN in the standard NetworkPolicy API |
| Restrict protocol/port | TCP, UDP, SCTP, and ports if platform/CNI supports them | Authorization by HTTP method, URI, object, or data |
| Reduce lateral movement | Block undeclared connections from selected Pods | Prevent all lateral techniques if other paths remain open |
| Support auditing | Reconcile policies against CNI/flow telemetry | NetworkPolicy API does not standardize allow/deny logging itself |
| Defense-in-depth | Complements ingress policies, IAM, mTLS, DB roles, egress proxies | Fully replace perimeter firewalls, cloud IAM, WAF, or EDR |

**L3/L4 reachability differs from L7 authorization.** Allowing a Pod to connect on TCP/8080 to approved-api does not prove the Pod is authorized to read a specific order or modify a transaction. Approved-api still needs authentication, business authorization, input validation, and appropriate logging.

### 2.1. Egress Depends on the Observation Vantage Point

From lab-client, traffic to DNS or approved-api is **egress**. For approved-api, that same connection is **ingress**. In Kubernetes, policies selecting source/destination Pods are evaluated on their respective directions. When both ends are isolated by policy, **egress at source** and **ingress at destination** must both permit the flow.

Packet captures on nodes, VPC flow logs, service-mesh access logs, and edge firewalls can see different addresses/ports due to NAT, Service VIPs, proxies, or overlays. The design must record **exactly which path is being controlled**.

## 3. Lab Architecture and Access Matrix

~~~mermaid
flowchart LR
    subgraph LE["Namespace lab-egress"]
        C["Pod lab-client\nrole=restricted-client"]
        NP["Default-deny + allow-egress\nNetworkPolicy"]
    end
    subgraph LS["Namespace lab-services"]
        A["Pod approved-api\napp=approved-api\nTCP/8080"]
        B["Pod unapproved-api\napp=unapproved-api\nTCP/8080"]
    end
    subgraph SYS["Namespace kube-system"]
        DNS["Cluster DNS\nUDP/TCP 53"]
    end
    C -. "Policy selects source Pod" .-> NP
    C -->|"Allow TCP/8080"| A
    C -. "Denied by egress policy" .-> B
    C -->|"Allow UDP/TCP 53"| DNS
~~~

This is a **logical Pod diagram**, not a diagram of Service NAT, physical links, or CNI dataplane internals. The arrow to unapproved-api marks a **test flow to block**, not a successful connection.

### 3.1. Requirements Matrix Before Writing YAML

| Code | Source | Destination | Protocol/Port | Requirement | Reason |
| --- | --- | --- | --- | --- | --- |
| E01 | lab-client | Cluster DNS matching actual config | UDP/53, TCP/53 | **Allow** | Service name resolution |
| E02 | lab-client | approved-api in lab-services | TCP/8080 | **Allow** | Call approved API |
| E03 | lab-client | unapproved-api in lab-services | TCP/8080 | **Deny** | Not in approved dependency list |
| E04 | lab-client | Other Pods without allow rules | TCP/8080 and other ports | **Deny** | Least privilege by default |
| E05 | lab-client | Unapproved external destinations | TCP/443 or other protocols | **Deny** | No Internet need in lab |
| E06 | lab-client | approved-api on wrong port | TCP/9090 | **Deny** | Open only required port |

**Lab assumptions:** target Pods have no ingress policy blocking traffic and the CNI enforces Kubernetes NetworkPolicy. If other policies already select the same Pod, evaluate the **union of allow rules**, not a single YAML file in isolation.

### 3.2. Why Use Two Namespaces?

Two namespaces provide a practical context clearly separating **source** and **destination**. Selecting endpoints using **namespace label combined with Pod label** demonstrates tighter privilege scoping than allowing an entire namespace.

Namespaces are not absolute security boundaries by themselves: they may share nodes, cluster DNS, the control plane, and CNI implementation. This technique illustrates **workload-level network segmentation**, not complete multi-tenant isolation.

## 4. Prerequisites and Safety Preflight

Prepare a **test** Kubernetes cluster with rights to create namespaces, Pods, Services, and NetworkPolicies, plus a **kubectl** client pointed at the right context. The cluster must run a **CNI that enforces NetworkPolicy**. Not every cluster built with common lab tools includes an active NetworkPolicy engine; if the CNI lacks support, Kubernetes may accept the YAML while traffic **remains unfiltered**.

### 4.1. Verify the Exact Cluster Before Making Changes

~~~bash
# Read-only commands; create no resources.
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get namespaces
kubectl get networkpolicies --all-namespaces
~~~

If the context points to production or an unauthorized cluster, **stop**. Never switch contexts blindly without verifying. Confirm CNI capabilities via cluster inventory/documentation and validate with a **live negative test**, not merely because the API accepted a NetworkPolicy object.

### 4.2. Check Namespace Names and Permissions

The two lab namespaces are **lab-egress** and **lab-services**. Before creating them, verify they do not belong to other workloads:

~~~bash
kubectl get namespace lab-egress
kubectl get namespace lab-services
~~~

If either namespace exists with someone else's resources, **do not apply manifests or delete namespaces**. Use a dedicated lab cluster or rename consistently with approval, updating all labels and selectors accordingly.

### 4.3. Check DNS and CoreDNS Labels

The DNS allow example assumes DNS Pods carry **k8s-app=kube-dns** inside **kube-system**, common in many clusters. Verify **before applying policies**:

~~~bash
kubectl -n kube-system get pods -l k8s-app=kube-dns --show-labels
kubectl -n kube-system get services -o wide
~~~

If the cluster uses different labels, **NodeLocal DNSCache**, an external resolver, or a custom DNS mechanism, update the DNS allow YAML below to match **actual DNS targets and how the CNI handles Service IP traffic**. Never assume labels, IPs, or DNS service names are identical across clusters.

## 5. Creating the Simulated Workloads

Create a lab file named **lab-resources.yaml** from the snippet below. It creates only namespaces, one client Pod, two HTTP test Pods, and two Kubernetes Services **inside the lab namespaces**. It contains no credentials, tokens, Internet connections, or real data endpoints.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-egress
  labels:
    lab-purpose: egress-training
---
apiVersion: v1
kind: Namespace
metadata:
  name: lab-services
  labels:
    lab: egress-demo-services
    lab-purpose: egress-training
---
apiVersion: v1
kind: Pod
metadata:
  name: lab-client
  namespace: lab-egress
  labels:
    role: restricted-client
spec:
  containers:
    - name: shell
      image: busybox:1.36
      command: ["sh", "-c", "sleep 36000"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-api
  namespace: lab-services
  labels:
    app: approved-api
spec:
  containers:
    - name: web
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          mkdir -p /www
          echo APPROVED > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: approved-api
  namespace: lab-services
spec:
  selector:
    app: approved-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: unapproved-api
  namespace: lab-services
  labels:
    app: unapproved-api
spec:
  containers:
    - name: web
      image: busybox:1.36
      command: ["sh", "-c"]
      args:
        - |
          mkdir -p /www
          echo UNAPPROVED > /www/index.html
          exec httpd -f -p 8080 -h /www
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: unapproved-api
  namespace: lab-services
spec:
  selector:
    app: unapproved-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
~~~

**Environment note:** sample Pods use BusyBox and plaintext HTTP **solely to demonstrate connectivity in an isolated lab**. Production requires approved image digests, image scanning, non-root, read-only root filesystems where appropriate, TLS/mTLS, authentication, and Pod Security policies. If the cluster blocks the image or lacks the **httpd** applet, adjust the lab environment or use a cluster-approved HTTP test image; never relax production policies just to run an example.

### 5.1. Deploy and Check Readiness

~~~bash
kubectl apply -f lab-resources.yaml

kubectl -n lab-egress wait \
  --for=condition=Ready pod/lab-client --timeout=180s

kubectl -n lab-services wait \
  --for=condition=Ready \
  pod/approved-api pod/unapproved-api --timeout=180s

kubectl -n lab-egress get pods -o wide --show-labels
kubectl -n lab-services get pods,services -o wide --show-labels
~~~

Commands may need adjustments in GitOps-managed clusters or clusters with custom admission policies. If Pods are not Ready, troubleshoot image pulls, scheduling, container logs, and resource quotas before testing network policies.

## 6. Measuring Baseline Before Enabling Egress Deny

**Never apply policies before proving the lab works normally.** Before adding NetworkPolicies, verify DNS and both HTTP Services:

~~~bash
# Resolve service name via cluster DNS.
kubectl -n lab-egress exec lab-client -- \
  nslookup approved-api.lab-services.svc.cluster.local

# Both targets are reachable in the policy-free lab baseline.
kubectl -n lab-egress exec lab-client -- \
  wget -q -T 3 -O - \
  http://approved-api.lab-services.svc.cluster.local:8080/

kubectl -n lab-egress exec lab-client -- \
  wget -q -T 3 -O - \
  http://unapproved-api.lab-services.svc.cluster.local:8080/
~~~

**Expected when no relevant policies exist:** valid DNS output, followed by **APPROVED** and **UNAPPROVED**. If the cluster already enforces network policies, service mesh policies, or firewalls, baseline behavior may differ. **Do not proceed to default deny until any baseline failure is understood.**

Record UTC time, cluster context, CNI, Pod/namespace labels, and command outputs. These are **control observations** to distinguish new policy effects from pre-existing issues.

### 6.1. Confirm Services Actually Point to the Right Pods

~~~bash
kubectl -n lab-services get endpointslices \
  -l kubernetes.io/service-name=approved-api
kubectl -n lab-services get endpointslices \
  -l kubernetes.io/service-name=unapproved-api
~~~

When a Service lacks valid endpoints, connection failures do not prove NetworkPolicy blocked anything; fix selectors, readiness, and listeners first.

## 7. Step 1: Set Default Deny Egress

Create **egress-default-deny.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress-for-client
  namespace: lab-egress
spec:
  podSelector:
    matchLabels:
      role: restricted-client
  policyTypes:
    - Egress
  egress: []
~~~

### 7.1. Read Every Field Accurately

- **metadata.namespace:** the policy lives in **lab-egress** and can only select source Pods inside that namespace.
- **podSelector.matchLabels.role:** only Pods labeled **role=restricted-client** are selected, not every Pod in the namespace.
- **policyTypes: Egress:** isolates egress for selected Pods; **does not alter ingress isolation** on those Pods.
- **egress: []:** this policy defines zero allowed egress flows.

Crucial point: Kubernetes NetworkPolicies **combine additively across allow rules**. A default-deny policy makes selected Pods egress-isolated, yet if **another NetworkPolicy also selects the Pod** and allows a destination, that flow remains permitted. Standard NetworkPolicy has no rule priority where "deny overrides allow". Proving default deny requires checking all policies selecting the Pod.

### 7.2. Apply to the Test Pod

~~~bash
kubectl apply -f egress-default-deny.yaml
kubectl -n lab-egress get networkpolicies
kubectl -n lab-egress describe networkpolicy \
  default-deny-egress-for-client
~~~

Wait for CNI reconciliation, then repeat the baseline connectivity checks. If behavior fluctuates briefly, inspect CNI logs/health and enforcement state; **API server acceptance of YAML does not prove the dataplane is blocking**.

### 7.3. Expected Behavior After Default Deny

| Test | Expected |
| --- | --- |
| lab-client DNS query to cluster DNS | Fails over the isolated egress path |
| HTTP to approved-api | Fails |
| HTTP to unapproved-api | Fails |
| Ingress to lab-client | Unchanged by **this Egress policy alone** |

DNS may fail before the app even tries opening TCP, so **you cannot use a single name-resolution failure to prove HTTP itself was blocked**. To separate causes, test against a verified lab Pod IP or inspect CNI telemetry. Node/host-network/DNS exceptions may alter results; document them explicitly rather than guessing.

## 8. Step 2: Allow Only DNS and approved-api

Create **egress-allow.yaml**. This second policy selects the **same source Pod group**, allowing DNS by specific Pod labels and TCP/8080 to **approved-api** in **lab-services**.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-and-approved-api
  namespace: lab-egress
spec:
  podSelector:
    matchLabels:
      role: restricted-client
  policyTypes:
    - Egress
  egress:
    # DNS exception: DNS Pod labels must be verified in the cluster.
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53

    # Allow connections ONLY to approved-api Pods in namespace lab-services.
    - to:
        - namespaceSelector:
            matchLabels:
              lab: egress-demo-services
          podSelector:
            matchLabels:
              app: approved-api
      ports:
        - protocol: TCP
          port: 8080
~~~

### 8.1. Why Must Indentation Match Exactly?

In the second egress rule, **namespaceSelector and podSelector sit inside the same `to` list item**, meaning destinations must satisfy **both conditions**:

~~~text
namespace has label lab=egress-demo-services
          AND
pod in that namespace has label app=approved-api
          AND
traffic uses TCP destination port 8080
~~~

If you accidentally place **namespaceSelector** and **podSelector** as **two separate items** in the **to** list, NetworkPolicy permits traffic matching **either item**, widening scope far beyond intent.

Example **incorrect for the lab requirement**:

~~~yaml
# FOR RECOGNIZING THE MISTAKE ONLY — DO NOT APPLY!
to:
  - namespaceSelector:
      matchLabels:
        lab: egress-demo-services
  - podSelector:
      matchLabels:
        app: approved-api
~~~

That mistake allows traffic to **every Pod in the selected namespace**, **or** Pods labeled **app=approved-api in the NetworkPolicy's own namespace**; the two selectors are no longer combined into one target set.

### 8.2. Adjust DNS Rules to Reality

The DNS rule assumes **kube-system** and Pod label **k8s-app=kube-dns**. Before applying, verify:

- Are the actual DNS Pods selected?
- Which resolver IP appears in the Pod's **/etc/resolv.conf**?
- Is there NodeLocal DNSCache on a link-local IP, a service mesh DNS proxy, or an external DNS resolver?
- Does the CNI enforce against Pod IPs, Service ClusterIPs pre/post-DNAT, or host-network paths?

These details affect DNS egress. **If your lab uses a different DNS topology, modify the rule to match the real authorized DNS target.** Never open all of **kube-system** or all UDP IPs just to fix failing DNS without evaluating scope.

### 8.3. Apply and Verify Policy

~~~bash
kubectl apply -f egress-allow.yaml
kubectl -n lab-egress get networkpolicies -o wide
kubectl -n lab-egress describe networkpolicy \
  allow-dns-and-approved-api
~~~

Because allow policies combine additively, combining **default-deny-egress-for-client** and **allow-dns-and-approved-api** keeps lab-client egress-isolated with only **the two configured exceptions**, assuming no other policy grants extra access.

## 9. Positive and Negative Testing

### 9.1. Positive Test: DNS Works

~~~bash
kubectl -n lab-egress exec lab-client -- \
  cat /etc/resolv.conf

kubectl -n lab-egress exec lab-client -- \
  nslookup approved-api.lab-services.svc.cluster.local
~~~

**Expected:** the service name resolves to the appropriate ClusterIP. If it fails, investigate DNS resolver and selectors first; do not immediately assume the API itself is blocked by NetworkPolicy.

### 9.2. Positive Test: approved-api Is Reachable

~~~bash
kubectl -n lab-egress exec lab-client -- \
  wget -q -T 3 -O - \
  http://approved-api.lab-services.svc.cluster.local:8080/
~~~

**Expected:** returns **APPROVED**. This proves the client connects and the test app replies at test time—not a certification that all APIs are authorized or all future connections are safe.

### 9.3. Negative Test: unapproved-api Is Blocked

~~~bash
# Expected to fail; do not alter policy to make this test "green".
kubectl -n lab-egress exec lab-client -- \
  wget -q -T 3 -O - \
  http://unapproved-api.lab-services.svc.cluster.local:8080/
~~~

**Expected:** application communication with unapproved-api cannot be established. A failing **wget** could come from DNS, an unready server, or underlying networking; to prove the egress policy blocked it, cross-check the **successful baseline before policy**, server health, EndpointSlice, and CNI deny verdict logs if supported.

### 9.4. Negative Test: Accessing approved-api on a Different Port

~~~bash
kubectl -n lab-egress exec lab-client -- \
  wget -q -T 3 -O - \
  http://approved-api.lab-services.svc.cluster.local:9090/
~~~

**Expected:** port 9090 is disallowed by policy. However, the lab server is also not listening on 9090, so **test failure alone does not independently prove NetworkPolicy blocked 9090**. To verify port blocking independently, run an intentional test listener on 9090 with an unisolated control source, or inspect CNI flow-deny telemetry.

### 9.5. Record Results Table

| Test | Before Policy | After Default Deny | After Allow Policy | Notes |
| --- | --- | --- | --- | --- |
| DNS for lab service | Succeeded | Expected to fail | Succeeds if DNS selector valid | Depends on DNS topology |
| HTTP to approved-api:8080 | Succeeded | Failed | **Succeeded** | Positive egress |
| HTTP to unapproved-api:8080 | Succeeded | Failed | **Failed** | Negative egress |
| HTTP to approved-api:9090 | Failed (no listener) | Failed | Failed | Insufficient to blame policy alone |

Actual results must record **UTC timestamp, cluster, CNI/version, policy YAML/UID, Pod IP, Service IP, exit code, and logs**, not generic PASS/FAIL marks.

## 10. Interpreting Kubernetes NetworkPolicy Mechanics Accurately

### 10.1. Policies Are Additive, With No Deny/Allow Priority Order

Once a Pod is selected by one or more policies with **policyTypes: Egress**, it becomes egress-isolated. Permitted connections equal the **union of allow egress rules** across all NetworkPolicies selecting that Pod. A default-deny policy cannot veto another allow policy.

Thus, if another team adds:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: broad-allow-example
  namespace: lab-egress
spec:
  podSelector:
    matchLabels:
      role: restricted-client
  policyTypes:
    - Egress
  egress:
    - {}
~~~

this is an **example to AVOID**, because **egress: - {}** acts as an empty rule allowing all destinations, ports, and protocols, nullifying the restrictions of the previous two policies. **Never apply this negative example** to lab or production. During reviews, always list **every policy selecting the source Pod**.

### 10.2. Ingress and Egress Are Two Independent Directions

An egress policy on lab-client does not stop other Pods from opening connections **to lab-client**. If approved-api has an ingress policy selecting it, an ingress rule allowing lab-client is also needed. When both sides are isolated, **both policy directions** must permit the flow. Stateful return traffic is handled by the CNI per NetworkPolicy semantics; you do not write separate egress rules for ordinary TCP return packets.

### 10.3. Selectors Are Not Cryptographic Identity

Labels **role=restricted-client** and **app=approved-api** are Kubernetes metadata. Anyone or any controller authorized to edit Pod labels or create Pods in the namespace can influence which Pods match a policy. Hence **RBAC, admission control, namespace ownership, and audit** must constrain who creates/edits labels or policies. NetworkPolicy does not replace workload identity, mTLS, or app authorization.

### 10.4. Platform Exceptions

Standard NetworkPolicy focuses on Pod traffic and is not a complete solution for all **hostNetwork**, node-local, host-to-pod, overlay, service-mesh, or control-plane traffic. Extended CNI features vary. Testing must occur on the **exact cluster/CNI/version** you intend to protect; do not generalize blindly from another lab.

## 11. DNS Is the Dependency Most Likely to Break Apps

Many teams apply default deny egress and open only TCP/443 to APIs, breaking **hostname resolution**. In Kubernetes, Pods normally use a cluster DNS Service, yet actual paths can differ due to caching, node-local DNS, custom DNS, or service meshes.

### 11.1. Questions to Answer

1. Which resolver IP appears in the Pod and where is it injected from?
2. Does the CNI see the DNS Service IP or Pod IP post-DNAT?
3. Are DNS Pods in the namespace and labels selected by the policy?
4. Are both **UDP/53 and TCP/53** used?
5. Does the workload initiate DNS-over-HTTPS or DNS-over-TLS?
6. Are there split-DNS views, search suffixes, or resolver failovers?

Allowing UDP/TCP 53 to cluster DNS **does not automatically allow external hostnames to be reached**. Resolving a name and connecting to the returned IP are distinct actions governed by separate policies.

### 11.2. Why You Should Not Allow `0.0.0.0/0:53`

That rule lets workloads send DNS queries to **any IPv4 resolver**, including unmanaged resolvers, losing internal DNS policy and visibility. Workloads could use DNS or encrypted channels to leak metadata; destinations must be narrowed to approved resolvers, paired with DNS security logging and access controls.

Never leave wildcard DNS/network allowances as permanent “temporary” fixes. Any mandatory exception needs an owner, purpose, expiry, risk record, and plan to replace with a specific rule.

## 12. Internet Egress: Why Standard NetworkPolicy Cannot Rely Only on FQDN

A common production requirement is “workload may only call **api.partner.example** over HTTPS”. However, the **standard Kubernetes NetworkPolicy API** has no fields for FQDN, HTTP Host, URL path, or TLS SNI. **ipBlock** rules work on CIDRs; SaaS/CDN IPs rotate, host multiple tenants, and do not uniquely identify a service.

### 12.1. Architectural Options

| Approach | Pros | Limitations / Risks |
| --- | --- | --- |
| **CIDR allowlist via ipBlock** | Simple when IPs are static and owned | Dynamic CDN IPs, NAT, and shared IPs break scope |
| **Auth-aware egress proxy/gateway** | Centralizes identity and hostname/HTTP policy where supported | Must block direct egress, manage TLS, HA, and logs |
| **Cloud firewall/egress service** | Integrates with provider VPC/VNet and telemetry | FQDN matching features vary by product |
| **CNI with FQDN policy extension** | Can attach domain policy to workloads | Non-standard API; must understand DNS cache, TTL, and semantics |
| **Application authz + network isolation** | Enforces business rights at destination | Does not replace full network path constraints |

**Never choose solely because a product UI has a hostname box.** Verify how it handles changing DNS answers, shared CDN IPs, TLS inspection, QUIC, DoH/DoT, direct-IP bypass, IPv6, audit logging, and outages.

### 12.2. Egress Gateway Architecture Pattern

~~~mermaid
flowchart LR
    W["Workload\nrestricted egress"] -->|"Allowed only to gateway"| G["Egress proxy/gateway\nidentity + destination policy"]
    G -->|"Controlled by approved service"| E["External partner API"]
    W -. "Direct Internet egress blocked" .-> X["Other Internet"]
    G -. Audit .-> SOC["Telemetry / SIEM"]
    ID["Workload identity / IAM"] -. Verifies principal .-> G
~~~

In this pattern, NetworkPolicy/segmentation restricts the workload solely to the **controlled gateway**, which enforces destination policy. Crucially, **no direct path to the Internet may bypass the gateway**, and the gateway must never trust caller-supplied identity headers. Design for gateway failure modes (fail-open vs. fail-closed) according to service risk.

### 12.3. Example ipBlock Only for Suitable Scenarios

In a test network with a fixed, organization-owned IPv4 target:

~~~yaml
# Structural ipBlock example; DO NOT merge directly into lab policy
# without owner approval of address and routing.
egress:
  - to:
      - ipBlock:
          cidr: 198.51.100.10/32
    ports:
      - protocol: TCP
        port: 443
~~~

**198.51.100.0/24 is a documentation range**, not an Internet endpoint to probe. In real infrastructure, verify IP ownership, NAT, IPv6, how the CNI enforces ipBlock against Service IPs, and failover paths. Never use ipBlock in place of pod/namespace selectors for labeled Kubernetes workloads.

## 13. Mapping the Lab to VMs, Firewalls, and Cloud

The same requirement—“only workload A may contact service B”—is enforced differently across platforms:

| Platform | Possible Enforcement | Policy Identity / Objects | Evidence |
| --- | --- | --- | --- |
| Kubernetes | NetworkPolicy via CNI | Namespace, Pod selector, protocol/port, CIDR | Policy + CNI flow logs + Pod tests |
| VM in VPC/VNet | Security group/NSG, subnet ACL, cloud firewall | NIC/instance/group, CIDR/port, platform tags | Cloud flow logs + rule evaluation |
| On-prem VM | Inter-VLAN/VRF firewall, host firewall | IP/subnet, host identity, zone | Session logs + host socket/network test |
| Service mesh | Workload identity, mTLS + auth policy | Service principal, request context per mesh | Proxy/mesh access logs + cert identity |
| SaaS egress via proxy | Egress gateway/proxy + network segmentation | Authenticated workload, destination, action | Gateway logs, identity, flow audit |

Traditional firewalls evaluate **source zone, destination zone, address objects, NAT, and rule order**. Cloud security groups are generally stateful, whereas network ACLs or routing have different semantics. Never translate YAML across platforms without confirming **policy evaluation, precedence, statefulness, return traffic, and logging**.

## 14. Observing Evidence: Is the Policy Really Enforced?

`kubectl describe networkpolicy` shows object configuration, not proof that the CNI dropped packets. When verifying:

1. Record **policy manifests and resourceVersion/UID** at test time.
2. Verify source Pod, target Pod, and namespace labels.
3. Reconcile **Pod IPs, Service IPs, EndpointSlices, resolvers**, and NAT paths.
4. Use **CNI flow logs or policy verdicts** if supported, confirming flow direction and rule match.
5. Read application logs on approved-api and unapproved-api to verify whether requests reached listeners.
6. Record **negative test** results with exact source details, never relying purely on timeouts.
7. Check whether any other policy selects the Pod and broadens permissions unexpectedly.

### 14.1. Useful Read-Only Commands

~~~bash
kubectl -n lab-egress get networkpolicies -o yaml
kubectl -n lab-egress get pod lab-client -o wide --show-labels
kubectl -n lab-services get pods -o wide --show-labels
kubectl -n lab-services get services,endpointslices

# Read test service logs if needed.
kubectl -n lab-services logs pod/approved-api
kubectl -n lab-services logs pod/unapproved-api
~~~

CNI platforms may offer dedicated CLIs/flow telemetry; use only administrator-approved tools and permissions. **Never disable IDS/IPS, proxies, or other policies** just to force a test outcome.

### 14.2. Multi-Layer Visibility When Proxies or Mesh Exist

A request may travel Pod → sidecar → egress gateway → backend. In that case:

- Egress policy may observe **Pod-to-gateway connections**, missing the final destination in the same 5-tuple.
- The gateway opens a new TCP/TLS connection; flow logs beyond the gateway reflect a different principal.
- Access logs and trace IDs join logical requests; firewall logs explain L3/L4 decisions.
- When investigating suspected exfiltration, flow byte counts alone do not prove what data left the system.

## 15. Debugging When Outcomes Differ from Expectations

| Symptom | Possibilities | How to Check |
| --- | --- | --- |
| Unapproved-api still reachable after default deny | CNI lacks enforcement, another allow policy exists, wrong source label | Check CNI, all policies, Pod labels, flow verdicts |
| DNS still fails for approved-api after allow policy | Wrong DNS selector, NodeLocal DNS, different DNAT/Service IP | `/etc/resolv.conf`, CoreDNS labels, CNI/service routing |
| DNS succeeds yet HTTP to approved-api fails | Wrong destination selector, target ingress policy, listener down | Pod/service labels, EndpointSlice, logs, ingress policies |
| HTTP to unapproved-api failed even before policy | Base server/lab broken | Fix baseline; do not claim policy PASS |
| Connecting via Service differs from Pod IP | CNI/NAT/load-balancer path or EndpointSlice | Compare Pod IP, Service VIP, and policy verdict |
| Policy accidentally targets every Pod in namespace | `namespaceSelector` and `podSelector` written as two `to` items | Combine into single AND item and review diff |
| Allow rule insufficient for response | Another policy on destination/source or middlebox | Inspect ingress/egress, CNI, and forwarding state |
| Works on IPv4 yet IPv6 takes another path | Missing address family coverage | Check dual-stack cluster and policy semantics |
| Pod IP changes on restart and behavior shifts | Static IP rules, inconsistent labels/identities | Check selectors and Pod/namespace history |
| Deny logs missing | CNI lacks verdict export, collector down, or wrong interface | Check capability/coverage; never assume “no denies” |

### 15.1. Low-Noise Debugging Sequence

1. **DNS first:** does the endpoint resolve properly?
2. **Service:** are target Pods Ready, listening on right ports, and mapped by Service?
3. **Selectors:** do source/destination Pod and namespace labels match?
4. **Policy union:** does another NetworkPolicy permit traffic unexpectedly?
5. **Target ingress:** is the destination isolated and denying inbound?
6. **CNI/route/NAT:** which dataplane path carries the flow, and are verdicts available?
7. **Application:** if TCP connects yet HTTP fails, check auth, TLS, backend, and timeouts.

Never troubleshoot by allowing all egress temporarily if doing so violates lab rules. In production, any temporary change needs owner approval, expiration, and rollback.

## 16. Designing Safer Production Policies

The lab targets one illustrative Pod. Production requires a **dependency inventory**:

| Dependency Group | Questions and Constraints |
| --- | --- |
| DNS | Which resolver, UDP/TCP 53, NodeLocal or DoH/DoT? |
| Internal services | Workload identity, namespace, port, authorization? |
| External APIs | Dynamic DNS/CDN/IPs, egress gateway, proxy, and vendor changes? |
| Identity/PKI | IdP, token issuer, cert renewal, KMS/secret access? |
| Telemetry | Logs, traces, metrics exporters, SIEM/collectors? |
| Time sync | Does the Pod need direct NTP, or only the node? |
| Cloud metadata | Does the workload need the metadata API, and with what token scope? |
| Storage/queues | DB, cache, broker, backup, and replication flows? |
| Management/recovery | Break-glass and rollback paths if policy blocks the CD system itself? |

Not every workload needs every dependency opened. For example, a Pod rarely needs direct NTP if nodes already sync clocks; never add UDP/123 globally just because NTP is basic infrastructure.

### 16.1. Phased Rollout

1. **Discover:** collect historical flow telemetry over a representative window and confirm owners of each destination.
2. **Specify:** build an allow/deny matrix by service identity, protocol, port, schedule, and sensitivity.
3. **Validate:** run schema checks, selector reviews, policy unit tests, and lab traffic checks.
4. **Canary:** pick a non-critical workload or controlled replica and apply during a maintenance window.
5. **Observe:** watch error rates, latency, DNS failures, CNI denies, and business transactions.
6. **Expand:** roll out in small cohorts once tests pass, with stop conditions and on-call coverage.
7. **Maintain:** update as API/service dependencies change, monitoring drift and exception expiry.

**Never deploy default deny everywhere and open rules reactively as users report outages.** That turns production into a testbed and can sever observability or recovery paths.

### 16.2. Fail Mode, Availability, and Monitoring

Blocking unauthorized traffic while inadvertently blocking certificate renewal or identity APIs can cause delayed outages. Test **long-running operations, certificate rotation, restarts, failovers, autoscaling, and new deployments**, not just one healthy request.

Monitor request failures, DNS timeouts, policy verdicts, CNI health, traffic to unapproved targets, and rule convergence latency. Full verbose logging increases cost, sensitive metadata exposure, and cardinality; manage retention and access carefully.

## 17. Git Management and Change Control

Store approved policy YAML in **version control** with owner, objective, environment, and test cases. Require:

- **Pull request review** for NetworkPolicies, namespace labels, RBAC, and impactful CNI changes.
- **CI validation:** YAML/schema, selectors must match target Pods, no accidental broad allows, policy-union checks where feasible.
- **Security checks:** no credentials or tokens in YAML; trusted images and CI runners.
- **Deployment gates:** deploy only to approved clusters/namespaces, with effective policy backups and rollback plans.
- **Post-deploy readback:** reconcile Git manifests against live Kubernetes API state and telemetry.
- **Time-bound exceptions:** owner, justification, expiry, and negative retest after closing the exception.

A tight policy in Git **does not guarantee production runs that exact policy** if the GitOps controller fails or someone edits live objects directly. Drift detection and traffic tests remain essential.

### 17.1. Lab Rollback Procedure

If a new policy breaks legitimate flows in a test environment you manage:

1. Save current YAML and logs before editing.
2. Identify the offending policy by namespace, Pod labels, and UTC timestamp.
3. Delete **only the relevant allow or deny policy**, never all policies in the cluster.
4. Re-verify positive and negative flows after rollback.
5. Record the revised version and update the test matrix before retrying deployment.

In production, rollback must follow change/incident procedures because deleting default deny can expose excessive access. Prefer tightening or patching specific rules after verification rather than removing the entire defensive layer.

## 18. Controlled Lab Cleanup

**Run only on the lab cluster and namespaces you created**, after confirming no other team's resources live inside:

~~~bash
# Delete the allow and default-deny policies created by this lab.
kubectl delete -f egress-allow.yaml
kubectl delete -f egress-default-deny.yaml

# Delete lab Pods, Services, and namespaces created from the manifest.
# Run ONLY when these two namespaces truly belong solely to this lab.
kubectl delete -f lab-resources.yaml

# Verify after cleanup.
kubectl get namespace lab-egress
kubectl get namespace lab-services
~~~

Deleting a namespace destroys **every resource inside it**. Therefore, verify they are dedicated solely to the lab. When using shared namespaces per organization policy, **never bulk-delete namespaces**; delete only specific resources with clear ownership.

Never delete CNI components, cluster DNS, or cluster-wide network policies. Those resources do not belong to the lab.

## 19. Extension Scenario: Workload Connecting to Unknown Destinations

An NDR system detects the order-worker Pod periodically connecting to an unlisted external address after deployment. Do not immediately treat it as confirmed exfiltration. Investigators ask:

1. Which Pod UID, namespace, and service account originated the flow at that exact timestamp?
2. Did the flow pass through a gateway/proxy or connect directly? Are NAT, IPv6, or service mesh paths involved?
3. What hostname did DNS logs record, and what IP answers existed at that time?
4. Does the workload have an approved dependency to call that service?
5. Which egress policies were active at event time, and did any broad allow policy exist?
6. Do EDR/container audits, deployment diffs, and application logs explain opening the connection?
7. Was data actually transferred, or was it a rejected/retried TCP/TLS handshake?

### 19.1. Actions by Classification

| Investigation Finding | Appropriate Action |
| --- | --- |
| Valid dependency missing from inventory | Update owner, risk review, and controlled policy |
| Unauthorized destination and blocked | Keep logs, inspect process, decide whether incident response is needed |
| Unauthorized destination yet connected | Inspect CNI, policy union, bypass paths, and impact scope |
| Telemetry insufficient to conclude | Keep status unknown; gather authorized logs from independent sources |
| Supporting compromise indicators present | Trigger incident response and approved containment |

The goal of egress policy is not turning every unfamiliar connection into malware proof, but **eliminating unneeded connectivity and creating clear control points** for defense and forensics.

## 20. Lab Acceptance Criteria Table

| Criterion | Meets Expectations When | Fails When |
| --- | --- | --- |
| Lab scope | Exact authorized cluster, namespaces, and Pods | Deployed accidentally to production or shared namespaces |
| Baseline | DNS and both API tests work before policy | Base tests already broken yet conclusions drawn |
| Default deny | lab-client can no longer reach ungranted flows | CNI fails to block or broad allow policy exists |
| DNS allow | Exact resolver selected, DNS queries succeed | Overly broad allow or DNS still broken |
| API allow | approved-api:8080 reachable | Endpoint/selector/ingress breaks legitimate request |
| API deny | unapproved-api:8080 denied despite passing baseline | Requests to unapproved-api still succeed |
| Least privilege | Selectors match exact namespace + Pod and exact TCP port | Entire namespace or any destination allowed |
| Evidence | Includes YAML, resource IDs, logs, and UTC timestamps | Only a single generic screenshot |
| Rollback/cleanup | Removes only lab-created resources | Deletes out-of-scope resources |
| Limitation analysis | Explains DNS, CNI, service NAT, identity, and L7 authz | Claims policy protects all protocols and data |

**Appropriate acceptance conclusion template:** “In a lab cluster with a CNI enforcing NetworkPolicy, after applying default deny and allow rules, lab-client resolves DNS and reaches approved-api:8080 while failing to reach unapproved-api:8080; results were reconciled against baseline, selector labels, and observation data at test time. Conclusions are scoped strictly to the tested Pods, ports, protocols, and paths.”

## 21. Pre-Production Checklist for Egress Policies

- [ ] Scope and rollout window approved by cluster and service owners.
- [ ] Workloads, sensitive data, sources/destinations, namespaces, identities, and trust boundaries classified.
- [ ] Accurately inventoried DNS, API, database, identity, telemetry, certificate, secret, and backup dependencies.
- [ ] Verified the CNI genuinely enforces NetworkPolicy, including the exact fields and protocols used.
- [ ] Audited all NetworkPolicies selecting the Pod and accounted for additive allow unions.
- [ ] Checked `namespaceSelector` + `podSelector` combination for accuracy; no unintended broad allows.
- [ ] Verified DNS resolver path, labels, NodeLocal DNS/Service NAT, and UDP/TCP 53.
- [ ] Addressed FQDN/CDN destinations with controlled architecture rather than treating DNS allow as Internet restriction.
- [ ] Evaluated IPv4/IPv6, UDP/QUIC, direct-to-origin, hostNetwork, and relevant bypass paths.
- [ ] Separated network reachability from workload identity, mTLS, and application authorization.
- [ ] Positive and negative tests executed from accurate Pods/sources alongside pre-change baseline.
- [ ] CNI/flow/app logs, UTC timestamps, policy versions, and owners captured for traceability.
- [ ] Canary, health metrics, stop conditions, rollback plan, and recovery access prepared.
- [ ] Policies reviewed in Git/CI for secrets, broad allows, drift, and exception expiry.
- [ ] Tested across restarts, autoscaling, DNS failover, and certificate rotation.
- [ ] Confirmed operational impact and maintained change process for evolving app dependencies.

**Conclusion:** an effective egress policy is far more than a YAML file containing **default deny**. It starts with understanding **who a workload needs to talk to and why**, constraining paths with CNI-enforced controls, opening minimal dependencies like DNS, verifying both **allowed flows and forbidden flows**, and maintaining telemetry and recovery procedures. Implemented properly, egress segmentation reduces risk and strengthens network security investigations rather than creating an unexplainable tangle of blocked connections.
