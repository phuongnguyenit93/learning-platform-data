# Using Frameworks to Build an Improvement Roadmap

> **Chapter:** Frameworks and Standards  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Select frameworks, standards, legal requirements, and policies suited to context rather than applying an identical checklist to every organization.
2. Build an evidence-based current-state baseline, establish Current/Target Profiles, and analyze gaps tied to personal data impacts.
3. Prioritize improvement initiatives based on risk to individuals, obligations, dependencies, cost, capacity, and feasibility.
4. Translate gaps into a roadmap with desired outcomes, owners, timelines, resources, dependencies, metrics, and acceptance evidence.
5. Organize phased rollouts, control changes, track benefits, and update the roadmap when purposes, data, technologies, or requirements change.
6. Avoid common pitfalls such as chasing certificates, merely counting completed checklists, or accepting high risks solely due to budget constraints.

## 1. Why Use Frameworks to Build a Roadmap?

Organizations frequently juggle multiple requirements at once: internal policies, customer contracts, statutory obligations, security guidance, data processing workflows, industry standards, and user expectations. Turning everything into an unstructured to-do list easily causes teams to chase paperwork, duplicate controls, or spend effort on easy tasks that barely reduce risk.

**Frameworks give organizations a shared structure to assess current state, define targets, and sequence improvements.** They do not replace understanding data, affected people, or legal obligations. A sound roadmap must connect:

> **Processing purpose and context** → **risks to individuals** → **desired control outcomes** → **gaps** → **improvement initiatives** → **effectiveness evidence**.

Example: a learning platform discovers student profiles are sent to analytics without an approved event/field catalog. Rather than setting a vague goal to “upgrade privacy”, the roadmap can include inventorying events, defining purposes and recipients, stripping unneeded fields, implementing schema allowlists, running canary data tests, and verifying vendor retention. Measurable outcome: emitted events contain only approved fields, sensitive fields never appear at vendors, and deletion requests produce execution evidence.

## 2. Start with Business Goals and Impacts on Individuals

A roadmap should not begin with “which framework do we want to achieve?”. Start with why the organization processes data, who is affected, what upcoming changes are planned, and what could cause harm.

### 2.1. Defining Context

Record at a minimum:

- Products, services, processes, data categories, and data subject groups in scope.
- Purposes, processing bases, relevant choices/notices, and legal/contractual obligations to satisfy.
- Data sources, systems, APIs, mobile/web SDKs, stores, logs, backups, vendors, and cross-border flows if any.
- Scale, frequency, granularity, retention periods, and data linkability/inference potential.
- Vulnerable groups: children, individuals needing support, people reliant on essential services, or those at risk of surveillance.
- Planned changes: new products, AI models, analytics, vendors, markets, regions, architectures, or monetization models.

### 2.2. Translating Risks into Desired Outcomes

| Risk / Current Condition | Verifiable Desired Outcome |
| --- | --- |
| Unknown which fields SDKs transmit | Endpoint/event/field/recipient inventory and actual request evidence exist |
| Collecting precise location when approximate suffices | Each feature accesses only needed precision and timing; suitable alternatives exist |
| Deletion requests only update the primary database | Workflows track execution across in-scope stores and recipients |
| Support staff view overly broad records | Permissions scoped by duty, tenant, and resource; access audit logs exist |
| Test data copied uncontrolled from production | Non-production uses synthetic data; exceptions carry approved assessment and safeguards |
| DPIA conducted after deployment | Potentially high-risk changes are screened/assessed prior to processing real data |

Do not use “100% framework completion” as the ultimate outcome. Outcomes must state **what changes in how data is processed and how impacts on individuals decrease**.

## 3. Selecting Frameworks and Reference Criteria

No single framework solves every need. Pick tools according to the questions to answer and real requirements.

| Tool Group | Role in Roadmap | Notes on Usage |
| --- | --- | --- |
| **NIST Privacy Framework** | Structures privacy risk management via Core, Profiles, and Implementation Tiers | Voluntary tool; verify version and scope |
| **NIST Cybersecurity Framework** | Adds system/information protection and governance perspective | Does not replace impact assessments of data processing purposes and activities |
| **ISO/IEC 27701** | Privacy information management system (PIMS) and related duties | Verify edition, certification/assessment scope, and specific applicability |
| **ISO/IEC 27001 and related security controls** | Information security management supporting data and system protection | Does not independently prove privacy duties like transparency, purpose, or subject rights |
| **ISO/IEC 29100** | Privacy terminology and principles framework | Useful as conceptual foundation and policy benchmark |
| **Applicable laws and regulations** | Define mandatory obligations by context, country, subjects, and processing | Must be identified and updated by Legal/Privacy; never replaced by voluntary frameworks |
| **Contracts and customer commitments** | Set specific duties on processing, security, retention, deletion, and audits | Must identify accountable owners and verification methods |
| **Internal policies** | Turn requirements into internal processes, standards, and duties | Must bind owners, evidence, and exception handling |

### 3.1. Using One Primary Framework with Supplemental Mappings

A practical method is choosing **one primary framework** to govern the roadmap, then mapping laws, standards, contracts, and policies into corresponding outcomes. For instance, an organization uses the NIST Privacy Framework to build Current/Target Profiles while laws and contracts supply mandatory criteria to meet.

There is no need to spin up separate initiatives per standard if a single control meets multiple requirements. For example, a data inventory can support NIST Identify-P, internal policy inventory rules, and statutory accountability obligations. Yet mappings must prove **the same control truly fulfills each requirement's substance**, not merely share similar names.

### 3.2. Do Not Confuse a Framework Roadmap with a Certification Program

An improvement roadmap aims to reduce risk and build real capability. Certification/conformity programs carry distinct criteria and scope. If pursuing certification, include audit readiness items in the roadmap, yet remember:

- Certification does not automatically prove every feature, vendor, and dataset is in scope.
- Holding a certificate does not replace legal duties or obligations toward individuals.
- Some controls must run immediately to prevent harm rather than waiting for audit cycles.
- Do not claim conformity until meeting corresponding evaluation rules and scope.

## 4. Establishing a Baseline: Understanding Actual State

A baseline is an evidence-backed description of how the organization operates at a point in time. It grounds gap identification; if the baseline rests on self-attestation or stale docs, the roadmap will misprioritize.

### 4.1. Combining Multiple Sources

| Source | What It Reveals | How to Verify |
| --- | --- | --- |
| Data inventory / RoPA / data flows | Data, purposes, systems, recipients | Reconcile APIs, databases, events, and real requests |
| Policies and procedures | Intended management practices | Sample transactions and interview operators |
| Configurations and IaC | Declared technical baselines | Inspect runtime, cloud consoles, remote flags, and drift |
| Logs/audit trails | Access, change, and processing events | Verify coverage, retention, and integrity |
| Data rights tickets | Access, correction, deletion, objection handling | Check end-to-end across systems and recipients |
| DPIA/PIA and risk registers | Impact scenarios, decisions, and safeguards | Confirm actions deployed and test effectiveness |
| Contracts/vendor evidence | Recipient obligations and commitments | Cross-check configs and data vendors actually receive |
| Complaints/incidents | Signs of realized impacts or gaps | Analyze root causes, scope, and closed actions |
| User research/feedback | Expectations, friction, and individual experiences | Protect participant data and seek underrepresented voices |

### 4.2. Scoring Status Based on Evidence

A simple internal scale can be used:

| Status | Interpretation | Typical Evidence |
| --- | --- | --- |
| **Not started** | Control undefined or undesigned | No owner, process, or configuration |
| **Designed** | Requirements and plans exist, not fully deployed | Policy, design, tickets, and owner |
| **Implemented** | Control exists within a defined part/scope | Config, workflow, role, or API |
| **Verified** | Effectiveness test evidence exists in real operations | Runtime tests, sample transactions, canaries, and logs |
| **Monitored/improved** | Measured, drift-detected, and periodically improved | Metrics, reviews, CAPA, and re-tests |

This is an internal tracking scale, **not the official NIST Tier definitions**. Do not automatically map a single status to Tier 1/2/3/4. Implementation Tiers describe overall organizational risk governance; multiple facets and context must be examined.

### 4.3. Explicitly Record Unknowns

If the organization does not know which identifiers an SDK sends or how long a vendor retains logs, status should be “no evidence/unverified”, not “compliant”. Visibility gaps can be top-priority initiatives because not knowing where data resides undermines rights fulfillment, incident investigation, and impact assessment.

## 5. Building Current Profile and Target Profile

In the NIST Privacy Framework, Profiles select Core outcomes matching goals and context. Roadmaps typically move from a **Current Profile** to defining a **Target Profile**.

### 5.1. Current Profile

The Current Profile answers: “Where does the organization stand today?”. For each relevant outcome, record:

- Status, scope, and inspected products/systems.
- Owners and existing controls.
- Evidence, timestamps, frequency, and reliability.
- Exceptions, vendor dependencies, and uncovered systems.
- Impacts/risks to individuals if controls are ineffective.

For example, “having a deletion procedure” is not enough. Know how far it covers the primary DB, data warehouse, logs, caches, backups, and third parties; whether completion metrics, failure rates, and sample checks exist.

### 5.2. Target Profile

The Target Profile describes desired outcomes within an appropriate timeframe. Not every outcome needs equal priority or simultaneous rollout.

Example targets for an education platform:

- Student data inventory and recipients verified against runtime.
- Analytics data contains only purposeful, approved events/fields.
- Access permissions segregated by field, tenant, role, and record.
- Deletion/correction requests tracked across in-scope systems and vendors.
- Changes to SDKs, analytics models, and processing purposes trigger pre-release privacy reviews.

### 5.3. Gap Map

| Desired Outcome | Current State | Target State | Gap |
| --- | --- | --- | --- |
| Data inventory | System list, missing SDKs and exports | Has flows, fields, purposes, recipients, and regions | Missing runtime checks and owners for some events |
| Minimization | APIs return entire profile objects | Schema allowlists and minimal payloads | Missing contract tests and field reviews |
| Deletion rights | Deletes primary DB, untracked at vendors | Tracks all in-scope stores/recipients | Missing deletion workflow and vendor evidence |
| Governance | Product self-approves SDK changes | Cross-functional review with risk criteria | Missing change triggers, approvers, and release gates |
| Monitoring | Annual manual review | Drift detection and periodic tests | Missing metrics and out-of-baseline alerts |

Gaps must tie to **root causes**, not just symptoms. “Missing vendor deletion test” might stem from missing inventory, contracts lacking support clauses, APIs lacking traceable IDs, or missing owners; each root cause demands different actions.

## 6. Prioritizing Initiatives by Risk and Value

Do not prioritize solely by ease of implementation, low cost, or number of Subcategories checked off. The central criterion is **reducing risk to individuals and fulfilling obligations**, followed by dependencies and execution feasibility.

### 6.1. Prioritization Factors

| Factor | Question |
| --- | --- |
| Impact on individuals | What are severity, likelihood, vulnerable groups, and long-term consequences? |
| Obligations | Are there statutory, contractual, or committed requirements with hard deadlines? |
| Likelihood/exposure | Is data actively over-collected/shared or already showing drift? |
| Scope and blast radius | How many systems, tenants, vendors, individuals, and copies are affected? |
| Urgency | Must ongoing exposure be stopped immediately or before a launch milestone? |
| Dependencies | Does this work unlock multiple other controls? |
| Feasibility | Are owners, skills, access, resources, and deployment windows available? |
| Cost/opportunity | What is the impact on operations, service quality, UX, and budget? |
| Effectiveness proof | Can risk reduction be measured or tested? |

### 6.2. Operational Priority Tiers

- **P0 — Immediate harm prevention:** sensitive/children's data publicly exposed, active wrongful sharing, cross-tenant API leaks, or urgent safety threats. Isolate and run incident response immediately.
- **P1 — Severe gaps / urgent obligations:** controls missing deadline-bound rules, broken rights execution, missing basis/safeguards for high-risk processing. Needs senior owner and prioritized plan.
- **P2 — Risk-reducing foundations:** inventory, schema allowlists, vendor governance, retention, IAM, DPIA triggers, release gates, and monitoring lowering broad risks.
- **P3 — Optimization and maturity:** automation, dashboards, better transparency UX, and continuous improvement once baseline controls suffice.

This is an illustrative internal scale. Never use P2/P3 to delay mandatory duties or severe hazards; priority must reflect laws, context, and relevant authorities.

### 6.3. Explainable Decision Matrix

A practical approach scores factors individually rather than only multiplying into one aggregate number:

| Initiative | Impact/Urgency | Obligations | Dependencies | Effort | Direction |
| --- | --- | --- | --- | --- | --- |
| Close public endpoint exposing personal data | Very high | Potentially urgent | Low | Low/medium | Remediate immediately |
| Build SDK and event inventory | High if sharing out of scope | Context-dependent | High | Medium | Prioritize early, unlocks downstream work |
| Automate maturity dashboard | Low without trusted baseline | Usually low | Medium | Medium/high | Defer until baseline and essential controls exist |
| Design end-to-end deletion workflow | High for subject rights and retention | Potentially mandatory | High | High | Break into verifiable milestones |

If using scoring models, document formulas, weights, assumptions, and never let a severe safety risk be “offset” by low cost or ease. Qualitative analysis and authorized human decisions remain essential.

## 7. Turning Gaps into Initiatives and Work Packages

A large gap rarely fits inside one ticket. Break it into initiatives with measurable outcomes and work packages small enough to own, build, and accept.

### 7.1. Initiative Description Template

| Field | Content |
| --- | --- |
| ID/name | Traceable, tied to desired outcome |
| Problem/risk | Gap and impact on individuals |
| Desired outcome | What changes upon completion |
| Scope | Products, data, tenants, systems, and recipients |
| Owner/accountable | Ultimately accountable person and executing team |
| Deliverables | Designs, workflows, configs, APIs, tests, reports |
| Dependencies | Inventories, contracts, migrations, vendors, architecture, or approvals |
| Milestones | Milestones and definition of done |
| Resources | Skills, budget, tools, time, and operational capacity |
| KPI/KRI | Outcome metrics and risk indicators |
| Evidence/acceptance | Tests, output artifacts, and verifier |
| Residual risk | Remaining risk, exceptions, and required decisions |

### 7.2. Writing Outcome-Based Acceptance Criteria

**Unclear goal:** “Improve consent management workflow.”

**Testable goal:** “For tracking purposes requiring prior choice under applicable policy, web/mobile/server-side requests must not fire before a valid choice; opting out/withdrawing must halt further emission across inventoried points, and canary test suites verify zero in-scope events appear in logs/analytics after opt-out state.”

Good criteria specify **subjects, states, scope, outcomes, and evidence**. They should not stop at finishing documentation or shipping a UI button.

## 8. Sequencing and Dependencies Among Initiatives

A roadmap is not a task list sorted by start date. Many initiatives depend on data, permissions, contracts, or other foundational platforms.

~~~mermaid
flowchart TD
    A["Data and recipient inventory"] --> B["Classification, purposes, and owners"]
    B --> C["Schema allowlists and minimization"]
    B --> D["Retention register and deletion workflow"]
    B --> E["Vendor governance and contracts"]
    C --> F["Contract tests / network canaries"]
    E --> D
    D --> G["Access, deletion, and vendor testing"]
    F --> H["Release gates and drift monitoring"]
    G --> H
    H --> I["Updated Profiles and effectiveness measurement"]
~~~

For instance, building a deletion workflow is hard without knowing where data is copied. Restricting events is hard without SDK and purpose inventories. Automating controls is hard when criteria remain vague. Roadmaps should invest in **shared foundations** ahead of or alongside immediate harm prevention.

### 8.1. Avoiding False Dependencies

Not everything must wait for an organization-wide inventory. If an API is leaking children's location data, stop it right away while inventorying continues. Scope incrementally by product/flow while keeping urgent containment independent from long-term programs.

## 9. Phasing the Roadmap

Roadmaps are easier to manage when phased by **outcomes and dependencies** rather than sliced evenly by calendar quarters.

| Phase | Objective | Example Deliverables |
| --- | --- | --- |
| **0. Stop harm & set governance** | Resolve urgent risks, establish owners and decision rights | Isolate broken flows, assign sponsors/owners, risk register, prioritization rules |
| **1. Understand current state** | Know data, purposes, recipients, and controls | Inventories, data flows, vendor lists, Current Profile, baseline evidence |
| **2. Foundational controls** | Curb collection/sharing, enforce rights and retention | Schema allowlists, appropriate consent/state controls, IAM, deletion workflows, retention register |
| **3. Integrate into product lifecycle** | Embed privacy into design/release/change | DPIA triggers, privacy reviews, CI gates, SDK/vendor reviews, test matrices |
| **4. Measure & improve** | Monitor drift, prove effectiveness, and refresh targets | KPIs/KRIs, sampling, audits, CAPAs, updated Target Profile |

Do not apply these phases rigidly. Deadline-bound obligations, active incidents, or vulnerable groups may require action before broad inventorying finishes. Each phase should include checkpoints to adjust based on evidence.

### 9.1. Condensed Timeline Example

~~~text
Month 1
  - Halt improper sharing flows and assign accountable owners
  - Select pilot scope, criteria, and risk baseline

Months 2-3
  - Inventory pilot data/SDKs/vendors
  - Build Current Profile and define Target Profile
  - Start high-priority minimization, access, and retention gaps

Months 4-6
  - Implement schema/consent/access/deletion across workstreams
  - Test canaries, vendors, queues, backups, and subject rights
  - Add privacy reviews into release workflows

Months 7-9
  - Expand to next products/flows
  - Operationalize drift monitoring, audits, and CAPAs
  - Re-assess residual risks and Target Profile
~~~

This illustrates pacing, not a universal schedule. Real durations depend on scope, system count, capacity, contracts, statutory mandates, and risk levels.

## 10. Roadmap Governance and Accountability

A privacy roadmap is cross-functional work. Leaving it solely with a Privacy Office leaves many technical and business controls without execution owners.

| Role | Responsibility in Roadmap |
| --- | --- |
| **Executive sponsor** | Sets direction, funds resources, and decides priorities/risks within authority |
| **Privacy lead / DPO or appropriate point** | Coordinates domain expertise, obligations, impacts, DPIAs/PIAs, and outcome tracking |
| **Product owner** | Translates requirements into product behavior and transparent UX |
| **Engineering / SRE / Data** | Implements APIs, schemas, IAM, logs, retention, deletion, lineage, and tests |
| **Security** | Supports data protection, identity, encryption, monitoring, and incident response |
| **Legal / Compliance** | Identifies applicable laws, contracts, transfers, timelines, and duties |
| **Procurement / Vendor owner** | Vets vendors, terms, subprocessors, evidence, and audit rights |
| **Internal audit / Risk** | Independently assesses conformity, inspects evidence, tracks findings |
| **Data subject support / Customer care** | Logs individual needs, friction, and feedback; operates rights channels |

A simple RACI defines:

- **R (Responsible):** team directly executing the work package.
- **A (Accountable):** single owner ultimately answerable for the outcome.
- **C (Consulted):** teams consulted before decisions.
- **I (Informed):** groups kept updated.

Avoid assigning multiple Accountable owners to one initiative without conflict resolution rules. Auditors verify independently rather than owning implementation and self-closing findings.

## 11. KPIs, KRIs, and Value Evidence

Metrics should reflect **data protection and individual rights outcomes**, not just counts of completed activities.

| Metric | Type | Meaning | Pitfall to Avoid |
| --- | --- | --- | --- |
| % of data flows with verified owner, purpose, and recipients | KPI | Quality inventory coverage | Counting stale records imported from old docs |
| % of APIs/events complying with schema allowlists | KPI | Minimization effectiveness | Testing only one endpoint or skipping SDK metadata |
| % of rights requests completed end-to-end per workflow | KPI | Rights execution capability | Marking complete after only primary DB deletion |
| Count of flows sending to out-of-allowlist endpoints/vendors | KRI | Uncontrolled sharing risk | Reporting zero without network observability |
| Count of overdue data copies | KRI | Retention risk | Scanning databases while ignoring logs/backups/vendors |
| % of CAPAs passing re-test | KPI | Remediation effectiveness | Closing tickets on verbal promises |
| Count of privacy incidents/near-misses by impact | KRI | Operational risk signals | Incentivizing under-reporting to keep numbers low |
| % of high-risk changes reviewed pre-release | KPI | Privacy by Design integration | Counting reviews after real data was already processed |
| Notice and choice comprehension rates via user research | KPI | Understandable transparency | Measuring only clicks or banner impressions |

### 11.1. Combining Quantitative Metrics with Qualitative Evidence

A drop in deletion requests might stem from UX hiding the feature rather than better rights fulfillment. High consent rates might reflect coercive UI. Low incident counts might reflect poor detection or missing reporting channels.

Combine numbers with testing, audits, user feedback, UX reviews, vendor checks, and root-cause analyses. When presenting to leadership, highlight **reduced consequences, protected groups, residual risks, and evidence limits**.

## 12. Tracking Changes and Updating the Roadmap

A roadmap is never write-once. Any change altering purposes, data types, scale, recipients, processing locations, or model capabilities can alter risk.

### 12.1. Re-Evaluation Triggers

- New features collecting sensitive data, children's data, or precise location.
- Adding SDKs, APIs, vendors, subprocessors, AI models, or profiling.
- Using data for new purposes, changing processing bases, or altering choices.
- Changing cloud/regions, amending contracts, or enabling remote support.
- Increasing retention, adding data lakes, exports, vector indices, or analytics pipelines.
- Incidents, complaints, audit results, drift detections, or overdue CAPAs.
- Changes in laws/contracts or new relevant guidance.

### 12.2. Change Management

For every change, document:

1. Affected data scope, individual groups, purposes, and recipients.
2. Related framework/Profile outcomes.
3. New risks and expected impacts on individuals.
4. Whether DPIA/PIA, vendor evaluation, legal review, or new notices are needed.
5. Roadmap initiatives to add, modify, or defer.
6. Decision-maker, acceptance evidence, and re-review date.

When severe threats emerge, isolate or mitigate immediately without waiting for the next scheduled roadmap update.

## 13. Practical Scenario: Privacy Roadmap for an Education Platform

An education platform processes student records, academic progress, parent details, interaction logs, and app events. It has a privacy policy, uses cloud/analytics vendors, and plans to launch an AI learning recommendation feature.

### 13.1. Assumed Current State

- Inventory lists primary databases and some APIs, missing mobile SDKs, log pipelines, exports, and planned vector indices.
- Some analytics events carry student IDs and class groups; full schema allowlists do not exist yet.
- Deletion requests handle primary accounts without tracking evidence at vendors and backups.
- AI DPIA has not been done; product is building a prototype.
- Teacher, parent, and support permissions remain overly broad on several screens.

### 13.2. Prioritizing by Impact

| Priority | Gap | Initiative | Output Evidence |
| --- | --- | --- | --- |
| P0/P1 | Sensitive student data potentially over-shared | Audit permissions, shut off unneeded flows, check tenant/resource | Cross-access tests, minimized logs, and endpoint inventory |
| P1 | Incomplete knowledge of SDKs/events/recipients | Complete data flows and vendor inventory | Network canaries, event schemas, owners, and purposes |
| P1 | AI risks unassessed before using real data | Screening/DPIA, provenance, minimization, and leak tests | Assessment records, dataset logs, decisions, and release gates |
| P1/P2 | Deletion rights not end-to-end | Deletion workflow tracking status per store/vendor | Synthetic request tests and recipient confirmation proof |
| P2 | Broad support staff access | Roles scoped by school/tenant/record and special access approvals | RACI, IAM configs, negative tests, and audit trails |
| P2 | No privacy drift monitoring | Monitor endpoints, fields, retention, and feature flags | Alerts, dashboards, and verification playbooks |

### 13.3. Phased Roadmap

**Wave 1 — Immediate risk reduction:** review access permissions, restrict high-risk events, strip unneeded sensitive fields, and assign owners.

**Wave 2 — Build data foundation:** inventory flows, SDKs, vendors, backups; define purposes, processing bases, retention, and data lineage.

**Wave 3 — Complete controls:** schema allowlists, tenant-scoped permissions, deletion workflows, vendor governance, and AI impact assessments.

**Wave 4 — Integrate and monitor:** release gates, canary testing, drift detection, audits, and CAPA re-testing.

### 13.4. Acceptance Criteria

- All pilot flows involving student data have verified owners, purposes, recipients, and fields.
- Zero out-of-allowlist events carrying student IDs or sensitive attributes reach analytics.
- Unauthorized users/staff cannot read records across schools, classes, or tenants.
- Synthetic deletion requests track across in-scope stores and recipients; exceptions are documented clearly.
- AI trains/runs strictly on datasets assessed for provenance, usage rights, minimization, and impacts; model tests check canary/output leakage.
- Remaining findings carry owners, deadlines, interim measures, and authorized decisions.

## 14. Common Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Starting with the goal “reach Tier 4” | Chases maturity labels instead of lowering real risk | Start from context, impacts, and desired outcomes |
| Applying every Subcategory equally | Bloated roadmap lacking focus and resources | Select by scope, risk, obligations, and dependencies |
| Relying only on self-assessment | Optimistic baseline lacking proof | Inspect runtime, transactions, audits, and user input |
| Multiple frameworks creating duplicate checklists | Delivery teams repeat work; hard to trace | Use mappings, shared controls, and separate criteria for distinct duties |
| Prioritizing easy tasks | Severe risks persist too long | Prioritize by individual impact and urgency |
| Using composite scores to mask high risks | Severe harm offset by low cost or low probability | Keep severity, likelihood, obligations, and decisions distinct |
| Counting issued policies as deployed | Zero proof controls work | Test design and operating effectiveness |
| Roadmaps without owners or resources | Initiatives stall | Assign A/R, capacity, budget, and milestones |
| Accepting internal risk to skip obligations | Can violate rights and applicable law | Separate risk acceptance from mandatory duties |
| Closing actions right after code merge | Ignores historical data, vendors, or secondary paths | Re-test end-to-end and handle copies |
| Failing to update when systems change | Profiles/roadmaps quickly go stale | Use change triggers and drift monitoring |

## 15. Checklist for Building an Improvement Roadmap

### Context and Baseline

- [ ] Defined product scope, processing activities, individual groups, and markets.
- [ ] Selected primary framework, edition, legal/contractual criteria, and needed mappings.
- [ ] Inventoried data, flows, vendors, logs, backups, retention, and access rights.
- [ ] Reconciled docs against runtime configurations and actual behavior.
- [ ] Recorded Current Profile, evidence, gaps, and unknowns.

### Prioritization and Roadmap Design

- [ ] Every gap has individual impact scenarios and risk levels.
- [ ] Urgent obligations and harm threats precede optimization work.
- [ ] Target Profile matches context without chasing Tier labels.
- [ ] Initiatives state outcomes, scope, owners, dependencies, deliverables, and resources.
- [ ] Roadmap includes milestones, checkpoints, KPIs/KRIs, acceptance criteria, and evidence.
- [ ] Foundational work and urgent harm reduction run in parallel when needed.

### Execution and Improvement

- [ ] Privacy is embedded into design, vendor onboarding, build, release, and change management.
- [ ] Tested permissions, minimization, sharing, retention, deletion, and recipients.
- [ ] CAPAs verified effective rather than merely closing tickets.
- [ ] Drift monitoring and re-assessment triggers exist.
- [ ] Risk acceptances/exceptions carry authority, rationale, expiry, and compensating controls.
- [ ] Affected individuals and their feedback are considered appropriately.
- [ ] Current/Target Profiles, roadmap, and risk register update with new evidence.

## 16. Key Takeaways

**Using frameworks to build an improvement roadmap turns privacy requirements and risks into actionable, measurable, and verifiable outcomes.** Frameworks supply a shared structure; the Current Profile shows actual state; the Target Profile defines what must be reached; gap analysis and prioritization direct resources toward highest-value controls.

A strong roadmap starts from **impacts on individuals**, respects legal/contractual obligations, defines clear owners and dependencies, breaks into phased milestones, measures effectiveness via evidence, and updates as context shifts. When executed this way, Privacy by Design becomes integral to product and operational decisions—protecting data across the full lifecycle rather than living solely in documentation.
