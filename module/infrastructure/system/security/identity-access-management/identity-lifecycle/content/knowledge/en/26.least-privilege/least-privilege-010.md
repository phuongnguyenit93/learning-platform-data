# Measuring Least Privilege in IAM

**Measuring least privilege** is the process of determining and quantifying the gap between **permissions truly needed to perform approved work** and **permissions an identity can currently exercise**. The goal is not driving permissions to zero, but providing **sufficient access, on the right resources, at the right time, for the right duration, and in the right context**, while surfacing excess privileges and proving revocations take effect.

This lesson belongs to the **Least privilege** chapter, module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Within module scope, IAM manages the **Joiner–Mover–Leaver (JML)** identity lifecycle from verification, account creation, and access provisioning to review and revocation upon role changes. Measuring least privilege must connect to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**. Measurement bridges the gap between claiming "we apply least privilege" and proving that users, applications, or workloads **cannot execute actions outside legitimate need**.

**Opening scenario:** Employee An transfers from Sales to Finance. IdP removed the Sales group, yet An still holds CRM data export access through an application role, a shared link, and an unexpired access token. A dashboard counting only IdP groups reports fewer permissions while the API continues accepting obsolete actions. To measure least privilege, examine **effective access across every path**, compare against **current approved need**, and verify revocation outcomes at resources.

## 1. "Least" is least relative to what?

Least privilege is often stated as **granting the right permissions needed, no broader and no longer than required**. Yet "least" is not an absolute number applicable to every account.

Consider two people:

- **A support agent** may need read access to customer contacts in an assigned tenant, without exporting all data or editing policies.
- **A disaster-recovery administrator** occasionally needs very strong permissions for a brief approved emergency window; keeping global admin active continuously without active duty is a separate issue.

Thus, solid measurement always ties to **task, resource scope, identity, conditions, and time**. A role with few permissions is not safe if its lone permission is wildcard administrator; conversely, many narrow job-relevant read permissions may be entirely appropriate.

### Three questions to answer

1. **What is legitimately needed (required/approved)?** Business need, data-owner decisions, approvals, roles, and policies.
2. **What can currently be done (effective)?** Final permissions after RBAC, ABAC, ACLs, nested groups, delegations, tokens, and enforcement.
3. **What was actually done (observed)?** Actions logged within the observation window under appropriate data bounds.

**Observed usage is not sufficient proof of required access.** Disaster recovery rights may go unused all year yet remain essential for emergencies; conversely, a frequently used permission may still be unapproved.

## 2. Separating permission sets before computing metrics

To avoid ambiguity, denote for a defined subject and scope:

| Symbol | Set | Interpretation |
| --- | --- | --- |
| **N** | Needed / approved permissions | Access capabilities truly required for tasks and currently approved. |
| **G** | Granted / assigned permissions | Permissions configured via roles, groups, ACLs, policies, or grants. |
| **E** | Effective permissions | Actions the system can permit on resources/context after rule evaluation. |
| **U** | Used / observed permissions | Actions observed in the measurement window across collected log sources. |
| **V** | Verified permissions | ALLOW/DENY decisions verified via readback or authorized PEP probes. |

**Generally one cannot assume E = G.** A grant may be blocked by explicit DENY, tenant bounds, LEAVER status, or a future start date. Conversely, E can arise from direct ACLs, SaaS local accounts, or tokens absent from the initial inventory G.

### Gap model

From approved set N and effective set E, two groups are central:

\[
\text{Excess} = E \setminus N
\]

\[
\text{Missing} = N \setminus E
\]

- **Excess** are effective permissions lacking valid need/approval at evaluation time.
- **Missing** are needed, approved permissions currently unusable, risking operational disruption.
- **E ∩ N** are needed and currently effective permissions.

Set operations make sense only under **the same permission model, policy version, and timestamp/context**. An entitlement "read all invoices" cannot be matched by raw string against "read invoices in tenant VN" without normalizing scope.

## 3. Unit of measurement: do not just count roles

Practical measurement should start from a **permission decision tuple**:

\[
p = (\text{subject}, \text{action}, \text{resource scope}, \text{context}, \text{validity})
\]

Example:

~~~text
subject        = person-4821
action         = invoice.read
resourceScope  = tenant-vn / APPROVED
context        = employee ACTIVE + Finance Reader
validity       = 2026-11-01T00:00:00Z .. no-expiry
~~~

These dimensions matter:

| Described permission | Cannot be treated as equivalent to |
| --- | --- |
| `invoice.read` in `tenant-vn` | `invoice.read` across all tenants |
| `customer.export` for 1 project | `customer.export` across whole CRM |
| `secret.read` for 1 path | `secret.read` with vault-wide wildcard |
| Deploy to staging | Deploy to production |
| Approved 30-minute admin | Year-round standing admin |
| Access token with `report.read` scope | API token capable of `report.delete` |

**Never count role names and claim privilege reduction.** One broad role can unlock hundreds of resources. When policies are broad or resources dynamic, classify by **capability tier and effective scope**, or use risk-based representative tests instead of pretending to enumerate infinite objects.

### Normalizing permissions before comparison

1. Define an **action taxonomy**: read, export, approve, admin, assignRole...
2. Define **resource scope**: tenant, project, classification, environment, object ID, or policy conditions.
3. Attach **principal type**: HUMAN, WORKLOAD, SERVICE_ACCOUNT, PARTNER.
4. Identify **`effectiveAt`/expiry** and whether rights are standing, eligible, activated, or revoked.
5. Separate **grant mechanism**: role, nested group, direct ACL, ABAC, JIT, delegated grant, OAuth scope, local account.
6. Account for **permission equivalence/subsumption**: a wildcard permission subsumes narrow rights and must not be counted as one minor right.

Units may be **entitlement edges** (subject → capability → resource scope), **policy decision cases**, or temporal **privilege-hours**. Publish the unit on dashboards so readers never conflate apples and oranges.

## 4. Data sources for measuring least privilege

| Source | Value provided | Limits and risks |
| --- | --- | --- |
| **HRIS / Contractor registry** | Joiner–Mover–Leaver status, title, department, `effectiveAt`. | Does not directly know all live SaaS rights. |
| **IAM/IGA** | Approvals, desired entitlements, access reviews, SoD. | Expected rights may not yet have synced to targets. |
| **IdP/Directory** | Users, groups, role claims, account state, SSO sessions. | Misses ACLs, local accounts, and minted tokens. |
| **SCIM/Provisioning connectors** | Target Users/Groups, sync states, identifiers. | API success does not prove all auth paths revoked. |
| **PAM/PIM/JIT platform** | Eligible/active admin roles, activation windows, approvals. | Must still count non-PAM admins and break-glass accounts. |
| **Cloud IAM / K8s / Vault** | Policies, bindings, service accounts, secrets, machine rights. | Must interpret wildcards, conditions, denies, trust boundaries. |
| **Applications/APIs** | Effective roles, ACLs, authorization decisions, audit events. | Logs may miss batch/async paths or suffer caching. |
| **OAuth AS / token service** | Clients, grants, scopes, refresh-token/revocation metadata. | Issued JWT access tokens may still be accepted by RS. |
| **SIEM / audit trail** | Observed usage, denials, anomalies. | No log does not mean unused; logs may be missing or disabled. |
| **Data catalog / owners** | Resource classification and legitimate access requirements. | Stale labels or owners distort measurements. |

### Data quality criteria

Before publishing metrics, tag every source with:

- **Coverage**: how many apps, PEPs, resources, and principal types are observed.
- **Freshness**: how far snapshots lag behind HR and policy events.
- **Accuracy**: reliability of stable IDs, subject/tenant links, and nested groups.
- **Completeness**: whether local ACLs, direct shares, workload roles, PATs, or sessions are missing.
- **Integrity/provenance**: who can edit data and whether sources are authenticated.
- **Sampling limitations**: for sampled checks, what is uncovered and potential error margins.

**Missing an important access path must be reported as a coverage gap.** Never default unobserved targets to zero excess privileges.

## 5. Measurement and reconciliation architecture

~~~mermaid
flowchart TD
    HR["HRIS / Partner Registry<br/>JML events"] --> NEED["IGA + Business Approval<br/>Required Access N"]
    POL["Policy inventory<br/>RBAC/ABAC/SoD"] --> NEED
    IDP["IdP / Directory / SCIM"] --> COL["Entitlement Collector"]
    APP["Apps / APIs / ACLs"] --> COL
    PAM["PAM / PIM / Cloud IAM"] --> COL
    TOKEN["OAuth / Service Identity"] --> COL
    COL --> EFFECT["Normalized Effective Access E"]
    PEP["Authorization events / probes"] --> OBS["Observed Usage U + Verified V"]
    NEED --> COMP["Comparison + Risk Scoring"]
    EFFECT --> COMP
    OBS --> COMP
    COMP --> DRIFT["Excess / Missing / Unverified"]
    DRIFT --> OWNER["Owner Review + Remediation"]
    OWNER --> VERIFY["Readback + Verify at PEP"]
    VERIFY --> METRIC["Metrics / Audit / Trend"]
~~~

The crux is **two independent streams**:

1. **Desired/approved access** established from business need, IGA, policies, and current HR state.
2. **Actual/effective access** collected and verified from target systems, including non-IdP residuals.

Using **runtime state itself** to generate "expected access" makes measurement rubber-stamp bugs: policies over-grant, and dashboards label every live grant "needed."

## 6. KPI 1 — Excess Privilege Rate

For a normalized, sufficiently observed set of permission units:

\[
\text{Excess Privilege Rate} =
\frac{|E \setminus N|}{|E|} \times 100\%
\]

If **E is empty**, never divide by zero: report **N/A** or an explicit rule. Separate genuinely holding zero permissions from **failing to collect permissions**.

### Worked numerical example

A group has 12 verified permission edges reviewed by the business owner:

- 7 permissions are **needed and approved**.
- 3 permissions are **confirmed no longer needed and must be revoked**.
- 2 permissions have **unclear business need**, awaiting owner confirmation.

Do not lump the 2 unclear permissions into the "confirmed excess" numerator. Report **excess confirmed = 3/12 = 25%**, **under review = 2/12 ≈ 16.7%**, plus coverage/confidence. If post-review both unclear items prove unneeded, the metric shifts to **5/12 ≈ 41.7%** (on the same snapshot scope).

**Do not conclude 25% of permissions were revoked.** That is the **detected** excess rate; actual reduction must be re-measured at targets after remediation.

### Limitations

- 1 global admin right outweighs many read-only rights, yet **raw counts** understate it.
- One wildcard covers countless resources; unit definition shapes the number.
- N may miss rare yet valid duties like disaster recovery.
- E shifts with time, tenant, resource state, and conditional access.
- One capability granted via multiple paths is not multiple independent effective rights; **deduplicate by capability** while retaining grant sources for remediation.

Display EPR alongside **risk tier, coverage, and high-privilege breakdowns**, never ranking teams solely by a single percentage.

## 7. KPI 2 — Required Access Coverage

To avoid over-tightening permissions into outages:

\[
\text{Required Access Coverage} =
\frac{|N \cap E|}{|N|} \times 100\%
\]

For example, if 10 permission units are business-approved yet a user can execute only 8:

- **Coverage = 8/10 = 80%**.
- Investigate the 2 missing items: unprovisioned, policy bug, wrong tenant, or broken source attribute.

This metric matters because lopsided least-privilege drives cause **false denies**, pushing users toward shared accounts, ad-hoc admin grants, or workarounds.

### When do the two KPIs appear contradictory?

If a system holds both excess and missing permissions, EPR can be high while Required Access Coverage is low—for example, a user receives wildcard admin in the wrong environment yet lacks deploy access to their actual app. Counting total permissions hides that failure.

**The goal is not 100% usage of permissions.** The goal is **100% of legitimate needs satisfied per policy** and **zero unjustified rights at enforcement points**, within collected evidence bounds.

## 8. KPI 3 — High-Risk Exposure

Raw excess rates need **risk weighting**. Groupings can be:

| Tier | Example capabilities | Typical risk |
| --- | --- | --- |
| **Critical** | Global admin, root, IAM policy control, full-vault read, signing-key creation. | Can seize multiple systems/identities and expand attack reach. |
| **High** | Full sensitive data export, payment approval, production deployment changes. | Major data/financial impact. |
| **Medium** | Tenant/project-scoped data updates, restricted internal report reads. | Clear business-scope impact. |
| **Low** | Narrow non-sensitive internal data reads. | Lower impact, still requires governance. |

An illustrative **risk-weighted excess** formula:

\[
\text{Weighted Excess Ratio} =
\frac{\sum_{p \in E \setminus N} w(p)}
{\sum_{p \in E} w(p)} \times 100\%
\]

With sample weights Low=1, Medium=3, High=10, Critical=30, one excess global admin outweighs dozens of read rights. However, weights **are an organizational governance choice**, not a universal benchmark or exact risk probability. They need an owner, calibration, and periodic review.

### Never let an aggregate score mask extreme risks

Alongside weighted ratios, always report separately:

- Count of **standing global admins** and overly broad service principals.
- Count of **ownerless privileged accounts** or those lacking MFA/PAM.
- Count of active **wildcard / cross-account / cross-tenant** permissions.
- Count of sensitive grants **lacking expiry** or approval.
- Count of **unverifiable residual paths** post-Leaver or incident.

**Zero critical unapproved grants** is a far sharper safety target than merely nudging a composite score downward.

## 9. KPI 4 — Unused vs. unneeded permissions

A common metric is **Dormant Privilege Rate**, such as permissions showing zero activity in 90 days:

\[
\text{Dormant Rate}_{T} =
\frac{|\{p \in E : \operatorname{ObservedUse}(p,T)=0\}|}{|E|} \times 100\%
\]

Where T is an **explicitly stated** observation window. Without reliable logs or full window coverage, report **UNKNOWN**—never "unused."

### Dormant does not equal excess

| Unused permission | Could it be needed? | Assessment approach |
| --- | --- | --- |
| Disaster failover execution | Yes, typically used only in crises. | Ensure runbook, owner, time limits, and JIT activation. |
| Quarter-end financial close | Yes, not used weekly. | Check business calendar; never cut mid-cycle. |
| Admin role for closed project | Usually no longer needed. | Confirm with owner, revoke, then test access. |
| Export right of transferred employee | Usually no longer valid. | Prioritize JML revocation; do not wait 90 days. |
| Service principal for annual job | Potentially needed. | Check job/DR schedule, owner, and consider timed activation. |
| Permission lacking telemetry | Unclear. | Add logging/probes or mark unobservable. |

**Never auto-revoke every "unused in N days" permission** when rare approved duties exist. Instead classify into: **dormant and unjustified**, **dormant but approved**, **unknown usage**, and **active but unjustified**.

### Measuring abused permissions

A daily-used export right **can still violate least privilege** if it exceeds job scope. Compare against approved purpose/N and behavioral baselines—never let usage frequency auto-legitimize a permission.

## 10. KPI 5 — Standing privilege, eligible privilege, and JIT

**Standing privilege** is continuously active access; **eligible privilege** is access a principal can activate once conditions pass; **JIT (Just-in-Time) privilege** is temporary access activated for a defined time and purpose.

| State | Meaning | What to measure |
| --- | --- | --- |
| **Standing** | Executable anytime other conditions pass. | Principal count, tier, active duration. |
| **Eligible** | Can request/activate access; not necessarily usable now. | Who can elevate, approval rules, scope. |
| **Activated** | JIT privilege temporarily granted for a session/window. | Start/end, approval, action/resource, session recording if applicable. |
| **Expired/Revoked** | No longer valid per policy. | Readback and PEP denial tests, including old tokens/sessions. |

### Privilege-hours

When comparing broad admin mechanisms, **effective active privilege minutes/hours** often capture exposure better than grant counts:

\[
\text{Standing Privilege Hours}
= \sum_{p \in \text{HighRiskActive}} \operatorname{HoursActive}(p,T)
\]

For instance, an admin role active continuously for 30 days generates **720 privilege-hours**. If legitimate work needs only 2 hours, JIT drastically cuts **effective exposure time**, provided JIT revocation is verified at expiry.

**Never add privilege-hours as attack probability.** It measures exposure duration; risk still depends on scope, usage, MFA, network origin, and monitoring.

### Additional KPIs

- **High-risk standing access count:** principals holding continuous elevated rights.
- **JIT activation share:** proportion of high-privilege uses routed via JIT/PAM in defined scope.
- **JIT policy compliance:** whether activations have proper approval, TTL, justification, and session controls.
- **Expired activation residuals:** expired activations still permitted by PEPs.
- **Eligible privilege sprawl:** accounts eligible to self-elevate despite rare use.

**Never equate "eligible" with "active."** Eligibility introduces elevation capability and distinct risk; privilege-hours should measure actually active or usable privileges per published rules.

## 11. KPI 6 — Revocation Latency

In JML, revocation finishes only when **enforcement points stop accepting forbidden actions**.

\[
\text{Revocation Latency}
= t_{\text{verified DENY at required PEPs}} - t_{\text{effectiveAt}}
\]

Example:

~~~text
09:00  HRIS: Mover effectiveAt
09:02  IGA: desired access updated
09:03  IdP: old group removed
09:05  SCIM: SaaS role update accepted
09:08  Primary API: DENYs Sales action
09:15  Export worker: still ALLOWs due to stale cache
09:20  Export worker: verified DENY
~~~

With **both primary API and export worker mandatory**, Revocation Latency here is **20 minutes** (09:00 to 09:20)—not 3 minutes from IdP or 5 minutes from SCIM.

### Dimensions to report

- **P50/P95/P99** latency by application/permission type when sample size permits.
- **Maximum unresolved age** of unremediated excess access.
- **On-time SLA revocation rate** by risk tier.
- **Leaver residual access count** and count of un-VERIFIED targets.
- **Privilege regrant after revoke** from stale events, caches, connector replays, or directory restores.

If a target lacks probing capability, record latency as **`UNVERIFIED`/`UNKNOWN`**—never zero. For highly sensitive resources, pick tight SLAs and build RS architectures able to check live status.

## 12. KPI 7 — SoD, orphaned access, and exceptions

Risky permissions are not always "excess" under a single role. **Separation of Duties (SoD)** can forbid holding two rights simultaneously or both creating and approving one transaction.

### SoD violation rate

~~~text
SoD conflict = principal holds a policy-violating permission/relationship set
               or executes a forbidden combined operation
~~~

Useful reporting distinguishes:

- **Static SoD:** concurrently granted rights creating conflicting capability.
- **Dynamic SoD:** the same person attempting to self-approve a resource they created.
- **Approved exception:** time-bound approved exception with compensating controls and separate audit.

Do not count role pairs globally without context; evaluate **resource and context scope**. Two roles non-conflicting across isolated environments may conflict on the same production workflow.

### Orphaned privilege

**Orphaned privilege** is a permission/account lacking a valid business or technical owner, such as:

- Service account left ownerless after its maintainer departed.
- Retired app integration leaving active client credentials.
- Closed project retaining shared ACLs and API keys.
- Direct admin grant with no traceable approval/sponsor.

Metrics to track:

| Metric | How defined |
| --- | --- |
| **Orphaned privileged identity count** | Privileged accounts missing a valid catalog owner. |
| **Unapproved high-risk grants** | Effective sensitive rights lacking active approval records. |
| **Exception aging** | Duration exceptions stay open, and overdue/over-TTL counts. |
| **SoD conflicts unresolved** | Conflicts neither removed nor properly mitigated. |
| **Re-attestation overdue** | Access past review deadline without owner certification. |

A heavily used grant lacking an owner or approval still needs investigation. **Usage volume never legalizes an unapproved permission.**

## 13. Measuring Blast Radius and privilege reach

**Blast radius** measures the resources, data, or systems exposed if a principal/credential is abused. Least privilege must assess **potential impact**, not just named permission count.

One wildcard admin right across every cloud project is far deadlier than dozens of tightly scoped read-only rights. When measuring, analyze:

1. **Number of tenants/accounts/projects** covered.
2. **Action types**: read, export, write, destroy, grant permissions, impersonate.
3. **Resource sensitivity**: customer data, funds, secrets, signing keys, IAM control plane.
4. **Privilege expansion paths**: creating roles, assuming roles, editing trust policies, reading secrets usable elsewhere.
5. **Indirect access paths**: service accounts, delegated APIs, pipelines, nested groups, shared vaults.
6. **Context constraints**: time, IP/network, device assurance, approvals, JIT, environment.
7. **Preventive/detective controls**: MFA, PAM, segmentation, alerts, immutable audits.

### Why there is no single universal blast-radius formula

"10,000 readable records" and "1 vault holding signing keys" cannot be reduced to one objective scalar. Report **multi-dimensionally**, use risk tiers calibrated by security/data owners, and state assumptions explicitly.

Illustrative dashboard view:

~~~text
Principal                  = ci-deployer-prod
Active permission          = deploy:update, secret:read
Environment                = production
Affected projects          = 4
Tenant boundary            = tenant-vn
Can modify IAM policies?   = NO (verified)
Can read signing keys?     = NO (verified)
Owner                      = platform-team
JIT / time limit           = deployment window
Last recertified           = 2026-11-01
Residual unknown paths     = 1 legacy runner (UNVERIFIED)
~~~

Never drop an **`UNVERIFIED`** row from rankings just because its scope is unknown; treat it as **incomplete observability risk** and schedule verification.

## 14. Measuring least privilege across Joiner–Mover–Leaver

| Stage | Where valid rights originate | Core KPI / verification |
| --- | --- | --- |
| **Joiner** | HRIS, identity proofing, onboarding roles, manager/app owner approvals. | Zero pre-start access, timely baseline access, no default admins. |
| **Mover** | New role/org/project, SoD, revocation of old entitlements. | Post-Mover excess, revocation latency, right new roles, no illegal privilege overlap. |
| **Leaver** | Termination instant and retention policy. | Zero unapproved residual access across logins, tokens/sessions, local SaaS, API keys, vaults. |
| **Suspension** | Temporary HR/security lock decision. | Sensitive access blocked; support actions audited. |
| **Rehire** | New engagement and authoritative identity linking. | No auto-restoration of historical rights from old accounts/emails. |
| **Contract expiry** | Contract/sponsor expiration date. | Auto-revoke and verification at effective cutoff. |

### Joiner: do not measure "minimal rights" on empty accounts

New hires may be **pre-provisioned** ahead of start date while still inactive. Measure:

- **Early privilege exposure:** permissions usable before approved `effectiveAt`.
- **Baseline coverage:** needed permissions delivered on schedule so new hires can work.
- **Approval-to-grant traceability:** which rights carry sponsor/owner and policy provenance.
- **Default privileged grants:** whether new accounts receive unneeded admin/tenant-wide rights.

A pre-created disabled account with zero usable permissions **differs** from an account already able to touch resources.

### Mover: measure both old and new permissions

Upon department transfer:

1. Compute **`N_before`** and **`N_after`** at effective date.
2. Identify **`to-revoke = E_before \ N_after`**, including ACLs and direct grants.
3. Identify **`to-grant = N_after \ E_before`**, checking SoD before granting.
4. Revoke old access across all targets and related tokens/sessions per SLA.
5. Verify **old rights DENY, new rights ALLOW** on in-scope resources.

**A Mover who gains Finance rights yet keeps Sales rights fails least privilege**, even if total permission count dropped.

### Leaver: measure effective denial rather than connector success

Metrics:

- Share of accounts blocked from new sign-ins on schedule.
- Share of apps/access paths read back.
- **Residual API/session/token access** past `effectiveAt`.
- Remaining personal access tokens, direct ACLs, service principal ownership, or secrets.
- Time from Leaver event to **verified DENY** across mandatory PEPs.

**SCIM 204, IdP disabled, or "revocation requested" does not close the risk.** Unexpired self-contained JWT access tokens may still work if the RS checks only signature/exp. Use designed TTLs, introspection, denylists, entitlement checks, or equivalent mechanisms.

## 15. Measuring human vs. machine (service account) permissions

A **workload identity** holds technical permissions different from humans: reading object storage, deploying to clusters, fetching secrets, or calling APIs via OAuth Client Credentials. It lacks `employmentStatus`, department, or interactive MFA.

| Measurement dimension | Human identity | Service/workload identity |
| --- | --- | --- |
| Source of need | Job role, owner approval, JML. | Service catalog, workload purpose, application owner. |
| Permission unit | Action/resource/tenant, roles, ACLs. | API scopes, cloud roles, namespaces, secret paths, trust bindings. |
| Duration | Employment/project or JIT session. | Workload lifecycle, runtime, rotation interval. |
| Principal proof | IdP authentication/MFA. | Managed identity, workload federation, mTLS, or confidential client. |
| Exposure | Standing user/admin access. | Long-lived secrets, wildcards, cross-env trusts. |
| Revocation | Leaver/Mover, sessions/tokens. | Decommission, owner change, credential revoke/rotation. |

### Useful workload metrics

- **Workload identity coverage:** share of workloads with dedicated principals and valid owners.
- **High-risk wildcard grants:** active `resource=*` or `action=*` rights.
- **Secret age/rotation status:** age of static credentials and policy compliance.
- **Unused active service principals:** active principals for retired workloads, after checking logs/owners.
- **Cross-environment privilege:** staging identities holding unapproved production access.
- **Workload impersonation reach:** who can assume roles, read secrets, or alter trust policies.
- **Revocation verification:** once a workload retires, do RS/clusters/vaults actually reject old credentials?

When a human owner becomes a Leaver, **do not automatically delete customer-facing workloads**. Transfer ownership, strip the departed person's management rights, evaluate rotating secrets or trust bindings, and re-measure effective access.

## 16. RBAC, ABAC, ACLs, and effective access: the resolution problem

Systems often combine multiple mechanisms:

- **RBAC:** users receive roles via groups or direct assignment.
- **ABAC:** access depends on tenant, department, data classification, context, and resource status.
- **ACL/ReBAC:** rights from ownership, teams, projects, or direct shares.
- **Cloud IAM conditions:** rights conditional on resource tags, actions, time, network, or permission boundaries.
- **SaaS app-local roles:** apps store internal roles invisible to the IdP.

### Why you cannot take the union of all grants

Suppose a user holds `FinanceReader` and `invoice.read` inside a token. If the invoice belongs to another tenant, the ABAC tenant check must **DENY**. Effective permission corresponds to **the decision after all controls**, not a list of isolated PERMIT fragments.

Measurement pipeline:

~~~text
Assigned grants from role/group/ACL/cloud policy
    |
    +-- identity and tenant mapping
    +-- group nesting / inheritance
    +-- allow/deny policy precedence
    +-- ABAC conditions and resource properties
    +-- principal status, effectiveAt, expiry
    +-- session/token trust and freshness
    +-- application-local enforcement
    v
Effective access (by action/resource/context)
    |
    +-- test representative and high-risk boundaries at PEP
    v
Verified effective-access evidence
~~~

### Dynamic rights are hard to enumerate exhaustively

An ABAC policy may permit "every record in the tenant with status APPROVED"; record counts change every minute. Rather than infinite enumeration:

1. Normalize **permission scopes** using clear semantic expressions.
2. Pick **representative policy decision cases** with positive and negative controls.
3. Measure **policy drift and attribute freshness** alongside permission edges.
4. Test **object-level authorization** procedures at PEPs.
5. Flag untested regions explicitly rather than claiming 100% coverage.

For wildcard permissions or admin rights, assess **actual reach** and impact rather than counting a wildcard as one minor edge.

## 17. Measurement data schema: desired, effective, observed

For reproducible KPIs, save point-in-time snapshots with stable IDs. **Conceptual** data model example:

~~~yaml
measurementId: leastpriv-snapshot-20261123-vn
measuredAt: "2026-11-23T04:00:00Z"
scope:
  applications: [finance-api, crm, secret-vault]
  principalTypes: [HUMAN, WORKLOAD]
  tenants: [tenant-vn]
  excludedTargets:
    - target: legacy-reporting
      reason: NO_EFFECTIVE_ACCESS_READBACK
      owner: legacy-platform
method:
  permissionUnit: SUBJECT_ACTION_RESOURCE_SCOPE
  policyVersion: leastpriv-review-v4
  usageObservationDays: 90
  riskWeights:
    LOW: 1
    MEDIUM: 3
    HIGH: 10
    CRITICAL: 30
  unknownApprovalHandling: SEPARATE_BUCKET
results:
  verifiedEffectiveEdges: 12
  approvedRequiredEdges: 8
  confirmedExcessEdges: 3
  pendingOwnerReviewEdges: 2
  missingRequiredEdges: 1
  verificationCoverage: PARTIAL
~~~

This is **illustrative YAML**, not a standard schema for IAM products. Interpret counts strictly by definition; e.g., 12 effective, 10 required, and 1 missing **do not automatically reveal** how many overlapped without inspecting set keys.

### Suggested permission record fields

| Field | Meaning |
| --- | --- |
| `measurementId` / `observedAt` | Snapshot point for trending and reconciliation. |
| `principalId` / `principalType` | Stable ID of human or workload. |
| `targetId` / `tenantId` | Application, environment, tenant. |
| `action` / `resourceScope` | Normalized permission unit. |
| `grantSource` / `grantRef` | Role, group, ACL, JIT, token, local account... |
| `isEffective` / `decisionContext` | Permission state and evaluated conditions. |
| `approvedNeedRef` / `approvalExpiry` | Link to approved business need. |
| `riskTier` / `resourceSensitivity` | Impact level for prioritizing remediation. |
| `lastObservedUseAt` / `telemetryCoverage` | Recorded usage and log quality. |
| `effectiveAt` / `expiresAt` | Validity window, including JIT rights. |
| `verificationStatus` / `verifiedAt` | Decision evidence at target PEP. |
| `dataSourceRevision` | Revision of HRIS/IGA/PIP data used. |
| `owner` / `remediationRef` | Who accounts for and resolves drift. |

**Never store raw bearer tokens or passwords** inside measurement datasets. Use IDs, protected hashed references, and minimal metadata for correlation.

## 18. SQL example: finding excess entitlements from normalized snapshots

Suppose two illustrative snapshot tables:

- **`effective_permission_snapshot`** holds verified effective permission edges at a snapshot.
- **`approved_permission_snapshot`** holds needed, currently approved permission edges at the same snapshot.

Before querying, normalize scopes and identity mappings; **plain string comparisons cannot handle wildcards, role inheritance, or complex ABAC conditions**.

~~~sql
-- Illustrative SQL on a custom-designed schema; not directly runnable
-- against Azure AD, LDAP, or a specific IAM product.
SELECT
    e.measurement_id,
    e.principal_id,
    e.target_id,
    e.tenant_id,
    e.action,
    e.resource_scope,
    e.risk_tier
FROM effective_permission_snapshot e
WHERE e.measurement_id = :measurement_id
  AND e.verification_status = 'VERIFIED'
  AND NOT EXISTS (
      SELECT 1
      FROM approved_permission_snapshot n
      WHERE n.measurement_id = e.measurement_id
        AND n.principal_id = e.principal_id
        AND n.target_id = e.target_id
        AND n.tenant_id = e.tenant_id
        AND n.action = e.action
        AND n.resource_scope = e.resource_scope
        AND n.approval_status = 'APPROVED'
  );
~~~

**Scoped interpretation:** results are **verified effective edges lacking a matching approval record** in the snapshot. They are **review candidates**, not necessarily unneeded rights: an approval might be unrecorded, a scope poorly normalized, or a valid exception unsynced.

### Preventing false conclusions from missing data

A SQL anti-join cannot tell if the collector lacked data for Application X. Add a **`measurement_coverage`** table per target/PEP/telemetry so dashboards exclude under-covered targets from confirmed KPI denominators and **display unverified counts separately**.

Before auto-revoking:

1. Verify stable principal/resource mapping.
2. Confirm the permission is genuinely effective at target.
3. Obtain a decision from the business owner/IGA or approved rule.
4. Confirm no periodic, DR, or legal need applies.
5. Remove via proper workflow, preserve evidence, and verify DENY.

### Approved but unprovisioned permissions

Reversing the diff from N to E exposes **missing permissions**, tracking operational impact of the least-privilege program. Never run a revoke-only strategy that ignores unmet legitimate needs.

## 19. Java pseudocode: computing excess, missing, and unknown

This code illustrates measurement **after canonicalizing permissions** and separating unclear approvals. It does not implement an authorization engine or connect directly to an IdP.

~~~java
import java.util.HashSet;
import java.util.Set;

record PermissionKey(
    String principalId,
    String targetId,
    String tenantId,
    String action,
    String resourceScope
) {}

record LeastPrivilegeMetrics(
    int effectiveCount,
    int requiredCount,
    int confirmedExcessCount,
    int missingRequiredCount,
    int unknownApprovalCount,
    double excessRate,
    double requiredCoverage
) {}

final class LeastPrivilegeMeasurement {
    LeastPrivilegeMetrics measure(
            Set<PermissionKey> verifiedEffective,
            Set<PermissionKey> approvedRequired,
            Set<PermissionKey> unknownApproval) {

        // Snapshot and scope are validated before calling this method.
        Set<PermissionKey> effective = new HashSet<>(verifiedEffective);
        Set<PermissionKey> required = new HashSet<>(approvedRequired);
        Set<PermissionKey> unknown = new HashSet<>(unknownApproval);

        // Only effective edges explicitly flagged UNKNOWN enter this bucket.
        unknown.retainAll(effective);

        Set<PermissionKey> unmatched = new HashSet<>(effective);
        unmatched.removeAll(required);

        Set<PermissionKey> confirmedExcess = new HashSet<>(unmatched);
        confirmedExcess.removeAll(unknown);

        Set<PermissionKey> missing = new HashSet<>(required);
        missing.removeAll(effective);

        int approvedAndEffective = required.size() - missing.size();
        double excessRate = effective.isEmpty()
                ? Double.NaN
                : 100.0 * confirmedExcess.size() / effective.size();
        double coverage = required.isEmpty()
                ? Double.NaN
                : 100.0 * approvedAndEffective / required.size();

        return new LeastPrivilegeMetrics(
            effective.size(),
            required.size(),
            confirmedExcess.size(),
            missing.size(),
            unknown.size(),
            excessRate,
            coverage
        );
    }
}
~~~

**Important:** this logic fits only once permissions are normalized into **comparable units**. If a wildcard subsumes narrow rights or temporal conditions apply, simple `String`/`PermissionKey` sets **never replace** policy evaluators and live probes. Keep **`unknown`** edges in their own set before computing metrics; never label every unmatched item "confirmed excess" when data is missing.

### Test oracle example for the calculation

~~~text
E = {read-A, read-B, export-A, admin-C}
N = {read-A, read-B, approve-D}
UNKNOWN = {admin-C}

Expected:
  effectiveCount       = 4
  requiredCount        = 3
  confirmedExcessCount = 1  (export-A)
  unknownApprovalCount = 1  (admin-C)
  missingRequiredCount = 1  (approve-D)
  excessRate           = 25.0%
  requiredCoverage     = 66.67% (2/3)
~~~

Never say **`export-A` is deadlier than `admin-C`** just because one is confirmed excess and the other unknown. An **unknown `admin-C`** may be an urgent priority requiring owner explanation.

## 20. Testing measurement: positive, negative, and fault cases

A least-privilege measurement system is itself software needing tests; if collectors or normalizers break, KPIs can look prettier while real security worsens.

| ID | Scenario | Expectation |
| --- | --- | --- |
| M01 | Permission approved and real API ALLOWs in scope. | `N ∩ E` recorded accurately; not flagged excess. |
| M02 | Permission effective yet business owner confirms no longer needed. | Marked confirmed excess and sent for remediation. |
| M03 | Permission lacks approval record; owner has not replied. | Marked `UNKNOWN`; not treated as confirmed excess. |
| M04 | Needed permission yet PEP returns DENY. | Marked missing; investigate false deny/provisioning defect. |
| M05 | Same permission via two nested groups. | Do not double-count effective capability; retain both grant sources. |
| M06 | Wildcard admin vs. narrow read-only. | Never assign equal risk via raw score. |
| M07 | ABAC denies cross-tenant despite role allowing read. | Effective access reflects DENY on other tenant. |
| M08 | Resource classification missing. | Never default to PUBLIC and mark valid. |
| M09 | API logs cover only one region. | Coverage incomplete; do not assume other regions lack access. |
| M10 | Zero usage for 90 days on annual job. | Dormant does not auto-become excess; requires business review. |
| M11 | Role removed at IdP yet local ACL remains. | E reflects local path; alert drift. |
| M12 | SCIM returns success yet target role unchanged. | Not `VERIFIED`; re-check and alert. |
| M13 | Pre-Mover JWT still gets API ALLOW. | Counted as residual access within SLA. |
| M14 | Leaver disabled at IdP; SaaS session active. | Residual access is non-zero. |
| M15 | CRM token presented to Finance API. | Verifier rejects wrong audience; never counts as valid effective access. |
| M16 | Tenant A user tries tenant B resource. | Proper ABAC/resource-level DENY. |
| M17 | Staging service principal holds prod access. | Flag cross-environment privilege. |
| M18 | Workload owner Leaver; secret unrotated. | Record owner/control gap and assess exposure. |
| M19 | Unactivated eligible admin role. | Do not count as standing privilege-hours; track eligibility separately. |
| M20 | JIT role expired yet cache permits. | Record overdue/residual privilege-hours; FAIL TTL enforcement. |
| M21 | PDP times out causing API 503. | Do not count as verified DENY; classify as outage. |
| M22 | Policy returns DENY yet async export creates file. | Measure bypass/side effect; never mark least privilege passed. |
| M23 | Two snapshots from different timestamps joined. | Block or annotate mismatch; do not fabricate drift. |
| M24 | Stale HRIS Leaver arrives after valid rehire. | Revision/current state prevents wrong action. |
| M25 | Effective permission count is 0. | Excess rate = N/A; no division by zero. |
| M26 | Needed permission count is 0. | Required coverage = N/A; no division by zero. |
| M27 | Target forbids permission readback. | Show coverage gap; never assume sufficient or zero excess. |
| M28 | Unapproved export permission used heavily. | Still flag for review; usage never legitimizes access. |
| M29 | Break-glass unused all year yet has runbook/owner. | Measure exposure/eligibility and verify JIT; never auto-delete. |
| M30 | SoD blocks self-approval despite Approver role. | Measure contextual effective access, not role alone. |

**Never test using real tokens or out-of-scope customer resources.** Use policy simulators, test tenants, synthetic objects, and audited non-destructive endpoint probes.

## 21. Measuring measurement quality: coverage, confidence, and bias

A "5% excess privilege" number misleads if it covers only 20% of apps. Always pair KPIs with **observability**.

### Measurement coverage

\[
\text{Verified Target Coverage} =
\frac{\text{Verified mandatory targets}}
{\text{Total mandatory targets in scope}} \times 100\%
\]

If 9/10 targets have valid evidence, **target coverage = 90%**. Yet the 1 unobserved target could be cloud production admin carrying massive risk; hence **target-count coverage** must never replace **risk-based coverage**.

### Three confidence layers

| Layer | Question | If missing |
| --- | --- | --- |
| **Source confidence** | Are approvals, HRIS, policies, and mappings from authoritative sources? | Cannot assert N is accurate. |
| **Effective-access confidence** | Was access resolved and tested properly at PEPs? | Cannot assert E is complete. |
| **Usage confidence** | Does telemetry cover all sources, scopes, and window length? | Cannot conclude a permission is dormant. |

Every KPI should display **snapshot timestamp, measurement window, coverage, unknowns, and excluded targets**. When data is missing, add a **process-defined confidence note**—never invent "99% confidence" without a statistical model.

### Avoiding the denominator trap

If one quarter covers 10 apps and the next covers 30, excess rates may jump due to **expanded coverage** rather than worsening security. Dashboards should show:

- Trends on a **fixed cohort** of targets measured across both periods.
- Trends on current measurement scope, annotated with coverage expansion.
- Absolute counts of **critical unapproved grants** and Leaver residuals.
- Percentage of targets/permission edges still unknown.

Never drop high-risk targets from denominators just to make KPIs look better.

## 22. Practice scenario: measuring least privilege after role transfer

### Context

An enterprise uses HRIS for workforce records, IGA for entitlement approvals, IdP/SSO for authentication, SCIM for SaaS updates, and Finance API for RBAC/ABAC. Employee **Linh** moves from Sales to Finance at **09:00 on Nov 23**. Old rights to revoke:

- Read Sales project customers.
- Export CRM data.
- Read a shared Sales folder.
- Read the `sales-sync` service account secret.

Valid new Finance rights:

- View APPROVED invoices in tenant VN.
- View expense reports without out-of-scope sensitive data.
- **No** `payment.approve` or tenant-wide admin rights.

### Step 1 — Define permission units and oracle

Business owners certify the 09:00 permission matrix:

| ID | Permission unit | N post-Mover | Reason |
| --- | --- | --- | --- |
| P1 | `CRM.customer.read`, Sales tenant VN | NO | Left Sales. |
| P2 | `CRM.customer.export`, Sales tenant VN | NO | No longer needs data export. |
| P3 | `Sales.folder.read`, project A | NO | No approved handover. |
| P4 | `Vault.secret.read`, `sales-sync` | NO | No longer owner/operator. |
| P5 | `Finance.invoice.read`, tenant VN, approved | YES | New duty. |
| P6 | `Finance.report.read`, tenant VN | YES | New duty. |
| P7 | `Finance.payment.approve` | NO | Lacks role/separation of duties. |
| P8 | `Finance.globalAdmin` | NO | No administrative need. |

### Step 2 — Collect actual permissions after sync

At 09:10, collectors/readback and PEP probes observe:

| Permission | Actual E at 09:10 | Status |
| --- | --- | --- |
| P1: Sales customer read | **ALLOW** | CRM cache not invalidated. |
| P2: Sales export | **ALLOW** | SaaS local role persists. |
| P3: Sales shared folder | **ALLOW** | Direct ACL unremoved. |
| P4: Sales secret | DENY | Vault revoked. |
| P5: Finance invoice read | **ALLOW** | Properly granted via Finance policy. |
| P6: Finance report read | **ALLOW** | Properly granted via Finance policy. |
| P7: Payment approve | DENY | Blocked by SoD/role policy. |
| P8: Global admin | DENY | No grant. |

Across P1–P8, counting **verified ALLOW permissions**:

- E = {P1, P2, P3, P5, P6}: **5** effective permissions.
- N = {P5, P6}: **2** approved permissions.
- E \ N = {P1, P2, P3}: **3** excess permissions.
- N \ E = ∅: **0** missing permissions.

Thus:

\[
\text{Excess Privilege Rate} = \frac{3}{5}\times100\%=60\%
\]

\[
\text{Required Access Coverage} = \frac{2}{2}\times100\%=100\%
\]

**Meaning:** Linh holds both required Finance permissions, yet **60% of effective units in this scope are no longer approved**. Never report "Mover complete because Finance works."

### Step 3 — Measure revocation latency

Suppose at **09:12**, CRM customer read flips to DENY; at **09:18**, export is blocked; at **09:25**, the Sales folder denies after ACL and cache cleanup.

Across mandatory revocations P1–P3:

\[
\text{Revocation Latency} = 09{:}25 - 09{:}00 = 25\text{ minutes}
\]

If SLA for sensitive Sales rights is 15 minutes, this **FAILS SLA**. Never take 09:05 (SCIM accepted) to claim 5 minutes.

### Step 4 — Verify permissions post-remediation

At 09:26, re-run:

- Positive probes: P5 and P6 **ALLOW** for right tenant and resource type.
- Negative probes: P1–P4, P7–P8 **DENY** for the right reasons.
- Test pre-Mover tokens if permitted by policy and environment.
- Re-read direct ACLs, local SaaS roles, sessions, and service secret access.

Once E = N = {P5, P6}, **verified-scope** measurement shows **Excess = 0** and **Required Coverage = 100%**. Do not extrapolate to claim all of Linh's permissions enterprise-wide are minimal if other apps sit outside scope.

### Step 5 — Avoid "good numbers" by cutting valid rights

If a policy bug blocks P5 after removing Sales:

- E = {P6}; N = {P5, P6}.
- Excess = 0/1 = 0%.
- Required Coverage = 1/2 = 50%.

Excess looks better while the user **cannot perform essential work**. Dashboards must display **both metrics**.

### Step 6 — Leaver and service identities

A month later Linh leaves. Beyond Finance roles, check:

- SSO sessions, OAuth grants/refresh tokens, and unexpired access tokens at Finance API.
- App-local accounts, direct shares, personal API keys.
- Management rights over service principals or vault secrets once granted.
- Workload ownership handed over without mechanically breaking valid services.
- Readback/verified DENY per target under Leaver SLA.

**Scenario conclusion:** least-privilege metrics deliver most value when backed by **a business oracle, effective-access measurement, time-verified data, and remediation proof**.

## 23. Metric-driven remediation prioritization

Not all excess rights carry equal urgency. Queue remediation by:

1. **Impact:** can it export data, disburse funds, destroy systems, or control IAM?
2. **Reach:** how many tenants, resources, and environments?
3. **Exploitability:** can credentials/tokens leak, run from the Internet, lack MFA/sender binding, or rely on weak trust?
4. **Lifecycle urgency:** Leaver/suspended, Mover SoD conflicts, or overdue exceptions.
5. **Observed misuse/risk signals:** anomalous activity (never treating usage as justification).
6. **Evidence confidence:** verified ALLOW vs. inferred from role names.
7. **Remediation feasibility:** revocable now, requires change window, or needs compensating controls.

### Finding remediation workflow

~~~mermaid
flowchart TD
    F["Finding: confirmed / suspected excess"] --> R["Risk tier + evidence review"]
    R --> A{"Critical policy-violating grant?"}
    A -->|Yes| C["Apply approved emergency block/revoke"]
    A -->|No| O["Business owner attestation"]
    C --> O
    O --> D{"Is access needed?"}
    D -->|Yes, approved| K["Record approval / scope / expiry / controls"]
    D -->|No| X["Revoke at source and target"]
    D -->|Unclear| Q["Quarantine/monitor per risk; INVESTIGATE"]
    X --> V["Readback + PEP test + check no side effects"]
    V --> Z{"Passed?"}
    Z -->|Yes| E["VERIFIED + audit"]
    Z -->|No| M["Escalation / re-remediate"]
    M --> V
    K --> E
~~~

**Never auto-delete sensitive rights merely because permission counts look high.** Combine approved rules, special operational needs, and protection of recovery/support paths. For **Leavers** or severe policy violations, prioritize emergency blocks per response plans.

### What to measure post-remediation?

- Whether **confirmed excess actually left E** or only generated a revoke request.
- Whether **required access remains intact** or false denies appeared.
- Whether **SoD conflicts** actually vanished.
- Whether future **privilege-hours** dropped under JIT/TTL policies.
- Whether **regrant/rollback drift** occurs when stale events or configs replay.
- Whether **owner/approval records** were updated so the finding does not recur from missing metadata.

## 24. Least privilege dashboards: surfacing data for decisions

A useful IAM governance dashboard is more than a single "Privilege Score."

| Report section | Information shown | Decision supported |
| --- | --- | --- |
| **Measurement scope** | Apps, tenants, principal types, snapshot, fixed cohort. | Are the numbers representative? |
| **Verified coverage** | Checked targets/PEPs and `UNVERIFIED` targets. | Where must observability expand? |
| **Excess privilege** | Count and rate of confirmed excess by risk tier. | Which permissions should be stripped first? |
| **Unknown approval** | Permissions needing owner confirmation, days waiting. | Who must certify business need? |
| **Missing required** | Unusable valid rights, false-deny incidents. | Which legitimate access needs restoration? |
| **High-risk standing** | Global admin, wildcards, sensitive export, cross-tenant. | Where to move to JIT/PAM or tighter scopes? |
| **Dormant / seasonal** | Unused rights paired with telemetry quality and business cycle. | Review without wrongly auto-revoking. |
| **JML residual** | Targets still ALLOWing post-Mover/Leaver, SLA breaches. | Where to fix slow revocation? |
| **Workload posture** | Owners, secret age, unused principals, cross-env trust. | What to rotate, decommission, or split? |
| **Exceptions/SoD** | Exception grants, expirations, conflicts, approvers. | Is anything outliving its time/scope? |

### Reading trends properly

Good dashboards explain movements:

- Did EPR drop due to **actual revocation** or because a collector disconnected from an app?
- Did standing admins drop while **eligible admins** spiked?
- Did dormant count drop because users used privileges **more** or because unneeded rights were removed?
- Did revocation latency improve by **dropping hard-to-check targets** from scope?
- Did read-only access grow from newly onboarded apps while **wildcard admins** fell?

**Every metric should drill down to evidence and owners**, avoiding simplistic team leaderboards that pressure teams into hiding risks.

## 25. Common mistakes when measuring least privilege

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting roles instead of access capability. | A wildcard role looks "small" while hugely risky. | Normalize action/resource scopes, risk tiers, and effective decisions. |
| Assuming 90 days unused means excess. | Strips DR/period-close capabilities, causing outages. | Review against duties and telemetry coverage. |
| Assuming used rights are legitimate. | Rubber-stamps unauthorized activity. | Compare against N and independent approvals. |
| Reading only IdP groups. | Misses app-local roles, direct ACLs, old tokens. | Collect/read back at PEPs/targets. |
| Computing assigned G while skipping E. | Misses DENY/ABAC rules or side paths. | Measure effective access and verification probes. |
| Treating unknowns as zero. | Artificially pretty KPIs hide risky systems. | Track `UNKNOWN` and coverage gaps separately. |
| Calculating percentages when denominator is 0. | Corrupts metrics and breaks reports. | Return N/A under published rules. |
| Using unexplained risk weights. | Stakeholders mistake "scores" for objective probabilities. | Document methodology, calibration, risk tiers, and uncertainty. |
| Taking SCIM 200/204 as verified revoke. | Apps retain local sessions/ACLs. | Verify end-of-path DENY and tokens/sessions. |
| Timing only event-to-connector. | Hides stale caches and export workers still ALLOWing. | Measure to the last in-scope PEP. |
| Mixing standing with eligible JIT. | Misstates how long high privileges are active. | Report privilege-hours, activations, and eligibility separately. |
| Lumping service principals into user roles. | Misses cross-env trusts/secrets and machine rights. | Dedicated workload entitlement model. |
| Forgetting direct delegations and SoD. | Users leaving roles retain policy-violating effective access. | Review all grant sources and workflow conditions. |
| Comparing KPIs across different coverages unnoted. | Misreads improvements or regressions. | Use fixed cohorts, coverage metadata, and annotated trends. |
| Measuring only excess, not missing access. | Breaks legitimate work, encourages shared accounts. | Measure Required Access Coverage and false-deny rates. |
| Storing raw tokens or PII as proof. | Creates a sensitive credential/data target. | Log safe references, data minimization, and retention. |
| Tracking KPIs without remediation owners. | Detected excess persists forever. | Finding workflows, SLAs, readbacks, and audit sign-off. |

## 26. Checklist for deploying a least-privilege measurement program

1. **Define scope:** apps, tenants, principal types, sensitive resources, PEPs, measurement periods.
2. **Define unit:** permission edges, policy decision cases, risk-weighted capabilities, or privilege-hours; never mix denominators.
3. **Establish N:** approved needs from HRIS, IGA, business/data owners, and policies with effective timestamps.
4. **Collect G/E:** groups, roles, nested roles, ACLs, ABAC, SaaS local, JIT, tokens, and workload identities.
5. **Verify E:** check at PEPs/resources via readback and authorized probes with positive and negative controls.
6. **Collect U:** usage telemetry with window, retention, confidence, and missing-log handling.
7. **Normalize permissions:** stable subject IDs, tenants, resource/action taxonomy, precedence, temporal context.
8. **Separate buckets:** needed, confirmed excess, missing, unknown, and exception-approved.
9. **Calculate KPIs:** EPR, required coverage, high-risk excess, dormant, standing-hours, JIT, SoD, orphaned.
10. **Track coverage:** target/PEP coverage, confidence, and exclusions; never treat unknown as zero.
11. **JML events:** measure before/after Joiner–Mover–Leaver; verify revoked access, SLAs, and regrant anomalies.
12. **Handle workloads:** owners, secrets/trust, scopes, cross-env, and decommissioned identities.
13. **Prioritize risk:** data/funds/secrets/control-plane, breadth, blast radius, persistence duration.
14. **Obtain owner decisions:** KEEP, REVOKE, CHANGE, INVESTIGATE, or time-bound exceptions.
15. **Remediate safely:** never accidentally cut rare valid rights; keep rollbacks and SoD checks.
16. **Verify effects:** re-measure E, zero unauthorized side effects, zero false-denies on N.
17. **Audit:** policy/source revisions, timestamps, owners, evidence, exceptions—without storing credentials.
18. **Improve continuously:** watch fixed-cohort trends, observability blind spots, and guardrailed automation.

**Never label a program "Least Privilege Verified" while mandatory targets remain unchecked, critical excess rights remain, or Leaver blocking is unproven.** Report statuses accurately as **`VERIFIED`, `PARTIAL`, `UNVERIFIED`, or `REMEDIATION_REQUIRED`** per approved criteria.

## 27. Self-check questions

**Question 1.** One account holds 2 roles; another holds 10 roles. Which has better least privilege?

**Answer:** Cannot tell from role count. Compare **effective actions/resource scopes** against approved need, counting sensitivity, wildcards, duration, and conditions.

**Question 2.** Why isn't a permission unused for 90 days automatically excessive?

**Answer:** It may support disaster recovery, quarter-end operations, or annual jobs, or logs may be incomplete. Verify business need and telemetry quality before revoking.

**Question 3.** What does Excess Privilege Rate measure, and why do we need Required Access Coverage?

**Answer:** EPR measures the proportion of effective permissions exceeding approved need per normalized unit. Required Access Coverage tracks whether needed rights are actually satisfied, stopping "privilege reduction" from breaking legitimate work.

**Question 4.** Is one global admin permission more concerning than 20 read-only permissions?

**Answer:** Potentially far more concerning due to blast radius and privilege escalation, though context matters. Raw counts hide impact; use risk tiers, wildcard reach, and separate critical findings.

**Question 5.** IdP removed the Sales group and SCIM updated successfully. Can we record SCIM processing time as revocation latency?

**Answer:** No. Prove at APIs, local ACLs, sessions/tokens, and mandatory PEPs that Sales access no longer executes. The endpoint is verified DENY within scope.

**Question 6.** How do standing admin and eligible admin differ in measurement?

**Answer:** Standing is continuously active, generating privilege-hours. Eligible is only the ability to activate under conditions; measure eligibility and JIT activation frequency/duration separately.

**Question 7.** Why can stale JWTs invalidate a permission measurement performed only at the IdP?

**Answer:** Already-minted JWTs may carry old claims/roles and still be accepted by resource servers until expiry if current status is unchecked. Reconcile decisions at RS per SLA.

**Question 8.** Does heavy usage of a data export permission automatically prove it is needed?

**Answer:** No. Usage only proves observed behavior, never replacing approval and current business need. It could be ongoing over-privileged use.

**Question 9.** Why measure least privilege differently for service principals vs. employees?

**Answer:** Workloads have distinct identities, scopes, secrets, owners, and trust boundaries, usually without human logins. Check technical rights, cross-environment access, wildcards, impersonation, and workload lifecycles.

**Question 10.** Excess rate dropping from 15% to 5%—is that definitely success?

**Answer:** Not necessarily. Coverage may have shrunk, high-risk rights may persist, or N permissions may have broken. Check fixed-cohort trends, risk tiers, coverage, missing required, and PEP evidence.

**Question 11.** Why shouldn't an ownerless critical permission be reported as 0?

**Answer:** Lacking an owner/approval does not make the permission vanish. Display **`UNKNOWN`/`UNAPPROVED`**, prioritize investigation, and apply interim risk controls.

**Question 12.** When can a "permission revoked" finding be closed?

**Answer:** After fixing the right source/configuration and capturing **readback or an effective-access probe** proving the action is no longer allowed at mandatory targets, without unintentionally breaking valid rights.

---

**Key takeaway:** **Measuring least privilege is not counting roles or usage hits.** Distinguish **approved needed rights (N), granted rights (G), effective rights (E), observed usage (U)**, and verified rights. Valuable KPIs cover **excess/missing permissions, high-risk exposure, dormant exposure, standing privilege-hours, SoD, workload scope, and revocation latency**—always paired with scope, timestamp, and data confidence. Across **Joiner–Mover–Leaver**, the ultimate test is that **legitimate rights keep working while unjustified rights are truly denied at resources**, backed by audit evidence to prevent **residual access**.
