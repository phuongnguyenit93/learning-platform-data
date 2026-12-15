# Change-Based Risk Assessment

## Learning Objectives

After this lesson, you will be able to:

- Explain **change-triggered security risk assessment** and why prior assessment conclusions lose validity when systems, data, or threats change.
- Distinguish a **change requiring reassessment** from merely editing a source file or re-running a scanner.
- Identify the change scope, assets, data flows, **trust boundaries**, security requirements, controls, and affected assumptions.
- Analyze new risks, increasing/decreasing risks, control effectiveness, and **residual risk**; explicitly document uncertainty and evidence gaps.
- Clarify who assesses, who remediates, who approves exceptions, and conditions to block or allow release.
- Produce a **claim – argument – evidence** record tied to build, environment, decision, test results, and reassessment timing.

## 1. What is change-based assessment?

In a **SECURITY_SECURITY_ASSURANCE** program, risk assessment establishes evidence that systems meet security objectives and remaining risks are handled properly. **Change-based assessment** re-examines risks and evidence whenever a change can alter the **context, exposure, impact, control effectiveness, or assumptions behind prior conclusions**.

Example: an API returning one student's progress is replaced with an API exporting the entire class's progress. The code diff might add just one endpoint, yet data scope, access rights, system load, file storage paths, and data leakage potential shift substantially. Test results for the old API **do not** prove the new export feature meets security requirements.

This connects directly to **continuous security assurance**: every change capable of affecting a claim must be examined appropriately rather than waiting for periodic audits or pentests.

### 1.1. How does it differ from periodic assessment and regression testing?

| Activity | Question | Expected output |
| --- | --- | --- |
| **Initial risk assessment** | What assets, threats, and controls does the new system have? | Risk baseline, requirements, and verification plan. |
| **Change-based assessment** | What changed relative to baseline, requiring review of which risks and assurance conclusions? | Impact/delta analysis, risk register updates, and required supplemental evidence. |
| **Periodic assessment** | Do prior assumptions, thresholds, and control efficacy remain valid over time? | Periodic review record, risk trends, remediation actions. |
| **Regression testing** | Do previously tested behaviors still hold after edits? | Test results on specific build/environment. |
| **Change approval review** | Does the change meet conditions and authority to execute? | Release decision and attached conditions. |

Change-based risk assessment **can leverage** regression tests and change-review outcomes, yet neither replaces identifying new risk scenarios. A green legacy test suite can still miss a brand-new export route.

## 2. What triggers reassessment?

Not every change demands equal depth. Organizations should publish **triggers** so security-impacting changes surface early. Triggers extend beyond code commits: architecture, infrastructure, data, permissions, vendors, business usage, and threat intelligence shifts can all alter risk levels.

| Change type | Examples | What to review |
| --- | --- | --- |
| **Feature/API** | Add export API, batch update, file download, admin endpoint. | Record-level authorization, trust boundaries, returned fields, abuse prevention. |
| **Identity and access** | Switch SSO/IdP, issuer, token claims, teacher roles. | Authentication, authorization, sessions, revocation, privileged accounts. |
| **Data and purpose** | Collect new personal data, sync to analytics, add storage zones. | Confidentiality, privacy, integrity, data flows, retention, recipients. |
| **Architecture/integration** | Split microservice, add message broker or partner. | Trust boundaries, service auth, network rules, secrets, failure modes. |
| **Infrastructure/config** | Modify ingress, IAM, network policies, TLS, logging, backups. | Service exposure, drift, runtime control efficacy, recoverability. |
| **Dependencies/platform** | Upgrade JDK, Spring Security, JWT library, or base image. | Protective behavior, config compatibility, CVEs, tests, running version. |
| **Usage pattern** | Sharp user growth, large-scale exams, new customer segment. | Outage impact, load, fraud, availability and recovery targets. |
| **Events and threats** | New exploit discovered, incident, pentest/test finds flaw. | Exploitability, old assumptions, control efficacy, urgency. |
| **Governance** | Policy, risk appetite, obligations, or owners change. | Decision criteria, approval authority, required verification depth. |

Even a tiny change can carry huge impact: changing `management.endpoints.web.exposure.include=health,info` to expose more endpoints alters very few config lines while opening a new attack surface.

### 2.1. Change triage questions

When reviewing a pull request, change ticket, or business proposal, ask:

1. Does the change **add access paths, permissions, data, or receiving systems**?
2. Does it cross a new **trust boundary**, from Internet to internal or between two operating parties?
3. Does it alter **security controls**, runtime configs, component versions, logging, monitoring, backups, or recovery?
4. Does it alter **data processing purpose**, user count, impact scale, or business requirements?
5. Could it **invalidate prior testing/audit evidence**?
6. Are there related open findings, open risks, exceptions, or unverified assumptions?

If any answer is "yes" or "unknown," perform at least a **documented impact triage**; deeper analysis may be required depending on risk. If all are "no," conclude low impact only after an accountable reviewer verified full scope—not simply because the diff is small.

## 3. Establishing baseline and impact scope

Change-based assessment needs a reference point. A **baseline** describes the previously assessed system: assets, version, environment, data flows, security requirements, controls, test results, residual risks, and key assumptions.

### 3.1. Change recording framework

| Field | Questions to answer |
| --- | --- |
| Change ID and owners | Who proposed it, who implements it, who assesses security? |
| Purpose of change | What are the business benefit, new usage conditions, and target rollout date? |
| Before/after | How do features, data, permissions, architecture, or configs differ? |
| Assets/environments | Which APIs, databases, networks, accounts, production/staging are affected? |
| Boundaries and recipients | Are there new Internet → service, service → third-party, or user → other-user-data flows? |
| Baseline and artifacts | Prior deployed version, new commit/build, source docs, and configs? |
| Risk/requirement links | Which Risk IDs, requirements, and existing controls need review? |
| Rollout/rollback | Is there phased rollout, feature flags, rollback path, and data preservation? |
| Assumptions and gaps | What lacks diagrams, tests, or live observational data? |

Listing changed Git files alone is never enough. A feature flag can activate old behavior for a new user cohort; a migration can widen access while Java code stays untouched; an external IdP config change can break prior token claims with zero commits in the repo.

### 3.2. Using data-flow diagrams to spot trust boundaries

Suppose a learning-progress export feature uses file storage and temporary download links:

```mermaid
flowchart LR
    A["Teacher / browser"] -->|HTTPS + session| B["Progress API"]
    B -->|Class permission| C["Authorization service"]
    B -->|Read by class| D[("Learning database")]
    B -->|Create job| E["Export worker"]
    E -->|Write file| F[("Object storage")]
    B -->|Scoped download URL| A
    G["Other users / Internet"] -.->|Probe ID, URL, or role| B
    G -.->|Leaked URL| F
```

Clarify where **permissions are checked**, where **data copies are created**, who controls **URL keys and expiry**, who can read storage files, how audits log access, and how access revokes when a teacher leaves a class. A diagram is a question-asking tool; by itself it never proves controls work.

## 4. Step-by-step change-based assessment method

A pragmatic eight-step workflow. Depth should match consequences and exposure, while decision logic and evidence stay clear.

```mermaid
flowchart TD
    A["1. Intake change and baseline"]
    B["2. Classify impact tier and scope"]
    C["3. Update assets, data flows, trust boundaries"]
    D["4. Identify new risk scenarios / assumptions"]
    E["5. Evaluate controls and residual risk"]
    F["6. Define required testing and evidence"]
    G{"7. Decide against risk thresholds"}
    H["Block/revise/escalate or valid exception"]
    I["Controlled rollout"]
    J["8. Runtime verification, monitoring, update records"]
    A --> B --> C --> D --> E --> F --> G
    G -->|Fails / missing evidence| H --> E
    G -->|Qualifies| I --> J
    J -->|Drift / new finding| D
```

### Step 1 – Intake and confirm change objectives

Record change ID, requester, business scope, affected systems/versions, deployment plan, and current baseline. Missing owners, unclear datasets, or unknown deployment targets must be flagged as **missing information**, never defaulted to low impact.

### Step 2 – Classify assessment depth

Use triggers, asset sensitivity, change complexity, number of affected trust boundaries, and open risks. Illustrative internal tiering:

| Assessment tier | Typical conditions | Minimum output |
| --- | --- | --- |
| **Light** | Static UI tweak; verified no changes to data flows, permissions, configs, or security controls. | Triage checklist, non-impact rationale, and reviewer/owner. |
| **Standard** | Edits to existing API logic, dependency upgrades, bounded config changes. | Delta assessment, risk/requirement links, targeted tests, release decision. |
| **Deep** | New personal data, partner integrations, privileged access, new trust boundaries, or critical safeguard changes. | Threat modeling, security/risk owner involvement, broader tests, residual risk review, pre/post-deploy reviews. |
| **Emergency** | Incident, active exploitation, or urgent mitigation to contain harm. | Playbook rapid assessment, emergency approval within authority, action evidence, and mandatory post-audit. |

This is an **example model**, not a mandatory standard scale. A change initially tagged "Light" must be upgraded if new evidence reveals broader impact.

### Step 3 – Compare before and after states

Review APIs/schemas, identity and authorization, data, dependencies, deployments, infrastructure, and integrations. Identify impacted prior **assurance claims**. Examples:

- Adding a download API → claim "all certificate retrieval paths check resource-level permissions" needs review.
- Changing JWT issuer/audience rules → claim "only tokens from trusted IdP are accepted" needs fresh evidence.
- Caching progress data → triggers cache security, TTL, tenant isolation, and expiry handling requirements.
- Turning off log sampling to save cost → affects event detection and logging control proof.

### Step 4 – Identify risk scenarios

For each impactful change, frame scenarios structurally:

> **Actor/threat source** can perform **action or trigger failure** via **exposure/condition**, affecting **asset**, causing **consequence** to security objectives.

Ask: who gains new permissions? Are there authorization bypass paths? Where is data copied? Could a vendor failure halt service or grant wrong access? Which assumptions did prior controls rely on? Can risk arise **when users or operators follow expected workflow** yet processing purpose shifted?

### Step 5 – Evaluate inherent risk, control effectiveness, and residual risk

**Inherent risk** evaluates the scenario before factoring relevant safeguards per chosen method. **Residual risk** evaluates consequences and likelihood **after verifying** control effectiveness. Without evidence for a key control, never treat risk reduction as guaranteed.

Record **assumptions, confidence, and unverified areas**. A staging finding does not prove production was exploited; conversely, observing no exploits in production does not prove the bug is absent.

### Step 6 – Define required verification and evidence

Connect **risk scenario → security requirement → control → test/review/audit → artifact**. Match verification to scenario nature: business authorization flaws require record-level permission tests and logic review, while dependency CVEs require composition and reachability analysis; neither scanner replaces the other.

### Step 7 – Decide and manage release

Compare residual risk and evidence gaps against approved **risk appetite/limits**. Possible outcomes:

- **Qualified within assessed scope:** relevant, current evidence satisfies required thresholds.
- **Must remediate first:** a control failed or findings breach limits.
- **Insufficient evidence:** cannot auto-pass; gather more verification or escalate per process.
- **Time-bound exception:** permitted only by policy, approved by proper authority, with mitigations, expiry, and verification criteria.

### Step 8 – Post-deployment verification and closing the loop

Verify live build/config, security checks on relevant access paths, telemetry, and rollback readiness. Then update the risk register, evidence, claims, findings, and owners. If a canary/feature flag expands user reach, continued rollout still needs matching impact evaluation.

## 5. Evaluating new, increased, decreased, and hidden risks

A solid change assessment looks beyond "are there new vulnerabilities?" Changes can:

| Delta type | Illustration | Assessment approach |
| --- | --- | --- |
| **New risk** | Adding CSV export to object storage. | Threat model export flow, file permissions, retention period. |
| **Increased risk** | Exposing an internal API to the Internet. | Re-check exploitability, rate limits, authN/authZ, logging. |
| **Decreased risk** | Adding strong auth and default-deny permissions. | Verify live operation; evaluate availability and fallback-flow impacts. |
| **Shifted risk** | Moving from self-managed DB to cloud managed service. | Review shared responsibility, data residency, vendor access, recoverability. |
| **Exposed latent risk** | New tests reveal authorization was previously missing. | Check since when the control could have failed and whether incident handling applies. |
| **Invalidated evidence** | Changing Spring Security config or JWT flow. | Re-run security tests on new config and build. |

Even a risk-**reducing** change can introduce side effects. For example, enforcing an extra auth step could break account recovery or incident-response paths if untested. Never inspect only a single security property.

### 5.1. Scoring and uncertainty

A simple method uses 1–5 `Impact` and `Likelihood` scales for **relative prioritization**. Reference formula:

```text
Risk score = Impact (1..5) × Likelihood (1..5)
```

**Study-only example**: personal data exposure with `Impact=5` and `Likelihood=3` gives score 15; after obtaining effective authorization evidence, the team reassesses likelihood per internal methodology. Scores are **ordinal estimates**, not probabilities or monetary loss; never subtract an arbitrary integer just because "control enabled."

Also record confidence—such as `CONFIRMED`, `PARTIALLY_VERIFIED`, `UNKNOWN`—with rationale. For catastrophic consequences or mandatory rules, escalation triggers must operate independently of mid-range scores.

## 6. End-to-end example: adding a progress-export feature in Java/Spring Boot

### 6.1. Current state and change

**Before change:** `GET /api/learners/{learnerId}/progress` returns one student's progress. Access is restricted to the owner or assigned teacher.

**After change:** product adds `POST /api/courses/{courseId}/progress/exports` for teachers to export progress for every student in a class. A background worker generates a CSV, stores it in object storage, and returns a download link.

New assessment must examine: class-level authorization, exported fields, file storage, URL access, storage permissions, retention period, files persisting after teacher reassignment, async error handling, and audit logging.

### 6.2. Delta risk register

| Risk ID | Risk scenario | Existing controls/evidence | Additions required |
| --- | --- | --- | --- |
| `R-EXP-01` | Teacher swaps `courseId` to export an unassigned class. | Individual progress tests do not cover export. | Server-side class authorization, valid/invalid teacher tests. |
| `R-EXP-02` | CSV download URL gets shared or stays valid too long. | Baseline had no file download mechanism. | Short-lived URLs, access control, expiry and permission-change tests. |
| `R-EXP-03` | Worker writes files to a public bucket or over-privileged path. | Infra policy from old API didn't cover new bucket. | IAM/bucket policy review, runtime config check, out-of-scope access tests. |
| `R-EXP-04` | Sensitive data beyond business need gets exported. | Old API returned only a few fields. | Minimal CSV schema design, data-flow and privacy requirements review. |
| `R-EXP-05` | CSVs outlive retention or remain unpurged on job failure. | No lifecycle rule for export files existed. | Retention/lifecycle config, cleanup tests, copy and exception checks. |
| `R-EXP-06` | Concurrent export jobs overload the database. | Old API rate limits do not govern background jobs. | Rate/size/concurrency limits, load tests, and resource monitoring. |

### 6.3. Illustrative application-layer control

An example placing authorization at the service layer using authenticated identity and server-stored assignment records:

```java
@Service
class CourseExportService {
    private final CourseExportJobRepository jobs;

    CourseExportService(CourseExportJobRepository jobs) {
        this.jobs = jobs;
    }

    @PreAuthorize("@courseAccess.canExport(authentication, #courseId)")
    public ExportJobId requestExport(long courseId) {
        return jobs.enqueueForCourse(courseId);
    }
}
```

The `courseAccess.canExport(...)` expression is a **hypothetical application policy** that must verify `courseId` access against a trusted data source. Method security must be enabled and controllers must offer no bypass routes. The snippet only illustrates where a control sits; by itself it verifies neither the permission logic, worker rights, nor download URLs.

An integration test can verify the final API path using test fixtures assigning `teacher-a` to course 42 while leaving `teacher-b` unassigned:

```java
@Test
@WithMockUser(username = "teacher-b", roles = "TEACHER")
void otherTeacherCannotExportClassProgress() throws Exception {
    mockMvc.perform(post("/api/courses/42/progress/exports"))
           .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "teacher-a", roles = "TEACHER")
void assignedTeacherCanRequestExport() throws Exception {
    mockMvc.perform(post("/api/courses/42/progress/exports"))
           .andExpect(status().isAccepted());
}
```

These tests are **structural examples**, assuming Spring Security/MockMvc are fully configured, fixture data matches, and the controller returns `202 Accepted` on job enqueue. In projects enabling session CSRF protection, test requests must also supply valid CSRF tokens where applicable; never disable the control you intend to verify just to make tests pass.

A **more complete assurance test suite** covers: unauthenticated requests, role tampering, revoked teacher assignments, cross-class data leakage inside exported files, object read permissions, expired URLs, failed/retried jobs, storage expiration, logs free of CSV/tokens, plus live deployment configuration checks. Crucially, permission to **enqueue a job** and permission to **download the output** are two distinct attack surfaces.

### 6.4. Before and after change: what must be re-proven?

| Pre-change claim | Why affected? | Post-change evidence |
| --- | --- | --- |
| "Only authorized users view student progress." | Export flow adds a bulk-view path. | Export threat model, authorization review, integration tests on all entry points. |
| "Learning data flows only through approved systems." | Adds worker and object storage. | Data-flow map, storage/worker IAM, retention checks, and access logs. |
| "Sensitive data access leaves audit trails." | Async jobs and file downloads may omit requester logs. | End-to-end audit test linking requester, job ID, and download events. |
| "Release has no known bypasses." | Legacy tests do not cover the new endpoint. | Updated results tied to commit/build, environment, finding list, and release decision. |

## 7. From risk assessment to Claim – Argument – Evidence

Change-based assessment must yield evidence supporting **scoped conclusions**, not merely writing "risk assessed" in a ticket.

### 7.1. A verifiable claim

**Claim:** "In release `release-X`, within the scope of the class-progress export API, only currently assigned teachers can initiate and download exports for their classes; exported files are not publicly readable and expire per approved policy."

**Argument:**

1. Job creation authorization checks server-side assignment records and never trusts client-asserted `courseId` permissions.
2. File access binds to identity or restricted capability design with defined expiry and revocation.
3. Worker, object storage, and download paths enforce approved scoped configuration.
4. Positive, negative, expiration, configuration review, and post-deploy verification tests confirm these conditions on the target build/environment.

**Auditable evidence:** data-flow diagram, threat model, authorization logic review, assigned/unassigned teacher tests, unauthorized storage access tests, expired/revoked URL tests, live config, release pipeline logs, and open findings.

**Limitations:** evidence does not prove all unknown bugs are gone; if job retries or revocation workflows went untested, mark `INSUFFICIENT_EVIDENCE` for those sub-claims.

### 7.2. Delta assessment record template

```yaml
assessment_id: "CHG-RISK-008"
change_id: "CHG-EXAMPLE-142"
system: "learning-progress-api"
scope:
  change: "Batch export of course progress"
  source_revision: "<commit-sha>"
  release: "<release-id>"
  environments: ["staging", "production"]
baseline_ref: "risk-assessment/<previous-version>"
affected_assets:
  - "Personal learning records"
  - "Exported CSV objects"
affected_requirements:
  - "SEC-AUTHZ-01"
  - "SEC-LOG-01"
risk_deltas:
  - risk_id: "R-EXP-01"
    change: "NEW"
    scenario: "Unassigned teacher exports another class"
    control: "Server-side class authorization"
    residual_risk: "UNDER_REVIEW"
    uncertainty: "Revocation behavior has not been tested"
evidence_required:
  - "Authorization integration tests"
  - "Storage access and expiration tests"
  - "Runtime configuration review"
decision:
  state: "PENDING_EVIDENCE"
  decision_owner_role: "authorized-risk-owner"
follow_up:
  - "Reassess after permission or export pipeline changes"
```

All IDs and values above are **examples**, not an executed assessment result. Transition `PENDING_EVIDENCE` to `APPROVED` only with real evidence, proper approval authority, and compliance with active requirements.

## 8. Roles, responsibilities, and approval authority

Assessment has value only when clarifying **who describes changes**, **who evaluates impacts**, **who fixes controls**, **who verifies**, and **who accepts residual risk**.

| Role | Responsibility on change | Evidence or decision |
| --- | --- | --- |
| **Change requester/product owner** | States purpose, features, data, user scope, and rollout timing. | Change request, business acceptance criteria. |
| **Developer/architect** | Analyzes design, security assumptions, trust boundaries, code, and tests. | Threat model, code review, test results. |
| **Operator/platform team** | Inspects config, IAM, network, deployment, logging, backups, and runtime efficacy. | IaC diff, runtime verification, post-deploy evidence. |
| **Security/Risk team** | Advises on risk scenarios, ratings, controls, risk limits, and escalation rules. | Risk assessment, findings, remediation advice. |
| **Assurance reviewer** | Checks completeness of claim/argument/evidence; highlights gaps or drift. | Review outcome, evidence requests, remediation verification. |
| **Authorized risk owner** | Decides residual-risk treatment and policy-permitted exceptions. | Scoped decision with rationale, conditions, and reassessment due date. |
| **Audit/independent assessor** | Evaluates process conformance and evidence within inspection scope. | Audit report, findings, remediation tracking. |

For sensitive changes, separate the **implementer** from the **approver or verifier** commensurate with risk. In smaller teams lacking full separation, use compensating peer reviews, independently logged automated gates, or authorized post-deployment audits.

**A risk owner cannot waive mandatory obligations** via internal risk acceptance. Data-protection and incident-notification legal/contractual obligations apply within their legal context.

## 9. Tying change-based assessment to CI/CD and release gates

Automation spots triggers early and keeps evidence uniform, yet **never replaces judgment on business impact**. Example generic pipeline:

```text
Pull request / Change request
    ↓
Classify change: API, data, IAM, dependency, infrastructure...
    ↓
Link affected risks/requirements/controls
    ↓
Select mandatory security tests, reviews, and evidence
    ↓
CI runs checks and stores versioned artifacts
    ↓
Reviewer evaluates residual risk and evidence gaps
    ↓
Release gate: PASS | FAIL | INSUFFICIENT_EVIDENCE
    ↓
Controlled release → post-deploy checks → update risk register
```

An illustrative hypothetical gate configuration:

```yaml
change_gate:
  change_id: "<change-id>"
  required_on_triggers:
    authorization_change:
      - "Object-level authorization tests"
      - "Review of affected APIs and export paths"
    data_flow_change:
      - "Updated data-flow diagram"
      - "Privacy and retention review"
    infrastructure_change:
      - "Configuration baseline comparison"
      - "Post-deploy verification"
  outcomes:
    PASS: "All required scoped evidence verified"
    FAIL: "Required control or test failed"
    INSUFFICIENT_EVIDENCE: "Required test or artifact missing"
  exception:
    permitted_only_by_policy: true
    required: ["Authorized owner", "Residual risk", "Mitigation", "Expiry"]
```

This is illustrative only; real pipelines need enforcement and must prevent unauthorized users from altering gate configurations. Crucially, **skipped tests or missing artifacts** must appear clearly as missing evidence. A `PASS` status supports claims only within inspected scope—it never proves the entire system is risk-free.

### 9.1. Review outcomes need three distinct states

| Outcome | When applied | Action |
| --- | --- | --- |
| **PASS within scope** | Relevant requirements verified per criteria with valid evidence. | Proceed per workflow; continue monitoring. |
| **FAIL** | A security control or mandatory requirement failed. | Fix, isolate, or mitigate and re-verify; escalate if needed. |
| **INSUFFICIENT_EVIDENCE** | Missing data on payload, permissions, tests, runtime, or scope. | Supply assessment and evidence; do not conclude safe. |

For emergency incident fixes, use an approved **emergency change** path: rapid playbook assessment plus mandatory post-incident review. Never treat urgency as an excuse to skip archiving evidence or let one person approve exceptions unilaterally.

## 10. Post-deployment verification and reassessment on new signals

Production can differ from staging in versions, environment variables, ingress, policies, data partitions, or feature flags. Change-based assessment is therefore incomplete until live deployment state is verified in required scope.

Post-release checks may include:

- Reconcile running image/build/config against approved artifacts; spot instances still running old versions.
- Verify authN/authZ flows using real permission rules or safe test fixtures across main and secondary paths.
- Confirm storage, network policies, logs, and safeguards operate as designed without exposing live data during tests.
- Monitor latency, errors, load, anomalous access events, rate-limit hits, and failed job/export indicators.
- Ensure rollback neither reintroduces vulnerable builds nor corrupts data created by the change.
- Update requirement, finding, risk, and evidence catalogs as rollouts expand to more users or features.

### 10.1. Triggers forcing assessment reopening

Reopen prior assessments upon **new changes to permissions, data, partners, architecture, deployment setup, or threat intel**, when a control fails, or when existing evidence expires. For instance, if an export download URL once had a short TTL yet live config shifts to non-expiring, prior claims must reopen even with unchanged API code.

Workflows should record **who detected the trigger**, **who gets notified**, **priority level**, **which artifacts to re-run**, and **who decides** once new evidence arrives.

## 11. Metrics and reporting in continuous security assurance

Governance needs visibility into **assessment coverage** and **open gaps**, not just total PRs or scanner runs.

| Metric | Purpose | Caution when interpreting |
| --- | --- | --- |
| Share of mandatory-trigger changes with risk assessment | Checks trigger handling reliability. | Weak classification rules yield high rates while missing real risks. |
| Time from change request to assessor assignment | Measures routing speed. | Fast assignment does not ensure deep assessment. |
| Count of changes in `INSUFFICIENT_EVIDENCE` | Spots evidence bottlenecks delaying decisions. | Never merge with control `FAIL` counts. |
| Share of impacted security requirements retested on new build | Shows assurance freshness. | Test quality and scope matter more than pass count. |
| Post-release findings by change type | Evaluates pre-release screening efficacy. | Rising counts may reflect better detection; also inspect impact. |
| Overdue or out-of-authority exceptions | Alerts to accumulating governance debt. | Few exceptions doesn't mean low risk if unrecorded. |
| Share of runtime checks after critical changes | Proves deployed posture matches expectations. | One-time checklists miss ongoing config drift. |

Reports for **engineering** need scenarios, endpoints, controls, tests, versions, and actions. Reports for **risk owners/leadership** need residual risk, trends, threshold breaches, missing evidence, pending decisions, and due dates. Restrict sensitive report details on a need-to-know basis.

## 12. Common pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assessing only large or multi-line PRs. | Misses small config/feature-flag diffs opening wide access. | Trigger on **impact** to assets, permissions, and trust boundaries. |
| Re-running only legacy unit tests. | Misses new data flows and behaviors. | Update threat models, write delta scenario tests, inspect runtime. |
| Treating a library CVSS score as full business risk. | Misses exposure, data context, exploitability, and impact. | Assess system, assets, controls, and environment. |
| Scoping impact solely within the Java repo. | Misses IdP, cloud IAM, storage, network, and vendors. | Inspect full data paths and relevant configurations. |
| Treating missing tests as pass because CI is green. | Unfounded assurance claims. | Separate `PASS`, `FAIL`, `INSUFFICIENT_EVIDENCE`. |
| Risk owner signing non-expiring exceptions. | Findings linger indefinitely as default state. | Enforce bounded scope, mitigations, expiry, tracking owner. |
| Closing findings upon code merge. | Production may run older builds or different configs. | Require deployment verification and matching retests. |
| Skipping reassessment after incidents/new threats. | Relies on stale assumptions or evidence. | Establish reassessment triggers and owners. |
| Pasting personal data or raw secrets into evidence. | Audit artifacts become a new leak point. | Minimize, redact, store in access-controlled artifact vaults. |

## 13. Case exercise

**Context:** A Spring Boot learning platform ships three changes in one release:

1. **Change A:** turns a personal progress endpoint into a teacher CSV export API storing files for 24 hours in object storage.
2. **Change B:** upgrades Spring Security and changes `ROLE_TEACHER` mapping from JWT claims; CI currently runs only "login succeeds" tests.
3. **Change C:** changes button color on a static landing page; diff verified free of logic, data, config, or dependency changes.

The team wants to ship on the committed date; the security reviewer lacks export authorization test results, and Operations has not inspected the staging bucket.

**Tasks:**

1. Classify assessment tiers for A, B, and C, justifying by **impact on data, permissions, and trust boundaries**, not line counts.
2. List at least **four new or modified risk scenarios** for A; specify matching security requirements and controls.
3. For B, state which prior claims lose validity and which tests must be added (invalid tokens, missing/wrong roles, unassigned teachers).
4. Identify **inherent risk, residual risk, uncertainties** for one scenario; explain why missing tests never justify concluding low risk.
5. Write a **claim → argument → evidence** block for CSV download permissions. Evidence must cover both application tests and storage/runtime checks.
6. Select gate statuses for A and B today; specify who holds exception-approval authority if policy permits, and what data the decision needs.
7. Describe post-deployment checks, reassessment triggers, and how to detect download URLs persisting past expected expiry.

**Self-check hints:** A needs deeper threat modeling due to expanded data scope and file storage; B changes core security plumbing requiring authorization retests; C qualifies for light assessment once verified free of side impacts. With A and B missing mandatory evidence, the proper hypothetical gate status is `INSUFFICIENT_EVIDENCE`, never `PASS`. For A, verify job-creation rights **and** file-download rights, minimal CSV fields, bucket policies, TTL, post-revocation access, and cleanup. For B, verify live token role mapping and real authorization flows. Post-verification conclusions hold only for the exact build, config, and tested scope.

## Summary

**Change-based assessment** links engineering/operational decisions to a **continuous security assurance** program. Every change affecting assets, permissions, data flows, controls, or threat context must follow **trigger → baseline/delta → risk scenarios → controls and residual risk → requirements/evidence → authorized decision → post-deploy check → reassessment**. Its value lies in spotting what prior conclusions no longer prove, and generating sufficient fresh evidence to decide within organizational risk appetite.
