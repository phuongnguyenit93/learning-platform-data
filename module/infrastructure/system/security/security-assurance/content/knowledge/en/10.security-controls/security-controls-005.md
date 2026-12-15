# Compensating Controls – Designing, Verifying, and Governing Compensating Control Measures

## Learning Objectives

After this lesson, you will be able to:

- Explain a **compensating control** in the context of security assurance and distinguish it from standard security controls, defense in depth, policy exceptions, and risk acceptance.
- Recognize when a primary control **cannot yet be implemented or fails to meet requirements**, the conditions necessary to consider a compensating control, and cases where a proposed measure cannot be deemed sufficient.
- Translate security requirements into **control objectives, risk scenarios, impact scope, effectiveness criteria, and observable tests**.
- Evaluate a compensating solution based on attack-path alignment, bypassability, coverage, independence, and impact on likelihood/impact.
- Build the evidence chain **risk → requirement → primary control gap → compensating control → test → evidence → residual risk → decision** tied to version and environment.
- Design approval, monitoring, expiration, and transition programs moving from temporary controls to long-term remediation across development and operations.

## 1. What Is a Compensating Control?

In the **Security control** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a **compensating control** is a measure selected to **reduce risk caused by an expected requirement/control that cannot yet be satisfied in the standard way**, using an alternative mechanism capable of contributing toward the same security objective within a **defined scope and conditions**.

Example: a legacy admin application does not support modern multi-factor authentication (MFA). The organization cannot upgrade it immediately due to business-system dependencies. Instead of exposing the interface directly, the organization can route all administrative access through an **identity-aware access gateway** enforcing MFA, restricting devices/users, blocking direct paths, and logging privileged activity. This is a **candidate** compensating control; whether it is sufficiently effective depends on eliminating bypass paths, securing identity at the application, and real testing.

Key point: **"we cannot do control A, so we turned on control B" is not enough to call B an effective compensating control.** You must prove B addresses the exact portion of risk left by A.

### Three Foundational Questions

1. **What must the primary control achieve?** For example, preventing unauthorized access to the admin interface by requiring MFA.
2. **Why is the primary control unmet?** The application lacks protocol support, vendor constraints, outage risk, or dependencies needing remediation time.
3. **To what extent does the compensating measure help meet the objective?** Who can access, through which paths, are there bypass routes, expiration timing, evidence, and residual risk.

**"Equivalence" cannot be assumed.** A specific standard, contract, or regulation may impose its own conditions on using alternative/compensating controls, approval authority, and compliance thresholds. This lesson presents general security assurance methodology; it does not assume any specific solution is accepted by external auditors or regulators.

## 2. Distinguishing Compensating Controls from Adjacent Concepts

| Concept | Meaning | Example | Distinguishing Point |
| --- | --- | --- | --- |
| **Primary / prescribed control** | Expected or designated mechanism to satisfy a requirement | Admin application requires MFA | Baseline for identifying gaps |
| **Compensating control** | Alternative mechanism compensating for a primary control gap and reducing risk toward the same objective | MFA at gateway with direct paths blocked | Must prove coverage and effectiveness |
| **Alternative control** | A different design implementing a requirement; does not necessarily involve a failed primary control | Two approved libraries for the same requirement | "Different way of doing it" is not necessarily compensating for a gap |
| **Defense in depth** | Additional protective layers when the primary control still exists | MFA + in-app authorization + network segmentation | Increases defense, does not inherently stem from an exception |
| **Detective control** | Recognizes and alerts on anomalous activity | Alerts on anomalous data exports | Can supplement, but does not necessarily prevent impact |
| **Corrective / recovery control** | Mitigates or restores after an event | Revoking tokens, restoring from backup | Acts differently from a preventive control |
| **Risk acceptance** | Authorized decision to continue bearing residual risk | Temporary acceptance with expiry and conditions | Not a technical control and does not prove a control passes |
| **Exception / deviation** | Record permitting non-compliance with a specific condition within approved scope | Extending deadline to fix app MFA | Does not automatically remove verification requirements |

A **detective** measure is not automatically equivalent to a **preventive** measure. For instance, alerting after an entire database has been exported helps investigation, but does not guarantee the objective "prevent unauthorized access before data leaves the system." To count it as part of a compensating solution, real impact reduction must be proven, combined with other controls if needed, and residual risk determined.

### Illustrating Two Commonly Confused Cases

**Case A:** the system already has MFA in the app; the enterprise adds a VPN restricting admin access. The VPN is a **defense in depth** layer. As long as MFA still operates, there is no need to call the VPN a compensating control for MFA.

**Case B:** the system cannot apply MFA directly; admin access is forced through an MFA-authenticating gateway, other entry points are blocked, and admin accounts are reliably mapped. Here, the gateway can be **evaluated as a compensating control**, provided it is proven un-bypassable and meets applicable requirements.

## 3. Start from Risk Scenarios and Control Objectives, Not Tools

In security assurance, the focus is **provable security objectives**. Choosing a WAF, gateway, EDR, network policy, or monitoring only has meaning when addressing a real harm path.

A good risk scenario states:

- **Asset:** financial data, secrets, privileged accounts, operational capability.
- **Threat:** external internet actor, compromised valid account, abused workload, erroneous change.
- **Weakness/gap:** missing MFA, unpatchable dependency, unsupported encryption, missing permission check on one path.
- **Attack path:** steps and trust boundaries leading to impact.
- **Impact and likelihood:** per approved assessment methodology, with assumptions and timeframe.
- **Scope:** environment, version, endpoints, identities, network zones, data, and validity period.
- **Control objective:** behavior to block or restrict, with test criteria.
- **Evidence gaps:** what has not yet been observed or tested.

Example:

> **RISK-COMP-01:** someone holding a legacy admin app password can access the admin UI from outside approved zones because the app lacks MFA, risking configuration tampering and sensitive report extraction.

Stating `"the app currently lacks MFA"` describes the **gap**. Stating `"all admin privileges must pass through strong authentication and cannot be bypassed"` describes the **control objective**. Stating `"the gateway is enabled"` is merely deploying a component, not proving the objective is achieved.

### Evidence Chain

~~~mermaid
flowchart LR
    R["Risk scenario and assets"] --> Q["Security requirements, control objectives"]
    Q --> G["Primary control unmet + rationale"]
    G --> C["Compensating control design + limits"]
    C --> T["Test exact attack paths"]
    T --> E["Evidence on effectiveness and deployment state"]
    E --> A["Assess residual risk, authorized approval"]
    A --> M["Monitor, review, replace, or retire control"]
    M --> R
~~~

### Baseline Record to Collect

| Item | Question to Answer |
| --- | --- |
| Requirement ID | Which requirement is unmet? Are specific implementation mechanisms mandated? |
| Primary control ID | What event was the primary control designed to stop/reduce? |
| Gap description | Where is it missing, broken, incompatible, or partially implemented? |
| Reason/constraint | Why can it not be fixed immediately? Is a primary remediation scheduled? |
| Risk IDs | Which assets and attack paths are affected? |
| Assessed scope | Specific environment, service, version, users/roles, endpoints, data stores |
| Decision owner | Who decides acceptable risk levels and expiration dates? |
| Assurance criteria | What evidence suffices to conclude the compensating measure is effective? |

## 4. Criteria for Consideration vs. Rejection

A compensating control merits consideration when:

1. There is a verified **real gap** between the requirement and the primary control.
2. There is a **valid constraint** making primary control deployment unfeasible within needed timelines, documented and reviewed.
3. One or more other controls **substantially reduce the same risk**, through an explainable mechanism.
4. Methods exist for **continuous testing, monitoring, and verification**, not just design docs.
5. There are an owner, approver, expiration date, exit criteria, and a remediation plan for the primary gap.
6. No external requirement prohibits or restricts that approach, or the organization has completed the corresponding assessment/authorization.

**Signs requiring rejection or escalation:**

- The measure only creates a **sense of security** without blocking/reducing the scenario—such as enabling a WAF lacking rules for authorization logic flaws.
- **Direct access** to the application is possible bypassing the gateway, proxy, or intermediary API presented as the solution.
- Controls sit on the **same component or same credential** where a single compromise defeats both defense layers; common-cause failure unexamined.
- Only monitoring alerts with **no on-call responder / response capability**, or response latency far exceeding time-to-impact.
- No effectiveness evidence in **production**, relying instead on dev/staging tests.
- Requirement mandates a **specific mechanism** that compensating controls are not allowed to replace; must comply or obtain valid decision first.
- Residual risk exceeds tolerance, nobody holds authority/accountability, or the exception has expired.

Do not use compensating controls as another name for **"we don't have time to fix the bug."**

## 5. Designing Based on Attack Paths and Coverage

### 5.1. Mapping Compensated Paths

Example: legacy admin application `legacy-admin` has a web portal for operations staff. Initial diagram:

~~~mermaid
flowchart LR
    U["Operator"] --> IDP["IdP + MFA"]
    IDP --> G["Identity-aware gateway"]
    G --> APP["Legacy admin app"]
    APP --> DB[("Critical data and config")]
    DIRECT["Internet / other networks"] -. "Bypass possible?" .-> APP
    BOT["Jobs / internal API / break-glass"] -. "Side path?" .-> APP
~~~

If the diagram only shows `Operator → IdP → gateway → app` without inspecting `DIRECT` and `BOT`, concluding "all admin actions go through MFA" is unfounded.

### 5.2. Five Questions to Evaluate Effectiveness

| Criterion | Question | Evidence to Seek |
| --- | --- | --- |
| **Alignment** | Does the compensating measure address the **same control objective** or a different issue? | Requirement–risk–behavior mapping |
| **Coverage** | Does it cover all users, protocols, endpoints, network sources, service accounts, and related flows? | Inventory, route/IAM snapshots, negative tests |
| **Enforcement** | Does it actually block prohibited actions or only log? Fail open or fail closed? | Behavior tests for valid, unauthorized, and dependency-failure states |
| **Independence** | Can a single credential/config/flaw defeat both primary and compensating controls? | Trust boundaries, topology, permission and admin reviews |
| **Durability** | Are drift, changes, and expirations monitored? | Alerts, review schedules, deployment/config evidence |

**Not every control needs the exact mechanism of the primary control**, yet it must be evaluated whether the control combination meets the objective within required scope or only partially reduces risk.

### 5.3. Preventive, Detective, Responsive, and Recovery Controls

A compensating design can combine multiple layers:

- **Preventive:** identity-aware proxy, restricted IAM, blocking network paths, rate limits, tenant isolation.
- **Detective:** failed login logs, anomalous access alerts, integrity monitoring, drift detection.
- **Responsive:** lock credentials, block routes, isolate workloads, handle assigned incidents.
- **Recovery:** restore data and configs from verified copies, controlled rollbacks.

A system can combine layers to reduce risk when the primary control cannot be deployed. Even so, specify **at which step each layer contributes** along the attack path and its limits. One cannot arbitrarily add "10% from WAF + 20% from monitoring + 50% from network" into 80% effectiveness without a credible model and data.

## 6. Process for Selecting and Approving Compensating Controls

A practical workflow:

### Step 1 — Confirm the Gap and Primary Control

Identify the requirement document, control ID, target scope, failure evidence, and divergence from expected design. For example, `REQ-MFA-01` requires privileged access to undergo MFA, whereas `legacy-admin` checks only username/password.

### Step 2 — Analyze Risk Without Compensating Measures

Identify actors, entry points, account types, data, exploitation conditions, likelihood/impact, and still-operating controls. This risk level is the baseline for assessing the measure's effect. Never default to labeling everything Critical or Low without basis.

### Step 3 — Propose Designs and Compare Options

Multiple options may exist: upgrade the app, replace the platform, close public paths, route tasks via a strong-auth gateway, restrict permissions, add manual approval steps, or replace sensitive functions with less-exposed workflows.

Consider **direct remediation too**. A compensating measure is not automatically the optimal long-term option; weigh maintenance cost, new dependencies, bypass risk, and consequences if secondary controls fail.

### Step 4 — Establish Success Criteria Before Deployment

Examples:
- All interactive users with admin privileges must pass through approved IdP and MFA.
- No other network/protocol/host path allows admin access bypassing the gateway.
- Service accounts and break-glass access have separate controlled, reviewed, and evidenced flows.
- IdP/gateway failure does not open a direct admin login path violating policy.
- Accesses, denials, policy changes, and log health must be monitored.

### Step 5 — Deploy Under Change Management

Record configurations and versions; restrict admin access over the new control; protect secrets, TLS, logs, and design failover. Production-affecting changes require policy-aligned approvals/escalations.

### Step 6 — Independent Assessment Proportional to Risk

Test using real actors, network zones, and paths, verifying prohibited requests are actually denied. Reviewers may require independent testing for material risks, especially if the same team designed and implemented it.

### Step 7 — Conclude Residual Risk and Decide

Document residual risk level, scoring reduction rationale, gaps, validity window, and authorized approver. Acceptance decisions differ from control status; **marking `EXCEPTION_APPROVED` does not turn `PRIMARY_CONTROL_FAIL` into `PASS`**.

### Step 8 — Monitor and Close the Loop

Monitor drift, periodically retest, prioritize root-cause remediation, and define when the compensating control should be replaced, removed, or promoted to a standard control.

## 7. Case Study 1: Legacy Admin Application Without MFA

### Context and Requirements

An enterprise runs a legacy Java admin application lacking native OIDC/SAML or MFA support. Its interface permits altering payment settings and exporting user info. Upgrading requires architectural changes that cannot finish in this release.

**Primary control gap:** `CTRL-MFA-PRIMARY` fails to meet MFA requirements on the admin interface.

**Proposed compensating design:** deploy an access gateway enforcing IdP MFA for interactive access; isolate the app in a private network permitting only the gateway as an entry point; use trusted identity mapping between gateway and app; restrict break-glass; log audits and alerts.

### Boundaries Requiring Verification

| Interaction Path | Risk | Test / Evidence |
| --- | --- | --- |
| Operator via gateway | MFA not applied or skipped due to old sessions | Test MFA on representative accounts, session expiry, policy config |
| Direct access to app IP/port | Complete gateway bypass | Probe access from approved network zones, firewall/ingress snapshots |
| Secondary admin API or management port | API bypass or unseen privilege escalation | Inventory routes/listeners, test permissions on each interface |
| User-identifying headers | Client spoofs headers or gateway fails to sign/strip | Verify client headers are untrusted; authn/authz mapping, rejection tests |
| Break-glass / service accounts | Long-lived non-MFA entry points unreviewed | Policy, owner, expiry, logging, and scoped permission tests |
| IdP/gateway outage | Automatic fallback to direct app login | Safe fault/failure tests, runbooks, and simulation results |
| Broken log pipeline | Abuse of special privileges goes undetected | Synthetic events, collector ID, alert delivery, and escalation |

### Conditions on the Claim

A claim can be stated as:

> **CLAIM-COMP-01:** For production `legacy-admin` version `X`, all interactive administrative sessions across inventoried access paths must pass through the MFA-enforcing access gateway per policy; no unauthorized direct path reaches the application, and emergency break-glass privileges are controlled separately.

The claim **does not state** that the app "supports native MFA." It concludes only regarding **the protective objective and enforcement scope**, with all exceptions explicitly stated. If a service account can invoke the same admin operations directly or an old route remains public, the claim must be narrowed or marked failed—not masked by saying "gateway is enabled."

### Layered Conclusions Needed

- **Design:** gateway and network segmentation intend to cover all interactive paths.
- **Implementation:** gateway config, IdP MFA, ingress, and identity mapping are deployed.
- **Effectiveness:** valid/unauthorized access, bypass, failover, and audit events tested on the live system.
- **Residual risk:** remaining risks around gateway misconfig, break-glass rights, other admin APIs, IdP outages, or session hijacking.
- **Decision:** authorized approval for a limited term, accompanied by a modernization or app replacement plan.

## 8. Case Study 2: API Lacking Application-Layer Rate Limiting

**Context:** a Java/Spring Boot service accepts requests to generate report files. Due to architectural constraints, adding distributed application-layer rate limiting cannot finish before release. The endpoint could be abused to spike CPU cost, fill queues, and disrupt service.

**Objective:** limit an actor's ability to generate workload exceeding defined quotas and detect when limits are breached.

**Candidate compensating control:** API gateway enforces quotas by authenticated identity and action; control direct ingress to prevent bypassing; add worker concurrency limits, queue capacity caps, deadlines, and monitoring. This is a **control combination**, not a single IP rule.

### Why IP-Only Rate Limiting Is Usually Insufficient

- Legitimate users may share NAT/IPs; causes misattribution and hurts availability.
- A single actor can rotate across many IPs, tokens, or tenants.
- Internal services/workers may call the API on paths bypassing the gateway.
- Gateway quotas may not cap **per-request cost** if input jobs are unusually complex.
- If the gateway trusts an unverified client-supplied `X-User-Id` header, attackers can swap identities to evade quotas.

Therefore, requirements must specify **quotas applied on trusted identity sources across all entry points**; never implicitly trust headers or logs.

### Compensating Control Specification Sample

The data below is an **illustrative control specification**, not copy-pasteable vendor gateway syntax:

~~~yaml
compensating_control_id: COMP-RATE-001
primary_gap: "Application does not implement distributed rate limiting"
objective: "Limit report export workload by authenticated actor and tenant"
scope:
  service: report-service
  environment: production
  actions: ["POST /api/reports/export"]
enforcement:
  location: "authenticated-api-gateway"
  identity_source: "validated-token-subject-and-tenant-claims"
  bypass_policy: "direct ingress to service denied"
  example_quota: "10 export requests per actor per minute"
  additional_limits:
    - "max worker concurrency by tenant"
    - "max job size and execution deadline"
verification:
  - "valid actor below quota succeeds"
  - "same actor exceeding quota is rejected"
  - "spoofed user header cannot change quota subject"
  - "direct access outside gateway is denied"
  - "unauthorized tenant cannot create export"
  - "gateway failure does not silently open direct ingress"
  - "alert on excessive rejection and worker pressure"
limitations:
  - "several authenticated accounts may still act together"
  - "quota alone does not prove resource-level authorization"
owner: "<SERVICE_AND_PLATFORM_OWNER>"
reviewer: "<SECURITY_ASSESSOR>"
expiration: "<REVIEW_OR_MIGRATION_DATE>"
~~~

The figure `10 requests/minute` is a pedagogical placeholder; real systems need load testing with representative data, concurrency, valid users, and incident tolerance. API gateway rate limits **do not replace object-level authorization checks** or protect against resource exhaustion on uncovered internal paths.

### Priority Integration Test Suite

| Test ID | Action | Expected Result |
| --- | --- | --- |
| COMP-RATE-T01 | Valid actor sends below quota | Request processes per business logic |
| COMP-RATE-T02 | Same actor exceeds quota within defined window | Appropriate rejection policy triggers; no jobs created past limit |
| COMP-RATE-T03 | Modify client-supplied `X-User-Id` | Does not alter identity used for quota |
| COMP-RATE-T04 | Call service directly bypassing gateway | Access blocked per network/identity policy |
| COMP-RATE-T05 | Use expired/invalid token | Not granted valid-actor quota; request denied |
| COMP-RATE-T06 | Tenant A creates job for tenant B's data | Application authorization denies |
| COMP-RATE-T07 | Concurrent requests hit gateway/workers | Quota/concurrency enforced consistently within design tolerance |
| COMP-RATE-T08 | Gateway or quota store fails | Fail-safe behavior per requirements; never silently opens unthrottled access |
| COMP-RATE-T09 | Quota-exceeded test event | Logged and alerted to monitored target with owner |
| COMP-RATE-T10 | New image deployed or route changed | Control still covers exact endpoints and identity sources |

For test results to count as **evidence**, record URL/host, actor, sanitized test token, timestamp, build/config version, execution location, and actual observed results.

## 9. When a Vulnerability Cannot Be Patched or Dependency Replaced Immediately

A common situation is **having no immediately compatible patch** for a library or operating system. Mitigation measures to evaluate include:

- Restricting paths reaching the vulnerable component; removing unnecessary features.
- Limiting identities and permissions the component can use; isolating network or workload.
- Enabling rules blocking **specific exploit patterns** at the gateway/WAF if evidence confirms the attack path traverses it.
- Restricting outbound connections, data permissions, and write/code-execution capabilities per app conditions.
- Adding telemetry, alerts, and matching response playbooks.
- Monitoring advisories and planning upgrades, replacements, or feature disablement.

**Prerequisite:** understand the **actual exploitation path**. If the flaw sits in an internal message consumer, enabling a WAF on a public API may be irrelevant. If an attacker holds valid credentials, blocking an HTTP payload pattern does not stop privilege abuse. Never claim "WAF protects against the entire CVE" simply because a rule was enabled.

In risk records, separate:

| Status | Meaning |
| --- | --- |
| **Unpatched vulnerability** | Flaw still exists in code/dependency/version |
| **Mitigation active** | Limiting measures are deployed within defined scope |
| **Mitigation effectiveness verified** | Test evidence shows the corresponding exploit path is blocked/reduced |
| **Risk accepted / exception approved** | Authorized party agrees to bear residual risk under specific conditions |
| **Patched/replaced and retested** | Original component fixed or replaced; test results and deployment reconciled |

Do not change a vulnerability's status to **FIXED** merely because a network rule was activated. It is **MITIGATED** within the proven scope, unless organizational closure criteria define otherwise with appropriate approval.

## 10. When a Compensating Control Is Not Equivalent to the Primary Control

### 10.1. Encryption and Tokenization

Suppose a requirement mandates protecting a sensitive data field at rest. A legacy system does not support field-level encryption. A team proposes **disk encryption + network segmentation + access logging**. These measures reduce risk in certain scenarios (e.g., lost storage media or unauthorized network access), but **do not automatically replace field-level protection against users holding database-read or OS-admin privileges**.

If the goal is protecting values even against certain administrative roles, evaluate solutions like **pre-write tokenization**, isolated sensitive-processing services, independent key management, and scoped decryption rights. Even tokenization requires checking **mapping stores, detokenization permissions, data in logs/backups, and query flows**.

An accurate conclusion may be: "the solution partially reduced exposure, yet **does not meet the required objective**." Record residual risk and decide under authority rather than marking PASS due to stacking tools.

### 10.2. Backups and Availability

An application lacking high availability is proposed to be "compensated" with daily backups. Backups are useful for data recovery and can help meet **RPO** within scope, yet do not automatically guarantee a **short RTO** during service outages. If the requirement is restoring functionality in minutes, evaluate failover, redundancy, and timed drills. Never equate "having backups" with "service remains available."

### 10.3. Logging and Non-Repudiation

A system lacking business-valid confirmation/signatures cannot implicitly "compensate" by logging more. Logs require integrity, provenance, identity, time synchronization, and modification-access protection; a privileged user can alter or delete logs if controls are weak. Depending on non-repudiation goals, strong authentication, digital signatures, approval evidence, or trusted third parties may be required; logging alone may fall short.

**Practical takeaway:** verify the **security property** demanded by the requirement, rather than counting added measures.

## 11. Assessing Residual Risk: No Gut-Feel Score Reductions

If the organization uses a `Likelihood × Impact` matrix, assessors can compare before and after applying a compensating control **under the exact same methodology and scope**.

Suppose the admin-lacking-MFA scenario is scored on an illustrative internal scale:

| State | Likelihood (1–5) | Impact (1–5) | Score | Meaning |
| --- | ---: | ---: | ---: | --- |
| Primary control gap unaddressed | 4 | 5 | **20** | Assumed initial level; access can be abused |
| Gateway configured, bypasses unverified | 4 | 5 | **20** | Insufficient evidence-based grounds to lower score |
| Gateway/IdP/MFA and bypass paths tested with evidence | 2 | 5 | **10** | Illustrative residual when reviewer accepts rationale |
| Post-app upgrade with native MFA and retest | Reassess | Reassess | Not inferred | New outcome depends on design/reality |

Numbers are **pedagogical only**, not a real product evaluation. Likelihood may drop when unauthorized access paths are restricted; impact stays high if one successful breach still causes severe harm.

**1–5 scales are ordinal**; never infer that a score of 10 is "twice as safe" as 20. If coverage evidence is missing, conclusion confidence must reflect it—potentially recorded as **INCONCLUSIVE** rather than assuming the control passes.

### Logic Sanity Check

A quality residual-risk record must answer:

1. Which harm path was blocked or which consequence level was reduced?
2. Why does that change relate directly to likelihood/impact?
3. Where did technical evidence come from, when, and in which environment?
4. Can the control be bypassed, disabled, or degraded upon configuration changes?
5. Is remaining risk within approved **risk appetite/tolerance**?
6. Who has authority to accept it, for how long, and under what conditions?

## 12. Security Assurance Evidence for Compensating Controls

Security assurance cannot rest on statements like "the gateway is enabled" or "Ops confirmed the rule exists." An **assurance case** is needed linking claims to evidence.

### Illustrative Traceability Chain

~~~text
RISK-COMP-01
  -> OBJ-AUTHN-01: Reduce unauthorized admin access
  -> REQ-MFA-01: Interactive privileged access must use MFA
  -> PRIMARY-CTRL-MFA: App native MFA cannot yet be deployed
  -> GAP-COMP-01: Legacy app supports passwords only
  -> COMP-CTRL-01: Access gateway + IdP MFA + direct paths blocked
  -> COMP-TEST-01: Allowed/denied/bypass/failure/break-glass tests
  -> COMP-EV-01: Config + test + deployment + runtime verification
  -> COMP-FIND-01: If bypass routes or claim mismatches are discovered
  -> COMP-RISK-REVIEW-01: Residual risk, decision, and review deadline
~~~

### Three Levels of Evidence

| Level | Examples | What It Does Not Yet Prove |
| --- | --- | --- |
| **Design evidence** | Gateway architecture, threat model, risk assessment, security requirements | Does not prove the control is deployed or currently operating |
| **Implementation evidence** | IaC, access policies, source/reviews, CI tests, release artifacts | Does not prove production runs the exact state with no alternate routes |
| **Operational effectiveness evidence** | Effective configs, negative access tests, client-to-alert test events, drift monitoring | Does not automatically prove all future states or out-of-scope actors are tested |

A blocked test from the corporate network does not prove paths from other zones are blocked. An MFA test with a regular account does not prove break-glass or service accounts behave properly. **Claim scope must never exceed evidence scope**.

### Compensating Control Record Template

Values inside `<...>` are placeholders, not real evidence or executed approvals:

~~~yaml
compensating_control_id: COMP-CTRL-01
title: "MFA gateway for legacy admin application"
system: legacy-admin
environment: production
standard_requirement_id: REQ-MFA-01
primary_control_id: PRIMARY-CTRL-MFA
gap_id: GAP-COMP-01
gap_reason: "Native MFA not available in supported legacy release"
risk_ids:
  - RISK-COMP-01
objective: "Block unauthorized interactive privileged access"
scope:
  protocols: ["HTTPS"]
  roles: ["interactive-administrators"]
  interfaces: ["admin-web", "admin-api-under-review"]
  network_zones: ["<ASSESSED_ZONES>"]
design:
  enforcement:
    - "IdP MFA at mandatory access gateway"
    - "Direct ingress denied"
    - "Trusted identity mapping and authorization"
  detective:
    - "Privileged session/access event pipeline"
  recovery:
    - "Documented emergency-access and isolation procedure"
limitations:
  - "<UNTESTED_BYPASS_PATHS>"
  - "<BREAK_GLASS_SCOPE>"
evidence_refs:
  design: ["<THREAT_MODEL_AND_ARCHITECTURE>"]
  configuration: ["<EFFECTIVE_GATEWAY_IDP_AND_NETWORK_POLICIES>"]
  tests: ["<POSITIVE_NEGATIVE_BYPASS_AND_FAILURE_TESTS>"]
  runtime: ["<DEPLOYMENT_AND_AUDIT_LOG_CHECK>"]
assessment:
  result: "<PASS_FAIL_INCONCLUSIVE>"
  reviewer: "<AUTHORIZED_REVIEWER>"
  reviewed_at: "<ISO_8601_UTC>"
residual_risk:
  likelihood: "<REVIEWED_LEVEL>"
  impact: "<REVIEWED_LEVEL>"
  rationale: "<EVIDENCE_BASED_REASONING>"
decision:
  status: "<PROPOSED_APPROVED_REJECTED_EXPIRED>"
  approving_authority: "<RISK_OWNER_OR_GOVERNANCE_AUTHORITY>"
  decision_ref: "<APPROVAL_RECORD>"
  valid_until: "<EXPIRATION_DATE>"
  primary_remediation_plan: "<LEGACY_MODERNIZATION_WORK_ITEM>"
  next_review_trigger: "<CHANGE_INCIDENT_DRIFT_OR_DATE>"
~~~

Keep **assessment.result** separate from **decision.status**. A measure may be approved for temporary operation while recent testing reports FAIL: never leave reporting as PASS; handle the finding and revisit the decision.

### Evidence Quality

Every artifact should carry an ID, source, timestamp, collector, test actor, code/config version, environment, expected/observed results, sensitive-data handling status, access-controlled storage location, limitations, and reviewer. For controls impacting production, reconcile against **artifact digest / deployment ID and runtime configuration** before concluding.

## 13. Testing Compensating Measures Across Bypass Paths and Failure Scenarios

Testing must prove **permitted conditions work**, **prohibited conditions are blocked**, and mechanisms remain reliable when dependencies fail.

| Test Group | Question | Examples |
| --- | --- | --- |
| **Positive path** | Do legitimate users/services continue operating? | Operator passes IdP MFA and accesses assigned functions |
| **Negative authorization** | Are invalid or under-privileged actors blocked? | Regular user cannot enter admin even after passing gateway |
| **Bypass** | Can any path route around the control? | Direct IP, secondary port, legacy URL, internal job, old DNS |
| **Identity integrity** | Can identity data be forged via headers/tokens? | Client-supplied headers are rejected by gateway/app |
| **Failure modes** | What happens if gateway, IdP, config store, or network drops? | Does not silently open non-MFA admin access |
| **Change/regression** | Do new deploys or ingress/IAM changes break the control? | CI + runtime checks post-change |
| **Detect-and-respond** | Do events arrive at the right place with responders? | Synthetic alerts to on-call, handling drills |
| **Resilience** | Does the compensating control introduce disruption or new SPOFs? | Failover tests, load tests, legitimate user impact |
| **Ownership/expiry** | What happens when exceptions expire, owners change, or vendors upgrade? | Review triggers and findings upon expiration |

**Conduct controlled tests** across authorized network zones/actors using test data without disrupting service. A test suite containing only the "happy path" is insufficient to evaluate a compensating mechanism.

### Java 17 Example: Approval Lifecycle Check

In a security assurance management system, simple code can detect when a **compensating control requires reassessment**. The snippet does not determine whether the control is effective and does not auto-approve exceptions:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class CompensatingControlReview {
    public enum ReviewState {
        CURRENT,
        REVIEW_REQUIRED,
        EXPIRED
    }

    public record Approval(
            String controlId,
            Instant validUntil,
            Instant lastVerifiedAt,
            boolean materialChangeSinceVerification) {}

    public static ReviewState review(Approval approval, Clock clock) {
        Objects.requireNonNull(approval, "approval");
        Objects.requireNonNull(clock, "clock");

        Instant now = clock.instant();
        // Missing metadata or lacks verification evidence.
        if (approval.validUntil() == null ||
                approval.lastVerifiedAt() == null) {
            return ReviewState.REVIEW_REQUIRED;
        }
        // Time boundary: expires immediately at validUntil.
        if (!now.isBefore(approval.validUntil())) {
            return ReviewState.EXPIRED;
        }
        if (approval.materialChangeSinceVerification()) {
            return ReviewState.REVIEW_REQUIRED;
        }
        return ReviewState.CURRENT;
    }
}
~~~

Illustrative JUnit 5 unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CompensatingControlReviewTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"),
            ZoneOffset.UTC);

    @Test
    void expiredAtBoundary() {
        var approval = new CompensatingControlReview.Approval(
                "COMP-CTRL-01",
                Instant.parse("2026-11-28T00:00:00Z"),
                Instant.parse("2026-11-20T00:00:00Z"), false);
        assertEquals(
                CompensatingControlReview.ReviewState.EXPIRED,
                CompensatingControlReview.review(approval, clock));
    }

    @Test
    void changeRequiresReassessment() {
        var approval = new CompensatingControlReview.Approval(
                "COMP-CTRL-01",
                Instant.parse("2026-12-01T00:00:00Z"),
                Instant.parse("2026-11-27T00:00:00Z"), true);
        assertEquals(
                CompensatingControlReview.ReviewState.REVIEW_REQUIRED,
                CompensatingControlReview.review(approval, clock));
    }

    @Test
    void noVerificationRequiresReview() {
        var approval = new CompensatingControlReview.Approval(
                "COMP-CTRL-01",
                Instant.parse("2026-12-01T00:00:00Z"), null, false);
        assertEquals(
                CompensatingControlReview.ReviewState.REVIEW_REQUIRED,
                CompensatingControlReview.review(approval, clock));
    }
}
~~~

**Limitation:** `CURRENT` merely means the record has not expired and no material change has been flagged; it **does not prove the gateway, IAM, WAF, or security control remains effective at runtime**. A real system must link control status, evidence validity, approval authority, and review triggers—not just rely on a calendar.

## 14. Monitoring Drift and Sustaining Continuous Assurance

A compensating measure can break without anyone touching the original application:

- Gateway changes routes, creating an old path without MFA.
- IAM policies are loosened during an incident and forgotten.
- DNS, load balancer, or new ingress exposes an endpoint directly.
- IdP alters session policy, auth factors, or trusted device rules.
- WAF rules are disabled, reordered, or missing in a region.
- Log pipelines stop emitting events, alerts are muted, or on-call lacks recipients.
- Vendor upgrades introduce new interfaces outside tested coverage.
- An exception expires unreviewed or primary remediation keeps slipping.

### Suggested Schedule and Triggers

| When | Action Required | Evidence |
| --- | --- | --- |
| Every app/gateway/IAM/ingress change | Determine if attack/bypass paths changed; run relevant tests | Change record, config diff, test run |
| Post-deploy or feature flag toggle | Verify actual routes, identities, and versions match | Deployment ID, runtime snapshot |
| Secondary control or monitoring outage | Create finding, assess residual risk, trigger response | Alerts, incident/finding, outage timeline |
| New exploit/advisory emerges | Re-examine exploit conditions and whether current rules block it | Threat assessment, control retest |
| Approved periodic cycle | Review permissions, scope, risk owner, expiry, and primary remediation | Review sign-off, evidence register |
| Primary control fixed or replaced | Re-evaluate requirement, close exception properly, decide defense-in-depth retention | Primary tests, release, migration record |
| Audit discovers a gap | Update claims, findings, remediation plan, and retests | Audit report, owner, due date, new evidence |

### Metrics to Avoid Misinterpreting

Track **number of active compensating controls**, overdue exceptions, % of controls with current negative/bypass tests, drift count, detection-to-fix latency for control failures, and on-time completion rate for primary remediation plans.

However, **fewer exceptions do not automatically prove a safer system** if teams close tickets without retesting or rename exceptions. **More logs/alerts do not equal lower risk**; evaluate alert accuracy, response, and impact prevention.

## 15. Roles, RACI, and Authority

| Activity | Developer / Service Team | Ops / Platform | Security / AppSec | Risk / Service Owner | Audit / Assessor |
| --- | --- | --- | --- | --- | --- |
| Identify and describe primary gap | **R** | C | C | **A** | I |
| Design compensating control | R/C | R/C | **R** | **A** | C |
| Deploy and operate control | R (app) | **R** (infra) | C | **A** | I |
| Technical testing and providing evidence | R | R | C | **A** | C |
| Independent assurance review when required | C | C | C | I | **R/A** |
| Decide residual risk / exception acceptance | C | C | C | **R/A** | I |
| Plan primary gap fix and retest | **R** | R/C | C | **A** | I |

R = Responsible (executes), A = Accountable (ultimately accountable), C = Consulted, I = Informed. This is an **illustrative matrix**, not a mandatory structure; when multiple teams share R, clarify work items and designate **one final accountable party** per decision.

Specifically, **Developers do not automatically hold authority to accept risk**, Ops cannot self-approve loosening policies for stability, and assessors cannot rely solely on self-attestation from the team that built the control.

### Expiration and Exit Criteria

A temporary compensating control should specify:

- **Start date** and rationale for the missing primary control.
- Explicit **Scope**: service, environment, identities, data, access paths.
- **Owner, reviewer, risk acceptor**, and decision authority.
- **Test plan** / review cadence and evidence status.
- **Valid until**, early review triggers, and revocation criteria.
- **Target remediation**: fixing/replacing primary control, target release, test plan, rollout verification.
- **Exit criteria**: when the primary control satisfies requirements with sufficient evidence to close the exception.

When retiring a compensating control, also review newly exposed attack paths. An MFA-enforcing proxy should not be dismantled until verifying native MFA actually covers equivalent interactive paths.

## 16. Remediating Findings Related to Compensating Controls

Suppose an assessor discovers `legacy-admin` still exposes a direct management port in one network segment, bypassing the MFA gateway. Treat this as an **effectiveness finding** on the compensating control, not a "minor network config issue."

~~~mermaid
flowchart TD
    A["Finding: compensating control can be bypassed"] --> B["Identify assets, access paths, environments, and duration"]
    B --> C["Assess urgency of impact and claim status"]
    C --> D{"Need to isolate/block risk path?"}
    D -- "Yes" --> E["Execute containment per approved process"]
    D -- "No" --> F["Create reviewed remediation plan"]
    E --> F
    F --> G["Fix config/control and inspect all similar paths"]
    G --> H["Retest positive, negative, bypass, and failure modes"]
    H --> I{"Sufficient evidence and control passes?"}
    I -- "No" --> F
    I -- "Yes" --> J["Reconcile deployment, reviewer, residual risk, and expiry"]
    J --> K["Close finding with basis; continue monitoring"]
~~~

A finding should document: impact, safe reproduction steps using test data, effective configuration, risk/requirement/control IDs, assignee, due date, before/after state, retest evidence, review, and residual risk decision. If signs of real exploitation appear, switch to incident response per authority and avoid actions that destroy evidence.

**An issue is resolved when control and risk outcomes are reassessed—not merely when a ticket moves to "Done."**

## 17. Common Mistakes

| False Claim | Why Is It Wrong? | Better Approach |
| --- | --- | --- |
| "WAF is enabled, so all app vulnerabilities are compensated." | WAF does not check full business logic, IAM rights, or internal paths | Map threat scenarios; test rules against exact attack paths |
| "Access alerts are enough to replace MFA." | Detective controls may alert after the action already occurred | Prioritize real access controls; evaluate response time and residual risk |
| "Having a VPN means app authorization isn't needed." | Users inside the VPN can still escalate across objects/tenants | Authorize by actor/resource/action; run negative tests |
| "Gateway has MFA so all admin paths are protected." | Legacy APIs/ports and direct ingress may exist | Inventory, run bypass tests across authorized network zones |
| "Adding three controls surely equals the primary control." | Quantity does not prove identical objective and effectiveness | Argue by harm path, conditions, and evidence |
| "Approved compensating control = primary control PASS." | Acceptance decision differs from technical status | Separate gap/status, compensating assessment, and risk decision |
| "IaC config exists so production applies it." | Runtime drift, routes, or policies may be out of sync | Inspect actual state and deployments |
| "Tests passing in staging suffice for production." | Environments, identities, ingress, and data can differ | Bind evidence to exact environment/version and test runtime appropriately |
| "Once an exception is approved, we can keep it forever." | Risks and threats evolve; owners/expiries lapse | Review triggers, expirations, and primary remediation plans |
| "PR merged means finding is closed." | Control may not be deployed or bypass paths may remain | Negative/bypass retests, confirm running build, review |
| "No alerts means the control is still working." | Logs/alerts may be severed or miss actors | Synthetic events, health checks, and pipeline verification |
| "Lower risk score proves the control passes." | Scored ratings may rest on untested assumptions | Rationale, test reports, config/runtime evidence, and limits |

## 18. Practice Exercises

**Scenario:** a team operates a Java/Spring Boot service exporting invoices. A parser library has a security flaw; it cannot be upgraded immediately because the patch alters partner data formats. The service receives files via an API gateway and an internal queue from partners. Security proposes gateway WAF rules, network segmentation, least privilege for the parser worker, input limits, and anomaly alerts. The project team wants to mark the flaw "fixed."

Perform the following:

1. Write a **risk scenario** naming actor, entry points, path to parser, and consequences; distinguish the API and queue paths.
2. Identify the **primary gap** and unmet controls; specify which parts can be compensated by WAF, network, worker sandbox, input validation, and monitoring.
3. Evaluate **at least three bypass/failure paths**. Examples: messages entering the queue directly without hitting the gateway; worker admin credentials leaked; WAF rules missing compressed files or new formats.
4. Write **five security acceptance criteria** with positive/negative tests and direct verification methods.
5. List design, implementation, and operational evidence needed before concluding residual risk reduction.
6. Draft an exception record with authority, expiration, accountability, and library upgrade/replacement plan.
7. Once a compatible patch is deployed, what additional proof is needed to **close the primary gap** and adjust compensating controls?

### Solution Guide

| Question | Core Points |
| --- | --- |
| **1** | At least two paths carry untrusted input to the parser: public API and internal queue; both can impact the worker, data, and availability. |
| **2** | WAF may block some API payloads, not the queue. Limited worker identity and sandboxing reduce blast radius; input validation/rate limits curb abuse channels; monitoring aids detection. None inherently patches the library. |
| **3** | Check legacy routes, direct uploads, and queue producer ACLs; dependency failures and fail modes; verifying true source identity. |
| **4** | Examples: only approved producers push to queue, malformed files fail safely, worker lacks permission to read out-of-scope data, test events produce alerts, API paths cannot bypass gateway. |
| **5** | Threat model, dependency/version, IaC/permission policies, CI tests, runtime paths and IAM, negative tests, log/alert tests, reviewer, and limitations. |
| **6** | Risk owner approves interim operating conditions, fix owner, and deadline; update residual risk on changes; never mark vulnerability FIXED. |
| **7** | Verify parser upgraded to target version in artifacts/deployment, security regression and compatibility tests pass, input paths protected; only then close finding per process. |

**Additional hands-on exercise:** design a compensating control for a legacy admin system lacking MFA. Draw a DFD covering gateway, IdP, app, admin API, break-glass paths, and actors. List three pieces of evidence proving **the gateway cannot be bypassed**, one failover scenario, one unapproved exception case, and reassessment triggers.

## Key Takeaways

- A **compensating control** is a measure compensating for a gap in a primary requirement/control, yet must **prove reduction of the exact risk within a specific scope**, not merely name a tool.
- **Defense in depth, detective controls, exceptions, and risk acceptance** are related concepts that do not automatically equate to an effective compensating control.
- Sound design starts from **control objectives, risk scenarios, and attack paths**, then verifies coverage, bypasses, failure modes, independence, and operational durability.
- **Evidence** must bind to claims, controls, tests, artifact/config versions, environments, timestamps, reviewers, and limitations; configuration or CI passes alone cannot conclude production is protected.
- **Mitigated does not mean fixed.** A primary flaw/component may persist while compensating controls reduce exposure.
- Compensating measures must have **owners, authorized risk approvals, expirations, review triggers, drift tracking, and a gap-resolution roadmap**; exceptions do not turn a FAIL control into PASS.
- Security assurance must be **sustained continuously from risk analysis through operations**, testing and auditing, finding remediation, retesting, and reassessment when conditions change.
