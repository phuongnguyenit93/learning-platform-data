# Core Terminology in Security Assurance

## 1. What Is Security Assurance?

**Security assurance** is the process of establishing, verifying, and maintaining **justified confidence** that a system meets its defined security objectives and requirements. An assurance conclusion must rest on traceable evidence: risk analysis, security control design, test results, configuration reviews, live operations, audits, and finding remediation.

For the **SECURITY_SECURITY_ASSURANCE** module, the focus is knowing what the system must protect, why it needs protection, which measures are used, how to prove those measures work, and how to sustain that conclusion across development and operations.

Do not equate security assurance with a single vulnerability scan or certificate. A conclusion such as "order API access control works properly" is trustworthy only when stating **scope, criteria, timing, assessment method, evidence, and limitations**. No finite test suite can prove a system is completely free of vulnerabilities.

After this lesson, learners will be able to:

- Distinguish asset, threat, weakness, vulnerability, attack, and risk.
- Distinguish objective, security requirement, policy, control, assessment criteria, and evidence.
- Properly understand the roles of assessment, security testing, audit, finding, and remediation.
- Assemble terms into a re-verifiable evidence chain for a Java/backend feature.

### Big Picture

```mermaid
flowchart TD
    A["Assets and security objectives"] --> B["Threats, vulnerabilities, risks"]
    B --> C["Security requirements and acceptance criteria"]
    C --> D["Security controls"]
    D --> E["Assessment and testing"]
    E --> F["Evidence"]
    F --> G{"Meets criteria?"}
    G -- "Yes" --> H["Assurance conclusion with scope and limits"]
    G -- "No" --> I["Finding and remediation"]
    I --> E
    H --> J["Monitor changes, risks, and reassess"]
    J --> B
```

This chain is not a one-off linear process. When source code, configurations, vendors, data, or the threat landscape change, an organization may need to reassess risks, controls, and confidence in older evidence.

## 2. Vocabulary for Assets, Threats, and Weaknesses

| Term | Practical Meaning | Example in a Learning Platform |
| --- | --- | --- |
| **Asset** | Something of value needing protection: data, systems, services, identities, secrets, processes, reputation. | Learner profiles, grades, login tokens, database. |
| **Security objective** | Desired protective outcome at business or system level. | Learners can view only their own grades. |
| **Confidentiality** | Only authorized people or systems can access information. | Other learners' grades are not exposed. |
| **Integrity** | Data and operations cannot be modified without authorization or unintentionally. | Grades change only through valid grading workflows. |
| **Availability** | Services and data remain accessible when needed per defined service levels. | Exam submission system stays operational during exams. |
| **Threat** | Cause or scenario with potential to cause harm. | User trying to read another's grades; lost secret key; misconfiguration. |
| **Threat actor** | Person, group, or entity capable of harmful action; operational errors or natural events also create threat situations without an intentional "actor." | Learner account attempting unauthorized data access. |
| **Vulnerability** | Weakness that can be exploited, violating a security objective in a specific context. | API looks up record by ID without checking owner. |
| **Weakness** | Flaw in design, implementation, or operations that may create a vulnerability; not every weakness is exploitable in every environment. | Missing service-layer convention for permission checks. |
| **Attack surface** | Total set of interaction points and features an actor can engage or abuse. | REST APIs, admin portal, upload endpoints, debug endpoints. |
| **Exposure** | State where an asset or weakness can be reached under defined conditions. | Admin endpoint exposed to the Internet. |
| **Exploit** | Technique or code leveraging a vulnerability to cause impact. | Changing an ID in the URL to read another account's data. |
| **Security event** | Notable security-related occurrence, not necessarily a violation. | Five failed login attempts in one minute. |
| **Security incident** | Event or series of events that has—or per incident-handling rules is assessed as likely to have—a security impact requiring response. | Confirming learner data was accessed without authorization. |

The three **CIA (Confidentiality, Integrity, Availability)** properties provide basic objective grouping, not the entirety of security. Depending on the system, there are also **authentication**, **authorization**, **accountability**, **authenticity**, and **privacy** (protecting personal data per purpose, legal basis, and processing limits).

**Distinguishing example:** An endpoint with a `studentId` parameter is an **attack surface**. Missing ownership checks is a **vulnerability**. A user sending someone else's `studentId` is an **attack action**. Potential grade leakage and resulting damages form a **risk scenario**. Once investigation confirms unauthorized access occurred, it is an **incident**; an attempt blocked by the system may simply be an **event**.

## 3. Risk Governance Vocabulary

**Risk** describes the likelihood of a threat scenario causing harm to an organization's assets or objectives. In practice it is evaluated by **likelihood** and **impact**, alongside business context, exposure, and existing controls.

| Term | How to Understand It |
| --- | --- |
| **Risk scenario** | Concrete description: actor/situation → weakness → affected asset → consequences. |
| **Likelihood** | Estimated probability of the scenario materializing in a given timeframe and conditions; typically depends on exposure, ease of exploitation, motivation, and controls. |
| **Impact** | Consequences to confidentiality, integrity, availability, finances, legal standing, reputation, or operations. |
| **Inherent risk** | Risk level considered before factoring in the effectiveness of relevant risk-reducing controls. Exact calculation follows organizational methodology. |
| **Residual risk** | Risk remaining after applying and assessing treatment measures; rarely defaults to zero. |
| **Risk appetite** | Level and types of risk an organization willingly accepts to achieve objectives. |
| **Risk tolerance** | Specific acceptable variance/bounds for a given risk type, activity, or metric. |
| **Risk owner** | Individual/role with authority and accountability to manage and decide risk treatment per organizational mechanisms. |
| **Risk treatment** | Decision to mitigate, avoid, share/transfer part of impact, or accept risk. |
| **Risk acceptance** | Authorized, documented decision accepting residual risk within defined scope and timeframe. |
| **Risk register** | Repository tracking scenarios, scores, owners, controls, treatment plans, deadlines, and status. |

Example of a team using a **1–5** scale for likelihood and impact and multiplying them:

| Point in Time | Likelihood | Impact | Illustrative Score | Explanation |
| --- | ---: | ---: | ---: | --- |
| Before implementing API permission checks | 4 | 5 | 20 | Easy to probe others' IDs; sensitive data. |
| After fix, with negative tests and monitoring | 2 | 4 | 8 | Harder to exploit; risk remains from new bugs or misconfigurations. |

This is **strictly an internal illustrative method**, not a universal formula or threshold. Scores 20 and 8 cannot automatically be interpreted as "Critical" or "Low" without knowing the organization's matrix, score definitions, and acceptance thresholds. **Risk acceptance** must be decided by the right authorized party; testing teams cannot unilaterally declare acceptance on behalf of the risk owner.

### Common Confusions

- **Threat ≠ vulnerability:** a threat is something that can cause harm; a vulnerability is a flaw that can be leveraged. Both combine in a scenario.
- **Vulnerability severity ≠ business risk:** technical vulnerability severity (e.g., CVSS score) aids prioritization, yet does not fully capture specific assets, exposure, controls, and business impact.
- **Risk acceptance ≠ remediation:** signing a risk acceptance does not make a vulnerability vanish; it records a governance decision with scope, timeframe, and accountability.
- **No detected incidents ≠ no risk:** low observability can allow incidents to go unnoticed.

## 4. From Objectives to Requirements and Security Controls

In security assurance, a **control** can be technical, human, procedural, or a combination. A control's name alone does not prove it actually works.

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Security objective** | What protective outcome is desired? | Learners cannot view others' profiles. |
| **Security policy** | Which principles does the organization mandate? | All access to learner data must follow least privilege. |
| **Standard/baseline** | What concrete rules and mandatory minimums apply? | Services must enforce server-side authorization checks for all profile-reading APIs. |
| **Security requirement** | Which verifiable condition must the system satisfy? | Account B requesting profile A must receive a denial response without leaking A's contents. |
| **Control objective** | What must the control prevent, detect, or handle? | Prevent users from reading records they do not own. |
| **Security control** | Which measure achieves the objective? | Service-layer permission checks combined with `owner_id` predicates in queries. |
| **Procedure** | Who performs operating/assessment steps and how? | Accountable engineer runs the authorization test suite after every release. |
| **Acceptance criteria** | What outcome counts as a pass? | Cross-owner test cases return `403` or `404` per design; no sensitive data returned. |

**Authentication** answers "who are you?". **Authorization** answers "what may you do with this resource?". An account with a valid login session must not automatically view every resource. **Least privilege** grants only permissions needed for a task; **separation of duties** prevents one person from single-handedly executing and approving sensitive actions.

By function, controls are commonly grouped into:

| Control Group | Role | Examples |
| --- | --- | --- |
| **Preventive** | Stop harmful behavior before it succeeds. | Per-record authorization checks, multi-factor authentication, network access limits. |
| **Detective** | Identify behaviors, deviations, or incidents. | Detecting anomalous data queries, alerting on unauthorized config changes. |
| **Corrective** | Recover or remediate after deviations. | Revoking leaked tokens, restoring configs and data from trusted sources. |
| **Compensating** | Alternative measures when planned controls are not yet feasible, evaluated for equivalent/suitable risk reduction. | Temporarily isolating admin features on a private network, limiting users, and heightening monitoring. |

Categories **can overlap**: one control can both detect and support response. **Defense in depth** layers relatively independent controls so failure of one layer does not automatically strip all protection.

**Control design** addresses whether a control is built to mitigate the right risk. **Control implementation** addresses whether it is configured and applied properly. **Operating effectiveness** addresses whether it genuinely works consistently over the evaluated timeframe and scope. These three conclusions require different evidence.

## 5. From Assurance Claims to Evidence

An **assurance claim** is a concrete statement to prove, e.g., "In release `2026.11`, learner order-reading APIs enforce server-side ownership checks." A claim must pair with **evidence** and **reasoning** showing why evidence supports the conclusion.

| Term | Meaning | Check Question |
| --- | --- | --- |
| **Assessment** | Collecting and analyzing evidence against defined criteria and methods to conclude fulfillment levels. | Which requirements were assessed and by what method? |
| **Verification** | Confirming a product/control meets stated requirements and specifications. | Did we build what was specified? |
| **Validation** | Confirming outcomes satisfy real-world usage needs and security objectives. | Do those requirements protect the right things? |
| **Test case** | Input conditions, actions, and expected outcomes to verify a behavior. | Are unauthorized scenarios tested? |
| **Test result** | Observed output during execution, with pass/fail status and reference data. | On which build, when, and what happened? |
| **Evidence** | Verifiable records, artifacts, or observations matching the conclusion. | Can provenance, scope, and integrity be verified? |
| **Traceability** | Links connecting asset/risk → requirement → control → assessment → evidence → finding. | Can you trace from a risk to its tests and fixes? |
| **Audit trail** | Sequence of records enabling reconstruction of who did what, when, and on which object. | Are actor IDs, timestamps, and events captured? |
| **Scope** | Systems, components, environments, timeframe, roles, and versions included in assessment. | Does the conclusion cover production? |
| **Assessment criteria** | Reference rules or standards defined prior to concluding. | Is "pass" clearly defined? |
| **Assurance level/confidence** | Confidence in a claim, depending on relevance, depth, independence, freshness, and evidence limits; no single universal scale is assumed. | What could invalidate the conclusion? |

### What Characterizes Good Evidence?

A standalone "**PASS**" record is weak. A persuasive evidence bundle must demonstrate:

1. **Right target:** tied to requirement ID, control ID, service version, environment, and live configuration.
2. **Right method:** clearly explains verification approach, inputs, expected results, and observed results, including negative tests.
3. **Provenance and timing:** commit/build, tool, executor or CI workflow, timestamp, and scope.
4. **Re-verifiability:** retains test reports, sanitized logs, configurations, review minutes, or artifact references.
5. **Stated limits:** staging tests do not automatically prove production configuration matches; audit samples do not represent all transactions if sampling is flawed.

**Evidence freshness** matters: test results from an old commit no longer suffice for a new commit if edits could impact the control. **Evidence integrity** demands preventing unauthorized edits or substitution of artifacts, managing access, and maintaining audit trails. Never place tokens, passwords, or real user data into reports merely to "boost evidence."

### How Security Assurance Differs From Compliance and Audits

- **Security** describes the actual state/level of protection against threats; **security assurance** describes the basis for trusting conclusions about that protection level.
- **Compliance** is the degree of meeting specified laws, regulations, policies, or standards. Passing a checklist can serve as evidence, yet does not prove all risks are treated.
- **Security assessment** can be executed by engineering, independent parties, or evaluation units to inspect controls.
- **Audit** is a structured examination based on criteria and evidence, typically carrying objectivity/independence requirements depending on audit type. Audits can examine processes, governance, and control operation—not solely technical vulnerabilities.
- **Certification/attestation** carries meaning only under the stated standard, issuing body, scope, and validity period; it does not replace verifying domain-specific risks.

## 6. Common Verification Activities

| Activity | What Evidence Does It Provide? | Typical Limitations |
| --- | --- | --- |
| **Threat modeling** | Data flow diagrams, trust boundaries, threat scenarios, and design decisions. | Depends on model completeness and assumptions. |
| **Security design review** | Evaluates architecture, data paths, authorization, secret storage, defensive mechanisms. | Does not prove actual implementation matches design. |
| **Secure code review** | Identifies logic, authorization, input handling, or unsafe API usage bugs. | Limited by code scope and review quality. |
| **SAST – Static Application Security Testing** | Detects weakness patterns by analyzing code or artifacts without executing business flows. | Has false positives and misses business logic. |
| **DAST – Dynamic Application Security Testing** | Probes running app behavior via interfaces/endpoints to find certain bugs. | Depends on environment, access rights, functional coverage. |
| **SCA – Software Composition Analysis** | Identifies libraries/dependencies and matches known issues; sometimes aids license policy. | Does not mean all dependency flaws are exploitable or discovered. |
| **SBOM – Software Bill of Materials** | Inventory of software components and versions for dependency tracing and impact assessment. | Is only an inventory; by itself does not prove security. |
| **Configuration assessment** | Compares live configs against baselines: TLS, IAM, secrets, network, logs, hardening. | A baseline-compliant config can still hold design risks. |
| **Vulnerability assessment** | Finds, checks, and classifies vulnerabilities within assigned scope. | Primarily describes found issues; does not always prove exploit paths. |
| **Penetration test** | Controlled exploitation to test impact and whether chaining weaknesses causes breaches. | Bounded by scope, point in time, and duration; cannot prove absence of all bugs. |
| **Control assessment/audit** | Compares control design, implementation, and effectiveness against requirements via interviews, observation, records, sampling, re-execution. | Conclusion quality depends on criteria, scope, samples, and evidence. |

Methods **complement each other**: SAST cannot fully verify object-level authorization; penetration tests do not replace months of operational evidence; process audits do not replace technical testing. In continuous development, many checks run in CI/CD, paired with manual review for business logic and independent evaluation when needed.

**False positive** occurs when a tool reports an issue that inspection fails to confirm under assessment criteria. **False negative** occurs when a flaw exists yet the checking method fails to detect it. These rates and coverage scope must be weighed when using scan outputs as evidence.

## 7. Findings, Remediation, and Residual Risk

A **finding** is a justified conclusion regarding a deviation, weakness, or improvement opportunity recorded during an assessment. A good finding describes **observed condition, violated criteria, evidence, impact, and required action**.

| Term | Meaning in Remediation Loop |
| --- | --- |
| **Observation** | Recorded note; may become a finding once criteria, evidence, and evaluation warrant it. |
| **Nonconformity** | Failure to meet an applicable requirement/criterion, commonly used in management system audits. |
| **Severity** | Seriousness determined via tool scale or policy; must specify which scale. |
| **Exploitability** | Feasibility of leveraging a vulnerability under examined conditions. |
| **Prioritization** | Deciding remediation order based on real risk, exposure, assets, dependencies, and SLAs. |
| **Remediation** | Eliminating or fixing root causes, such as adding service-layer permission checks. |
| **Mitigation** | Reducing likelihood or impact, potentially temporarily while root causes await fixes. |
| **Exception** | Conditional approval for not yet meeting a requirement, typically with owner, rationale, compensating control, and expiration date. |
| **Retest** | Verifying a finding is resolved against original criteria and current context. |
| **Regression test** | Ensuring fixes do not break previously correct security behaviors. |
| **Closure** | Transitioning status once sufficient procedural evidence exists; "code fixed" alone is insufficient to auto-close. |

Typical lifecycle: **log → verify → assess risk → assign owner & due date → fix/mitigate/request exception → retest → approve closure or track residual risk**. If a flaw remains open under accepted risk, explicitly label it **authorized risk acceptance**, never "remediated."

In practice, a **POA&M (Plan of Action and Milestones)** or remediation tracker manages actions, owners, target dates, evidence, and status.

## 8. End-to-End Example: Controlling Learner Order-Read Access

Suppose a Java/Spring Boot backend serves the API:

```http
GET /api/orders/{orderId}
Authorization: Bearer <access-token>
```

If the service calls only `findById(orderId)` after authentication, learner B can probe A's order IDs. This is **Broken Object Level Authorization (BOLA)**, often called **IDOR** in the context of direct object references lacking authorization checks.

### From Risk to Claim

| Link | Example Content |
| --- | --- |
| **Asset** | Orders containing learner info and payment details. |
| **Threat scenario** | A logged-in learner guesses or obtains another's order ID and calls the API. |
| **Vulnerability** | Querying orders by ID without binding to owner or valid permission. |
| **Risk** | Transaction data exposure; primary CIA impact is confidentiality. |
| **Security requirement: REQ-ORD-01** | Learners view only their own orders; unauthorized accounts receive no other orders' contents. |
| **Control: CTRL-ORD-01** | Authenticate caller and check permissions server-side, binding queries to the owner from the authenticated identity. |
| **Assessment: TEST-ORD-01** | Run automated tests for owner, non-owner, and unauthenticated cases. |
| **Assurance claim** | On the tested version and environment, the API complies with `REQ-ORD-01` for defined scenarios. |

Example service-layer query implementation, assuming `requesterId` comes from the **server-side authenticated principal**, never arbitrarily from a query parameter:

```java
public OrderDto getOrder(UUID orderId, UUID requesterId) {
    Order order = orderRepository
        .findByIdAndCustomerId(orderId, requesterId)
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND));

    return orderMapper.toDto(order);
}
```

Using `findByIdAndCustomerId` implements the ownership-check control directly in the data query. Ensure other APIs capable of reading, exporting, or updating orders enforce corresponding permission policies; fixing a single endpoint does not protect the entire system. Support staff, admins, or valid order sharing need separate criteria if business workflows allow them.

### Minimal Testing and Evidence

| Test Case | Preconditions and Action | Expected Result |
| --- | --- | --- |
| `TC-01` | A logs in, requests A's order. | `200` and exact data for order A. |
| `TC-02` | B logs in, requests A's order ID. | `403` or `404` per design; strictly zero private data of A. |
| `TC-03` | No credentials, requests order A. | `401` per app authentication protocol; no data leaked. |
| `TC-04` | A sends a nonexistent ID. | `404`; no internal details leaked. |
| `TC-05` | User with valid special role, if supported. | Permitted strictly per specified and tested permission rules. |

Save traceable artifacts, for instance:

```yaml
evidenceId: EVD-ORD-2026-011
requirementId: REQ-ORD-01
controlId: CTRL-ORD-01
assessmentId: TEST-ORD-01
service: order-service
environment: staging
sourceCommit: "<commit-sha>"
buildId: "<ci-build-id>"
executedAt: "<ISO-8601-timestamp>"
testReport: "<artifact-reference>"
result: PASS
limitations:
  - "Configuration parity with production not yet verified."
  - "Covers only roles and access paths in the test suite."
```

Here, **test report** is one piece of evidence, **result = PASS** is the evaluation outcome against criteria, and **assurance claim** is the scoped conclusion built on that evidence. If `TC-02` returns `200` with A's order, log a **finding**, assess impact, fix the control, and **retest**. Even when retests pass after fixing, keep monitoring changes and residual risk.

### Actionable Finding Template

> **FIND-ORD-07:** Build X of `order-service` lets user B read user A's order via `GET /api/orders/{orderId}`. Violated criterion: `REQ-ORD-01`. Evidence: sanitized response from `TC-02`, referencing report Y. Impact: transaction info disclosure. Owner: Order Service team. Action: enforce backend ownership check, add negative tests, and retest on the fixed build. Status: OPEN.

This template helps the fixer grasp the cause and gives assessors clear **finding closure** criteria.

## 9. Continuous Security Assurance Across Development and Operations

**Continuous security assurance** means maintaining and updating evidence as the application evolves, rather than assessing once before launch. On a Java platform with CI/CD, activities can be structured at checkpoints:

| Stage | Assurance Activities | Appropriate Evidence |
| --- | --- | --- |
| Design | Identify assets, threat modeling, risk assessment, security criteria. | Data flow diagrams, risk register, approved requirements. |
| Development | Code review and unit/integration security tests; SAST, SCA where appropriate. | Pull request reviews, test reports, dependency inventories. |
| Pre-release | DAST, authorization testing, config review, resolving critical findings. | Build-scoped reports, authorized exception approvals. |
| Operations | Monitor events/incidents, config drift, permission changes, new CVEs, periodic controls. | Alerts, audit logs, change histories, reassessment results. |
| Post-remediation | Retest, regression testing, and updating residual risk. | Fixed-build test reports, finding links, and closure decisions. |

Common metrics:

- **KPI (Key Performance Indicator):** percentage of critical controls tested on schedule, overdue finding rate, median remediation time, coverage of requirements with linked tests.
- **KRI (Key Risk Indicator):** count of critical vulnerabilities exposed on the Internet, overdue exceptions, unreviewed privileged access, known vulnerable components still remaining.
- **Control coverage:** share of critical requirements/risks with controls and matching verification methods; denominators must be clearly defined.
- **Evidence freshness:** share of evidence still valid for target versions and assessment windows.

For instance, "95% tests PASS" is an inadequate indicator if the failing 5% all belong to critical access controls. Metrics must combine **materiality, coverage, trends, and limitations**, never turning into pure quantity targets.

## 10. Quick Distinction Table and Self-Check

| Commonly Confused Pair | Short Distinction |
| --- | --- |
| **Objective vs requirement** | Objective is the desired protective outcome; requirement is a specific testable condition. |
| **Requirement vs control** | Requirement states *what must be achieved*; control states *what is used to achieve it*. |
| **Control vs evidence** | Control enforces protection; evidence shows the control is implemented/operated per criteria. |
| **Testing vs audit** | Testing executes specific scenarios; audit evaluates against criteria sets, potentially using tests and records/processes. |
| **Compliance vs assurance** | Compliance checks applicable requirements; assurance builds evidence-backed confidence in security claims. |
| **Finding vs incident** | Finding is an assessment discovery; incident is an event or situation requiring incident response handling. |
| **Fix vs verified closure** | Fixing is the implementer's action; verified closure requires retest evidence and procedural approval. |

**Self-check:**

1. A SAST report returns "0 bugs." Can we assert the backend has no record-level authorization bugs? **No.** You must test business permission scenarios, review design/code, and check SAST scope.
2. A build passes testing; later, production security filters change. Is prior evidence still sufficient? **Not necessarily.** Change impact must be assessed and affected controls re-verified.
3. The system owner says "we accept this vulnerability." Can it be marked "fixed"? **No.** Proper authorized risk acceptance, expiration, scope, conditions, and tracking status are required.
4. A control is described in documentation, yet tests show other users still read data. Does the control "pass"? **No.** Design/paperwork never replaces implementation-effectiveness evidence.

### Applying This When Writing Assurance Docs or Reports

For every security claim, answer all seven questions: **(1)** what asset/objective; **(2)** which risk; **(3)** which requirement and criteria; **(4)** which control; **(5)** evaluated by what method; **(6)** evidence from which version/environment; **(7)** if not met, who remediates, when is retesting, and how is residual risk governed.

That is the foundation for moving from "the system was security-tested" to a **traceable, clearly bounded, and re-verifiable** security assurance conclusion.

### Reference Frameworks for Further Study

- **NIST CSF:** governance language for cybersecurity outcomes, organizing governance and risk-reduction capabilities.
- **NIST SP 800-30 / SP 800-37:** guidance on risk assessment and lifecycle risk management.
- **NIST SP 800-53 / SP 800-53A:** control catalog and control assessment methodologies within applicable scope.
- **ISO/IEC 27001 and ISO/IEC 27002:** information security management system requirements and guidance on controls.
- **OWASP ASVS and OWASP Web Security Testing Guide:** verification requirements and testing methods for web application security.

These frameworks provide reference phrasing and practices; specific versions, scope, evidence, and acceptance thresholds are determined by each organization according to its context.
