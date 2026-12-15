# Development Team Responsibilities in Security Assurance Governance

A feature can pass business logic requirements, clear hundreds of unit tests, and deploy cleanly yet still introduce a severe security vulnerability. For example, the API `GET /api/orders/{id}` returns an order by ID without verifying whether the caller is authorized to view that order. The development team says "login is enforced," operations says "TLS is enabled," while the security team only learns about it after an incident occurs. No one can point to **who is accountable for implementing authorization controls, who verifies them, where the evidence resides, and how findings are handled**.

This is a **security governance** problem. Within the `SECURITY_SECURITY_ASSURANCE` program, the development team is directly responsible for translating risks and security objectives into testable requirements, designing and implementing security controls, collecting verification evidence, and remediating findings per process. The goal is not merely "writing secure code," but having a **credible basis to evaluate how well the system meets security objectives and under what limitations**.

> **Core principle:** The development team owns the security quality of the software it builds and maintains. **Accepting residual risk** and **independent assurance evaluation** must have clearly defined roles, authority, and evidence; never assume a single developer can implement, self-approve exceptions, and declare the system safe.

## 1. Defining "responsibility" in software development

Security is a collaborative responsibility, yet collaboration only works when each activity has a **doer**, an **accountable decision owner**, **consulted specialists**, and **informed stakeholders**. In a small organization, one person may hold multiple roles; when that happens, explicitly record which role is being exercised and apply peer checks commensurate with risk.

| Role | Key responsibilities related to assurance |
|---|---|
| **Development team / Tech Lead** | Understand feature risks; propose and implement controls; write tests; review code; fix defects; maintain version-linked evidence |
| **Product Owner / Risk Owner** | Define business impact, prioritize requirements, balance risks against business goals; approve or escalate risk acceptance within authority |
| **Security / AppSec** | Supply policies and criteria; support threat modeling, design reviews, deep security testing; advise on severity and evaluate gaps |
| **Platform / DevOps / Operations** | Operate infrastructure, secret management, CI/CD, environment permissions, monitoring, and deployment mechanisms; supply operational evidence |
| **Security assurance / independent audit** | Verify completeness and reliability of evidence and compliance with criteria within assessment scope; report unproven areas |
| **Incident Response / SOC** | Investigate alerts and incidents, coordinate containment, preserve evidence; development assists with root-cause analysis and application fixes |

**Ownership does not mean authority to self-accept all risks.** The development team can propose remediation priorities, timelines, and mitigations, yet exceptions with significant organizational impact must be approved by the risk owner or delegated authority per policy.

### Reference RACI matrix

In the matrix below: **R (Responsible)** executes the work; **A (Accountable)** holds ultimate accountability for the decision/outcome; **C (Consulted)** provides input; **I (Informed)** is kept updated. Each activity has one primary A role to avoid authority gaps.

| Activity | Development | Product / Risk Owner | AppSec / Assurance | Platform / Ops |
|---|:---:|:---:|:---:|:---:|
| Determine business impact and risk priority | R | **A** | C | C |
| Specify security requirements for a feature | **A/R** | C | C | C |
| Design and implement controls in the application | **A/R** | I | C | C |
| Code review and security testing of changes | **A/R** | I | C | C |
| Establish shared security policies/verification criteria | C | C | **A/R** | C |
| Configure and protect application runtime infrastructure | C | I | C | **A/R** |
| Prepare evidence for a feature/release | **A/R** | I | C | R |
| Independently evaluate suitability of evidence | C | I | **A/R** | C |
| Approve residual risk acceptance within authority | R | **A** | C | C |
| Fix application defects and run regression tests | **A/R** | I | C | C |
| Handle operational incidents, coordinate remediation | R | I | C | **A** |

This is an **illustrative responsibility structure**, not a mandatory chart for every enterprise. For critical security cases, assessors or approvers may need independence from control builders; actual incident handling ownership may also rest with Incident Response rather than Ops.

## 2. Responsibilities across the development lifecycle

The development team contributes to creating assurance evidence at **every stage**, rather than waiting for an end-of-cycle pentest or audit.

```mermaid
flowchart TD
    A["Understand assets, data flows, and risks"] --> B["Specify security requirements and criteria"]
    B --> C["Design controls; review trust boundaries"]
    C --> D["Secure coding, review, and testing"]
    D --> E["Collect evidence tied to commit/build"]
    E --> F{"Meets release criteria?"}
    F -- "No" --> G["Finding: triage, fix, or treat risk"]
    G --> D
    F -- "Yes, within verified scope" --> H["Release per process"]
    H --> I["Monitor, intake vulnerabilities, fix, and re-verify"]
    I --> A
```

| Stage | What development must do | Traceable evidence / outputs |
|---|---|---|
| **Requirements initiation** | Clarify sensitive assets, data flows, users, abuse cases; identify risks with Product and Security | User stories, threat model, risk IDs, and prioritization decisions |
| **Design** | Clarify trust boundaries, architecture, authentication/authorization checkpoints, logging policies, and failure handling | Design review, data flow diagrams, list of security controls |
| **Implementation** | Secure coding, dependency and secret management, positive/negative test suites, updating required docs | Commits, pull requests, reviews, test cases, and change records |
| **Integration / CI** | Set up or maintain SAST, dependency scanning, secret scanning, and automated security tests; triage results | Build-linked scan and test results, finding list, and dispositions |
| **Pre-release** | Verify release security criteria; coordinate checks on configs, permissions, rollback, and open risks | Release checklist, test report, approved exceptions if any |
| **Operations** | Support observability, analyze application incidents, update threat models, and patch reported vulnerabilities | Patches, regression results, incident handling logs, claim reassessment |

The **shift left** principle brings risk analysis and verification earlier to reduce post-deployment defects. However, **shift left does not eliminate operational verification**: configurations, dependencies, access permissions, and threat models can shift after release.

## 3. Turning risks into requirements and security controls

If a ticket merely says "add security," implementers struggle to know when it is done and assessors lack objective criteria to conclude. Development must collaborate to specify:

1. **Assets to protect:** user data, orders, tokens, payment systems, API availability.
2. **Actors and entry points:** standard users, administrators, service accounts, Internet, queues, jobs, internal APIs.
3. **Risk scenarios:** cross-tenant data access, webhook spoofing, price tampering, injection, secret exposure.
4. **Testable security requirements:** "Users cannot read orders belonging to others," with explicit criteria.
5. **Planned risk-reducing controls:** business-layer authorization checks, least privilege, signature verification, validation, encryption, monitoring.
6. **Verification methods:** test cases, code reviews, deployment configuration checks, independent evaluation.
7. **Residual risk and owner:** test limitations, unfixed issues, reassessment timing.

Example of turning a risk into a measurable requirement:

| Element | Illustration |
|---|---|
| **Risk ID** | `RISK-ORD-01`: user reads another user's order by altering `orderId` |
| **Security objective** | Protect data confidentiality and restrict access to the owner |
| **Requirement** | `SEC-ORD-01`: every order-read path returns only data belonging to an authorized principal |
| **Control** | Verify identity from a trusted mechanism; match owner/tenant in service or policy; deny by default |
| **Acceptance criteria** | Legitimate owner can access; non-owners are denied without leaking data; no bypass paths exist |
| **Assessment** | Policy unit tests, API/integration tests, audit of all order-read endpoints, cross-tenant testing |
| **Evidence** | PR reviews, commit-linked test results, relevant IAM configs, release test reports |
| **Residual risk** | New report-export endpoint is not yet in scope; must be added before broadening conclusion |

Pass criteria must evaluate **system side effects**, not merely HTTP status codes. An API returning `403` after already mutating data prior to the permission check still fails the requirement.

## 4. Accountability for secure design and trust boundaries

During design, development must identify **where data flows, who controls each point, which layer holds decision authority**, and what assumptions underpin trusting an identity.

Questions to review during design:

- Where is user/service identity verified? Which claims come from trusted sources versus client-supplied input?
- Before every read/write operation, does the system verify permissions for the **exact data object and tenant**?
- Do less visible flows—batch jobs, cron jobs, queue consumers, exports, caches, or admin endpoints—enforce the same policy?
- Are external parameters and inputs validated, structured safely, and output-encoded for context?
- Where do secrets and encryption keys live; who can view, replace, rotate, or revoke them?
- At which boundaries will authentication errors, authorization errors, connection losses, or timeouts **fail closed**?
- When errors occur, do logs capture enough investigative detail without exposing tokens, passwords, or sensitive data?
- Are there single points of failure affecting availability, and are reasonable degrade/rollback plans defined?

**Development must clarify which layer owns each control.** An authorization rule at the API gateway may also need enforcement inside the service if the service is reachable via queues or internal calls; saying "we have a gateway" is only part of an assurance argument.

For high-impact decisions (changing auth models, tenant isolation, encryption schemes, sensitive data storage), invite AppSec or assessors early and document design decisions alongside open assumptions.

## 5. Coding responsibilities: secure defaults and verifiability

Secure coding is more than following a checklist. Every developer must understand the **trust assumptions of the code they write**, pick safe APIs, and prove behavior across both success and failure paths.

Foundational practices:

| Concern area | What development must control |
|---|---|
| **Authentication / session** | Do not roll custom auth when vetted solutions exist; protect tokens, sessions, lifetimes, and logout |
| **Authorization** | Check permissions at the object/action level; apply least privilege, default deny, and tenant isolation |
| **Input/output** | Validate at boundaries; use parameterized queries against SQL injection; context-aware output encoding against XSS |
| **Outbound service calls** | Verify service certificates/identities; constrain target URLs, redirects, timeouts, and permissions to mitigate SSRF |
| **Secrets / encryption** | Never hardcode or commit secrets; use a secrets manager, key rotation workflows, and vetted algorithms/libraries |
| **Errors and logging** | Do not expose stack traces or sensitive data in responses; log sufficient investigative context per policy |
| **Dependencies** | Source libraries from trusted repositories; track vulnerabilities, patches, and upgrade impact |
| **Concurrency / data integrity** | Enforce transactions, idempotency, race-condition handling, and atomic state transitions where needed |

### Java example: order-owner access control

A small policy can sit in the business layer; the `actor` identity must come from a **trusted authentication context**, never trusting a client-supplied `ownerId`.

```java
import java.util.Objects;

record Order(String id, String ownerId) {}
record Actor(String userId) {}

final class OrderAccessPolicy {
    private OrderAccessPolicy() {}

    static void requireOwner(Order order, Actor actor) {
        if (order == null || actor == null
                || actor.userId() == null
                || !Objects.equals(order.ownerId(), actor.userId())) {
            throw new SecurityException("Access denied");
        }
    }
}
```

Testing the policy with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class OrderAccessPolicyTest {
    private final Order order = new Order("ORD-42", "user-B");

    @Test
    void ownerCanAccess() {
        assertDoesNotThrow(() ->
            OrderAccessPolicy.requireOwner(order, new Actor("user-B")));
    }

    @Test
    void anotherUserCannotAccess() {
        assertThrows(SecurityException.class, () ->
            OrderAccessPolicy.requireOwner(order, new Actor("user-A")));
    }

    @Test
    void anonymousActorCannotAccess() {
        assertThrows(SecurityException.class, () ->
            OrderAccessPolicy.requireOwner(order, null));
    }
}
```

This is an **illustrative policy example**, not a security conclusion for a production app. The team must integrate the policy across **every data-read path**, verify principal mapping, test HTTP behavior, and test multi-tenant outcomes. Unit tests can pass while another controller forgets to call `requireOwner`. Therefore, development must add integration tests, inspect indirect access paths, and review source code against the threat model.

In a real project, align permission representations, HTTP statuses, and error handling with the API contract. An API may return `403` or intentionally return `404` to avoid disclosing resource existence; assurance criteria must specify expected behavior.

## 6. Pull requests and code review as evidence

The PR author is responsible for describing **why the change impacts security**, which requirements are affected, and which tests guard those requirements. Reviewers must trace data flows and real effects rather than just checking whether a `checkPermission` function appears.

A reusable PR template:

```markdown
## Security impact
- Risk/Requirement: RISK-ORD-01 / SEC-ORD-01
- Trust boundary change: Added owner check in order service
- Related control: CTRL-AC-02

## Verification evidence
- Unit: OrderAccessPolicyTest (owner / cross-owner / anonymous)
- Integration: GET /api/orders/{id} with two distinct identities
- Security checks: SAST, dependency, secret scan on PR commit
- Raw results: <CI-run-link>

## Risks and limitations
- Reviewed order-read APIs and related exports
- Remaining gaps: <specify or "no known issues">
- Findings to track: <ticket-id or "none">

## Review
- Reviewer: <reviewer>
- Decision: <approved / request-changes>
```

Saving **links to CI runs, commit hashes, config versions, test results, and review decisions** keeps evidence traceable during audits. Never replace verifiable results with plain text saying "tested"; never place unredacted secrets, credentials, or personal data in PRs, logs, or reports.

Reviews should cover **negative cases** such as wrong roles, cross-tenant resources, timeouts, dependency failures, expired tokens, tampered inputs, replay requests, and concurrency races. High-risk changes may require an independent reviewer or deep assessment per policy.

## 7. Integrating security assurance into CI/CD

The pipeline enables development to verify many security criteria **consistently on every change**. Yet a pipeline packed with checks is unhelpful if results are untriaged or disconnected from protected risks.

Check categories commonly considered:

| Check layer | Purpose | Artifacts to retain |
|---|---|---|
| **Static analysis / SAST** | Detect risky code patterns within tool capabilities | Rule/tool version, results, findings, triage decisions |
| **Dependency / SCA** | Identify packages and known vulnerabilities affecting builds | Lockfile/SBOM as appropriate, dependency list, scan reports |
| **Secret scanning** | Detect exposed secrets in code or artifacts | Scan results and revocation/rotation records if leaked |
| **Unit / integration security tests** | Test security policies and real feature execution paths | Test reports, environment version, secret-free logs |
| **DAST / API tests** | Probe running application behavior within suitable scope | Scan scope, results, limitations, and findings |
| **Build and artifact checks** | Control provenance, integrity, and release permissions | Artifact ID/hash, build metadata, verification results if applicable |
| **Deployment configuration checks** | Inspect policies, IAM, secrets, environment configs | Inspected config snapshot, timestamp, and results |

Development is responsible for **fixing application findings**, justifying false positives with evidence, and updating tests so defects do not recur. Security/AppSec typically supplies standards, rules, and review support; Platform operates pipeline infrastructure, accounts, and environments as assigned.

**Release-blocking policies** must reflect risk and defined approval authority. For example, an exploitable authorization bug on a primary flow likely blocks release, whereas an alert in an unused library path requires reachability analysis. Never turn every warning into a hard block, nor disable scanners just to turn the pipeline green.

Useful release gates include: authorized reviewer approval; critical security tests passing; no unaddressed or unexcepted above-threshold findings; traceable release artifact provenance; and reconciled production configuration within relevant scope.

## 8. Supplying evidence via the Claim – Argument – Evidence model

In security assurance, developers do not just implement controls—they supply evidence that **controls operate properly within the claimed scope**.

- **Claim:** a testable objective statement, e.g., "users cannot read orders belonging to other accounts."
- **Argument:** explains which request paths enforce authorization, where trust boundaries lie, and which assumptions must hold.
- **Evidence:** test reports, reviews, deployment configs, monitoring logs, pentest results, remediation records, and matching release builds.

```mermaid
flowchart LR
    R["Risk: BOLA / cross-user order read"] --> Q["SEC-ORD-01: Requirement"]
    Q --> C["CTRL-AC-02: Owner check"]
    C --> T1["Unit tests"]
    C --> T2["API integration tests"]
    C --> T3["Code review"]
    T1 --> E["Commit/release evidence"]
    T2 --> E
    T3 --> E
    E --> A["Assess claim and residual risk"]
```

Sample evidence record (values are illustrative placeholders, **not real assessment results**):

```yaml
claim_id: CLAIM-ORDER-AUTHZ-01
risk_id: RISK-ORD-01
requirement_id: SEC-ORD-01
control_id: CTRL-AC-02
system_scope: "order-service / GET /api/orders/{id}"
revision: "<git-commit-or-release-id>"
environment: "<integration-or-staging>"
assessment:
  method: "API integration tests + code review"
  criteria: "Cross-owner requests return no order data"
  result: "<PASS | FAIL | INCONCLUSIVE>"
  evidence_refs:
    - "<ci-run-url>"
    - "<code-review-url>"
assessed_at: "<ISO-8601-date-time>"
developer_owner: "<team-id>"
known_limitations:
  - "Order export flow not yet tested"
reassessment_triggers:
  - "Changes to authorization, principal, endpoints, or tenant mapping"
```

Development is accountable for **technical accuracy and evidence traceability**, while assessors evaluate whether evidence suffices to support conclusions. High-risk claims require appropriate independent verification; never rely solely on team self-assessment when policy requires higher assurance.

### What makes evidence valid?

Evaluate against six criteria:

1. **Relevant:** tests the exact claim rather than substituting an unrelated test for a broad conclusion.
2. **Scoped:** specifies APIs, code, configs, environments, and scenarios examined.
3. **Attributed:** tied to commit/build/release, timestamp, and executing person/tool.
4. **Reproducible:** re-runnable or reconcilable against raw source records.
5. **Current:** remains valid after code, dependency, or configuration changes.
6. **Protected:** avoids leaking secrets, tokens, or personal data in records.

For instance, `100% unit tests passed` **does not** prove every API enforces proper authorization. Conversely, a small set of threat-model-derived integration tests can support a specific claim far more strongly despite fewer total tests.

## 9. Vulnerability findings: accountability from intake to re-verification

When receiving findings from scanners, pentests, bug bounties, audits, or operations, development should execute **vulnerability management** with clear ownership.

| Step | Tasks to perform | Expected output |
|---|---|---|
| **Intake** | Record finding ID, source, asset, version, safe reproduction steps, and impact | No lost context or scope confusion |
| **Triage** | Verify finding; evaluate exploitability, impact, prerequisites, and exposure | Well-founded priority classification |
| **Assign owner** | Designate application fix team, infrastructure support, and timeline owner | Assigned owner and policy-aligned SLA |
| **Remediate** | Fix root cause, add defense-in-depth controls, limit impact if needed | Patch/PR with appropriate review and tests |
| **Re-test** | Re-run original scenario on fixed build, test regressions and bypass paths | Evidence the flaw is resolved |
| **Closure / Review** | Update records, evidence, root cause, and residual risk; watch for recurrence | Finding closed by criteria, not merely ticket status |

Note the distinctions:

- `FIXED`: team deployed a change, not necessarily verified yet.
- `VERIFIED`: verification evidence meets criteria on the appropriate release version.
- `ACCEPTED RISK`: authorized decision temporarily accepting risk with scope/conditions/expiration; **does not mean the control passed**.
- `FALSE POSITIVE`: no issue under examined method and evidence; document rationale instead of deleting alerts.

For critical vulnerabilities under active exploitation, development must coordinate with Incident Response/Operations to contain impact, roll back, disable features, or deploy interim mitigations per approved playbooks. Never wait for a routine release if risk demands urgent action.

### Exceptions and residual risk

When shipping with an open finding, development may **propose** an exception, but the record must include at minimum: finding/requirement, scope and impact, reason fix cannot ship now, compensating controls, expiration date, accountable owner, remediation plan, and authorized approver. An exception decision does not waive communication or tracking until remediated or reassessed.

For scanner false positives, development can document rationale and evidence of non-exploitability in current context and request proper review; never disable entire rules or apply permanent `ignore` annotations to hide results.

## 10. Release readiness: what must development hand over?

Before release, the question is not just "did the build pass?" but "is there sufficient evidence for this version's critical security objectives?"

A solid handover package includes:

- **Affected requirements/claims list:** detailing which changes alter security boundaries.
- **Traceable source and build:** commit/release, artifacts, and dependency versions.
- **Verification results:** unit, integration, security tests, scans, reviews, and deep assessments when needed.
- **Finding status:** verified fixes, open defects, approved exceptions, and review deadlines.
- **Configs requiring deployment coordination:** service permissions, secrets, feature flags, network policies, or data migrations.
- **Operational plan:** logs, metrics, alerts, rollback, on-call contacts, and response procedures for anomalous behavior.

Development is accountable for **clarifying technical basis, limits, and risks** to help authorized decision makers make release calls. Without sufficient evidence, the proper status is `INCONCLUSIVE` or `NOT VERIFIED`; never mark `PASS` simply to meet a deadline.

In continuous deployment, these steps can be automated per change policy: evidence attaches to pipelines, gates are enforced, and approvers intervene only upon threshold breaches or exception requests.

## 11. Post-release: accountability does not end at merge

Pre-release evidence can become stale if production configurations change, keys leak, new dependency CVEs emerge, or new API paths are added.

Development must collaborate with operations to:

1. **Understand production behavior:** authorization failures, denied requests, API anomalies, downstream errors, and data quality.
2. **Support proper monitoring:** logs with correlation IDs, audit events for critical actions, metrics free of sensitive data.
3. **Intake vulnerability signals:** alerts, dependency CVEs, customer reports, pentests, or incidents.
4. **Execute controlled changes:** hotfixes, dependency upgrades, control adjustments, schema or key changes.
5. **Reassess affected claims:** re-run tests, inspect trust boundaries, and attach evidence matching the deployed version.
6. **Participate in post-incident reviews:** analyze root causes and update docs, tests, and processes to reduce recurrence.

A simple code change can impact multiple claims. For example, changing how user IDs are parsed from tokens simultaneously affects authentication, authorization, auditing, tenant isolation, and session management. Development must identify **impact scope** rather than re-running only tests tied directly to modified lines.

## 12. Metrics for tracking accountability and assurance quality

Metrics help teams see improvement trends, yet are easily misused when counting tools or test volumes alone.

| Metric | Suggested calculation | What cannot be directly concluded |
|---|---|---|
| **Percentage of high-risk requirements with current evidence** | High-risk requirements with valid evidence / total in-scope high-risk requirements | Does not translate to a "% secure" score |
| **Finding time-to-remediate** | From intake/triage to verified remediation, grouped by risk tier | Short duration does not guarantee a sound fix |
| **Overdue open findings rate** | Findings past policy SLA / total open findings requiring treatment | Does not replace real impact evaluation |
| **Changes with appropriate security review** | In-scope changes reviewed / total in-scope changes | Reviews can be rubber-stamped without criteria |
| **Negative test coverage per claim** | Claims tested for denials, wrong tenants, bad input / claims needing them | Does not prove coverage of every attack technique |
| **Overdue exception rate** | Expired exceptions not yet reassessed / total active exceptions | Few exceptions do not guarantee low risk |

Example formula:

```text
Assurance evidence coverage (%) =
  High-risk requirements with accepted, current evidence
  ------------------------------------------------------ x 100
         Total in-scope high-risk requirements
```

This metric must accompany **evidence quality** criteria, finding impact, and untested scenarios. If a team boosts green test counts by deleting failing tests or excluding high-risk modules from scope, the metric looks better while assurance gets worse.

## 13. End-to-end scenario: from BOLA finding to security conclusion

Consider a sales system with an order-viewing API. During testing, a tester uses account A to access order B's ID and receives the data. This is **Broken Object Level Authorization (BOLA)**.

**Step 1 — Identification and ownership.** Development verifies the issue and inventories all endpoints in the service retrieving data by ID. AppSec helps scope data exposure; Product/Risk Owner determines customer impact and priority. The finding is logged with environment, version, and affected security requirement.

**Step 2 — Remediation design.** The team adds ownership checks for the authenticated principal on orders, and checks invoice-export and related history lookups. Architecture review identifies policy enforcement points, tenant resolution, and potential bypasses via batch jobs or internal APIs.

**Step 3 — Coding and testing.** The team adds policy unit tests, API tests for owner/non-owner/unauthenticated calls, tests for secondary endpoints, and checks that denied responses leak no data. Reviewers verify identity provenance, error handling, and recurrence risks.

**Step 4 — Assessment and handover.** CI produces commit-linked reports. The team supplies records proving control implementation and executed tests; assessors verify evidence scope. Release decisions rely on criteria and residual risk, not merely on PR merge status.

**Step 5 — Monitoring.** Post-release, the team confirms the right build deployed, monitors relevant authorization errors, handles any incidents, and reassesses when new endpoints are added. If an export path remains unpatched, the overarching claim "all order-read paths are protected" remains **unmet** until fixed or scope is transparently narrowed.

Example of a sound assurance conclusion:

> Within the scope of `GET /api/orders/{id}` for the evaluated release, tests covering same-owner, cross-owner, and unauthenticated cases passed; code and configuration inspections confirmed policy enforcement. Verification scope did not yet include report export functionality, so the conclusion does not extend to that feature.

This conclusion is valuable because it traces back to **risk, requirement, control, evidence, timestamp, and unproven gaps**.

## 14. Common mistakes and fixes

| Mistake | Consequence | Proper practice |
|---|---|---|
| "Security owns security; devs just code tickets" | Lack of ownership in design and remediation | Developers own feature security; Security provides standards and evaluations |
| Testing only the happy path | No evidence on access denials, malformed input, dependency errors | Test failure paths and abuse cases |
| Running scanners and calling it done | Scanners miss business logic and authorization flaws | Combine scanners with threat models, business tests, and reviews |
| Closing tickets immediately on fix merge | Unclear if fix works in target environment | Re-test, link commit/release, and attach deployment evidence |
| Using indefinite `ignore` / exceptions | Risks stay hidden across releases | Require rationale, owner, approval, expiration, and re-review |
| Losing evidence trails | Hard to prove adequacy during audits or investigations | Store original links mapped to risk/requirement/commit/build |
| Reviewing sensitive changes without qualified reviewers | Critical architectural assumptions go unchallenged | Define changes requiring AppSec/independent review |
| Assuming release ends responsibility | Evidence goes stale as configs, keys, or dependencies change | Monitor operations and define reassessment triggers |

## 15. Self-service checklist for development teams

Before completing a security-impacting change, the team can review:

- [ ] Assets, trust boundaries, risks, and security requirements are identified.
- [ ] Clear accountability is set for implementation, review, operations, and residual risk decisions.
- [ ] Requirements include verifiable criteria, including unauthorized user and invalid input behavior.
- [ ] Security controls sit where they genuinely protect **all in-scope processing paths**.
- [ ] Code review evaluates security context, assumptions, and potential bypasses.
- [ ] Appropriate tests/scans ran; results are triaged rather than suppressed to pass the pipeline.
- [ ] Evidence is linked to commit/build, environment, timestamp, criteria, and accountable owners.
- [ ] Findings and exceptions have owners, due dates, authorized decisions, and re-verification methods.
- [ ] The release includes a rollback plan, required logs/metrics, and incident coordination procedures.
- [ ] Changes that must trigger reassessment are documented.

**Key takeaway:** In security governance, the development team is not the sole decider of organizational risk appetite, yet is the primary force turning security requirements into **verifiable system behavior**. The team's accountability spans risk analysis, security control design, coding, testing, reviews, and evidence through finding remediation and operational reassessment. Effective security assurance requires **clear ownership**, **traceable evidence**, and **properly authorized risk approvals**.
