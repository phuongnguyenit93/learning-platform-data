# Security change review: evidence-based security change review from design to production

**Security change review** is a structured assessment activity aimed at determining whether a planned or already occurred change to a system, software, infrastructure, data, identity, configuration, process, or vendor **alters security objectives, the threat model, risk level, control scope, and applicable obligations**. This activity helps decide under what conditions a change can be deployed, what additional controls or evidence are required, and how to confirm that security conditions remain maintained after deployment.

In the **Change assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, Security change review is an essential link in an **evidence-based** security assurance program: from risk analysis, requirements, and security controls to testing, audit, remediation, and continuous monitoring across development and operations. A change should not be considered safe merely because it was merged, has an approved ticket, or shows no immediate alerts after deployment. There must be a traceability chain: **security objectives → change scope → new risks/conditions → control assertions → testing/evidence → decision → deployment → actual state verification → drift monitoring**.

One overarching principle: **review by risk, not by diff size**. Changing a single line of an IAM policy can open organization-wide root access; an update of thousands of documentation lines that does not affect security boundaries can be reviewed more simply. However, a "small change" or an "automated change" does not mean low risk by default.

## 1. Learning objectives

After this lesson, learners can:

1. Explain Security change review and distinguish it from change approval, code review, architecture security review, threat modeling, security testing, release management, and post-change verification.
2. Identify the types of changes that must be reviewed: application/API, IAM, network/cloud, container, CI/CD, data, encryption keys, logging/detection, backup/DR, third-party, and emergency operations.
3. Determine the **change boundary**: before/after systems, environments, data flows, privileges, trust boundaries, assets, and business dependencies.
4. Design **risk-based triage** according to impact, exposure, privilege, data classification, criticality, reversibility, exploitability, and observability/recoverability.
5. Write **security acceptance criteria** and test plans with clear positive/negative tests, owners, evidence, timing, and scope.
6. Assess the gap between **control design**, **deployed configuration**, **effective state**, and **operating effectiveness** after a change.
7. Organize review roles and responsibilities, segregation of duties, approvals, and time-bound exceptions commensurate with risk.
8. Apply review to CI/CD, IaC, and GitOps without turning a scanner PASS into sufficient evidence for all security objectives.
9. Plan rollouts, canary, monitoring, rollback/fail-forward, data reconciliation, and before/after safety evidence.
10. Handle emergency changes, production hotfixes, vendor-driven changes, and out-of-pipeline changes with an audit trail.
11. Build templates for a **change assurance record**, decision log, evidence manifest, and closure conditions based on production verification.
12. Measure review quality using KPIs with proper denominators, data quality, change-linked incidents, and control drift without rewarding approval counts.

## 2. What Security change review is and what it is not

### 2.1. Position of the review activity

A change can pass through several different mechanisms:

| Activity | Primary question | Should not be inferred |
|---|---|---|
| **Change management** | Who proposes, approves, schedules, deploys, and recovers the change? | An approved change means all security objectives are met |
| **Code review** | Is the code correct, maintainable, and compliant with engineering standards? | Code review automatically catches all permission, data, cloud, and runtime changes |
| **Security change review** | How does the change affect risk/security controls, and what proves safety conditions are met? | A checked form has verified control effectiveness |
| **Threat modeling** | What abuse scenarios, attacker goals, and trust boundaries appear or change? | Design diagrams prove runtime executes correctly |
| **Architecture security review** | Are the architecture, boundaries, dependencies, and control design sound? | All execution paths have been tested after deployment |
| **Security testing** | Which assertions PASS/FAIL in the tested scenarios and scope? | One passing test represents every out-of-scope variant |
| **Deployment/operations validation** | Does the post-change production state match the expected state and business/security gates? | A green pipeline means no manual changes occurred afterward |
| **Audit/security assurance** | Is there sufficiently relevant, reliable, in-period, and in-scope evidence to conclude? | An independent report or certificate replaces verification of current services |

Security change review **connects** the activities above. You should not add a manual approval gate for every commit if reliable automated guardrails and post-deployment verification methods already exist. At the same time, review must not be skipped when a change introduces a new trust boundary or obligation.

### 2.2. Which changes count?

Not limited to source code:

- Changing application logic, API authentication, authorization, business workflows, rate limiting, or transaction semantics.
- Adding roles, service accounts, privileged access, API tokens, break-glass paths, or changing federation/SSO.
- Changing IAM/KMS policies, cloud organization controls, network ingress/egress, DNS, TLS, certificates, and secrets.
- Changing container images, base runtimes, dependencies, build systems, artifact provenance, or CI/CD permissions.
- Moving or copying data, adding a data class, region, backup location, retention, or subprocessor.
- Disabling/modifying logging sources, detection rules, SIEM routes, alert thresholds, suppression, and investigation access.
- Changing HA/DR architecture, RTO/RPO assumptions, failover, restore keys, networking, or state migration.
- Changing vendors, contracts, API integrations, access scopes, or shared responsibilities.
- Changing internal policies, incident runbooks, compliance conditions, or how exceptions are approved.
- Emergency console changes, out-of-IaC drift, or vendor-managed platform changes.

**A change with no commit in a repository can still alter the security posture.** Conversely, not every commit requires the same level of review.

### 2.3. What is being evaluated?

There are three distinct layers of conclusions:

1. **Design/plan acceptable:** Does the proposal have sufficient control design, threat analysis, and planning to be allowed for testing/deployment within scope?
2. **Implementation verified:** Was the artifact/configuration/approach deployed with the right version, environment, principal, traffic, and dependencies?
3. **Operational effectiveness validated:** Has the control operated properly at runtime/over the period according to required criteria, while monitoring and rollback remain ready?

It is necessary to separate **APPROVED_FOR_DEPLOY** and **VERIFIED_AFTER_DEPLOY** statuses. Pre-deployment approval is not evidence that the system is safe after deployment.

### 2.4. Defining security change success

A change is considered successful from an assurance perspective when:

- Actual scope, assets, and data flows match the plan or the differences have been reviewed.
- Mandatory control assertions have passing evidence across the approved scope.
- Critical deviations are blocked/mitigated and handled through appropriate decisions.
- There are no signs of runtime drift, missing telemetry, or uncategorized severe regressions.
- The service owner confirms functional acceptance, and the security reviewer verifies security requirements.
- There is a monitoring plan and re-evaluation conditions when traffic, data, or users increase.
- Unresolved findings have clear owners, deadlines, residual risk, and conditions.

**The absence of an incident immediately after deploy does not prove these conditions have been met.**

## 3. End-to-end Security change review workflow

### 3.1. Reference lifecycle

~~~mermaid
flowchart TD
    I["Change intake + inventory diff"] --> S["Scope and risk triage"]
    S --> C{"Security impact?"}
    C -- "Low, covered by guardrails" --> AUTO["Automated baseline review"]
    C -- "New boundaries / risks" --> DEEP["Security design/threat review"]
    AUTO --> A["Control assertions + evidence plan"]
    DEEP --> A
    A --> G{"Pre-deploy gates PASS?"}
    G -- "No" --> FIX["Fix / add evidence / risk decision"]
    FIX --> A
    G -- "Yes" --> DEC["Release approval per authority"]
    DEC --> DEP["Controlled deploy + canary"]
    DEP --> POST["Runtime validation + observability"]
    POST --> OK{"Acceptance criteria met?"}
    OK -- "No" --> RB["Containment / rollback / fail-forward"]
    RB --> FIX
    OK -- "Yes" --> DONE["Verified change closure"]
    DONE --> MON["Monitoring + drift + review trigger"]
    MON --> S
~~~

In this workflow, **security review** is not a sign-off at the end. It shapes acceptance criteria before deployment, then uses post-change evidence to verify and update the conclusion.

### 3.2. Steps and handoff points

| Step | Inputs | Verifiable outputs |
|---|---|---|
| **1. Intake** | Request, code/config diff, service, business owner | Change ID, preliminary scope, timing, and change type |
| **2. Impact assessment** | Asset/data/identity/network inventory, trust boundary | New/changed risks, obligations, and affected controls |
| **3. Triage** | Criticality, exposure, threat, reversibility, prior findings | Risk tier, review depth, reviewer roles |
| **4. Security review** | Architecture/data-flow/threat delta | Findings, fix requirements, guardrails, acceptance criteria |
| **5. Pre-deploy verification** | Build, scans, policies, tests, approved exceptions | Evidence bound to commit/artifact/environment, gate result |
| **6. Authorization** | Control results and residual risk | APPROVED / CONDITIONALLY_APPROVED / DEFERRED / REJECTED per policy |
| **7. Controlled rollout** | Signed artifact, change window, canary/rollback | Deployment metadata, runtime IDs, change events |
| **8. Post-deploy verification** | Effective state, synthetic events, negative tests | PASS/FAIL/INCONCLUSIVE per assertion, timestamp, and scope |
| **9. Closure and monitoring** | Test results, incidents, service metrics, exceptions | VERIFIED_CLOSED, remediation, risk acceptance, or reopen |

### 3.3. Timestamps to preserve

- **Requested_at:** change is proposed.
- **Assessed_at:** impact/threat review is completed.
- **Approval_at:** release decision within scope.
- **Build_at:** artifact is produced by a defined pipeline/commit.
- **Deploy_start/finish_at:** when actual rollout starts/finishes.
- **Runtime_verified_at:** when effective configuration and tests pass.
- **Monitoring_window_end:** end of the defined observation/canary window.
- **Closure_at:** when the review is closed under proper authority.
- **Exception_expires_at:** when an exception expires, if any.

The **deployment completion** time differs from the time **security controls are proven satisfied**. Record UTC/clock synchronization methods to avoid erroneous timeline analysis.

## 4. Change intake and determining actual scope

### 4.1. Minimum information needed before review

1. **Change ID and description:** what is changing, why, and what is the expected business outcome?
2. **Service/system owner:** who is accountable and who has decision authority?
3. **Before/after state:** code/config/policy, architecture, or schema before/after.
4. **Environment and deployment scope:** dev/test/prod, account, cluster, region, tenant, rollout percentage.
5. **Affected assets/identities:** workloads, users, service accounts, privileged roles, third-party access.
6. **Data flow and classification:** data types, storage locations, APIs, cross-boundary transfers, and retention.
7. **Security requirements:** control objectives, baselines, contracts, or applicable obligations.
8. **Dependencies:** IdP, KMS, DNS, network, logging, secrets, backup/DR, vendor services.
9. **Change window and reversibility:** is rollback genuinely feasible, are there state/data migrations?
10. **Known findings/exceptions:** does the change touch prior risks or decisions?
11. **Monitoring/evidence readiness:** what telemetry will prove the state?
12. **Stakeholders and notifications:** service owner, SOC/IR, data owner, privacy/legal if needed.

Not every change request needs to become a lengthy form. Fields can be auto-populated from Git, CMDB, service catalog, IaC plans, and deployment metadata, then humans clarify missing fields.

### 4.2. Defining change boundary via "before → after"

| Component | Before change | After change | Security question |
|---|---|---|---|
| Network | Internal-only API | API accessible via internet gateway | Is new attack surface added, along with auth/throttling/monitoring? |
| IAM | Read-only service role | Can modify customer tables | Do least privilege, approval, and audit change? |
| Data | Non-identifying metadata | Adds email/shipping address | Data classification, retention, privacy, and leakage paths? |
| Infra | Single region | Multi-region replication | Keys, access, data residency, and failover security? |
| Pipeline | Build with restricted runner | Runner has production deploy rights | Supply-chain trust and separation of duties? |
| Logging | Full admin events | Disables some audit events to cut costs | Are there blind spots and log retention obligations? |
| Vendor | No support access | Vendor adds privileged support session | MFA/PAM, expiry, and evidence review? |
| Recovery | Restore tested successfully in same account | DR moves to another account | Are KMS keys, secrets, DNS, and logs accessible during restore? |

Looking at the **semantic diff** matters more than the number of changed lines. A one-character change from deny to allow can eliminate a critical control.

### 4.3. Handling inherited and indirect changes

A module might not modify IAM directly yet swap out an authentication-handling library. A network policy change might prevent the backup service from reaching KMS. A parser change might keep logs flowing to SIEM while dropping the actor field. Therefore, examine:

- **Direct effects:** configuration or code being modified.
- **Inherited effects:** controls impacted via shared platforms/services.
- **Transitive dependencies:** APIs, runtimes, libraries, CI/CD, identity, storage.
- **Emergent behavior:** combinations of independent changes creating new access paths.
- **Risk of non-change:** failing to deploy a patch can be riskier than a controlled deployment.

### 4.4. Inventory and unknown as a review outcome

If it is impossible to determine which production instances use a given image, credential, or API endpoint, do not default to "no impact" to bypass review. You can:

- Mark **INCOMPLETE_SCOPE** with an owner and a due date for completion.
- Verify from deployment manifests, runtime inventory, cloud APIs, and service ownership.
- Deploy temporary guardrails if high-risk indicators are present.
- Do not approve critical boundary changes while scope remains unknown.
- If risk is low/bounded, approve limited testing per policy rather than treating it as production approved.

## 5. Risk-based classification and review depth

### 5.1. Separating "complexity" from "risk"

A large change can be safe if it does not alter trust boundaries; a small change can be very dangerous. Risk triage should evaluate:

| Assessment dimension | Question |
|---|---|
| **Data sensitivity** | What data types and processing permissions are added/changed? |
| **Privilege** | Does it create admin rights, break-glass paths, broad roles, or new tokens? |
| **Exposure** | Does it open internet access, vendor access, trust boundaries, or new routes? |
| **Business criticality** | Is the service critical to customers/payments/recovery? |
| **Security control delta** | Are MFA, encryption, logging, monitoring, backup, or defenses weakened? |
| **Threat relevance** | Does the change open known attack paths or relate to incidents/findings? |
| **Blast radius** | Only one canary, or the entire organization/tenant/multi-region? |
| **Reversibility** | Does rolling back code restore compatible data, keys, permissions, and state? |
| **Observability** | Are signals and synthetic tests sufficient to detect regressions? |
| **Dependency** | Are IdP/KMS/DNS/vendors critical preconditions? |
| **Compliance/privacy** | Are there new obligations/regions/retention/terms needing review? |
| **Prior assurance** | Have guardrails been verified, or are there open findings/unknowns? |

Factors lacking data must be recorded as **unknown**; do not assign low scores just to expedite go-live.

### 5.2. Reference risk tiers

| Tier | Typical scenarios | Review depth |
|---|---|---|
| **Low / standard** | Refactoring without changing public API/trust boundary, minor dependency update with automated controls | Automated baseline checks, code review, and production smoke/security checks per policy |
| **Moderate** | Changing API input validation, limited permission updates, changing configuration of a single service | Security reviewer checks delta, test cases, and rollback; approval per ownership |
| **High** | New public API, privileged IAM, sensitive data, cross-region, pipeline deploy rights | Deep threat/diff review, privacy/architecture where applicable, independent review, explicit acceptance |
| **Critical / emergency-impact** | Root/admin boundaries, keys/crypto, org-wide policy, removal of security telemetry, untested irreversible migration | Guardrails/hard gates, escalations, strong evidence, change window, two-person review per policy |

Tiers are **illustrative internal classifications**, not a binding catalog for every organization. If a clause/system mandates specific approvals or tests, follow them within scope.

### 5.3. Hard triggers not masked by average scores

The following changes may require in-depth review or block deployment until sufficient evidence is available:

- Changing/disabling MFA or privileged access control in production.
- Increasing public exposure of an API handling sensitive data.
- Changing encryption effectiveness, key ownership/rotation, or backup decryption capability.
- Reducing audit events, retention, integrity, or detection capability on critical systems.
- Moving data across legal entities, regions, tenants, or subprocessors with undetermined applicability.
- Changing CI/CD permissions, signing, artifact provenance, or secret injection.
- Schema/data migrations lacking a way to preserve consistency or restore.
- Removing/modifying platform- or organization-wide guardrails.
- Active security incidents, known critical control failures, or unresolved residual risks in the change path.
- Emergency rollback fails to fully restore state, access, and security conditions.

**Zero alerts from a scanner cannot override a hard gate.**

### 5.4. Risk of changing vs. risk of not changing

When patching an actively exploited vulnerability, delaying deployment also carries risk. Compare:

- **Risk of deploying:** outage, data corruption, regression, auth outage, log loss.
- **Risk of not deploying:** exploit window, privilege compromise, missed deadlines.
- **Interim mitigation:** isolation, privilege reduction, feature disablement, heightened monitoring.
- **Change strategy:** canary, progressive rollout, fail-forward/rollback.
- **Decision authority:** who accepts the risk, and for what duration.

Review must not become a mechanism to **delay critical patches over an unrelated checklist item**; keep genuinely necessary critical gates and use controlled emergency paths when warranted.

## 6. Traceability of security requirements and control assertions

### 6.1. Security requirement ≠ test tool result

Example objective: **all production administrative actions must have access control and an investigative trail**. An IAM change requires multiple assertions:

- Only authorized actors/roles can modify the configuration.
- All privileged interactive access paths meet authentication requirements.
- Service identities have minimal scope and a revocation mechanism.
- Change approval complies with policy.
- Administrative actions are logged with actor, action, resource, time, and outcome.
- Logs are forwarded/retained and protected against unauthorized modification.
- Alerts/responses operate when violations occur.
- Safe rollback/containment exists if the policy is wrong.

An IaC scanner result of **"no high issues"** does not prove all of these assertions.

### 6.2. Requirement → control → evidence matrix

| Requirement | Assertion | Pre-deploy checks | Post-deploy checks |
|---|---|---|---|
| **Least privilege** | New role allows only required actions/resources | Policy diff, permission simulation/tests, owner review | Effective permissions + allow/deny tests |
| **Strong admin auth** | Privileged paths do not bypass MFA per criterion | SSO/local access design and exceptions | Controlled login tests, IdP/platform config |
| **Logging** | Required events reach central store with accurate fields/period | Pipeline/log source config, mapping | Synthetic event source→SIEM, silence alerts |
| **Data protection** | Data stays in right boundary, encryption/retention appropriate | Data-flow, schema, privacy/security design | Runtime encryption/access tests, retention checks |
| **Secure API** | Object/tenant authorization blocks unauthorized access | Threat model, API tests, contract tests | Approved negative authz tests, audit events |
| **Supply chain** | Deployed artifact originates from authorized pipeline | Provenance, dependency results, signing policies | Deployed digest and admission enforcement |
| **Resilience** | Service/backups still meet recovery objectives | BIA impact, migration/failover design | Restore/failover test, consistency/DR evidence |
| **Detection** | Critical abuse scenarios remain observable | Detection rule regression tests | Test event/alert on actual source/rule |
| **Compliance** | Applicable obligations continue to be met | Obligation/control mapping delta | Periodic evidence, exception/retention assessment |

### 6.3. Control ownership and shared responsibility

A single control can span multiple teams. For example, with SaaS:

- The vendor provides tenant audit logs, but the customer must enable export and retain them for the required period.
- The provider manages cloud infrastructure, but the customer configures IAM, keys, and regions.
- The platform team provides RBAC, but the application team must enforce object authorization.
- The central SOC provides detection rules, but the service team must emit events with accurate semantic fields.

Security change review must state **who does which part** and use integration tests to prove the end-to-end chain works. Do not "push" findings onto a vendor simply because a service is leased, nor ignore new contract/SLA obligations.

### 6.4. Acceptance criteria should be defined before deployment

A high-quality acceptance criterion:

> After changing support permissions in service A, any principal in the support role can only read resources within assigned tenants; requests from the support role to resources in other tenants must be denied, with audit logs containing actor/resource/outcome; no equivalent API path or batch job bypasses this mechanism within the defined scope.

This criterion is better than **"fixed API auth"** because it specifies scope, positive/negative cases, logging, and closure conditions.

## 7. Threat-model delta: finding new attack paths introduced by changes

### 7.1. When should the threat model be updated?

Not every commit requires redrawing a full diagram. However, examine the **delta of trust boundaries and threat scenarios** when:

- An API transitions from internal to public.
- A role gains access to data/secrets.
- Tenant isolation, authorization, or the session model changes.
- A new SaaS/subprocessor, webhook, OAuth, or federation integration is added.
- Data flows move regions or add sensitive copies.
- Secrets/key lifecycle and trust roots change.
- CI/CD, artifact registries, or deploy identities change permissions.
- Logging or alert suppression affects detection capability.
- DR accounts, failover traffic, and recovery permissions change.

### 7.2. Describing before/after as a data flow

~~~mermaid
flowchart LR
    CUSTOMER["Customer"] --> EDGE["Edge API / WAF"]
    SUPPORT["Support staff"] --> IDP["IdP / MFA"]
    IDP --> API["Support API"]
    EDGE --> API
    API --> AUTHZ["Tenant/object authorization"]
    AUTHZ --> DB["Customer database"]
    API --> AUDIT["Audit event"]
    AUDIT --> SIEM["Central monitoring"]
    API --> VENDOR["Third-party messaging"]
~~~

Suppose a change adds a webhook to a vendor. The review must identify **what data goes to the vendor**, webhook signature verification, token scope, retry/duplication, privacy/retention, replay risks, observability, and how to disable the integration. Reviewing only compilation and happy-path integration tests can miss several security objectives.

### 7.3. Threat-model delta questions

1. **Assets to protect:** data, keys, identities, service availability, log evidence?
2. **Attacker goals:** privilege takeover, reading another tenant's data, falsifying transactions, cutting logs, or breaking restore?
3. **Entry points:** endpoints, webhooks, admin consoles, support accounts, CI runners, vendor integrations?
4. **Trust boundaries:** crossing from internal to public, tenant A to tenant B, customer to vendor?
5. **Authentication:** who is authenticated, and are there local/service identity bypass paths?
6. **Authorization:** who can perform what action on which resource under what conditions?
7. **Data lifecycle:** collection, processing, copying, encryption, storage, export, deletion, backup?
8. **Failure modes:** dependent service unavailable, partial rollback, replay, stale cache?
9. **Monitoring:** which events prove sensitive activities? Are there detectors and responders?
10. **Recovery:** can a safe state, consistent data, and correct permissions be restored?
11. **Existing findings:** does the change invalidate a previous exception?
12. **Residual uncertainty:** what cannot yet be proven, when, and by whom?

### 7.4. "Could happen" vs. "Has happened"

If review discovers an API could skip an object ownership check, that is a **risk hypothesis/confirmed control weakness** depending on testing. It **does not automatically prove** a data breach occurred. If production logs show actual unauthorized access, trigger incident triage and preserve appropriate evidence.

For conditions lacking evidence, record **UNKNOWN/INCONCLUSIVE** and schedule time-bound verification; do not write "already safe" or "already breached" without sufficient basis.

## 8. Security change review methods

### 8.1. Security-semantic diff review

Do not only look at modified lines. Examine:

- IAM policy diff: did resources/actions/conditions/trust principals expand or shrink?
- IaC plan: new resources, security groups/network routes, log sinks, encryption/retention.
- Kubernetes manifests: service accounts, RBAC, securityContext, admission, network policies, secrets.
- Application diff: authentication, authorization, serialization, file upload, input/output, logging.
- Database migrations: schema, data classification, encryption, rollback semantics, and business invariants.
- CI/CD diff: runner permissions, approval bypass, artifact signing, secret exposure, deployment credentials.
- Vendor/contract diff: data processing, subprocessors, support access, recovery promises.
- Detection diff: parser fields, rule logic, thresholds, suppressions, alert routes.
- Backup/DR diff: restore paths, KMS, identity, region, recovery dependencies.

### 8.2. Risk-based review requires multiple types of evidence

| Method | Supports conclusion | Limitations |
|---|---|---|
| Architecture/threat review | Design is sound for considered scenarios | Does not prove runtime is correct |
| Static analysis / SAST | Detects certain source patterns | Does not cover all business/authz logic |
| SCA / dependency scan | Identifies packages/advisories per inventory | Backports, paths, or deployment may differ |
| IaC policy scan | Checks defined baselines pre-deploy | Console drift and data-plane behavior differ |
| Container/image scan | Finds packages/config in image | Does not prove all running pods are updated |
| Authz/abuse-case tests | Verifies positive/negative access decisions | Limited to tested roles, resources, and endpoints |
| Authorized dynamic testing / pentest | Tests attack paths within scope | Time- and privilege-bounded; does not replace continuous operations |
| Runtime effective-config check | Confirms post-change policy/deployed artifact | A snapshot alone does not prove full-period compliance |
| End-to-end synthetic event | Confirms events traverse logging/detection path | One test event does not prove every event class |
| DR/restore test | Verifies recovery under a failure scenario | Tabletop or component test does not prove end-to-end |
| Review record / approval trail | Decisions and accountability are traceable | An APPROVED ticket does not guarantee technical controls PASS |

### 8.3. Positive and negative tests

Example of changing a support staff role:

- **Positive test:** support role can view tickets belonging to assigned tenants.
- **Negative test:** support role cannot read tickets of other tenants.
- **Boundary test:** does the same ticket via list, detail, export, webhook, and batch processing APIs enforce the same policy?
- **Audit test:** do allowed/denied actions emit events with accurate actor/resource/outcome?
- **Regression test:** do admin and other read-only roles avoid accidental privilege loss or escalation?
- **Runtime test:** does production actually use the new policy/artifact, not just staging?

Running only happy-path tests causes reviewers to miss numerous security deviations.

### 8.4. Manual review and automation should complement each other

Automated tools can handle:

- Formatting, linting, and clear policy baselines.
- Defined dependency/image/secret scanning.
- IAM/authorization tests using controlled fixtures/identities.
- IaC/GitOps conformance.
- Synthetic events, schema checks, and drift detection.
- Evidence metadata, links, and release provenance.

Humans typically need to analyze:

- New data and business impacts.
- Threat models/attack paths not yet expressed as rules.
- Tradeoffs among availability, privacy, security, and remediation.
- Contractual scope, legal requirements, and risk acceptance.
- Vendor responsibility boundaries.
- Evidence sufficiency and decisions under uncertainty.

**Automation reduces repetitive work; it does not eliminate accountability.**

## 9. Reviewing Identity & Access Management changes

### 9.1. Why is IAM a sensitive change category?

A permission change does not merely add/remove functionality. It can open the ability to:

- Read sensitive or cross-tenant data.
- Modify security configurations or disable logging/detection.
- Read/modify secrets, key material, or backups.
- Assume roles into other accounts and increase blast radius.
- Bypass approval workflows or separation of duties.
- Create new accounts outside MFA/PAM scope.
- Obtain long-lived, non-revocable, or unaudited tokens.
- Shift trust boundaries between customers, vendors, and services.

Security change review must evaluate **effective permissions and actual access paths**, not just role names. A policy named "ReadOnly" may carry additional permissions through inherited memberships, trust policies, or resource-based policies.

### 9.2. Role/policy change checklist

- **Subject:** human, workload identity, service account, vendor support, emergency principal?
- **Action:** which allow/deny actions or conditions are added, removed, or changed?
- **Resource:** a single resource, entire account, organization, or wildcard?
- **Context:** MFA, source network, device, session duration, approval, tenant?
- **Trust:** who can assume/grant/delegate the role?
- **Lifecycle:** provisioning, review, expiry, revocation, and offboarding?
- **Logging:** are permission grant, usage, and trust change events logged?
- **Break-glass:** can the IdP be recovered on failure without creating a permanent bypass?
- **Existing principals:** how many active accounts will the policy affect?
- **Rollback:** does rollback restore permissions needed for response/DR if the change fails?

### 9.3. Example of a seemingly small but high-risk IAM change

Suppose the prior policy allowed the application to get objects from one specific bucket. After the change, the resource is opened to all buckets. Despite a one-line diff, security review must ask:

1. Why does the business need broader permissions?
2. Can permissions be scoped to the required prefix/bucket instead of a wildcard?
3. Are there explicit denies for sensitive resources and cross-account paths?
4. Are there tests proving out-of-scope access is denied?
5. If keys are compromised, what is the new blast radius?
6. Is there data-access telemetry and alerting?
7. Can it be rolled back immediately without breaking the service?

Illustrative JSON example of **rules to consider**, not a production deployment policy:

~~~json
{
  "before": {
    "Action": ["storage:GetObject"],
    "Resource": ["arn:example:storage:::team-a/*"]
  },
  "after": {
    "Action": ["storage:GetObject"],
    "Resource": ["arn:example:storage:::*"]
  },
  "review": {
    "risk": "Increased data-access blast radius",
    "required": [
      "Business justification",
      "Effective-permission evaluation",
      "Cross-boundary deny tests",
      "Data-owner approval when applicable",
      "Rollback and audit validation"
    ]
  }
}
~~~

Resource strings are hypothetical notation. Do not apply them directly to any provider. Evaluating semantics depends on the actual IAM model, explicit denies, session policies, and resource policies.

### 9.4. Post-deployment IAM testing

A retest suite may include:

- Reconciling principal inventory against effective roles/policies.
- Testing **allowed actions** per business requirements.
- Testing **disallowed actions** on out-of-scope resources.
- Testing corresponding federation/local/break-glass paths.
- Checking event traces for permission grants and usage.
- Ensuring old tokens/sessions do not retain unintended permissions per system semantics.
- Testing rollback/disable paths within safe scope when needed.
- Confirming external/vendor principals do not inherit unintended permissions.

**Inspecting only the pre-deploy IAM diff is insufficient** if runtime effective policies or inherited permissions can differ.

## 10. Reviewing data, privacy, and database migration changes

### 10.1. How do data changes affect security?

Changing schemas or pipelines can alter:

- Data types collected and sensitivity levels.
- Who can view/process data, tenant isolation, and data ownership.
- Storage locations, regions, replication, backups, and data exports.
- Retention, deletion, and handling data-subject requests under applicable obligations.
- Data sent into logs, tracing, analytics, and third-party subprocessors.
- Encryption keys, read/write permissions, and where secrets reside.
- Data integrity constraints and pre/post-migration transactions.

A database migration that "only adds a column" can still expose data if the column holds new sensitive information returned in an API serializer or sent to analytics.

### 10.2. Data-flow delta checklist

| Factor | Verification question | Evidence |
|---|---|---|
| Data classification | What category is the new data, and does it change legal/contractual scope? | Data inventory, approved classification |
| Collection | What data is actually collected, and is minimization applied? | API schema, redacted event samples |
| Access | Which roles have read/write access, and is there cross-tenant access? | Effective grants, negative authorization tests |
| Transfer | Are new endpoints, webhooks, regions, subprocessors, or external exports added? | Data-flow diagram, config, contract review |
| Encryption | Do at-rest/in-transit controls, keys, and boundaries change? | Config, KMS/IAM policy, connectivity tests |
| Retention | How are primary data, caches, backups, exports, and logs retained? | Lifecycle policies, deletion tests |
| Integrity | Are mappings, constraints, and transaction consistency preserved? | Pre/post reconciliation, checksums where appropriate |
| Rollback | Can schema/code revert without losing data? | Compatibility plan, restore rehearsal |
| Observability | Do logs/traces contain new PII/secrets? | Synthetic data test, log field review |
| Compliance | Have applicable obligations been reassessed? | Obligation change record, approvals |

### 10.3. Expand–migrate–contract

A safe approach to schema migration is:

1. **Expand:** add new fields/tables/mechanisms in a backward-compatible manner.
2. **Migrate:** gradually transition data or read/write paths with checkpoints and reconciliation.
3. **Verify:** check consistency, authorization, encryption, and application behavior.
4. **Contract:** remove old schemas/paths only after consumers and the rollback plan are updated.

This pattern **does not apply mechanically** to every change. For data deletion, key rotation, or destructive migrations, there may be no true rollback; backup/restore with clear acceptance and pre-change risk decisions are needed.

### 10.4. Migration acceptance criteria need data checks

Example of migrating order data between two systems:

- Record totals by partition and filter conditions match within approved tolerances.
- Business invariants: total transaction counts, payment statuses, customer references, no duplicate keys.
- Data remains encrypted and access permissions remain accurate after cutover.
- No sensitive data is emitted in logs/errors.
- Audit events contain required actor and trace IDs.
- Failover/rollback paths do not create **split-brain**, record divergence, or over-privileged tokens.
- Retention/deletion periods are updated and tested within scope.
- Legacy consumers cannot query unauthorized data.
- A reconciliation report ties to batch/version/cutoff and samples/exceptions.

**The existence of a backup snapshot is insufficient to prove rollback works:** you must know whether, after restoring, the application is compatible with the schema, keys, message queues, and downstream contracts.

### 10.5. Data protection is a cross-functional decision

When a change involves personal data/regions/subprocessors, privacy/legal/compliance review may be needed within their authority. The security reviewer provides technical control assessments and evidence, **without independently concluding legal obligations** when lacking factual basis or domain authority.

## 11. Reviewing cloud, network, and infrastructure changes

### 11.1. Sensitive areas in cloud/IaC

- New cloud accounts/projects/subscriptions.
- Organization policies, SCPs/guardrails, permissions boundaries, and trust relationships.
- Public IPs, ingress rules, load balancers, private endpoints.
- Network segmentation, service mesh, egress, DNS.
- Object storage ACLs/retention/encryption.
- KMS key policies, secret stores, key rotation.
- Audit log routes, SIEM destinations, monitoring.
- Backup snapshots, replication, DR regions/accounts.
- Autoscaling, infrastructure quotas, and failure domains.
- IaC backends, state secrets, drift, and manual overrides.

### 11.2. Reviewing an ingress change

Transitioning from a private API to a public API can introduce these scenarios:

1. Access from the Internet without VPN.
2. Anonymous/authenticated clients and identity federation.
3. Rate limiting, abuse/throttling, DDoS assumptions.
4. Token validation and edge-to-service identity.
5. TLS termination, mTLS, or trusted proxy headers.
6. Input/output validation, file uploads, or deserialization.
7. Credential leakage via queries/logs/redirects.
8. Data/tenant authorization, caching, and CORS if applicable.
9. Monitoring of 401/403/5xx, unusual volume, and access events.
10. Rollback of network routes and secret exposure if public access is halted.

A configuration scan cannot automatically identify every business-logic abuse scenario; threat-model deltas and authz tests are required.

### 11.3. An infrastructure plan is not production state

Example for the same property:

| Evidence layer | What it can prove | Limitations |
|---|---|---|
| IaC source diff | Intent to change configuration | May omit resources managed outside IaC |
| IaC plan | Planned changes against provider state at run time | Can differ at apply time due to races/drift |
| Policy-as-code result | Rules evaluated against plan/config | Covers only declared rules and paths |
| Apply/deployment log | Provider accepted the change action | Does not always prove effective security state |
| Runtime API export | Actual state after deployment | Snapshot; does not prove controls work across the period |
| Controlled access/log test | Allowed/denied behavior and observed events | Represents only tested scenarios and samples |
| Drift monitoring | Post-review deviations are detected | Depends on asset population and sensor health |

Therefore, a high-impact change needs at least **planned-state checks and effective-state verification**, plus confirmation it was applied to the right resources and accounts.

### 11.4. Reviewing indirect sources

Changing a gateway, proxy, or DNS can:

- Bypass the authentication/authorization layer.
- Sever security telemetry streams and break source attribution.
- Route data into another region.
- Point DR failover to the wrong endpoint.
- Allow WAF bypass through another internal path.
- Cause logs to record the proxy address instead of the client/actor.
- Break mTLS/identity propagation.

Review **end-to-end**, not just the component being modified.

## 12. Reviewing application and API changes

### 12.1. Layers to verify

- **Authentication:** identity validation, session/token lifecycle, MFA/hardening if applicable.
- **Authorization:** object/field/tenant permissions, role inheritance, privilege transitions.
- **Input handling:** validation, serialization/deserialization, file uploads, parsers.
- **Output handling:** field filtering, serialization, errors, and avoiding sensitive data leakage.
- **Secrets:** configs, environments, repos, logs, build outputs, client bundles.
- **Business rules:** transaction integrity, idempotency, replay, fraud/abuse scenarios.
- **External calls:** SSRF-type boundaries, allowlisted destinations, timeouts, and response trust.
- **Dependencies:** updates, licenses/policies, artifact provenance, runtime compatibility.
- **Observability:** security events with sufficient actor/action/resource/outcome without exposing data.
- **Availability:** rate limits, retries, queues/backpressure, fail-safe defaults.
- **Privacy/data:** minimization, retention, and approved sharing paths.

### 12.2. API contract changes

Example of adding a customer record export endpoint:

| Review question | Acceptance evidence |
|---|---|
| Who is authorized to export, and for which tenants/resources? | Authorization matrix and negative tests |
| Can users enumerate or export another tenant's data? | Object-level deny tests, pagination checks |
| Are volume/rate/async job limits enforced? | Abuse controls, backpressure tests |
| Does output contain unexpected new fields or PII? | Schema/classification review and redacted samples |
| What are the token scope and download link TTL? | Effective permissions, signed-link expiry tests |
| Do audit events capture actor, job ID, and resource? | Synthetic export event + SIEM inspection |
| Does a failed/dropped download leave temporary files public? | Failure cleanup test |
| Can export permissions and tokens be revoked? | Revocation/denial test |
| Is there a data retention/deletion policy for exports? | Object lifecycle and deletion test |

### 12.3. Permission logic testing cannot rely solely on SAST

A security reviewer may require an **authorization matrix**:

| Role | Read ticket in tenant | Read ticket in other tenant | Bulk export | Modify policy |
|---|---|---|---|---|
| Customer agent | Allow per assignment | Deny | Deny | Deny |
| Tenant admin | Allow within tenant | Deny | Allow per policy | Deny |
| Platform support | Only with just-in-time approval | Deny outside approved support | Deny by default | Deny |
| Platform security admin | Per approved privileges | Per separate procedure | Per policy | Per approval |

Data is illustrative. Tests must cover **role downgrade, stale sessions, alternate API routes, and batch exports**, not just UI button visibility.

### 12.4. Java applications and policy test examples

For a Java/Spring service, security change review may require:

- Testing that the security filter chain and method-level authorization actually trigger.
- Running integration tests with identities/claims matching production.
- Ensuring new endpoints do not fall outside security matchers.
- Checking multi-tenant repository filters without trusting client-supplied tenant IDs unless verified.
- Checking serialization to prevent returning sensitive fields due to DTO changes.
- Checking audit events and exception handlers to ensure tokens or PII are not logged.
- Checking rollback/resilience when session/token schemas change.

Illustrative *test pseudocode* (not a ready-to-run test for a specific codebase):

~~~java
@Test
void supportAgentCannotReadOtherTenantOrder() {
    TestIdentity agent = identity("support", "tenant-A");
    ApiResponse response = callAs(agent, "GET", "/orders/tenant-B-order");
    assertEquals(403, response.status());
    assertAuditEvent("ORDER_ACCESS_DENIED", agent.id());
}

@Test
void supportAgentCanReadAuthorizedOrder() {
    TestIdentity agent = identity("support", "tenant-A");
    ApiResponse response = callAs(agent, "GET", "/orders/tenant-A-order");
    assertEquals(200, response.status());
    assertOnlyApprovedFields(response.body());
}
~~~

The `TestIdentity`, `ApiResponse`, and helper methods illustrate **assertion intent** only; do not copy them into production as an existing library. The 403/200 tests must also verify resource-level authorization; do not infer the entire API is secure from just two cases.

## 13. Reviewing containers, Kubernetes, and software supply chain

### 13.1. Container/image changes

Check:

- Actual deployed image digest, not just a mutable tag.
- Base image, package vulnerabilities, provenance, and build context.
- Container user/privileges, root filesystem, security context.
- Capabilities, host mounts, privileged mode, host networking.
- Secrets injection, environment variables, and log leakage.
- Network policies, service-to-service identity, egress.
- Admission controls, resource constraints, liveness/readiness.
- Runtime compatibility and fallback image on rollback.
- Registry/trust policies, dependency pinning, and software integrity.

**A passing image scan does not prove the deployment is securely configured.** Conversely, a well-configured runtime workload does not prove the pipeline prevents untrusted artifacts from being deployed.

### 13.2. Kubernetes security review

A service account or RBAC change must examine permissions at the cluster, namespace, aggregated roles, and external cloud identity levels (if integrated). An ingress controller change must examine bypass paths, TLS, auth headers, backend routing, and log fidelity.

For example, a policy requires workloads not to run privileged, not to mount `hostPath` outside exceptions, and to use least-privilege service accounts. Review may include:

1. Comparing manifests and the final Kustomize/Helm render, not only chart values.
2. Confirming policy-as-code/admission enforcement on the target cluster.
3. Checking manifests generated by operators or mutating webhooks.
4. Confirming the effective pod/spec after rollout.
5. Testing the workload's cluster API permissions within approved scope.
6. Checking actual network policies and runtime events.
7. Checking old pods/failed rollouts and cleanup decisions.
8. Recording evidence linking namespace/cluster/revision/digest.

### 13.3. CI/CD changes can significantly escalate privileges

Points to check:

- Who can modify pipelines, protected branches, and policies?
- Do runners use ephemeral identities or static privileged tokens?
- Can pull requests from untrusted sources read secrets or deploy credentials?
- How are artifacts built, checked for integrity/provenance, and promoted?
- Are there bypass paths around deployment approvals and environment protections?
- Who manages signing keys/trust anchors, and can they be rotated/revoked?
- Do build logs contain secrets or PII?
- Do pipeline policy scans run on the **exact artifact/plan** being deployed?
- Do emergency workflows preserve an audit trail and undergo post-change review?

A commit modifying only a workflow file can affect security posture more than many commits changing business code.

### 13.4. Two-layer guardrails

**Pre-deploy:** branch protections, build/test, SCA, image scans, IaC scans, artifact checks, risk-based security approvals.

**Post-deploy:** observed image digest, pod effective config, role/secret access, log/event tests, baseline drift, and rollback readiness.

Two layers prevent scenarios where the pipeline passes yet runtime runs a different artifact, or a subsequent console change disables a security policy.

## 14. Reviewing logging, monitoring, and detection changes

### 14.1. "Reducing noise" can create blind spots

When reducing log volume, disabling rules, or raising thresholds, distinguish:

- **Valid optimization:** reducing duplicates, normalizing fields, sampling per criteria while retaining required detection capability.
- **Security degradation:** dropping critical audit events, stripping actor/resource fields, unbounded suppression, losing sources or alert routes.
- **Uncertainty:** no test proves detectors still catch abuse scenarios.

A dashboard showing fewer alerts **does not prove false positives dropped or detection improved**.

### 14.2. Pre- and post-change detection evidence

| Item | Pre-deploy | Post-deploy |
|---|---|---|
| Event source | Inventory, required event classes | Synthetic event from actual source |
| Parser | Schema/unit tests, field mapping | Actor/action/resource/outcome in index |
| Correlation | Positive/negative scenarios, expected matches | Rule version and matched events |
| Suppression | Scope, reason, owner, expiry | Test that non-suppressed scenarios still alert |
| Routing | Routing logic, severity thresholds | Alert reaches right queue/on-call, ack if required |
| Silence detection | Heartbeat/expected source rules | Fault test/alert when source stops |
| Retention/integrity | Control design, policy, permissions | Effective ACL/retention and trace evidence |
| Incident response | Updated playbook/escalation | Tabletop/controlled test when needed |

### 14.3. End-to-end verification instead of "agent healthy"

If a source has a healthy heartbeat yet the parser drops fields or security events are dropped, the control fails. To verify a logging change:

1. Generate a safe event in an authorized environment/production scope.
2. Tag with a marker and source timestamp.
3. Trace the event through collector, transport, and index.
4. Check actor/action/resource/outcome, tenant/service ID, and event time.
5. Check expected detection rules and alert routing.
6. Check data lag, retries, duplicates, and missing-event warnings.
7. Record test ID, source ID, evidence, and limitations.

**Not finding an event** could be due to a wrong query/index mapping, so verify before concluding the sensor is off. **Finding one event** does not prove all event classes are preserved across the entire period.

### 14.4. Alert thresholds and effectiveness

When modifying detection thresholds, compare using the same set of positive/negative tests; evaluate recall/false negatives, false positives, alert volume, and triage load. If production data lacks complete ground truth, document the limitation instead of claiming "false-positive rate dropped 50%" just because analysts closed fewer cases.

## 15. Reviewing resilience, backup, DR, and rollback changes

### 15.1. Rolling back code does not necessarily roll back the system

Hard-to-reverse changes:

- Database schema dropped columns or transformed data irreversibly.
- Key rotation left old backups undecryptable.
- Message format change broke older consumers.
- Session/token migration locked accounts or skewed privileges.
- Cross-region replication caused duplicates, omissions, or transaction conflicts.
- DNS/certificate changes with caching TTLs and external dependencies.
- Vendor API upgrades altered behavior without a downgrade path.
- Data deletion/retention policies executed, making valid data unrecoverable.

Security change review must distinguish **code rollback**, **config rollback**, **data restore**, **fail-forward**, and **business recovery**. A "revert commit" playbook is inadequate once data has changed.

### 15.2. Resilience question set

- Does the change alter BIA-approved RTO/RPO or service dependencies?
- Do backup snapshots and encryption keys exist in the recovery domain?
- Do KMS key policies, IAM/SSO, DNS, networking, and secrets work during failover?
- Does recovery preserve data integrity, isolation, auth, and logging?
- Does rollback risk losing data written after migration?
- Has restore been tested against both new and old schemas where applicable?
- Are DR runbooks, contacts, and escalations updated?
- Is there monitoring for replication lag, backup freshness, and restore failures?
- Does the change enlarge a shared failure domain or backup-deletion permissions?
- What are the rollout stop conditions and degraded-mode decisions?

### 15.3. Example failure mode in key rotation

Suppose a workload switches to a new key. All production requests keep succeeding so smoke tests PASS, yet the recovery account lacks permission to use the new key to decrypt backups. This is a **silent recovery gap**.

Acceptance criteria must include:

1. Old/current keys are managed per the approved plan and lifecycle.
2. The app can encrypt/decrypt valid data after rotation.
3. The recovery environment is granted scoped permissions without wildcards.
4. Restore tests using representative backups are performed with data checks.
5. RTO/RPO and security gates have scenario-based results.
6. Key audit logs and failure alerts operate.
7. Old-key revocation plans do not break data still needed.
8. On rollback/fail-forward, both app and backups still meet obligations.

A successful API smoke test **does not prove DR readiness**.

### 15.4. Canary and monitoring window

A phased rollout must specify:

- Which tenants, traffic, and data classes the canary sample represents.
- Could high risks emerge hours/days later or during nightly batch jobs?
- Security metrics: auth denials, unusual privileges, key errors, log source health, rate-limit breaches, data export volume.
- Business metrics: transaction integrity, duplicates/loss, latency, error rates.
- Stop/rollback criteria; who holds decision authority?
- Maximum exposure if the canary fails.
- When to ramp traffic and expand to full scope?
- Post-full-rollout retesting and post-monitoring-window review.

A canary is not proof every user/region/tenant has been verified. **Post-rollout population reconciliation** is required.

## 16. Review responsibilities, approvals, and separation of duties

### 16.1. Roles to distinguish

| Role | Responsibility |
|---|---|
| **Change requester** | Describes objective, scope, business impact, and dependencies |
| **Service/business owner** | Confirms criticality, business requirements, outage tolerance |
| **Change implementer** | Designs/deploys/rolls back, preserves change evidence |
| **Control owner** | Ensures control objectives and operation within service/platform |
| **Security reviewer/assessor** | Evaluates deltas, assertions, evidence, gaps, and retests |
| **Architecture/platform owner** | Evaluates trust boundaries, dependencies, cloud/IAM/KMS |
| **SOC/IR/DR owner** | Confirms detection, response, and recovery when impacted |
| **Privacy/legal/compliance** | Reviews data/obligations/contracts within applicable scope |
| **Risk acceptance authority** | Accepts residual risk, exceptions, and limits per policy |
| **Release/change approver** | Makes go/no-go decisions per change governance |

One person may hold multiple roles in a small organization, but for **critical changes**, there should be an independent review mechanism or at least separation between deployment execution and verification per policy.

### 16.2. Approvals should not be replaced by signature counts

A change with ten approvers where no one verified negative authorization tests can provide less assurance than a change with one clearly accountable reviewer, rigorous evidence, and automated guardrails.

A meaningful approval must record:

1. **Approved scope:** service, environment, data, version, change window.
2. **Conditions:** control gates, tests, mitigations, monitoring, rollback.
3. **Decision rationale:** why evidence is sufficient or what residual risks remain.
4. **Authority:** approver matched to risk level, not just the ticket creator.
5. **Validity:** is the approval still valid for the version/diff being deployed?
6. **Exceptions:** time-bound, owner, compensating controls, and review date.
7. **Revocation/review triggers:** unplanned changes, test failures, new threats/incidents.

Approval for **commit A** does not automatically cover **commit B** when B modifies IAM, dependencies, or data flows.

### 16.3. Reference RACI

R = Responsible (executor); A = Accountable (final owner); C = Consulted; I = Informed.

| Activity | Business owner | Engineering | Security assurance | Risk owner | SOC/IR |
|---|---|---|---|---|---|
| Intake and business justification | **A** | **R** | C | I | I |
| Security impact/threat review | C | R | **A/R** | C | C |
| Control implementation/test | I | **A/R** | C | I | C |
| High-risk residual decision | C | C | C | **A/R** | C |
| Deploy/canary/rollback | **A** per change policy | **R** | C | I | C |
| Post-deploy security validation | I | R | **A/R** | I | C |
| Incident escalation | C | R | C | I | **A/R** per IR plan |
| Verified closure and audit record | I | C | **A/R** | C | I |

This table is a **template**, not a mandatory structure. Organizations must define accountable roles suited to risk levels, laws, and governance policies.

### 16.4. Handling conflicts of interest

Someone who edits a critical IAM policy can supply evidence, but should not independently conclude **all security conditions are met** if policy requires independent verification. When staffing is constrained, use:

- Mandatory peer review with appropriate permissions.
- Automated policy gates with an audit trail.
- Reviewers from another team for high-impact changes.
- Controlled read-only verification.
- Post-change retrospectives and periodic independent sampling.

The goal is **reducing bias and preserving accountability**, not creating bureaucracy that dangerously delays vulnerability remediation.

## 17. Pre-deploy assurance gates and evidence contracts

### 17.1. What is an evidence contract?

An **evidence contract** describes the evidence required for a change to pass an assertion:

- Control ID/security objective.
- Scope: asset/service/environment/role/data.
- Test method and test version.
- Evidence source, timestamp, lineage, and trust boundary.
- PASS/FAIL/INCONCLUSIVE/NOT_TESTED criteria.
- Owner and reviewer.
- Validity period and refresh triggers.
- Population/coverage quality.
- Handling of missing evidence, false positives, and exceptions.

It prevents situations where a team says "tested" without knowing what was tested, on which version, or by whom.

### 17.2. Example change gates

| Gate | Security assertion | Pre-deploy evidence | When to hard stop? |
|---|---|---|---|
| **G1 Scope** | All affected critical assets/owners identified | Inventory diff, service/dependency map | Impacted privileged/data boundaries unknown |
| **G2 IAM** | No unapproved excessive privileges | IAM policy diff/effective simulation, negative tests | Privileged access path violates baseline |
| **G3 Data** | Data flow/retention/encryption comply with obligations | Data-flow diff, classification, privacy review if needed | Sensitive data transfer lacks mandatory approval |
| **G4 Supply chain** | Artifact built from authorized source with valid integrity | Build metadata, provenance/signature per policy | Artifact/provenance fails critical policy |
| **G5 Testing** | Critical positive/negative tests pass | Authz, abuse-case, CI/test reports | High-risk control assertion FAILS |
| **G6 Observability** | Security telemetry and response paths ready | Logging/detection tests and owner confirmation | Change breaks required logging without valid mitigation |
| **G7 Recovery** | Rollback/recovery valid for change impact | DR/backup/migration plans, tests | Destructive change lacks needed recovery/approval |
| **G8 Governance** | Review/exceptions have proper authority | Decision record, risk owner sign-off | Impermissible bypass of obligations/hard gates |

"Hard stop" must be defined per **current policy and risk level**, not a static list for all changes. For emergency hotfixes, the approval path may be streamlined while retaining key protections.

### 17.3. Pipeline pseudocode

~~~yaml
security_change_review:
  trigger:
    - pull_request
    - infrastructure_plan
    - material_runtime_change
  context_required:
    - change_id
    - service_owner
    - in_scope_assets
    - environment
    - security_objectives
  checks:
    - id: "SCOPE"
      verify: "inventory-and-trust-boundary-diff"
    - id: "IAM"
      verify: "effective-permission-risk-and-negative-tests"
      conditional: "privilege-or-identity-changed"
    - id: "DATA"
      verify: "classification-and-flow-review"
      conditional: "data-lifecycle-changed"
    - id: "SUPPLY_CHAIN"
      verify: "approved-provenance-and-artifact-controls"
    - id: "LOGGING"
      verify: "event-and-alert-path-test"
      conditional: "telemetry-or-critical-runtime-changed"
    - id: "RESILIENCE"
      verify: "rollback-and-recovery-acceptance"
      conditional: "stateful-or-critical-change"
  results:
    pass: "ALLOW_WITH_RECORDED_SCOPE"
    fail: "BLOCK_OR_ESCALATE_ACCORDING_TO_POLICY"
    inconclusive: "REVIEW_REQUIRED"
  after_deploy:
    - "verify-effective-runtime-state"
    - "execute-required-end-to-end-tests"
    - "check-data-quality-and-monitoring"
    - "record-assurance-verdict-and-closure"
~~~

This is **illustrative YAML pseudocode**, not ready-to-run configuration for GitHub Actions, GitLab, Jenkins, or a specific policy tool. An actual implementation must write rules, protect secrets, and test logic for each change type.

### 17.4. Protecting the integrity of the pipeline itself

If the requester can:

- Disable security scans by editing the workflow.
- Replace an evidence URL with a report from the wrong artifact.
- Run a privileged runner on unreviewed code.
- Edit a policy gate and self-approve the same PR.
- Deploy an artifact different from the tested artifact.

then "CI PASS" is untrustworthy. Controls are needed for **branch protections, least privilege, protected environments, trusted runners, signed/provenance metadata, independent approval, and audit trails** commensurate with risk.

### 17.5. Reconciling exact approved artifact with deployed artifact

A review may PASS for source commit and build A, yet deployment may use a mutable tag pointing to image B. The evidence contract must capture **commit/ref, image digest/package checksum, pipeline run ID, config version, environment/account, and deployment timestamp**, then verify runtime uses that exact version.

## 18. Post-deploy verification and monitoring window

### 18.1. Why verify after deployment?

Pre-deploy tests may run with fixtures, staging permissions, networking, and data that differ from production. After deployment, issues can still emerge:

- Inherited IAM policies differ from staging.
- Pre-existing resources have config drift.
- One cloud account/region was missed during update.
- Old app code still runs on unrolled pods/instances.
- Parsers/collectors mis-map actual events.
- DNS/caches, long-lived sessions, or database migrations create mixed states.
- Backends trigger faulty paths only under sufficient traffic, specific tenants, or batch jobs.
- Backup/DR permissions do not match new keys.
- Rollback plans are no longer viable because the schema changed.

### 18.2. Minimum post-deployment checks

1. Verify deployment IDs/artifact digests/config versions in the right accounts/clusters/regions.
2. Reconcile against the **approved changed population**; do not overlook leftover canary pods.
3. Run controlled positive/negative tests on critical security assertions.
4. Check effective permissions, network paths, key usage, and access boundaries.
5. Check audit log/detection events end-to-end from source to destination and alert routes if in scope.
6. Measure business invariants, transaction/data consistency, and functional regressions.
7. Check backup/DR/security recovery gates when impacted by the change.
8. Monitor error rates, unusual denies, latency, risk events, and source silence.
9. Classify deviations as expected, false alert, confirmed gap, or unknown.
10. Record results, evidence IDs, UTC timestamps, owners, and rollback/fail-forward/keep decisions.
11. After the monitoring window, summarize remaining risk and open actions.
12. Update runtime baselines and threat model/control mappings when the change is accepted.

### 18.3. Four statuses to keep separate

| Status | Meaning |
|---|---|
| **DEPLOYED_UNVERIFIED** | Change deployed, mandatory assertions not yet verified |
| **VERIFYING** | Measuring effective state, tests, observability, and business gates |
| **VERIFIED_WITH_SCOPE** | Assertions within tested scope/period pass, with evidence and limitations |
| **FAILED_OR_INCONCLUSIVE** | Control failure or insufficient data; requires remediation/risk triage |

Do not transition **DEPLOYED_UNVERIFIED** to VERIFIED just because the change ticket moved to "Done" or smoke tests only checked HTTP 200.

### 18.4. Monitoring windows must be intentional

An IAM change can have effective permissions checked immediately, whereas access-review behavior takes time. A data migration may require verifying nightly batch jobs; a rate-limit change requires representative traffic. Monitoring windows should align with:

- Business cycles and batch schedules.
- High-risk data classes/tenant segments.
- Time-to-detect for critical event classes.
- Token/session refresh cycles and credential rotations.
- Data retention/backup checkpoints.
- External dependencies and vendor SLAs.
- Fault injection/DR exercises if eligible and authorized.

When the observation period is insufficient to prove operating effectiveness, report **IMPLEMENTED_PENDING_OPERATIONAL_VALIDATION**; do not declare PASS for the entire period.

### 18.5. Actions when a regression is detected

If a critical control failure appears post-deployment:

- Trigger incident/rollback per risk level, preserving evidence.
- Weigh safe containment and business impact.
- Distinguish code rollback, config rollback, data restore, and fail-forward.
- Do not delete/modify logs to make alerts disappear.
- Verify rollback actually restores permissions, logging, and data consistency.
- Record root cause and add regression tests to prevent recurrence.
- Update the decision and change status without altering prior approval history.

**A successful rollback also requires security verification.** For instance, restoring an old image may reintroduce a patched vulnerability; the risk owner must evaluate risks in both directions.

## 19. Emergency changes, hotfixes, and out-of-pipeline changes

### 19.1. Emergency does not mean skipping security review

An **emergency change** is a change requiring rapid deployment to reduce severe risk or restore operability. Examples:

- Revoking compromised production tokens.
- Isolating a workload involved in an incident.
- Hotfixing an actively exploited vulnerability.
- Blocking newly discovered unintended public ingress.
- Restoring a disabled audit pipeline.
- Failing over to DR when the primary system cannot operate safely.

During an emergency, a full review like a regular feature release could delay containment. Still, there must be a **decision maker, scope, minimum safeguards, deployment evidence, rollback/alternative, and retrospective review**.

### 19.2. Two-stage review approach

**Pre-change stage (streamlined, focused on immediate risk):**

1. Confirm threat/incident/availability trigger and commander per playbook.
2. Identify assets, data, permissions, blast radius, and critical constraints.
3. Choose the safest deployable containment/hotfix within available time.
4. Perform minimum checks on secrets, privilege, data integrity, rollback ability, and logging.
5. Record decision/approver per emergency policy (possibly via a defined out-of-band mechanism).
6. Capture/save appropriate current-state evidence before acting, preserving chain of custody during incidents.

**Post-change stage (mandatory retrospective review):**

1. Verify controls pass and the service is stable across actual scope.
2. Record exact change: who modified what, when, via which channel, and which version.
3. Reconcile manual configs against source of truth/IaC.
4. Assess impacts on other security controls.
5. Update incident/change records and exceptions if any.
6. Create corrective/preventive actions to avoid repeated emergencies.
7. Conduct independent review and retesting within policy deadlines.
8. Synchronize baselines, dashboards, and asset inventory.

### 19.3. Break-glass changes

Break-glass accounts may be needed when the central IdP is unavailable, but they must:

- Have an owner, justification, and minimum privileges needed for recovery.
- Define activation conditions, monitoring mechanisms, and active duration.
- Protect credentials and record access sessions per system capability.
- Be revoked/returned to baseline after the incident.
- Have effective permissions and temporary accounts checked after recovery.
- Ensure events are not lost or have an independent logging source if the primary log system fails.
- Reconcile all changes made during the emergency.

Do not let break-glass become **a permanent admin path outside MFA/PAM** unknown to the review program.

### 19.4. Manual console changes and GitOps drift

Suppose during an emergency an engineer edits a network policy directly via console:

- Save the diff/effective config immediately after the action.
- Link the change to the incident/change ID.
- Ensure the IaC/GitOps reconciler does not inadvertently revert the mitigation.
- Once stable, merge the change into the source of truth via the review workflow.
- Re-run IaC plans and runtime drift checks.
- Verify control boundaries, routes, permissions, and logging.
- Remove temporary exceptions no longer needed.

Having GitOps **does not prove every change went through Git**; reviewers must check runtime drift and out-of-band events.

### 19.5. Avoiding two extremes

- **Too rigid:** requiring every regular form to be completed while systems are actively exploited, delaying containment.
- **Too lax:** labeling changes emergency to bypass approvals and skip retrospective review, leading to unverified privileged changes.

A sound model uses an emergency playbook with minimum guardrails, authorized review, and **time-boxed retrospective review**.

## 20. Third-party, cloud provider, and external changes

### 20.1. Vendor changes we don't merge still require assurance

Vendor-driven changes:

- SaaS changes SSO/authorization behavior or API permissions.
- Cloud provider changes default service behavior.
- Vendor adds a subprocessor or changes regions.
- Service changes retention, audit export format, or event schemas.
- API versions are deprecated, or certificates/root CAs change.
- Vendor support receives new permissions or changes IAM federation.
- Backup/DR provider changes keys/storage/failover paths.
- A security advisory forces an upgrade or workaround.

Having no internal pull request does not mean **there is no change needing review**.

### 20.2. Vendor delta assessment process

1. Collect official notices, versions/effective dates, and affected services.
2. Reconcile inventory of integrations, data classes, regions, and permission scopes.
3. Review contracts and shared responsibility; involve legal/privacy when applicable.
4. Identify control assertions that may be affected.
5. Request evidence matching the service/period/scope or run tests in the customer tenant.
6. Triage critical gaps, delay/opt-out options, and exit plans.
7. Prepare releases, token scopes, migrations, and rollback/compatibility.
8. Verify actual tenant behavior once the vendor change takes effect.
9. Record exceptions, findings, owners, and re-review triggers if evidence remains missing.
10. Monitor subsequent changes and inspect new audit reports when needed.

### 20.3. Independent reports do not cover every change

A SOC 2 report or ISO/IEC 27001 certificate can support assessment within its stated scope, but it does not prove a new add-on/API/region is secure or was tested after a recent change. Check:

- Are the services and legal entity in scope?
- What period does the report cover?
- What exceptions, subservice organizations, and complementary controls exist?
- What evidence is needed for changes after the reporting period?
- What falls under customer configuration responsibility?

If sufficient evidence is lacking, record **INCONCLUSIVE** and decide usage scope; do not equate a major vendor with an automatic PASS.

### 20.4. Data processor/subprocessor changes

A vendor adding an analytics partner can introduce a new data flow. Security change review must update:

- List of shared data elements.
- Endpoints, egress allowlists, authentication, and encryption.
- Locations/retention and vendor staff access conditions.
- Contracts and notification/approval obligations within scope.
- Security events and investigative capability if data is misrouted.
- Incident response contacts, data export/deletion, and offboarding.
- Ability to suspend the integration if controls fail.

Change review outcomes must separate **technical assurance**, **contract/privacy decisions**, and **residual risk acceptance**.

## 21. Findings, risk exceptions, and unapproved changes

### 21.1. What verdicts can a review produce?

| Status | Meaning | Action |
|---|---|---|
| **APPROVED_FOR_DEPLOY** | Plan and pre-deploy gates sufficient for defined scope | May deploy under conditions; still requires post-deploy verification |
| **CONDITIONALLY_APPROVED** | Clear conditions/limits, permitted under governance | Deploy only when conditions are valid and have owners |
| **DEFERRED / BLOCKED** | Missing critical evidence, control fail, or insufficient authority | Fix or supply evidence before deploying |
| **REJECTED** | Risk or design misaligned with objectives/no acceptable risk reduction path | Redesign or cancel change |
| **DEPLOYED_UNVERIFIED** | Change ran but lacks passing runtime evidence | Run post-deploy checks by deadline, limit risk |
| **VERIFIED_WITH_SCOPE** | Control assertions pass within post-deploy scope | Close record with evidence, keep monitoring |
| **FAILED_AFTER_DEPLOY** | Confirmed runtime failure | Containment/rollback/IR, remediation, retest |
| **INCONCLUSIVE_AFTER_DEPLOY** | Insufficient evidence/missing collector | Investigate, monitor, and make appropriate risk decision |

Each status must have a **timestamp, decision maker, scope, evidence, and next action**. Do not use vague "approved" for both design review and production verification results.

### 21.2. Findings from change review

For example, reviewing an IAM policy uncovers a resource wildcard lacking business justification and insufficient negative tests. The finding needs:

- **Criterion:** effective least-privilege baseline/requirement.
- **Condition:** policy diff has out-of-scope actions/resources, and which effective permissions were verified.
- **Evidence:** policy exports, tests, owner confirmation, and limitations.
- **Risk:** potential unauthorized access with privilege blast radius.
- **Severity/confidence:** two separate axes.
- **Owner:** platform/IAM change implementer.
- **Recommendation:** narrow resources/conditions, deny tests, and drift checks.
- **Go/no-go impact:** does it trigger a critical gate?
- **Retest:** assertions and population, reviewer, result.

If it has not been verified that the policy was actually deployed, do not write that production currently has wildcard permissions; write **planned change introduces excessive permissions if deployed**.

### 21.3. Risk acceptance must be time-bound and scoped

An exception may include:

- Change ID, security requirement/control, and finding link.
- Asset/data/environment scope.
- Impact and reason compliance cannot yet be achieved.
- Verified compensating controls, limitations, and monitoring.
- Authorized approver, effective date, and expiry.
- Activities allowed/prohibited during the exception period.
- Remediation milestones, deadlines, and retest.
- Conditions triggering immediate reassessment: incident, new threat, data scope change, mitigation failure.
- Whether external obligations allow exceptions.

**Risk acceptance does not turn a FAIL control into PASS**. For requirements that forbid exceptions, an internal decision cannot override applicable obligations.

### 21.4. Changes outside approved scope

If a release is approved for one API endpoint yet the deployment includes an organization-wide IAM policy change, the prior approval **does not cover** that extra change. You must:

1. Identify discrepancies from expected plans and runtime diffs.
2. Assess risks and new critical boundaries.
3. Trigger hold/rollback or escalation per conditions.
4. Add supplemental review and evidence without overwriting old approvals.
5. Retain history of why scope changed and when it was detected.
6. Check why the pipeline/approval gate missed the scope expansion.

## 22. Change assurance record and evidence manifest

### 22.1. Separating data entities

A change assurance program should maintain:

- **Change request:** who requested, what, why, expected scope.
- **Affected asset/control graph:** resources, data flows, dependencies, and responsibilities.
- **Risk assessment:** threats, impacts, uncertainties, critical gates, owners.
- **Security review:** assertions, criteria, observations, and required fixes.
- **Evidence:** source, method, timestamp, tests, artifact versions, quality.
- **Decision:** approve/defer/reject, conditions, authority, and expiry.
- **Deployment event:** actual artifacts/configs/accounts/regions, timestamps.
- **Post-change validation:** test results, gaps, scoped verdict.
- **Findings/remediation:** owner, deadline, retest, residual risk.
- **Monitoring/closure:** drift checks, review dates, final record.

Do not collapse these entities into a single **"security reviewed = true"** checkbox when individual determinations must be traced.

### 22.2. Consolidated YAML example

~~~yaml
change_id: "CHG-SEC-2026-043"
name: "Restrict customer-support API permissions"
requested_at: "2026-11-28T02:00:00Z"
requested_by_role: "support-api-team"
service:
  name: "customer-support-api"
  business_owner_role: "customer-experience-owner"
  environment: "production"
  criticality: "HIGH"
scope:
  included:
    - "support-api-v2"
    - "tenant-object-authorization"
    - "audit-event-routing"
  excluded:
    - "other-service-apis"
  data_classes:
    - "customer-contact"
    - "support-tickets"
  regions: ["region-example-a"]
before_after:
  before: "Support role inherits broad object read permission"
  after: "Resource-level tenant-scoped authorization"
  artifact_ref: "repo/ref/example-commit"
risk_triage:
  tier: "HIGH"
  changed_boundaries:
    - "tenant-to-tenant data access"
  threat_scenarios:
    - "cross-tenant object read"
    - "unauthorized bulk export"
  unresolved_questions: []
  review_owner_role: "security-architecture"
control_assertions:
  - id: "CHG-AUTHZ-01"
    criterion_ref: "ACCESS-POL-v3"
    expected: "Support role is denied access outside authorized tenant"
    predeploy_test: "integration-test-authz-matrix"
    postdeploy_test: "approved-controlled-negative-test"
  - id: "CHG-LOG-02"
    criterion_ref: "LOG-POL-v5"
    expected: "Sensitive support access events are centrally observable"
    predeploy_test: "event-schema-contract-test"
    postdeploy_test: "synthetic-event-to-siem-test"
review:
  reviewer_role: "security-assurance"
  predeploy_verdict: "APPROVED_FOR_DEPLOY"
  evidence_refs:
    - "CHG-EV-2026-201"
    - "CHG-EV-2026-202"
  decision_at: "2026-11-28T04:00:00Z"
  approval_conditions:
    - "Deploy only approved image and IAM configuration"
    - "Postdeploy verify all required authorization scenarios"
deployment:
  change_window: "approved-window-reference"
  artifact_digest: "EXAMPLE_DIGEST_NOT_REAL"
  started_at: "2026-11-28T06:00:00Z"
  finished_at: "2026-11-28T06:20:00Z"
  canary: "10-percent-test-traffic-before-full-rollout"
post_deploy:
  verification_started_at: "2026-11-28T06:25:00Z"
  control_results:
    - assertion_id: "CHG-AUTHZ-01"
      verdict: "PASS_WITH_SCOPE"
      evidence_ref: "CHG-EV-2026-203"
    - assertion_id: "CHG-LOG-02"
      verdict: "PASS_WITH_SCOPE"
      evidence_ref: "CHG-EV-2026-204"
  limitations:
    - "Only test identities and endpoints included in approved scope"
  residual_risk: "UNKNOWN_OUTSIDE_SCOPE_NOT_COVERED"
  final_verdict: "VERIFIED_WITH_SCOPE"
  verification_owner_role: "security-assurance"
monitoring:
  drift_check: "tenant-authz-and-log-source-policy"
  review_triggers:
    - "new-export-api"
    - "role-model-change"
    - "subprocessor-change"
status: "VERIFIED_CLOSED"
~~~

All services, IDs, timestamps, and digests are **hypothetical illustrative data**; this YAML is not a schema mandated by any product. In practice, actual artifact IDs, evidence sources, and verifiable approval authorities must be recorded.

### 22.3. Per-assertion evidence record

~~~yaml
evidence_id: "CHG-EV-2026-203"
change_id: "CHG-SEC-2026-043"
assertion_id: "CHG-AUTHZ-01"
type: "controlled-authorization-test"
source:
  system: "production-customer-support-api"
  collection_method: "approved-synthetic-test-identities"
collected_at: "2026-11-28T06:25:00Z"
artifact:
  reference: "restricted-change-evidence/CHG-EV-2026-203"
  integrity_method: "approved-evidence-store-controls"
scope:
  environment: "production"
  api_version: "v2"
  tenant_classes: ["test-tenant-A", "test-tenant-B"]
test:
  test_version: "authz-matrix-v4"
  authorized_case: "PASS"
  unauthorized_cross_tenant_case: "DENIED"
  audit_event_observed: true
result: "PASS_WITH_SCOPE"
limitations:
  - "Does not generalize to every tenant or untested endpoint"
reviewed_by_role: "security-assurance"
~~~

The key point is traceability: **assertion → evidence ID → test method → runtime artifact/environment → result → limitation**, rather than an unattributed file attachment.

### 22.4. Evidence integrity and access control

- Raw evidence is stored in a restricted-access repository with appropriate retention.
- Reviewers have required read access without default production write permissions.
- Sensitive details such as secrets, account IDs, and customer content are redacted in reports.
- Every transformation/redaction retains history and references the original.
- Hashes/signatures where applied must rely on an independent trust anchor, not stored under the same unprotected write permissions.
- Approval and review histories are versioned; post-release modifications do not silently overwrite prior records.
- Evidence collectors/pipelines have health checks and population reconciliation.

A matching checksum **does not prove source logs were complete**; a vendor certificate **does not automatically cover every service**.

### 22.5. State machine for change review

~~~mermaid
flowchart TD
    REQUEST["REQUESTED"] --> TRIAGE["IMPACT_ASSESSED"]
    TRIAGE --> REVIEW["UNDER_SECURITY_REVIEW"]
    REVIEW --> PRE{"Pre-deploy verdict"}
    PRE -- "PASS / conditional" --> AP["APPROVED_FOR_DEPLOY"]
    PRE -- "FAIL / unknown" --> BLOCK["DEFERRED / BLOCKED"]
    BLOCK --> REVIEW
    AP --> DEP["DEPLOYED_UNVERIFIED"]
    DEP --> VAL["POST_DEPLOY_VALIDATION"]
    VAL --> RESULT{"Assertions met?"}
    RESULT -- "Yes" --> CLOSE["VERIFIED_CLOSED"]
    RESULT -- "No" --> FAIL["FAILED / REMEDIATION"]
    FAIL --> VAL
    CLOSE --> DRIFT["DRIFT_MONITORING"]
    DRIFT --> TRIAGE
~~~

**Conditional approval** requires verifying conditions are met before moving to deploy. An emergency change may take a streamlined path while preserving an audit trail and retrospective review.

## 23. Decision logic and pseudocode example

### 23.1. Decision stratification

~~~text
function assessSecurityChange(change, context):
    if not change.hasAuthoritativeScopeOrOwner:
        return NEEDS_SCOPE_VALIDATION

    if context.activeIncident:
        return EMERGENCY_PATH_WITH_MINIMUM_GUARDRAILS

    if change.impactsCriticalPrivilegesOrDataBoundary:
        require(SECURITY_REVIEW_AND_EFFECTIVE_CONTROL_TESTS)

    if change.changesDataProcessingOrContractualObligations:
        require(APPLICABILITY_AND_RESPONSIBILITY_REVIEW)

    if change.changesBuildOrDeploymentTrust:
        require(SUPPLY_CHAIN_AND_PIPELINE_REVIEW)

    if change.changesLoggingOrDetection:
        require(END_TO_END_OBSERVABILITY_TESTS)

    if change.isIrreversibleOrStateful:
        require(DATA_RECOVERY_AND_FAIL_FORWARD_PLAN)

    if requiredControlFails:
        return BLOCK_OR_ESCALATE_ACCORDING_TO_APPROVED_POLICY

    if requiredEvidenceMissing:
        return INCONCLUSIVE_WITH_OWNER_AND_DEADLINE

    return APPROVED_FOR_DEPLOY_WITH_POSTDEPLOY_ACCEPTANCE
~~~

This is **mental-model pseudocode**, not an automated deploy/rollback tool. Organizations must author rules suited to their risk appetite, policies, and decision authorities. Do not let a "low risk" label bypass identified critical conditions.

### 23.2. Test suite for the decision engine

| Case | Primary input | Appropriate verdict/action |
|---|---|---|
| A | Documentation change, no runtime/control changes | Standard automated review |
| B | Exposing API with sensitive data to Internet | Threat/design review, authz/privacy checks, pre/post gates |
| C | Adding wildcard admin permissions | High/critical review, least-privilege gate |
| D | Disabling production audit events | Critical logging control gate, impact testing |
| E | Refactoring parser without changing expected schema | Test field fidelity, end-to-end detection |
| F | Migration without data rollback | Recovery/fail-forward acceptance, business approval |
| G | Hotfix for active exploit with safe containment | Emergency review path + post-change validation |
| H | Vendor changes subprocessor/region | Delta assessment against scope/obligations |
| I | CI/CD PASS yet runtime artifact differs from approved | FAIL/hold, reconcile artifact and provenance |
| J | Missing evidence for critical IAM path | INCONCLUSIVE/BLOCK per policy, do not auto-PASS |
| K | Approved change expands scope post-approval | Re-review delta, preserve old approval version |
| L | KMS policy change breaks restore account decryption | Resilience/security gate fail, rollback/fail-forward |

### 23.3. Assessing "approval laundering" risks

An anti-pattern is using a small-scope approval to legitimize a larger change:

- A "minor version bump" change actually elevates an IAM role.
- "Improve logging performance" actually drops audit events.
- "Temporary emergency exception" has no expiry.
- "Config cleanup" disables an admission rule.
- "Vendor update" grants broader token permissions.
- "Rollback" restores an image with a patched vulnerability.

Review **actual diffs and observed state**, not just ticket titles. If scope changes after approval, update the decision and evidence.

## 24. Case study 1: changing support policy creates cross-tenant data access risk

### 24.1. Context

A customer-support SaaS has a tenant-scoped API. The product team wants support staff to search tickets faster. The change includes:

- Allowing the support role to call a new search endpoint.
- Updating the query builder to reduce latency.
- Allowing support API tokens to access multiple organizations with granular permissions restricted by assignment.
- Data includes emails, ticket contents, and support history.
- Pipeline unit tests and static checks currently PASS.

The change is described as "only adding a search filter," yet it modifies the **object authorization boundary**.

### 24.2. Before/after and threat scenarios

| Component | Before | After | Risk requiring review |
|---|---|---|---|
| Search API | Queries assigned tenant only | Allows searching tickets across multiple workspaces | Tenant crossing, data overexposure |
| Role | Basic support role | Support role with new permissions | Least privilege and privilege creep |
| Query | Repository injects tenant filter | New optimized query builder | Tenant predicate omitted |
| Export | No search result export | Related batch export added | Bulk data exfiltration if authz fails |
| Audit | Logs ticket details | Search/export needs new events | Missing forensic evidence |
| Performance | Narrow query scope | Cross-tenant queries | Rate limiting and query amplification |

A threat-model delta can produce an assertion: "every result belongs to a tenant/resource authorized per assignment; search and export must not rely on client-supplied tenant IDs for authorization."

### 24.3. Security change review

1. Identify the role matrix, service accounts, and identity claims.
2. Review query-builder semantics and server-authenticated tenant context.
3. Build a test matrix with tenant A/B, support role, admin, and suspended user.
4. Test negative cross-tenant search/list/detail/export.
5. Check pagination, async jobs, cached results, and data exposure in errors.
6. Check rate limiting, request logging, and audit event fidelity.
7. Check sensitive data in results and temporary objects.
8. Review rollout strategy, feature flags, and emergency disablement.
9. Approve conditionally on critical tests passing.
10. Post-deploy verify using synthetic tenants, service logs, and monitoring.

### 24.4. Finding during pre-deploy testing

Suppose a negative test discovers a search result from tenant B appearing for a support role assigned only to tenant A. This is a **confirmed authorization failure in the test environment**, not proof of an actual production breach.

The finding should record:

- **Criterion:** mandatory object-level tenant authorization.
- **Condition:** test results show the search query insufficiently filters by tenant.
- **Evidence:** test case ID, synthetic test data, commit, API version.
- **Impact:** risk of unauthorized cross-tenant data access if deployed.
- **Decision:** block production deployment until fixed.
- **Remediation:** enforce predicate at the data-access layer, centralize authorization decisions.
- **Retest:** run the entire matrix + regression on list/detail/export and tenant boundaries.
- **Prevention:** mandatory authorization tests whenever new endpoints use the shared query module.

### 24.5. After fixing

Reviewers approve deployment only when:

- Negative tests are proven to deny across all in-scope paths.
- No bypass exists via batch export or service account access.
- Effective deployment uses the tested artifact.
- Audit events record actor, resource, and decision.
- Canary has monitoring and a kill switch if anomalies appear.

After deployment, run controlled tests with synthetic data; only when passing, mark **VERIFIED_WITH_SCOPE**. Do not conclude "all tenants are always safe" beyond tested environments and paths.

**Lesson:** small change size and CI PASS do not replace a threat-model delta for data trust boundaries.

## 25. Case study 2: schema migration combined with KMS rotation creates a DR gap

### 25.1. Context

A payment service plans simultaneously to:

- Migrate database schema to support new transaction attributes.
- Rotate the data encryption key on schedule.
- Move replication to another recovery account.
- Upgrade the service version supporting the new schema.
- BIA requires specific RTO/RPO and consistent transaction data.

Engineering tested the migration on a small staging database, and all API smoke tests PASS. However, the recovery account has not been tested for decrypting with the new key.

### 25.2. Constraints identified by security change review

| Control | Assertion | Before/after evidence |
|---|---|---|
| **Data integrity** | Transaction invariants hold after migration | Reconciliation, controlled sampling, duplicate/missing checks |
| **Encryption** | New and old data decrypt validly within scope | Key policy, encrypt/decrypt tests |
| **Least privilege** | Recovery has only needed KMS and storage rights | IAM/KMS effective permission tests |
| **Recovery** | Restore meets service acceptance and approved objectives | Representative restore exercise, T0/T1/Tdata |
| **Rollback** | Fail-forward/restore exists when schema is not backward-compatible | Migration plan, dry run, restore checkpoints |
| **Audit trail** | Migration/key-change actions are fully logged | Change events source→central store |
| **Data retention** | Backup and key lifecycles do not break data retention periods | Backup/key-retention dependency review |
| **Monitoring** | KMS denials, replication lag, and data inconsistencies are detected | Alerts and synthetic fault tests |

### 25.3. An error surfaces during rehearsal

During recovery rehearsal, the database restores objects successfully, yet the application cannot read a partition because the recovery identity lacks permission to use the new key version. Looking only at the backup job, the dashboard may show SUCCESS.

This is a **confirmed failure of the recovery assertion in rehearsal**:

- Does not prove production has lost data.
- Proves the recovery plan failed under tested conditions.
- Requires fixing the KMS key policy without granting account-wide wildcards.
- Requires retesting data restore and business service afterward.
- Requires reconciling older encrypted backups, key retention, and failback.

### 25.4. Go/no-go decision

If a destructive schema migration lacks a reliable recovery path, the reviewer can **DEFER** cutover until:

1. The recovery identity holds exact permissions.
2. Restore rehearsal on a representative dataset PASSES.
3. Data reconciliation and functional/security acceptance pass.
4. Rollback or fail-forward plans have scope, owner, and timeframe.
5. Detection/monitoring for data/key failures are ready.
6. The service owner accepts downtime/recovery assumptions per authority.

Rollout can be split into **expand schema → verify access/keys → DR drill → migrate → cutover → contract** to reduce blast radius.

### 25.5. Closure evidence

The evidence package should link migration commit/version, DB schema, backup snapshot ID, appropriately redacted key IDs, recovery tests, timestamps, data consistency report, actual app version, and reviewer. Once production cutover passes, maintain a monitoring window to catch long-running jobs and un-updated consumers.

**Lesson:** a feature change can alter the **recovery security boundary**. Proving safety requires verifying data integrity and decrypt/restore capability, not just API HTTP 200 responses.

## 26. Case study 3: emergency hotfix and vendor logging change

### 26.1. Context

A gateway vendor releases an emergency update to mitigate an actively exploited vulnerability in the wild. During the update, the audit event format also changes. The SOC depends on legacy parsers and rules to detect administrative actions. The service handles high transaction volume with no regular downtime window.

### 26.2. Potentially conflicting objectives

- **Speed:** reduce exposure window to the vulnerability.
- **Safety:** do not deploy artifacts lacking valid provenance.
- **Availability:** do not disrupt the gateway and transactions.
- **Observability:** do not let parsers drop critical fields.
- **Recovery:** maintain sound rollback/fail-forward without inadvertently reverting to a vulnerable version.

Security change review must weigh **risk of deploying vs. risk of not deploying**.

### 26.3. Structuring the emergency review

1. SOC/IR verify indicators of incident in our environment and threat exposure.
2. Platform verifies gateway versions, routes, affected assets, and vendor advisory.
3. Select interim mitigation if the patch needs further testing, preserving current-state evidence.
4. Verify artifact provenance and critical integration smoke/security tests.
5. Parser/detection owner updates schema and creates test events prior to/during rollout.
6. Release team deploys canary/blue-green per business availability.
7. Verify the new gateway and security events from source→SIEM, checking fields/alerts.
8. If events are lost, consider parser rollback, dual parsing, or contained operation; do not disable logging to appear healthy.
9. Post-emergency, review approvals, exceptions, test evidence, and control regressions.
10. Update change/playbooks, preventive tests, and vendor-change monitoring.

### 26.4. A dangerous finding

In canary, the gateway works yet the new parser fails to read the actor field, preventing IAM change alerts from firing. Conclusion:

- **Availability gate:** may PASS in canary.
- **Detection/security gate:** FAILS because field fidelity/alert tests are unmet.
- **Go/no-go:** weigh critical risk and mitigation; do not treat 200 responses as sufficient.
- **Action:** fix parser/dual-format support, retest end-to-end, verify full rollout.
- **Reporting:** record the telemetry degradation window, affected assets, and residual risk.

If an active threat makes waiting for a new parser untenable, use an **authorized emergency decision path**, verifiable interim observation/restriction measures, and a time-boxed retrospective review; do not rewrite history as "PASSED" when a gap existed.

### 26.5. Lesson

Security assurance of a change must look at the **entire control chain**. A hotfix can reduce vulnerability risk while simultaneously raising detection risk. Both must appear in the decision record with accountable owners and concrete evidence.

## 27. KPIs for Security change review and change assurance

### 27.1. Measuring quality, not just approval speed

A dashboard showing **100% changes approved** does not tell whether reviews are effective. If most changes rubber-stamp checklists lacking threat models, skip effective-state checks, or ignore post-deploy detection, a rosy approval rate can be a false signal.

Useful metrics:

| KPI/KCI | Useful definition | What must not be inferred |
|---|---|---|
| **Required change review coverage** | Changes in review scope with valid security impact assessment / total in-scope changes | Does not prove controls PASS |
| **High-risk change assurance coverage** | High-risk changes with pre/post assertions verified PASS / total high-risk changes needing checks | Do not count DEPLOYED_UNVERIFIED as met |
| **Evidence completeness** | Mandatory assertions with valid in-scope/in-period evidence / total assertions needing evidence | An attached file does not guarantee quality evidence |
| **Runtime verification coverage** | Approved changes with effective-state validation / changes needing validation | CI PASS does not replace runtime checks |
| **Critical gate failure count** | Number of changes with critical control gate FAIL, broken down by scope | Few FAILs may mean sparse or shallow checks |
| **Unauthorized change detection** | Out-of-pipeline/unapproved changes detected with evidence | Zero does not prove no manual changes occurred |
| **Post-change security regressions** | Confirmed security regressions linked to changes | Must factor in telemetry quality and severity |
| **Time to detect drift** | From deviation-creating change to actionable finding | Start timestamp may not be precisely known |
| **Time to verified correction** | From confirmed gap to retest PASS and approval | Ticket Done/PR merge is not equivalent |
| **Rollback/recovery effectiveness** | Required rollback/restore scenarios passing gates / scenarios needing verification | A code revert does not guarantee data rollback |
| **Emergency post-review timeliness** | Emergency changes retrospectively reviewed on time / emergency changes needing review | Completing a form does not prove runtime assurance |
| **Expired exceptions** | Expired change exceptions not yet reviewed/closed | Do not add accepted risks to PASS |
| **Recurring change findings** | Findings with same root cause recurring after verified closure | Must retain root-cause taxonomy |
| **Reviewer rework rate** | Changes requiring evidence/requirement fixes after review | High rate can reflect effective issue detection, not necessarily poor performance |

### 27.2. Denominators must have independent sources

Example: during the period there are 120 production changes per change/deployment logs:

- 90 changes actually fall under security review scope per policy/risk triggers.
- 70 had full pre-deploy review.
- 64 passed post-deploy security verification.
- 4 had confirmed failures.
- 2 remain INCONCLUSIVE post-deploy.
- 20 have incomplete reviews or insufficient evidence.

If measuring **verified high-relevance change coverage** over the 90 required changes, the numerator is only 64:

\[
\text{Verified Change Assurance Coverage}
=\frac{64}{90}\times100\%\approx71.1\%
\]

Do not report 64/64 = 100% just because the dashboard only stores verified changes. The 30 changes outside deep review scope must have **risk classification rationale** and still pass appropriate minimum guardrails.

### 27.3. Periods and consistency

Record:

- **Unit:** change ID, deployment instance, control assertion, or service × change?
- **Period:** request, approval, deploy, or closure timestamp used for the cohort?
- **Multi-region releases:** one change may produce multiple affected deployment units.
- **Emergency changes:** which denominator are they in, and are retrospective reviews tracked separately?
- **Canceled/rejected changes:** are they included in coverage denominators and why?
- **Conditional approvals:** were conditions actually met or only noted in the ticket?
- **In-flight changes:** currently VERIFYING, do not count duration as 0.
- **Metric version:** version metrics when thresholds, risk classifications, or scopes change.
- **Population completeness:** capture GitOps, console, vendor, and applicable emergency changes.
- **Evidence freshness:** have periods and actual runtime states been updated?

### 27.4. Multi-audience dashboards

**Engineering/platform:** critical gates, runtime deviations, test failures, rollback readiness, IAM/cloud diffs, missing owners.

**SOC/IR:** post-change logging/detection source health, alert routing, suppressed scenarios, emergency-change timelines.

**Security assurance/GRC:** control mappings, evidence quality, unreviewed required changes, exceptions, retest/closure.

**Service/business owner:** blast radius, business/security tradeoffs, go/no-go conditions, residual risk, and decisions required.

**Leadership:** top high-risk changes, critical regressions, verified coverage, recurring root causes, investment decisions.

A good dashboard supports **drilling down from KPI → change ID → assertion → evidence → finding → action/owner → retest**, rather than showing only averages.

### 27.5. Anti-gaming

Prevent KPIs from incentivizing:

- Relabeling high risk as low risk to avoid review.
- Bundling multiple critical changes into one vaguely scoped ticket.
- Self-approving to hit SLAs.
- Closing tickets right after deploy before verification.
- Deleting/hiding failed tests or missing evidence.
- Failing to log emergency console changes.
- Pushing back retrospective review deadlines without approval.
- "PASS" by running scanners against the wrong target.
- Excluding regions/tenants from sample denominators without updating scope.

To counter gaming, use **independent reconciliation with deployment/cloud audit logs, risk-based random sampling, quality gates, reviewer independence, and audit trails**.

## 28. Common mistakes in security change review

| Mistake | Why it is problematic | Better practice |
|---|---|---|
| Reviewing only source code changes | Misses cloud/IAM/vendor/console changes | Build inventory from deployment, cloud audit, vendor, and GRC sources |
| Using diff line count for tiering | One IAM line can create a huge blast radius | Risk-based triggers, privilege/data/trust boundaries |
| Treating "CI green" as assurance achieved | Reflects only checks run and input data | Link to assertions and runtime verification |
| Skipping positive/negative authz tests | Permissions can be bypassed despite happy-path PASS | Test allowed and denied roles/tenants/resources |
| Reviewing architecture without data flows | Misses new data moving to vendors/regions | Before/after data flows and applicability review |
| Looking only at IaC, ignoring console drift | Effective state may differ from approved plan | Runtime diffs and out-of-band change monitoring |
| Auto-marking PASS when tests are missing | Loses distinction between unknown and compliant | INCONCLUSIVE/NOT_TESTED with owner and due date |
| Reducing log volume by disabling audits | Detection blind spots and forensic gaps | End-to-end field fidelity/alert tests before/after |
| Reviewing key rotation with API smoke test only | Backups/DR may fail to decrypt | Restore/recovery tests and key lifecycle review |
| Treating "revert commit" as complete rollback | Data migrations, credentials, sessions don't cleanly reverse | Data reconciliation, restore/fail-forward plans |
| Treating emergency as exempt from all controls | Risk of unauthorized changes, hard to audit | Minimum guardrails + time-bound retrospective review |
| Using vendor report as evidence for all add-ons | Scope, period, and shared responsibilities differ | Delta assessment per service/tenant |
| Applying one commit's approval to another commit | Scope changed while reusing old sign-off | Bind approval to artifact/config/version |
| Reviewer checks policy without checking effective rights | Inheritance/trust can create bypasses | Effective permissions and runtime tests |
| No owner for exceptions | Risk acceptance lingers without review | Approver, scope, expiry, monitoring, and remediation |
| Mixing design approval with operational PASS | Post-deployment behavior not yet verified | Two distinct verdicts and two timestamps |
| Failing to save before/after results | Cannot trace cause/impact of regressions | Evidence manifest and deployment timeline |
| Measuring only "100% approved" | Measures paperwork, not effectiveness | Verified review coverage, failures, and drift |
| Removing failed changes from history | Distorts KPIs and audit trails | Versioned decisions, findings, and closure trails |
| Checking only canary then generalizing to production | Old regions/tenants may remain un-updated | Full-scope inventory reconciliation |
| Ignoring security during rollback | Can reintroduce vulnerabilities into production | Retest security gates after rollback |
| Ignoring pipeline data quality | Dashboard stays green when collectors go silent | Evidence source monitoring and quality gates |
| Using approval to mask non-waivable obligations | Internal decisions don't replace contracts/laws | Applicability and authority reviews |
| Not updating threat models after changes | New attack paths go unmonitored | Delta reviews, regression tests, and monitoring |

## 29. Self-check questions

**Question 1.** A PR modifies only one line in an IAM policy, changing a specific resource to a wildcard. The dev team calls this a minor change because the diff is small. How should it be handled?

**Hint:** Tier by privilege, exposure, data, and blast radius; check effective permissions, resource scope, negative tests, approval, and rollback. Diff line count does not determine risk.

**Question 2.** CI/CD PASSES on image A, yet production uses a mutable tag pointing to image B. Can the security change review be considered complete?

**Hint:** Not yet. Reconcile the deployed artifact digest against the reviewed artifact and verify effective configuration/runtime. CI PASS for A does not prove B passes.

**Question 3.** The organization adds a data export endpoint; all happy-path unit tests PASS. What additional tests are needed?

**Hint:** Negative object/tenant authorization, role matrix, token scope, rate limiting, logging/auditing, data minimization, retention, temporary export cleanup, and equivalent batch/API paths.

**Question 4.** A vendor adds a new subprocessor while customer application code does not change. Is a security change review needed?

**Hint:** A delta assessment on data flows, applicability, contracts, regions, security controls, and shared responsibilities may be needed even with zero internal commits.

**Question 5.** A change is APPROVED_FOR_DEPLOY. Post-rollout, the effective role is broader than planned. Can the VERIFIED status be kept because approval existed?

**Hint:** No. Runtime validation caught a deviation; triage, containment/rollback, or supplemental review per criticality is needed. Initial approval does not cover an erroneous scope.

**Question 6.** An actively exploited vulnerability requires an emergency hotfix. Must the entire regular release process finish first?

**Hint:** Not necessarily; use an emergency path with minimum security/availability guardrails, a decision maker, audit evidence, and a time-bound retrospective review. Do not drop all controls.

**Question 7.** Log format changes; agent heartbeat remains healthy, yet alerts for permission changes stop firing. Conclusion?

**Hint:** Heartbeat-based telemetry health is insufficient; the end-to-end detection assertion FAILS. Parser/rule remediation, retesting event fidelity, and alert routing are required.

**Question 8.** KMS key rotation succeeds on the production API, yet a restore test in the DR account fails. Does the change pass?

**Hint:** It may pass for the current application yet fail the recovery security assertion. Fix key/backup permissions and retest; do not close the overall change while a critical recovery gate fails.

**Question 9.** A reviewer says "no production alerts in 30 minutes after deploy, so the change is safe." Is this conclusion well-founded?

**Hint:** No. Detection coverage, data quality, expected events, control assertions, and a monitoring window aligned with business cycles must be known.

**Question 10.** Changing roles of 20 principals; tests PASS in two staging accounts. Can we conclude all 20 production principals pass?

**Hint:** Do not extrapolate blindly. Verify effective policies and population, plus negative cases in a representative environment or appropriate runtime scope.

**Question 11.** Security change review uncovers a new weakness, yet the team claims "no incident has occurred." Can the finding be deleted?

**Hint:** Absence of an incident does not negate a control weakness. Record condition, risk, evidence, and appropriate decision; do not assume it has been exploited either.

**Question 12.** A fix was deployed, yet no retest ran because the collector broke. What status should be assigned?

**Hint:** DEPLOYED_UNVERIFIED or INCONCLUSIVE; fix the collector or gather alternative evidence rather than marking PASS.

**Question 13.** The risk owner grants a 7-day temporary MFA exception for a legacy system. Does that mean the MFA control PASSES?

**Hint:** No. Risk acceptance is distinct from the control assurance verdict; maintain scope, expiry, compensating controls, and remediation conditions.

**Question 14.** Why does code rollback not always restore the system to its prior state?

**Hint:** Data schemas, transactions, credentials, keys, cached sessions, replicas, and external systems may have changed irreversibly; data restore/fail-forward plans and security validation are needed.

**Question 15.** A dashboard shows 100% approved changes yet misses console changes. What is wrong with the metric?

**Hint:** The denominator includes only change records entered into the workflow, missing out-of-band changes. Reconciliation against runtime/audit/deployment inventory is required.

**Question 16.** There are 90 high-relevance changes subject to security assurance: 64 verified PASS, 4 FAIL, 2 INCONCLUSIVE, and 20 lacking sufficient review/evidence. What is the verified coverage?

**Hint:** 64/90 ≈ 71.1%. Do not count missing/FAIL/unknown as PASS, and state the denominator as required changes.

## 30. Practical exercise: assessing a multi-system change

### 30.1. Context

An enterprise operates a payment service and customer support portal on Kubernetes/cloud. A new feature allows support staff to export limited order reports. To deliver it, engineering proposes **in the same release**:

- Adding an export endpoint to a Java API.
- Adding a support role with read access to certain order data fields.
- Creating a new service account to run batch exports.
- Opening egress from the workload to a third-party analytics SaaS.
- Adding a queue and object storage for temporary export files.
- Altering the database schema to add a column containing customer contact info.
- Rotating the encryption key for the dataset.
- Modifying the audit log parser to support export events.
- Upgrading the workload base image, which currently has a vulnerability.
- Raising autoscaling limits for the service.
- Daily backups exist, yet the latest DR test did not cover the new key.
- The product owner wants a fast rollout, while a vendor report covers only the legacy SaaS platform.

**Hypothetical test data:**

- New API unit tests PASS.
- Negative cross-tenant export test FAILS.
- IaC plan shows no network hardening errors under current rules.
- Effective IAM policy for the new service account has not been reviewed.
- Test audit events do not appear with the right actor field in SIEM.
- DR recovery account lacks permission for the new KMS key.
- Out of 10 canary pods, 8 run the new image and 2 still run the old image.
- Product owner approved the feature; security approval is incomplete.
- No evidence of an actual incident or data breach.

### 30.2. Tasks

1. Create a **change record** with before/after scope, services/data/roles/regions/vendors, owners, and timestamps.
2. Identify **critical triggers** and propose a justified tier without relying on diff line counts.
3. Draw before/after data flows and pinpoint new trust boundaries.
4. List at least **10 control assertions** covering IAM, object authz, data, privacy, logging, supply chain, KMS/DR, and runtime.
5. Build a **pre-deploy gates** matrix: which evidence must PASS before approval?
6. Classify existing tests into PASS/FAIL/INCONCLUSIVE/NOT_TESTED with scope and limitations.
7. Determine the **go/no-go** decision under a hypothetical policy, stating owners and conditions.
8. Propose remediation for the cross-tenant export FAIL, parser missing actor field, and DR KMS permissions.
9. Write positive/negative tests for tenant-scoped export permissions, rate limits, and temporary file lifetimes.
10. Build acceptance criteria for key rotation + database migration + restore.
11. Design a progressive rollout and how to verify all pods run the exact image digest.
12. State conditions for rollback/fail-forward, data reconciliation, and evidence protection.
13. Build an evidence manifest linking artifacts to commit/build/deploy/test IDs.
14. Identify changes requiring vendor and privacy/compliance review within scope.
15. Write an executive summary to the service/risk owner: decisions needing approval, unresolved risks, and review timelines per the given policy.
16. Propose three KPIs measuring security change review quality using an independent population.

### 30.3. Guidance answers

**Go/no-go:** if policy defines tenant authorization, required audit events, and DR/key recovery for this data as critical gates, the release cannot be marked **APPROVED_FOR_DEPLOY** while negative authz tests FAIL, the actor field is lost, and recovery is unproven. Product approval does not replace security/governance approval. The deployment team can fix and retest, or split the rollout into separate stages with a scope that does not process real data if permitted by authority.

**Remediation:** fix object-level authz at the server/data-access boundary; standardize parser/audit schemas with end-to-end event tests; grant least-privilege KMS permissions to the recovery account and run a restore rehearsal; inspect all 10 canary pods, address the two old pods, and verify runtime image digests.

**Evidence:** test reports with source/version, effective IAM export, Kubernetes deployed digests, migration reconciliation, data classification/approval, vendor data-flow decision, SIEM event tests, DR decrypt/restore report. A checked-off checklist does not replace these artifacts.

### 30.4. Evaluation criteria

| Criterion | Met when |
|---|---|
| **Scope** | Assets, data classes, roles, regions, vendors, and dependencies are complete |
| **Risk** | Critical triggers are grounded in actual data/privilege/observability/recovery |
| **Threat model** | Includes abuse scenarios and trust-boundary deltas |
| **Acceptance** | Assertions specify positive/negative cases and scope |
| **Evidence** | Every conclusion links source, test/version, timestamp, and limitations |
| **Decision** | Distinguishes functional approval, pre-deploy approval, and runtime verification |
| **Remediation** | Includes owner, action, retest, and root-cause prevention |
| **Recovery** | Addresses data integrity, KMS, rollback/fail-forward, and BIA |
| **Third-party** | Includes shared responsibility, data-flow, and applicability reviews |
| **Reporting** | Dashboard uses required-changes denominator, unknowns, and critical blockers |
| **Integrity** | Records preserve history without overwriting failed tests/approvals |
| **Continuous** | Includes monitoring window, drift detection, and reassessment triggers |

## 31. Pre- and post-deployment Security change review checklist

### 31.1. Before approval

- [ ] Change ID, business justification, owner, and scope are defined.
- [ ] Before/after code/config/architecture/data-flow/permission diffs are traceable.
- [ ] Affected assets, environments, regions, tenants, and dependencies are reconciled against inventory.
- [ ] Data, privileges, exposure, and business criticality have been evaluated.
- [ ] Change risk tier is justified and hard triggers have been checked.
- [ ] Threat-model delta is completed for changed trust boundaries.
- [ ] Applicable security controls and obligations/commitments are mapped.
- [ ] Clear assertions and acceptance criteria exist for critical controls.
- [ ] Code, IaC, IAM, API, CI/CD, vendor, data, and resilience reviews are selected by impact.
- [ ] Positive/negative tests cover authentication, authorization, and critical paths.
- [ ] Security logging/detection changes have appropriate event tests and alert routing.
- [ ] Sensitive data changes are classified and reviewed for privacy/contracts when needed.
- [ ] Key/secret changes have lifecycle, access permissions, and recovery plans.
- [ ] Artifact provenance, dependency security, and runtime image identity have evidence.
- [ ] Data migrations/irreversible changes have consistency, backup, and fail-forward/rollback plans.
- [ ] Failing critical security gates are not masked by overall scan scores.
- [ ] Missing evidence/unknowns have a status, owner, and resolution deadline.
- [ ] Reviewer roles, separation of duties, and approval authority are clear.
- [ ] Residual risks/exceptions include reason, scope, compensating controls, and expiry.
- [ ] Decisions are bound to actual commit/artifact/config/change window.
- [ ] Canary, stop conditions, business/security monitoring, and emergency contacts are ready.

### 31.2. After deployment

- [ ] Deployed versions, image digests, and effective policies match approval.
- [ ] All affected assets/regions/tenants/pods are reconciled; not just passing canary.
- [ ] Positive/negative runtime tests for critical assertions ran within scope.
- [ ] IAM, network, encryption, tenant boundaries, and token/session behavior match expectations.
- [ ] Synthetic events traverse source → collector → SIEM/alerts per acceptance criteria.
- [ ] No loss of actor, resource, action, outcome fields, or required audit data is detected.
- [ ] Data migrations have reconciliation, integrity checks, and retention safeguards.
- [ ] Backup/DR/key restores are re-evaluated when changes impact recovery paths.
- [ ] Business functionality, rate limits, latency, and error rates meet approved criteria.
- [ ] Monitoring window aligns with batch cycles, users, tenants, and criticality.
- [ ] All confirmed control failures/unknowns have findings raised and handled by risk.
- [ ] Rollback/fail-forward, if executed, is also security verified.
- [ ] Critical exceptions/temporary permissions are closed or have bounded approvals.
- [ ] Manual/emergency changes are reconciled back into the source of truth.
- [ ] Post-change validation and closure include reviewer, timestamps, and evidence IDs.
- [ ] Audit trail preserves failed tests, prior approvals, and scope changes.
- [ ] Security baselines, threat models, runbooks, detections, and inventories are updated.
- [ ] Monitoring/drift checks and review triggers remain active after change closure.
- [ ] Remaining preventive actions and remediation have independent owners/deadlines.
- [ ] Reports do not claim safety beyond tested scope, period, and evidence.

## Conclusion

**Security change review is an impact assessment and security verification process for changes, not a formal pre-deployment signature.** Its core is understanding what changes across trust boundaries, data, privileges, and dependencies; identifying affected security objectives/controls; verifying with before- and after-change evidence; making risk-appropriate decisions; and ensuring detection, rollback, recovery, and post-deployment monitoring.

In **SECURITY_SECURITY_ASSURANCE**, effective change assurance must maintain the traceability chain: **change request → before/after impact → risk/threat-model delta → security assertions → evidence/pre-deploy gates → authorized decision → controlled deployment → runtime verification → finding/remediation → verified closure → continuous monitoring**. When an organization keeps approved, deployed, verified, and risk-accepted statuses separate, while relying on trustworthy production data, Security change review keeps systems meeting security objectives through every development and operations cycle — rather than looking safe only on design diagrams or during a single audit period.
