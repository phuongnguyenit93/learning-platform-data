# Vulnerability exceptions

A vulnerability exception is a controlled decision allowing an asset, software component, or product version to temporarily defer meeting vulnerability remediation requirements under established policies, standards, or deadlines. Exceptions may be needed when a patch is unavailable, an update risks disrupting service, a supplier has not issued a fix, or the organization needs time to test and deploy an alternative. An exception is valid only when scope, rationale, risk, compensating controls, approver, and expiration date are clearly defined.

In Secure SDLC governance, vulnerability exception management helps development, operations, information security, and business owners navigate conflicts between remediation mandates and product continuity. Exceptions must be managed across the entire lifecycle: from third-party build libraries, container images, source code, and test environments to release candidates and production services. An exception neither eliminates the vulnerability, automatically proves risk was validly accepted, nor replaces a remediation plan. It is a bounded temporary decision that must be monitored and concluded via remediation, replacement, scope reduction, or a new governance decision.

## 1. What is a vulnerability exception?

A vulnerability exception is a record documenting why a vulnerability cannot yet be resolved under standard rules, alongside a risk assessment and conditions permitting continued operation for a defined period. Exceptions may cover a specific vulnerability on an asset, a software version, a dependency, or a group of assets sharing identical traits.

For example, a scanner detects a critical library vulnerability in a customer-facing app. A patched update exists, yet breaking API changes could affect payment flows. Engineering needs time for compatibility testing. The organization may consider a short-term exception if it verifies actual scope, exposure paths, exploitability, impact, compensating controls, and an upgrade plan with concrete milestones.

Exceptions should never be granted merely because a team lacks time, has a large backlog, or finds patching inconvenient. Requesters must substantiate why timely remediation is unfeasible, what alternatives were evaluated, and how risk will be managed meanwhile.

### 1.1. Distinguishing exceptions from false positives, accepted risks, and remediation

| Concept | Meaning | Handling |
|---|---|---|
| Vulnerability finding | Detection indicating a potential weakness requiring verification | Confirm asset, version, impactability, and relevance |
| False positive | Finding that does not reflect an actual vulnerability in tested scope | Record technical evidence, verifier, and closure or exclusion rationale |
| Not affected / not applicable | Component or version is unaffected under specific conditions | Record version, config, dependencies, and verification basis |
| Vulnerability exception | Permits temporary non-remediation under approved conditions and timeframe | Assess risk, apply compensating controls, monitor, and enforce expiration |
| Risk acceptance | Authorized decision accepting residual risk within defined scope | Record decision-maker, rationale, expiration, conditions, and review date |
| Remediation | Action eliminating or reducing the weakness | Patch, upgrade, reconfigure, replace, or remove component |
| Mitigation | Measure lowering exploitability or impact while the vulnerability persists | Restrict access, disable features, segment networks, or heighten monitoring |

False positive is a technical conclusion on finding accuracy. Vulnerability exception is a governance decision when a relevant flaw remains unpatched. Risk acceptance is an authorized decision to retain residual risk. These terms are not interchangeable.

### 1.2. An exception is not closure

Once an exception is approved, the finding must remain tracked under an appropriate status such as "exception approved" or "temporarily accepted." Never flip status to "fixed" or purge it from vulnerability reports. Close remediation only upon evidence confirming the vulnerability is resolved or the affected component is removed from scope.

## 2. Why Secure SDLC needs an exception workflow

During development and operations, vulnerabilities arise in source code, libraries, images, operating systems, configs, APIs, pipelines, build tools, or third-party services. Organizations must act fast, yet pushing untested fixes can break functionality, lose data, or disrupt service. An exception workflow brings transparency when those goals collide.

- Ensures vulnerabilities are not overlooked or buried in backlogs.
- Compels teams to verify actual scope and risk.
- Enforces interim controls while waiting for fixes.
- Separates requesters, reviewers, and risk-accepting authorities.
- Protects release gates with a traceable decision workflow.
- Preserves remediation plans, owners, and deadlines post-approval.
- Alerts before expiration and escalates if conditions fail.
- Supplies evidence for leadership, customers, audits, and assurance.

This workflow is vital when products involve multiple teams, external dependencies, varied deployment environments, or customer-specific security terms. Exception decisions must apply consistently regardless of which team discovered the flaw or who manages the release.

## 3. Lifecycle scope in software development

Vulnerability exceptions arise at many Secure SDLC stages. Specify the phase, environment, and target because the risk of the same flaw differs between build/test and production.

| Phase | Example finding | Considerations |
|---|---|---|
| Requirements / design | Planned component or architecture has known weaknesses | Can the design change prior to development? |
| Coding | Static analysis flags flaws in source code | Can it be fixed pre-merge? Does it affect other flows? |
| Dependency management | Direct or transitive library has an advisory | Is the vulnerable version actually used? Are patches or alternatives available? |
| Build / CI | Image or artifact holds vulnerable packages | Can the pipeline block, strip the package, or rebuild cleanly? |
| Test / staging | Dynamic testing uncovers a vulnerability | Can it be fixed and retested prior to release? |
| Release approval | Vulnerability misses release policy thresholds | Are bounded release conditions or executive approvals warranted? |
| Production | Newly disclosed flaw or post-deploy discovery | Current exposure, exploitability, mitigations, and resolution deadline |
| Maintenance / end of life | Unsupported component | Upgrade, replacement, isolation, or time-bound risk acceptance |

### 3.1. Development and testing environments

Non-production environments may still hold real data, secrets, credentials, or network paths to production. Never assume low risk purely because an environment is labeled development or staging. Verify data, access rights, network paths, and whether artifacts promote to production.

### 3.2. Third-party and open-source components

Flaws may live in direct dependencies, transitive dependencies, base images, OS packages, or vendor-managed services. Exception records must list component, version, advisory source, dependency path, affected products, and how affected builds are identified.

### 3.3. Firmware, devices, and hard-to-update products

For firmware, IoT/OT devices, or customer-hosted software, updates may require maintenance windows, compatibility testing, and vendor coordination. Exceptions must consider isolation, feature limits, physical access controls, and replacement plans. Avoid applying a single default timeframe to every product class.

## 4. When may an exception be considered?

Exceptions should be considered only with concrete, verifiable justification after evaluating reasonable fixes. Scenarios may include:

- No vendor patch or stable fixed release exists yet.
- Patching risks breaking compatibility or critical functionality, requiring justified test time.
- Legacy components are unsupported and require project-based replacement.
- Systems need approved maintenance windows to deploy changes.
- Upgrades depend on another component or external supplier.
- Proven technical constraints prevent immediate remediation.
- Vulnerability triggers only under specific conditions proven absent in current scope, while maintaining appropriate controls.

These reasons provide grounds for review—never guaranteed approval. Requesters must provide evidence of constraints, time needed, alternatives, and risk reduction measures.

### 4.1. Insufficient justifications

- "Nobody assigned yet" without staffing plans or allocation.
- "No incident has happened" cited as sole proof a flaw is harmless.
- "The scanner reports too many issues" so the team wants to ignore some unverified.
- "Cannot upgrade" without version, dependency, testing, or vendor confirmation.
- "Release deadline is near" without impact analysis or decision authority.
- "Customer hasn't asked" despite policy or obligations requiring remediation.
- "The flaw has existed a long time" used to excuse further delay.
- "Ticket created" lacking an owner, deadline, or interim controls.

### 4.2. When exceptions must be denied

Organizations must reject or escalate if active exploitation is occurring, compromise evidence exists, impact exceeds risk appetite, mandatory obligations are breached, no viable compensating controls exist, or scope cannot be determined. Insufficient data must never count as safe by default; hold the release gate or invoke emergency policy paths.

## 5. Verifying vulnerabilities before requesting exceptions

Before requesting an exception, engineering must verify the finding to avoid exceptions for irrelevant or incomplete items.

Details to check:

- Finding ID, detection source, and discovery date.
- CVE or advisory ID if any, package name, and affected versions.
- Direct vs. transitive dependency, dependency path, and actual artifact version.
- Affected products, repositories, branches, builds, image digests, and environments.
- Whether features or modules actually load or invoke the vulnerable component.
- Exploitation prerequisites and required access privileges.
- Published patches, safe versions, or vendor workarounds.
- Test outcomes and why the fix cannot deploy yet.
- Other assets or releases sharing the same dependency.

### 5.1. Verifying impactability

Never rely solely on a package name or scanner score. Verify version, packaging, configuration, active features, and exposure conditions. If concluded "not affected," save technical evidence, scope, and verifier. Proceed to exceptions only when the flaw genuinely applies and cannot yet be fixed.

### 5.2. Proper use of CVSS and threat context

CVSS describes technical severity under standardized criteria, not full product risk. Also inspect real-world exploitability, exploit maturity, exposure, assets, data, access permissions, existing controls, and business impact. Vendor alerts, threat intelligence, or active exploitation evidence can shift priorities and exception decisions.

### 5.3. Defining exact scope

An exception must not blanket every product merely because they share a package. Enumerate every covered product, version, image digest, or asset group, along with membership criteria. When a full list is unfeasible, specify inventory methods and scope limits.

## 6. Vulnerability risk assessment

Risk assessment identifies what could happen while the flaw remains unresolved. Never treat CVSS as the sole risk rating or assume low scores deserve automatic exemption.

### 6.1. Likelihood factors

- Are public exploits or active exploitation evidence known?
- Is it exploitable from the Internet, internal networks, or only special privileges?
- Are exploit conditions present in active configs and features?
- Does exploitation require prior authentication, user interaction, or high privileges?
- Does the component run in production along reachable paths?
- Are threat actors or campaigns targeting the product/industry?
- Do existing measures block or impede exploitation?

### 6.2. Impact factors

- What data could be viewed, altered, deleted, or disclosed?
- Which services or business workflows could be disrupted?
- Could exploitation cause code execution, privilege escalation, unauthorized access, or denial of service?
- Are tenants, customers, or shared environments impacted?
- Do legal, contractual, notification, or sector obligations apply?
- What is recovery capability and lateral spread potential if compromised?

### 6.3. Asset criticality

A flaw in a low-privilege internal tool has different impact than the same flaw on an Internet gateway, identity platform, or payment service. Link exceptions to asset/service owners and data classification to gauge contextual impact.

### 6.4. Inherent risk and residual risk

Inherent risk is risk before controls. Residual risk is risk remaining after accounting for actually deployed and verified measures. Future planned measures must not count as active controls. If compensating controls are only planned, record their status and interim risk until deployed.

## 7. Compensating controls and mitigation

Compensating controls are alternative or supplemental measures lowering exploitability or impact while primary remediation awaits. Mitigation may be a control, architectural tweak, or operational restriction. Compensating controls must directly counter the flaw's exploit path or consequences.

Examples to consider:

| Group | Example | Verification check |
|---|---|---|
| Exposure reduction | Remove service from Internet, restrict source IPs, or disable affected function | Do rules apply across all access paths? |
| Access control | Enforce strong auth, reduce privileges, restrict admin accounts | Are service accounts or alternate paths covered? |
| Network isolation | Segment networks, block unneeded flows, isolate component | Are legitimate business flows still controlled? |
| Feature restriction | Disable vulnerable modules or endpoints | Is the feature genuinely off across all environments? |
| Configuration mitigation | Adjust settings to eliminate exploit conditions | Is it tested and change-controlled? |
| WAF / virtual patching | Filter or block matching attack patterns | Does it cover exploit variants and stay updated as threats evolve? |
| Monitoring | Heighten log surveillance, alerts, and anomaly detection | Are owners, thresholds, response times, and alert tests in place? |
| Data protection | Minimize data, restrict permissions, encrypt, or limit queries | Does it mitigate the scenario's exact consequence? |
| Operational restriction | Limit users, operating hours, or usage workflows | Is compliance enforceable and verifiable? |

### 7.1. Criteria for sound compensating controls

- Ties directly to root cause, exploit path, or vulnerability consequence.
- Covers the exact assets, versions, environments, and access paths.
- Has an owner, operator, frequency, and effectiveness criteria.
- Can be verified via config, logs, tests, or operational records.
- Maintained throughout the entire exception period.
- Includes fallback plans if controls fail or lose relevance.
- Introduces no larger risk elsewhere.

### 7.2. Never equate monitoring with prevention

Monitoring detects exploitation attempts without necessarily blocking them. When exceptions rely on monitoring, determine detection capability, response time, on-call coverage, containment speed, and damage potential before intervention. For flaws with immediate severe impact, monitoring alone is often insufficient.

### 7.3. Testing compensating controls

Controls must be tested on target environments and access paths via config verification, rule checks, access audits, safe functional tests, or log sampling. Store test outcomes, limits, and verifiers with the exception record.

## 8. Exception conditions and boundaries

Exceptions require strict boundaries to prevent scope creep beyond the original decision.

### 8.1. Scope

List exact products, repositories, packages, versions, image digests, assets, environments, tenants, deployment regions, and affected customers where applicable. Clarify out-of-scope items. When multiple versions exist, specify which ones are temporarily permitted.

### 8.2. Purpose and rationale

Explain why remediation is blocked, alternatives evaluated, technical evidence, dependencies, and impact of immediate patching. Avoid vague excuses or schedule-only rationales.

### 8.3. Timeframes

Record effective date, expiration date, review date, and remediation milestones. Duration must match risk and policy caps. Never allow open-ended exceptions or automatic renewals.

### 8.4. Mandatory conditions

Require completing compensating controls before release, narrowing features, adding monitoring, supplying periodic evidence, or acting immediately upon new advisories. Conditions require owners and test criteria.

### 8.5. Revocation triggers

Specify early-revocation triggers: new exploits, active exploitation detected, compensating control failures, unapproved scope expansion, or risk exceeding appetite. When triggered, owners must notify stakeholders and execute contingency plans.

## 9. Request, review, and approval workflow

Exception workflows must separate requesters, technical reviewers, risk owners, and authorized approvers. Engineering teams must not self-approve exceptions for their own releases when policy requires independence.

```mermaid
flowchart TD
    A[Vulnerability detected] --> B[Verify finding and scope]
    B --> C{Can remediate on time?}
    C -->|Yes| D[Create remediation task and track]
    C -->|No| E[Submit exception request]
    E --> F[Assess risk and alternatives]
    F --> G[Design compensating controls]
    G --> H[Security and risk owner review]
    H --> I{Eligible and authorized?}
    I -->|No| J[Reject, hold release gate, or require fix]
    I -->|Yes| K[Approve with expiration and conditions]
    K --> L[Deploy controls and log in exception register]
    L --> M[Monitor, review, and remediate]
    M --> N{Fixed or expired?}
    N -->|Fixed| O[Verify and close exception]
    N -->|Expired unfixed| P[Expire, escalate, or halt operation]
    P --> Q[New decision or execute exit plan]
```

### 9.1. Step 1 – Create and verify finding

Log detection source, package/version, asset, environment, severity, discovery date, and verification state. Check for active exploits or new advisories. If non-applicable, document verification rationale instead of creating an exception.

### 9.2. Step 2 – Request exception

Requester explains rationale, scope, needed duration, remediation plan, alternatives, and impact if denied. Link the record to the exact finding ID and asset/product.

### 9.3. Step 3 – Technical and risk assessment

Security/AppSec verifies impactability, exploit conditions, and viable controls. Risk owner evaluates likelihood, impact, residual risk, obligations, and fit with appetite/tolerance. Document assumptions and limits.

### 9.4. Step 4 – Define mitigation and conditions

Propose compensating controls, implementers, deployment timing, evidence, and revocation triggers. If mitigations are not yet active, mandate interim measures before exception activation or release.

### 9.5. Step 5 – Cross-functional review

Consult product/service owners, engineering, operations, security, GRC, privacy, legal, or compliance based on impact. If customer data, contracts, or external products are affected, inspect notification rules and service commitments.

### 9.6. Step 6 – Authorized approval

Approvers decide based on severity, residual risk, criticality, scope, duration, prior renewals, and policy. Escalate threshold breaches. Approvals must be explicit; silence or non-response never equals consent.

### 9.7. Step 7 – Register and enforce conditions

GRC or designated roles log the decision in the exception register, set alerts, and link remediation tickets. Control owners confirm compensating controls are deployed. Release owners proceed only per release policy and approved terms.

### 9.8. Step 8 – Monitor, review, and close

Track threats, controls, scope, and remediation progress. Prior to expiry, assess completion readiness. Once fixed, verify via scans/tests across all in-scope assets. If unfixed, let the exception expire or obtain a fresh decision per process—never auto-extend.

## 10. Vulnerability exceptions in release gates

Release gates are checkpoints before deploying artifacts or versions. Exceptions can inform release decisions, provided conditions stay explicit and never erode security baselines arbitrarily.

### 10.1. Pre-defined release rules

Secure SDLC policy should specify which finding severities block releases, which qualify for exception submission, approval tiers, and minimum terms. Prevent individual projects from reinterpreting thresholds under deadline pressure.

### 10.2. Pre-release checks

- Finding verified and bound to exact artifact/version.
- Scope and risk assessed.
- Exception properly approved and active.
- Compensating controls deployed and tested.
- Release conditions, usage limits, and monitoring configured.
- Remediation task has owner, deadline, and milestones.
- Decision and evidence traceable from pipeline or release record.

### 10.3. CI/CD integration

Pipelines can verify exception IDs, approval state, artifact scope, expiration dates, and mandatory conditions prior to release. Integration must prevent reusing IDs across out-of-scope artifacts or versions. If the exception service is down, fail closed per release policy rather than auto-passing.

### 10.4. Preventing exceptions from becoming permanent bypasses

If every release passes by rapidly filing exceptions, release gates lose purpose. Track exception rates, recurrence, renewals, and product teams relying heavily on exceptions. Rising trends signal needed improvements in dependency management, patching, or engineering planning.

## 11. Timeframes, reviews, and renewals

Expiration dates are mandatory for vulnerability exceptions. Expirations must reflect risk and remediation lead times—not project convenience.

### 11.1. Principles for setting timeframes

- Internet-exposed or actively exploited flaws require short limits and strict controls; they may be ineligible for exceptions.
- Critical assets or sensitive data require higher approval tiers and tighter review cadences.
- Supplier dependencies need documented delivery milestones or alternatives.
- Patch-testing delays must be backed by test plans and acceptance criteria.
- Long-term exceptions require architectural re-reviews or plans to retire unsupported components.
- Timeframes must obey legal, contractual, and customer mandates.

### 11.2. Alert schedules

Set tiered reminders prior to expiration. Illustrative schedule:

| Milestone | Recipients | Action |
|---|---|---|
| 30 days prior | Requester, remediation owner | Confirm progress and dependencies |
| 14 days prior | Risk owner, control owner, GRC | Review residual risk, mitigations, and closure outlook |
| 7 days prior | Approver and service owner | Decide path forward if incomplete |
| Expiration date | Owner and GRC | Confirm remediation, new decision, or trigger expiry actions |
| Past due per threshold | Senior management | Escalate and track urgent action |

Cadence should scale with exception length and approval lead times. Short exceptions may need earlier proportional alerts.

### 11.3. Renewal conditions

Renewal is a fresh decision requiring re-evaluation of:

- unfixed rationale and progress evidence;
- shifts in exploits, threats, assets, environments, or data;
- actual effectiveness of compensating controls;
- residual risk and acceptance authority;
- revised remediation milestones, resources, and fallbacks;
- prior renewal count and delay causes;
- legal or contractual time caps.

Never auto-renew or merely edit dates in a register. Without solid basis, deny renewal, narrow scope, disable features, isolate assets, or halt service per policy.

### 11.4. Handling expired exceptions

Once expiration passes without a valid new decision, the exception loses effect. Units must remediate, halt, or restrict operations per approved contingency plans. Submitting a renewal request does not grant automatic extension to release or operate. Never backdate or erase history to mask uncovered periods.

## 12. Early exception revocation

Exceptions may be revoked early if initial premises fail or risk jumps. Triggers include:

- active exploitation evidence or new exploits raising likelihood;
- new vendor advisories or upgraded severity ratings;
- compensating controls failing, disabled, or losing coverage;
- deployment expanding to unapproved assets, customers, or environments;
- related vulnerabilities raising impact;
- related incidents or near misses;
- legal, contractual, or policy shifts invalidating the exception;
- approver withdrawing consent per authority.

Upon revocation, record reason, timestamp, decision-maker, scope, and immediate actions—potentially rollback, disabling features, isolating systems, emergency upgrades, or halting releases. Risk and service owners must assess customer and operational impacts.

## 13. Statuses and data in the vulnerability exception register

An exception register centralizes tracking so teams know which flaws are temporarily accepted, who owns them, and when actions fall due.

### 13.1. Required fields

| Field | Content |
|---|---|
| Exception ID | Unique identifier |
| Finding / Vulnerability ID | Finding ID, CVE, or advisory if applicable |
| Product / service | Affected product, service, or component |
| Component / version | Package, dependency, image digest, or version |
| Asset / environment | In-scope assets and environments |
| Source / detected date | Detection source and discovery date |
| Severity / exploit context | Technical severity and exploit intelligence |
| Business impact | Business and data impact |
| Exception rationale | Why remediation cannot proceed now |
| Inherent / residual risk | Risk ratings and rationale |
| Compensating controls | Controls, owners, status, and evidence |
| Requester / remediation owner | Request submitter and fix owner |
| Risk owner / approver | Risk owner and approving authority |
| Approval reference | Decision, conditions, and approval date |
| Effective / expiration date | Start and expiration dates |
| Review date | Next scheduled review |
| Remediation plan / milestones | Plan, milestones, and deadlines |
| Renewal history | Prior renewals and reasons |
| Revocation trigger | Early revocation conditions |
| Evidence references | Technical, approval, and verification evidence |
| Status | Current workflow state |

### 13.2. Reference statuses

| Status | Meaning |
|---|---|
| Draft | Record being prepared |
| Submitted | Submitted for review |
| Under review | Undergoing technical and risk assessment |
| Rejected | Request denied; remediation or alternatives must proceed |
| Approved | Exception approved and active under conditions |
| Active with conditions | In effect subject to supplemental conditions |
| Expiring | Nearing expiration; requires review and decision |
| Renewal pending | Awaiting renewal decision; does not extend prior validity |
| Expired | Expired with no valid renewal decision |
| Revoked | Revoked prior to expiration |
| Remediated / pending verification | Fix deployed awaiting verification |
| Closed | Remediation verified or concluded via valid decision |

Status names can adapt to tooling, yet must clearly separate approved, active, renewal pending, expired, revoked, and remediated states. Never lump remediated flaws and accepted risks under one generic "Closed" label.

### 13.3. Never overwrite history

When scope, expiration, risk rating, controls, or approvers change, preserve old values, new values, editor, timestamp, and reason. History establishes which decision held force at any point and aids incident investigations.

## 14. Roles and responsibilities

Exception management must separate technical accountability, risk accountability, and approval authority.

| Role | Responsibilities |
|---|---|
| Requester / development team | Verifies findings, explains rationale, prepares dossiers, and supplies technical data |
| Remediation owner | Plans and executes fixes, updates milestones, and provides evidence |
| Application / service owner | Accountable for product, release scope, business impact, and operational plans |
| Security / AppSec | Verifies flaws, threats, exploit conditions, and mitigation suitability |
| Risk owner | Evaluates residual risk, monitors conditions, and proposes treatment |
| Control owner | Maintains compensating controls and evidence during the exception |
| GRC | Administers workflow, register, deadlines, escalations, and reporting |
| Release / Change manager | Verifies release conditions and binds exceptions to artifacts/changes |
| Legal / Privacy / Compliance | Reviews obligations, customer commitments, data, and legal terms when relevant |
| Approver / senior management | Decides per authority on conditions, timeframes, or rejections |
| Internal Audit / Assurance | Independently evaluates program and evidence per mandate; does not operate controls for management |

### 14.1. Reference RACI matrix

| Activity | Requester | AppSec | Risk owner | Service owner | GRC | Approver |
|---|---|---|---|---|---|---|
| Verify finding | R | A/R | I | C | I | I |
| Prepare exception request | R | C | C | A | C | I |
| Assess technical risk | C | A/R | C | C | I | I |
| Assess residual risk | C | R/C | A/R | C | C | I |
| Design compensating controls | R | R/C | C | A | C | I |
| Approve exception | I | C | R (submit) | C | C | A |
| Maintain mitigation | I | C | C | A | C | I |
| Remediation | C | C | I | A | I | I |
| Track expiry and escalation | I | C | C | C | A/R | I |
| Verify fix and close | C | R/C | C | R | A per workflow | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Tailor the matrix to real authorities. Requesters must not self-approve their own exceptions when policy mandates independent oversight.

## 15. Evidence and audit trail

Exception decisions need enough evidence to reconstruct rationale, scope, assessment, and terms. Evidence may include:

- Scanner outputs, advisories, or vendor bulletins.
- SBOMs, dependency trees, package/version records, and artifact digests.
- Impactability or exploit-condition verification outputs.
- Risk assessments and likelihood/impact rationales.
- Evaluations of remediation/alternative options.
- Compensating control configs, rules, logs, and tests.
- Approvals, management responses, and release conditions.
- Remediation tickets, milestones, and patch test results.
- Expiration alerts, renewals, revocations, and related decisions.
- Post-remediation verification outputs and closure records.

### 15.1. Evidence quality

Evidence must establish source, timestamp, environment, author, scope, and integrity. Screenshots illustrate a point-in-time view yet seldom prove a full population or period-long operation. Where possible, use exports, logs, reproducible queries, artifact digests, and linked tickets.

### 15.2. Decision audit trail

Systems must log who created requests, modified risk ratings, approved, added conditions, verified mitigations, and expired exceptions. Prohibit direct edits to expirations or statuses without history and authority.

### 15.3. Protecting sensitive information

Exceptions can reveal flaws, architectures, access paths, and product weaknesses. Enforce need-to-know permissions, store in controlled repositories, restrict sharing, and protect logs. When sharing with customers or suppliers, disclose only the scope necessary under contracts and approved processes.

## 16. Integration with SBOMs, dependency management, and pipelines

Effective exception management ties findings to real software components. SBOMs (Software Bill of Materials) and dependency inventories trace packages, versions, and dependency relationships inside artifacts.

### 16.1. Binding findings to artifacts

Link each finding to repositories, commits, builds, image digests, releases, and environments. This pinpoints affected artifacts and avoids overly broad exceptions.

### 16.2. Tracking dependency changes

Dependencies may upgrade or vanish in newer builds. When artifacts change, check whether prior exceptions still apply. If the package is gone and scans confirm absence, move to closure verification. If a transitive dependency persists, the exception may remain relevant.

### 16.3. Policy-as-code and release evidence

Pipelines can enforce rules: threshold-breaching findings need a valid exception ID; exceptions must cover the exact artifact; expiration must be active; mandatory conditions must be confirmed; and approvers must match authority. Store policy check outputs with release evidence. If overrides are allowed, require reason, identity, timestamp, and authorized approval.

### 16.4. Preventing cross-version exception leakage

An exception tied to one version or digest must not automatically cover new artifacts. When builds change dependencies, re-scan and update mappings. Never reuse exception IDs for another package, product, or environment without fresh evaluation and approval.

## 17. Continuous monitoring and re-evaluation triggers

During an exception's lifetime, monitor factors that can alter risk. Expiration reminders alone without threat and control monitoring are insufficient.

Re-evaluation triggers may include:

- New exploits or exploitation alerts.
- Changed severity ratings or advisory updates.
- Assets exposed to the Internet or broader user groups.
- Changes in configs, dependencies, versions, or architecture.
- Compensating control failures or missing operational evidence.
- Related incidents or suspicious activity.
- Deployment to new customers or tenants.
- Changes in obligations, contracts, or policies.
- Delayed remediation or unviable dependent plans.

### 17.1. Risk-based review frequency

Set cadences by severity, exploitability, and criticality. High-risk exceptions need frequent reviews; some warrant continuous tracking. Specify exact intervals in policy aligned with response capacity.

### 17.2. Alerting and escalation

Dashboards should highlight expiring exceptions, overdue items, missing mitigations, failed mitigations, repeat renewals, and high residual risks. GRC escalates per thresholds. Never report exception counts alone; show risk severity and impacted assets.

## 18. Vulnerability exception management metrics

Metrics assess whether the exception process is used properly and drives remediation.

| Metric | Definition | Governance insight |
|---|---|---|
| Open exceptions | Active approved exceptions | Volume of temporarily accepted risk |
| High/Critical open exceptions | Active exceptions with high severity or high residual risk | Focuses on material exposure |
| Expired exception count | Expired exceptions with unresolved vulnerabilities | Flags governance gaps needing escalation |
| Exception age | Elapsed time since approval | Surfaces lingering exceptions |
| Renewal rate | Share of exceptions renewed in period | Tracks reliance on extensions; analyze causes |
| Repeat renewal rate | Share of exceptions renewed multiple times | Flags ineffective remediation or unfeasible plans |
| Mitigation coverage | Share of exceptions with deployed and verified compensating controls | Measures interim protection |
| On-time remediation rate | Share of flaws fixed on or before deadline | Measures ability to close exceptions |
| Exception approval lead time | Time from request to decision | Evaluates workflow efficiency and decision velocity |
| Release override count | Release gates overridden via exceptions | Tracks reliance on exception paths |
| Reopened exception rate | Cases reopened due to failed mitigation or remediation | Assesses resolution quality |

Never target lowering exception counts at all costs if it pushes teams to hide findings. Combine counts with verification quality, residual risk, renewal counts, mitigation health, and remediation speed.

### 18.1. Illustrative formula

Suppose in a quarter, 20 exceptions reach their remediation due date. 15 flaws are fixed and verified on time; 3 are fixed late; 2 remain open past due.

\[
\text{On-time remediation rate} = \frac{15}{20} \times 100\% = 75\%
\]

Interpret this rate alongside high-residual-risk exception counts and renewal counts. A high on-time rate achieved by excluding critical flaws from the sample yields misleading conclusions.

## 19. Practical example: dependency vulnerability exception in a payment app

A payment application uses a third-party library. Scanners detect a critical vulnerability in the running version. The vendor released a fix, yet API breaking changes could disrupt transaction validation. Engineering needs integration testing with payment partners before upgrading.

### 19.1. Verifying scope

AppSec confirms the package and version exist in production artifacts, linked to image digests and live releases. They inspect the advisory, impact conditions, and call usage. Results confirm the component sits on the transaction-processing path, making potential impact substantial.

### 19.2. Assessment and options

The risk owner evaluates exploitability, exposure, transaction data, access rights, and consequences. Engineering presents options: immediate upgrade with rollback, library replacement, disabling affected functions, or short deferral with compensating controls. Each option is weighed for security and operational risk.

### 19.3. Compensating controls and conditions

If an exception is considered, conditions may include restricting access flows to the affected function, heightening monitoring, inspecting anomalous transactions, confirming rollback readiness, and completing patch tests per milestones. Each measure needs an owner, evidence, and effectiveness criteria. If residual risk cannot be lowered to permitted levels, hold the release or disable the function.

### 19.4. Approval and tracking

The record logs finding ID, artifact digest, environment, risk assessment, mitigations, approver, and expiration. Pipelines validate the exception ID pre-release. GRC triggers pre-expiry alerts; engineering updates test outcomes and patch rollout dates.

### 19.5. Verification and closure

After upgrading, engineering builds a new artifact, runs dependency scans, and runs integration tests. AppSec verifies the package moved to a safe version across all in-scope releases. The service owner confirms functionality and no assets were missed. The exception closes once remediation evidence meets criteria; risk and control registers update.

## 20. Common mistakes

- **Using exceptions instead of remediation:** vulnerabilities linger without end plans.
- **Confusing false positives and exceptions:** failing to verify findings before deciding.
- **Relying solely on CVSS:** ignoring exposure, exploits, asset criticality, and business impact.
- **Overly broad scope:** one exception blanketing unassessed products or versions.
- **Missing compensating controls:** accepting risk without lowering interim exposure.
- **Paper-only mitigations:** lacking implementation or test evidence.
- **Self-approval by requesters:** missing separation of duties and authority checks.
- **Unbound to artifacts:** applying exceptions to out-of-scope builds or environments.
- **Automatic renewals:** skipping re-evaluation of threats, risks, and control effectiveness.
- **Inaction at expiration:** continuing releases or operations after decisions lapse.
- **Closing findings upon exception approval:** hiding active vulnerabilities in reports.
- **Missing audit trails:** unable to see who changed scope, deadlines, or risk ratings.
- **Ignoring new triggers:** keeping stale decisions after threat conditions shift.
- **Failing to analyze trends:** repeat exceptions never driving better dependency management or patching.

## 21. Vulnerability exception quality self-check

Before submitting or approving an exception, ask:

- Is the finding verified as applicable to the exact package, version, and artifact?
- Are product, environment, customer, and release scopes defined?
- Is the non-remediation rationale backed by evidence and alternatives review?
- Have likelihood, impact, exposure, exploit context, and asset criticality been evaluated?
- Is residual risk within appetite/tolerance and proper authority?
- Do compensating controls counter the exact exploit path or consequence?
- Are mitigations deployed and tested before exception activation?
- Are owners, operators, deadlines, milestones, and closure evidence clear?
- Does the exception specify expiration, review dates, and revocation triggers?
- Do pipelines/release gates validate the exact exception ID and artifact?
- Are alerts, escalations, and expiration plans established?
- Do renewals require fresh risk assessment and approval?
- Are change histories and evidence fully preserved?
- Upon remediation, do scans/tests verify across the entire scope?
- Do registers and reports distinguish exceptions from remediated flaws?

## 22. Applied exercise

A SaaS product prepares a new release. SCA finds a high-severity vulnerability in a transitive dependency. The dependency exists in the production image, though engineering claims the vulnerable function is not directly invoked. The vendor has not released a compatible patch. Release is scheduled in two weeks; the product handles customer data and several tenants use custom configurations.

Complete the following:

1. Identify information needed to verify the finding, dependency path, and affected artifacts.
2. Distinguish not affected, false positive, and vulnerability exception cases.
3. Build a risk scenario and evaluate likelihood/impact in a multi-tenant SaaS context.
4. Propose remediation or mitigation options and evaluate limits of each.
5. Define minimum criteria to submit an exception and scenarios forcing a release gate hold.
6. Design an exception record covering scope, owner, approver, deadline, compensating controls, and evidence.
7. Describe how the pipeline validates the exception ID against image digest and expiration date.
8. Define early revocation triggers and a review schedule during the exception window.
9. State evidence required to verify remediation and close the exception.
10. Propose metrics detecting products or teams overly dependent on exceptions.

A strong solution verifies impactability with evidence, assesses per tenant and artifact, and never treats low usage as sufficient proof to ignore risk. If an exception is proposed, scope and duration must be narrow, mitigations verifiable, and decisions issued by proper authority.

Vulnerability exceptions are temporary governance mechanisms for handling flaws that cannot meet standard remediation timelines. Exceptions only carry meaning when scope is verified, risk is assessed in context, effective compensating controls apply, proper authority approves, and explicit expirations and conditions bound them. In the Secure SDLC, linking exceptions to findings, dependencies, artifacts, and release gates helps organizations uphold security discipline while making substantiated decisions balancing safety, quality, and product continuity.
