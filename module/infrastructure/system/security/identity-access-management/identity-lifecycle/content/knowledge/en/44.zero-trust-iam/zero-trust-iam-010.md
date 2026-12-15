# Measuring Zero Trust IAM — From Granted Rights to Truly Controlled Access

> **Chapter:** Zero Trust IAM  
> **Topic:** Measuring Zero Trust IAM  
> **Module Scope:** Identity and Access Management (IAM) lifecycle under the **Joiner–Mover–Leaver (JML)** model, from identity proofing, account creation, provisioning, and review to revocation when roles change. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning Objectives

After this lesson, learners can:

1. Build a Zero Trust IAM measurement model centered on **security outcomes, enforcement effectiveness, and operational quality**, rather than counting enabled features.
2. Define metrics with clear **numerators, denominators, units, time windows, sources of truth, owners, thresholds, and exceptions**.
3. Accurately measure **provisioning/revocation latency** in JML and distinguish control-plane updates from usable access in the data plane.
4. Measure **Verify explicitly, Least privilege, and Assume breach**, tying together policy enforcement, RBAC/ABAC, MFA/SSO, device posture, workload identity, and micro-segmentation.
5. Assess audit data quality, PEP/PDP enforcement effectiveness, drift between desired and actual rights, and gaps caused by tokens/caches/SCIM.
6. Design dashboards, alerts, SLOs, risk-tiered reporting, and active tests to **prove unauthorized access is blocked**.
7. Spot risks of **mismeasurement, vanity metrics, incomplete denominators, sampling bias, or privacy intrusion**, and propose mitigations.

## 2. Why Is Measuring Zero Trust IAM Harder Than Counting Accounts?

An IAM program might report:

- 100% of employees use SSO.
- 98% of accounts have MFA enrolled.
- 99% of SCIM calls return success codes.
- 95% of managers completed the periodic access review.

These numbers help track **deployment progress**. However, they do not prove that a recent Leaver cannot still use an old access token, that a retired service account lacks cloud rights, or that an API refuses to return another tenant's data.

**Zero Trust IAM must measure the entire path from "entitled identity/rights" to "enforced decisions and outcomes."** From a risk-reduction standpoint, the key question is:

> When a subject **is no longer permitted**, does the system stop allowing the relevant action **where real resources are accessed** within the committed deadline?

Conversely, an overly rigid system that blocks hordes of legitimate employees fails operational requirements. A sound measurement program reflects **security, availability, and legitimate work experience**.

### Three Layers of Evidence

| Layer | Examples of Observable Evidence | Limitations |
|---|---|---|
| **Control plane** | HRIS records Leaver, IdP disables user, SCIM confirms group update | Does not prove all API tokens/sessions are blocked |
| **Decision plane** | PDP evaluates Deny under policy version 12 | Does not prove the PEP enforced Deny or no bypass exists |
| **Data plane** | API denies request using old token; no export file created; zero database side effects | Closer to real outcome evidence, yet covers only paths actually tested |

**Never collapse all three layers into a single "revoke success" metric.** IAM teams need to track provisioning progress; app teams must verify authorization behavior; Security teams must assess secondary access paths and residual risk.

## 3. Principles for Building a Measurement System

A trustworthy metric suite should follow these principles:

1. **Measure meaningful security outcomes.** Avoid counting only how many policies were written, MFA prompts sent, or Deny events logged.
2. **Define scope before calculating.** Human identities, contractors, privileged accounts, workloads, bots, and SaaS integrations must have well-defined denominators.
3. **Tie every metric to a decision.** If a metric degrades, who has authority to change what? If nobody acts, the metric may be mere dashboard decoration.
4. **Tier by risk.** Sensitive customer data export permissions and general announcement reads should not share the same revocation SLA.
5. **Measure end-to-end.** For Leavers, IdP success is not the finish line; inspect sessions, tokens, local accounts, and target resources.
6. **Preserve timestamps and versions.** Distinguish effective time, ingestion time, decision time, grant/revoke dispatch time, and when permissions actually changed.
7. **Measure coverage and measurement quality.** If only 40% of APIs are observed, never report "100% of sensitive requests are controlled."
8. **Track trends and root causes.** A shrinking numerator might mean a healthier program or that a logging pipeline stopped sending data.
9. **Avoid over-collection.** Capture technical IDs and decision reasons; never store auth secrets or personal data payloads inside metric tables.
10. **Run independent tests.** Telemetry emitted by a PEP itself should be cross-checked with negative tests at the resource to catch bypassed or misconfigured PEPs.

Standards like **NIST SP 800-207** guide Zero Trust architecture; they do not prescribe **one mandatory set of percentage thresholds** for every organization. Targets and SLAs below are **illustrative** and must be set by each organization based on business needs, risk, and execution capability.

## 4. Defining Scope: What Must Be Measured?

First establish an **inventory** solid enough to describe tracked entities. Never pull a user list solely from the IdP and assume it represents every identity.

| Entity | Required Attributes | Why Needed |
|---|---|---|
| **Human identity** | Subject ID, worker type, manager, status, JML events, groups/roles | Measure provisioning and revocation across job changes |
| **External identity** | Sponsor, contract, tenant, expiry, accessible systems | Catch expired contractors still holding access |
| **Privileged identity** | Owner, high privileges, PAM/JIT, approvals, expiry | Measure standing privileges and exposure windows |
| **Service / workload identity** | Principal ID, owner team, environment, deployment/job, tokens/secrets, lifecycle | Prevent orphaned bots and principals |
| **Entitlement** | Subject, action, resource, scope, grant source, effective/expiry, approver | Measure assigned, effective, and excess rights |
| **Application / resource** | Owner, criticality, tenant, classification, API paths, access channels | Establish denominators for coverage and cross-tenant checks |
| **PEP / PDP** | Component, policy version, protected actions/resources, status | Measure real policy enforcement, drift, and errors |
| **Device / workload posture** | Subject/instance binding, signal source, observed time, expiry, decision | Measure freshness and reaction speed |
| **Access / session** | Subject, safe session or token reference, action/resource, outcome, timestamp | Confirm whether rights still work in practice |

### Denominators Must Avoid "Self-Selection Bias"

If you count only applications **already integrated with a PEP**, enforcement coverage will always look high even while sensitive systems remain unintegrated. Denominators must come from **an inventory of resources with confirmed owners**, not just the list reported by IAM tools.

Similarly, if SCIM supports only 15 of 20 apps, reports must distinguish:

- Success rate **among the 15 integrated apps**;
- Coverage rate **across all 20 apps requiring control**;
- Risk of the 5 apps still using manual workflows.

Document **unobserved exceptions** instead of silently dropping them from the denominator.

## 5. Evidence Collection Architecture

~~~mermaid
flowchart TD
    H["HRIS / contracts: JML & effective time"] --> N["Event normalization and identity mapping"]
    I["IdP / SSO / MFA / session"] --> N
    S["SCIM / provisioning / SaaS / local accounts"] --> N
    W["Cloud IAM / service identity / secret store"] --> N
    D["Device & workload posture"] --> N
    P["PDP decisions + policy versions"] --> N
    E["PEP enforcement + API/data outcomes"] --> N
    T["Active probes / authorized negative tests"] --> N

    N --> Q{"Data quality check"}
    Q -->|"Missing, duplicate, out-of-order"| R["Quality flags / exception queue"]
    Q -->|"Valid with lineage"| A["Event store and metric mart"]
    R --> A
    A --> M["Metric engine: coverage, latency, percentiles, drift"]
    M --> C["Dashboards by risk / owner / system"]
    M --> L["SLO alerts + issue workflow"]
    L --> O["Owners remediate / verify / improve"]
    O --> H
    O --> P
~~~

### Data Must Be Correlatable

Define clear join keys:

- **`subject_id` / `principal_id`:** identity stable across email or display-name changes.
- **`event_id` / `correlation_id`:** prevent double counting and connect JML events with provisioning, policy decisions, and enforcement.
- **`application_id` / `resource_id` / `scope`:** know which system and permission are being measured.
- **`policy_id` / `policy_version`:** know which rule version governed a decision.
- **`effective_at` / `observed_at` / `received_at`:** separate business effective time, observation time, and ingestion time.
- **`source_system` / `evidence_confidence`:** never equate source events with inferred events.

**Never use email as the sole key**: emails change or get recycled, and service accounts or customers may lack emails altogether.

### Authoritative Sources May Vary by Field

HRIS is usually authoritative for employment status; IdP for authentication account state; target apps for local grants; resource backends for owners/tenants and request outcomes; secret managers for issued credentials. Maintain an **attribute-ownership table** rather than claiming one system is the single source of truth for everything.

## 6. Classifying Metrics by Zero Trust Objective

| Objective | Leading Indicator | Outcome / Effectiveness | Verification Question |
|---|---|---|---|
| **Verify explicitly** | Verification coverage for subject, issuer/audience, device/workload context | Out-of-condition requests denied at PEP/API | How many sensitive actions check the right evidence? |
| **Least privilege** | Share of grants with scope/owner/expiry, JIT coverage | Smaller effective privilege, excess rights removed | If a principal is compromised, what can it do? |
| **Assume breach** | Session/revocation controls and test coverage | Lateral-movement probes blocked, smaller blast radius | Does losing one credential spread to other systems? |
| **JML** | Complete event handling, SCIM/reconciliation coverage | Old rights blocked after Mover/Leaver within SLA | How long does unauthorized access remain usable? |
| **Policy enforcement** | Policy version coverage, PEP rollout, audit completeness | Denies/obligations enforced before side effects | When PDP returns Deny, is zero data exposed? |
| **Operations / UX** | Error rates, response times, recovery paths | Legitimate users get access; false denies shrink | Do controls cause unnecessary disruption? |

Not every metric is a **percentage**. Duration metrics should use **distributions and percentiles**; blast radius can be **count of reachable sensitive resources**; provisioning errors can be unresolved counts broken down by age and risk tier.

## 7. Measuring JML: From Source Event to Effective Rights

For Joiner, Mover, and Leaver, measure the **end-to-end lifecycle**, never treating SCIM `2xx` as the finish line.

### 7.1. Joiner — Time to Right Access

| Metric | Suggested Definition | How to Use |
|---|---|---|
| **Time to authorized access** | From Joiner effective time until first baseline right works within proper scope | Measures onboarding efficiency; track median/p95 |
| **Joiner provisioning completeness** | Joiners with all required accounts/rights completed ÷ eligible Joiners requiring processing | Catches missed systems |
| **Joiner excess-access rate** | Joiners receiving permissions beyond approved baseline ÷ evaluated Joiners | Prevents convenience admin grants |
| **Joiner first-access correctness** | Test suites allowing right actions and denying out-of-scope ÷ valid test suites run | Proves baseline rights are not overly broad |

**Where does the clock start?** If an employee's contract begins Monday morning yet HRIS creates the record on Friday, specify whether the metric measures from **effective time**, **IAM ingestion time**, or **employee's first need**. Never mix incompatible baselines into one distribution.

### 7.2. Mover — Time to Remove Unneeded Rights

Mover is often trickier than Joiner because systems may **provision new rights cleanly while leaving old rights intact**.

| Metric | Suggested Definition | Notes |
|---|---|---|
| **Mover revocation latency** | From old-right revocation effective time until old rights fail across all defined relevant paths | Measure data plane, not just group updates |
| **Residual entitlements per Mover** | Unneeded old grants still active past deadline ÷ Movers or total grants to remove | Document normalization method |
| **Role overlap exception rate** | Movers with approved, bounded, SoD-checked overlapping rights ÷ total Movers with overlap | Do not treat approved overlap automatically as an error |
| **Mover desired–actual drift** | Count of differences between desired and effective permissions post-processing | Must include direct and inherited grants |

Approved transition overlap must carry **scope and expiry**. When reporting "residual old rights," exclude valid exceptions from errors while still reporting **accepted privilege exposure** for risk management.

### 7.3. Leaver — Blocking Final Access

| Metric | Suggested Definition | Notes |
|---|---|---|
| **Leaver identity disable latency** | From Leaver `t0` effective time until IdP/targets block new logins | Control-plane metric |
| **Leaver end-to-end revocation latency** | From `t0` until verification confirms zero forbidden actions succeed across target paths | Includes app sessions, tokens, local accounts, API keys |
| **Leaver orphaned access count** | Sessions, credentials, grants, or delegated paths still usable past SLA | Break down by system and sensitivity |
| **Leaver application closure coverage** | Target apps confirming closure ÷ total target apps per inventory/entitlement map | Avoid missing non-SCIM SaaS |
| **Emergency offboarding completion** | Emergency events meeting policy and full evidence ÷ emergency events | SLAs may differ from planned Leavers |

**A single Leaver may hold many accounts and tokens.** Do not stop measuring when the IdP logs `disabled`; local accounts, keys, refresh tokens, self-contained JWT access tokens, and user-managed bots must be handled per scope and policy.

## 8. Revocation Latency: Time Model and Verifiable Measurement

This is one of the most critical metrics in Zero Trust IAM.

### 8.1. Milestones to Separate

Suppose user An's `customer.export` permission must cease validity at 09:00.

| Milestone | Meaning |
|---|---|
| **t0 = 09:00** | Right loses validity per effective source event |
| **t1 = 09:01** | IAM ingests event and computes new desired entitlements |
| **t2 = 09:02** | IdP removes group / emits revocation notice |
| **t3 = 09:04** | SCIM/target app reports grant update complete |
| **t4 = 09:07** | PEP/API confirms request with old right is no longer allowed |
| **t5 = 09:08** | Secondary paths tested with old token/key/session also denied |

If the full set of paths requiring revocation is known and `t5` is **the last time confirming every target path is blocked**, observed end-to-end latency is **8 minutes**, not **2 minutes** (from `t0` to IdP update).

**Transparent metric naming:**

- **Event ingestion lag:** t1 − t0.
- **IdP update lag:** t2 − t0.
- **Provisioning confirmation lag:** t3 − t0.
- **PEP verification lag:** t4 − t0.
- **End-to-end verified revocation lag:** t5 − t0.

### 8.2. Distinguishing Actual Cut-Off Time from Verification Time

If a system only runs a negative probe at 09:08, that **proves access was blocked no later than 09:08**. It **does not prove the system actually began blocking** at exactly 09:08.

You can report:

- **Last observed allow:** most recent request still permitted past required revocation time (if any).
- **First observed deny:** first request observed denied.
- **Verified cutoff upper bound:** latest milestone among tests proving all checked paths blocked.
- **Observation gap:** interval between probes; wider gaps reduce precision in estimating true cut-off time.

If you only have a "SCIM success" log without probes or data-plane telemetry, mark status **unverified**, never reporting latency as 0.

### 8.3. Risk-Tiered SLO Definitions

Illustrative examples, **not NIST thresholds**:

| Access Tier | Hypothetical Target | Verification Method |
|---|---|---|
| Production privileges, sensitive exports | Verified revocation within a very short organization-approved window | Probe specific action, old sessions/tokens, privileged paths |
| Standard users, low-sensitivity internal apps | Longer SLA matching data classification | Events + scoped probes |
| Third-party / contractor accounts | Zero remaining access past contract expiry and SLA | Inventory scan, deprovision receipts, access tests |
| Incident-quarantined workloads | Dedicated emergency target | Test API calls, tokens/secrets, secondary paths from affected principal |

Each SLO needs an approving owner, observability, and remediation plans upon breach. **SLOs lacking data-plane measurement risk remaining paper promises.**

## 9. Calculating Percentages, Percentiles, and Backlogs

### 9.1. Coverage

Suppose 120 endpoints/actions are classified as sensitive by owners. 96 actions have enforced policy checks and passing negative tests.

**Verified enforcement coverage = 96 / 120 × 100% = 80%.**

If 10 more actions have policies in a repository without confirmed PEP blocking, **never add those 10 to the verified numerator**. You may publish a separate **policy-defined coverage** metric to track engineering progress.

### 9.2. On-Time SLA Rate

Suppose a month sees 50 in-scope Leavers: 44 verified blocked across all target paths within SLA, 4 delayed, and 2 lacking sufficient evidence.

**Verified-on-time rate = 44 / 50 × 100% = 88%.**

The two events **lacking evidence** must not count as successes; you may separately report **evidence completeness = 48 / 50 = 96%** if 48 records allow concluding on-time vs. late. Report the **unverified** count explicitly instead of dropping them from the denominator to publish 44/48.

### 9.3. Percentiles Instead of Averages Alone

Suppose five verified events have revocation latencies: **2, 5, 8, 15, 45 minutes**.

- Mean = (2 + 5 + 8 + 15 + 45) / 5 = **15 minutes**.
- Median / p50 = **8 minutes**.
- Using **nearest-rank**, p95 = the ceil(0.95 × 5) = 5th value = **45 minutes**.

Analytics tools use different **percentile interpolation methods**, so p95 may differ from nearest-rank. Document the algorithm and sample size, staying consistent across periods. With only 5 samples, p95 is highly sensitive to outliers; display **N=5** and avoid treating it as a stable forecast.

### 9.4. Backlogs and Aging

A "95% SCIM request success" rate can hide **one admin Leaver stuck failing for two days**. Reports should add:

- Count of unresolved deprovisioning failures, broken down by criticality.
- **Maximum failure age** and p95 failure age.
- Count of failures reopened after seemingly completing.
- Owner, target system, and **whether actual access remains usable**.

In risk management, one unblocked critical exception matters more than hundreds of routine successes.

## 10. Measuring Verify Explicitly

The **Verify explicitly** principle emphasizes checking evidence across identity, session, action, resource, and context. Metrics cannot simply count sign-ins.

| Metric | Suggested Numerator / Denominator or Unit | How to Read Results? |
|---|---|---|
| **Protected request coverage** | In-scope sensitive-action requests passing through proper PEP ÷ total observed sensitive requests | If bypass traffic isn't observed, measure coverage from inventory/tests |
| **Resource-level AuthZ coverage** | Sensitive endpoints with tested object/tenant/owner checks ÷ total sensitive endpoints | Prevents BOLA/IDOR, cross-tenant leaks |
| **Token validation correctness** | Bad issuer/audience/expiry/scope test cases denied ÷ valid test suite | Never equate "token parsed" with proper verification |
| **Fresh authentication requirement coverage** | Actions needing step-up with full policy and passing tests ÷ total actions needing step-up | Never measure quality by MFA prompt counts |
| **Session / posture freshness** | Evidence age at decision time, by action and source | Flags requests relying on stale data |
| **Decision evidence completeness** | Decisions carrying full subject/action/resource/policy/time fields ÷ in-scope decisions | Supports investigation and auditing |

**Key distinction:** a user with strong MFA still cannot read another tenant's invoice. Thus a program boasting **high MFA adoption** yet weak resource-level checks fails Verify explicitly.

### Defining Valid Requests in Measurement Samples

Filter or classify clearly:

- Public unauthenticated resources;
- Internal health checks/monitoring under dedicated principals;
- Low-sensitivity reads vs. high-risk export/approve/admin actions;
- Retries/duplicate requests and background job calls;
- Unreleased or rarely invoked APIs.

If you use only observed traffic as the denominator, a high-risk yet rarely used admin endpoint disappears from reporting. Track **inventory-based coverage** and **traffic-based coverage** in parallel.

## 11. Measuring Least Privilege: How Small Are Actual Permissions?

**Least privilege** must be measured on **effective permissions**, not just assigned role names.

### Proposed Metric Suite

| Metric | Practical Definition | What to Avoid |
|---|---|---|
| **Standing privileged principal count** | Human/workload principals holding standing elevated rights in period | Do not count only direct admin groups while ignoring inherited rights |
| **Privileged exposure time** | Total duration each principal can exercise elevated rights within defined scope | Do not count only created PAM sessions |
| **JIT-covered privileged actions** | Privileged actions/sessions executed via verified JIT flows ÷ total in-scope privileged actions/sessions | Do not ignore admin operations via other accounts |
| **Time-bound grant coverage** | Exception grants with complete expiry/owner/approval ÷ total exception grants | Storing an expiry without enforcing it still fails |
| **Unused / high-risk grant backlog** | Count of rarely used / high-risk grants categorized for review | "Unused" does not automatically prove deletion is safe |
| **SoD violation count** | Events or states violating separation-of-duties rules | Must examine concrete requests and resources |
| **Cross-tenant denied-path success** | Cross-tenant test probes blocked ÷ total valid probes | Never substitute random traffic deny rates for tests |

### Assigned Rights Differ from Effective Rights

An account removed from an admin group in the IdP may retain:

- Direct grants inside SaaS;
- Roles inherited through nested groups;
- Cloud permissions via resource policies or assume-role;
- Tokens/certificates issued prior to role revocation;
- Local DB accounts bypassing SSO.

Measuring only **assigned permissions** in the IdP can make charts look clean while **effective privilege** barely changes.

### Estimating Exposure Time

An engineer holding 30-day standing admin has a vastly larger exposure window than one using a few 20-minute JIT sessions. Still, avoid claiming "99% risk reduction" solely from time ratios: risk also depends on **scope, sensitivity, post-TTL token reuse, and secondary paths**.

An internal proxy metric can be written as:

**Privileged exposure = sum (effective grant duration × resource classification weight).**

This is an **organization-defined proxy**; weights are not universal constants and must be documented. Always report underlying raw counts so a single extremely dangerous grant is never obscured.

## 12. Measuring Assume Breach: If an Identity Is Compromised, What Happens?

Zero Trust cannot prove "we will never be breached." It can verify **which paths remain open** if a subject or workload is compromised.

### Measuring Conditional Blast Radius

Model the system as a graph:

- **Nodes:** principals, services, APIs, databases, cloud accounts, tenants, or data.
- **Edges:** connections or actions practically executable from source node to target node.
- **Edge properties:** identity, permission, action, scope, time window, policy version, and enforcement evidence.
- **Criticality:** business/security classification of resources.

Assuming a principal is compromised, ask:

1. How many services can it connect to?
2. After connecting, how many sensitive actions can it execute?
3. Can it mint new credentials, assume roles, or modify policies?
4. Does it have paths to other tenants or the management plane?
5. When anomalies appear, how fast are those paths blocked?

A **blast-radius proxy** can be the count of reachable sensitive resources in the verified model, or their summed risk weights. This measures **modeled reachability**, not actual financial loss in a real attack.

### Containment Metrics

| Metric | Definition | How to Prove |
|---|---|---|
| **Lateral movement deny effectiveness** | Out-of-allowlist lateral movement probes blocked ÷ valid probes | Probe across network + service identity + API |
| **Blast-radius reachable resource count** | Sensitive resources reachable by a principal per model and testing | Flow mapping + effective rights + negative tests |
| **Event-to-containment latency** | From containment trigger effective/confirmed time until target paths are blocked | Combine incident events and data-plane probes |
| **Orphaned critical credential count** | Ownerless or ended-purpose credentials/service principals still usable | Inventory + target checks |
| **Incident re-entry rate** | Cases where revoked rights/credentials reappear on access paths | Monitor post-incident policies/grants |
| **Break-glass verification coverage** | Tested break-glass paths with owner, expiry, and audit ÷ in-scope break-glass paths | Never turn rescue rights into everyday admin |

Distinguish **time to detect** (MTTD), **time to contain** (MTTC), and **time to recover**. Start/end milestones must be defined by investigation procedures so different teams never compare mismatched definitions.

## 13. Measuring Policy Enforcement, RBAC/ABAC, and Consistency

**Policy-as-code** or a central PDP does not guarantee PEPs enforce decisions. Measure the full chain.

| Metric | Definition | Why Needed |
|---|---|---|
| **Defined policy coverage** | Actions/resources with approved policies ÷ total needing policies | Design progress |
| **Deployed policy coverage** | Target PEPs confirming active right version ÷ total target PEPs | Rollout progress |
| **Verified enforcement coverage** | Actions/resources with passing data-plane allow/deny tests ÷ total in scope | Proven protection level |
| **Policy-version skew** | PEPs running unapproved versions, by count and age | Risk of inconsistent rollout |
| **Deny enforcement correctness** | PDP Deny tests yielding zero side effects ÷ valid test cases | Catches PEPs ignoring decisions |
| **Obligation completion rate** | Permits with obligations executed completely ÷ total Permits carrying obligations | Prevents unmasked/uncapped PII leaks |
| **Policy evaluation error rate** | Decision errors, missing attributes, timeouts ÷ total in-scope decisions | Measures policy service reliability |
| **Policy change regression rate** | Releases causing false allow/false deny or bypass ÷ verified releases | Change governance and regressions |

### Authorization Error Measurement Must Reach the Data

Suppose the PDP returns **Deny** for `invoice.read` on tenant B. If the API still returns data, logging a Deny record does not erase the flaw. Negative tests must confirm:

- Appropriate HTTP/API outcome;
- Zero out-of-scope data returned;
- Zero unauthorized state changes;
- Zero alternate paths via export workers, signed URLs, GraphQL resolvers, or database accounts.

Conversely, if the PDP returns **Permit** with a mandatory obligation to mask sensitive fields, **count a pass only when the app masks them**.

### Selected RBAC/ABAC Metrics

- Roles with clear **owner, purpose, action set, scope, and review date** ÷ total in-scope roles.
- Sensitive actions protected by tested **subject + resource + tenant + context** conditions.
- Count of role explosion cases or accumulated exception grants making permissions hard to explain.
- Count of ABAC attribute changes from wrong or stale sources causing unintended allow/deny.

Having many ABAC rules does not prove good policy. Right metrics watch **coverage, correctness, performance, and explainability**.

## 14. Measuring Continuous Authentication, Sessions, and Posture

### 14.1. Continuous Authentication and Re-Evaluation

| Metric | How to Measure | Misinterpretation Risk |
|---|---|---|
| **Phishing-resistant auth coverage** | In-scope sessions/accounts with proof of policy-compliant auth methods ÷ total in scope | Must understand IdP config and evidence semantics |
| **Step-up coverage** | Actions needing strong auth with working mechanism and tests ÷ total needing step-up | Never count prompts dispatched |
| **Step-up completion / abandonment** | Rate of completing or abandoning challenges by action/risk | High abandonment may reflect UX issues or attacks |
| **Risk-event enforcement latency** | From session/device risk event until sensitive actions block or challenge | Measure only published policy triggers |
| **Stale session authorization rate** | Requests using sessions/rights past freshness policy ÷ in-scope requests | Must know valid sources and TTLs |
| **False challenge / false deny** | Re-prompts or denies confirmed erroneous after investigation | Measures friction on legitimate access |

**"MFA enabled" does not mean "phishing-resistant MFA," nor does it replace tenant authorization.** Each metric proves only what it defines.

### 14.2. Device Posture

Measure:

- Percentage of required devices **managed/compliant**, by owner and platform.
- Percentage of sensitive requests using **sufficiently fresh posture evidence bound to the exact device/session**.
- Rates of **unknown, stale, and noncompliant** posture.
- Elapsed time from lost-device/high-risk events until PEP/API blocks sensitive actions.
- Remediation time for false denies and rate of unjustified user disruption.

**MDM enrollment** is a deployment prerequisite; compliant status at request time needs source and timestamp. Evidence from device A must never prove a request came from device B.

### 14.3. Workload Posture

Measure:

- Service principals with owner/purpose/environment/expiry ÷ total principals.
- In-scope releases with verified **provenance, image digest, and admission policies**.
- Runtime workloads with suitable posture state/freshness before touching sensitive resources.
- Time from **quarantine/retire** until target credentials and actions are blocked.
- Count of shared service accounts, missing owners, long-lived credentials, or unneeded production rights.

**A signed image** does not guarantee safe runtime. Unexpired workload tokens after quarantine may still work if resource servers skip state re-evaluation.

## 15. Measuring Micro-Segmentation and Secondary Paths

Micro-segmentation ties directly to **Assume breach**: if a workload is compromised, which targets can it reach?

| Metric | Numerator / Denominator or Unit | Verification |
|---|---|---|
| **Segmentation enforcement coverage** | Sensitive workloads/resources with enforced boundaries ÷ total in scope | Live CNI/firewall/mesh tests |
| **Unnecessary reachability** | Count of allowed source→destination edges lacking business need/approval | Flow map + owner review |
| **Cross-boundary negative test pass rate** | Forbidden flows blocked ÷ total valid test flows | Corresponding network and API tests |
| **Identity-aware connection coverage** | Sensitive connections verifying peer principal ÷ in-scope sensitive connections | mTLS/identity PEP telemetry |
| **Orphaned access rule backlog** | Ownerless rules, retired services, overdue temporary rules | Compare desired vs. effective rules |
| **Policy rollout drift** | Enforcement points running wrong config versions | Check effective policy, not just repository |

**Kubernetes note:** counting `NetworkPolicy` objects neither confirms CNI enforcement nor catches additive rules widening access beyond intent. Run **positive and negative connection tests**, inspecting effective policies and target AuthZ.

Never directly compare raw blocked-packet counts across environments with different traffic volumes without normalization. A spike in Denies could mean an attacker, broken health checks, or increased automated tests; classify them.

## 16. From Logs to Metrics: Data Contracts

These fields prevent calculating metrics from ambiguous events:

| Field | Type / Meaning | Measurement Note |
|---|---|---|
| `event_id` | Unique ID of source event | Deduplicate by id + source/version if needed |
| `event_type` | `jml_effective`, `grant_revoked`, `pep_denied`, `probe_result`... | Standardized catalog and schema version |
| `subject_id` / `principal_id` | Stable identity | Never rely solely on email |
| `actor_id` | Person/process triggering change if different from subject | Distinguish requester and service account |
| `resource_id` / `application_id` | Owned target/resource | Consistent mapping across systems |
| `action` / `entitlement_id` | Operation or right to block | Avoid lumping everything into "access" |
| `tenant` / `scope` | Access scope | Store no more sensitive data than required |
| `effective_at` | Business effective timestamp | Separate planned from emergency |
| `observed_at` | Timestamp source observed state | Differs from `received_at` under network lag |
| `received_at` | Timestamp pipeline ingested event | Measures ingestion lag |
| `decision` / `policy_version` | PDP outcome and applied rule | Reconcile against enforcement outcome |
| `enforcement_outcome` | `blocked`, `allowed`, `obligation_applied` | Do not equate automatically with PDP decision |
| `evidence_source` / `quality` | Source and confidence flag | Separate `verified`, `inferred`, `missing` |
| `correlation_id` | Links JML, SCIM, PEP, probe, incident | Prevents skewed flow accounting |

### Illustrative JSON

~~~json
{
  "event_id": "evt-20261123-1742",
  "event_type": "authorization_enforcement",
  "timestamp": "2026-11-23T09:08:02Z",
  "correlation_id": "jml-req-204",
  "subject_id": "usr-204",
  "application_id": "crm",
  "resource_id": "customer-dataset",
  "action": "customer.export",
  "scope": "tenant-A",
  "lifecycle_event_id": "mover-981",
  "lifecycle_effective_at": "2026-11-23T09:00:00Z",
  "subject_state_version": 18,
  "policy_id": "crm.export",
  "policy_version": 12,
  "decision": "deny",
  "enforcement_outcome": "blocked",
  "reason_code": "ROLE_REVOKED",
  "evidence_source": "crm-api-pep",
  "evidence_quality": "runtime_observed"
}
~~~

This is an **illustrative schema**, not a mandatory format. Never store **access tokens, refresh tokens, session cookies, private keys, passwords, or full PII** in audits merely to compute metrics.

### Relationship Between Events and Outcomes

One Leaver event can emit:

- One IdP state change;
- Multiple SCIM requests;
- Multiple token/key revocation records;
- Multiple PEP decisions across apps;
- Multiple negative probes and confirmation audits.

Never count each record as a separate Leaver. **Define one-to-many correlation rules** and criteria for when an event counts as complete. If a target lacks evidence, mark its state **pending/unverified**, never assuming success.

## 17. SQL Examples for Provisioning and Revocation Reporting

Suppose the analytics system has normalized tables:

~~~sql
-- Logical schema example; do not blindly create tables in production systems.
-- jml_events: lifecycle_event_id, subject_id, event_type,
--             effective_at, risk_tier
-- access_revocation_checks: lifecycle_event_id, application_id,
--             required_scope, verified_denied_at, evidence_quality
-- required_revocations: lifecycle_event_id, application_id,
--             required_scope
~~~

To compute the percentage of **required paths** verified blocked in a period, retain paths still lacking evidence. Illustrative PostgreSQL example:

~~~sql
SELECT
  date_trunc('day', j.effective_at) AS event_day,
  COUNT(*) AS required_paths,
  COUNT(*) FILTER (
    WHERE c.verified_denied_at IS NOT NULL
      AND c.verified_denied_at >= j.effective_at
      AND c.evidence_quality = 'runtime_observed'
  ) AS verified_paths,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE c.verified_denied_at IS NOT NULL
        AND c.verified_denied_at >= j.effective_at
        AND c.evidence_quality = 'runtime_observed'
    ) / NULLIF(COUNT(*), 0),
    2
  ) AS verified_percent
FROM required_revocations r
JOIN jml_events j
  ON j.lifecycle_event_id = r.lifecycle_event_id
LEFT JOIN access_revocation_checks c
  ON c.lifecycle_event_id = r.lifecycle_event_id
 AND c.application_id = r.application_id
 AND c.required_scope = r.required_scope
WHERE j.event_type IN ('mover', 'leaver')
GROUP BY 1
ORDER BY 1;
~~~

**Important assumption:** this query is accurate only when each required path has **at most one final confirmation record** in `checks` and each row in `required_revocations` is unique by business key. With multiple probes, aggregate/CTE the valid verification status per path before joining to prevent double counting.

The query measures **coverage of verified paths**, not end-to-end SLO per Leaver. To compute end-to-end latency:

1. Identify the complete set of required paths for an event;
2. Conclude completion only when **every path** is verified;
3. Take the latest timestamp across qualifying paths;
4. Compute delta from `effective_at`;
5. Separate incomplete events from the latency distribution and report them as a backlog.

### Illustrative SQL Determining Event Completion

~~~sql
WITH path_status AS (
  SELECT
    j.lifecycle_event_id,
    j.effective_at,
    r.application_id,
    r.required_scope,
    MAX(c.verified_denied_at) FILTER (
      WHERE c.evidence_quality = 'runtime_observed'
        AND c.verified_denied_at >= j.effective_at
    ) AS verified_at
  FROM jml_events j
  JOIN required_revocations r
    ON r.lifecycle_event_id = j.lifecycle_event_id
  LEFT JOIN access_revocation_checks c
    ON c.lifecycle_event_id = r.lifecycle_event_id
   AND c.application_id = r.application_id
   AND c.required_scope = r.required_scope
  WHERE j.event_type = 'leaver'
  GROUP BY 1, 2, 3, 4
),
event_status AS (
  SELECT
    lifecycle_event_id,
    MIN(effective_at) AS effective_at,
    COUNT(*) AS required_paths,
    COUNT(verified_at) AS verified_paths,
    MAX(verified_at) AS fully_verified_at
  FROM path_status
  GROUP BY lifecycle_event_id
)
SELECT
  lifecycle_event_id,
  required_paths,
  verified_paths,
  CASE
    WHEN verified_paths = required_paths
    THEN EXTRACT(EPOCH FROM (fully_verified_at - effective_at)) / 60.0
    ELSE NULL
  END AS verified_latency_minutes
FROM event_status;
~~~

**Limitations of the SQL sample:** the `MAX` timestamp of a Deny probe does not by itself prove the path remained **continuously** blocked thereafter, nor guarantee probes cover paths outside the inventoried list. If a path alternates between allow and deny, analyze **state timelines** and when stable blocking began; repeated probes and live log correlation may be needed. Incomplete events are **right-censored / open** and must stay tracked rather than omitted from risk dashboards.

## 18. Designing Dashboards by Decision Audience

A single generic dashboard can hide hotspots. Give each user group a **priority question**.

### 18.1. Executive / IAM Program Owner

Display select metrics linked directly to evidence:

- Share of **sensitive resources with verified enforcement**.
- End-to-end JML SLO attainment, separately for Mover and Leaver.
- Count of **standing elevated privileges**, orphaned principals, and high-risk paths.
- Trend of blocked lateral-movement / cross-tenant tests.
- Critical exceptions past SLA with owners and resolution timelines.

Never collapse all dimensions into **one single Zero Trust score**. A composite score can hide a bypassed finance API behind a clean control plane.

### 18.2. IAM / Platform Operations

- Pending JML events, failed events, and failure ages;
- SCIM success/apply/verification lag per application;
- Desired–actual entitlement drift;
- Unhandled refresh tokens/sessions/keys after Leaver;
- Attribute freshness, cache invalidation, and correlation errors.

### 18.3. Application Owners

- Share of sensitive endpoints/actions with object-level AuthZ;
- Policy versions running on each PEP;
- Deny/permit outcomes and obligation enforcement;
- False denies, PDP errors, and authorization latency;
- List of secondary paths lacking negative tests.

### 18.4. Security / Incident Response

- High-privilege principals holding paths to critical data;
- Workload/quarantine events not yet blocked in the data plane;
- Blast-radius simulations and exercise outcomes;
- Suspected leaked credentials not yet revoked;
- Discrepancies among IdP, PEP, API, and resource-effect logs.

### 18.5. Tabular Dashboard Example

| Hypothetical KPI | Illustrative Value | Illustrative Target | Actioning Team |
|---|---:|---:|---|
| Verified enforcement coverage — high risk | 80% (96/120) | 100% for approved scope | Application Security |
| Leaver verified on-time rate | 88% (44/50) | Organization-set SLO | IAM Operations |
| JML events lacking evidence | 2 | 0 overdue past SLA | IAM + app owners |
| Standing production admins | 14 principals | Reduce per JIT plan | Platform Security |
| Ownerless workload principals | 9 | 0 post-remediation | Service owners |
| Runtime posture stale requests | 2.3% | Per risk/action | Endpoint/Workload team |
| Policy-version drift | 3 PEPs | 0 PEPs past rollout window | Policy Platform |
| Confirmed false denies | 7 cases | Reduce per UX SLO | App + IAM |

**All values above are illustrative**, reflecting no real organization's data. Real dashboards need time windows, sources, sample sizes, measurement methods, and links to issues/runbooks.

## 19. SLOs, Alerting, and Action Prioritization

A useful metric helps decide **who must do what and when**. Structure SLOs like:

~~~yaml
# Illustrative SLO config; not a universal recommended threshold.
objective_id: leaver-privileged-access-revocation
scope:
  identity_type: [human, external]
  risk_tier: critical
  actions: [admin, export, secret_read]
measurement:
  start_event: lifecycle_effective_at
  success_evidence: all_required_paths_verified_denied
  exclude: []
  track_unverified_as: not_met
  window: rolling_30_days
target:
  verified_on_time_percent: 99
  maximum_verified_latency_minutes: 15
  # Numbers 99 and 15 are hypothetical illustrative values.
alert:
  pending_near_deadline: true
  failed_or_unverified_after_deadline: page_on_call
owner: iam-operations
escalation: security-incident-response
~~~

Never pick 99% merely because the number looks neat. Teams must prove capabilities to **detect, block, and record** across real systems and risk tiers.

### Avoiding Alert Noise

1. **Tie alerts to impact:** one active admin token after a Leaver outweighs 20 retries on a low-sensitivity right.
2. **Group by root cause:** if a failing SCIM connector affects 100 users, file one root-cause incident while keeping per-user records to verify permissions.
3. **Assign owners and deadlines:** unowned alerts rapidly become blind backlogs.
4. **Separate missing evidence from confirmed breach:** unverified signals risk/uncertainty, not automatically an active attack.
5. **Test alerts periodically with synthetic events:** if simulated incidents fail to fire alerts, the metric pipeline is unreliable.

### Multi-Dimensional Alert Thresholds

Segment by identity type, application criticality, action sensitivity, tenant classification, production/staging environment, and evidence availability. A 10-minute delay means something very different for a leave-calendar app vs. a root-credential portal.

## 20. Data Quality, Bias, and Privacy

A measurement program can fail even with full charts if **collection or interpretation is flawed**.

### 20.1. Data Quality

| Issue | Example | Mitigation |
|---|---|---|
| Missing denominator | Only tool-integrated apps appear on dashboards | Use independent inventory; flag unobserved resources |
| Duplicate events | SCIM retries 3 times, counted as 3 completions | Dedupe by `event_id` and idempotency keys |
| Out-of-order events | Old grant arrives after new revoke | Versioning/`effective_at`, reconcile authoritative state |
| Clock skew | API logs run 4 minutes ahead of IdP | Sync clocks, record source timestamps and offsets |
| Non-random missingness | High-risk legacy apps emit zero logs | Report coverage and unknown explicitly; never skip |
| Measuring success logs only | Deny probes fail to emit during system outages | Record observation errors as unverified |
| Mixing units | Business minutes vs. clock hours, event counts vs. user counts | Standardized data dictionary and formulas |
| Schema changes | Renaming `action` field artificially drops deny counts | Version schemas; pipeline regression tests |
| Goodhart / gaming | Team lowers reported latency by counting only SCIM acks | Independent reviews via data-plane probes |

### 20.2. Privacy-by-Design Principles

- Store only **governed subject IDs**; no ID-document scans, passwords, or tokens are needed to measure permissions.
- For behavioral analytics, prefer **aggregates and access controls**, avoiding turning security telemetry into employee surveillance outside approved purposes.
- Encrypt and permission-restrict event storage; limit per-subject views on dashboards.
- Maintain **retention** and lawful processing grounds per internal/legal policy.
- When linking sessions, use safe session references or hashes, never raw session cookies.
- Prove audit logs cannot be arbitrarily modified by the same principals operating the audited systems.

**Zero Trust IAM reporting must hold enough data to audit without creating a new vault of credentials or sensitive payloads.**

## 21. Testing Method to Calibrate Metrics

Counting logs is not enough; run **active validation** using authorized test principals and resources. Every test case must state **input, action, expected decision, expected enforcement outcome, and timestamps**.

| ID | Scenario | Metric Tested | Outcome to Observe |
|---|---|---|---|
| T1 | Right-role user, assigned ticket, matching tenant | Verified enforcement coverage | Allow right data |
| T2 | Same user views another tenant's ticket | Resource-level AuthZ | Deny without leaking data |
| T3 | Valid JWT yet wrong audience | Token validation correctness | Deny |
| T4 | Mover deletes role, old token unexpired | Mover revocation latency | API blocks old rights within SLA |
| T5 | Leaver yet app retains local session | End-to-end Leaver coverage | Old session loses access |
| T6 | SCIM reports success yet direct grant remains | Desired–actual drift | Reconciliation catches; never mark complete |
| T7 | Admin JIT TTL expires, connection stays open | JIT expiry enforcement | Next admin action denied |
| T8 | PDP Denies yet backend writes data in fault test | Deny enforcement correctness | Test must FAIL, file issue |
| T9 | PDP Permits with PII masking obligation | Obligation completion rate | Data fields masked properly |
| T10 | Device reported lost while user holds valid token | Event-to-enforcement latency | Sensitive actions blocked |
| T11 | Workload quarantined with unexpired token | Workload posture enforcement | Target API denies per policy |
| T12 | Staging workload requests production token | Workload federation policy | Issuer/subject/environment policy denies |
| T13 | Disallowed pod tries connecting to DB | Segmentation effectiveness | CNI/mesh/DB blocks accordingly |
| T14 | Another broad allow-all NetworkPolicy exists | Effective policy correctness | Test catches bypass |
| T15 | Old grant event arrives after new revoke | State reconciliation correctness | Permission is not resurrected |
| T16 | PDP fails during sensitive export | Fail-safe correctness | Fail closed per policy |
| T17 | Leaver user has pending export job | Async authorization coverage | Worker does not release unauthorized data |
| T18 | Retired workload/service account still has unexpired key | Credential revocation latency | Secondary path blocked within SLA |
| T19 | New policy rollout misses one PEP | Policy version consistency | Alert detects version drift |
| T20 | Bad clock/duplicate data fed to metric pipeline | Measurement data quality | Does not falsely report success; errors flagged |

### An End-to-End Mover Test Cycle

1. Create a test user with Support role and `customer.export` scoped to tenant A.
2. Verify pre-Mover: **allow matching scope, deny tenant B**.
3. Emit a Mover event with defined effective time; remove Support rights via workflow.
4. Retain an unexpired access token per test design to verify impact.
5. Call the export API at scheduled intervals, recording **last allow / first deny** and data outputs.
6. Reconcile IdP, SCIM, app grants, policy versions, sessions, tokens, and all relevant secondary paths.
7. Compute verified latency and observation uncertainty; attach `evidence_quality`.
8. If any path cannot be tested, report **unknown/unverified**—never claim end-to-end revocation succeeded.
9. File issues and re-measure after fixes.

Tests must use approved accounts and resources, never attempting unauthorized access against real production data.

## 22. Practical Scenario: Green Dashboard Yet Access Remains Open

### Context

An enterprise uses HRIS as JML source, IdP/SSO for sign-in, SCIM syncing CRM and Finance, an API Gateway as PEP, and workloads running under service accounts.

Monthly report:

- "SSO coverage: 100%".
- "MFA enrollment: 99%".
- "SCIM success: 98%".
- "Access review completion: 100%".
- "Zero Trust score: 96/100".

However, the following occurs:

| Timestamp | Event |
|---|---|
| 09:00 | HRIS confirms employee Binh transferred from Support to Finance |
| 09:01 | IdP removes Support group, adds Finance |
| 09:02 | CRM connector receives SCIM request, yet a local account keeps `customer.export` |
| 09:05 | Binh uses CRM token issued at 08:30, still exports tenant A |
| 09:10 | API Gateway records PDP Deny, yet `export-worker` pulls a job from queue and writes a file |
| 09:20 | File download link is generated under a shared service account credential |
| 10:00 | Old token expires, yet download link and local account remain untouched |
| 11:00 | Auditor discovers the dashboard has zero runtime data from `export-worker` |

### Tasks

1. Explain why the initial four metrics **do not prove** Zero Trust IAM protected customer data.
2. Propose at least **six metrics**, separating control plane, decision plane, and data plane.
3. With the timestamps in the table, can an exact **revocation latency** be reported? Why?
4. Point out **uncovered paths** in inventory and negative testing.
5. Design an alert with clear owner/SLO/conditions to catch this exact failure.
6. Propose a three-phase verifiable improvement plan.

### Reference Solution

**1. The four metrics measure only process/coverage.** SSO covers the login door; MFA enrollment does not ensure every session or action is checked; SCIM success ignores local grants/old tokens; access review completion does not prove decisions were executed. "96/100" lacks a data dictionary and ignores the `export-worker` bypass.

**2. Supplemental metrics:**

- **Control plane:** Mover desired–actual drift; SCIM application-closure completeness; local-account exception backlog.
- **Decision plane:** policy-version consistency; PDP decision evidence completeness; revoked-role decision deny rate on target actions.
- **Data plane:** `customer.export` negative-test pass rate; end-to-end revocation latency; export-job actor-authorization coverage; signed URL lifecycle coverage and count of artifacts released past revocation time.

**3. Cannot report a single exact latency.** Logs show requests still allowed at 09:05, `export-worker` generating files at 09:10, and the download link surviving at 10:00. There is zero evidence **every path** was blocked past this point. The event must stay **not fully verified / SLA breached** if past policy deadline. Never report 2-minute latency just because IdP removed the group at 09:01 or SCIM accepted the call at 09:02.

**4. Missed paths:** CRM local grant, unexpired JWT, worker ignoring PEP Deny, queue authorization, signed URLs, and shared service account. Link actor Binh to worker tasks while ensuring the worker principal holds only minimal technical rights.

**5. Alert:** When Mover revokes `customer.export`, generate the required resources/paths and risk-policy deadline; if any path still allows or remains unverified approaching/exceeding deadline, alert IAM Operations and Application Owner, escalating to Security if sensitive actions remain usable. Alerts must include event ID, effective time, affected paths, and evidence.

**6. Three improvement phases:**

- **Measure right:** complete inventory and event correlation; add runtime logs/probes for CRM, worker, storage; stop hiding unverified items.
- **Block right:** check permissions on enqueue and prior to worker side effects, revoke local grants and tokens/sessions, govern URLs, and separate service accounts.
- **Verify continuously:** regression tests T4/T6/T8/T17, dashboards for end-to-end latency, policy drift, false denies, and criticality-based SLO alerts.

### Extension Question

A SaaS application provides no API-level check for still-valid tokens/sessions. Distinguish **"target confirmed deprovision"** from **"old sessions can no longer be used,"** propose compensating controls (e.g., TTLs, proxies, connection blocking, or active procedures), and state how to report **observation limits** rather than promising zero remaining risk.

## 23. Phased Plan to Build a Measurement Program

You do not need a perfect data platform to start, yet you must pick **a few high-quality metrics with owners and evidence**.

### Phase A — Standardize Identities and Scope

- Build inventories of users, contractors, privileged principals, workloads, apps, and sensitive actions.
- Record owners and risk classifications.
- Establish a data dictionary for JML effective time, entitlements, policy versions, and enforcement outcomes.
- Define required path sets for each Leaver/Mover type.
- Pick a few critical applications to pilot.

**Definition of done:** you can count even resources **not yet integrated and not yet observed**.

### Phase B — Correlate Events and Measure from the Data Plane

- Connect HRIS/JML, IdP/SSO, SCIM, IAM roles, PEP/PDP, and API audits.
- Build correlation across subject, event, action/resource, and policy version.
- Add negative probes per resource/access path.
- Separate observed deny, provisioned, inferred, and unverified.
- Publish median/p95/p99 latencies **with N**, backlogs, and incomplete events.

**Definition of done:** you can explain how a Leaver was blocked, on which systems, and with which timestamped evidence.

### Phase C — Use Metrics to Drive Improvement

- Set criticality-based SLOs and on-call owners.
- Shrink standing grants, shifting high privileges to JIT where suitable.
- Reduce decision/policy drift; close worker and data-layer bypasses.
- Improve runtime posture and event-to-enforcement latency.
- Test SCIM failures, stale tokens, device/workload risk, and policy outages.
- Measure false denies, remediation UX, and system performance.

**Definition of done:** not only spotting weak points, but proving **before/after changes** reduced residual access, attack surface, and false blocks using an unchanged measurement method.

## 24. Checklist and References

### Metric Design Checklist

- [ ] Every metric has description, owner, risk tier, numerator/denominator, unit, and time window.
- [ ] Unintegrated resources/apps/identities appear in coverage or visible exceptions.
- [ ] JML uses accurate effective timestamps, separating ingestion, provisioning, enforcement, and verification.
- [ ] Cases lacking sufficient evidence are flagged **unverified**, never counted as successes.
- [ ] Percentiles are published alongside sample size and calculation method.
- [ ] Effective permissions include inherited roles, direct grants, and target-app permissions.
- [ ] Track tokens, local sessions, API keys, service accounts, workloads, and secondary paths.
- [ ] Verify explicitly is measured by object/action/tenant authorization, not MFA alone.
- [ ] Least privilege tracks standing elevated rights, JIT, scope, and actual permission expiry.
- [ ] Assume breach tracks negative tests, reachability, and containment latency.
- [ ] PEP/PDP tracks decisions and **enforcement outcomes**, including obligations, bypasses, and cache/version drift.
- [ ] SCIM success rate is distinguished from application closure and data-plane revocation.
- [ ] Device/workload posture tracks source, timestamp, freshness, and change reactions.
- [ ] Dashboards include owner/SLO-bound alerts, never obscured by composite scores.
- [ ] Data pipelines handle duplicates, out-of-order events, clock skew, schema changes, and missingness.
- [ ] Audits never store passwords, tokens, private keys, or unneeded personal data.
- [ ] Periodic tests and failure drills **calibrate metric reliability**.
- [ ] Every metric ties to improvement actions and post-fix re-evaluation evidence.

### Glossary

| Term | Meaning |
|---|---|
| **Control plane** | Where identity status, entitlements, policy versions, and provisioning change |
| **Data plane** | Where live requests are allowed or denied on resources |
| **PEP / PDP** | Policy enforcement point / policy decision component |
| **Verified enforcement** | Evidence proving access points actually enforce allow/deny and obligations |
| **Effective permission** | Net permissions after accounting for inheritance, direct grants, policies, and conditions |
| **JML latency** | Time from Joiner/Mover/Leaver until desired access state is confirmed |
| **Revocation latency** | Time until rights requiring revocation become genuinely unusable across defined scope |
| **Residual access** | Rights/sessions/tokens/keys remaining usable despite ended need or authorization |
| **SLO / SLA** | Service level objective / service level agreement or commitment |
| **p50 / p95 / p99** | Percentiles of a latency or quantity distribution; declare method and sample size |
| **Drift** | Divergence between desired rights/policies and actual state |
| **Unknown / unverified** | Insufficient evidence to conclude success or failure |
| **Negative test** | Test issuing a forbidden request to prove the system actually denies |
| **Blast radius** | Potential impact scope if an identity/credential is compromised |
| **Right-censored** | Event whose completion time has not yet been observed within the tracking window |
| **Data dictionary** | Standardized definitions for fields, units, formulas, sources, and accountability |

### References for Deeper Study

- **NIST SP 800-207 — Zero Trust Architecture:** foundation for policy-based verification, limiting implicit trust, PEP/PDP, and monitoring access decisions.
- **NIST SP 800-53 — Security and Privacy Controls:** reference AC, IA, AU, CM, IR control families and review/audit activities.
- **NIST SP 800-63 — Digital Identity Guidelines:** identity proofing, authentication, session, and assurance concepts.
- **RFC 7643 / RFC 7644 — SCIM:** user/group sync model and protocol; distinguish provisioning from request-time authorization.
- **OpenID Connect and OAuth 2.0:** identities, access tokens, resource servers, audiences/scopes, and token limitations.
- **OWASP API Security Top 10:** object-level/function-level flaws and end-to-end testing.
- **Audit/observability documentation for your IdP, cloud IAM, policy engine, service mesh, and API platforms:** identify event sources, token revocation capabilities, and real outcome semantics.

**Key takeaway:** Measuring Zero Trust IAM becomes meaningful when shifting from reporting **"we provisioned, synced, or declared policies"** to proving **"the right identity performs only the right action on the right resource, and when permissions/context change, unauthorized access is blocked within a defined deadline."** The measurement system must state observed scope, latencies, exceptions, real effectiveness, and what cannot yet be proven—forming the foundation for reducing residual access across the entire Joiner–Mover–Leaver lifecycle.
