# Managing Exceptions with Rationale, Expiration, and Ownership

In the `DEVSECOPS_PIPELINE_SECURITY` module, baselines and policies establish the minimum requirements for pipelines to build, sign, publish, or deploy. However, real-world situations occasionally prevent full compliance: a scanner may not yet support a package format, a legacy runner may await replacement, a dependency may lack a compatible patch, or an urgent release may require a temporary control substitute. Handling these situations by skipping gates, editing workflows directly, or noting them informally in tickets causes organizations to lose visibility into accepted risks, accountable owners, and remediation deadlines.

A **policy exception** is a controlled decision permitting a specific target to temporarily deviate from a defined requirement. Exceptions require a rationale, narrow scope, risk assessment, compensating controls, accountable owner, independent approver, and expiration date. Upon expiration or changed conditions, the exception must be closed, revoked, or re-evaluated via a new decision.

Exceptions never replace baselines and never grant pipeline privileges on their own. They permit only the documented deviation within the approved scope while all other requirements remain enforced. For example, an exception temporarily accepting an assessed SCA finding does not exempt an artifact from digest verification, provenance, signer checks, or deployment permissions.

## 1. When Are Exceptions Necessary?

Exceptions may be warranted when a control requirement cannot yet be satisfied within a narrow scope, backed by sound justification and a remediation plan. Common scenarios:

- A scanner reports a verified false positive, yet rules or databases cannot safely express the suppression.
- A dependency has an assessed vulnerability with no application- or platform-compatible patch available yet.
- A legacy runner or toolchain requires a controlled transition period.
- A legacy pipeline lacks new-standard provenance/SBOM support and has an active migration plan.
- A release must address an incident while a non-essential control experiences a technical outage.
- An architectural characteristic makes a specific control inapplicable, proven via risk assessment.

Never grant exceptions simply because:

- A team dislikes fixing issues or lacks a remediation owner.
- A gate slows releases without an impact assessment.
- A finding is difficult or has not been triaged yet.
- A workflow is misconfigured or missing evidence due to rollout errors.
- A requester wants broader credentials for operational convenience.
- A pipeline succeeded previously and the team wants to preserve the status quo.

Before requesting an exception, evaluate whether you can fix the issue directly, adopt a safe configuration, use a compatible tool, isolate workloads, or split pipelines to keep the control intact. Exceptions are conditional choices when alternatives are infeasible within required timelines.

## 2. Distinguishing Exceptions, False Positives, Risk Acceptance, and Break-Glass

These concepts are related but distinct:

| Concept | Meaning | Governance Requirement |
|---|---|---|
| False positive | Tool reports a finding, yet evidence shows it is not an actual issue | Technical verification, evidence, owner, and re-checkable suppression rules |
| Policy exception | Permits a specific deviation from a control within a defined scope and timeframe | Rationale, risk assessment, compensating controls, owner, approver, and expiry |
| Risk acceptance | Authorized role accepts residual risk post-assessment | Formal decision, scope, impact, accountable owner, and review date |
| Break-glass | Emergency procedure to handle incidents or prevent severe impact | Conditional activation, temporary privileges, immediate audit, and post-review |
| Permanent waiver | Decision altering a baseline or marking a control long-term inapplicable | Formal baseline/policy change, proper-level review, never disguised as a short-term exception |

False positives require proof that a finding does not apply; they are not a way to accept real vulnerabilities. Risk acceptance records who accepts residual risk. Exceptions specify exactly which control is relaxed or substituted. Break-glass is an emergency response mechanism and must never bypass routine processes.

If a control genuinely does not apply to an architecture, update the baseline or record an approved `NOT_APPLICABLE` status with justification. Never renew exceptions indefinitely to mask an outdated design.

## 3. Controls That Must Not Be Arbitrarily Waived

Certain requirements protect trust boundaries and release integrity. Organizations must explicitly define controls ineligible for standard exceptions. Examples:

- Never pass production secrets to pipelines executing untrusted pull-request/fork code.
- Never use artifacts without verified digests as inputs to production deployments.
- Never skip verifying caller identity or credential origin.
- Never allow unauthorized pipelines to alter policies, audit logs, or trust roots.
- Never accept invalid signatures/provenance or revoked signers.
- Never execute arbitrary scripts from untrusted artifacts inside production-privileged jobs.
- Never write secret values, private keys, or bearer tokens into logs/evidence.

The non-waivable list must be approved by security governance and wired into the policy engine. If an incident forces action outside standard bounds, use a dedicated break-glass flow recording authority, scope, and post-review; never use routine exceptions to legitimize skipping trust verification.

## 4. Principles for Designing Safe Exceptions

A valid exception must satisfy all of the following simultaneously:

1. **Specific:** identifies an exact control, pipeline, job, repository, artifact, environment, or resource.
2. **Justified:** explains why the control cannot be met, backed by evidence.
3. **Assessed:** documents likelihood, impact, exposure, and residual risk.
4. **Compensated:** applies interim controls reducing risk during the exception window.
5. **Owned:** assigns a person or team accountable for remediation and status updates.
6. **Approved:** authorized by an approver independent of the requester and matched to risk level.
7. **Time-bound:** specifies start date, expiration date, and review cadence.
8. **Auditable:** retains the decision, evidence, policy version, and change history.
9. **Revocable:** defines early-stop triggers and path back to baseline.

If any mandatory element is missing, the exception status must remain `DRAFT`, `IN_REVIEW`, or `REJECTED`, never approved. A ticket assigned to an engineer without a risk-acceptance decision does not constitute an exception.

## 5. Scoping Exceptions

Scopes must remain narrow enough to avoid affecting unrelated pipelines or environments. Every scope field requires stable identifiers and verified sources.

Common required fields:

- `control_id`: control or rule being waived/deferred.
- `repository_id`/`project_id`: exact project identifier, not merely display name.
- `workflow_id` and workflow revision/digest: exact workflow covered.
- `job_name` or capability: relevant build, scan, publish, signing, or deploy step.
- `source_ref`/commit SHA: specific branch/tag or source revision if needed.
- `artifact_digest`: specific artifact if release-scoped.
- `environment`: test, staging, or production.
- `resource_scope`: specific service, namespace, account, registry, or resource.
- `finding_id`/dependency identity: relevant finding or package/version.
- `policy_version`: policy currently enforced.

Avoid wildcards such as `all-repositories`, `all-branches`, `all-runners`, or `all-production` absent dedicated org-wide governance. Branch names mutate; when exceptions bind to specific releases, prefer commit SHAs and artifact digests.

### Scope Must Be Re-Checked When Pipelines Change

Whenever workflow revisions, source commits, artifact digests, runner pools, dependency versions, or target environments change, the policy engine must evaluate whether the exception still applies. Never inherit exceptions automatically into new releases simply because pipeline names match.

## 6. Required Rationale and Evidence

The rationale must explain both the deviation and why remediation cannot occur immediately. Descriptions like "urgent deploy," "scanner broken," or "legacy system" are insufficient.

A strong rationale answers:

- Which control is unmet?
- What specific technical condition causes the deviation?
- Which alternatives were attempted and why were they unsuitable?
- What is the impact of withholding release versus continuing as-is?
- What evidence confirms the scope and risk level?
- Who owns the system and who will remediate?
- When can remediation be completed?

Evidence may include scanner reports, package advisories, compatibility tests, architecture diagrams, runner inventories, redacted error logs, vendor notices, change records, or reproduction tests. Bind evidence to timestamps, sources, versions, and immutable references where available.

Never place secrets, tokens, private keys, or customer data inside exception records. If evidence contains sensitive data, store it in controlled vaults and place only references and digests in the record.

## 7. Assessing Residual Risk

Assessments must capture the risk created or retained by the exception, not merely the original finding's severity.

Factors to evaluate:

- **Likelihood:** probability of exploitation or incident under real conditions.
- **Impact:** effect on confidentiality, integrity, availability, data, and users.
- **Exposure:** public/private network placement, access rights, pipeline reachability, and isolation level.
- **Exploitability:** known exploits, special preconditions, or prior elevated access needed.
- **Reachability:** whether the dependency or code path is actually executed in the artifact/runtime.
- **Privilege:** whether the pipeline/job holds secrets, signing identities, registry write, or production access.
- **Blast radius:** number of affected services, repositories, tenants, environments, and artifacts.
- **Detectability:** availability of logs, alerts, runtime protections, and response capabilities.
- **Duration:** how long the exception remains valid and how many releases may rely on it.

Do not add or multiply arbitrary risk scores via ad-hoc formulas and treat the result as authoritative. Follow an organization-approved risk methodology, recording assumptions and tiering rationale. For vulnerabilities, treat CVSS/EPSS or advisories as inputs alongside real-world exploitability and exposure.

## 8. Compensating Controls

Compensating controls are temporary measures reducing risk while the primary control remains unmet. They require owners, verification methods, and durations matching the exception.

Examples:

| Unmet Primary Control | Compensating Controls to Consider |
|---|---|
| Scanner lacks dependency format support | Secondary tool scan, verified manual inventory, and package allowlisting |
| Dependency lacks compatible patch | Disable vulnerable feature, restrict networking, add runtime monitoring, and schedule upgrade |
| Runner cannot migrate to new image yet | Dedicated subnet, strip production rights, restrict repos/jobs, and increase host monitoring |
| Automated SBOM unavailable | Generate inventory with independent tool, verify package locks, and store report per artifact digest |
| New gate produces false positives lacking suppression rule | Review each finding, retain evidence, and require pre-release approval |
| Legacy pipeline lacks automated deploy approvals | Use independent change management, two-person confirmation, and release/digest records |

Compensating controls must genuinely mitigate the risk of the missing control. Adding a dashboard does not replace runner isolation; adding a ticket does not replace approval; increasing logging does not replace revoking an exposed secret.

### Verifying Compensating Control Effectiveness

Record check methods, outcomes, cadence, and owners. If a compensating control is disabled, fails, or becomes invalid, transition the exception to re-evaluation and halt affected actions if required.

## 9. Owners and Approvers

Owners and approvers hold distinct responsibilities:

- **Requester:** states the need and supplies evidence.
- **Exception owner:** tracks risk, operates compensating controls, and completes remediation.
- **Technical owner:** confirms technical impact, exploitability, and remediation plan.
- **Security approver:** evaluates residual risk and authorizes exceptions within authority.
- **Service/business owner:** accepts service or business impact when required by policy.
- **Policy administrator:** records/publishes exceptions in governance systems without making risk decisions.
- **Auditor:** inspects evidence and history without editing records.

Requesters must not self-approve their own exceptions. Exceptions touching production, signing, IAM, or secret access require independent, appropriately authorized approvers. Organizations may mandate dual approval for high risks or multi-service impacts.

Owners must be reachable, accountable individuals or teams—not project names, vendors, or unmonitored mailboxes. When owners change teams or services transfer, formally hand over and update records.

## 10. Duration, Review, and Renewal

Exceptions require an explicit `expires_at`. Durations follow organizational policy and risk severity; higher risks demand shorter durations and more frequent reviews.

Typical lifecycle:

1. Request creates a record in `DRAFT`.
2. Owner and technical owner attach evidence/risk assessment.
3. Security approver evaluates and marks `APPROVED` or `REJECTED`.
4. Policy registry publishes the versioned, scoped exception.
5. Enforcement systems verify status and expiry before each covered action.
6. Owner updates remediation and evidence during reviews.
7. Prior to expiry, owner closes, requests renewal, or transitions to a new remediation plan.
8. Once the control is restored, close the exception with confirming evidence.

Never auto-renew exceptions. Renewals are fresh decisions requiring updated rationale, risk assessments, compensating controls, progress updates, and approvals. If an owner fails to respond before expiry, the exception lapses per policy and the pipeline returns to non-compliant status.

### Expiry Notifications Do Not Replace Enforcement

Pre-expiry alerts help owners prepare, yet policy engines must enforce expiry against trusted clocks independently. Even if schedulers or email notifications fail, exceptions must expire on time.

## 11. Exception Lifecycle States

Use a state machine to prevent ambiguous records:

| State | Meaning | Pipeline Covered by Exception? |
|---|---|---|
| `DRAFT` | Being drafted, not submitted | No |
| `IN_REVIEW` | Under evaluation | No |
| `APPROVED` | Approved, pending start date or active | Only when conditions hold within validity window |
| `REJECTED` | Denied | No |
| `SUSPENDED` | Paused while compensating controls or scope require verification | No, until reviewed and reactivated per policy |
| `EXPIRED` | Past expiration date | No |
| `REVOKED` | Cancelled early | No |
| `CLOSED` | Control restored or resolved | No longer needed |
| `SUPERSEDED` | Replaced by a newer record | Only the new record if valid |

Never check `APPROVED` alone while ignoring `effective_from`, `expires_at`, scope, and compensating controls. An `APPROVED` record before its effective timestamp must not apply. `UNKNOWN` state or unreachable authority sources must fail closed for privileged actions.

## 12. Designing Schema-Bound Exception Records

Exception records must be machine-verifiable, not free-form ticket prose.

Example YAML:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicyException
metadata:
  id: EXC-2026-0042
  title: Temporary waiver for legacy dependency scan format
  created_at: "2026-12-14T10:00:00Z"
spec:
  control_id: SCA-REQUIRED
  scope:
    repository_id: "repo-184"
    workflow_id: "release-build"
    environment: staging
    dependency:
      name: "legacy-parser"
      version: "2.4.1"
  rationale:
    summary: "Current scanner cannot parse the package metadata format."
    evidence_refs:
      - "evidence://security/EXC-2026-0042/report-1"
  risk:
    rating: medium
    impact: "Potentially vulnerable dependency remains in the staging artifact."
    assumptions:
      - "The affected parser feature is disabled in this deployment."
  compensating_controls:
    - id: network-egress-restriction
      owner: "team-payments"
      verification: "weekly-policy-check"
  ownership:
    requester: "user:release-owner"
    owner: "team-payments"
    approvers:
      - "user:security-approver"
  lifecycle:
    status: APPROVED
    effective_from: "2026-12-14T12:00:00Z"
    expires_at: "2027-01-14T12:00:00Z"
    remediation_ticket: "SEC-1842"
    review_interval_days: 7
```

This is an illustrative example, not a formal schema. Production systems must validate `rating`, identities, evidence references, timestamps, and scopes against schemas; approvers must come from authoritative approval services rather than requester-supplied lists. Records require signatures or integrity protection at publication. Never embed secrets or tokens.

### Never Let YAML Self-Certify Approval

A `status: APPROVED` field inside a file does not prove authorization. The policy engine must verify approval events or signatures from an authoritative source, confirming actor, timestamp, scope, and approved digest. Reject mismatches between file and approval record.

## 13. Risk Tiering and Approval Authorities

Organizations must define approval matrices. Staging-only exceptions might require service owner and security reviewer approval; production or signing exceptions require higher-level approvers and stricter separation of duties.

| Impact Level | Example | Expected Approvals |
|---|---|---|
| Low, test-only | Scanner false positive in secretless sandbox | Technical owner and security reviewer per policy |
| Medium, staging | Unpatched dependency in network-restricted staging | Service owner and security approver |
| High, release artifact | Temporarily accepting finding in publish-ready artifact | Security owner, release authority, and service owner |
| Very high, production | Deviation impacting production or live data | Security leadership/risk authority, business owner, and independent approver |
| Trust root/identity | Exceptions touching signing, OIDC, IAM, runner admin, or policy engine | Special process, multi-approver, potentially barred from routine exceptions |

Never assign risk tiers solely by control name. A scanner failure in testing carries low impact; the same failure on a production artifact breaks release assurance. Approvals must reflect actual scope and blast radius.

## 14. Exceptions for Vulnerabilities and Dependencies

Vulnerability exceptions must bind to specific packages, versions, advisories/findings, artifacts, and source revisions.

Evaluate:

- Does the finding match the exact package/version and scanner verification?
- Is the dependency in runtime/build paths or solely dev/test?
- Is the affected code path actually invoked?
- Are public exploits, mature exploit code, or active exploitation present?
- Is the artifact Internet-exposed or processing untrusted inputs?
- Are patches, workarounds, alternative versions, or feature toggles available?
- Can exposure be limited via network controls, runtime policies, or feature flags?
- When is the version upgrade and compatibility testing scheduled?

Never issue blanket exceptions across all versions of a package. Upgrading dependencies or changing artifact digests requires re-evaluating findings and exceptions. Changing advisories or emerging exploits may trigger early revocation.

## 15. Exceptions for Scanners, Security Gates, and Suppressions

Scanner exceptions take two forms: finding suppressions or temporary gate waivers. Keep them distinct.

- **Finding suppression:** skips only a verified false positive or inapplicable finding; records fingerprint, evidence, and rationale.
- **Gate waiver:** temporarily lets a release continue despite an unmet control/gate; requires risk acceptance and appropriate approval.
- **Scanner outage:** tool failed to run or returned no output; never treat as pass. Require an alternate tool or narrowly scoped exception.

Avoid rule-name-wide suppressions when finding fingerprints can be matched. Never use `continue-on-error` to turn scanner failures into passes. Missing scanner execution must yield `UNKNOWN/ERROR`, not `PASS`.

## 16. Exceptions for Runners, Toolchains, and Build Environments

Runner exceptions must specify runner ID/pool, image digest, allowed repositories, and effective permissions.

Compensating examples:

- Legacy runner operates in an isolated subnet lacking routes to production and without instance roles.
- Accepts only verified repositories, excluding external forks/PRs.
- Jobs execute in fresh containers/VMs per run; hosts are destroyed afterward.
- No Docker socket or host credential mounts.
- Restricted egress with off-host network logging.
- Runner images undergo additional scanning and shorter patch cycles.

Exceptions must expire once runners are replaced or compensating conditions fail. Never let legacy runners join production pools simply by renaming labels.

## 17. Exceptions for Provenance, SBOMs, and Artifacts

Missing provenance or SBOMs weakens assurance over artifact origin and composition—a different risk than an individual vulnerability finding.

Before requesting an exception:

- Check whether builders support attestations or external provenance generation.
- Identify artifact digest, source SHA, workflow revision, and build environment.
- Identify missing metadata and verification impact.
- Determine whether an alternate inventory/SBOM can be generated from stored artifacts.
- Restrict artifacts to staging or internal use in the interim.
- Block production promotion or release signing until evidence is restored.

Never waive digest verification for deployed artifacts. Without exact artifact identification, pipelines cannot prove what is being released.

## 18. Exceptions for Permissions and Secrets

Permission and secret exceptions carry high risk because they expand job blast radius.

Evaluate alternatives first:

- Create a new narrowly scoped role instead of widening an existing role.
- Replace long-lived keys with OIDC/workload identities.
- Issue short-lived credentials solely within needed steps.
- Split privileged jobs from jobs running untrusted source.
- Use separate service accounts for staging and production.
- Introduce approvals or intermediate brokers instead of global secret variables.

Never approve exceptions allowing PRs/forks to read production secrets or acquire production-deploy identities. Any elevated access must define resources, actions, principals, duration, and target-system audits. Masking secrets in console output does not reduce a job's effective privileges.

## 19. Example Request and Approval Workflow

A complete request can follow this structure:

```text
Exception ID: EXC-2026-0042
Control: SCA-REQUIRED
Scope: repo-184 / release-build / staging / dependency legacy-parser@2.4.1
Reason: Scanner does not parse the package metadata format.
Evidence: scanner report, package advisory, compatibility test
Risk: Medium; dependency is present but affected feature is disabled.
Compensating controls: restricted egress, runtime alert, weekly review
Owner: team-payments
Approver: security approver independent of requester
Start: 2026-12-14T12:00:00Z
Expiry: 2027-01-14T12:00:00Z
Remediation: upgrade to supported package format and rerun SCA
Review cadence: weekly
```

This illustrates request contents. Approvals must be recorded in systems with verified identities and audits, not merely text filled in by requesters. Promoting a release from staging to production does not auto-expand scope; a separate decision is required.

## 20. Integrating Exceptions into Policy Engines

Policy engines must verify exception records before applying them. General logic:

1. Identify the failing control and request subject/resource.
2. Look up exceptions matching the exact control ID and scope.
3. Verify record signature/integrity and registry origin.
4. Verify approval from an independent authority.
5. Check state, `effective_from`, `expires_at`, and policy version.
6. Confirm owner, approver, and compensating controls remain valid.
7. Reconcile artifact/source/workflow/environment against scope.
8. Log the decision with exception ID and reason code.
9. Reject the exception if any verification step fails.

Example pseudocode:

```python
def exception_applies(request, exception, authority, now):
    return all([
        exception.signature_valid,
        authority.approval_matches(exception.id, exception.record_digest),
        exception.status == "APPROVED",
        exception.effective_from <= now < exception.expires_at,
        exception.control_id == request.failed_control_id,
        exception.scope.matches_exactly(request),
        exception.owner_is_active,
        exception.compensating_controls_verified,
        exception.policy_version in request.accepted_policy_versions,
    ])
```

This is pseudocode, not a complete implementation. Properties such as `signature_valid`, `approval_matches`, and `compensating_controls_verified` must be computed by independent verifiers/authorities—never accepted as self-asserted request booleans.

### No Fuzzy Name Matching

An exception naming repository ID A must not match repository B due to similar names. An exception bound to digest A must not match digest B. Avoid wildcards or fallbacks when fields are missing. Unknown states must route to review/deny per policy.

## 21. GitHub Actions: Expressing Exceptions and Approvals

In GitHub Actions, environment protection can require reviewers before privileged jobs execute, yet environment approval alone does not replace an exception registry. Exceptions still require scoped, expiring, evidenced records in a governed system.

Example job structure:

```yaml
jobs:
  release:
    runs-on: [self-hosted, trusted-release-ephemeral]
    environment: release-exception-review
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify exception record
        env:
          EXCEPTION_ID: ${{ inputs.exception_id }}
          RELEASE_DIGEST: ${{ needs.build.outputs.image_digest }}
        run: /opt/policy/bin/verify-exception "$EXCEPTION_ID" "$RELEASE_DIGEST"
      - name: Publish only approved artifact
        run: /opt/release/bin/publish-verified-digest
```

This example requires protected workflow definitions, validated inputs, and isolated runners. `inputs.exception_id` is merely a reference, not proof of approval. The verifier must fetch the record and approval from the authoritative registry, validate expiry/scope/digest, and let the policy engine decide. Environment reviewers provide an additional approval layer rather than sole evidence.

## 22. GitLab CI and Jenkins

GitLab CI:

- Store exception records in a governed project/service with protected branches and review rules.
- Use protected environments/deployment approvals for production actions.
- Pass only exception IDs and release digests; never pass `approved=true` to decide outcomes.
- Downstream pipelines verify source project, run ID, artifact digest, and approval records.
- Restrict rights to edit CI variables, runners, and protected environments.
- Verify approval/feature semantics for your specific GitLab tier and version.

Jenkins:

- Store exception records and policy libraries in protected repositories.
- Restrict Configure, Replay, Script Approval, and credential management rights.
- Use `input` steps with submitter allowlists where appropriate while recording approvals in an authoritative system.
- Prevent PR Jenkinsfiles from defining scopes or creating exceptions.
- Bind approvals to release IDs, artifact digests, and environments.
- Isolate privileged agents and bind credentials only after verifiers confirm exceptions.

On both platforms, manual jobs or approve buttons merely capture an interaction. Always verify actor, role, approved content, and binding to the specific digest/target.

## 23. Renewal, Modification, and Owner Transfer

Exceptions often outlast initial estimates unless owners actively track remediation. Manage lifecycle events:

- **Renewal:** submit a renewal request before expiry with updated risk/evidence and obtain fresh approval.
- **Scope change:** altering repositories, workflows, artifacts, dependencies, environments, or controls requires re-evaluation and typically a new record.
- **Owner transfer:** outgoing owner hands off remediation, evidence, and review duties; incoming owner accepts via record.
- **Compensating control failure:** transition to `SUSPENDED` or `REVOKED` per policy and halt dependent actions.
- **Policy update:** when baselines change, verify existing exceptions remain valid under the new policy version.
- **Finding change:** rising severity, new exploits, or updated advisories can trigger early review.

Never edit expiry or ownership on approved records without auditing and proper approval. Retain version history to trace edits and active decisions.

## 24. Closing and Revoking Exceptions

Close exceptions once controls are restored and confirmed with evidence. Revoke early when risk rises, scope assumptions break, compensating controls fail, owners abandon duties, or abuse occurs.

Closing workflow:

1. Owner supplies remediation evidence.
2. Technical owner verifies the control is operational.
3. Security/policy owner confirms the finding or deviation is resolved.
4. Update status to `CLOSED` and record closure date.
5. Remove the exception from the active policy set while preserving audit history.
6. Verify subsequent pipelines/releases pass under standard baselines.

Revocation workflow:

1. Record rationale and authorized actor.
2. Mark the record `REVOKED` in the authoritative registry.
3. Propagate invalidation events to policy engines and caches.
4. Block new actions relying on the exception.
5. Assess artifacts/releases produced while the exception was active.
6. Retain audits, remediation owners, and follow-up decisions.

Never delete revoked records. Preserving history supports investigations and proves the exception is no longer valid.

## 25. Exception Monitoring and Alerting

Dashboards should display exceptions by owner, control, service, environment, risk rating, and expiry.

Recommended alerts:

- Exceptions nearing expiration per policy thresholds.
- Expired exceptions still referenced by pipelines.
- Inactive owners or missed reviews.
- Non-running or failing compensating controls.
- Request scopes mismatched against records.
- Unusually frequent exception usage or unexpected releases.
- Production exceptions created or renewed by improper approvers.
- Severity/advisory changes invalidating prior risk assessments.
- Tampered/deleted exception records or approval digest mismatches.
- Unreachable registry/policy engines or caches missing revocations.

Do not merely count exceptions. Measure average age, renewal counts, remediation lead times, overdue rates, exceptions per owner, and unexpected uses. Repeated renewals on the same control signal that baselines or architectures need review.

## 26. Exception Audits and Evidence

Audit records must reconstruct decisions: who requested, who approved, which control was relaxed, which risk was accepted, for how long, and which pipelines relied on it.

Record:

- Exception ID, record version, and record digest.
- Control ID, policy version, and full scope.
- Requester, owner, technical owner, approver, and identities/sessions.
- Rationale, risk rating, assumptions, and evidence references.
- Compensating controls, verification results, and timestamps.
- Effective time, expiry, review events, renewals, closures/revocations.
- Pipeline runs/jobs, source SHAs, workflow revisions, artifact digests, and environments on usage.
- Policy decisions, reason codes, and authority responses.
- Change requests, incident/ticket references, and remediation outcomes.

Audit stores should be append-only or integrity-protected. Exclude secret values and unnecessary data. Retain closed/expired records per retention policies for investigations and audits.

## 27. Responding When an Exception Is Abused or Becomes Unsafe

If an exception is used out of scope, backed by forged approvals, left ownerless, or loses compensating controls:

1. Halt or restrict pipeline actions relying on the exception.
2. Revoke the exception in the authoritative registry and invalidate caches.
3. Revoke credentials/sessions if excessive privileges may have been issued.
4. Identify affected runs, artifact digests, deployments, and resources.
5. Inspect audit logs, approval events, evidence references, and policy decisions.
6. Quarantine artifacts or roll back deployments if risk warrants.
7. Restore the baseline/original control or establish newly approved compensating controls.
8. Assign a remediation owner and deadline.
9. Record an incident/postmortem and add regression tests.

Never simply flip status to `REVOKED` and consider the issue closed. Check caches, downstream pipelines, and releases authorized while the exception was active.

## 28. Exception Governance Metrics

Useful indicators:

- Active exceptions by control, service, environment, and risk level.
- Percentage of exceptions with complete rationale/evidence.
- Percentage with active owners and independent approvers.
- Percentage with verified compensating controls.
- Counts of expiring, overdue, or ticketless exceptions.
- Renewal rate and average renewals per exception.
- Lead time from request to approval and from approval to closure.
- Percentage of exceptions revoked due to risk changes or control failures.
- Out-of-scope exception requests denied by pipelines.
- Percentage of decisions traceable to record digests and approval events.
- Exceptions touching non-waivable controls (strictly governed target).

Never judge a team as healthy solely by low exception counts—a team might simply skip logging exceptions and silently bypass gates. Pair metrics with audits, drift detection, and live reviews.

## 29. Common Exception Management Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Generic rationale only | Cannot evaluate risk | Mandate concrete rationale and evidence |
| No individual/team owner | Nobody drives remediation | Mandatory owner and transfer process |
| No expiration date | Temporary waivers become permanent | Mandatory expiry and automated enforcement |
| Requester self-approves | Lacks risk-acceptance independence | Independent approver per risk level |
| Wildcard scoping | Applies beyond assessed targets | Scope by ID, revision, digest, and environment |
| Missing compensating controls | Risk increases unmitigated | Verified compensating controls with owners |
| Using exceptions for unverified false positives | Suppressions mask real flaws | Verify fingerprints/evidence first |
| Automatic renewals | Skips risk and progress re-evaluation | Renewal requests and fresh approvals |
| Checking expiry only via email alerts | Pipelines keep using expired waivers | Policy engine checks trusted clocks |
| Trusting `status: APPROVED` in files | Callers can self-declare approval | Verify approvals from independent authority |
| Missing cache invalidation on revocation | Revoked exceptions stay active | Revocation events, TTLs, and cache health |
| Deleting closed records | Loses audit trails | Retain immutable audit records |

## 30. Exception Request and Operations Checklist

- [ ] Control ID and policy version explicitly identified.
- [ ] Repository/project, workflow revision, job, artifact digest, and environment narrowly scoped.
- [ ] Rationale explains root cause and evaluated alternatives.
- [ ] Evidence carries source, timestamp, version, and verifiable references.
- [ ] Risk assessment covers likelihood, impact, exposure, privilege, and blast radius.
- [ ] Non-waivable controls verified before allowing requests.
- [ ] Compensating controls have owners, verification methods, and cadences.
- [ ] Requester, owner, technical owner, and approvers identified.
- [ ] Approvers are independent and authorized for the risk tier.
- [ ] `effective_from` and `expires_at` are mandatory, valid, and checked by the policy engine.
- [ ] Renewals require fresh risk/evidence and new approvals.
- [ ] Changes to scope, source, or artifacts trigger re-evaluation.
- [ ] Decision logs capture exception ID, record digest, approval, and pipeline run.
- [ ] Revocations propagate to caches and enforcement points.
- [ ] Closure includes remediation evidence and verification that controls are restored.
- [ ] Audits retain full request, approval, usage, renewal, revocation, and closure history.

## 31. Self-Assessment Questions

1. Which exact control does this exception waive, and why cannot it be satisfied today?
2. What evidence confirms the rationale and risk scope?
3. Which pipelines, workflow revisions, artifact digests, dependencies, and environments may use it?
4. Which controls are ineligible for routine exception workflows?
5. What compensating controls are active, and who verifies them?
6. Who owns remediation, and who provides independent approval?
7. When does the exception start and expire, and how does the policy engine enforce expiry?
8. What conditions trigger early revocation?
9. When source, artifacts, or risk context change, does the system block stale exceptions?
10. Can every exception usage be traced to a record digest, approval event, and deployment outcome?

Managing exceptions with rationale, expiration, and ownership handles practical deviations while preserving accountability and auditability. When scopes are tight, risks are assessed, compensating controls are verified, approvals are independent, and expirations are enforced automatically, exceptions remain controlled temporary decisions rather than permanent policy bypasses.
