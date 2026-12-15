# Audit Scope: Defining Security Audit Scope for Evidence-Backed Conclusions

## 1. What Is Audit Scope?

**Audit scope** is the specification of **which subjects, activities, locations, time periods, and controls will be assessed**, along with **boundaries, applicability conditions, and out-of-scope exclusions**. It serves as the foundation for assessors to determine what evidence to collect, where to test, how to sample, and how far conclusions may legitimately extend.

In the **Audit and Evidence** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely to hold an audit on schedule. We must build an **evidence-based** way to evaluate whether a system meets security objectives: from risk analysis, requirements, and security controls through testing, auditing, finding remediation, and continuous assurance across development and operations.

A report stating "the system meets security requirements" after checking only a staging environment or a few cloud accounts is misleading. Conversely, a precisely stated scope produces useful claims:

> "Within the specified assessment period, access management and logging controls for the Order API service across the three listed production cloud accounts were examined according to the procedures and samples documented in the workpapers; this conclusion does not cover sandbox accounts, partner-operated payment services, or uninventoried resources."

This statement does not claim absolute security across the entire system. It defines the **subject, timeframe, controls, and limitations**, enabling readers to trace back to the evidence.

### After This Lesson, Learners Can

1. Distinguish **audit scope**, audit objectives, audit criteria, audit universe, audit period, evidence coverage, and audit samples.
2. Define boundaries across organization, business process, assets, identities, data, environments, geography, and third parties.
3. Use risk assessment and security requirements to choose meaningful scope rather than merely picking easy-to-test assets.
4. Map **risk → control → asset/process → test procedure → evidence** in a scope matrix.
5. Handle time periods, point-in-time reviews, design effectiveness, and operating effectiveness without overgeneralization.
6. Propose a sampling plan and document population size, exceptions, evidence limitations, and gaps.
7. Create an audit scope charter with owner, reviewer, approvals, change control, and reporting criteria.
8. Apply these practices to a multi-service cloud system and formulate assurance conclusions proportional to evidence.

**Lesson boundary:** focuses on defining and governing the scope of a security control audit/assessment. This is not a substitute for any specific audit standard, certification scheme, legal opinion, or contractual clause. Each engagement must follow approved criteria and independence requirements.

## 2. Distinguishing Scope, Objectives, Criteria, and Evidence

These terms frequently appear together yet perform distinct roles.

| Concept | Question to Answer | Example |
|---|---|---|
| **Audit universe** | What subjects *could* potentially be reviewed in the audit program? | Organization's applications, cloud accounts, personnel, vendors, data, and critical processes |
| **Audit scope** | Exactly which parts of the universe does **this** assessment include? | Order API and supporting resources in production across two regions |
| **Audit objective** | What does this assessment aim to verify? | Determine whether privileged access is properly granted/approved and reviewed |
| **Audit criteria** | Against what benchmarks is conformity or deviation decided? | Internal IAM Policy version X; applicable clauses in relevant contracts/standards |
| **Audit period** | What time window are conditions and activities evaluated over? | 2026-07-01 to 2026-09-30, or state at a specified point in time |
| **Population** | What is the complete set of eligible units within scope for testing? | 450 privileged access grant events during the period in selected accounts |
| **Sample** | Which units were actually tested and by what selection method? | 45 events chosen via the published sampling method |
| **Audit procedure/test** | What will the assessor do to collect and verify evidence? | Reconcile grant events, requester, approver, and effective policy |
| **Evidence** | What facts support or limit the conclusion? | Change tickets, cloud audit events, policy snapshots, review records |
| **Finding** | How are observed deviations, gaps, or insufficient evidence documented? | 4 events lacking approval or 1 account missing audit data |

**Audit objective does not replace scope:** "assess IAM" remains too vague because it omits whose IAM, which accounts, which timeframe, and which privileges. **Scope does not replace criteria:** "all production IAM" does not specify PASS/FAIL conditions. **Evidence does not dictate scope:** merely having logs for one account does not grant implicit authority to drop other in-scope accounts from assessment.

### 2.1. A Short Thinking Sequence

```text
Audit universe: What exists or falls under security responsibility?
       ↓
Risk and business objectives: What carries material impact?
       ↓
Scope: Which parts will we assess, and over what period?
       ↓
Criteria: Which controls and conformity conditions apply?
       ↓
Procedure and sampling: How will we observe, sample, and verify?
       ↓
Evidence: What data is collected, and is it reliable and complete?
       ↓
Conclusion: State findings strictly within verified boundaries.
```

Crucially, this is not strictly one-way: if a supporting service is discovered that was omitted from inventory, **revisit scope** before proceeding to conclusions.

## 3. Why Bad Scoping Ruins an Audit

Faulty scoping causes two opposite types of failure:

- **Too narrow relative to risk:** picking a simple service while omitting critical systems, admin rights, data replicas, or third-party accounts; the report lacks representativeness.
- **Too broad relative to auditability:** writing "all cloud" without inventory, access rights, timeframe, data, or procedures; assessors are forced into arbitrary sampling and cannot produce promised evidence.

Some consequences:

| Scoping Error | Risk |
|---|---|
| Selecting only assets with complete logs | Creates **selection bias**, hiding systems lacking telemetry |
| Omitting environment | Staging results are mistaken for production |
| Omitting timeframe | Today's snapshot is used to claim a control operated for six months |
| Ignoring service dependencies | API is tested, but privileged datastores, IdP, or CI/CD are ignored |
| Ignoring new cloud accounts/regions | Program reports "100%" while inventory is outdated |
| Missing denominator/sampling method | Results from 10 samples are extrapolated without basis to thousands of events |
| Conflating scope with exclusions | Assets are permanently omitted without business/risk owner awareness |
| Unclear approval authority | Scope gets altered after unfavorable findings appear |
| Omitting evidence limitations | Readers cannot judge trustworthiness or repeatability |

A good scope is **clear enough for someone else to reproduce the subject list and review period**, yet structured enough to record controlled changes as risks, data, or systems evolve.

## 4. Audit Types and Their Effect on Scope

**The same system can be examined under multiple objectives.** Do not rely on the audit type's name to infer full scope.

| Assessment Type | Typical Focus | Must Be Specified in Scope |
|---|---|---|
| **Internal security control audit** | Design and operation of controls per internal requirements | Org units, processes, control set, operating period, samples, and evidence |
| **Compliance/contract assessment** | Applicable standard, contract, or regulatory clauses | Version, legal entity/service scope, relevant systems, and period |
| **Technical configuration review** | Configuration posture of cloud, OS, IAM, encryption, network | Accounts, subscriptions, projects, resources, snapshot time, and rule versions |
| **Application security assessment** | Authentication, authorization, data flow, logging, secure SDLC | Applications, APIs, versions, environments, data classes, trust boundaries |
| **Cloud provider / third-party assurance review** | Provider-operated controls and customer dependencies | Purchased services, locations, period, third-party reports, and customer gaps |
| **Incident-driven review** | Failed or suspected bypassed controls during an incident | Incident scope, time window, affected identities/assets, evidence gaps |
| **Continuous controls monitoring** | Controls tested/monitored repeatedly over a period | Asset universe, detection rules, frequency, drift, validation, and coverage gaps |

**Audits are not penetration tests.** Penetration testing focuses on exploitability against authorized targets; audits can evaluate design, operational evidence, and governance across many control types. Pentest results may serve as an **evidence source**, but do not replace criteria for approvals, retention, reviews, or continuity.

**Audits are not certifications.** An internal review with an approved scope cannot issue formal certification claims or represent the compliance scope of an independent certification body.

## 5. Mandatory Dimensions When Defining Audit Scope

Instead of writing "audit system security," walk through multiple dimensions:

| Dimension | Scoping Questions | Example Assets/Units |
|---|---|---|
| **Organizational boundary** | Which legal entities, departments, product groups, or ops units? | Company A, e-commerce unit, platform ops team |
| **Business process** | What is the scope of the evaluated business process/activity? | Order intake, provisioning, deployment, data request handling |
| **Service/system** | Which apps, APIs, databases, infra systems, and integrations? | Order API, IdP, KMS, storage, CI/CD, SIEM |
| **Environment** | Production, staging, development, DR site, or sandbox? | Production cloud account, recovery staging |
| **Identity/role** | Which users, employees, service accounts, admins, and third-party identities? | Platform admin, workload role, CI deploy identity |
| **Information/data** | Which data, classification levels, flows, and replicas? | PII, transactions, object attachments, backups, audit logs |
| **Technical location** | Which cloud account/project/subscription, region, cluster, tenant, or network segment? | Accounts A/B, regions X/Y, orders namespace |
| **Control domain** | Which security objectives and controls need evaluation? | Access control, logging, encryption, vulnerability response |
| **Time** | Which operating period and which snapshot timestamp? | Q3/2026, configuration as of cut-off date |
| **Third parties** | Which providers, SaaS, subprocessors, outsourcers, or partners affect scope? | Payment provider, cloud storage vendor, external SOC |
| **Assets and population** | Is the full list of in-scope subjects reproducible? | 50 buckets, 200 privileged grants, 18 build pipelines |
| **Procedures and evidence** | Which evaluation methods, data sources, and limitations apply? | IAM policy snapshots, PR reviews, logs, sample tests |

Each dimension may have items marked **included, excluded, conditional, or pending identification**. For instance, "production only" leaves unclear whether a staging CI pipeline has permission to deploy to production: if it is a privileged path into production, treat it as a **supporting dependency** and decide how far to test it.

### 5.1. Do Not Confuse Network Boundaries with Control Scope

An IP range or cluster may be a technical boundary, yet fail to represent:

- APIs invoked through a SaaS identity provider and reverse proxy.
- CI/CD with permissions to modify cluster infrastructure.
- Data exported to object storage, analytics, or backups in another account.
- Administrators with permissions to grant roles across multiple regions.

To assess a control, trace **permission and data paths**, not just network addresses or server names.

### 5.2. Process Scope and Asset Scope Must Link Together

A "joiner/mover/leaver" process may span IdP, HR system, approval tickets, applications, and logs. Inspecting only current IdP state tests **active permissions at a point in time**, which is insufficient to conclude the entire provisioning/revocation process operated properly over the period. Conversely, reviewing only approval tickets without checking effective permissions fails to prove enforcement.

## 6. Start from Risks and Security Objectives

A **risk-based audit scope** prioritizes high-impact assets/processes, likely threat scenarios, incident history, recent changes, and controls with uncertain status. This is a reasoned selection process, not picking "where it is easiest to check."

### 6.1. Path from Risk to Audit Subjects

```mermaid
flowchart TD
    A["Business objectives & critical services"] --> B["Risk assessment / threat modeling"]
    B --> C["Security requirements and control set"]
    C --> D["Affected processes / assets / identities / data"]
    D --> E["Audit universe & inventory reconciliation"]
    E --> F["Risk-based scope decision"]
    F --> G["Audit procedures, evidence sources, sampling"]
    G --> H["Evidence quality & coverage review"]
    H --> I["Findings / limited assurance conclusion"]
    I --> J["Remediation and retest"]
    J --> B
```

For example, the risk of **unauthorized access to order data** leads to testing at least:

1. Identity and authorization on the API.
2. Related database, object storage, export, and service account permissions.
3. Access grant/revocation/re-review procedures during the period.
4. Audit logging sufficient to trace access and permission changes.
5. Paths from CI/CD, admins, and providers capable of modifying policies.

**Not everything must fit into one engagement** if resources or assessment goals are constrained; however, dependencies, selection rationale, risks of out-of-scope areas, and decision-makers must be documented.

### 6.2. Scoping Prioritization Matrix

| Factor | High-Priority Indicator | Verification Source |
|---|---|---|
| **Business criticality** | Service outage causes severe impact or strict contractual obligations | BIA, business owner |
| **Data sensitivity** | Contains personal data, trade secrets, credentials, audit evidence | Data classification, inventory |
| **Threat exposure** | Internet-facing, external integrations, broad admin access | Architecture, IAM, vulnerability/threat data |
| **Control uncertainty** | Not recently audited, many exceptions, drift, coverage gaps | Prior audits, change logs, telemetry |
| **Change intensity** | Recent migration, IAM refactor, new cloud region, vendor, or CI | Change records, deployment history |
| **Incident history** | Prior compromise, near miss, or control failure | IR findings, postmortems |
| **Assurance obligations** | Applicable contractual/regulatory/board requirements | Approved obligation mapping |

Organizations may assign weights to allocate resources, but must **disclose assumptions and approval authority**. Never infer "low risk" for an asset solely from the absence of alerts: the system may lack logging, meaning there is no evidence to evaluate.

### 6.3. Do Not Tailor Scope to Dodge Findings

If a production account lacks scanner permissions, record an **evidence access limitation** and either fix access or amend scope with proper approval. Never drop that account from scope and report 100% compliance. Similarly, if a new critical application is discovered during the period, assess its impact on scope and assurance claims instead of ignoring it because it was absent from the initial list.

## 7. Audit Universe and Accurate Subject Inventory

The **audit universe** is the full set of subjects potentially subject to audit within the program. For security control audits, it must connect to **asset inventory, service catalog, process inventory, and data flows**, not just a host list.

### 7.1. Useful Inventory Sources

- Service catalog / CMDB: services, business owners, system owners, criticality.
- Cloud inventories by organization/account/subscription/project and region.
- IAM/IdP directories: employees, service principals, privileged roles, trust relationships.
- Source control and CI/CD pipelines: pipelines capable of building/deploying to production.
- Kubernetes namespaces, clusters, node pools, managed services, storage/backups.
- Data catalog, retention policies, data-flow mappings, and data classification.
- Third-party register: SaaS, vendors, processors, contracts, and owners.
- Prior audits, incidents, vulnerabilities, exceptions, and remediation trackers.

These are **reconciliation sources**, not authorization to read arbitrary files outside granted permissions; auditors require proper access and security controls.

### 7.2. Reconciliation Exposes Missing Pieces

Suppose the service catalog lists 8 production services, cloud inventory shows 11 workload groups, CI/CD records 2 new pipelines, yet the scope document lists only 7 services. Do not default to assuming 7 is the true universe. Steps needed:

1. Define the counting unit (service, workload, account, or pipeline).
2. Identify owner, environment, data, permissions, and relationships among entities.
3. Account for new, duplicate, decommissioned, or out-of-entity items.
4. Freeze a timestamped, versioned **population/scope snapshot**.
5. Record unidentified items or uninspectable subjects as **coverage gaps**.

In cloud environments, asset inventory shifts rapidly. A three-month audit period must determine whether **newly created/decommissioned assets** belong in the population, avoiding reliance solely on assets still alive on audit day while missing assets deleted mid-period.

### 7.3. Sample Scope Inventory Extract

| ID | Subject Type | Environment | Owner | Relevant Controls | Scope Decision |
|---|---|---|---|---|---|
| `SVC-ORDER` | Order API | Production | Order team | Access, logging, change control | Included |
| `DB-ORDER` | Managed database | Production | Data platform | Access, encryption, backup | Included |
| `CI-DEPLOY` | Build/deploy pipeline | Shared, production access | Platform | Privileged access, artifact integrity | Included dependency |
| `IDP-CORP` | Identity provider tenant | Shared | Identity team | User lifecycle, MFA, privileged roles | Included relevant controls |
| `PSP-EXT` | External payment SaaS | Third-party | Vendor owner | Supplier assurance, data flow | Boundary / indirect evidence |
| `LAB-SANDBOX` | Synthetic data | Development | Developer | Outside current objective | Excluded with rationale |

**Note:** A "Shared" resource may sit outside the product team yet remain **in scope** if it directly affects evaluated controls. Do not exclude identity, backup, or pipelines merely because they reside outside the application repository.

## 8. From Audit Objectives to Criteria and Control Matrix

Defining assets **without evaluation criteria** reduces results to subjective opinion. A Security Assurance audit requires a basis to compare observations against **security requirements and controls**.

### 8.1. Defining Criteria

**Audit criteria** can originate from:

- Organization-approved security policies, control standards, and risk appetite.
- Contractual clauses, customer assurance requirements, or applicable regulations.
- Baselines and technical standards: IAM, encryption, logging, configuration, patching, backup, monitoring.
- Obligations within approved assurance programs or development/operations procedures.
- Specific technical requirements derived from threat models and security objectives.

When using **ISO/IEC 27001, SOC 2 Trust Services Criteria, NIST SP 800-53, or another framework**, specify the **exact version and specific controls/criteria actually applied** in the engagement. Avoid vague statements like "per NIST/ISO" that imply every control in the framework is in scope. An organization may use a framework as a **reference source** without being certified or authorized to issue formal compliance reports.

### 8.2. Control Mapping Example

The IDs below are **created for this lesson**, not official clause identifiers:

| Risk | Control ID | Audit Objective | Population/Asset | Procedure | Evidence |
|---|---|---|---|---|---|
| Out-of-process privilege grant | `AUD-IAM-01` | Verify admin access has approval, review, and proper revocation | Production IAM identities and grants | Reconcile role snapshot and grant events with change approvals; sample across period | IAM export, audit events, approval tickets, review records |
| Public data storage | `AUD-DATA-02` | Verify no public access outside approved exceptions | Buckets containing internal data | Effective policy review, authorized canary test | Cloud config, resource policies, classification, test results |
| Untrusted artifact via CI/CD | `AUD-SDLC-03` | Verify build/deploy has review and artifact provenance | Pipelines with production permissions | Sample deployments, trace commit → build → image digest → runtime | PR approvals, build logs, signatures, deployed digests |
| Missing/unusable logs | `AUD-LOG-04` | Verify critical events are collected with proper retention | In-scope IAM and data access sources | Source config, canary event sample, pipeline query | Event IDs, parser status, destination/retention |
| Recovery misses targets | `AUD-DR-05` | Verify DR plan and restore/failover exercises are validated | Critical business process | Review BIA, exercise runs, RTO/RPO evidence, gap remediation | BIA, exercise evidence, transaction markers, sign-off |

Not every control requires the same evidence type. An **access approval process** typically requires samples across the full period; a **public access configuration snapshot** speaks primarily to the current point in time; concluding it was maintained all period requires change logs or sufficiently reliable periodic checks.

### 8.3. One Control Can Span Multiple Systems

**Control `AUD-IAM-01`** may encompass:

1. Business process defining requester and required access.
2. Ticket/approval workflow and separation of duties.
3. Cloud IAM API modifying permissions.
4. Periodic access review and revocation.
5. Audit logs tracing who granted, changed, or removed permissions.

Checking only current IAM assesses **permissions at snapshot time**, lacking basis to verify all grants in the period had proper approvals. Checking only tickets fails to verify permissions were enforced accurately. Scope must include both **control process and technical implementation** necessary for the objective.

## 9. Cloud, Microservices, and Shared Responsibility Boundaries

Modern systems rarely reside on one server owned by one team. A single business function may span APIs, managed databases, cloud IAM, KMS, container platforms, CI/CD, edge CDNs, and SaaS.

### 9.1. Map Trust Boundaries to Avoid Blind Spots

```mermaid
flowchart LR
    U["Customer"] --> CDN["CDN / API gateway"]
    CDN --> APP["Order service"]
    APP --> DB["Managed database"]
    APP --> OBJ["Object storage"]
    APP --> PSP["External payment provider"]
    APP --> IDP["Identity provider"]
    CI["CI/CD pipeline"] --> APP
    OPS["Cloud admins / service identities"] --> DB
    OPS --> OBJ
    KMS["KMS and secrets"] --> DB
    KMS --> OBJ
    APP --> LOG["Log pipeline / SIEM"]
    OBJ --> LOG
    IDP --> LOG
```

An audit of **order data access control** does not necessarily require auditing the entire cloud provider, but must decide:

- Which cloud identities, service roles, IAM policies, network paths, and key permissions can affect the data?
- Since CI/CD can deploy code or alter policies, which of its controls must be tested?
- Are backup copies, exports, data lakes, and analytics within the data protection objective?
- Which documents demonstrate provider-operated controls, and which controls remain customer responsibilities?
- If the API gateway or IdP is SaaS, where is the boundary between internal audit results and third-party assurance evidence?

### 9.2. Shared Responsibility Does Not Mean Dropping the Provider from Scope

For managed services, some controls are operated by the provider (physical datacenter security, hardware, part of availability). Others belong to the customer: **account access, resource policies, encryption choices, retention, audit configuration, application access logic**.

Scope must distinguish:

| Control Area | Likely Responsibility | Audit Approach |
|---|---|---|
| Datacenter physical security | Provider | Review authorized reports/attestations and verify matching scope |
| Bucket visibility and IAM | Customer | Inspect actual cloud resource configs, policies, and behavior |
| Key service underlying infrastructure | Provider | Review in-scope service documentation/assurance |
| Who can decrypt customer keys | Customer/shared | IAM/key policies, test principals, audit trail |
| Managed database patching | Provider/customer depending on model | Review service-specific obligations, patch settings/release evidence |
| Application authorization | Customer | Source/design review, API authorization tests, logs |

**A third-party report does not automatically turn the entire control PASS.** Verify whether the report covers the relevant **service, locations, period, and criteria**, and whether it specifies **complementary user entity controls**; customer-side controls must be tested with separate evidence.

### 9.3. Service Accounts and Shared Platforms

A shared cluster may host multiple services. Auditing permissions only inside the `orders` namespace may miss:

- Cluster-level admins modifying RBAC and admission policies.
- CI deploy identities with permissions across multiple namespaces.
- Node identities accessing cloud storage or secret managers.
- Central logging services lacking permission to collect events from an account.

Scope may include only **controls directly affecting the target service** rather than the entire platform. However, that decision must be justified via dependency graphs and control mapping.

## 10. Time Boundaries: Point-in-Time vs. Period of Operation

**Audit period** determines the required evidence type. Here a common reasoning error arises: **current configuration does not prove past behavior**.

### 10.1. Point-in-Time Versus Period-of-Time

| Assessment Mode | Question Asked | Evidence Example | Limitation |
|---|---|---|---|
| **Point-in-time** | At a specified timestamp, what is the design/config/control state? | IAM policy snapshot at `2026-09-30T23:59Z` | Does not prove continuous operation over the prior three months |
| **Period-of-time** | Over the selected interval, did the control operate as required? | Grant events, approvals, periodic reviews, and change/audit logs across the period | Requires complete population, retention, sampling, and evaluation method |
| **Continuous monitoring window** | Across what cycles were rules/configs/events observed, and how complete? | Scan runs, coverage records, drift events, exceptions | Automation can lose coverage or generate false positives |
| **Event-driven review** | When a specific event occurred, how did the control perform? | Incident logs, decision records, containment tests | Supports conclusions only for observed situations |

If the audit objective is **"access revocation on employee departure operated properly during Q3,"** inspecting an end-of-quarter IdP snapshot is insufficient: someone who left in July and was revoked in August will not appear in the end-of-quarter list, yet may still have violated revocation SLAs.

### 10.2. Design Effectiveness and Operating Effectiveness

**Design effectiveness** assesses whether a control, if executed as designed, reasonably achieves the objective: roles and responsibilities, policies, approval paths, detection rules, technical configuration.

**Operating effectiveness** assesses whether the control was **actually executed** as designed during the period: access reviewed across cycles, admin grants approved, backup restores rehearsed, vulnerabilities remediated on time.

A policy stating "all privileged grants require review" may be **sound in design** yet **ineffective in operation** if 20% of grants bypass approval. Conversely, a sample of properly approved grants does not prove the design covers service identities or grants made via another API path.

### 10.3. Cut-Off Dates and Mid-Period Asset Changes

At minimum, specify:

- `period_start`, `period_end`, and timezone.
- Snapshot cut-off timestamp for point-in-time checks.
- Assets created, decommissioned, or transferred between owners during the period.
- Mid-period policy version changes: which criteria govern which subperiod?
- Log retention limits and historical data availability.
- Audit start date, evidence collection date, and conclusion approval timestamp.

Do not apply a policy revision updated in October to judge all July activities without noting the criteria active then. If a policy legitimately changed, split into **subperiods** and apply the corresponding baseline to each segment.

## 11. Sampling: Population, Methods, and Generalization Limits

An audit rarely inspects 100% of events, assets, and tickets. **Sampling** allows reasonable resource allocation, provided the full population and selection method are known. Sampling cannot cure an inventory missing assets or biased source data exclusions.

### 11.1. Define Population Before Selecting a Sample

Example for control `AUD-IAM-01`:

> "Examine all effective admin privilege grant events in production cloud accounts A and B from 2026-07-01 00:00 UTC to 2026-09-30 23:59:59 UTC."

The population may include:

- Direct grants to users/service principals.
- Group membership additions creating effective privileged access.
- Role assignments or policy updates elevating privileges.
- Changes rolled back during the period (still events requiring evaluation).
- Automation and break-glass grants meeting the definition.

Pulling only tickets marked "Approved" yields a **biased population**: it omits grants lacking tickets—the exact deviation the audit needs to detect. Draw from **source-of-truth events or effective access change history**, then reconcile against approvals.

### 11.2. Sampling Approaches

| Method | Selection Approach | When Useful | Limitations |
|---|---|---|---|
| **Full population testing** | Test all items in scope | Automated rules, small population, critical control | Source/tool quality still must be verified |
| **Random sampling** | Randomly select from locked population | Reduce bias and support statistical inference when properly designed | Requires explicit method, size, assumptions, and probability |
| **Stratified sampling** | Divide by risk/period/group, then sample within strata | Different accounts/roles/months have distinct characteristics | Must track weights and avoid improper pooled reporting |
| **Judgmental/risk-based sampling** | Prioritize sensitive or anomalous grants | Deep-dive into high-risk items, uncover control failures | Cannot statistically extrapolate error rate to full population |
| **Systematic sampling** | Select at fixed intervals in an ordered list | Large population, repeatable rule | Can introduce bias if data is periodic |
| **Targeted exception testing** | Inspect all exceptions, special admins, or flagged events | Assess issue detection/resolution capability | Does not replace random sampling of the remainder |

A practical design may combine **100% inspection of break-glass grants** + **sampling of standard grants**, reporting the two result sets separately since their inference logic differs.

### 11.3. There Is No Universal Sample Size Formula

There is no "10% is enough" rule for every audit. Size depends on:

- Specific objective and compliance/assurance criteria.
- Population size and control execution frequency.
- Risk level or materiality of a deviation.
- Desired assurance level and statistical or professional-judgment methodology.
- Reliability of source inventory/evidence and prior-period results.
- Heterogeneity across accounts, time, privileges, and approvers.

If the engagement requires **estimating a deviation rate at a given confidence level**, someone versed in statistical sampling must design the selection and calculation; **never extrapolate the finding rate of a judgmental sample to the entire population**.

### 11.4. Example: 500 Grants and 50 Samples

Suppose two in-scope accounts had **500 privileged grant events in the period**; the auditor selects:

- 20 grants deemed especially risky: break-glass, off-hours production privilege changes, or permissions exceeding baseline.
- 30 grants randomly selected with recorded seed/method from the remaining 480 grants.

Testing finds **3 grants lacking approval in the 20 targeted samples** and **1 grant lacking approval in the 30 random samples**. The report must state clearly: **4 findings across 50 tested samples**, separating the two strata. Never claim "8% of all 500 grants were unapproved": the two parts had different selection probabilities, and targeted sampling precludes simple population-wide extrapolation.

### 11.5. Sampling Must Be Reproducible

Each sample should record:

```yaml
sample_id: IAM-GRANT-EXAMPLE-021
population_id: PROD-PRIV-GRANTS-Q3-2026
selection_method: stratified_risk_based
stratum: break_glass
source_event_id: evt-example-7819
account: example-production-a
event_time_utc: "2026-08-13T10:20:00Z"
control_id: AUD-IAM-01
test_status: pending
evidence_refs: []
```

The example above uses synthetic data. For real engagements, records must reference the locked population snapshot, selection method, event ID, test ID, outcome, and post-test evidence. If a random algorithm uses a seed, preserve the seed and method ID/version so others can verify it.

## 12. Scope and Evidence Access Rights

An audit scope may be theoretically sound yet **unexecutable** due to lack of evidence-collection permissions, expired logs, overly sensitive data, or vendor access restrictions. Assess **evidence feasibility** before finalizing audit commitments.

### 12.1. Evidence Source Matrix

| Control | Evidence Sources | Required Access | Limitations to Consider |
|---|---|---|---|
| IAM approvals | Ticketing + IAM audit + access reviews | Owner-approved read-only access | Tickets can be edited, events missing, or identity mapping wrong |
| Cloud exposure | Resource policies, IAM policies, cloud posture + canary | Config read and authorized test role | Scanner misses accounts; complex conditional policies |
| SDLC change control | Git, CI runs, deployment inventory, artifact registry | Read repo/release metadata | Mutable tags; build logs/attestations may expire |
| Logging | Source config, raw events, normalized events, SIEM | Query by source and period | Sampling, dropped events, ingestion delay |
| Encryption/KMS | Key/resource policies, backup restore records | Read-only KMS configs, limited test rights | Key ID alone does not prove decrypt works |
| Recovery | BIA, backup IDs, restore drills, security checks | Owner-approved evidence access | Backup job success does not prove restore |
| Third party | Provider reports/attestations, contracts, service configs | Contractual rights of review | Provider report may differ in scope, period, or criteria |

### 12.2. Is the Evidence Reliable Enough?

Evaluate:

1. **Source:** raw cloud event or cherry-picked screenshot? Can it reconcile with a system of record?
2. **Completeness:** events across which accounts/regions/periods; any missing events or log retention gaps?
3. **Authenticity and integrity:** ID, timestamp, source, collector identity, audit history, hashes where appropriate.
4. **Relevance:** does the artifact map to the right asset, control, policy revision, period, and sample?
5. **Consistency:** do approval ticket, effective cloud policy, and event outcome align?
6. **Independence:** is evidence self-declared by the auditee or verified from an inspectable source?
7. **Freshness:** does evidence still represent the evaluated configuration, or have material changes occurred?

**A JSON file or screenshot is not sufficient evidence** merely because it has the right filename. You must know where it came from, when it was collected, under what scope, and with which query conditions.

### 12.3. Least-Privilege Access for Auditors

Prefer approved read-only roles, separating collector and reviewer where appropriate. If **behavior testing** is needed, establish Rules of Engagement and canary data: do not read real customer documents, self-escalate privileges, disable monitoring, or delete backups just to test. Destructive or potentially disruptive actions require dedicated safety decisions and plans.

Where access is denied, record **scope limitation or insufficient evidence**—never mark PASS simply because a command returned `AccessDenied`.

## 13. Inclusions, Exclusions, Limitations, and Assumptions

A responsible scope states not only **what is tested** but also **what is not tested and why**.

### 13.1. Four Distinct Statuses

| Status | Meaning | Example |
|---|---|---|
| **Included** | Within test commitment; requires corresponding procedure/evidence | Order API production storage |
| **Excluded** | Omitted from scope with documented rationale and approval | Sandbox containing synthetic data, no prod impact |
| **Not applicable** | Control/criterion does not apply to asset per defined logic | DB encryption control on a DB-less service |
| **Scope limitation** | Subject that should be reviewed but cannot be adequately tested | Lack of permission to read audit events in one cloud account |

Occasionally there is a **pending scoping decision** while asset owner or dependency is unverified. Never silently treat pending as excluded.

**Excluded differs from not applicable:** a system may still belong to the organization yet be excluded from this engagement; a control may simply not apply to that system type. **Excluded differs from limitation:** an asset omitted by authorized decision is not the same as an auditor wanting to inspect it but being blocked by permissions or missing evidence.

### 13.2. Sample Exclusion Record

```yaml
exclusion_id: AUD-SCOPE-EX-004
candidate_asset: legacy-reporting-sandbox
environment: sandbox
scope_status: excluded
reason: "Synthetic dataset; no access to production identities or data"
related_controls: [AUD-IAM-01, AUD-DATA-02]
dependency_review:
  production_access: none_verified_for_scoping
  shared_identity: not_applicable_for_this_asset
owner: example-platform-owner
approved_by: example-audit-sponsor
review_trigger:
  - "Sandbox receives production data or privileged access"
  - "System changes owner or integration"
```

This is a scope-recording example, not real verification that the asset is isolated. A "sandbox" label alone is **not enough**: if it has production CI/CD permissions or real data, controls may belong in scope.

### 13.3. Handling Limitations Affecting Conclusions

Suppose the audit objective requires verifying logging across **10 production accounts**, yet only 8 accounts grant event-read access. Do not change the denominator to 8 and report 100%:

- Record **8/10 accounts inspectable**, 2 accounts lacking evidence.
- Assess risk and impact of those two accounts on the objective.
- Request the owner fix permissions/logging or approve a scope adjustment.
- State a bounded conclusion: "control verified across 8 accounts; no conclusion for the remaining 2 accounts."

If a limitation is severe, the overall conclusion may need qualification or **cannot be issued at the intended assurance level**. This decision must follow the applicable methodology/standard/contract, not creative wording designed to minimize findings.

## 14. Third-Party Scope and Provider-Dependent Controls

Most systems rely on SaaS, cloud providers, managed services, or outsourcers. Audit evidence may include third-party reports, avoiding two extremes: **ignoring providers completely** or **promising to directly inspect the provider's entire infrastructure without authority**.

### 14.1. Steps to Define the Boundary

1. Identify **provider services** used by the system and affected data/operations.
2. Record the **internal owner** managing the contract and third-party risk.
3. Determine actual **audit/evidence rights**: certification reports, contract clauses, security questionnaires, API configuration, customer-run tests.
4. Reconcile the provider's report against the engagement's **services, systems, locations, period, and control criteria**.
5. Identify **complementary controls** the customer must operate and how to test them.
6. Document missing evidence, carve-outs, subservice organizations, or scope mismatches where present.

### 14.2. Payment Partner Example

If Order API sends transaction data to a Payment Service Provider (PSP):

- Internal audit can test **authentication, API credential management, request signing, error handling, logging, and reconciliation processes** of Order API.
- Controls belonging to the PSP can be reviewed via **assurance reports provided under contract** and service terms, rather than auditors entering PSP infrastructure.
- Confirm what data the PSP stores, where, using which subprocessors, and whether their report covers the exact service in use.
- If the provider report covers a different period than the internal audit, disclose the gap and any supplementary evidence available.

Concluding "the PSP is certified, so all our transactions are secure" is excessive. Customer-side integration permissions, logging, and business logic can still fail even when the provider has assurance over its own controls.

### 14.3. When a Third Party Has Not Provided Evidence

When a provider fails to supply needed reports, valid activities include contract review, control questionnaires, risk assessment, or evaluating alternatives/mitigations. However, if evidence does not satisfy the audit objective, record a **scope limitation, risk, or insufficient basis for conclusion**—never assume the provider is compliant.

## 15. Audit Scope Charter: Aligning Before Evidence Collection

An **Audit Scope Charter** documents the engagement commitment: why we audit, what we audit, against which criteria, over which period, included/excluded items, access rights, methods, owners, and change rules. The Charter aligns the audit sponsor, control owners, and assessors **on expectations before results are known**.

### 15.1. Minimum Components

| Field | Required Disclosure | Reviewer Verification Question |
|---|---|---|
| **Engagement ID and audit type** | ID, internal/external, assurance objective | Is a configuration review being confused with formal certification? |
| **Sponsor, lead, reviewer** | Approver, lead auditor, finding owners | Is there adequate independence and avoidance of conflict of interest? |
| **Business objectives** | Which processes/data carry material impact | Are BIA and risk assessment linked? |
| **Audit objectives** | Specific conclusions intended to be reached | Are they verifiable via planned procedures? |
| **Criteria/control set** | Policy/standard/contract and version | Which controls apply, and what are PASS/FAIL rules? |
| **Scope boundaries** | Entity, process, system, account, region, env, data, identity | Can someone else reproduce the subject list? |
| **Time period** | Operating period, snapshot dates, and timezone | Are design and operating effectiveness distinguished? |
| **Population and sampling** | Source of truth, denominator, selection method, extrapolation limits | Is the sample biased or missing subjects? |
| **Procedures and evidence** | Test types, data sources, access rights, and confidentiality | Is there enough evidence to support objectives? |
| **Inclusions/exclusions** | Lists with rationale/owner/approval | Were significant risks unintentionally omitted? |
| **Third-party boundary** | Dependent systems and assurance sources | Do provider reports match scope/time/controls? |
| **Deliverables** | Scope matrix, findings, report, remediation follow-up | Are audit completion criteria clear? |
| **Risks/limitations** | Uncollected evidence, assumptions, access gaps | Do they alter the value of conclusions? |
| **Change control** | Who proposes, assesses impact, and approves scope changes | Can assets be dropped after findings appear without review? |

A Charter listing only system name and review date is **insufficient to defend an assurance conclusion**. Pay special attention to time period, control criteria, and provider/log-source limitations.

### 15.2. Illustrative Charter in YAML

```yaml
# Learning template, not a schema of any certification standard
audit_id: AUD-SCOPE-EXAMPLE-002
engagement_type: internal_security_controls_audit
title: "Production order service access and auditability"
service: SECURITY_SECURITY_ASSURANCE
objectives:
  - "Evaluate privileged-access approval and review controls"
  - "Evaluate private-data access restrictions"
  - "Evaluate security audit-event availability for investigation"
criteria:
  security_policy_revision: "example-security-policy-v4"
  iam_standard_revision: "example-iam-baseline-v2"
  logging_standard_revision: "example-logging-baseline-v3"
period:
  from_utc: "2026-07-01T00:00:00Z"
  to_utc: "2026-09-30T23:59:59Z"
  point_in_time_snapshot_utc: "2026-09-30T23:59:59Z"
boundaries:
  organizational_unit: order-platform
  environments: [production]
  cloud_accounts: [prod-orders-a, prod-orders-b]
  regions: [example-region-1, example-region-2]
  services: [order-api, orders-database, order-attachments]
  supporting_dependencies:
    - "production IAM and CI/CD deploy identity controls"
    - "central security logging pipeline for included resources"
  data_classes: [internal, confidential]
controls:
  - AUD-IAM-01
  - AUD-DATA-02
  - AUD-LOG-04
population:
  source: "cloud audit inventory and IAM change events"
  snapshot_id: "AUD-INVENTORY-EXAMPLE-2026Q3"
sampling:
  method: "risk-based plus documented random selection"
  selection_plan: "AUD-SAMPLE-PLAN-EXAMPLE-01"
exclusions:
  - resource: dev-sandbox
    reason: "No production data or permissions after verified dependency review"
third_party:
  - provider: example-payment-provider
    included_boundary: "Customer-side integration only"
    indirect_evidence: "Contractual assurance report if relevant"
evidence_handling:
  classification: restricted
  storage: "approved-audit-evidence-repository"
  redaction_required: true
scope_change:
  approval_required_by: "audit-sponsor-and-lead"
status: proposed
```

**All accounts, regions, periods, criteria, and owners are synthetic.** In a real audit, record exact IDs, links to approved policies, accountable unit names, and actual sampling methods. Do not confuse `status: proposed` in the Charter example with a lesson status field or an approved, signed-off audit.

### 15.3. When Should the Charter Be Approved?

Typically after **preliminary population reconciliation and evidence feasibility confirmation**, prior to main testing execution. If missing inventory or new obligations surface right after kickoff, revise the Charter via change control rather than silently editing an unversioned document.

## 16. Roles, Independence, and Scope Approval Authority

Scoping involves multiple groups with distinct responsibilities:

| Role | Scoping Responsibility | Misconception to Avoid |
|---|---|---|
| **Audit sponsor / governance** | Approves objectives, scope, resources, and material changes | Sponsor cannot rewrite findings to force PASS |
| **Audit lead** | Designs scope, checks risk/control mapping, methods, and limits | Does not implicitly hold access to all systems |
| **Assessor / auditor** | Verifies population, executes procedures, evaluates sufficiency and reporting | Must distinguish management-supplied evidence from independent verification |
| **Risk owner** | Defines materiality, risk tolerance, and residual risk | Risk acceptance does not convert FAIL to PASS |
| **Business/process owner** | Defines process boundaries, data, criticality, and workflows | Must not declare only applications easy to check |
| **Service/platform owner** | Provides inventory, architecture, configs, logs, and read access | Cannot unilaterally exclude shared dependencies from scope |
| **Security Assurance/AppSec** | Maps security objectives, validates controls, tracks findings and retests | Automated scan results are only part of evidence |
| **Third-party/vendor owner** | Manages contracts, vendor reports, integration responsibilities | Provider reports must be checked for scope/time/criteria |
| **Privacy/legal/compliance** | Assesses data-handling limits and actual obligations | Does not grant auditors unrestricted access to PII/secrets |
| **Evidence custodian** | Manages permissions, access logs, retention, and record integrity | Custody does not prove evidence content is accurate |

### 16.1. Independence and Separation of Duties

Depending on audit methodology, ensure appropriate **objectivity and independence**. Staff who designed and operated a control may assist testing, but should not be the **sole confirmation source** for material conclusions without independent review.

For example, the platform team exports a file saying "all accounts compliant." The auditor may need to reconcile account count against organization inventory, check scanner coverage, inspect sample cloud APIs, or collect read-only data directly. This is not personal distrust; it mitigates **self-reporting bias**.

### 16.2. Illustrative RACI

| Activity | Audit Lead | Business Owner | Platform Owner | Risk Owner | Sponsor |
|---|---|---|---|---|---|
| Propose audit objectives/criteria | **R** | C | C | C | **A** |
| Define assets/data/process boundaries | **R** | **R** | **R** | C | A |
| Lock population/sampling | **R/A** | C | C | C | I |
| Grant evidence read access | C | C | **R/A** per authority | I | I |
| Material scope changes | **R** | C | C | C | **A** |
| Review conclusions, limits, and findings | **R** | C | C | C | **A** per governance |
| Approve accepted risk | C | C | C | **A** | I |

Legend: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. This table is a hypothetical assignment; organizations must adapt to actual authority. Sponsor approval of scope does not authorize altering professional audit conclusions contrary to evidence.

## 17. Case Study: Audit Scope for a Cloud Order API System

### 17.1. Architecture and Risk Context

A hypothetical customer-facing `Order Service` includes:

- `order-api` running in production containers across two cloud accounts.
- Database storing orders, object storage holding attachments, KMS managing keys.
- IdP issuing permissions to users, admins, and workload identities.
- CI/CD authorized to deploy images and modify certain runtime configurations.
- Central security log pipeline ingesting audit events.
- External payment provider handling payments via API.

Risk assessment identifies three primary risks:

1. **Privilege misuse:** admin/service identities granted broad permissions outside process.
2. **Customer-data exposure:** application, cloud storage, or export paths permitting unauthorized access.
3. **Loss of auditability:** permission changes, sensitive data reads, or log tampering cannot be traced.

The business owner requests a **Q3/2026** audit covering production access control and auditability. Importantly, **do not expand scope across the entire organization** unnecessarily; however, paths that directly affect those controls must be examined.

### 17.2. Step 1 — Lock Objectives and Criteria

| Objective | Control | Question to Prove |
|---|---|---|
| O1: Privileged access governed | `AUD-IAM-01` | Were grants properly approved/least privilege and periodically reviewed in period? |
| O2: Private data protected | `AUD-DATA-02` | Are data read paths restricted by principal/tenant? |
| O3: Changes and access traceable | `AUD-LOG-04` | Are required events recorded, retained, and queryable across scope/period? |

Select policy revisions effective in Q3; if revised mid-period, split and document applicability periods per version. Control IDs in this lesson are examples and do not replace organizational baselines.

### 17.3. Step 2 — Define Asset Boundaries

| Component | Decision | Rationale |
|---|---|---|
| Production Order API in accounts A and B | Included | Application authorization and access events |
| Managed database and object storage with order data | Included | Data protection, IAM/KMS, auditing |
| Related IdP roles and cloud privileged access | Included control subset | Provisioning/access management can affect production |
| CI/CD deploy identities with production modify rights | Included dependency | Can modify code/policies and emit logs |
| Central log pipeline for in-scope sources | Included relevant controls | Cannot conclude auditability if pipeline drops data |
| PSP externally operated systems | Third-party boundary | Test customer-side integration; provider controls via suitable reports |
| Development sandbox without prod data/permissions | Proposed exclusion | Exclude only after independently verifying permission and data isolation |
| HR system as joiner/leaver source | Conditional inclusion | Required if O1 evaluates provisioning/deprovisioning lifecycle |

**Key takeaway:** if O1 evaluates only **properly approved grants** in Q3, HR/ticket cross-checks may be needed to verify business justification. If O1 also covers **offboarding**, relevant HR/IdP data belongs in scope—or it must be noted as a separate, untested objective.

### 17.4. Step 3 — Lock Population

Assume reconciliation yields:

- 2 production accounts listed and verified against organization inventory.
- 38 IAM principals with privileged access during or at period end (distinguish snapshot vs. change population).
- 410 permission-change events via IAM API, plus 35 related group membership events.
- 24 storage buckets, of which 8 hold internal/confidential Order Service data.
- 14 build/deploy pipelines, of which 3 have permissions affecting Order Service production.
- 4 audit event sources to verify: cloud IAM management, object data access, IdP, and CI/CD deployments.

These numbers are completely **hypothetical**. Record population IDs, deduplication/aggregation rules, and snapshots; **38 principals is not a substitute denominator for 445 permission changes**, because they measure different units.

### 17.5. Step 4 — Select Procedures and Test Samples

| Control | Population/Subject | Procedure | Illustrative Test/Sample |
|---|---|---|---|
| `AUD-IAM-01` | 445 privilege-related changes | Reconcile action/actor/target/ticket/review; locate unapproved grants | Test all highest-tier admin changes; sample the remainder |
| `AUD-DATA-02` | 8 buckets with private data + API access paths | Inspect effective resource/IAM policies, app authz, and canary tests | Full policy scan of buckets; behavior tests on tenant-scoped fixtures |
| `AUD-LOG-04` | 4 required event sources and 2 accounts | Source config, field mapping, pipeline coverage, and canary events | Check each source per applicable account/environment |

For grants, draw population **from actual permission events**, not solely from approved tickets. For data access, **negative tests require a positive control** to prove fixtures and resources work. For logging, a scanner reporting "enabled" is insufficient if raw events do not reach the SIEM.

### 17.6. Step 5 — Example Results and Limitations

Suppose the auditor observes:

- `AUD-IAM-01`: several grants lack approval in the targeted sample; record finding and expand testing if risk warrants.
- `AUD-DATA-02`: tested canary paths deny unauthorized principals; not all API variations or archived backups were tested.
- `AUD-LOG-04`: one account lacks data access events during the first half of the period; this is a **logging coverage gap**, precluding conclusions of zero unauthorized access during that gap.

**Responsible conclusion:**

> "The assessment covered the described access and auditability controls for Order Service across the two specified production accounts during Q3/2026. Approval-related deviations were identified, along with an evidence limitation in data-access logs for one account. Data access test results support only the verified principals, API paths, and resource fixtures; they do not represent the third-party payment service or out-of-scope environments."

Do not report "Order Service 100% compliant" while findings and evidence gaps remain. Each control result requires test IDs, owners, and authorized reference documents.

### 17.7. What Forces Scope to Change?

During the audit, suppose object attachments are discovered replicating to **account C**, omitted from the initial inventory. Steps:

1. Verify whether account C held data during the period or was created post-period.
2. Assess impact on `AUD-DATA-02` and `AUD-LOG-04`.
3. Propose a scope change, updating population/evidence plan and resources.
4. Obtain approval before adjusting commitments; if untestable, record limitation and risk.
5. Evaluate impact on drafted conclusions and selected samples.

Never exclude account C simply because it was discovered late and the report deadline is near.

## 18. Change Control: Keeping Scope Versioned and Risk-Aligned

In modern programs, assets, permissions, data, and vendors change continuously. Consequently, **scope is a governed decision**, not a static file written once and forgotten.

### 18.1. Triggers Requiring Review

- New account, region, cluster, database, storage bucket, or tenant tied to the business process.
- Application migration to a different cloud provider, SaaS, or CI/CD, altering trust boundaries.
- Added sensitive data sources, backups/exports, replication, or retention changes.
- Incident, data breach, audit finding, or threat model revealing a new attack path.
- Control loses evidence collection because collector loses permissions or logs pass retention.
- Policy/standard changes revision mid-period; obligation scope shifts.
- Provider changes subprocessor, report coverage, or audit clauses.
- Assets leave the organization, change owners, or are decommissioned during the audit period.

Not every change triggers infinite scope expansion. The audit lead must evaluate **impact on objectives, population representativeness, access, and audit timeline**, then decide whether to amend scope, add tests, or record approved limitations.

### 18.2. Scope Change Workflow

```mermaid
flowchart TD
    A["New asset, evidence gap or risk discovered"] --> B["Record change request and source"]
    B --> C["Assess objective, criteria, period and population impact"]
    C --> D{"Material to assurance claim?"}
    D -->|Yes| E["Propose inclusion, additional procedures or revised limitation"]
    D -->|No| F["Document rationale and monitor"]
    E --> G["Audit lead / sponsor review and approve"]
    G --> H["Version scope charter and sample/evidence plans"]
    H --> I["Execute added procedures or disclose limitation"]
    I --> J["Update findings and conclusion"]
    F --> J
```

**Do not edit reports solely to preserve a PASS status.** If newly discovered data materially affects the conclusion, resource constraints may warrant a **qualified/limited conclusion or insufficient basis**, depending on audit methodology. This is more honest than silently dropping systems from the population without rationale.

### 18.3. Example Change Record

```yaml
scope_change_id: AUD-SCOPE-CHANGE-EXAMPLE-03
audit_id: AUD-SCOPE-EXAMPLE-002
discovered_at: "2026-10-12T08:30:00Z"
trigger: "Replicated customer attachments found in third production account"
asset: prod-orders-replica-c
affected_controls: [AUD-DATA-02, AUD-LOG-04]
period_impact:
  relates_to_audit_period: true
  evidence_availability: under_review
risk: "Potential untested data access and logging controls"
decision_requested: include_resource_and_expand_tests
proposed_procedures:
  - "Reconcile object inventory and permissions"
  - "Review data access events and retention"
  - "Test authorized/unauthorized access with canary"
approved_by: pending
scope_revision: pending
status: awaiting_decision
```

This record is illustrative. In actual workpapers, link the inventory finding, decision, sample plan revision, evidence, and updated conclusion. Never record `approved` before the authorized party actually approves.

## 19. Assessing Scope Completeness and Audit Coverage

An audit may have many samples and findings yet still **fail to cover the right units**. Measure two things separately:

1. **Scope completeness:** were intended subjects properly identified and mapped into the audit plan?
2. **Evidence/testing completeness:** do in-scope control procedures have sufficient evidence to reach a conclusion?

### 19.1. Asset-by-Control Scope Matrix

| Asset/Process | `AUD-IAM-01` | `AUD-DATA-02` | `AUD-LOG-04` | Notes |
|---|---|---|---|---|
| Order API production account A | Applicable | Applicable | Applicable | Primary scope |
| Order API production account B | Applicable | Applicable | Applicable | Primary scope |
| Orders database | Applicable | Applicable | Applicable | Data role/backup path |
| Order attachments buckets | Applicable | Applicable | Applicable | Object data events |
| CI deployment pipeline | Applicable | N/A for this control | Applicable | Privileged deployment actions |
| Third-party PSP | Indirect customer-side control | Boundary-specific | Relevant integration logs | No direct provider audit rights |

To compute coverage, each **applicable** cell is an `(asset/process, control)` pair requiring an appropriate procedure and evidence. An N/A cell may be excluded from the denominator only with documented rationale. An "indirect" cell must explain how third-party evidence or customer-side controls support the conclusion.

### 19.2. A Transparent Ratio

Suppose the audit plan defines **30 applicable asset-control pairs** after reconciliation and approved N/A exclusions:

- 21 pairs have sufficient test evidence to reach a conclusion.
- 4 pairs were inspected, but evidence is **inconclusive**.
- 3 pairs **lack permissions to collect evidence**.
- 2 pairs are **untested**.

The rate of **pairs with sufficient evidence to conclude** is:

\[
\text{Evidence decision coverage}=\frac{21}{30}\times100\%=70\%.
\]

**70% is not a compliance score and not a control PASS rate.** Among the 21 pairs with sufficient evidence, there may be FAILs and findings requiring remediation; report pass/fail results separately. Inconclusive, access-gap, and untested pairs remain in the coverage denominator and never silently turn into passes.

### 19.3. When Should Stratification or Weighting Be Used?

Coverage can be evaluated across:

- Business criticality: Tier-1 systems, Tier-2 systems.
- Data: confidential, internal, public.
- Actor: human admin, service identity, third-party.
- Infrastructure: cloud account, region, namespace, workload, data store.
- Control priority: security-critical controls versus supporting controls.
- Period: monthly/quarterly where controls operate periodically.

Risk weighting aids governance, but **must not mask untested high-impact controls**. If all critical privileged access controls lack data in an account, passing numerous secondary controls does not make the overall assurance claim credible.

### 19.4. Coverage Over Time

A scanner run on September 30 may cover 100% of buckets existing that day while missing buckets created and deleted in July. If the objective is **operating effectiveness throughout Q3**, define the population as **active at any time in period** or track create/change/decommission events appropriately. "Currently existing buckets" differs from "buckets that existed during the period," so do not switch denominators without explicit disclosure.

## 20. Scope Review Checklist: Before, During, and After Audit

To reduce reporting disputes, apply a three-stage checklist:

### 20.1. Before Finalizing the Charter

- [ ] Audit objectives are specific and linked to business risks and security objectives.
- [ ] Criteria/control IDs specify version, approver, and evaluation conditions.
- [ ] Legal/process/system/env/account/region/data/identity boundaries are defined.
- [ ] Audit period and timestamp conventions are explicit, separating snapshot vs. period controls.
- [ ] Inventory is reconciled across multiple sources; new and decommissioned assets are accounted for.
- [ ] Third-party and shared platform dependencies are examined.
- [ ] Inclusions/exclusions/N/A and limitations have rationale, owner, and approval.
- [ ] Population definition and sampling rationale exist; not reliant solely on approved records.
- [ ] Evidence sources/permissions support procedures, data protection, and privacy.
- [ ] Audit lead, sponsor, control owners, reviewer, and change authority are assigned.

### 20.2. During Execution

- [ ] Scope is versioned; changes have change records and proper decisions.
- [ ] Assets lacking logs are not dropped from scope to inflate coverage.
- [ ] Samples have IDs, population source, and reproducible selection method.
- [ ] Actual test procedures match approved objectives/controls.
- [ ] Evidence records source, timestamp, asset, criteria, consistency, and limitations.
- [ ] Non-operating controls or missing evidence are recorded with accurate finding/limitation status.
- [ ] Personal data, secrets, and sensitive artifacts are minimized and access-controlled.
- [ ] Peer review is performed for high-impact conclusions or complex datasets.

### 20.3. Before Issuing Conclusions

- [ ] Actual executed scope matches the Charter or approved scope changes.
- [ ] **Planned population vs. tested population** is reconciled and variances explained.
- [ ] PASS/FAIL/INCONCLUSIVE/UNTESTED/N/A counts are meaningful and not improperly merged.
- [ ] Conclusions apply strictly to inspected period, subjects, criteria, and behaviors.
- [ ] Every material limitation is disclosed to report users, not buried in an appendix.
- [ ] Third-party reports match in period, services, locations, and complementary controls.
- [ ] Findings have owners, remediation conditions, and retests; accepted risks are tracked separately.
- [ ] Evidence package is retained per policy and traceable for subsequent review.

### 20.4. When the Answer Is "Unknown"

Do not force "unknown" into **not applicable** or **passed**. Launch a **scope discovery task** to identify owners, inventory, or data flows; if time does not permit, record a **limitation** and assess assurance impact. Candor regarding information gaps is part of audit quality.

## 21. Audit Scope Reporting Template and Writing Conclusions

A report may present results in this sequence:

1. **Objectives, criteria, period** — what questions were evaluated, per which control version and timeframe.
2. **Boundaries** — entities, processes, services, accounts, regions, data, identities, provider responsibilities.
3. **Method** — population source, reconciliation, sampling, procedures, evidence handling.
4. **Coverage** — planned vs. observed, asset-control pairs, test statuses, and completeness.
5. **Findings** — deviations from criteria, risk-based severity, evidence, and owners.
6. **Limitations/exclusions** — untested portions, reasons, impact on conclusions.
7. **Assurance conclusion** — statements strictly bounded by tested scope and sufficient evidence.
8. **Follow-up** — remediation, risk acceptance, retest, scope review triggers.

### 21.1. Examples of Properly Scoped Conclusions

**Too broad, unsupported:**

> "All enterprise IAM and cloud storage are secure because no critical errors were found."

**Scoped and bounded:**

> "The evaluation applies to privileged access and data-access controls for Order Service across the two specified production accounts during Q3/2026. Procedures over the described population and samples identified approval deviations and an audit-event source limitation in one account. Data access test results support only the verified resources/actors/test paths; out-of-scope services and intervals lacking logs remain inconclusive."

**Point-in-time must state the timestamp:**

> "At the recorded snapshot timestamp, in-scope buckets were configured as non-public per evaluated criteria; this conclusion does not by itself prove the same configuration was continuously maintained throughout the prior period."

**Operating effectiveness requires in-period evidence:**

> "During the period, samples of permission changes drawn from the event population with documented selection methodology were reconciled against approvals; items lacking approval records were logged as findings. Generalizability depends on the sampling method and population completeness."

### 21.2. Conclusions That Cannot Be Issued at Intended Level

If a critical objective requires auditability for an account yet half the period lacks logs, the auditor must not "wordsmith" it into PASS. It may be necessary to **report a severe limitation, request supplemental audit work, or disclaim a conclusion for that control**, depending on the assessment framework. Each choice must be documented per applicable audit policy.

### 21.3. Continuous Assurance Does Not Mean Every Scope Is Identical

Quarterly access audits, annual supplier reviews, and continuous cloud posture checks may use **different scopes and timeframes**. Aggregation reporting must avoid summing heterogeneous conclusions into "entire system audited." Instead, maintain **traceability by control, asset, period, evidence revision, and gaps**, aggregating only over comparable units.

## 22. Practice Exercise: Defining Audit Scope for a Cloud Platform

### 22.1. Prompt

You belong to the **Security Assurance** team for a `Customer Portal` system with the following hypothetical components:

- Two production cloud accounts `prod-customer-a` and `prod-customer-b` across two regions.
- API application running in Kubernetes, managed database, and object storage for customer documents.
- CI/CD pipeline with production deployment permissions; IdP and cloud IAM issuing identities.
- Central SIEM receiving cloud audit events and application security logs.
- A SaaS provider supporting customer notifications.
- A new sandbox account created during the quarter; the owner says it is "just for testing," but access to real data or production has not been verified.

Management requests an assessment of **access control, logging, and deployment controls** for **Q3/2026**. Preliminary evidence shows the logging pipeline lacked read permissions on one account for **15 days**, and several admin grant events lack ticket IDs.

Your task is to write an **Audit Scope Charter**, build a population/control matrix, and propose an explicitly bounded evidence collection plan **without executing disruptive commands or accessing real customer data**.

### 22.2. Part A — Lock Objectives, Criteria, and Period

1. State three audit objectives, each tied to a security risk or requirement.
2. Define necessary criteria (policy versions, approval authority, logging requirements, deployment integrity); list unknowns to ask the owner.
3. Distinguish **point-in-time configuration tests** from **operating effectiveness** for privileged grants and change approvals during the period.
4. Lock start/end timestamps, timezone, and handling of mid-period policy changes.
5. Specify who approves scope and who performs independent review.

### 22.3. Part B — Map Boundaries and Population

1. List relevant accounts, Kubernetes namespaces, service roles, IAM grants, database/storage, and CI/CD identities.
2. Analyze whether the new sandbox has paths to production or real data; **do not exclude it immediately without evidence**.
3. Identify what to test on the customer side for the notification SaaS, what relies on vendor assurance reports, and limitations.
4. Perform inventory reconciliation across cloud accounts, service catalog, CI/CD, and privileged identities.
5. Specify the population unit for each control: **IAM change events**, **deployments**, **storage resources**, **required log sources** — do not use one shared denominator.
6. Record assets decommissioned during the period if applicable.

### 22.4. Part C — Design Evidence and Sampling

For each objective:

1. Identify the **population source of truth** and completeness checks.
2. Choose **full coverage, random, stratified, or risk-based** method and justify it.
3. Define a clear test procedure comparing expected vs. observed.
4. Trace a **sample ID → asset/event → control → evidence source → result**.
5. Explain how missing permissions/logging cause limitations.
6. Specify how logs, tickets, IAM policies, build IDs, and image digests will be stored without exposing secrets.

In particular, answer: "If there were **0 events in the SIEM for 15 days**, does that mean zero risky activity or insufficient evidence?" The right answer generally requires investigating **log source/pipeline coverage** first; never infer no risky behavior or no granted permissions occurred.

### 22.5. Submission Worksheet

```markdown
# Audit Scope Assessment Worksheet

Engagement ID / audit type / sponsor / audit lead:
Business objectives and critical processes:
Relevant risks and security objectives:
Audit objectives:
Criteria and policy/framework revisions:
Audit period (UTC) and snapshot date:

Legal/organizational entities:
Business processes / owners:
Applications, platforms and environments:
Accounts, regions, clusters and namespaces:
Data classes and data flows:
Privileged identities, service accounts, CI/CD:
Third parties and complementary controls:

Included assets/controls with rationale:
Excluded assets with rationale and approver:
Not-applicable controls and rationale:
Known limitations and pending scoping questions:
Audit universe/inventory sources:
Population definition per control:
Population snapshot date/revision:

Testing method per control:
Sampling method, strata and limitations:
Evidence sources, required access and retention:
Evidence quality and privacy handling:
Coverage metrics and denominators:
Change-control triggers and approvers:

Findings/insufficient evidence/untested items:
Conclusions restricted to actual scope:
Risks and required remediation:
Retest and future scope review conditions:
Audit sponsor approval:
Independent reviewer:
```

### 22.6. Exercise Grading Rubric

| Criterion | Meets Standard | Needs Work |
|---|---|---|
| **Objectives** | Verifiable objectives, criteria, and security risks | "Assess all security" without criteria |
| **Boundaries** | Specifically identifies assets, identities, data, environments, period | States only "cloud production" |
| **Inventory** | Includes reconciliation and tracks new/removed assets | Uses a single list lacking owners |
| **Sampling** | Defines population, method, and extrapolation limits | Arbitrary sample or drawn only from approved tickets |
| **Evidence** | Each procedure has source, quality checks, and access rights | Screenshots lacking timestamp/source |
| **Exclusions** | Includes rationale, authority, and review triggers | Drops assets because evidence is hard to collect |
| **Limitations** | Explicitly notes account lacking logs and impact on conclusion | Converts limitation into PASS |
| **Reporting** | Concludes strictly per scope, time, and test evidence | Claims entire company is compliant |

### 22.7. Reasoning Questions

**Scenario 1.** An audit evaluates access controls across Q3. The auditor has only a September 30 IAM snapshot. Can it be concluded that all privileged grants during the quarter were approved?

**Suggested answer:** No. The snapshot supports current permissions; evaluating the period requires the grant event population and approval evidence for the full quarter. Without historical logs, record a limitation/insufficient evidence.

**Scenario 2.** The team selects 25 suspicious grants and finds 5 faulty grants. Can it claim the organization-wide error rate is 20%?

**Suggested answer:** No. This is a targeted **judgmental/risk-based sample**; 5/25 is only the deviation rate within the selected sample, not a statistical estimate for the entire population.

**Scenario 3.** A CI pipeline in a shared account has production deploy permissions, yet the application owner says it "does not belong to our service." Can it be excluded immediately?

**Suggested answer:** No. Determine whether the pipeline affects control objectives; if it can alter production code/config, it is a critical supporting dependency.

**Scenario 4.** A provider supplies a security report whose test period ended 8 months before your audit period, and the report omits the managed database in use. Can you record "provider control PASS"?

**Suggested answer:** Insufficient. Check scope/time/service and complementary controls; document the evidence gap or request permissible supplemental documentation.

**Scenario 5.** All 10/10 accessible accounts were scanned and 100% of policy rules PASSED, yet a newly created account was missing from the initial list. Can you report 100% organization coverage?

**Suggested answer:** No. Reconcile account inventory, include the new account, report the accurate denominator, verification scope/limitations, and change control.

## 23. Common Mistakes in Defining Audit Scope

| Mistake | Consequence for Security Assurance | Improvement |
|---|---|---|
| Writing "audit entire system" without boundaries | Unclear subjects, timeframe, or required evidence | Charter identifying org/process/asset/env/account/data/period |
| Confusing objective, criteria, and scope | Audit lacks defensible test basis | Link each objective to criteria, controls, procedures, and evidence |
| Relying only on currently active asset inventory | Misses assets created and deleted mid-period | Reconcile lifecycle/change history |
| Assessing only where scanners have access | Masks blind spots lacking telemetry/evidence | Record coverage gaps, resolve permissions and limitations |
| Using today's snapshot to prove past six months | Unsupported operating effectiveness conclusion | Period evidence or explicit point-in-time qualification |
| Sampling only from approved tickets | Misses unapproved grants | Draw population from change events and reconcile approvals |
| Extrapolating judgmental samples like random samples | Unsupported system-wide deviation rates | Document method, strata, and extrapolation limits |
| Mixing one denominator for assets and events | Coverage metric loses meaning | Define counting unit per control |
| Ignoring service accounts/CI/CD | Misses privileged paths into production | Map trust boundaries and supporting dependencies |
| Excluding sandboxes based on environment name | Sandboxes may hold production data or permissions | Review data/access boundaries before exclusion |
| Treating provider certificates as covering all services | Lacks evidence for specific service/period and customer controls | Verify service, location, criteria, complementary controls |
| Omitting policy revision | Applies wrong criteria to prior period | Version criteria; split subperiods when needed |
| Changing scope after findings appear without approval | Selection bias, undermines independence | Maintain scope change log with authorized approval |
| Counting executed tests as control PASS | Fails to distinguish fail, inconclusive, and untested | Report test outcome and evidence coverage separately |
| Assuming AccessDenied means private/compliant | Auditor may merely lack config read rights | Record insufficient evidence and investigate |
| Believing screenshots are sufficient evidence | Lacks source, timestamp, and reconciliation | Use source records, event IDs, revisions, quality review |
| Ignoring data flows to backup/analytics | Data leaks outside main API escape testing | Maintain data classification and dependency inventory |
| Failing to define legal/contractual entity scope | Misstates compliance entity or obligations | Verify entities, obligations, legal review where needed |
| Letting "pending" assets disappear from reports | Unmanaged risks | Track pending owner, deadline, limitation/risk |
| Reporting 100% compliance when only 70% of controls tested | Misrepresents assurance level | Report coverage, PASS/FAIL, and limitations separately |
| Setting scope once and never reviewing | Becomes stale as cloud changes | Define change triggers and continuous inventory review |
| Using findings to expand scope endlessly | Audit loses focus and schedule | Follow impact analysis/scope change approval process |
| Failing to restrict evidence repository access | Audit itself creates data exposure risk | Minimize, redact, enforce access control and retention |
| Failing to link findings to retesting | Knows defects exist without verifying fixes | Track owner, ticket, fix revision, verification evidence |

## 24. Summary

**Audit Scope** is the foundation that makes a security audit meaningful: it defines **the subjects, authority, boundaries, period, criteria, and evidence approach** behind every conclusion. Scope cannot be just an application name, an IP range, or a framework label; it must encompass the **business, organizational, asset, identity, data, cloud dependency, and third-party** dimensions required to evaluate security objectives.

In **SECURITY_SECURITY_ASSURANCE**, the traceability chain to build is:

```text
Business context / risk / security objective
  → Audit objective and approved criteria
  → Audit universe and reconciled scope
  → Applicable asset-control-population matrix
  → Procedures and sampling plan
  → Source evidence and quality/coverage checks
  → Findings, limitations and scoped conclusion
  → Remediation, retest and continuous assurance update
```

A solid audit **never hides untested subjects** and never extrapolates a sample, snapshot, or supplier report beyond what the evidence supports. Disclose **PASS, FAIL, INCONCLUSIVE, UNTESTED, exclusions, and limitations** accurately; update the Charter when risks or scope change, preserving approvals and auditable records.

**Core principle:** conclude strictly on **what was actually in scope and verified against appropriate criteria**. When scope is purposefully designed and governed by evidence, audit outcomes support risk management decisions, strengthen security controls, and sustain a continuous Security Assurance program across development and operations.
