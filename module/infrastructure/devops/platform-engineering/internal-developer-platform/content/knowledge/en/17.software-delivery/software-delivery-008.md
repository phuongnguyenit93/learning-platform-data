# Setting Approval Gates, Policy Checks, and Release Conditions

A developer has built <code>booking-api</code>, passed mandatory tests, and published image digest D to the registry. Staging runs cleanly, yet requesting to promote D to production raises several questions: does the artifact have a trusted origin? Does test evidence bind to the exact digest? Is the component permitted in this environment? Does the change require approval from a service owner, change manager, or security? Is the production change window open? Does the configuration revision meet IAM, network, and secret requirements? And if the canary misses SLOs, who can halt the rollout?

A single **Approve** button cannot answer all of this. An **approval** is an authorized person or authority's decision on a specific change; a **policy check** is an automated rule evaluation; and a **release gate** combines these outcomes to allow, block, or request additional evidence prior to a release action. These three concepts connect tightly yet carry distinct semantics.

In an **Internal Developer Platform (IDP)**, these gates belong directly inside the golden path: developers see clear reasons when blocked, approvers know the exact artifact/config/target they are signing off on, critical rules are re-enforced at backend execution layers, and every decision remains auditable.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs an IDP as **an internal product** enabling developers to self-create services, provision resources, and deploy along standard paths—uniting service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience metrics. This lesson focuses on **operable release governance**: policy-as-code, approval workflows, release conditions, exceptions, audits, and enforcement at execution points.

The <code>idp.example/v1</code> resources, endpoints, policies, and snippets below are **architectural examples**, not official APIs or policy engines of any vendor.

> **Principle:** Every release decision must bind to an exact **artifact digest, target environment, configuration revision, evidence set, policy version, and actor**. An approval cannot make invalid evidence valid; a passing policy check does not replace organizationally mandated human approval; and a green button in the portal never replaces enforcement at execution systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **policy evaluation**, **approval**, **release eligibility**, **deployment admission**, and **post-deploy verification**.
2. Design release gates tailored by component, environment class, service criticality, and change type.
3. Identify trusted inputs: source, builder, artifact digest, test evidence, SBOM, provenance, signature, configuration, and target.
4. Author policy rules returning Allow, Deny, RequireApproval, NeedEvidence, or Unknown.
5. Separate permissions to request releases, evaluate policies, approve changes, and execute deployments.
6. Apply separation of duties, least privilege, approval scoping, and expiration.
7. Integrate native branch protections, GitOps checks, CD approvals, and runtime admission.
8. Design change windows, risk-based approvals, waivers/exceptions, and break-glass flows.
9. Re-evaluate gates when artifacts, configs, policies, targets, or evidence change.
10. Handle unavailable policy services, stale evidence, duplicate approvals, and concurrent release requests.
11. Store decision records/audits complete enough to explain why any release was allowed or blocked.
12. Test positive/negative policies, backend bypasses, approval scopes, and post-deploy gates.
13. Measure approval wait times, useful block rates, exception debt, and developer experience.

## 2. Running Scenario: booking-api Ready for Production

Suppose <code>booking-api</code> belongs to <code>team-rentals</code>, holding artifact digest D built by trusted CI from protected commit C. Unit and contract tests passed; the image carries provenance, SBOM, and signature. Staging passed smoke/integration checks with config S. The developer requests releasing D with config P to production.

A release gate may evaluate:

- Are the component owner and caller authorized to request a production release?
- Does artifact D still exist, unquarantined, in the right repository?
- Does provenance carry subject digest D from a trusted builder?
- Do required test reports bind to the exact source/build/artifact subjects?
- Do vulnerability/license policies pass for this service class?
- Does configuration P satisfy environment, workload identity, secret ref, network, and resource class rules?
- Does the change require approval, from the right approver, inside an open change window?
- Does the production target have capacity, registry pull permissions, and rollout capability?
- Do native CD/admission gates enforce the same core guardrails?

~~~mermaid
flowchart TD
    REQ["Promotion request: D + P + production"] --> AUTH["Caller / ownership / target authorization"]
    AUTH --> ART["Artifact digest and registry verification"]
    ART --> EVID["Provenance, signature, SBOM, tests"]
    EVID --> CFG["Configuration and environment policy"]
    CFG --> RISK["Risk evaluation"]
    RISK --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Yes"| WAIT["Authorized approval workflow"]
    APPROVAL -->|"No"| DECIDE["Release decision"]
    WAIT --> DECIDE
    DECIDE -->|"Allowed"| ADMIT["Native CD / admission gate"]
    DECIDE -->|"Denied or incomplete"| BLOCK["Block + reason + next action"]
    ADMIT --> ROLL["Progressive rollout"]
    ROLL --> POST["Post-deploy health / SLO gate"]
    POST --> READY["Release operation complete"]
~~~

**Release eligibility** can be determined before deploy; **deployment Ready** is concluded only after execution systems and runtime observe the revision meeting health criteria.

## 3. Distinguishing Five Decision Layers

| Layer | Question | Primary authority | Example outcomes |
| --- | --- | --- | --- |
| **Policy evaluation** | Do automated rules pass? | Policy engine/authority | Pass, Deny, NeedEvidence |
| **Approval** | Does an authorized person accept this change? | Approver/change authority | Approved, Rejected, Expired |
| **Release eligibility** | Are artifact/config qualified for target? | Release service | Eligible, Blocked |
| **Deployment admission** | Does the backend allow applying the workload? | CD/admission/runtime policy | Admitted, Denied |
| **Post-deploy verification** | Did the revision run and achieve health? | CD/runtime/monitoring | Ready, Degraded, Failed, Unknown |

### 3.1. Policy Pass Does Not Mean Release Approved

An artifact can pass all technical checks while production still mandates change approval. Conversely, a change manager can approve a deployment schedule without gaining authority to override an invalid signature or digest mismatch.

### 3.2. Approval Does Not Mean Deployment Succeeded

An approver signs off on D+P for production. Afterward, registry pulls might fail, controllers might fail syncing, or a canary might breach SLOs. Approval only authorizes proceeding within the approved scope.

### 3.3. Release Eligibility Does Not Mean Service Healthy

An artifact can be eligible without being deployed yet; the live service still runs the older version. Keep release views separate from service health views.

## 4. A Release Gate Is a Product Contract

A release gate must never be an arbitrary checklist hardcoded inside the portal. It is a **versioned contract** linking developers, service owners, platform, security, approvers, and execution systems.

A contract must declare:

- **Scope:** component, tenant, environment, service class, artifact kind.
- **Inputs:** artifact digest, source/build refs, evidence, config revision, change context.
- **Rules:** mandatory conditions, thresholds, permitted exceptions.
- **Decision semantics:** Allow, Deny, RequireApproval, NeedEvidence, Unknown.
- **Authority:** who edits policies, who evaluates, who approves.
- **Enforcement:** whether checked at portal, Git, CD, admission, or multiple layers.
- **Lifecycle:** expiration, revalidation, revocation, and post-deploy checks.
- **Diagnostics:** reason codes, owners, next actions, and native evidence links.
- **Audit:** policy version, input snapshot/references, actor, timestamp, decision.

### 4.1. Developer-Facing Contract

Developers need to know **what is required and where to fix blockers** without learning policy engine internals. The portal can show:

- Passing conditions.
- Failing conditions.
- Conditions awaiting evidence/approval.
- Non-applicable conditions and why.
- Responsible owners/teams.
- Links to test reports, config diffs, approvals, or runbooks.

### 4.2. Platform-Facing Contract

The platform needs to know exactly where policies enforce, what stops a caller who bypasses the portal, and how backends behave when the policy service goes down.

## 5. Gate Categories: Mandatory, Conditional, and Post-Deployment

| Gate type | Examples | Timing |
| --- | --- | --- |
| **Identity/authorization** | Caller owns component and holds target rights | Pre-request/admission |
| **Artifact integrity** | Digest exists, immutable, exact subject | Pre-promotion/deploy |
| **Supply-chain trust** | Trusted builder, provenance, signature | Pre-release |
| **Quality** | Required tests, static checks, contract tests | Pre-release |
| **Security/compliance** | Vulnerabilities, licenses, data classification | Pre-release or reevaluation |
| **Configuration** | IAM, network, secrets, resource bounds | Pre-deployment |
| **Change governance** | Approvals, change windows, separation of duties | Pre-production action |
| **Capacity/readiness** | Quotas, target availability, registry replication | Pre-dispatch |
| **Deployment admission** | Native policy accepts workload | At execution point |
| **Progressive delivery** | Canary metrics, rollout health | During rollout |
| **Post-deploy** | SLOs, smoke tests, business checks | Post-rollout |

Not every gate runs at the same moment. Capacity can change between approval and dispatch, so recheck near execution time.

### 5.1. Fail Closed or Fail Open?

For core protections like artifact integrity, caller authorization, and production trust, never allow deployments when verification fails or goes unavailable. For optional advisory telemetry or risk-scoring hints, policies may proceed per published rules. Every gate must define its behavior when inputs are Unknown/unavailable.

### 5.2. Never Replace Policy with a Single "Quality Score"

An aggregate score of 92/100 can mask a critical defect like an untrusted signer. Separate **hard deny**, **approval-required**, and **advisory** rules clearly—never let high points average away non-waivable violations.

## 6. Inputs and Evidence Require Trusted Sources

A release policy is only as reliable as the integrity and subject binding of its inputs.

| Input | Authoritative source | What to verify |
| --- | --- | --- |
| Component/owner | Service catalog/directory | Canonical ID, active owner, tenant |
| Source commit | Git/source provider | Full commit, repository, branch protection/reviews |
| Build run | CI engine | Native run ID, builder identity, profile |
| Artifact digest | Registry | Object exists, digest, repository, immutable identity |
| Test reports | Trusted test runner/evidence store | Subject, profile, result, timestamp |
| Provenance | Attestation/verifier | Subject digest, builder, inputs, signer |
| SBOM | Trusted generator/scanner | Subject digest, format, tool/version, scope |
| Signature | Signature verifier/trust store | Cryptographic validity, signer trust, revocation |
| Vulnerability findings | Scanner/advisory feed | Scan timestamp, severity policy, exceptions |
| Configuration revision | GitOps/deployment config source | Exact revision, target, resolved policy |
| Approval | Approval authority | Actor, role, scope, expiry, decision |
| Environment | Catalog/platform control plane | Criticality, region, data class, policy version |

### 6.1. Never Trust Self-Asserted Caller Booleans

Fields such as <code>testsPassed=true</code>, <code>signatureVerified=true</code>, <code>productionApproved=true</code>, or <code>runtimeReady=true</code> are invalid as evidence when submitted by a developer's request. Requests supply refs/intent; trusted services supply conclusions.

### 6.2. Subject Binding

A test report on commit C does not prove image D was smoke-tested. Provenance on D1 does not validate D2. Approval for D+P19 does not cover D2+P19 or D+P20. Every piece of evidence and decision needs an explicit subject and scope.

### 6.3. Freshness and Evidence Expiration

Vulnerability scans expire under policy freshness windows; test reports may remain valid for immutable digests; approvals expire when change windows close. Avoid one blanket TTL across all evidence types—record <code>issuedAt</code>, <code>evaluatedAt</code>, and <code>validUntil</code> where relevant.

### 6.4. When Evidence Sources Are Unavailable

If the verifier cannot reach the signature store, the outcome is Unknown or policy service unavailable—never Verified. Define explicit rules per gate and log which source delayed or blocked the decision.

## 7. Risk-Based Policy: Same Artifact, Different Gate Depth

A sandbox service and a critical data-processing service do not require identical approval friction. Policies can factor in:

- Service criticality/business impact.
- Data classification and regulatory scope.
- Environment: development, staging, production, region.
- Exposure: internal, partner-facing, public.
- Artifact trust and build provenance.
- Change scope: code, config, IAM, network, schema, secrets.
- Blast radius: replicas, tenants, regions, traffic.
- Timing: change windows, freezes, incidents.
- Exception history and control effectiveness.

### 7.1. Example Risk Class Matrix

| Illustrative class | Conditions | Approval | Rollout |
| --- | --- | --- | --- |
| **Sandbox** | Non-production, test data | Self-service allowed | Direct/basic |
| **Standard internal** | Internal, bounded blast radius | Owner/team approval per policy | Rolling |
| **Business critical** | Impacts core workflows | Change approval, stronger evidence | Canary/progressive |
| **Sensitive data** | High data classification | Security/data owner approval as required | Restricted target + monitoring |
| **Emergency** | Incident needing rapid recovery | Scoped/expiring break-glass | Controlled canary/mitigation |

Example matrix only. Organizations must define classification criteria and policy owners—never guess criticality purely from service or namespace names.

### 7.2. Risk Is More Than a Number

Risk scores can route approval paths or observation depth, yet hard constraints must remain intact. Even a low-risk service cannot deploy an artifact with a digest mismatch.

### 7.3. Change Type Shapes the Gate

| Change type | Risks to evaluate |
| --- | --- |
| Image digest update | Source/build/evidence, vulnerabilities, runtime compatibility |
| Config-only | Feature behavior, endpoints, resources, policies |
| IAM/permission | Privilege escalation, blast radius |
| Network exposure | Public ingress, data paths, trust boundaries |
| Secret reference/rotation | Availability, credential scope, reload behavior |
| Database migration | Compatibility, locking, backups, rollback |
| Policy change | Scope of relaxed/tightened controls, approver independence |
| Multi-region rollout | Replication, residency, failover, capacity |

Do not apply identical gates to every change type—accurately detect the real change type so callers cannot mislabel risky edits as minor tweaks.

## 8. Policy-as-Code: Explicit, Versioned, and Tested Rules

Policy-as-code keeps rules under version control with code reviews, automated tests, versions, and audits. A policy engine evaluates standardized inputs and returns decisions plus violations without locking concepts to one vendor.

### 8.1. Illustrative Input Model

~~~json
{
  "request": {
    "componentRef": "component:org-rental/booking-api",
    "environmentRef": "environment:org-rental/production",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "requestedBy": "user:org-rental/developer-42",
    "changeRef": "change:org-rental/change-42"
  },
  "artifact": {
    "registryVerified": true,
    "provenanceVerified": true,
    "trustedBuilder": true,
    "signatureTrusted": true,
    "requiredTestsPassed": true,
    "criticalVulnerabilities": 0
  },
  "environment": {
    "class": "production",
    "changeWindowOpen": true,
    "approvalRequired": true
  },
  "approval": {
    "status": "Pending"
  }
}
~~~

This represents **inputs verified by trusted adapters**, never a payload developers can send directly. Every Boolean must trace back to an authoritative source/evidence.

### 8.2. Decision Schema

~~~json
{
  "decision": "RequireApproval",
  "policyRef": "policy:org-rental/release-prod-v5",
  "policyVersion": "5",
  "evaluatedAt": "2026-12-01T10:00:00Z",
  "subject": {
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "environmentRef": "environment:org-rental/production",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19"
  },
  "violations": [],
  "requirements": [
    {
      "type": "ProductionChangeApproval",
      "status": "Pending",
      "approverRole": "change-manager"
    }
  ]
}
~~~

### 8.3. Policy Logic Pseudocode

~~~text
evaluateRelease(input):
  if not callerAuthorized(input.request):
      return Deny("CALLER_NOT_AUTHORIZED")

  if not registryDigestVerified(input.artifact):
      return Deny("ARTIFACT_NOT_VERIFIED")

  if not provenanceTrustedForSubject(input.artifact):
      return Deny("PROVENANCE_NOT_TRUSTED")

  if not requiredEvidencePresentAndFresh(input.artifact):
      return NeedEvidence("REQUIRED_EVIDENCE_MISSING")

  if hasNonWaivableCriticalFinding(input.artifact):
      return Deny("NON_WAIVABLE_SECURITY_FINDING")

  if not configurationAllowed(input.request, input.environment):
      return Deny("CONFIGURATION_POLICY_DENIED")

  if input.environment.class == "production":
      if not input.environment.changeWindowOpen:
          return Deny("CHANGE_WINDOW_CLOSED")
      if approvalRequired(input) and not approvalValid(input.approval):
          return RequireApproval("PRODUCTION_APPROVAL_REQUIRED")

  return Allow("RELEASE_POLICY_SATISFIED")
~~~

Conceptual pseudocode only, not an executable policy language. Test every branch, especially Unknown, missing fields, and revocations.

### 8.4. Policy Evaluation Should Be Deterministic

Given the same input snapshot and policy version, evaluation should yield the same decision—except where rules explicitly declare time-sensitive or dynamic inputs. If querying live vulnerability feeds, log the data/scan version and timestamp used so past decisions stay explainable.

## 9. Decision Outcomes: Allow, Deny, NeedEvidence, RequireApproval, and Unknown

| Decision | Meaning | Next action |
| --- | --- | --- |
| **Allow** | Current conditions pass within scope | Proceed to deployment admission |
| **Deny** | Unwaivable/disallowed violation | Fix violation or follow permitted appeal path |
| **NeedEvidence** | Mandatory evidence missing or stale | Run checks, sync reports |
| **RequireApproval** | Policy mandates human/authority sign-off | Route to authorized approval workflow |
| **Unknown** | Insufficient data or unavailable authority | Retry/reconcile or keep blocked per policy |

### 9.1. Unknown Must Never Default to Allow

When policy engines or verifiers are unreachable, handle releases per published fail modes and risk class. For production trust/integrity gates, block dispatch until verification completes—never treat "no errors returned" as "passed."

### 9.2. Deny Differs from NeedEvidence

An artifact missing a test report can gather that evidence; an untrusted signer is a hard deny. UIs must distinguish issues developers fix themselves from issues needing policy/security owners.

### 9.3. Decisions Evolve Over Time

A request marked NeedEvidence today can be re-evaluated once scans finish. An approval moves from Pending to Approved or Expired. Never mutate historical decision records; write new evaluations/transitions linked by correlation.

## 10. Approval Workflows: Who Can Approve What?

Valid approvals carry **actor, role, scope, reason, subject, timestamp, and validity**. "Someone clicked a button" is insufficient proof.

### 10.1. Participating Roles

| Role | Responsibilities | Limits |
| --- | --- | --- |
| Requester/developer | Request releases, supply change context | Cannot self-approve when separation-of-duties applies |
| Service owner | Assess service impact and readiness | Cannot unilaterally waive security controls |
| Change manager | Approve timing/scope of production changes | Cannot override provenance/test results |
| Security approver | Approve exceptions/security controls per scope | Cannot turn hard-denies into passes outside authority |
| Data owner | Approve data classification/access changes | Scope limited to owned data |
| Platform operator | Confirm capacity/operational readiness | Not default business owner |
| Incident commander | Coordinate incident break-glass | Strict scope and expiry |
| Policy owner | Modify rules/versions | Requires independent review/audit per governance |

Individuals may wear multiple hats, yet policy must define when **self-approving one's own request is prohibited**.

### 10.2. Separation of Duties

For production/sensitive changes, policies may enforce:

- Requester differs from approver.
- Approver holds the right role and scope.
- Policy authors do not self-approve exceptions to high-risk rules they changed.
- Service owner approval does not replace security/data owner approval when required.
- Break-glass actions require independent confirmation or mandatory post-incident review when two people are unavailable during emergencies.

Do not force two-person approval on harmless sandbox changes where it adds no real risk reduction; calibrate by class.

### 10.3. Approval Quorums and Multi-Group Rules

Changes may require **all** listed approvals (AND) or **any one** from designated roles (OR). For example, an IAM edit needs security owner **and** service owner; routine releases may need one authorized production approver. Declare quorum rules upfront before requests open.

## 11. Approvals Must Bind to Specific Subjects and Scopes

An illustrative approval record:

~~~yaml
apiVersion: idp.example/v1
kind: ReleaseApproval
metadata:
  id: approval-booking-prod-42
  tenant: org-rental
spec:
  subject:
    componentRef: component:org-rental/booking-api
    artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    configurationRevisionRef: config-revision:org-rental/booking-production-19
    environmentRef: environment:org-rental/production
    releaseRequestRef: release-request:org-rental/booking-prod-42
  approver:
    principalRef: user:org-rental/change-manager-7
    roleRef: role:org-rental/production-change-approver
  decision: Approved
  reason: "Change reviewed; staging verification and rollback plan available."
  validFrom: "2026-12-01T10:00:00Z"
  validUntil: "2026-12-01T12:00:00Z"
status:
  phase: Active
  recordedAt: "2026-12-01T10:00:00Z"
~~~

Illustrative values. Broad approvals like "booking-api may deploy to production" are unsafe without binding artifact, config, change context, and expiry.

### 11.1. Subject Changes Force Revalidation

If digest shifts from D to D2, config shifts from P19 to P20, target changes region, or policy demands fresh approval, old approvals do not carry over. Non-risk-increasing metadata edits might skip re-approval only if rules explicitly define that boundary.

### 11.2. Approval Expiration

Approvals expire when change windows close, evidence grows stale, deployments stall, or risk contexts shift. Post-expiry requires re-evaluation/re-approval—never issue perpetual approval tokens.

### 11.3. Revocation

Approvers or authorities can revoke an approval before dispatch if new risks surface. If rollout already began, revocation rules must define the next step—pause, abort, rollback, or incident review—never assuming deleting an approval row automatically reverts live pods.

## 12. Change Windows, Freezes, and Release Schedules

A change window is a **time-based policy condition**, not merely a calendar widget.

Define:

- Canonical timezone, DST behavior, and clock source.
- Applicable environments/regions.
- Change types permitted inside windows.
- Blackout/freeze periods.
- Who holds authority to grant window exceptions.
- Maximum allowed gap between approval and dispatch.
- Handling rollouts started inside a window that run past closing time.
- Emergency exceptions and audits.

### 12.1. When Is the Window Checked?

A release may gain approval at 10:00 yet reach backend dispatch at 12:15 after the window closed. Policy must specify whether **approval time** or **dispatch/admission time** governs. Production typically rechecks near dispatch with explicit rules for in-flight rollouts.

### 12.2. A Freeze Does Not Ban All Activity

A feature freeze may block product releases while permitting security patches or reliability fixes. Policies must verify change type and authority rather than letting any developer tag work "emergency."

### 12.3. Time Across Multiple Regions

Persist timestamps in UTC alongside timezone/region context. Render local times for users while keeping decision/audit timestamps unambiguous.

## 13. Pre-Deploy Policy Gates by Domain

### 13.1. Artifact and Supply-Chain Trust

- Digest exists, is immutable, and resides in the expected repository.
- Artifact record links to the right component and build run.
- Provenance subject digest matches.
- Builder identity/trust root is accepted.
- Signature is valid and signer unrevoked.
- SBOM specifies subject/tool/scope.
- Required tests passed against matching subjects.
- Artifact is not quarantined.
- Multi-platform variants verified for target architectures.

### 13.2. Security and Licensing

- Vulnerability severity and exploitability per policy.
- Base image/dependency allowlists or denylists where enforced.
- License obligations per artifact type and distribution scope.
- Secrets scanning and artifact leakage checks.
- Image settings: user, capabilities, privileged mode, filesystem, ports.
- Admission constraints and runtime security profiles.
- Scan freshness, exception expiries, and remediation SLAs.

### 13.3. Configuration and Environment

- Valid component/environment mapping.
- Permitted namespace/account/project and region.
- Least-privilege workload identity and IAM permissions.
- Network ingress/egress and service exposure.
- Secret refs exist, match scope, contain no plaintext.
- Resource requests/limits/quotas and policy bounds.
- Data classification/residency and dependency bindings.
- Pinned/versioned configuration revision.

### 13.4. Operational Readiness

- Target controller/API reachable.
- Registry mirror holds digest with pull permissions.
- Sufficient quotas/capacity.
- Health probes/metrics/alerts/runbooks declared.
- Resolvable on-call/support owner.
- Rollback/forward-fix plan matches data/schema constraints.
- Change window/maintenance constraints satisfied.

### 13.5. Do Not Turn Every Advisory Into a Hard Blocker

Policies should separate **HardBlock**, **ApprovalRequired**, **Warning**, and **Informational**. Critical CVEs may block by tier; missing optional tags might merely warn. Thresholds follow owner-approved risk policy, never caller choices.

## 14. Vulnerability and Security Finding Policies

Findings need context beyond a bare severity string:

- Package/image layer and version.
- Artifact digest/subject.
- Scanner/database version and scan timestamp.
- CVE/advisory and severity.
- Exploitability/known active exploitation where reliable data exists.
- Reachability/usage context when tooling supports it.
- Fix availability and upgrade paths.
- Environment/service criticality.
- Active exceptions/mitigations and expiries.

### 14.1. No Single Threshold Fits All Services

Internet-facing production and internal sandboxes warrant different remediation windows, yet policies must never drop hard controls just to meet release deadlines. Publish thresholds by service class and finding type.

### 14.2. Fresh Scans Can Change Past Decisions

Digest D may pass scanning last week yet fail today under a newly published CVE. New release evaluations must re-scan/re-evaluate within freshness rules while preserving historical decisions and scanner/policy versions for audit.

### 14.3. Exceptions Require Mitigations

When policy allows waiving a finding, record finding ID, digest, justification, risk owner, mitigations, scope, expiration, and remediation ticket. Never create a blanket "ignore all vulnerabilities" waiver across an entire repository.

### 14.4. Non-Waivable Findings

Certain failures should be non-waivable through standard flows—such as digest mismatches, compromised/revoked signers, or artifacts from unauthorized builders. If an organization defines an extreme emergency override, require top-level authority, explicit risk acceptance, and mandatory post-review—and never label it a policy pass.

## 15. Configuration Policy: Releases Are More Than Images

A cleanly built artifact D can still be misconfigured in production.

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationPolicyResult
metadata:
  id: booking-prod-config-check-42
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  configurationRevisionRef: config-revision:org-rental/booking-production-19
  checks:
    - name: workload-identity
      result: Pass
    - name: public-ingress
      result: Pass
    - name: secret-reference-scope
      result: Pass
    - name: resource-quota
      result: Pass
    - name: database-binding
      result: Pass
status:
  decision: Allowed
  policyRevisionRef: policy:org-rental/workload-prod-v6
~~~

### 15.1. Config Approval Differs from Artifact Approval

If an approver cleared D+P19, changing P19 to P20 can invalidate the decision. If P20 modifies only risk-neutral fields, policy might allow automatic re-evaluation. Classify fields by risk impact rather than merely comparing file paths.

### 15.2. Secrets and Credential Rotation

Policies can confirm secret refs exist in the right namespace and meet rotation rules without reading plaintext. If secrets rotate post-approval, assess whether re-approval is needed or runtime reconciliation/health suffices. Never embed secret values in approval snapshots.

### 15.3. Policy Drift

An environment can adopt a new policy revision while DeploymentIntent stays unchanged. If the new rule blocks active config, surface **policy non-compliant** with remediation steps—never treat an old release approval as perpetual immunity from policy updates.

## 16. Risk-Based Approval Workflow

An illustrative flow:

~~~mermaid
flowchart TD
    REQUEST["Release request"] --> CLASS["Resolve service criticality/change type"]
    CLASS --> CHECK["Run non-human policy checks"]
    CHECK --> BLOCK{"Hard violation?"}
    BLOCK -->|"Yes"| DENY["Deny + remediation"]
    BLOCK -->|"No"| NEED{"Evidence missing?"}
    NEED -->|"Yes"| EVID["Request evidence"]
    NEED -->|"No"| RISK["Evaluate approval requirements"]
    RISK --> AUTO{"Auto-approval allowed?"}
    AUTO -->|"Yes"| ELIGIBLE["Eligible"]
    AUTO -->|"No"| APPROVERS["Resolve required approver roles"]
    APPROVERS --> APPROVE["Approval decision"]
    APPROVE --> REVALIDATE["Revalidate subject, policy, and time"]
    REVALIDATE --> ELIGIBLE
    ELIGIBLE --> DISPATCH["Deployment admission"]
~~~

### 16.1. Bounded Auto-Approval

Staging deployments may auto-approve once artifact trust, tests, and config policies pass. Production auto-approval is valid only when risk policies/organizational authority explicitly allow it—never from a developer toggling a checkbox.

### 16.2. Approver Resolution

Resolve approvers dynamically via ownership directories and policy roles rather than hardcoding personal emails in templates. If no valid approver resolves, surface <code>ApproverUnresolved</code> and escalate to governance owners.

### 16.3. Approval Delegation

Delegation helps during vacations yet requires explicit scope, duration, equivalent role, and audit. Never allow team members to self-promote into production approvers.

## 17. Approval Lifecycle and States

| State | Meaning | Action |
| --- | --- | --- |
| <code>NotRequired</code> | Policy requires no human approval | Proceed if other gates pass |
| <code>Pending</code> | Awaiting authorized approver | Notify/track SLA |
| <code>Approved</code> | Approved for exact subject/scope | Revalidate prior to dispatch |
| <code>Rejected</code> | Denied | Display reason and appeal path if any |
| <code>Expired</code> | Timed out | Re-request/re-approve |
| <code>Revoked</code> | Withdrawn by authority | Pause/re-evaluate per execution stage |
| <code>Superseded</code> | Replaced by newer request/revision | Link to active request |
| <code>Unknown</code> | Approval source unverifiable | Never assume approved |

### 17.1. An Approval Record Is Not a Mutable Checkbox

Store every decision as an immutable event/record capturing actor, timestamp, scope, reason, and policy ref. Transitioning Pending → Approved preserves transition history rather than overwriting one Boolean.

### 17.2. Duplicate Approval Events

Approval webhooks can arrive twice. Deduplicate by provider event/decision ID idempotently. A delayed Approved event must never overwrite a newer Revoked decision confirmed by the authoritative source.

### 17.3. Revalidation Prior to Dispatch

Right before deployment admission, recheck:
- Approval remains active.
- Artifact digest and config revision are unchanged.
- Target and policy version remain compatible.
- Change window remains open per rules.
- No new quarantine/revocation exists.
- Native/backend controls still allow execution.

## 18. Separation of Duties and Auditability

Systems may prohibit requesters from self-approving production changes, and require independent review when policy owners modify rules that relax guardrails.

### 18.1. Example Decision Matrix

| Action | Requester | Service owner | Change approver | Security owner | Platform |
| --- | --- | --- | --- | --- | --- |
| Request release | Yes | Yes | Yes if authorized | Yes if authorized | Per permissions |
| Approve standard production | No if SoD applies | Possibly | Yes | Per scope | Not by default |
| Approve security exception | No | May advise | Per policy | Authoritative | May advise |
| Modify release policy | No | No | Not by default | Policy owner | Domain policy owner |
| Deploy/apply | Via approved workflow | Via approved workflow | No direct need | Not by default | CD identity |
| Revoke approval | Per authority | Per authority | Yes if decision owner | Yes per scope | Not by default |

Illustrative matrix. Organizations must map concrete roles and SoD rules—especially in smaller teams carrying overlapping duties.

### 18.2. Audit Records Need Complete Context

~~~json
{
  "eventType": "ReleaseApprovalGranted",
  "eventId": "approval-event-42",
  "actor": "user:org-rental/change-manager-7",
  "roleRef": "role:org-rental/production-change-approver",
  "subject": {
    "componentRef": "component:org-rental/booking-api",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
    "environmentRef": "environment:org-rental/production"
  },
  "policyRevisionRef": "policy:org-rental/release-prod-v5",
  "decision": "Approved",
  "reason": "Staging evidence reviewed; rollback candidate verified.",
  "recordedAt": "2026-12-01T10:00:00Z",
  "requestId": "req-booking-prod-42"
}
~~~

Never log tokens, plaintext secrets, or unnecessary personal data; restrict audit read access by permissions.

### 18.3. Never Alter Decision History to Hide Mistakes

If an approval was issued mistakenly, append a linked revocation/correction event. Never delete audit entries or rewrite actors/timestamps to clean up history.

## 19. Exceptions, Waivers, and Break-Glass

Not all policy exceptions serve the same purpose:

- **Waiver:** accept a specific finding within defined scope/expiry alongside mitigations.
- **Temporary exception:** defer an unmet requirement briefly.
- **Break-glass:** incident emergency path granting tightly bounded temporary privileges.
- **Permanent policy change:** adjust baseline rules through policy governance rather than repeating waivers.

### 19.1. Illustrative Exception Record

~~~yaml
apiVersion: idp.example/v1
kind: PolicyException
metadata:
  id: exception-booking-cve-42
  tenant: org-rental
spec:
  policyRef: policy:org-rental/vulnerability-production-v5
  findingRef: finding:org-rental/booking-api/CVE-example
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  reason: "Mitigation is active while vendor patch is validated."
  mitigation:
    - "Disable affected optional feature."
    - "Restrict network egress to approved dependency."
  ownerRef: team:org-rental/team-rentals
  approvedByRef: user:org-rental/security-owner-3
  expiresAt: "2026-12-02T10:00:00Z"
status:
  phase: Active
~~~

Illustrative data. Exceptions must bind to **finding/artifact/target**, never blanket-exempt an entire component.

### 19.2. Exceptions Need Owners and Remediation

A waiver without an owner, expiration, or remediation ticket becomes **permanent technical debt**. Dashboards should highlight expiring/overdue exceptions, risk owners, and linked remediation tickets.

### 19.3. Break-Glass During Incidents

An emergency path shortens wait times yet must enforce:
- Incident ID and justification.
- Authorized principal/role.
- Explicit target/action/artifact/config scope.
- Short duration with automatic revocation where possible.
- Approval or mandatory post-incident audit per emergency governance.
- Complete audit logging of every action.
- Post-incident review and remediation deadline.

Never allow break-glass to devolve into an everyday shortcut for developers.

### 19.4. Never Arbitrarily Waive Integrity Checks

Digest mismatches, compromised signers, or unknown-origin artifacts pose severe integrity risks. Any extreme emergency override requires the highest authority, explicit risk sign-off, and post-review—recorded clearly as an **exception**, never a policy pass.

## 20. GitOps and Deployment APIs: Where Are Gates Enforced?

### 20.1. GitOps Path

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP
    participant POL as Policy/Approval
    participant GIT as GitOps Repo
    participant CD as GitOps Controller
    participant RUN as Runtime
    Dev->>IDP: Request release D + P
    IDP->>POL: Evaluate evidence and target
    POL-->>IDP: RequireApproval
    IDP->>POL: Record authorized approval
    POL-->>IDP: Eligible
    IDP->>GIT: Create PR pinning D + P
    GIT->>GIT: Branch checks / review / merge
    GIT-->>CD: Desired revision
    CD->>RUN: Apply after admission checks
    RUN-->>CD: Runtime conditions
    CD-->>IDP: Sync/rollout observation
~~~

Git PR checks run policy-as-code; branch protections/CODEOWNERS preserve review authority. CD/admission re-enforces core invariants to defeat direct commits or bypasses.

### 20.2. Deployment API Path

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP
    participant POL as Policy Authority
    participant API as Deployment API
    participant EXEC as Executor
    participant RUN as Runtime
    Dev->>IDP: Request deploy D + P
    IDP->>POL: Evaluate caller/artifact/config
    POL-->>IDP: Allowed + approvalRef
    IDP->>API: Submit typed intent + decision reference
    API->>API: Native authz/admission/revalidation
    API-->>IDP: Operation ID
    API->>EXEC: Execute revision
    EXEC->>RUN: Apply workload
    RUN-->>API: Observed status
    API-->>IDP: Operation and health
~~~

The Deployment API backend must verify the decision reference and subject itself—never trust an unverified <code>approved=true</code> sent by the IDP.

### 20.3. Never Rely on the Portal as Sole Enforcement

If developers can call the native CD API directly, that backend needs matching authorization/admission controls. If GitOps branch protection lets an admin bot auto-merge without checking final PR contents, portal pre-checks are insufficient.

### 20.4. Native Gates and IDP Gates Must Align

Both layers can share one policy source or verify signed decision references. If policy logic is duplicated, govern versioning and conformance tests tightly so the portal never Allows what CD Denies, or vice versa.

## 21. Approval Scope, Policy Versions, and Re-Evaluation

A decision record should retain:
- Policy ID/version.
- Artifact digest.
- Configuration revision.
- Environment/region/tenant.
- Evidence refs and freshness.
- Requester/approver.
- Change window and validity.
- Decision/violations.
- Backend/native operation refs.

### 21.1. Policy Changes Between Request and Dispatch

If a request passed policy v5 yet production upgrades to v6 prior to dispatch, follow explicit rules:
- **Re-evaluate at dispatch** under the active policy; or
- Honor a bounded approval grace window for v5 within defined scope/expiry.

Never honor outdated policies indefinitely. Record both the initial evaluation and any re-evaluation outcomes.

### 21.2. New or Revoked Evidence

If a signer is revoked or an artifact quarantined post-approval, re-evaluate immediately and block new deployments. For already-running workloads, incident/revocation workflows govern pausing, replacing, or remediating.

### 21.3. Config or Target Changes

Changing region, environment class, criticality, secret references, or IAM policies can invalidate prior approvals. Pin targets/configs in approvals or declare explicitly which deltas force re-approval.

## 22. Deployment Admission and Post-Deploy Gates

Release governance does not end once CD accepts the request.

### 22.1. Target Admission Checks

Backends/runtimes can enforce:
- Artifact digest and signature.
- Approved image repositories.
- Workload security context.
- Namespace/tenant/environment.
- Identity/service account.
- Resource/network/data policies.
- Release decision validity.

This provides defense in depth. Admission does not replace full test/approval workflows; it enforces core invariants right at runtime boundaries.

### 22.2. Post-Deploy Verification

Following apply/rollout, require:
- Observed digest/config matching desired.
- Replicas/instances meeting rollout criteria.
- Smoke/synthetic checks passing.
- Canary metrics within SLO thresholds.
- No new critical alerts or policy violations.
- Core business transactions succeeding.

### 22.3. Handling Failed Post-Deploy Gates

A failing canary does not retroactively mark an earlier approval "Rejected"; the approval was valid in its pre-rollout context. Transition the rollout operation to <code>Failed</code>/<code>Aborted</code> and trigger incident or rollback workflows while keeping decision and execution histories distinct.

### 22.4. Do Not Auto-Roll Back on Every Alert

Alerts can be noisy or triggered by unrelated external dependencies. Progressive delivery policies require explicit thresholds, observation windows, sample confidence, and defined actions—pause, evaluate, abort, roll back, or human review—never blind auto-rollback on unverified signals.

## 23. Self-Service APIs for Release Governance

Illustrative endpoints:

~~~http
POST /api/v1/release-requests
GET  /api/v1/release-requests/{requestId}
POST /api/v1/release-requests/{requestId}:evaluate
GET  /api/v1/policy-decisions/{decisionId}
POST /api/v1/approvals
POST /api/v1/approvals/{approvalId}:revoke
POST /api/v1/policy-exceptions
GET  /api/v1/deployments/{deploymentId}/admission
GET  /api/v1/operations/{operationId}
~~~

### 23.1. Illustrative Release Request

~~~http
POST /api/v1/release-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-prod-d-p19

{
  "componentRef": "component:org-rental/booking-api",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "targetEnvironmentRef": "environment:org-rental/production",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19",
  "changeRef": "change:org-rental/change-42",
  "reason": "Release verified on staging"
}
~~~

The request omits <code>approvalGranted</code>, <code>policyPassed</code>, and <code>deploymentReady</code>; the server resolves them from authoritative services.

### 23.2. Response Requiring Approval

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/release-requests/relreq-42

{
  "releaseRequestId": "relreq-42",
  "decisionRef": "policy-decision-42",
  "decision": "RequireApproval",
  "requirements": [
    {
      "type": "ProductionChangeApproval",
      "status": "Pending",
      "approverRole": "production-change-approver"
    }
  ],
  "nextActions": [
    {
      "action": "OPEN_APPROVAL",
      "label": "Submit request to authorized approvers"
    }
  ]
}
~~~

### 23.3. Approval Action

~~~json
{
  "releaseRequestRef": "release-request:org-rental/relreq-42",
  "decision": "Approved",
  "reason": "Reviewed change, staging verification and rollback plan.",
  "subjectDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-production-19"
}
~~~

The server must verify actor role, SoD, scope, and subject—never accept approval from an unauthorized user simply because JSON states <code>decision=Approved</code>.

### 23.4. Error Envelope

~~~json
{
  "error": {
    "code": "APPROVAL_SCOPE_MISMATCH",
    "category": "authorization",
    "message": "Approval does not apply to this release request's artifact or configuration.",
    "retryable": false,
    "violations": [
      {
        "field": "configurationRevisionRef",
        "expected": "config-revision:org-rental/booking-production-19",
        "approved": "config-revision:org-rental/booking-production-18"
      }
    ],
    "nextActions": [
      {
        "action": "REQUEST_REAPPROVAL",
        "label": "Resubmit with the exact configuration revision for approval"
      }
    ],
    "requestId": "req-relreq-42"
  }
}
~~~

Never include sensitive values in errors; return IDs/metadata only when authorized.

## 24. State Machine for Release Requests and Approvals

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Evaluating
    Evaluating --> Denied: Hard policy violation
    Evaluating --> NeedEvidence: Required evidence missing
    Evaluating --> AwaitingApproval: Approval required
    Evaluating --> Eligible: All automatic gates pass
    NeedEvidence --> Evaluating: Evidence ingested
    AwaitingApproval --> Evaluating: Approval recorded / revalidate
    AwaitingApproval --> Rejected: Authorized rejection
    AwaitingApproval --> Expired: Approval window elapsed
    Eligible --> Dispatching: Backend admission
    Dispatching --> Progressing: Execution accepted
    Dispatching --> Unknown: Dispatch outcome uncertain
    Progressing --> Ready: Post-deploy gates pass
    Progressing --> Failed: Rollout/post-deploy gate failed
    Unknown --> Progressing: Reconciled
    Denied --> [*]
    Rejected --> [*]
    Expired --> [*]
    Ready --> [*]
    Failed --> [*]
~~~

Reference state machine. Real systems should separate **ReleaseRequest**, **PolicyEvaluation**, **Approval**, **DeploymentOperation**, and **RuntimeObservation** objects to keep histories and ownership accurate.

### 24.1. Never Collapse PendingApproval Into Running

Waiting for a human approver does not mean a deployment is executing. UIs can show "Release blocked on approval" while the live runtime stays healthy.

### 24.2. Re-Evaluating Requests

When missing evidence arrives, record a new evaluation or correlated transition; when policies upgrade, capture the new version. Never overwrite an old evaluation as if it originally saw the new evidence.

## 25. Policy Service Availability, Latency, and Resilience

The policy engine sits in the critical release path. Define:

- Policy service availability/SLOs.
- Timeouts and retry/backoff rules.
- Caching of signed policy bundles/versions.
- Offline verification rules for signed decisions if applicable.
- Explicit fail-closed/fail-open behavior per gate.
- Stale decision and revalidation limits.
- Fallback/incident routing.
- Audits whenever the policy service is unreachable.

### 25.1. Do Not Cache Dynamic Data Indefinitely

Immutable, signed policy bundles can be cached for offline evaluation where allowed; however, dynamic data—approval revocations, signer compromises, quarantines, change windows, target capacity—requires live queries. Separate **static policy bundles** from **dynamic evidence/context**.

### 25.2. Latency Must Not Justify Bypasses

If policy evaluation slows down, never add a "skip policy" button for general users. Optimize parallel checks, cache static bundles, and show progress; reserve emergency paths strictly for governed break-glass.

### 25.3. Partial Failures

If the vulnerability scanner goes down while provenance verification succeeds, report explicitly which gate is Unknown. Policy may block production or accept a scan snapshot within a documented freshness window—never lump mixed service outages into a fake <code>PolicyPassed</code>.

## 26. Concurrency and Race Conditions

Release governance faces concurrent shifts while requests wait:

- Artifact D gets quarantined while approval is Pending.
- Config P19 updates to P20 after an approver opens the screen.
- The change window closes before dispatch.
- Production target updates criticality/policy.
- Two approvers submit conflicting decisions.
- Two release requests compete to update desired state on the same target.
- An approval is revoked mid-CD-dispatch.

### 26.1. Revalidate Server-Side

Upon receiving approval, confirm the request remains active and its subject unchanged. Prior to dispatch, confirm approval validity and hard gates still pass—never trust a browser snapshot from minutes earlier.

### 26.2. Optimistic Concurrency

Attach <code>expectedPolicyRevision</code>, <code>expectedDeploymentRevision</code>, or ETags so decisions never rely on stale contexts. On conflict, return current revisions and require re-review rather than overwriting silently.

### 26.3. Decision Supersession

If D2 replaces D1 prior to deployment, mark D1's request <code>Superseded</code>. D1's approval never transfers to D2; each operation preserves distinct correlation and audit.

### 26.4. Revocation After Dispatch

Once rollout begins, revocation triggers explicit policy actions: halt next stage, pause canary, abort, roll back, or escalate incident. Never promise to "undo" an already applied operation magically.

## 27. Auditing, Evidence Retention, and Accountability

A standard investigation question asks: **"Who allowed this image into production, based on what data, under which policy?"**

Decision records must trace:

- Requester, component, tenant, and change reason.
- Artifact digest, source/build refs, and config revision.
- Evidence refs, subjects, issuers, and freshness.
- Policy ID/version and input snapshot/reference.
- All violations/warnings/requirements.
- Approvers, roles, decisions, reasons, and expiries.
- Native Git PR/commit or deployment operation.
- Admission decision, observed revision, and post-deploy outcomes.
- Exception/waiver refs, mitigations, and remediation tickets.
- Timestamps, correlation IDs, and actors for every transition.

### 27.1. Evidence Retention Differs from Artifact Retention

Artifact bytes may expire after a support window while audit/decision records persist longer under compliance/incident rules. Store immutable metadata and evidence refs needed for future explanation without storing raw secrets or sensitive logs unnecessarily.

### 27.2. Tamper Resistance

Audit stores need narrow write access, retention locks, and integrity protection. Track policy edits, approval revocations, and exception extensions; prohibit service owners from altering their own decision records.

### 27.3. Who May Read Audits?

Developers view reasons and evidence for owned services; approvers/security view decisions in scope; auditors access per policy. Since audits can reveal topologies, vulnerabilities, and identity metadata, restrict read access accordingly.

## 28. Metrics for Release Governance

| Metric | Definition | What to watch |
| --- | --- | --- |
| **Policy evaluation latency** | Request to decision | Policy engine performance |
| **Approval wait time** | Wait duration by approver role | Governance bottlenecks |
| **Release lead time** | Request to eligible/dispatch/Ready | End-to-end speed |
| **Policy denial rate by reason** | Block rate per code | Useful guardrails vs misconfiguration |
| **Need-evidence rate** | % of requests missing evidence | CI/template integration |
| **Approval rework rate** | Re-approvals due to scope/expiry | Request UX/quality |
| **Exception count and age** | Active waivers and their age | Exception debt |
| **Exception expiry violations** | Expired exceptions still used | Enforcement gaps |
| **Policy bypass incidents** | Deploys skirting release gates | Native enforcement |
| **False allow/false deny incidents** | Decisions violating policy intent | Policy accuracy |
| **Post-deploy gate failure rate** | Rollout/health failures post-eligibility | Release risk/quality |
| **Decision traceability coverage** | % of releases with complete subject/policy/actor/evidence | Auditability |
| **Approval load by team** | Requests per approver | Capacity/fairness |
| **Developer self-resolution rate** | % of denials fixed without tickets | DX |
| **Developer satisfaction** | Feedback on clarity/wait/appeals | Product value |

### 28.1. Do Not Optimize for High Approval Rates

Fast, frequent approvals do not prove strong governance. Pair wait times with **decision quality**, risk outcomes, policy bypasses, and post-deploy failures.

### 28.2. Do Not Optimize for Low Denial Rates

Denials often mean guardrails caught real risks; high denials caused by unclear docs or adapter bugs mean friction. Segment by reason code and remediation outcome.

### 28.3. Exception Debt

Track active waivers, median age, overdue expirations, missing owners, and stale remediation tickets. The goal is resolving root causes rather than normalizing waivers as standard release flow.

## 29. Runbooks: Common Governance Scenarios

### 29.1. Policy Returns Unknown

1. Identify policy revision and which gate returned Unknown.
2. Check source/verifier/approval API health and freshness.
3. Never default hard gates to Allow.
4. Retry/reconcile with backoff and operation ID.
5. For urgent production needs, use governed break-glass—never skip auditing.
6. Log impact, outage source, and recovery.

### 29.2. Approval Pending Too Long

1. Verify approver role and ownership mapping.
2. Check remaining change window/expiry.
3. Notify the designated approver/escalation route.
4. Use delegation only where policy allows.
5. Never promote the requester into their own approver.
6. If stale, expire/supersede rather than hanging indefinitely.

### 29.3. Approval Scope Mismatch

1. Compare approved digest/config/target against current request.
2. Identify whether config or artifact changed post-approval.
3. Open a fresh request/approval for the exact subject.
4. Never edit the old approval to fit a new payload.
5. Link correlation to the superseded request.

### 29.4. New Vulnerability Scan Blocks Approved Artifact

1. Verify finding, scanner DB/version, and subject digest.
2. Check if policy makes it non-waivable.
3. If hard deny, block new deploys; if running live, trigger security response.
4. Identify patches/mitigations.
5. If waivable, require owner, scope, expiry, and mitigation.
6. Re-evaluate release and record a new decision.

### 29.5. Native CD Blocks After IDP Allowed

1. Fetch native admission reason and policy version.
2. Diff policy mappings/inputs between IDP and backend.
3. Determine whether it is an enforcement gap or rule mismatch.
4. Never loop-retry or bypass native gates.
5. Align shared policies/bindings/adapters and add contract tests.
6. Improve developer diagnostics.

### 29.6. Approval Revoked Mid-Rollout

1. Inspect rollout stage and live revisions.
2. Apply policy action: pause, halt expansion, abort, or escalate incident.
3. Assess traffic impact and known-good revisions.
4. If rolling back, check artifact/config/data compatibility.
5. Log actor/reason/revocation time and runtime outcome.
6. Preserve prior approval history untouched.

## 30. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Single Approve button for all gates | Conflates approval with verification | Separate policy, approval, admission, post-deploy |
| Approval bound only to service name | Overly broad scope | Pin digest/config/target/change |
| Approvers self-approving requests | Breaks separation of duties | Risk-based SoD |
| Treating policy pass as approval | Skips governance | Independent approval gates |
| Treating approval as test pass | Bad evidence gets released | Evidence verification hard gates |
| Client sends <code>testsPassed=true</code> | Forged outcomes | Trusted evidence sources |
| Aggregate score hides hard violations | Critical defects slip through | Hard deny vs advisory |
| Policy engine down = Allow | Bypass during outages | Explicit per-gate fail modes |
| Unversioned duplicated policies | Portal/CD decisions diverge | Shared contracts/versions/conformance |
| Approvals with no expiry | Stale approvals reused forever | Validity and revalidation |
| Approvals omit config pinning | Config shifts post-approval | Subject-bound approvals |
| Waivers omit owner/expiry | Unbounded exception debt | Scoped exceptions/remediation |
| Unaudited break-glass | Emergencies become normal bypasses | Incident refs, expiry, post-review |
| Change windows enforced in UI only | Backends dispatch off-hours | Enforce at dispatch/admission |
| All findings waivable | Integrity risks ignored | Non-waivable policy classes |
| Portal Denies while native CD allows direct deploy | UI-only enforcement | Backend admission controls |
| Re-evaluating with stale evidence | Wrong decisions | Freshness/subject checks |
| Revoked approval fails to pause rollout | Decision lacks runtime teeth | Revocation action policies |
| Post-deploy failure marks build Failed | Corrupts history and ownership | Separate operation statuses |
| Not recording policy version | Unexplainable past decisions | Immutable decision records |
| Secrets inside audit logs | Data leakage | Redaction and metadata refs |
| Denials lack next actions | Ticket spikes, poor DX | Reason/owner/remediation links |
| Auto-approving all production releases | Loses risk governance | Explicit service-class policies |
| Measuring only approval speed | Encourages rubber-stamping | Decision quality + outcome metrics |

## 31. Contract Test Suite for Release Gates

| Test case | Expected outcome |
| --- | --- |
| Caller lacks production rights | Denied before dispatch |
| Missing artifact digest | Hard block |
| Digest mismatches provenance subject | Hard block |
| Untrusted builder identity | Blocked per supply-chain policy |
| Valid signature, revoked signer | Not Allowed |
| Missing required test report | NeedEvidence |
| Test report subject is D1, request uses D2 | Rejects mismatched evidence |
| Vulnerability scanner Unknown | Follows published fail mode; never auto-passes |
| Non-waivable finding present | Denied; normal waiver disallowed |
| Active waiver matches finding/digest/target | Applies strictly within scope |
| Expired waiver | Rejected |
| Requester self-approves when SoD forbids | Denied |
| Approver role invalid for target | Denied |
| Approval pins D+P19, request uses D+P20 | Scope mismatch/re-approval |
| Revoked approval | Blocks new dispatch |
| Expired approval | Expired/re-approve |
| Change window closes prior to dispatch | Re-evaluated/blocked |
| Policy version upgrades post-approval | Revalidated per contract |
| Config enables privileged mode outside allowlist | Config policy denied |
| Cross-tenant secret ref | Denied |
| Missing runtime registry pull rights | Admission/deploy blocked |
| Direct native CD call lacking decision ref | Backend denies |
| Client sends <code>policyPassed=true</code> | Field ignored/rejected |
| Policy service timeout | Unknown/blocked per gate |
| Duplicate approval webhook | No duplicate decision |
| Delayed approval event arrives after revocation | Never restores Approved |
| Concurrent release requests on same target | Concurrency conflict/queue |
| Canary post-deploy gate fails | Pauses/aborts per policy |
| Health Unknown | Never reports Ready |
| Audit record missing actor/policy version | Contract test fails |
| Exception lacks expiry/remediation | Rejected |
| Break-glass expires | Credential/permission revoked |
| Release Ready after rollback | Preserves older request/decision history |

### 31.1. Testing Policies Independently

Every rule needs unit/fixture tests covering:
- Pass.
- Hard deny.
- Need evidence.
- Require approval.
- Unknown/missing sources.
- Expired/revoked evidence.
- Wrong subject/target.
- Policy version migrations.
- Rule conflicts.
- Exception scope/expiry.

### 31.2. Testing Backend Enforcement

Invoke native Git/CD/admission paths using real principals in test environments to prove the portal is not the sole guardrail—covering direct deploys, post-approval PR edits, and payload mutations between validation and dispatch.

### 31.3. Testing Decision Reproducibility

With a fixed input snapshot and policy version, decisions must be reproducible or explainable. When dynamic inputs cannot be snapshotted, log sources and observation times so auditors understand bounds.

## 32. Practice Exercise: Designing the Release Gate for booking-api

**Context:** <code>team-rentals</code> owns <code>booking-api</code>. CI builds commit C into OCI digest D on a trusted builder; unit/contract tests pass; provenance and SBOM exist; a vulnerability scan flags one high-severity finding with no patch available yet. Staging ran D with config S and passed smoke tests. The developer wants to deploy D with config P to production during the change window. Production policy requires change-manager approval; security policy allows waiving the finding given mitigation, owner, and expiry.

### 32.1. Task A — Designing Policy Inputs

1. List inputs fetched from Git, CI, registry, verifier, scanner, catalog, config, and approval systems.
2. Mark which fields come from callers versus trusted sources.
3. Design subject bindings for test reports, provenance, signature, and SBOM.
4. Define scan freshness and policy revision.
5. Assign booking-api's risk class with rationale.

### 32.2. Task B — Decisions and Approvals

1. Write the initial policy decision while approval is Pending.
2. Distinguish hard-deny findings from waivable findings.
3. Write an exception record specifying mitigation, owner, target, digest, and expiry.
4. Assign permissions across requester, service owner, change manager, and security approver.
5. Define separation-of-duties rules for requests and approvals.
6. If config P changes post-approval, specify which deltas force re-evaluation/re-approval.
7. If the change window closes prior to dispatch, define system behavior.

### 32.3. Task C — Enforcement and Lifecycle

1. Design the GitOps or Deployment API path carrying the decision reference to the backend.
2. Specify native guardrails that must stay intact.
3. Define pre-deploy, admission, and post-deploy gates.
4. Specify fail modes when scanner or policy services are unavailable.
5. Handle approval revocation mid-canary.
6. Design the audit/decision record explaining the release.

### 32.4. Task D — Testing and Measurement

1. Write 10 tests covering wrong subjects, stale evidence, expired approvals, and waiver scopes.
2. Write a direct backend bypass test.
3. Select metrics for approval waits, policy denial clarity, and exception debt.
4. Design the portal screen showing developers which gate blocks them and who can resolve it.
5. Write a runbook when native CD Denies what the IDP Allowed.

### 32.5. Reference Answers

**Inputs:** D verified from registry; provenance/signature/SBOM bound to D; tests carry clear subjects; config P from authoritative revision; caller sends only intent/change reason. Findings come from scanner with timestamp/version.

**Decision:** if the finding is waivable, initial result may be <code>RequireSecurityException</code> or <code>RequireApproval</code>; if hard deny, block immediately. Change-manager approval stays independent from security waivers.

**Scope:** approvals pin D+P+production+change and validity. Changes to D/P/target trigger revalidation. Waivers bind strictly to the finding and expire.

**Enforcement:** IDP pre-checks give fast feedback; GitOps/CD/admission re-verify decision/subject and core policies at target boundaries. Post-deploy canary/SLOs act as a separate gate.

**Resilience:** unavailable policy/verifier services never pass hard gates. Emit Unknown, retry/reconcile, or apply governed break-glass.

**Metrics:** approval wait time by role, denial reason/remediation rate, stale evidence, exception age, and false-allow/bypass incidents.

## 33. Self-Check Questions

**Question 1.** Does a passing policy evaluation mean a production change is approved?  
**Answer:** No. Approval is a separate decision whenever required by policy.

**Question 2.** Can an approver turn an invalid signature into a valid one?  
**Answer:** No. Approvals never replace integrity/trust verification.

**Question 3.** Is an approval scoped simply to "booking-api production" sufficient?  
**Answer:** Usually no. Include artifact digest, config, target/change, and expiry.

**Question 4.** Can a test report for D1 be reused automatically for D2?  
**Answer:** No, unless policy and verifiable evidence prove matching subjects.

**Question 5.** When the policy engine is unavailable, should all requests Allow to preserve uptime?  
**Answer:** No. Follow per-gate/risk fail modes; hard integrity/authorization gates typically block.

**Question 6.** Can a requester self-approve production when policy requires separation of duties?  
**Answer:** No, unless governance defines a specific emergency exception rule.

**Question 7.** Does an approval stay valid after configuration revision changes?  
**Answer:** Not automatically. Check scope and revalidate.

**Question 8.** What happens if the change window closes after approval yet before dispatch?  
**Answer:** Apply policy at the configured evaluation point, typically rechecking near dispatch.

**Question 9.** Is a waiver with no expiration date good practice?  
**Answer:** No. It creates unmanaged risk debt.

**Question 10.** Can every vulnerability finding be waived?  
**Answer:** No. Policies must define non-waivable classes and approver authority.

**Question 11.** If the IDP portal Denies while native CD lets users deploy directly, are guardrails sufficient?  
**Answer:** No. Backend enforcement is missing.

**Question 12.** Does a merged Git PR mean the application is Ready?  
**Answer:** No. Sync, rollout, and post-deploy health remain.

**Question 13.** If approval is revoked mid-rollout, is deleting the approval record enough?  
**Answer:** No. Trigger policy actions for pause/abort/rollback/incidents.

**Question 14.** Can a low risk score override a digest mismatch?  
**Answer:** No. Hard integrity constraints cannot be averaged away by scores.

**Question 15.** Policy v5 Allowed, policy v6 Denies; should the old Allow persist forever?  
**Answer:** No. Re-evaluate/expire per contract and keep both decisions logged.

**Question 16.** Can an approver with a generic "Approver" role sign off on every environment?  
**Answer:** No. Roles need concrete scope/target/tenant boundaries.

**Question 17.** Should exceptions bind to an entire repository to avoid re-requesting?  
**Answer:** Only when policy permits that scope; by default bind strictly to finding, digest, component, target, and expiry.

**Question 18.** Does a post-deploy SLO failure turn the CI build result into Failed?  
**Answer:** No. It is a separate release/deployment outcome.

**Question 19.** Does Pending approval mean the current runtime is down?  
**Answer:** No. The new request is waiting while the current service may stay Healthy.

**Question 20.** Does an audit record only need "Approved" and a timestamp?  
**Answer:** No. Capture actor/role, subject, target, policy version, evidence, reason, and scope.

## 34. Release Governance Implementation Checklist

- [ ] Policy evaluation, approval, release eligibility, deployment admission, and post-deploy verification are separated.
- [ ] Release contract declares scope, inputs, rules, authority, enforcement, lifecycle, and diagnostics.
- [ ] Component/service criticality and data classification have authoritative owners.
- [ ] Artifacts pin digests and verify against registries.
- [ ] Provenance, signatures, SBOMs, and test reports bind to exact subjects.
- [ ] Evidence carries timestamps, freshness, and revocation semantics.
- [ ] Hard deny, approval-required, need-evidence, warning, and informational outcomes are separated.
- [ ] Policies are versioned, reviewed, tested, and produce reproducible decisions.
- [ ] Unknown/unavailable states define explicit per-gate fail modes.
- [ ] Approvals bind to digest/config/target/change/expiry.
- [ ] Role/tenant/environment scopes are enforced; separation of duties applies by risk.
- [ ] Change windows/freezes enforce at appropriate decision points.
- [ ] Exceptions record finding/scope/owner/mitigation/expiry/remediation.
- [ ] Break-glass includes incident references, scope, time limits, audits, and post-reviews.
- [ ] Policy revalidation triggers when artifacts, configs, targets, policies, or evidence change.
- [ ] GitOps/Deployment APIs preserve native branch protections, approvals, and admissions.
- [ ] Backends reject caller-supplied policy/approval Booleans.
- [ ] Deployment admission and post-deploy health gates preserve distinct semantics.
- [ ] Audits capture actor, decision, subject, policy version, evidence, and native operation.
- [ ] APIs support idempotency, concurrency control, expiry/revocation, and reason codes.
- [ ] Portal surfaces next actions and owners for every blocked condition.
- [ ] Contract tests cover direct bypasses, wrong subjects, stale evidence, SoD, and race conditions.
- [ ] Metrics track decision quality, wait times, exception debt, bypasses, and developer self-resolution.
- [ ] STEP 4 readback completion does not equal academic QA or live production policy enforcement.

## 35. Summary

**Setting approval gates, policy checks, and release conditions** means building an **explainable and enforceable decision system** across software delivery. Policy engines evaluate automated rules; approval authorities sign off on specific changes; the release service evaluates artifact/config eligibility; CD/admission gates execution; and runtimes/monitoring confirm post-deploy outcomes. Every layer must preserve exact subjects, scopes, owners, and authoritative sources.

A well-designed IDP tells developers why requests pass, block, or wait; tells approvers the exact digest/config/environment they authorize; tells platform teams which backends enforce guardrails; and gives auditors complete actor, policy version, evidence, and operation trails. **Approvals never replace verification, passing policies never replace required approvals, and accepted deployments never replace runtime Ready.**

When the service catalog supplies ownership and risk context, templates build policy-aware workflows, self-service APIs check permissions and evidence, GitOps/CD/admission maintain native enforcement, exceptions carry expiries and audits, and the platform tracks decision quality alongside developer experience, the **Internal Developer Platform operates as a trustworthy internal product**. Releases move faster because requirements are clear and self-serviceable—and risk stays controlled because every decision rests on evidence and accountability.
