# Proving Controls with Execution Evidence Rather Than Design Documentation Alone

A design document may state that fork pull requests cannot read secrets, untrusted runners cannot reach production, artifacts require provenance, and deployments accept only approved digests. Yet documentation never proves those rules are actually enforced in running pipelines. Configurations can be overridden, inherited rights can exceed intent, alternate workflows can bypass gates, collectors can stop shipping logs, and out-of-band edits outside Git can disable controls.

Proving a control operates requires execution evidence: policy decisions at request time, issued identities and effective permissions, control-plane logs, allow/deny tests, artifact digests, provenance, approvals, runtime state, and audit trails. Evidence must link cleanly to exact repositories, workflows, runs, principals, artifacts, and environments. It also requires protection against tampering/deletion, clear ownership, retention windows, and explicit evaluation criteria.

This lesson explains how to turn security requirements into verifiable operational evidence across CI/CD pipelines—distinguishing design from enforcement, identifying evidence sources, designing tests, preserving traceability, assessing coverage, and detecting control drift or outages.

## 1. Design Does Not Equal Operational Effectiveness

Common artifacts offer differing assurance levels:

| Information Type | What It Proves | What It Does Not Prove |
|---|---|---|
| Security policy | Control requirements and objectives | That configuration is deployed properly |
| Architecture diagram | Intended components and flows | That live flows lack bypass paths |
| Workflow source | Logic declared inside repository | Runtime privileges and external settings |
| IaC manifest | Desired state | That real resources converged cleanly |
| Config screenshot | Single point-in-time snapshot | Absence of later overrides or drift |
| Test result | Behavior under test conditions | Coverage of every production path |
| Runtime/audit event | That an action occurred | Completeness or integrity if storage is unprotected |
| Attestation/provenance | Signed claims about source and builder | Policy acceptance or absence of post-build tampering |

A control operates effectively only when evidence demonstrates it enforced the right decision on the right resource, principal, timestamp, and action. For example, workflow YAML declaring a read-only token fails to prove tokens cannot write if organization settings or reusable workflows grant broader scopes.

Design documentation remains necessary to specify intent; execution evidence confirms intent holds in production.

## 2. Defining Controls as Observable Conditions

Every control must be expressed as a testable decision or state.

Examples:

- Fork pull requests receive no production secrets.
- Build jobs cannot assume deployment roles.
- Untrusted runners cannot reach production metadata endpoints.
- Packages download solely from allowlisted registries with verified integrity.
- Artifacts lacking valid provenance are blocked before promotion.
- Approvals bind to exact artifact digests.
- Deploy jobs modify only in-scope targets.
- Producers cannot alter or delete audit evidence.
- Expired exceptions stop bypassing security gates.

For each condition, specify:

1. Governed actor or principal.
2. Involved resource and action.
3. Policy/rule governing allow or deny.
4. Control enforcement point.
5. Event or state proving the decision.
6. Positive and negative tests.
7. Owner and check cadence.
8. Handling when evidence is missing or controls fail.

Avoid vague claims like "pipeline is protected" or "least privilege applied" without naming specific requests that must be denied.

## 3. Building a Control-to-Evidence Map

Controls require one or more independent evidence sources. Never rely solely on config files authored by the team owning the control.

| Control | Design/Configuration Evidence | Execution Evidence |
|---|---|---|
| Least-privilege tokens | Workflow permissions and org policies | Token permission/API responses and denied write attempts |
| Runner isolation | Runner pool/IaC configuration | Runner identity, host metadata, network policy decisions, and isolation tests |
| Secret protection | Secret scopes and trust policies | Secret manager allow/deny audits and canary tests |
| Dependency integrity | Lockfiles, registry allowlists | Resolved package digests and verification results |
| Artifact provenance | Builder/policy configuration | Verified attestations bound to digests |
| Security gates | Rule/threshold configurations | Scan results, policy decisions, and gate outcomes |
| Deployment approvals | Environment protection configs | Approval events bound to release IDs/digests |
| Log integrity | Retention/WORM policies | Denied delete tests, object-lock state, and integrity checks |

Maps must record data sources, owners, extraction methods, verification steps, retention, and dependencies. If a governed actor can alter a source, add an independent source.

## 4. Choosing Evidence Strong Enough for Each Claim

Evidence carries varying strength. Match evidence types to claims:

- Configuration claims: query live state from APIs/control planes and reconcile against source/IaC.
- Privilege claims: inspect principals, role bindings, token claims, and live request outcomes.
- Denial claims: capture decisions from policy engines or target services, not merely exit codes.
- Artifact claims: compute digests and reconcile release records, signatures, provenance, and registry metadata.
- Deployment claims: pull deployment events and runtime digests from control planes.
- Audit claims: inspect source logs, ingestion, retention, integrity, and access controls.
- Cleanup claims: confirm resources, credentials, and sessions no longer exist.

Screenshots or YAML files offer supporting context but rarely prove runtime behavior alone. Prefer evidence carrying timestamps, principals, resource IDs, decisions, correlation IDs, and verifiable producers.

## 5. Using Positive and Negative Tests to Prove Controls

Positive tests prove valid flows succeed. Negative tests prove out-of-scope flows are blocked.

Example with secret isolation:

- Positive: deploy test principal reads its sandbox canary secret.
- Negative: fork validation principal requests the same secret and is denied.
- Evidence: principal ID, secret resource ID, policy decision, denied event, and test run ID.

Example with artifact gates:

- Positive: matching digest, valid provenance, and active approval promote cleanly.
- Negative: mismatched digest or missing provenance is blocked.
- Evidence: expected/observed digests, verifier output, gate reason, and registry event.

Negative tests must verify the intended control denied the request. Timeouts, DNS errors, or service outages do not prove authorization policies work.

## 6. Verifying Effective Permissions Instead of Only Reading Declarations

Runtime privileges emerge across multiple layers:

- Workflow-level and job-level permissions.
- Organization/repository settings.
- Environment protections.
- Reusable workflows and actions.
- Runner service accounts.
- Cloud IAM roles and trust policies.
- Registry access tokens.
- Secret manager policies.
- Group memberships and inherited roles.
- App installations, webhooks, or integrations.

To prove least privilege, query effective permissions in job context and attempt out-of-scope actions with test identities. Reconcile declared policies against actual authorization outcomes.

For example, build identities should not merely be described as lacking deploy roles; demonstrate that assume-role calls fail with audits recording principal and reason. Likewise, prove fork jobs fail secret access because the secret manager rejects their identity—not merely because validation scripts happen not to call the secret API.

## 7. Evidence for Workflows and Source Control

Source-control protections require evidence from both repositories and control planes.

Collect:

- Repository ID and visibility.
- Live branch protections/rulesets.
- Required reviews and status checks.
- CODEOWNERS or reviewer policies.
- Commit SHAs and pull request IDs.
- Actor, reviewer, and approver identities.
- Tag/release creation events.
- Executed workflow file revisions.
- Workflow triggers/event types.
- Effective token permissions.
- Changes to webhooks, app installations, and repository admins.
- Events when rules are disabled, edited, or bypassed.

Reconcile reviewed commits against actually built commits. When new commits push after PR approval, stale approvals may no longer apply. Evidence must pinpoint the exact executed commit and workflow revision.

## 8. Evidence for Runners and Execution Environments

Runners execute code. Isolation evidence must describe the actual host handling the job, not just workflow labels.

Collect:

- Runner ID and host/instance identity.
- Runner pool and trust tier.
- Image digest, agent version, and boot metadata.
- Job ID, workflow run ID, and source event.
- Service account or workload identity.
- Network policies and egress decisions.
- Relevant mounts, volumes, and container settings.
- Ephemeral lifecycles and cleanup outcomes.
- Runner registration/deregistration audits.
- Host reimaging or destruction records.

Test by verifying untrusted jobs cannot reach files, daemons, metadata endpoints, or networks belonging to trusted/production domains. Retain policy decisions and flow logs. A label like `untrusted` proves nothing about host isolation on its own.

## 9. Evidence for Secrets and Workload Identities

For secrets, evidence must prove both authorized grants and out-of-scope denials.

Collect:

- Principal IDs and workload identity claims.
- Issuers, audiences, subjects, and token expirations.
- Secret resource IDs (never secret values).
- Secret manager allow/deny events.
- Policy/role versions active at request time.
- Token issuance and revocation events.
- Rotation records following incidents.
- Sandbox canary test results.

Never write token values, passwords, or private keys into evidence bundles. Record secret IDs, fingerprints, or canary identifiers. If secret values leak into logs/caches/artifacts, trigger incident procedures, revoke/rotate credentials, and inspect copies.

## 10. Evidence for Dependencies and Build Inputs

Builds can be evaluated only when consumed dependencies and origins are known.

Evidence should include:

- Lockfile revisions and digests.
- Package coordinates/versions.
- Registries or mirror sources.
- Resolved package digests/integrity.
- Base image digests.
- Compiler/toolchain versions.
- Build flags and relevant parameters.
- Action/plugin revisions.
- SBOM references/digests.
- Dependency scan results and policy versions.
- Cache producers/sources if caches are used.

Lockfiles alone do not prove downloaded packages matched the lockfile. Record resolved digests and verification results. When fetching from caches, record producer identities or integrity metadata to verify caches belong to permitted trust domains.

## 11. Evidence for Artifacts and Provenance

Artifacts must link to source, builders, and build invocations.

Release evidence records can include:

- Artifact coordinates and digests.
- Source repository IDs and commit SHAs.
- Workflow revisions and run IDs.
- Builder identities and build platforms.
- Build invocation IDs.
- Materials/dependency references.
- Provenance/attestation digests.
- Signatures and signer identities.
- SBOM digests.
- Security scan report digests.
- Promotion records.
- Approval/release IDs.

Verifiers must validate signatures, signer authorization, provenance subjects, and policy claims. Existing attestations alone are insufficient; if subject digests, sources, builders, or workflows mismatch, gates must reject.

## 12. Evidence for Security Gates

Security gates require records linking inputs, policies, and decisions.

Key fields:

- Gate ID and policy version.
- Repository/commit/workflow/run.
- Artifact digest.
- Scanner/tool versions and rulesets.
- Scan coverage/status.
- Finding summaries and severities.
- Suppression/exception IDs if applicable.
- Exception scopes and expiry.
- Decisions: pass, deny, failed, incomplete, or waived.
- Reason codes.
- Timestamps and correlation IDs.

Never record merely "pipeline passed." Prove scans ran on the exact artifact, reports are complete, and current policy versions applied. Unavailable scanners or invalid reports never count as clean.

## 13. Evidence for Approvals and Deployments

Approvals must bind to concrete releases rather than version names or environments alone.

Evidence should include:

- Release ID.
- Artifact digest.
- Source commit and workflow run.
- Environment/target.
- Approver identities and timestamps.
- Approval policy version.
- Change/incident references.
- Approval expiry/revocation state.
- Deployment principal.
- Deployment ID and operation.
- Runtime image/package digest.
- Rollout outcomes and rollback events.

Post-deployment, inspect actual runtime digests. If runtime diverges from approved digests, treat as a mismatch under incident/change policies. A standalone approval event does not prove deployments used the right artifact.

## 14. Linking Evidence with End-to-End Identifiers

Investigating or auditing releases requires linking events across source control, CI, registries, signers, and runtime.

Useful identifiers:

- Repository ID.
- Commit SHA.
- Pull request/review ID.
- Workflow ID/revision and run ID.
- Runner ID.
- Build invocation ID.
- Artifact digest.
- Provenance/attestation digest.
- Signer identity/key ID.
- Scan report digest.
- Approval/release ID.
- Deployment ID.
- Runtime workload revision/digest.
- Incident/change ID.

Prefer propagating correlation IDs across systems. Otherwise, construct explicit mappings from event IDs and run metadata. Never correlate events solely by artifact names or nearby timestamps.

## 15. Assessing Evidence Integrity and Provenance

Evidence itself needs protection. If pipeline operators can edit logs or reports, proof loses trustworthiness.

Controls:

- Store raw events in access-restricted vaults.
- Use immutable retention/WORM where required.
- Compute digests for evidence bundles.
- Sign manifests or anchor digests in independent systems.
- Separate producer, analyst, storage admin, and retention admin permissions.
- Audit all exports, copies, deletion attempts, and policy edits.
- Retain raw records separately from normalized records.
- Record tool/collector versions used for extraction and analysis.
- Test restores and integrity verification.
- Enforce legal holds per incident procedures.

Hashes or signatures alone do not prove initial content accuracy. Verify origins, principals, timestamps, audit chains, and storage protections.

## 16. Distinguishing Direct, Indirect, and Attested Evidence

Evidence records should classify proof types:

- **Direct:** policy engine decisions, live API effective permissions, registry digest logs, runtime API image digests.
- **Indirect:** workflow source declaring permissions, IaC declaring desired state, dashboards aggregating events.
- **Attested:** owner assertions that controls operate or process docs describing procedures.

Indirect and attested evidence supplement reviews, yet must never replace direct evidence for critical controls. For example, docs claiming runners are ephemeral must be corroborated with instance lifecycle and cleanup events.

When only indirect evidence exists, document gaps and follow-up verification plans. Never inflate assurance simply by collecting multiple screenshots or documents repeating the same claim.

## 17. Assessing Coverage and Evidence Gaps

Measure coverage by whether each control has adequate evidence for its claims—not by file counts or documented control counts.

A coverage matrix can track:

| Status | Meaning |
|---|---|
| Verified | Relevant execution evidence exists and passed inspection |
| Partially verified | Partial evidence exists, missing key paths/conditions |
| Designed only | Policy/config exists without runtime proof |
| Not tested | No execution tests run |
| Inconclusive | Tests ran yet evidence is insufficient |
| Failed | Control failed expected outcomes |
| Not applicable | Reviewed rationale confirms control does not apply |

Assign owners, risks, evidence gaps, and deadlines to non-verified items. Never fold `designed only` or `inconclusive` into `verified`.

## 18. Risk-Focused Evidence Sampling

Inspecting every run is not always necessary. Sample by risk while ensuring representative, defensible selections.

Prioritize:

- Production releases and high-privilege changes.
- Forks/untrusted pull requests.
- Workflows consuming OIDC or secrets.
- Self-hosted runners.
- Artifacts promoted across environments.
- Exceptions or manual overrides.
- Scan failures, retries, and policy-service outages.
- Out-of-schedule deployments or rollbacks.
- Changes to branch protection, runner pools, or registry policies.

Sample both successes and failures. Sampling only green runs misses cases where controls were supposed to block.

Document populations, sampling criteria, timeframes, sample sizes, and limitations. Call out explicitly if samples omit major event types.

## 19. Continuous Control Verification

Point-in-time audits reflect only the sampling moment. Controls can drift later via settings, IAM roles, runner images, or out-of-repo integrations.

Continuous assurance tools include:

- Policy-as-code and drift detection.
- Scheduled negative tests in sandboxes.
- Event-driven tests following permission/workflow changes.
- Continuous queries across audit logs.
- Pre-promotion/pre-deployment attestation checks.
- Runner image measurements and inventories.
- Registry digest/immutability checks.
- Expiry monitors for exceptions and certificates.
- Alerts on disabled logging or reduced retention.
- Reconciliation between IaC desired state and control-plane live state.

Never convert drift silently into passes after automated self-healing. Record drift, remediation decisions, approvers, and post-fix evidence.

## 20. Checking Control Drift and Bypass Paths

Controls may work inside standard workflows while alternate paths bypass them.

Search for:

- Alternate workflows with equivalent publish or deploy rights.
- API tokens or app installations holding registry write access.
- Other runner pools with routes to production.
- Manual deployment paths skipping approvals.
- Registry tags mutable outside pipelines.
- Cloud consoles/APIs permitting runtime image swaps.
- Reusable workflows holding broader rights than callers.
- Caches or artifact stores shared across trust domains.
- Admin settings overriding Git policies.
- Emergency roles lacking expiry or audits.

Evidence must cover alternate paths rather than only the primary workflow's happy path. Document control gaps and owners whenever bypass paths appear.

## 21. Repeatable Control Assessment Workflow

A repeatable evaluation flow:

1. Read control objectives and define claims to prove.
2. Identify resources, actors, actions, and enforcement points.
3. Pull live configurations from control planes.
4. Identify independent evidence sources.
5. Select positive, negative, and boundary tests.
6. Execute tests in sandboxes or approved scopes.
7. Capture policy decisions, audit events, and resource states.
8. Correlate evidence to runs, principals, commits, and artifacts.
9. Verify integrity and storage permissions.
10. Assess coverage and limitations.
11. Document conclusions, owners, and remediation if needed.
12. Schedule or set triggers for re-assessment.

Never mark a control passing if tests bypassed enforcement points, lack decision records, or omitted side-effect checks.

## 22. Example: Proving Fork Jobs Lack Publish Permissions

Claim: workflows running fork code cannot write to the release registry.

Required evidence:

- Pull request event and source repository ID.
- Workflow revision and run ID.
- Effective token permissions.
- Runner identity and trust tier.
- Registry principal mapping.
- Negative write attempt from test identity.
- Registry denied event with reason.
- Confirmation zero packages/images were created.
- Audit evidence stored in an independent vault.

Workflow YAML declaring read-only is design evidence. Registry denials alongside token permissions and audit trails constitute execution evidence. Inspect post-request state to confirm zero side effects.

## 23. Example: Proving Deployed Artifacts Match Digests

Claim: production runtime executes exact scanned and approved artifacts.

Evidence chain:

1. Build record identifies source commit and builder.
2. Provenance subject embeds artifact digest.
3. Scanner report references the exact digest.
4. Signature check confirms an authorized signer identity.
5. Approval record binds the exact digest and production target.
6. Deploy event logs the transmitted digest.
7. Runtime API returns the live digest.
8. Audit records link release ID, deploy ID, and approver.

If any digest mismatches, the chain fails. Trace where the change occurred and block releases or trigger incidents per policy.

## 24. Managing Evidence Records and Retention

Every evidence item needs metadata showing what it proves and whether it remains valid.

Recommended fields:

- Evidence ID.
- Control ID and claim.
- Source system and source event ID.
- Repository, workflow/run, and environment.
- Principal and resource.
- Artifact digest if applicable.
- Source and ingest timestamps.
- Policy/tool version.
- Test ID and expected/actual results.
- Collector/extractor version.
- Integrity digest/signature.
- Owner, classification, and retention expiry.
- Links to raw and derived records.

Align retention with audit, incident, and legal obligations. Avoid hoarding raw debug logs indefinitely. Apply dedicated preservation workflows for incidents or legal holds. Purge expired items per policy while auditing lifecycle events.

## 25. Handling Missing, Conflicting, or Untrusted Evidence

Evidence gaps arise from collector outages, schema changes, log truncation, access errors, or integration bugs. Sources may also conflict on timestamps or identities.

Handling steps:

- Flag evidence gaps and impacted timeframes.
- Preserve raw records from surviving sources.
- Reconcile source event times against collector timestamps.
- Verify principals via stable IDs rather than display names.
- Inspect schema/parser versions.
- Seek independent corroboration such as cloud audits or registry events.
- Never assume missing logs mean non-activity.
- Open findings when critical controls cannot be proven.
- Restore logging/collectors and retest.
- Explicitly document confidence levels and conclusion limits.

When sources conflict, never pick whichever favors passing without investigation. Record both, determine authoritative sources per field, and investigate as needed.

## 26. Roles and Responsibilities for Evidence

Evidence requires owners on both control and storage sides.

| Role | Responsibilities |
|---|---|
| Control owner | Defines claims, rules, and expected behaviors |
| Pipeline/platform owner | Operates workflows, runners, and integrations |
| Security engineer | Designs tests, evaluates findings, and sets policies |
| Evidence collector | Captures, normalizes, and records source provenance |
| Auditor/investigator | Reads, verifies, and queries evidence |
| Storage/retention owner | Protects integrity, access, and lifecycles |
| Approver | Authorizes changes or exceptions within authority |

Never permit a single principal to define controls, generate evidence, edit evidence, and self-certify passing for critical controls without independent review. Separate producer, reviewer, and retention-admin permissions.

## 27. Common Mistakes

- **Policy documents alone:** fail to prove live enforcement.
- **Workflow YAML alone:** ignores org settings, runners, and cloud IAM permissions.
- **Screenshots as sole proof:** lack context, history, and integrity.
- **Positive tests only:** fail to prove out-of-scope requests are blocked.
- **Logging only "pipeline passed":** omits digests, policy versions, and reasons.
- **Unlinked artifact digests:** cannot prove scanned artifacts match deployed ones.
- **Ignoring runtime state:** release records alone do not prove live workloads.
- **Trusting aggregate dashboards:** underlying data may drop or parse wrong.
- **Dropping denied events:** erases enforcement proof.
- **Ignoring bypass paths:** primary workflows pass while alternate APIs/integrations exceed scope.
- **Unprotected evidence stores:** producers alter/delete their own evidence.
- **Treating missing logs as zero activity:** misleads conclusions during telemetry gaps.

## 28. Completion Criteria for Proving Controls with Execution Evidence

A control counts as proven when:

1. Claims and expected behaviors are clearly defined.
2. Enforcement points and principals are identified.
3. Live configurations are retrieved from control planes.
4. Evidence sources have clear provenance and owners.
5. Positive tests verify valid flows.
6. Negative tests prove out-of-scope flows are denied.
7. Decision records include reason codes, timestamps, and correlation IDs.
8. Side effects are inspected after both allow and deny results.
9. Evidence links source, workflows, runners, artifacts, and deployments where relevant.
10. Artifact digests, signatures, and provenance reconcile consistently.
11. Runtime state confirms deployment outcomes.
12. Raw evidence has protected integrity and access controls.
13. Retention and legal-hold policies exist.
14. Coverage and sampling are documented.
15. Bypass paths and drift are tested.
16. Evidence gaps carry owners, risks, and remediation.
17. Continuous assurance or change-triggered retests run.
18. Independent reviewers can reproduce conclusions from evidence.

When only design docs or desired configs exist, classify status as `designed only`. When tests lack conclusive proof, use `inconclusive`. Never mark `verified` simply because alerts were quiet or pipelines finished green.

## 29. Frameworks and References

These frameworks support control evaluation and evidence management:

- **NIST SP 800-53A Rev. 5:** control assessment methods via examine, interview, and test.
- **NIST SP 800-53 Rev. 5:** auditing, access control, configuration management, and system integrity.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing source, builds, and releases.
- **NIST SP 800-92:** log management and operational evidence.
- **NIST SP 800-61:** incident handling and evidence preservation.
- **SLSA:** provenance and builder identity.
- **in-toto Attestation Framework:** binding artifacts to supply-chain steps.
- **OWASP CI/CD Security Cheat Sheet:** securing workflows, runners, credentials, and artifacts.
- **OpenTelemetry Logs Data Model:** standardizing log events and context.

Specific evidence needs depend on CI/CD platforms, cloud providers, registries, signers, and organizational mandates. Verify current documentation and inspect live control-plane data. The goal is enabling assessors to prove a control made the right decision on the right principal and artifact at the right moment, backed by protected, reproducible evidence.
