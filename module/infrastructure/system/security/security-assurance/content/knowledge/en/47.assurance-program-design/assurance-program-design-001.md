# Defining Scope for a Security Assurance Program: Boundaries, Accountability, and Evidence

## 1. What Is Scope Definition?

**Scope definition** (*scoping*) in **security assurance** program design is the process of establishing the **subjects, security objectives, control requirements, responsibility boundaries, assessment periods, and evidence depth** that an organization will use to reach a substantiated conclusion about its security posture.

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is not merely to build an inspection checklist, but to **provide evidence-based assessment that systems meet security objectives**, spanning risk analysis, security requirements, and controls through testing, auditing, finding remediation, and continuous improvement across development and operations. Therefore, an assurance program is trustworthy only when **the scope of its conclusions matches the scope actually verified**.

For example, an organization operates a multi-tenant SaaS platform with `invoice-api`, `payment-api`, `export-worker`, cloud IAM, a database, and a storage provider. If the program scans only the `invoice-api` container yet reports "the platform securely protects customer data," that is an **inference beyond the evidence**: file-export paths, cloud storage permissions, tenant boundaries, logging, KMS, and dependent services may remain completely unassessed.

Conversely, it is not necessary to inspect every asset at the exact same intensity every day. Proper **risk-based assurance** scoping can prioritize critical controls, apply justified sampling to certain controls, and accurately disclose the boundaries of unassessed groups. The essential point is **never turning the unknown into a pass**.

At minimum, a scope description must answer:

- **What is being protected?** Services, assets, data, business processes, and security objectives.
- **Against which risks?** Threat scenarios, attack paths, impact, and risk appetite.
- **Where and for whom?** Environments, cloud accounts, regions, tenants, users, service identities, and vendors.
- **By what means?** Requirements/controls, testing methods, audits, and evidence sources.
- **Over what timeframe?** Snapshots, assessment periods, change/retest triggers, and conclusion validity windows.
- **What is excluded?** Justified exclusions, accountable parties, and areas lacking evidence where no conclusion can be drawn.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish program scope, system scope, per-control assessment scope, audit scope, and the scope of an **assurance claim**.
2. Inventory relevant assets, data flows, trust boundaries, owners, and third parties.
3. Select objectives/requirements/controls based on risk, service criticality, applicable obligations, and collectible evidence.
4. Design inclusion, exclusion, deferred, and unknown coverage with rationale and authority.
5. Define technical, organizational, temporal, environmental, tenant, identity, and data boundaries.
6. Build an auditable **risk → objective → requirement → control → test → evidence → conclusion** matrix.
7. Estimate coverage and confidence, and handle missing data without inflating PASS rates.
8. Track scope changes and continuously update the assurance program when new services, vendors, or attack paths emerge.

## 2. Why Incorrect Scope Leads to Wrong Security Conclusions

An assurance program can execute accurate tests, run stable scanners, and employ capable reviewers, yet still produce wrong conclusions if **the inspected set of objects is not the set exposed to risk**.

| Scope Error | Readily Observed Result | What Cannot Be Inferred |
| --- | --- | --- |
| Scanning only one cloud account while a new account is not yet onboarded | No Critical findings in the scanned account | No production account has Critical findings |
| Testing only main API endpoints, omitting batch/export | Negative tests PASS | No cross-tenant data-read paths exist |
| Auditing IAM only for human users | MFA and access reviews look good | Service identities/automation enforce least privilege |
| Checking backup jobs without testing restores | Backup success 100% | Data is recoverable with current keys/schemas |
| Running security tests in staging | Tests PASS for staging build | Production config/roles/regions also pass |
| Pulling only current scanner results | No legacy vulnerabilities visible | Vulnerabilities did not exist earlier or were not missed |
| Reading a vendor SOC report for a different product | Vendor has assurance documentation | The new integration is within report scope |
| Audit period covers only October | Control operated in the October sample | Control operated continuously across Q4 |
| Reporting only the count of closed findings | Closure rate rises | Remediation was verified across all assets |

Distinguish **coverage gap** (an in-scope subject has not been observed), **control failure** (evidence shows non-conformance), and **not applicable** (a requirement is demonstrably inapplicable with rationale). These three states require different disposition decisions.

### 2.1. Scope Is Part of the Assurance Argument

An assurance claim cannot stand independent of scope. The statement "control X passes" must bind at least **subject, function, timestamp, criteria, and evidence**. Without scope, readers can mistake "passed in one area" for "passed across the entire system."

A strong conclusion can be **narrow yet solid**: "Tenant-isolation testing across the 12 defined API routes of production build B for the two user and service-identity classes documented in matrix T passed at time T; export paths are outside this test." That conclusion is far more useful than an untraceable claim that "authorization is secure."

## 3. Five Scope Layers That Must Not Be Conflated

The term "scope" is used for several distinct decisions. Separate them so a scope approved at one layer is not over-extrapolated to another.

| Layer | Question | Example |
| --- | --- | --- |
| **Program scope** | Which services, risks, controls, and periods is the assurance program accountable for? | Production services processing customer data |
| **System/service scope** | Where are the logical and operational boundaries of each system? | `invoice-platform` comprising API, worker, DB, object storage, and IAM |
| **Assessment/control scope** | Which control–asset–path does a specific assessment/test cover? | IAM effective permissions across 3 accounts |
| **Audit/compliance scope** | Which organization units, processes, and period does an audit/standard/clause apply to? | Access review for an identity group during a defined period |
| **Assurance claim scope** | How far is a specific statement supported by evidence? | Tenant read deny on 12 routes in build B |

**Program scope is broader than any single assessment**: the program may govern requirements and risks across 30 services, while each assessment substantiates only selected claims on schedule. That is valid provided the registry clearly states **what has not yet been verified**.

**Audit scope does not automatically define the entire security scope.** An organization may satisfy criteria within an audit scope while attack paths remain outside it. Conversely, security assurance can proactively evaluate controls beyond minimum compliance requirements.

### 3.1. "In Scope" Does Not Mean "PASS"

The `IN_SCOPE` status indicates a subject **must be evaluated** under the program. Its verification outcome may be `PASS`, `FAIL`, `UNKNOWN`, `NOT_TESTED`, `INCONCLUSIVE`, or another state. If an in-scope asset lacks evidence, it must never be removed from scope just to shrink the denominator.

## 4. Start from Business Objectives, Not Tool Lists

A security program designed around a list of scanners easily misses risks without corresponding rules. Start from **what needs protection and the business consequences**.

### 4.1. Discovery Questions

- Which services are essential to customers, operations, and revenue?
- Which data has high sensitivity, privacy constraints, or contractual obligations?
- Which operations require high integrity (authorization, payments, approvals)?
- Which services must recover within approved recovery time objectives?
- Where do critical attack surfaces and trust boundaries lie?
- Where is the organization changing or deploying fastest?
- Where do recurring incidents, pentest findings, audit issues, or exceptions concentrate?
- Who holds decision authority and can allocate remediation resources?

### 4.2. Linking Business Services to Security Objectives

| Business Capability | Key Risks | Security Objectives to Consider |
| --- | --- | --- |
| Payments | Fraudulent transactions, altered payment details, downtime | Integrity, authorization, auditability, availability |
| Multi-tenant invoicing | Customer data leakage | Confidentiality, tenant isolation, privacy, logging |
| IAM/SSO | Admin takeover, privilege escalation | Strong authentication, least privilege, identity assurance |
| Key management / KMS | Unauthorized decryption, inability to recover | Key protection, integrity, availability, recoverability |
| CI/CD | Untrusted artifacts or unauthorized deployments | Build provenance, change control, separation of duties |
| Backup/DR | Data loss or failure to recover | Integrity, recovery objectives, validated restore |
| Vendor reporting | Data shared beyond scope | Third-party assurance, data minimization, contractual controls |

These objectives are **scoping inputs**, not the final test suite themselves. Each objective must map to risks, requirements, controls, and available evidence.

## 5. Risk-Based Scoping: Prioritizing Without Neglecting Risk

**Risk-based scoping** uses risk assessment to select assurance intensity, cadence, and methods. It does not mean labeling hard-to-test objects "low priority" to exclude them.

Commonly used dimensions:

1. **Impact:** sensitive data, critical assets, availability, integrity, safety.
2. **Exploitability/exposure:** Internet-facing, privileged roles, shared control planes, tenant boundaries.
3. **Contextual likelihood:** threat intelligence, incident history, reachable attack paths.
4. **Concentration/blast radius:** how many services, users, or regions a dependency failure impacts.
5. **Control maturity:** standardized design or heavy manual exceptions/drift?
6. **Change velocity:** release rate, IAM grants, account/tenant additions, vendor updates.
7. **Known findings:** severity, aging, recurrence, counter-evidence, and risk acceptances.
8. **Evidence confidence:** inventory completeness, source health, provenance, and freshness.
9. **Obligations:** policies, contracts, laws, or audits with mandatory scope.
10. **Recovery sensitivity:** rollback/restore feasibility, dependencies on KMS/IdP/vendors.

### 5.1. Illustrative Tiering

| Program Tier | Typical Subjects | Corresponding Assurance Approach |
| --- | --- | --- |
| **Tier A – High/Critical Risk** | Public payment API, shared IAM, tenant authorization, KMS | Frequent testing, negative tests, runtime attestation, change triggers |
| **Tier B – Moderate Risk** | Internal business services processing limited data | Automated control checks, justified sampling, periodic independent review |
| **Tier C – Low Risk (Still Managed)** | Sandboxes verified to contain no production data | Minimum baseline, change monitoring, review when risk context changes |
| **Unclassified/Unknown** | New assets lacking owner or data classification | Mandatory intake/triage; never treated as Tier C or out-of-scope |

These tiers and frequencies are an **illustrative model**, not a universal standard. An apparently internal service that holds CI/CD or cloud admin privileges may require very high assurance because of **privilege-escalation paths**.

### 5.2. Conditions Where Intensity Must Not Be Reduced Despite Low Aggregate Score

An internal risk score can prioritize work, but it cannot override **hard triggers**: confirmed cross-tenant exposure, active exploitation, breach of mandatory obligations, uncontrolled privileged boundaries, or lost evidence sources on critical systems. Separate escalation and containment paths are required.

## 6. Defining Subject Units and Populations

A common quantitative failure is failing to define the **counting unit**. "100% coverage" is meaningless without knowing 100% of what.

| Unit | Example | When Appropriate |
| --- | --- | --- |
| **Business service** | `billing`, `payments` | Service-level risk reporting, roadmaps |
| **Deployable component** | `invoice-api`, `export-worker` | Build/provenance, container checks |
| **Asset instance** | VM, container, DB, bucket, key | Asset-level configuration/vulnerability checks |
| **Cloud account/region pair** | Account A in region R | Cloud configuration, audit coverage |
| **Identity** | Human/admin/service accounts | MFA, privilege, token lifecycle |
| **API route–actor class** | `/invoice/{id}` × customer user | Authn/authz regression |
| **Control–asset pair** | `CTL-LOG` on worker A | Control implementation and operating evidence |
| **Required test scenario** | Negative export test ID | Test scope and gates |
| **Risk/finding** | Tenant exposure finding ID | Risk register, remediation aging |
| **Third-party service/dependency** | SaaS invoicing vendor | Shared responsibility and contract evidence |

A service running on 100 hosts must not be counted as "1 passing service" while mixing 100 host findings into the same denominator. Dashboards may have **multiple levels**, but the population must be stated for each metric.

### 6.1. Canonical Inventory

Maintain stable IDs and relationships:

- `service_id → components → deployed assets`.
- `service_id → data flows → data stores/vendors`.
- `owner → service/control/identity`.
- `control_id → control–asset population`.
- `test_id → required control/path population`.
- `evidence_id → source, scope, version, observed period`.
- `finding_id → affected assets, risk, remediation`.

The inventory need not live in a single system, but it must have **authoritative sources, reconciliation, and event history**. If two systems disagree on owner or population, use a resolution workflow rather than picking whichever source makes the numbers look better.

## 7. Technical Boundaries: Assets, Dependencies, and Trust Boundaries

**System boundary** describes in-scope components and external connections. Do not simply draw a box around a repository, because security controls usually operate across **multiple layers**.

```mermaid
flowchart TD
    U["Users / tenants / partners"] --> EDGE["Public gateway / CDN / WAF"]
    EDGE --> API["invoice-api + authz"]
    API --> DB["Billing DB"]
    API --> Q["Queue"]
    Q --> WORK["export-worker"]
    WORK --> OBJ["Object storage / signed URLs"]
    IDP["Identity provider"] --> API
    IDP --> EDGE
    KMS["KMS / key policies"] --> DB
    KMS --> OBJ
    API --> AUD["Audit collector + SIEM"]
    WORK --> AUD
    CI["CI/CD and artifact registry"] --> API
    CI --> WORK
    V["Third-party reporting vendor"] --> WORK
```

This diagram is a **starting point for scope modeling**; it does not imply every component is owned by one team or every connection is permitted. Precisely mark trust boundaries across tenants/clients, networks, service identities, storage, vendors, and administrative systems.

### 7.1. Four Questions for Every Dependency

1. Is the component **directly in assessment scope**, or is it a dependency checked at its interface?
2. Who has authority to **modify/observe** controls here?
3. If the dependency fails or is compromised, which security objectives are affected?
4. Which evidence substantiates the organization's share of responsibility?

For instance, a third-party IdP may be outside direct internal source-code testing; yet **federation configuration, role mapping, user provisioning, MFA enforcement, and integration health** may still belong in assurance scope.

### 7.2. Shared Infrastructure Can Propagate Risk

A `shared-admin-role`, `central-KMS`, `deployment-runner`, or `audit-collector` serves multiple services. Scoping each application in isolation without examining shared dependencies can overlook a single point of security failure. Maintain a **shared-control register**, link evidence to every service it supports, and evaluate common-mode failures.

## 8. Data and Data Classification as a Distinct Scope Axis

The assurance model must follow data **through creation, processing, transmission, storage, backup, export, sharing, and deletion**.

| Data Dimension | Example Questions |
| --- | --- |
| **Classification** | Public, internal, confidential, restricted under which policy? |
| **Subject/owner** | Which tenant, customer, employee, or partner owns the data? |
| **Type** | PII, secrets, payment attributes, metadata, logs, backups? |
| **Location** | DB, object store, queue, cache, endpoint, log platform, vendor? |
| **Movement** | Via API, batch, cross-region, external integration, or email? |
| **Access** | Which humans and service identities can read/modify/delete/decrypt? |
| **Lifecycle** | Retention, deletion, archival, backup, restore, and legal hold? |
| **Boundary** | Which flows cross tenant, account, region, or vendor boundaries? |
| **Evidence** | Which data-flow diagrams, DLP/scans, policies, tests, or audit trails? |

### 8.1. Data-Flow Scope and Control Scope Must Align

If the security objective is **tenant confidentiality**, testing focused solely on database queries may miss **signed URLs, caches, bulk exports, asynchronous workers, or vendor callbacks**. Test scope should follow **actual data paths**, not just where primary code lives.

An endpoint returning HTTP `403` can still leak data in a response body, cache, or side effect. When designing negative tests, specify expected denied behavior at **every step** that can produce an effect.

### 8.2. Privacy Scope Goes Beyond PII in Databases

Identities in logs, session IDs, location metadata, identifiers, and third-party data may sit outside core business tables. Obligations and data classifications must be reviewed under applicable policies; never assume metadata is completely non-sensitive without analysis.

## 9. Environment, Deployment, Region, and Tenant Boundaries

Saying "assess application A" is insufficient because the same code can run with **different IAM, secrets, networks, features, data, and vendor integrations**.

| Dimension | Distinction to Specify | Common Mistake |
| --- | --- | --- |
| **Environment** | Dev, test, staging, preprod, production | Extrapolating staging PASS to production |
| **Cloud account/project** | Accounts, subscriptions, folders, or organizations | Scanning a sample account and reporting global PASS |
| **Region/location** | Where services run, data is stored, KMS is used | Concluding beyond observed regions |
| **Tenant cohort** | Trial, enterprise, regulated, internal tenants | Canary tenant PASS generalized to all tenants |
| **Release/artifact** | Commit, package, digest, IaC version | Scanning a mutable tag while deploying a different digest |
| **Feature flags** | Features enabled per group and timestamp | Testing with flag OFF and claiming flag ON is protected |
| **Identity class** | Customer, support, admin, service, break-glass | Human user PASS ignoring service roles |
| **Workload mode** | Sync API, queue, scheduled job, bulk export | Ignoring workers using the same data |
| **Disaster recovery** | Primary, standby, backup, failover region | DR path lacking equivalent auth/log policies |

Record **explicit value sets** or versioned inventory references, avoiding undefined `"all"`. A program may scope production first, but must disclose other environments and evaluate whether they have trust paths into production or contain production data.

### 9.1. Test Environments Can Also Be Attack Paths

A test environment that uses production credentials, holds customer data, or holds broad CI permissions cannot automatically be treated as "low-risk and out-of-scope." Scope must rest on **exposure and trust relationships**, not environment names.

## 10. Organizational Boundaries and Responsibilities

A security assurance program can span engineering, platform, product, SecOps, risk, legal, audit, and vendors. Scope definition must include **who does what and who can provide evidence**.

| Stakeholder | Role in Scoping |
| --- | --- |
| **Business owner** | Confirms criticality, impact, and subjects needing protection |
| **Asset/service owner** | Confirms system, dependencies, assets, environments, and roadmap |
| **Security architect/threat modeler** | Identifies trust boundaries, threats, and controls |
| **Control owner** | Defines control objectives, deployment population, and acceptance criteria |
| **Assurance program owner** | Owns methodology, coverage, cadence, and program reporting |
| **Security assurance reviewer** | Performs appropriately independent review of scope/evidence/claims |
| **Risk owner** | Decides residual risk and exceptions within delegated authority |
| **SecOps/operations** | Confirms telemetry, on-call, response, and runtime inventories |
| **Privacy/legal/compliance** | Identifies obligations and non-waivable boundaries where applicable |
| **Internal audit** | May independently assess governance and evidence per audit plan |
| **Vendor/third party** | Supplies evidence corresponding to shared responsibilities |

Writing "Security team owns everything" neither satisfies service-specific ownership needs nor guarantees Security has authority to deploy patches or alter permissions.

### 10.1. Scope of Decision Authority

Assurance leads can issue **conclusions on evidence sufficiency**. Authorized risk owners under policy can accept conditional residual risk. Release authorities authorize deployments. These authorities **must not be automatically conflated**.

An approved risk acceptance does not mean the underlying control passed. Marking a finding out of scope does not erase risk accountability if the asset actually shares the same data or trust boundary.

## 11. Third-Party and Shared-Responsibility Scoping

Many systems depend on cloud providers, SaaS, payment gateways, identity providers, MSPs, or subprocessors. Distinguish **organization-operated scope**, **scope outside direct control**, and **integration/shared areas where the organization remains accountable**.

### 11.1. Illustrative Matrix

| Subject | Organization's Direct Responsibility | Evidence to Consider |
| --- | --- | --- |
| Cloud managed database | Access config, data governance, backups, IAM, service usage | Effective config, key policies, restore evidence |
| Cloud provider underlying infrastructure | Provider's assigned share under service model | Provider reports/artifacts matching service, period, and scope |
| SaaS IdP | User lifecycle, federation, MFA/conditional access settings | Tenant config, login/role tests, provider assurance |
| External export/report vendor | Data minimization, token scopes, permissions, monitoring | Contract/DPA, integration tests, scoped vendor report |
| CI/CD hosted runner | Secrets access, deployment identities, artifact trust | Runner policy, provenance, audits, provider controls |
| MSP operating accounts | Approvals, monitoring, and functional authorization | RACI, service agreement, access/audit evidence |

**Do not interpret a vendor certification as assurance for the entire integrated product.** Inspect audit period, product/service, region, exclusions, complementary user entity controls (if any), and elements the organization must operate itself.

### 11.2. When Third Parties Cannot Be Directly Tested

Some vendor-operated controls do not allow pentesting or configuration access. The program can use **appropriate compensating evidence**: properly scoped provider reports, contractual controls, technical integration tests, monitoring rights, and independent assurance. However, record **confidence level and limitations**; never treat "inaccessible" as `NOT_APPLICABLE`.

## 12. Requirements, Policies, Obligations, and Control Mapping

Program scope is not merely an asset inventory; it also determines **which claims and controls must be assessed**.

### 12.1. Minimum Traceability

```mermaid
flowchart TD
    B["Business service + data context"] --> R["Risk scenarios & obligations"]
    R --> O["Security objectives"]
    O --> Q["Requirements / standards / policy versions"]
    Q --> C["Controls & responsible owners"]
    C --> P["Required asset / path population"]
    P --> T["Tests / assessment procedures"]
    T --> E["Evidence with scope, time, provenance"]
    E --> V{"Control claim supported?"}
    V -- "PASS with limits" --> A["Assurance conclusion"]
    V -- "FAIL / UNKNOWN" --> F["Finding / evidence gap / remediation"]
    F --> T
    A --> M["Monitoring, change triggers & review"]
    M --> P
```

This diagram guards against two errors: **controls with tests unrelated to objectives**, and **defined security objectives with no control or evidence accountable for proving them**.

### 12.2. Requirement Applicability

Each requirement should record:

- ID, version, source, effective date, objective.
- Applicability rule: which services/assets/data/environments must apply it.
- Owner and authority confirming applicability scope.
- Control mapping, criteria, and test procedures.
- Conditions for `NOT_APPLICABLE` with rationale and evidence.
- Approved exceptions if compliance cannot be met.
- Change triggers requiring applicability re-evaluation.

**`NOT_APPLICABLE` differs from `EXCEPTION_APPROVED`.** N/A states the requirement **does not apply given rules and context**; exception states the requirement **applies, yet a deviation is conditionally permitted**. Never reclassify a finding to N/A to avoid remediation.

## 13. Threat Modeling and Attack-Surface Scoping

A clear risk statement enables scoping **by exploitation path** rather than component name.

Example threat scenario:

> An attacker holding a tenant A token manipulates a resource ID or signed URL to access tenant B's invoice files via API, worker, cache, or object storage. Impact is unauthorized data disclosure; unknowns include new API routes, service identities, and storage read permissions.

From this scenario, scope must include:

1. Actor classes: tenant A/B customers, support staff, admins, service-worker identities.
2. Entry paths: single read, list/search, bulk export, async callback, signed URL, cache.
3. Trust boundaries: user ↔ gateway ↔ API; worker ↔ object storage; tenant contexts.
4. Resource classes: invoice data, metadata, export files, audit events.
5. IAM and KMS permissions: read/decrypt privileges across data plane and control plane.
6. Test evidence: negative/positive tests, runtime policies, object ACLs, traces, and source health.

### 13.1. Missing One Route Can Invalidate a Top Claim

If all GET `/invoices/{id}` tests PASS while `/exports/{job}/download` returns another tenant's file, the top claim "full tenant isolation passes" is **unsupported**. PASS evidence for the older routes remains valid **within that narrow scope**, yet cannot offset a FAIL on another path.

### 13.2. Attack Paths Can Cross Ownership Boundaries

A CI/CD administrative account with production deploy permissions falls in scope across multiple business services. Even if the runner sits outside a service repository, an attack path via build/release provenance can impact confidentiality/integrity across all services. Add shared-control testing and clarify ownership.

## 14. Temporal Scope: Snapshot, Period, and Continuous Monitoring

Security assurance can evaluate **point-in-time state** or **operation over a time period**. The two conclusions require different evidence.

| Type | What Can Be Proven | Evidence Examples | Limitations |
| --- | --- | --- | --- |
| **Point-in-time** | Control state/behavior at T within scope | Runtime IAM snapshot, negative test run | Does not prove full-quarter operation |
| **Period-based** | Control operated per criteria over period T1–T2 | Access reviews, log continuity, change events | Requires coverage, sampling, and gap handling |
| **Change-triggered** | Claim is re-evaluated on impactful changes | Deploy/IAM/KMS events, affected tests | Depends on event-source completeness |
| **Continuous/near-real-time** | Selected conditions monitored automatically on schedule/stream | Drift monitors, source-heartbeats, synthetic probes | Does not mean every control is tested every second |
| **Scheduled independent review** | Reviewers examine methodology/evidence on schedule | Audits, penetration testing, assurance reviews | A single engagement has finite scope |

### 14.1. Defining `as_of` and the Assessment Period

A scope statement must specify `as_of`, `assessment_period_start/end`, and late-event handling. Data uploaded today from observations last month **is not evidence of today's state**.

If claiming "100% of audit sources operated from day 1 through day 30," a single synthetic event on day 30 is insufficient. Continuity evidence and reporting of source-loss intervals are needed. When logs cannot be backfilled, disclose the **unknown interval** and its impact on conclusions.

### 14.2. Validity Limits of a Conclusion

A conclusion always carries **validity conditions**: version, scope, policy, source health, and absence of material change. Avoid assuming a universal TTL for all evidence; a high-risk change can invalidate a test **immediately upon occurrence**.

## 15. Testing Methods and Assurance Depth

After defining subjects, define **assessment rigor** matched to risk and control type.

| Assurance Technique | Suited For | Cannot Prove on Its Own |
| --- | --- | --- |
| Design/threat review | Architecture, trust assumptions, requirement mapping | Runtime enforces properly |
| SAST/SCA/secret scan | Code/dependency/secret patterns | Business authorization and effective cloud state |
| IaC/policy-as-code | Desired configuration pre-deploy | Absence of runtime drift |
| Runtime config verification | Actual IAM/network/storage state | All attack paths are unbypassable |
| Unit/property tests | Security invariants at logic layer | Production IdP/DB/cache integrate properly |
| Integration/negative tests | Denying unauthorized access and auth flows | Untested identities/paths/regions |
| End-to-end/abuse cases | Data flows and failure behavior | Absence of unknown attack paths |
| Detection testing | Events/alerts reaching SIEM/on-call | Absence of malicious activity when log sources lack |
| Restore/DR drill | Recoverability in a specific scenario | Other regions/keys/scenarios pass |
| Independent audit/pentest | Critical review, testing controls | Absolute assurance outside period/scope |

### 15.1. Selecting Depth Based on the Claim

If the claim is "service roles have least privilege," policy syntax scanning may be insufficient; **effective permission evaluation**, resource-level permission tests, and post-deploy change monitoring are needed.

If the claim is "all tenant exports are isolated," testing one route with one role is insufficient; an actor–action–resource matrix, export-path catalog, and negative tests are needed.

If the claim is "recovery meets RTO/RPO," backup job success is only one input; restores, integrity/decryption, and scenario timing are required.

## 16. Sampling: When to Sample and When Not To

Checking every event or transaction is not always practical. **Sampling can be valid** when methodology, population, risk, and conclusion objectives allow. However, sampling differs from omitting assets or implicitly assuming unchecked items PASS.

### 16.1. Components of a Sampling Plan

| Component | What to Define |
| --- | --- |
| **Population frame** | Complete list of eligible units, source, and version |
| **Sampling unit** | User access approval, change ticket, IAM identity, asset, event, or API route |
| **Method** | Random, stratified, risk-based/purposive, or full population |
| **Sample size** | Based on objective, risk, desired confidence, and resources |
| **Strata** | Severity, region, environment, privileged/non-privileged, time window |
| **Coverage checks** | Ensure critical groups or newly created units are not omitted |
| **Exceptions/deviations** | Replacement rules, failed samples, missing records |
| **Inference limits** | How far findings generalize to the population; risk-based samples carry bias |

### 16.2. Risk-Based Sampling Differs from Representative Statistical Sampling

A penetration test picks the **most dangerous paths** to find flaws; one cannot extrapolate "0 flaws on tested paths" to a 0% defect rate across the entire population. A random sample may support statistical inference if properly designed, yet risks missing a rare critical admin role.

Combine approaches:

- **Full enumeration** where feasible for strict requirements, such as production admin role inventories or enforcement across all in-scope API routes.
- **Targeted risk-based testing** for critical attack paths and past defect areas.
- **Methodical sampling** for recurring operations and event populations when appropriate.
- **Triggered retesting** after changes or counter-evidence.

Do not generalize a statistical sample result beyond its defined **population frame and methodology**.

### 16.3. A Failed Sample Cannot Be Replaced by an Easier One

If a selected change ticket lacks approval, it must not be swapped for another well-documented ticket to hit a passing sample count. Record the deviation and analyze impact; sample replacement may occur only under pre-defined rules.

## 17. Inclusion, Exclusion, Deferred, and Unknown: Four Distinct Decisions

A program must distinguish **included for assessment**, **not applicable**, **deferred**, and **insufficient data to decide**.

| Status | Meaning | Documentation Requirements |
| --- | --- | --- |
| **IN_SCOPE** | Subject belongs to the population requiring assessment | Owner, rationale, controls, period |
| **OUT_OF_SCOPE_JUSTIFIED** | Outside the specific program/scope under justified rules | Rationale, boundary, policy/owner approval if required |
| **DEFERRED** | Subject requires governance, but assessment is rescheduled | Risk rationale, due date, owner, compensating monitoring |
| **UNCLASSIFIED** | Insufficient information to determine applicability/risk tier | Intake owner, classification deadline; never treated as N/A |
| **IN_SCOPE_EVIDENCE_MISSING** | Must be assessed, yet lacks valid evidence | Source gap, owner, action |
| **EXCEPTION_APPROVED** | Requirement applies, yet a deviation is conditionally approved | Risk owner/authority, scope, expiry, controls |
| **CLOSED/DECOMMISSIONED_VERIFIED** | Asset no longer active/in scope with proof | Inventory, decommission & data-removal evidence |

**`DEFERRED` is not `OUT_OF_SCOPE`.** A production service lacking staffing for assessment still carries risk and must appear in the program backlog. An organization also cannot unilaterally drop an asset from scope to evade mandatory external obligations.

### 17.1. Exclusion Record Template

An exclusion should record at least:

- Exact `asset/service/control`, scope, and ID.
- Rationale grounded in applicability or boundaries.
- Evidence proving the rationale, e.g., verified asset decommissioning.
- Decision date, authorized approver, policy version.
- Remaining dependencies and impact on in-scope services.
- Review/expiry or change triggers as needed.
- What **cannot be concluded** based on the exclusion.

If an in-scope service still sends customer data to an excluded vendor, those **data flows and integration controls** may still lie in the organization's scope. Never use a vendor's exclusion as a boundary to mask internal responsibilities.

## 18. Formal Scope Statement

A strong **scope statement** must be usable by engineering, risk, audit, and leadership while preserving shared understanding of the exact subject.

### 18.1. Minimum Structure

1. **Purpose:** security objectives and assurance intent.
2. **Subject:** business services, deployable components, and inventory version.
3. **Boundaries:** organizational, environment, cloud/account/region, tenant, identity, data.
4. **Requirements:** policy/standard/control applicability and versions.
5. **Threat/risk basis:** risk scenarios, criticality, appetite, and prioritization.
6. **Approach:** evidence sources, tests, assessment methods, sampling.
7. **Temporal scope:** period, snapshot, and cadence.
8. **Third-party interfaces:** responsibilities, evidence, and limitations.
9. **Exclusions/deferred/unclassified:** lists, rationale, owners, reviews.
10. **Coverage and confidence:** numerator/denominator rules, unknown handling.
11. **Governance:** owners, reviewers, authority, approvals, and conflict resolution.
12. **Change management:** triggers, re-scoping, historical versioning.
13. **Conclusion limits:** what statements can and cannot be made.

### 18.2. Short Example Scope Statement

> "Assurance program v1 evaluates tenant authorization, privileged IAM, data encryption, security logging, software supply chain, and recovery readiness controls for the production services listed in inventory `INV-BILLING-01`, across the cloud accounts/regions listed in Appendix S, during 10/01–12/31 under approved metrics and policy versions. Identity classes include customer, support, admin, and non-human workloads. The external reporting vendor is assessed by interface and shared-responsibility controls; no claim is made of direct inspection of all vendor internals. Unclassified services, new accounts lacking evidence, and unexecuted tests are reported separately and are not counted as PASS. Any material change to API routes, tenant scope, IAM, KMS, or log sources triggers revalidation."

This is an **example of phrasing**, not a real program or mandatory assessment period. An official statement must bind IDs/versions and traceable subject lists.

## 19. Designing Scope-Aware Evidence from the Start

A check is trustworthy only if its evidence specifies **which subject was observed**, by what method, and when.

| Evidence Metadata | Meaning |
| --- | --- |
| `evidence_id`, `test_run_id` | Identification and re-traceability |
| `claim_id`, `requirement_id`, `control_id` | Rationale for why evidence is needed |
| `service_id`, `asset_ids`, `account/region` | Subjects inspected |
| `identity_class`, `route`, `resource_type`, `tenant_scope` | Scenario and trust boundary |
| `source`, `collector`, `tool_version`, `rule_pack` | Provenance and method |
| `build_digest`, `config_revision`, `policy_version` | Exact state verified |
| `observed_at`, `test_run_at`, `period_start/end` | Timestamps/freshness |
| `expected_result`, `actual_result`, `verdict` | Outcome and criteria |
| `source_health`, `missing_population` | Coverage and unknowns |
| `limitations`, `assumptions`, `reviewed_by` | Limitations, reviewer, and confidence |
| `artifact_ref`, `integrity_ref` | Storage location and integrity control |

### 19.1. An Evidence Scope Mismatch Example

Test `T-AUTHZ-001` PASSes on staging build B, identity `customer-user`, and endpoint `/invoices/{id}`. It **does not prove** IAM permissions of `export-worker` in production region B. Claims about the worker require separate evidence or justified inference with clear limits.

### 19.2. Missing-Source Evidence

If a scanner cannot read cloud account X, mark `SOURCE_UNAVAILABLE` or `UNKNOWN_COVERAGE` with the corresponding asset count. An `empty result` means only that no findings were received from the scanned portion; account X cannot automatically be treated as compliant.

## 20. Assurance Case and Conclusion Limits

Scope can be represented using **Claim–Argument–Evidence** or Goal Structuring Notation (GSN) if the program uses that modeling approach. What matters is binding arguments to the **assumptions and contexts** under which claims hold.

Example top claim:

> "During period K, production services and control–asset pairs in set S satisfy selected security requirements at the specified evidence level and confidence."

The top claim must decompose into:

- **G1 – Applicability:** population and requirement mapping are complete, with exceptions/unknowns disclosed.
- **G2 – Design:** controls fit in-scope risk scenarios.
- **G3 – Implementation:** controls are deployed across the right environments/assets/versions.
- **G4 – Operating:** controls operated effectively during the period without unexplained material gaps.
- **G5 – Evidence quality:** provenance, freshness, completeness, and independent review are adequate.
- **G6 – Governance:** findings, exceptions, and residual risks are handled per authority.

If `G1` fails due to missing inventory, the claim "all of production" cannot be supported even if all tested samples PASS.

### 20.1. GSN-Like Diagram

```mermaid
flowchart TD
    G["Top claim: controls in S satisfy objectives in period K"] --> A["Scope & requirement applicability"]
    G --> B["Design / implementation / operating effectiveness"]
    G --> C["Evidence quality & provenance"]
    G --> D["Findings, exceptions & residual risk governance"]
    A --> E1["Inventory, data flows, owners, exclusions"]
    B --> E2["Negative tests, configs, operating logs, restores"]
    C --> E3["Source health, period, build, test scope"]
    D --> E4["Finding register, approvals, retests"]
    X["Defeaters: unknown account, new route, collector outage"] -.-> G
```

A **defeater** is a condition or piece of evidence that refutes or weakens an argument. For instance, adding a new region after the scope statement is approved, or discovering a negative test leaking cross-tenant data, may require narrowing or revoking the claim.

## 21. Designing Multi-Level Scope and Shared Controls

A large program typically spans multiple business units, services, and control layers. A **scope hierarchy** can be used:

```text
Organization / assurance program
  ├─ Business capability: payments
  │   ├─ Service: payment-api
  │   ├─ Shared controls: IAM, KMS, CI/CD, logging
  │   └─ Vendor interface: payment gateway
  ├─ Business capability: invoicing
  │   ├─ Service: invoice-api
  │   ├─ Service: export-worker
  │   ├─ Data: billing-db, object storage
  │   └─ Shared controls: IAM, KMS, CI/CD, logging
  └─ Platform controls
      ├─ Organization cloud policies
      ├─ Asset inventory / service ownership
      ├─ Security monitoring & incident response
      └─ Backup & recovery
```

A shared control can be assessed centrally **if** deployment scope, ownership, config variations, and evidence adequately support each service. Do not clone an IAM policy PASS result from account A to account B if effective permissions differ.

### 21.1. Scope Composition

Service-level conclusions can aggregate shared-control claims, but each claim must retain:

- Version/config conditions of the shared control.
- Service connections and responsibilities.
- Time period and region/account covered by evidence.
- Findings/exceptions impacting the service.
- `UNKNOWN` status if any dependency remains unassessed.

**Aggregation is not averaging security scores.** A single shared IAM bypass can be a blocker even if 99 other control–asset pairs PASS.

## 22. Roles, RACI, and Scope Approval Authority

Scope must not be changed unilaterally by report authors to improve KPIs. Minimum governance is required.

| Decision | Accountable Under Example Model | Executors / Reviewers |
| --- | --- | --- |
| Confirm business criticality | Business owner | Product, risk, security |
| Define technical boundaries and inventory | Service/asset owner | Platform/SRE, architects |
| Map risks and requirements | Security/risk owner per governance | Threat modeler, compliance |
| Select control/test scope | Assurance program owner | Control owners, security reviewer |
| Approve major exclusions | Policy-designated authority | Risk/compliance, business owner |
| Approve sampling method | Assurance methodology owner | Reviewer, control owner |
| Collect evidence and maintain source health | Technical/operations owner | Test automation, SecOps |
| Issue assurance conclusion | Reviewer/assurance authority | Control owner supplies evidence |
| Accept residual risk | Delegated risk owner | Security, legal/privacy as needed |
| Expand/narrow scope after changes | Program owner per change governance | Risk/asset/control owners |
| Execute remediation and retest | Technical owner + appropriate independent verification | Security tester, SecOps |

### 22.1. Separating Review and Decision

Control owners may confirm that a test PASSed; assurance reviewers must check that **the test matches the right claim, right scope, and sufficient evidence**. Risk owners may accept risk within authority; that does not change `CONTROL_FAILED` to PASS.

If a security reviewer objects to an exclusion because an attack path went unexamined, the record must preserve **the objection, decision authority, and impact on conclusions**—never delete dissent to keep a dashboard green.

## 23. Scoping Workflow from Initiation to Approval

A suitable workflow for initial program design:

1. **Initiate mandate:** business/security objectives, sponsor, resources, period, and success criteria.
2. **Harvest inventory:** business services, data stores, components, identities, accounts, vendors.
3. **Classify:** business criticality, data sensitivity, attack surfaces, and risk tiers.
4. **Draw boundaries:** assets, data flows, dependencies, trust boundaries, control ownership.
5. **Map obligations/requirements:** applicable standards, policies, and controls.
6. **Select assurance activities:** design tests, evidence sources, sampling, and cadence.
7. **Define coverage targets:** required population, unknown handling, source health.
8. **Record exclusions/deferred items:** rationale, risk, owner, deadline, approval, and triggers.
9. **Balance feasibility:** capacity/tool access, test permissions, dependencies, and phased plans.
10. **Independent challenge:** reviewer challenges missed scope and assumptions.
11. **Approval:** publish scope version, owners, and limitations.
12. **Operationalize:** assign control–asset pairs, test schedules, evidence owners, dashboards.
13. **Re-scope:** handle new assets, incidents, releases, regulation changes, and stale evidence.

### 23.1. Tangible Outputs

A scoping cycle should not end at slides. Produce at minimum:

- Scope statement and ID/version.
- Reconciled population/asset inventory.
- Risk–objective–requirement–control–test mapping.
- Evidence catalog and collection sources.
- Inclusion/exclusion/deferred/unknown register.
- Owner and escalation matrix.
- Assurance cadence, gates, and change triggers.
- Baseline coverage report with limitations.

## 24. Scope-as-Data Example in YAML

This sample illustrates **how to model the data**, not a production configuration or real assessment result.

```yaml
assurance_scope:
  id: ASP-BILLING-2026-001
  version: 1
  status: PENDING_APPROVAL
  service_name: SECURITY_SECURITY_ASSURANCE
  title: "Production billing platform assurance scope"
  purpose:
    - "Verify tenant confidentiality and privileged access controls"
    - "Evaluate logging, artifact integrity and recovery readiness"
  subject:
    business_capabilities: [invoicing, payments]
    services: [invoice-api, export-worker, payment-api]
    environments: [production]
    cloud_accounts: [prod-billing-a, prod-billing-b]
    regions: [region-a, region-b]
    identity_classes:
      - customer_user
      - support_user
      - human_admin
      - service_identity
  data_scope:
    classifications: [confidential, restricted]
    flows:
      - invoice_read
      - invoice_export
      - payment_authorization
      - audit_export
    dependencies:
      - billing_db
      - object_storage
      - identity_provider
      - kms
      - logging_pipeline
  risk_basis:
    methodology: "Internal risk rubric v3"
    required_risks:
      - cross_tenant_read
      - privileged_access
      - unauthorized_payment_change
      - unrecoverable_backup
  requirements_and_controls:
    - requirement_id: REQ-TENANT-BOUNDARY-01
      controls: [CTL-RESOURCE-AUTHZ, CTL-EXPORT-ACCESS]
      tests: [T-AUTHZ-NEGATIVE, T-SIGNED-URL-ACCESS]
    - requirement_id: REQ-IAM-01
      controls: [CTL-LEAST-PRIVILEGE]
      tests: [T-EFFECTIVE-IAM]
    - requirement_id: REQ-LOG-01
      controls: [CTL-AUDIT-LOGGING]
      tests: [T-LOG-E2E, T-LOG-SOURCE-HEALTH]
  assessment:
    point_in_time_as_of: "2026-11-28T00:00:00Z"
    period_start: "2026-11-01T00:00:00Z"
    period_end: "2026-11-28T00:00:00Z"
    method: "Risk-based tests with explicit full-population rules"
    missing_evidence_policy: UNKNOWN_NOT_PASS
  boundaries:
    third_parties:
      - vendor: example-reporting-saas
        direct_source_review: false
        in_scope_interface_controls: true
        evidence_requirement: "Scoped provider assurance + integration tests"
  exclusions:
    - id: EX-DEV-001
      subject: dev-lab-without-production-access
      rationale: "Separate sandbox with no production data or trust path"
      evidence_ref: "pending:network-and-data-flow-verification"
      approval_status: PENDING
  known_unknowns:
    - "A new export-worker route needs inventory reconciliation"
    - "Service-role evidence for region-b is not yet collected"
  governance:
    program_owner: security_assurance_program
    service_owner: billing_platform_team
    security_reviewer: security_assurance_team
    risk_owner: billing_business_owner
    approved_by: null
    next_review_at: null
    revalidate_on:
      - new_service_or_cloud_account
      - new_tenant_or_data_classification
      - authorization_or_iam_change
      - kms_or_logging_source_change
      - incident_or_security_regression
```

**Crucial point:** `status: PENDING_APPROVAL`, `approved_by: null`, and an exclusion lacking supporting evidence mean the record is **not yet approved**. `known_unknowns` must appear in dashboards and supplemental collection plans; these items must not be treated as passing.

### 24.1. Distinguishing Design Samples from Actual Populations

Lists in YAML must be reconciled against the latest inventory, deployment, identity, and data-flow sources. Listing `regions: [region-a, region-b]` does not by itself prove only two regions exist. Add `inventory_ref`, `last_reconciled_at`, `population_checksum/version`, and snapshot IDs to aid auditing.

## 25. Measuring Coverage and Denominator Integrity

Every coverage metric needs **counting unit, population, timeframe, and unknown handling**. A program cannot be measured by a generic "compliant" percentage.

Given \(N\) units **required for assessment**:

\[
\text{Evidence coverage}=\frac{\text{Units with valid evidence}}{N}
\]

\[
\text{Verified PASS coverage}=\frac{\text{Units with sufficient passing evidence}}{N}
\]

\[
\text{Observed PASS rate}=\frac{\text{Units PASS}}{\text{Validly evaluated units}}
\]

`UNKNOWN/NOT_TESTED` units **remain in the required denominator**, unless a valid applicability change decision with preserved history occurred.

### 25.1. Example: 40 Services in the Catalog

At snapshot T, the organization has 40 services in the catalog confirmed by business/platform owners:

| Program Selection Status | Count | Interpretation |
| --- | ---: | --- |
| `IN_SCOPE` for main assessment cycle | 28 | Must have control evidence during period |
| `DEFERRED` with owner and due date | 7 | Not checked this cycle; remains in portfolio risk |
| `OUT_OF_SCOPE_JUSTIFIED` | 3 | Justified with proof of unrelated boundaries |
| `UNCLASSIFIED` | 2 | Insufficient data; requires triage |
| **Total** | **40** | Never treat 2 unclassified services as N/A |

Among the **28 IN_SCOPE services**, suppose each service has a **service-level assurance verdict** aggregated under uniform acceptance criteria:

| Verdict Among 28 Services | Count |
| --- | ---: |
| `VERIFIED_PASS` | 20 |
| `VERIFIED_FAIL` | 4 |
| `UNKNOWN/INSUFFICIENT` | 4 |
| **Total** | **28** |

Then:

- **Evidence coverage:** `(20+4)/28 = 24/28 ≈ 85.71%`.
- **Verified PASS coverage:** `20/28 ≈ 71.43%`.
- **Observed PASS rate:** `20/24 ≈ 83.33%`.
- **Unknown within in-scope:** `4/28 ≈ 14.29%`.
- **Program scope selection ratio:** `28/40 = 70%` of catalog services entered the main cycle. This is a **selection ratio**, not a security compliance rate.

The seven deferred and two unclassified services must still appear in portfolio reporting; do not assert "71.43% of all services are secure." The three excluded services must also have their exclusion rationale verified and revisited on changes.

### 25.2. Service-Level Verdicts Are Conditional Aggregations

If a service has 12 controls—11 PASS and one verified critical authorization failure—**the service cannot become PASS simply because the average is nearly 92%**. Aggregation rules must explicitly define blockers, unknowns, control weightings, and assurance dependencies.

## 26. Launching Under Constrained Resources

When first designing a program, an organization may lack complete inventory, tooling, or reviewers to inspect everything in one cycle. A **phased scope** can be built, provided gaps are reported honestly.

| Illustrative Phase | Goal | Outputs |
| --- | --- | --- |
| **0 – Foundation** | Mandate, owners, minimum inventory, risk and data classification | Scope registry v0 and unknown list |
| **1 – Critical Path** | Assess IAM, tenant/data access, KMS, logging, recovery for critical services | Security claims and evidence on priority scopes |
| **2 – Expand** | Add remaining services/regions, SDLC/CI/CD, vendors, routine reviews | Growing coverage with versions and denominators |
| **3 – Continuous** | Event-triggered revalidation, integrated evidence, drift detection | Claims updated on changes and source health |
| **4 – Optimize** | Improve test quality, root-cause prevention, and governance | CAPA outcomes and Goodhart-resistant metrics |

Do not call Phase 1 a "completed enterprise-wide program." Document **unassessed subjects, risk levels, and remediation plans**, while prioritizing any active exploitation or control failures.

### 26.1. From Narrow-and-True to Broad-and-Reliable

Establishing a **well-verified initial scope** for critical controls and expanding systematically is far better than claiming "100% of systems scanned" without a trustworthy asset inventory. However, a narrow scope must not hide assets the organization is obligated to inspect.

## 27. Feasibility Constraints, Capacity, and Execution Planning

An unexecutable scope statement provides no assurance. Assess feasibility:

- Do scanners/collectors have read access to all in-scope accounts/regions?
- Does test data represent tenant classes without exposing real data?
- Are control owners and reviewers sufficiently segregated?
- Do safe change windows exist for negative testing and recovery exercises?
- Does the evidence store protect sensitive data, versioning, and retention?
- Do contracts/rights allow timely evidence retrieval from third parties?
- Is capacity allocated for remediation, retest, and finding follow-up?
- Do monitoring sources have heartbeats to detect coverage loss?
- Are threat modeling, cloud IAM, application authz, and audit sampling skills available?
- Is there a plan to handle severe findings uncovered by testing?

### 27.1. Capacity Plans Are Not Grounds to Remove Risk

If the program lacks staff to inspect two cloud accounts, mark them `DEFERRED` or `UNKNOWN_COVERAGE` with appropriate owners, risks, deadlines, and escalations. Never edit scope down to one account and report "100% full coverage."

Capacity is typically planned at the level of **assessment units** or **control–asset pairs** rather than service counts alone: one shared IAM control can span hundreds of identities; one tenant-isolation test matrix can have many actor×action×resource combinations.

## 28. Scope Changes: Continuous Scoping and Evidence Invalidation

**Scope is not a document signed once and frozen forever.** As services, data flows, threats, or responsibilities change, the assurance program must evaluate what needs to be added and which evidence must be re-evaluated.

```mermaid
flowchart TD
    I["Approved scope + inventory + requirement map"] --> E["Change/incident/vendor/asset event"]
    E --> D{"Affects risk, control, or population?"}
    D -- "No, justified" --> K["Record rationale and continue monitoring"]
    D -- "Yes / unclear" --> R["Re-scope impacted assets, claims, and owners"]
    R --> A["Update requirements, tests, evidence expectations"]
    A --> V["Revalidate affected controls/evidence"]
    V --> Q{"PASS, FAIL, or UNKNOWN?"}
    Q -- "PASS within scope" --> B["Approve scope revision + baseline"]
    Q -- "FAIL" --> F["Finding, containment/remediation"]
    Q -- "UNKNOWN" --> G["Evidence gap, hold claim, source repair"]
    F --> V
    G --> V
    B --> I
    K --> I
```

### 28.1. Key Triggers

| Trigger | Scope Part to Re-examine | Actions Needed |
| --- | --- | --- |
| New service/endpoint | API inventory, authz, logging, change gates | Add controls, actor/resource negative tests |
| New cloud account/region | Cloud baselines, IAM, KMS, audit sources | Onboarding, effective-state, and source-health |
| New data/tenant class | Privacy, tenant boundaries, data flows | Reclassify impact and applicability |
| New vendor/subprocessor | Shared responsibility and contracts | Reassess controls/evidence and access |
| Authentication/IAM change | Role mapping, privileged identities, sessions | Retest scope and least privilege |
| KMS/key rotation | Encryption/recovery | Key policy, decrypt, and restore tests |
| Incident/pentest finding | Assumptions, attack paths, and residual risk | Add scope/finding, threat model/retest |
| Collector/scanner outage | Evidence coverage and operating conclusion | Record UNKNOWN, restore source |
| Requirement/policy change | Applicability and acceptance criteria | Map control/test versions, reapprove |
| Asset decommissioning | Population and dependencies | Verify data removal and no remaining trust paths |
| Business service becomes critical | Risk tier, cadence, and test depth | Update assurance coverage plan |

### 28.2. Decision History Must Not Be Overwritten

When two cloud accounts are added, total population grows. Dashboards must display denominator changes or use comparable cohorts for trend analysis; never retroactively alter prior periods to create an illusion of "always 100%."

Store `scope_version`, `changed_at`, `change_reason`, `approved_by`, `old/new population`, evidence impact, and claim impact. If a past inventory error is discovered, a **transparent restatement** may be needed rather than quietly editing historical reports.

## 29. Evaluator-Style Scope Logic

Tooling can help manage applicability and evidence expectations, but **it cannot replace reviewers or risk owners**. The following pseudocode illustrates how to separate scoped, excluded, deferred, and unknown items.

```text
function classifyScopeUnit(unit, scopePolicy, inventorySnapshot, asOf):
    facts = loadVerifiedFacts(unit, inventorySnapshot, asOf)

    if facts.identityOrOwnershipUnknown:
        return UNCLASSIFIED("MISSING_OWNER_OR_IDENTITY")

    if facts.dataClassificationUnknown or facts.trustPathsUnknown:
        return UNCLASSIFIED("MISSING_RISK_CONTEXT")

    requirements = applicableRequirements(facts, scopePolicy)

    if requirements is empty:
        return OUT_OF_SCOPE_JUSTIFIED(
            rationale=reviewedApplicabilityReason(facts, scopePolicy),
            evidence=verifiedBoundaryEvidence(facts)
        ) only if rationaleAndEvidenceApproved()
        else return UNCLASSIFIED("EXCLUSION_NOT_VERIFIED")

    if explicitlyDeferredByApprovedPlan(unit, requirements, asOf):
        return DEFERRED(
            owner=approvedPlan.owner,
            due=approvedPlan.due,
            risk=approvedPlan.residualRisk
        )

    expected = deriveControlAssetTestPopulation(unit, requirements)

    evidence = getScopedEvidence(unit, expected, asOf)
    if not sourceHealthyAndEvidenceComplete(evidence, expected):
        return IN_SCOPE_EVIDENCE_MISSING(expected, missingPopulation(evidence))

    if anyVerifiedRequiredControlFailure(evidence):
        return IN_SCOPE_VERIFIED_FAIL(evidence.failures)

    if anyRequiredTestUnknownOrStale(evidence):
        return IN_SCOPE_INSUFFICIENT(evidence.gaps)

    return IN_SCOPE_VERIFIED_PASS(
        scope=expected,
        evidenceRefs=evidence.refs,
        limitations=evidence.limitations
    )
```

### 29.1. Evaluator Invariants

- Unclassified does not mean inapplicable.
- An unsubstantiated exclusion **must not shrink the population**.
- Deferred items carry an owner, due date, and risk context; they are never treated as PASS.
- Verified FAIL findings must remain visible, never drowned out by PASS counts.
- Required tests in `NOT_RUN/ERROR/STALE` never become PASS.
- `PASS` holds strictly within the **claim, environment, asset, and period** of the evidence.
- Risk acceptances or waivers do not alter control verdicts.
- Historical conclusions and scope history must be reconstructible at past points in time.

**This snippet is pseudocode only.** Real systems must verify sources, approval authority, event ordering, policy versions, compound requirements, and exceptions. If `requirements` is non-empty yet lacks corresponding tests, that is a **coverage gap** that must enter the expected population.

## 30. Case Study: Scoping a Multi-Tenant Invoicing SaaS Program

### 30.1. Hypothetical Context

An enterprise operates a SaaS platform comprising:

- Business services: invoicing, payments, exports, customer accounts, and customer support.
- Components: `invoice-api`, `payment-api`, `export-worker`, `billing-db`, object storage, cache, message queue.
- Shared platform: IdP, cloud organization policies, KMS, CI/CD, artifact registry, SIEM, backup/DR.
- External parties: cloud provider, SaaS IdP, reporting vendor.
- Environments: multi-account/multi-region production, staging, and test environments.
- Data: invoice content, metadata, payment attributes, secrets, audit logs, and backups.

The new program must deploy assurance in its first quarter, prioritizing **tenant confidentiality, payment integrity, privileged access, auditability, and recoverability**. Assume the program owner has access to inventories and test results, but **lacks permission to directly test the cloud provider's internal infrastructure**.

### 30.2. Defining Scope Axes

| Axis | Items to Include | Limits / Action Items |
| --- | --- | --- |
| **Business services** | In-scope customer/data-handling production services | Catalog must reconcile with deployments |
| **Data** | Invoice/payment/customer data, logs, backups, exports | Map data flows to vendor |
| **Access** | Customer, support, admin, worker/automation | Do not test human users only |
| **Environments** | Production accounts/regions; staging for testing | Staging evidence does not infer full runtime |
| **Boundaries** | API, queue, object storage, IdP, KMS, CI/CD, SIEM | Map trust paths and shared controls |
| **Controls** | Authn/authz, IAM, data protection, logging, release, recovery | Each control has acceptance criteria |
| **Third party** | Vendor integration, provider evidence | Do not claim direct audit of provider internals |
| **Time** | Pre-release snapshots and monthly operating periods | Clear milestones and change triggers |
| **Exclusions** | Isolated labs if proof confirms no production link | Do not exclude because "hard to test" |
| **Unknowns** | New account lacking scanner, untested new routes | Owners, SLAs, and gap reporting |

### 30.3. Analyzing a Critical Path

A negative test returns a signed URL that a tenant A actor can use to read tenant B's file. That fact is a **verified security failure** once the test and scope are validated, not merely `test coverage unknown`.

Program scope must cover:

1. API endpoint issuing signed URLs and checking resource authorization.
2. Worker generating files, tenant context, and ownership.
3. Object storage ACLs, signed URL scope/TTL, and cache behavior.
4. Service identity permissions and KMS decrypt/use rights.
5. Audit events from API/worker/object access.
6. Batch/export routes, privileged/support paths, and impacted regions.
7. Containment/incident triage, remediation/retest, and evidence retention.

Scope cannot be narrowed to `/invoices/{id}` to report "tenant isolation PASS," because **the threat scenario already identified an attack path via exports**.

### 30.4. Analyzing a New Account Lacking a Collector

Suppose production has two in-scope cloud accounts A/B; cloud account C is added. Scanners and audit collectors do not yet have read access to C.

- A/B can achieve verified PASS within their own scope.
- C must enter the **required population upon onboarding**, or receive an intake/unknown status with an owner if applicability is undetermined.
- Never treat "no findings in C" as compliant.
- The program must fix source permissions, run baselines/tests, and inspect shared controls.
- Scope and evidence validity must be versioned when adding C.

### 30.5. Proposed Assurance Phases

**Initial phase:** production inventory, tenant authorization, privileged IAM, cloud organization policies, KMS key usage, audit logging, and restore readiness for critical services.

**Next phase:** coverage across remaining services, vendor integrations, CI/CD provenance, detection engineering, and source-health/drift automation.

**Continuous phase:** every material release, asset onboarding, key policy change, and incident triggers revalidation; review CAPA, open findings, exceptions, and aging.

Phasing does not eliminate mandatory control obligations; unassessed areas remain visible in the risk/program backlog.

### 30.6. Sample Assurance Statement

> "Assurance program scope version S covers production services in inventory I, listed control families C, listed cloud accounts/regions R, and identity classes and data flows D for inspection period K. Evidence for authorization, IAM, logging, build integrity, and recovery supports conclusions strictly within verified component–control pairs. Unclassified assets, collectors lacking permissions, untested routes, and third-party controls outside direct observation are reported separately. A verified failure on cross-tenant data export remains a blocker for the tenant-confidentiality claim across affected scope and is not offset by passing tests on other components."

This is an **illustrative statement**, not evidence or a conclusion on a real system.

## 31. Governance Metrics for Scope and Assurance Coverage

Scope quality requires dedicated KPIs rather than counting tickets or percentage of tests PASS.

| Metric | Denominator and Purpose | Notes |
| --- | --- | --- |
| **Inventory classification coverage** | Classified services/assets / total known | Must report discovered unknowns |
| **Ownership coverage** | Assets with valid owners / population | A name alone is insufficient without authority to act |
| **Requirement mapping coverage** | Required objectives with controls/owners / total applicable objectives | Mapping does not prove effectiveness |
| **Evidence coverage** | Control–asset pairs with valid evidence / total required pairs | Do not drop UNKNOWN |
| **Verified PASS coverage** | Required pairs with full passing tests / total required pairs | Separate critical findings |
| **Evidence freshness** | Still-representative evidence / required evidence set | Change-triggered invalidation |
| **Source-health coverage** | Healthy, authorized sources / required sources | Missing source does not mean zero violations |
| **Scope-change response time** | Time from material event to re-scoping | Distinguish event-time from recorded-time |
| **Unclassified aging** | Age of unclassified assets | Risk of shadow infrastructure |
| **Exclusion review overdue** | Exclusions overdue or lacking evidence | Never use permanent exclusions |
| **Deferred risk aging** | Age and tier of unassessed items | Never turn deferred into compliant |
| **Claim traceability completeness** | Claims with full risk→evidence→review chains | Existing links do not guarantee valid evidence |
| **Third-party evidence coverage** | Integration obligations with evidence / total applicable | Vendor reports have scope/period |
| **Remediation backlog in scope** | Open findings and risk levels in population | Acceptance is not closure |

### 31.1. How Can KPIs Be Gamed?

If program owners are evaluated solely on "100% coverage," they may inadvertently shrink the denominator by excluding hard items, downgrading risk tiers, dropping expired exceptions, or counting only scanners with healthy sources. Disclose **full population, exclusions, deferred, unknown, reason codes, and scope version** alongside PASS rates.

A sound dashboard separates: **what is in scope**, **what was observed**, **what passed**, **what failed**, **what remains unknown**, and **what changed since prior snapshot**.

## 32. Typical Pitfalls in Scope Design

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating scanner scope as full program scope | Misses data flows, human/process, recovery | Business/risk-driven scope |
| Conflating program scope with a single audit period | Conclusions exceed evidence | Layer scopes and specify claims clearly |
| Listing only code repositories | Misses IAM, KMS, CI/CD, vendors | Dependency and trust-boundary mapping |
| Omitting service identities | Privilege escalation outside tests | Full identity population |
| Treating staging like production | Wrong configs/environment | Runtime/effective-state verification |
| Excluding assets when scanners lose access | False green dashboard | Unknown/source-health reporting |
| Treating N/A as equivalent to exception | Drops applicable obligations | Applicability rationale and authority |
| Writing "all regions" without an inventory | Unverifiable scope | Inventory version, explicit regions |
| Treating a vendor cert as full integration pass | Shared responsibilities missed | Interface controls + scoped provider report |
| Using upload timestamp as freshness | Old data looks fresh | Observation/period and change triggers |
| Extrapolating high-risk samples to whole population | Selection bias | Document inference limits |
| Counting multiple passing tests on one route | Hides untested paths | Coverage by requirement/path population |
| Swapping a failed sample for an easy one | False reporting | Predefined sampling method |
| Not updating scope when adding accounts | Shadow accounts outside program | Continuous intake/reconciliation |
| Omitting DR/backup as "not security" | Unproven availability/recoverability | Full security-objective mapping |
| Failing to separate owner and risk authority | Unaccountable decisions | RACI and approval rules |
| Having only design evidence | Unknown whether controls operate | Design + implementation + operating evidence |
| Using risk acceptance to change FAIL to PASS | Hides control failures | Separate risk decisions and results |
| Ignoring material changes after tests | Stale evidence still used | Event-driven invalidation |
| Failing to retain scope history | Cannot reconstruct prior audits | Versioning, approvals, and restatements |
| Defining metrics before counting units | Contradictory denominators | Define units/population first |
| Mishandling sensitive data in evidence | Introduces new exposure | Access-controlled evidence store, redaction |

## 33. Scoping Process Test Matrix

Beyond testing technical controls, test the **scoping selection logic** to avoid inadvertently producing false assurance.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| **SCP-01** | New production service appears with no owner | `UNCLASSIFIED`, intake alert; never auto `OUT_OF_SCOPE` |
| **SCP-02** | New production cloud account lacks scanner permissions | UNKNOWN coverage, source-fix owner and deadline |
| **SCP-03** | Tenant A user reads file B via export | Verified FAIL, add affected paths to scope |
| **SCP-04** | Existing API routes PASS while export route is untested | Overall claim not PASS; record gap |
| **SCP-05** | Only human IAM checked yet report claims all identities | Scope mismatch; require service/admin identities |
| **SCP-06** | Staging tests PASS, production runs different build digest | Evidence insufficient for production |
| **SCP-07** | Asset marked N/A without rule/approval | `EXCLUSION_NOT_VERIFIED` |
| **SCP-08** | Valid exception counted as control PASS | Reject merge; keep decision separate |
| **SCP-09** | Service deferred due to staffing removed from report | Portfolio risk coverage wrong; must report deferred |
| **SCP-10** | Vendor report right type but wrong period/product | Evidence out-of-scope/stale |
| **SCP-11** | Provider audit report used to prove customer config | Shared-responsibility gap |
| **SCP-12** | Audit over one month extrapolated to full quarter | Temporal claim mismatch |
| **SCP-13** | Asset decommissioned yet tokens/data flows remain | Reject unverified exclusion |
| **SCP-14** | Feature flag opens new cohort after test | Re-scope and retest relevant controls |
| **SCP-15** | Manual IAM change widens shared role permissions | Invalidate affected services/claims |
| **SCP-16** | Control–asset pair has required test `NOT_RUN` | Unknown, not PASS |
| **SCP-17** | One required control FAILs while 99 others PASS | Block overall claim PASS if blocker |
| **SCP-18** | Scanner rule version changes between periods | Annotate measurement change, avoid false comparison |
| **SCP-19** | Two evidence sources share the same failing collector | Do not treat as independent confirmation |
| **SCP-20** | New KMS policy causes restore to fail | Recovery claim FAILs on tested scope |
| **SCP-21** | Account region B marked IN_SCOPE yet region-specific log source missing | Evidence gap and follow-up |
| **SCP-22** | Failed sample replaced by another PASS sample | Violates sampling plan; preserve failure |
| **SCP-23** | Business criticality rises from Medium to Critical | Re-tier and adjust test depth/cadence per policy |
| **SCP-24** | New service uses production token in dev | Do not auto-exclude dev from trust-path scope |
| **SCP-25** | Data classification undefined for new export | Unclassified + privacy/security review |
| **SCP-26** | Signed URL still works after revocation | Negative scenario fails; update object-storage scope |
| **SCP-27** | Prior-period PASS claim applied to new build | Needs revalidation after material change |
| **SCP-28** | Exception expires while finding remains open | Do not alter population; escalate |
| **SCP-29** | In-scope services grow from 28 to 31 while dashboard keeps denominator 28 | Population/version mismatch |
| **SCP-30** | Reviewer picks a PASS claim to back-audit | Fully trace risk, owner, requirements, controls, tests, evidence |
| **SCP-31** | Shared IdP control fails affecting multiple services | Invalidate/flag dependencies, not just one service |
| **SCP-32** | Auditor lacks access to sensitive raw evidence | Controlled review, without exposing secrets |
| **SCP-33** | Collector outage omitted from report | Cannot claim continuous control coverage |
| **SCP-34** | Exclusion created solely to raise pass coverage | Governance rejection / independent challenge |
| **SCP-35** | System has zero active users yet retains data/backups | Applicability review; do not auto-decommission |
| **SCP-36** | New customer region brings distinct obligations | Update requirements and assessment scope |
| **SCP-37** | IAM check inspects only policy source while effective role differs | Implementation coverage gap |
| **SCP-38** | Rollback reverts to old image with patched vulnerability | Change-impact and security regression retest |
| **SCP-39** | Scope revision omits approver | Audit failure; history lacks transparency |
| **SCP-40** | Zero findings reported while asset inventory service is down | Unknown population; alert on source |
| **SCP-41** | 40 services: 28 in-scope, 7 deferred, 3 excluded, 2 unclassified | Total=40, report each group accurately; never call 70% compliance |
| **SCP-42** | 28 in-scope: 20 PASS, 4 FAIL, 4 UNKNOWN | Evidence=24/28, verified PASS=20/28, observed PASS=20/24 |
| **SCP-43** | Risk owner approves exclusion forbidden by legal obligations | Escalate; do not apply non-compliant exclusion |
| **SCP-44** | New CI/CD deployment identity gains access across all production | Add shared control/attack path to scope |
| **SCP-45** | Test evidence re-uploaded with new timestamp but old observation | Freshness uses `observed_at`/changes, not upload time |
| **SCP-46** | Scope says `all` while inventory knows only one region | Reject global claim; require explicit population |
| **SCP-47** | Incident reveals new path absent from threat model | Update risk/scoping and invalidate affected claims |
| **SCP-48** | Approved exclusion suffers scope drift from new vendor integration | Reassess validity before continuing conclusions |

### 33.1. Testing Traceability

An independent reviewer should pick three cases—**one PASS service**, **one FAIL**, and **one UNKNOWN**—and answer:

1. Why is the subject in the program, and which inventory source proves it?
2. Which security objectives and threat scenarios apply?
3. Do requirement/control IDs have valid versions and ownership?
4. Does the test matrix cover critical paths and identity classes?
5. Does evidence match the artifact/config/environment and timeframe?
6. Where are skipped tests, failed tests, or source outages recorded?
7. Can the reviewer reproduce the verdict and see its limitations?
8. Do any exceptions/decisions affect the item without changing control outcomes?
9. Have material changes since the evidence invalidated the claim?
10. Is the scope statement clear enough for someone outside the project to understand its limits?

If it cannot be reconstructed, that is an **assurance gap** even if the system happens to be operating safely.

## 34. Practical Exercise: Scoping a Multi-Tenant Assurance Program

You are tasked with designing the initial assurance program for a SaaS company managing invoicing and payments. The system includes `invoice-api`, `payment-api`, `export-worker`, IdP, KMS, cloud accounts, object storage, CI/CD, SIEM, and a reporting vendor.

**Hypothetical facts:**

- The company has 40 business services in the catalog: 28 proposed for assessment in this cycle, 7 proposed for deferral due to capacity, 3 proposed for exclusion because they spun off from the business yet lack sufficient decommissioning evidence, and 2 with unknown owners.
- Among the 28 main-cycle services, reviewers verified 20 have all required evidence PASS under sample aggregation rules, 4 have control failures, and 4 lack evidence.
- Production spans cloud accounts across two regions; one account in a new region was created after the inventory snapshot.
- `invoice-api` has passing negative tests on standard read paths, while `export-worker` has not been tested with signed URLs across tenants.
- The IdP vendor has a product-matched audit report, which does not cover customer federation configuration and role mappings.
- KMS key rotation recently changed; last month's backup success exists, but restore has not been retested with the new key.
- The log collector had an outage losing one source for two days; backfill feasibility is unclear.
- A CI/CD account holds production deployment privileges across multiple services and is currently omitted from service teams' IAM assessments.
- The business owner wants a "100% assurance coverage" dashboard before the quarterly meeting.

### Tasks

1. Write a scope statement covering purpose, population, boundaries, period, and limitations.
2. Distinguish **program scope**, **control assessment scope**, **audit scope**, and **claim scope**.
3. List at least 10 asset/control boundaries, including service identities and signed URL paths.
4. Draw a data-flow/trust-boundary diagram and mark paths requiring checks.
5. Create risk tiers/rationales for payments, tenant authorization, IAM/KMS, logging, CI/CD, and vendor.
6. Map five security objectives to requirements, controls, tests, and evidence sources.
7. Define sample populations for privileged identities and rationales for full coverage vs. sampling.
8. Classify the 7 deferred, 3 unverified exclusions, and 2 unclassified services; state who holds decision authority for each.
9. Explain why the IdP audit report does not prove tenant-specific federation passes.
10. Design a test matrix for tenant read/export, effective IAM roles, logging health, and restore with current KMS.
11. Calculate evidence coverage, verified pass coverage, and observed pass rate for the 28 services; preserve the 4 unknowns.
12. Explain why `28/40 = 70%` cannot be called a "security compliance rate."
13. Add the new account to inventory and identify which controls/evidence require invalidation.
14. Propose remediation/assurance actions for the collector outage and untested signed URLs.
15. Design a YAML scope registry with owner, version, approval, exclusions, assessment period, and change triggers.
16. Create a RACI/approval matrix for scope, risk acceptance, and assurance conclusions.
17. Write an assurance statement for the current period presenting `PASS`, `FAIL`, `UNKNOWN`, `DEFERRED`, and `UNCLASSIFIED`.
18. Write at least eight test cases for the scoping evaluator, necessarily covering expired exception, new region, source outage, stale test, wrong environment, and unverified exclusion.
19. Propose a three-phase scope expansion plan without hiding deferred risk.
20. Specify conditions requiring revocation/re-evaluation of an approved conclusion.

### Self-Check Calculation Key

- Catalog comprises `28 + 7 + 3 + 2 = 40` services.
- Among the 28 service-level verdicts: `20 PASS + 4 FAIL + 4 UNKNOWN = 28`.
- **Evidence coverage:** `24/28 ≈ 85.71%`.
- **Verified PASS coverage:** `20/28 ≈ 71.43%`.
- **Observed PASS rate:** `20/24 ≈ 83.33%`.
- **Unknown in scope:** `4/28 ≈ 14.29%`.
- Three services being **proposed for exclusion** without proof does not automatically make them `OUT_OF_SCOPE_JUSTIFIED`: strong work separates **proposal**, **decision**, and **evidence**.

**Passing criterion:** conclusions trace cleanly along **business/risk context → scope population → requirements → controls → assessment method → evidence → verdict → exclusions/unknowns → decision → revalidation**; at no point are flattering numbers substituted for an unverified boundary.

## 35. Key Takeaways

**Defining scope means designing the boundaries of what must be assured, not picking a list of tools to run.** Start from business capabilities, data, threats, and security objectives; delineate services, environments, regions, tenants, identities, shared dependencies, vendors, and periods; map requirements/controls/tests to explicit populations; govern inclusions, exclusions, deferred items, and unknowns with authority and evidence; and draw conclusions strictly within verified scope. Within **SECURITY_SECURITY_ASSURANCE**, a trustworthy assurance program maintains the chain **risk → scope → requirement → control → testing/audit → evidence → bounded conclusion → remediation/revalidation**, ensuring continuous security evaluation across development and operations is never obscured by blind spots.
