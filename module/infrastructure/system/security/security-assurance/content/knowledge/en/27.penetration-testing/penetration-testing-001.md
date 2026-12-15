# What Is a Penetration Test? Penetration Testing in a Security Assurance Program

## 1. An Opening Scenario

A learning platform developed with Java/Spring Boot has implemented familiar safeguards: HTTPS, JWTs, role-based access checks, static analysis, library vulnerability scanning, and automated API testing. Before releasing a grade-report export feature, the team wants additional evidence that users cannot bypass these layers to obtain data from another school.

An **authorized** tester receives two fictitious instructor accounts belonging to two different tenants and a set of test data. They confirm that a Tenant A user cannot view Tenant B reports through the standard API path. Next, they test the asynchronous flow: the export report API returns `403`, yet a job is still created before the server performs the authorization check. If the worker trusts the job payload and generates the file, a neat "Forbidden" message at the HTTP layer does not guarantee the data is protected.

This scenario illustrates the purpose of **penetration testing (often called pentesting)**: not just testing individual controls in isolation, but **evaluating how an actor can exploit weaknesses or combine flawed conditions to bypass security objectives**—within authorized scope limits and safety controls.

Crucially, the test result is not merely a binary "hacked" or "not hacked." A quality pentest must specify:

- Which assets, behaviors, permissions, entry points, and conditions were tested.
- Which security objectives were proven or not proven.
- Which findings have supporting evidence, impact level, and exploitable conditions.
- Which areas were out of scope or left untested.
- What the engineering team needs to fix, who owns it, and how to retest.

In the **Penetration testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module, pentesting is treated as an **evidence-based security assurance activity**: connecting risk assessment, security requirements, and controls with empirical verification, audits, finding remediation, and continuous improvement across development and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Define a penetration test, its objectives, scope, and deliverables.
2. Distinguish pentesting from vulnerability scanning, SAST/DAST, security reviews, security audits, and red teaming.
3. Explain black-box, gray-box, and white-box models as well as common target types.
4. Describe an authorized pentest workflow, Rules of Engagement, and safety boundaries.
5. Explain how to formulate threat scenarios, validate hypotheses, and record evidence without causing unnecessary impact.
6. Read a pentest finding and analyze its root cause, severity, exploitability, business impact, and residual risk.
7. Design remediation, retesting, assurance claims, and post-pentest tracking.
8. Apply these concepts to a multi-tenant Java/Spring Boot application example.

## 2. Defining Penetration Testing

**Penetration testing** is a planned and authorized security assessment activity in which testers **simulate threat actor behaviors in a controlled manner** to determine whether a system, application, network, process, or combination thereof can be exploited to violate security objectives.

Three indispensable elements:

1. **Authorized:** permitted by the asset owner/legal authority; objectives, scope, and methods are defined beforehand.
2. **Goal-oriented:** testing is tied to security objectives and risk scenarios, rather than merely running tools to gather alert lists.
3. **Evidence-driven:** findings and conclusions are grounded in observed behavior, tested data, methodology, and limitations.

A pentest can evaluate **initial entry**, **control bypass**, **privilege escalation**, **unauthorized data access**, **movement across trust zones**, or **business impact**. It is not necessary to perform maximally dangerous actions to prove an issue. In many cases, minimal, non-destructive proof is sufficient to confirm a weakness.

### What a Pentest Does Not Automatically Prove

- Does not prove the system has **zero** vulnerabilities.
- Does not guarantee every attack path or every actor was tested.
- Does not replace secure design, patch management, threat modeling, or monitoring.
- Does not inherently test operational/incident response capabilities like a red-team exercise.
- Does not prove all security controls are effective simply because the tester failed to achieve the attack objective.
- Is not a blank check to scan or test outside the authorized scope.

**Valid conclusions must be bounded by scope, point in time, environment, methodology, and actual evidence.**

## 3. Why Do Organizations Need Pentests?

A system may contain reasonable protective layers yet still harbor flaws in how those layers interact.

| Issue | Example | How Can a Pentest Help? |
|---|---|---|
| **Authorization logic** | A learner swaps an ID to view someone else's results | Tests permissions by object, action, and tenant |
| **Flawed trust boundaries** | Gateway authenticates, but worker does not verify message origin | Evaluates multi-component bypass paths |
| **Misconfiguration** | An admin API is exposed on an unexpected route | Checks exposure and policy enforcement |
| **Chained minor flaws** | ID leak + missing tenant check + over-long file link TTL | Proves how combinations can produce significant impact |
| **Failure-mode behavior** | Auth service times out and application allows requests | Checks fail-safe/fail-closed behavior per policy |
| **Unmanaged resources** | Legacy API version remains active | Discovers shadow/deprecated attack surface |
| **Business logic flaws** | Submitting assignments or changing grades via invalid state transitions | Tests workflow security invariants |
| **Flawed design assumptions** | "Internal services don't need authorization" | Validates assumptions and trust boundaries |

A major benefit is **testing assumptions**: whether security controls actually exist, are properly configured, and function under conditions other than the "happy path."

### How Pentesting Serves Security Assurance

An example assurance claim:

> "An instructor can only export result reports for assigned classes within their authorized tenant."

A pentest can provide evidence by testing the API path, export job, worker, and file download permissions using synthetic accounts/resources across multiple tenants. If a flaw is found, the finding links back to the requirement/control and remediation plan. Once fixed, a retest can supply fresh evidence for the claim **within the tested scope**.

This linkage is what makes pentesting an ongoing assurance activity rather than an "annual hacker checkup."

## 4. Comparing Pentesting with Other Activities

| Activity | Primary Question | Strengths | Limitations |
|---|---|---|---|
| **Vulnerability scanning** | Which known weaknesses, versions, or suspicious configs do tools detect? | Fast, repeatable, broad coverage | False positives/negatives; lacks business context |
| **SAST** | Does source/bytecode contain suspicious patterns or data flows? | Early detection in SDLC | Does not fully reflect runtime configuration/behavior |
| **DAST** | How does the running application respond to test requests? | Observes HTTP/runtime paths | Requires auth and context setup; hard to infer ownership |
| **Security code/design review** | Do requirements, architecture, and code satisfy controls? | Deep contextual understanding | Does not by itself prove runtime operates correctly |
| **Pentest** | Can an in-scope actor exploit a weakness/chain to achieve impact? | Empirical, multi-layer, risk-linked testing | Bounded by time, access, and coverage |
| **Security audit** | Does the organization have evidence meeting declared standards, policies, and controls? | Traceability, accountability, independence | Compliance alone does not prove invulnerability |
| **Red teaming** | Can a simulated adversary achieve objectives under campaign conditions, and are detection/response effective? | Tests attack chains and defense/response capability | Objectives, scope, duration, and stealth typically differ from pentesting |
| **Bug bounty** | Can legitimate researchers find issues within program scope? | Diverse perspectives, continuous depending on program | Does not guarantee audit-grade coverage |

### Example: A Dependency with a CVE

SCA flags a Java library with an advisory. Vulnerability assessment verifies version, affectedness, exposure, and priority. A pentest can check whether a practical entry path exists to exploit the issue, **if that objective and method are authorized and necessary**. Not every CVE requires building a live exploit PoC; safe verification may stop at configuration evidence, execution-path analysis, and patch status.

### Pentest vs. Red Team: Differing Verification Goals

A web/API pentest typically has a **specific scope and produces technical findings for remediation**. A red team may simulate a campaign against an organization—testing detection, escalation, and response—sometimes with limited prior notice to defenders. However, contract labels vary across vendors; read the **objectives, constraints, deliverables, and Rules of Engagement**, not just the service label.

## 5. Types of Penetration Tests

### 5.1. By Level of Information Provided

| Model | What Does the Tester Typically Have? | Best Suited When | Limitations to Remember |
|---|---|---|---|
| **Black-box** | Minimal internal info, mainly authorized interfaces | Testing from an external actor's perspective | Easy to miss paths not discovered within limited time |
| **Gray-box** | Partial architecture, test accounts, roles, API specs, or test data | Targeted testing of authentication and role/tenant authorization | Does not necessarily cover all code and configs |
| **White-box** | Necessary source code, architecture, configs, accounts, logs, or ops guides | Deep evaluation of mechanisms, data paths, and trust boundaries | Full information still does not replace runtime testing |

The level of information provided does not equate to difficulty or quality. **Gray-box testing with multiple test identities and data fixtures is often more useful than pure black-box testing** when the goal is proving API tenant isolation.

### 5.2. By Actor Position

- **External:** starts from interfaces the organization exposes externally.
- **Internal:** simulates an actor already holding internal network access or an internal account within scope.
- **Authenticated:** evaluates behavior when the actor holds a specific account/role.
- **Unauthenticated:** tests boundaries with no identity.
- **Assumed breach:** assumes a provided foothold, focusing on post-compromise controls without performing initial entry.

In an application pentest, distinguish between an **unprivileged actor** and a **least-privileged authenticated actor**, as many data-exposure vulnerabilities arise after login.

### 5.3. By Target Type

| Target | Scope Examples |
|---|---|
| **Web application** | Browsers, sessions, cookies, CSRF, XSS, business logic |
| **API** | REST, GraphQL, gRPC, object/function/property authorization, webhooks |
| **Mobile application + backend** | App storage, token handling, policy-based pinning, backend APIs |
| **Network/infrastructure** | Server/service exposure, segmentation, remote management, host controls |
| **Cloud configuration** | IAM, storage, network exposure, workload identity, and cloud resources |
| **Container/Kubernetes** | Workload privileges, isolation, RBAC, image/deployment trust boundaries |
| **Identity and access** | Tokens/sessions, SSO integration, role transitions, privileged access |
| **Wireless/physical/human processes** | Only when explicitly authorized; subject to distinct safety and privacy constraints |

An "application pentest" does not automatically include entire networks, cloud accounts, or third-party providers. Scope must be written in terms of specific assets and access paths.

## 6. Legal, Ethical, and Safety Boundaries

**Pentesting strictly requires valid authorization.** Only use environments, accounts, resources, and techniques within the scope confirmed by an authorized entity.

### 6.1. Rules of Engagement (RoE)

**Rules of Engagement** define how the testing activity is conducted. A good RoE should document:

1. The organization and authorized individuals granting permission to test.
2. Points of contact, escalation paths, and mechanisms to verify tester identity.
3. In-scope targets, systems, hostnames, IPs, application IDs, tenants, and environments.
4. Systems, data, third parties, and timeframes that are **out of scope**.
5. Permitted and prohibited activity types (e.g., destructive testing, social engineering, physical access).
6. Time windows, request rates, concurrency, and resource limits.
7. Accounts, test data, credential storage/sharing rules, and cleanup procedures.
8. Handling procedures if real sensitive data or indicators of compromise are discovered.
9. Emergency stop conditions, on-call operations contacts, and recovery plans.
10. How test data is collected, protected, transferred, and deleted.
11. Reporting requirements, critical-finding notification priority, and timelines.

Being issued an API account must not be interpreted as permission to test every asset connected to that API. Scope must be explicit regarding **source systems, downstream services, accounts, data, and interaction methods**.

### 6.2. Actions Not to Take Without Explicit Agreement

- Testing that causes denial of service or heavy load on production.
- Modifying/deleting real data, exam grades, or user accounts.
- Unnecessarily extracting PII/secrets or copying sensitive data.
- Scanning third-party systems, vendors, other schools, or real out-of-scope tenants.
- Abusing credentials, sending phishing emails, or testing personnel without separate authorization.
- Establishing persistence, installing monitoring tools, or altering out-of-scope security configs.
- Disclosing findings or evidence before going through proper disclosure channels and approvals.

### 6.3. Minimal Sufficient Proof

Once a Tenant B record is observed being returned due to broken authorization, **there is no need to dump the entire database** to prove impact. Prefer a single test record, a redacted screenshot/response, test logs, and reproduction conditions. The depth of proof must be balanced against the risk of harm to systems and data.

### 6.4. If Indicators of a Real Incident Appear

If signs of an active attack, real data exposure, or system instability emerge during testing, the tester must **stop or restrict activity per the RoE**, preserve minimal evidence, and notify the designated contact. Do not unilaterally turn a pentest into an incident response or unauthorized extended investigation.

## 7. Pre-Pentest Preparation: Scope, Objectives, and Success Criteria

A pentest should not start by picking tools. It should start with **what needs to be proven**.

### 7.1. Sample Objectives Based on Risk Scenarios

| Asset | Threat Scenario | Pentest Objective |
|---|---|---|
| Student grade reports | Accessing another tenant's data | Test object-level access via API, export, and download |
| Grade modification feature | Learner/teacher privilege escalation | Test role/action/object permissions and business workflows |
| Instructor account | Token or recovery flow abuse | Test auth/session within scope |
| PDF export system | Worker trusts untrusted messages or URLs | Test trust boundaries and side-effect safety |
| Cloud object storage | Files/links shared against policy | Test access permissions and link expiration |
| Admin portal | Exposed API/debug routes | Check inventory, authentication, and admin guards |

### 7.2. Scope Is More Than a List of URLs

A complete scope may document:

- Environment (`staging`, `pre-production`, or production if authorized).
- List of APIs, versions, services, hosts/ingress, and network ranges.
- Synthetic tenants, users, roles, classes, objects, files, and jobs.
- Observable dependencies: database assertions, queue status, test storage buckets.
- Prohibited data and operations; request and rate limits.
- Out-of-scope features, such as live payments or video providers.
- Code/build/digest versions and configuration at test time.

### 7.3. Test Accounts and Synthetic Data

For a multi-tenant platform, a minimum setup should include:

- Tenant A, Tenant B.
- Learner A1, Learner A2, Teacher A, Admin A, Learner B, Teacher B, Admin B.
- Classes assigned to Teacher A and classes not assigned to Teacher A.
- Exam results per user; valid and expired export files.
- Pending/completed/cancelled jobs and revoked-permission cases.
- Dedicated valid/invalid/expired test access tokens.

A pentest with only a single admin account can miss numerous BOLA/BFLA flaws and cannot accurately conclude on tenant isolation.

### 7.4. Scope Acceptance Criteria

Define upfront:

1. Which risk scenarios are mandatory to test.
2. What type of evidence is sufficient to conclude pass/fail.
3. Whether side effects may be checked via DB/queue/storage or HTTP only.
4. When immediate notification, halt, and incident response handoff are required.
5. Minimum coverage and limitations that must appear in the report.
6. When the pentest is considered technically complete, distinct from when findings are remediated.

## 8. End-to-End Pentest Methodology

Common methodologies such as **NIST SP 800-115**, **OWASP Web Security Testing Guide (WSTG)**, and **PTES** offer ways to organize the work. Not every organization uses identical phase names, but an evidence-based testing lifecycle typically includes:

```mermaid
flowchart TD
    A["1. Authorization, scope, Rules of Engagement"] --> B["2. Understand assets, risks, business logic"]
    B --> C["3. Survey interfaces and attack surface"]
    C --> D["4. Formulate hypotheses on trust boundaries"]
    D --> E["5. Safe validation within scope"]
    E --> F["6. Assess impact and root cause"]
    F --> G["7. Finding + evidence + remediation"]
    G --> H["8. Fix/mitigate and retest"]
    H --> I["9. Assurance decision + monitoring"]
```

### Phase 1 — Pre-engagement

Agree on testing authority, objectives, assets, test environment, data, prohibited techniques, contacts, timeline, and evidence handling rules. If scope is unclear, do not begin active testing.

### Phase 2 — Context and Threat Modeling

Understand architecture, security controls, actors, use cases, data classifications, and trust boundaries. For white/gray-box engagements, review provided diagrams, code, configs, and API specs.

### Phase 3 — In-Scope Discovery and Enumeration

Identify endpoints, versions, authentication flows, parameter/object IDs, role surfaces, subservices, and unowned interfaces. Discovery must adhere to the approved asset list and request limits.

### Phase 4 — Vulnerability Hypothesis Formulation

From observations and requirements, formulate testable questions: "If Teacher A supplies Class B's ID, does the backend enforce tenant checks?" or "Is an old export link still accepted after role revocation?"

### Phase 5 — Controlled Validation

Use synthetic data and authorized accounts to confirm a hypothesis. Inspect responses, state, logs, and relevant side effects. Restrict risky behavior and do not exceed scope simply because a new access path appears.

### Phase 6 — Impact and Root-Cause Assessment

Document exploitation conditions, required actor/privileges, affected assets, impact level, which controls failed, and where fixes are needed. Do not assign severity purely on how "impressive" a demonstration looks.

### Phase 7 — Reporting

Write concrete findings with redacted evidence, valid reproduction steps, priority, remediation guidance, and test limitations. Urgently notify critical findings per the RoE.

### Phase 8 — Remediation and Retest

The service owner fixes code/config, adds tests, and builds a new release. The tester/reviewer re-verifies under the same conditions and related paths; do not close a finding simply because a PR was merged.

### Phase 9 — Assurance and Monitoring

Link findings, tests, builds, and release decisions; turn failure cases into regression tests or operational controls, and monitor for changes in architecture, permissions, or exposure.

## 9. From Threat Model to Test Scenarios

A threat model shows **who can affect an asset through which path**. Pentesting translates this hypothesis into safe, observable steps.

### 9.1. Identifying Assets and Actors

| Element | Questions |
|---|---|
| Asset | What is the value and sensitivity of grade reports, profiles, auth codes, and export files? |
| Actor | What permissions do anonymous, learner, teacher, tenant admin, service account, and third-party actors have? |
| Entry point | APIs, file uploads, queues, webhooks, admin dashboards, cloud storage? |
| Trust boundary | Where must untrusted data transition to an authorization decision? |
| Control | Authn, object-level authz, input validation, sandboxing, IAM, encryption? |
| Failure path | When the policy engine times out, queues redeliver, or storage fails, do permissions hold? |
| Target outcome | Unauthorized access, data tampering, unauthorized job/file creation, token leak, DoS? |

### 9.2. Plausible Attack Path Scenario

```mermaid
flowchart LR
    A["Actor with learner A account"] --> B["Call results API with resultId"]
    B --> C{"Does backend check ownership and tenant?"}
    C -->|Yes| D["Deny or allow per policy"]
    C -->|Missing| E["May return Tenant B data"]
    E --> F["Impact: confidentiality / privacy"]
    F --> G["Finding + evidence + regression test"]
```

The diagram is a **hypothesis**, not confirmation that the system is vulnerable. The tester must observe actual behavior and ensure Tenant B's `resultId` belongs to an authorized fixture.

### 9.3. Chaining Within Safe Limits

An isolated issue may only expose a non-sensitive ID. Combined with missing object-level authorization, that ID can become a path to read another user's data. A pentest may **explain and partially verify a chain** to demonstrate impact, without performing full deep intrusion or bulk data collection once minimal evidence suffices.

Chaining is never an excuse to cross RoE boundaries; if a new step requires out-of-scope access, request a scope adjustment from the authorizing authority first.

## 10. Common Vulnerability Categories in Application and API Pentesting

| Category | Example in a Learning Platform | What Must Be Proven |
|---|---|---|
| **Authentication** | Token with wrong issuer/audience is accepted | Presence/absence of bypass; actual token verification path |
| **Object authorization (BOLA/IDOR)** | Learner A reads Learner B's results | Data exposure and ownership/tenant scope |
| **Function authorization (BFLA)** | Learner invokes grade-change/admin API | Whether role/action policy is enforced |
| **Property authorization (BOPLA)** | Caller sends `finalGrade` when only allowed to edit profile | Server rejects out-of-scope field updates |
| **Session/recovery** | Recovery token is reusable or fails to expire properly | Security lifecycle and replay behavior |
| **Input handling** | Parser/query/template processes untrusted input | Whether flaw causes unintended impact within safe bounds |
| **SSRF** | URL import service reaches network destinations outside policy | Whether egress/allowlist/redirect controls are enforced |
| **Business logic** | Submitting after lock, enrolling beyond quota | Invariants across states and concurrency |
| **Resource consumption** | Unbounded bulk exports | Quotas, sizes, concurrency, timeouts within thresholds |
| **Misconfiguration** | Exposed debug endpoints, improper CORS/CSRF/TLS | Whether runtime security policies are accurate |
| **Data exposure** | Leaked export file links, logs recording tokens/PII | Paths through which assets are exposed |
| **Supply chain/runtime** | Vulnerable components, over-privileged configs | Affectedness and exploitability within scope |
| **Segmentation/IAM** | Workload exceeds privileges into another tenant's resources | Correctness of service, network, and storage permissions |

This list is a guide, not a rigid mandatory test suite. Pentesting must be grounded in the system's architecture and security requirements.

### Why Checking Only HTTP Responses Is Not Enough

An API may return `403 Forbidden` after already sending a message to a worker or creating a file. If side effects occur before the authorization check, users can still trigger unauthorized impact. Therefore, testing must observe **responses + DB/queue/cache/storage states + audit logs** within authorized boundaries.

## 11. Exploitation Depth and Sufficient Proof

Pentesting can use varying verification depths to minimize operational risk.

| Level | Description | Evidence Example |
|---|---|---|
| **Potential weakness** | Suspicious path or pattern exists, impact unconfirmed | Source/config, response pattern, hypothesis |
| **Validated condition** | Missing control or flawed response condition proven | Negative request with fixture, policy mismatch |
| **Controlled impact** | Security invariant violation confirmed with synthetic data | Tenant A receives synthetic Tenant B record or unauthorized job is created |
| **Extended chain** | Multiple conditions combined, if permitted and necessary by RoE | Sequence of events in a controlled test environment |
| **Full compromise simulation** | High-risk actions, only used when explicitly authorized by dedicated scope | Controlled exercise per RoE and recovery plan |

**Exploiting as deeply as possible does not automatically make a good pentest.** A finding with a clear root cause, exploitation preconditions, impact, and fix path is usually far more valuable than collecting real data or disrupting services to "prove severity."

### Evidence Must Accurately Describe What Was Confirmed

For example, a tester calls an endpoint and receives `404`. That only proves the current request returned `404`; it **does not prove** authorization across all endpoints or the absence of side effects. Supporting assertions and scoped conclusions are required.

Conversely, if a test using a Tenant A account receives a synthetic record belonging to Tenant B, the isolation flaw can be confirmed within the test scope without retrieving all Tenant B data.

## 12. Roles of Humans and Tools

Tools assist with discovery, sending requests, parsing responses, checking configurations, comparing versions, and capturing traces. However, a pentest cannot be defined by a single scan command.

| Task | How Tools/Methods Help | What Humans Must Evaluate |
|---|---|---|
| API inventory | OpenAPI, router listings, gateway configs, runtime telemetry | Scope completeness, hidden/legacy versions |
| Request/response analysis | HTTP clients, intercepting proxies, test harnesses | Expected authorization/business behavior |
| Vulnerability signals | SAST/DAST/SCA/security scanners | False positives, affectedness, impact |
| Auth/tenant testing | Fixture-driven scripts, JUnit/MockMvc, REST Assured | Role/tenant/object ownership, policy |
| Cloud/host review | Config/inventory tools, read-only access | Trust assumptions, controls, shared responsibility |
| Evidence collection | CI logs, safe screenshots, test assertions | Data minimization, integrity, conclusions |
| Reporting | Templates, risk scoring guidance | Severity, business priority, remediation feasibility |

An automated tool may flag a parameter as "potentially injectable," yet an expert must evaluate whether that behavior actually violates a requirement or is simply a valid response. Conversely, a human tester can confirm an authorization flaw that automated tools miss because tools lack awareness of tenant relationships.

### Choosing the Level of Automation

Repeatable, low-impact checks can be automated in CI/CD. Complex business logic tests, cross-trust-boundary checks, or detecting unintended side effects usually require human analysis and custom test design. **Automation increases repeatability; it does not automatically improve security reasoning quality.**

## 13. Recording Results: A Finding Is More Than an Alert Line

A pentest finding can influence release decisions, remediation SLAs, risk acceptance, and future audits. Thus it must be clear enough for the service owner to fix and another reviewer to verify.

### 13.1. Components of a Finding

| Component | Content |
|---|---|
| **ID and title** | Stable identifier, understandable description of the issue |
| **Scope** | Service, environment, endpoint/host, version/build |
| **Security requirement** | Security condition that should have been enforced |
| **Description/root cause** | Which mechanism failed, which trust boundary was crossed |
| **Preconditions** | Required actor, permissions, token, data, configuration |
| **Observed behavior** | What the tester actually observed via authorized testing |
| **Expected behavior** | Required behavior per policy/contract |
| **Impact** | Confidentiality, integrity, availability, privacy, business impact |
| **Evidence** | Redacted requests/responses, state assertions, logs, timestamps |
| **Severity/priority** | Based on a justified methodology and context |
| **Remediation** | Root-cause fix direction, not merely masking symptoms |
| **Owner/status** | Responsible owner and progress |
| **Retest criteria** | Conditions that must be proven to close the finding |
| **Limitations** | Untested areas, environment caveats, and assumptions |

### 13.2. A Weak Conclusion vs. a Good Conclusion

**Weak:** "Dangerous vulnerability found; fix authorization ASAP."

**Better:** "In staging build `R`, a Teacher A account in Tenant A can create an export job for Class B belonging to Tenant B. The API returns `403`, yet a job is still created in the queue and DB. This violates the requirement prohibiting side effects before verifying object-level authorization. Move enforcement prior to publishing, re-check worker validation, and add negative tests asserting DB/queue/storage state."

A good conclusion specifies the **subject, environment, preconditions, behavior, impact, and fix/verification path**, without disclosing real student data.

## 14. Assessing Severity and Priority

The **severity** of a weakness and its remediation **priority** within an organization are not strictly identical. Consider:

- **Impact:** what data is affected, and how are confidentiality/integrity/availability impacted?
- **Exploitability:** what privileges does the actor need, is there a clear execution path, how hard are the preconditions?
- **Exposure:** internet-facing, authenticated, internal, workload-only, or requires chaining?
- **Blast radius:** single record, single class, entire tenant, or cross-tenant?
- **Compensating controls:** are they real, verified, and bypassable?
- **Threat signals:** is there evidence of exploitation, threat intelligence, or related incidents?
- **Business context:** exam periods, personal data, legal/contractual obligations, duration of risk exposure.
- **Uncertainty:** what remains unproven?

### Using CVSS and Other Signals

CVSS can describe technical severity when appropriately applied to a vulnerability; record the **version/vector and assumptions**. EPSS or the CISA KEV catalog can supplement signals for CVEs, but they do not replace asset-based risk assessment, and not every business logic flaw has a CVE.

**Do not calculate scores with arbitrary formulas and treat them as exact probabilities.** For a multi-tenant flaw in a custom application, a transparent criteria matrix may be more useful than forcing numbers from an ill-fitting model.

### Illustrative Prioritization Model

| Scenario | Assessment | Action Direction |
|---|---|---|
| Learner can view personal data of another tenant | Clear confidentiality/privacy impact; may only require a basic account | High priority; containment if needed and rapid fix |
| Debug config appears only in an isolated test environment | Risk exists, but scope and exposure are limited | Verify absent in production; fix policy to prevent recurrence |
| Runtime contains a CVE, but package is only used in test builds | Does not inherently affect production runtime | Manage CI/supply-chain risk separately; document evidence |
| Admin API lacks rate limiting, only for a few sensitive actions | Requires abuse/authorization and impact analysis | Assess impact, test safe limits, schedule fix |
| Evidence of active exploitation detected | Likely exceeds normal pentest scope | Hand off to incident response and escalate per RoE |

Priority and SLAs depend on organizational policy and risk owner authority. Do not declare that every finding with the same label shares one mandatory deadline across the entire organization.

## 15. Deliverables of a Penetration Test

A technically complete pentest typically produces multiple artifacts, not just a CVE list:

1. **Statement of scope / Rules of Engagement:** assets, objectives, authorization, and testing conditions.
2. **Methodology and test log:** testing team, timestamps, environment, scope, and boundaries.
3. **Executive summary:** objectives, achievable assurance level, key findings, and business risks.
4. **Technical findings:** in-scope reproduction, root cause, evidence, severity, and remediation.
5. **Coverage/limitations:** untested items, environment differences, assumptions, and constraints.
6. **Evidence attachments:** redacted logs/screenshots/test results with access controls.
7. **Remediation plan:** owner, action, priority, deadline, interim mitigations.
8. **Retest report:** remediation verification results, open findings, and residual risk.
9. **Assurance mapping:** risk → control → test → evidence → decision, tied to a release.

Even a report with 0 findings must still include **scope, methodology, and limitations**. It must never be used as a promise that the system has no vulnerabilities.

## 16. End-to-End Example: Pentesting a Multi-Tenant Grade-Report Export API

### 16.1. Hypothetical Architecture

A Java/Spring Boot learning platform serves multiple schools on shared infrastructure. Components include:

- **Gateway:** routes HTTPS, enforces tokens, and applies certain request limits.
- **Identity service:** authenticates users, issues JWTs, and manages permissions.
- **Result service:** reads and updates exam grades.
- **Report service:** receives grade-report export requests.
- **Queue/worker:** processes exports asynchronously.
- **PostgreSQL:** stores student, class, tenant, and job data.
- **Object storage:** stores exported files with ACL/TTL policies.

The system distinguishes `learner`, `teacher`, and `tenant_admin`. The tester receives **synthetic** accounts belonging to Tenants A/B and is authorized to test a staging environment populated with simulated data.

```mermaid
flowchart LR
    TA["Teacher A / Tenant A"] --> GW["API Gateway"]
    TB["Teacher B / Tenant B"] --> GW
    GW --> API["Report Service"]
    API --> AUTH["Object/tenant authorization"]
    API --> DB[("Job + Class DB")]
    API --> Q["Export Queue"]
    Q --> W["Report Worker"]
    W --> S[("Object Storage")]
    API --> AUD["Audit events"]
    W --> AUD
```

**Security objective:** users may only create/download reports for classes and tenants within their granted permissions. Rejecting an unauthorized request must prevent **all unauthorized side effects**, including downstream queue messages or generated files.

### 16.2. Test Dataset

| Fixture | Tenant | Permissions / Relationships |
|---|---|---|
| `teacher-A` | A | Assigned to `class-A1`, not assigned to `class-A2` |
| `teacher-B` | B | Assigned to `class-B1` |
| `learner-A` | A | May only view their own results |
| `tenant-admin-A` | A | Holds administrative privileges within Tenant A per policy |
| `result-A1` | A | Belongs to student/class A |
| `result-B1` | B | Belongs to student/class B |
| `export-job-A1` | A | Valid job belonging to Teacher A |

Every ID, token, and record is generated from test fixtures, **never pulled from real user systems**.

### 16.3. Permission-Based Test Matrix

| Test ID | Subject and Action | Expected Outcome |
|---|---|---|
| PT-01 | Teacher A requests export for `class-A1` | Job accepted per contract, fully audited |
| PT-02 | Teacher A requests export for `class-B1` | Rejected; no unauthorized job/message/file |
| PT-03 | Teacher A requests export for unassigned `class-A2` | Rejected per policy |
| PT-04 | Learner A calls teacher export function | Rejected at function-level authorization |
| PT-05 | Teacher A sends `tenantId=B` in request body | Server does not trust client-declared tenant |
| PT-06 | Expired token / wrong audience / invalid signature | Rejected at authentication boundary |
| PT-07 | Teacher A requests download of Tenant B file | Does not disclose unauthorized file or metadata |
| PT-08 | Teacher A's permissions are revoked after job creation | Job and download handled per revocation policy |
| PT-09 | Client retries export request after timeout | Does not create duplicate side effects violating idempotency contract |
| PT-10 | Storage upload fails | Does not falsely report completed; cleanup/reconciliation per policy |

This test suite shows a pentest does not need destructive payloads: **varying identity, ownership, state, and call paths** can already verify critical security boundaries.

### 16.4. Illustrative Request

```http
POST /api/reports/export HTTP/1.1
Host: api.test.example.org
Authorization: Bearer <authorized-teacher-A-test-token>
Content-Type: application/json

{
  "classId": "class-B1"
}
```

The request above is illustrative for an **authorized hypothetical environment**. The valid outcome depends on the project's API contract. Some return `403`, while others choose `404` to avoid leaking resource existence.

### 16.5. Why Reading the Response Alone Is Insufficient

Suppose the following is observed:

```text
Observed HTTP response:
  403 Forbidden
  {"code":"ACCESS_DENIED"}

Observed internal state:
  export_jobs:    +1 job for class-B1
  export_queue:   +1 message for class-B1
  object_storage: no file yet
```

Even though the HTTP status code is right, job creation violated the security invariant. If the worker continues processing, data exposure could occur. The tester only needs to **prove the synthetic job was created in the test environment** and stop/reconcile per the RoE—there is no need to retrieve real grade reports.

### 16.6. Root-Cause Analysis

A processing flow might be flawed as follows:

```text
1. API reads classId from request.
2. API creates job and publishes to queue.
3. API calls authorization service.
4. If unauthorized, API returns 403.
5. Worker receives message for the already-recorded job.
```

The root cause is not simply "wrong HTTP status," but **unsafe ordering of enforcement and side effects**. Remediation must re-examine transaction boundaries, object-level authorization, and worker-side verification.

### 16.7. Remediation Plan

1. Determine identity/tenant from a trusted server-side source.
2. Check permissions on `classId` before any job creation or data write.
3. Re-verify origin and permission state inside the worker per policy.
4. Use idempotency or consistency mechanisms for retries.
5. Enforce download authorization, TTL, ACLs, and cleanup on partial failures.
6. Add negative integration tests checking both the response **and** DB/queue/storage.
7. Assess previously created erroneous jobs/files if the real scope requires investigation.

**Fixing a single controller does not necessarily close every bypass path.** If an admin API, queue consumer, or batch export uses a different service path, remediation must cover all places applying the business rule.

## 17. Verification Example with Spring Boot and JUnit

The goal here is to **illustrate turning a finding into a security regression test**, not an attack guide. Service, helper, and fixture names are entirely fictitious.

### 17.1. Positive Test to Confirm the Test Harness

```java
@SpringBootTest
@AutoConfigureMockMvc
class ExportAuthorizationIT {

    @Autowired MockMvc mockMvc;
    @Autowired ExportFixtures fixtures;
    @Autowired TestTokenIssuer tokens;

    @Test
    void teacherCanExportAssignedClass() throws Exception {
        var teacherA = fixtures.teacher("tenant-A");
        var assignedClass = fixtures.assignedClassFor(teacherA);
        String accessToken = tokens.validAccessToken(teacherA);

        mockMvc.perform(post("/api/reports/export")
                .header("Authorization", "Bearer " + accessToken)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"classId\":\"" + assignedClass.id() + "\"}"))
            .andExpect(status().isAccepted());

        assertThat(fixtures.jobsFor(assignedClass.id()))
            .hasSize(1);
    }
}
```

If a test suite only checks denied cases without verifying that authorized users can still succeed, a **deny-all** policy bug could cause negative tests to falsely pass. Therefore, corresponding positive tests and fixtures with well-defined ownership are required.

### 17.2. Negative Test with Another Tenant

```java
@Test
void teacherCannotExportForeignTenantClass() throws Exception {
    var teacherA = fixtures.teacher("tenant-A");
    var classB = fixtures.classInTenant("tenant-B");
    String accessToken = tokens.validAccessToken(teacherA);

    mockMvc.perform(post("/api/reports/export")
            .header("Authorization", "Bearer " + accessToken)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"classId\":\"" + classB.id() + "\"}"))
        .andExpect(status().isForbidden());

    assertThat(fixtures.jobsFor(classB.id()))
        .isEmpty();
    assertThat(fixtures.queueMessagesFor(classB.id()))
        .isEmpty();
    assertThat(fixtures.exportFilesFor(classB.id()))
        .isEmpty();
}
```

Helpers `ExportFixtures` and `TestTokenIssuer` in this example are not built-in Spring APIs; they represent project-built test fixtures. In actual testing:

- Ensure DB/queue/storage are reset before the test.
- If async processing runs, wait for state using a stable mechanism with a defined timeout.
- Do not mock the very policy under test and treat the result as real endpoint evidence.
- `MockMvc` tests may bypass gateways, ingress, or network policies; document this limitation.
- Some security test helpers mock principals and **do not verify real JWT signatures**. If claims involve JWT validation, integration tests through a genuinely configured verifier are required.

### 17.3. From Pentest Finding to Long-Term Test

A tester may uncover BOLA through manual observation. After remediation, engineering should add the corresponding **security invariant** to the regression suite to catch regressions in future releases. Tests should link to the finding ID, requirement, and build on which they ran.

Do not merely "close the finding" in a pentest tracker and lose traceability. The goal is to **reduce recurrence probability via controls and continuous testing**.

## 18. Illustrative Rules of Engagement Record

The YAML sample below demonstrates how specific an RoE needs to be at technical and operational levels. This is **not a legal document or real authorization**, solely an educational example.

```yaml
engagement_id: "PT-DEMO-2026-01"
objective: "Verify tenant isolation and grade-report export authorization"
authorization:
  sponsor: "authorized-system-owner"
  approval_reference: "<valid-written-authorization>"
  testers:
    - "approved-security-assessor"
scope:
  environments:
    - "staging-isolated"
  services:
    - "result-service"
    - "report-service"
    - "export-worker"
  api_base_urls:
    - "https://api.test.example.org"
  test_tenants:
    - "tenant-A"
    - "tenant-B"
out_of_scope:
  - "Production databases and real student records"
  - "Third-party payment/video providers"
  - "Denial-of-service and destructive testing"
  - "Social engineering and physical access"
rules:
  use_test_accounts_only: true
  use_synthetic_data_only: true
  no_mass_data_export: true
  no_persistence: true
  request_rate: "bounded by approved test plan"
  emergency_stop: "Contact on-call owner and halt unsafe actions"
evidence:
  redact_tokens_and_pii: true
  storage: "approved-restricted-assessment-repository"
  retention: "<approved-retention-policy>"
communications:
  primary_contact: "authorized-engagement-contact"
  critical_finding_path: "immediate-escalation-per-RoE"
deliverables:
  - "Scope and methodology"
  - "Findings with proof and remediation"
  - "Coverage and limitations"
  - "Retest results"
```

In a real project, agree on request rate limits, handling of dependent systems, and emergency stops. Never use the placeholders above as proof of authorization.

## 19. Illustrative Pentest Finding Record

```yaml
finding_id: "PT-F-001"
title: "Export job created for foreign-tenant class before authorization check"
engagement_id: "PT-DEMO-2026-01"
scope:
  service: "report-service"
  environment: "staging-isolated"
  release_id: "<verified-release>"
  image_digest: "sha256:<verified-artifact-digest>"
  endpoint: "POST /api/reports/export"
security_requirement: "REQ-EXPORT-TENANT-01"
category: "Broken Object Level Authorization"
preconditions:
  - "Valid teacher account in tenant A"
  - "Knowledge of synthetic classId belonging to tenant B in fixture"
expected:
  decision: "DENY"
  no_job_created: true
  no_message_published: true
observed:
  http_status: 403
  unauthorized_job_created: true
  message_published: true
impact:
  confidentiality: "Risk of exporting result data outside tenant"
  integrity: "Unauthorized job created in system"
severity:
  proposed: "HIGH"
  rationale: "Sensitive data and control bypassed; requires confirmation per risk policy"
evidence:
  - "redacted-http-response://<test-evidence-id>"
  - "isolated-job-state://<assertion-id>"
  - "queue-event://<test-run-id>"
root_cause: "Job published before enforcing object authorization"
recommendations:
  - "Check authorization by identity/tenant/object prior to side effects"
  - "Protect worker, queue, and download permissions"
  - "Add negative regression tests"
owner: "report-service-owner"
status: "CONFIRMED_IN_TEST_ENVIRONMENT"
retest_criteria:
  - "Cross-tenant requests rejected per policy"
  - "No unauthorized job/message/file created"
  - "API, worker, and download paths share enforcement"
limitations:
  - "Production runtime not tested"
  - "Only synthetic data used in test environment"
```

A finding is valuable when others can accurately link **behavior, evidence, root cause, and fix criteria**. Do not store live tokens, keys, student records, or full sensitive responses in reports.

## 20. Remediation, Mitigation, and Retest

### 20.1. Distinguishing Statuses

| Status | Meaning |
|---|---|
| **NEW/CANDIDATE** | Signal exists requiring verification |
| **CONFIRMED** | Evidence proves a security property violation |
| **FIX_PLANNED** | Remediation selected but not yet implemented |
| **FIX_IMPLEMENTED** | Source/config modified, target runtime/release not yet verified |
| **MITIGATED** | Temporary control reduces exposure/impact, though root cause may remain |
| **RETEST_PENDING** | Awaiting verification on appropriate build/environment |
| **FIXED_VERIFIED** | Retest evidence meets criteria within scope |
| **RISK_ACCEPTED** | Residual risk conditionally accepted by proper authority |
| **CLOSED_WITH_LIMITATIONS** | Processing concluded within scope, with documented limitations |

There is no single mandatory naming convention; what matters is **never equating a merged PR with fixed verified**.

### 20.2. What Should a Retest Verify?

1. **Prior reproduction:** do the conditions causing the finding still exist?
2. **Root cause:** was code/config fixed at the right layer, rather than just changing the response?
3. **Same scenario:** the original case must now be blocked or handled per updated policy.
4. **Adjacent scenarios:** were other entry points or roles sharing the logic tested?
5. **Side effects:** database, queue, cache, files, audit logs, and asynchronous states.
6. **Functional regression:** legitimate actors can still perform the action.
7. **Artifact linkage:** test ran against the relevant build, image digest, and environment.
8. **Residual risk:** if only mitigated, what condition remains unresolved?

### 20.3. Rollbacks Can Reintroduce Vulnerabilities

A deployed patch causing a business bug may be rolled back to an older image. In that case, a finding can **reappear** even after passing a prior retest. Therefore, versioned evidence, release inventories, rollback controls, and triggers to reopen findings when vulnerable artifacts return are essential.

### 20.4. When Immediate Remediation Is Not Possible

An exception may document:

- Remaining vulnerable objects/assets and attack paths.
- Measures limiting permissions, exposure, or disabling the feature.
- Methods to verify compensating controls.
- Risk owner, authorized approver, expiration date, and review conditions.
- Root-cause fix plan and interim monitoring.

**"Risk accepted" does not mean "the system is secure,"** nor does it replace evidence of compensating control effectiveness.

## 21. Mapping Pentests to an Assurance Case

An **assurance case** presents a **claim – argument – evidence** chain explaining why a system is believed to satisfy a specific security objective.

### 21.1. Claims Should Not Be Overly Broad

**Too broad:** "The platform cannot be breached."

**Verifiable:** "In release R, the in-scope paths for reading, updating, exporting, and downloading exam results do not allow Tenant A accounts to access Tenant B data against policy."

The second claim defines **scope, conditions, and behavior**, which can be tied to test matrices, results, and coverage gaps.

### 21.2. Tree-Structured Assurance Case

```text
GOAL: Exam result APIs enforce tenant-scoped authorization in release R
 |
 +-- CLAIM A: Identity/authentication is verified at appropriate boundaries
 |     +-- EVIDENCE: Token validity/issuer/audience tests
 |
 +-- CLAIM B: Object-level authorization is enforced for read/update
 |     +-- EVIDENCE: Role x tenant x object negative tests
 |
 +-- CLAIM C: Export/download produces no unauthorized side effects
 |     +-- EVIDENCE: HTTP + DB + queue + storage assertions
 |
 +-- CLAIM D: API versions and worker paths were evaluated
 |     +-- EVIDENCE: API inventory, scope matrix, worker tests
 |
 +-- CLAIM E: Findings were managed and re-verified
       +-- EVIDENCE: Report, fix commits, retest, risk decisions

 ASSUMPTIONS:
   - Staging configuration represents controls within release scope
   - Test identities/fixtures reflect tenant policies

 LIMITATIONS:
   - No destructive testing performed on production
   - Third-party services were out of scope
```

**Pentest evidence is one part of an assurance case; it does not establish absolute assurance on its own.** If an assumption or untested gap is material, run additional tests or narrow the claim.

### 21.3. Risk → Control → Test → Evidence Matrix

| Risk ID | Security Control | Pentest Scenario | Evidence | Decision |
|---|---|---|---|---|
| R-01: cross-tenant result access | Tenant-scoped object-level authz | User A reads result B | Negative response + no data leaked | Pass/finding |
| R-02: unauthorized export | Authz before side effects, worker validation | Teacher A exports class B | Job/queue/storage assertions | Pass/finding |
| R-03: invalid token | Token verifier, issuer/audience/expiry | Invalid test token | HTTP + auth filter evidence | Pass/finding |
| R-04: export file exposure | ACL, short-lived download, authz | Expired link / wrong-tenant caller | Download tests, access logs | Pass/finding |
| R-05: retries create duplicate jobs | Idempotency + transaction design | Resend identical test request | Job count/state transition | Pass/finding |
| R-06: dependent service timeout | Fail-safe auth policy | Authorized timeout injection | Deny/no side effects | Pass/finding |

Criteria must be defined before running tests to prevent adjusting expected behavior after seeing the outcome.

## 22. Assessing Pentest Coverage and Limitations

### 22.1. Coverage Has Multiple Dimensions

| Testing Dimension | Questions |
|---|---|
| **Assets** | Which services, hosts, cloud resources, or data are in scope? |
| **Endpoints/methods** | How many paths, API versions, RPCs, and actions were tested? |
| **Identity** | Anonymous, learner, teacher, tenant admin, service account? |
| **Object ownership** | Same user, same tenant different user, cross-tenant, unassigned class? |
| **Workflow state** | Draft, submitted, approved, expired, revoked, cancelled? |
| **Protocol** | REST, GraphQL, gRPC, WebSocket, webhook, queue? |
| **Trust boundaries** | Gateway, service, worker, storage, external API? |
| **Error/failure modes** | Timeouts, retries, invalid inputs, unavailable policy engine? |
| **Security controls** | Authn/authz, input validation, rate limits, logging, isolation? |
| **Environments** | Staging, pre-production, production differences? |
| **Temporal scope** | Point in time, pre/post release change, role revocation? |

### 22.2. Common Limitations

- Pentest duration is finite; not every state can be tested.
- Testers have limited accounts or data fixtures.
- API documentation may omit endpoints.
- Production differs from staging in networking, IAM, caching, data, and feature flags.
- Scanners/tools exhibit false positives and false negatives.
- DoS, social engineering, physical access, or out-of-scope cloud services may be prohibited.
- Source/config changes after the test date can invalidate conclusions.
- Third-party managed services may have different testing boundaries.

**"No exploit path found" is not "no exploit path exists."** When reporting, use phrasing such as "No violations were observed in the executed test cases" instead of "The system is completely secure."

### 22.3. Using "No Findings" Results

The team can still learn:

1. Which objectives were verified and met.
2. Which controls have strong supporting evidence.
3. Which paths/actors/conditions were left untested.
4. Which test cases are worth automating.
5. Which designs require independent review or added telemetry.

A "no findings" report has value when methodology, scope, and limitations are transparent.

## 23. Pentesting in the SDLC: Before, During, and After Release

A pentest is typically a **scoped point-in-time assessment**, whereas assurance must be continuous. Pentesting can be integrated with SDLC verification checkpoints.

| Phase | Activity | Evidence |
|---|---|---|
| **Threat modeling / design** | Identify objectives, assets, attack paths, and requirements | DFD, risk register, security design decisions |
| **Development** | Code review, SAST, API negative tests, unit/integration tests | PRs, test reports, review records |
| **Pre-release** | Scoped pentest verifying critical trust boundaries | RoE, report, findings, coverage |
| **Release gate** | Verify resolved findings and approved risk decisions | Retests, approvals, exception records |
| **Deployment** | Reconcile artifact digest and actual security configuration | Deployment inventory, smoke tests |
| **Operations** | Monitoring, vulnerability management, threat intelligence | Alerts, patch/incident records |
| **Change-driven review** | Pentest or targeted retest upon significant risk changes | Change records, delta test results |

### When Should a Pentest Be Scheduled?

- Before major releases or initial production launch of sensitive systems.
- After adding payments, administration, data export/import, or new identity integrations.
- When architecture alters trust boundaries: splitting services, adding queues, public APIs, or multi-tenancy.
- During cloud/Kubernetes migrations or changes to IAM, networking, or API gateways.
- After a severe finding or incident to verify root cause and similar scope.
- On a cadence determined by risk appetite, internal policy, or audit obligations.

Cadence should not be chosen out of an "once a year" habit alone. Consider **rate of change, data sensitivity, exposure, finding history, and other verification capabilities**. Periodic pentesting alone may be insufficient if the system changes daily without regression controls.

### Automating Lessons Learned

After a pentest, convert automatable findings into:

- Negative API integration tests.
- Authorization matrix tests.
- CI policy checks.
- Container/runtime/Infrastructure-as-Code scans.
- Monitoring rules and audit events.
- Review checklists for business workflows.

That is how a time-boxed test turns into a **sustainable improvement to the assurance program**.

## 24. Participants and Responsibilities

| Role | Responsibility |
|---|---|
| **System/service owner** | Defines assets and test objectives; ensures remediation decisions |
| **Business/data owner** | Explains sensitive data, business workflows, and impact |
| **Pentest lead/tester** | Executes within scope, protects data, documents evidence-backed findings |
| **Engineering team** | Provides context, fixes root causes, adds tests, and redeploys |
| **AppSec/security architect** | Connects risk scenarios, security requirements, and verification |
| **SRE/Operations** | Monitors impact, manages test environments, supports halt/recovery |
| **SOC/Incident Response** | Receives escalations if real incident indicators or compromise appear |
| **Risk owner** | Decides residual risk acceptance within authority |
| **Release/change approver** | Confirms pre-release conditions, exceptions, and retests |
| **Audit/assurance reviewer** | Evaluates evidence quality, scope, independence, and traceability |

**The person who discovers an issue is not automatically authorized to accept the risk.** Separating ownership and approval prevents findings from being closed simply because engineering cannot fix them yet.

### Internal or External?

Pentesting can be performed by an internal team or an independent vendor. Appropriate independence strengthens challenge and objectivity, but does not replace domain understanding and test data readiness. When selecting a provider, examine domain expertise, sensitive evidence handling, methodology, reporting standards, quality controls, and retest capability.

## 25. Effectiveness Metrics

| Metric | Meaning | Interpretation Warning |
|---|---|---|
| **Risk-based scope coverage** | Share of critical assets/flows pentested per plan | Coverage alone does not prove deep testing |
| **Critical scenario coverage** | Whether key threat scenarios were verified | Check test identities/data and expected behavior |
| **Confirmed findings by root cause** | Recurring design/implementation flaw categories | Few findings may simply mean narrow coverage |
| **Time to triage** | From finding receipt to owner, decision, and priority | Fast triage does not replace solid rationale |
| **Time to verified remediation** | From finding to genuinely retested fix | PR merge or ticket closure is insufficient |
| **Retest pass/fail rate** | Does remediation resolve the root cause? | Testing only the original path can miss variants |
| **Finding recurrence** | Do flaws of the same class reappear post-release? | Requires root-cause mapping and regression tests |
| **Residual risk/exception age** | Are exceptions overdue or lacking controls? | Acceptance does not replace a fix |
| **Evidence traceability** | Can reports trace to releases, code, and tests? | Having a link is insufficient if evidence is irrelevant |
| **Coverage gaps** | Untestable areas or unowned components | Never hide `not tested` under `pass` |
| **Security regression adoption** | Share of findings converted into durable tests/controls | Automation must assert the right invariant |
| **Change-triggered reassessment** | Were trust boundary changes re-reviewed/retested? | Requires a complete change inventory |

Do not use **"number of vulnerabilities found" as the sole measure of pentester capability**. A deep assessment may uncover zero issues while validating many controls; a broad scan can generate hundreds of low-value alerts.

## 26. Common Misconceptions and Mistakes

| Misconception | Why It Is Wrong | Better Approach |
|---|---|---|
| "We ran a scan, so we pentested" | Scanners cannot fully test business logic or chained weaknesses | Evaluate hypotheses, controls, and impact with skilled testers |
| "No findings means no vulnerabilities" | Pentests have scope and limitations | Report coverage, constraints, and confidence |
| "A pentest must hack as deeply as possible" | Can cause harm or exceed authority | Minimal proof, RoE, stop conditions |
| "Having an account means testing anything" | Authorization is bounded by assets and methods | Written permission, explicit in/out of scope |
| "One pentest guarantees security forever" | Code, configs, users, and threats evolve | Retesting and continuous verification |
| "A `403` proves there is no bug" | Side effects may happen before rejection | Inspect DB/queue/storage/audit state |
| "Using JWT is secure enough" | Authn does not replace object/action/property authz | Test roles, object ownership, and tenancy |
| "Highest CVSS always gets fixed first" | Lacks impact, exposure, and risk context | Evidence- and policy-based triage |
| "Closing code fix closes the finding" | Production may still run the flawed artifact | Retest the exact build/digest/environment |
| "Retest only needs to replay the old payload" | Root cause may persist on other paths | Adjacent paths and security invariants |
| "More real data in reports is more convincing" | Creates leak risk and scope violations | Synthetic data, minimal proof, redaction |
| "Pentesting replaces daily security management" | Cannot track continuous changes | SAST, DAST, monitoring, patching, incident response |
| "Staging pass proves production is identical" | Runtime/IAM/network/feature flags may differ | Artifact-linked evidence, post-deploy checks |
| "Every pentest must be a red team" | Objectives and RoE differ | Select method by risk and question to answer |

## 27. Checklist for an Assurance-Grade Pentest

### A. Preparation and Authorization

- [ ] Written authorization from an authorized entity obtained?
- [ ] Security objectives, assets, risk scenarios, and expected outcomes defined?
- [ ] In-scope and out-of-scope described in sufficient detail?
- [ ] Rules of Engagement, timeframes, and request/impact limits established?
- [ ] Points of contact, escalation, and emergency stop defined?
- [ ] Synthetic test accounts/data, access, and reset mechanisms ready?
- [ ] Rules for protecting evidence/secrets/PII, retention, and transfer channels set?

### B. Methodology and Execution

- [ ] Inventory of APIs, roles, tenants, endpoints, versions, and trust boundaries established?
- [ ] Both authenticated/unauthenticated contexts assessed per scope?
- [ ] Object/function/property-level authorization tested where appropriate?
- [ ] Business flows, error paths, retries, and async side effects tested?
- [ ] All active testing activities remained within authorized scope?
- [ ] Methods, timestamps, environment, and artifact version logged?
- [ ] Impact limits respected without over-exploiting to "prove" an issue?
- [ ] If incident signs appeared, escalation followed per RoE?

### C. Reporting and Findings

- [ ] Report provides clear executive summary and scope?
- [ ] Findings include root cause, preconditions, expected/actual, impact, and evidence?
- [ ] Evidence redacted and accessible strictly on need-to-know basis?
- [ ] Confirmed, potential, untested, and not applicable items distinguished?
- [ ] Severity/priority rationale aligns with organizational risk?
- [ ] Coverage, assumptions, and limitations transparently recorded?
- [ ] Findings have owner, remediation, and retest acceptance criteria?

### D. Post-Pentest

- [ ] Service owner reviewed findings and assigned remediation owners?
- [ ] Mitigation/exception plans documented when immediate fixes aren't feasible?
- [ ] Retest performed on appropriate build and environment before closure?
- [ ] Both legitimate functionality and unauthorized side effects verified after fix?
- [ ] Recurring flaws converted into regression tests/controls?
- [ ] Evidence links risk → requirement → control → pentest → fix → release?
- [ ] Reassessment triggers defined for code/architecture/exposure/policy changes?

Checklists help avoid missing process steps; however, **completing a checklist does not by itself prove system security**. Quality lies in proper scope, validating the right threat scenarios, and defensible evidence.

## 28. Practice Exercise: Designing a Safe Pentest

A multi-tenant learning platform exposes these APIs:

```text
GET    /api/results/{resultId}
PATCH  /api/results/{resultId}
POST   /api/classes/{classId}/exports
GET    /api/exports/{jobId}/download
POST   /api/documents/import-url
```

The system uses JWT, PostgreSQL, queues, workers, and object storage. The gateway validates tokens. Tenant A and Tenant B share the application cluster, but data must remain isolated. Users can be learners, teachers, or tenant admins.

You are testing in an **isolated staging environment** with explicit permission and synthetic data.

### Tasks

1. Write a pentest objective focused on confidentiality/integrity for exam results.
2. Create an in-scope and out-of-scope list with at least five key RoE rules.
3. Diagram the data flow from browser → gateway → API → database/queue/worker/storage.
4. Prepare a matrix covering at least two tenants, three roles, and two object ownership types.
5. Write five test cases for BOLA/BFLA, including expected HTTP outcomes and side effects.
6. Describe a safe test for URL import to verify egress/allowlist controls without targeting real out-of-scope destinations.
7. Design one test for export retries and one test for permissions revoked after job creation.
8. Specify the minimal proof required to confirm a cross-tenant export finding.
9. Draft a finding including root cause, preconditions, severity rationale, and remediation.
10. Write retest criteria and an assurance claim for the fixed release.
11. List at least three limitations if testing only staging with a single gateway/worker instance.
12. Propose which tests should become automated regression tests.

### Self-Assessment Hints

A solid plan distinguishes **identity authentication** from **object- and function-level authorization**. Verify whether the API genuinely rejects cross-tenant requests **before** creating jobs or files. Proposing "return `403`" is insufficient; verify DB/queue/storage. Every action must remain in scope, use synthetic data, and include stop/recovery mechanisms.

## 29. Self-Review Questions

1. What is penetration testing? What are three core characteristics of a valuable pentest?
2. How does a pentest differ from a vulnerability scan and DAST?
3. Why does a pentest with zero findings not prove a system has no vulnerabilities?
4. Distinguish black-box, gray-box, and white-box testing. When is gray-box helpful for multi-tenant authorization?
5. What should Rules of Engagement cover and why are they important?
6. What is minimal sufficient proof when testing sensitive data?
7. Why must a tester not unilaterally expand scope to a newly discovered partner system?
8. What are the basic phases of a penetration test?
9. How does a threat model guide test case selection?
10. How do authentication and object-level authorization differ?
11. Why can an API returning `403` still harbor a serious security flaw?
12. What evidence confirms an unauthorized cross-tenant export job was created?
13. What fields should a finding contain so engineering can fix it and a reviewer can retest?
14. Why are severity and remediation priority not necessarily identical?
15. How do root cause, compensating control, and risk acceptance differ?
16. What must be verified before closing a finding after merging a fix?
17. Is retesting just the original request sufficient? Why or why not?
18. What limitations should a pentest report document?
19. When should pentest results trigger incident response?
20. How do you turn a pentest finding into evidence for continuous security assurance?

## 30. Key Takeaways

- **A penetration test is an authorized, goal-oriented, and evidence-driven security testing activity** simulating in a controlled way how an actor could exploit weaknesses to violate security objectives.
- **Pentesting is not synonymous with vulnerability scanning**: tools assist, but business context, trust boundaries, impact validation, and analytical reasoning remain critical.
- **Black-box, gray-box, and white-box** differ by the level of information provided; the right choice depends on objectives, with no single option always best.
- **Rules of Engagement** define scope, permitted techniques, load limits, data protection, escalation, and stop conditions. Without valid authorization, do not test.
- A good pentest traces **assets → actors → threat scenarios → controls → observable behavior → impact**, avoiding excessive exploitation.
- **Response codes alone do not prove security** when DB, queue, worker, cache, or storage side effects exist; multi-tenant scenarios require testing object/action/property permissions.
- **Findings must include root cause, preconditions, evidence, severity rationale, remediation, and retest criteria**, minimizing real data in evidence.
- **No findings does not mean no vulnerabilities.** Conclusions must be bound to scope, time, methodology, build, and limitations.
- **Continuous security assurance** connects pentesting to security requirements, fixes, regression tests, release decisions, audits, vulnerability management, and monitoring as systems evolve.

### Guiding References

- **NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment:** methodology for planning, executing, and evaluating security tests.
- **OWASP Web Security Testing Guide (WSTG):** guidance on testing web applications across risk and control categories.
- **OWASP API Security Top 10 (2023):** reference for API risk categories such as BOLA, authentication, BOPLA, BFLA, and business flows.
- **OWASP Application Security Verification Standard (ASVS):** translating security requirements into acceptance criteria and test cases.
- **Penetration Testing Execution Standard (PTES):** reference methodology covering pre-engagement, technical assessment, and reporting phases.
- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** organizing verification and issue management across the SDLC.
- **MITRE CWE:** classifying root causes/weaknesses to describe findings clearly.
- **FIRST CVSS:** reference for evaluating technical severity by version and vector, not replacing business risk.

These sources support methodology and terminology; when applying them, verify document versions, organizational requirements, and actual authorization levels. **The greatest value of penetration testing is not merely finding a weakness, but proving risk within safe bounds and turning that evidence into verifiable remediation.**
