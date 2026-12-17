# Pipeline Recovery Conditions and Verifying Controls Are Operational

In module `DEVSECOPS_PIPELINE_SECURITY`, recovering a pipeline after an incident is more than re-enabling workflows or bringing runners back online. The pipeline may have been impacted across source, workflows, actions, runners, credentials, registries, artifacts, signers, or deployment control planes. Fixing only symptoms and immediately reopening full permissions can leave the root cause intact, allowing the pipeline to keep releasing untrusted artifacts.

Recovery must rest on evidence that root cause was addressed, execution environments were rebuilt from trusted sources, credentials and trust policies were verified, new artifacts have valid provenance and digests, security gates work, and deployments are reopened strictly within approved scope. Every step requires completion criteria, an accountable owner, and an audit record. Only when controls are confirmed via repeatable tests should an organization lift the freeze and return the pipeline to normal operation.

## 1. Pipeline Recovery Differs from Closing an Incident

An incident may be marked contained once harmful activity is blocked, yet the pipeline is not yet eligible to release. Conversely, a service may require urgent restoration while forensic investigation continues. Distinguish states to avoid reopening privileges prematurely.

| State | Meaning | Transition Criteria |
|---|---|---|
| Detected | Suspicious signal or confirmed incident | Triage, define scope, and assign owners |
| Contained | Damage paths blocked or restricted | Evidence shows harmful activity is no longer spreading |
| Eradicated | Root cause and persistence removed | Affected runners, workflows, credentials, images, or policies handled |
| Rebuilt | Necessary components recreated from trusted sources | Images, toolchains, workflows, and artifacts have verifiable origin |
| Validated | Controls tested and meeting criteria | Tests, scans, identity, policy, audit, and deployment checks have evidence |
| Restored | Pipeline reopened within approved scope | Freeze lifted under control and monitoring active |
| Closed | Incident closed per procedure | Root cause, impact, remediation, and lessons documented |

Do not jump straight from `Contained` to `Restored` simply because alerts cleared or a workflow re-ran successfully. An attacker may have left behind credentials, modified actions, runner persistence, or malicious artifacts. Prove that affected components were cleaned or replaced and trust relationships were verified.

## 2. Defining Recovery Conditions by Incident Scope

Recovery conditions depend on which components were impacted. A PR runner incident does not necessarily require freezing all signers; an incident involving a shared trust root or signing identity may force the organization to audit all artifacts signed within a timeframe.

| Incident Scope | Key Recovery Conditions |
|---|---|
| Source repository/branch | Access rights and branch rules verified; malicious commits/workflows removed; reviews and history checked |
| Workflow/action/reusable workflow | Contents reviewed, dependency pinning verified, triggers/permissions/secret scopes re-verified |
| Runner/runner image | Affected hosts isolated; clean images rebuilt; agents, registration, networking, and cleanup verified |
| Credential/OIDC trust | Tokens/keys revoked or rotated; narrow trust policies verified; old sessions handled |
| Registry/package source | Write rights and package sources reviewed; suspicious artifacts quarantined; digests and metadata verified |
| Signing service/key | Signer identities/keys re-protected; artifacts in the risk window audited; consumer trust policies updated |
| Artifact/provenance | New artifacts built from trusted source/builder; digests, provenance, SBOMs, tests, and scans verified |
| Deployment control plane | IAM/RBAC, admission policies, environment approvals, deployment controllers, and audits checked |
| Entire pipeline chain | All relevant layers evaluated; staged recovery with heightened monitoring |

Before starting remediation, inventory potentially involved components, identities, repositories, artifact digests, and environments. Do not deduce scope solely from the initial alert. For example, a compromised runner may have used tokens to edit workflows, push packages, or call cloud APIs; investigations must follow every access path the runner held.

## 3. Establishing "Recovery-Ready" Criteria

Each incident needs concrete recovery criteria before lifting a freeze. Criteria should be measurable and backed by evidence, avoiding vague phrasing such as "resolved" or "system looks normal."

Core criteria groups:

1. **Root cause:** root cause is identified sufficiently to eliminate the attack path; remaining open hypotheses are explicitly documented.
2. **Containment:** dangerous principals, sessions, runners, workflows, or artifacts are blocked.
3. **Eradication:** persistence, malicious files, altered actions, residual credentials, or misconfigurations are removed.
4. **Trust:** source, builders, signers, issuers, runner images, and registries are verified.
5. **Integrity:** artifacts, provenance, SBOMs, reports, and deployment targets are identified by appropriate digests/versions.
6. **Security gates:** mandatory tests, SAST, SCA, image scans, secret scans, IaC scans, and policies have run with sufficiently fresh data.
7. **Identity:** granted permissions are least privilege, trust policies match exact repositories/workflows/refs/environments, and credentials are short-lived.
8. **Operations:** rollback/forward-fix plans, health checks, capacity, and monitoring are ready.
9. **Audit:** decisions, approvers, actions, and evidence are stored where the pipeline cannot alter them.
10. **Approval:** owners and independent approvers accept the reopening scope.

Not every incident requires every scan type, but policy must define which gates are mandatory for each service and artifact type. If a gate is inapplicable, document the rationale and risk acceptor. If a gate errors or cannot be verified, never treat it as passing.

## 4. Preserving Evidence Before Rebuilding Environments

During containment, destroying runners or rotating credentials quickly may be necessary to curb damage. However, whenever safely feasible, preserve investigative evidence before deleting machines, workspaces, or logs.

Evidence typically worth keeping:

- Incident ID, detection time, containment time, and event timeline.
- Repository, commit SHA, branch/tag, workflow path, and workflow revision.
- CI run ID, job ID, runner ID, runner image digest, and network identity.
- Principal, role/session ID, OIDC claims, token/key ID, and credential issuance/revocation times.
- Artifact/package/image digest, registry URI, tag, and provenance/attestation references.
- Test/scan reports, scanner versions, database timestamps, and policy versions.
- Cloud/Kubernetes audits, registry audits, signing service logs, and environment approval records.
- Runner processes, workspaces, caches, volumes, or snapshots required per forensic policy.
- Deployment revisions, resource IDs, image digests, and rollout state.

Never store plaintext tokens, private keys, or secrets in incident tickets. Protect logs and snapshots with restricted access, checksums, and proper chain of custody. If a machine must be destroyed immediately to stop lateral movement, record the reason, collected state, and what evidence could not be preserved.

## 5. Verifying Root Cause Has Been Eliminated

Recovery must not rely on deleting a file or rotating a single secret if an attacker may have established persistence elsewhere.

Investigation questions:

- Was the entry point a pull request, credential, dependency, action, runner, registry, or deployment API?
- Which privileges did the attacker or misconfiguration hold, and over what timeframe?
- Which workflows/actions/scripts executed and from which revisions?
- Were any credentials read, copied, used to create sessions, or used to grant other privileges?
- Were branches/tags, runner registrations, OIDC trust, IAM/RBAC, registries, or signing policies altered?
- Were any artifacts, packages, images, or attestations created/signed/published during the risk window?
- Are there residual processes, scheduled tasks, runner services, webhooks, deploy keys, or tokens?
- Do other services or repositories share the same identity, runner, cache, action, or registry namespace?

Root causes can span multiple links. For instance, workflow injection might be the entry point, a `contents: write` token the abused privilege, a long-lived runner the persistence site, and a package registry the distribution channel. Fixing expression injection alone without reviewing tokens and published artifacts would be insufficient.

If root cause is not yet fully established, an unrelated scope may be recovered using isolation and heightened monitoring. However, document open hypotheses, rationale for allowing operation, and permission limits. Never restore components directly dependent on an uncontrolled attack path.

## 6. Rebuilding Runners and Toolchains from Trusted Sources

A suspected compromised runner must not return to the pool merely by wiping its workspace. Hosts may harbor background processes, modified services, credential caches, altered runner binaries, or system configuration drift.

Reprovisioning procedure:

1. Drain the runner from the pool and revoke old registrations/identities.
2. Capture needed evidence before destroying instances/disks if required by investigation.
3. Provision new instances from an approved image identified by version/digest.
4. Install the runner agent and toolchain from verified sources; pin versions and verify checksums/signatures.
5. Apply baseline hardening, unprivileged users, firewalls, egress rules, and logging.
6. Grant short-lived identities matching the exact runner pool and job class.
7. Verify clean workspaces/caches, process tree cleanup, and ephemeral lifecycles.
8. Run secret-free tests to verify the runner operates per policy.
9. Place the runner into a restricted pool first; monitor before scaling out.

Never clone a snapshot from a compromised machine and just change its hostname or registration token. Snapshots can hold persistence or credentials. When reusing images, verify origin and integrity independently; prefer rebuilding from a clean administrative pipeline.

## 7. Safely Restoring Workflows and Actions

Workflows are privileged executable code. Before re-enabling them, inspect modified contents and invoked dependencies.

Technical checklist:

- Compare workflows against the last reviewed revision or verified backup.
- Review `permissions`, secret scopes, `id-token: write`, environments, and runner labels.
- Inspect triggers such as `pull_request_target`, `workflow_run`, `workflow_dispatch`, and comment events.
- Confirm event inputs are not interpolated directly into shells.
- Pin external actions/reusable workflows to full commit SHAs.
- Verify container actions/images by digest and registry source.
- Confirm build/deploy scripts and tool bootstraps were not altered.
- Verify branch protection, `CODEOWNERS`, rulesets, and required checks.
- Review reusable workflows called from other repositories and caller/callee permissions.
- Run linters/security scanners and policy-as-code on restored workflows.

Do not restore a workflow from a backup without knowing whether that backup was created before or after compromise. Verify commit, reviewers, and storage origin. If a workflow uses an upstream action that may have been compromised, pin a reviewed revision and check release advisories before reusing it.

## 8. Restoring Credentials, OIDC Trust, and IAM/RBAC

Suspected exposed credentials must be revoked or rotated at the issuing system—not merely deleted from CI settings. Issued sessions can remain active until expiration or provider revocation.

Steps:

1. Inventory related secrets/tokens/keys, principals, roles, and service accounts.
2. Determine which credentials were exposed, potentially accessed, or have active sessions.
3. Revoke tokens/keys and terminate sessions where supported by the provider.
4. Rotate static credentials and update affected secret managers/consumers.
5. Review OIDC issuer, audience, subject, repository, workflow, ref, and environment conditions.
6. Remove unnecessary trust relationships or role bindings.
7. Check indirect privileges such as creating roles, attaching policies, impersonating service accounts, or broadly reading secrets.
8. Create new identities with minimal resource/action scope.
9. Verify via a test job that permissions cannot exceed intended scope.
10. Monitor audits to detect old sessions or principals continuing to call APIs.

Do not re-grant broad production roles merely for rapid recovery. If a workflow only needs to update one deployment, the new role should only have permission to update that exact resource. Separate build, sign, publish, and deploy identities; never place signing keys or production secrets in test jobs.

## 9. Verifying Registries and Artifact Stores

If registries or artifact stores were impacted, establish what content is trustworthy before reopening pulls/publishes.

Check:

- Principals and tokens with push, overwrite, delete, or retag permissions.
- Registry audit logs across the risk window.
- Artifact digests, manifests, package checksums, and tag movements.
- Mirror/cache permissions and upstream synchronization.
- Retention/immutability policies, repository namespaces, and access controls.
- Which artifacts were downloaded, deployed, or used as base images.
- Whether provenance, SBOMs, and signatures could have been produced by compromised identities.

Quarantine artifacts by specific digest. Never delete only tags because tags can be recreated or old digests still referenced. If a registry lacks sufficiently reliable immutable storage or auditing, consider migrating releasable artifacts to a newly protected store.

Artifacts built before the incident are not automatically safe. If builders, signers, or credentials were compromised during artifact creation, re-evaluate trust in the affected digests and rebuild from clean sources/toolchains if necessary.

## 10. Recreating Artifacts and Build Evidence

Once source, workflows, builders, and dependency sources are verified, build new artifacts in a clean environment. Do not reuse caches or outputs from affected runners unless origin and integrity are verified.

Trusted build workflow:

1. Check out the reviewed repository and commit SHA.
2. Verify workflow revision and pinned actions/toolchains.
3. Fetch dependencies from allowlisted registries/namespaces; verify lockfiles and integrity.
4. Use a clean runner image identified by digest.
5. Build the new artifact and compute its digest after all packaging steps.
6. Generate an SBOM from the final artifact and record scope/tool version.
7. Generate provenance containing subject digest, source, builder identity, and invocation.
8. Run tests and security gates on the exact source/artifact per policy.
9. Sign the artifact/attestation using a restored, scoped signer identity.
10. Store evidence in a separately write-controlled, audited store.

Do not rebuild from the same commit and assume the artifact matches the old copy. Dependencies may change, base images may update, and build tools may differ. A new digest must be treated as a new artifact; all content-dependent gates require evidence for that digest.

## 11. Verifying Security Gates Actually Work

A green pipeline run does not prove gates protected the release. Gates may be skipped, reports unbound to the right digest, scanner errors swallowed, or publish jobs lacking dependencies on verify jobs.

Verify each layer:

| Control | Verification Test | Expected Result |
|---|---|---|
| Unit/integration tests | Run tests on a known test artifact | Evidence binds to right digest/suite revision; test failures fail the gate |
| SAST | Scan a known source snapshot | Report includes commit, scanner/rule version; policy findings block accurately |
| SCA | Scan lockfile/SBOM/artifact with identified database | Package identity, database timestamp, and policy outcome are clear |
| Secret scan | Introduce synthetic fixture with test pattern in test env | Finding detected; never use real secrets |
| Image/IaC scan | Scan test image/config with controlled finding | Gate blocks at threshold and logs report for right subject |
| Provenance | Verify attestation matches subject/source/builder | Wrong digest or untrusted builder rejected |
| Signature | Verify signer identity, issuer, and subject digest | Invalid signatures or unallowlisted signers rejected |
| Approval | Test missing approval or wrong environment | Production promotion rejected |
| Artifact promotion | Test mismatched artifact digest | Publish/deploy does not proceed |
| Freeze policy | Attempt release while freeze active in test env | Request rejected and audited |

Tests should use fixtures, synthetic artifacts, and non-production environments. Never intentionally inject real secrets or malicious payloads into live systems. Verify both pass and deny paths; observing a single passing run is insufficient.

## 12. Verifying Deployment Control Plane and Rollback Readiness

Once the pipeline is restored, deployment controllers must verify identity, artifact digest, approvals, and policies before mutating resources.

Check:

- Production roles can only be assumed from authorized workflows/refs/environments.
- Deployment identities hold permissions strictly on specific services/namespaces/resources.
- Admission policies reject images without digests or from unapproved registries.
- Deployments use only signed artifacts with verified provenance.
- Approvals bind to exact digests and target environments.
- Freezes/denylists/quarantines are enforced at the control plane, not solely inside workflows.
- Rollback targets are known, verified digests still compatible with data/schemas.
- Health checks, metrics, logs, and alerts observe rollouts.
- Audits link CI runs, principals/sessions, resource IDs, and digests.

Rollback is not always a safe option. If database migrations introduced incompatible schema changes, reverting to an old image may break data or services. Evaluate rollback/forward-fix options with application and database owners; check backups/restores and recoverability beforehand.

## 13. Staged Recovery and Narrow Scope

Do not lift an organization-wide freeze simultaneously if only part of the pipeline has been verified. Staged recovery tests controls under real load while bounding potential damage.

An applicable sequence:

1. **Read-only investigation:** permit retrieving logs, source, and artifacts needed for investigation; keep write/publish closed.
2. **Isolated validation:** run lint/test/scans on fresh runners without secrets or production access.
3. **Trusted build:** allow building artifacts on trusted pools while keeping publish/deploy frozen.
4. **Internal artifact validation:** publish to a staging/quarantine registry or test namespace.
5. **Staging deployment:** open staging permissions with dedicated identity and heightened monitoring.
6. **Canary/limited production:** only with independent approval, deploy a small scope using verified digests.
7. **Full production restoration:** expand once health, audits, policies, and monitoring meet criteria.

Each stage requires entry/exit criteria, an owner, and an observation period. If anomalies appear, revert to the corresponding freeze state. Never let a single successful staging deployment automatically unlock all of production.

## 14. Heightened Monitoring After Recovery

During the initial post-incident period, increase monitoring to detect re-intrusion or unrecognized control failures.

Signals to watch:

- Workflows running from unexpected refs/events or unusual permission changes.
- OIDC roles assumed from subjects/audiences/repositories/workflows outside policy.
- Revoked tokens/keys appearing in audits or old principals continuing API calls.
- New runners exhibiting wrong image digests, drift, unfamiliar processes, or cleanup failures.
- Registries experiencing tag movements, overwrites, deletions, or pushes from unusual principals.
- Artifact digests mismatching provenance/SBOM/test evidence.
- Security gates skipped, erroring, timing out, or using stale databases.
- Deployments outside release records or images not matching approved digests.
- Changes to IAM/RBAC, environment protections, branch/tag rulesets, or signer policies.
- Alerts/metrics on service error rates, latency, restarts, resource usage, and data integrity.

Set the heightened monitoring duration based on incident severity and risk rather than a fixed TTL for every incident. Record the monitoring owner, alert channels, and exit criteria. If recurrence signals appear, trigger appropriate containment immediately rather than waiting out the observation window.

## 15. Example Recovery Decision Matrix

The matrix below helps an incident/release board evaluate evidence before reopening a pipeline scope.

| Criterion | PASS When | BLOCK When |
|---|---|---|
| Root cause | Identified with acceptable remediation or containment | Directly related uncontrolled attack path remains |
| Runner | Clean instances, verified image/agent, no persistence | Old runners unassessed or showing drift |
| Workflow | Revision reviewed, triggers and permissions accurate | Action/ref/secret scope unclear or bypass unclosed |
| Identity | Old credentials revoked/rotated; narrow trust policies | Old sessions may remain valid or roles still overly broad |
| Artifact | Digest, provenance, SBOM, and signature match | Artifact lacks origin or is quarantined |
| Security gate | Required checks ran, evidence fresh and bound to subject | Gate skipped, errored, stale, or report mismatches digest |
| Approval | Authorized approver bound to digest/environment | Stale approval or wrong environment |
| Deployment | Canary/health/audits meet criteria | Rollout unobservable or showing anomalies |
| Monitoring | Alerts, logs, and on-call owners ready | Unable to detect incident recurrence |

A `BLOCK` condition does not necessarily halt read-only or investigative activities. It blocks reopening corresponding high-risk operations such as signing, publishing, or production deployment. Clearly document blocked vs. permitted scopes to prevent misunderstanding incident status.

## 16. Example Recovery Confirmation Record

Recovery records should link the incident to artifacts, identities, gates, and approvals. Conceptual structure:

```yaml
incident_id: INC-<ID>
scope:
  repository: acme/payments-api
  service: payments-api
  environment: staging
recovery:
  root_cause_reference: <POSTMORTEM_OR_TICKET>
  runner_image_digest: sha256:<APPROVED_RUNNER_IMAGE_DIGEST>
  workflow_revision: <REVIEWED_WORKFLOW_COMMIT>
  credential_rotation_reference: <SECRET_MANAGER_RECORD>
  artifact_digest: sha256:<NEW_ARTIFACT_DIGEST>
  provenance_reference: <VERIFIED_ATTESTATION>
  sbom_digest: sha256:<SBOM_DIGEST>
  required_gates:
    tests: passed
    sast: passed
    sca: passed
    image_scan: passed
    signature: verified
  approval:
    approver: <AUTHORIZED_REVIEWER>
    environment: staging
    approved_at: <RFC3339_TIMESTAMP>
  monitoring:
    owner: <ON_CALL_OWNER>
    window: <APPROVED_MONITORING_WINDOW>
decision:
  state: ready_for_staged_restore
  decided_by: <INCIDENT_COMMANDER>
  decided_at: <RFC3339_TIMESTAMP>
```

Values in angle brackets are placeholders. This is not a standard YAML schema for a specific platform. Real records must validate against internal schemas and be signed or stored in an audited incident management system. Never place tokens, private keys, or secrets in the record. Every reference must point to retrievable, verifiable evidence.

## 17. Common Recovery Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Re-enabling workflows once alerts stop | Root cause or persistence may remain | Require eradication and evidence-backed validation criteria |
| Deleting secrets only in CI | Issued sessions/tokens may remain active | Revoke at provider; inspect sessions and audits |
| Reusing suspected compromised runners | Persistence or residual credentials persist | Rebuild from clean images and verify baseline |
| Restoring workflows from unverified backups | Backups may contain malicious edits | Verify commits, reviewers, actions, and backup timestamps |
| Reusing old artifacts due to matching version tag | Digest may have been altered or unknown | Rebuild, verify digest/provenance, and quarantine suspect copies |
| Relying on one green pipeline run | Does not prove gates block failures | Test pass/fail paths, wrong digests, missing approvals, and scanner errors |
| Lifting the entire freeze at once | Increases blast radius if flaws persist | Reopen by service/environment and monitor in stages |
| Auto-expiring freezes | Releases may reopen while incident is unresolved | Require reviewed/approved freeze lifting |
| Rolling back without evaluating schemas/data | Can cause data corruption or outage | Verify compatibility and data recovery plans |
| Skipping audit records | Cannot trace decisions and actions | Save incident, actor, digest, run ID, and approvals |
| Closing incident right after deploy | Misses signs of re-intrusion | Maintain heightened monitoring and closure criteria |

## 18. Checklist for Confirming Pipeline Recovery Readiness

- [ ] Incident has approved scope, owner, timeline, and recovery criteria.
- [ ] Root cause and related persistence paths are remediated or have accepted containment.
- [ ] Necessary evidence is preserved; logs/snapshots have proper access controls and audits.
- [ ] Affected runners are drained, revoked, and rebuilt from clean images as needed.
- [ ] Workflows/actions/reusable workflows are reviewed, pinned, and inspected for permissions/triggers/secret scopes.
- [ ] Branch/tag rulesets, environment protections, and CODEOWNERS are verified.
- [ ] Affected credentials/sessions/keys are revoked/rotated; OIDC trust and IAM/RBAC reviewed.
- [ ] Registries, caches, and artifact stores are inspected; suspicious digests quarantined.
- [ ] New artifacts are built from verified source, builders, dependencies, and runners.
- [ ] Digests, provenance, SBOMs, signatures, and test evidence match the exact artifact.
- [ ] Scanner/rule/database versions and freshness meet policy.
- [ ] Mandatory gates are tested on both pass and fail paths; errors/skips are never treated as passes.
- [ ] Deployment identities, resource scopes, approvals, and freeze policies are verified.
- [ ] Rollback/forward-fix and data recovery are evaluated with application owners.
- [ ] Recovery proceeds in stages; staging/canary meet criteria before expansion.
- [ ] Heightened monitoring has an owner, duration, and exit criteria.
- [ ] Freeze lifting is executed by authorized principals with independent audits.
- [ ] Incident record links run IDs, commits, digests, principals, approvals, and deployment state.

## 19. Post-Recovery: Closing the Improvement Loop

Successful recovery only confirms the pipeline has returned to an operable state per chosen criteria. The organization still must turn incident lessons into durable controls.

Post-incident activities:

- Update threat models and trust boundaries if the incident invalidated prior assumptions.
- Add policy-as-code to prevent dangerous permissions, triggers, or runners from reappearing.
- Strengthen provenance, digest binding, and artifact immutability controls.
- Add tests for kill switches, credential revocation, and deployment freezes.
- Improve runner lifecycles, cache isolation, and cleanup.
- Shorten credential sessions, separate identities, and narrow resource scopes.
- Add detections for anomalous activity across CI, registries, signers, and cloud control planes.
- Update runbooks, contacts, escalation paths, and break-glass privileges.
- Re-drill the scenario in a safe environment and measure containment/recovery times.
- Track action items through to owners, deadlines, and completion evidence.

Never record "trained staff" or "sent reminder" as the sole remediation for a technical flaw. Prioritize automatically verifiable controls: blocking policies, narrow permissions, ephemeral runners, identity federation, immutable artifacts, and linked audits. If residual risk is accepted, record an explicit owner and re-evaluation date.

A pipeline should only be restored when evidence shows execution sources, identities, artifacts, and security gates have returned to a trusted state. Rebuilding runners/workflows from verified origins, revoking old credentials, rebuilding artifacts by digest, testing gates on exact objects, and reopening in stages reduces recurrence risk. Lifting a freeze must be approved, audited, and followed by heightened monitoring; a green workflow status alone is insufficient to prove a pipeline is safe.
