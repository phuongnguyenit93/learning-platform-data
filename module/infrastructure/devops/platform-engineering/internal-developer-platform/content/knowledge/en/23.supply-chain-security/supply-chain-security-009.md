# Separating Automated Checks from Accountable Risk Acceptance Decisions

## 1. A Green Pipeline Does Not Mean Risk Was Properly Accepted

A team wants to deploy a payments service through an Internal Developer Platform (IDP). The pipeline passes: unit tests succeed, image scanning reports zero critical findings, signatures validate, provenance matches the source commit, and the policy engine returns allow. Yet a new advisory just dropped for a transitive dependency. The scanner feed has not updated yet; the package sits inside the image, and whether external requests can reach that code path remains unclear. The service owner wants to deploy immediately ahead of a deadline.

In another case, a scanner flags a high vulnerability, yet the package lives solely inside a build-time test tool stripped from the final runtime image. The security team holds evidence of limited scope, while platform policy mandates review before production. Looking blindly at scanner scores blocks a safe release unnecessarily; dismissing the finding on a hunch ("probably unreachable") accepts risk without evidence or authority.

Both situations show why two distinct activities must be separated:

- **Automated checks** gather and verify evidence, evaluate defined rules, detect drift, and enforce mandatory requirements.
- **Risk acceptance decisions** weigh residual risk in concrete context, evaluate business impact, and decide whether to proceed by an authorized accountable human.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP lets developers self-create services, provision resources, and deploy via *golden paths*. Service catalogs, templates, self-service APIs, build pipelines, policy engines, and deployment controllers collaborate to eliminate manual toil. Yet self-service speed stays safe only when supply chain decisions carry explicit owners and accountability.

**Central principle:** automation can prove a condition was checked and enforce approved policies; it cannot self-create authority to accept residual risk. Authorized humans must decide in-scope exceptions grounded in evidence, impact, mitigations, expirations, and recorded accountability.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish automated checks, policy decisions, risk assessments, risk acceptance, exceptions, and waivers.
2. Identify which conditions must hard-block and which can route to review.
3. Evaluate evidence quality, freshness, completeness, and subject binding.
4. Design unambiguous policy outcomes: pass, block, review, unknown, and exception.
5. Conduct risk assessments covering exploitability, exposure, impact, privilege, blast radius, and uncertainty.
6. Partition roles among assessors, approvers, and enforcers.
7. Manage exceptions with narrow scopes, mitigations, expirations, and re-evaluation.
8. Integrate decisions cleanly into golden paths, CI/CD, and production deployments.
9. Maintain audit trails and measure both check effectiveness and decision quality.
10. Handle emergency releases while preserving accountability and traceability.

## 2. Concepts That Must Be Kept Separate

Many organizations use "approved" loosely for scan results, policy evaluations, security reviews, and management sign-offs. Audits then cannot tell who actually decided what.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Automated check** | Machine-executed verification per rule/tool | Verifying signatures, digests, SBOMs, or dependency scans |
| **Finding** | Observation/alert emitted by a tool | Package version matches an advisory |
| **Evidence** | Data supporting a conclusion | Digest-bound SBOM, provenance, scan output |
| **Policy evaluation** | Applying configured rules to evidence/context | Blocking images lacking mandatory provenance |
| **Risk assessment** | Analyzing likelihood, impact, exposure, and uncertainty | Checking whether a vulnerability is reachable from ingress |
| **Risk treatment** | Choosing to reduce, avoid, transfer, or accept risk | Patching, disabling features, restricting egress |
| **Risk acceptance** | Authorized decision accepting residual risk within scope/duration | Letting a staging service run an unpatched dependency temporarily |
| **Exception** | Controlled workflow permitting deviation from a waivable policy | Granting extra window to upgrade a runtime |
| **Waiver** | Another term for an exemption; requires scope, authority, and expiry | Exempting one specific check for a fixed period |
| **Attestation** | Statement with identified issuer/subject/evidence | Builder attesting an artifact came from a source revision |
| **Approval** | Decision by an authorized actor inside a workflow | Security approver granting an exception |

A passing tool check means only that **the check passed under its rules, data, and timestamp**. It does not prove zero other risks exist, nor replace residual risk acceptance.

## 3. Three Decision Layers in a Golden Path

A golden path should separate three questions:

1. **Is evidence trustworthy and sufficient?** What is the artifact digest? Who built it? Which source revision? Do SBOM/provenance/signatures match the subject?
2. **Does policy permit this action?** Are any hard gates, entitlements, environment rules, or risk thresholds violated?
3. **Is remaining residual risk accepted?** Who holds authority to decide? What are the scope, mitigations, and expiration?

~~~mermaid
flowchart TD
    Request["Developer request / release candidate"] --> Evidence["Collect and verify evidence"]
    Evidence --> Policy["Automated policy evaluation"]
    Policy --> Outcome{"Policy outcome"}
    Outcome -->|PASS| Gate["Continue standard release gate"]
    Outcome -->|BLOCK| Stop["Deny and explain required remediation"]
    Outcome -->|REVIEW| Assess["Risk assessment with context"]
    Outcome -->|UNKNOWN| Investigate["Collect missing or stale evidence"]
    Assess --> Authority["Authorized risk decision"]
    Authority -->|Reject| Stop
    Authority -->|Accept with conditions| Exception["Scoped, time-bound exception"]
    Authority -->|Accept| Gate
    Exception --> Gate
    Gate --> Deploy["Deploy exact approved digest"]
    Deploy --> Observe["Observe runtime and re-evaluate"]
~~~

Machines handle repeatable, verifiable, rule-driven checks. Authorized humans handle judgment calls, trade-offs, and residual risk acceptance. Deployment controllers still enforce outcomes and exact artifact identities.

## 4. Why Automated Checks Cannot Decide Every Risk Alone

Inspection tools operate within narrow scopes and assumptions. A scanner knows package versions yet rarely knows if a service has public ingress, high data classification, or production privileges. Policy engines enforce thresholds using only supplied context. Feeds can lag behind newly disclosed advisories.

### Common Limitations

- **Coverage:** tools miss hidden packages, runtime downloads, or generated artifacts.
- **Freshness:** advisory feeds, SBOMs, inventories, or revocation lists can go stale.
- **Context:** scanners miss full business criticality, tenant boundaries, data sensitivity, and exposure.
- **Reachability:** static analysis cannot reliably prove whether code paths execute dynamically.
- **False positives:** rules can trigger on configs inapplicable to the platform/setup.
- **False negatives:** tools can miss packages, malware logic, or exploit paths.
- **Identity:** evidence may come from a suspect builder/issuer.
- **Scope:** staging results do not transfer to production.
- **Time:** state at scan time can diverge from deployment time.
- **Trade-offs:** accepting residual risk demands someone accountable for consequences.

### Implications

Never translate "zero findings" into "zero risk." Equally, never treat every finding as proven compromise. Record **what tools checked, what they could not check, when, for which subject, and with what confidence**.

## 5. What Should Be Automated

Automation excels on explicit, reproducible checks over structured data.

| Area | Well-Suited Automated Checks |
| --- | --- |
| Artifact identity | Digests, media types, immutable references |
| Signatures | Signatures, certificate chains, signer identities, revocation status |
| Provenance | Subject digests, source repos/revisions, builders, invocations |
| SBOMs | Subject binding, schemas, coverage metadata, dependency inventories |
| Vulnerabilities | Advisory matches, affected ranges, known-exploit signals |
| Malware | Engine/ruleset-versioned scans against policy thresholds |
| Build policy | Builder identities, isolated runners, required workflows |
| Dependency policy | Pinning, approved registries, license policies |
| IaC/Kubernetes | Resource policies, IAM scopes, host access, public exposure |
| Templates | Source integrity, generated output scans, action references |
| Deployments | Exact digests, target environments, admission requirements |
| Exception lifecycle | Scopes, approver roles, expirations, review dates, statuses |
| Audits | Recording actors, evidence refs, policy versions, and decisions |

Also automate gathering context, suggesting owners, opening remediation PRs, and sending deadline reminders. These cut toil without surrendering risk acceptance authority.

## 6. What Requires Accountable Human Decisions

These calls require authorized humans grasping full context:

- Should we accept residual risk for a vulnerability lacking a fixed version?
- May a production release proceed when an evidence source is temporarily unavailable?
- Which workarounds work without introducing worse risks elsewhere?
- Can we accept slower migration due to compatibility/data constraints?
- Can narrowing scope/environment contain impact sufficiently?
- Must we halt releases or disable capabilities despite business continuity impact?
- Who bears responsibility if reachability/exposure assumptions prove wrong?
- When must an exception be re-reviewed or revoked?

Decision-makers must inspect evidence and uncertainty, act within approved risk appetite, and own scope/duration. Clicking an "approve" button in UI does not make the clicker the right authority.

## 7. Hard Gates, Review Gates, and Waivable Requirements

Not every policy should have an override button. Classify controls before building workflows.

| Control Type | Behavior | Examples |
| --- | --- | --- |
| **Hard gate** | Always blocks; no standard exception allowed | Digest revoked due to confirmed compromise |
| **Mandatory control** | Reopened solely under dedicated emergency authority if org policy permits | Trust root compromise, confirmed malware |
| **Review gate** | Pauses for contextual and authorized review | High vulnerability with unclear reachability |
| **Waivable requirement** | Eligible for exception with scope, mitigation, and expiry | Runtime upgrade needing a maintenance window |
| **Advisory signal** | Warns/suggests; non-blocking | Newer package version available with zero security findings |

### Hard Gate Examples

- Artifact digest is revoked.
- Signature invalid or signer untrusted under policy.
- Provenance subject mismatches deployed artifact.
- Artifact confirmed malicious/compromised.
- Deployment target lacks valid authorization.
- Required approval missing or actor lacks required role.
- Artifact identity indeterminable on a mandatory control.

Exceptions must never turn hard gates into passes. If policies support emergency overrides, implement them as **distinct control paths** with pre-defined authority, scope, duration, audits, and compensating controls.

## 8. Policy Outcomes Need More Precision Than PASS/FAIL

A simple pass/fail boolean fails to capture evidence health and governance states.

| Outcome | Meaning | Action |
| --- | --- | --- |
| **PASS** | Evidence sufficient and policy satisfied | Advance to next gate |
| **BLOCK** | Mandatory control violated | Halt; proceed only after remediation or valid emergency flow |
| **REVIEW** | Requires risk assessment/approval | Hold operation pending |
| **UNKNOWN** | Missing, stale, or unverifiable evidence/context | Re-collect; never treat as pass |
| **EXCEPTION** | Valid, active, properly scoped exception exists | Proceed under documented conditions/monitoring |
| **EXPIRED** | Exception expired | Return to policy evaluation; block or review |
| **REVOKED** | Trust/approval withdrawn | Halt artifact/decision usage |
| **NOT_APPLICABLE** | Rule inapplicable under verified context | Record rationale and evidence |

UNKNOWN does not mean technical failure, yet provides zero basis to authorize a release. Safe behavior depends on criticality and policy; on mandatory controls, UNKNOWN keeps gates closed until evidence arrives.

## 9. Evidence Contracts: Decisions Are Only as Good as Subject Binding

Scan outputs must identify exactly what they checked. Attaching image A's SBOM to image B, or binding provenance to a mutable tag, leads policies to wrong decisions.

### Essential Evidence Record Fields

- Evidence ID and evidence type.
- Subject type and immutable digest.
- Source repository/revision or component identity.
- Issuer/builder/scanner identity.
- Tool name/version and policy/ruleset version.
- CreatedAt, observedAt, and expiry/freshness policy.
- Results/findings and severity mappings.
- Scope: environment, architecture, platform, tenant.
- Signature/attestation verification outcomes.
- Raw evidence references and integrity hashes.
- Confidence, coverage, and known limitations.

### Subject Binding

- SBOMs must bind to the evaluated artifact digest.
- Provenance subjects must match the exact digest.
- Scan results must state digest/image layers/package snapshots.
- Approvals must bind to artifact, target, action, and policy version.
- Exceptions must bind to explicit component/digest or bounded version ranges.
- Runtime observations must bind to actual image/process identities.

Evidence lacking strong subject binding should be treated as incomplete/unknown.

## 10. Evidence Freshness and Completeness

Evidence valid at creation can grow stale before deployment.

### Stale Evidence Examples

- Vulnerability scans ran prior to an image rebuild.
- Signature checks used trust bundles predating a revocation.
- SBOMs reflect source dependency graphs instead of final bundles.
- Runtime inventory shows old versions due to offline agents.
- Policy evaluation ran against superseded policy bundles.
- Approvals tied to tags whose underlying digests shifted.

### Freshness Policies

Define per evidence type:

- Signatures/provenance: re-verify whenever artifact identity or trust state changes.
- Vulnerabilities/malware: re-evaluate when advisory feeds or artifact digests change.
- SBOMs: require exact subject digests and release-aligned generation times.
- Runtime inventory: require observation timestamps within allowed windows.
- Approvals/exceptions: enforce bounded lifetimes and targets.
- Policy bundles: record version/digest active at decision time.

Never apply one blanket TTL across all evidence types. Vulnerability feeds update frequently; provenance bound to immutable digests follows a different lifecycle.

## 11. Verifying Signatures and Trust Roots

Signatures prove content was signed by an identity under a trust model. They do not guarantee good source code, clean builders, or zero vulnerabilities.

### Automated Signature Checks

- Parse signatures/attestations in supported formats.
- Verify cryptographic signatures.
- Validate certificate chains or key identities.
- Check issuers, subjects, audiences, and trust policies.
- Check validity/revocation status per trust model.
- Bind signer identities to allowed repositories/workflows/environments.
- Bind subject digests to evaluated artifacts.
- Record verifier versions and trust bundle versions.

### What Signatures Never Prove

- Source revisions were properly reviewed.
- Builders were uncompromised.
- Dependencies hold zero malware.
- Runtime configs are safe.
- The exact deployed bytes match what was signed (without deploy-time re-check).
- Authorized approvers accepted residual risk.

Signature verification is therefore an essential automated check inside the evidence chain, never a substitute for provenance reviews, vulnerability assessments, or risk acceptance.

## 12. Provenance and SBOMs: Checking Origin Without Inferring Quality

Provenance describes how an artifact was built; SBOMs list components detected inside it. Both clarify origins and contents, yet carry scope limits.

### Provenance Checks

- Are source repositories and revisions allowlisted?
- Do builder identities belong to trusted build services?
- Did build invocations use governed workflows?
- Do subject digests match final artifacts?
- Were external parameters/dependencies recorded?
- Do attestation issuers remain trusted?
- Did source/builders change between approval and build?

### SBOM Checks

- Do SBOMs satisfy supported formats/schemas?
- Do subject digests match artifacts?
- Are package identities/versions/licenses present?
- Are tool/versions and generation timestamps clear?
- Are coverage/omissions disclosed?
- Does the dependency graph include direct/transitive edges?
- Do components match active advisories and policies?

Valid SBOMs do not mean safe dependencies. Valid provenance does not mean zero undiscovered builder risks. Risk assessments must weigh both evidence quality and its limits.

## 13. Risk Assessment: Evaluating Context, Not Severity Scores Alone

Risk assessments answer: if a threat materializes, how likely is it in this deployment and what are the consequences?

### Assessment Factors

- **Exploitability:** do exploits exist, are prerequisites simple, is exploitation active?
- **Reachability:** can requests, events, builds, or user actions invoke the vulnerable path?
- **Exposure:** public ingress, partner networks, internal-only, or isolated builds?
- **Privilege:** can the component read secrets, deploy, write catalog entries, or alter IAM?
- **Data impact:** which data can be read/modified/deleted?
- **Blast radius:** single service, single tenant, or shared control plane?
- **Compensating controls:** are egress limits, disabled features, authz, or isolation enforced?
- **Uncertainty:** are inventories, runtime observations, or advisories incomplete/stale?
- **Business impact:** downtime, data loss, compliance, customer trust, recovery cost.
- **Change risk:** could patching/migrating trigger outages or data corruption?

### Never Sum Scores Mechanically

Scoring aids sorting and triage, yet must never hide critical conditions. Signer compromises, confirmed malware, or active exploitation can trip hard gates regardless of low composite scores.

## 14. Severity, Risk, and Business Criticality

Three commonly conflated concepts:

- **Severity** measures technical seriousness of a flaw/finding under a scoring scale.
- **Risk** expresses likelihood and impact within a concrete context.
- **Business criticality** captures consequences if the service/capability fails or is compromised.

For instance, a high-severity CVE inside an offline tool on an isolated runner carries far different risk than the identical CVE inside a public-facing plugin holding secret-read access. Conversely, a medium-severity flaw in an internal plugin with org-wide catalog write permissions can trigger huge blast radius.

### Illustrative Table

| Finding | Context | Handling |
| --- | --- | --- |
| High CVSS, package in undeployed test image only | Zero runtime consumers; build plane still needs review | Open update task for builder/toolchain; do not mislabel as production exposure |
| Medium severity, shared control-plane plugin | Broad privileges, multi-tenant, external repo inputs | Risk may be high; immediate review/mitigation |
| High severity, missing digest-bound SBOM | Cannot determine whether artifact is affected | UNKNOWN; gather inventory, never conclude safe |
| Advisory with in-the-wild exploit, public ingress | Reachable and exposed | Critical treatment per policy |
| Vendor/VEX-backed false positive | Context rules out affected config | Reviewer verifies rationale, stores evidence and policy result |

## 15. Risk Appetite and Hard Limits Must Be Pre-Approved

Risk appetite defines the level and types of risk an organization accepts within a scope. Define it before incidents/releases occur, never inventing rules ad hoc as teams rush to ship.

### What Policies/Risk Appetite Should Specify

- Which controls are non-waivable.
- Acceptable risk tiers across development, staging, and production.
- Authority holders per tier and asset type.
- Maximum residual risk by data classification/service criticality.
- Mandatory baseline mitigations.
- Maximum exception durations and review cadences.
- When security, privacy, legal, compliance, or business owners must sign off.
- Emergency authority and its limits.
- Conditions unacceptable regardless of urgent business deadlines.

### Hard Limit Examples

- Never deploy revoked or confirmed-compromised artifacts.
- Never admit artifacts lacking identifiable digests when exact identity is mandatory.
- Never skip authorization or required approvals.
- Never let compromised signer/builder identities self-attest their own artifacts.
- Never use exceptions to legitimize known-exposed credentials.
- Never treat UNKNOWN as PASS on critical controls.

Risk appetite must be owner-approved and versioned. Team/service owners can decide within delegated authority, never unilaterally expanding platform-wide risk appetite.

## 16. Scoped Acceptance Authority Matrix

Decision authority should scale with impact and blast radius.

| Scope | Example Accountable Roles | Conditions |
| --- | --- | --- |
| Personal development | Team lead/service owner per policy | Zero production data/secrets; narrow scope |
| Single service staging | Service owner and security delegate | Verified mitigations, tests, and expiry |
| Single service production | Service owner + tiered security/risk approver | Explicit impact, recorded residual risk |
| Shared IDP control plane | Platform owner + security leadership | Multi-team/tenant blast radius; independent review |
| Signing/build trust roots | Designated security/platform authority | Key governance, provenance, and artifact scope |
| Sensitive/regulated data | Data/business owner and risk/compliance role | Regulatory/policy compliance |
| Cross-platform emergency | Incident commander under delegated emergency authority | Short duration, audited, post-incident review |

This matrix is a reference model. Bind roles explicitly to identity groups, policies, and formal delegations—never infer authority from chat titles or tickets.

## 17. Separation of Duties: Requesters Never Self-Approve Their Own Risk

When the same actor can request exceptions, self-approve, and deploy, risk acceptance collapses into rubber-stamping.

### Role Separation

- **Requester:** supplies rationale, scope, evidence, and mitigation plans.
- **Service owner:** confirms business impact, consumers, and operability.
- **Security/risk reviewer:** evaluates threats, residual risk, hard limits, and policies.
- **Approver:** decides within delegated authority.
- **Policy engine:** enforces decisions and conditions.
- **Deployment controller:** deploys only exact allowed artifacts/targets.
- **Auditor/reviewer:** inspects decisions and evidence independently.

### Controls

- Requesters never self-approve their own exceptions.
- Maintainers never self-attest publisher/builder identities when suspect.
- Approvers hold active, policy-defined roles.
- Production approvals bind exact targets and digests.
- Approvers cannot alter evidence post-decision.
- Emergency approvers are pre-designated, never created ad hoc mid-incident.
- In small teams where full separation is infeasible, apply compensating peer reviews and independent post-audits.

## 18. Risk Acceptance and Exception Workflows

Accountable decisions demand traceable workflows—never accept chat messages and flip policy flags manually.

### Workflow Steps

1. **Request:** requester specifies finding/policy, artifact, target, business need, and deadline.
2. **Evidence:** attaches exact digest, scans/provenance/SBOMs, scope, and timestamps.
3. **Assessment:** evaluates likelihood, impact, exploitability, exposure, uncertainty, and residual risk.
4. **Treatment:** documents patches, workarounds, isolation, disabled features, or why remediation waits.
5. **Review:** service owner, security/risk, and relevant roles inspect.
6. **Decision:** approver accepts, rejects, or requests more info within authority.
7. **Conditions:** binds mitigations, monitoring, expiry, review dates, and owners.
8. **Enforcement:** policy engine emits scoped decision tokens/records.
9. **Observation:** deployment/runtime monitors active conditions and statuses.
10. **Expiry/reassessment:** re-evaluates on expiry or context changes; never auto-renews.

### Questions Every Request Must Answer

- Which risk/finding requires acceptance?
- Which exact artifact/component/digest?
- Which service, tenant, environment, and action?
- Who is the accountable owner?
- Why can remediation not run now?
- What business impact occurs if denied?
- Which mitigations are enforced and evidenced?
- What residual risk remains?
- When must patching/removal complete?
- Who holds approval authority?

## 19. Exceptions Must Be Narrowly Scoped and Time-Bound

Platform-wide exceptions hide localized problems in single services. Confine exemptions strictly to the needed object.

### Scoping Dimensions

- Component/package identity and version/digest.
- Artifact subject digest.
- Service/repository/tenant.
- Environment (dev, staging, production).
- Action (build, test, deploy, runtime).
- Exact policy/rule ID.
- Region/cluster if distinct.
- Effective start time and expiry.
- Consumer identity or workload principal.

Avoid wildcards whenever exact consumers are known. If version ranges are unavoidable, keep ranges tight and explain why digests are infeasible.

### Time-Bound Exceptions

- Explicit start and expiration timestamps.
- Lifetimes proportional to risk tier.
- Reminders/escalations prior to expiry.
- Automatic fallback to policy evaluation upon expiry.
- Zero automatic renewals.
- Renewals require fresh evidence/context and fresh approval.
- Immediate revocation when threats/evidence shift.

Exceptions are temporary decisions; they never turn components into trusted or findings into fixed.

## 20. Mitigations and Compensating Controls Must Be Verified

Promising "we will watch it" is not a mitigation. Every control must specify which exploit path it blocks and how enforcement is verified.

| Mitigation | What Must Be Proven |
| --- | --- |
| Disable vulnerable feature | Feature flag enforced across all instances/replicas |
| Restrict ingress | Network policies/gateways block disallowed origins |
| Restrict egress | Destination policies enforced at runtimes/runners |
| Reduce privileges | Actual effective IAM/RBAC scopes narrowed |
| Isolate workers | Zero out-of-scope host mounts/secrets/network paths |
| Pin fixed transitive version | Final artifact carries exact resolved version |
| Disable plugin hook | Loaders/workers do not invoke that hook |
| Enhanced monitoring | Signals, owners, thresholds, and response paths verified active |

### Mitigation Record

- Risk/finding and exploit path.
- Control, configuration, and enforcement point.
- Target consumers/environments.
- Verification tests/telemetry.
- Owner and start date.
- Residual risk.
- Expiration and removal criteria.
- Final remediation action.

Never accept mitigations based on desired config alone. Require observed state or test proof showing active enforcement.

## 21. Exceptions Never Bypass Independent Controls

A vulnerability exception never waives signatures, provenance, authorization, or data policies.

For example, a team gets extra time to upgrade an unpatched dependency. Their artifact still needs an exact digest, valid source/builder provenance, trusted signer, and valid deployment authorization. The exception governs only the stated vulnerability rule.

### Rule Composition

- Every exception names exact rule IDs.
- Policy engines keep evaluating all other rules.
- Hard gates continue blocking.
- Exceptions never override identity/authorization.
- Exceptions never alter risk appetite.
- Exceptions never transfer to different artifacts sharing the same service name.
- When policy bundles update, exceptions re-evaluate under new semantics.

**Narrow exceptions keep decisions precise.** Never use global skips, ignore-alls, or disabled scanners to work around single findings.

## 22. Policy-as-Code: Machines Enforce Approved Policies

Policy engines must return deterministic outcomes from versioned evidence/context. Authoring policies and accepting risks are separate activities.

### Policy Lifecycle

1. Policy owners define controls and risk appetite.
2. Policies are versioned, reviewed, and tested.
3. Unit tests validate allow/deny/boundary cases.
4. Policy bundles are signed and published.
5. Environments pull approved policy versions.
6. Evaluations record policy digests/versions and evidence refs.
7. Policy updates run canary/shadow evaluations where suitable.
8. Policy rollbacks stay controlled, never restoring known-dangerous rules.

### Illustrative Rule Example

~~~yaml
policy:
  id: production-artifact-trust
  version: "4.2"
  target: deployment
  rules:
    - id: artifact-digest-required
      outcome: BLOCK
      when: subject.digest == null
    - id: revoked-artifact
      outcome: BLOCK
      when: trust.revoked == true
    - id: provenance-required
      outcome: BLOCK
      when: provenance.verified != true
    - id: vulnerability-review
      outcome: REVIEW
      when: vulnerability.high_count > 0
    - id: approved-exception
      outcome: EXCEPTION
      when: exception.valid_for_exact_subject_and_target == true
~~~

This is pseudoconfiguration, not syntax for a specific policy engine. Real rules need fail-safe semantics, schema validation, test coverage, and protected authoring permissions.

### Never Let Requesters Edit Policies

- Policy sources live in repos/control planes managed by policy owners.
- Requesters cannot adjust thresholds to force releases through.
- Exceptions never alter policy bundles; they produce decision records checked by rules.
- Policy versions record into evaluation and deployment audits.
- Policy engines never self-approve exceptions merely from PR comments or labels.

## 23. Decisions Must Bind to Exact Artifacts and Deployment Targets

Approval for version 2.4 must not authorize deploying arbitrary bytes carrying that tag. Approvals must bind immutable subjects and contexts.

### Approval Binding

- Artifact digest.
- Component/source revision.
- Target service/tenant/environment.
- Permitted action (promote/deploy/run).
- Policy version/digest.
- Evidence bundle digest/reference.
- Exception/decision ID.
- Approver identity/role.
- Decision timestamp and expiration.
- Conditions/mitigations.

Rebuilding changes the digest and demands re-evaluating evidence and approvals. Moving targets from staging to production demands policies/authorities matching the new target.

### Preventing TOCTOU

Between evaluation and deployment, artifact tags, policies, trust roots, or runtime contexts can shift. Deployment gates must:

- Resolve tags to digests prior to evaluation.
- Re-check exact digests immediately before pull/deploy.
- Revalidate trust revocations and policy versions.
- Confirm exceptions remain unexpired.
- Bind operations to decision IDs and subject digests.
- Reject if any material input shifted.

## 24. Integrating Into CI/CD and IDP Self-Service

Developers should see statuses and next steps directly inside golden paths. Risk acceptance should flow through governed workflows, never side channels.

### Reference Flow

~~~mermaid
flowchart TD
    PR["Pull request / build request"] --> Build["Build in isolated runner"]
    Build --> Evidence["SBOM / provenance / signature / scans"]
    Evidence --> Verify["Verify evidence and subject digest"]
    Verify --> Eval["Policy engine"]
    Eval -->|PASS| Release["Release candidate"]
    Eval -->|BLOCK| Fix["Explain remediation and block"]
    Eval -->|UNKNOWN| Refresh["Refresh evidence / inventory"]
    Eval -->|REVIEW| Risk["Risk assessment"]
    Risk --> Decision{"Authorized decision"}
    Decision -->|Reject| Fix
    Decision -->|Accept with conditions| Record["Create scoped exception"]
    Decision -->|Accept| Record
    Record --> Gate["Re-evaluate all remaining controls"]
    Gate --> Deploy["Deploy exact digest"]
    Deploy --> Runtime["Runtime verification and monitoring"]
~~~

### Portal/API/CLI Behavior

- Display policy results, evidence freshness, and reason codes.
- Distinguish blocked, review pending, and unknown.
- Initiate risk acceptance requests with resolved artifacts/targets.
- Expose approve actions solely to authorized roles.
- Display expirations and conditions post-approval.
- Update operation states whenever evidence/policies shift.
- Reject client-submitted `approved=true` trying to bypass backends.
- APIs, CLI, GitOps, and portal share identical policy/authorization semantics.

## 25. Emergency Releases: Rapid Decisions with Retained Accountability

Production outages may require hotfixes while a check lags or a scanner feed is unavailable. Design emergency processes beforehand.

### Emergency Decision Record

- Incident/change ID and emergency justification.
- Artifact digest, source revision, and target.
- Controls/evidence unmet or unavailable.
- Known risks and uncertainties.
- Active enforced mitigations/containment.
- Decision-maker and delegated emergency authority.
- Start time, expiration, and next review.
- Mandatory post-deployment checks.
- Rollback/forward-fix/disable strategies.
- Accountable monitoring owner.

### Minimum Safeguards

- Never drop identity/authorization checks.
- Never admit revoked or confirmed-compromised artifacts.
- Exact digests must still be identified.
- Scope tightly to the required incident/service.
- Authorized human decides.
- Full audits and mandatory retrospective reviews.
- Return to standard policy or fresh review once emergency windows end.

Emergency approvals never turn hard gates into soft gates. When emergency overrides exist for specific controls, policies must define which controls, who holds authority, conditions, and limits.

## 26. Rejecting, Requesting More Evidence, and Accepting with Conditions

Healthy workflows need richer outcomes than "approved/rejected."

| Decision | When Used | Next Action |
| --- | --- | --- |
| **Accept** | Residual risk within authority/risk appetite | Enforce exact decision and monitoring |
| **Accept with conditions** | Safe to proceed if mitigations/expirations hold | Emit exception and re-check conditions |
| **Reject** | Risk exceeds appetite or non-waivable control | Block and require remediation |
| **Need more evidence** | Insufficient data to conclude | Hold pending; request scans/inventories/context |
| **Defer** | Unable to decide yet, non-emergency | Keep gate closed; schedule review date |
| **Escalate** | Exceeds reviewer's authority | Route to higher risk owner |
| **Revoke** | New evidence/context invalidates prior decision | Withdraw approval/exception and halt next steps |

Approvers must feel empowered to reject without pressure to click allow. "Need more evidence" is a valid outcome whenever uncertainty runs high.

## 27. Decision Records: Storing Enough Context for Future Audits

Risk acceptance must never be a bare "approved" line. Records must show who decided, what they decided, on which evidence, and under which conditions.

### Illustrative Decision Record

~~~yaml
apiVersion: risk.idp.example.internal/v1
kind: RiskAcceptance
metadata:
  decisionId: RA-2026-0184
spec:
  subject:
    service: payments-api
    artifactDigest: "sha256:REPLACE_WITH_EXACT_DIGEST"
    sourceRevision: "git:REPLACE_WITH_COMMIT"
  target:
    environment: staging
    action: deploy
  policy:
    id: vulnerability-high-review
    version: "4.2"
  risk:
    finding: "ADV-EXAMPLE-2026"
    assessment: "Reachability is restricted by an enforced feature flag"
    residualRisk: medium
    uncertainty: medium
  treatment:
    mitigations:
      - "Feature flag disabled"
      - "Ingress restricted to test network"
    remediationDue: "2026-12-10"
  decision:
    outcome: ACCEPT_WITH_CONDITIONS
    approver: security-risk-approver
    approvedAt: "2026-12-01T10:00:00Z"
    expiresAt: "2026-12-03T10:00:00Z"
  accountability:
    requester: team-payments
    riskOwner: payments-service-owner
    reviewer: platform-security
  evidence:
    - "evidence://scan/EXAMPLE"
    - "evidence://runtime-config/EXAMPLE"
~~~

Hypothetical schema, identities, and digests only. Real systems must verify approver roles, bind subjects/targets, protect records from tampering, and govern read access.

### Records Must Be Immutable Post-Decision

If rationale, scopes, or mitigations change, issue a fresh revision/decision. Never silently edit historical records. Every revocation, renewal, and reassessment logs actor, timestamp, and reason.

## 28. Policy Evaluation Must Be Deterministic and Reproducible

A decision issued today must remain explainable months later. Persist exact policy versions, evidence versions, and contexts used.

### Evaluation Record

- Evaluation ID and operation ID.
- Artifact digest and target.
- Policy bundle digest/version.
- Rule IDs and individual outcomes.
- Evidence IDs, issuers, and timestamps.
- Context attributes evaluated.
- Exception/approval references where applicable.
- Final decision outcome and reason codes.
- Evaluation timestamp, engine version, and trace/correlation IDs.

### Determinism and Replay

- Identical policy, evidence, and context snapshots yield identical results.
- Policy engines never query live mutable context without capturing snapshot/references.
- Rule ordering/composition semantics are explicit.
- Conflicting outcomes follow clear precedence.
- Re-evaluation after policy updates emits new records.
- Audit replays never trigger side effects.
- Replays never overwrite historical issued decisions.

When policies consume external feeds like advisory databases or revocation lists, log versions/references and observation timestamps to explain why later evaluations differ.

## 29. Approval UX: What Must Approvers See Before Deciding?

An approval screen showing only Accept/Reject buttons turns risk acceptance into ceremony. Present evidence and uncertainty in decision-supporting order.

### Decision View

- Artifact name, exact digest, source revision, and target environment.
- Finding/policy rule and why the gate routed to REVIEW.
- Severity, exploitability, reachability, exposure, and impact.
- Business criticality and blast radius.
- Evidence sources, freshness, coverage, and known limits.
- Active mitigations and enforcement proof.
- Residual risk and uncertainty.
- Treatment options and consequences of rejection.
- Requester, service owner, risk owner, and approver role.
- Exception scope, expiration, remediation deadline, and monitoring plan.

### Required UX Behaviors

- Display hard-gate BLOCKs clearly without standard override buttons.
- Display UNKNOWN clearly when evidence is missing or stale.
- Allow requesting additional evidence or escalating.
- Require substantive rationale text, never just picking a canned label.
- Highlight when scopes touch production/shared control planes.
- Surface conflicts of interest or self-approval restrictions.
- Show related exception history and prior decisions.
- Post-approval, show conditions and expirations prominently to requesters/owners.

Never pre-select Accept. Never paint green badges or percentage scores suggesting certainty when evidence is missing.

## 30. Audit Trails: Logging Both Decisions and Enforcement

Risk acceptances matter only if policy engines and deployment controllers enforce them accurately.

### Audit Events

- Request created/updated.
- Evidence attached/verified/rejected.
- Risk assessment submitted.
- Reviewer requested more info.
- Decision accepted/rejected/escalated.
- Exception issued/renewed/expired/revoked.
- Policy evaluation results.
- Deployments allowed/denied.
- Runtime observations and condition checks.
- Re-evaluations after evidence/policy shifts.

### Audit Fields

- Actor identity and role.
- Timestamp and source channel.
- Decision/evaluation/operation IDs.
- Subject digest, service, and target.
- Policy/rule versions.
- Evidence references and hashes.
- Outcomes/reasons/rationales.
- Conditions, expirations, and remediation owners.
- Enforcement points and results.

Never write raw secrets, tokens, or full sensitive payloads into audits. Use access-controlled references/hashes. Protect logs from alteration/deletion by requesters and approvers; retain per policy.

## 31. Guardrails for Bots, AI Assistants, and Automation

Bots excel at aggregating evidence, clustering findings, suggesting mitigations, and drafting requests. They must never assume risk acceptance authority absent explicitly designed and governed delegated rules.

### What Bots May Do

- Collect scans/provenance/SBOMs and cross-check digests.
- Deduplicate findings and link consumers.
- Suggest owners and deadlines per policy.
- Open PRs bumping dependencies or patching templates.
- Summarize evidence/uncertainties with explicit citations/references.
- Send reminders for expiring exceptions.
- Trigger policy re-evaluation when evidence changes.
- Draft risk assessments for authorized human review.

### What Bots Must Never Do Alone

- Never self-approve production or shared-control-plane exceptions.
- Never downgrade hard gates to review/pass.
- Never edit risk appetites or thresholds.
- Never mint authorized identities/roles.
- Never auto-renew exceptions.
- Never flip UNKNOWN to PASS.
- Never confirm mitigations from desired configs alone.
- Never close risk items before runtime verification.

If an organization permits auto-accepting ultra-low risks, formalize it as a pre-approved **delegated policy decision** with tight scopes/thresholds, audits, and monitoring—never conflate it with an autonomous AI agent making judgment calls.

## 32. Anti-Patterns to Eliminate

- Treating a passing scanner as overall release safety.
- Treating zero findings as zero risk.
- Letting one CVSS score decide production allow/deny alone.
- Showing approvers only package names without digests/targets.
- Issuing platform-wide exceptions because one service needed time.
- Granting waivers without expirations or with auto-renewals.
- Allowing requesters to self-approve requests.
- Letting policy engines trust PR "approved" labels without verifying authority.
- Letting stale evidence authorize fresh deployments.
- Reusing staging approvals in production.
- Rebuilding artifacts while reusing approvals from old digests.
- Letting vulnerability exceptions bypass signatures/provenance/authz.
- Running emergency releases lacking owners or retrospective reviews.
- Accepting unverified mitigations lacking tests/telemetry.
- Deploying unversioned or untested policy changes.
- Auditing only final verdicts while dropping rationales/evidence.
- Letting bots accept residual risks just to turn pipelines green.
- Adding universal override buttons onto hard gates for any role.
- Measuring only closed finding counts while ignoring runtime fixes and exception age.

### Replacing with Explicit Controls

| Anti-Pattern | Proper Practice |
| --- | --- |
| One green badge | Display per-check statuses, policy outcome, and evidence freshness |
| Global waivers | Exceptions bound to exact subjects, targets, rules, and expirations |
| Approving via chat | Workflows enforcing roles, rationales, and audits |
| Auto-accepting all scan results | Contextual risk reviews under delegated authority |
| Ignoring findings | Documented false-positive rationales or owned treatments |
| Unbounded emergencies | Bounded emergency authorities with post-reviews |
| Tag-based approvals | Digest- and target-bound approvals |
| Immortal exceptions | Automatic expirations and reassessments |

## 33. Scenario A: Unpatched Vulnerability in a Production Dependency

**Context:** an API service depends on a library with a high advisory lacking a fixed release. The service receives Internet traffic, yet the vulnerable parser runs solely behind a disabled import feature flag. The team needs to ship an unrelated change in the same release.

### Automated Checks

- Identify exact image digest and SBOM subject.
- Match package/version against advisory and confirm affected range.
- Verify provenance, signer, and builder identity.
- Check feature flag/configs across all production replicas.
- Verify ingress/authorization and egress restrictions.
- Run tests proving the feature stays unreachable while the flag is disabled.
- Confirm telemetry alerts if the flag turns back on.

### Assessment and Decision

The service owner documents business need and delay impact. Security reviewers verify mitigations, residual risk, and uncertainty. An approver with delegated authority grants a short-lived exception strictly for that exact digest/service/production target, conditioned on keeping the flag disabled and meeting a dependency-upgrade deadline.

### Post-Decision

The policy engine keeps enforcing signatures, provenance, authorization, and all hard gates. Runtime monitors the feature flag and dependency version. If the flag flips on, advisories shift, or the exception expires, gates return to REVIEW/BLOCK per policy.

**Lesson:** findings can be conditionally accepted when policies permit and mitigations carry proof; scanners never make that call themselves.

## 34. Scenario B: Scanner Reports False Positive in Build-Only Component

**Context:** a scanner flags a high vulnerability inside a package present only in the build image. The final runtime image excludes it. The team wants to mark it false positive so releases stay unblocked.

### Automated Checks

- Inspect build-image and final-image SBOMs separately.
- Verify final image digest and deployment manifests.
- Inspect package paths and stages inside the multi-stage build.
- Verify the package is never copied/vendored into runtime layers.
- Scan the final artifact and reconcile layer inventories.
- Record tool/versions, rules/advisories, and evidence refs.

### Assessment

Reviewers verify runtime images exclude the package, yet separately assess build-runner exposure and whether the package executes during build jobs. While absent from runtime images, it still carries build-plane risk if executed during builds.

### Outcome

Mark the runtime finding `NOT_APPLICABLE` with rationale/evidence, while opening a remediation task for the build image. Never apply a blanket waiver skipping vulnerability scans across images.

**Lesson:** context alters risk and applicability, yet requires proving exclusion from the evaluated subject and assessing the build environment independently.

## 35. Scenario C: Compromised Signer

**Context:** a shared signing key across releases is leaked. A production artifact carries a valid signature, yet whether attackers built it is uncertain.

### Automated Checks

- Verify signatures cryptographically.
- Match signer identity against revocation records.
- Query all artifacts signed within the compromise window.
- Link signers, provenance, builders, digests, and deployment consumers.
- Block affected artifacts at admission/deploy gates.

### Decision Boundary

This hits a hard gate under trust policy. Service owners cannot accept residual risk via standard exceptions. Security/platform authorities handle revocations, identify known-good artifacts, and run clean rebuilds. Emergency authority applies solely per dedicated policy, never turning a compromised key's signature into trusted proof.

**Lesson:** some conditions cannot be "risk-accepted" via waivers; trust chains must be restored first.

## 36. Scenario D: Emergency Release During an Evidence Feed Outage

**Context:** a production outage demands a hotfix. The advisory service is temporarily unreachable; fresh scans lack updated vulnerability data. The artifact still carries valid digest, provenance, signature, and builder evidence.

### Assessment

- Identify which check is unavailable and when feeds last updated.
- Check cache/feed freshness policies and known critical advisories.
- Assess service criticality, exposure, and change impact.
- Maintain hard gates: exact digest, trusted signer, provenance, and authorization.
- Define extra mitigations and post-deployment checks.

### Decision

The incident commander approves only within pre-defined emergency authority, tightly scoped to the service/target, short-lived, with a monitoring owner and post-incident review. If policy mandates live feeds for production with no emergency path allowed, deployment remains blocked.

**Lesson:** design emergency paths ahead of time; never use emergencies to invent new privileges or delete hard gates arbitrarily.

## 37. SLAs and Lifecycle of a Risk Decision

Risk decisions need response deadlines and explicit statuses; otherwise review queues grow unbounded.

### Suggested States

- **Draft:** requester assembling evidence.
- **Submitted:** submitted and awaiting triage.
- **Needs evidence:** missing data or stale evidence.
- **Under review:** reviewer evaluating.
- **Escalated:** exceeds delegated authority.
- **Accepted:** permitted under scope/conditions.
- **Rejected:** denied; remediation required.
- **Expired:** expired and inactive.
- **Revoked:** withdrawn due to altered context/evidence.
- **Closed:** remediation finished or exception cleanly ended with evidence.

### Illustrative SLAs

| Tier | Acknowledge | Decision/Handling Path |
| --- | --- | --- |
| Emergency | Per on-call incident process | Temporary decision under emergency authority; mandatory retrospective |
| Critical | Within on-call hours | Prioritize containment and senior risk owners |
| High | Within 1 business day | Expedited review, tight remediation deadline |
| Medium | Within 3–5 business days | Standard security/platform review cadence |
| Low | Per governance cycle | Track in owned backlog |

Milestones are examples; set SLAs matching risk appetite and staffing. Decision SLAs never relax evidence or authority standards.

### Escalations

- No approver within SLA: route to backup role.
- Approver absent: apply registered delegation.
- Exceeds authority: escalate to higher risk owner.
- Expired: policy engine re-blocks/re-reviews.
- Threat shifts: reopen decision immediately without awaiting review schedules.

## 38. Metrics: Measuring Both Automation Quality and Decision Quality

Measuring only closed findings encourages rubber-stamping dismissals or issuing waivers. Track check effectiveness, evidence quality, governance, and runtime outcomes separately.

| Metric | How to Measure | Meaning |
| --- | --- | --- |
| Automated check coverage | % of artifacts/releases carrying required checks | Are there pipeline blind spots? |
| Evidence subject-binding rate | % of evidence bound to exact digests/targets | Do results match real artifacts? |
| Evidence freshness | % of evidence within freshness windows | Are stale inputs used? |
| UNKNOWN rate | % of evaluations lacking evidence/context | Where are inventory/tooling gaps? |
| False-positive confirmation rate | Findings confirmed inapplicable by reviewers | Do rules/scanners need tuning? |
| Review queue age | Time from submission to decision | Are workflows bottlenecking delivery? |
| Risk acceptance rate | % of REVIEW items accepted/rejected/escalated | Does policy fit risk appetite? |
| Exception age | Age of active exceptions | Is temporary risk lingering? |
| Expired exception count | Overdue unhandled exceptions | Is lifecycle enforcement working? |
| Self-approval violations | Requests blocked for conflicts of interest | Is separation of duties enforced? |
| Decision reversal rate | Decisions revoked/reopened on fresh evidence | Did assessments miss context? |
| Hard-gate bypass attempts | Denied bypass attempts | Signs of delivery pressure or control gaps? |
| Runtime condition compliance | % of accepted exceptions keeping mitigations intact | Are conditions enforced? |
| Time to remediate post-acceptance | Approval to fixed deployment | Do exceptions drive actual fixes? |
| Audit completeness | % of decisions carrying rationales/evidence/owners/expiries | Can decisions be reconstructed? |
| Developer wait time | Delays awaiting reviews/evidence | Is DX improving? |

### Read Metrics Carefully

- Low exception rates can be healthy—or signal developers dodging workflows.
- High UNKNOWN rates may point to inventory gaps, not weak scanners.
- Fast review times backed by weak evidence are failure, not success.
- High acceptance rates can show broad risk appetite or overly permissive approvers.
- Pair expired exception counts with enforcement checks: expired exceptions still deploying signal control failure.
- Optimizing developer wait time must never erode hard gates or authority.

## 39. Acceptance Tests for Automation vs. Risk Acceptance Boundaries

| Scenario | Expected Outcome |
| --- | --- |
| Invalid signature | BLOCK; no standard exception allowed |
| Revoked digest | BLOCK at admission/deploy gates |
| Provenance subject mismatches digest | BLOCK or UNKNOWN per mandatory policy |
| Stale/unbound SBOM | UNKNOWN; require fresh evidence |
| Potentially reachable high vulnerability | REVIEW and risk assessment |
| Vulnerability inside build-only package | Assessed on build plane separately; no false runtime exposure |
| Advisory feed unavailable | UNKNOWN; enforce defined freshness/emergency policy |
| VEX/evidence-backed false positive | Reviewer verifies, rationale stored |
| Requester self-approves request | Denied for separation-of-duties |
| Exception lacks expiration | Request rejected |
| Exception uses platform-wide wildcard | Rejected or narrowed scope demanded |
| Vulnerability exception tries skipping signature check | Hard gate still BLOCKS |
| Exception expires | EXPIRED; policy re-evaluates |
| Evidence/context changes post-approval | Decision revoked or re-evaluated |
| Artifact rebuilt with new digest | Old approval inapplicable |
| Target shifts staging to production | Fresh policy and authority evaluation |
| Policy bundle updates | Fresh evaluation while preserving decision history |
| Bot adds `approved` label | Never treated as risk acceptance |
| Bot drafts risk assessment | Awaits authorized human review |
| Emergency request lacks delegated authority | BLOCK/escalate |
| Mitigation declared yet unverified | Never accept-with-conditions |
| Runtime condition violated | Exception revoked/expired and action halted per policy |
| Risk exceeds delegated authority | Escalated to appropriate risk owner |
| Decision record lacks rationale | Rejected or more info requested |
| Deployment uses mutable tag | Digest resolved and re-checked prior to deploy |
| Exception renewed | Fresh evidence/context/approval required |
| Approver conflict of interest | Routed to independent approver |
| UNKNOWN on critical control | Never auto-PASS |
| Non-waivable control exposes global override | Policy tests fail |
| Approval bound to wrong service/tenant | Enforcement denies scope mismatch |

### Given–When–Then

**Given** a scanner reports PASS yet the SBOM does not bind to the deployed digest, **when** the release gate runs, **then** the outcome is UNKNOWN/BLOCK per criticality and demands exact-subject evidence.

**Given** a high vulnerability with verified mitigations, **when** a requester opens a risk acceptance request, **then** the workflow demands assessment, authorized approver, exact scope, and expiration before the policy engine emits an exception.

**Given** an artifact revoked due to signer compromise, **when** a service owner submits an exception, **then** the hard gate rejects standard exceptions and routes to incident/recovery workflows.

**Given** a staging approval, **when** the same artifact is submitted for production deployment, **then** the target mismatch invalidates the old approval and policy re-evaluates.

**Given** an expired exception, **when** the deployment controller re-evaluates, **then** the stale decision no longer allows deployment and triggers remediation/escalation.

**Given** a bot generates a risk assessment, **when** submitted, **then** the bot acts strictly as requester/drafter and an independent authorized approver must still decide.

**Given** the policy engine returns REVIEW, **when** an approver picks Accept with conditions, **then** the decision record captures mitigations, owner, expiration, remediation due date, and enforces at runtime.

## 40. Checklist Before Permitting Risk Acceptance

- [ ] Automated checks and risk acceptance are modeled as separate stages.
- [ ] Every check has explicit scope, tool/version, evidence, and freshness policy.
- [ ] Evidence binds exact artifact digest, source revision, and target.
- [ ] Signatures/provenance/SBOMs verify against trust policies.
- [ ] Hard gates, review gates, and waivable requirements are pre-classified.
- [ ] UNKNOWN never defaults to PASS.
- [ ] Risk assessments cover exploitability, reachability, exposure, privileges, data, blast radius, and uncertainty.
- [ ] Severity scores never unilaterally approve/deny production.
- [ ] Risk appetite and non-waivable controls are approved and versioned.
- [ ] Delegated authorities map cleanly to explicit identity groups/roles.
- [ ] Requesters cannot self-approve their own requests.
- [ ] Approvers see full context, evidence, mitigations, and residual risk.
- [ ] Exceptions bind exact components/digests, services, targets, actions, and rule IDs.
- [ ] Exceptions include rationale, owner, start time, expiry, and remediation deadline.
- [ ] Mitigations carry enforcement/test/telemetry proof.
- [ ] Exceptions never bypass independent controls.
- [ ] Policy engines support PASS/BLOCK/REVIEW/UNKNOWN/EXCEPTION/EXPIRED/REVOKED outcomes.
- [ ] Policy bundles are versioned, reviewed, tested, and signed.
- [ ] Decisions bind exact artifacts, targets, policy versions, and evidence bundles.
- [ ] TOCTOU is prevented via pre-pull/pre-deploy re-checks.
- [ ] Staging approvals never carry over to production.
- [ ] Bots/AI produce drafts/suggestions only, outside separately approved delegated automation.
- [ ] Emergency authority is pre-defined with scope and retrospective reviews.
- [ ] Decisions/evaluations/enforcements maintain complete audit trails.
- [ ] Expirations/revocations auto-enforce across CI/CD and runtimes.
- [ ] Workflows support requesting more evidence, rejecting, deferring, and escalating.
- [ ] Metrics track check coverage, evidence freshness, review queue age, exception age, and runtime compliance.
- [ ] Acceptance tests verify hard gates, exceptions, scope mismatches, and stale evidence.
- [ ] Developers see clear reason codes and next steps inside golden paths.

## 41. Rollout Roadmap Inside an Internal Developer Platform

### Phase 1 — Standardize Terminology and Control Inventory

List scanners, signature/provenance verifiers, SBOM generators, policy engines, approval workflows, and deployment gates. For each control, document purpose, subject, evidence, freshness, outcomes, and owner.

### Phase 2 — Classify Hard Gates and Review Gates

Security/platform owners establish non-waivable controls, risk appetite, thresholds, and delegated authorities. Confirm zero global overrides or unmonitored bypasses exist.

### Phase 3 — Standardize Evidence Contracts

Embed digests, issuers, tool versions, timestamps, scopes, coverage, and limitations into evidence records. Enforce exact subject binding across artifacts, approvals, and runtime observations.

### Phase 4 — Build Risk Acceptance Workflows

Implement request, assessment, review, decision, exception, expiration, and revocation states. Wire roles/identities, separation of duties, audits, and escalations.

### Phase 5 — Enforce in CI/CD and Runtime

Policy engines emit outcomes; deployment controllers validate exact digests, targets, decision IDs, and active conditions. Re-evaluate whenever evidence, policies, or runtime contexts change.

### Phase 6 — Measure and Improve

Monitor UNKNOWNs, false positives, review queues, exception ages, decision reversals, runtime condition compliance, and developer wait times. Use data to sharpen tooling, policies, and DX.

## 42. Conclusion

**Separating automated checks from accountable risk acceptance decisions** enables an Internal Developer Platform to keep self-service fast while preserving accountability. Scanners, signature verifiers, provenance checkers, SBOM analyzers, and policy engines gather evidence, flag deviations, and enforce approved rules. Yet their outputs always carry scope, timestamps, coverage limits, and uncertainty; passing checks never guarantee zero risk, just as findings do not automatically establish business impact.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, automated checks must emit clear outcomes bound to exact artifacts/targets. Hard gates enforce unconditionally; UNKNOWN handles freshness/criticality honestly; REVIEW routes to contextual risk assessments with accountable owners and authorized approvers. Risk acceptance holds validity only with documented rationale, residual risk, verified mitigations, narrow scopes, expirations, and audits. Policy engines enforce decisions; they never conjure authority for requesters or bots.

A strong golden path explains why releases block, what evidence is missing, who can review, and how to remediate next. Whenever risk is conditionally accepted, runtimes keep monitoring and withdraw decisions if contexts change. **Automation to inspect and enforce; authorized humans to bear accountability for residual risk; audits to prove both fulfilled their roles**—that is the bedrock of trustworthy supply chain security.
