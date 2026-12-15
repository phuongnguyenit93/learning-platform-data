# Periodic Architecture Review

## Learning Objectives

After this lesson, you will be able to:

- Explain **periodic architecture review** and its role in keeping security objectives intact as systems, threats, technologies, and organizations evolve.
- Distinguish **scheduled reviews**, **event/change-driven reviews**, **design reviews**, **threat modeling**, **security assessments**, **architecture compliance reviews**, and **post-incident reviews**.
- Define scope, assets, data flows, trust boundaries, assumptions, and architectural decisions to re-examine using **architecture baselines, ADRs, DFDs, threat models, and risk registers** as inputs.
- Run effective reviews with clear owners, suitable independent reviewers, explicit criteria, verifiable questions, and mechanisms for handling disagreements and exceptions.
- Assess **identity/access, data protection, networking, cryptography, secrets, logging, resilience, supply chain, privacy, and operations** on a risk basis.
- Track findings, remediation, residual risk, exceptions, and risk-acceptance decisions; trigger re-reviews on material changes.
- Build **Claim – Argument – Evidence** records proving the architecture was reviewed within scope and post-review actions actually completed.

## 1. What is a Periodic Architecture Review?

A **periodic architecture review** is a planned, evidence-based evaluation of system architecture to verify whether **designs, decisions, trust boundaries, controls, and operational assumptions** remain aligned with business goals, security objectives, and applicable obligations.

An architecture approved at launch can change dramatically over time: adding microservices, migrating to Kubernetes, integrating an analytics vendor, opening partner APIs, switching IdPs or KMS, moving regions, or ingesting richer learner data. These shifts can introduce new trust boundaries, data flows, dependencies, or threats. Relying solely on old designs leaves organizations trusting assumptions that no longer hold.

For example, a learning platform started with one Spring Boot API and an internal database. A year later, it added an export worker, message broker, object storage, SSO, an observability SaaS, and a certificate-issuing service. A periodic review must re-examine **who can call whom, where data flows, how workloads are privileged, how keys are managed, what logs capture, and whether recovery remains adequate**.

In the **SECURITY_SECURITY_ASSURANCE** module, architecture review does not stop at reading diagrams or confirming docs exist. You must demonstrate **what scope was reviewed, which criteria applied, what evidence was inspected, which risks were identified, who owns decisions, and that findings are tracked until remediated or accepted by proper authority**.

### 1.1. Why repeat reviews?

- **Architectures continually evolve:** new services, APIs, data, regions, vendors, workloads, and admin paths shift trust boundaries.
- **Threats evolve:** new attack techniques, library flaws, cloud configurations, and abuse vectors invalidate old assumptions.
- **Controls drift:** runtime diverges from IaC, temporary access stays open, secrets/certificates expire, policies get bypassed.
- **Requirements shift:** new products, contracts, laws, internal standards, and customer expectations add conditions.
- **Evidence expires:** tests from an old build do not prove the current deployment still holds.
- **Organization and ownership shift:** owners, ops teams, vendors, or approvers change.

Periodic reviews uncover **accumulating drift** before it compounds into a major incident. Even so, calendar reviews never replace pre-change reviews for major updates; high-risk events must not wait for the next scheduled cycle.

## 2. Distinguishing Related Review Activities

| Activity | Trigger/scope | Core question | Typical output |
| --- | --- | --- | --- |
| **Periodic architecture review** | Scheduled cadence defined by organization and risk profile. | Does overall architecture still fit, and are controls still effective? | Review record, findings, action plan, residual risk. |
| **Change-driven architecture review** | Pre/post major change. | Which trust boundaries, data flows, or threats does this change introduce? | Impact assessment, design decision, release conditions. |
| **Security design review** | Specific design, feature, integration, or control. | Does the design satisfy security requirements? | Review comments, design risks, control requirements. |
| **Threat modeling** | By assets, flows, and trust boundaries. | How might attackers abuse the system? | Threat scenarios, mitigations, residual threats. |
| **Security assessment/audit** | By control scope, period, or obligation. | Are controls designed/implemented/operating effectively? | Test results, evidence, findings, assurance opinion. |
| **Post-incident review** | Post-incident or near miss. | Where did architecture/controls fail and what must change? | Root cause, corrective actions, architectural updates. |
| **Architecture compliance review** | Against internal policies, standards, or baselines. | Do designs/deployments comply with approved guardrails? | Deviations, exceptions, compliance evidence. |

Activities may share data and reviewers, yet **are not identical**. A strong threat model does not prove live firewalls block traffic; a passing security scan does not replace architectural review of data flows and trust boundaries.

### 2.1. Periodic review is not a rubber-stamp meeting

A meeting full of architects and managers that skips artifact checks, leaves assumptions unchallenged, and assigns no action owners produces no credible assurance. Reviews may combine **workshops, documented comments, config inspections, interviews, and targeted tests**, provided methods, scope, and conclusions are recorded.

## 3. Defining Cadence and Triggers by Risk

### 3.1. No single cadence fits all systems

Review frequency should reflect:

- Data/asset sensitivity and business value.
- Complexity: service count, integrations, regions, and third parties.
- Rate of change and release frequency.
- Exposure to Internet, remote access, management plane, and egress.
- Privilege level, compromise impact, and recoverability.
- Prior findings/incidents and residual risk levels.
- Applicable internal rules, contracts, standards, or regulations.

A small internal utility can follow a different cadence than a system processing sensitive learner records, issuing certificates, or connecting to numerous vendors. Organizations may adopt **annual, semi-annual, or quarterly** governance cycles as examples, provided the risk basis is documented; those intervals are not universal mandates.

### 3.2. Out-of-cycle triggers

Trigger supplemental reviews when:

| Trigger | Architectural impact to re-examine |
| --- | --- |
| Adding microservices, APIs, or event flows | Service identity, authorization, trust boundaries, schemas, and data lineage. |
| Changing cloud providers/regions or network topology | Residency, egress, routing, IAM, backups, disaster recovery. |
| Changing IdP, auth flows, or token formats | Issuer trust, claims, audience, key rotation, sessions, and authorization. |
| Adding personal/sensitive data or new purposes | Classification, minimization, privacy controls, retention, and transfers. |
| Changing KMS/HSM, crypto libraries, or key lifecycles | Key ownership, algorithms, cryptoperiods, backup/recovery, and rotation. |
| Adding vendors/subprocessors or remote support access | Data sharing, cross-border flows, IAM, contracts, and monitoring. |
| Security incidents, near misses, or severe findings | Threat models, control failures, containment, and recurrence prevention. |
| Impactful legal/standard/contract changes | Requirements, design assumptions, evidence, and accountability. |
| Pen-test results revealing bypass paths | Network segmentation, identity, application logic, and detection. |
| Major org/owner transitions | Accountability, admin privileges, approvals, and incident response. |

### 3.3. Illustrative cadence model

| Risk tier | Illustrative scheduled review | Supplemental triggers |
| --- | --- | --- |
| **Low** | Annually or per internal policy. | Major changes, new findings, or new requirements. |
| **Medium** | Every six months. | Changes to data flows, vendors, auth, or network boundaries. |
| **High** | Quarterly or shorter cadence set by risk owner. | Any material change, incident, drift, or trust-boundary shift. |
| **Very high/critical** | Custom governance-approved plan, potentially continuous checks for selected controls. | Immediate triggers and prior to shipping high-risk changes to production. |

These are **policy-building examples**, not mandatory universal schedules. Document cadence in governance with owners, scope, and execution capacity. If an organization cannot review everything simultaneously, prioritize by risk and explicitly record unassessed portions.

## 4. Preparing Inputs for an Architecture Review

Effective reviews begin with **versioned artifacts and explicit scope**. Documentation need not be spotless, yet reviewers must know which artifacts reflect current design and where uncertainty exists.

### 4.1. Key artifacts

| Artifact | Contents | Use during review |
| --- | --- | --- |
| **Architecture overview/diagram** | Components, services, trust boundaries, deployment zones, dependencies. | Establish scope and identify paths to probe. |
| **Data Flow Diagram (DFD)** | Sources, processing, stores, transfers, recipients, trust boundaries. | Trace personal data, secrets, credentials, and copies. |
| **Architecture Decision Records (ADRs)** | Context, options, trade-offs, decisions, consequences. | Check if old assumptions still hold and key choices have owners. |
| **Threat model** | Assets, actors, entry points, threats, mitigations, residual risks. | Spot new threats or outdated mitigations. |
| **Risk register** | Risk owners, likelihood/impact, controls, residual risks, due dates. | Prioritize review and track findings/risk acceptances. |
| **Security requirements/control matrix** | Requirements, controls, enforcement points, verification. | Reconcile goals against controls and evidence. |
| **Deployment/IaC manifests** | Cloud resources, networks, IAM, clusters, policies, regions, secret refs. | Compare design against deployed configuration. |
| **API/service inventory** | Endpoints, callers, protocols, data classes, AuthN, AuthZ. | Detect undocumented access paths. |
| **Data catalog/classification** | Owners, data types, labels, purposes, retention, locations. | Check data protection and privacy assumptions. |
| **Operational evidence** | Logs, alerts, backup/restore, key rotation, incidents, access reviews. | Verify controls operate in practice. |
| **Change history/release records** | Changes since last review, versions, owners. | Pinpoint areas needing deep re-examination. |
| **Previous review/finding records** | Conclusions, actions, exceptions, remediation status. | Spot recurring or overdue findings. |

### 4.2. Verifying documents still match reality

A diagram updated last year may miss a newly launched service. An ADR saying only the API reads the database may be obsolete after a BI connector was added. Reconcile artifacts against:

- Current repositories and service catalogs.
- Cloud account/project, region, route, security group, and resource inventories.
- Kubernetes namespaces, workloads, `NetworkPolicy`, ingress/egress, and RBAC.
- IAM identities, service accounts, secrets/KMS consumers, and admin access.
- API gateways, DNS, message brokers, data pipelines, and integration inventories.
- Runtime telemetry, flow logs, deployment records, and vendor/subprocessor lists.

**Never treat missing documentation as proof a component does not exist.** If discovery is incomplete, conclusions must document coverage gaps and state `INSUFFICIENT_EVIDENCE` for broader claims.

### 4.3. Locking scope prior to review

A scope record should specify:

- Systems, products/services, environments, regions, and releases/configs reviewed.
- Assets, data categories, trust boundaries, and service dependencies.
- Out-of-scope items and rationale.
- Review period, trigger, and baseline used.
- Participants, roles, independent reviewers, and approvers.
- Conclusion criteria, evidence boundaries, and exception handling.

## 5. What to Inspect During Review

Reviews should cover dimensions aligned with the **architecture’s risk profile**. Avoid turning every cycle into a deep audit of every control; pick appropriate depth and explain what is sampled vs. handed off to specialized assessments.

### 5.1. Assets, trust boundaries, and attack surface

- Do critical assets have owners and classifications?
- Are entry points, public endpoints, partner links, and management planes fully inventoried?
- Do boundaries among public, application, data, worker, management, monitoring, and backup zones still hold?
- Which services can new services call, over which protocols/ports?
- Are there bypass paths via host networking, VPNs, cloud peering, DNS, IPv6, CI/CD, or remote support?
- How did attack surface expand since the last review and why?

### 5.2. Identity, authentication, and authorization

- Are IdP/issuers, token validation, audiences, key rotation, and session handling still sound?
- Do service account rights match least privilege, workload identity, and task scope?
- Do sensitive operations enforce server-side resource/tenant authorization?
- Are there direct paths to databases, storage, queues, or admin APIs bypassing application controls?
- Are break-glass, JIT, MFA, privileged access, and reviewer approvals audited?

### 5.3. Data protection and privacy

- Are data inventories, classifications, purposes, retention, and lineage current?
- Is data replicated across caches, queues, logs, exports, analytics, and backups?
- Do masking, encryption, tokenization, and key management match data sensitivity?
- Are cross-border flows, vendors/subprocessors, remote access, and onward transfers assessed?
- Are access, correction, deletion, and retention enforced across all copies?

### 5.4. Network, infrastructure, and cloud

- Are segmentation, default deny, ingress/egress, and private endpoints enforced?
- Have public exposure, security groups, route tables, firewalls, `NetworkPolicy`, or service mesh drifted?
- Are cloud IAM, metadata endpoints, secrets, workload isolation, and control planes protected?
- Do IaC and runtime configurations match baselines?
- Do backups, DR, regional failovers, and management access use dedicated paths and scoped privileges?

### 5.5. Cryptography and secrets

- Are algorithms, parameters, TLS profiles, and crypto libraries still compliant with policy?
- Are key inventories, owners, cryptoperiods, rotation, and revocation up to date?
- Are KMS/HSM permissions, key versions, backup/restore, and destruction dependencies reviewed?
- Have secrets slipped into source code, container images, logs, CI variables, or tickets?
- Do crypto agility and migration plans exist when algorithms or providers change?

### 5.6. Application security and supply chain

- Are API validation, output encoding, SSRF, injection, deserialization, and file uploads reviewed per threat model?
- Are dependencies, container images, base images, build pipelines, and artifact provenance governed?
- Are CI/CD runners, deploy credentials, signing keys, and release approvals separated?
- Do security tests and findings map to current builds/releases?
- Are feature flags, debug modes, admin endpoints, and diagnostic tools controlled?

### 5.7. Resilience, monitoring, and incident response

- Are availability, rate limits, resource exhaustion, and dependency failures addressed?
- Have backups/restores and DR been exercised with real keys and dependencies?
- Do logs, metrics, traces, and audit events enable detection without leaking data?
- Do alerts have owners, severities, escalation, and response runbooks?
- Can teams isolate workloads/zones, revoke credentials, rotate keys, and recover services?

## 6. Running an Effective Review Session

### 6.1. Participants

| Role | Contribution |
| --- | --- |
| **Architecture owner/lead architect** | Present current architecture, decisions, changes, and trade-offs. |
| **Service/product owner** | Explain business purpose, data usage, impact, and priorities. |
| **Security architect/engineer** | Evaluate trust boundaries, threats, controls, and security assumptions. |
| **Privacy/data owner** | Review data categories, purposes, individual rights, transfers, and retention. |
| **Platform/operations** | Confirm deployments, IAM, networking, monitoring, backups, and runtime drift. |
| **Developer/technical lead** | Explain implementations, APIs, dependencies, code paths, and test evidence. |
| **Risk/compliance/legal as needed** | Assess obligations, residual risks, and decisions within authority. |
| **Independent reviewer/auditor** | Ask independent questions, challenge assumptions, and evaluate evidence quality. |

Not every review requires every role; tailor attendance to scope and risk. However, **change proposers should never be the sole approvers of residual risk for their own changes** where independence is required.

### 6.2. Sample agenda

1. **Scope and objectives:** system, release, triggers, assets, and criteria.
2. **Changes since last review:** services, data flows, regions, vendors, identities, networks, crypto, and ops changes.
3. **Current architecture:** diagrams/DFDs, trust boundaries, dependencies, and critical paths.
4. **Threat/risk review:** new threats, shifted assumptions, findings/incidents, and residual risk.
5. **Control/evidence walkthrough:** key controls, tests, runtime evidence, gaps, and exceptions.
6. **Challenge and decisions:** unresolved questions, alternatives, release conditions, or remediation.
7. **Action owners/deadlines:** priorities, dependencies, approvers, and follow-up dates.
8. **Conclusion:** PASS within scope, FAIL, `INSUFFICIENT_EVIDENCE`, exception, or supplemental review needed.

### 6.3. Questions that uncover flawed assumptions

- “What changed since the last review, and what evidence shows current diagrams are complete?”
- “If this API is compromised, which assets can the attacker connect to or read next?”
- “Does any service hold broader privileges than its job needs? Who verified effective permissions?”
- “Where else does this data appear—logs, traces, backups, analytics, or vendors?”
- “If KMS/IdP/queue/vendor goes down or is compromised, how will the system fail?”
- “Which controls exist only on paper and which are tested in production?”
- “Who owns this finding, when will it be fixed, and what evidence will prove closure?”
- “Which assumptions, if false, would overturn the review conclusion?”

### 6.4. Resolving disagreements

Architecture reviews surface genuine disagreements over risk, trade-offs, cost, and feasibility. Never gloss over them or write “team agreed.” Instead:

- Document the **issue, facts, assumptions, and differing views**.
- Present options, impacts, compensating controls, and acceptance conditions.
- Escalate decisions to the **appropriate risk owner/authority**, never letting technical reviewers accept risk outside their authority.
- Record decisions and rationale in ADRs, risk records, and review records.
- Set deadlines and re-review triggers when decisions lean on temporary assumptions.

## 7. Evaluating Assumptions and Architecture Decisions

Architectures often hide unstated assumptions outside diagrams, such as:

- “Only the API accesses the database.”
- “Vendors purge data immediately on delete.”
- “Only one IdP is trusted.”
- “Backups always stay in the same region.”
- “This service account is used only by one worker.”
- “All east-west traffic flows through the service mesh.”
- “Logs contain zero personal data.”

Every critical assumption needs an **owner, validation source, evidence, check timestamp, and invalidation conditions**. If unverified, mark uncertainty explicitly rather than treating assumptions as facts.

### 7.1. Reviewing ADRs

For each security-relevant ADR, ask:

1. Are the original context and problem still valid?
2. Have alternatives shifted due to new tech, threats, or costs?
3. Does the current choice introduce new trust boundaries or dependencies?
4. Were consequences and residual risks accepted by the right owners?
5. Is there evidence backing technical assumptions (latency, IAM, isolation, backups, encryption)?
6. Was an ADR superseded while old code/config still runs?

### 7.2. Reviewing threat models

Reconcile threat models with current architecture:

- Are assets, actors, entry points, and data flows complete?
- What new threats emerged from added vendors, APIs, or services?
- Are mitigations enforced across every relevant path?
- Was any threat underrated due to an invalidated assumption?
- Did findings/incidents shift likelihood or impact?
- Does residual risk have an owner, deadline, and treatment plan?

You do not need a brand-new threat model from scratch each cycle if controlled updates suffice; record **version, changed sections, and rationale** so reviewers see what was evaluated.

## 8. Practical Example: Reviewing a Learning Platform Architecture

### 8.1. Change under review

A learning platform launches a new certificate-issuing feature adding:

- A certificate issuance API in Spring Boot.
- A worker generating PDFs and writing to object storage.
- A signing service using a signing key in KMS.
- An external partner verifying certificate validity via API.
- An analytics dashboard ingesting issuance and verification events.

The review must examine **identity proofing, authorization, certificate signing, key lifecycles, storage access, download URLs, outbound data, vendors, logging, auditing, revocation, and recovery**. Reviewing only the new controller is inadequate because the architecture shifts across many trust boundaries.

### 8.2. Trust boundary map

```mermaid
flowchart LR
    U["Learner / Teacher"] --> EDGE["API Gateway / Edge"]
    EDGE --> API["Certificate API"]
    API --> ID["Identity and course authorization"]
    API --> Q["Certificate job queue"]
    Q --> W["PDF worker"]
    W --> KMS["Signing KMS/HSM"]
    W --> OBJ[("Private object storage")]
    U --> DL["Authorized download endpoint"]
    DL --> OBJ
    API --> REG[("Certificate registry / DB")]
    PARTNER["External verifier"] --> VERIFY["Verification API"]
    VERIFY --> REG
    API --> LOG["Audit / monitoring"]
    W --> LOG
    API --> ANALYTICS["Approved analytics endpoint"]
```

### 8.3. Specific questions

| Component/flow | Review question | Expected evidence |
| --- | --- | --- |
| Certificate API | Is caller authorized to issue for that learner/course/result? | Method/API authz tests, policy review, negative tests. |
| Identity proofing | Is proofing state sufficient for issuing certificates? | Proofing decision record, trusted issuer/subject binding, state checks. |
| PDF worker | Can the worker read arbitrary records or write arbitrary buckets? | Workload IAM, queue scope, storage permissions, and network policies. |
| Signing KMS | Is key usage limited to the signer workload with approval/rotation/audit? | KMS policies, key inventory, signing logs, rotation evidence. |
| Object storage | Are PDFs private, downloads authorized, and URLs time-bounded/scoped? | Bucket policies, download tests, access logs, expiry/revocation tests. |
| External verifier | Receives only minimal fields? Can certificate IDs be enumerated? | API schemas, rate limits, authn/authz, data-sharing review. |
| Analytics | Any identifying data or events exceeding purpose? | Outbound schemas, classifications, destination approvals, and egress logs. |
| Audit/logging | Logs sufficient for investigation without leaking PDFs, tokens, or PII? | Structured event schemas, log sink reviews, error-path tests. |
| Revocation | Do verifiers see revoked certificates promptly? | Revocation model, propagation tests, cache/expiry behavior. |
| Recovery | If KMS/storage/queue fails, can recovery avoid duplicate issuances? | DR/restore tests, idempotency, recovery runbooks. |

### 8.4. Post-review decision

Suppose the review uncovers that the worker can read every object in the bucket and the signer role can invoke unrelated signing keys. Log a finding under **least privilege and blast radius**. Actions may split buckets/prefixes, scope IAM to certificate jobs, restrict KMS key usage, and add negative tests. Close the finding only after capturing **runtime evidence** of the tightened permissions and verifying issuance still works.

## 9. Integrating Periodic Reviews with Java/Spring Boot and Delivery Pipelines

### 9.1. System-change review triggers

Not every commit needs an architecture board review. Still, certain changes can be automatically tagged **architecture/security impact** to mandate pre-release review:

- Adding dependencies/services or external endpoints.
- Adding API routes, authentication schemes, privileged operations, or data categories.
- Changing databases, message brokers, storage, KMS, IdP, or regions.
- Changing network policies, IAM roles, secret scopes, or public exposure.
- Changing log/tracing exporters, backup/DR, or retention.
- Changing encryption formats, key version handling, or token claims.

Pipelines can inspect **change metadata** and require valid review records prior to controlled-environment deployment. Still, pipelines cannot judge legal, privacy, or residual risk from filenames alone; authorized owners/reviewers are still essential.

### 9.2. Example change-impact annotation/metadata

```yaml
architecture_review:
  required: true
  change_id: "ARCH-CHANGE-2026-014"
  affected_areas:
    - "certificate-signing"
    - "object-storage"
    - "external-verification-api"
  risk_triggers:
    - "new-external-recipient"
    - "new-signing-key-consumer"
    - "new-personal-data-flow"
  owner_role: "certificate-service-owner"
  reviewer_roles:
    - "security-architect"
    - "privacy-reviewer"
  decision_ref: "<approved-review-record>"
  evidence_refs:
    - "<threat-model-revision>"
    - "<authorization-test-run>"
    - "<kms-policy-review>"
  status: "PENDING_REVIEW"
```

This is **illustrative metadata**. Status must originate from an authenticated workflow—never trust a developer merely writing `status: APPROVED` into YAML. References must point to real, versioned, owned, timestamped decisions and evidence.

### 9.3. Application tests as part of the review

Spring Boot example verifying users issue certificates only for learners within their assigned scope:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class CertificateService {
    private final CertificateRepository certificates;

    CertificateService(CertificateRepository certificates) {
        this.certificates = certificates;
    }

    @PreAuthorize(
        "@certificatePolicy.canIssue(authentication, #learnerId, #courseId)"
    )
    public Certificate issue(long learnerId, long courseId) {
        return certificates.issueFor(learnerId, courseId);
    }
}
```

`certificatePolicy` must check proofing/binding when business rules demand, learner/course authority, completion status, and issuance rules. Positive/negative tests should prove authorized principals, unauthorized principals, pending/revoked proofing, unassigned courses, and duplicate-free retries.

Yet unit/integration tests do not prove the whole architecture. Reviews still need **KMS runtime permissions, worker identities, bucket policies, network flows, external verifiers, data transfers, backups/restores, and logging behavior**. This illustrates how code-level evidence plugs into a broader architectural argument.

## 10. Tracking Findings, Remediation, and Residual Risk

### 10.1. What belongs in a finding?

- **ID and description:** what falls short or lacks evidence?
- **Scope:** system, environment, release, data flow, zone, and affected assets.
- **Evidence:** exact test, config, log, interview, or artifact; timestamp and source.
- **Risk:** threat, likelihood/impact, affected assets, and exploitation conditions.
- **Owner:** person/team responsible for remediation; risk owner deciding residual risk within authority.
- **Remediation:** specific actions, dependencies, due date, and completion criteria.
- **Compensating controls/exceptions:** if unfixed immediately, interim measures, scope, expiry, and approval.
- **Retest/closure:** new evidence, reviewer sign-off, and post-remediation state.

### 10.2. Never conflate statuses

| Status | Meaning | Handling |
| --- | --- | --- |
| **OPEN** | Finding confirmed, unremediated. | Assign owner, priority, and due date. |
| **IN_PROGRESS** | Remediation underway. | Track dependencies, exposure, and milestones. |
| **READY_FOR_RETEST** | Owner reports fixed, awaiting verification. | Reviewer executes independent test/inspection. |
| **CLOSED_VERIFIED** | New evidence proves requirement met in scope. | Record results, release/config version, and closure date. |
| **RISK_ACCEPTED** | Authorized risk owner accepts residual risk within bounded scope/duration. | Track expiry/triggers; never describe as technically fixed. |
| **INSUFFICIENT_EVIDENCE** | Inadequate data to confirm pass/fail or scope. | Gather evidence and keep conclusion bounded. |

A ticket marked Done does not automatically prove the control is fixed. A signed exception does not turn a finding into `CLOSED_VERIFIED`; keep the two statuses separate.

### 10.3. Prioritizing remediation

Prioritize by **impact, exploitability, exposure, data sensitivity, blast radius, privilege tier, and dependencies**. An exposed management endpoint or overly broad signing-key access generally demands faster action than a documentation gap that does not affect enforcement. Still, a missing inventory can be a foundational risk if it blinds the organization to what it exposes.

## 11. Claim – Argument – Evidence for Periodic Architecture Reviews

### 11.1. Bounded claim

**Claim:** “The production architecture of the learning platform within the defined system, region, and release R scope was reviewed per governance-approved cadence and triggers; key trust boundaries, data flows, and controls were reconciled against current evidence; findings and residual risks have owners and authorized decisions.”

**Argument:**

1. Scope and baselines are clearly defined using service/asset inventories and change histories.
2. Qualified reviewers inspected architecture diagrams, DFDs, ADRs, threat models, and config/runtime evidence.
3. Material changes and high-impact assumptions were challenged.
4. High-risk controls were inspected to appropriate depth; areas without deep testing are explicitly noted.
5. Findings, remediation, exceptions, and residual risks are recorded with owners, deadlines, and evidence.
6. Next review triggers and decision re-evaluation conditions are established.

**Evidence matrix:**

| What must be proven | Evidence | Limitations to disclose |
| --- | --- | --- |
| Complete scope and baseline | Review charter, asset/service inventory, release/region, flow inventory. | Inventories may miss undiscovered services/vendors. |
| Substantive review | Agenda, attendee roles, comments, reviewed artifacts, decision records. | Meeting attendance does not prove assumptions were challenged. |
| Architecture matches runtime | Cloud/cluster/IAM/network snapshots, deploy records, telemetry. | Snapshots reflect only the capture time and sources queried. |
| Threats and controls evaluated | Threat model revisions, control matrix, test results, risk assessments. | Not every control undergoes full testing every cycle. |
| Findings addressed | Finding register, owners, remediation PRs/changes, retests, closure approvals. | Closed tickets do not prove effectiveness without retests. |
| Residual risk authorized | Risk acceptances, scope, expiry, compensating controls. | Internal acceptance does not waive mandatory obligations. |
| Sustained review cadence | Cadence/trigger policy, reminders/change hooks, next review date. | A calendar schedule does not prove reviews occurred on time. |

**Claim limitations:** reviews do not prove the system has zero vulnerabilities. Conclusions apply strictly to the stated scope, timestamp, artifacts, and checks; undiscovered flows or untested controls must be stated explicitly.

### 11.2. Sample review record

```yaml
review_id: "ARCH-REVIEW-EXAMPLE-001"
system: "learning-platform"
review_type: "PERIODIC_AND_CHANGE_TRIGGERED"
scope:
  environment: "production"
  release: "<verified-release-id>"
  regions: ["<verified-region-list>"]
  services: ["learning-api", "certificate-service", "export-worker"]
  data_flows: ["<verified-flow-inventory-ref>"]
baseline:
  architecture_ref: "<versioned-diagram>"
  dfd_ref: "<versioned-data-flow>"
  adr_refs: ["<reviewed-adr-ids>"]
  threat_model_ref: "<reviewed-threat-model>"
inputs:
  change_history_ref: "<release-and-change-record>"
  runtime_inventory_ref: "<cloud-and-cluster-snapshot>"
  prior_findings_ref: "<finding-register>"
participants:
  architecture_owner: "<owner-role>"
  security_reviewer: "<reviewer-role>"
  privacy_reviewer: "<reviewer-role-or-not-applicable>"
  operations_reviewer: "<reviewer-role>"
criteria_ref: "<approved-review-criteria>"
results:
  status: "INSUFFICIENT_EVIDENCE"
  findings: []
  exceptions: []
  residual_risk_ref: "<risk-record>"
actions:
  - action_ref: "<remediation-item>"
    owner_role: "<accountable-owner>"
    due_date: "<approved-date>"
    retest_evidence_ref: "<pending-artifact>"
next_review:
  scheduled_window: "<approved-review-window>"
  triggers: ["New trust boundary", "New data category", "Security incident"]
```

This is an **illustrative template**, not a completed review record. Never populate `PASS` without real evidence, reviewers, and verified scope. References must point to versioned, sourced, timestamped artifacts; keep tokens, secrets, and raw personal data out of review records.

## 12. Continuous Assurance and Program Improvement

### 12.1. Linking reviews to the development lifecycle

Periodic reviews should connect with other checkpoints:

- **Architecture/design gate:** review before adding new trust boundaries, data categories, vendors, or public endpoints.
- **CI/CD:** static policy checks, dependency/security tests, IaC validation, and mandatory review records for impactful changes.
- **Deployment verification:** verify effective IAM, networking, regions, KMS, secrets, and runtime config post-release.
- **Operations:** drift detection, flow logs, access reviews, backups/restores, key/cert rotation, and incident lessons.
- **Governance:** review cadence, risk acceptance, finding aging, exception expiry, and management reporting.

Do not wait until year-end to learn a public endpoint opened months earlier. Continuous monitoring spots **triggers**, while periodic reviews step back to inspect **the overall architecture and linked assumptions**.

### 12.2. Metrics

| KPI/KRI | Governance question | Caveats |
| --- | --- | --- |
| % high-risk systems reviewed on cadence | Does review coverage meet plan? | Denominator must come from asset inventory, not just self-registered teams. |
| Unreviewed change triggers | Are changes bypassing gates? | Pull data from release/IaC/vendor changes. |
| % reviews backed by runtime artifacts/evidence | Are reviews grounded in reality? | Volume of docs does not equal sufficient evidence. |
| Overdue severe findings | Where does unaddressed risk sit? | Analyze exposure and risk acceptances. |
| Time from finding to verified closure | How fast are fixes verified? | Do not count ticket Done as retested. |
| % ADRs/threat models revisited on triggers | Are old assumptions re-evaluated? | Unrelated ADRs need no edits, yet document rationale. |
| Overdue or ownerless exceptions | Which deviations are forgotten? | Exceptions never equal passing controls. |
| Unresolved runtime drift count | Are design and deployment diverging? | Check cloud consoles and out-of-Git changes too. |
| % actions verified by independent reviewers | Is remediation confirmed? | Independence level should match risk and governance. |

### 12.3. Fixing systemic causes behind repeat findings

If consecutive reviews uncover overly broad IAM rights, ownerless firewall rules, or sensitive data in logs, target **systemic causes**:

- Missing automated guardrails?
- Unclear owners and accountability?
- Pipelines permitting unreviewed deploys?
- Inventories out of sync with runtime?
- Exception workflows lacking expiry?
- Teams lacking tooling or verification capability?

The goal is reducing repeat findings by strengthening **architecture standards, reusable patterns, policy-as-code, platform guardrails, and review processes**—not merely closing individual tickets.

## 13. Common Mistakes

| Mistake | Consequence | Correct practice |
| --- | --- | --- |
| “The architecture was approved at go-live so it needs no more reviews.” | Assumptions and controls grow stale as the system evolves. | Maintain scheduled cadence and trigger-based reviews. |
| “Annual reviews are enough for every system.” | High-risk systems change many times between cycles. | Choose risk-based cadences and out-of-cycle triggers. |
| “Reading diagrams counts as reviewing.” | Diagrams diverge from runtime and omit data flows. | Reconcile DFDs/ADRs with inventories, IaC, cloud/cluster state, and telemetry. |
| “Attending the meeting equals an independent review.” | Reviewers may fail to challenge assumptions or lack expertise. | Define roles, scope, questions, and review evidence. |
| “Zero findings means the architecture is secure.” | May reflect poor coverage or weak methods. | Assess completeness, sampling, and test effectiveness. |
| “Passing unit tests means the whole architecture passes.” | Ignores networking, IAM, KMS, vendors, backups, and runtime. | Combine multi-layer evidence matched to claims. |
| “Ticket Done means the finding is fixed.” | Changes may be undeployed or untested. | Close verified only after fresh evidence and reviewer sign-off. |
| “Risk acceptance makes the control PASS.” | Masks residual risk and misstates control posture. | Separate exceptions/risk accepted from technical remediation. |
| “An old ADR stays true because nobody edited it.” | Decisions may rest on broken assumptions. | Check triggers, consequences, and dependencies. |
| “Reviewing everything exhaustively every time is true assurance.” | High cost, superficial reviews, and lost focus. | Risk-based scope, transparent sampling, and clear triggers. |
| “Only the security team is responsible.” | Business/data owners and operators disengage from decisions. | Assign clear owners, reviewers, operators, and risk authorities. |
| “Exceptions can last forever.” | Lingering risks go unreviewed. | Expiry, owner, compensating controls, and review triggers. |
| “Staging reviews represent production.” | Configs, identities, data, regions, and runtime rights differ. | Tie evidence to environments/releases and check production appropriately. |

## 14. Scenario Exercise: Reviewing Architecture After Platform Expansion

**Context:** a Spring Boot learning platform has operated for two years. Since its last review, the system underwent several changes:

1. Split the monolith into four microservices and added a Kubernetes cluster.
2. Added an export worker writing CSV gradebooks to object storage.
3. Added SSO from a school IdP and a certificate-issuing API using a KMS signing key.
4. Started sending analytics events to an external vendor and logs/traces to an observability SaaS.
5. Added cross-region backups and vendor support access to production upon ticket creation.
6. Committed several `NetworkPolicy` manifests without confirming CNI enforcement; firewall rules hold debug exceptions lacking expiry.
7. An overdue finding on an overly broad service account has its ticket marked Done with no retest.
8. Architecture diagrams and threat models still depict the original monolith.

### 14.1. Practical tasks

1. Define **scope** and triggers for the periodic review; which changes require review before further releases or immediate handling?
2. List artifacts to collect: diagrams, DFDs, ADRs, threat models, risk registers, IaC, cloud/Kubernetes inventories, IAM, vendors, and runtime evidence.
3. Map new trust boundaries/data flows across public edge, application, data, worker, management, monitoring, backups, and external recipients.
4. Build a review checklist spanning identity, data protection/privacy, networking, crypto, supply chain, resilience, and operations.
5. Identify at least **six findings/unknowns**, distinguishing confirmed findings from `INSUFFICIENT_EVIDENCE`.
6. Propose cadence and triggers for the expanded platform; explain why one schedule cannot fit every component.
7. Write control statements and checks for `NetworkPolicy`/CNI, service accounts, KMS signing keys, cross-region backups, vendor support, and log egress.
8. Assign architecture owner, security reviewer, privacy/legal, operator, risk owner, and remediation verifier roles.
9. Construct a **Claim – Argument – Evidence** statement for “the current production architecture was reviewed against baseline and critical risks have owners/actions,” stating claim limitations.
10. Specify closure criteria for the overprivileged service account finding; is the Done ticket enough? Which post-deploy evidence is required?
11. Design a dashboard tracking review coverage, change triggers, overdue findings, exceptions, and runtime drift.

### 14.2. Self-check guidance

- The monolith diagram/threat model is obsolete; it cannot serve as current baseline without reconciling service inventory and runtime.
- Cross-region backups, vendor remote support, analytics, and observability are independent flows/boundaries needing review.
- `NetworkPolicy` manifests do not prove CNI enforcement; require capability checks and negative connectivity tests.
- The overprivileged service account finding is not verified closed by a Done ticket; verify effective permissions and post-deploy test/operational evidence.
- Unknown vendor/subprocessor details or backup regions do not automatically prove violations, yet full-coverage claims require `INSUFFICIENT_EVIDENCE` until verified.
- Reviews need data/business owners, technical owners, and qualified reviewers; risk acceptance rests with proper risk authority.
- Review claims hold only for inspected releases/environments/scopes; never claim zero vulnerabilities or deep testing of every control.

## Summary

**Periodic architecture reviews** preserve alignment between architecture and security objectives as systems, threats, technologies, and obligations shift. Credible reviews require **risk-based scope and cadence, out-of-cycle triggers, versioned artifacts, runtime reconciliation, qualified reviewers, challenged assumptions, owned findings, and post-remediation retesting**.

In **security assurance**, conclusions must connect **current architecture and data flows → risks/threats and requirements → designed/deployed controls → inspected evidence → decisions/exceptions → remediation and follow-up reviews**. Reviews do not prove a system has no flaws; they provide a bounded, traceable evaluation updated whenever changes or new evidence emerge.
