# When Are Custom Network Controls Needed?

## 1. Core Question: Should You Build Your Own Network Control Layer?

A **custom network control** is a traffic-control, connectivity-privilege, or network-policy mechanism **bespoke-designed or extended** to solve requirements that built-in capabilities cannot adequately meet. It can be as simple as a controller syncing policies from a trusted workload inventory, or as complex as a gateway plugin, policy decision service, or custom data-plane enforcement component.

In the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, the question is not just “can we write the code?”, but:

> **Which risk remains unaddressed by a supported control, at which trust boundary, and does the value of customization outweigh all the costs, latent bugs, and operational obligations it introduces?**

For instance, firewalls already support restricting connections by subnet and port. If the requirement is “GUEST zone cannot reach the database,” standard segmentation policies likely suffice. Yet if the requirement is “only workloads with verified service identities and active business authorization may invoke a sensitive API; policies shift with transaction state,” an L3/L4 ACL cannot express that. Then evaluate **application/API gateway authorization**, policy engines, service identities, or supported extensions before writing custom components.

**Guiding conclusion:** *default to standard, supported, verifiable mechanisms*. Customize only when a proven gap exists, safe rollout exists, and the organization can sustain long-term ownership.

### Learning Outcomes

- Distinguish custom configs, policy-as-code, extensions/plugins, and building an enforcement component from scratch.
- Identify criteria indicating when to—and when **not** to—customize.
- Analyze trust boundaries, enforcement placement, identities, data/control/management planes, and backup paths.
- Evaluate security, performance, availability, observability, dependencies, and lifecycle costs.
- Design acceptance tests, canaries, rollbacks, failure handling, and change governance.
- Write an Architecture Decision Record (ADR) with rationale, alternatives, and review triggers.

## 2. Distinguishing “Custom” Across Different Tiers

Not every enterprise-specific policy constitutes a **custom network control** requiring new software development.

| Tier | Approach | Example | Operational burden |
| --- | --- | --- | --- |
| **0 — Standard config** | Use vendor-supported features | Firewall ACLs, security groups, NetworkPolicy, VPN policies | Lower if policies stay simple and governed |
| **1 — Policy-as-code** | Generate, review, deploy standard configs from trusted data | Terraform/IaC, GitOps, rule templates, config validation | Automation logic needed, yet relies on supported data plane |
| **2 — Integrate existing policy/identity** | Use supported APIs/hooks/authorization services | Gateway calling external authz, NAC pulling IdP groups | Must manage latency, availability, caching, and versions |
| **3 — Plugin or extension** | Write a module inside an enforcement point's supported interface | Proxy filter, WAF rule extension, service-mesh extension | Must manage compatibility, fault isolation, release cycles |
| **4 — Custom controller/orchestrator** | Generate and push policies to standard PEPs | Controller syncing asset identities into rules via API | Risk of distribution bugs and over-privileged controllers |
| **5 — Custom enforcement/data plane** | Build custom proxy, packet filter, eBPF program, or gateway | Custom packet filtering or stateful policy enforcement | Highest: correctness, throughput, bypasses, kernel/runtime, HA |

Higher tiers demand exponentially stronger verification—especially around **network parsers, connection state, concurrency, memory safety, policy conflicts, protocol evolution, and failover**. Never leap from a slightly non-standard requirement straight to writing a new firewall or proxy.

### 2.1. Three Frequently Confused Concepts

1. **Custom policy:** custom rules running on an existing engine; does not alter packet processing.
2. **Custom policy controller:** software deciding and distributing rules while standard firewalls/gateways/CNIs enforce.
3. **Custom enforcement:** software directly permitting, denying, routing, or transforming traffic. This demands the strictest safety and operational scrutiny.

For example, a controller syncing authorized host inventories into security groups is **control-plane** customization while packet filtering remains **cloud security groups**. It is not equivalent to writing a kernel packet filter.

## 3. Before Choosing Tools, Define Trust Boundaries and Requirements

Suppose an architecture spans these zones:

~~~mermaid
flowchart LR
    E[Internet / users] --> G[WAF / API gateway]
    G --> A[Order service]
    A --> P[Payment service]
    P --> D[(Payment database)]
    C[Contractor VPN] --> F[Segmentation firewall]
    F --> A
    I[IdP / Workload identity] -. Issue identity .-> G
    I -. Issue identity .-> A
    I -. Issue identity .-> P
    M[Management plane] -. Manage policy .-> G
    M -. Manage policy .-> F
~~~

Boundaries to map before deciding on customization:

| Boundary | Question | Native controls to consider first |
| --- | --- | --- |
| Internet → Gateway | Who calls the API; which requests must be blocked? | TLS, identity, WAF/gateway policies, rate limits |
| Gateway → Application | Which headers/identities are trusted; can the gateway be bypassed? | Backend auth, network allowlists, mTLS, trusted proxies |
| Order → Payment | Which workload may invoke which actions? | mTLS/workload identity and application authorization |
| Payment → Database | Which service holds read/write rights to which tables? | Network segmentation and DB least privilege |
| Contractor → APP | Which subnets and ports may VPN users reach? | Identity-aware access, ACLs, device posture |
| Operator → Management | Who may edit rules, secrets, or certificates? | PAM, MFA, scoped IAM, auditing, approvals |

**If existing control points express the requirement adequately, there is no justification to customize.** Conversely, if a gap exists—like business-privilege policies an L3/L4 firewall cannot comprehend—place enforcement at the API/application or a gateway capable of verifying that context.

### 3.1. Identify the Exact Decision Type

- **L3/L4 reachability:** can connections open between zones/IPs/ports?
- **Identity-based access:** which user, workload, or device may call?
- **L7 action authorization:** which route/method and object operation is permitted?
- **Content inspection:** which requests or payloads must be detected/restricted?
- **Egress/data boundary:** which data may travel to external services?
- **Availability policy:** at which layer are load caps, quotas, or abuse limits enforced?

A policy allowing TCP/443 cannot decide whether a user may view someone else's invoice. **A custom L3 firewall cannot fix an application-layer authorization flaw.**

## 4. Conditions That Can Justify a Custom Network Control

Customization warrants consideration when **several of the following hold together**, not merely for convenience:

| Condition | Evidence needed | Valid example |
| --- | --- | --- |
| **Genuine capability gap** | Surveyed standard features, APIs, and plugins; tested and proved missing | Engine enforces IP-only while policy requires verified workload identity |
| **Significant risk** | Threat model, business assets, and impact if uncontrolled | Connections to payment systems needing finer granularity than default policies |
| **Boundary-specific context** | Exact data PEP needs and whether sources are trustworthy | Rules combining mTLS principal with IdP-provided active authorization state |
| **Unsolvable via configuration at proper layer** | Checked apps, IAM, gateways, firewalls, CNIs, and supported policies | Proprietary device protocol unsupported by required policy engines |
| **Clear compliance/audit demand** | Mapped controls to obligations and acceptance tests | Mandatory auditing and denies based on verified attributes |
| **Org capacity to build and operate** | Named owners, reviewers, CI/CD, on-call, support/rollback | Platform team supporting the policy service 24/7 |
| **Testable safely** | Lab, staging, canary, traffic replay, fault injection, representative data | Pre-production testing of both privileges and networking |
| **Measurable long-term benefit** | Compared total cost, residual risk, turnaround, and agility | Controller replacing error-prone manual configs across many accounts |

**Reasonable example:** an enterprise runs thousands of ephemeral workloads with verified inventories and needs egress policies tied to service identity. Building a controller syncing policy via vendor APIs can make sense **if** native engines lack equivalent identity-based controls—while managing update lag, sync errors, and controller privileges.

**Unreasonable example:** writing a custom packet filter solely to block inbound TCP/22 from the GUEST network when the existing firewall already supports testable ACLs.

## 5. When to Avoid Custom Development

| Red flag | Why it is a warning |
| --- | --- |
| “Just add a quick feature” with no threat model | Unknown whether code-introduced risk exceeds benefits |
| Standard mechanisms already satisfy needs | Creates duplication and another system to patch/monitor |
| Wants to skip auth or logging for performance | Trades away core security to optimize a symptom |
| No post-release owner/on-call | Data-plane bugs or expired certs go unowned |
| Cannot test failure modes | High risk of sweeping outages if policy/KMS/IdP drops |
| Unclear whether traffic actually traverses the PEP | Produces security theater while traffic bypasses it |
| Supports only IPv4/TCP while infra runs IPv6, UDP/QUIC, or tunnels | Leaves an architectural bypass |
| Relies on unsupported APIs/private hooks | Vendor upgrades can break behavior unexpectedly |
| Handles sensitive data without privacy/key models | New control concentrates credentials and payloads |
| Lacks migration/rollback paths | Traps org in bespoke tech or breaks recovery |

A policy routing “all traffic through a homegrown proxy” is suspect if the proxy lacks HA, observability, TLS verification, protocol robustness, capacity, and incident runbooks. Use a supported gateway, extending only at **necessary hooks**, rather than rewriting connection handling from scratch.

## 6. Decision Tree: From Requirements to Execution

~~~mermaid
flowchart TD
    A[State trust boundaries and required policy] --> B{Supported native mechanism exists?}
    B -->|Yes| C[Use standard config / IaC and test]
    B -->|No or insufficient| D{Control fits better at another layer?}
    D -->|Yes| E[Shift enforcement to app, IAM, or gateway]
    D -->|No| F{Supported API/extension available?}
    F -->|Yes| G[Integrate or write a minimal plugin]
    F -->|No| H{High risk and org has build/ops capacity?}
    H -->|No| I[Redesign / upgrade product / formally accept risk]
    H -->|Yes| J[Evaluate custom controller or enforcement]
    J --> K{Tests, observability, HA, and rollback ready?}
    K -->|No| I
    K -->|Yes| L[Isolated PoC, review, and ADR before production]
    C --> M[Measure effectiveness and revisit]
    E --> M
    G --> M
    L --> M
~~~

This diagram guides decisions, not an automated algorithm. Sometimes an enterprise rightly changes requirements or switches products because **customization is too risky**—a completely valid architectural outcome.

## 7. Separating Policy Decision from Policy Enforcement

A custom control should clearly separate three roles:

1. **Policy Administration Point (PAP):** defines, reviews, approves, and publishes policies.
2. **Policy Decision Point (PDP):** evaluates facts and decides allow/deny/limit per policy.
3. **Policy Enforcement Point (PEP):** executes decisions on requests/flows.

~~~mermaid
flowchart LR
    O[Owner / GitOps / Approval] --> PAP[Policy administration]
    PAP -->|Versioned policy| PDP[Policy decision service]
    ID[Identity / Inventory] -->|Trusted context| PDP
    S[Client / Workload] --> PEP[Gateway / Firewall / CNI]
    PEP -->|Decision request| PDP
    PDP -->|Allow / Deny + TTL| PEP
    PEP --> D[Protected target]
    PEP -. Decision audit .-> L[SIEM / Logs]
    PDP -. Policy + reason audit .-> L
~~~

**Questions to answer:**

- Where does the PEP obtain **trusted identity**? Self-asserted caller IPs/headers or verified mTLS/tokens/sidecars?
- Does the PDP have sufficient context, or must it access other sensitive data stores?
- Which policies cache, for how long, and can caches go stale upon revocation?
- Who can modify policies, what is the source of truth, and how do versions distribute?
- If the PDP, IdP, management network, or clocks fail, how does the PEP behave?
- Can the PEP be bypassed via direct-to-origin, alternate routes, IPv6, internal service VIPs, or failover?

**Never trust client-supplied headers** as identity unless a proxy verified and normalized them. When access depends on a principal, verify it at the enforcement point rather than trusting a raw string in a request.

### 7.1. Place Decision Logic at the Right Layer

A packet-level firewall sees IPs/ports, not users, HTTP methods, or tokens inside TLS. An HTTPS-terminating gateway sees requests yet lacks L3 routing control across the VPC. An application knows transaction owners yet sees no traffic bypassing it. **Never design policies relying on data the PEP cannot actually verify.**

## 8. Selecting Where to Place a Custom Control

| Placement | Suited for | Limits and risks |
| --- | --- | --- |
| Firewall/ACL engine with plugin | L3/L4 reachability, NAT, select stateful policies | Hard to parse encrypted payloads; appliance compatibility |
| Gateway / reverse proxy | HTTP routes, rate limits, token validation, external authz | Sees only gateway-routed traffic; direct-origin bypass |
| Service mesh / sidecar | Workload identity, service-to-service policy | Sidecar coverage, cert lifecycle, ambient/dataplane semantics |
| CNI/eBPF/network policy | Pod/workload reachability, platform-level network identity | Kernel/CNI compatibility, statefulness, verifier/runtime debugging |
| Application authorization | Object/order permissions, business actions | Cannot replace blocking traffic outside the app |
| Cloud IAM/policy automation | Resource/config rights and inventory-driven updates | Control-plane over-privilege, eventual consistency, IAM blast radius |
| Egress proxy / DNS policy | Restricting outbound targets, protocol-aware egress | Dynamic CDN IPs, DoH/DoT, TLS, alternate-path bypass |
| NAC / Wi-Fi controller | Device onboarding, identity-based roles/zones | Does not replace per-request authz or microsegmentation |

In some environments, **native features already cover the enforcement point**; writing plugins only adds complexity. Elsewhere, one policy spans multiple PEPs (edge gateway and CNI), demanding synchronized versions, semantics, and enforcement authority.

### 8.1. Do Not Forget Forward and Return Paths

Requests may cross CDN/WAF, reverse proxies, service meshes, and backends—each holding separate TLS/TCP sessions. Return paths can diverge via ECMP, policy routing, NAT, or VPN failover. A stateful control on one interface might **miss one direction**. Model explicitly:

~~~text
Source → [Boundary/PEP A] → NAT/VPN → [PEP B] → Proxy → Service
Source ← [Return PEP ? ] ← NAT/VPN ← [Return path] ← Service
~~~

Edge rules rarely protect pod-to-pod internal connections or direct-to-origin paths. Inspect routes, bypasses, and TLS termination points before claiming full flow coverage.

## 9. Threat Modeling Custom Controls Specifically

Building a new control introduces both **a trusted component** and **a new attack surface** into the architecture.

| Risk category | Scenario | Required mitigation |
| --- | --- | --- |
| **Identity spoofing** | Caller injects a header claiming admin identity | PEP derives principal from trusted auth; strips untrusted headers |
| **Authorization bypass** | Overbroad matching rules, missing final deny | Negative test cases, least privilege, explicit deny semantics |
| **Parser/protocol ambiguity** | Proxy and backend parse requests differently | Use supported parsers; test normalization/canonicalization |
| **Policy conflict** | Overlapping rules with unclear precedence | Define ordering/semantics, static checks, reviews |
| **Policy tampering** | Controller or CI/CD edits policies unchecked | Signed/approved policies, RBAC, audit, separation of duties |
| **Stale identity/cache** | Revoked privileges stay cached as allow | Bounded TTLs, invalidation, revocation tests, explicit expiry |
| **DoS/resource exhaustion** | Slow per-request PDP lookups or log floods | Targeted caching, quotas, backpressure, bounded resources |
| **Availability failure** | PDP/IdP/KMS drops and stalls PEPs | Documented fail modes, HA, circuit breakers, recovery drills |
| **Protocol bypass** | Control inspects IPv4/TCP only, ignoring UDP/QUIC or IPv6 | Coverage matrix and default deny on unsupported paths |
| **Observability gap** | Unclear which rule allowed or denied | Decision IDs, policy versions, principals, reason codes |
| **Sensitive data leakage** | PDP/logs store tokens, payloads, internal IPs | Data minimization, redaction, encryption, retention caps |
| **Update/rollback errors** | Partial rollouts leave nodes with mismatched policies | Version pinning, canaries, staged rollouts, consistency checks |
| **Supply chain risk** | Compromised plugin or dependency | SBOM, dependency reviews, signed artifacts, update pipelines |

Never write custom data-plane code without strong capability in **memory/resource safety, concurrency, malformed traffic, and failover**. A vulnerability inside a custom firewall/proxy can introduce greater risk than what it was built to stop.

## 10. Minimum Technical Requirements for Design

Before building, produce a testable specification:

### 10.1. Functional Requirements

- **Decision inputs:** identity, asset, zone, resource, and context data sources.
- **Decision outputs:** allow/deny/limit plus reason codes; document any routing/transforms.
- **Policy semantics:** defaults, precedence, expiration, overrides, conflicts, and exceptions.
- **Scope:** IPv4/IPv6, TCP/UDP, TLS/QUIC, east–west/north–south, management traffic.
- **Identity verification:** client principal, workload identity, token/cert checks, replay defenses if needed.
- **Bypass protection:** no traffic paths circumvent the PEP or equivalent PEPs.
- **Audit:** every sensitive decision logs traceable references and policy versions.

### 10.2. Non-Functional Requirements

| Attribute | Mandatory question |
| --- | --- |
| Latency | How much p95/p99 overhead is tolerable on request paths? |
| Throughput | How many req/s, flows/s, packets/s, and concurrent sessions? |
| Availability | SLA/SLO, dependency-outage behavior, HA/failover design? |
| Scalability | When workloads scale manifold, do PEP/PDP scale cleanly? |
| Security | Who edits policies, reads logs, decrypts traffic, issues tokens? |
| Correctness | Which test cases validate new policies and rule combinations? |
| Rollback | Can prior safe policies restore quickly and safely? |
| Upgrade | Do plugins remain compatible across vendor/CNI/kernel/mesh updates? |
| Maintainability | Are owners/on-call, runbooks, observability, and dependency lifecycles set? |
| Compliance/privacy | What data is collected, and how are retention, masking, and audits handled? |

Set **latency and resource budgets** from measured baselines, not guesses. For instance, external authz lookups need hard timeouts: unbounded waits stall request paths while overly long caches ignore revocations.

## 11. Example: Customizing Policy Without Writing a Custom Firewall

Suppose an enterprise wants only **workloads with valid identities and unexpired authorization status** to call a payment service. L3/L4 firewalls lack business-privilege awareness, yet the existing gateway supports external authorization.

The design can layer:

1. At the **network boundary**, security groups or NetworkPolicies permit only gateway → `payment-service`.
2. At the **identity boundary**, the gateway verifies mTLS principals or tokens from trusted issuers.
3. At the **application boundary**, an external authz service evaluates subject/resource/action permissions.
4. `payment-service` **still** verifies business authorization independently rather than trusting a self-asserted header.
5. Decisions log request ID, policy version, and reason code.

Conceptual policy format (**not configuration for any specific vendor**):

~~~yaml
policy_id: payment-api-authorize-v1
boundary: gateway-to-payment
default_effect: deny
rules:
  - effect: allow
    subject:
      workload_identity: order-service
    resource:
      api: payment-service
      action: create-payment-intent
    conditions:
      token_audience: payment-service
      authorization_status: active
      authorization_max_age_seconds: 60
audit:
  include:
    - request_id
    - verified_principal
    - policy_version
    - decision
    - reason_code
  exclude:
    - raw_access_token
    - sensitive_payload
~~~

**Crucial point:** this only specifies intent. Real deployment requires confirming PDP schemas, principal authentication, authorization state checks, trusted clocks, timeouts, caching, and enforcement points. If `authorization_status` comes straight from a client unverified by the gateway, this rule **protects nothing**.

### 11.1. Why Not Replace This with an IP Allowlist?

Workloads change pod/instance IPs during autoscaling; many workloads share NATs or gateways. IP allowlists help **shrink reachability**, yet cannot replace identity verification and business-action authorization. Sound designs pair standard network policies with authentication/authorization at the proper layer.

## 12. Policy Lifecycle: Not Just Writing Rules, Governing Changes

A custom control requires a lifecycle from request through expiration:

~~~mermaid
flowchart TD
    A[Business owner states requirement] --> B[Threat model + policy spec]
    B --> C[Security and service owner review]
    C --> D[Static validation and unit tests]
    D --> E[Integration test with real PEP/PDP]
    E --> F[Canary + monitoring + stop conditions]
    F --> G{Meets acceptance without adverse impact?}
    G -->|No| H[Rollback and investigate]
    G -->|Yes| I[Controlled rollout]
    I --> J[Observability, drift detection, recertification]
    J --> K[Modify / revoke / expire exceptions]
    K --> B
~~~

### 12.1. Source of Truth and Policy Delivery

Rules need **versions**, owners, rationale, review dates, and links to changes/ADRs. When pushing policies via APIs to firewalls, security groups, or meshes, confirm **desired state** matches **effective state**. Never equate a merged Git commit with all PEPs actively enforcing it.

Check version skew, eventual consistency, stale caches, and nodes stuck on older versions. For policies guarding sensitive data, consider defaulting to minimal access whenever safe policy activation cannot be verified.

### 12.2. Time-Bounded Exceptions

A temporary waiver such as “allow service X to call endpoint Y during migration” needs:

- An accountable owner.
- Business rationale, exact source/destination/function.
- Expiration milestone and auto-revocation or review conditions.
- Approval evidence and usage tracking.
- Verification results after the exception is removed.

Never use “any-to-any for one week” to cover missing inventories—it rapidly turns into permanent unintended policy.

## 13. Fail-Open, Fail-Closed, and Recovery Paths

When a custom policy service or dependency fails, define **pre-approved behaviors** differentiated by flow class and risk.

| Boundary | Example when PDP is unresponsive | Behavior to consider |
| --- | --- | --- |
| Sensitive financial transactions | Authorization unverifiable | Generally deny sensitive actions, handle gracefully in business logic |
| Public static content | Rate-limit lookup slow | Can serve from cache/safe limits per requirements |
| Privileged administration | PAM/IdP unavailable | Never open freely; use controlled, audited, reviewed break-glass |
| Telemetry-only detection | Sensor/SIEM disconnects | Do not necessarily block traffic; alert on lost visibility |
| Emergency connectivity | Control breaks during response | Isolated, scoped, approved administrative recovery path |

**Fail-closed** strengthens data protection at the expense of availability; **fail-open** preserves service yet risks bypassing controls. Never apply one fail mode uniformly across all routes, services, and data.

### 13.1. Failure Tests to Run

- PDP times out or returns HTTP errors.
- IdP/KMS/certificate service disconnects or certs expire.
- Policy repo holds a bad version or one node misses an update.
- DNS changes, route/VPN failover, network partitions.
- PEP restarts mid-flight on open connections.
- Cache holds an expired allow decision.
- Log collector goes unavailable while PEP continues deciding.
- Rollback under heavy traffic spikes.

Test **legitimate users**, **unauthorized requests**, **unidentified requests**, and side effects on neighboring systems. Never run destructive tests in production outside approved scopes.

## 14. Testing Correctness, Security, Performance, and Resilience

| Test type | Verification question | Acceptance example |
| --- | --- | --- |
| **Policy unit test** | Do allow/deny/conflict rules match specification? | Unlisted principals always denied |
| **Identity test** | Can spoofed headers/tokens gain privilege? | Spoofed identities rejected |
| **Boundary bypass test** | Are there network/host/IPv6/alternate paths around PEP? | Zero direct access allowed to protected origins |
| **State/revocation test** | Do revocations take effect within defined bounds? | Cached allows expire without auto-renewal |
| **Protocol compatibility** | Are TCP, UDP, IPv6, HTTP/2, QUIC, TLS handled safely? | Only supported protocols traverse approved paths |
| **Input robustness** | How are missing/malformed inputs handled? | No crashes, no default permits |
| **Performance** | Do p95/p99 latency and throughput meet SLOs? | Meets baseline under representative load |
| **Load and soak** | Do memory/session states stay stable over time? | No unbounded memory growth; clean backpressure |
| **Failure injection** | When PDP, IdP, KMS fail, do fail modes match design? | Zero bypasses; behavior matches docs |
| **HA/failover** | When one PEP/node fails, does policy stay consistent? | Failover opens no unauthorized paths |
| **Policy rollout** | Do canaries and rollbacks work cleanly? | Unexpected impacts caught and reverted |
| **Observability** | Can decisions trace back to policy versions? | Audits show reason codes without leaking tokens |
| **Upgrade compatibility** | Do vendor/mesh/CNI/kernel updates alter semantics? | Regression suite passes prior to upgrades |

### 14.1. Never Test Only the Happy Path

A passing allow rule can mask fatal negative-path flaws. Example:

| Source | Condition | Expected |
| --- | --- | --- |
| Valid `order-service` identity | Valid token, permitted action | Allow |
| Valid `order-service` identity | Expired token | Deny |
| Other workload | Spoofs `order-service` header | Deny |
| Anonymous client | Calls sensitive payment API | Deny |
| Valid `order-service` identity | Unpermitted action | Deny |
| Valid `order-service` identity | PDP unavailable | Fail mode per ADR, no auto-grant |
| IPv6 source or direct-to-origin | Skips designed PEP | No bypass |
| PEP mid-rollback | Mixed valid and invalid traffic | Policy version and controls remain intact |

Never judge a custom control by “most requests return 200.” Measure **true/false allows and true/false denies** across labeled test sets, documenting what lies out of scope.

## 15. Observability and Incident Investigation

A custom control unable to explain **why it allowed or denied** a request is painful to operate and audit.

### 15.1. Recommended Audit Fields

| Field | Purpose |
| --- | --- |
| `event_time_utc` | Align timelines across firewalls, apps, SIEM |
| `request/flow/decision ID` | Correlate logs across layers |
| `verified principal` | Subject authenticated via trusted source |
| `resource/action` | Normalized requested target/operation |
| `policy ID and version` | Pinpoint exact matching rule |
| `decision/reason code` | Allow/deny/limit and justification |
| `enforcement point` | Gateway/node/zone making the decision |
| `dependency health` | Were PDP/IdP/caches healthy? |
| `latency and timeout` | Separate policy denies from system errors |
| `deployment/config version` | Compare pre/post-rollout behavior |

**Never log raw bearer tokens, passwords, private keys, or full sensitive payloads** solely for debugging. Balance data minimization with auditability; protect log access, retention, and integrity.

### 15.2. Operational Metrics

- Request rates, allow/deny rates by policy and asset role.
- PDP/PEP latency p50/p95/p99, timeouts, fallback/fail-mode counters.
- Authentication failures and policy conflict counts.
- Cache hit/miss, cache age, revocation delay.
- Policy version distribution and drift across nodes/regions.
- CPU, memory, connection/session states, packet drops if in the data plane.
- Dropped telemetry events and SIEM ingest lag.
- Positive/negative test pass rates after each release.

Cap metric cardinality—avoid putting raw user IDs, tokens, or request IDs into metric labels. Keep per-decision details in secured logs/traces rather than unbounded metric tags.

## 16. Case Study: Should You Build Custom Egress Controls for Cloud Workloads?

### 16.1. Context

An enterprise runs hundreds of microservices across multiple cloud accounts, each with its own workload identity. A team must protect customer data under the rule: **workloads may connect only to approved external services**. Destination lists change with product lifecycles, and several targets sit behind CDNs with shifting IPs.

Requirements:

1. Permit intentional egress; block connections lacking clear owners.
2. Base policies on **workload identity/service ownership**, not static pod IPs alone.
3. Audit by asset/service and policy version.
4. Never block valid DNS, telemetry, or recovery operations.
5. Support HA, canary, rollback, and latency/throughput targets.

### 16.2. Comparing Options

| Option | Advantages | Risks/limits | Preliminary verdict |
| --- | --- | --- | --- |
| **A. Native cloud egress firewall/security groups** | Vendor-supported, integrated governance, minimal custom code | May lack needed identity/hostname semantics; platform-bound | Test first |
| **B. Supported egress gateway/proxy with built-in policy** | Protocol/host controls, centralized logging | Must prevent bypasses and verify DNS/CDN, TLS/QUIC, HA | Prioritize if requirements met |
| **C. Controller generating rules from inventory/identity** | Automates policy lifecycle while keeping native enforcement | Identity→network mapping, eventual consistency, control-plane privilege risk | Consider only if A/B miss concrete needs |
| **D. Custom eBPF packet filter or custom proxy** | Maximum bespoke control | Correctness, protocol state, kernel/runtime, security review, support overhead | Last resort after clear evidence |

### 16.3. Sample Decision

After PoC, suppose a standard proxy/gateway supports the required identities and egress policies. The team picks **B combined with native segmentation in A**, writing zero data-plane components. They build only a **small controller if genuinely needed** to sync ownership/inventory into supported policy APIs—isolating write privileges, reviews, audits, and rollback.

**Revisit condition:** if a verified capability gap emerges (e.g., specialized protocols needing enforcement unsupported by standard APIs/extensions), draft a dedicated ADR for the custom piece analyzing bypasses, throughput, cert lifecycles, and failover.

### 16.4. Example Acceptance Tests

| Test | Flow | Expected outcome |
| --- | --- | --- |
| E01 | Valid workload → approved external API | Allowed, audited with exact workload identity |
| E02 | Valid workload → unlisted destination | Denied per policy |
| E03 | Another workload spoofing identity header | Denied; spoofed header grants no privilege |
| E04 | Pod restarts, IP changes, identity stays same | Policy still enforces accurately on workload |
| E05 | CDN rotates IPs via DNS | Rules do not break on stale uncontrolled mappings |
| E06 | Non-proxy path or IPv6/UDP flow | Zero unapproved bypass paths exist |
| E07 | Gateway/PDP outage | Fail mode and recovery follow ADR |
| E08 | New policy rollout and rollback | Never accidentally opens unlisted targets |
| E09 | Legitimate DNS/NTP/telemetry traffic | Not unintentionally blocked |

## 17. Architecture Decision Record: Recording the Custom vs. Native Decision

An ADR must show **why** customization was or was not selected, not merely list libraries or tools.

~~~markdown
# ADR-EXAMPLE-010: Workload-Identity-Based Egress Control

Status: Proposed
Owner: Platform Security / Network Security
Date: 2026-11-28

## Context
- Multi-environment workloads have dynamically shifting IPs.
- Must restrict egress by owned services and approved targets.
- Data boundary: workload -> external destinations.

## Requirements
- Enforce policy where all relevant egress passes.
- Verify trustworthy workload identities.
- Default deny on sensitive paths with time-bounded exceptions.
- Audit decisions and policy versions; protect sensitive data.
- HA, policy rollback, tests for IPv4/IPv6, TCP/UDP, and DNS.

## Options
- A: Native cloud firewall/security groups.
- B: Supported gateway/proxy.
- C: Custom controller generating native policies.
- D: Custom eBPF/packet-filter data plane.

## Proposed Decision
- Use A + B since PoC satisfied functionality and tests.
- Do not build D; expand C only if clear automation gaps emerge.

## Trade-offs
- Depends on gateway, DNS, and identity lifecycles.
- Adds operational cost and latency.
- Requires bypass and policy-drift monitoring.

## Verification
- Tests E01..E09.
- Compare latency/throughput against baseline under matching traffic.
- Test rollback, failover, and identity-provider loss.

## Review Triggers
- New workloads/protocols, new cloud regions, or enforcement shifts.
- When PoC proves gateway cannot meet verified requirements.
~~~

This document is a **template**, not an approved decision. If actually building custom controls, the ADR must name maintenance owners, fault blast-radius caps, and an exit strategy.

## 18. Deployment and Operations Runbook After Choosing Custom

### Phase 1 — Discovery

Classify assets/flows, map boundaries, routes, identities, and data sensitivity. Build an **expected allow/deny matrix**, noting out-of-scope items and owners. Baseline performance, incidents, and policy change cadence.

### Phase 2 — Design

Separate policy administration/decision/enforcement; verify which facts actually reach the PEP; design semantics, defaults, exceptions, revocation, fail modes, auditing, admin privileges, and versioning.

### Phase 3 — Proof of Concept

Run a PoC in lab/staging with both legitimate and unauthorized traffic. Test IPv6, UDP/QUIC, NAT, proxy paths, service identities, gateway outages, rollbacks, latency, and logging. Avoid real customer data unless strictly required.

### Phase 4 — Review and Hardening

Conduct threat modeling, code reviews, dependency/security reviews, parser/input fuzzing, load, resilience, and HA tests; lock down secrets, build pipelines, artifacts, admin APIs, and signed policy deployments.

### Phase 5 — Safe Release

Canary on a selected asset group; watch deny/allow anomalies, error rates, resource pressure, and log integrity under explicit stop conditions. Expand waves per change approval and re-verify effective policies across every enforcement point.

### Phase 6 — Long-Term Operations

Maintain runbooks, on-call, SLOs, cert/secret rotations, vulnerability patching, policy recertification, backups, and restore tests. Audit expired exceptions and drift regularly; re-run acceptance tests whenever dependencies or topologies change.

### Phase 7 — Replace or Sunset

Once vendor/native features catch up, plan migration and sunsetting. Assess the risk of “two policy engines enforcing concurrently” during cutover so neither unexpectedly allows nor breaks valid services.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Picking eBPF/custom proxy for cool tech | Engineering cost and risk exceed need | Prove native feature gaps first |
| Placing PEP off some relevant paths | Attackers bypass via alternate routes | DFD, traffic maps, IPv6, failover, direct-origin tests |
| Treating source IP or X-Forwarded-For as proven identity | Spoofing, NAT/shared IPs, wrong permissions | Verify identity at trust boundaries, normalize headers |
| Assuming mTLS equals authorization | Valid workloads can still abuse APIs | Resource/action-level authz and least privilege |
| Giving one policy engine full cloud admin | Compromise causes huge blast radius | Separate roles, scoped permissions, approvals |
| Caching allows indefinitely | Revoked permissions stay valid | TTLs, invalidation, and revocation tests |
| Fail-open on every route | Outage disables all protection | Set fail modes by data/risk class |
| Fail-closed everywhere with no recovery | One IdP outage takes down everything | HA, dependency resilience, controlled break-glass |
| Not versioning policy across PEP nodes | Inconsistent allow/deny behavior | Version pinning, rollout status, drift alerts |
| Confusing control plane with data plane | Misjudging coverage or permissions | Separate decision and forwarding diagrams |
| Testing only allow cases | Bypass flaws go unnoticed | Negative tests and malicious input cases |
| Skipping IPv6/QUIC/UDP tests | Traffic skips TCP/IPv4 filters | Protocol/address-family coverage matrix |
| Logging tokens or full request bodies | Creates new sensitive-data risk | Data minimization, redaction, restricted audits |
| Missing owner/on-call | Production incidents drag on | Runbooks, SLOs, rotations, support contracts |
| No sunset criteria | Custom code lingers unpatched forever | ADR reviews and migration plans |

## 20. Checklist for Deciding Whether Custom Network Controls Are Needed

- [ ] Defined **business risks, assets, data classifications, and trust boundaries**.
- [ ] Written policies in **who – does what – on which resource – under what conditions**.
- [ ] Confirmed whether PEPs must handle L3/L4, identity, L7 actions, or payloads.
- [ ] Checked standard configs, IAM/app authz, native cloud/CNI, policy-as-code, and supported plugins.
- [ ] Possess **proven capability-gap evidence**, not just frustration with existing tools.
- [ ] Distinguished custom policies, controllers, plugins, and writing data-plane enforcement.
- [ ] Compared long-term costs, support, performance, license/vendor limits, and migration costs.
- [ ] Mapped forward, return, and failover paths across NAT, proxies, TLS, VPNs, IPv4/IPv6, and UDP/QUIC.
- [ ] Verified identities and policy inputs from trusted sources, never self-asserted headers.
- [ ] Documented PAP/PDP/PEP, policy precedence, defaults, expiration, and change rights.
- [ ] Threat-modeled spoofing, bypasses, parser ambiguity, privilege escalation, stale caches, DoS, and supply chain.
- [ ] Defined risk-tiered fail-open/fail-closed behavior, HA, rollback, and emergency recovery.
- [ ] Set SLOs and measured p95/p99 latency, throughput, and resource budgets against baselines.
- [ ] Prepared positive, negative, revocation, protocol, outage, and failover acceptance tests.
- [ ] Established canary, stop conditions, change control, policy versioning, auditing, and telemetry coverage.
- [ ] Assigned owners/on-call, code/security reviews, CI/CD, dependency updates, and secret-management plans.
- [ ] Written an ADR recording choices, rejected options, trade-offs, residual risks, and review dates.
- [ ] Defined criteria for **returning to native controls or sunsetting** the custom solution.

**Conclusion:** build a **custom network control** only when trust boundaries are clear, a meaningful security gap exists that standard configurations or supported components cannot close, and the team can safely test, operate, and recover it. Often the strongest answer is **supported enforcement paired with minimal custom policies or integrations**, rather than inventing a new data plane. Architectural choices must be proven through testing, audits, and measured risk—not lines of code or technical complexity.
