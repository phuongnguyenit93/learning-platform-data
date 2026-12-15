# Control Gap: Identifying and Addressing Control Gaps in a Control Framework

## 1. What Is a Control Gap?

A **control gap** is a **meaningful discrepancy** between the **required** security control state and the **actual or evidenced** state of a system, process, or organization. The target state usually originates from risks, policies, internal standards, applicable obligations, and requirements from the **control framework** selected by the organization.

A control gap can appear in several forms:

- **Missing required control:** for example, no offboarding access revocation process exists.
- **Insufficient control design:** checking only whether a user is logged in without checking permissions per resource.
- **Incomplete implementation scope:** single-record read endpoints are protected, while export endpoints skip the same check.
- **Ineffective control operation:** alerting rules exist yet fail to receive logs from part of production.
- **Missing evidence:** the control may work, yet lacks credible tests, reports, logs, or verification to conclude.
- **Missing governance and accountability:** the control lacks an owner, assessment cadence, or finding-handling path.

Therefore, a **control gap is not synonymous with a specific software vulnerability**. Nor does it mean the system was compromised or that every item lacking evidence is failing. A control gap is information enabling the organization to **verify, prioritize, and address** a distance from the target requirement.

In the **SECURITY_SECURITY_ASSURANCE** module, identifying control gaps bridges the **control framework** and **assurance evidence**: from risk analysis, requirement selection, control design, testing/auditing, logging findings, and remediation through continuous reassessment in development and operations.

> **Principle:** call a requirement “passing” only when suitable grounds exist within the assessment scope. Keep **“insufficient evidence”** separate from **“failed”**, because they describe two different problems requiring different actions.

## 2. Where Do Control Gaps Sit Within a Control Framework?

A **control framework** is a structure helping an organization organize information security objectives, groups, and control activities. References may include **ISO/IEC 27001/27002**, **NIST SP 800-53**, **NIST Cybersecurity Framework**, or **CIS Controls**, depending on goals and scope.

They are not identical in kind:

- **ISO/IEC 27001** sets requirements for an information security management system; Annex A controls and related guidance support selecting and treating risks within applicable scope.
- **NIST SP 800-53** provides a structured catalog of security and privacy controls tailorable to systems and organizations.
- **NIST CSF** organizes desired cybersecurity outcomes by function; assessments must translate outcomes into concrete requirements and evidence.
- **CIS Controls** offer prioritized safeguards and implementation activities; applicability depends on organizational environment and goals.

Teams must record the **name, version/edition, and scope** of the framework in use. Never assume a catalog item is mandatory for every organization and system. Selecting/excluding controls must follow risk assessment methods and real obligations.

### 2.1. Distinguishing Framework, Requirement, Control, and Evidence

| Component | Role | Illustrative Example |
|---|---|---|
| **Framework** | Reference structure organizing objectives and controls | Catalog of access control, monitoring, response domains |
| **Requirement** | Specific mandatory condition for a target per scope and applicability criteria | All customer data read paths must verify resource permissions |
| **Control design** | Proposed mechanism to satisfy the requirement | Tenant-scoped authorization at service/data layers |
| **Control implementation** | Actual deployed mechanism on the system | Data queries bound by `tenantId` from trusted identity |
| **Control operation** | Control execution across requests and operational periods | Unauthorized requests consistently denied per policy |
| **Evidence** | Information verifying design, implementation, and operation | Positive/negative tests, code reviews, logs, test reports |
| **Control gap** | Remaining discrepancy or unproven area | Export endpoint omits tenant filter, or remains untested |
| **Risk decision** | Authorized decision treating/accepting residual risk | Urgent fix, feature pause, time-bound exception |

One real control can **satisfy multiple framework requirements**; one requirement may need **multiple controls**. Hence, never invent a new control solely to make a framework mapping row look neat.

### 2.2. Gap Analysis Is Not Counting Checklist Boxes

Distinguish:

- **Framework coverage:** which controls applicable requirements map to.
- **Design adequacy:** whether control design sufficiently addresses the risk.
- **Implementation coverage:** which systems, endpoints, accounts, and environments deploy the control.
- **Operating effectiveness:** whether the control runs consistently per objective.
- **Assurance evidence coverage:** whether those conclusions have matching evidence.

An organization can map **100% of framework items** yet still carry severe control gaps if a mechanism fails to run. Conversely, a running control may still be flagged as an **evidence gap** if verification proof is insufficient.

## 3. Key Types of Control Gaps

### 3.1. Requirement or Applicability Gap

Occurs when it is unclear **which requirements apply** to assets, data, system types, or real obligations.

Example: the chosen framework covers identity management, yet the organization never translated it into requirements for **service accounts** and **API tokens**. Several controls go unassessed because they were left out of scope.

**Handling:** confirm applicability, update requirements and inclusion/exclusion rationale; consult risk owners, policy owners, or compliance teams.

### 3.2. Design Gap

The control is described, yet the **mechanism does not fully address** the protected risk scenario.

Example: “Has JWT authentication” is insufficient to stop user A from reading user B's data without **object-level authorization**.

**Analysis evidence:** threat models, security claims, data-flow diagrams, design reviews, and bypass scenarios.

### 3.3. Implementation Gap

Design is sound, yet the control is **not deployed accurately or completely**.

Example: the order read API checks permissions, yet batch export queries the database directly without filtering by authorized user.

**Evidence:** code reviews, configs, endpoint inventories, integration tests, build artifacts, and data-path descriptions.

### 3.4. Operating Effectiveness Gap

The control is installed yet **fails to work properly in practice or inconsistently during the period**.

Example: the config scanner ran only during week one before its job was disabled; or alerting rules stopped firing after a log source changed format.

**Evidence:** run schedules, telemetry, logs, inspection reports, incidents, alerts, and drills.

### 3.5. Evidence Gap

Cannot affirm the control passes because **evidence is missing, unsuitable, stale, or mis-scoped**.

Example: docs state “backups are active,” yet lack successful restore evidence; or authorization was tested only on staging after production configs diverged.

**Handling direction:** collect evidence, verify exact build/scope, run tests, or perform supplemental checks. **Insufficient evidence does not prove control failure.**

### 3.6. Ownership, Governance, or Process Gap

Missing accountable owner, exception workflow, test schedule, or remediation mechanism; a governance gap that undermines technical controls.

Example: centralized secret management exists, yet no team owns revoking service secrets when employees switch roles.

**Handling direction:** update owners, RACI, handover procedures, deadlines, verification criteria, and escalation tiers.

### 3.7. Scope and Integration Gap

A shared control protects part of the architecture yet misses **new connection paths and environments**.

Example: the API gateway authenticates external requests, yet internal services expose routes bypassing the gateway; or a multi-tenant system checks permissions only at feature level.

**Handling direction:** define platform vs. product ownership, check every trust boundary, and inspect all in-scope access paths.

| Gap Type | Diagnostic Question | Priority Action |
|---|---|---|
| Requirement/applicability | Do we know exactly what is mandatory for this target? | Define scope and requirements |
| Design | Does the mechanism mitigate the right threat? | Design/revise control |
| Implementation | Is the mechanism enforced at every point needing protection? | Update code/config/integration |
| Operation | Did it run accurately and steadily during the period? | Fix operations, monitoring, and response |
| Evidence | Is there sufficient basis to conclude pass or fail? | Test, review, audit, retain evidence |
| Ownership/process | Who maintains it, detects drift, and fixes gaps? | Assign roles, workflows, escalation |
| Scope/integration | Are new paths, regions, and shared systems covered? | Expand inventory, coverage, and tests |

One finding can span **multiple types**. During investigation, apply multiple tags and split into concrete actions rather than forcing everything into one label.

## 4. Defining Target State Before Measuring Gaps

### 4.1. Applicability: Which Framework Items Truly Need Assessment?

Before judging missing/sufficient, know:

1. Which framework, version/edition, and approved scope are used?
2. Which assets, business processes, data, environments, and third parties sit in scope?
3. Which risks and security objectives need treatment?
4. Which internal or external obligations **genuinely apply**?
5. Which controls are selected, which are not applicable, with what rationale and approval authority?
6. Are different evidence types required for **design**, **implementation**, and **operation**?

In an ISO/IEC 27001 management system, reviewing control applicability and **rationale for selection or exclusion** is typically captured in a **Statement of Applicability (SoA)** per the applicable standard version. An SoA is not a tool to arbitrarily drop mandatory obligations; it must reflect formal risk treatment and governance.

In other frameworks, teams may use an **applicability matrix**, control register, or profile. Formats vary, yet the rule holds: **never mark an item a gap merely because it sits in a reference list; nor ignore a critical risk merely because a catalog item omits that exact scenario name**.

### 4.2. Defining a Measurable Target State

“Needs good access control” is too vague. A target state should state:

> “Every access path to customer invoices in the Billing API must verify permissions on the exact object and tenant. Unauthorized requests must return no invoice details. Detail read, list, and export paths must carry test evidence on the target release.”

Teams can then evaluate concretely: which endpoints have controls, which tests ran, which risks remain uncovered, and when the gap can close.

### 4.3. Do Not Mistake Tool Status for the Final Goal

“WAF enabled,” “SIEM purchased,” “vulnerability scanner ran” describe solutions, not effectiveness criteria.

Ask instead:

- Does the WAF mitigate the stated attack scenario, and what bypasses exist?
- Does the SIEM ingest critical logs, fire alerts, and drive responders to action?
- Does vulnerability scanning cover full scope, fix findings, and retest?
- Does authorization block unauthorized resource access across all protected entry points?

## 5. Step-by-Step Control Gap Analysis Process

### Step 1. Initiate Assessment and Lock Scope

Identify the assessment:

- Assessment ID, objective, date, and timeframe.
- Framework ID + version/edition; relevant policy and standard versions.
- Assets, services, environments, vendors, and data classes.
- Assessors, control owners, risk owners.
- Assessment criteria, schedule, tools, and scope limitations.

If assessing only 5/20 services, document **which sample was inspected**; never extrapolate conclusions to all 20 services.

### Step 2. Build Applicability and Control Mapping

Map from **objectives/framework requirements** to **real controls** and **security claims**.

| Framework Domain / Objective | Illustrative Internal Requirement | Current Control | Asset / Scope |
|---|---|---|---|
| Access management | Every data read path must verify resource permissions | Object authorization | Billing API |
| Secret protection | Secrets must not reside in source code and need access control | Secrets manager + scanner | CI/CD and runtime |
| Logging/monitoring | Critical admin events must be traceable and reviewed | Audit logs + alerts | Admin services |
| Resilience | Critical data must recover within approved targets | Backups + restore exercises | Database |
| Change control | Only approved artifacts reach production | Branch protection, CI/CD approvals | Build/deploy pipeline |

Domains here are **illustrative**, not official clause citations from any framework. When reporting compliance to a specific standard, use the **exact control codes and text of the adopted edition** in organizational governance records.

### Step 3. Gather Current State and Evidence

Compare each control against:

- Architecture, threat models, data flows, trust boundaries.
- Source code, IaC, IdP/gateway/database configurations.
- Deployment logs, asset inventories, user/service account privileges.
- Unit, integration, security test, pentest, and scan results.
- Periodic operational reviews, monitoring, and drills.
- Findings, exceptions, action tracking, incidents, and near-misses.
- Risk approval minutes with still-valid assumptions.

Every piece of evidence should carry **source, timestamp, system, environment, version, creator, and reviewer**. Relying on an undated screenshot easily leads to wrong conclusions.

### Step 4. Assess Design, Implementation, and Operation

Verify sequentially:

1. **Design adequacy:** does the control handle the objective and noteworthy failure modes?
2. **Implementation coverage:** does the control reach every applicable target/access path?
3. **Operating effectiveness:** did the control run properly within the assessment scope and period?
4. **Evidence sufficiency:** are docs/tests/logs enough to support a conclusion?
5. **Ownership:** is someone accountable for maintaining, testing, and fixing gaps?

Conclude only on what was inspected. If negative tests for `GET /api/invoices/{id}` pass while export remains untested, record **partial/evidence gap**, never assuming “all APIs are safe.”

### Step 5. Classify Gaps and Statuses

A reference status set:

| Status | Interpretation | Action |
|---|---|---|
| **Implemented and verified** | Control meets criteria within tested scope with suitable evidence | Monitor changes and reassess periodically |
| **Partial** | Meets only part of requirement/scope or has bounded flaws | Record exact gap, clarify coverage |
| **Failed / ineffective** | Evidence shows failure to meet criteria | Remediate and assess risk |
| **Not implemented** | Needed control does not exist yet | Design and implement |
| **Insufficient evidence** | Lacks basis to decide pass or fail | Supplement tests/reviews/audits |
| **Exception approved** | Unmet yet covered by valid conditional exception decision | Track risk and expiration; do not count as passing |
| **Not applicable** | Formal substantiated basis that requirement does not apply | Save rationale and revisit if scope changes |

**Note:** “Exception approved” is a governance status, not an alchemy turning **failed** controls into **effective**.

### Step 6. Assess and Prioritize by Risk

Never prioritize purely by **gap counts** or tool severity labels. Consider:

- **Assets and consequences:** which data, how many affected users, confidentiality/integrity/availability impact?
- **Threats and exposure:** realistic attack path, verified exploitability, required privileges?
- **Nature of gap:** completely missing control, broken operation, or merely missing evidence?
- **Existing mitigations:** do other verified controls reduce impact?
- **Scope:** count of systems, tenants, accounts, deployment regions.
- **Confidence in conclusion:** direct evidence or extrapolated from small samples?
- **Obligations:** mandatory rules or non-deferrable contractual deadlines?

You may use **High / Medium / Low** tiers per organizational methodology. An **evidence gap** carrying huge potential impact may demand urgent verification even before control failure is confirmed.

### Step 7. Choose Treatment and Assign Actions

| Gap Type | Typical Action | Closure Condition |
|---|---|---|
| Unclear requirement/scope | Confirm applicability, clarify requirement | Scope and decision under proper authority |
| Missing design | Revise security design, add control | Design review and clear acceptance criteria |
| Missing code/config | Implement fix, add tests | Retest on target build and exact scope |
| Operating failure | Fix monitoring/jobs/runbooks, resolve dependencies | Period-appropriate operational evidence |
| Missing evidence | Run supplemental tests/reviews/audits | Sufficient evidence for security claim |
| Missing ownership | Appoint control owner and RACI | Clear accountability and escalation path |
| Exception | Assess residual risk and time-bound authorized approval | Active exception or fixed & retested control |

Each finding needs **gap ID, risk ID, action owner, priority, due date, plan, required evidence, and verifier**. Where severe active risk exists, temporarily disable the feature or mitigate immediately without waiting for paperwork.

### Step 8. Verify Fixes and Update Risk/Evidence

A control gap **must not close** merely because a PR merged, docs updated, or a ticket moved to Done. Verification should include:

1. Checking deployed version and affected scope.
2. Re-running the previously failing scenario plus related regression tests.
3. Checking the rest of the system for similar bypasses.
4. Updating evidence with exact build, config, timestamp, and reviewer.
5. Re-evaluating effectiveness and residual risk, noting limitations.
6. Closing the finding per agreed criteria and proper approval.

If retests show one endpoint fixed while export still leaks data, **the gap remains unresolved in target scope**.

### Step 9. Continuous Tracking and Framework Mapping Updates

Gap analysis does not happen only before audits. Whenever new APIs, IdP swaps, vendor changes, dependency upgrades, data shifts, or framework updates occur, review:

- Did applicability and control mappings change?
- Which controls are impacted and need retesting?
- Did evidence expire or mismatch the live release?
- Do exceptions remain valid, and must risk owners revisit them?
- Did vulnerabilities/incidents expose inadequate control design?
- Has a new framework version been approved for adoption?

The aim is **continuous assurance**, not scrubbing a gap sheet once at quarter-end.

## 6. Control Gap Assessment and Resolution Diagram

~~~mermaid
flowchart TD
    A["Select framework, version, scope, and applicability"] --> B["Map objective/requirement to control and owner"]
    B --> C["Collect design, config, tests, and operating evidence"]
    C --> D{"Sufficient basis to assess?"}
    D -- "Not yet" --> E["Log evidence gap, gather extra verification"]
    E --> C
    D -- "Yes" --> F{"Does control satisfy claim & scope?"}
    F -- "Yes" --> G["Record verified and conclusion limits"]
    F -- "No" --> H["Classify design/implementation/operation/scope gap"]
    H --> I["Assess likelihood, impact, and residual risk"]
    I --> J["Select treatment, assign owner, deadline, closure criteria"]
    J --> K["Execute fix or authorized exception"]
    K --> L["Retest, review evidence, and update risk"]
    L --> F
    G --> M["Monitor changes and next assessment cycle"]
    M --> A
~~~

This diagram shows the normal flow. If a **critical live threat** appears, teams must simultaneously apply immediate mitigations or incident response rather than waiting for mappings and paperwork to finish.

## 7. End-to-End Example: Framework Gap in a Java/Spring Boot Invoice Export API

### 7.1. System and Target Requirement

Suppose a SaaS platform runs a **Billing API** in Java/Spring Boot. Invoice data is tenant-isolated so tenant A **must not view tenant B's invoices** without explicit delegation.

The organization picks an access-control objective group from its control framework and turns it into an illustrative internal requirement:

> **AUTHZ-OBJ-01:** All invoice read, search, and export paths must verify the current identity's permissions on each object or result scope; never return out-of-scope data.

**Security claim:** “A tenant A user cannot access tenant B's invoice content via detail GET, list, or export endpoints unless validly authorized under policy.”

This internal requirement is **illustrative**, not verbatim clause text or an official code from ISO/NIST/CIS.

### 7.2. Data Flow and Trust Boundaries

~~~mermaid
flowchart LR
    U["Client tenant A (untrusted)"] -->|"JWT, invoiceId, filter"| G["API Gateway"]
    G --> A["Billing API (Spring Boot)"]
    A --> DB[("Invoices DB")]
    A --> Q["Export Queue"]
    Q --> W["Export Worker"]
    W --> OBJ[("Object Storage")]
    A -->|"Export job/status"| U
    W -. "Creates export file per verified identity/rights" .-> OBJ
~~~

A dangerous assumption is **“the client is logged in, so they can export all invoices.”** Authentication does not replace per-resource authorization, and detail-GET checks do not automatically propagate to file-generating workers.

Verify:

- How Gateway and Billing API handle identity/tenant context.
- Whether controller/list/export share the same authorization policy.
- Whether workers receive verified identity/scope or merely a client-supplied tenant ID.
- Whether object storage enforces user/tenant-scoped downloads and link expiry.
- Whether altering requests, job IDs, or download paths exposes others' data.

### 7.3. Current-State Assessment and Hypothetical Findings

| Flow | Hypothetical Evidence | Determination |
|---|---|---|
| GET /api/invoices/{id} | Tests show A reads A, A reading B is denied | **Verified** for tested endpoint/build |
| GET /api/invoices | Tenant filter exists in code, yet lacks mixed-data tests | **Insufficient evidence** for result set |
| POST /api/invoices/export | Simulated test shows A's file includes B's invoices | **Confirmed implementation/operating gap** in test scenario |
| GET /api/exports/{jobId}/download | No file-download authorization test yet | **Evidence gap**; pass/fail inconclusive |
| Export worker → object storage | Unclear principal and file-permission model | **Design/ownership question** to clarify |

All results in this table are **hypothetical scenarios for study**, not findings on a real system.

A sharper statement than “Billing API is insecure” is:

> “Evidence shows the export path fails requirement AUTHZ-OBJ-01 in the scenario where A exports B's data. List and download paths lack sufficient evidence. Detail GET passed executed tests; export must be fixed, download paths assessed, and the deployed release retested.”

### 7.4. Control Design at the Java Layer

For reading a single invoice, query by **invoiceId and tenantId drawn from a trusted security context**:

~~~java
@Service
public class InvoiceQueryService {
    private final InvoiceRepository invoices;
    private final CurrentTenant currentTenant;

    public InvoiceQueryService(InvoiceRepository invoices,
                               CurrentTenant currentTenant) {
        this.invoices = invoices;
        this.currentTenant = currentTenant;
    }

    @Transactional(readOnly = true)
    public InvoiceView read(UUID invoiceId) {
        UUID tenantId = currentTenant.requireVerifiedTenantId();

        return invoices.findByIdAndTenantId(invoiceId, tenantId)
            .map(InvoiceView::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
~~~

This is **illustrative code**, not standalone runnable; `InvoiceRepository`, `CurrentTenant`, and `InvoiceView` must be implemented in the project. `CurrentTenant` must resolve the tenant from authenticated identity and **verify the principal is permitted to act in that tenant**, rather than reading an unverified claim or client parameter. Special policies for admin roles or valid delegations must be tested separately.

Return **403** or **404** when unauthorized per API policy; never disclose out-of-scope invoice data under any case.

**Important:** a control in `read()` does not secure the **export** endpoint. Export paths must scope the **entire invoice set**, pass verified permission scope to the worker, and control download permissions. Never place an arbitrary `tenantId` in a job payload and assume it is trustworthy.

### 7.5. Test Plan Clarifying Gaps and Proving Fixes

| Test | Data & Behavior | Expected Outcome |
|---|---|---|
| A reads A's invoice | A authorized, invoice belongs to A | Returns right data |
| A reads B's invoice | B in different tenant, A unauthorized | Denied with no content leaked |
| A lists with mixed A/B data | DB holds invoices from both tenants | Only A's authorized invoices appear |
| A exports mixed A/B dataset | Job builds file from mixed data | File contains zero B invoices |
| A alters filter, ID, or job ID | Tampers parameters to bypass filtering | Grants no out-of-policy access |
| B downloads A's export job | B unauthorized for A's job/file | Denied |
| Validly delegated role | Policy grants conditional scoped access | Accesses exact granted scope only |
| Missing, invalid, or expired token | No valid identity | Denied per authentication policy |
| Patched release | Target build and configuration | Retest passes alongside other-path regressions |

A negative test with Spring Security Test might look like:

~~~java
@Test
void userFromTenantACannotReadTenantBInvoice() throws Exception {
    mockMvc.perform(
        get("/api/invoices/{id}", invoiceOwnedByB)
            .with(jwt().jwt(jwt ->
                jwt.claim("tenant_id", tenantAId.toString())))
    )
    .andExpect(status().isNotFound());
}
~~~

This snippet illustrates **testing intent** only; configure MockMvc, security mappings, fixtures, Principals, and variables `invoiceOwnedByB`, `tenantAId` appropriately. Mocked JWTs in tests **do not replace** verifying signatures, issuers, audiences, and role mappings in real integration environments. Check more than status codes: assert the response **contains no out-of-scope data**.

Once export is fixed, tests must inspect **generated file contents** on mixed A/B datasets; seeing the API return HTTP 200 is insufficient to prove export permissions work.

### 7.6. Gap Register for the Scenario

The YAML below is a **hypothetical record**, carrying no real audit evidence:

~~~yaml
gap_id: "GAP-AUTHZ-DEMO-009"
framework:
  name: "Internal reference control framework"
  edition: "demo-revision"
requirement:
  id: "AUTHZ-OBJ-01"
  claim: "All read and export paths return only authorized data"
scope:
  service: "billing-api"
  environment: "integration"
  build: "demo-build-before-fix"
  functions:
    - "GET /api/invoices/{id}"
    - "GET /api/invoices"
    - "POST /api/invoices/export"
    - "GET /api/exports/{jobId}/download"
asset: "Tenant invoice data"
gap:
  types:
    - "IMPLEMENTATION"
    - "OPERATING"
  confirmed_scenario: "A exported tenant B invoices in simulated test"
  evidence_gaps:
    - "List not yet tested with mixed data"
    - "Download file authorization not yet tested"
risk:
  likelihood: "NEEDS_ASSESSMENT"
  impact: "HIGH_IF_SENSITIVE_DATA_LEAKED"
  confidence: "HIGH_FOR_CONFIRMED_SIMULATED_TEST"
  risk_owner: "Billing Product Owner"
control_owner: "Billing API Tech Lead"
action_owner: "Billing Engineering Team"
treatment:
  strategy: "MITIGATE"
  actions:
    - "Filter exported data by verified authorization"
    - "Verify permissions on export jobs and downloads"
    - "Add integration/e2e tests and review worker"
  closure_criteria:
    - "Retest A/B, list, export, and download on target build"
    - "Review confirms no bypass paths remain in scope"
  verification_status: "PENDING"
evidence:
  - ref: "TEST-DEMO-BILLING-EXPORT"
    actual_run_link: null
exception:
  approved: false
  approval_ref: null
~~~

In real records, add timestamps, assessors, real evidence links, risk ratings per organizational methodology, deadlines, and decision history. Never leave placeholder assumptions inside formal compliance reports.

## 8. From Gap to Verifiable Remediation

### 8.1. Root-Cause Analysis

For instance, “export lacked authorization” may stem from:

- Requirements mentioned only “GET endpoints” and omitted batch/export.
- Design assumed the API gateway handled all authorization.
- The worker used a broad-read DB account without carrying principal context.
- Code review lacked a permission checklist for new endpoints.
- Test suites verified only happy paths without negative cases.
- No owner was assigned for object storage downloads.

These are **multi-layered root causes**. Patching one line of code may leave requirement and testing gaps that let the bug recur.

### 8.2. What Must a Remediation Plan Answer?

| Field | Purpose |
|---|---|
| Gap ID / risk ID | Connects finding to risk assessment |
| Requirement / control ID | Identifies which criteria must be satisfied |
| Root cause | Pinpoints why the control fell short |
| Action owner | Who is accountable for execution |
| Due date / milestone | Deadlines and escalation conditions |
| Temporary mitigation | Reduces exposure while fix is pending |
| Fix design | Proposed change and impact scope |
| Verification method | Which tests, reviews, audits, or drills apply |
| Closure criteria | Clear closing rules, not merely “fixed” |
| Reviewer / risk approver | Who verifies, who decides residual risk |
| Next reassessment trigger | When the conclusion must be revisited |

Retest evidence must bind to the **exact build, environment, and scope**, avoiding scenarios where staging passes while production still runs old code.

### 8.3. Temporary Controls and Compensating Controls

When immediate fixes are blocked, teams may apply compensating measures like **temporarily disabling exports**, restricting access, or adding manual approvals—if suited to the threat and permitted.

However:

- A WAF does not fix broken object authorization.
- Putting an endpoint behind a VPN may not stop abused internal accounts.
- Monitoring anomalous behavior does not recall leaked data.
- A compensating control requires **clear objective, scope, evidence, and expiry**.

Accepting **residual risk** or exceptions belongs to authorized roles under governance rules. Never use “Exception approved” to relabel a failing control as “Implemented and verified.”

## 9. Evidence Quality and Assurance Conclusions

### 9.1. Attributes to Evaluate

| Attribute | Question |
|---|---|
| **Relevance** | Does evidence verify the exact claim/requirement? |
| **Scope** | Right system, tenant, endpoint, environment, and timeframe? |
| **Freshness** | Matches active build/config; what changed since? |
| **Coverage** | Tested negative, positive, boundary cases, and alternate flows? |
| **Integrity** | Clear provenance, creator/tool, verifiability, tamper protection? |
| **Repeatability** | Can assessment steps be re-run or reconstructed if needed? |
| **Independence** | Reviewer sufficiently independent per risk and audit rules? |
| **Retention** | Records stored securely for the policy-mandated duration? |

**A passing test report does not replace a coverage matrix.** If 10 tests pass yet none test export, you cannot use them to close an export gap.

### 9.2. Sampling and Inference Limits

When checking many apps or control instances, **sampling** may be needed:

- Define the population: count of services, endpoints, accounts, or records.
- Define sampling method: risk-based, volatility-based, control-type, structured random...
- Record sample size, timestamps, and excluded items' characteristics.
- State whether sample findings expand investigation to the rest.
- Never claim statistical confidence if the sampling method does not support it.

For instance, checking 8/40 services and seeing all pass **does not prove** the other 32 pass. It supports conclusions only for the sample and stated reasonable assumptions.

### 9.3. What Should Conclusion Statuses Mean?

- **Verified in scope:** meets tested criteria; states scope and limits.
- **Failed:** evidence shows requirements are unmet.
- **Partially verified:** part has evidence; remainder remains untested.
- **Insufficient evidence:** lacks basis to conclude pass or fail.
- **Exception with residual risk:** unmet yet governed conditionally; never marked “pass.”
- **Not applicable with rationale:** approved basis that the requirement does not apply.

A credible report reads like:

> “Invoice permission checks pass detail-GET cases on evaluated build X. The export path is confirmed failing; the download path lacks sufficient evidence. Cannot conclude the overall control group meets framework requirements; remediate and retest before revisiting residual risk.”

This beats “Access control = 80% compliant” lacking denominator definitions and failure context.

## 10. Measuring Control Gaps With KPIs/KRIs

Useful metrics **expose real gaps and track remediation**, rather than counting labeled spreadsheet rows.

| Metric | Usage | Warning |
|---|---|---|
| **Applicable requirements mapped** | Mapped applicable requirements / total applicable requirements | Mapping does not prove control effectiveness |
| **Verified control coverage** | Controls/scopes with passing evidence / total applicable controls/scopes | Never treat every control as equal risk weight |
| **Critical gap age** | How long critical gaps remain open | Separate real control gaps from missing evidence |
| **Verified remediation rate** | Gaps closed post-retest / gaps due for evaluation | “Ticket Done” is insufficient |
| **Repeat gap rate** | Rate of issues recurring post-remediation | Watch for shifts in threat and scope |
| **Evidence currency** | Share of evidence valid for current version and period | “File exists” with wrong scope does not count |
| **Exception overdue** | Overdue exceptions, risk level, and exposure window | Approved exceptions still carry residual risk |
| **Time to assign owner** | Time from logging gap to assigning action owner | Paper owners lack authority to resolve |
| **Control drift frequency** | Baseline deviation rate and persistence | Weigh impact of each drift |
| **High-risk scope unassessed** | Critical assets lacking adequate evaluation | Never hide “unknown” inside averages |

**Illustrative example:** 30 controls apply in scope. Eighteen pass with evidence, 4 fail, 5 lack sufficient evidence, 2 hold exceptions, and 1 is under assessment. **Verified coverage = 18/30 = 60%**, not 24/30 by counting “4 being fixed and 2 with exceptions.”

That 60% figure **does not mean the system is 60% secure**. One control governing signing keys or tenant isolation can outweigh many low-risk administrative controls.

### 10.1. Quality Metrics, Not Just Counts

Setting a target solely to “cut gap counts” tempts teams to flip **Failed** to **Unknown**, or delete inconvenient rows. Sound metrics watch:

- Risk exposure trends and **open critical gaps**.
- Share with **valid evidence** and passing retests.
- Recurring gaps caused by unfixed root causes.
- Expired exceptions, scope shifts, and unassessed areas.
- Early gap detection speed when systems change.

## 11. Roles and Responsibilities

| Role | Duty | Do Not Infer |
|---|---|---|
| **Framework / GRC owner** | Maintains framework mappings, versions, applicability, and gap reporting | Does not self-declare controls operate well |
| **Risk owner** | Assesses impact and decides residual risk treatment/acceptance per authority | Not automatically the technical implementer |
| **Control owner** | Designs, ensures implementation/operation and evidence; coordinates gap fixes | Lacks authority to accept every risk |
| **Engineering / SRE / operator** | Implements, tests, monitors, supplies evidence, and retests | Merged PRs do not auto-close findings |
| **Security architect/analyst** | Evaluates threat scenarios, designs controls and verification methods | Does not replace business risk owners |
| **Assurance reviewer / auditor** | Independently assesses evidence when needed; reports limits and findings | Does not execute remediation while auditing |
| **Policy / standard owner** | Defines mandatory rules, versions, and scope of applicability | Catalog lists do not invent ungrounded obligations |

For shared controls, clarify **who owns the platform control, who configures per-service integrations, and who synthesizes conclusions**. For example, an IdP handles authentication, yet each app must verify authorization by feature and resource.

### 11.1. Illustrative RACI

*R = Responsible; A = Accountable; C = Consulted; I = Informed.*

| Activity | Framework/GRC owner | Control owner | Engineering/Ops | Risk owner | Assurance/audit |
|---|---|---|---|---|---|
| Select framework, applicability, and mapping | **A/R** | C | C | C | C |
| Supply evidence and assess current control state | C | **A** | R | I | C |
| Independent evidence review (when required) | C | C | C | I | **A/R** |
| Evaluate business impact and treat risk | C | C | C | **A/R** | I |
| Remediate control gaps | I | **A** | R | C | C |
| Retest, update mappings and gap status | **R** | **A** | R | I | C |
| Accept residual risk within authority | I | C | C | **A/R** | I |

This RACI is illustrative only; actual authority follows organizational structure. Someone who wrote code and ran unit tests does not automatically supply independent assurance for high-risk controls.

## 12. Common Pitfalls

### 12.1. Comparing Frameworks by Control Name Without Checking Applicability

**Wrong:** seeing “backup control” in a catalog and concluding every component needs the same backup mechanism.

**Right:** identify assets, risks, scope, and mandatory criteria; record substantiated rationales for inclusion and exclusion.

### 12.2. Treating a Signed Policy as Proof a Control Passes

A policy may mandate MFA while service accounts or some admin accounts still lack protection. **Assess implementation and operating effectiveness**, not mere existence.

### 12.3. Equating “Missing Evidence” With “Control Failed”

Missing restore tests do not prove backups are corrupted, yet **are insufficient to confirm recoverability**. Keep statuses separate and assign assessment actions.

### 12.4. Assuming a Shared Control Covers Every Service

Having an authenticating gateway does not mean internal endpoints or workers enforce resource-level authorization. **Verify shared responsibilities and each integration path.**

### 12.5. Using Vulnerability Severity Scores as Final Risk

Technical scores omit asset criticality, business impact, exposure, or control effectiveness. **Evaluate risk scenarios and evidence separately.**

### 12.6. Scoring Coverage and Claiming Percentage Security

If 95% of controls pass yet the remaining 5% cover signing keys or sensitive data access, calling the system “95% secure” is wrong. **Report materiality, gap types, and unverified areas.**

### 12.7. Closing Findings Upon Ticket Creation or PR Merge

**Implementation work is not proof of success.** Retest on the target build/environment and ensure similar paths lack the flaw.

### 12.8. Shrinking Gaps by Issuing Unlimited Exceptions

Exceptions do not make controls more effective. **Require authority, risk assessment, compensating controls, deadlines, and reassessment schedules**; internal decisions cannot waive mandatory external obligations.

### 12.9. Failing to Update Mappings Across Framework Versions

A new framework or internal standard version can alter scope/criteria. **Track IDs, editions, mapping history, and impact**; never reuse old evidence for new requirements without checking fit.

### 12.10. Overlooking Business Logic Flaws

Dependency scans may pass while **user A exporting B's data** is an authorization gap absent from CVE feeds. **Combine threat modeling, logic reviews, negative tests, and business-flow testing.**

## 13. Control Gap Assessment Checklist

- [ ] Framework/standard has approved name, version, scope, and applicability rules.
- [ ] In-scope assets, data, environments, and systems are clearly defined.
- [ ] Mandatory requirements carry IDs, testable descriptions, and owners.
- [ ] Excluded items carry rationale, evidence, and appropriate sign-off.
- [ ] Requirements map to real controls, not merely tool names.
- [ ] Design effectiveness, implementation coverage, and period operation are assessed.
- [ ] Evidence carries build, timestamp, environment, source, outcomes, and reviewer.
- [ ] New flows, workers, batches, exports, and trust boundaries are inspected.
- [ ] Gaps are classified: requirement, design, implementation, operation, evidence, or ownership.
- [ ] **Failed**, **Partial**, **Insufficient evidence**, **Not applicable**, and **Exception approved** remain distinct.
- [ ] Priority reflects risk scenarios, impact, and exposure—not checklist counts alone.
- [ ] Every gap has control owner, risk owner, action owner, due date, and closure criteria.
- [ ] Exceptions include risk assessment, approval, compensating controls, and expiration date.
- [ ] Fixes are deployed and **retested on the relevant environment/build**.
- [ ] Framework mappings, control register, risk register, and evidence are updated.
- [ ] Reassessment triggers exist for architecture, framework, standard changes, or incidents.
- [ ] Conclusions claim passing only within **evidence-supported scope**.

Checklists coordinate work; **checking every box does not replace assurance or audit outcomes**.

## 14. Self-Check Questions

1. How does a control gap differ from a vulnerability and an incident?
2. Why isn't an item appearing in a framework automatically mandatory for every system?
3. If a control has code and configuration yet no tests, which status applies? Why avoid guessing pass/fail?
4. Distinguish design gap, implementation gap, operating gap, and evidence gap using a multi-tenant data export API.
5. Why does testing detail-GET authorization fail to prove export and file-download endpoints are safe?
6. Can a centralized IdP control be treated as fully “inherited” by every app? Which duties remain at the service?
7. When one gap impacts multiple framework requirements, should teams build identical duplicate fixes? How should it be mapped?
8. When can a requirement be marked Not applicable, and who confirms it?
9. If 18/30 controls are verified passing, 2 hold exceptions, 5 lack evidence, and 5 fail, how should verified rate be reported? Can we say the system is 60% secure?
10. If code is fixed yet not deployed to production, is the gap eligible to close?
11. Which fields should a remediation record hold for an unauthorized export finding?
12. How do risk owner and control owner duties differ when accepting residual risk?
13. When a framework updates editions or a new service launches, which mappings and evidence need re-evaluation?
14. Why does small sampling fail to prove the entire control catalog is properly implemented?

## 15. Summary

A **control gap** is the **distance between required control expectations and what is actually implemented, operating, or provable**. Within a **control framework**, begin with scope and **applicability**, map requirements to controls and evidence, clearly distinguish **design gaps, implementation gaps, operational failures, missing evidence, and missing ownership**, and prioritize by **actual risk**. Every addressed gap needs accountable owners, closure criteria, and **retesting/verification**; approved exceptions never convert into passing status. The value of control gap analysis in **SECURITY_SECURITY_ASSURANCE** is creating a continuous, traceable assurance loop—**risk → framework requirement → control → evidence → finding → remediation → retest → residual risk decision**—empowering evidence-based security conclusions rather than mere checklists.
