# Network Isolation

## Learning Objectives

After this lesson, you can:

- Explain **network isolation** and distinguish it from transport encryption, authentication, application authorization, and process isolation.
- Identify **trust boundaries**, network zones, assets, and data flows; describe who can connect where using **source – destination – protocol/port – direction – condition** rules.
- Design network segmentation, ingress/egress policies, and administrative connectivity following **least privilege**, **secure defaults**, and **defense in depth**.
- Analyze limitations of subnets, firewalls, security groups, Kubernetes NetworkPolicies, service meshes, and private endpoints; avoid treating "internal network" as synonymous with trusted.
- Identify risks of **lateral movement**, metadata service access, SSRF, egress exfiltration, fail-open configurations, and control bypass paths.
- Build a connectivity matrix, write illustrative policies, conduct negative tests, and evaluate residual risks before deployment.

## 1. What Is Network Isolation?

**Network isolation** is the design and enforcement of connectivity boundaries so that **only principals, services, or network zones that genuinely need to communicate can exchange traffic within a permitted scope**. The goal is not to leave systems completely disconnected, but to eliminate network paths unneeded by the business and limit propagation when a component is compromised.

In a web application, browsers need to call the public API, the API may need to call the database, background workers need to read object storage, and Internet users do not need direct connections to the database or admin systems. If everything runs on one flat network with an "allow all internal traffic" policy, compromising a low-sensitivity app can open paths to higher-value assets.

**Network isolation does not replace authorization.** An allowed TCP connection to a database does not mean the caller should read every table. Likewise, workload-level mTLS at the application layer does not guarantee that an administrative port exposed to the Internet has been blocked at the network layer.

> **Design principle:** Every connection path must have a defined business purpose, owner, and scope. Undeclared connections should be blocked; sitting inside an internal network does not automatically grant a service permission to call every other service.

### Simple Example

Suppose there are four components:

1. **Public API** receives user requests.
2. **Application worker** processes data asynchronously.
3. **Database** holds customer invoices.
4. **Admin plane** enables infrastructure maintenance.

A sound design exposes only the API through a controlled entry point, allows the API/worker to reach the database on only the required port, restricts the worker to reading object storage within its scope, and places the admin plane behind a dedicated access mechanism. The database does not need a public IP to fulfill this function.

## 2. Which Risks Does Network Isolation Reduce?

| Risk | Without Network Isolation | Effect of Properly Scoped Isolation |
| --- | --- | --- |
| **Lateral movement** | A compromised web service can probe and connect to many internal hosts/services | Leaves only truly necessary paths; shrinks reachable targets |
| **Direct data access** | DB, cache, or storage consoles may be reachable from untrusted networks | Blocks unauthorized connections before the application layer |
| **Data exfiltration via egress** | A compromised workload freely calls external servers to send data | Restricts egress destinations and monitors outbound connections |
| **SSRF** | API is tricked into requesting internal resources or metadata endpoints | Narrows egress paths and blocks sensitive destinations |
| **Attacks on admin services** | Debug, metrics, or database admin ports exposed on broad networks | Restricts admin sources, identities, and access paths |
| **Cross-zone incidents** | Firewall or shared-network changes impact all environments | Separates environments and blast radius by zone and workload |
| **Misconfiguration drift** | Test/production networks connect unexpectedly | Network policies and per-environment separation tests |

Network isolation reduces **reachability**, without guaranteeing that every request sent over an allowed connection is safe. An API must still authenticate, authorize at the object level, validate inputs, and handle errors safely.

## 3. Distinguishing Levels of Isolation

"Network isolation" is a collection of multiple controls, not a single on/off switch.

| Level / Mechanism | Typically Controls | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **VPC/VNet, subnets, route tables** | Address space and routing between networks | A private subnet alone does not prove all inter-workload connections are denied |
| **Firewalls, ACLs, security groups** | Source, destination, port, protocol, traffic direction per platform capabilities | Does not check business permissions or end-user rights per object |
| **Host firewall** | Inbound/outbound connections on a single host or interface | Does not replace process or DB authentication |
| **Kubernetes NetworkPolicy** | Permitted connections between pods/namespaces or CIDRs/ports when CNI supports it | Does not always apply to `hostNetwork`, node traffic, or every external connection type |
| **Service mesh, mTLS, L7 policy** | Workload identity, encryption, and service-layer policies | Insufficient if sidecar bypass paths or uncontrolled ports remain open |
| **Private endpoints / service endpoints** | Dedicated path to provider-managed services, depending on configuration | Does not by default deny public endpoints or replace service IAM |
| **Egress proxies, DNS policies** | Controls outbound connections, sometimes by hostname/URL | Standard L3/L4 firewalls do not fully understand domains or HTTP paths |
| **Microsegmentation** | Per-workload/application policies instead of broad networks | Still requires identity management, change control, and operational evidence |

**Note on firewalls:** some security groups are **stateful** (return traffic for permitted connections is tracked by connection state), while network ACLs may be **stateless** and require explicit return rules. Exact behavior depends on the platform; do not infer solely from tool names.

**Note on Kubernetes:** NetworkPolicy does not automatically take effect just because a YAML object was created. A network plugin/CNI enforcing that policy type is required. Support for egress, FQDN, traffic to nodes/hosts, Service NAT, or `hostNetwork` varies and must be verified on the deployment environment.

## 4. Start from Assets, Data Flows, and Trust Boundaries

Before choosing firewall rules, identify:

- **Assets to protect:** invoice databases, secrets, object storage, production deploy privileges, admin APIs, logs with sensitive data.
- **Actors/workloads:** public clients, reverse proxies, APIs, workers, DBs, schedulers, CI/CD, operators, third-party services.
- **Channels and operations:** TCP to DB, HTTPS API calls, DNS, calls to cloud endpoints, health check and metrics paths.
- **Boundaries:** Internet ↔ ingress; ingress ↔ API; API ↔ DB; queue ↔ worker; workload ↔ cloud services; operations ↔ production.
- **Identity scope:** which service accounts use the connection, and impact if that identity is compromised.
- **Failure conditions:** backup routes, region failover, caches, VPNs, gateways, DNS, and policy engines being unavailable.

### Sample Architecture Diagram

```mermaid
flowchart LR
    U["Internet / customers"] -->|HTTPS 443| G["Public ingress / gateway"]
    G -->|HTTPS to API| A["API workload"]
    A -->|Permitted TCP 5432| D[("Private database")]
    A -->|Submit authenticated job| Q["Queue service"]
    Q -->|Valid messages| W["Isolated worker"]
    W -->|Scoped read/write| S[("Private object storage")]
    A -->|Policy-controlled outbound| E["Egress gateway"]
    W -->|Policy-controlled outbound| E
    E -->|Approved destinations| X["External services"]
    O["Authenticated operator"] -->|Dedicated admin access| M["Admin access plane"]
    M -->|Approved privileges| A
    M -->|Approved privileges| D
```

This logical diagram does not show full physical topology details. Some services like queues/storage are provider-managed; controls may involve private endpoints, IAM, and corresponding policies rather than a direct pod-to-pod connection.

Review questions:

1. If a stranger knows the database address, is there a **network route** from the Internet to the database?
2. If the API is compromised, can it connect to workloads beyond the required DB/queue?
3. Does the worker really need broad Internet egress, or just a few approved endpoints?
4. Is the admin access path truly separated from the public API?
5. Are there secondary routes bypassing the policy: VPN, peering, NAT, parallel private/public endpoints, failover?
6. If network policy fails to load or CNI lacks support, what is the actual default state?

## 5. Connectivity Matrix: From "Which Network Talks to Which" to Least Privilege

A sample matrix for an invoice workload:

| Source | Destination | Direction | Protocol / Port | Purpose | Policy |
| --- | --- | --- | --- | --- | --- |
| Internet | Public gateway | Ingress | HTTPS / 443 | Receive customer requests | Allow, via ingress protections |
| Internet | Database | Ingress | TCP / 5432 | No business need | **Deny** |
| Gateway | Invoice API | Internal ingress | HTTPS / declared API port | Forward requests | Allow by required identity/source |
| Invoice API | Database | Egress | TCP / 5432 | Query invoices | Allow exact DB, not entire subnet |
| Invoice API | Queue | Egress | TLS to queue endpoint | Enqueue business jobs | Allow by endpoint and IAM |
| Worker | Object storage | Egress | HTTPS / 443 | Fetch job files, write outputs | Allow exact endpoint/bucket/prefix per capability |
| Worker | Arbitrary Internet | Egress | Any port | No business need | **Deny** |
| Any laptop | DB Admin | Ingress | Any port | No business need | **Deny** |
| Admin access plane | DB administration | Designated channel | Per admin tool | Approved maintenance | Conditional allow, audited |
| API/worker | Trusted DNS resolver | Egress | DNS per real infrastructure | Resolve required names | Restricted allow |

To operationalize the matrix, each row should also add **owner, environment, corresponding rule, expiration if temporary, and test evidence**.

### Avoid Overly Broad Rules Instead of Narrow Targets

For example, allowing the API to reach the entire private `10.0.0.0/8` range on all ports because "it's all internal" creates a large attack surface. If the API only needs the DB, restrict to the **destination DB identity / security group / workload** or exact address set supported by the technology.

Conversely, locking all egress to one fixed IP of a cloud service with changing endpoints can break the app or push staff to reopen `0.0.0.0/0`. Choose appropriate mechanisms: private endpoints, service tags, egress gateways/proxies, workload identities, or domain-based controls if supported by the platform.

## 6. Ingress Isolation: Protecting Entry Paths

**Ingress** is traffic entering a workload or network zone. Important review questions:

- Which ports genuinely need to accept Internet requests? Are there unexpected public load balancers?
- Can application servers/origins be called directly via public IP, hostname, or debug ports?
- Do health/metrics endpoints expose sensitive data or control capabilities?
- Are databases, caches, message brokers, metadata services, and admin consoles restricted?
- Can internal APIs be called via private addresses over VPN/peering or from other compromised workloads?
- When using a WAF/gateway, does the backend verify workload identity and authorize resources rather than trusting headers from unverified sources?

### Separating "Public," "Application," "Data," and "Management"

A typical logical partitioning:

- **Public edge:** Internet ingress; appropriate TLS termination, rate limiting, input protections.
- **Application zone:** APIs and workers, not accepting default Internet inbound to every pod/instance.
- **Data zone:** private databases/caches/storage, accepting only designated connections.
- **Management zone:** admin tools and controlled access paths with strong auth, authorization, and auditing; separated from user paths.

These are **architectural labels**, not necessarily separate physical subnets for each zone. Boundaries can be enforced by cloud security groups, firewalls, workload policies, or multiple coordinated layers.

## 7. Egress Isolation: Reducing Outbound Exposure

**Egress** is traffic a workload initiates toward other resources or the Internet. Blocking inbound alone is not enough: if an API is compromised or has an SSRF bug, it can use egress to reach internal resources, metadata endpoints, or exfiltrate data externally.

### Egress Layers to Consider

1. **Approved destination inventory:** DB, queue, storage, DNS, and genuinely required provider APIs.
2. **Source restrictions:** which workload may call which destination, under which identity.
3. **Separating internal and Internet paths:** APIs use private endpoints where suitable; Internet traffic routes through an egress proxy/gateway if centralized policy is needed.
4. **Protecting metadata endpoints and privileged services:** use platform-appropriate metadata configuration mechanisms; never assume link-local addresses are safe for any process to call.
5. **Observability:** collect flow/log metadata and alert on unexpected connections, without logging tokens or sensitive payloads.
6. **Failure handling:** if the egress proxy fails, do not automatically fail over to an unrestricted Internet path just to complete tasks.

### Why DNS Filtering Alone Is Insufficient

A workload can connect directly to an IP address, use an alternate DNS resolver, tunnel via a proxy, or use another protocol. DNS policies help shrink attack surface, yet **cannot replace connection controls**. Conversely, IP-only firewalls struggle with endpoints whose addresses change; FQDN/HTTP inspection requires components with those capabilities.

Blocking all DNS can also break components. A default-deny policy needs an explicit list of **essential connections** such as resolvers, identity services, health checks, minimal telemetry, and approved cloud APIs; never turn operational needs into an excuse to open all egress.

## 8. Example Kubernetes NetworkPolicy Configuration

Suppose namespace `billing` contains pods `invoice-api` and `invoice-db`, and an ingress controller runs in namespace `ingress-system`. This is an **illustrative model**, not directly applicable verbatim to every cluster.

### Step 1 — Default-Deny Pod Ingress and Egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: billing
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy selects all pods in namespace `billing` and declares no `ingress` or `egress` allow rules. When the network plugin supports and enforces NetworkPolicy, selected pods become **isolated** in both directions per the NetworkPolicy model, except for traffic permitted by other co-applicable policies. **NetworkPolicies are additive across allow rules**; there is no standard priority "deny rule" overriding every allow rule.

### Step 2 — Allow API Only from Ingress Controller and to DB

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-traffic
  namespace: billing
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Ingress
    - Egress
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
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: invoice-db
      ports:
        - protocol: TCP
          port: 5432
```

Because `default-deny` above also selects `invoice-db`, granting **API egress to DB** alone is not enough for DB to accept connections: DB must also have a corresponding **ingress allow**.

### Step 3 — Restrict DB to Accept Only from API

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-db-ingress
  namespace: billing
spec:
  podSelector:
    matchLabels:
      app: invoice-db
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: invoice-api
      ports:
        - protocol: TCP
          port: 5432
```

**Important:** these are **minimal explanatory policies** and omit connections often needed in real deployments, such as DNS egress, queues/cloud APIs, metrics, health probes, init jobs, or special CNI-handled traffic. Add each justified allow rule per the connectivity matrix and test in a representative environment.

**Common traps to watch out for:**

- A `podSelector` without `namespaceSelector` generally selects pods **in the policy's own namespace**. To select another namespace, structure both selectors correctly in YAML; indentation mistakes can change how selectors combine.
- NetworkPolicy neither encrypts traffic nor authenticates end users. Allowing TCP 5432 does not equate to SQL authorization.
- Paths traversing Services, NodePorts, ingress controllers, NAT, or `hostNetwork` can introduce discrepancies between observed source addresses and expected selectors. Test on the actual CNI and infrastructure.
- If using a service mesh, test mTLS, authorization policies, and **sidecar bypass paths** rather than merely checking YAML existence.
- Multiple co-applicable policies take the **union** of allow paths; adding one permissive policy can reopen paths the team thought `default-deny` blocked.

### Systematic Testing After Declaring Policies

In staging with synthetic data, verify:

- The ingress controller can actually reach the API.
- API pods can reach the DB on the required port.
- A pod lacking the `invoice-api` role cannot reach the DB.
- The API cannot connect to admin pods or unapproved Internet targets.
- DNS and mandatory services still function **after explicit rules are added**.
- If the CNI lacks enforcement support, tests must **FAIL** and never report that the policy protects the cluster.

Read-only inventory commands like the following can be used (adjust namespace per environment):

```bash
kubectl get networkpolicy -n billing
kubectl describe networkpolicy -n billing
kubectl get networkpolicy -n billing -o yaml
```

**Warning:** listing policies verifies only **declarations**, not network behavior. Positive/negative connectivity tests using authorized probe pods in a test environment and observing real network behavior are required—do not rely solely on `kubectl get` output.

## 9. Cloud Network Isolation: Subnets Are Not Enough

In cloud environments, layers typically work together:

- **Routes/subnets:** restrict flows between zones and inbound/outbound connectivity.
- **Security groups/firewalls:** open only required source–destination ports; restrict egress as well where possible.
- **Private endpoints:** prefer dedicated paths to required services per provider configuration.
- **Identity/IAM:** restrict which services or principals can read/write data once connected.
- **Control plane:** restrict who or what can alter security groups, routes, ingress, VPNs/peering.
- **Observability:** detect policy changes, anomalous traffic, and expiring exceptions.

For instance, a database in a "private subnet" may still be reachable from hundreds of workloads in the VPC if its SG allows the entire internal CIDR. The word "private" does not prove **workload-to-workload** isolation.

### Common Pitfalls

| Configuration / Assumption | Why It Is Risky | Review Direction |
| --- | --- | --- |
| `0.0.0.0/0` for DB ingress | Entry path wider than needed | Restrict source to exact tasked app workloads |
| All workloads allowed `0.0.0.0/0` egress | One compromised process can reach huge numbers of targets | Restrict per workload, private endpoints, egress gateways |
| "Every service inside the VPC is trusted" | Compromised accounts or workloads can move laterally | Segment and authenticate workloads, enforce distinct authorization |
| Public and private endpoints coexist | Public path can bypass private controls | Inspect public access status, routes, and real IAM |
| Staging network connects unrestricted to production | Test tools/credentials can reach real assets | Separate environments and accounts/identities |
| Peering/VPN added without review | Opens bypass paths into supposedly isolated networks | Inventory routes, ACLs, owners, and expirations |
| Manual policy edits without audit | Overly open rules tend to persist | Manage via IaC, change reviews, and drift detection |

**Note:** a narrow `allow` policy at one layer can be widened by another layer or by an alternate path bypassing expected controls. Evaluate the **end-to-end path**, not a single config snapshot.

## 10. Isolation Does Not Mean Zero Trust or Total Data Protection

The **zero trust** model treats network location as insufficient proof of trust. An internal request must still satisfy identity, privilege, and context requirements. Network isolation complements that mindset without replacing it.

| Control | Scope |
| --- | --- |
| NetworkPolicy/SG | Can a connection be opened from source to destination per network policy? |
| Workload identity/mTLS | Is the connecting component a trusted workload and is the channel protected? |
| Business authorization | Does the requester have permission to read/modify that specific document in the tenant? |
| IAM/DB role | Which infrastructure/data actions can the machine identity perform? |
| Audit and rate limits | Can anomalous behavior be detected, throttled, and investigated? |

If the invoice API can connect to the database yet uses a SQL account able to drop all data, network isolation has not solved **least privilege** at the DB layer. Conversely, a narrow DB role limits damage if a network path is breached, yet never justifies exposing the DB to the Internet.

Also distinguish **network isolation**, **process/container isolation**, and **per-tenant data isolation**. Pods in separate namespaces may have blocked traffic while still sharing a host; two tenants in one DB may still need row-level authorization and proper encryption. Never assume one isolation type automatically provides another.

## 11. Threat Modeling: Testing Attack Paths and Bypass Paths

Consider a scenario where a public API is compromised via an input-handling bug. The attacker tries to expand impact:

```mermaid
flowchart TD
    A["Attacker controls API process"] --> B{"Network paths to DB / admin / Internet?"}
    B -->|DB allowed| C["Attempt to use API's DB credentials"]
    B -->|Admin blocked| D["Cannot connect directly to admin"]
    B -->|Egress blocked| E["External exfiltration channels reduced"]
    C --> F{"Does DB role exceed API's job?"}
    F -->|Yes| G["Blast radius can be large"]
    F -->|No| H["Impact bounded by DB authorization"]
    E --> I["Still must detect and constrain abuse of valid paths"]
```

This diagram is not a detailed exploit script; it helps designers **assess consequences after one layer has failed**. Network isolation cuts unneeded lateral and egress paths, while IAM and application authorization guard remaining permitted connections.

### Threat – Control – Evidence Matrix

| Scenario | Gap | Control | Required Evidence |
| --- | --- | --- | --- |
| Compromised workload connects to admin port | Application zone routes to admin plane | Block application → admin, separate management | Probe connection blocked, rule audit |
| Unrelated pod calls DB directly | Broad namespace/subnet allow | Allow exact target workload label/SG and port | Valid pod passes; unrelated pod fails |
| Worker exfiltrates data to external endpoint | Broad Internet egress | Default deny + allowlist/proxy | Connections to unapproved destinations blocked |
| SSRF accesses internal metadata | Workload egress reaches sensitive endpoint | Metadata-blocking mechanism, egress and credential limits | Simulated request cannot reach asset |
| Legacy ingress bypasses WAF/policy | Alternate public origin/route exists | Lock down origin, unify authn/authz | Alternate routes do not weaken controls |
| Failover invalidates policies | Backup region configured differently | Pre-failover testing, consistent configs | Negative tests pass in both regions |
| CNI does not enforce NetworkPolicy | YAML exists but traffic flows freely | Verify CNI and flow data | Real tests confirm isolation |
| Temporary rule opened and forgotten | No owner or TTL on exceptions | Approval, expiration, audit, drift checks | Nothing stays open past expiration |

A blocked connection does not mean an attacker cannot harm the system through **another legitimate path**, such as calling an allowed API with unauthorized parameters. Pair network isolation with **complete mediation** and **non-bypassability** on every path to the asset.

## 12. Testing Network Isolation: Beyond Reading Policies

### 12.1. Responsible Verification Workflow

1. **Define scope:** test environment, identities, workloads, and addresses authorized for testing; use synthetic data.
2. **Gather allow/deny matrix:** source, destination, protocol/port, path, and expected evidence.
3. **Positive tests:** required business connections actually succeed.
4. **Negative tests:** connections outside the matrix are blocked; test ingress, egress, and lateral paths.
5. **Alternate-path tests:** origin IP/hostname if any, private/public endpoints, VPN/peering, CDN, failover within authorized scope.
6. **Failure-state tests:** DNS/proxy/policy/CNI outages; no opening network paths via retry/fallback.
7. **Observe and reconcile:** flow logs, application results, effective rules, route tables, CNI enforcement, IAM, and backup networks.
8. **Record residual risks:** owners, exceptions, expirations, and unverified flows.

### 12.2. Sample Positive/Negative Test Matrix

| ID | Source → Destination | Scenario | Expected Result |
| --- | --- | --- | --- |
| N01 | Internet → gateway:443 | Access valid public endpoint | **Allow** through designed ingress |
| N02 | Internet → database:5432 | Unintended direct connection | **Block** |
| N03 | Gateway → invoice API | Valid request from ingress | **Allow** within defined scope |
| N04 | Invoice API → invoice DB:5432 | Permitted business query | **Allow** connection; SQL still requires separate privilege |
| N05 | Non-invoice-API pod → DB:5432 | Simulated lateral movement | **Block** |
| N06 | Invoice worker → arbitrary Internet | Egress not in allowlist | **Block** |
| N07 | Worker → approved object storage | Valid job | **Allow**, IAM still limits permissions |
| N08 | Public client → admin plane | No authorized admin path | **Block** |
| N09 | Invoice API → unneeded metadata endpoint | Lab-scoped SSRF simulation | **Block** at appropriate layer |
| N10 | Failover API → DB/admin | Regional failover | Allow needed connections, block out-of-matrix paths |
| N11 | NetworkPolicy present but CNI non-enforcing | Misconfiguration check | **Security FAIL**, never report success |
| N12 | Unintended permissive rule update | Regression test | Drift alert and negative test fails |

**Describing results:** "Block" may manifest as timeout, connection refused, or deny depending on platform enforcement. Do not treat one specific network error code as the sole criterion; reconcile against policies and real behavior. "Allow" at the network layer confirms only connectivity, not that SQL commands or API calls are business-authorized.

### 12.3. Failure and Fallback Configuration Testing

Specifically check:

- **Missing policy:** if the tool fails to apply policies, does the environment default to allowing all connections?
- **DNS failure:** does the app fall back to IP targets or proxy paths outside the allowlist?
- **Egress gateway failure:** does it fall back to NAT or direct Internet connectivity?
- **Failover region:** do network ACLs, SGs, peering, private endpoints, and IAM have equivalent scope?
- **Node/hostNetwork:** can workloads traverse network paths not managed as expected by standard NetworkPolicies?
- **Policy updates:** is there an over-broad open window during policy updates, or additive policy conflicts?

**Fail secure** in network isolation means lacking connectivity evidence never opens everything up. For real infrastructure incidents, prepare safe operational and rollback plans; never automatically open `0.0.0.0/0` when a service misbehaves.

## 13. Practical Exercise: Designing Isolation for an Invoice Service

**Context:** A multi-tenant invoice system includes public ingress, API, report-export worker, PostgreSQL database, object storage, and an admin portal. Currently all workloads share one VPC; security groups allow connections from the entire VPC CIDR to all internal ports, and API/worker have arbitrary Internet egress. The database has no public IP, yet any internal workload can reach port 5432.

### Tasks

1. **Draw network zone diagrams** marking boundaries for Internet → ingress, ingress → API, API/worker → data, workload → Internet, and operator → admin.
2. **Build a minimal connectivity matrix** with at least eight rows: valid paths and paths that must be blocked. Explain why "private DB" is not enough.
3. **Propose policies for API and worker:** who may call the DB, who accesses storage, which egress is truly needed, how DNS and queues are handled.
4. **Design tests** including one positive API → DB test and at least four negative tests: unrelated pod → DB, Internet → DB, worker → unapproved external target, API → admin.
5. **Simulate impact if the API is compromised:** which paths can the attacker still reach? Which IAM/authorization layers must hold even with network isolation?
6. **Identify bypass and failure paths:** peering/VPN, region failover, public storage endpoints, emergency admin access, non-enforcing CNI.
7. **Write acceptance criteria** and residual risks for the change prior to production deployment.

### Solution Guidance

- Only **ingress** accepts HTTPS from the Internet; DB needs no public route and SG/NetworkPolicy accepts only approved workloads on the exact port.
- API has egress to DB, queue, and genuinely required endpoints. Worker may not need DB access but needs object storage/queue; never grant broad Internet egress merely for convenience.
- Admin paths use separate identities and entry points with audit; never open to all workloads inside the VPC.
- NetworkPolicy/SG must be verified with a **combination of positive and negative tests**, including a compromised or non-allowlisted-label workload.
- Network privileges do not replace SQL/IAM privileges. An API able to reach the DB must still use a task-scoped DB role and maintain per-tenant authorization in the app or DB per design.
- Residual risks include the API abusing allowed connections, NAT/CNI discrepancies, unintended private/public links, and untested failover configs.

**Sample acceptance criteria:** mandatory business connections pass; unauthorized connections are blocked; no unapproved direct-origin or admin paths exist; anomalous egress is detected; DB/IAM privileges are scoped to tasks; every exception has an owner and expiration.

## 14. Pre-Deployment Network Isolation Checklist

- [ ] Enumerated assets, workloads, trust boundaries, and ingress, egress, lateral, admin, and failover paths.
- [ ] Connectivity matrix lists source, destination, port/protocol, business justification, owner, and evidence.
- [ ] Internet reaches only approved public endpoints; DB, cache, queue, and admin never accidentally expose public ports.
- [ ] Internal workloads are not trusted by default; only task-required connections allowed per least privilege.
- [ ] Default configs block unneeded paths, never opening all ports/CIDRs when dependencies fail.
- [ ] Restricted **both ingress and egress**, including outbound Internet, metadata services, and external services.
- [ ] Administrative paths separated, with strong authentication, task-scoped authorization, and audit.
- [ ] VPC/subnet/route/SG/ACL/NetworkPolicy rules evaluated end-to-end; never rely solely on the word "private."
- [ ] For Kubernetes, confirmed CNI enforces NetworkPolicy; checked pod/namespace selectors, `hostNetwork`, Service/NAT, and additive policies.
- [ ] DNS, health checks, identity services, and essential operational paths have explicit allows without breaking legitimate functions.
- [ ] Egress proxies, private endpoints, storage IAM, and workload identities verified per platform capabilities.
- [ ] Network isolation is not used to replace object-level authorization, database roles, MFA/mTLS, or input validation.
- [ ] Tested positive and negative paths, including direct origin, unauthorized workloads, arbitrary egress, admin, and failover.
- [ ] Tests verify **actual behavior**, not just YAML presence or diagram drawings.
- [ ] Drift detection covers configs, peering/VPN changes, permissive policies, and expired exceptions.
- [ ] Unverified paths marked `UNKNOWN`, with owners, priority, and remediation criteria before release.

## Conclusion

**Network isolation** restricts connectivity among components to shrink the attack surface, block unnecessary paths, and limit **blast radius** when a workload is compromised. Effective design begins from data flows and trust boundaries, implements **default deny with need-based allows**, covers both ingress and egress, protects administrative paths, and tests failover routes. Network isolation works best when combined with **least privilege, complete mediation, non-bypassability, secure defaults, fail secure, and defense in depth**: the network opens only the required paths, while identity, data, and actions remain authorized where used.
