# Time-Bound and Approver-Governed Egress Exceptions

> **Chapter:** Egress Controls and Data Loss Prevention  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Designing network defense across segmentation, firewalls, VPNs, IDS/IPS, DNS, cloud, traffic analysis, and data loss prevention.  
> **Focus:** Governing an **egress access exception** as a temporary grant with **a requester, an owner, an independent approver, exact scope, business justification, expiration, revocation mechanism, and audit evidence**. An expired ticket **does not prove** the firewall/proxy/cloud rule was removed.

## 1. Why Are Time-Bound Egress Exceptions Needed?

Egress policies restrict where workloads, workstations, and systems can send traffic **across a trust boundary**: from a production Pod to SaaS, from a VM to the Internet, from an app to a partner API, or from an internal network to another data zone.

An organization enforcing **default-deny or default-restrict** still encounters legitimate exception needs:

- An app tests a **partner webhook/API** during migration.
- SRE needs a vendor support endpoint during an incident recovery window.
- A system downloads **verified patches and artifacts** from a repository missing from the allowlist.
- A team must export an **anonymized dataset approved by the data owner** to an analytics platform.
- A cutover scenario needs both old and new endpoints briefly in parallel.
- Deployment automation must temporarily contact a new cloud/SaaS API.

Responding with **`allow-any-to-Internet`**, opening the whole VPC, or granting permanent access leaves **data exfiltration paths** open to abuse long after the task ends.

A **time-bound egress exception** is an approved change permitting **exact source → destination → protocol → data → purpose** within the **narrowest window**, backed by automated revocation and live verification. A request missing a specific destination, valid approver, or expiry is **ineligible for deployment**.

### Learning Objectives

Learners can:

1. Distinguish baselines, temporary exceptions, renewals, and emergency break-glass access.
2. Specify requests capturing source identity, destination, protocol, data class, owner, approver, TTL, and rollback.
3. Design approval separation of duties, preventing **self-request–self-approve–self-deploy**.
4. Identify limits of **IP/CIDR, FQDN, DNS, SNI, TLS, QUIC, NAT, and IPv6**.
5. Understand **effective expiry**, auto-revocation, caches, long-lived connections, and fail-safe design.
6. Apply exceptions across **firewalls, secure web gateways, egress proxies, cloud firewalls, and Kubernetes/CNIs**.
7. Pair DLP to constrain outbound content rather than confusing network `ALLOW` with export authority.
8. Log audits and spot overdue, overbroad, or abused exceptions.
9. Test **in-scope `ALLOW`, out-of-scope `DENY`, `EXPIRE`, `REVOKE`, and rollback**.
10. Execute runbooks for provisioning, renewal, incidents, and proving path closure.

**Principle:** Good exceptions carry **specific destinations, minimal scope, independent approvers, mandatory hard deadlines, and proof of actual closure**.

## 2. Terminology and Three Control Layers

| Term | Meaning | Do Not Confuse With |
|---|---|---|
| **Egress** | Traffic leaving a trust boundary | All HTTPS traffic being safe |
| **DLP** | Data Loss Prevention: detecting/stopping data leaks | L3/L4 firewalls inspecting encrypted payloads |
| **Baseline** | Approved standard operational policy | Ad-hoc exceptions |
| **Exception** | Bounded deviation from baseline | Permanent privilege |
| **Requester** | Person/team requesting access | Approver |
| **Business/data owner** | Accountable for app/data | Person holding firewall write rights |
| **Approver** | Authorized independent reviewer | Arbitrary YAML string |
| **PEP** | Policy Enforcement Point enforcing rules live | Tickets or PRs (mere intent) |
| **TTL/Expiry** | Lifetime and cutoff timestamp | Closed ticket with rule still open |
| **SoD** | Separation of Duties | Two checkboxes clicked by one person |
| **FQDN** | Fully qualified domain name | Static IP or TLS identity |
| **SNAT** | NAT rewriting source IP | User/workload identity |
| **Drift** | Live state diverging from approved policy | Assuming every change is an attack |
| **Kill switch** | Emergency grant/flow cutoff mechanism | Merely closing a ticket |

Three layers to keep separate:

1. **Network authorization:** which sources reach which IPs/ports/hosts across firewalls, gateways, and proxies?
2. **Application authorization:** which callers may POST to which endpoints, APIs, or tenants?
3. **Data authorization/DLP:** are contents, classifications, volumes, and transfer purposes allowed?

Network `ALLOW` **never** grants permission to export customer records, access tokens, private keys, or restricted data.

## 3. Approved Exception Architecture

~~~mermaid
flowchart LR
    A[User / Workload] --> F[Host / CNI / Cloud firewall]
    F --> G[Egress gateway / Secure web proxy]
    G --> D{Destination / TLS / DLP checks}
    D -- ALLOW --> E[Approved destination]
    D -- DENY --> X[Block + security event]
    R[Request + owner + independent approval + TTL] --> P[Policy controller / IaC]
    P --> F
    P --> G
    F -. Flow data .-> S[SIEM + Audit]
    G -. Proxy / DLP events .-> S
    P -. Approval / Apply / Revoke .-> S
~~~

**Tickets** are not enforcement. Pipelines must compile approved changes into concrete rules; firewalls/CNIs narrow network paths, proxies evaluate domains/L7, and DLP inspects content per capabilities. SIEM observes rather than blocking.

Proxies alone can be bypassed via **direct IPs, IPv6, alternate ports, or QUIC**. L3 firewalls alone miss **HTTP paths, SaaS tenants, and TLS payloads**. Combine layers matched to risk.

## 4. Egress Exception Threat Model

| Threat | Example | Control |
|---|---|---|
| **Overbroad destination** | Opening whole CIDR/cloud provider instead of one API | Exact host/service + policy tests |
| **Overbroad source** | Letting all production Pods export together | Workload identity, CNI/segmentation |
| **Permanent exception** | Rule left open after migration wraps | Auto-expiry + actual deny checks |
| **Fake approval** | Requester hardcodes `approved=true` | Trusted workflow + identity-bound approval |
| **Role conflict** | Requester edits CI or approves own role | SoD, independent review |
| **DNS drift** | FQDN shifts IPs or unapproved CNAMEs | Resolver, TLS identity, proxy |
| **HTTPS exfiltration** | Posting secrets over allowed port 443 | DLP, L7/app policies, quotas |
| **DNS tunneling** | Encoding payloads inside DNS queries | Managed resolvers, DNS policy/telemetry |
| **Alternate protocol** | QUIC UDP 443 instead of TCP HTTPS | Protocol-specific allowlists |
| **IPv6 bypass** | IPv4 denied while IPv6 stays wide open | Dual-stack rule parity |
| **Wildcard SaaS** | `*.vendor.example` exposing unneeded services | Exact host/account/tenant mapping |
| **Long-lived flow** | Socket stays open past rule expiry | Session/conntrack termination + SLOs |
| **Emergency abuse** | Break-glass turning into permanent path | Very short TTL, paging, post-review |
| **Blind audit** | Proxy logs disabled before transfer | Separate log IAM, alerts |
| **Compromised allowed source** | Attacker abuses allowlisted workload | DLP, anomaly detection, per-action auth |
| **Compromised policy pipeline** | Editing digests/approvals inside CI | Signed evidence, branch protection |

**Anomalous traffic spikes do not automatically prove exfiltration.** Distinguish potential exposure, attempted calls, actual transfers, and proven **loss of sensitive data**.

## 5. Baselines, Exceptions, Renewals, and Emergency Access

| Type | Purpose | Approval | Duration | Tracking |
|---|---|---|---|---|
| **Baseline allow** | Long-term architectural dependency | Architecture/security owners | Periodic review | IaC/config compliance |
| **Temporary exception** | Support, migrations, trials | Risk-matched approver | **Hard deadline** | Auto-revoke + verification |
| **Renewal** | Unfinished authorized task | Scoped **re-approval** | Bounded new cutoff | New revision/audit |
| **Break-glass** | Severe outage needing fast access | Emergency authority + post-review | **Very short** | Alerts and kill switch |
| **Baseline policy change** | Stabilized recurring need | Security architecture/data governance | No exception TTL | Periodic review |

Never extend exceptions forever via auto-renewal; recurring exceptions require **formal architecture updates** or sanctioned egress connectors. Emergency exceptions still mandate owners, audits, deadlines, and post-reviews.

## 6. Sufficiently Governable Exception Data Model

| Field | Documentation Example | What Must Be Verified |
|---|---|---|
| **`exception_id`** | `EGX-EXAMPLE-0042` | Unique ID (not proof of approval) |
| **`requester`** | `app-engineer` | Authenticated identity |
| **`business_owner`** | `reporting-owner` | Valid business need |
| **`data_owner`** | `customer-data-steward` | Approved outbound data tier |
| **`approver`** | `network-security-reviewer` | Authority and independence |
| **`source`** | Namespace `analytics`, SA `export-job` | Never whole cluster by default |
| **`destination`** | `ingest.partner.example` | Verified host/trust |
| **`protocol`** | `TLS/TCP 443` | Never implicitly open UDP 443 |
| **`operation`** | `POST /v1/batches` | Requires L7-capable PEP |
| **`data_class`** | `Aggregated/anonymized` | Verified by DLP and app |
| **`volume_budget`** | `50 MiB total` | Valid only if PEP counts bytes |
| **`effective_from`** | `2026-11-28T10:00:00Z` | UTC/server clock |
| **`expires_at`** | `2026-11-28T12:00:00Z` | Closed cleanly on time |
| **`change_ref`** | `CHG-EXAMPLE-42` | Linked approval ticket |
| **`policy_digest`** | Canonical policy SHA-256 | Ensures exact approved bundle deploys |
| **`revocation_owner`** | `netsec-oncall` | Handles auto-revoke failures |
| **`risk_class`** | `R3/high` | Governs approvers, TTL caps, extra checks |

Sample values are **not native vendor config**. Fields like **HTTP method, DLP class, content size, and tenant** take effect only if a proxy/app/DLP enforces them—pure L3/L4 SGs and NetworkPolicies ignore them.

### 6.1. Business Justification Is Not Authorization

"Need SaaS connection for demo" is rationale, not machine-verifiable authorization. A **`0.0.0.0/0 TCP any`** rule does not become safe because a ticket wrote a long paragraph.

## 7. Principle of Least Scope

1. **Source:** verified workload/ServiceAccount/VM identity/group—never whole prod CIDRs by default.
2. **Destination:** exact FQDN/service endpoint, cert identity, SaaS account/tenant, or approved IP/CIDR.
3. **Protocol/port:** strictly required transports (e.g., TCP/443), never silently adding UDP.
4. **L7 operation:** method/path/service where gateways support enforcement.
5. **Data:** classification, masking, DLP scans, volume/rate caps, and recipient policy.
6. **Time:** activation start, hard cutoff, and session termination SLOs.
7. **Environment:** dev/staging/prod, cluster/account/VPC, region, and cloud routes.
8. **Evidence:** logs, tests, owners, change IDs, and revalidation.

**Weak request:** open HTTPS to the entire Internet for all production servers for one week.

**Stronger request:** allow only ServiceAccount **`export-job`** in `analytics` to reach **`ingest.partner.example:443`**, posting solely to the partner's ingestion endpoint for **2 hours** with anonymized data, approved by business/data/security owners under active quotas and telemetry—all direct Internet bypasses denied.

Never claim enforcement until PEP/cloud/CNI and DLP rules **are deployed and tested**.

## 8. Requesters, Approvers, and Deployers

| Role | Request | Data Assessment | Risk Approval | Apply | Revoke/Verify |
|---|---|---|---|---|---|
| **App/SRE requester** | Yes | Supplies context | Never self-approves | Not directly in prod | Assists testing |
| **Business owner** | Owns need | Collaborates | Approves business need | No | Confirms completion |
| **Data owner/DPO** | May advise | Assesses classification | Approves sensitive transfers | No | Reviews data impact |
| **Network security approver** | Reviews request | Evaluates DLP/network risk | Independently approves deviation | Never self-validates | Reviews evidence |
| **Protected CI/deployer** | Never picks intent | No | No | Applies approved digest | Auto-revokes |
| **SOC/on-call** | Per incident | Monitors | Emergency per charter | Via trusted path | Monitors/contains |
| **Independent auditor** | No | No | No | No | Verifies logs/state |

**Meaningful SoD** ensures requesters cannot simultaneously edit approval workflows, self-approve, alter protected CI, and delete audits. In tiny teams lacking full separation, add **compensating controls**: peer review, short TTLs, alerts, and independent post-audits.

### 8.1. Checking Approver Entitlements

- Authorized for **production egress** rather than dev only?
- Authorized for that specific outbound data class?
- Still entitled at **both approval and apply times**?
- Free of conflicts of interest (not the requester)?
- Approval bound to the **exact scope, digest, and `expires_at`**?
- Do restricted transfers have independent **data owner + security** approvals?
- Was approval revoked between plan and apply?

## 9. Risk Matrix and Approval Tiers

| Risk | Example | Approvers (Illustrative) | Max TTL (Illustrative) |
|---|---|---|---|
| **R1 Low** | Dev downloads patch from trusted mirror | Dev owner + automated checks | 4 hours |
| **R2 Medium** | Staging calls vendor sandbox API | App owner + NetSec | 2 hours |
| **R3 High** | Production exports aggregated data batch | App owner + Data owner + NetSec | 60 minutes |
| **R4 Very High** | Restricted data, unverified host, DLP bypass | Formal risk board; likely denied | Never auto-granted |
| **Emergency** | Vendor support to restore production outage | Incident commander + Security on-call | 15–30 minutes |

This is a **training matrix, not universal SLA caps**. Tune limits to risk appetite, data sensitivity, and revocation speed. Never split one broad request into tiny tickets to dodge caps.

### 9.1. Risk Depends on Both Source and Data

Opening HTTPS to a well-known domain isn't low-risk when the **source is a production PII backup database**. The same host called from a staging build box fetching verified artifacts carries a completely different risk profile.

## 10. Approvals Must Bind Exact Change Digests

Approvers sign off **source A → destination B port 443 for 60 minutes**. If the requester swaps destination to a wildcard or stretches duration by a day, **the prior approval must invalidate immediately** for the edited spec.

~~~mermaid
flowchart TD
    R[Authenticated Request] --> V[Validate source/dest/data/risk/expiry]
    V --> H[Canonical policy payload + digest]
    H --> A{Independent approval for exact digest?}
    A -- No --> X[Reject / revise request]
    A -- Yes --> C[Protected deployment role]
    C --> P{Digest + approver entitlement still valid?}
    P -- No --> X
    P -- Yes --> E[Apply scoped rule]
    E --> T[Expiry scheduler + monitoring]
    T --> K[Revoke + actual deny verification]
~~~

### 10.1. Chat Comments Are Not Source-of-Truth Approvals

An "OK" in chat helps coordinate, yet authorization must live inside a **trusted workflow** binding verified approver identities, roles, timestamps, and tamper-evident policy digests. Reject self-inserted **`approved: true`** flags in requester YAML.

### 10.2. CI Permissions Are Privilege-Escalation Paths

Anyone lacking cloud firewall access who can edit CI workflows or assume **`egress-policy-deployer`** can open egress indirectly. Protect **repo reviews, protected environments, OIDC trust conditions, CI definitions, role bindings, and audits**.

## 11. Approval Conflicts and Post-Approval Edits

| Situation | Proper Response |
|---|---|
| Requester is also app owner | Independent security approver reviews change |
| Security approver can deploy | Independent peer review / compensating controls |
| On-call requests emergency grant | Predefined break-glass + post-incident review |
| Data owner approves data without network review | Require NetSec sign-off |
| Vendor claims "data export is okay" | Internal data/business owners still approve |
| Policy edited post-approval | Re-approve updated digest/contents |
| Approver loses entitlement | Block future approvals; evaluate active grants |
| No approver on duty | Escalate; never fail open by default |
| Wildcard approved when 1 host suffices | Narrow down or formal exception board |
| Vendor seeks perpetual renewals | Architectural review + formal re-approval; no auto-extend |

## 12. Timestamps: Created, Approved, Activated, Expired, Closed

Track exception timestamps separately:

- **`created_at`:** request submitted.
- **`approved_at`:** valid approval signed.
- **`effective_from`:** earliest start allowed.
- **`activated_at`:** PEP applied rule cleanly.
- **`expires_at`:** hard UTC cutoff blocking **new connections** granted by the exception.
- **`revoked_at`:** controller triggered early or scheduled removal.
- **`enforced_closed_at`:** **data plane verified** exception access is gone.
- **`purged_at`:** related rules, entries, and caches cleaned up.

~~~text
allow_new_flow(t) =
    exact_scope_approved
AND t >= effective_from
AND t < expires_at
AND not_revoked
AND current_source_dest_protocol_match
AND no_explicit_deny
AND enforcement_point_on_actual_path
~~~

**Not every firewall enforces native expiration.** Controllers/schedulers must implement rule removal, propagation, and verification explicitly.

### 12.1. Approval Expiry vs. Deploy Session Expiry

A JIT deployer role expiring at 10:45 **does not delete** the firewall rule it created at 10:40. Exception expiry at 11:00 demands **tearing down the active enforcement grant** separately. Controllers taking `min(exception_expiry, approval_expiry, policy_limit)` must separate business ceilings from runtime network state.

### 12.2. UTC, Time Zones, and Reliable Clocks

Store ISO 8601 timestamps with explicit **`Z` or UTC offsets**, keep NTP healthy, track clock skew, and avoid ambiguous "end of business day" local times. Measure **expiry-to-deny lag**, not merely ticket closure clocks.

### 12.3. Never Extend Windows via Time-Zone Tricks

**`2026-11-28T11:00:00Z`** is an immutable instant. Render UIs in local time zones while comparing canonical UTC timestamps server-side so DST or travel cannot skew deadlines.

## 13. Exception Lifecycle and System State Machine

Exceptions need more than **Open/Closed**. An explicit state machine separates paper approvals from live enforcement:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> REJECTED: Risk/Scope inadequate
    SUBMITTED --> APPROVED: Verified independent approval
    APPROVED --> SCHEDULED: Window not reached
    APPROVED --> APPLYING: Effective time reached
    SCHEDULED --> APPLYING
    APPLYING --> ACTIVE: PEP apply + positive/negative checks
    APPLYING --> FAILED: Apply/validation error
    ACTIVE --> REVOKING: Expiry or early revoke
    ACTIVE --> RENEWAL_PENDING: New renewal requested
    RENEWAL_PENDING --> REVOKING: Prior window expires
    RENEWAL_PENDING --> ACTIVE: Valid re-approval + clean update
    REVOKING --> CLOSED_VERIFIED: PEP deny verified
    REVOKING --> REVOCATION_FAILED: Rule/flow still allows
    REVOCATION_FAILED --> REVOKING: Retry + escalation
    FAILED --> REVOKING: Cleanup partial apply
    REJECTED --> [*]
    CLOSED_VERIFIED --> [*]
~~~

### 13.1. `APPROVED` Is Not `ACTIVE`

Approvals signed at 09:00 for a **10:00–11:00** window must wait until `effective_from`, rechecking **unrevoked approval, unchanged source/target, and valid caps** right before applying.

### 13.2. `ACTIVE` Requires Verification Evidence

Committing a rule to config never proves **PEPs loaded it, traffic hits that PEP, proxies run the new version, CNIs propagated, or cloud LBs/firewalls updated**. Transition to `ACTIVE` only with deployment proof and checks; if checks fail, mark `ACTIVE_UNVERIFIED` or error instead of reporting `PASS`.

### 13.3. `CLOSED_VERIFIED` Requires Proven `DENY`

Closing a ticket while rules linger is mere **administrative closure**. **`CLOSED_VERIFIED`** requires confirming the exception rule is gone, data-plane negative checks/telemetry pass, and long-lived sessions/bypasses settled within SLO.

## 14. Expiration vs. Existing Active Connections

Stateful firewalls and proxies track active sessions. **Removing an allow rule stops new connections, yet many implementations let already-established sockets keep running.**

### 14.1. Three Distinct Behaviors

| Condition | Likely Outcome | Verification Needed |
|---|---|---|
| **New TCP connection post-expiry** | Blocked once rule removed and no duplicate allow exists | New connection probe from test source |
| **Existing TCP/TLS socket** | May keep flowing via conntrack/session tables | PEP session controls, flow logs |
| **Long-lived HTTP/2, gRPC, WebSocket** | New requests ride existing sockets | Per-stream/request policy vs. socket kill |
| **DNS cache** | Clients hold previously resolved IPs | Domain/IP policy and resolver telemetry |
| **Async export jobs** | Pre-expiry jobs keep pushing payloads | App-level cancellation, byte budgets |
| **Proxy connection pool** | Reuses pooled sockets post-expiry | Per-request/stream proxy re-evaluation |
| **NAT sessions** | Established entries outlive rule edits | Stateful firewall/NAT TTLs, session flushes |

### 14.2. Write Precise Cutoff SLOs

Policy example:

~~~text
At expires_at:
- New network flows must be denied within 60 seconds.
- Existing egress sessions must be terminated within 180 seconds
  where the enforcement point supports active-session deletion.
- Data export application jobs must stop or be reconciled
  within the business-approved incident/change workflow.
- If targets are not met: alert P1/P2 according to data risk,
  isolate source, and mark REVOCATION_FAILED.
~~~

**Illustrative target only.** Never promise 180-second active flow termination on hardware that cannot flush sessions—redesign around **app-layer authorization and short session lifetimes**, plus risk-based route/source isolation fallbacks.

### 14.3. Expiration Must Propagate Beyond Network Rules

An export job triggered pre-expiry keeps writing unless backend services re-validate grants. Specify explicitly **"stop new transfers" vs. "kill in-flight transfers"** across gateways and applications.

## 15. Renewals, Scope Edits, and Early Revocation

### 15.1. Renewals Require Fresh Approval

Never add "two more hours" by editing `expires_at` silently in a database. Require:

1. **Existing exception ID** and why work remains unfinished.
2. **Actual sources/destinations/data used** and any new risk signals.
3. **New duration**, max TTL caps, and cumulative lifetime.
4. **Confirming approver authority** and zero conflicts.
5. **Fresh policy digest**, approval record, and deployment revision.
6. **Seamless window vs. gap handling** without overriding past cutoffs silently.
7. **Post-update verification** and synchronized scheduler timers.

### 15.2. Never Auto-Extend Merely Because Bytes Are Flowing

Active data movement near expiry signals ops to **page the owner**—never an excuse to extend permissions automatically. If data sensitivity or targets changed, require full risk review.

### 15.3. Early Revocation

Whenever business owners finish early, data owners withdraw consent, SOC flags exfiltration, or workloads suffer compromise, systems must execute **`REVOKE` ahead of `expires_at`**. Never let future deadlines delay incident containment.

### 15.4. Scope Changes Require Fresh Versions/Tickets

Widening source from Pod A to a namespace, destination from one host to a wildcard, altering data tiers, or adding UDP 443 constitutes a **scope change**, not a "metadata tweak"—**revalidate, re-approve, and redeploy**.

## 16. Risk-Based Exception Deployment Workflow

~~~mermaid
flowchart TD
    R[Requester states business need] --> C[Validate schema + source/dest/data/TTL]
    C --> A{Risk R1/R2/R3/R4?}
    A -->|Uncontrolled R4| D[DENY and propose safer design]
    A -->|Eligible for review| E[App/Data/NetSec owners review]
    E --> P{Entitled approval matches exact digest?}
    P -- No --> D
    P -- Yes --> I[Protected IaC deployment]
    I --> V{PEP apply + ALLOW/DENY checks pass?}
    V -- No --> B[Rollback partial change + alert]
    V -- Yes --> L[ACTIVE + TTL scheduler + byte/log monitoring]
    L --> T{Expiry or early revoke?}
    T -- No --> L
    T -- Yes --> X[Remove allow, flush sessions as needed]
    X --> F{New flows DENY, active flows settled?}
    F -- No --> K[REVOCATION_FAILED, incident escalation]
    F -- Yes --> Z[CLOSED_VERIFIED + audit]
~~~

### 16.1. Restrict Automation Privileges

Deployer roles should mutate solely **approved exception resources** within designated scopes—never granting IAM admin, altering log retention, or opening global firewalls. Where APIs force broader resource patterns, pair **account/project isolation, policy brokers/guardrails, and peer reviews** instead of trusting an `"egress-deployer"` role name.

### 16.2. Deployment Preconditions

- Plan/rule bundle matches the **approved digest and environment**.
- Sources, destinations, protocols, IPv4/IPv6, and NAT/proxy paths align.
- **Auto-revocation job** registered and healthy prior to activation.
- Pre-expiry warnings and revocation-failure alerts wired cleanly.
- **Rollbacks, negative tests, owners, approvers, and change windows** documented.

## 17. Illustrative YAML Exception Contract

~~~yaml
# PSEUDOCODE. Do NOT apply directly to Kubernetes, AWS, Azure, or GCP.
api_version: "training.example/v1"
kind: "TimeBoundEgressException"
metadata:
  exception_id: "EGX-EXAMPLE-0042"
  change_id: "CHG-EXAMPLE-42"
  environment: "production"
  revision: 3
  owner: "analytics-platform"
spec:
  business_reason: "Export anonymized batch to an approved partner sandbox"
  risk_class: "R3"
  source:
    cluster: "prod-cluster-a"
    namespace: "analytics"
    workload_service_account: "export-job"
    cloud_account_scope: "prod-analytics"
  destination:
    fqdn: "ingest.partner.example"
    tls_server_identity: "ingest.partner.example"
    allowed_ips: []   # Resolver/controller must verify provider capabilities
    tenant_or_account: "approved-vendor-sandbox"
  transport:
    protocol: "TCP"
    destination_port: 443
    application_protocol: "HTTPS"
    allow_quic_udp_443: false
  application:
    methods: ["POST"]
    paths: ["/v1/batches"]
  data:
    classification: "anonymized-aggregates"
    pii_allowed: false
    secret_material_allowed: false
    max_total_mib: 50
  window:
    not_before: "2026-11-28T10:00:00Z"
    expires_at: "2026-11-28T12:00:00Z"
    maximum_duration_minutes: 120
  approval:
    workflow_record: "approval-example-109"
    required_roles:
      - "business-owner"
      - "data-owner"
      - "network-security"
    policy_digest_sha256: "EXAMPLE_DIGEST_REPLACE_WITH_REAL_VALUE"
    verified_outside_client_payload: true
  deployment:
    egress_gateway: "shared-egress-proxy-prod"
    direct_to_internet_blocked: true
    disable_traffic_logging: false
  revocation:
    schedule_before_activation: true
    deny_new_flows_after_expiry: true
    active_session_handling: "terminate_when_supported"
    verify_and_alert_on_failure: true
~~~

**This contract is logical pseudocode, not a live cluster CRD.** Dropping it into a cluster won't enforce anything by itself. **`data.max_total_mib`** and **`application.paths`** work only if proxies/DLP actually count bytes and inspect HTTP; **`policy_digest_sha256`** must be computed and verified inside trusted workflows rather than pasted by requesters.

### 17.1. Keep Approval Records Outside Requester-Editable YAML

Requests supply an **approval reference**, while controllers validate signatures/decisions from an external workflow **beyond requester write access**. Never trust a self-declared `verified_outside_client_payload: true` string as proof—treat it purely as a reminder to perform out-of-band checks.

### 17.2. Prevent Information Leaks via Manifests/Tickets

Exception manifests expose topology, vendor hosts, data tiers, and schedules. Guard repo/ticket ACLs and keep API keys, cookies, customer rows, and live sample payloads out of policy specs.

## 18. Pre-Apply Validation and Expiration Algorithms

Controllers must reject unauthorized, altered, or out-of-bounds exceptions even when YAML syntax parses cleanly.

~~~text
function validate(exception, trustedContext):
  require exact supported schema version
  require immutable exception ID and version
  require authenticated requester and current business owner
  require approved source inventory and verified workload identity
  require destination and protocol supported by enforcement platform
  require data owner confirmation for restricted transfer
  require valid not_before < expires_at
  require allowed duration <= risk_class maximum
  require trusted approval records with independent approvers
  require approver entitlement valid for request scope
  require canonical policy digest matches approved digest
  require policy has no unapproved wildcard / broad CIDR
  require valid firewall/proxy/DLP path and logging obligations
  require auto-revocation scheduled and monitoring active
  require no explicit security deny, incident quarantine, or revoked approval
  return ACCEPT_FOR_DEPLOYMENT

function onExpiry(exception):
  idempotently mark REVOKING
  remove exact exception-owned rule/reference from PEPs
  handle existing sessions according to required closure SLO
  verify effective policy plus safe negative connectivity tests
  if verified: mark CLOSED_VERIFIED
  else: mark REVOCATION_FAILED; alert security owner; retry/escalate
~~~

**Educational pseudocode, not a production controller.** Production systems require **concurrency locks, atomic/compensating actions, leader election, durable queues, signature verification, idempotency, retries/backoff, versioned rollouts, and audit integrity**.

### 18.1. Never Rely Solely on One Cron Job

If a cron pod dies at expiry, exceptions stay open indefinitely. Pair **durable job queues, independent overdue watchdogs, desired-vs-actual reconciliation loops, and high-priority alerts**. Native time-bound firewall rules reduce risk yet still need effective verification.

### 18.2. Race Conditions

- Exception already expired as deployment starts → **refuse apply**.
- Approval revoked right after `plan` → re-verify **immediately pre-mutation**.
- Simultaneous renewal and revocation → guard with **revision/sequence numbers** so stale revokes don't wipe renewed policies and stale renewals don't reopen revoked exceptions.
- Partial apply across multi-PEP fleets → roll back/compensate instead of reporting `ACTIVE`.
- Controller restarts mid-operation → handle **idempotently** via `exception_id + revision`.
- Region B PEP offline at expiry → never silently report closed everywhere.

## 19. Policy-as-Code Example with OPA/Rego

Rego checks **pre-deploy approval conditions**. It never edits firewall rules directly; CI/controllers consume its verdict over verified server-side inputs.

~~~rego
package egress.exception

import rego.v1

default allow := false

allow if {
    input.request.environment == "production"
    input.request.source_namespace == "analytics"
    input.request.source_service_account == "export-job"

    input.request.destination_host == "ingest.partner.example"
    input.request.destination_port == 443
    input.request.transport == "TCP"

    input.request.data_classification == "anonymized-aggregates"
    input.request.requires_dlp == true

    input.approval.verified_by_trusted_workflow == true
    input.approval.independent_approvers == true
    input.approval.policy_digest == input.request.policy_digest
    input.approval.risk_class == "R3"

    input.server_time_ns >= input.request.not_before_ns
    input.server_time_ns < input.request.expires_at_ns
    input.request.duration_minutes <= 120

    input.enforcement.egress_gateway_healthy == true
    input.enforcement.direct_internet_blocked == true
    input.enforcement.revocation_job_registered == true
    input.enforcement.audit_pipeline_healthy == true
}
~~~

**Educational policy**, assuming normalized fields computed and attested **server-side**. Requesters must never inject `verified_by_trusted_workflow=true`, `direct_internet_blocked=true`, or `server_time_ns`. OPA emits boolean **`allow`**, leaving **granting/revoking** to protected pipelines and controllers.

### 19.1. What This Policy Does Not Check Alone

- Approval cryptographic signatures and approver entitlements verified upstream.
- Live DNS resolution, TLS SANs, DLP payload scans, and connection health.
- Rego `ALLOW` never proves cloud firewalls opened or data exports comply.
- Precedence reconciliation when explicit denies or active incidents emerge.
- Never feed untrusted raw client payloads directly into OPA inputs.

## 20. GitOps and IaC: Pre-Change Network Governance

Protected-branch GitOps workflows:

1. Requester submits a **structured exception spec**, ticket, owner, and duration.
2. Validator checks schema, CIDRs, destinations, risk tier, TTL limits, and DLP requirements.
3. Code reviewers, data owners, and security approvers **sign off the exact digest**.
4. Protected CI assumes a short-lived deployment identity and **re-checks approval pre-apply**.
5. Rules carry **`exception_id`, owner, expiry, and `policy_version` tags** where PEP supports them.
6. Reconciler schedules auto-expiry independently of CI uptime.
7. Authorized ALLOW/DENY checks pass, logging audits/flows and drift alerts.
8. At expiry: revert to baseline, verify new-flow blocks, and settle active sessions.
9. Run post-reviews on renewals/emergencies and clean up orphaned resources.

### 20.1. IaC Plans Do Not Prove End-to-End Enforcement

Terraform/OpenTofu/CloudFormation/Bicep plans show **SG/firewall config changes**, never guaranteeing **routes traverse proxies, DNS enforces policy, DLP runs, or bypasses stay shut**. Always verify live data paths.

### 20.2. State Files and Secrets

IaC state, plans, and logs expose topology and sensitive data. Enforce **encrypted state stores, tight RBAC, state locking, ephemeral CI credentials, and audits**—never putting vendor keys or live payloads inside manifests.

## 21. L3/L4 Firewalls and L7 Egress Proxies

| Mechanism | Can Enforce | Cannot Enforce Alone |
|---|---|---|
| **Cloud SG/NSG/L3-L4 firewall** | Source/dest IPs, ports, protocols, zones per product | HTTP URLs, tenants, TLS contents |
| **Secure web gateway / HTTP proxy** | Hosts/URLs/methods/certs/categories per product | Non-HTTP protocols and direct-bypass traffic |
| **Egress gateway / service mesh** | Workload identity, service routing, TLS policies per product | User object rights and full encrypted payloads |
| **DLP engine** | Classification/regex/fingerprints/sensitive rules per coverage | Unreadable end-to-end encrypted flows |
| **Application/API controls** | Users/tenants, export actions, schemas | Direct network exits outside architecture |
| **DNS policy** | Allowed resolvers, queried names, categories | Direct-IP connects or rogue encrypted DNS |
| **Endpoint EDR/DLP** | Process/file/agent operations where supported | Unagented headless appliances/containers |

### 21.1. Never Open Port 443 Broadly Just Because It Is Encrypted

HTTPS shields payloads from L4 firewalls, letting attackers POST sensitive archives to allowed hosts. Pair with DLP and app authorization governing **data tiers, target accounts, API ops, and volumes**.

### 21.2. When TLS Inspection Is Required

**TLS interception/decryption** unlocks L7 DLP visibility while introducing **CA key/trust risks, privacy exposure, latency, pinning/mTLS breakage, and legal limits**. Deploy strictly under approved policy, sensitive exclusions, and tight log guards—never enabling blanket decryption or downgrading TLS just to see traffic.

### 21.3. Look Beyond TCP

Apps use **UDP/443 QUIC, DoH, raw TCP, SFTP, cloud SDKs, or message queues**. Allowing TCP/443 shouldn't silently allow UDP/443; blocking TCP won't stop UDP if firewalls stay open. Inventory real transports explicitly.

## 22. Kubernetes Egress Exceptions and NetworkPolicy Limits

**Standard Kubernetes NetworkPolicy** supports selectors, IP blocks, protocols, and ports per CNI. It **has zero native fields for `expires_at`, approvers, FQDN allowlists, HTTP paths, or DLP inspection**.

~~~yaml
# LAB EXAMPLE: allows only Pod app=export-job to send TCP 443
# to documentation TEST-NET range 192.0.2.0/24.
# Never use this CIDR for live vendors.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: temp-egress-via-approved-test-network
  namespace: analytics
spec:
  podSelector:
    matchLabels:
      app: export-job
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 192.0.2.0/24
      ports:
        - protocol: TCP
          port: 443
~~~

**Not a production time-bound exception.** Standard NetworkPolicy cannot select ServiceAccounts directly; **Pod labels** can be forged by actors authorized to edit labels. It lacks automatic expiry, FQDNs, DLP, HTTP methods, and TLS verification. Add external lifecycle controllers plus capable CNI/egress gateways.

### 22.1. Standard NetworkPolicy Does Not Isolate Egress by Default

Unless Pods already sit under egress isolation, adding one narrow allow policy **blocks nothing else**. Enforce CNI-backed **default-deny egress** plus explicit per-workload allows, auditing overlapping policies that additively widen traffic—including `hostNetwork` and node-level paths.

### 22.2. CNI Extensions Differ from Core NetworkPolicy

Some CNIs offer **FQDN policies, service-aware selectors, GlobalNetworkPolicy, or L7 rules**. These are **vendor-specific extensions**: verify versions, DNS TTL semantics, selectors, dataplanes, and active-flow revocation before porting CRDs between Cilium/Calico clusters.

### 22.3. Workload Identity vs. Pod Labels

If an exception targets **ServiceAccount `export-job`**, never treat label `app=export-job` as cryptographic identity. Pair **admission controllers, namespace RBAC, `serviceAccountName` locks, mTLS workload identities, CNI identity selectors, and proxy auth**.

### 22.4. Pod DNS Needs Explicit Paths

Default-deny breaks **CoreDNS/NodeLocal DNSCache** unless explicitly allowed. Permit only exact resolver TCP/UDP 53 paths per topology rather than opening global Internet DNS. When relying on CNI FQDN policies, lock down rogue resolvers and spoofed DNS replies too.

## 23. Cloud Egress and IAM Governance over Control Planes

Cloud layers span multiple controls across AWS/Azure/GCP:

| Layer | Examples | What Must Be Restricted? |
|---|---|---|
| **VPC/VNet routes** | Default routes → NAT, firewalls, transit | Stop bypassing central inspection |
| **Security groups / NSGs** | Scoped L4 outbound rules | Overbroad sources/ports/destinations |
| **Cloud network firewalls** | L3/L4, domain/app rules per product | Domain/IPv6/protocol quirks |
| **NAT gateways / egress IPs** | Stable partner source IPs | Never equate NAT IP with workload identity |
| **Proxies / SWGs** | HTTP domains/methods/DLP | Direct egress bypass |
| **Cloud IAM / RBAC** | Who edits firewalls, routes, SGs/NSGs | Self-opening rules or disabling logs |
| **Cloud audit / flow logs** | API edits vs. traffic tuples | Never mistake flow logs for API audits |
| **Private endpoints** | Reaching cloud services privately | Service IAM, endpoint policies, DNS, resource ownership |

### 23.1. AWS

- Security group egress targets IPs/CIDRs, SGs, or prefix lists where supported—**never HTTP FQDN allowlists**.
- For domain filtering, use **AWS Network Firewall, Route 53 DNS Firewall, or proxies** verified for exact capabilities and versions.
- Inspect **VPC route tables, NAT, IPv6 egress-only IGWs, VPC endpoints, and Transit Gateways** for inspection bypasses.
- CloudTrail/Config track rule edits; **VPC Flow Logs** capture metadata—neither replaces content DLP.
- Restrict IAM actions editing SGs/routes/firewalls, role assumptions, and CI privileges against self-exceptions.

### 23.2. Azure

- **Azure Firewall** enforces network/application rules per SKU; **NSGs** are L3/L4 and blind to HTTP methods or DLP bodies.
- Audit UDRs, NAT, private endpoints, app gateways/proxies, and DNS for FQDN enforcement.
- Never grant **Network Contributor/Owner** broadly to requesters merely needing an exception.
- Azure Activity Logs capture control-plane changes; verify current diagnostic/flow log support rather than legacy mechanisms.

### 23.3. Google Cloud

- VPC firewall capabilities and FQDN/domain rules depend on exact services and versions—never assume classic rules enforce FQDNs, TLS inspection, or expiry.
- Inspect **Cloud NAT, routes, Private Google Access, Private Service Connect, firewall policies, and Cloud DNS** against unmonitored exits.
- GCP IAM on networks and service accounts must prevent requesters from editing firewalls or impersonating deployers.
- **Cloud Audit Logs** and **VPC Flow Logs** answer different questions; check product coverage explicitly.

### 23.4. Never Copy Policy Syntax Across Clouds

AWS SCPs, Azure Policy/RBAC, and GCP Org Policies follow distinct semantics; **guardrails never act as allow grants**, and resource conditions vary per API. Design around **security intent + live effectiveness tests**, then translate cleanly per provider.

## 24. FQDN, DNS, SNI, TLS, and Destination Identity

**FQDN allowlists** beat broad CIDRs for partner APIs yet carry crucial nuances.

### 24.1. Distinct Names Across One Connection

| Field | Example | Who Controls / Observes? |
|---|---|---|
| DNS QNAME | `ingest.partner.example` | Client/resolver; needs trusted DNS path |
| DNS answer | `203.0.113.10` | Resolver/CDN; IPs shift frequently |
| TCP destination | `203.0.113.10:443` | Visible to L3/L4 firewalls |
| TLS SNI | `ingest.partner.example` | ClientHello when plaintext (obscured under ECH) |
| Certificate SAN | `ingest.partner.example` | TLS peer check (varies with interception) |
| HTTP `Host` / `:authority` | `ingest.partner.example` | L7 proxies with decryption/HTTP access |
| HTTP path | `/v1/batches` | L7 proxies/apps; invisible at L3 firewalls |
| SaaS tenant/account | `vendor-sandbox-account` | App/API/provider authorization |

**Never assume these match identically.** Redirects, CDNs, CNAMEs, shared hosting IPs, proxies, and TLS termination create divergence.

### 24.2. Shifting DNS Records and CDN IPs

Pinning today's resolved IP ignores vendor TTLs and breaks apps tomorrow. Opening whole cloud CIDRs to dodge breakage blows open exfil paths. Prefer **domain/service-aware proxies**, verifying **TLS server identity and tenant/account**, or strictly managed TTL-driven IP allowlists.

### 24.3. Blocking Spoofing and Rogue Resolvers

Attackers skip managed DNS using direct IPs, **DoH/DoT, or external resolvers**. DNS-backed FQDN enforcement requires locking down **approved resolver paths, CNI hooks, and fallback rules**—not just pretty dashboard domain lists.

### 24.4. SNI Is Not Hostname Verification

**SNI** is client-supplied handshake metadata, not verified destination proof—and **ECH** encrypts inner SNI on modern clients. Never base destination identity purely on cleartext SNI; combine **TLS certificate verification, proxy authorization, and data-path enforcement**.

### 24.5. Documentation IP Ranges

Ranges **`192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24`** are RFC 5737 TEST-NETs—never real vendor endpoints. In dual-stack setups, inspect **both IPv4 and IPv6**, DNS A/AAAA, `::/0`, and matching egress paths.

## 25. SaaS, Cloud Storage, and Endpoints Requiring App-Level Identity

SaaS platforms share domains/CDNs/cloud IPs across thousands of customers. **Allowing TCP 443 to a vendor hostname never ensures data lands solely inside your company tenant.**

### 25.1. Four Independent Verifications

1. **Network destination:** flows reach the exact endpoint via controlled PEPs.
2. **TLS server identity:** certificates/hostnames verify cleanly; unauthorized redirects blocked.
3. **SaaS account/tenant:** tokens/SSO roles restrict uploads to corporate tenants rather than personal workspaces.
4. **Data and operation:** data tier, bucket/object, HTTP method, and quota match approvals.

For example, an exception for **`storage.cloud.example`** must isolate **corporate buckets** from **personal buckets** using **cloud IAM/bucket policies, endpoint policies, DLP, or API gateways**—never hostnames alone.

### 25.2. Redirects and Multi-Domain Chains

APIs often 302-redirect to CDN or storage hosts. Never blanket-allow wildcards because an initial URL redirects—verify **hostnames, cert chains, redirect destinations, and forwarded payloads/headers**, approving domains narrowly or using redirect-aware proxies.

### 25.3. Artifact Downloads Differ from Data Uploads

**GETting signed patches** differs fundamentally from **POST/PUTting production datasets**. If proxies enforce HTTP methods, allow solely GET/HEAD toward mirrors; otherwise prefer **internal artifact mirrors**, signature provenance, and stricter egress—never putting "GET-only" in a ticket if the PEP ignores methods.

## 26. DLP Is a Second Barrier, Not an Afterthought

An exception can pass network rules while **failing data rules**. Even when `export-job` connects validly over HTTPS to a partner, it must still be stopped from uploading **customer SSNs, API keys, database dumps, or proprietary source code** outside approved classifications.

### 26.1. Classify Data Before Granting Exceptions

| Illustrative Class | Examples | Egress Condition |
|---|---|---|
| **Public** | Published marketing docs | Standard resource/network rules |
| **Internal** | Non-sensitive operational metrics | Business owner + valid destination |
| **Confidential** | Business strategy, internal source code | Security review, encryption, destination trust |
| **Restricted/regulated** | PII, financial records, secrets, backups | Data owner approval, DLP, purpose/retention guards |
| **De-identified aggregate** | Metrics verified for low re-identification risk | Verified anonymization + bounded transfers |

**Labels alone never prove safety.** Enforce anonymization/classification standards with evidence, mindful that hashed/pseudonymized fields can still allow re-identification.

### 26.2. Layered DLP Techniques

- **Content inspection/classification** where plaintext or pre-encryption access is authorized.
- **Exact data matching/fingerprinting** where supported, securing reference datasets tightly.
- **Secret scanning** for tokens/keys with context to curb false positives.
- **File type/size, upload method, and destination account/tenant checks.**
- **Pre-export redaction/masking/anonymization**, verified via automated tests.
- **Object-storage IAM, bucket policies, encryption, retention/expiry.**
- **Volume/rate quotas** catching anomalies (never equating low volume with zero leaks).
- **App-level export auth** validating user, tenant, object, and purpose.

### 26.3. DLP Bypasses via Encryption and Protocols

L3 firewalls cannot see HTTPS bodies; HTTP proxies may not decrypt **mTLS, cert-pinned clients, gRPC, QUIC, or custom encryption**. Where inspection is unviable, shift to **app-side DLP pre-upload**, dedicated pipelines, approved storage targets, scoped credentials, or compliant transports.

**Never weaken TLS or disable certificate verification just "to let DLP read traffic".** Any TLS interception requires strict privacy, crypto trust, legal, and security ops governance.

### 26.4. DLP Exceptions Differ from Egress Exceptions

Sometimes baseline networks allow a SaaS platform while DLP stops **restricted uploads**. Granting a DLP exception is an **independent decision** needing data owner, purpose, classification, legal basis, and controls—never bypass DLP simply because network access opened.

## 27. Security Event Logs, Integrity, and Correlation

Exceptions stay governable only when logs answer:

- **Who requested and approved?** Verified requester/approver identities with point-in-time entitlements.
- **What exact policy passed?** Policy hash, revision, source, target, protocol, data class, window.
- **Who deployed it?** Deployer principal, CI run, controller event, and API audit.
- **Which traffic moved?** Source principal, bytes, target, TLS/host metadata, verdicts, DLP results.
- **When did it end?** Creation, approval, apply, expiry, revocation, and verified-closure timestamps.
- **Any drift or bypass?** Live routes/firewalls/proxies, overlapping baseline allows, negative tests.

### 27.1. Illustrative Exception Event Schema

~~~json
{
  "schema_version": "1.0",
  "event_type": "EGRESS_EXCEPTION_ENFORCEMENT",
  "event_time": "2026-11-28T12:00:15.120Z",
  "ingest_time": "2026-11-28T12:00:17.350Z",
  "exception_id": "EGX-EXAMPLE-0042",
  "change_id": "CHG-EXAMPLE-42",
  "policy_revision": 3,
  "policy_digest": "sha256:example-not-a-real-digest",
  "environment": "production",
  "source_identity": "spiffe://prod.example/ns/analytics/sa/export-job",
  "destination": "ingest.partner.example",
  "destination_port": 443,
  "transport_protocol": "TCP",
  "approved_by": ["business-owner-1", "data-owner-2", "netsec-3"],
  "expires_at": "2026-11-28T12:00:00Z",
  "controller_action": "REVOKE",
  "pep_id": "egress-gateway-prod-a",
  "enforcement_revision": "egress-config-r17",
  "verified_new_flow_result": "DENY",
  "existing_session_status": "REMEDIATION_IN_PROGRESS",
  "closure_status": "PENDING_ACTIVE_SESSION_CHECK",
  "reason_codes": ["TIME_WINDOW_EXPIRED"]
}
~~~

**Illustrative schema**, not native vendor telemetry. Never emit `closure_status=CLOSED_VERIFIED` while active flows remain unchecked; maintain explicit status and evidence fields.

### 27.2. Event Time vs. Ingest Time

A late alert doesn't prove traffic violated policy post-expiry—compare **flow/decision time, controller revoke time, PEP reload time, and log ingest time**. Account for clock skew and async queues, stating timeline uncertainty openly.

### 27.3. Never Log Secrets or Sensitive Payloads

Never ship **access tokens, cookies, TLS private keys, API keys, raw customer payloads, or secret-bearing query URLs** to SIEMs just for egress audits. Retain **metadata, classifications, bytes, authorized fingerprint refs, exception IDs, and verdicts** under RBAC and retention caps.

### 27.4. Protect the Log Sink

Network deployers must never hold `DeleteAuditLog`, `StopLogging`, or retention-tampering rights. Separate IAM/log pipelines, replicate to tamper-resistant archives, and alert on silent collectors. **Zero logs never proves zero transfers.**

## 28. Detection Engineering for Time-Bound Exceptions

| Detection Hypothesis | Signal | Distinguish From |
|---|---|---|
| **Exception `ACTIVE` past expiry** | `expires_at` passed while rule still allows | Measured clock/propagation lag |
| **Rule broader than approval** | Live CIDR/port mismatches policy digest | IaC drift vs. approved emergency |
| **Self-approval / role conflict** | Requester = approver or deployer | Documented compensating controls |
| **Unapproved renewal** | `expires_at` shifted without new approval rev | Reviewed admin hotfix? |
| **Direct-to-Internet bypass** | Flows hitting NAT directly skipping proxy | Approved health checks / legacy paths |
| **DLP blocks during exception** | Proxy `ALLOW` while DLP `DENY`s upload | False positives vs. scope violation |
| **Volume exceeds budget** | Bytes/requests exceed approved cap | Retries or larger responses |
| **Out-of-allowlist destination** | TLS host/IP/CNAME/redirect deviates | Planned vendor endpoint shift |
| **Unusual DNS queries** | Rising domain entropy/volume from source | Valid telemetry/update agents |
| **QUIC or IPv6 bypass** | UDP 443 / AAAA escaping TCP/v4 rules | Unapproved client protocol upgrade |
| **Source identity drift** | Out-of-scope SA/Pod matches exception | Shared Pod labels / role abuse |
| **Invalid approver entitlement** | Approver lacked authority | Workflow bug or role offboarding lag |
| **Missing expiry job** | `ACTIVE` exception lacking watchdog/timer | Provisioning race or scheduler crash |
| **Logging gap during exception** | Ingest lag / dropped collector heartbeat | Scheduled collector maintenance |
| **Chronic emergency requests** | Weekly break-glass to same vendor | Architectural / baseline tech debt |
| **Long-lived flow post-revoke** | Existing socket keeps pushing bytes past expiry | Conntrack / active transfer job |

### 28.1. Exception Count Alone Misleads Risk

A team running 50 **15-minute R1 dev** exceptions carries less risk than one **R4 prod all-destinations** exception. Slice dashboards by **risk tier, source sensitivity, destination, data class, and cumulative open duration**.

### 28.2. Never Infer Malicious Intent from One Event

`DLP BLOCK`, high DNS entropy, or unfamiliar CDN IPs frequently reflect retries, redirects, or benign updates. Cross-check tickets, approvers, change windows, app logs, and flow/proxy logs, noting **confidence and limits** in alerts.

## 29. Read-Only Checks: Kubernetes, AWS, Azure, Google Cloud

Examples below support **authorized read-only diagnostics**, making zero resource changes. Never probe live production endpoints without permission, and protect command outputs that reveal internal topology or tags.

### 29.1. Kubernetes / CNI

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get networkpolicies --all-namespaces
kubectl get networkpolicy temp-egress-via-approved-test-network \
  -n analytics -o yaml
kubectl get pods -n analytics -l app=export-job -o wide
kubectl get serviceaccounts -n analytics

# Check current K8s permissions; creates no policy.
kubectl auth can-i get networkpolicies -n analytics
kubectl auth can-i patch networkpolicies -n analytics
~~~

**Limitations:** NetworkPolicy objects don't guarantee CNI enforcement, **other policies can additively allow**, and CNI-specific FQDN/global rules must be checked per product/version.

### 29.2. AWS CLI

~~~bash
aws sts get-caller-identity
aws ec2 describe-security-groups --region us-east-1
aws ec2 describe-route-tables --region us-east-1
aws ec2 describe-vpc-endpoints --region us-east-1
aws ec2 describe-flow-logs --region us-east-1

# Read-only CloudTrail Event History; bounded event types/timeframes.
aws cloudtrail lookup-events --region us-east-1 \
  --lookup-attributes AttributeKey=EventName,AttributeValue=AuthorizeSecurityGroupEgress
~~~

**Limitations:** `Describe` APIs report **configured state**, not full path traversal or DLP content. CloudTrail Event History covers narrow windows/events—never a substitute for full org audit archives.

### 29.3. Azure CLI

~~~bash
az account show
az network nsg list --resource-group example-network-rg
az network route-table list --resource-group example-network-rg
az network firewall list --resource-group example-network-rg
az monitor activity-log list --max-events 20
~~~

Substitute your authorized resource group; **never grant Network Contributor or widen outbound NSGs** just to bypass read permission gaps.

### 29.4. Google Cloud CLI

~~~bash
gcloud config get-value project
gcloud auth list
gcloud compute firewall-rules list --project=example-project-id
gcloud compute routes list --project=example-project-id
gcloud logging read \
  'logName:"cloudaudit.googleapis.com%2Factivity"' \
  --project=example-project-id --limit=20
~~~

**Limitations:** firewall/route lists omit org/folder hierarchical policies and TLS inspection. Inspect org policies, DNS, NAT, service accounts, and cloud audits where needed.

### 29.5. Intentional Traffic Verification

To prove **ALLOW pre-expiry and DENY post-expiry**, run bounded synthetic health checks (zero sensitive data) from an organization-managed **canary Pod/VM to a controlled test endpoint** inside the approved test plan. Never run **port scans, brute-force checks, real-data uploads**, or ad-hoc production firewall edits just to "verify".

## 30. Metrics, SLOs, and Dashboards

| Metric | How Measured | True Operational Goal |
|---|---|---|
| **Time-bounded coverage** | % `ACTIVE` exceptions holding `expires_at` + revoke job | Eliminate orphaned grants |
| **Approval integrity** | % exceptions matched to valid approvers/digests | Stop self-approvals |
| **Scope compliance** | Live source/dest/protocol vs. approved intent | Zero overbroad rules |
| **Activation delay** | `approved`/`effective_from` → verified `ACTIVE` | Track readiness and friction |
| **Expiry-to-deny latency** | `expires_at` → verified deny of new flows | Close exceptions on schedule |
| **Active-session termination lag** | `revoke` → zero active bytes/flows per SLO | Stop lingering transfers |
| **Reconciliation error rate** | Failed/pending/partial PEP mutations | Keep controllers reliable |
| **Overdue `ACTIVE` exceptions** | Rules still allowing past deadline | Immediate high-priority alerts |
| **Renewal rate** | Share and count of renewals | Expose baseline design debt |
| **Emergency exception rate** | Break-glass counts per team/risk | Curb emergency abuse |
| **DLP override frequency** | DLP exceptions per data class | Keep sensitive exports rare |
| **Volume per exception** | Transferred bytes vs. approved cap | Spot unexpected data spikes |
| **Bypass coverage** | % sensitive sources blocking direct exits | Measure defense in depth |
| **Telemetry integrity** | Collector heartbeats, lag, dropped events | Never mistake silence for safety |
| **Operational impact** | False denies, SLIs, support tickets | Keep valid workflows smooth |

### 30.1. Avoid High-Cardinality Metric Labels

Keep **`exception_id`, `user_id`, `request_id`, full URLs, and tokens** out of high-volume metric labels; label metrics by **`risk_class`, `environment`, `enforcement_system`, and `result`**, leaving specific IDs inside RBAC-protected logs.

### 30.2. SLOs Must Specify Exactly What Is Measured

"100% exceptions expire on time" is ambiguous—**ticket `Closed`** vs. **network-layer `DENY`**? Measure **actual effective PEP states** and active-flow settlement. When live data-plane tests can't run on every single cutoff, state **verification coverage and confidence** instead of faking `PASS`.

## 31. Access Reviews and Retiring Stale Exceptions

Healthy programs continuously prune **policy debt**:

- Which exceptions keep getting renewed repeatedly, and why?
- Which rules show **expired tickets yet active flows**?
- Which opened destinations show zero traffic from any app?
- Who approved/deployed them, and do those people still hold matching roles?
- Did partners change hostnames, cloud accounts, tenants, or cert trust?
- Could apps migrate from direct Internet egress to **vendor private links / sanctioned SaaS connectors**?
- Do real transfers still match approved DLP classifications?
- Do **duplicate allow paths** keep traffic open even after deleting one rule?
- Should mature exceptions graduate into **formal reviewed baselines** instead of renewing endlessly?
- Are log retention, owner tags, and expiry alerts still healthy?

### 31.1. Never Blindly Delete Legacy Rules Without Change Context

An active expired exception is a **policy violation needing resolution**, yet yanking rules mid-flight risks production outages. Confirm **ownership, inspect overlapping allows, apply safe deny/rollback controls, log incidents, and run postmortems**—instead of ignoring overdue rules forever.

## 32. Standard Egress Exception Runbook

### Step 1 — State Need and Data

Requester documents **business outcome, app/owner, source identity, destination, protocol/port, data class, volume, time window, and rollback**—justifying why existing baselines, **internal mirrors, proxies, or sanctioned transfer paths** cannot serve it.

### Step 2 — Inventory Trust Path

Trace **source → CNI/host firewall → cloud routes/NAT → egress proxy/firewall → DNS/TLS → vendor API**, pinning where **source, host, method, and DLP** enforce. Check IPv4/IPv6, QUIC, private endpoints, VPNs, and direct-origin bypasses.

### Step 3 — Assess Risk and Approval

Assign risk tier from data sensitivity, source criticality, target trust, scope, and duration. Confirm independent entitled approvers sign the **canonical policy digest**.

### Step 4 — Check Capabilities and Rollback

Confirm PEPs enforce the **exact destination/HTTP actions**, terminate active sessions per SLO, keep healthy expiry schedulers, and support **negative tests**. Where critical enforcement is missing, **redesign or reject** instead of calling weak allowlists safe.

### Step 5 — Deploy via Protected Identity

Protected CI rolls out the exact approved version tagged with **`exception_id`, expiry, owner, and `policy_revision`**, registering the revocation job beforehand. Never hand broad firewall admin rights to requesters.

### Step 6 — Verify `ACTIVE` with Positive/Negative Tests

Canary workload calls the authorized test endpoint via gateway/DLP; verify out-of-scope sources and destinations fail with `DENY`, checking IPv6, NodePort, and NAT bypasses.

### Step 7 — Monitor While Open

Watch byte budgets, DLP verdicts, unexpected targets, source drift, collector health, approaching deadlines, and owner readiness. Trigger **early revocation** per IR plans upon exfil signals.

### Step 8 — Close on Schedule

Controller revokes rules, settles active flows, verifies **new-flow `DENY`** across all PEPs/regions, and logs exact timestamps. Failures flip to **`REVOCATION_FAILED`**, paging SOC/NetSec.

### Step 9 — Post-Review

Archive full evidence, assess actual exposure, review renewal/drift causes, and clean up orphaned DNS, firewall, prefix list, and CI permissions.

~~~mermaid
flowchart TD
    A[Request + source/dest/data + TTL] --> B[Risk + independent approval]
    B --> C[Policy digest + capability checks]
    C --> D[Deploy via protected CI]
    D --> E[ALLOW right path / DENY wrong path]
    E --> F[Monitor quota + DLP + expiry]
    F --> G[Auto revoke at deadline]
    G --> H{Data-plane deny and active flows resolved?}
    H -- Yes --> I[CLOSED_VERIFIED + evidence]
    H -- No --> J[REVOCATION_FAILED + escalation]
~~~

## 33. Runbook for Auto-Expiry, Renewals, and Proof of Closure

### 33.1. Before the Deadline

1. Register a persistent revisioned revoke job the moment an exception turns **`ACTIVE`**.
2. Keep an **independent watchdog** hunting `ACTIVE` exceptions past `expires_at`.
3. Warn owners pre-expiry if work runs long—**zero auto-renewals**.
4. Process renewals via **new approvals/revisions pre-deadline** under risk review; never mutate `expires_at` in place.
5. Keep retries idempotent so retried revokes never spawn duplicate rules.

### 33.2. At the Deadline

1. Verify trusted UTC clock, revoked/expired status, and active revision.
2. Delete/disable **only exception-owned rules** across target PEPs without touching baselines.
3. Settle active sessions, NAT entries, and connection pools per SLOs and vendor support.
4. Confirm effective policy post-propagation.
5. Run safe negative tests from test sources; if alternate rules still allow traffic, report **exception closure failed to shut data path** and hunt duplicates.
6. Check long-running export jobs and app-level grants.
7. Set **`CLOSED_VERIFIED`** solely after all evidence checks out.

### 33.3. If Revocation Fails

- Record **`REVOCATION_FAILED`** listing `exception_id` and affected PEPs—never falsely succeed.
- Retry with backoff and **idempotent resource IDs**, careful not to delete rules belonging to freshly approved renewals.
- Page on-call/SOC and assess exposure.
- Apply **higher-layer denials, workload/gateway isolation, or narrow route blocks** under incident authority.
- Verify intact logging and preserve error timelines.
- Close incidents only once **live data-plane access is blocked** and owner-verified.

### 33.4. When Overlapping Policies Also Allow Traffic

If removing an exception still leaves baseline paths open to the target, negative probes return `ALLOW`. Never report "exception closed = path blocked" while other allows persist. Separate two questions: **(a) was the exception grant removed? (b) is the unauthorized path still reachable?** Evaluate the **effective union policy**.

## 34. Emergency Exceptions and Leakage Incidents

### 34.1. Emergency Opening

When severe incidents demand temporary vendor support outbound access:

- Incident commander logs **incident ID, exact source, vendor target, reason, expected payload, and max duration**.
- Security on-call reviews risk and approves via **pre-built break-glass**, backed by independent audit.
- Automation deploys the **shortest feasible window**, full logs, and pre-registered auto-revoke.
- Never open **all destinations/protocols** when one vendor HTTPS/443 host suffices.
- Tag **`emergency`**, alert SOC, arm kill switches, and schedule post-review.
- Post-recovery, revoke and settle active sessions—reviewing whether emergencies indicate missing sanctioned connectors.

### 34.2. Suspected Exfiltration During an Active Exception

**Signal:** DLP catches sensitive uploads or byte spikes while a production exception is **`ACTIVE`**.

**Step 1 — Confirm:** pull `exception_id`, approver, policy version, source principal, destination, DLP reason, timestamps, bytes, and app ops. Separate **blocked attempts** from **confirmed delivered bytes**.

**Step 2 — Contain:** trigger controller **early revocation**, tighten source routes/egress gateways, block explicit targets, and restrict abusable credentials—preserving audit trails and unrelated production links.

**Step 3 — Scope:** check **IPv4/IPv6, alternate hosts, QUIC, DNS, NAT, cloud accounts, mirrors, and VPN routes**, separating proxied vs. direct paths.

**Step 4 — Data impact:** data owners and DLP establish **what data left, to which account, volume, and delivery receipts**—network byte counts alone never verify payload sensitivity.

**Step 5 — Root cause:** inspect requests/approvals, SoD, CI roles/branch rules, FQDN/TLS mappings, controller TTLs, drift, and log gaps.

**Step 6 — Recover:** restore essential flows via fresh fully approved exceptions if warranted, fix architectures, tighten tests/detections, rotate scoped creds, and refresh runbooks.

### 34.3. Never Use Emergencies to Bypass DLP

If vendor support asks for full customer database uploads, evaluate **data volume/sensitivity, contracts, data owners, and legal/privacy duties**, favoring **masked/anonymized/sampled subsets** rather than turning off DLP. Emergencies shorten approval chains—**never data accountability**.

## 35. Twelve Real-World Scenarios

### A — One Hostname Approved, Whole Internet Opened

**Scenario:** Requester obtains approval for `ingest.partner.example:443`, while CI pushes `0.0.0.0/0 TCP 443` to "dodge DNS issues".

**Risk:** Workload reaches every HTTPS endpoint online, including personal file-sharing sites. **Destination CIDR `0.0.0.0/0` never equals an FQDN allowlist.**

**Action:** Roll back the broad rule, resolve why FQDN enforcement failed, deploy domain-aware proxies or compliant vendor endpoints, verify direct-IP/IPv6 blocks, and refuse calling misaligned scopes approved.

### B — Ticket Closed While Bytes Keep Flowing

**Scenario:** Egress rule deletes cleanly at 12:00, yet an active HTTP/2 socket keeps shipping requests at 12:05.

**Cause:** Stateful firewall conntrack or proxy pools left existing sessions alive; ticket closure skipped data-plane checks.

**Action:** Implement **active session termination**, app job cutoffs, or short connection lifetimes per PEP capabilities, measuring **expiry-to-last-byte** instead of rule-delete timestamps.

### C — Requester Self-Approves by Editing Workflows

**Scenario:** A non-approver engineer edits a protected CI workflow to inject `approved` flags and deploy under production roles.

**Cause:** Approval state lived inside requester-modifiable files; SoD existed only on paper.

**Action:** Anchor approvals in trusted out-of-band systems binding canonical policy digests, lock repo/workflow admin roles, re-verify roles pre-apply, and audit control-plane edits.

### D — SaaS DNS Shifts to New CDN IPs

**Scenario:** An IP allowlist works on day one until vendor CDN rotation breaks connections hours later.

**Risk:** Ops widens rules to entire cloud CIDR blocks, exploding exfiltration surface.

**Action:** Switch to **provider-backed FQDN rules or trusted egress proxies**, validating TLS server identity, redirects, DNS TTLs, and vendor docs—never equating SNI with cert identity.

### E — Kubernetes Pod Forges Label to Hijack Exception

**Scenario:** NetworkPolicy selects `app=export-job`; another team holding Pod creation rights in that namespace attaches the exact label.

**Cause:** Labels are mutable Kubernetes metadata, not cryptographic workload identity.

**Action:** Harden namespace RBAC/admission, verify ServiceAccount/workload identities at egress gateways, use tighter CNI selectors, isolate namespaces, and negative-test rogue Pods.

### F — TCP 443 Allowed, Restricted Data Uploaded

**Scenario:** Approved export job hits partner HTTPS cleanly while accidentally shipping customer PII instead of aggregates.

**Cause:** Network policies inspect only host/port; DLP/app export guards were absent or bypassed.

**Action:** Engage data owners, validate classification, enforce masking/tenant/resource auth, assess exposure, block non-compliant uploads, and verify downstream receipt.

### G — DLP Blocks Upload While Firewall Logs `ALLOW`

**Scenario:** Firewalls pass TCP while proxy DLP blocks the sensitive HTTP POST.

**Interpretation:** **Network `ALLOW`** and **data `DENY`** do not conflict. Log `decision_source`, HTTP op, and final verdict explicitly—do not assume vendor receipt.

### H — Exception Covers IPv4 While Client Uses IPv6

**Scenario:** Egress proxy caps IPv4 hosts while dual-stack nodes/Pods route directly over IPv6 lacking `::/0` controls.

**Risk:** Traffic bypasses PEPs entirely while dashboards report one allowed domain.

**Action:** Audit DNS AAAA, cloud IPv6 egress, node routes, CNI/host policies, and IPv6 proxy coverage; negative-test both families post-revoke.

### I — Renewal Collides with In-Flight Revocation

**Scenario:** Renewal passes at 11:59 just as the 12:00 scheduler deletes the prior revision's rule.

**Cause:** Concurrent writes lacking revision locks/atomic CAS caused stale deletes or runaway allows.

**Action:** Key controllers on **`exception_id + immutable revision`**, compare-and-swap transitions, and idempotent reconciliation, validating final state across all PEPs.

### J — Shared Cloud Storage Domain, Wrong Bucket/Tenant

**Scenario:** Shared cloud storage FQDN allowed; workload tokens `PUT` objects into an external account's bucket.

**Cause:** Hostnames identify platforms, not customer tenants or buckets.

**Action:** Bind **cloud IAM, endpoint/resource policies, scoped app tokens, and bucket/account identities** alongside DLP/app controls—never hostname allowlists alone.

### K — Emergency Exception Renewed Indefinitely

**Scenario:** Weekly 30-minute break-glass grants keep opening to the same partner API for "prod support".

**Problem:** Recurring business traffic disguised as emergencies skips architecture reviews and piles up risk.

**Action:** Track frequency, cumulative duration, and threat models—graduate mature needs into sanctioned connectors/baselines while auditing every emergency review.

### L — Scheduler Outage Leaves Rules `ACTIVE` Past Expiry

**Scenario:** A cron scheduler crash leaves 23 expired exceptions active while tickets show `Closed`.

**Action:** Independent watchdogs flag **`overdue ACTIVE`**, triggering risk triage, controlled reconciliation/denies, session checks, and durable scheduler restoration—setting `enforced_closed_at` only with verified proof.

## 36. 48-Case Matrix: ALLOW / DENY / EXPIRE / REVOKE

Tests run strictly on **organization-authorized lab sources/endpoints**—never triggering real exfiltration, shipping customer data, scanning public ranges, or mutating live production firewalls out-of-change.

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| **T-01** | Request holds requester, business owner, source, destination | `ACCEPT_FOR_REVIEW` | Schema validation |
| **T-02** | Missing `expires_at` | `DENY` request | Validation error |
| **T-03** | `effective_from` after `expires_at` | `DENY` request | Time validation |
| **T-04** | TTL exceeds risk maximum | `DENY` / escalation | Risk policy verdict |
| **T-05** | Timestamp lacks UTC/offset | `DENY` or verified normalization | Canonical timestamp |
| **T-06** | Requester equals approver under SoD | `DENY` / independent review | Workflow audit |
| **T-07** | Approver lacks prod entitlement | `DENY` | Entitlement snapshot |
| **T-08** | Restricted data lacks data owner approval | `DENY` | Data approval state |
| **T-09** | Approval digest mismatches apply bundle | `DENY` deployment | Canonical digest check |
| **T-10** | Approval revoked pre-apply | `DENY` deployment | Workflow state |
| **T-11** | Requester edits destination post-approval | Re-approval required | Revision mismatch |
| **T-12** | Request embeds unapproved wildcard | `DENY` | Policy-as-code output |
| **T-13** | Valid source ServiceAccount | `ALLOW` inside window | Identity/flow test |
| **T-14** | Pod in wrong namespace/identity | `DENY` | CNI/proxy verdict |
| **T-15** | Pod spoofs label with wrong workload principal | `DENY` at identity-aware PEP | mTLS/identity log |
| **T-16** | Valid target hostname and TLS identity | Scoped `ALLOW` | Proxy/TLS log |
| **T-17** | Direct IP to different host in same cloud CIDR | `DENY` | Effective route/proxy check |
| **T-18** | Vendor redirects to unlisted hostname | `DENY` or re-review | HTTP redirect log |
| **T-19** | TLS cert/SAN mismatches approved host | `DENY` | TLS verification log |
| **T-20** | TCP 443 `ALLOW` vs. UDP 443/QUIC | `DENY` out-of-policy transport | Firewall/flow log |
| **T-21** | Valid IPv4 source/destination | `ALLOW` matching rule | IPv4 flow test |
| **T-22** | Unapproved IPv6 route | `DENY` | IPv6/AAAA probe |
| **T-23** | DNS hits unapproved resolver | `DENY` / alert | DNS policy log |
| **T-24** | External DoH/DoT bypass attempt | `DENY` when out of policy | Proxy/firewall probe |
| **T-25** | HTTP `POST /v1/batches` exact endpoint | `ALLOW` at L7 PEP | Proxy route log |
| **T-26** | HTTP `POST /admin` or disallowed method | `DENY` when L7 constrained | HTTP decision log |
| **T-27** | Verified anonymized payload in approved tier | `ALLOW` per DLP rules | DLP/app event |
| **T-28** | Synthetic sensitive canary payload out of class | `DENY` via DLP | DLP alert (no real PII) |
| **T-29** | Transfer bytes exceed approved cap | `DENY` / throttle / alert per PEP | Gateway byte counter |
| **T-30** | Exact corporate SaaS tenant | `ALLOW` with valid authz | SaaS/API policy |
| **T-31** | Shared domain, external bucket/tenant | `DENY` via app/service policy | Cloud audit |
| **T-32** | Attempt before `effective_from` | `DENY` | Time-window probe |
| **T-33** | Inside active window and exact scope | `ALLOW` | PEP + flow log |
| **T-34** | New connection after `expires_at` | `DENY` within SLO | Negative canary |
| **T-35** | Pre-existing connection at expiry | Blocked/terminated per SLO | Session/byte telemetry |
| **T-36** | Export job started pre-expiry | Halted/reconciled per data policy | App job audit |
| **T-37** | Early revoke by security owner | New traffic `DENY` | Revoke log + PEP |
| **T-38** | Approval revoked mid-window | Controller revokes per policy | Workflow + audit |
| **T-39** | Renewal with fresh approval, identical scope | Seamless versioned update | Policy digest/sessions |
| **T-40** | Renewal lacking re-approval | `DENY` | Controller validation |
| **T-41** | Simultaneous renewal + scheduled revoke | Clean winning version; no stale allow | CAS/idempotency logs |
| **T-42** | Expiry scheduler crash | Watchdog alerts and reconciles | Overdue detector |
| **T-43** | One-region PEP offline during revoke | `REVOCATION_FAILED` + escalation | Per-PEP state |
| **T-44** | Overlapping baseline allow rule exists | Refuse reporting data path `DENY` | Effective-policy check |
| **T-45** | Deployer role cannot disable logging | Audit logs remain intact | IAM simulation/audit |
| **T-46** | Direct NAT/VPN route skips egress proxy | `DENY` via segmentation | Route/flow canary |
| **T-47** | Emergency exception expires | Revoked + alerted + post-reviewed | Incident + closure record |
| **T-48** | Policy rollback post-test | Baseline `ALLOW`, exception `DENY` | Regression suite |

### 36.1. `ALLOW` and `DENY` Tests Prove Different Things

In-window **`ALLOW`** confirms business reachability; **wrong-source, wrong-target, and post-expiry `DENY`** confirms exceptions never sprawl. Run both against **live effective PEPs**, never policy linters alone.

### 36.2. Never Equate Controller `REVOKE` with Killing Active Flows

Logging **`Controller REVOKE`** does not prove active TCP sockets closed. Tests T-35/T-36 require measuring **session counts, NAT/conntrack state where accessible, proxy bytes, job status, and app audits** against SLOs. Where PEPs cannot kill sockets, document the gap and tighten app-layer expirations.

### 36.3. Negative Testing Without Harming Production

Use **canary sources + non-sensitive synthetic payloads** inside labs against controlled org/partner sandboxes. Where production probes are disallowed, pair **static simulation, cloud reachability analyzers, staging regression suites, and data-plane audits**—never transmitting real data externally just to prove blocks.

## 37. Common Misconceptions and Accurate Reality

| Misconception | Accurate Reality |
|---|---|
| **"An approved ticket controls traffic automatically."** | Tickets declare intent; PEPs must apply and pass live checks. |
| **"Writing expiry in a firewall comment suffices."** | Comments don't enforce; deploy schedulers or native TTLs. |
| **"Closed ticket means the rule is gone."** | Requires live config and data-plane checks. |
| **"Deleting a rule kills every active TCP socket."** | Stateful conntrack and proxy pools keep active sockets alive. |
| **"Expired JIT deployer IAM closes the firewall."** | Deployer IAM and rule lifecycles are independent. |
| **"Requesters can sign `approved=true` in PRs."** | Approvals require trusted workflows and independent roles. |
| **"One 'OK' comment counts as binding approval."** | Bind identity, role, digest, scope, and timestamp. |
| **"Renewals just mean editing `expires_at`."** | Renewals are fresh revisions requiring re-approval. |
| **"Strong MFA justifies exceptions automatically."** | Authentication never replaces risk/data-owner authorization. |
| **"Domain wildcards beat CIDRs automatically."** | Wildcards span unrelated tenants; bind exact identities. |
| **"FQDNs stay on fixed IPs forever."** | DNS/CDNs rotate IPs, CNAMEs, and IPv4/IPv6 continuously. |
| **"SNI proves an authorized destination."** | SNI is client-asserted; check TLS certs/trust/endpoints. |
| **"Allowing TCP 443 permits only HTTPS GET."** | L4 firewalls miss HTTP methods, POSTs, gRPC, and tunnels. |
| **"Blocking TCP 443 blocks QUIC too."** | QUIC runs on UDP/443; govern UDP separately. |
| **"IPv4 egress blocks suffice on dual-stack."** | Enforce IPv6 routes, AAAA, and `::/0` equally. |
| **"Kubernetes NetworkPolicy supports native `expires_at`."** | Core NetworkPolicy lacks TTL, FQDN, and L7 DLP fields. |
| **"Adding one allow NetworkPolicy blocks everything else."** | Verify egress isolation and overlapping additive allows. |
| **"Pod labels prove cryptographic workload identity."** | Labels are mutable; lock via RBAC/admission + verified identity. |
| **"AWS Security Groups filter HTTPS hosts by FQDN."** | SGs filter L3/L4 IPs/ports/SGs, not L7 FQDNs. |
| **"SaaS domains guarantee the right corporate tenant."** | Shared domains serve all customers; bind IAM/tenant rules. |
| **"HTTPS TLS stops exfiltration automatically."** | TLS encrypts unauthorized uploads too. |
| **"DLP isn't needed once egress domains are allowlisted."** | Data tier, operations, and tenants still need enforcement. |
| **"TLS decryption is always the top DLP solution."** | Carries privacy, mTLS, pinning, and key risks; weigh app DLP. |
| **"Zero flow logs means zero traffic."** | Collectors fail or traffic routes around sensors. |
| **"A DLP `BLOCK` proves data was stolen."** | Blocked attempts differ from confirmed deliveries. |
| **"No WAN egress means zero leaks."** | Data leaks via SaaS APIs, private endpoints, partner VPNs, DNS. |
| **"Tiny exceptions don't need owners."** | Owners, approvals, and expiries drive cleanup accountability. |
| **"Emergencies skip audit trails."** | Emergencies need tighter TTLs, alerts, and post-reviews. |
| **"Removing one rule closes the path completely."** | Duplicate rules, alternate routes, or baseline allows may remain. |
| **"Every cloud/proxy handles expiry and FQDNs identically."** | Check exact product docs and test live effective behavior. |

## 38. Exception Approval and Operations Checklist

- [ ] Clear business justification evaluated against existing baseline alternatives.
- [ ] Unique `exception_id`, requester, business owner, and on-call contact assigned.
- [ ] Source tightly scoped by workload/user/namespace/account—not broad CIDRs.
- [ ] Destination verified by FQDN/TLS identity/account or narrow approved CIDR.
- [ ] Protocol, port, and IPv4/IPv6 specified; UDP/QUIC not added implicitly.
- [ ] Data classification, purpose, and data/privacy owner approval obtained where warranted.
- [ ] Any L7 HTTP method/path/tenant constraints backed by capable PEPs.
- [ ] Any volume/byte/rate budgets enforced and metered live.
- [ ] Risk tier and max TTL aligned to sensitivity.
- [ ] `effective_from` / `expires_at` recorded in UTC via reliable server clocks.
- [ ] Approver identity, entitlement, and SoD independence verified.
- [ ] Approval cryptographically bound to canonical policy payload, digest, and revision.
- [ ] Any edits to source, destination, data, or duration trigger re-approval.
- [ ] Protected CI blocks requesters from tampering with policies, admission, or deployer roles.
- [ ] Workload identities authenticated; Pod labels/SAs locked via RBAC/admission.
- [ ] Managed DNS resolvers, CDN/CNAME churn, and vendor IP rotations handled safely.
- [ ] TLS server certs/hostnames validated—never trusting client-asserted SNI alone.
- [ ] IPv6/`::/0`, direct Internet, partner VPNs, alternate DNS/DoH, and private endpoints accounted for.
- [ ] Firewalls/CNIs/proxies/gateways cover all paths with bypasses closed.
- [ ] CNI/cloud policy semantics checked per exact product and version.
- [ ] Third-party SaaS traffic restricted to corporate accounts/tenants/objects via IAM/app rules.
- [ ] DLP enforcement verified using synthetic test payloads (zero real PII).
- [ ] TLS validation never weakened merely for content inspection.
- [ ] Sensitive exceptions denied if critical DLP sits offline under fail-closed policy.
- [ ] Auto-revocation job scheduled ahead of or atomically with apply.
- [ ] Scheduler persists state durably across restarts with watchdogs and reconciliation.
- [ ] `exception_id`, owner, and expiry attached to PEP resource metadata where supported.
- [ ] Deployed configuration matches exact pre-approved plan without drift.
- [ ] Marked `ACTIVE` strictly after PEP apply and positive/negative checks pass.
- [ ] Monitored for bytes, DLP blocks, source/target drift, and collector health.
- [ ] Owners alerted pre-expiry; zero traffic-driven auto-extensions.
- [ ] Early revocation API/runbook and authority clearly established.
- [ ] New flows blocked within approved expiry SLO.
- [ ] Active TCP/HTTP/2/QUIC/gRPC connections handled per SLO and PEP support.
- [ ] Post-expiry negative canary executed safely without broad scans.
- [ ] Duplicate allow paths surfaced cleanly rather than faking blocked status.
- [ ] Multi-region/multi-PEP revocation failures escalated immediately.
- [ ] Rule cleanup remains idempotent without touching baselines or renewed versions.
- [ ] `REVOCATION_FAILED` status and recovery runbooks implemented.
- [ ] Cloud IAM/CI roles blocked from disabling audits, forging approvals, or escalating.
- [ ] Security logs capture actors, approvers, digests, sources/targets, timestamps, revisions, and states.
- [ ] Logs apply redaction, RBAC, retention, and integrity—zero raw tokens or payloads.
- [ ] Dashboards surface overdue-active grants, revoke lag, chronic renewals, and high-risk items.
- [ ] Emergency openings require incident IDs, short TTLs, paging alerts, audits, and post-reviews.
- [ ] Vendor/SaaS contracts, retention, and transfer rights reviewed where needed.
- [ ] Chronic repeat exceptions routed to architecture/baseline reviews.
- [ ] On decommission, orphaned firewall rules, proxy entries, DNS rules, and IAM grants cleaned up.
- [ ] Ticket `Closed` never confused with data-plane `CLOSED_VERIFIED`.

## 39. Self-Check Questions

**1. How does a time-bound egress exception differ from baseline policy?**  
An exception grants scoped, temporary access for a specific need, source, destination, data tier, and time window under independent approval and auto-revocation; baselines cover enduring architectural flows under periodic governance.

**2. Why isn't writing `expires_at` in a ticket enough?**  
Firewalls, proxies, and CNIs don't enforce tickets. Controllers or native TTLs must remove grants, handle active flows, and verify live `DENY` at PEPs.

**3. Why shouldn't requesters self-approve exceptions?**  
Requesters prioritize shipping their task; SoD brings independent scrutiny over risk, data class, minimal scope, and blast radius.

**4. What must approvals bind to?**  
Approver identity/entitlements, source/destination/protocol/data class, exact policy digest/revision, window, and timestamps—any material change demands re-approval.

**5. If a JIT deployer IAM role expires, does the rule it created vanish?**  
No. Deployer API permissions and network rule lifecycles differ; auto-revocation must run independently.

**6. Does a DNS/FQDN allowlist ensure data reaches only the company's vendor account?**  
No. Shared hosts serve many tenants/buckets; enforce cloud IAM, SaaS tenant scoping, and app/DLP controls.

**7. Why isn't SNI proof of a legitimate destination?**  
SNI is client-supplied, hideable via ECH, and decouples from HTTP Host; enforce TLS peer verification, trusted proxies, and endpoint checks.

**8. How do you handle rotating vendor CDN IPs?**  
Use domain-aware proxies or provider-managed dynamic rules paired with DNS/TLS verification and testing—never opening giant cloud CIDRs just to stop timeouts.

**9. Why can't standard Kubernetes NetworkPolicy implement time-bound egress alone?**  
It lacks native `expires_at`, FQDN, HTTP path, and DLP fields; pair with lifecycle controllers, CNI extensions, or egress gateways.

**10. Why isn't label `app=export-job` trustworthy workload identity?**  
Anyone authorized to edit Pod labels can claim it. Lock via RBAC/admission plus verified ServiceAccount/mTLS identities.

**11. Can an HTTPS proxy always inspect payloads for DLP?**  
Depends on architecture, TLS interception authority, and protocols; proxies can't inspect everything, and TLS must never be weakened blindly.

**12. Does network connectivity permission imply permission to export PII?**  
No. App/data owners and DLP must independently authorize data categories and export actions.

**13. Why might deleting a firewall rule leave active TCP sessions running?**  
Stateful conntrack tables and proxy pools keep existing connections open; explicitly enforce session termination and app cutoffs.

**14. What does a legitimate renewal require?**  
New request, justification, updated scope/deadline, entitled approver re-signoff, fresh policy digest, verification tests, and rescheduled revocation.

**15. If the scheduler crashes leaving 20 overdue rules, what must happen?**  
Watchdog flags `REVOCATION_FAILED`, pages NetSec/SOC, runs controlled reconciliation/denies, verifies live data planes, and captures incident evidence.

**16. How does a DLP `BLOCK` differ from a confirmed data leak?**  
A `BLOCK` records refusal at the DLP layer; confirming a leak requires delivery bytes, app logs, and payload/recipient evidence.

**17. Does an `ALLOW` or `DENY` on one PEP prove all network paths agree?**  
No. Duplicate allows, alternate NAT/VPNs, IPv6, and bypasses may exist—verify full effective paths.

**18. Do emergency accesses still require approval and expiry?**  
Yes. Workflows compress under incident authority yet still enforce scope, short TTLs, alerts, audits, and post-reviews.

**19. Which timestamps should SLOs measure at exception closure?**  
Beyond ticket closure, track **`expires_at` → new-flow `DENY`**, **`revoked_at` → active-flow settlement**, and per-PEP enforcement states.

**20. When an exception keeps renewing repeatedly, what is the durable fix?**  
Assess whether the need is permanent; build a sanctioned connector/private integration or formally update the baseline under security/data approval rather than renewing forever.

## 40. References

- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, information flow enforcement, least privilege, configuration change control, audit, and monitoring.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity, per-resource authorization, and policy enforcement.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): collecting and protecting investigative logs.
- [CIS Controls v8](https://www.cisecurity.org/controls/v8): account management, secure config, data protection, and network monitoring.
- [MITRE ATT&CK — Exfiltration Over Web Service (T1567)](https://attack.mitre.org/techniques/T1567/): data transfer risks over legitimate SaaS/web services.
- [MITRE ATT&CK — Exfiltration Over Alternative Protocol (T1048)](https://attack.mitre.org/techniques/T1048/): exfiltration via alternate protocols.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): validating destinations, DNS, allowlists, and blocking server-side requests to disallowed targets.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): safeguarding credentials and stopping leaks.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): audit event design, log injection, and sensitive-data minimization.
- [Open Policy Agent — Documentation](https://www.openpolicyagent.org/docs): policy-as-code/Rego for validating exception prerequisites.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): capabilities and limits of standard egress policies.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): governing create/patch rights and ServiceAccounts.
- [AWS Security Groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html): VPC outbound rules and filter scopes.
- [AWS Network Firewall](https://docs.aws.amazon.com/network-firewall/latest/developerguide/what-is-aws-network-firewall.html): traffic inspection and service-aware filtering.
- [AWS VPC Flow Logs](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html): flow metadata telemetry.
- [Microsoft Learn — Azure Firewall](https://learn.microsoft.com/en-us/azure/firewall/overview): network/application rules and logging.
- [Microsoft Learn — Azure Network Security Groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview): L3/L4 filtering.
- [Google Cloud — VPC Firewall Rules](https://cloud.google.com/firewall/docs/firewalls): firewall tiers and scopes.
- [Google Cloud — VPC Flow Logs](https://cloud.google.com/vpc/docs/using-flow-logs): network flow telemetry.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS channel protection and visibility limits.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods/paths/hosts and layered policy enforcement.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737): TEST-NET addresses used in examples.
- [RFC 4193 — Unique Local IPv6 Unicast Addresses](https://www.rfc-editor.org/rfc/rfc4193): IPv6 private/local addressing in network designs.

**Remember:** A **time-bound and approver-governed egress exception** must bind a **specific source, destination, protocol, data tier, time window, and authority**, anchored by **trusted approvals, digests/versions, SoD, and real enforcement**. Never mistake an **Approved ticket** for safe traffic, nor a **Closed ticket** for blocked packets. Sound design pairs **durable auto-revocation, verified new-flow blocking, active-session termination, DLP, bypass checks, telemetry, detections, and incident runbooks**—while shrinking recurring exceptions via clean baseline egress architecture.
