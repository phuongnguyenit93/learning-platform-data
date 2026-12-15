# Rules by Identity or Tag in Network Access Control

Imagine an application with three API servers and two database servers. If firewall policies are written solely by IP address, every time the API autoscales, replaces nodes, or moves subnets, the operations team may have to update address lists. A more flexible approach is defining **“the service with identity `orders-api` may connect to `orders-db` on TCP/5432”**, or **“workloads labeled `role=api` may only call the `role=db` group over approved ports”**.

This is the idea behind **identity- or tag-based rules** in the **Network access control** chapter of **SECURITY_NETWORK_SECURITY**. Binding access permissions to identities, roles, and device/workload attributes helps enforce network segmentation, firewalls, VPN/ZTNA, wireless protection, internal connectivity, and cloud infrastructure consistently. However, **identities and tags do not provide the same level of assurance**; policy is only trustworthy when identity issuers, label assignment permissions, and rule enforcement points are protected.

## 1. From IP-Based Rules to Context-Based Rules

### 1.1. Traditional Network Rules

A familiar firewall rule:

~~~text
ALLOW src=10.10.20.0/24  dst=10.10.30.15  protocol=TCP  dport=5432
DENY  src=ANY          dst=10.10.30.15  protocol=TCP  dport=5432
~~~

This example expresses policy by **address and port**, not a specific product's syntax. It is straightforward to deploy at the network layer, yet has several limitations:

- IPs can change during scaling, host replacement, or container scheduling.
- Multiple applications may share a subnet, so allowing an entire subnet easily over-exposes access.
- An IP address does not inherently prove the identity of the user, device, or workload sending data.
- NAT, proxies, and service meshes can make the IP seen at the control point differ from the original actor's IP.
- Business permissions such as “support staff may only read assigned customer records” cannot be adequately expressed with an IP/port pair.

Identity- or tag-based rules bring **subject and resource semantics** into access decisions. Still, networks forward packets using addresses and protocols; the enforcing product may **translate identities/groups/labels into endpoint sets**, or verify identity at session establishment. Not every firewall inspects user or workload identity on every packet.

### 1.2. Three Ways to Express the Same Requirement

| Rule Type | Logical Example | Strengths | Key Caveats |
|---|---|---|---|
| **IP/CIDR** | `10.10.20.0/24 -> 10.10.30.15:5432` | Simple, universal, works at L3/L4 | Easy to over-privilege when a subnet holds multiple systems |
| **By tag/group** | `team=orders, role=api -> role=db:5432` | Follows resource groups as addresses change | Who can assign/edit tags? Which system syncs membership? |
| **By identity** | `service=orders-api -> service=orders-db:5432` | Binds to an authenticated principal; fits service-to-service | Requires issuing and verifying identity, managing certs/tokens and lifecycle |

**There is no absolute security ranking** among the three types. A very narrow IP set can fit devices that lack identity support; meanwhile, poorly governed tag-based rules can let an entity self-assign membership in a trusted group.

## 2. How Do Identity and Tag Differ?

### 2.1. Identity: Who Is the Principal?

**Identity** answers “who or what is requesting access?” Depending on the environment, the principal can be:

| Principal | Example Identity | Typical Verification Method |
|---|---|---|
| User | Corporate account, employee group, role | IdP, SSO, MFA; session context authenticated by the access system |
| Device | Managed device, machine certificate, compliance attributes | 802.1X/EAP-TLS, MDM/EDR, device posture checks |
| Workload/service | Service account, workload ID, SPIFFE ID | Workload certificate, mTLS, short-lived tokens, platform-specific attestation |
| Cloud resource | Managed identity, IAM principal, instance/workload role | Cloud identity authentication mechanism and IAM policies |

**A self-declared name is not proof of identity.** An HTTP header like `X-User: admin`, a string `service=orders-api`, or a DNS hostname does not become a trusted identity if the sender can set it freely. The receiver must verify cryptographic proof and determine who is authorized to issue that claim.

Workload identity authenticates **the calling service**, not **the end user**. An API authenticating via mTLS to a data service must still check per-user and per-object read/write authorization when required.

### 2.2. Tag/Label: Metadata Assigned to a Resource

A **tag** or **label** is metadata classifying resources, for example:

~~~yaml
environment: production
team: payments
application: checkout
role: api
data-classification: internal
~~~

Here, the label `role=api` **is not cryptographic authentication** and does not prove the service truly is an authorized API. It carries security value only when a **trusted control plane** restricts who can apply labels and enforcement points pull membership from that trusted source.

Platform examples:

- Kubernetes uses Pod/Namespace **label selectors** to pick targets in NetworkPolicy.
- Some firewalls or microsegmentation platforms maintain **dynamic endpoint groups** driven by control-plane tags.
- Some cloud services provide **network tags**, resource groups, or attributes attached to network policies; syntax and protection strength vary by provider.
- IAM/ABAC may inspect principal/resource tags to govern cloud API calls; that **does not mean** a network firewall automatically reads and enforces IAM rules.

### 2.3. Trust Chain of a Tag

To make tag-based rules safe, answer:

1. **Who creates the label?** Deployment pipeline, controller, operations team, user, or a self-declaring service?
2. **Who can modify it?** Are RBAC/IAM/admission policies restricting labels used for security?
3. **Where are tags resolved?** Firewall, CNI, host agent, gateway, or policy controller?
4. **How is membership updated?** Are there delays, sync failures, or stale access left behind when a resource changes role?
5. **What if a tag is missing or unverifiable?** Does policy deny by default or fall back to an overly broad rule?

A tag created for cost reporting may allow many teams to edit it. When that same tag drives network access decisions, **permission to edit the tag becomes permission to alter security policy**.

## 3. Access Decision Model

An access decision can be modeled as:

~~~text
Decision = Evaluate(
    subject,        # Identified user, device, or workload
    resource,       # Target service, endpoint, data, or operation
    action,         # Connect, read, write, administer...
    context,        # Environment, device posture, time, risk...
    policy          # Approved rule set
)
~~~

This is a **logical model**, not a standard API shared across all products. For L3/L4 network controls, `action` is usually **whether a connection to a protocol/port is permitted**. At L7, `action` may be an HTTP method, path, RPC method, or business operation.

### 3.1. RBAC, ABAC, and Group-Based Policies

| Model | Decision Basis | Example | Deployment Risk |
|---|---|---|---|
| **RBAC** (Role-Based Access Control) | Role assigned to principal | `role=operator` allowed into operations UI | Overly broad roles or failing to revoke on job change |
| **ABAC** (Attribute-Based Access Control) | Subject, resource, action, context attributes | `team=payments` calls team services when `env=prod` | Untrusted attributes; conditions hard to audit |
| **Tag-based endpoint group** | Network object membership | Group `role=frontend` calls `role=api` | Who controls member tag assignment; how membership syncs |
| **Workload identity** | Authenticated workload identity | SPIFFE ID `orders-api` calls only `orders-db` | Misissued identities, key compromise, missing peer verification |

In practice, deployments **combine models**: RBAC/IAM governs who can assign labels, ABAC scopes resources, mTLS authenticates workloads, and firewalls/CNIs limit ports and paths.

### 3.2. Policy Principles

- **Default deny:** open only access relationships with clear business need; where deny-by-default is unsupported, design for equivalent effect.
- **Least privilege:** constrain principal, resource, protocol, port, connection direction, and L7 operations.
- **Do not rely on network location alone:** sharing a VLAN, VPC, or namespace does not imply shared permissions.
- **Verify before trusting context:** never trust headers, tags, or groups self-asserted from uncontrolled sources.
- **Separate data-plane and control-plane policies:** rights to edit policies/tags, issue certificates, or assign roles can be far more powerful than ordinary network access.
- **Verifiability:** which rule is active, why a flow was allowed/denied, and who changed a rule must all be traceable.

## 4. Typical Architecture With Identities and Labels

~~~mermaid
flowchart LR
    subgraph ID["Control plane: identity and label governance"]
        I["IdP / PKI / Workload identity"]
        T["Label registry / Controller"]
        P["Policy engine"]
        I --> P
        T --> P
    end
    subgraph TRAFFIC["Data plane: traffic path"]
        S["Source: app=orders, role=api"]
        E["Enforcement point: firewall / CNI / proxy"]
        D["Destination: role=db"]
        S -->|"Access request"| E
        E -->|"Permitted flow"| D
    end
    P -.->|"Distribute policy and membership"| E
    E -.->|"Allow / deny events"| O["Logs / Monitoring"]
~~~

The **Policy Decision Point (PDP)** evaluates conditions and makes decisions per the solution's model. The **Policy Enforcement Point (PEP)** is where decisions take effect: switch, firewall, agent, CNI, gateway, or proxy. A product may merge both roles, or the PEP may receive pre-compiled policy instead of querying the PDP per connection.

If the enforcement point only understands IPs/ports, identities or tags may be **compiled into allowed IP sets**. That introduces membership synchronization, endpoint updates, NAT/proxies, and revocation latency into the threat model.

### 4.1. Where Each Layer Enforces Effectively

| Layer | What It Commonly Enforces | Example |
|---|---|---|
| **Switch/Wi-Fi NAC** | Device/user auth status, VLAN, role, ACL depending on device | Only devices with valid certificates enter the employee zone |
| **Firewall/microsegmentation** | Source/destination groups, IP, port, protocol; sometimes user identity | Workload group `role=api` connects TCP/5432 to DB group |
| **Kubernetes NetworkPolicy** | Selects Pods/Namespaces by label, port, and ingress/egress | `app=orders-api` connects to `app=orders-db` |
| **Service mesh / API gateway** | mTLS, service identity, L7 policies depending on product | Only workloads with verified identity call specific RPCs |
| **Application/DB/IAM** | Object, row-level, cloud API, and business-action permissions | Users read only orders belonging to their own account |

Never treat “passed network policy” as proof of data authorization. **Permission to connect to a service and permission to perform actions inside that service are two separate checks.**

## 5. Network Access Control for Users and Devices: 802.1X

In enterprise switch or Wi-Fi environments, **802.1X** is a port-based access control mechanism commonly paired with EAP and RADIUS:

- **Supplicant:** device/user requesting network entry.
- **Authenticator:** switch or access point enforcing port control.
- **Authentication server:** typically RADIUS/AAA, validating EAP methods and identity attributes.

~~~mermaid
sequenceDiagram
    participant C as Device (supplicant)
    participant S as Switch / Access point
    participant R as RADIUS / AAA
    participant N as Authorized network
    C->>S: Connect request, EAP exchange
    S->>R: Forward auth messages over RADIUS
    R->>R: Check identity and policy
    R-->>S: Allow / deny, plus enforcement attributes if supported
    S-->>C: Update port / network state
    C->>N: Communicate only per assigned VLAN / ACL / role
~~~

With **EAP-TLS**, devices authenticate using certificates, and the client must validate the authentication server's identity as configured. Depending on switch, WLAN controller, and RADIUS capabilities, the result can map the user/device to a **dynamic VLAN**, downloadable ACL, or vendor-specific **security group/role**.

Policy examples:

| Identity / Attribute | Access-Point Rule | Network Access |
|---|---|---|
| Managed employee device, strong auth, compliant posture | Assign employee group | Only internal services needed for work |
| Guest device authenticated per guest policy | Assign guest network | Internet and required portal only; no internal data networks |
| Verified IoT device, type `printer` | Assign printer group | Connects only to print server and specific management services |
| Unauthenticated or failed check | Deny or place in quarantine zone per policy | No access to sensitive systems |

**MAC Authentication Bypass (MAB)** is sometimes used for devices lacking 802.1X support. Because MAC addresses can be spoofed, MAB provides weaker identity assurance than EAP-TLS; pair it with restricted network segments, monitoring, and least privilege rather than treating MAC as strong identity.

In Zero Trust Network Access (ZTNA), access gateways can additionally evaluate user identity, device posture, and authorization to the **target application**, unlike granting a VPN connection with broad access to an entire subnet. Specific capabilities, scope, and enforcement points depend on the product.

## 6. Label-Based Rules in Kubernetes: An Applicable Example

Kubernetes NetworkPolicy lets you write rules selecting **Pods/Namespaces by label**. This is a classic dynamic group policy: Pods change IPs yet remain selected if labels match.

Suppose:

- Namespace `orders` runs Pod `app=orders-api`.
- Namespace `payments` runs Pod `app=payments-db`, listening on TCP/5432.
- Only `orders-api` may connect to the DB on that port.

### 6.1. Deny Ingress to the DB First, Then Open the Exact Flow

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-db-default-deny
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-db
  policyTypes:
    - Ingress
  ingress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-db-from-orders
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: orders
          podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
~~~

Exact interpretation:

1. The first policy **selects `payments-db` Pods and declares no permitted ingress flows**. Those Pods are ingress-isolated under Kubernetes policy, except for connections allowed by other applicable policies.
2. The second policy allows TCP/5432 ingress **from Pods `app=orders-api` in Namespace `orders`**. `namespaceSelector` and `podSelector` sit **inside the same `from` item**, so conditions combine with **AND**.
3. The two NetworkPolicies **union their allow permissions**. Standard Kubernetes NetworkPolicy has no explicit `deny` rule that overrides `allow`; another broad ingress policy selecting the DB can widen access beyond intent.
4. This is **network connection control**; it does not cryptographically authenticate app identity and does not decide who can read which database rows.

The label `kubernetes.io/metadata.name` is managed by Kubernetes on supported versions (standard since Kubernetes 1.21). If a cluster uses another setup, verify actual namespace labels and label-modification permissions before relying on it.

### 6.2. Three Syntax/Semantic Mistakes That Broaden Access

**One `from` entry combines two selectors with AND:**

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: orders
    podSelector:
      matchLabels:
        app: orders-api
~~~

**Two separate `from` entries combine with OR:**

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: orders
  - podSelector:
      matchLabels:
        app: orders-api
~~~

The second expression permits **every Pod in namespace `orders`**, plus Pods labeled `app=orders-api` **in the policy's own namespace** (because a standalone `podSelector` matches only inside the NetworkPolicy's namespace). That scope is vastly different from “only `orders-api` in `orders`.”

Also, `podSelector: {}` at the **`spec` level of a NetworkPolicy** selects every Pod in the policy's namespace. One overly broad rule can defeat segmentation goals, even if you created a policy named “default deny.”

### 6.3. Conditions Required for NetworkPolicy to Actually Protect Connections

- The cluster must run a **CNI/network plugin that enforces NetworkPolicy**. Creating YAML objects without dataplane support may block nothing.
- The policy above restricts **ingress on the target Pod**. If the source Pod is also egress-isolated, a **matching egress rule** on the source side is required for connections to succeed.
- Other policies may allow additional traffic. Inspect **all policies selecting the endpoint**, not just the two in the example.
- DNS, metrics, service discovery, health checks, ingress controllers, and management flows must be scoped separately; do not open the whole network just to “fix connectivity.”
- NetworkPolicy enforcement is implementation-dependent, especially around host networking, pre-/post-NAT handling, node-local paths, and special traffic types. Verify your actual CNI's behavior.
- Labels used for authorization must be tightly governed. Anyone able to relabel Pods or edit namespace labels can alter rule membership.

**Standard NetworkPolicy is not an FQDN or user-identity control.** Some CNIs provide extended policies for FQDN filtering, identity-aware enforcement, or deny rules, but never assume those features from standard NetworkPolicy YAML alone.

## 7. Cloud: Distinguishing Tags, Security Groups, and IAM

There is no universal “tag-based rule” syntax across clouds. The same phrase *tag-based policy* can refer to very different mechanisms:

| Platform / Mechanism | How Groups Are Selected | Security Takeaway to Remember |
|---|---|---|
| **AWS Security Group** | Rules reference source/destination **security group ID** within supported scope, or IP/CIDR | Membership comes from attaching the SG to a resource/NIC. **EC2 tags are not automatically SG rule source/dest conditions** |
| **AWS IAM ABAC** | Principal/resource/request tags in IAM policies | Governs cloud API actions; **does not create L3/L4 packet-filtering rules** |
| **Azure Application Security Group + NSG** | ASGs group application network interfaces and are referenced in NSG rules where supported | Lets you express app groups; still requires governing ASG/NSG edit rights |
| **Google Cloud VPC firewall rules with network tags** | Network tags attached to VMs (per supported implementation) | Can select source/target VMs by tag; govern tag-edit permissions and check policy versions |
| **Other microsegmentation / cloud-native firewalls** | Tags, groups, namespaces, workload metadata, identities depending on product | Read provider docs for exact semantics, membership updates, and enforcement limits |

**Logical** example of a rule between an application group and a database group:

~~~text
resource-group: app-sg
    purpose: traffic from orders API workloads

resource-group: db-sg
    purpose: traffic to database workloads

allow:
    source-group: app-sg
    destination-group: db-sg
    protocol: TCP
    destination-port: 5432
~~~

This is **not runnable AWS/Azure/GCP syntax**. When implementing, configure the provider's exact SG/ASG/rule objects, attach members properly, check traffic direction, and remove lingering broad CIDR rules.

Crucially, referencing a security group reflects **cloud-managed network membership**, not cryptographic proof that a process inside the VM truly is `orders-api`. If a VM attached to that SG is compromised, an attacker can use the already-permitted connection. For sensitive systems, combine mTLS/service identity, application authorization, and least-privilege IAM.

## 8. Combining Network Policy With Workload Identity

A practical Zero Trust architecture can layer two controls:

1. **Group/label-based network policy:** only Pods in the source group can connect to the service port, shrinking lateral movement paths.
2. **Workload-identity policy at proxy or application:** the receiver verifies the caller's identity (e.g., mTLS certificate) and allows only approved identities to call specific APIs/RPCs.

Conceptual **simulated rule example**, not syntax for a specific service mesh:

~~~yaml
policyId: allow-orders-query
source:
  spiffeId: spiffe://example.org/ns/orders/sa/orders-api
destination:
  spiffeId: spiffe://example.org/ns/payments/sa/payments-db
connection:
  protocol: mTLS
  port: 5432
action: allow
~~~

A SPIFFE ID is a workload identifier within an organization-managed trust domain; the actual verification chain and peer identity must be validated via the real mechanism, not by comparing a `spiffeId` header sent by a client. With a service mesh, also verify which proxy terminates the connection, how the app receives verified identity, and whether proxy bypass is blocked.

**Threat modeling still needs to distinguish:** a compromised source workload holding a valid certificate, a misissued identity, unauthorized tag edits, unapplied proxies, or an exploited API over an entirely legitimate network connection. No single rule solves all of these.

## 9. Process for Designing Identity/Tag-Based Rules

### Step 1 — Inventory Assets and Legitimate Flows

Record **source principal**, **target resource**, protocol/port or L7 actions, sensitivity, network zone, and owner. Separate traffic:

- **North–south:** users/partners/Internet ↔ gateways/services.
- **East–west:** API ↔ database, workload ↔ workload within or across clusters/VPCs.
- **Management/control plane:** operations staff, CI/CD, controllers ↔ management, IAM, or network configuration systems.

Do not omit DNS, NTP, certificate renewals, IdP calls, logging, backups, and health checks where needed. Tight rules that break legitimate dependencies cause post-deployment outages.

### Step 2 — Define Identity and Label Semantics

Answer:

- Which labels are purely for resource management? Which labels **govern access decisions**?
- Which IdP/PKI/control plane issues and verifies identities?
- Who has permission to create workloads, edit labels, attach security groups, issue certificates, or change roles?
- Is there separation of duties between app developers and security policy administrators?
- What happens when a certificate expires, RADIUS stops responding, a controller lags, or a service changes groups?

Sensitive labels like `security-zone=restricted` or `allow-db=true` should not be freely added/removed by unapproved actors. Protect them with RBAC/IAM, admission policies, or matching governance controls.

### Step 3 — Write Clear Policy Specifications

A specification for reviewers:

~~~yaml
# Requirement specification, NOT a platform-specific schema.
policyId: NAC-ORDERS-DB-001
owner: platform-security
source:
  namespace: orders
  workload: orders-api
destination:
  namespace: payments
  workload: payments-db
network:
  protocol: TCP
  destinationPort: 5432
decision: allow
assumptions:
  - Labels are control-plane managed and label-change rights are restricted
  - No other rule allows this target from a broader source
  - Database still enforces authentication and data-access authorization
verification:
  - Valid source Pod connects per business flow
  - Pod outside source group cannot connect
  - IP changes or new valid Pods do not lose access
~~~

Specifications should state both **acceptance criteria and denial criteria**. A rule tested only with “the right group can connect” may be overly permissive.

### Step 4 — Enforce at Appropriate Layers

At the network layer, restrict addresses/groups/ports by least privilege. At the service layer, authenticate peers and check API/RPC authorization. At the data layer, DB accounts and object-level policies remain independent. Protect the control plane so users cannot assign themselves privileged labels.

For major changes, observe traffic first, roll out in small cohorts, and keep recovery ready; enabling default deny everywhere at once can sever the authentication/monitoring flows the policy itself relies on.

### Step 5 — Verify and Monitor

Combine at least three types of evidence:

| Evidence | Questions to Answer |
|---|---|
| **Configuration** | Which rules apply? Which endpoints belong to the group? Do other rules broaden access? |
| **Traffic / testing** | Do valid principals connect? Are unauthorized principals denied? |
| **Control-plane logs and audits** | Who created/modified labels, roles, SGs, or policies? Do unexpected privilege changes trigger alerts? |

Policies can take time to propagate. **Never assume** changing a tag or revoking access immediately cuts every established connection; behavior depends on product and session state. For sensitive privileges, confirm exact revocation mechanics, connection-state handling, and propagation latency.

## 10. Specific Risks of Identity/Tag-Based Rules

| Risk | Scenario | Primary Mitigation |
|---|---|---|
| **Tag tampering** | User edits `role=api` to join a DB-authorized group | Restrict label/tag edit rights, admission control, event auditing |
| **Overbroad selector** | Overly broad namespace selector or full-subnet allow rule | Check AND/OR logic, review all additive rules, test negative cases |
| **Stale membership** | Workload changes role yet stays in allowed group due to sync lag | Drift sync/scans, TTLs or re-evaluation, watch membership changes |
| **Identity spoofing** | API trusts client-set `X-Service-Name` instead of verified identity | mTLS/proper auth, gateway header stripping, verify identity source |
| **Compromised workload** | Authorized workload is hijacked; attacker uses permitted connection | Limit L7/DB actions, further segmentation, anomaly detection, secret rotation |
| **Control-plane privilege escalation** | One role can both assign tags and edit grant policies | Separation of duties, least privilege, change approval, audit |
| **Fail-open on identity outage** | RADIUS/IdP or policy controller outage falls back to broad allow | Risk-tiered failure design, quarantine zones, test dependency availability |
| **Policy bypass** | Workload uses path outside proxy/CNI or an open management endpoint | Inspect real dataplane, block shortcuts, govern all interfaces |
| **Overlooked data privileges** | DB network connection is valid, yet DB account can read everything | App/DB AuthN/AuthZ, row-level access control, query monitoring |

For each risk, record **affected assets, trigger conditions, control owner, test evidence, and residual risk**. Do not assign priorities solely from a mechanism's name; weigh exposure, impact, and existing controls.

## 11. Operations and Configuration Inspection

### 11.1. Inspecting Kubernetes With Read-Only Commands

These commands are for clusters you are authorized to manage, used to **inspect** objects and labels without modifying rules:

~~~bash
kubectl get namespaces --show-labels
kubectl -n orders get pods --show-labels
kubectl -n payments get pods --show-labels
kubectl -n payments get networkpolicies
kubectl -n payments describe networkpolicy payments-db-from-orders
~~~

Cross-check:

- Are source and destination Pod labels accurate; do unexpected workloads share the label?
- Does the namespace carry the labels required by policy; who can edit labels?
- Do other policies also select `payments-db` and allow broader flows?
- Does the cluster CNI support NetworkPolicy, and are denies observable in the dataplane?
- Are source egress, DNS, and administrative paths affected?

**Reading YAML and seeing a NetworkPolicy name does not prove enforcement.** Test connections from both authorized and unauthorized sources in an authorized environment, or correlate CNI/firewall telemetry. Avoid running load tests or policy changes outside authorized scope.

### 11.2. Investigating Failures via a Decision Chain

When a connection is denied, investigate in order:

1. **Identity and membership:** are the principal/certificate/service account/labels valid and active?
2. **Enforcement point:** is the switch, firewall, cloud SG/NSG, CNI, proxy, or the app itself denying it?
3. **Policy conditions:** do source, destination, direction, port, environment, device posture, and AND/OR conditions match?
4. **Other policies:** is a broad allow, higher-priority deny, or independent egress rule affecting it? Conflict resolution varies by product.
5. **Channel and application:** is there a separate error in DNS, TLS/mTLS, certificate trust, credentials, or API/DB permissions?
6. **Control plane:** are tags synced, was an identity revoked, and did policies reach all enforcement points?

For example, an API fails to reach its database after deploying NetworkPolicy: before opening `0.0.0.0/0`, verify source Pod labels, namespace selector, destination Pod ingress/egress isolation, and DB credentials. Opening all connectivity hides mapping bugs while introducing serious risk.

## 12. Scenario Exercise and Suggested Answers

A company runs three environments: `development`, `staging`, and `production`. The order-management API runs multiple autoscaling Pods. The database is for production only, while developers have permission to edit Pod labels in their own namespaces.

Business requirement: **only `orders-api` workloads in the production namespace may connect on TCP/5432 to `orders-db`**. The system also has a gateway, identity service, and on-call operations team.

Analyze:

1. Why is allowing the entire cluster CIDR insufficiently precise?
2. How should source/destination selectors avoid accidentally granting access to Pods with the same label in `development`?
3. What risk does label-edit permission create? How should the control plane mitigate it?
4. If a source Pod is compromised while its labels remain valid, what can still go wrong?
5. Which allow and deny test cases must be run after deployment?

**Comparison hints:**

- Use application labels **combined with a specific namespace** in the same policy peer item, selecting exact target Pods and TCP/5432. Ensure no other rules allow broader access.
- Enforce RBAC/admission controls on security-relevant namespaces and labels; prevent ordinary actors from self-assigning sensitive membership.
- Layer workload authentication or DB credentials, least-privilege DB roles, and app-operation limits. Valid labels do not make a compromised workload safe.
- Test valid production sources, staging/development sources carrying the same `app` label, non-group production Pods, wrong ports, newly autoscaled Pods, relabeled Pods, IdP/controller outages, and connections opened before access revocation.
- Watch CNI/firewall logs, policy/tag audit logs, certificate issuance/revocation events, and app/DB logs to determine root cause.

## 13. Identity- or Tag-Based Rule Review Checklist

- [ ] Clear assets, source principals, target services, and access purposes are defined.
- [ ] Cryptographically verified identities are distinguished from control-plane labels/groups.
- [ ] Permissions to issue identities, assign tags/labels, attach security groups, and edit policies are restricted.
- [ ] Policy enforces least privilege across source, destination, action, protocol, port, and environment.
- [ ] IP changes, autoscaling, node replacements, and role changes do not grant wrong access.
- [ ] Checked AND/OR logic, empty selectors, and additive policy effects per platform semantics.
- [ ] Segmented ingress/egress, managed DNS, and essential control flows are in place.
- [ ] Appropriate workload/user authentication; apps and databases still enforce business authorization independently.
- [ ] Verified CNI/firewall/proxy actually enforces rules, beyond config merely existing.
- [ ] **Allowed** and **denied** test cases executed, including post-relabeling and identity-revocation checks.
- [ ] Monitored membership changes, cert issuance/revocation, policy drift, and anomalous access.
- [ ] Assigned owner, review schedule, incident workflow, and rollback plan if policy causes disruption.

**Key takeaway:** **Identity-based rules** tie permissions to an authenticated principal; **tag-based rules** tie permissions to resource sets sharing metadata. Both let network policies adapt to dynamic infrastructure, yet security is achieved only when **identity sources, membership governance, and enforcement points are protected**, while maintaining application- and data-layer access controls.
