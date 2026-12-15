# Defining Controls: Designing the Control Portfolio for a Security Assurance Program

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **security control** is, why **defining controls** is a foundational design step of a **security assurance** program, and distinguish it from installing tools or running audits.
2. Derive purposeful controls from **security objectives, assets, threat scenarios, risk assessments, and applicable obligations**, avoiding blind checklist copying.
3. Distinguish **preventive, detective, and corrective/recovery** controls; **technical, administrative, and physical** controls; and **key, supporting, inherited, shared, and alternative/compensating** controls.
4. Build a **control register** with ID, objective, requirement sources, risks, population/applicability, owner, pass criteria, operation, evidence, check cadence, and status.
5. Evaluate adequacy and completeness of control design: **coverage**, bypass resistance, dependencies, execution order, data sources, **fail-safe/fail-closed**, independence, and feasibility.
6. Design traceability across **risk → requirement → control → asset/identity/data flow → test → evidence → finding → remediation**.
7. Establish **assurance criteria and test plans** to distinguish a control that is **documented**, **implemented**, and **operating effectively** over the inspected period.
8. Apply control definition to production SaaS services covering IAM, API authorization, data protection, cloud/Kubernetes, logging, detection, and disaster recovery.
9. Prioritize controls by risk, design coverage metrics, and manage control changes, exceptions, and residual risk in a continuous assurance program.

> **Context:** This lesson belongs to the **Assurance Program Design** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is building **evidence-based** evaluation that systems meet security objectives, from risk and requirements through security controls to testing, audits, and remediation. Control IDs, policies, thresholds, systems, and sample data below are **hypothetical training examples**, not universal mandates of any specific framework or organization.

## 1. What Does Defining Controls Actually Involve?

A **security control** is a technical, procedural, organizational, or physical measure designed to **modify security risk**: preventing, deterring, detecting, limiting impact, responding to, or supporting recovery when unwanted events occur.

**Defining controls** in assurance program design involves several decisions:

- **What needs protection?** Which systems, data, business capabilities, users, and environments are in scope?
- **What must be achieved?** Confidentiality, integrity, availability, privacy, accountability, recoverability, and which specific obligations?
- **Where does risk originate?** Which threat actors, trust boundaries, failure modes, and attack paths apply?
- **Which control addresses the risk?** Which step of the scenario does it act on, and by what mechanism?
- **Where, for whom, and when does it apply?** What are the population and applicability conditions?
- **Who designs, operates, verifies, and owns the risk?** Are responsibilities sufficiently clear?
- **How do we know the control works?** What are the test criteria, evidence, and failure/unknown conditions?
- **What happens when the control fails?** What drift detection, finding, exception, remediation, retest, and risk decision follow?

The output is **not merely a list of control names**. It is a set of **control definitions that are deployable, testable, and traceable to security objectives**.

### 1.1. First Example: "Enable MFA"

A program writes:

> Control C-01: Enable MFA.

This sentence is insufficient for assurance design. Unanswered questions:

1. Does MFA apply to **human users**, privileged identities, contractors, or service principals?
2. On **which login paths** is MFA mandatory: IdP, VPN, PAM, cloud console, local admin, break-glass?
3. Are there MFA bypass paths via APIs, legacy authentication, or federated trust?
4. Is the measurement unit **identity**, **interactive sign-in**, **session**, or **resource access**?
5. What is the PASS condition: policy enabled, effective policy enforced, or negative login tests actually blocked?
6. If the IdP loses connectivity, does the system fail-open or fail-closed?
7. Who detects if the MFA policy gets disabled after a release, and how fast?
8. What exceptions have authority, expiry, and compensating controls?

A more testable control version:

> Privileged interactive sign-ins into production across the defined set of identities and access paths must enforce MFA under active policy IAM-P-03. Inapplicable paths or exceptions are documented and approved separately; coverage is verified via effective privilege inventory, identity policy assignment, sign-in history, and negative tests on critical paths.

This definition establishes **population, criteria, evidence, and accountable owners**.

### 1.2. A Control Is Not Synonymous with a Product

| Product / Tool | Actual Control Objective | What Must Be Checked |
|---|---|---|
| SIEM | Identify and route critical security events to responders. | Source completeness, detection tests, event-to-case, on-call. |
| EDR | Constrain, detect, or respond to dangerous host activity. | Agent coverage, effective policy, health, behavior tests. |
| IAM platform | Govern identity, authentication, and authorization per policy. | Effective permissions, MFA, access lifecycle, bypass paths. |
| Backup software | Maintain usable recovery points for recovery objectives. | Integrity, decryption, restore, RPO/RTO, dependencies. |
| WAF | Block/mitigate a defined set of HTTP attack techniques. | Route coverage, rules, authorized negative tests, bypass, false positives. |
| Kubernetes admission | Block non-compliant workload configs at create/update. | Policy scope, RBAC bypass, existing resources, runtime drift. |

**Buying or installing a tool is an implementation activity**; it neither defines the right control objective nor proves control effectiveness.

## 2. Distinguishing Objectives, Requirements, Controls, and Evidence

Assurance programs frequently fail when everything is generically called a "control," leaving unclear what must be measured.

| Concept | Question | Example |
|---|---|---|
| **Business/security objective** | What critical property must hold? | Prevent users from reading order data of another tenant. |
| **Risk/threat scenario** | What could cause the objective to fail? | IDOR/BOLA via Order API exposing customer information. |
| **Security requirement** | What evaluable condition must be satisfied? | Every order-read request must enforce server-side object-level authorization. |
| **Control definition** | Which mechanism/process implements the requirement? | API authorization middleware with deny-by-default and tenant-aware policy. |
| **Control implementation** | Where is the control applied and in what state? | Middleware on routes X/Y/Z, config version 7. |
| **Assurance criterion** | Under what condition is pass/fail concluded? | Principal A cannot read tenant B objects across in-scope endpoints. |
| **Test/assessment** | How is the condition checked? | Authorized cross-tenant negative tests and code/config review. |
| **Evidence** | What was observed, and from which source? | Test IDs, redacted request/response, audit, backend integrity. |
| **Finding** | What deviates or remains unproven? | Export route lacks object-level check. |
| **Remediation/retest** | How is compliance restored and re-verified? | Fix route, test both direct API and batch export, reviewer signoff. |

**A control is the measure intended to satisfy a requirement; evidence is the data showing that measure actually meets the tested criterion.** One objective often needs multiple controls; one control can mitigate multiple risk scenarios.

## 3. Starting from Scope and Assets Requiring Protection

You cannot define the right control without knowing **which subjects it must apply to**.

### 3.1. Establishing Assurance Scope

A scope may include:

- Business capabilities and **critical services**.
- Applications, APIs, workloads, databases, queues, SaaS integrations.
- Production, staging, disaster recovery, development; when does each environment fall under requirements?
- Cloud accounts/subscriptions, Kubernetes clusters, regions, VPCs.
- Human identities, privileged sessions, service accounts, machine/workload identities.
- Data classes, storage, backups, data exports, retention, and data flows.
- Third-party services, trust boundaries, and customer responsibilities.
- Release versions and observation periods requiring proof.

**Never rely solely on a control tool's own list** as the authoritative population. For example, EDR sees only endpoints with an agent installed, not hosts missing the agent.

### 3.2. Minimum Three Types of Inventory

| Inventory | Required Contents | Sources to Reconcile |
|---|---|---|
| **Assets/services** | Asset ID, owner, criticality, environment, account/region, dependencies. | CMDB + cloud APIs + cluster/service discovery. |
| **Identities/privileges** | Human/service principal IDs, effective permissions, roles, trust paths, lifecycle. | IAM/IdP + application permissions + audit history. |
| **Data flows/obligations** | Data category, source, destination, purpose, region, storage/processor, and retention. | Data catalog + architecture + vendor inventory + configuration. |

These inventories need not be perfect. Establish **owners, reconciliation cadence, and unknown statuses** rather than quietly dropping unclear items.

### 3.3. Marking System Boundaries

Example Order Platform:

~~~mermaid
flowchart LR
    U["Customer / admin"] --> IDP["Identity provider"]
    U --> GW["API gateway"]
    IDP --> GW
    GW --> API["Order API / Kubernetes"]
    API --> DB["Order database"]
    API --> BUS["Event queue"]
    BUS --> SAAS["Analytics vendor"]
    API --> LOG["Audit & detection pipeline"]
    DB --> BAK["Backup / recovery"]
    CI["CI/CD + IaC"] --> API
    CI --> GW
~~~

Noteworthy boundaries:

- Internet → API gateway.
- IdP → application authorization.
- Workload → database and secret manager.
- Organization → analytics vendor.
- CI/CD → production control plane.
- Production → recovery site.
- Audit sources → centralized monitoring.

Controls must be selected to **protect each objective and risk path across boundaries**, not merely individual components in isolation.

## 4. Identifying Requirement Sources Before Selecting Controls

A program must know **why a control exists** and which source holds authority to change requirements.

### 4.1. Common Sources

| Source | Content | How Used |
|---|---|---|
| **Risk assessment / threat model** | Scenarios, attack paths, likelihood, impact, mitigations. | Shapes controls to actual risk. |
| **Security objectives** | Confidentiality, integrity, availability, privacy, resilience. | Defines control success conditions. |
| **Law/regulation** | Mandatory obligations in applicable jurisdictions/scopes. | Legal/compliance confirms applicability, version, and compliance path. |
| **Customer/third-party contracts** | Security commitments, audits, notification, data processing, SLAs. | Mapped to requirements with owners and deadlines. |
| **Internal policy/standards** | Control baselines, secure configuration, access reviews, retention. | Defines mandatory controls and permissible exceptions. |
| **Control frameworks** | Suggested control catalogs/objectives, organizing methods. | Used as taxonomy and gap review; never copied without scoping. |
| **Architecture/release design** | Access paths, dependencies, state, and failure modes. | Designs system-compatible controls. |
| **Findings/incidents** | Control failures, bypasses, actual exposure, lessons learned. | Adds or revises controls and tests. |

Frameworks such as **ISO/IEC 27001/27002, NIST SP 800-53, and CIS Controls** may be referenced depending on the organization's purpose and adopted version. **Never assume naming a control after a framework satisfies certification or applicable laws.** Obligation interpretation and applicability confirmation must be performed by authorized roles.

### 4.2. Building a Traceable Requirement Register

A well-formed requirement includes:

- Requirement ID, source, and effective version.
- Subject and applicability conditions.
- Expected behavior/control objective.
- Scope, environment, business service, and period.
- Valid exception cases.
- Related risk scenario/attack path.
- Owner, reviewer, and inspection method.
- Applicability status and next review date.

Example:

> REQ-AUTH-01 — All routes reading tenant order data classified Confidential in production must validate both user permission and ownership server-side before returning data; this applies to APIs, batch exports, and delegated flows from service accounts within the documented scope.

This serves as an input for defining **authorization controls**; it is not yet evidence that the routes implement it properly.

### 4.3. Handling Overlapping Requirements

A single control such as logging may simultaneously serve:

- Investigating security incidents.
- Detecting admin privilege grants.
- Retrieving audit evidence.
- Meeting contractual obligations.
- Maintaining cross-team accountability.

There is no need to build five identical logging systems. **One shared implementation** can support multiple requirements, provided **each requirement retains proper mapping, acceptance criteria, and evidence**.

Conversely, a requirement to "protect privileged access" may demand **MFA + least privilege + approvals + audit/detection**. Any single control alone is insufficient if the requirement demands multiple simultaneous conditions.

## 5. Classifying Controls by Their Role in Risk Treatment

Classification helps spot gaps, yet **labels never substitute for mechanism analysis**.

### 5.1. By Timing of Action

| Type | Purpose | Examples | Limitations |
|---|---|---|---|
| **Preventive** | Prevent or reduce likelihood of an action occurring. | Server-side authorization, network deny, MFA, admission enforcement. | Can be bypassed, mis-scoped, or miss paths. |
| **Detective** | Detect events/control failures and emit signals. | Audit logging, SIEM detection, integrity alerts, source-health. | Does not stop loss alone; needs response and reliable telemetry. |
| **Corrective** | Fix consequences or erroneous state. | Remediation workflows, credential revocation, reconfiguration. | May be slow; requires post-action verification. |
| **Recovery/resilience** | Restore functions/data after an incident. | Immutable backups, restores, failover, DR runbooks. | Successful backups do not prove restore works. |
| **Deterrent/directive** | Establish incentives, behavior norms, usage boundaries. | Policies, training, acceptable-use notices. | Cannot replace enforcement on paths needing technical controls. |
| **Compensating/alternative** | Reduce the same risk when standard control is infeasible. | PAM proxy MFA when legacy app lacks native MFA. | Must prove equivalent objective and right scope. |

A single control can span multiple functions. For example, EDR combines prevention, detection, and response; claims and tests must be split by **individual function** where needed.

### 5.2. By Implementation Mode

- **Technical:** IAM policies, encryption, network controls, logging, endpoint protection.
- **Administrative/organizational:** approvals, reviews, risk governance, training, supplier oversight.
- **Physical/environmental:** facility access, secure hardware disposal, power/cooling redundancy.
- **Human-in-the-loop:** privileged change reviews, manual incident triage, exception decisions.

Do not assume technical controls are always stronger than administrative ones. They depend on each other: technical enforcement needs accurate policies; manual reviews need complete data sources.

### 5.3. Key Controls and Supporting Controls

A **key control** plays a particularly critical role in mitigating a risk scenario or meeting a requirement under the organization's approved classification method.

**Supporting controls** help the key control operate reliably.

Example:

- Key control: server-side authorization blocking cross-tenant order access.
- Supporting controls: authoritative identity data, role mapping, code review, audit trail, automated regression tests, CI/CD enforcement.

If the identity service issues incorrect tenant claims, the key control can fail even if middleware code never changed. Thus a program must not test only the main control while ignoring **critical dependencies**.

### 5.4. Common Controls, Inherited Controls, and Shared Responsibility

Some controls are provided centrally:

- Enterprise IdP/MFA.
- Centralized logging/SIEM.
- Cloud organization guardrails.
- Enterprise KMS and backup vaults.
- Managed service provider controls.

Application teams can **inherit** partial assurance from common controls, yet must still determine:

1. Which resources does the central control **cover**?
2. What must the application team configure to use it properly?
3. Does central evidence match the required scope, version, and period?
4. What are the customer-side controls and exclusions?
5. When a common control fails, who detects and notifies consumers?

**Having a central control does not automatically protect every application.** For example, the enterprise IdP enforces MFA while a legacy endpoint still permits direct local admin login.

## 6. Ten-Step Control Definition Process from Risk to Verifiability

A practical ten-step process repeatable after releases or risk changes:

1. **Select security objective and business scope.**
2. **Lock down relevant assets, identities, data flows, and trust boundaries.**
3. **Analyze threat scenarios, attack paths, and failure modes.**
4. **Determine applicable requirements and obligations**, including source/version.
5. **Assess existing controls**, implementation status, and control gaps.
6. **Select or design controls** tied to each critical risk step.
7. **Define control objective, mechanism, owner, population, and acceptance criteria.**
8. **Design tests/evidence and monitoring**, including negative tests and unobservable conditions.
9. **Assign criticality/priority and risk treatment**, and plan rollout.
10. **Review, approve, version, and maintain** on changes, incidents, or findings.

~~~mermaid
flowchart TD
    OBJ["Security objective & business scope"] --> INV["Assets / identities / data flows"]
    INV --> TH["Threat scenarios / risk analysis"]
    TH --> REQ["Requirements & obligations"]
    REQ --> MAP["Existing control mapping & gap review"]
    MAP --> DESIGN["Control selection / design"]
    DESIGN --> OWN["Owner + applicability + criteria"]
    OWN --> TEST["Tests + telemetry + evidence contract"]
    TEST --> DEC{"Design assurance review"}
    DEC -->|Adequate| REG["Versioned control register"]
    DEC -->|Coverage gap| DESIGN
    REG --> IMPL["Implement / operate / monitor"]
    IMPL --> FIND["Assess / findings / exceptions / retest"]
    FIND --> TH
~~~

The process does not require rewriting all controls from scratch each time. It establishes a **control lifecycle** so prior decisions remain meaningful as scope and threat models evolve.

## 7. Fully Defining a Control: The Control Definition Contract

A strong control should be specific enough for someone else to answer:

> What must happen, where, for whom, when, who is accountable, and what evidence proves the control passes?

### 7.1. Minimum Fields

| Attribute | Design Question | Example |
|---|---|---|
| **Control ID / version** | Does the control have a stable ID and change history? | CTRL-IAM-007 v2.1. |
| **Control name** | Does the name describe the behavior to assure? | Privileged authentication enforcement. |
| **Control objective** | Which risk/objective does it reduce? | Reduce compromise risk of admin credentials. |
| **Requirement sources** | Based on which policies/obligations? | IAM-P-03 v4, RISK-IAM-12. |
| **Mechanism / activity** | How does it prevent/detect/respond? | Enforce MFA via IdP/PAM; deny direct legacy path. |
| **Applicability** | Which asset/identity classes require it? | Human privileged interactive access to production. |
| **Population source** | Where is the denominator sourced? | IAM effective privilege inventory reconciled with IdP. |
| **Owner / operator** | Who is accountable for execution and maintenance? | Identity platform team. |
| **Risk owner** | Who owns residual risk if the control fails? | Business service risk owner. |
| **Dependencies** | What does the control rely on? | IdP availability, MFA policy, accurate roles, audit. |
| **Frequency / trigger** | When does it run/get verified? | Every sign-in, privilege grant, scheduled review. |
| **Criterion** | Clear condition for PASS/FAIL? | Unauthorized privileged sign-ins cannot complete. |
| **Test method** | How to examine, interview, test? | Effective assignment, negative test, log history. |
| **Evidence contract** | Source, timestamp, scope, and freshness? | Policy history, sign-in audit, canary ID, source health. |
| **Exception / fallback** | How handled when unsupported? | Time-bound exception with authority and compensating controls. |
| **Monitoring / failure** | Who knows when the control stops working? | IdP policy drift alert, health, IAM grant reconciliation. |
| **Assessment status** | Passing/failing/insufficient evidence in which scope? | VERIFIED, PARTIAL, FAIL, INCONCLUSIVE. |
| **Review trigger** | When must it be re-evaluated? | New cloud account, IdP change, new admin path, incident. |

### 7.2. YAML Sample for a Control Register

~~~yaml
control:
  id: CTRL-IAM-007
  version: "2.1"
  name: "Privileged interactive authentication enforcement"
  family: "identity-and-access"
  type: ["preventive", "detective-supporting"]
  objective: >
    Reduce unauthorized privileged interactive access
    in the defined production population.
  sources:
    requirements:
      - "REQ-IAM-003 v4"
    risks:
      - "RISK-PRIV-012"
    threat_scenarios:
      - "ST-CREDENTIAL-ABUSE"
  applicability:
    scope: "production"
    unit_type: "human-privileged-identity-path"
    population_source: "effective-iam-and-IdP-inventory-v3"
    exclusions: "only approved and documented non-applicability"
  mechanism:
    enforcement: "IdP/PAM MFA and no unmanaged direct admin login"
    monitoring: "privileged sign-in and policy-drift alerts"
  owner:
    control_owner: "identity-platform"
    risk_owner: "business-service-risk-owner"
    assurance_reviewer: "security-assurance"
  dependencies:
    - "IdP policy integrity and availability"
    - "accurate effective privilege inventory"
    - "sign-in audit source health"
  test_contract:
    - id: "IAM-T01"
      method: "examine"
      objective: "Reconcile privileged population and policy assignments"
    - id: "IAM-T02"
      method: "test"
      objective: "Unauthorized path cannot complete privileged login"
    - id: "IAM-T03"
      method: "test"
      objective: "Policy drift and bypass attempts produce audit/alerts"
  evidence:
    required_sources:
      - "IAM effective privilege data"
      - "IdP policy and version history"
      - "sign-in audit and test results"
      - "source-health and exception register"
    freshness_rule: "defined-by-assurance-policy"
  assessment:
    period: "2026-11"
    status: "NOT_ASSESSED"
    known_limitations: []
  lifecycle:
    triggers:
      - "privilege grant or new account"
      - "IdP/PAM policy change"
      - "application admin path change"
      - "control failure or incident"
~~~

This is a **training schema**, not a standard format of any framework. Real dates/periods and criteria must be confirmed before use. Never store passwords, tokens, or sensitive data in the control register.

### 7.3. Quality Criteria for a "Defined" Control

- **Specific:** clear behavior and subject.
- **Risk-relevant:** addresses the actual scenario, not just a good-sounding name.
- **Applicable:** clear population and conditions.
- **Implementable:** has an implementation mechanism and operator.
- **Testable:** has a method to prove or refute it.
- **Observable:** detectable when the control breaks or loses evidence.
- **Owned:** clear accountability and decision authority.
- **Maintainable:** versioning, change triggers, monitoring.
- **Bounded:** discloses assumptions and limitations.
- **Consistent:** does not conflict with obligations, other designs, or control dependencies.

An overly vague control should be **clarified or split into subcontrols** rather than stuffing extra lines into the "description" field.

## 8. Control Design Completeness: Leaving No Risk Path Uncovered

Selecting controls by checklist can leave an **uncontrolled attack path** despite a high total control count.

### 8.1. Translating Attack Paths into Conditions

Example risk: **unauthorized access to customer data** via Order API:

1. Attacker compromises an account or steals a token.
2. API accepts a token with inappropriate scope.
3. Order-access route fails to check ownership.
4. Service principal reads the database directly due to overly broad privileges.
5. Data export sends information to an out-of-purpose SaaS.
6. Logging/detection fails to observe the behavior.
7. Slow privilege revocation prolongs the impact.

Control set to examine:

- Identity verification and authentication.
- Effective authorization and tenant isolation.
- Least privilege for service principals/databases.
- Data minimization, egress, and third-party integration controls.
- Audit logging, detection, alert routing.
- Credential revocation, incident response, containment.
- Regression tests and drift checks.

**MFA does not automatically stop BOLA**, and encryption at rest does not stop a user with API access from reading beyond their scope.

### 8.2. Coverage Matrix

| Attack Step / Failure Mode | Prevention | Detection | Response / Recovery | Evidence / Limitation |
|---|---|---|---|---|
| Credential abuse. | MFA, session hardening, conditional access. | Risk sign-in signals, privileged sign-in review. | Revoke tokens, isolate principal. | Effective policy + negative tests; service principals differ from humans. |
| JWT audience bypass. | Strict signature/issuer/audience checks. | Auth anomaly/audit. | Disable route, rotate keys when needed. | Invalid-token tests at gateway and endpoints. |
| Cross-tenant read. | Object-level server-side authorization. | Cross-tenant test/detection use case. | Block, investigate access. | Positive/negative tests; route inventory completeness. |
| DB privilege escalation. | Least privilege, isolated service identities. | DB/IAM audit, privilege-change alert. | Revoke/rotate, incident triage. | Effective grants; check inherited roles. |
| Excess data export. | Schema allowlist, egress restrictions. | Data-flow audit, unusual export signals. | Stop integration, assess exposed data. | Synthetic payload, DLP if applicable. |
| Telemetry blind spot. | Source onboarding and protected logging config. | Health canary, dropped event alerts. | Fix collector, assess historical gap. | Source register + event-to-case tests. |

The table alone does not prove complete coverage. A subclaim is needed showing **the threat model and population are adequate** for the assurance decision being made.

### 8.3. Defining Key Controls by Necessary Conditions

If the objective is "every unauthorized access attempt is denied," the authorization control is a **mandatory** condition. Even if logging works well, it does not replace prevention when requirements mandate blocking.

Conversely, a detection objective requires **source logging + parser + rule + case routing**. Having a rule alone does not prove end-to-end detection capability.

**Define AND/OR relationships among controls per objective**, rather than summing control counts and claiming success just because many names exist.

## 9. Control Mechanism Quality: From Design to Live Operations

### 9.1. Security Engineering Questions

- **Bypass resistance:** are there entry paths that bypass the control?
- **Fail behavior:** when IdP, KMS, database, network, or policy engine fails, does it fail-open or fail-closed? What are the business consequences?
- **Scope fidelity:** do selectors, roles, routes, resources, and tenants cover the exact population?
- **Trust boundary:** is enforcement at the server/authorization layer or only in the UI?
- **Least privilege:** what permissions does the control require, and does it create a new privileged blast radius?
- **Independent verification:** is there another source confirming effective state and behavior?
- **Alert reliability:** when the control breaks, who receives the signal and within what timeframe?
- **Recovery:** are there fallbacks, rollbacks, restores, and incident coordination?
- **Performance/availability:** could the control cause outages, latency, queue backlogs, or cascading failures?
- **Change resistance:** do IaC/GitOps/admission and drift monitoring catch out-of-band edits?

Control evaluation must consider **operability**, not just passing a single test case.

### 9.2. Control Dependencies and Common-Mode Failure

Some controls appear independent by design yet share underlying dependencies:

- IAM access policy and audit rely on the same IdP.
- Detection and source-health alerts both depend on the same SIEM ingestion path.
- Production backups and the DR site share a KMS key/region.
- Firewall enforcement and monitoring are both provisioned by a single admin role.
- Runtime policy and CI/CD admission rely on the same registry metadata without integrity validation.

If one dependency failure can disable **both the control and the mechanism proving the control**, that is a **common-mode failure** worth recording as a risk scenario.

### 9.3. Conditional Principle of Defense in Depth

Multiple control layers are useful when they introduce **distinct risk-reduction mechanisms or reduce shared dependencies**. Examples:

- Authorization at the API.
- Least privilege at the data store.
- Egress/data minimization.
- Audit/detection and response.

However, three dashboards reading the same broken index **do not create three independent assurance layers**. Identify **common dependencies and failure modes**.

## 10. Ownership: Design Owner, Operator, Risk Owner, Assessor

An unowned control easily turns into a paper checkbox.

| Role | Responsibility in Control Lifecycle | Limits |
|---|---|---|
| **Control design owner** | Defines mechanism, criteria, risk mapping, and assumptions. | Cannot unilaterally declare effectiveness without testing. |
| **Control operator** | Deploys, operates, monitors, handles drift and evidence sources. | Cannot drop a criterion because implementation is hard. |
| **Asset/service owner** | Defines population, dependencies, change plans, and business impact. | Cannot waive external obligations. |
| **Risk owner** | Decides how to treat residual risk within authority. | Risk acceptance does not turn control FAIL into PASS. |
| **Security assurance assessor** | Reviews criteria, examines evidence, judges coverage/effectiveness. | Cannot extrapolate a snapshot to a whole period without history. |
| **Compliance/legal specialist** | Determines applicability of external obligations when needed. | Does not replace technical testing of mechanisms. |
| **Independent auditor/reviewer** | Challenges adequacy of scope, arguments, and evidence. | Does not approve risks outside assigned role. |

In small organizations one person may wear multiple hats, yet **separation of duties** or risk-appropriate peer/independent review is required, especially for privileged controls and critical evidence.

### 10.1. RACI Must Be Specific Enough

Example CTRL-LOG-002:

- **Accountable:** service risk owner or program-designated role.
- **Responsible:** platform logging team.
- **Consulted:** SOC/detection, cloud/IAM, compliance when obligations apply.
- **Informed:** application owners, audit/GRC, and on-call.
- **Assessor:** security assurance or designated reviewer.

RACI must specify **who fixes failures and who verifies the fix succeeded**, not just who gets emailed during an audit.

## 11. Defining Applicability and Population per Control

A control is meaningful only when you know **where** it must apply.

### 11.1. Subject Type – Control Matrix

| Subject | Controls Typically Examined | Common Mistakes |
|---|---|---|
| Human privileged login. | MFA, access approvals, session audit, lifecycle. | Checking MFA at IdP while missing local/direct login. |
| Non-interactive workload identity. | Short-lived identity, least privilege, token/secret lifecycle, audit. | Forcing human MFA flows and then marking all identity security N/A. |
| API processing Confidential data. | Authn/authz, input validation, encryption, data minimization, audit. | Having TLS only and treating data access as secure. |
| Cloud control plane. | Organization guardrails, privileged access, config audit, detection. | Checking only one account/region. |
| Kubernetes workloads. | Admission, RBAC, network segmentation, image provenance, runtime. | Admission PASS while existing pods/drift go unchecked. |
| Databases and backups. | Encryption/key permissions, access, integrity, restore, retention. | Counting backup job SUCCESS as DR PASS. |
| Third-party data flows. | Vendor scope, data transfer terms, token scopes, monitoring/offboarding. | Using vendor certificates in place of customer-side tests. |

### 11.2. Applicability Statuses

- **APPLICABLE:** control is required for the subject per active sources.
- **NOT_APPLICABLE:** evidence proving non-applicability has been reviewed/approved per policy.
- **UNKNOWN_APPLICABILITY:** missing inventory, data classification, or obligations; requires review.
- **ALTERNATIVE_CONTROL_PATH:** requirement applies, with an approved equivalent approach requiring proof.
- **EXCEPTION:** requirement applies yet is unmet; a separate risk/time-bound decision exists.

**Lack of technical support does not turn an applicable requirement into N/A.** Unknown statuses must not be removed from the denominator simply for lack of data.

### 11.3. Unit of Evaluation

Depending on the control:

- Asset.
- Identity.
- Identity–access path.
- Asset–control pair.
- Data flow/trust boundary.
- Security requirement.
- Threat scenario.
- Source event stream.
- Business service/recovery scenario.
- Time interval.

A program must define the right **unit of analysis**, otherwise confusing figures emerge such as "100 controls deployed" without knowing which systems those 100 controls cover.

## 12. Control Register and Traceability Graph

### 12.1. Relationships to Store

~~~mermaid
flowchart LR
    O["Security objective"] --> R["Risk / threat scenario"]
    R --> REQ["Requirement / policy / obligation"]
    REQ --> C["Control definition"]
    C --> APP["Applicable units / assets"]
    C --> OWN["Control owner & dependencies"]
    APP --> TEST["Assessment/test"]
    TEST --> EV["Evidence & provenance"]
    EV --> VERDICT["Assessment verdict"]
    VERDICT --> FIND["Finding / exception"]
    FIND --> REM["Remediation & retest"]
    REM --> TEST
~~~

One control can satisfy multiple requirements; multiple controls can address one requirement. Therefore **traceability is a many-to-many graph**, not forced into a single column.

### 12.2. Tabular Control Register

| ID | Control Objective | Applicable Population | Owner | Criterion | Evidence |
|---|---|---|---|---|---|
| CTRL-IAM-01 | Restrict privileged access. | Human privileged access paths in production. | Identity team. | Out-of-policy logins denied; all exceptions authorized. | IAM effective grants, MFA tests, sign-in audit. |
| CTRL-API-02 | Prevent cross-tenant access. | Order API routes and batch exports handling tenant objects. | API team. | Unauthorized principals cannot read/modify cross-tenant objects. | Test matrix, runtime audit, data-state checks. |
| CTRL-DATA-03 | Limit data sent to vendor. | Purchase event flows to analytics. | Data/integration owner. | Only allowlisted fields and destinations. | Schema tests, egress config, vendor scope. |
| CTRL-LOG-04 | Observe critical security events. | Critical log sources per inventory. | Logging + SOC. | Raw events reach parser/rule/case within defined window. | Canaries, health history, rule tests. |
| CTRL-DR-05 | Recover critical services. | Order service dependencies and recovery site. | DR owner. | Restore scenario meets RTO/RPO/integrity criteria. | DR exercise, recovery timeline, and data validation. |

This table is only the **control design register**. Effectiveness status must come from assessments/evidence—**never pre-filled as PASS**.

### 12.3. Checking Completeness

A control register should be verified for:

1. Every high-priority risk scenario has a control mapping or documented treatment.
2. Every mandatory requirement has an owner, applicability, and sufficient controls.
3. Every key control has a criterion and evidence method.
4. Critical control dependencies have owners and tests.
5. Are any controls unlinked to clear risks/requirements? Check to avoid purposeless controls.
6. Are any requirements mapped solely to detective controls when prevention is mandatory?
7. Are any Critical assets missing owners or classifications?
8. Do any controls have broken evidence sources preventing assessment?
9. Are there conflicts between controls, such as logging retention vs. data minimization?
10. Are there claims of "all assets" when inventory completeness is unproven?

**Completeness is not counting rows.** It evaluates coverage of **the right risks, right conditions, and right population**.

## 13. Defining Assurance Criteria Before Implementation

A control is defined more precisely when designers try writing **how a claim could be refuted**.

### 13.1. From Vague Statements to Testable Criteria

| Vague Statement | More Specific Criterion | Appropriate Evidence |
|---|---|---|
| "API is protected." | Every Confidential route in inventory enforces object-level authorization; unauthorized cross-tenant tests are denied. | Route inventory, identity claims, negative tests, backend outcome. |
| "Logging is enabled." | Critical sources generate/deliver required event types to processor with right schema; source loss triggers health alert. | Raw/normalized events, canary, source health, parser version. |
| "Backups exist." | In-scope recovery points can restore, achieving consistency and scenario objectives. | Restore exercise, RPO/RTO, KMS/network dependencies. |
| "Data is encrypted." | Designated data is protected in required states using keys, identities, and configs matching policy. | Key policy, storage/service configs, effective access tests. |
| "Vendor assessed." | Integration risks and vendor report scope are reviewed on service/data-flow changes; customer controls are tested. | Contract register, vendor report scope, integration tests. |
| "Privileged access controlled." | Effective grants in period reconcile with approvals; direct bypass paths evaluated; exceptions active. | IAM audit, approvals, negative tests, exception records. |

Make terms like **"all," "sufficient," "timely," "minimum," and "authorized"** concrete using sources, units, scopes, and explicit conditions.

### 13.2. Three-Way Test Design

A strong control needs testing beyond happy paths:

1. **Positive behavior:** legitimate actions succeed as permitted.
2. **Negative behavior:** prohibited actions are denied/detected.
3. **Failure behavior:** when a dependency/control breaks, the system behaves per policy with alerts/fallbacks.

Example for an authentication control:

- Token with valid issuer/audience/expiry and approved role → pass.
- Token with wrong issuer/audience/expiry or missing privilege → deny, zero side effects.
- Connection to IdP/JWKS fails → behavior per approved policy (typically avoiding fail-open for sensitive actions), with telemetry and runbooks.

There is no universal **fail-closed rule** for every function: balance safety, availability, and recoverability. Yet if a control allows bypass when a dependency fails, that is a risk assumption that must be evaluated, never hidden.

## 14. Evidence Contract for Controls

An **evidence contract** specifies precisely which data is used to conclude a control meets its criterion.

### 14.1. Attributes to Specify

| Attribute | Question |
|---|---|
| **Claim/criterion ID** | What does the evidence prove and what does it not prove? |
| **Source/provenance** | Which source, query/tool/version, collected by whom? |
| **Population** | Does the source cover all applicable units or a sample? |
| **Time window** | Point-in-time or operating effectiveness over a period? |
| **Quality** | Completeness, integrity, timestamp accuracy, errors, duplicates? |
| **Behavior** | Which positive, negative, boundary, failure tests were run? |
| **Independence** | Can another source or reviewer verify it? |
| **Retention/access** | Retained long enough, properly authorized, no secret/PII leakage? |
| **Reproducibility** | Can someone else re-check expected vs. actual? |
| **Limitation** | Which subjects, scenarios, or periods remain untested? |

### 14.2. Separating Three Levels of Effectiveness

- **Design effectiveness:** control is sound for the in-scope risk/requirement.
- **Implementation effectiveness:** control is deployed to applicable subjects and configured correctly.
- **Operating effectiveness:** control executes properly under evaluated conditions and timeframes.

For example, a well-written **PAM approval policy** proves design; effective assignments verify implementation; raw privilege-change events joined to approvals and tests over the period support operating effectiveness.

### 14.3. Examine–Interview–Test Framework

A useful set of methods:

- **Examine:** inspect policies, architectures, configs, populations, logs, and evidence metadata.
- **Interview:** ask control operators, risk owners, and on-call how exceptions, failures, and changes are handled.
- **Test:** execute authorized positive/negative/failure checks and verify outcomes.

Not all three methods are required for every criterion. Choose methods **strong enough for the claim**, especially for automated controls mitigating technical threats: merely interviewing "is the rule turned on?" is rarely enough.

### 14.4. Evidence Quality Cannot Be Inferred from File Count

- Five screenshots of the same dashboard do not equal five independent sources.
- A valid hash does not prove the log population is complete.
- An independent vendor report is trustworthy for its **tested scope**, not automatically for new features.
- Passing tests in staging do not prove production runtime.
- An audit-day snapshot does not prove the control operated all quarter.
- Seeing zero alerts does not prove zero attacks if source health is broken.

## 15. Control Statuses and Verdict Semantics

The program should disclose both **control lifecycle** and **assessment verdict**.

### 15.1. Lifecycle Status

- **PROPOSED:** newly identified, not yet fully designed/approved.
- **DESIGNED:** objective, mechanism, owner, scope, and criteria agreed.
- **IMPLEMENTING:** being deployed; may not yet cover full population.
- **OPERATING:** control running under owner, still requiring effectiveness evaluation.
- **DEPRECATED/REPLACED:** replacement and migration plan exist.
- **RETIRED:** no longer applicable under proven decision.

### 15.2. Assessment Verdict

| Verdict | Meaning | Eligible for "Verified Coverage" Numerator? |
|---|---|---|
| **SUPPORTED / VERIFIED** | Criterion has sufficient evidence for right scope/period, no unresolved material blockers. | Yes, per measurement contract. |
| **PARTIALLY_SUPPORTED** | Only part of scope/conditions verified. | No if metric requires full verification. |
| **FAILED / CONTRADICTED** | Evidence shows criterion is not met. | No. |
| **INCONCLUSIVE** | Insufficient evidence, sources, or population to conclude. | No. |
| **NOT_ASSESSED** | Control applicable yet not yet evaluated. | No. |
| **NOT_APPLICABLE** | Substantiated that requirement does not apply. | Excluded from applicable denominator when valid. |

**ACTIVE_APPROVED_EXCEPTION** should be a separate governance attribute for a **conditionally accepted** gap, not a proven-passing control status.

### 15.3. Example of Avoiding Status Merging

A Kubernetes admission policy is deployed across all new namespaces; however, some legacy workloads retain pre-existing privileged settings unaddressed.

- Control deployment may pass for **new creation/admission paths**.
- The security objective "no out-of-scope privileged workloads" fails for the **runtime population**.
- Without a complete inventory, operating coverage may be **INCONCLUSIVE**.

Report distinct claims instead of a single cell saying "Kubernetes security = green."

## 16. Prioritization: Not Every Control Can Be Tested at the Same Depth

Defining controls is also deciding where to **invest assurance** on significant risks.

### 16.1. Prioritization Factors

- Criticality and data sensitivity.
- Threat scenarios, exploitability, business consequences.
- Direct/indirect exposure, special privileges.
- Mandatory obligations and difficulty of fixing breaches.
- Rate of change/releases and drift risk.
- Shared dependencies or single points of failure.
- Failure detectability and response time.
- Control blast radius / coverage scope.
- Current evidence quality and unknown status.
- History of incidents, findings, and overdue remediation.

A program may assign **Critical/High/Medium/Low** under policy. **No universal scoring fits every system**; document methodology and authority.

### 16.2. Key Controls Typically Requiring Deeper Assurance

Example for a critical API processing PII:

| Control | Hypothetical Priority | Rationale | Verification |
|---|---|---|---|
| Server-side object authorization. | Critical. | Prevents BOLA/cross-tenant data exposure. | Negative tests across route/role/tenant matrix. |
| IAM least privilege. | High. | Limits blast radius of service principals. | Effective grants, out-of-scope deny tests. |
| Audit source + detection. | High. | Observes misuse and incidents. | Source health, event-to-alert/case. |
| Encryption at rest/key protection. | High. | Protects data and key misuse. | Effective policies, decrypt/deny tests. |
| Restore/recovery. | High. | Preserves availability/integrity post-incident. | End-to-end restore exercise. |
| Security awareness for ops team. | Supporting per scenario. | Reduces social/procedural error. | Training evidence + behavior/process review. |

If law/contract mandates a specific control, **internal priority levels do not authorize skipping it**.

### 16.3. Do Not Substitute Cost/Coverage for Risk Analysis

A cheap, easy-to-deploy control across thousands of endpoints may boost coverage percentage fast, yet one failing Critical control on a payment gateway may matter far more.

Report **critical uncovered items** and risk consequences separately; never let total passing controls offset a failed mandatory condition.

## 17. Risk Treatment, Alternative Controls, and Exceptions

Risk can be treated in multiple ways: reduce risk with controls, avoid the activity, transfer/share part through appropriate mechanisms, or accept residual risk within authority.

### 17.1. When Standard Controls Are Infeasible

For instance, a legacy server does not support EDR. Questions to ask:

1. Does the requirement truly apply to this server?
2. Which threat scenario is EDR meant to reduce?
3. Are alternatives available such as network isolation, allowlisting, host auditing, runtime monitoring, or OS upgrades?
4. Do alternative controls achieve the **same objective** and adequate coverage?
5. Have effective configuration and tests proven their effect?
6. What are the residual risk, assumptions, monitoring, and deadline?
7. Does the risk owner hold authority to sign the exception?
8. Are there external obligations that cannot be waived by internal approval?

A **proposed compensating control is not yet verified.** It requires separate criteria and evidence.

### 17.2. Example Alternative Control Paths

| Standard Control | Gap | Alternative Mechanism | Required Tests | Limitations |
|---|---|---|---|---|
| MFA on legacy portal. | App lacks MFA support. | Access proxy/SSO/PAM with MFA, blocking direct access. | Positive/negative login and bypass tests. | Local admin routes or break-glass still require verification. |
| EDR on legacy OS. | Agent incompatible. | Isolation, allowlisting, host audit, and SOC detection. | Effective network deny, canary/detection health. | Lacks some host-level prevention. |
| Cloud-native log source. | One API audit unavailable. | Alternative event source + correlation and coverage. | Compare event types, source health, detection tests. | May not meet detailed audit requirements. |

Never automatically count an alternative path as PASS while **material risk remains unresolved**. If a control is legally or contractually mandatory, review with proper authority and source references.

### 17.3. Governance Invariants

- Control criteria are never altered just to make reports green.
- Exceptions carry scope, owner, risk assessment, expiry, and conditions.
- Renewals require fresh reassessment and approval per policy.
- Control failure remains recorded even when residual risk is accepted.
- Fixes require retesting before closing findings.
- Third-party reports never waive customer-side configuration checks.

## 18. Case Study: Defining Controls for an Order-Processing SaaS Platform

### 18.1. Context

An enterprise operates **Order Platform** in the cloud, including:

- Web/mobile clients and API gateway.
- Order API across two production Kubernetes clusters.
- Database holding Confidential order/customer data.
- Worker jobs sending purchase events to an analytics SaaS.
- Enterprise IdP and service/workload identities.
- Centralized security logging/SIEM, backup vault, and recovery site.
- CI/CD capable of deploying code, config, and IAM changes.

Hypothetical security objectives:

1. **O1 — Confidentiality:** users cannot read another tenant's data.
2. **O2 — Integrity:** transactions cannot be altered without authorization or lost/duplicated outside contract.
3. **O3 — Accountability:** critical privileged changes are auditable/detectable and investigable.
4. **O4 — Availability/recovery:** Critical services can recover within business-approved RTO/RPO.
5. **O5 — Controlled third-party sharing:** only approved data is sent to the analytics vendor.

### 18.2. Identifying Risk Scenarios

| ID | Scenario | Asset / Impact | Security Objective |
|---|---|---|---|
| R-01 | User A accesses tenant B's order via API. | Customer data leak, contractual/privacy exposure. | O1 |
| R-02 | Service principal abused to read entire DB. | Mass data access, increased blast radius. | O1, O3 |
| R-03 | Privileged IAM grant outside approval. | Takeover, config changes, audit disablement. | O3 |
| R-04 | Log parser drops actor/target after release. | Blind detection, hard to investigate. | O3 |
| R-05 | Retry/batch writes duplicate purchase orders. | Data integrity, financial/business impact. | O2 |
| R-06 | Region outage or ransomware impacts primary. | Service downtime, data loss, unsafe restore. | O4 |
| R-07 | Analytics event contains unnecessary PII fields. | Third-party sharing beyond purpose. | O5 |

### 18.3. Selecting Corresponding Controls

| Control ID | Objective / Measure | Risks | Population / Applicability | Core Evidence |
|---|---|---|---|---|
| **C-AUTH-01** | Server-side object authorization, deny by default. | R-01 | All order routes/operations per inventory. | Negative tenant/role tests and backend audit. |
| **C-IAM-02** | Least privilege, workload identity, credential lifecycle. | R-02, R-03 | Service/human privileged paths. | Effective IAM, denied grants, change audit. |
| **C-APPROVE-03** | Privilege changes have in-policy approval. | R-03 | Privileged change events in production. | Raw events joined to approvals and exception status. |
| **C-LOG-04** | Critical admin/API audit events generated and collected. | R-03, R-04 | Source register across accounts/clusters. | Source health, raw/normalized mapping. |
| **C-DET-05** | Priority threat detections create alerts/cases. | R-03, R-04 | Use cases and sources per threat model. | Positive/negative tests and event-to-case. |
| **C-DATA-06** | Event payload allowlist and egress enforcement. | R-07 | Analytics integrations/data flows. | Synthetic schema, network, audit, and vendor scope. |
| **C-INTEGRITY-07** | Idempotency, transactional invariants, reconciliation. | R-05 | Order write/worker pipelines. | Duplicate/retry tests, reconciliation. |
| **C-DR-08** | Protected recovery points and end-to-end restore. | R-06 | Critical service, DB, dependencies. | Restore exercise, consistency, RTO/RPO. |
| **C-CHANGE-09** | Approved changes, artifact integrity, runtime drift. | R-02–R-07 | CI/CD, IaC, production controls. | Diff/review, digest, effective-state tests. |
| **C-INCIDENT-10** | Triage, containment, communication, and recovery. | R-01–R-07 | Applicable incidents, response teams. | Runbook exercise, case timeline, actions. |

**Do not conclude R-01 is reduced to an acceptable level simply because C-AUTH-01 appears in the table.** Verify route scope, policy semantics, tests, and residual risk.

### 18.4. Choosing Implementation Order

Suppose C-AUTH-01 is missing on the export endpoint, C-LOG-04 has a source gap in cluster B, and C-DR-08 has backups without restore tests. A possible priority sequence:

1. Investigate and block **cross-tenant export** if an actual unauthorized access path exists.
2. Fix the **critical logging gap** and assess the impact of the visibility outage.
3. Verify actual backup/recovery, especially for Critical services and changing keys.
4. Complete CI tests/gates so the gap cannot recur.
5. Update the control register, owners, findings, residual risk, and evidence.

Order must reflect **risk severity, exposure, exploitation, business impact, and obligations**, not merely low cost or easy-to-close tickets.

## 19. Detailed Case Study: From Requirement to Negative Test

Take requirement R-AUTH:

> Users may read/modify only orders belonging to their authorized tenant in production.

### 19.1. Identifying All Interaction Paths

- GET /orders/{id}.
- GET /orders?filter=...
- POST/PUT/PATCH for order attributes.
- Batch export/download.
- Async workers/internal APIs.
- Support/admin overrides and delegated access.
- Caches, search indexes, and read replicas.
- Webhooks or SaaS integrations if data flows onward.

Testing only the web UI risks missing direct API or worker routes.

### 19.2. Decomposing the Control Objective

**G0:** no unauthorized read/write on tenant order data within defined scope.

- G1: Inventory of data access paths is complete per architecture/threat model.
- G2: Each path enforces server-side authorization matching actor/resource.
- G3: Service principals/DB permissions create no uncontrolled bypass paths.
- G4: Admin overrides and exceptions are approved, audited, and bounded.
- G5: Tests, monitoring, and release gates catch regressions.

~~~mermaid
flowchart TD
    TOP["G0: Tenant order data access is controlled"]
    S["Strategy: paths + enforcement + bypass + monitoring"]
    G1["G1: All material access paths inventoried"]
    G2["G2: Object-level authorization enforced"]
    G3["G3: Service/DB bypass paths constrained"]
    G4["G4: Exceptional admin access governed"]
    G5["G5: Tests/monitoring detect regression"]
    E1["API/data-flow inventory & threat review"]
    E2["Positive/negative auth tests"]
    E3["Effective service grants & deny tests"]
    E4["Approval + admin audit"]
    E5["CI/runtime tests + source-health"]
    TOP --> S
    S --> G1
    S --> G2
    S --> G3
    S --> G4
    S --> G5
    G1 --> E1
    G2 --> E2
    G3 --> E3
    G4 --> E4
    G5 --> E5
~~~

### 19.3. Test Matrix

| Test ID | Scenario | Expected Behavior | Evidence |
|---|---|---|---|
| AUTH-T01 | Tenant A user reads allowed order A. | Success, right object, appropriate audit. | Redacted response, identity, record ID. |
| AUTH-T02 | User A reads order B belonging to tenant B. | Deny, no data leak, no side effects. | 403/appropriate denial, backend state, audit. |
| AUTH-T03 | User A uses filter/export to retrieve order B. | Deny or filter strictly per policy. | Query/export test, result verification. |
| AUTH-T04 | Least-privilege service principal tries reading entire DB. | Deny outside scope, log. | Effective grants, negative DB/API tests. |
| AUTH-T05 | Support admin uses authorized override. | Proper scope, expiry, approval, and audit. | Approval ID, sign-in, privileged action audit. |
| AUTH-T06 | Test token has wrong issuer/audience or is expired. | Deny and do not alter state. | Token metadata, result, and correlation. |
| AUTH-T07 | API authorization dependency fails in test environment. | Fail-safe behavior per policy, appropriate alert. | Failure simulation, result, source health. |
| AUTH-T08 | Post-release, test every newly added route/region. | No untested attack path introduced. | Route diff, test coverage, CI gate. |

Tests must use **synthetic identities and authorized data**. Never attempt unauthorized access to real user data or damage production to produce evidence.

### 19.4. Conclusions Must Not Exceed Evidence

Passing 8 tests proves only the **tested cases**. Supporting G0 for the broader population requires route-inventory completeness, code/config review, effective permission mapping, test coverage, and sound assumptions.

**Selecting controls and designing the assurance argument happen together:** the argument exposes missing controls/paths that a pure checklist easily overlooks.

## 20. Monitoring Controls in Live Operation

A defined and deployed control needs **failure signals**.

### 20.1. Selected Operational Signals

| Control | Runtime Signal | Drift / Failure Signal |
|---|---|---|
| Privileged MFA. | Sign-in/policy events, enforcement outcomes. | New bypass route, disabled policy, invalid exception. |
| API authorization. | Deny/allow with actor and resource, business transactions. | Cross-tenant negative test fails, route lacks middleware. |
| Least privilege. | Effective permission changes, out-of-pattern activity. | Wildcard grant, trust change, unauthorized access. |
| Centralized logging. | Expected event types, ingestion, retention, and health. | Missing source, parser error, delayed event, clock skew. |
| Detection rules. | Alerts/cases from authorized fixtures, false-positive trends. | Positive test triggers no alert, broken routing, stale rule. |
| Data minimization. | Schema/egress metadata, approved destinations. | Unapproved field, endpoint, or region. |
| Backup/recovery. | Backup catalog, integrity, restore test results. | Job failure, key unavailable, restore/RTO failure. |
| Change approval. | Change events matched to approvals. | Out-of-band change, missing actor/approval. |

Do not log raw secrets or unnecessarily collect PII just for telemetry. **Evidence design must also obey data minimization.**

### 20.2. Event-Driven Reassessment

A control must be re-evaluated when:

- A new application/asset/region/tenant enters scope.
- Privileged roles, trust boundaries, API routes, or token scopes change.
- IaC, Kubernetes admission, network policies, or KMS change.
- Logging sources/parsers/detection rules change.
- Third-party integrations/data flows/contracts change.
- A relevant new vulnerability or incident/near miss occurs.
- Backup/DR topology, keys, or dependencies change.
- An exception expires or control monitoring loses signal.
- Evidence exceeds its validity window for the control's risk.

**Audit dates are only an additional trigger**, not the sole condition for checking a control.

## 21. Control Coverage and Program Measurement

### 21.1. Three Metrics That Must Not Be Conflated

1. **Control mapping coverage:** share of requirements/risks with appropriate design mapping.
2. **Deployment/implementation coverage:** share of subjects where the control is deployed as defined.
3. **Verified coverage/effectiveness:** share of subjects or scenarios with sufficient evidence for the claim.

A mapped requirement may not yet be implemented. An implemented control may not yet be effective.

### 21.2. Verified Coverage Formulas

Let:

- A: all **applicable units** per inventory and applicability rules.
- V: units with sufficient evidence meeting the **full verified coverage criterion**.
- Q: units that are **UNKNOWN/INCONCLUSIVE**.

\[
\text{Verified coverage}=\frac{|V|}{|A|}\times 100\%
\]

\[
\text{Unknown rate}=\frac{|Q|}{|A|}\times 100\%
\]

If |A| = 0 and verified to have zero applicable units, report **N/A**, not 100%. If the population is unknown, report **inconclusive** rather than dropping unknowns.

### 21.3. Quantitative Example

An organization has **60 production service–control pairs** determined to be applicable:

- 42 VERIFIED.
- 8 IMPLEMENTED_UNVERIFIED.
- 5 PARTIAL.
- 3 FAILED.
- 2 UNKNOWN.

Verified coverage = 42/60 = **70%**.

Implemented-or-verified under a separate definition = (42+8)/60 ≈ **83.33%**.

Unknown rate = 2/60 ≈ **3.33%**.

Do not say "83.33% of controls are effective" or "70% of systems are secure," because the unit is a **service–control pair**, not a system or attack probability.

### 21.4. Risk-Weighted Coverage

When units differ in criticality, **pre-approved** weights can be applied:

\[
\text{Risk-weighted verified coverage}
=\frac{\sum_{i \in A} w_i\,v_i}{\sum_{i \in A} w_i}\times100\%
\]

Where v_i = 1 if the unit is verified else 0, and w_i is a non-negative priority weight. If the sum of w_i = 0, do not compute a percentage.

Example:

| Service–Control Unit | Risk Weight | Verified |
|---|---:|---|
| Payment API authorization. | 5 | No. |
| Order database encryption. | 5 | Yes. |
| Internal wiki MFA. | 1 | Yes. |
| Static website logging. | 1 | Yes. |

Unweighted = 3/4 = **75%**, whereas weighted = (5+1+1)/(5+5+1+1) = 7/12 ≈ **58.33%**.

These weights are **not breach probabilities or monetary loss amounts**; they highlight priority and must never mask a mandatory Critical control FAIL.

### 21.5. Supporting Metrics

- Authoritative population completeness.
- Key control test coverage by threat scenario.
- Source-health, missing telemetry, and evidence freshness.
- Critical gap count, age, and time-to-detect control drift.
- Expired or prolonged exceptions, invalid risk acceptances.
- Remediation retest success, not just ticket Done.
- Unidentified or unreachable control owners.
- Changes unmapped to control reviews.
- Residual risk and negative test failures.
- Third-party controls / customer-side responsibility coverage.

**Metrics must drive decisions.** Never optimize a single overall percentage just for a pretty dashboard.

## 22. Change Management and Lifecycle of the Control Catalog

A control register is not a one-time audit document. It evolves as **systems and risks change**.

### 22.1. Creating a New Control

1. Clear requirement/risk and security objective.
2. Owner and technical/operational mechanism.
3. Applicability/population and dependencies.
4. Criteria, evidence, test method, and review cadence.
5. Implementation plan and residual risk assessment.
6. Governance approval and version control.

### 22.2. Modifying a Control

- Record rationale and control version.
- Analyze how PASS/FAIL semantics change.
- Assess affected assets, tenants, reports, and test fixtures.
- Review contracts/obligations/threats if control behavior changes.
- Revalidate whether previously used evidence remains valid.
- Update dashboards and metric denominators with explanations.
- Never retroactively alter criteria to turn a failing period into a pass.

### 22.3. Retiring / Replacing a Control

For example, changing logging sources or IdPs:

- Identify every consumer **inheriting** the old control.
- Establish a migration plan, fallback, and overlap schedule.
- Test the new control end-to-end across each applicable environment.
- Preserve audit/recovery evidence from prior periods.
- Close gaps of the old control or document limitations.
- Update risk registers, mappings, owners, and exceptions.
- Retire only after reviewers confirm **no unaddressed dependent consumers remain**.

### 22.4. Why Retain Control Version History?

If Q1's criterion was "audit logs exist" and Q2 raises it to "event-to-case within SLA," the drop between periods **does not necessarily mean control degradation**; the criterion changed.

Reports must record **control definition version, assessment criteria, and period** so incompatible rates are never directly compared.

## 23. Anti-Patterns in Defining Security Controls

### 23.1. Copying a Framework and Calling It Designed

> "We deployed 100 controls from a template spreadsheet."

Without threat mapping, applicability, owners, or evidence: you may have 100 rows without a single useful verifiable program.

**Fix:** map each control to requirements/risks, select population, mechanism, and tests. Consolidate duplicates with rationale; retain only relevant controls.

### 23.2. Picking Controls Based on Available Tools

> "We bought a SIEM, so every risk has detection."

A SIEM works only within its connected sources/events and rule scope. **Without source health or end-to-end tests**, detection claims are weak.

**Fix:** define threat use cases first, then select event sources, parsing, rules, case routing, and owners.

### 23.3. Counting Controls Instead of Measuring Attack-Path Coverage

> "We have 20 IAM controls, so admin access is secure."

If one legacy direct-admin bypass path remains, the other controls cannot compensate.

**Fix:** threat/attack-path matrices and negative tests for bypasses.

### 23.4. Writing Controls Too Vaguely

> "Ensure data is secure."

Lacks behavior, scope, unit, or tests.

**Fix:** split into confidentiality, integrity, data flows, key access, authorization, retention, and recovery criteria grounded in real requirements.

### 23.5. Using Policies as Evidence of Effectiveness

> "We have an access review policy, so all privileges are approved."

A policy is only part of design.

**Fix:** event populations, approval joins, exception reviews, and effective permission tests.

### 23.6. Conflating N/A, Exceptions, and Unknowns

> "EDR cannot be installed, so it's not applicable."

Technical feasibility does not determine applicability. Exceptions require authority and time bounds; unknowns require investigation.

**Fix:** define separate statuses and approval paths.

### 23.7. Forgetting Dependencies and Shared Controls

> "The cloud provider handles security, so the app team doesn't need tests."

Shared responsibility models include customer-side configs. Vendor reports carry specific scope and do not verify application controls.

**Fix:** responsibility/consumer mapping models and testing your own configuration.

### 23.8. Checking Controls Only at Audit Time

> "The rule was on during audit day, so the control operated all year."

A config snapshot does not prove operating effectiveness.

**Fix:** history, change triggers, recurring tests, source-health, and evidence temporal validity.

### 23.9. Over-Reliance on Control Automation Scores

> "Dashboard is 95% green, so no critical risk remains."

One failed Critical control and unknowns can be masked by averages.

**Fix:** report Critical gaps, threat coverage, risks/exceptions, and limitations alongside overall scores.

### 23.10. Closing Remediation on Tickets Alone

> "Ticket Done means control restored."

No effective-state verification or retest.

**Fix:** close only when acceptance criteria and reviewer evidence pass.

## 24. Practical Exercise 1: Selecting Controls for an API Scenario

### 24.1. Prompt

A hypothetical payment system includes:

- Public Payment API behind a gateway.
- Order and customer databases classified Confidential.
- Admin portal using SSO.
- Service principals for analytics integration.
- Database snapshots shipped to a DR site.
- SOC ingesting partial cloud logs.

Priority threat model:

1. Accessing another customer's account via API object ID.
2. Leaked service token reading data beyond intended purpose.
3. Cloud privileges granted outside approvals.
4. Parser drops critical events, blinding SOC to misuse.
5. Snapshot fails to decrypt after key rotation.

### 24.2. Tasks

1. Define security objectives for each threat scenario.
2. Write at least five requirements with subject, scope, and behavior.
3. Select at least eight controls spanning preventive, detective, response, and recovery.
4. Identify owners, inherited/shared controls, and dependencies.
5. Create a risk-to-control matrix with at least one **bypass/failure mode** per control.
6. Write three negative tests for API authorization and one effective IAM privilege test.
7. Design a log source inventory and event-to-case test after a parser change.
8. Write acceptance criteria for restore after KMS rotation.
9. Identify two control gaps requiring risk-based escalation and why.
10. Build a control register with scope, test method, evidence, and review triggers.

### 24.3. Suggested Answer Key

A viable control set:

| Threat | Primary Controls | Supporting Controls / Evidence |
|---|---|---|
| BOLA/cross-tenant. | Server-side object-level authorization, deny-by-default. | Route/data-flow inventory, negative cross-tenant tests, audit. |
| Leaked service token. | Narrow token scopes, short-lived credentials, least privilege. | Secret manager, rotate/revoke, effective permissions, egress data minimization. |
| Unauthorized privileged grant. | IAM approval/workflow enforcement, effective boundaries. | Cloud IAM audit, alerts, break-glass review, change records. |
| Detection blind spot. | Logging source coverage, parser validation, rule-to-case pipeline. | Canary, source health, positive/negative detection tests. |
| DR decryption failure. | Recovery key policy/availability, tested restores. | Key lifecycle, isolated restore exercise, RTO/RPO and data consistency. |

No "single tool" proves all five threat scenarios are controlled.

## 25. Practical Exercise 2: Auditing a Weak Control Catalog

A program currently has 12 control statements:

- "Have firewall."
- "Have MFA."
- "Have SOC."
- "Have backups."
- "Have encryption."
- "Have vulnerability policy."
- "Good vendor management."
- "App checks permissions."
- "Changes approved."
- "Have container controls."
- "Have logging."
- "System complies with regulations."

The team reports **12/12 implemented**, because each row has a screenshot or policy PDF. Auditors ask about API BOLA, missing log sources, restore failures, and third-party permissions.

### 25.1. Tasks

1. Explain why **12/12 implemented** is not operating effectiveness.
2. Pick the four weakest statements and rewrite them into control definitions with scope, mechanism, owner, evidence, and tests.
3. Distinguish which controls are **policies**, which are **mechanisms**, and which are merely **broad objectives**.
4. List authoritative inventories required before calculating coverage.
5. Assign VERIFIED/PARTIAL/FAIL/UNKNOWN/N/A statuses per applicable asset-control pair.
6. Identify two critical threats the current control catalog likely leaves uncovered.
7. Write a 6–8 sentence leadership report avoiding claims that "all systems are compliant."
8. Propose a reassessment loop when new releases/configs/vulnerabilities/vendors arrive.

### 25.2. Rewrite Example

**Before:** "Have logging."

**After:**

> CTRL-LOG-04 — Every audit source classified Critical in the production inventory must generate and deliver events in the approved catalog to the processor with meaningful actor, action, target, outcome, and timestamp fields. The system must detect anomalous silence/source loss and pass end-to-end tests for priority detection use cases during the verification period. Platform logging owns source/pipeline; SOC owns detection/cases; security assurance verifies coverage, quality, and gaps.

For this control, **PASS** demands evidence of population, behavior, and observation period—not a screenshot of one dashboard.

## 26. Checklist Before Admitting a Control to the Assurance Program

### 26.1. Risk and Requirement

- [ ] Clear security objective and risk/threat scenario exist.
- [ ] Requirement has ID, source, version, applicability, and owner.
- [ ] Appropriate architecture/data-flow/trust-boundary map exists.
- [ ] Asset/identity/data inventories reconciled to determine population.
- [ ] Control fits the threat mechanism, not just a framework name.
- [ ] Bypass paths and uncovered attack paths evaluated.
- [ ] Mandatory requirements, dependencies, and external obligations identified.

### 26.2. Control Definition

- [ ] Control has a stable ID and version.
- [ ] Specific objective, mechanism, and applicability conditions.
- [ ] Preventive/detective/corrective/recovery roles clarified as applicable.
- [ ] Key/supporting/inherited/alternative classification clarified.
- [ ] Control owner, operator, risk owner, and assessor assigned.
- [ ] Dependency/fault-domain and failure-mode analysis performed.
- [ ] Operating techniques, change triggers, and monitoring defined.
- [ ] Exception/risk decision path with proper authority defined.

### 26.3. Assurance Design

- [ ] Each control has a verifiable or refutable criterion.
- [ ] Design, implementation, and operating effectiveness separated.
- [ ] Positive/negative/failure tests fit the claim.
- [ ] Evidence contract includes source, scope, time, tool/version, and provenance.
- [ ] Population completeness and data-quality checks present.
- [ ] UNKNOWN/NOT_ASSESSED/FAIL never counted as VERIFIED.
- [ ] Traceability exists to requirements, assets, tests, evidence, and findings.
- [ ] Appropriate review or sampling method and independent challenge exist.
- [ ] Remediation acceptance and retest exist; never closed by ticket Done alone.
- [ ] Metrics segmented by criticality and risk, not just total control count.
- [ ] Scheduled reviews and change/incident/vendor event reviews exist.
- [ ] Conclusions are only as strong as the evidence actually supports.

## 27. Self-Assessment Questions

1. How does "defining controls" differ from buying a security product or writing a policy?
2. Why must security objectives and risk scenarios precede control selection?
3. How do requirement, control, criterion, test, and evidence differ?
4. Can one security requirement demand multiple controls? Give an example with privileged access.
5. How do preventive controls differ from detective ones? Why doesn't detection replace prevention for all objectives?
6. How can key controls and supporting controls depend on each other?
7. When is a control called inherited or shared? What are customer-side responsibilities?
8. Why is an authoritative population needed independent of a control tool's console?
9. Is "MFA installed" enough to prove privileged access is protected? Why?
10. What minimum fields does a good control definition require?
11. Why must assumptions, dependencies, and bypass paths be documented?
12. Give an example of a common-mode failure between a control and its own measurement system.
13. How do positive/negative/failure tests differ when verifying authorization?
14. How do design, implementation, and operating effectiveness differ?
15. Does a screenshot taken today prove a control operated all quarter?
16. How do you distinguish NOT_APPLICABLE, UNKNOWN, and APPROVED_EXCEPTION?
17. What evidence does a compensating control need before being deemed sufficient to reduce risk?
18. When requirements change versions, what must update in the control register and test contract?
19. If an API has 10 routes and only 8 were tested, can you conclude "all authorization is compliant"?
20. How does verified coverage of 42/60 differ from implemented-or-verified of 50/60?
21. What does risk-weighted coverage lower than unweighted coverage reveal, and what does it not reveal?
22. A new release adds a cloud account, changing control coverage metrics. How should the denominator be handled?
23. Model a graph of **risk → requirement → control → asset → test → evidence → finding**.
24. Write three controls for a familiar system, each with owner, scope, criterion, evidence source, failure signal, and reassessment trigger.

## 28. Summary: Defining Controls Means Designing an Assurable Capability

An assurance program achieves quality only when controls are defined against **active risks and requirements**, applied to the **right assets and access paths**, with owners, mechanisms, dependencies, and testable criteria.

A trustworthy control catalog answers:

- Why must the control exist, and which risk does it reduce?
- Where, for whom, and under what conditions is it applied?
- How do we know the control operates and detect when it fails?
- Which cases remain out of scope or lack evidence?
- Who decides residual risk, remediation, and re-evaluation?
- Can a reviewer trace from the claim back to sources, tests, and timestamps?

**Core takeaway:** **Defining controls is not filling tool names into a checklist.** It is the design step of building **risk-reduction mechanisms with clear purpose, scope, accountability, and methods to prove effectiveness**. When controls link to threat scenarios, obligations, authoritative populations, negative tests, telemetry, evidence, and remediation, a **SECURITY_SECURITY_ASSURANCE** program can evaluate and improve security **continuously**, rather than merely gathering documents at audit time.
