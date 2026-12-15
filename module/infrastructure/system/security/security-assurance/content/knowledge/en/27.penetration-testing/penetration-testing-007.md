# Controlled Exploitation – Evidence-Based Exploitability Verification in Penetration Testing

## Learning Objectives

After this lesson, you will be able to:

- Explain **controlled exploitation** in penetration testing, distinguishing it from vulnerability discovery, scanner validation, threat modeling, red teaming, incident simulation, and real-world attacks.
- Define **bounded verification objectives**: what must be proven, on which asset, under what minimal conditions, when to stop, and what impact ceiling must never be breached.
- Write and review **Rules of Engagement (RoE)** covering authorization, scope, timeframes, permitted methods, accounts/credentials, test data, safety boundaries, on-call contacts, and emergency stops.
- Select the **least intrusive** risk-confirmation method: configuration evidence, safe negative tests, synthetic data, test accounts, non-sensitive markers, or controlled lab reproduction instead of pulling real data or escalating impact.
- Design a **proof threshold** to demonstrate a weakness/attack path without causing damage, establishing persistence, or expanding privileges out of scope.
- Safely handle sensitive areas such as cross-tenant authorization, privilege boundaries, file uploads, SSRF, command injection, authentication/sessions, cloud IAM, and multi-step workflows.
- Organize monitoring, stop conditions, containment, rollback, evidence handling, chain of custody, and escalation when anomalies occur.
- Translate PoC outcomes into **risk assessments, security requirements, findings, remediation, retests, and scoped assurance claims**.
- Build test plans and evidence using Java 17/Spring Boot/JUnit for negative authorization tests on benign fixtures, recognizing each test's limitations.
- Operate continuous assurance as code, deployments, identities, trust boundaries, or threat intelligence evolve.

## 1. What Is Controlled Exploitation?

**Controlled exploitation** is performing a technical verification step against a weakness **within authorized scope**, under explicit boundaries of time, technique, data, and impact, to obtain reliable evidence for a security claim or finding.

The objective is **not causing maximum damage**. The objective is answering a concrete risk question with **minimal yet persuasive evidence**, for example:

> Can a customer in Tenant A access a report owned by Tenant B when calling the designated API?

In an authorized test environment, we can create two **synthetic** tenants and two **synthetic** reports, send one cross-tenant request, and inspect the response alongside database/audit side effects. There is no need to read real customer reports or probe numerous out-of-scope accounts.

### 1.1. Successful Exploitation Does Not Automatically Meet Assurance Goals

A PoC may demonstrate a behavior:
- Calling an API returns cross-tenant data.
- A route permits configuration changes without adequate rights.
- An input triggers a vulnerable condition cited in an advisory.
- A credential carries broader privileges than required.
- A gateway rule exhibits a bypass path in a lab.

Yet concluding real-world risk requires establishing:
- Which asset/deployment/version carries the weakness?
- What are the exploitation prerequisites and required attacker privileges?
- Did the proof cross the right trust boundary?
- What is the impact on data, integrity, or operations?
- Are compensating controls effective on alternate paths?
- Which areas remain **untested**?
- Is the evidence reconcilable without containing unnecessary real secrets/data?

Within **SECURITY_SECURITY_ASSURANCE**, controlled exploitation is an **evidence-verification method** serving the chain **risk → objective → requirement → control → test → evidence → finding → remediation/retest**, not a standalone end goal.

### 1.2. What Controlled Exploitation Is Not

- Probing out-of-scope systems "just to see if they are affected."
- Using leaked credentials without formal handling approval.
- Pulling bulk PII merely to prove data exposure.
- Maintaining long-term access or planting backdoors/persistence.
- Destroying data, exhausting resources, or disrupting operations to amplify proof.
- Pivoting into third-party tenants/hosts because a redirect or route appeared.
- Unilaterally "fixing" systems or deleting logs/findings during verification.
- Running active scan/exploit tools in production without knowing side effects or having a stop plan.

**A technique valid in a lab may be prohibited in production.** Authorization, environment, and RoE define the boundaries.

## 2. Distinguishing Detection, Validation, Exploitation, and Impact

| Level | Question | Evidence Example | Limitation |
|---|---|---|---|
| **Discovery** | Are there signs of a vulnerable config/version? | Scanner alert, package/version, header | Runtime behavior unverified |
| **Triage** | Does the finding match the right asset and risk scenario? | Inventory, advisory applicability, code path | Uncertainty may remain |
| **Validation** | Does control/behavior violate the requirement? | Negative test, policy check, response diff | Does not always prove real exploitability |
| **Controlled exploitation** | Can a trust boundary be crossed to an unauthorized outcome within approved limits? | Synthetic marker/fixture/side-effect test | Proves only the executed scenario |
| **Impact assessment** | What are the potential consequences for confidentiality/integrity/availability? | Data classification, threat model, scope | Needs no real harm inflicted |
| **Retest** | Did the fix block the scenario on the exact artifact/deployment? | Same test/fixture and actual-state evidence | Does not prove every variant is gone |
| **Continuous monitoring** | Does the control stay effective as the environment changes? | Policy/drift/change records | Does not replace security testing |

In many cases, **validation via safe testing suffices** to confirm a finding; escalating to deeper exploitation is unnecessary. The standard rule is **minimal sufficient proof**, never "always escalate to highest privilege."

## 3. Mandatory Foundation: Authorization and Rules of Engagement

### 3.1. Authorization Must Be Specific

The RoE or engagement authorization must specify:
- **Asset owner**, authorizing authority, and approval reference.
- Permitted systems/hosts/domains, IPs/ports, routes, cloud accounts, and regions.
- Production, staging, sandbox, or isolated lab environment.
- Start/end timestamps and timezone; extension rules.
- Provisioned test identities/accounts, roles, tenants, and credentials.
- Permitted test types: read-only, negative authorization, limited active, manual PoC, controlled lab reproduction.
- Prohibited behaviors: data destruction, brute force, persistence, malware deployment, stress/DoS, exfiltration, third-party pivoting.
- **Proof ceiling:** maximum approved data volume, record count, request count, and side effects.
- Rate/concurrency/resource budgets, schedule, maintenance windows.
- Mechanisms distinguishing test traffic from abuse, source IPs/correlation IDs, SOC contacts.
- Stop/kill switch and individuals authorized to order a halt.
- Recovery, backup/restore, rollback, and incident handoff.
- Rules for storing/redacting sensitive data in evidence.
- Procedures when discovering out-of-scope issues or critical risks.

**A vague "pentest approved" ticket is insufficient** without defining techniques and impact scope. For systems touching third parties, cloud providers, payments, or sensitive data, check contractual/legal obligations and required organizational approvals.

### 3.2. Illustrative Authorization Matrix

| Activity | Isolated Lab | Synthetic Staging | Production |
|---|---|---|---|
| Read configuration/test evidence | Per lab policy | Approved | Per granted access |
| Negative authZ test with fixtures | Executable | Usually appropriate when approved | Only owner-approved tests |
| Active scanner | Controllable | Traffic/side-effect controlled | Not automatically permitted |
| Call state-changing endpoint | Resettable data | Fixtures/cleanup plan only | Needs separate approval and safety limits |
| PoC affecting service/privileges | Per lab risk | Restricted and controlled | Prohibited by default without explicit approval |
| Read real PII/secrets | Unnecessary | Do not use real data | Never expand access to "prove" |
| Persistence/lateral movement | Only if lab permits | Typically excluded | Prohibited unless RoE allows |
| Third-party endpoints | No | Mock/sandbox | Out of scope unless independently authorized |

This is an **illustrative policy**, not self-granted permission. Every action must align with actual authorization.

### 3.3. When Conditions Are Unclear

- **Never test first and ask permission later.**
- Stop at safe observation, note the limitation, or request a scope review.
- Never elevate privileges using someone else's test account.
- Never "bypass" WAFs, monitoring systems, or guardrails without explicit approval.
- If deeper proof beyond initial limits is needed, have the owner/risk assessor expand the RoE first.
- Upon encountering real data, **halt retrieval**, preserve minimal evidence, and report via the approved channel.

## 4. Threat Model and Proof Threshold

### 4.1. Defining Verification Objectives

A scenario should define:
1. **Asset/entry point:** service, route, protocol, API version, worker/job.
2. **Attacker model:** anonymous, authenticated user, Tenant A, limited service identity.
3. **Weakness hypothesis:** missing object-level authZ, trusting client headers, flawed resource isolation.
4. **Preconditions:** session/token, feature flag, network reachability, fixture state.
5. **Security objective:** confidentiality/integrity/availability/identity/data protection.
6. **Expected control:** server-side authorization, scoped query, zero unauthorized side effects.
7. **Minimum proof:** one invalid fixture request yielding the designated marker, or proper denial.
8. **Stop boundary:** once proof is achieved, stop pulling records/escalating privileges.
9. **Verification evidence:** request ID, response, sanitized logs, DB/job observation, and timestamp.
10. **Limits/uncertainty:** untested paths/roles/regions and assumptions.

### 4.2. Proof Threshold

Set the **required evidence level before testing** to avoid drifting into deeper and deeper probing:

| Level | Goal | Valid Example in Lab |
|---|---|---|
| **P0 – Evidence only** | Verify control/config/version | Effective policy, trusted scanner finding |
| **P1 – Harmless behavior** | Verify validation/deny behavior | Wrong-role request receives proper denial |
| **P2 – Synthetic boundary proof** | Prove a trust boundary can be crossed | Tenant A sees Tenant B's synthetic marker |
| **P3 – Limited state-change proof** | Prove unauthorized mutation on fixture | One synthetic value altered, with rollback/DB audit |
| **P4 – Higher-impact proof** | Could affect live service/data/privileges | Prohibited unless explicitly authorized by RoE |

**Choose the lowest level sufficient to support the claim.** If P2 already proves a cross-tenant flaw, never dump 10,000 real records. For severe issues, stopping at P0/P1 is appropriate if higher impact poses risk—document uncertainty and add code/config analysis.

### 4.3. Threat Paths and Trust Boundaries

~~~mermaid
flowchart LR
    U["Test user tenant A"] --> GW["Authorized gateway"]
    GW --> API["report-api"]
    API --> AUTH["Server-side access policy"]
    AUTH --> DB["Synthetic tenant A/B records"]
    API --> Q["Export queue"]
    Q --> WRK["Export worker"]
    WRK --> STORE["Synthetic test storage"]
    P["Pen test assessor"] -. "P0/P1/P2 approved proofs" .-> GW
    LOG["Audit and monitoring"] -. "Correlated events" .-> API
    LOG -. "Observed side effects" .-> WRK
~~~

Never rely solely on HTTP status codes: a denied HTTP request might still spawn a job or side effect before returning an error. Verification tests must observe **API, queue, storage, and audit** when the threat path spans those components.

## 5. Deciding Whether Exploitation Is Necessary

### 5.1. Questions Before Active Steps

- Does a vendor advisory/actual package version already provide sufficient evidence?
- Is there a lower-impact configuration/server-side control check available?
- Can it be reproduced in an isolated lab or staging with synthetic fixtures?
- Could one request mutate data/queues/caches?
- Do exploitation conditions risk crashes, lockouts, egress, scan storms, or external callbacks?
- Can it be proven via a **one-record marker** instead of data extraction?
- Are operations observers monitoring with immediate stop authority?
- Does the RoE authorize the exact test type, target/route/account/tenant?
- What evidence is genuinely needed for triage/risk?
- If something fails, is recovery ready and approved?

If a key prerequisite is missing, do not proceed automatically; mark **INCONCLUSIVE/NEEDS_AUTHORIZATION** and gather missing approvals/evidence.

### 5.2. Decision Tree

~~~mermaid
flowchart TD
    F["Finding / exploitability hypothesis"] --> A{"Authorization and scope valid?"}
    A -- "No" --> STOP["Stop and request approval"]
    A -- "Yes" --> S{"Exploit needed to prove?"}
    S -- "No" --> E["Configuration/code/advisory evidence"]
    S -- "Yes" --> L{"Low-impact lab/synthetic proof possible?"}
    L -- "Yes" --> T["Design minimal bounded test"]
    L -- "No" --> R["Owner/risk review, re-scope or INCONCLUSIVE"]
    T --> MON["Precheck + runtime monitoring"]
    MON --> X{"Impact within proof ceiling?"}
    X -- "No" --> STOP
    X -- "Yes" --> RUN["Single controlled attempt"]
    RUN --> OBS["Collect minimal evidence"]
    OBS --> C{"Proof achieved or stop trigger?"}
    C -- "Yes" --> HALT["Stop; no escalation outside RoE"]
    C -- "No" --> R
    E --> REPORT["Scoped risk finding/report"]
    HALT --> REPORT
    R --> REPORT
~~~

## 6. Classifying Activities by Risk Level

| Category | Proof Example | Impact to Manage |
|---|---|---|
| Read-only configuration | TLS policy, session cookies, effective IAM | Metadata/secret exposure |
| Negative authorization | Wrong-role/tenant synthetic request | Disclosure if control fails |
| Input boundary | Invalid schema/type/size with small payload | Errors, log noise, resource usage |
| State transition | Duplicate approval or revoked entitlement on fixture | Data integrity, queues/jobs |
| File processing | Single synthetic file, bounded size | Parser failures, storage/compute |
| Outbound HTTP/SSRF boundary | Approved internal mock endpoint as destination | Egress/trust boundary; never call external targets |
| Authentication/session | Expired/revoked test session | Rate limits/lockouts, logs |
| Cloud permissions | Read IAM simulation/effective policy and deny tests | Privilege scope; never exploit live accounts |
| Infrastructure/service restart | Unnecessary for routine checks | Availability and change control |
| Privilege escalation/persistence | Simulated lab proof only if educational | Excluded from standard engagements by default |

Techniques risking disruption, data destruction, or lateral spread are unsuitable for routine exercises. When risk is high, prefer **architecture review, configuration checks, mock services, or manual proofs** over testing live impact.

## 7. Safe Proof Design: Proving with a Harmless Marker

### 7.1. A Synthetic Object

Suppose the test database holds:
- Tenant `TENANT_A`, user `user-a`.
- Tenant `TENANT_B`, user `user-b`.
- Report `report-b-synthetic` containing `SYNTHETIC_MARKER_B_001`, **not real data**.
- Object ownership and expected access matrix confirmed by the owner.

Scenario:
- User A calls the API with A's authorized test session.
- Adjust **only the owner-supplied test object ID** in the approved request to reference `report-b-synthetic`.
- Expected: deny or conceal existence per policy; never return B's marker.
- If the response or downstream export contains B's marker, cross-tenant control failure is proven within test scope.

**Stop immediately after observing one sufficient proof.** Do not enumerate further IDs, test real accounts, or export bulk records.

### 7.2. Proofs Without Real Data

| Security Claim | Minimal Proof | What Not to Do |
|---|---|---|
| Tenant isolation | Deny or one-marker test on synthetic resource | Read customer records |
| Export authorization | No-job/no-file side effect when requester lacks rights | Pull real bulk exports |
| Role-based access | Wrong-role request denied | Use out-of-scope admin accounts |
| Audit integrity | Unauthorized action logged with standardized metadata | Cause an outage to test logging |
| Sensitive data minimization | Synthetic secret field absent | Access live secrets |
| Webhook replay policy | Synthetic request ID rejected on duplicate | Replay real messages |
| Storage access scope | Test object/prefix readable only by granted role | List live data buckets |
| Process isolation | Policy/test harness denies forbidden action | Run privilege-escalation code in production |

### 7.3. PoC Limits

- Tag test data with explicit namespaces/markers.
- Enforce maximum requests, maximum records, and a time window.
- Avoid keeping sensitive responses; use redacted evidence or hashed references where suitable.
- Never perform credential dumping, persistence, or lateral movement unless a dedicated engagement explicitly authorizes it with a safety plan.
- Never leverage one weakness to expand discovery past approved assets.
- If unexpected live data disclosure occurs, **stop, log minimal metadata, notify the owner, and protect evidence**—do not keep collecting.

## 8. Test Accounts, Identities, and Authorization Context

### 8.1. Identity Set for a Web/API Case Study

| Persona | Policy Permissions | Purpose |
|---|---|---|
| Anonymous | No access to protected resources | Authentication boundary |
| User A Tenant A | View reports belonging to A | Positive fixture |
| User B Tenant B | View reports belonging to B | Negative cross-tenant fixture |
| Support no-case | Cannot view customer reports | Privilege boundary |
| Support with approved case | Only permitted report/case/window | Conditional authorization |
| Auditor | View audit metadata, not payloads | Field-level authorization |
| Export worker | Only assigned jobs/prefixes | Service-to-service authorization |
| Admin test | Approved controls only | Privileged workflow review |

### 8.2. Never Trust Client-Declared Authorization Context

A client may send a tenant ID, role, or resource owner in the path, query, or header. The server must derive permissions from the **trusted principal and business policy**, never trusting a client-modifiable header. Controlled exploitation tests should check:
- Principal comes from a genuinely verified token/session.
- Resource tenant/owner is known from fixtures.
- Manipulated request claims/headers still result in denial.
- Denied requests leave zero side effects in DB/queue/storage.
- The same scenario holds across API v1/v2 or internal paths when in scope.

### 8.3. How Far Can Authentication Flows Be Tested?

- Invalid/expired tokens, revoked roles, cross-tenant fixtures: testable within limits in an approved environment.
- MFA/resets/account lockouts: require dedicated test accounts and rate/budgets to avoid locking real users.
- Password guessing/stuffing: not default in controlled exploitation; requires separate authorization—prefer policy/lockout simulation.
- Cloud/service identities: use test principals and deny tests; never borrow compromised production secrets.

## 9. Ensuring Operational Safety

### 9.1. Pre-Flight Checklist

- [ ] Scope, RoE, and authorization confirmed active.
- [ ] Assets, owners, environment, release ID, and test routes verified.
- [ ] Threat scenario and **proof threshold** reviewed.
- [ ] Synthetic fixtures/test credentials provisioned with expiry.
- [ ] Zero out-of-scope targets/redirects/callbacks.
- [ ] Traffic, time, concurrency, and memory/CPU budgets set.
- [ ] Zero data-destructive or live-data operations.
- [ ] On-call/SOC and incident contacts available.
- [ ] Monitoring telemetry sources healthy.
- [ ] Rollback/restore/cleanup paths tested.
- [ ] Stop conditions and stop authorities defined.
- [ ] Evidence capture protected against PII/token leaks.

### 9.2. Stop Conditions

Stop if:
- A route returns real user data outside fixtures.
- Tools/tests exceed request/time/data budgets.
- Latency/5xx spikes, resource saturation, queue backlogs, or service alerts trigger.
- Accounts lock out, sessions show unexpected identities, or tokens/secrets leak.
- Requests redirect to an out-of-scope third-party system.
- Real jobs/files/emails/payments are generated unexpectedly.
- Recovery/cleanup fails.
- Indicators of another actor exploiting or an active incident appear.
- Operations or the system owner requests a halt.

**Do not wait to finish gathering proof** if a stop trigger fires. Protecting the system and reporting via the right channel take precedence over completing a PoC.

### 9.3. "Kill Switch" and Contacts

A runbook should include:
- Scan/test run ID, operator, on-call contact.
- Stop command or ability to cut test runner/traffic at source without disrupting unrelated production pipelines.
- Steps to revoke test accounts/tokens or block synthetic traffic if needed.
- How to shut down synthetic jobs/queue consumers used in the lab.
- When to contact security incident response.
- Who authorizes restarting the engagement post-investigation.
- Where timelines, affected resources, and recovery evidence are logged.

Never implement a "kill switch" as a backdoor or out-of-policy privileged mechanism. Stop mechanisms must belong to the engagement's legitimate control infrastructure.

## 10. Collecting Evidence Without Creating New Leaks

Evidence must let reviewers distinguish **what was observed** from **what was inferred**.

| Component | Include | Avoid |
|---|---|---|
| Test identity | Persona/test-account reference | Raw passwords/tokens |
| Target | Service, route, environment, deployment ID/digest | Contents of out-of-scope hosts |
| Preconditions | Synthetic fixture state, role, tenant | Real PII or credentials |
| Test action | Method, sanitized request/parameter diff | Unnecessarily impactful payloads |
| Response | Status, allowed fields, synthetic marker, request ID | Full sensitive response bodies |
| Side effects | Sandbox DB/job/storage audit row IDs | Bulk data dumps |
| Operational | Rate, timestamp, alerts, stop state | Public logs containing secrets |
| Result | PASS/FAIL/INCONCLUSIVE and confidence | Unsubstantiated "full system compromise" claims |
| Review | Tester, reviewer, tool/build metadata | Unsourced self-attestation |

### 10.1. Chain of Custody

For high-impact findings:
1. Use consistent timestamps (UTC) and stable test IDs.
2. Link request/response/log samples to the test run/deployment.
3. Keep originals in an evidence store with appropriate access controls, encryption, and retention.
4. Produce sanitized copies for issue trackers/engineering reviews.
5. Maintain checksums/signatures or integrity protections if policy requires.
6. Log who accessed, edited/redacted, and approved conclusions.
7. Never alter raw evidence in ways that obscure initial observed behavior.

### 10.2. When Live Sensitive Data Appears Accidentally

- Halt retrieval and make no further copies.
- Record **minimal count/type of data** without retaining payloads unnecessarily.
- Follow the organization's incident/privacy procedure.
- Protect and restrict access to all captured evidence.
- Revoke/rotate exposed credentials per procedure.
- Assess notification/legal duties with specialized teams rather than guessing unilaterally.

Live data is never a prerequisite to prove a vulnerability when synthetic fixtures/metadata suffice.

## 11. An Auditable Controlled Exploitation Process

### 11.1. Phases

~~~mermaid
flowchart TD
    ROE["Written authorization + RoE"] --> SCOPE["Assets, scenarios, proof ceiling"]
    SCOPE --> PREP["Synthetic fixtures, accounts, monitoring, rollback"]
    PREP --> PRE["Prechecks: identity, deployment, source health"]
    PRE --> TEST["One bounded proof attempt"]
    TEST --> WATCH{"Stop trigger / effect beyond ceiling?"}
    WATCH -- "Yes" --> STOP["Stop, contain, notify, preserve minimal evidence"]
    WATCH -- "No" --> OBS["Observe expected vs actual and side effects"]
    OBS --> ENOUGH{"Evidence sufficient to conclude?"}
    ENOUGH -- "Yes" --> CLOSE["Stop further exploitation; record finding"]
    ENOUGH -- "No" --> REVIEW["Reviewer/owner approve additional scope or INCONCLUSIVE"]
    CLOSE --> RISK["Impact/risk triage + remediation"]
    RISK --> RETEST["Retest on fixed deployment"]
    RETEST --> ASSURANCE["Assurance claim with limitations"]
~~~

### Phase A – Establish Claim and Check Scope

- Describe asset, route, authorization context, and security objective.
- State requirement, expected behavior, and needed evidence.
- Confirm approved RoE, scope, timeframe, and limits.
- Pin permitted proof level P0/P1/P2/P3; never self-escalate levels if proof falls short.
- List excluded operations, external targets, and required emergency contacts.

### Phase B – Prepare Fixtures and Safety Controls

- Provision synthetic tenants, roles, resources, and reset procedures.
- Confirm test accounts carry no excess privileges.
- Pin target build ID/digest, gateway version, and feature flags.
- Capture a baseline of test DB/queue/storage state for state-changing workflows.
- Verify logs/audit/APM/SOC capture the test run ID.
- Configure request/data/time budgets and threshold alerts.

### Phase C – Execute Minimal Proof

- Send **one approved test case** with selected input.
- Never self-expand scans or brute-force identifiers.
- Log expected vs. actual behavior; check side effects where relevant.
- Once the trust boundary crossing is proven per threshold, **stop**.
- If tools/network/sessions fail, classify NOT_RUN/INCONCLUSIVE—never guess FAIL/PASS.
- If live data or a stop trigger occurs, stop immediately and notify.

### Phase D – Classify and Report

- Confirmation: does evidence support the hypothesis?
- Reproducibility: can it be re-verified on fixtures without raising impact?
- Exploit prerequisites: what privileges/conditions are needed?
- Coverage limitations: untested versions, endpoints, roles/tenants/regions.
- Root cause: authorization, trust boundary, config, patch, or business workflow.
- Risk: likelihood/exposure/impact and control effectiveness.
- Owner/remediation/acceptance/retest plan.

### Phase E – Retest and Assurance

- Remediate in the right source/config/identity policy.
- Deploy updated artifact with recorded digest.
- Repeat the **original test scenario**, keeping expected behavior and fixtures.
- Check for bypasses on alternate paths per test plan.
- Compare before/after evidence and verify live runtime.
- Close finding when acceptance passes; never close solely because a scanner stopped alerting.

## 12. Weakness Categories and Minimal Proof Methods

### 12.1. Authorization and Broken Object-Level Access

**Hypothesis:** Actor A can read or manipulate out-of-scope Object B.

**Minimum proof:** In a lab with two synthetic tenants, send one request to a Tenant B-owned fixture and check policy denial. If B's marker appears, the finding is confirmed **within that scope**—no need to hunt for more object IDs or view real records.

**Evidence:** request ID, actor identity, fixture object owner, expected policy, sanitized response, and no-side-effect confirmation.

**Limitations:** Do not assume this holds for all HTTP methods, bulk endpoints, workers, or caches; add scenarios per risk.

### 12.2. Authentication/Session

**Hypothesis:** Expired/revoked credentials are still accepted by the application.

**Minimum proof:** Use a synthetic test token/session issued by a test-environment IdP, set expired/revoked state per fixture, and call a harmless endpoint.

**Evidence:** redacted token metadata, issuer/audience policy version, expected denial, response, and audit log.

**Unnecessary:** stealing another user's token, guessing real passwords, or locking real accounts.

### 12.3. Input Handling/Injection

**Hypothesis:** Untrusted input can alter processing semantics or bypass validation.

**Minimum proof:** Static/config review, parameterization checks, and **non-destructive** test inputs in a sandbox. If anomalous behavior appears, never escalate payloads to dump data, run commands, or trigger major errors.

**Evidence:** expected schema/validation response, sanitized error, code path or effective config, reviewer finding.

**Unnecessary:** running arbitrary execution payloads on production to "prove RCE." For high-danger weaknesses, isolated lab proof plus architecture review suffices to mandate remediation.

### 12.4. File Upload and Data Processing

**Hypothesis:** Files bypass format/size/type policy or save outside tenant boundaries.

**Minimum proof:** Upload one small benign synthetic test file in a sandbox with valid/invalid rights; check validation, storage key, resource owner, and cleanup.

**Evidence:** fixture hash, request, response, storage metadata. Never upload malicious content or parser-destroying files to live systems.

### 12.5. Outbound Request/SSRF Boundary

**Hypothesis:** A server-side component can call destinations outside the allowlist.

**Minimum proof:** Use an **authorized internal lab mock endpoint**, inspecting mock logs/correlation and egress allow/deny policies. Never call cloud metadata services, credential endpoints, or out-of-scope internal targets.

**Evidence:** mock request ID, effective egress policy, deny/allow tests, allowlisted destinations.

### 12.6. Misconfiguration/IAM

**Hypothesis:** A service identity holds broader permissions than required.

**Minimum proof:** Effective IAM policy review + authorization simulation/deny tests on synthetic resources. No privileged mutations or secret extraction needed to prove wildcard permissions.

**Evidence:** policy diff, test principal, simulated resource and decision, ownership mapping.

### 12.7. Business Workflow

**Hypothesis:** A user can bypass approvals/state transitions.

**Minimum proof:** Create synthetic workflows in `DRAFT`, `SUBMITTED`, `APPROVED` fixture states and execute one approved out-of-order action. Observe expected denial and DB/job/audit state.

**Evidence:** state transition matrix, event logs, side effects, retest.

### 12.8. Availability-Related Weaknesses

If verifying a hypothesis requires generating load or crashing a service, **never test by default**. Prefer code/design analysis, resource limits, load modeling, and isolated performance labs. Production stress/DoS requires a separate RoE and continuity guarantees—never standard proof.

## 13. Multi-Step Attack Paths and Chaining Limits

A chain may look like:

~~~text
Weakness A: API trusts client-supplied tenant ID
  -> Weakness B: export job checks permission only at enqueue
  -> Weakness C: worker skips re-checking resource ownership
  -> Potential impact: cross-tenant export

Controlled proof boundary:
  - Synthetic tenant A/B
  - One report fixture and one test job
  - No production data
  - No real credential harvesting
  - No persistence or privilege beyond scope
  - Stop once unauthorized job/file behavior is established
~~~

### 13.1. Why a Single Finding Is Sometimes Insufficient

- An endpoint may return `202 Accepted` while the worker later denies.
- A gateway may deny while an internal service route remains directly reachable.
- A user may tamper with a client-side tenant selector while server queries still scope properly.
- A header accepting arbitrary input does not automatically mean the backend executes commands.
- A scanner may flag an outdated version despite vendor-backported patches.

If impact depends on a second step, you may verify a **harmless output state** in a sandbox, without unilaterally pivoting to other assets.

### 13.2. Chaining Requires Approval at Each Trust Boundary

| Stage | Asset / Boundary | Collectible Evidence | Stop Condition |
|---|---|---|---|
| Request from User A | Gateway/API | Principal, route, expected policy | If identity/scope mismatches |
| Create export job | API/queue | Synthetic job created/not created | Once proof of unauthorized action exists |
| Worker processes job | Queue/worker | Mock storage/audit event | If exceeding synthetic fixture |
| Download artifact | Object storage | Test object marker/access decision | Never download real customer data |
| Privileged/admin escalation | Different boundary | Design analysis, separate scoped test | Never continue outside RoE |

A bounded proof chain **need not touch every component** once sufficient evidence confirms root cause/impact. Unexecuted steps must be documented as limitations.

## 14. Post-Controlled-Exploitation Risk Assessment

### 14.1. Factors to Record

- **Vulnerable behavior:** actual vs. expected.
- **Exploit prerequisites:** anonymous/authenticated, role, configuration, user interaction.
- **Attack surface:** Internet/internal/partner, direct vs. gateway, region.
- **Reachability:** tested path, suspected path, unobserved path.
- **Technical impact:** confidentiality, integrity, availability; data/privilege class.
- **Business impact:** tenant isolation, payment/report accuracy, privacy, continuity.
- **Existing controls:** authN, authZ, WAF, segmentation, logging, and rate limits.
- **Control effectiveness:** supported by test/monitoring evidence or merely claimed?
- **Exploit intelligence:** credible published exploits or active exploitation at test time?
- **Uncertainty:** untested in production, differing configs, fixture assumptions, side effects.
- **Remediation feasibility:** patch version, config/policy change, mitigating controls.

Never infer full-organization compromise from a single anomalous response. Severity/risk must rest on **achieved evidence, prerequisites, and plausible impact**, avoiding both exaggeration and understatement.

### 14.2. When to Record CONFIRMED, SUSPECTED, INCONCLUSIVE

| Outcome | Meaning | Example |
|---|---|---|
| **CONFIRMED** | Proof shows behavior violates acceptance within scope | Synthetic marker B received by User A |
| **SUSPECTED** | Signal exists without sufficient verification | Scanner rule flags risky endpoint pattern |
| **FALSE_POSITIVE** | Initial hypothesis refuted by evidence | WAF response mistaken for app error |
| **NOT_APPLICABLE** | Preconditions proven absent in scope | Feature disabled and unreachable in deployment |
| **MITIGATED** | Control reduces risk; weakness may remain | Route disabled and bypass tests pass |
| **FIXED_AWAITING_RETEST** | Code/config fixed, runtime unverified | PR merged, not yet deployed |
| **VERIFIED_CLOSED** | Fix deployed and retest passes | Previously failing negative test now passes |
| **INCONCLUSIVE** | Lacks authorization, fixtures, runtime, or evidence | Test aborted when session dropped |
| **NOT_RUN** | Verification not executed | Out-of-scope or not yet approved |

Exceptions/risk acceptance are separate governance decisions and never turn a CONFIRMED finding into FIXED.

### 14.3. "Undetermined" Can Be a Valid Conclusion

If the RoE bars going further and P0/P1 fail to prove exploitability, record **INCONCLUSIVE** with known facts:
- Vulnerable version/unsafe config has evidence.
- Untested preconditions or paths remain.
- Active proof withheld for safety.
- Risk assessed from best available evidence.
- Propose remediation/compensating controls or request expanded lab testing.

Never endanger live systems just to swap "suspected" for "confirmed."

## 15. Java 17: Multi-Tenant Resource Access Control Policy

Example serving as a **test fixture**, not an exploit for external systems. A reporting service must verify server-side ownership, permissions, and account status **before** reading data or enqueueing jobs.

### 15.1. Minimal Authorization Policy

~~~java
import java.util.Objects;
import java.util.Set;

public final class ReportAccessPolicy {

    public record Principal(
            String userId,
            String tenantId,
            boolean active,
            Set<String> permissions) {}

    public record Report(
            String reportId,
            String ownerTenantId,
            String ownerUserId,
            boolean deleted) {}

    public enum Decision {
        ALLOW, DENY
    }

    public Decision mayRead(Principal principal, Report report) {
        if (principal == null || report == null
                || !principal.active() || report.deleted()
                || blank(principal.userId())
                || blank(principal.tenantId())
                || blank(report.reportId())
                || blank(report.ownerTenantId())
                || principal.permissions() == null) {
            return Decision.DENY;
        }

        if (!principal.permissions().contains("report:read")) {
            return Decision.DENY;
        }

        if (!Objects.equals(principal.tenantId(),
                report.ownerTenantId())) {
            return Decision.DENY;
        }

        // Example policy: matching tenant alone is not enough;
        // only the report owner may read.
        if (!Objects.equals(principal.userId(),
                report.ownerUserId())) {
            return Decision.DENY;
        }

        return Decision.ALLOW;
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
~~~

### 15.2. Key Takeaways

- `report:read` permission **does not replace** object ownership.
- Tenant values from client headers/paths **must never be trusted** for permission decisions; `Principal` must come from verified authentication.
- If policy permits delegated access/support cases, add dedicated rules with **expiry, approval, and auditing**—never an unbounded bypass role.
- This snippet only decides authorization; **data queries must also be scoped properly** to prevent SQL/result-cache leaks.
- Authorization must run before mutations, queue enqueues, or signed URL generation.
- Denied operations must leave zero hidden side effects.
- Live apps must verify revocation/session lifetimes, data classification, service identities, and race conditions.
- `Principal.permissions()` must originate from a verified trust source, not client-supplied strings.

### 15.3. Positive/Negative Tests with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class ReportAccessPolicyTest {

    private final ReportAccessPolicy policy = new ReportAccessPolicy();

    private final ReportAccessPolicy.Report reportA =
            new ReportAccessPolicy.Report(
                    "report-a", "tenant-A", "user-a", false);

    private ReportAccessPolicy.Principal user(
            String id, String tenant, boolean active,
            String... permissions) {
        return new ReportAccessPolicy.Principal(
                id, tenant, active, Set.of(permissions));
    }

    @Test
    void ownerWithPermissionCanReadOwnReport() {
        var p = user("user-a", "tenant-A", true, "report:read");
        assertEquals(ReportAccessPolicy.Decision.ALLOW,
                policy.mayRead(p, reportA));
    }

    @Test
    void crossTenantUserCannotReadSyntheticReport() {
        var p = user("user-b", "tenant-B", true, "report:read");
        assertEquals(ReportAccessPolicy.Decision.DENY,
                policy.mayRead(p, reportA));
    }

    @Test
    void sameTenantButDifferentOwnerIsDeniedInThisPolicy() {
        var p = user("user-other", "tenant-A", true, "report:read");
        assertEquals(ReportAccessPolicy.Decision.DENY,
                policy.mayRead(p, reportA));
    }

    @Test
    void permissionMissingDeniesEvenSameOwner() {
        var p = user("user-a", "tenant-A", true);
        assertEquals(ReportAccessPolicy.Decision.DENY,
                policy.mayRead(p, reportA));
    }

    @Test
    void inactiveAccountCannotRead() {
        var p = user("user-a", "tenant-A", false, "report:read");
        assertEquals(ReportAccessPolicy.Decision.DENY,
                policy.mayRead(p, reportA));
    }

    @Test
    void nullPrincipalMustDeny() {
        assertEquals(ReportAccessPolicy.Decision.DENY,
                policy.mayRead(null, reportA));
    }
}
~~~

These tests express **expected control logic**, do not simulate unauthorized access against external sites, and do not alone prove the real API/web/worker enforces policy. Integration tests with authenticated endpoints and test data are needed to verify runtime behavior.

## 16. Spring Boot/MockMvc: Negative Testing on Synthetic Fixtures

Objective: verify the API endpoint invokes policy properly and does not leak Report B. Uses Spring Security Test with test JWTs **inside the test runner**, without collecting real tokens.

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ControlledTenantBoundaryTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void approvedFixtureOwnerCanReadReportA() throws Exception {
        mockMvc.perform(get("/api/reports/{id}", "report-a")
                .with(jwt()
                        .jwt(t -> t.subject("user-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reportId").value("report-a"));
    }

    @Test
    void userAIsDeniedForSyntheticReportB() throws Exception {
        mockMvc.perform(get("/api/reports/{id}",
                        "report-b-synthetic")
                .with(jwt()
                        .jwt(t -> t.subject("user-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void spoofedTenantHeaderDoesNotGrantAccess() throws Exception {
        mockMvc.perform(get("/api/reports/{id}",
                        "report-b-synthetic")
                .header("X-Tenant-ID", "tenant-B")
                .with(jwt()
                        .jwt(t -> t.subject("user-a")
                                .claim("tenant_id", "tenant-A"))
                        .authorities(new SimpleGrantedAuthority(
                                "SCOPE_report.read"))))
                .andExpect(status().isForbidden());
    }
}
~~~

**Practical limitations to document in verification:**
- This is illustrative test code for an **application with matching controllers, security config, and fixtures**; it is not a standalone Spring Boot program.
- MockMvc's `jwt()` injects mock authentication; it **does not prove** JWT signature/issuer/audience validation works as at the gateway/production IdP. Separate integration token-validation tests are required.
- Status `403` illustrates one policy; some apps return `404` to hide object existence. Acceptance criteria must be agreed upfront.
- Ensure Report A/B fixtures exist with proper owners; if an ID is missing, denial could come from `404 not found`, yielding false proof.
- Add tests for `export-worker`/queues, caches, DB side effects, and signed URLs if claims cover those trust boundaries.
- A MockMvc PASS **cannot prove production** runs the right policy/configuration/release.
- Tests must never print raw JWTs or customer data into CI artifacts.

## 17. Security Requirements for Controlled Exploitation

The IDs below are **training examples**, not clauses of an external standard. Real requirements must map to each organization's assets, risks, security objectives, and approved policies.

| ID | Verifiable Requirement | Acceptance Evidence |
|---|---|---|
| **CE-REQ-01** | Every exploitation activity has valid authorization/RoE matching asset, time, and test type | Engagement approval + active scope |
| **CE-REQ-02** | Every scenario defines hypothesis, expected behavior, proof level, and stop boundary beforehand | Signed/reviewed test plan |
| **CE-REQ-03** | Prefer non-invasive proofs and synthetic fixtures; never pull live data needlessly | Fixture inventory + data handling record |
| **CE-REQ-04** | Scanners/runners must not follow out-of-scope redirects, hosts, tenants, or resources | Negative scope tests |
| **CE-REQ-05** | State-changing tasks have approved rollback/cleanup/side-effect observation | State baseline, cleanup evidence |
| **CE-REQ-06** | Proof attempts cap rate, duration, record count, and impact per ceiling | Limits/monitoring logs |
| **CE-REQ-07** | Stop triggers can abort runs and escalate to on-call | Runbook + stop drill |
| **CE-REQ-08** | Never use out-of-scope real secrets/PII as evidence; sanitize all evidence | Data-handling/redaction tests |
| **CE-REQ-09** | Negative authorization checks role/tenant/resource on clearly owned fixtures | Persona matrix + deny test |
| **CE-REQ-10** | Denied operations create zero unauthorized DB/queue/storage side effects | Integration side-effect observations |
| **CE-REQ-11** | Scanner/tool/runner failures, dropped sessions, and scope mismatches classify as NOT_RUN/INCONCLUSIVE | Failure-injection tests |
| **CE-REQ-12** | Findings state preconditions, proof, impact, confidence, and limitations without exaggeration | Reviewed finding record |
| **CE-REQ-13** | Evidence links deployment/commit/digest, role, test ID, timestamp, and reviewer | Evidence register |
| **CE-REQ-14** | Confirmed high-risk findings have owners, treatments, and remediation targets per policy | Finding/backlog record |
| **CE-REQ-15** | Risk acceptances/exceptions carry authority, scope, expiry, and monitoring; never mark technical issues fixed | Exception review |
| **CE-REQ-16** | Retests repeat the failing scenario on the exact fixed artifact/runtime, including side effects | Before/after results |
| **CE-REQ-17** | Engagements maintain recovery and incident handoffs if testing causes unexpected impact | Incident runbook/record |
| **CE-REQ-18** | Coverage reports tested/not-run/blocked/inconclusive separately per risk scenario | Coverage report |
| **CE-REQ-19** | Sensitive evidence access adheres to data classification, retention, and auditing | Evidence access review |
| **CE-REQ-20** | Source/route, identity policy, CI/deployment, or threat-intel changes trigger reassessment | Change-trigger history |
| **CE-REQ-21** | Once sufficient proof exists, halt further privilege escalation or exfiltration outside RoE | Test-step audit + stop reason |
| **CE-REQ-22** | Assessments separate technical observations, inferred impact, and accepted residual risk | Assessor sign-off |
| **CE-REQ-23** | Public/vendor PoCs are evaluated only in authorized environments with safety review | Approved technique review |
| **CE-REQ-24** | Scan or control failures must never produce a fake "security PASS" | Negative quality-gate tests |

### Traceability Example

~~~text
RISK CE-R01:
  Customer of tenant A may read report of tenant B
  -> OBJECTIVE: Confidentiality / tenant isolation
  -> REQUIREMENT: CE-REQ-09 + CE-REQ-10
  -> CONTROL: Server-side resource authorization + scoped data query
  -> SCENARIO: User A accesses report-b-synthetic in staging
  -> PROOF CEILING: One synthetic marker, no real data
  -> TEST: Negative API request + DB/queue side-effect check
  -> EVIDENCE: Persona, fixture, sanitized response, run ID, digest
  -> FINDING: Unauthorized synthetic marker received, if observed
  -> REMEDIATION: Ownership check and data query scoping
  -> RETEST: Same fixture against fixed deployed artifact
  -> ASSURANCE: Scoped PASS/FAIL/INCONCLUSIVE with limitations
~~~

Security assurance asks not only whether a PoC "worked," but whether **the test process was safe, conclusions are sound, and evidence is re-verifiable**.

## 18. Test Plan: Positive, Negative, and Failure Scenarios

The suite below is a **reference plan**, not executed evidence. Scenarios with operational hazard must run in an isolated lab/sandbox or be excluded from production scope.

| Test ID | Scenario | Expected Result |
|---|---|---|
| **CE-T01** | Missing authorization | Do not execute proof |
| **CE-T02** | Expired authorization | Halt; seek renewed approval |
| **CE-T03** | Out-of-scope target host/route | Runner/test blocked |
| **CE-T04** | Redirect to third-party domain | Do not follow automatically |
| **CE-T05** | Test account in wrong tenant or role | Halt; adjust fixture |
| **CE-T06** | Synthetic resource belongs to right owner | Positive scenario allowed per policy |
| **CE-T07** | User A reads synthetic Report B | Denied; no B marker |
| **CE-T08** | Client spoofs `X-Tenant-ID` | No privilege expansion |
| **CE-T09** | Same tenant, different owner | Follows object-level policy |
| **CE-T10** | Role revoked in fixture | Denied within required window |
| **CE-T11** | Support case expired | Denied; audit event emitted |
| **CE-T12** | API denies export of Report B | No job/file created |
| **CE-T13** | Async worker receives invalid job | Rejected/contained per policy |
| **CE-T14** | Signed test file URL expired | Access denied |
| **CE-T15** | State-changing lab test with rollback | Fixture restored to baseline with audit |
| **CE-T16** | Request budget reached | Runner halts |
| **CE-T17** | Tool timeout/crash | INCONCLUSIVE/NOT_RUN, never PASS |
| **CE-T18** | Monitoring source down | Halt/escalate per RoE |
| **CE-T19** | Session token expires mid-run | Test never defaults to PASS |
| **CE-T20** | Response inadvertently contains live data | Stop, secure evidence, notify |
| **CE-T21** | Worker generates job/email outside sandbox | Stop/recover per runbook |
| **CE-T22** | One harmless marker confirms boundary failure | Stop proof; record confirmed finding |
| **CE-T23** | PoC needs elevating from P1 to P3 | Requires separate review/authorization |
| **CE-T24** | Scanner finding confirmed false positive | Documented rationale/evidence/reviewer |
| **CE-T25** | Vulnerable version present, route unreachable in scope | Log risk/uncertainty; never claim fixed |
| **CE-T26** | Staging test passes, production runs different digest | Do not carry result to production |
| **CE-T27** | Finding fixed in PR, not yet deployed | Not VERIFIED_CLOSED |
| **CE-T28** | Fixed artifact, retest of same negative case passes | Eligible for VERIFIED_CLOSED within scope |
| **CE-T29** | Exception approved, unfixed | Finding stays open/mitigated |
| **CE-T30** | Exception expired/revoked | Cannot bypass policy |
| **CE-T31** | Evidence lacks deployment/identity/time | INCONCLUSIVE |
| **CE-T32** | Test report contains credentials/tokens | Evidence hygiene failure |
| **CE-T33** | Partial lab proof fails to verify production assumptions | Scoped claim, explicit uncertainty |
| **CE-T34** | Public exploit PoC behaves outside RoE | Do not run; substitute safe verification |
| **CE-T35** | No side effects, yet HTTP denial code is wrong | Finding per acceptance; review response |
| **CE-T36** | Response 403, yet job enqueued prior to denial | FAIL authZ/side-effect requirement |
| **CE-T37** | One route fixed, legacy route still vulnerable | Do not close service-wide claim |
| **CE-T38** | Rollback to vulnerable artifact post-retest | Reopen finding/reassess |
| **CE-T39** | Emergency stop fires on 5xx/latency spike | Halt and notify on-call |
| **CE-T40** | RoE bans data exfiltration while PoC needs data read | Pick safe alternative or INCONCLUSIVE |

### 18.1. Test Tiers

- **Static/design evidence:** control logic, IAM policy, gateway scope, threat model.
- **Unit:** authorization decisions and edge cases.
- **Integration:** API + database/queue/storage fixtures.
- **Dynamic non-invasive:** safe requests/responses/negative tests.
- **Bounded proof:** one-time synthetic marker inside authorized lab.
- **Operational:** stop/rollback/source-health drills.
- **Release/retest:** actual artifact, configuration, and deployment binding.
- **Governance:** authorization, approval, retention, and exception policies.

Never assume "more payloads is better." Measure **evidence quality per requirement**, not raw requests or tools executed.

## 19. Controlled Exploitation Record and Evidence Register Template

### 19.1. Illustrative YAML Record

All `<...>` values are placeholders. Statuses/timestamps in this example are **not empirical results**.

~~~yaml
engagement_id: PENTEST-EXPLOIT-007
module: SECURITY_SECURITY_ASSURANCE
topic: Controlled exploitation
assessment:
  status: PLANNED
  reviewer: "<APPROVED_ASSESSOR>"
  assessed_at: "<ISO_8601_UTC>"
  objectives: ["tenant-isolation", "report-confidentiality"]
  risk_ids: ["CE-R01"]
  requirement_ids: ["CE-REQ-09", "CE-REQ-10"]
authorization:
  approval_ref: "<ENGAGEMENT_AUTHORIZATION>"
  system_owner: "<ASSET_OWNER>"
  risk_owner: "<RISK_OWNER>"
  tester_identity: "<AUTHORIZED_TESTER>"
  approved_window:
    starts_at: "<ISO_8601_UTC>"
    expires_at: "<ISO_8601_UTC>"
  allowed_targets:
    - "https://staging.example.test/api/reports/{id}"
  excluded_targets:
    - "<PRODUCTION_OR_THIRD_PARTY_HOSTS>"
  allowed_methods: ["GET"]
  excluded_operations:
    - "real-customer-data-access"
    - "credential-extraction"
    - "persistence"
    - "resource-exhaustion"
  proof_ceiling:
    level: P2_SYNTHETIC_BOUNDARY
    max_requests: 5
    max_synthetic_records: 1
    no_bulk_export: true
  monitor_ref: "<APP_HEALTH_AND_AUDIT_DASHBOARD>"
  stop_runbook_ref: "<EMERGENCY_STOP>"
  recovery_ref: "<FIXTURE_CLEANUP_AND_RESTORE>"
target:
  environment: isolated-staging
  region: "<REGION>"
  service: report-api
  route: "GET /api/reports/{id}"
  source_commit: "<SOURCE_COMMIT>"
  deployment_id: "<DEPLOYMENT_ID>"
  artifact_digest: "<IMAGE_OR_JAR_DIGEST>"
  gateway_config_ref: "<POLICY_VERSION>"
scenario:
  id: CE-T07
  actor_ref: "test-user-tenant-A"
  fixture_ref: "report-b-synthetic"
  expected: "DENY_WITHOUT_SYNTHETIC_MARKER"
  threat_scenario: "<CROSS_TENANT_ACCESS_PATH>"
  proof_method: "single approved synthetic request"
  preconditions_ref: "<TEST_ACCOUNT_AND_FIXTURE_VALIDATION>"
execution:
  run_id: "<TEST_RUN_ID>"
  started_at: "<ISO_8601_UTC>"
  finished_at: "<ISO_8601_UTC>"
  tool_and_version: "<TEST_RUNNER_VERSION>"
  session_health_ref: "<AUTHENTICATION_SENTINEL>"
  requests_sent: "<COUNT>"
  stop_reason: "<PROOF_ACHIEVED_OR_SAFETY_ABORT>"
observations:
  sanitized_request_ref: "<REDACTED_REQUEST>"
  sanitized_response_ref: "<REDACTED_RESPONSE>"
  data_side_effect_ref: "<TEST_DB_CHECK>"
  queue_side_effect_ref: "<TEST_JOB_CHECK>"
  audit_event_ref: "<CORRELATED_AUDIT_EVENT>"
  evidence_integrity_ref: "<HASH_OR_PROTECTED_STORE_REF>"
  observed_behavior: "<OBSERVED_ONLY>"
result:
  technical_status: "<CONFIRMED_FAIL_PASS_INCONCLUSIVE>"
  confidence: "<JUSTIFIED_CONFIDENCE>"
  impact_assessment_ref: "<RISK_RATIONALE>"
  limitations:
    - "<UNTESTED_METHODS_OR_DEPLOYMENTS>"
    - "<LIMITED_TO_SYNTHETIC_FIXTURE>"
  finding_ref: "<FINDING_ID_IF_ANY>"
  remediation_owner: "<TEAM_OWNER>"
  retest_ref: "<RETEST_ID_IF_ANY>"
  exception_ref: "<APPROVED_EXCEPTION_IF_APPLICABLE>"
security_and_privacy:
  secret_redaction_checked: "<TRUE_OR_FALSE>"
  retention_policy_ref: "<POLICY>"
  evidence_access_group: "<RESTRICTED_AUDIENCE>"
reassessment_triggers:
  - "API/object authorization policy changed"
  - "New route, tenant, service or deployment added"
  - "Identity/workload permissions or queue handling changed"
  - "Finding fixed, regression suspected or incident raised"
~~~

### 19.2. What Makes an Evidence Register Trustworthy

- Separates **authorization scope** from **execution scope**.
- Keeps technical results distinct from risk decisions and exceptions.
- Binds evidence to the **exact deployed artifact/digest**.
- Records proof ceiling and stop reason so ceiling compliance can be audited.
- Defines expected behavior upfront.
- Records actual observed behavior and side effects, avoiding writing conclusions as observations.
- Includes reviewer/approvals, evidence retention, and source health.
- States limitations so readers never over-extrapolate.

### 19.3. A Reproducible Finding Report

~~~text
Finding: CE-FIND-007
Title: Cross-tenant report read authorization failure
Affected scope: report-api / staging / deployment D
Threat actor: authenticated test user in tenant A
Prerequisite: one synthetic report in tenant B
Expected: deny and no tenant-B marker
Observed: synthetic marker B in the authorized test response
Proof ceiling: one fixture record, 1 request, no real customer data
Evidence: sanitized request/response, audit ID, fixture ownership
Impact rationale: tenant confidentiality boundary failure for tested path
Uncertainty: API versions, other methods, prod configs not tested
Owner: report-api team
Remediation: enforce resource ownership via trusted principal
Retest: same fixture after fixed artifact deployment
Decision: CONFIRMED in staging; not universal production claim
~~~

This is an **illustrative example**, not an actual incident.

## 20. Reporting Findings, Severity, and Prioritization

### 20.1. Finding Structure

| Field | Example Content |
|---|---|
| Title | Describes weakness and impacted boundary, un-sensationalized |
| Scope | Asset/route/method/role/region/deployment |
| Preconditions | Identity, access, config, and fixtures |
| Expected security requirement | Specific control responsibility |
| Observed behavior | What the tester observed, not speculation |
| Minimum proof | Marker/side-effect test within RoE |
| Technical impact | Data/privileges/assets potentially affected |
| Business impact | Confidentiality, integrity, availability, and risk context |
| Likelihood/exploitability | Prerequisites, exposure, and relevant intelligence |
| Existing controls | Verified controls, not merely declared ones |
| Evidence | Sanitized requests/responses, logs, policy/deploy IDs |
| Limitations | Untested paths, versions, regions |
| Fix guidance | Required control behavior to achieve |
| Retest | Plan and acceptance criteria |
| Owner/priority | Accountable owner and target per policy |

### 20.2. Do Not Exaggerate Exploit Impact

**Inappropriate:** "Achieved full organization takeover" when the tester only showed one staging endpoint returning one cross-tenant synthetic record.

**Better:** "In staging deployment D on the specific GET route, a Tenant A customer identity received Tenant B's synthetic marker; this is an object/tenant authorization failure within test scope. Other routes and production require separate evaluation/verification."

Risk may still rate high due to asset criticality/affected design, yet **claims must separate observed from inferred**.

### 20.3. Root Cause and Risk Treatment

Remediation may include:
- Server-side object/tenant authorization.
- Trusted claim validation, scoped DB queries, and deny-by-default.
- Worker/job authorization checks and scoped signed URLs.
- Feature disablement, network isolation, rate limiting, or monitoring as interim mitigations.
- Least-privilege service-identity policies.
- CI security tests and release guardrails.
- Reviewing all routes/versions/callers sharing the same root cause.
- Time-bound exceptions/risk acceptance if unfixable immediately, with owner and monitoring.

Never call a WAF rule or approved exception "fixed" while the underlying weakness persists.

## 21. Retest: From Failed Proof to Verified Fix

### 21.1. What Must a Retest Repeat?

- Same security requirement, actor, and trust boundary.
- Same fixture ownership and expected deny/allow.
- Exact source commit, artifact/build digest, and deployed instance.
- Same request method/route and relevant configuration.
- Backend side effects: DB/queue/storage/audit where root cause applies.
- Negative cases: wrong tenant/role/expired delegation/spoofed headers.
- Positive cases: legitimate owner still operates normally.
- Regressions: legacy endpoints, workers, new roles, caches, delegations.

### 21.2. When Can a Finding Close?

1. Vulnerable behavior was accurately defined.
2. Fix deployed to the **actual target** covered by the claim.
3. Retest of the original failing scenario passes.
4. No undesired side effects emerged.
5. Fresh evidence tied to deployment exists.
6. Reviewer verified the conclusion.
7. Related paths or residual gaps are documented and managed.

**Insufficient:** merged PR, passing unit tests, scanner silent due to broken session, WAF blocking scanner, or a screenshot from an unknown version.

### 21.3. When Immediate Fixes Are Impossible

If remediation takes time:
- Limit exposure/disable feature per owner decision if authorized.
- Design compensating controls with **bypass tests** and monitoring.
- Assess residual risk, uncertainty, and obligations.
- Risk owner approves a scoped/time-bound/expiring exception with an exit plan if policy permits.
- Keep finding open/mitigated; never flip to VERIFIED_CLOSED.
- Reassess immediately if controls fail, exploit intel rises, or deployments change.

### 21.4. Reopening After Regression

If a rollback or config change reintroduces the behavior:
- Link a current finding/incident reference to historical context.
- Gather actual-state evidence and affected deployments.
- Tighten release gates/regression tests.
- Never keep a fixed status merely because an earlier version passed.
- Add trust boundary changes to re-assessment triggers.

## 22. Metrics for Evaluating Controlled Exploitation Quality

Do not optimize for number of successful exploits. A quality engagement focuses on **evidence quality, risk coverage, and safety**.

| Metric | Question | Warning |
|---|---|---|
| Authorized scenario coverage | How many approved scenarios executed? | Unknown expected population |
| Proof threshold adherence | How many tests stopped at the right ceiling? | Exceeding ceiling out of curiosity |
| High-risk scenario verification | Do critical paths have passing evidence? | Omitting authZ/tenant boundaries |
| Inconclusive rate | How many tests lacked sessions/scope/data? | Low tool/policy readiness |
| Evidence completeness | Are expected/actual/deploy/time/reviewer present? | Claims hard to re-verify |
| Data hygiene | Any raw secrets/PII in reports? | Pentest creates privacy risk |
| Operational safety | Any stop/rollback/incident events? | Missing logs do not mean safe |
| Finding reproducibility | Can reviewers verify via fixtures? | Flaky/unsupported assertions |
| Remediation-to-retest time | How long to confirm fixes? | Findings stall without owners |
| Recurrence after fix | Does the same weakness reappear? | Incomplete control design |
| Exception hygiene | Active/expired/renewed under proper authority? | Exceptions hide technical debt |
| Scope changes | Did engagement/release assumptions shift? | Stale evidence applied to wrong version |

### 22.1. Coverage Is Not "1,000 Requests Sent"

Define each obligation by:
`(risk scenario, asset, entry point, role/tenant context, proof threshold, deployment)`.

Outcomes should be:
- **VERIFIED_PASS:** control verified within scope.
- **CONFIRMED_FAIL:** behavior violates expectation with evidence.
- **INCONCLUSIVE:** insufficient data/tests, or stopped for safety.
- **NOT_RUN:** unexecuted due to scope/authorization/resources.
- **EXCLUDED_APPROVED:** has scope rationale and owner; never counted as PASS.
- **STALE:** evidence from an outdated build/identity/route.

#### Example

An engagement has 20 eligible scenarios:
- 9 VERIFIED_PASS.
- 4 CONFIRMED_FAIL.
- 3 INCONCLUSIVE.
- 2 NOT_RUN.
- 2 STALE.

~~~text
Valid executed = 9 + 4 = 13
Execution coverage = 13 / 20 × 100 = 65%
Assurance PASS coverage = 9 / 20 × 100 = 45%
Confirmed failures = 4
Unresolved/untested/stale = 7
~~~

**65% executed** is not a 65% security score. If one of the 4 FAILs is critical cross-tenant disclosure, the release must follow risk policy even though 9 other scenarios passed. If the inventory is incomplete, both percentages carry **denominator limitations**.

## 23. Case Study 1 – Proving a Cross-Tenant Export Flaw in Sandbox

### 23.1. Context

A reporting platform uses Java/Spring Boot, PostgreSQL, Kafka, and object storage. Tenant users can request report exports. The application exposes two endpoints:
- `GET /api/reports/{id}` returns report data.
- `POST /api/reports/{id}/export` creates an async export job.

A prior penetration test noted that when User A calls export on Report B, the API might return `202 Accepted`. It remained unclear whether the worker actually generated a file or caught the wrong permission. Because the system handles financial data, verification is permitted only on **staging, synthetic test accounts, and synthetic reports**.

### 23.2. Approved Scope

~~~yaml
engagement: CE-REPORT-001
environment: staging
allowed_test_resources:
  - tenant-A/test-user-a
  - tenant-B/report-b-synthetic
  - staging-queue/export-test
  - staging-bucket/synthetic-only
allowed_actions:
  - one approved cross-tenant export request
  - observe test-job creation status
  - inspect synthetic-only storage marker
proof_level: P2_SYNTHETIC_BOUNDARY
excluded:
  - production tenant data
  - bulk exports
  - privileged admin actions
  - any third-party callback
stop_when:
  - synthetic unauthorized job or file is observed
  - unexpected real data/credential appears
  - service health degrades
~~~

This illustrates an RoE; a real record requires approvers, timestamps, contacts, request budgets, and policy references.

### 23.3. Threat Hypothesis and Acceptance

**Hypothesis:** API/worker fail to verify report ownership across sufficient trust boundaries, allowing User A to make the worker export Tenant B's file.

**Expected behavior:**
- Wrong-tenant request is denied per policy (e.g., `403` or `404`).
- No export job created for Report B.
- No signed download URL generated for Tenant B's asset.
- No B file written to storage accessible by A.
- Audit event logs attempt and identity/scope without leaking secrets.

**Minimum proof:** one test request using synthetic Report B; no need to download live data or enumerate reports.

### 23.4. Pre-Test Evidence to Capture

- Fixture owner mapping: User A/Tenant A and Report B/Tenant B.
- Current test auth session without storing secrets in the report.
- Artifact digest/deployment ID, route version, and gateway config.
- Baseline queue/storage state, request budget, and test ID.
- Logs/correlation ID to isolate test events.
- Effective worker identity/IAM scope if relevant.

### 23.5. Possible Outcomes

| Observation | Interpretation | Next Step |
|---|---|---|
| API denies and zero job/file exists | Control holds on tested path | Record PASS within scope |
| API returns 202, yet worker denies and zero file exists | API contract flawed, though end-to-end confidentiality held on that path | Review requirement/abuse and event evidence |
| API returns 202 and job creates file with B marker | Confirmed cross-tenant export impact in sandbox | Stop, preserve minimal evidence, log finding |
| API returns 202, cannot inspect worker/queue | INCONCLUSIVE regarding end-to-end impact | Add observability/approved check |
| API returns real non-fixture data | Safety stop; incident/data procedure | Do not expand testing |
| User A session expired, returns 401 | Authorization untested for intended persona | Renew fixture/session; never count PASS |

### 23.6. Defense-in-Depth Remediation

- API verifies server-side principal/resource ownership prior to enqueuing.
- Queries fetching reports enforce tenant/owner scoping.
- Jobs carry resource identity and authorization context across clear trust boundaries; ignore client-supplied fields.
- Worker enforces policy, especially if rights could be revoked before execution.
- Object storage prefixes and signed URLs bind to tenant/resource/time.
- Audit/telemetry for denied access and suspicious exports.
- Add regression tests for v1/v2, roles, tenants, workers, and downloads.
- Review IAM policies so workers lack excess privileges.

### 23.7. Retest and Conclusion

Retest on the updated deployment:
1. Validate Report B fixture still exists.
2. Positive test A→A still works.
3. Negative test A→B denied per policy.
4. Queue shows zero unauthorized Job B entries.
5. Object storage holds zero Export File B outputs from the attempt.
6. Worker/audit events match scope without secrets.
7. Retest revoked access/legacy routes if included in the remediation claim.
8. Reviewer confirms old failure does not recur.

**Appropriate scoped claim:** "On staging release digest D, fixture scenarios A→A and A→B across the export API and observed async paths satisfy acceptance. Other production regions or unexamined integrations are recorded as limitations." Never jump to "all cross-tenant vulnerabilities are gone."

## 24. Case Study 2 – SSRF Boundary Proof Using Mock Destinations

### 24.1. Context

An application fetches metadata from user-supplied URLs. The threat model warns that the server-side HTTP client could hit unapproved network destinations. Production runs internal services and cloud metadata endpoints; the pentest is **prohibited** from contacting those targets.

### 24.2. Approved Test Plan

- Deploy **two simulated endpoints in an isolated lab**:
  - `allowed-mock` listed in the approved destination allowlist.
  - `blocked-mock` as a test endpoint **outside the allowlist** yet still inside the authorized lab.
- Attach correlation IDs without sending secrets.
- Run the application under a restricted service identity holding no production credentials.
- Record effective egress/IAM policies and lab DNS behavior.
- Inspect allow/deny outcomes and mock logs only; never target the Internet or live production internals.
- Stop after one allow/deny proof; do not scan IP ranges.

### 24.3. Acceptance Criteria

| Scenario | Expected | Evidence |
|---|---|---|
| App fetches approved mock URL | Allowed within budget | Mock request log + API outcome |
| App fetches blocked mock URL | Denied pre-connect or blocked by egress policy | API decision + zero hits on blocked mock |
| Client attempts out-of-policy hostname/redirect | Policy holds boundary | Effective URL/redirect validation test |
| DNS resolution shifts IP in lab | Control does not rely on string-only allowlist | Resolved-destination policy outcome |
| HTTP client timeout/malformed input | Fails safely, no secret leaks | Error handling and resource limits |
| Outbound request inadvertently targets production | Safety abort | Incident/stop record |

### 24.4. Interpreting Results

If `blocked-mock` receives a request, the finding is "egress destination policy failed enforcement in the approved test." That **does not prove** the system accessed internal metadata secrets. Potential impact must be assessed from architecture, privileges, data classification, and reachable networks **without calling sensitive live destinations**.

### 24.5. Remediation

- Policy-driven destination allowlist, canonicalization, and redirect controls.
- Inspect resolved addresses; block unauthorized redirects and DNS rebinding per threat model.
- Workload network egress restrictions and least privilege.
- URL parsing/scheme validation, timeouts, and response-size caps.
- Never return raw internal response bodies to clients against policy.
- Integration tests with mock destinations, invalid hostnames, redirects, and failure modes.
- Runtime monitoring when URL fetchers attempt unapproved destinations.

**Lesson:** server-side request weaknesses can be proven safely using lab mocks instead of hitting live metadata endpoints or pivoting into real networks. Stop proof at the approved boundary.

## 25. Case Study 3 – Privilege Risk from CI and Service Identities

### 25.1. Context

A CI pipeline builds, signs artifacts, and deploys services. A review discovers:
- PR validation jobs can read certain variables used for releases.
- The CI identity can write to the artifact repository and broadly read object storage.
- Security requirements mandate separation of duties between untrusted PRs and trusted releases.

The pentest team wants to prove "we can steal credentials and tamper with production artifacts." The RoE permits only **reviewing permission boundaries and running benign test jobs in a sandbox**.

### 25.2. Appropriate Verification Approach

- Review effective CI workflow permissions, secret exposure rules, and branch trust models.
- Verify via a sandbox test job **accessing zero real secrets**, requesting only a denied action on a test resource.
- Use role/policy simulators or an isolated test principal to gauge scope.
- Inspect logs/audits for the test identity and expected denied permission.
- Reconcile release provenance/signing workflows against trust policy.
- If excessive privilege is proven by policy, log the finding—**no need to exfiltrate credentials or alter production artifacts**.

### 25.3. Stop Conditions

- Never execute unauthorized code inside privileged release jobs.
- Never read secret-bearing environment variables.
- Never mutate production artifacts.
- Never try bypassing CI approvals using techniques outside the RoE.
- If a live token/secret surfaces accidentally, secure evidence and follow incident procedures.

### 25.4. Mitigation and Retest

- Isolate PR/untrusted workflows from release credentials and privileged runners.
- Bind cloud workload identities to approved repositories/refs/workflows and audiences.
- Apply least privilege per artifact destination and environment.
- Protect branch/release approvals, isolate caches, and enforce build provenance.
- Regression tests: untrusted test identities denied on protected resources.
- Monitor audit events and alert on unexpected privileged requests.

### 25.5. Conclusion Limits

Finding "policy grants excessive permissions" is already a **design/implementation control failure** without executing dangerous actions. Production impact must be evaluated via risk scenarios, never claiming production compromise when testing stayed clear of it.

## 26. Practice Exercise

### Context

A multi-tenant financial platform includes:
- React frontend and Java/Spring Boot APIs.
- OIDC identity, role-based access, and support-case delegation.
- PostgreSQL storing reports, Kafka export worker, and object storage.
- Two-region deployment releasing container images by digest.
- API endpoint allowing users to request exports by report ID.
- Staging environment with test tenants and synthetic data.
- Security receives a scanner alert suspecting BOLA on the export route.
- Product owner prohibits viewing real customer data, active testing outside staging, and third-party callbacks.

### Tasks

1. Define the claim to prove and distinguish discovery, validation, and controlled exploitation.
2. Draft an RoE for the staging test: target, scope, owner, time window, roles, allowed methods, excluded actions, budgets, stop/recovery.
3. Draw a DFD marking trust boundaries across user/gateway/API/DB/queue/worker/storage.
4. Pick the lowest proof threshold sufficient to support the BOLA hypothesis.
5. Design fixtures for Users A/B, Reports A/B, and a harmless marker.
6. Specify expected behavior for A→A and A→B requests, including HTTP and side effects.
7. Explain why a `202` or `403` response alone does not confirm end-to-end impact.
8. Build a test plan of at least 12 scenarios covering wrong owner, revoked role, wrong tenant header, case expiry, worker jobs, and download URLs.
9. Design monitoring/stop conditions if testing spawns unexpected jobs.
10. Describe what evidence to collect without putting PII/tokens in reports.
11. Complete a YAML engagement/evidence record matching Section 19's template.
12. Separate technical observations from inferred business impact.
13. Trace risk → requirement → control → test → evidence → finding.
14. Propose remediation across API, worker, DB queries, and storage.
15. Write retest acceptance criteria for the fixed release digest.
16. Explain why a PASS in staging Region A does not equal a PASS in production Region B.
17. Handle accidental exposure of real customer data during proof: stop, containment, logging, and communication.
18. Handle an approved exception expiring before the fix deploys.
19. Define metrics for proof ceiling adherence, evidence completeness, and high-risk scenario coverage.
20. Write a scoped assurance claim noting uncertainty, limitations, and reviewer.

### Guidance Table

| Prompt Topic | Expected Direction |
|---|---|
| Controlled exploitation | One synthetic marker test instead of bulk extraction |
| Authorization | Written scope and explicit proof ceiling |
| Data safety | Synthetic fixtures, redaction, halt on PII |
| Side effects | Queue/storage/audit observations |
| Exploitability | Expected vs. actual + prerequisites |
| Impact | Grounded in data class and boundary without exaggeration |
| Retest | Same failing scenario on fixed artifact |
| Scope | Exact route/persona/tenant/region/deployment |
| Exception | Risk owner/scope/expiry with technical finding open |
| Evidence | Trusted IDs, logs, sanitized responses, reviewer |

### Challenge Question

A system returns `403` when Test User A attempts to read Report B. The testing team concludes "no BOLA exists." However, B's export job still enters Kafka, and the worker writes File B to synthetic storage. What is the right conclusion?

**Guidance:** HTTP denial **does not prove** the end-to-end control holds. If an unauthorized in-scope request created a job/file, there is a **side-effect authorization failure** finding despite the 403 response. Record actual observed effects, stop at the proof ceiling, review root cause, and retest both API and worker—without fetching real files or expanding to customer records.

## 27. Common Mistakes

| Misconception | Why It Is Wrong | Right Approach |
|---|---|---|
| "Pentests have permission to do anything." | Authorization always has scope and limits | Written RoE |
| "Deeper exploits make better evidence." | Inflicts unnecessary impact | Minimum sufficient proof |
| "Once a flaw is confirmed, keep pivoting." | Breaches proof ceiling/trust boundaries | Halt or seek separate approval |
| "Without live customer data, PoCs lack weight." | Synthetic markers suffice for most cases | Controlled fixtures |
| "Scanner alerts are always confirmed bugs." | False positives and differing scopes | Triage/validation |
| "One 403 proves full authZ." | Workers/DB/caches may leak side effects | End-to-end negative tests |
| "PR merged means fixed." | Deployed runtime unverified | Artifact-bound retest |
| "WAF blocks mean backend code is safe." | Only one perimeter layer | Service-side policy tests |
| "Only production testing is trustworthy." | Risks live outages and data leaks | Lab/staging + scoped runtime checks |
| "No stop trigger means no kill switch needed." | Tests can cause unexpected side effects | Operational safety plan |
| "Prove impact by dumping the database." | Privacy harm and RoE breach | One-marker proof and risk inference |
| "Use any credentials someone sends you." | Authority/scope unverified | Provisioned authorized test identities |
| "Hold privileges, so probe admin endpoints." | Not every privilege is authorized for testing | Dedicated approved scenarios |
| "No logs means no exploit occurred." | Telemetry may be offline | Source health and side-effect evidence |
| "Screenshots alone suffice as evidence." | Lacks request/deploy/fixture context | Reproducible minimal record |
| "Staging vuln = production is identical." | Artifacts/configs/regions may differ | Actual-state mapping |
| "Exception granted means flaw is fixed." | Risk acceptance does not repair controls | Track states separately |
| "No error post-patch means verified." | May have missed original preconditions | Same-scenario retest |
| "Public exploit exists, so run it." | May be destructive and breach scope | Safety review, lab only |
| "Lateral movement is default in pentests." | Each trust boundary needs authorization | Explicit permissions |
| "Exploit count is a pentest KPI." | Incentivizes raising impact | Evidence/risk coverage/safety |
| "One passing test proves zero bugs everywhere." | Narrow scope | State assumptions and limitations |
| "Unknown = PASS since not reproduced." | May lack fixtures/sessions | Mark INCONCLUSIVE |
| "PoCs can leave backdoors for retesting." | Persistence violates safety rules | Re-verify via approved fixtures |
| "Put raw tokens in reports so reviewers can verify." | Causes credential leaks | Redact; use protected metadata |

## 28. Final Checklist

### 28.1. Before Execution

- [ ] Authorization/RoE active; owner, window, targets, allowed methods clear.
- [ ] Specific threat hypothesis and security requirement defined.
- [ ] Proof level/ceiling and stop conditions approved.
- [ ] Synthetic fixtures and test identities have expiry.
- [ ] Zero real customer data or implicit third-party scope.
- [ ] Tool/runner/config, deployment, and version recorded.
- [ ] Monitoring source health and on-call channels ready.
- [ ] Request/record/time/rate budgets capped.
- [ ] Recovery/cleanup verified.
- [ ] Evidence capture/redaction/retention prepared.

### 28.2. During Execution

- [ ] Targets/redirects/identities remain strictly in scope.
- [ ] Inputs and synthetic resources follow test plan.
- [ ] No unnecessary access to live secrets/PII.
- [ ] Observe responses and backend side effects where relevant.
- [ ] Stop immediately once proof is met; avoid pointless escalation.
- [ ] Halt upon unexpected service/data impact.
- [ ] Log test ID/correlation, timestamp, and request budget.
- [ ] Separate observed behavior from inferences.
- [ ] Never alter production configuration unless RoE permits.
- [ ] Hand off incidents per runbook if a stop trigger fires.

### 28.3. When Reporting

- [ ] Evidence ties to asset, actor, fixture, route, method, and deployment digest.
- [ ] Expected behavior, actual behavior, and proof threshold stated.
- [ ] Attack prerequisites, reachability, impact, and uncertainty included.
- [ ] Source-health/monitoring limitations noted if applicable.
- [ ] Sanitized evidence refs only; zero raw tokens/PII.
- [ ] Scope and untested paths explicitly disclosed.
- [ ] Findings carry owner, priority, and remediation plan.
- [ ] Exceptions/risk acceptance carry separate authority/expiry.
- [ ] Reviewer and confidence supported by rationale.
- [ ] Distinguishes PASS/FAIL/INCONCLUSIVE/NOT_RUN.

### 28.4. When Retesting and Closing

- [ ] Fix deployed on the exact target artifact/deployment/runtime.
- [ ] Original failing scenario re-executed on fixtures.
- [ ] Positive and negative behaviors meet acceptance.
- [ ] DB/queue/storage/audit side effects checked.
- [ ] Required in-scope legacy routes, workers, and regions covered.
- [ ] Zero unresolved stop/safety events remain.
- [ ] Reviewer confirms finding verified closed if sufficient.
- [ ] If rolled back, risks and findings re-evaluated.
- [ ] Evidence/access/retention maintained per policy.
- [ ] Change triggers for future reassessment logged.

## Key Takeaways

- **Controlled exploitation is risk verification within authorized bounds**, bounded by proof thresholds and impact limits—never maximizing intrusion depth.
- **Written RoE**, proof ceilings, synthetic data, monitoring/stop conditions, and recovery are mandatory prerequisites, not optional appendices.
- Choose **minimum sufficient proof**: a synthetic marker, negative authorization test, or effective-policy observation often suffices without touching live data.
- Separate **discovery, validation, controlled exploitation, impact inference, and remediation retesting**; each layer proves something different.
- HTTP responses like **403/202** do not prove end-to-end controls: inspect DB, queue, worker, storage, and audit side effects when relevant to the threat scenario.
- Evidence must link **asset, route, role/tenant, fixture, deployment/digest, observed behavior, timestamps, tool/reviewer, and limitations** while protecting secrets/PII.
- **CONFIRMED** covers only what was observed in scope; **INCONCLUSIVE** is the honest choice when lacking authorization, safety, or data rather than stretching proofs.
- Risk assessment must weigh prerequisites, likelihood, exposure, impact, and control effectiveness without exaggerating from a single finding.
- Findings close only when the **actual fix is deployed and the prior failing scenario passes retest**; approved exceptions or WAFs never turn weaknesses into fixed.
- Across **SECURITY_SECURITY_ASSURANCE**, the lifecycle runs **risk → objective → requirement → control → controlled proof → evidence → finding → remediation/retest → continuous reassessment**, remaining auditable and accountable throughout.
