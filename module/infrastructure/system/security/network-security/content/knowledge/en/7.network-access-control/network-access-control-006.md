# Default Deny in Network Access Control

## 1. What Is Default Deny?

**Default deny** is the principle of **allowing only explicitly approved connections**, while any connection not matching an allow rule is denied at the control point. In network security, it is a foundational approach for managing access via **firewalls, ACLs, security groups, network policies, gateways**, and other connection control mechanisms.

For example, an application has three tiers: users, an API service, and a database. Users only need HTTPS to the application; the API needs access to the database; user workstations **do not need** direct database access. If everything is open by default, an attacker who compromises one user machine can scan or connect straight to the database. Under default deny, that flow is blocked up front by policy, even before specific attack behavior is detected.

In the **SECURITY_NETWORK_SECURITY** module, default deny connects directly to network segmentation, firewalls, VPNs, connection authentication, IDS/IPS, DNS controls, wireless networks, cloud networking, traffic analysis, and threat modeling. It shrinks the attack surface, limits lateral movement after compromise, and forces every permitted connection to have a justified purpose.

**After this lesson, learners will be able to:**

- Distinguish default deny from allowlists, explicit/implicit deny, least privilege, and Zero Trust.
- Build an **allowed traffic matrix** by source, destination, protocol, direction, and purpose.
- Explain the difference between **stateful** and **stateless** handling of return packets.
- Apply the principle across firewalls, cloud security groups, and Kubernetes NetworkPolicy.
- Identify legitimate dependencies easily broken by mistake, such as DNS, NTP, identity, logging, and health checks.
- Test valid and invalid flows, monitor denies, and roll out changes incrementally with rollback plans.

## 2. How Does Default Deny Differ From Related Concepts?

| Concept | Meaning | Example |
|---|---|---|
| **Default deny** | Without explicit permission, access is denied | Any new connection outside the approved matrix is blocked |
| **Allowlist** | Explicitly lists permitted flows | Only the API may use TCP/5432 to the database |
| **Explicit deny** | A specifically declared deny rule | Blocking the guest network from reaching the management zone |
| **Implicit deny** | If no rule allows it, the default policy denies | Firewall evaluates all allow rules, then drops |
| **Least privilege** | Grant only the minimum access needed for a function | Only service A calls service B on the required port |
| **Zero Trust** | Never trust solely due to being on an internal network; verify continuously by resource and context | Verify identity, device, and authorization on service access |
| **Defense in depth** | Layer multiple independent controls | Network deny + mTLS + RBAC + audit logs |

**Default deny does not mean blocking everything.** A system works only when legitimate connections are permitted and connections without business justification are denied. The right approach is building a justified exception list—not turning on a block-all rule and blindly opening wide access after apps break.

**Default deny also does not replace application authentication and authorization.** Once the firewall lets the API reach the database, the app's DB account must still have restricted data-layer privileges; a network-valid connection can still carry unauthorized actions if an identity or app is compromised.

## 3. Scope of Application: Ingress, Egress, and East–West

| Direction / Scope | Meaning | Policy Example |
|---|---|---|
| **Ingress** | Traffic entering a system, network zone, or workload | Only the reverse proxy accepts TCP/443 from the Internet |
| **Egress** | Traffic initiated outbound by a workload/zone | API connects only to the database, resolver, and approved services |
| **North–south** | Between internal infrastructure and external environments | VPN or perimeter firewall limits entry points from the Internet |
| **East–west** | Between internal subnets, servers, or workloads | Frontend can only reach API, never DB |
| **Management plane** | Infrastructure control/administration flows | Only an approved bastion reaches admin SSH/HTTPS |
| **Wireless/guest** | From guest/BYOD/IoT networks to internal resources | Guests only reach the Internet via approved services |

**Enforcement placement determines policy effectiveness.** If two hosts on the same subnet communicate directly without crossing a central firewall, a deny rule on the Internet firewall will not control that flow. Host firewalls, VLAN isolation, distributed firewalls, CNI policies, or workload microsegmentation may be needed.

Every path must also be checked for **both IPv4 and IPv6**. Blocking a port on IPv4 without an equivalent IPv6 policy can leave an unintended access path if the resource has an IPv6 address.

## 4. Building a Default-Deny Model From Business Requirements

### 4.1. Example Multi-Zone E-Commerce System

Assume a system has these zones:

- **Public/DMZ:** frontend HTTPS gateway.
- **Application:** order-processing business API.
- **Data:** orders database.
- **Management:** bastion for authenticated operations.
- **Shared services:** DNS, IdP, log collector, NTP, and backups.

~~~mermaid
flowchart LR
    U["Users"] -->|"HTTPS 443"| W["Web frontend / DMZ"]
    W -->|"TCP 8443"| A["API / App zone"]
    A -->|"TCP 5432"| D["Database / Data zone"]
    M["Admin bastion"] -.->|"Approved admin"| A
    M -.->|"Approved admin"| D
    A -.->|"DNS 53"| N["DNS resolver"]
    A -.->|"Telemetry"| L["Log collector"]
    X["Guest network"] -. "Default deny to internal zones" .-> D
~~~

**Solid arrows** represent intended business connections; dashed arrows represent supporting or denied flows. The diagram omits every deployment detail: admin flows and background services must be verified with operations teams.

### 4.2. Allowed Access Matrix

| Source | Destination | Protocol/Port (Illustrative) | Rationale | Decision |
|---|---|---|---|---|
| Authorized client | Frontend | TCP/443 | Application access | **ALLOW** |
| Frontend | API | TCP/8443 | Internal API call | **ALLOW** |
| API | Database | TCP/5432 | Read/write orders | **ALLOW** |
| API/Frontend | Approved DNS resolver | UDP/TCP 53 | Name resolution | **ALLOW** |
| Monitored workload | Log collector | Actual agent port | Event collection | **ALLOW**, after verification |
| Bastion | API/DB per role | SSH/HTTPS or needed admin port | Approved operations | Conditional **ALLOW** |
| Client | Database | Any | No direct business need | **DENY** |
| Frontend | Database | Any | API owns DB connectivity | **DENY** |
| Guest/IoT | Management | Any | No administrative privileges | **DENY** |
| Unlisted sources | Data zone | Any | No confirmed business purpose | **DEFAULT DENY** |

These ports are **illustrative study assumptions**, not universal configurations. Databases may use other ports; log agents may use other protocols. Every allow rule must record source, destination, direction, owner, and verification method.

### 4.3. Decision Model

~~~mermaid
flowchart TD
    A["Receive packet/connection"] --> B["Identify zone, identity, state"]
    B --> C{"Valid allow rule exists?"}
    C -- "No" --> X["DENY / DROP; log per policy"]
    C -- "Yes" --> D{"Conditions and state match?"}
    D -- "Yes" --> E["ALLOW and monitor"]
    D -- "No" --> X
~~~

The diagram depicts the **logic** of default deny, not the exact algorithm of every firewall. Some products evaluate rules sequentially; some union allow rules; some have built-in default rules that cannot be modified directly.

## 5. Rule Evaluation, Implicit Deny, and Ordering

### 5.1. Rule Order on Traditional Firewalls

On firewalls enforcing **first matching rule**, an overly broad rule near the top can nullify a block rule below it:

~~~text
# LOGICAL example, not product-specific syntax
1. ALLOW  source=10.20.0.0/16       destination=10.30.0.0/16       any
2. DENY   source=10.20.10.0/24     destination=10.30.40.0/24     any
3. DENY   other-new-connections
~~~

Rule 2 may never evaluate for traffic already matched by Rule 1. To enforce least privilege, narrow the allow rule and verify actual evaluation order.

### 5.2. Explicit Deny and Implicit Deny

**Explicit deny** is useful to guarantee blocking a specific connection group or to track dedicated hit counters/logs. **Implicit deny** occurs when no rule allows a connection and the platform drops the remainder by default. In AWS security groups, for example, the model consists primarily of **allow rules** (no explicit deny); unpermitted connections are dropped by the security group mechanism. AWS Network ACLs have ordered allow/deny rules. In Kubernetes NetworkPolicy, **allow** rules from multiple policies are **additive**, so traditional firewall rule-ordering logic does not apply.

### 5.3. Attributes for Evaluating a Flow

A clear policy should specify:

~~~text
source:       user group, subnet, workload label, or service identity
destination:  application, database, host, subnet, or target group
direction:    ingress / egress at enforcement point
protocol:     TCP / UDP / ICMP / ICMPv6 ...
port:         destination port or service condition
identity:     VPN/device/group/role when supported by technology
purpose:      verified business need
owner:        accountable team
evidence:     change ticket + effective rule + test results
expiry:       review deadline, especially for temporary exceptions
~~~

Looking at an IP address alone cannot prove a valid source in every environment: NAT, DHCP, containers, and cloud workloads can change IPs or multiplex processes behind one IP. When supported by the platform, bind policies to workload identities or resource groups so controls follow the asset.

## 6. Stateful and Stateless: Why Does Return Traffic Matter?

### 6.1. Stateful Firewalls

A **stateful** firewall maintains a connection-tracking table (**connection tracking**). When a new flow is allowed, the firewall recognizes reply packets belonging to the same session and processes them under **ESTABLISHED** (or equivalent) state. For TCP, a connection initiated by a client to server TCP/443 usually does not require a rule opening all dynamic client ports in reverse on the **same** stateful firewall.

~~~text
# Pseudocode for a stateful device
ALLOW  tracked ESTABLISHED/RELATED traffic (if supported by device)
ALLOW  NEW from api-zone to db-host TCP/5432
ALLOW  NEW from app-zone to approved-resolver UDP/TCP 53
DENY   other unauthorized NEW traffic
~~~

Still verify **NAT, conntrack timeouts, asymmetric routing, invalid packets**, and live policies. If outbound passes through firewall A while return traffic crosses firewall B without shared state, the flow can be dropped even though rules look right.

### 6.2. Stateless ACLs

A **stateless ACL** processes each packet independently without full session state. For a TCP connection to succeed, rules are generally required for **the initiated direction to the service port** and **the return direction from the service port to the client's ephemeral ports**. Verify the ephemeral port range per OS and real flows; never open arbitrary port ranges.

| Attribute | Stateful | Stateless |
|---|---|---|
| Session memory | Typically yes | Does not track equivalent session state |
| Return packets | Often permitted via state | Requires explicit return-direction policy |
| Platform examples | Many firewalls, host firewalls, AWS security groups | Certain router ACLs, AWS Network ACLs |
| Config risks | NAT/asymmetric paths, state expiration | Missing return rules, overly broad ephemeral ranges |

### 6.3. ICMP and IPv6

Never blindly block **all ICMP**. **ICMPv4 Fragmentation Needed** and **ICMPv6 Packet Too Big** are essential for Path MTU Discovery; several ICMPv6 types are required for Neighbor Discovery and IPv6 operation. Permit the message types needed for the device's role with reasonable abuse rate limits.

Similarly, **UDP** can be tracked by stateful firewalls via timeouts, though it lacks a TCP handshake. DNS, NTP, QUIC, VoIP, and VPN protocols must be evaluated individually. Allowing TCP/443 does not cover HTTP/3, since QUIC typically uses **UDP/443**.

## 7. Default-Deny Egress and Controlling Lateral Movement

### 7.1. Blocking Unneeded Outbound Flows

An API server has no need to connect to arbitrary Internet addresses. If an attacker exploits a compromised application, overly permissive egress allows contacting external infrastructure or exfiltrating data. An **egress allowlist** restricts which destinations or services a workload may call.

Before enforcing, however, inventory dependencies:

- Organization-approved DNS resolvers (may require both UDP **and** TCP/53).
- NTP, identity services, and related authentication flows.
- Container registries, artifact repositories, and security update mirrors.
- Secret managers, certificate authorities, and required cloud control-plane APIs.
- Approved SaaS/partner endpoints.
- Monitoring, metrics, logging, backups, health checks, and recovery services.

Rules like **allow TCP/443 to the entire Internet** generally fail least privilege for a server needing only a small set of targets. Still, FQDN-based filtering has limits due to CDNs, shifting IPs, DNS caching, DoH/DoT, and device verification capabilities; an egress proxy or service-identity mechanism may be required.

### 7.2. East–West and Microsegmentation

In a flat network, any two internal machines can talk regardless of business need. **Microsegmentation** restricts connections between workload groups: e.g., web calls only API, API calls only database, workers call only queues. Rules typically rely on tags, labels, service identities, or security groups to avoid hardcoding shifting IPs.

If a service has multiple paths (load balancer, direct IP, service mesh, overlay), verify that enforcement points cover **every unauthorized path**. A rule on a gateway does nothing if packets bypass the gateway.

### 7.3. DNS, VPN, Wi-Fi, and Cloud

**DNS**: losing egress to the resolver can break all applications trying to locate services, even with accurate TCP rules.  
**VPN**: successful VPN login should not mean access to every internal subnet.  
**Wi-Fi**: guest/BYOD requires segmentation and policies distinct from management networks.  
**Cloud**: inspect security groups, subnet ACLs, route tables, private endpoints, NAT, and workload policies together.  
**IDS/IPS**: denied traffic should be logged appropriately; IDS/IPS aids detection and investigation, though it does not always replace allow/deny rules.

## 8. Common Mechanisms Implementing Default Deny

| Platform | Common Representation | What Must Be Checked |
|---|---|---|
| Traditional firewall | Default deny/drop policy or final deny rule | Rule order, zones, NAT, and state |
| Linux nftables/iptables | `DROP` policy on relevant chain/hook, plus allow rules | Loopback, established packets, IPv6, admin channels |
| AWS Security Group | Specify allow rules; unpermitted traffic is blocked | Stateful; inbound and outbound; all SGs on resource |
| AWS Network ACL | Ordered allow/deny; implicit deny at end | Stateless; both directions and ephemeral ports |
| Azure Network Security Group | Priority-ordered allow/deny rules, plus default rules | Effective rules, priorities, direction, state |
| Kubernetes NetworkPolicy | Isolate pods by selector/direction; declare allows | Whether CNI enforces, labels, namespaces, additive effect |
| ZTNA/identity-aware proxy | Grants access to specific resource after identity/context verification | User/device policies, bypass paths |

**Common trap:** applying sequential firewall rule thinking to Kubernetes NetworkPolicy. In Kubernetes, a pod can be selected by multiple policies, and their allow permissions are unioned. There is no ordered deny/allow list like a numbered ACL. A policy named `default-deny` does not disable other valid allow rules.

## 9. Concrete Example: Kubernetes NetworkPolicy

Assume namespace `orders` holds pods labeled `app: frontend` and `app: api`. NetworkPolicy is enforced only if the **CNI** network plugin supports NetworkPolicy. Successfully creating the resource via the Kubernetes API does not prove traffic is actually blocked.

### 9.1. Default-Isolating Both Ingress and Egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

An **empty `podSelector`** selects all pods in the `orders` namespace. Having no allow ingress/egress rules isolates selected pods in **both directions**. It does not automatically apply to pods in other namespaces. Turning this on immediately in production can sever DNS, service calls, and monitoring flows unless exceptions are declared first.

### 9.2. Allowing Frontend to Call API

On the **API's ingress**, allow frontend to TCP/8443:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-ingress-from-frontend
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8443
~~~

Because frontend is also under default-deny **egress**, open the outbound path from frontend to API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-egress-to-api
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8443
~~~

When both sides are isolated, **source egress** and **destination ingress** must both be permitted by effective policy. Other allow policies in the namespace may also add permissions.

### 9.3. DNS Exception

The example below assumes the system namespace has label `kubernetes.io/metadata.name: kube-system` and resolver pods have label `k8s-app: kube-dns`. **Verify actual labels** in your cluster before using, as CoreDNS/NodeLocal DNSCache and CNI setups vary by environment.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-dns
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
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
~~~

Note: placing **`namespaceSelector` and `podSelector` in the same list item** selects pods with matching labels **inside** the specified namespace. Splitting them into two separate list items opens access to the union of both target sets, which may be unintentionally broad. Depending on infrastructure, ClusterIP translation, NodeLocal DNSCache, or destination-namespace policies may require separate handling.

### 9.4. Inspecting Policies and Verifying the Dataplane

~~~bash
# Read-only inspection of namespace and workload config
kubectl get networkpolicy -n orders
kubectl get pods -n orders --show-labels
kubectl describe networkpolicy default-deny-all -n orders

# Verify namespace and DNS resolver labels
kubectl get namespace kube-system --show-labels
kubectl get pods -n kube-system --show-labels
~~~

Next, test from both an authorized source and a source that must be blocked, correlating with CNI logs/counters. Simply viewing Kubernetes resources does not prove enforcement at the packet-forwarding layer. Account for service meshes, kube-proxy/eBPF, NAT, and load balancer paths when interpreting results.

## 10. Stateful Firewall Pseudocode Example

~~~text
# PSEUDOCODE: illustrates intent, not a specific product configuration

1  ALLOW  tracked ESTABLISHED/RELATED traffic, where supported
2  ALLOW  frontend-zone -> api-service          TCP/8443    NEW
3  ALLOW  api-zone      -> database             TCP/5432    NEW
4  ALLOW  app-zones     -> approved-dns          UDP/TCP 53
5  ALLOW  bastion       -> approved-mgmt-hosts  approved-mgmt-ports
6  ALLOW  required ICMP/ICMPv6 types under approved policy
99 DENY   all remaining unauthorized traffic; log at controlled rate
~~~

In practice, account for rule direction, security zones, chains/hooks, NAT placement, session state, routing, and traffic addressed to the firewall itself. Never apply pseudocode directly, as doing so can lock out management access or drop essential control protocols.

Often-overlooked infrastructure connections must also be identified: **DHCP, ARP, IPv6 Neighbor Discovery, routing protocols, health checks, service discovery, NTP, PKI, IdP, backup systems, and monitoring**. Some packets operate at the link layer or control plane and do not go through the same processing path as application TCP/UDP traffic.

## 11. Process for Introducing Default Deny to a Live System

### Step 1 — Define Scope and Owners

Identify assets to protect, business flows, trust boundaries, and policy enforcement points. Identify accountable teams, production/staging zones, availability requirements, and administrative recovery channels in case of misconfiguration.

### Step 2 — Collect Currently Observed Flows

Correlate flow logs, firewall logs, VPC flow logs, Kubernetes/CNI telemetry, inventories, application docs, DNS configs, and access controls. Observed traffic suggests candidate allow rules, yet **does not mean every existing flow is legitimate**: redundant or misconfigured connections may exist.

### Step 3 — Build the Matrix and Approve Exceptions

For each flow, record **source, destination, protocol, port, direction, purpose, owner, environment, duration, and evidence**. Identify dependencies such as DNS/NTP/IdP, monitoring, artifact registries, backups, health checks, and management access.

### Step 4 — Simulate or Test on a Narrow Scope

If the platform offers a **policy simulator, shadow rules, or monitor-only mode**, use it to gauge impact. Otherwise, test in a lab or non-critical workload group. Verify **both allow and deny**: valid connections must succeed, invalid ones must be blocked.

### Step 5 — Roll Out With a Recovery Path

Deploy zone by zone or workload by workload, watching application metrics and firewall logs. Ensure proper out-of-band admin access, rollback procedures, and change ownership. Exercise extra caution when modifying remote firewalls, VPN paths, or security groups attached to your own admin workstation.

### Step 6 — Verify and Maintain

Test APIs, databases, DNS, logins, TLS, health checks, background jobs, telemetry, and backups. Review deny logs by source/destination/port, spot overly broad rule growth, and document justifications and expiration dates for exceptions. Revisit the matrix whenever systems, cloud setups, services, or partners change.

~~~mermaid
flowchart TD
    A["Inventory and data flows"] --> B["Owned allow matrix"]
    B --> C["Test / simulate"]
    C --> D{"Legitimate flows work?"}
    D -- "Not yet" --> E["Verify dependencies, adjust policy"]
    E --> C
    D -- "Yes" --> F["Apply to narrow scope"]
    F --> G["Test allow and deny, watch errors"]
    G --> H{"Unexpected incident?"}
    H -- "Yes" --> I["Rollback / recover per plan"]
    I --> B
    H -- "No" --> J["Operate, audit, and review"]
~~~

## 12. Diagnosing Blocked Traffic

### 12.1. Identifying Root Cause Categories

| Symptom | Possible Cause | How to Check |
|---|---|---|
| API cannot reach DB | Missing API egress, DB ingress, wrong port, or route | Compare matrix against effective policy on both sides |
| DNS fails after enabling deny egress | Resolver / UDP–TCP 53 not permitted | Check actual resolver, deny logs, and permitted DNS queries |
| Only IPv6 fails | Missing IPv6 policy, routing, or ICMPv6 | Inspect AAAA records, IPv6 rules, Packet Too Big, and path |
| TCP connects, app rejects | TLS, auth, RBAC, or app logic | Inspect app logs, TLS, service identity |
| Cloud subnet ACL breaks connection | Missing return-direction rule on stateless ACL | Check ephemeral ports and return policy |
| NetworkPolicy exists, yet access works | CNI not enforcing, wrong selector, or another allow applies | Check CNI, labels, and test from forbidden source |
| Fails only over VPN | Different source IP/route, split-view DNS, different firewall zone | Record actual source IP, NAT point, inspecting device |
| Intermittent failures | Conntrack timeout, dynamic IP, load balancer, health check | Inspect flow logs, session counters, and change history |

Do not blame every **timeout** on the firewall. A timeout can come from an unlistening service, routing error, MTU/fragmentation, DNS, or rate limiting. The strongest evidence is a drop/deny log at the exact enforcement point with a timestamp matching the failed flow.

### 12.2. Capturing a Specific Flow by 5-Tuple

A standard IP connection **5-tuple** consists of source IP, source port, destination IP, destination port, and protocol. During investigation, add **timestamp, capture location, NAT, state, rule ID, security group, direction/zone, and workload identity**.

~~~text
Hypothetical investigation example:
Source IP:    10.20.10.21
Source port:  51734
Destination:  10.20.30.15
Dest port:    5432
Protocol:     TCP
Time (UTC):   2026-11-28T03:00:00Z
Observed:     DENY at internal firewall

Checks needed:
- Is source IP really the API? Did NAT change the IP?
- Are API egress and DB ingress rules both sufficient?
- Did the firewall see the NEW connection and return state?
- Is port 5432 actually listening on the DB host?
- Which config and log show the exact rule that denied it?
~~~

### 12.3. Observation Commands

~~~bash
# Linux: routing-table path to DB
ip route get 10.20.30.15

# View TCP listeners on an administered host
ss -lntp

# View connections related to port 5432
ss -tn '( dport = :5432 or sport = :5432 )'

# Capture relevant packets where packet capture is authorized
sudo tcpdump -ni any 'host 10.20.30.15 and tcp port 5432'

# View nftables configuration on systems using nftables
sudo nft list ruleset
~~~

These commands are primarily for observation. Capturing packets on the source host does not prove where packets are dropped on an intermediate firewall. Combine enforcement-point logs with application-layer investigation.

## 13. Common Mistakes

| Misconception | Accurate Explanation |
|---|---|
| “An Internet firewall is enough.” | Internal east–west traffic may never cross the Internet firewall. |
| “Putting deny-all at the bottom makes it safe.” | An overly broad allow rule above it may already permit the traffic. |
| “Default deny means turning off all connections.” | Must maintain an allowlist for business needs and valid technical dependencies. |
| “Stateful and stateless configure the same way.” | Stateless generally requires explicit return-direction policies. |
| “Blocking all ICMP is good for security.” | Can break PMTUD and essential IPv6 mechanisms. |
| “Only need to check IPv4.” | IPv6 can leave an uncontrolled inbound/outbound path. |
| “Having a Kubernetes NetworkPolicy guarantees isolation.” | Requires CNI support, right selectors, checking additive allows, and dataplane tests. |
| “Allowing TCP/443 to all destinations is least privilege.” | Must consider limits by destination, resource, identity, and function. |
| “Network-valid connections are secure.” | Application layer still needs authentication, authorization, and monitoring. |
| “All existing traffic must be allowlisted.” | Business need must be verified before legitimizing a connection. |

## 14. Applied Exercises

### Exercise 1 — Building an Access Matrix

A frontend serves users over HTTPS/443 and calls an API over TCP/8443; the API calls a database on TCP/5432. Identify three flows to allow and three flows to deny.

**Hint:** allow client → frontend:443, frontend → API:8443, API → database:5432. Deny client → database, frontend → database, guest → management. Add DNS/identity/logging after confirming the architecture.

### Exercise 2 — Stateful and Stateless

A stateful firewall allows a TCP connection from client to server port 443. Do you need to open all ephemeral ports from server to client? How does the answer change for a stateless subnet ACL?

**Hint:** a stateful device usually handles responses based on recorded state. A stateless ACL requires explicit return-direction policy. Account for NAT, routing, port ranges, and device mechanics.

### Exercise 3 — Kubernetes Isolation

After enabling `default-deny-all` in a namespace, the frontend fails to resolve DNS. List three hypotheses to check.

**Hint:** missing UDP/TCP 53 egress, mismatched DNS selector, actual resolver is NodeLocal DNSCache or CNI handling of ClusterIP differs from assumptions. Check resolver, CNI, labels, and flow logs.

### Exercise 4 — Why Default Deny Is Not Enough

Policy allows only the API to reach database TCP/5432, yet the API's database account has permission to read all records. If the API is compromised, can data still be exposed?

**Hint:** yes. Default deny blocks out-of-scope network paths, not actions of an authorized identity. You need least privilege, secrets management, auditing, query limits, and data monitoring.

### Exercise 5 — Diagnosing a Blocked Flow

API `10.20.10.21` cannot connect to DB `10.20.30.15:5432` across a cloud network with security groups and subnet ACLs. What evidence should you gather?

**Hint:** pre-/post-NAT 5-tuple, timestamp, routes, effective SGs on both source and destination, bidirectional ACLs, DB status/port, flow logs, and specific deny rule. Do not claim root cause from a timeout message alone.

### Exercise 6 — Transitioning Egress Policy

An infrastructure team currently uses allow-all egress and wants to move to default deny. Propose a process to minimize disruption.

**Hint:** inventory → collect flow logs → confirm dependencies with owners → build allow matrix → pilot small group → roll out with rollback → test both valid and forbidden connections → monitor telemetry and review exceptions.

## 15. Conclusion and Key Takeaways

**Default deny is the starting point of intentional network access control**: let only required connections pass and deny paths lacking business justification. Effectiveness depends on understanding assets, data flows, connection state, routing paths, and technical exceptions. Safe policies must span ingress, egress, east–west, management, IPv4/IPv6, and platform specifics.

When combined with **network segmentation, VPNs, connection authentication, DNS protection, cloud governance, IDS/IPS, and application-layer authorization**, default deny shrinks the blast radius when a server or account is compromised. The measure of success is that **legitimate flows keep working, out-of-scope flows are blocked, and every exception has an owner, justification, evidence, and review date**.

### References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): building and managing firewall policies.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): resource- and identity-based access control.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): control families for access control, communications protection, and audit.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): pod isolation, ingress/egress, and additive permission semantics.
- [AWS — Security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html): allow model and stateful behavior.
- [AWS — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): ordered, stateless allow/deny rules.
- [Microsoft Learn — Network security groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview): priorities, default rules, and effective policy.
