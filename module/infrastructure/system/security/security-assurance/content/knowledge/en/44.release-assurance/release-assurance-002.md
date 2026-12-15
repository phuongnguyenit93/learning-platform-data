# Release Risk: Assessing the Security Risk of a Release

**Release risk** is the set of potential adverse impacts when a **product version or change bundle is delivered to users or a target environment**. Risk can stem from source code vulnerabilities, misconfigurations, incompatible dependencies, the software supply chain, data migrations, differences between test and production environments, an unsuitable rollout plan, or multiple individually safe changes that interact to produce a failure.

Within the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, a release risk assessment must produce an **evidence-backed argument** that the release meets security objectives within the approved scope. The output is not merely “pipeline green”, but a substantiated decision on **releasing, holding, limiting rollout, or conditionally accepting risk**, accompanied by pre- and post-deployment evidence and monitoring mechanisms.

> **Core question:** What risks does this specific release introduce into the target environment, do critical security controls remain effective, what gaps remain unproven, and who has the authority to decide whether to proceed or stop?

**Clarify from the start:** a single small change can carry very high risk; conversely, a release containing many small changes can create **cumulative risk** by jointly affecting IAM, data, API contracts, or dependencies. Release assurance must examine **overall system behavior once changes are combined**, rather than reviewing pull requests only individually.

## 1. Learning Objectives

After this lesson, learners can:

1. Define release risk and distinguish **release risk**, **change risk**, **deployment risk**, **vulnerability risk**, and **residual risk**.
2. Identify **cumulative and interactive risks** across multiple changes within the same release.
3. Define the release scope, release candidate, artifacts, dependencies, data, environments, and blast radius to be assessed.
4. Write risk scenarios containing **threat/failure mode, conditions, assets, impact, evidence, and controls**.
5. Design **release readiness / GO–NO-GO** gates based on risks and security requirements.
6. Understand how to use test results, SBOM, provenance, configurations, audits, threat modeling, and business acceptance as **evidence**, while recognizing each source's limitations.
7. Select appropriate rollout/canary strategies, feature flags, rollback/forward-fix options, monitoring, and stop criteria.
8. Manage security exceptions, deferred findings, risk ownership, and risk approvals prior to release.
9. Record **post-release verification** outcomes and release closure decisions without extrapolating beyond the evidence.
10. Analyze a multi-change payment release and make a reasoned release decision.

---

## 2. How Does Release Risk Differ from Change Risk?

**Change risk** focuses on the impact of moving one component or process from state A to state B. **Release risk** examines the **final bundled change set**, the build–test–approval–deployment chain, and the integrated behavior of the version delivered to customers or production.

| Dimension | Change Risk | Release Risk |
|---|---|---|
| Subject | A specific change or work item | A release candidate, change set, artifacts, and distribution plan |
| Question | What can go wrong with change X? | When X, Y, and Z are released together, what risks do the system and customers face? |
| Dependencies | Direct dependencies of the change | Cross-service compatibility, shared platform, feature flags, migrations, release train |
| Traceability | Change request, PR, config diff | Release manifest, artifact/version, change set, SBOM, deployment plan |
| Testing | Unit/integration/security tests for the change scope | End-to-end, compatibility, regression, and security assurance for the full version |
| Decision | Approve or reject the change | GO/NO-GO, staged GO, hold, rollback, release acceptance |
| Post-check | Confirm the change was deployed safely | Verify the exact release is running and operating safely against the release criteria |

For example, three changes were approved separately:
- The API changes how tokens are validated.
- The backend adds a new version of the token validator library.
- A data export job uses a new service identity.

Each change has its own tests. However, if the release updates both the IdP and the backend library simultaneously, an older job might fail to validate new tokens. If the team only looks at “Approved” tickets, they will miss the **compatibility risk of the final combination**.

### 2.1. Related Terms

- **Release candidate (RC):** the specific set of artifacts and configurations nominated for release; must be sufficiently identified for verification and reproduction.
- **Release baseline:** the accepted state prior to the release, used to identify changes in security controls and behavior.
- **Release manifest:** the inventory of versions, artifacts, dependencies, configurations, and changes included in the release.
- **Release readiness:** readiness of code, tests, operations, support, security, recovery, and approvals for the release scope.
- **Deployment:** the act of delivering artifacts/configs to an environment; a successful deployment **does not by itself prove** security acceptance of the release.
- **Feature exposure:** the extent to which users/tenants are permitted to use a feature, which may differ from when the artifact was deployed.
- **Residual release risk:** remaining risks after controls, with an owner and appropriate decision.
- **Post-release verification:** evidence-backed checking that the deployed version satisfies business, security, observability, and recovery criteria.

## 3. Why Is Release Risk Not Simply the Sum of Change Risk Scores?

A release is **systemic**: one change can invalidate an assumption, test, or control of another change.

### 3.1. Interaction Risk

Example:

- Change A tightens least-privilege IAM permissions to protect data.
- Change B alters a secret path and KMS permissions.
- Change C deploys a worker reading the new secret.

A and B may be individually sound, yet their combination can prevent the worker from reading the secret and cause an outage. If the team rushes to fix it with a wildcard policy, the release may instead create an account-wide secret exposure risk.

### 3.2. Common-Mode Failure Risk

Multiple services upgrade the same base image or library. If the shared dependency has a defect, impact can spread widely even though each service had minimal changes. Likewise, a misconfigured deployment template or over-privileged CI runner can affect every artifact in a release train.

### 3.3. Mixed-Version Risk

During a rolling deployment, old and new versions run concurrently:
- A new producer sends a message schema an old consumer cannot parse.
- A new token is accepted by the new gateway but rejected by an old worker.
- The new app writes data in a new format that the old app cannot read upon rollback.
- An authorization policy rolls out asynchronously across two regions.

A release tested only at **100% new version** can miss the **mixed-version** window that exists during real rollouts.

### 3.4. Timing and Release Schedule Risk

Multiple releases may deploy closely together, jointly touching a shared database, IdP, KMS, or network. Total risk depends on the change schedule, ongoing incidents, load levels, and on-call support capacity. Simply adding up Low/Medium/High labels rarely reveals this.

**Principle:** release evaluation must assess **compatibility, dependencies, ordering, concurrency, and blast radius**, rather than mechanical score summation without a validated model.

## 4. Defining Release Scope Before Evaluation

Without knowing exactly **which versions and assets will be released**, any assurance conclusion lacks grounding.

A minimum release scope requires:

| Component | Must Specify | Verification Question |
|---|---|---|
| Release identity | ID, tag/commit, artifact digest, target date | Can the tested build be matched accurately to the deployed build? |
| Services | API, worker, UI, gateway, DB, cron, batch | Are any services or async paths omitted? |
| Environments | Production, DR, staging, region, cloud account | Are there config differences from the test environment? |
| Changes included | PRs, change requests, migrations, policy/config diffs | Are there unlisted changes or cherry-picks? |
| Dependencies | IdP, KMS, queue, cache, vendor API, libraries | Who shares these libraries or providers? |
| Data | Data types, schema, encryption, retention | Are processing, export, or backup changed? |
| Identities | Human/admin, service identity, support, break-glass | Which permissions increase/decrease; are there secondary grant paths? |
| Exposure | Users/tenants, feature flags, traffic percentage | Does deploying the build also turn on the feature? |
| Timing | Release window, change/incident calendar, backups | Is there sufficient time and capacity to respond? |
| Recovery | Rollback, forward fix, backup, failover, owner | Has the recovery path been tested against the data state? |

### 4.1. Release Manifest as a Key Input

A simple manifest might look like:

~~~yaml
release:
  id: REL-EXAMPLE-2026-014
  candidate: rc-3
  target_environment: production
  regions: [region-a, region-b]
  services:
    - name: checkout-api
      artifact_digest_ref: "restricted/artifacts/checkout-api/sha256"
    - name: payment-worker
      artifact_digest_ref: "restricted/artifacts/payment-worker/sha256"
    - name: identity-adapter
      artifact_digest_ref: "restricted/artifacts/identity-adapter/sha256"
  changes:
    - CHG-EXAMPLE-101
    - CHG-EXAMPLE-102
    - CHG-EXAMPLE-103
  schema_migrations:
    - MIG-EXAMPLE-08
  configuration_baseline_ref: "restricted/config/rel-014"
  feature_flags_ref: "restricted/flags/rel-014"
  dependency_inventory_ref: "restricted/dependencies/rel-014"
  security_requirements_ref: "restricted/requirements/checkout"
~~~

This is an **illustrative template**, not evidence that the artifacts have been built or deployed. Build provenance, deployment records, and runtime verification are still required. If the candidate changes from rc-3 to rc-4, you must review **which tests and approvals remain valid**. Do not automatically reuse rc-3 test results to conclude on rc-4 when changes affect the tested scope.

## 5. Categorizing Release Risks

Release security assurance typically requires evaluating multiple properties simultaneously.

| Risk Category | Question | Example |
|---|---|---|
| **Confidentiality** | Does the release create an unauthorized data read/export path? | Export endpoint skips tenant check |
| **Integrity** | Could it write bad data, lose ordering, or duplicate transactions? | Migration maps payment statuses incorrectly |
| **Availability** | Could the release make the service unavailable or excessively slow? | Token rotation causes batch jobs to fail |
| **Authentication / authorization** | Do roles, policies, tokens, or sessions change? | Gateway trusts a client-supplied tenant header |
| **Cryptographic protection** | Are keys, secrets, encryption, or artifact signing affected? | KMS permissions prevent backup decryption |
| **Auditability / detection** | Do logging, tracing, and alerts still cover mandatory events? | New event format breaks SIEM parsing |
| **Privacy / compliance** | Is data used, stored, transmitted, or shared differently? | Added analytics sends PII outside approved scope |
| **Supply chain** | Are artifacts, dependencies, and the build pipeline trustworthy? | Built from an unverified package |
| **Resilience / recovery** | Do failover, restore, rollback, and runbooks still fit? | Release alters schema while DR site runs old version |
| **Operational governance** | Are owners, approvals, exceptions, and support adequate? | High risk lacks an acceptance decision |
| **Third-party dependency** | Did a provider alter APIs, SLAs, or trust boundaries? | Payment provider deprecates legacy authentication |

A single flaw can span multiple categories. For instance, a KMS misconfiguration reduces both availability and data recoverability. Assessments should record **all relevant consequences and controls**, rather than forcing everything under one label.

## 6. Scenario-Based Risk Analysis

A bare label like “High-risk release” lacks specific reasoning. Write **risk scenarios** that can be turned into tests.

**Template:**

> When release R deploys change X in context C, event/behavior Y may occur due to dependency or control gap Z, causing impact I to asset/business process A. Risk level is evaluated using method M and treated with measures T, requiring evidence E.

Example:

> When the release rotates token signing keys and updates the gateway, batch workers using an old key cache may reject new tokens during the mixed-version window, stalling orders. Mitigations include a bounded dual-key acceptance period, worker compatibility testing, queue alerts, and a verified rollback plan.

### 6.1. Scenarios Covering Both Adversarial and Accidental Factors

- **Threat-driven:** an attacker exploits a new API missing authorization to read another tenant's records.
- **Failure-driven:** a schema migration bug puts orders into an invalid state.
- **Misconfiguration-driven:** a CI deployment template widens network policy beyond requirements.
- **Dependency-driven:** a provider rotates certificates and the service fails TLS verification.
- **Operational-driven:** legacy alert rules fail to parse post-release event formats.
- **Recovery-driven:** app rollback occurs after the database ran an incompatible migration.

Every scenario must have an **owner, impact, likelihood or exposure rating per internal rules, controls, verification criteria, and residual risk**.

### 6.2. Illustrative Risk Matrix

| Scenario | Inherent Risk (Illustrative) | Controls | Evidence to Assess Residual Risk |
|---|---|---|---|
| Cross-tenant export | Critical | Object-level authorization, negative tests | Role/tenant/route tests on exact artifact |
| Worker rejects new tokens | High | Compatibility window, canary | Mixed-version test results and queue monitoring |
| Migration corrupts data | Critical | Rehearsal, reconciliation, rollback strategy | Business and data reconciliation results |
| Audit log drops a source | High | End-to-end event tests, ingestion alerts | Event trace from source to SIEM |
| Dependency has unresolved CVE | Depends on asset/exposure | Update or appropriate exception | SBOM/version, triage, retest, and risk decision |

These labels and ratings are **illustrative**, not mandatory severity definitions. Do not assume “Critical” carries a specific SLA without defined internal criteria or applicable obligations.

## 7. Assessing Cumulative and Correlated Risks

This is the crucial distinction between release-level review and approving individual changes in isolation.

### 7.1. Building a Dependency Map

~~~mermaid
flowchart TD
    R["Release candidate R"] --> A["API authz change"]
    R --> B["IdP/token rotation"]
    R --> C["Database migration"]
    R --> D["Logging pipeline update"]
    A --> E["Gateway + service identities"]
    B --> E
    B --> F["Batch workers + DR site"]
    C --> G["Checkout API + payment worker"]
    D --> H["SIEM parser + security alerts"]
    E --> I["Cross-service integration tests"]
    F --> I
    G --> I
    H --> I
~~~

Release-level assurance asks more than whether the four changes have unit tests; it examines the **interaction paths** between them:

1. Does changing the IdP alter how sessions or workload identities behave?
2. Does the new API authz trust claims in tokens after rotation?
3. Can the payment worker handle the new schema while still using old tokens?
4. If the API rolls back, is the migrated database compatible?
5. Does the new logging capture errors occurring while services run two concurrent versions?

### 7.2. Common-Mode Failure

A shared dependency such as KMS, IdP, DNS, storage, feature flag service, or CI/CD can become a single point of failure across components. A small change to that dependency sharply increases blast radius.

Do not treat multiple tests sharing the **same failure mode** as independent sources of confirmation. If every test runs against the same mock IdP, all PASS results do not prove interaction with the production IdP.

### 7.3. Temporal Overlap Risk

A release might deploy while:

- Another incident is ongoing.
- An urgent patch is incomplete.
- The system is in failover or a DR drill.
- A provider has scheduled maintenance.
- Operations already scheduled a major change on a shared database.

If the release window reduces detection or rollback capability, reflect that in the risk decision even if source code is unchanged.

## 8. Baseline and Release Delta: Knowing What Truly Changed

A sound risk assessment compares the **accepted pre-release state** with the state that will exist post-release.

| Prior Baseline | Release Delta | What Must Be Proven |
|---|---|---|
| API checks tenant ID at backend | Gateway forwards tenant claim from header | Is the header authenticated; can the backend be bypassed? |
| Secret read scoped to one resource | Role updated for a new secret | No wildcard privileges created |
| Database schema v1 | Schema v2 and migration job | No data loss, duplication, or corruption |
| Audit event format A | Format B | SIEM and alert parsers process B accurately |
| DR site runs image X | Production runs image Y | Failover/rollback compatibility |
| Feature not public | Feature flag enabled for a customer group | Correct tenant/role, access paths, and data |

**Delta threat modeling** is useful: identify new or changed trust boundaries, data flows, roles, secrets, endpoints, dependencies, and controls; then turn each material threat into a security test or release gate condition.

If a release adds a new API route while the threat model and inventory remain based on the old version, **old evidence is insufficient** to support the claim “all endpoints are controlled”.

## 9. Release Security Gates: Which Gates Must Pass Before GO?

A **release gate** is a condition that must be met before allowing a release to advance a stage. Gates must derive from risks and approved criteria, not merely checkbox counts.

| Gate | Verification Question | Expected Evidence |
|---|---|---|
| **G1 — Scope completeness** | Are release manifest, assets, dependencies, data, and versions complete? | Manifest, SBOM, inventory, change diff |
| **G2 — Threat/security impact** | Have affected attack paths and security controls been evaluated? | Delta threat model, control mapping |
| **G3 — Trusted build** | Was the artifact built from approved source and pipeline without tampering? | Build provenance, artifact digest, signing/attestations if applicable |
| **G4 — Security testing** | Do risk-appropriate positive/negative, vulnerability, and regression tests pass? | Test report with run ID, scope, version |
| **G5 — Compatibility** | Do services/clients and the mixed-version window operate safely? | Contract tests, integration, consumer/provider checks |
| **G6 — Data/change integrity** | Are migration, keys, secrets, and data integrity protected? | Rehearsal, reconciliation, KMS/restore tests |
| **G7 — Operability** | Are monitoring, alerts, incident/rollback runbooks, and on-call staff ready? | Synthetic checks, drill logs, support readiness |
| **G8 — Findings/exceptions** | Do open findings and exceptions have valid decisions? | Risk register, CAP, approval, expiry |
| **G9 — Release authorization** | Has the authorized decision-maker signed off GO/NO-GO for the scope and residual risk? | Approval record, conditions, decision rationale |
| **G10 — Post-release plan** | Are verification plans, guardrails, and stop/rollback triggers defined? | Monitoring plan, acceptance criteria, reviewer |

Gates can be partially automated, but **a critical gate FAIL must not be “offset” by many unrelated passing tests**. For instance, 500 passing unit tests do not resolve an inability to restore the database after migration.

### 9.1. Gates Need Not Be Identical for Every Release

A release fixing only static UI text may not need deep migration rehearsal. A release changing the KMS root-of-trust or production permissions may require independent review and recovery testing before GO.

Control rigor should be proportionate to:
- Affected assets and data.
- Degree of change to trust boundaries, privileges, cryptography, and dependencies.
- Reversibility, fault detection, and recoverability.
- Exposure level, customer count, regions, and external requirements.
- Reliability of tests, inventory, and test environments.

**Do not use a simple score to automatically waive critical testing** when a risk scenario carries major impact.

## 10. Release Evidence Is Valid Only When Bound to the Exact Artifact

A common failure is **testing one version and deploying another**. Assurance must therefore trace the entire chain:

~~~text
Approved requirements / threat model
                ↓
Source revision + dependencies
                ↓
Trusted build / artifact identity
                ↓
Release candidate selected
                ↓
Tests against that candidate
                ↓
Review + GO decision for candidate
                ↓
Deployment of the same identified artifact
                ↓
Runtime version/config verification
                ↓
Post-release tests and monitoring
~~~

### 10.1. What Must Be Verified?

- Are the commit/revision and source provenance authorized for use?
- Is dependency resolution locked/recorded sufficiently to know what the artifact contains?
- Did the build execute on an approved, controlled pathway?
- Does the artifact have a stable identifier (digest/checksum) and remain unchanged after testing?
- If digital signatures or attestations are used, are keys and validation policies valid and active?
- Is the image deployed to the right cluster/region/tenant? Are there sidecars, init containers, or jobs outside the manifest?
- Do runtime feature flags, configs, and secrets match the evaluated baseline?
- Are canary and rollback artifacts identified so a prohibited risky version cannot be restored?

**A valid digital signature does not prove the software is bug-free.** It verifies properties such as origin or signing under policy, while code correctness and security requirements require other evidence.

### 10.2. Software Bill of Materials (SBOM)

An SBOM or component inventory helps identify dependencies and supports vulnerability assessment. However, an SBOM **does not guarantee on its own**:
- That it includes all transitive or runtime dependencies.
- That versions listed in the SBOM are what is actually running.
- That no undisclosed vulnerabilities exist.
- That application-level security controls are sound.

Bind the SBOM to the specific artifact and inspect its provenance, scope, and generation method. For significant findings, use risk triage to evaluate exploitability and contextual impact rather than merely counting CVEs.

## 11. Release Testing: Which Test Layer Supports Which Objective?

An appropriate test suite covers **functionality, security, compatibility, and operations**.

| Layer | Objective | Typical Limitations |
|---|---|---|
| Unit tests | Verify local logic and edge cases | Do not fully simulate IAM/network and dependencies |
| Integration tests | Interactions between modules/services | May use mocks lacking production behavior |
| Contract tests | API/event compatibility between consumers and providers | Do not prove security of all data flows |
| Security regression | Protect requirements that previously had findings | Cover only bugs/scenarios codified as tests |
| SAST/dependency/config scans | Find rule-based flaws and known components | Do not verify full business logic |
| DAST/authorized security testing | Test security behavior on a running system | Test scope and privileges may be limited |
| E2E business tests | Core workflows function after integration | May miss hidden security flaws |
| Migration/data integrity | Data transformation is accurate and consistent | Requires representative data, idempotency, and recovery tests |
| Performance/load tests | Evaluate capacity/latency under simulated load | Real traffic or incident correlations may differ |
| DR/rollback drills | Can recover under tested conditions | Do not cover every disaster type or timing |
| Production-safe checks | Verify exact artifact/config and real business paths | Must not run destructive payloads or corrupt data |

### 11.1. Positive and Negative Security Tests

If a release changes export authorization, test:

- **Positive:** an authorized user exports their own tenant's data properly.
- **Negative:** a tenant A user cannot view, download, or reference tenant B's results.
- **Variants:** support roles, async jobs, download links, expired sessions, alternate paths, caches.
- **Regression:** legitimate functionality and logging continue to work.

If a fix simply blocks all requests, negative tests may PASS while business workflows FAIL. A sound security conclusion must stand alongside **availability and integrity**, not trade them off by breaking the service without an authorized decision.

### 11.2. Testing the Right Candidate and Environment

Staging tests support conclusions about production only with sufficient evidence that artifacts and relevant configs are equivalent. If staging uses a mock IdP, separate keys, lacks support roles, or skips export jobs, document the **limitations** and add production-safe checks.

When the candidate changes, conduct an **impact analysis** to determine which tests must rerun; there is no rule that “every test must always rerun” for every change, but tests covering the delta and mandatory gates must not be skipped.

## 12. Release Readiness Goes Beyond Code Quality

Sometimes the code is sound, yet the system is not ready for release.

### 12.1. People and Operational Processes

- Accountable individuals exist for release, approval, and stop decisions.
- On-call operations and security teams are briefed on scope, changes, risks, and rollout time.
- Operations, error-response, and rollback/forward-fix runbooks are versioned and owned.
- Incident procedures and vendor contacts are ready if a dependency fails.
- Support and business owners understand the new feature, activation conditions, and stop triggers.

### 12.2. Monitoring and Post-Deployment Testing

- Baselines exist for latency, 5xx, throughput, backlog, and critical transactions.
- **Security signals** exist: authn/authz denials, privilege changes, secret access, audit logging coverage, config drift.
- Synthetic checks or end-to-end test events confirm logs reach the designated store.
- Metrics can distinguish the canary version from the older version.
- Observation windows, stop criteria, escalation owners, and sign-off roles are agreed.

### 12.3. Risk and Finding Status

A release does not necessarily require **zero findings**, but it must be known:
- Which findings are **blocking** under policy/risk decisions.
- Which findings have been retested and verified fixed on the exact artifact.
- Which findings are deferred, with rationale, deadline, compensating controls, and approver.
- Which findings lack evidence and cannot be labeled “accepted” to become PASS.
- Whether legal/contractual obligations permit accepting the deviation.

## 13. GO, NO-GO, and Conditional GO

A release decision is an **evidence-based governance decision**, not a signature substituting for assessment.

| Outcome | When Applicable | Required Record |
|---|---|---|
| **GO** | Mandatory gates met; residual risk within accepted tolerance | Exact candidate, scope, approval, monitoring, and rollback |
| **CONDITIONAL / LIMITED GO** | Part of the risk is managed via exposure limits, compensating controls, or approved conditions | Define tenant/region/percentage, expiry, stop conditions |
| **HOLD / PENDING EVIDENCE** | Insufficient evidence for a critical gate | Specify needed sources, owner, deadline, re-evaluation conditions |
| **NO-GO** | Blocker, counter-evidence, or unacceptable risk exists | Record rationale, evidence, CAP, re-evaluation criteria |
| **EMERGENCY GO** | Urgent justification allowed by process, rapid review, and added controls | Authority, limits, logs, post-release review, and deviation handling |

**Conditional GO approval** does not automatically authorize enabling the full feature or deploying to all regions. Conditions must be enforceable/monitorable—for example, enabling only for internal tenants or a 1% canary for an agreed duration. Percentages are illustrative only, not universal thresholds.

### 13.1. Who Makes the Decision?

In high-risk releases, responsibilities are typically separated:

| Role | Responsibility |
|---|---|
| Release manager | Coordinates manifest, schedule, checkpoints, and records decision |
| Service/business owner | Defines business impact and owns risk within delegated authority |
| Security assurance / AppSec | Reviews security gates, evidence, and gaps in reasoning |
| Platform/SRE | Reviews deploy, rollout, observability, rollback, and DR |
| QA/Test owner | Confirms test scope/results and regressions |
| Data owner/DBA | Assesses migration, integrity, privacy, and restore |
| Compliance/GRC | Checks policies, obligations, findings, and exceptions |
| Authorized risk authority | Approves risk above thresholds or policy exceptions |

An engineering team sign-off does not replace a business risk acceptance decision when impact exceeds that team's authority. Record **who decided what, based on which evidence set, and under what conditions**.

## 14. Rollout Strategy and Exposure Control

Release risk can be reduced by **limiting exposure and retaining the ability to stop**.

| Strategy | Benefit | Risks to Inspect |
|---|---|---|
| **Canary** | Exposes limited traffic/instances | Does the canary represent critical roles, tenants, and risk paths? |
| **Blue–green** | Relatively fast app-layer switching and reversion | If both share a migrated DB, rollback may be unsafe |
| **Rolling deployment** | Minimizes downtime | Mixed-version protocols/schemas, caches, sessions, queues |
| **Feature flags** | Decouples deployment from feature activation | Wrong targeting can expose features to wrong tenants/roles |
| **Region/account stages** | Reduces blast radius by region | DR and shared dependencies may still be jointly impacted |
| **Shadow/dry-run** | Compares outputs before cutover | Must not trigger side effects or leak real data |
| **Limited audience** | Evaluates with an approved user cohort | Protect test group data/authority; avoid premature generalization |

### 14.1. Canary Must Measure the Right Risks

If the primary risk is **cross-tenant data exposure**, monitoring only HTTP 500s and latency is insufficient. Appropriate synthetic negative tests, anomaly detection, and audit logs are required. If the risk is transaction loss, measure reconciliation, backlog, and duplicate processing.

### 14.2. Feature Flags Do Not Replace Security Boundaries

A UI-hiding flag may not prevent an endpoint from remaining publicly reachable. A tenant-targeted flag can fail in a shared cache. Security controls must be enforced **at the proper trust boundary**, never assuming feature visibility equals authorization.

### 14.3. Avoiding “Fake Canaries”

Sometimes a canary runs only in a low-traffic region without background jobs or uses unrepresentative synthetic data. Good results from such a canary do not justify a full GO if high-risk paths went untested. State the **canary population** and the inferences permitted from it.

## 15. Rollback, Forward Fix, and Irreversible Risks

A release with a rollback plan does not necessarily have a **safe rollback**. Scenarios to analyze:

- Database schema changed and old code can no longer read it.
- Old key was revoked; rollback needs that key to verify tokens or decrypt backups.
- Messages/events were already emitted to partners and external state cannot be “recalled”.
- New worker processed transactions partially and old worker reprocesses them, causing duplicates.
- Old version's security config is weaker; rollback reintroduces a patched vulnerability.
- Data migration loses information if reversed without backup/reconciliation.

### 15.1. What a Release Recovery Plan Needs

1. **Clear triggers:** metric, security finding, integrity check, or business condition failure.
2. **Authority:** who may halt rollout, roll back, or forward-fix.
3. **Decision timing:** avoid waiting so long that data becomes irreversible.
4. **Stored artifacts and configs:** old/new versions with provenance; never use unverified images.
5. **Data strategy:** backup/restore points, compatibility, idempotency, reconciliation.
6. **Security consequences:** credentials/sessions, IAM, encryption, logs, and controls affected by rollback.
7. **Communication and evidence:** who is notified and what is recorded.
8. **Post-recovery validation:** transactions, data, logs, permissions, and recoverability.

**A successful code rollback does not mean data and security posture returned to baseline.** For irreversible migrations, **forward fix** may be necessary instead of rollback; this option must be planned, tested, and authorized in advance.

## 16. Monitoring Plan and Release Stop Conditions

Release assurance requires **guardrails** grounded in identified failure scenarios, rather than relying solely on an availability dashboard.

| Signal | Associated Risk | Verification Method |
|---|---|---|
| Error rate / latency | Outage or degraded quality | Baseline + threshold within approved window |
| Queue backlog / duplicate events | Async processing / integrity errors | Counts, idempotency checks, reconciliation |
| Authorization denies and canary tests | Misconfigured permissions or bypass | Positive/negative checks, log correlation |
| Privileged changes | IAM/secret/policy drift | Cloud audit trail and alerts |
| Security log ingestion | Blindness after event format change | Synthetic event source-to-SIEM |
| Data reconciliation | Migration corrupts/loses data | Count/hash/semantic business checks |
| Payment/order completion | Business failure despite HTTP 200 | Test transactions, financial reconciliation |
| KMS/key errors | Tokens/secrets/backups unusable | Authorized verify/decrypt checks |
| DR/readiness status | Loss of safe recovery path | Runbook checks, targeted restoration exercise |

**Thresholds and observation windows must be approved for the specific system.** For instance, a 1% rise in 5xx may be critical in a payment service yet normal for a test API. There is no universal threshold for all releases.

### 16.1. Stop Conditions and Actions

~~~text
IF unauthorized cross-tenant data read is observed:
  - Stop exposure rollout immediately under approved incident procedure.
  - Isolate affected feature/path using a safe control.
  - Preserve evidence and assess data impact.
  - Escalate to security incident / risk owner.
  - Do not declare release accepted.

IF queue backlog crosses approved threshold:
  - Pause progression; verify business transaction integrity.
  - Choose rollback or forward fix according to data compatibility.
  - Validate recovery, not just HTTP health.

IF logging source disappears:
  - Treat security telemetry coverage as a gate issue.
  - Determine lost period and operational impact.
  - Restore/verify pipeline; document historical evidence gap.
~~~

This is **illustrative logic**; actual production actions must follow approved runbooks, taking care to avoid unexpected disruptions or data loss.

## 17. Post-Release Verification: Has the Release Truly Passed?

After deployment, distinguish:

- **Deployed:** artifact/config is present in the target environment.
- **Activated:** new feature/flow is enabled for a user group.
- **Technically healthy:** technical criteria metrics are met.
- **Security verified:** in-scope security controls and tests pass per evidence.
- **Business accepted:** key business flows satisfy acceptance criteria.
- **Fully released:** rollout/exposure reached planned scope after mandatory conditions completed.
- **Closed:** records, reviewers, residual risk, and monitoring/follow-up updated per process.

A release may be fully deployed yet **not authorized to enable the entire feature**. If security verification is incomplete for all regions, do not report status as “security assurance complete”.

### 17.1. Post-Deployment Checks

- Reconcile runtime artifact digests across all services/regions.
- Inspect feature flags, IAM roles, KMS policies, network, and release configuration.
- Run business synthetic and security negative tests within safe boundaries.
- Reconcile migration data, queues, and event processing.
- Trace an audit event from source to SIEM and confirm appropriate alerting.
- Inspect canary/rollout guardrails and anomalies in out-of-scope assets.
- Verify standby/DR systems or critical dependencies.
- Record residual risks, new findings, CAPs, and reviewer decisions.

**An end-of-day green dashboard screenshot does not prove all controls worked throughout the rollout window.** When concluding on a time period, use logs/telemetry with clear source, timeframe, and coverage.

## 18. Managing Exceptions and Deferred Findings in Releases

A release may have to proceed alongside unresolved issues. Not every finding forces a NO-GO, but handling must be structured.

| Status | Action on Release |
|---|---|
| Finding verified fixed on exact RC | Review evidence; confirm no regressions |
| Finding open and blocking per criteria | No GO without proper authority decision or valid remediation |
| Finding has compensating control | Test control effectiveness and residual risk; do not assume PASS |
| Finding risk-accepted with time limit | Verify scope, approver, conditions, expiry, and related obligations |
| Finding lacks evidence | Record NOT DEMONSTRATED; evaluate as potential blocker |
| Finding detected during canary | Pause/limit rollout, classify impact, open CAP or incident |
| Closed finding recurs | Reopen or link per process; re-evaluate release |

A **security exception** is a governance decision granting temporary deviation scope. It does not mean the control is satisfied, nor can it waive legal or contractual obligations that the approver lacks authority to alter.

A proper risk acceptance record should specify ID, subject, finding/control, asset/version/tenant scope, rationale, residual risk, compensating controls, approver, expiry, and revocation triggers. If the release adds assets or expands exposure, re-check whether the exception still covers the scope.

## 19. End-to-End Illustration: Checkout Platform Release

All details and figures in the example below are **hypothetical for learning purposes**.

### 19.1. Release Candidate

The payment platform prepares to release **REL-014** into production across two regions. The package includes:

1. Checkout API adds an invoice report export endpoint.
2. IdP rotates token signing keys.
3. Payment worker uses a new event schema.
4. Database migration adds a refund status.
5. Logging pipeline changes the audit event format.
6. Feature flag enables refunds for a tenant cohort.

Each individual change has an owner, code review, and basic tests. However, release-level review must verify **interdependencies**.

### 19.2. Risk Scenario Assessment

| ID | Scenario | Impact | Required Evidence |
|---|---|---|---|
| R1 | Report export endpoint lacks tenant-level authz | Financial data exposure across tenants | Authz negative tests by tenant, role, export/download |
| R2 | New tokens rejected by old worker during rolling deploy | Transactions/refunds stall | Mixed-version tests, JWKS/key rotation plan, queue metrics |
| R3 | Migration maps refund status incorrectly | Reconciliation and integrity errors | Rehearsal on representative data, semantic reconciliation |
| R4 | SIEM cannot parse new event format | Loss of visibility into critical events | Source-to-SIEM synthetic event and alert |
| R5 | Feature flag targets wrong tenants outside pilot | Unplanned exposure increase | Flag targeting tests, tenant inventory, runtime checks |
| R6 | API rolls back while new schema is incompatible | Processing outage or data corruption | Compatibility plan, migration rollback/forward-fix rehearsal |
| R7 | DR site retains old keys/worker/config | Unsafe failover | DR key/worker compatibility test |

These risk scenarios cannot be resolved by summing the number of passing unit tests.

### 19.3. First-Round Test Results

Suppose evidence shows:

- SAST/dependency scans completed with no blocking findings under selected rules.
- Unit tests for all six individual changes passed.
- Authz tests for the new export endpoint ran only for regular users, **skipping support roles and signed download URLs**.
- Mixed-version testing revealed old workers reject new tokens.
- Migration rehearsal found 0.3% of records in a rare refund status were mapped incorrectly.
- SIEM ingested the new event, but the alert rule for privileged refunds was untested.
- The DR site was not tested with the new signing keys.

**Conclusion:** There are at least two direct counter-examples (worker compatibility and migration integrity) plus multiple security evidence gaps. Therefore **NO-GO** for full release under the defined criteria, even though all unit tests passed.

This is not “total QA failure”, but an evidence-backed decision identifying each specific blocker.

### 19.4. Verifiable Remediation Plan

| Action | Hypothetical Owner | Exit Criteria |
|---|---|---|
| A1: test support role and signed export URLs | AppSec/API team | Positive/negative tests covering defined roles and access paths |
| A2: resolve token compatibility | Identity + payment worker | Mixed-version window PASS; safe fallback/key plan |
| A3: fix migration mapping | Data engineering | Rehearsal and reconciliation pass across all critical business groups |
| A4: verify privileged refund alert | SecOps | Emit test event and receive alert with exact identifiers |
| A5: verify DR keys/worker | SRE/DR owner | Recovery-path check against approved criteria |
| A6: update rollout plan | Release manager | Exact tenant targeting, clear stop triggers, and rollback/forward-fix |
| A7: rerun tests on new RC | QA + security assurance | Artifacts match deployed build; evidence remains valid |

Following these actions, the team must lock a **new RC**, perform impact-based retesting, record artifact identities, and request a fresh GO/NO-GO approval.

### 19.5. Why “Fix the Bugs and Deploy” Is Still Not Enough

If the team fixes the worker and migration and reruns unit tests, questions remain:

- Can signed URLs leak across tenant boundaries?
- Do security alerts actually fire after the format change?
- Does the standby region have compatible key material and workers?
- Is the feature flag enabled strictly for approved tenants?
- Is safe rollback possible after partial migration without data loss?

This is the release-level assurance that must be completed before declaring the release satisfactory.

## 20. Second Example: Multi-Tenant API Release and Limited GO Conditions

A SaaS product has 50 endpoints. A release adds a bulk export API; 49/50 endpoints have full authz testing, while the bulk export endpoint lacks negative tests for the support role. Product wants a limited GO to verify telemetry.

Options to consider:

| Option | Conditions to Examine |
|---|---|
| **Full NO-GO** | Appropriate if export handles sensitive data and lacks reliable compensating controls |
| **Deploy with feature disabled** | Must verify the endpoint is unreachable outside scope, flag is not an authorization substitute, and monitoring is active |
| **Canary GO for internal tenants** | Requires risk/exposure approval, minimum tests, test data, guardrails, and stop criteria |
| **Full GO with risk acceptance** | Valid only if approval authority, external obligations, and actual risk allow; never turn the finding into PASS |

**Academic takeaway:** a **limited release decision** is possible without misrepresenting assurance status. Stating “authorized to deploy artifact to production with bulk export disabled for customers; activation requires negative authz tests and review” is completely different from “all features released securely”.

## 21. Auditable Release Assurance Record

A good record connects the layers:

~~~text
Business objective / Security requirements
                 ↓
Release manifest & impacted assets
                 ↓
Change set + dependency/threat analysis
                 ↓
Risk scenarios, controls, residual risks
                 ↓
Security gates + test evidence
                 ↓
Release decision / exception authority
                 ↓
Artifact provenance + rollout record
                 ↓
Post-release verification
                 ↓
Release acceptance / open findings / follow-up
~~~

### 21.1. Comprehensive YAML Example

This example uses **hypothetical values**; PENDING statuses intentionally show missing evidence. It is not a real approval or report:

~~~yaml
release_assurance:
  release_id: REL-EXAMPLE-014
  release_candidate: rc-4
  service: checkout-platform
  target:
    environment: production
    regions: [region-a, region-b]
    exposure: "limited-tenant-canary"
  manifest_ref: "restricted/releases/rel-014/manifest"
  artifact_digests_ref: "restricted/releases/rel-014/digests"
  sbom_ref: "restricted/releases/rel-014/sbom"
  dependency_map_ref: "restricted/architecture/checkout-dependencies"

  requirements:
    - AUTHZ-OBJECT-01
    - DATA-INTEGRITY-02
    - LOG-AUDIT-03
    - DR-RECOVERY-04

  risk_review:
    change_refs: [CHG-101, CHG-102, CHG-103]
    scenario_refs: [R1, R2, R3, R4, R5, R6, R7]
    aggregate_risk_assessment_ref: "restricted/risk/rel-014"
    residual_risk_status: PENDING_REVIEW

  pre_release_gates:
    manifest_complete: PASS
    supply_chain_review: PASS
    authz_negative_tests: PENDING
    mixed_version_compatibility: PASS
    migration_integrity: PENDING
    logging_alert_test: PASS
    dr_dependency_check: PENDING
    rollback_plan_review: PASS

  findings:
    open_blocking:
      - AUTHZ-EXAMPLE-007
    exceptions:
      - id: EXAMPLE-EX-02
        status: PENDING_APPROVAL
        expires_at_utc: "2026-12-31T00:00:00Z"

  release_decision:
    status: NO_GO
    reason: "Blocking authorization evidence and DR verification incomplete"
    decision_owner_role: AUTHORIZED_RELEASE_RISK_OWNER
    security_reviewer_role: SECURITY_ASSURANCE
    decision_evidence_ref: "restricted/releases/rel-014/decision"
    reevaluation_conditions:
      - "Authz negative tests pass for targeted export paths"
      - "DR compatibility checked and evidenced"
      - "All blocking findings have authorized dispositions"

  rollout:
    plan_ref: "restricted/releases/rel-014/rollout"
    stop_conditions_ref: "restricted/releases/rel-014/guardrails"
    status: NOT_STARTED

  post_release_verification:
    status: NOT_STARTED
    evidence_refs: []
    final_acceptance: PENDING
~~~

A YAML containing **PASS** or **NO_GO** merely represents data; the reviewer must be authorized to open **raw test reports, source, deployment records, reviewer decisions, and underlying evidence**. Names, dates, and paths are placeholders. Never copy secrets, sensitive hosts, or real customer data into widely shared release records.

## 22. Protecting Evidence and Decision Integrity

Release evidence can contain IAM designs, weak dependencies, vulnerability lists, test data, or internal network paths. Therefore:

1. Store in a repository with role-based access control and audit trails.
2. Reference from the release record by ID; avoid copying sensitive information unnecessarily.
3. Bind evidence to the RC, commit/build, artifact, environment, timestamp, and collector.
4. Retain raw originals when possible, including FAIL results; do not keep only summaries.
5. Maintain history of approvals, scope changes, exceptions, decisions, and GO/NO-GO rationale.
6. Set retention and deletion permissions per policy/obligations.
7. Verify integrity of artifacts and logs; understand that **a hash does not prove source data was accurate or complete prior to hashing**.
8. Verify appropriate separation of duties between change implementers and risk approvers.

When a CI job is discovered to have been misconfigured and missed part of the source, do not delete the old PASS result and replace it without history. Record an **evidence gap**, flag affected release conclusions for reassessment, and execute the proper check.

## 23. Metrics for Monitoring Release Assurance Quality

| Metric | Meaning | Misinterpretation to Avoid |
|---|---|---|
| **High-risk releases without review** | Count of significant releases lacking risk/security assessment | Must not be hidden inside overall averages |
| **Pre-release blocking defect detection** | Issues caught before impacting production | A temporary rise may reflect better testing |
| **Post-release security regression** | Control degradation after release | Must factor in monitoring scope and severity |
| **Change failure / rollback rate** | Proportion of releases causing failures per org definition | Proactive rollback can be a safe decision |
| **Evidence-backed release acceptance** | Share of releases with post-checks and valid evidence | All fields populated does not equal trustworthy evidence |
| **Unverified candidate changes** | RCs modified after last test/approval without impact review | Risk of testing the wrong version |
| **Open blocking findings by age** | Critical unresolved issues prior to release | Check risk decisions; do not exclude from statistics |
| **Canary escape rate** | Defects detected only after expanding rollout | Check canary representativeness and guardrail effectiveness |
| **Time to detect and recover** | Ability to identify and recover from release incidents | Varies by release type and data |
| **Exception carryover** | Exceptions carried across multiple consecutive releases | Cumulative risk and renewal without progress |
| **Supply-chain evidence completeness** | RCs with verifiable artifact identity and provenance | Does not imply the artifact is vulnerability-free |

**Do not optimize release success rate** solely by delaying necessary patches or redefining incidents. Metrics exist to expose gaps in decision-making and verification, not to polish dashboards.

## 24. Common Pitfalls

| Pitfall | Why It Is Incorrect | Improvement |
|---|---|---|
| All PRs approved so release is safe | Interactions across changes remain untested | Release-level risk review and E2E tests |
| CI green = GO | CI may lack threat, dependency, and data checks | Gates aligned with risk scenarios and evidence |
| Testing old RC then deploying new RC | Evidence does not match artifact | Version binding, impact-based retest |
| Relying solely on vulnerability scanners | Misses authz, integrity, operability | Combine threats, controls, and appropriate tests |
| SBOM exists so supply chain is safe | SBOM may be incomplete/wrong and ignores behavior | Check provenance, scope, policy, vulnerability risk |
| Skipping mixed-version testing | Failures occur during rolling rollout | Staged contract/compatibility tests |
| Monitoring only 5xx after GO | Data leaks can occur while API returns 200 | Security/data guardrails |
| Unrepresentative canary | Misses bugs in critical roles/tenants | Risk-based canaries/fixtures |
| Treating feature flags as authz | Endpoints may remain reachable | Enforce security at backend/trust boundaries |
| Having a rollback script is enough | Data/keys may be irreversible | Rehearsal, reconciliation, and forward-fix plans |
| Low risk score from many passing tests | Confuses coverage with safety probability | Scenario-based residual risk and limitations |
| Simple arithmetic addition of change risks | Misses dependencies and common-mode failures | Aggregate risk/interaction analysis |
| “Release approved” equals “risk accepted” | Wrong authority and scope | Separate conditional risk decisions |
| Carrying over prior release's exception | Scope/time/assets changed | Review expiry and scope per RC |
| Emergency changes without post-review | Missing audit trail, lingering temporary configs | Post-release verification and CAP |
| Closing release when deploy finishes | Security/business controls unconfirmed | Explicit post-release acceptance |
| Ignoring DR/backups | May fail to recover under new data | Targeted restore/DR checks |
| Not updating assurance case | Claims rest on old-version evidence | Change impact, evidence updates, and review |
| Inspecting services in isolation | Shared IdP/KMS/DB can cause common failure | Dependency graph and cross-service testing |

## 25. Practical Exercises

### Exercise A — Distinguishing Change Risk and Release Risk

Three independent changes are approved:

- Service A updates its token validator.
- IdP rotates signing keys.
- Service B alters how it caches public keys.

1. Write a risk scenario for each change.
2. List at least three scenarios that appear **only when all three changes release together**.
3. Design a mixed-version test matrix covering old/new IdP keys, services A/B, and rotation timing.
4. Define guardrails and rollback/forward-fix criteria.
5. Explain why three passing unit test reports are insufficient for GO.

### Exercise B — Release with Data Migration

A release alters the schema of 3 million transaction records. A rehearsal on 100,000 records shows 99.9% accuracy; the 0.1% errors affect a critical refund state.

1. Why does 99.9% not automatically prove sufficient safety?
2. Build integrity criteria for critical business groups.
3. Design reconciliation and tests for idempotency, retry, and mixed-version behavior.
4. State when rollback is no longer safe and a forward fix is required.
5. Write a **NO-GO** decision with evidence and re-evaluation criteria.

### Exercise C — Healthy-Looking Canary Lacking Security Logging

A release rolls out to 10% traffic and meets latency and error-rate targets. However, SIEM receives no logs from new APIs, and privileged-action alerts are untested.

1. Which gates are affected? Can the release be declared security-assured?
2. Propose synthetic events and source-to-SIEM verification.
3. Explain how to record the evidence gap during the rollout window.
4. Write stop/hold conditions and a fix/verification plan.
5. Distinguish current post-release verification from proving log completeness in the past.

### Exercise D — Release Candidate Changed After Approval

Candidate rc-2 passed security review and approval. Before deployment, a developer cherry-picks a hotfix into rc-3, changing an authorization library. The release manager wants to keep the old approval.

1. Which rc-2 evidence might remain valid, and what requires impact review?
2. Which security tests must be re-evaluated if the authz library changes?
3. How do you prove rc-3 is the exact artifact running in production?
4. Who must approve and record the decision based on risk level?
5. Write a brief release record clearly showing **PENDING EVIDENCE** if testing is incomplete.

### Exercise E — Conditional GO with a Deferred Finding

A release has an unresolved bulk-export finding; the feature currently serves only pilot tenants.

1. Identify the data/identity/tenant exposure boundaries to lock down.
2. Design feature-flag, authz-enforcement, and monitoring conditions.
3. Specify approval authority, exception expiry, and risk acceptance scope.
4. Propose how to prove non-pilot tenants cannot access the endpoint.
5. Distinguish “authorized to deploy” from “enabling the feature for all customers”.
6. State conditions requiring revocation of the conditional GO.

**General guidance:** Strong answers specify the **concrete candidate, scope, risk scenario, control, test, evidence, residual risk, decision-maker, and re-evaluation conditions**. Do not substitute passing test counts for reasoning.

## 26. Pre-Decision Release Checklist

- [ ] Release objectives and scope defined: services, tenants, accounts, regions, data, feature flags.
- [ ] Release manifest matches the release candidate and all related changes.
- [ ] Artifact provenance/digest and dependency inventory verified at the appropriate level.
- [ ] Risk assessment covers **interaction, cumulative, and common-mode risks**.
- [ ] Security requirements, threat model, and control mapping updated for the release.
- [ ] Critical security gates have concrete PASS/FAIL criteria.
- [ ] Tests cover authn/authz, data integrity, crypto, logging, supply chain, and dependencies per release type.
- [ ] Mixed-version window and contract compatibility reviewed.
- [ ] Migration rehearsal, backup/restore, rollback, or forward fix tested as needed.
- [ ] All blockers/findings/exceptions have statuses and properly authorized decisions.
- [ ] Canary/exposure plan has a representative cohort, guardrails, and stop conditions.
- [ ] On-call staff, incident plan, support, communications, and runbooks ready.
- [ ] GO/NO-GO signed for the **exact candidate and exact scope**.
- [ ] Deployment record and runtime artifact/config verification will be collected.
- [ ] Post-release checks planned for security, data, business, and availability.
- [ ] Assurance documentation, risk register, and evidence index updated post-decision.

A checklist does not replace risk assessment against applicable obligations, but it validates input quality before a release affects production.

## 27. Key Takeaways

**Release risk is the risk of the entire version entering the target environment**, encompassing the combination of changes, dependencies, artifacts, rollout mechanics, data, and affected security controls. It cannot be adequately evaluated from the sum of approved PRs, passing test counts, or pipeline stability alone.

In **SECURITY_SECURITY_ASSURANCE**, a traceable release assurance chain is:

**Security objectives / risks → release candidate and manifest → interaction/threat/dependency analysis → release risk scenarios → security gates and evidence → authorized GO/NO-GO → bounded deployment and guardrails → post-release verification → residual risk, findings, and continuous improvement.**

A credible release assurance conclusion must answer **which version was evaluated, what changed, where it runs, what the key risks are, which evidence supports each control, what remains unproven, who made the decision, and what conditions trigger a stop or re-evaluation**.
