# Release approval

Release approval is the authorized decision permitting a software version, configuration, infrastructure change, data model, or product change to enter a target environment within a defined scope. Within the Secure Software Development Life Cycle (Secure SDLC), this decision confirms that functional, information security, privacy, compliance, operational, and resilience conditions have been evaluated with suitable evidence, and that residual risks have been treated or accepted under proper authority.

Release approval is not merely a final sign-off step at the end of a workflow. It is a governance mechanism linking security requirements, test results, change management, risk acceptance, operational readiness, and accountability. A release decision must be tied to a specific artifact version, target environment, user scope, and deployment window. If the artifact, configuration, or scope changes after approval, the organization must determine what requires re-evaluation and re-approval.

In the **SECURITY_GOVERNANCE_RISK** module, release approval translates risk appetite and control requirements into verifiable release conditions. It ensures critical issues are not bypassed due to schedule pressure, exception decisions have accountable owners, and evidence is retained for audits, investigations, or post-release reviews.

## 1. Objectives and scope of release approval

The objective of release approval is to put changes into use once the organization has sufficient basis that benefits, readiness, and risks have been weighed, an authorized party has decided, and the deployment plan is controllable.

Release approval helps:

- confirm the released version matches approved scope and requirements;
- verify security and privacy requirements are implemented;
- review test results, vulnerabilities, and open findings;
- verify legal, contractual, and product obligations;
- ensure data, configurations, and access permissions are properly prepared;
- confirm operations teams have capacity, runbooks, and monitoring tools;
- verify backups, rollback, recovery, and incident response plans;
- identify residual risks, exceptions, and approvers;
- coordinate deployment timing, scope, and execution method;
- create a traceable decision trail for future review.

### 1.1. Types of releases requiring governance

Release approval may apply to:

- web, mobile, desktop, or API application versions;
- major functional or architectural changes;
- security patches and hotfixes;
- infrastructure, cloud, network, or IAM configuration changes;
- database, schema, and migration changes;
- CI/CD pipeline, build system, or deployment platform changes;
- third-party libraries, container images, firmware, and components;
- AI model, training data, or inference configuration changes;
- operational process changes impacting controls;
- expanding services to new regions, customer groups, or data types.

Not every change needs the same approval tier. Organizations should classify risk levels and define proportional processes, without skipping mandatory conditions simply because a change is small or deployed frequently.

### 1.2. Distinguishing release approval from related decisions

| Decision | Primary question | Relationship to release approval |
|---|---|---|
| Change approval | Is the change permitted to execute? | Approves the change and deployment plan |
| Security sign-off | Have security requirements been evaluated? | Supplies specialist assessment and security conditions |
| Privacy / compliance review | Have data obligations and compliance been reviewed? | Confirms obligation scope and related conditions |
| Operational readiness | Is the service ready to operate? | Confirms support, monitoring, recovery, and handover |
| Risk acceptance | Who accepts the remaining risk? | Provides basis for release when permissible residual risk remains |
| Release approval | May this specific version enter service? | Consolidated decision based on inputs and authority |
| Deployment authorization | Who is authorized to execute deployment? | Executes the release decision within approved scope |

One person may hold multiple roles in smaller organizations, provided the exact decision being made and their authority are clearly recorded. Security sign-off does not automatically substitute for business or risk approval.

## 2. Release approval governance principles

A reliable release approval process should adhere to these principles:

1. **Clear version and scope:** approval binds to a specific artifact, commit/build, configuration, environment, and user group.
2. **Evidence-based:** conclusions rely on traceable test results, records, logs, and confirmations.
3. **Risk-proportionate:** scrutiny and approval level match criticality and impact.
4. **Clear accountability:** builders, verifiers, risk owners, and decision-makers are defined.
5. **Respect mandatory obligations:** internal risk acceptance never overrides legal, licensing, or binding contractual terms.
6. **Transparent exceptions:** every exception specifies rationale, scope, owner, expiration, and compensating controls.
7. **Stop and rollback capability:** deployments require halt triggers, rollback, or recovery plans.
8. **No approval under pressure:** a release date alone does not prove product readiness.
9. **Post-approval change control:** significant changes trigger re-evaluation.
10. **Learn from operations:** post-release outcomes update criteria, controls, and future decisions.

## 3. Roles and authorities

Release approval typically requires coordination across product, project, engineering, information security, privacy, compliance, and operations.

| Role | Responsibilities |
|---|---|
| Executive sponsor / business owner | Accountable for business goals, resources, and decisions exceeding project authority |
| Product owner | Confirms product scope, value, business readiness, and user impact |
| Release manager | Coordinates schedules, records, checklists, approvals, and deployment plans |
| Change authority / CAB | Approves changes according to severity and change management policy |
| Engineering lead | Confirms builds, code reviews, technical tests, and dependencies |
| QA / test lead | Confirms test scope, results, and open defects |
| CISO / security lead | Evaluates information security risks, findings, and security conditions |
| Privacy / data protection | Evaluates data impact, privacy, and processing obligations |
| Legal / compliance | Clarifies legal, contractual, licensing, and notification obligations |
| Operations / service owner | Confirms readiness, monitoring, runbooks, backups, support, and recovery |
| Risk owner | Assesses residual risk and proposes treatment within accountability |
| Approving authority | Issues the go/no-go decision per the authority matrix |
| Deployment operator | Executes deployment within granted rights and approved plan |
| Internal audit | Independently assesses processes and evidence; does not operate or approve for management |

### 3.1. Separating proposers, verifiers, and approvers

Separation of duties reduces the risk of one individual creating a change, verifying tests, and approving release alone. For high-risk changes, security results should undergo independent review, and a distinct authority should decide go/no-go.

In small teams where full role separation is unfeasible, implement compensating controls such as dual approval, peer review, immutable logs, and independent post-hoc audit.

### 3.2. Authority matrix

The matrix can tier by risk level, change type, and environment:

| Change type | Review lead | Reference approval level |
|---|---|---|
| Standard, low-risk, automated workflow change | Team lead, release manager | Delegated authority per workflow |
| User-facing functional change | Product owner, QA, operations | Change authority or service owner |
| Change to critical systems or sensitive data | CISO, privacy, legal, risk owner | Authorized management tier |
| High open risk or major exception | Risk owner, CISO, compliance | Risk acceptance authority per appetite |
| Emergency change | Incident/change authority, service owner | Approved emergency approval mechanism |

This structure is illustrative. Organizations must define explicit authorities in policy and prevent lower tiers from accepting risks exceeding their limits.

### 3.3. Reference RACI

| Activity | Product/business | Release manager | Engineering/QA | CISO/GRC/Privacy | Operations | Approver |
|---|---|---|---|---|---|---|
| Propose release scope | A/R | C | C | C | C | I |
| Prepare build and test evidence | I | C | A/R | C | C | I |
| Assess security and privacy | C | C | R | A/R | C | I |
| Confirm operational readiness | C | C | C | C | A/R | I |
| Assemble release package | C | A/R | R | R | R | I |
| Recommend go/no-go | A | R | C | C | C | I |
| Approve release | C | R | I | C | C | A |
| Deploy | I | A | R | I | R | I |
| Post-release verification | C | R | R | C | A/R | I |

Adapt RACI to the organization. Approvers own the decision, yet do not replace the specialist accountability of those certifying testing, security, privacy, or operations.

## 4. Release policy and release criteria

Organizations need a release policy defining change types, risk tiers, records, approval conditions, exception processes, and post-release reviews.

### 4.1. Policy contents

- scope of systems, products, and environments;
- definitions of release, deployment, hotfix, and emergency change;
- risk classification of changes;
- roles and authority matrix;
- mandatory pre-release criteria;
- security testing and review requirements;
- privacy and compliance requirements;
- vulnerability and exception management;
- evidence and record storage locations;
- artifact and pipeline controls;
- rollback and release-halt conditions;
- emergency approval workflow;
- monitoring and post-release review;
- managing changes after approval.

### 4.2. Release criteria and acceptance criteria

Acceptance criteria define the behavior or outcome a single requirement must achieve. Release criteria are the consolidated conditions determining whether a version is ready for service.

For instance, a login feature might pass functional acceptance criteria while the release remains unready if admin MFA is inactive, authentication logs are not collected, or account recovery has not been tested.

### 4.3. Criteria must be pre-defined

Do not alter criteria after seeing test results just to push a release through. If criteria genuinely need adjustment, record the rationale, approver, impact, and evidence demonstrating the adjustment is justified.

## 5. Classifying releases by risk

Approval rigor should align with impact and risk likelihood.

| Level | Reference characteristics | Typical governance needed |
|---|---|---|
| Standard / Low | Repetitive, standardized, small scope, backed by reliable automated controls | Standard workflow, delegated approval, logging, and sampled post-checks |
| Normal / Medium | Noticeable functional or config changes with controllable scope | Cross-functional review, testing, and workflow approval |
| High | Impacts critical services, sensitive data, architecture, or many dependencies | Security/privacy review, risk assessment, readiness, and senior approval |
| Critical | Could cause severe or widespread impact; involves mandatory obligations or uncontrolled risk | Strict gates, authorized executive decision, explicit halt conditions, and recovery plan |
| Emergency | Urgent change needed to resolve an incident or mitigate immediate danger | Emergency workflow, minimal scope, expedited approval, and mandatory post-review |

### 5.1. Classification factors

Release tier evaluation may examine:

- service criticality;
- data sensitivity and volume;
- modified access privilege levels;
- trust boundary or architectural changes;
- Internet exposure;
- impacts on authentication, encryption, and logging;
- third-party and subprocessor dependencies;
- scale of database or data changes;
- rollback feasibility;
- user and geographic scope;
- legal, contractual, and licensing obligations;
- history of similar incidents or defects.

### 5.2. Small changes with high risk

A few lines of configuration can expose an admin port to the Internet or disable logging. Code change size does not reflect full risk. Classification must evaluate impact and context.

## 6. Release readiness: condition groups to verify

A strong release package provides evidence across key readiness domains.

### 6.1. Release scope and integrity

- version, build ID, commit, or tag is identified;
- artifact was built by a controlled pipeline;
- dependencies and component versions are recorded;
- artifact has not been altered since testing;
- checksums, signatures, or provenance verification apply where appropriate;
- target environment and deployment configuration are defined;
- release contents match approved contents.

### 6.2. Functional and quality testing

- test plan covers requirements and changes;
- test results are retained;
- blocker/critical defects are resolved;
- open defects have severity, owners, and decisions;
- appropriate regression testing is complete;
- performance and load meet requirements;
- compatibility and accessibility are reviewed where applicable.

### 6.3. Information security testing

- code review and secure coding checks;
- SAST and code quality checks;
- SCA and dependency review;
- secret and credential checks across source and artifacts;
- DAST or appropriate application testing;
- Infrastructure-as-Code configuration checks;
- API security and authentication/authorization testing;
- container/image and artifact scanning;
- penetration testing when risk or requirements demand it;
- verification that critical findings are resolved.

Having tools alone does not prove safety. Verify scan coverage, configurations, results, false positives, exceptions, owners, and remediation proof.

### 6.4. Open vulnerabilities and findings

Release readiness requires a list of open findings, severities, impact, temporary mitigations, deadlines, and owners. Do not count vulnerabilities blindly; consider exploitability, reachability, affected data, and impacted services.

Severe vulnerabilities or mandatory-condition breaches must follow defined stop criteria. If policy permits exceptions, require rationale, risk owner, approver, compensating controls, expiration, and re-evaluation triggers. Exceptions cannot legitimize violating legal obligations or license terms.

### 6.5. Privacy and data governance

- data processing purpose and scope are defined;
- test data excludes real data unless permitted and protected;
- access permissions and retention periods are configured;
- sensitive data is protected in transit and at rest;
- data flows and recipients are updated;
- data subject rights, deletion, and export requirements are addressed;
- DPIA/PIA or required assessments are completed per process;
- data-processing suppliers are assessed with suitable contract clauses.

### 6.6. Compliance and contracts

- applicable legal and regulatory requirements are identified;
- licensing terms and reporting obligations are reviewed;
- SLA and contractual commitments are met;
- audit rights and supplier obligations remain intact;
- notices, terms of use, or privacy notices are updated as needed;
- location, data residency, and cross-border transfer restrictions are reviewed.

### 6.7. Operations and support

- service owner confirms handover readiness;
- runbooks and support procedures are ready;
- monitoring, alerts, and logs are operational;
- on-call coverage and escalation paths are staffed;
- backups and restores are verified;
- rollback or forward-fix plan is prepared;
- capacity and performance are assessed;
- dependencies and suppliers are ready;
- users and support teams are notified/trained appropriately.

## 7. Security gates in the Secure SDLC

Release approval is a final or pre-deployment gate, yet relies on inputs from earlier gates. Every gate needs objectives, criteria, owners, evidence, and decisions.

~~~mermaid
flowchart TD
    A[Requirements & risk review] --> B[Architecture / threat model]
    B --> C[Development / code review]
    C --> D[Build / dependency / artifact checks]
    D --> E[Security & privacy testing]
    E --> F[Operational readiness]
    F --> G[Release approval]
    G --> H[Controlled deployment]
    H --> I[Post-release verification]
    I --> J[Monitoring and feedback]
    J --> A
~~~

### 7.1. Gates by phase

| Phase | Gate question | Typical evidence |
|---|---|---|
| Requirements | Are security, privacy, and compliance obligations clear? | Security requirements, data classification, obligation mapping |
| Design | Have architecture and threat model been reviewed? | Architecture review, data flows, threat model, privacy assessment |
| Development | Are code and changes controlled? | Pull requests, reviews, branch protection, secure coding results |
| Build | Are artifacts and dependencies traceable? | Build ID, SBOM, signatures, SCA, pipeline logs |
| Test | Have mandatory tests passed? | Test reports, SAST/DAST, API tests, penetration tests |
| Release readiness | Are operations and support ready? | Runbooks, monitoring, backup/restore, support roster |
| Release approval | Are residual risks and decisions properly authorized? | Release package, risk acceptance, approval record |
| Post-release | Did deployment succeed with no anomalous impact? | Deployment logs, smoke tests, telemetry, incident review |

### 7.2. Automated and manual gates

Automated gates verify objective criteria like test passes, dependency policies, artifact signatures, or configurations. Manual gates suit decisions needing context evaluation, business impact, obligations, exceptions, or aggregate risk judgment.

Automation does not remove governance responsibility. Policy owners, rule change controls, false-positive/false-negative monitoring, and controlled override mechanisms remain essential.

### 7.3. Hard gates and advisory gates

- **Hard gate:** mandatory condition that must pass before continuing; failure halts or escalates.
- **Advisory gate:** warning or recommendation for review that does not automatically block.

Organizations must specify which conditions are hard gates. Do not downgrade a mandatory condition to advisory simply to meet a release schedule.

## 8. Release package and approval evidence

A release package is the consolidated dossier enabling authorized roles to make a decision. Contents must clarify version, changes, test outcomes, risks, and deployment plans.

### 8.1. Release package contents

- release ID, product, and version;
- commit, build ID, artifact reference, and checksum/signature where applicable;
- change scope and release notes;
- requirements list and acceptance criteria;
- test and regression results;
- security and privacy review outcomes;
- open vulnerabilities, defects, and exceptions;
- SBOM/dependency details where applicable;
- deployment configs and database changes;
- impact assessment and risk register;
- risk acceptance and related approvals;
- operational readiness and service owner sign-off;
- backup, rollback, recovery, and incident plans;
- relevant suppliers/dependencies;
- communication and support plans;
- approver list and decisions;
- post-release verification plan.

### 8.2. Evidence quality

Evidence must establish source, timestamp, scope, and linkage to the release version. A test report from an earlier build does not prove the current build passes if artifacts or configurations changed.

Prefer referencing source systems and controlled artifacts. When screenshots are used, include context, timestamp, system, and traceability back to source records.

### 8.3. Protecting the release package

Dossiers may contain vulnerabilities, architecture diagrams, test data, or sensitive details. Restrict access, protect storage and transit, version records, and retain them per policy.

## 9. Assessing residual risk before release

Release approval must evaluate risk remaining after existing controls and treatments are applied.

### 9.1. Distinguishing risk levels

- **Inherent risk:** risk before accounting for controls.
- **Current risk:** current risk accounting for operating controls.
- **Residual risk:** risk remaining after executed treatment measures.
- **Target risk:** expected risk once planned actions finish.

Do not treat target risk as already achieved. While actions remain unfinished or controls unverified, residual risk must reflect the current state.

### 9.2. Risk acceptance

When risk remains, an acceptance record must state:

- risk scenario and scope;
- cause, event, and consequence;
- inherent/current/residual ratings;
- existing controls and effectiveness evidence;
- alternatives considered;
- rationale for acceptance and alignment with appetite/tolerance;
- legal, contractual obligations, and boundaries;
- compensating controls;
- risk owner and approver;
- expiration, review date, and triggers;
- contingency plan if conditions shift or an incident occurs.

### 9.3. Acceptance authority

Approvers must align with the authority matrix and risk level. Risks exceeding appetite or tolerance escalate to higher tiers. The CISO offers specialist judgment, yet does not automatically hold authority to accept every business risk. Similarly, a product owner cannot unilaterally accept mandatory legal obligations.

### 9.4. Never use acceptance to bypass mandatory conditions

Risk acceptance is a governance decision for residual risk within permitted bounds. It does not override legal mandates, licensing terms, mandatory security requirements, or non-waivable contractual commitments. If obligations are unmet, consult legal/compliance to determine valid options.

## 10. Go / Conditional Go / Hold / No-Go decisions

Approval decisions must be explicit—not just an "OK" email.

| Decision | Meaning | Conditions |
|---|---|---|
| Go | Release authorized for approved scope and version | Mandatory criteria met; residual risk within limits or properly accepted |
| Conditional Go | Release authorized with explicit conditions | Permitted conditions with owners, deadlines, interim measures, and triggers; no hard gate breaches |
| Hold | Paused pending info or action | Missing evidence, unready dependencies, or findings needing clarification |
| Rework | Revisions and re-evaluation required | Functional, security, data, or operational gaps |
| No-Go | Release denied under current plan | Unacceptable risk or conditions; redesign or cancel |
| Escalate | Routed to authorized tier for decision | Issue exceeds authority or major disagreement exists |

### 10.1. Conditional Go conditions

Conditional Go applies only when policy allows and temporary risk is controllable. Every condition needs:

- concrete description;
- accountable owner;
- deadline;
- compensating controls;
- verification method;
- automatic halt or review triggers;
- condition approver.

Never use Conditional Go to push through critical unmitigated flaws, unmet mandatory obligations, or missing legal preconditions to operate.

### 10.2. Recording the decision

Minutes must specify version, scope, environment, date/time, approver, decision, conditions, reviewed risks, and reference documents. Approvals apply only to that exact scope; never extend them implicitly to other builds or environments.

## 11. Deployment, rollback, and recovery plans

Release approval covers not only successful rollout, but also how failures are handled.

### 11.1. Deployment plan

A deployment plan should state:

- step sequence and executors;
- timing, deployment window, and dependencies;
- artifacts, configs, and environments;
- database changes and migrations;
- pre/post checks at each step;
- user and support communications;
- proceed or halt criteria;
- rollback decision point of contact;
- logs and evidence to collect.

### 11.2. Rollback plan

A rollback plan must specify:

- activation triggers;
- target rollback version or state;
- data compatibility;
- handling of irreversible migrations;
- authorized decision-maker;
- expected duration and impact;
- post-rollback verification steps;
- communication and support procedures.

Not every change rolls back cleanly. Schema or data changes may require forward-fix, restore, or dedicated recovery steps. Plans must be tested beforehand, not left purely on paper.

### 11.3. Backup and restore

Backups only hold value if they restore under real conditions. Verify:

- backed-up data and configuration scope;
- timing and consistency;
- backup access rights and protection;
- independence from the primary environment;
- restore test results;
- RTO/RPO and service objectives;
- accountable owners and evidence.

### 11.4. Canary and phased rollout

Where appropriate, roll out to small cohorts, traffic percentages, or geographic regions before expanding. Define observability metrics, stop thresholds, and expansion criteria. Canary rollouts do not replace pre-release security testing, though they catch operational issues early.

## 12. Emergency releases and hotfixes

Emergency releases execute outside normal schedules to resolve outages, actively exploited vulnerabilities, or urgent threats. Speed does not eliminate governance.

### 12.1. When to use

- patching an actively threatened or exploitable vulnerability;
- containing or reducing incident impact;
- fixing defects disrupting critical services;
- fulfilling an authorized emergency directive;
- updating configurations to block immediate threats.

### 12.2. Minimum controls

Even in emergencies:

- record rationale and scope;
- designate emergency approver;
- check primary impacts and dependencies;
- perform minimum appropriate review and tests;
- identify exact artifact and deployer;
- prepare halt or recovery options;
- retain logs and evidence;
- notify relevant stakeholders;
- execute post-hoc review within the mandated timeframe.

### 12.3. Retroactive approval is not the default

If policy permits acting first due to acute danger, specify the emergency authorization mechanism and post-review deadline. Never label delayed planned releases as emergencies to skip reviews. Post-reviews must verify proper mechanism invocation, impact, findings, and follow-up actions.

### 12.4. Emergency post-review

After stabilizing:

- verify the change achieved its intended goal;
- confirm no new vulnerabilities or bugs were introduced;
- finish deferred tests;
- update records and risk registers;
- verify final configs and artifacts;
- review temporary permissions;
- close or extend exceptions under proper authority;
- capture lessons and update processes.

## 13. Pipeline and artifact controls

In CI/CD, pipelines form part of the software supply chain and must be governed as systems with permissions, configs, and evidence.

### 13.1. Artifact provenance

Releases should identify:

- source repository and commit;
- approved branch/tag;
- build pipeline and runner version;
- dependencies and download sources;
- build ID and timestamp;
- artifact digest/checksum;
- signatures or provenance verification where applicable;
- target environment and configuration.

### 13.2. Protecting the pipeline

- restrict write access to branches and pipelines;
- safeguard secrets and credentials;
- separate build, approve, and deploy permissions where appropriate;
- control changes to pipeline definitions;
- log pipeline runs and approvals;
- restrict runners and network access;
- verify dependencies and artifacts;
- secure artifact repositories;
- monitor anomalous behaviors.

### 13.3. Promotion over arbitrary rebuilds

When policy requires testing one artifact and promoting it through staging to production, verify digests across environments. Rebuilding after testing produces a different artifact and breaks linkage to approved evidence. If a rebuild is unavoidable, assess impact and re-run required checks.

### 13.4. SBOM and dependencies

A Software Bill of Materials (SBOM) identifies components and versions inside products. When used, verify completeness, format, generation source, alignment with artifacts, and workflows for vulnerable components. An SBOM does not prove dependencies are safe; it supports traceability and assessment.

## 14. Post-approval changes

Release approval binds to a specific scope. If anything changes after approval, assess impact and require re-review.

Changes that can invalidate approval include:

- changed commits or artifacts;
- updated dependencies or base images;
- production configuration differing from tested configuration;
- expanded data or user scope;
- altered access permissions or trust boundaries;
- changed suppliers or subprocessors;
- added features or APIs;
- schedule or deployment changes impacting rollback;
- newly surfaced findings prior to release.

### 14.1. Selective re-evaluation

Not every change demands repeating the entire process. Assess impacted areas and re-run matching tests. For example, UI copy edits may only require functional and privacy checks if data processing is unchanged; auth library updates require deeper security review and regression testing.

### 14.2. Approval expiration

Approvals may expire after a set window or when triggers occur such as new vulnerabilities, incidents, regulatory shifts, or architectural changes. Define expirations and triggers in policy.

## 15. Release approval workflow

A workflow can follow ten steps:

~~~mermaid
flowchart TD
    A[Register release and scope] --> B[Classify risk level]
    B --> C[Gather test and security evidence]
    C --> D[Assess privacy, compliance, and suppliers]
    D --> E[Operational readiness]
    E --> F[Assess residual risk and exceptions]
    F --> G[Finalize release package]
    G --> H[Approver decides Go/Hold/No-Go]
    H --> I[Deploy per plan]
    I --> J[Post-release verification and review]
~~~

### Step 1. Register release

Create a release ID; record product, version, change scope, environment, timing, and owner.

### Step 2. Classify risk

Evaluate impacts on services, data, architecture, users, suppliers, and obligations. Determine approval tier and gates.

### Step 3. Gather test and security evidence

Compile test reports, code reviews, SAST, SCA, DAST, API tests, pentests if required, vulnerability lists, and remediation proof.

### Step 4. Assess privacy, compliance, and suppliers

Verify data flows, obligations, contracts, supplier changes, subprocessors, and required conditions.

### Step 5. Operational readiness

Service owner confirms runbooks, monitoring, alerts, support, backups, restores, rollbacks, capacity, and incident contacts.

### Step 6. Assess residual risk

Risk owner evaluates residual risks, exceptions, compensating controls, and acceptance authority. Escalate threshold breaches.

### Step 7. Finalize release package

Release manager checks documents, evidence, version links, and required sign-offs.

### Step 8. Decision

Approver reviews criteria, risks, specialist inputs, and plans. Record Go, Conditional Go, Hold, Rework, No-Go, or Escalate.

### Step 9. Deployment

Deployment operator executes per approved plan, records logs, and halts if rollback or incident response triggers occur.

### Step 10. Verification and review

Check smoke tests, telemetry, errors, alerts, performance, permissions, and data. Update records, close conditions, and hold post-release review.

## 16. Post-release verification and monitoring

Accountability does not end once deployment completes. Verify the running version matches the approved version and no unexpected issues arise.

### 16.1. Immediate post-release checks

- running version and digest match approval;
- service starts and primary flows operate;
- authentication and authorization behave properly;
- logs and alerts are flowing;
- data is processed accurately;
- no critical errors or spikes occur;
- integrations and suppliers function;
- backups and recovery mechanisms stand ready.

### 16.2. Heightened monitoring

During the initial window, intensify monitoring of:

- error rates, latency, and availability;
- failed logins or anomalous activity;
- authorization failures and unauthorized access;
- security alerts;
- configuration changes;
- data processing errors;
- integration failures;
- user feedback and support tickets.

Tie thresholds to owners and actions. Threshold breaches trigger investigation, traffic throttling, feature flags off, or planned rollback.

### 16.3. Post-release review

Reviews can assess whether:

- release criteria accurately predicted issues;
- bugs or incidents slipped past pre-release gates;
- automated controls worked effectively;
- exceptions remain necessary;
- rollback/restore worked;
- users and operations were adequately prepared;
- risks and docs need updates;
- lessons belong in standards and pipelines.

## 17. Release decision records and evidence

A release record must enable reconstructing the decision and identifying accountability.

Recommended fields:

| Field | Content |
|---|---|
| Release ID | Release identifier |
| Product / service | Product or service |
| Version / build | Version, commit, build ID |
| Artifact digest | Hash or artifact identifier where applicable |
| Environment | Target deployment environment |
| Scope / change | Scope and change summary |
| Risk classification | Release risk tier |
| Test evidence | Links to test results |
| Security / privacy review | Review outcomes and conditions |
| Compliance status | Obligations and status |
| Open findings | Open defects, vulnerabilities, and exceptions |
| Residual risk | Residual risk assessment |
| Risk acceptance | Decision and approver if any |
| Operational readiness | Operations sign-off |
| Rollback / recovery | Plan and triggers |
| Decision | Go / Conditional Go / Hold / No-Go |
| Approver | Approver and timestamp |
| Conditions | Conditions, owners, and deadlines |
| Deployment record | Deployment logs and operator |
| Post-release result | Post-release verification outcome |
| Evidence location | Repository and access permissions |

### 17.1. Sample release approval record

~~~text
Release ID:
Product / service:
Version / commit / build:
Artifact digest:
Target environment:
Release scope:
Change request:
Risk classification:
Business owner / product owner:
Release manager:
Test summary:
Security review:
Privacy / compliance review:
Open defects / vulnerabilities:
Supplier / dependency status:
Operational readiness:
Residual risks:
Risk acceptance reference:
Rollback / recovery plan:
Decision: Go / Conditional Go / Hold / Rework / No-Go / Escalate
Approver(s):
Decision date/time:
Conditions / owner / due date:
Deployment window:
Post-release verification:
Evidence repository:
~~~

### 17.2. Protecting records

Records may expose vulnerability details, configs, and sensitive data. Enforce access control, access logging, encryption where suitable, versioning, and retention limits. Never put passwords, tokens, private keys, or credentials into release packages.

## 18. Metrics for tracking release approval quality

Metrics help evaluate the process:

| Metric | Meaning |
|---|---|
| Approval coverage | Share of in-scope releases with approval records |
| Evidence completeness | Share of release packages with all mandatory evidence |
| Gate pass rate | Share of gates passing on first submission |
| Exception rate | Share of releases requiring exceptions |
| Overdue exceptions | Count of expired/overdue exceptions |
| Emergency release rate | Share of emergency releases |
| Change failure rate | Share of changes causing failures or rollbacks |
| Post-release incident rate | Share of releases causing incidents during monitoring window |
| Vulnerability escape rate | Critical flaws found post-release that should have been caught earlier |
| Rollback success rate | Share of rollbacks succeeding when triggered |
| Approval lead time | Time from complete dossier to decision |
| Reapproval rate | Share of releases needing re-approval due to scope/artifact shifts |

Do not optimize approval lead time by cutting necessary checks. Read metrics alongside risk levels, evidence quality, and operational outcomes.

## 19. Example: release approval for an API processing customer data

A team builds a new API letting partner apps query customer profile data. The API authenticates via tokens, returns several personal data fields, and runs in the cloud.

### 19.1. Change scope

- add endpoint and partner access permissions;
- modify response schema;
- update API gateway policy;
- add transaction logs and metrics;
- configure production secrets.

### 19.2. Risks to examine

| Risk ID | Scenario | Controls / evidence |
|---|---|---|
| R-01 | Tokens could access data beyond partner scope | Scope authorization tests, API tests, policy review |
| R-02 | Responses could contain unnecessary data fields | Data minimization review, schema diff |
| R-03 | Secrets could leak in the pipeline | Secret scanning, vault config, access logs |
| R-04 | Logs could record personal data beyond need | Logging review, sample log inspection |
| R-05 | Gateway failures could disrupt the API | Load tests, monitoring, rollback plan |

### 19.3. Readiness evidence

The team supplies:

- commit/build ID and artifact digest;
- code review and test reports;
- SAST, SCA, DAST, and API authorization test results;
- privacy review of returned fields;
- confirmation secrets reside in a vault;
- rate limit and logging configurations;
- runbooks, dashboards, and alerts;
- rollback and post-release check plans.

### 19.4. Decision

Suppose functional and security tests pass, yet review spots logs recording an unnecessary personal data field. The product owner and privacy owner require stripping that field before release. When a new build is created, impacted checks must re-run and the new artifact verified. Never approve the old build assuming the logging fix will not affect the decision.

### 19.5. Post-release

Operations verifies the API runs the exact digest, logs omit the removed field, rate limits work, and no abnormal errors appear. The release manager updates results and closes conditions once evidence is logged.

## 20. Example: emergency hotfix for an authentication vulnerability

A vulnerability is discovered in the authentication mechanism of a live service. Incident responders determine an emergency hotfix is needed to reduce exploitation risk.

The workflow may follow:

1. incident commander confirms response objective and blast radius;
2. engineering prepares a minimal hotfix and identifies the artifact;
3. security review evaluates the fix and regression risk;
4. QA runs targeted authentication, authorization, and related regression tests;
5. service owner confirms deployment window and monitoring;
6. emergency approval authority authorizes deployment;
7. deployment operator deploys per plan and retains logs;
8. operations verifies behavior, alerts, and errors;
9. team completes deferred tests and conducts post-review;
10. risk owner updates residual risk and closes exceptions with evidence.

If urgent danger prevents running full tests before deployment, record skipped checks, compensating controls, and the post-review deadline. Restrict this path strictly to emergency change policy scope.

## 21. Common mistakes

- **Approving by release calendar:** treating schedule as sufficient reason to release. Base decisions on criteria and evidence.
- **Vague approvals:** omitting build, artifact, or environment. Bind decisions to exact versions.
- **Relying solely on functional tests:** neglecting security, privacy, compliance, and operational readiness. Use multi-dimensional release packages.
- **Treating scanner runs as complete proof:** ignoring scope, false positives, and remediation outcomes. Assess result quality.
- **Skipping dependency checks:** shipping risky components or unknown sources. Enforce SCA, SBOM, and provenance controls.
- **Rebuilding after approval:** releasing a different artifact than the one tested. Verify digests and re-run affected checks.
- **Misauthorized risk acceptance:** unauthorized individuals accepting risks. Enforce authority matrices and escalation.
- **Abusing Conditional Go:** setting conditions without owners or deadlines. Require measurable conditions and triggers.
- **Paper-only rollbacks:** untested plans ignoring data and dependencies. Test recovery procedures.
- **Overlooking suppliers:** unready or unassessed dependent services. Verify SLAs, support, and third-party risks.
- **Turning emergency releases into shortcuts:** labeling routine changes urgent. Enforce strict triggers and mandatory post-reviews.
- **Ignoring post-approval changes:** reusing stale decisions after scope or artifact shifts. Trigger re-evaluation.
- **Skipping post-release verification:** assuming deployment success equals healthy operation. Run smoke tests, telemetry checks, and post-release reviews.
- **Failing to hand over risks:** closing projects while exceptions lack operational owners. Confirm handover.

## 22. Release approval checklist

Before submitting for approval:

- release ID, version, artifact, and environment are clear;
- change scope and linked requirements are recorded;
- risk classification and approval tier are identified;
- functional and regression testing are complete;
- security reviews and mandatory tests have evidence;
- privacy, data protection, and compliance are reviewed;
- open vulnerabilities and defects are triaged;
- dependencies, SBOM, and artifact provenance are checked where applicable;
- suppliers and dependencies are ready;
- runbooks, monitoring, support, and incident response are ready;
- backups, restores, rollbacks, and recovery plans are verified;
- residual risks and exceptions have owners, authority, and expirations;
- release package is complete and secured.

When deciding:

- approvers hold proper authority;
- Go/Hold/No-Go decision is explicit;
- attached conditions have owners, deadlines, and triggers;
- decision binds to a specific build and environment;
- disagreements and constraints are recorded;
- evidence is retained and traceable.

After release:

- verify running artifact and version;
- check smoke tests and critical functions;
- monitor logs, metrics, alerts, and errors;
- verify release conditions are fulfilled;
- trigger rollback/incident response if needed;
- update risk registers and release records;
- conduct post-release review and capture lessons learned.

## 23. Release decision report template

~~~text
Release ID:
Product / service:
Version / commit / build:
Artifact digest:
Target environment:
Release scope:
Change request:
Risk classification:
Business impact:
Test results:
Security review:
Privacy / compliance review:
Open defects / vulnerabilities:
Supplier / dependency readiness:
Operational readiness:
Residual risk:
Risk acceptance reference:
Rollback / recovery plan:
Decision: Go / Conditional Go / Hold / Rework / No-Go / Escalate
Approver and authority:
Decision timestamp:
Conditions / owner / due date:
Deployment owner and window:
Post-release verification:
Evidence repository:
~~~

Tailor this template to organizational policies, authority matrices, and change systems. Details must accurately reflect state at the time of decision.

## 24. Release approval quality check questions

1. Does the decision bind to the exact release ID, build, artifact, and environment?
2. Are change scope and risk level clearly defined?
3. Are release criteria pre-defined and testable?
4. Do test results cover requirements and changes?
5. Are security, privacy, compliance, and supplier reviews complete?
6. Are open vulnerabilities, defects, and exceptions properly evaluated?
7. Are artifact provenance and integrity verifiable?
8. Are proposers, verifiers, deployers, and approvers separated?
9. Is residual risk evaluated and accepted under proper authority?
10. Are any mandatory obligations unmet or unclear?
11. Are runbooks, monitoring, support, and incident response ready?
12. Are backups, restores, rollbacks, and halt conditions feasible?
13. Does Conditional Go specify clear conditions, owners, deadlines, and triggers?
14. Are post-approval changes re-evaluated?
15. Are decisions and evidence stored for traceability?
16. Are post-release verification, monitoring, and review planned?

If any critical item lacks an answer or evidence, keep the status on Hold or Escalate until resolved by the appropriate authority.

## Conclusion

Release approval is the governance decision permitting a specific version to enter service based on evidence of quality, information security, privacy, compliance, and operability. Effective processes clarify roles and authorities, classify releases by risk, enforce security gates, verify artifacts and release packages, evaluate residual risk, choose Go/Hold/No-Go, and prepare deployment, rollback, and post-release monitoring. Exceptions must have rationale, accountable owners, and expirations; emergency releases require post-hoc review. When decisions bind to exact versions, evidence, and accountable approvers, organizations can release under control and demonstrate how risks were governed.
