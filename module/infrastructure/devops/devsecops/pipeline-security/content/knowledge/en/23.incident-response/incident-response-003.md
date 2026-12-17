# Pausing Publishing or Deployment While Preserving Evidence

In module `DEVSECOPS_PIPELINE_SECURITY`, when signs appear that an artifact has been altered, credentials exposed, a runner compromised, or security gates are no longer trustworthy, an organization may need to immediately pause publishing and deployment. However, stopping hastily by deleting jobs, destroying runners, deleting packages, or overwriting artifacts can destroy the evidence required to determine root cause and impact scope.

The goal of pausing is to prevent further risky changes, keep investigatively valuable state intact, and accurately record what occurred. You must distinguish between unstarted queues, actively executing jobs, published artifacts, in-progress rollouts, and workloads already running in production. Each state requires a different containment approach and evidence preservation method. Pausing publish/deploy also does not automatically mean deleting artifacts or shutting down all running services.

## 1. Objectives and Principles of Pausing

Pausing is a scoped containment action. It stops activity that could increase damage while the incident team verifies the situation. Pausing should achieve four objectives:

- Prevent new releases or deployments from using suspected artifacts, identities, or workflows.
- Prevent queued jobs from starting automatically and stop downstream steps from promoting unverified content.
- Preserve logs, metadata, artifacts, digests, approvals, and runtime state needed for investigation.
- Maintain the ability to recover in a controlled manner once the cause is addressed and evidence is evaluated.

Principles to follow:

1. **Block before deleting:** prioritize scoped freezes, revocations, quarantines, or pauses; do not delete data before assessing investigative value.
2. **Keep originals intact:** never edit original reports, logs, artifacts, or deployment records to "clean up" state.
3. **Document actions:** every stop operation must record the executor, timestamp, reason, scope, and outcome.
4. **Limit blast radius:** pause only the affected repositories, services, environments, digests, or principals when identifiable.
5. **Do not trust self-reported job state:** verify from the CI control plane, registry, identity provider, and deployment control plane.
6. **Separate containment from remediation:** halt releases first; fixing workflows, rebuilding, or rolling back are subsequent decisions.
7. **Preserve observability:** maintain auditing/logging and retain required data throughout the process.

Do not delay containment merely to collect every piece of evidence if dangerous activity is still ongoing. In such cases, document why immediate action was necessary, what data was captured, and what data may have been lost due to the action.

## 2. Distinguishing States That Need to Be Paused

A pipeline has multiple stages. A "cancel workflow" command does not necessarily stop operations already dispatched to cloud APIs or deployment controllers. Determine the actual state before acting.

| State | Primary Risk | Initial Action |
|---|---|---|
| Release not yet created | New jobs may start from an untrusted ref | Freeze triggers/refs or release queues within scope |
| Job queued for runner | Job may receive credentials and execute later | Hold/cancel queue per policy; record run/job ID and state |
| Job building/testing | May generate artifacts or access credentials | Record logs/metadata; stop job if risk persists; isolate runner as needed |
| Job publishing | May write packages/tags or alter registry metadata | Revoke write permissions/sessions and inspect upload/publish state |
| Job awaiting deployment | May initiate production changes | Pause queue or block deployment authorization |
| Rollout in progress | A subset of instances has received the new artifact | Pause rollout via controller; verify revision and updated instances |
| Deployment completed | Artifact is already running in the target environment | Freeze subsequent releases; determine digest/runtime impact and evaluate containment |
| Job finished but runner still active | Processes or credentials may linger | Drain/isolate runner; preserve logs and state before reprovisioning |

Do not assume a job showing `cancelled` means all API calls, cloud operations, uploads, or rollouts have stopped. Verify state from target systems. For example, a deployment controller may continue rolling out after a CI job disconnects; a registry may have partially received layers; a cloud session may remain valid after a workflow is cancelled.

## 3. Defining the Exact Pause Scope

Too broad a scope can disrupt unrelated releases; too narrow a scope can miss release paths sharing the same identity or artifact. Explicitly specify the targets to pause before changing state.

Scope may include:

- Specific repositories or projects.
- Workflow files, reusable workflows, or action revisions.
- Branches, tags, or event types.
- CI run/job IDs or release IDs.
- Runner groups, runner IDs, or image versions.
- Signing identities, deploy roles, tokens, or sessions.
- Package names, image digests, artifact versions, or registry namespaces.
- Services, clusters, namespaces, cloud accounts, or environments.
- A single release train or organization-wide publishing.

Before pausing, answer these questions:

- What actions are currently running or about to run?
- Which components are confirmed affected versus merely suspected?
- Are any identities, runners, reusable workflows, or registries shared?
- Do legitimate jobs depend on the same components?
- Does pausing block currently running workflows or only new triggers?
- Are any operations in an irreversible state, such as committed migrations or publishes?
- Who is authorized to execute and who will verify the pause took effect?

If the narrowest effective scope cannot yet be determined, a broader freeze may be applied under incident commander authority, provided the reason and a review time to narrow the scope are recorded.

## 4. Roles and Authority for Executing Stops

The incident commander coordinates the decision; system owners execute technical changes. This ensures operations occur on the correct control plane and prevents someone unfamiliar with side effects from accidentally destroying evidence or disrupting other systems.

| Role | Responsibility During Pause |
|---|---|
| Incident Commander | Defines objectives, scope, severity, action sequence, and approvers |
| CI/CD Platform Owner | Pauses queues, disables triggers within scope, records run/job state and workflow revisions |
| Runner Owner | Drains runners, preserves logs/metadata, isolates hosts or instances as needed |
| IAM/Security Owner | Halts new session issuance, revokes affected credentials, and saves identity audits |
| Registry/Artifact Owner | Blocks promotion or quarantines digests, retains metadata and access logs |
| Signing Owner | Suspends suspected exposed signers/keys, preserves signing requests and certificate evidence |
| Service/Environment Owner | Pauses rollouts, inspects runtime state, and assesses service impact |
| Scribe/Evidence Custodian | Records timeline, action log, evidence references, and chain of custody |

One person can cover multiple roles in small incidents, but the actor executing each action must be recorded. If policy requires independent approval for production freezes or lifting freezes, do not bypass it simply because an on-call responder has technical permissions.

## 5. Creating an Incident Hold Record Before or During the Action

Create a record describing the pause. If an emergency prevents completing the record beforehand, record at minimum the incident ID, executor, scope, and timestamp immediately after containment succeeds.

Required information:

- Incident ID and reason for pause.
- Requester, approver, and executor.
- Repository, workflow, run/job ID, ref, and environment.
- Artifact/package/image digest and registry location if known.
- Involved principals, roles/sessions, signers, or runners.
- Blocked actions: queue, publish, sign, promote, deploy, or runner assignment.
- Start time, review deadline, and conditions to maintain the freeze.
- Pre-/post-action state and confirmation evidence.
- Jobs/resources modified before the pause took effect.
- Verification owner and next steps.

Never record plaintext tokens, private keys, passwords, or secrets in the record. Use principal IDs, key IDs, session IDs, or references to vault/audit logs. Store the record in an access-controlled, audited incident management system, not solely inside a runner workspace.

## 6. Preserving CI Logs Before Cancelling or Disabling Workflows

CI platform logs can be vital evidence regarding events, actors, commits, workflow revisions, jobs, runners, and steps. Before cancelling or disabling, record identifiers and preserve logs according to platform procedures.

Information to collect:

- Workflow run ID, job ID, attempt number, and repository ID.
- Event type, actor, ref, head/base SHA, and workflow path/revision.
- Queued, started, completed/cancelled timestamps and timezone.
- Runner ID, runner group/labels, image version, or ephemeral instance ID.
- Job permissions, environment, secret references, and OIDC requests/audits if available.
- Step names, action/reusable workflow SHAs, and exit statuses.
- Artifact upload/download references and digests if provided by the platform.
- Audit events for cancel, disable, or permission-change operations.

If the platform supports exporting logs or audit events, store originals in an evidence store with separate write controls. Record the export checksum, collection time, collector, and source. Never edit log contents to scrub secrets; if secrets appear in logs, restrict access, create a redacted copy for sharing, and preserve the original per security/investigation procedures.

Do not rerun a workflow to "reproduce logs" before preserving the original run. A new run can produce additional artifacts or overwrite tags, complicating the timeline.

## 7. Preserving Investigatively Valuable Runner and Process State

Runners can hold local logs, workspaces, caches, active processes, temporary credentials, or persistence traces. When a runner is suspected of compromise, balance containment against evidence preservation.

Reference sequence:

1. Record runner ID, pool/group, job ID, instance ID, and image digest.
2. Prevent the runner from taking new jobs by draining or disabling registration under admin privileges.
3. Record job/process states and available network metadata.
4. If safe and needed for investigation, collect logs/snapshots per forensic procedures.
5. Revoke credentials/sessions at risk of abuse.
6. Isolate the network or instance per runbook if required for containment.
7. Reprovision/destroy the runner only after needed evidence is secured or a decision is made to prioritize containment.

Do not let a suspected compromised runner continue accepting jobs to "see if it reproduces." Never run cleanup scripts from the suspicious workspace itself. If immediate destruction is necessary to stop lateral movement, document the rationale and what evidence was collected. For ephemeral runners, also check retained volumes, snapshots, and caches; deleting the instance does not mean all data was removed.

## 8. Preserving Registry and Artifact State

When pausing publishing, avoid immediately deleting packages or tags. Deletion can destroy data needed to determine who pushed, what changed, and which consumers pulled.

Before or concurrently with quarantine, record:

- Registry hostname, repository/namespace, and package coordinates.
- Image manifest/package digest, tag, version, and creation timestamp.
- Push/pull/delete audit events, principals, and client identities.
- Tag movements, overwrites, or retention/immutability settings.
- Provenance, SBOM, signature, and attestation references.
- Which artifacts were promoted, downloaded, or deployed.
- Token/service account permissions capable of writing or deleting artifacts.

Prefer blocking suspected digests or setting a quarantine state in policy/registry. If blocking an entire namespace is necessary, document the scope and assess dependent consumers. Do not merely delete tags; digests may remain accessible and already-pulled artifacts still exist in other environments.

Retain a forensic copy in a read-only store if needed for investigation, with restricted access and checksums. Do not use quarantined copies as build/deploy inputs. Keeping an artifact for investigation does not mean the artifact is approved for release.

## 9. Halting Signing and Preserving Signing Evidence

If a signer or signing key is suspected exposed, pause new signing operations from the related identity/key. Preserve logs to identify which artifacts were signed during the risk window.

Collect:

- Signer identity, key ID, certificate serial/fingerprint, and issuer.
- Signing request ID, subject digest, caller principal, and workflow/run ID.
- Timestamps, transparency log entries, or bundle references if available.
- Trust policies, certificate policies, and modification timestamps.
- Artifacts/packages published or deployed with those signatures.
- Key rotation/revocation events and active sessions.

Do not delete certificates or signing records to "invalidate" old evidence. Key/identity revocation and consumer trust policy updates must follow separate procedures. Issued signatures may still be accepted by consumers if policies are not updated; identify affected digests and signers, then block consumption by policy.

## 10. Revoking Credentials While Preserving Audit Trails

Suspected exposed credentials may require immediate revocation. Before acting—when doing so does not increase risk—record the principal, token/key ID, role/session, issuance time, and consuming systems. Never copy plaintext secrets into evidence.

Typical steps include:

- Identify the credential type: OIDC session, PAT, deploy token, registry token, cloud access key, signing key, or Kubernetes credential.
- Record principal, scope, resources, and audit references.
- Halt new session issuance by suspending the identity or trust relationship.
- Revoke sessions/tokens/keys via provider mechanisms; save timestamp and outcome.
- Rotate static credentials and update necessary consumers.
- Check how long old sessions remain valid and what actions were taken.
- Monitor audits to detect the old principal continuing to call APIs.

Do not merely remove the secret from CI settings. Issued sessions may remain active; tokens may reside in process memory; keys may have been copied elsewhere. If a credential is shared across multiple jobs, assess the impact of revocation and create separate identities during recovery.

## 11. Pausing Queued or In-Progress Deployments

Before pausing a rollout, verify the controller and true deployment state. A CI job may only submit a request; the target system actually drives the rollout.

Verification steps:

1. Record deployment ID, resource ID, cluster/account, namespace, and environment.
2. Record artifact/image digest, revision, manifest/config version, and release record.
3. Determine whether the rollout is queued, progressing, paused, completed, or failed.
4. Identify which instances/pods/replicas received the new version and which remain on the old version.
5. Pause the rollout via the controller's official mechanism if necessary.
6. Check whether the controller continues reconciling or auto-retrying.
7. Record post-pause state and operations accepted beforehand.
8. Hand off rollback/forward-fix decisions to the service owner per runbook.

Do not assume rollback is safe by default. Database migrations, queue formats, schemas, or external APIs may have changed. If a migration is running, do not arbitrarily kill processes; evaluate transactions, checkpoints, and recoverability with the database owner.

If a deployment has completed, pausing primarily prevents subsequent releases and holds the current state for evaluation. Workload isolation or traffic shifting may be required if active exploitation is suspected, but that is a separate production containment decision rather than an automatic consequence of freezing the pipeline.

## 12. Separating Pause from Delete, Rollback, and Remediation

The operations below serve different purposes and should not be bundled into a single "cleanup" action.

| Operation | Purpose | Evidence Impact |
|---|---|---|
| Pause/freeze | Prevent further activity | Usually preserves data if designed properly |
| Cancel job | Stop a specific CI process | May lose transient output or alter process state; logs must be kept |
| Revoke credential | Stop a principal from continuing access | May affect audits/sessions; record IDs and timestamps |
| Quarantine artifact | Prevent artifact consumption | Keeps content for investigation while marking it unreleasable |
| Delete artifact | Remove data from registry/store | Can destroy evidence and does not recall downloaded copies |
| Rollback | Return to a previous version | Changes production state; record pre-/post-digests and revisions |
| Rebuild | Produce new artifact from source/toolchain | Does not replace keeping the old artifact and its evidence |
| Eradication | Remove root cause/persistence | Can destroy the scene; coordinate with evidence collection |

Never delete suspicious artifacts simply to tidy up the registry. Never roll back before recording running digests/revisions. Never rebuild and overwrite an old tag without preserving the relationship between old and new artifacts. Every change must have a record so investigation and audit can reconstruct the state.

## 13. Chain of Custody for Pipeline Evidence

Chain of custody tracks who collected, accessed, transferred, and stored evidence. This is particularly important for internal investigations, vendor coordination, or legal requirements.

For each evidence item, record:

- Evidence ID and description.
- Origin: CI platform, runner, registry, IAM provider, signer, or deployment control plane.
- Object identifier: run ID, job ID, runner ID, digest, session ID, or audit event ID.
- Source creation time and collection time; timezone/offset.
- Person or service performing collection.
- Export/capture method and tool version if applicable.
- Checksum/hash of the collected copy.
- Storage location, classification, and access permissions.
- Every transfer, access, or copy creation.
- Any redaction or transformation applied to shared copies.

Keep originals read-only; if sensitive data must be masked, create a derived copy and link it to the original evidence. Never modify raw logs directly or strip important metadata. Hashes detect post-collection changes but do not prove the original source was authentic; verify the source and collector.

## 14. Preserving Volatile Data and Ephemeral State

Some evidence disappears when a job ends, a runner is destroyed, or a token expires. Prioritize capturing needed metadata before taking actions that destroy state.

Examples of volatile data:

- Process trees, containers, network connections, and sockets on a runner.
- OIDC claims, role session IDs, token issuance/expiration metadata.
- Active job logs, step outputs, and event payloads.
- Upload sessions, multipart uploads, or in-flight registry operations.
- Deployment rollout state, controller events, and replica distributions.
- Cache/workspace references, temporary volumes, and ephemeral disks.
- Temporary approvals/sessions in change management or environment gates.

Never save plaintext bearer tokens or private keys to preserve volatile state. Record validated claims, IDs, timestamps, issuer/audience/subject, and audit references. If memory/disk capture is needed, follow regulations, privacy policies, and organizational forensic procedures; only authorized personnel should execute it.

If immediate revocation is required to stop damage, do not delay just to wait for a full capture. Record pre-/post-state where feasible and document why containment took priority.

## 15. Example Release-Pause Runbook Preserving Evidence

Runbooks must be tailored to your CI platform, registry, and deployment controller. Reference sequence:

1. Incident commander confirms the signal and opens an incident record.
2. CI owner records run/job IDs, events, refs, workflow revisions, runner IDs, and queue state.
3. Evidence custodian exports necessary logs/audits, recording checksums and storage locations.
4. CI owner pauses the release queue or disables triggers within the approved scope.
5. IAM owner halts new session issuance/revokes credentials if abuse indicators exist.
6. Runner owner drains/isolates suspicious runners after capturing necessary evidence.
7. Registry owner quarantines digests or blocks promotion; retains package metadata and audits.
8. Signing owner suspends affected signers/keys and preserves signing records.
9. Service owner verifies rollout/runtime state; pauses controller if changes continue.
10. IC confirms the pause took effect across each control plane and updates the incident timeline.
11. Technical lead maps involved artifacts, principals, repositories, and environments.
12. Do not lift the freeze until an approved recovery decision is made.

Order may vary with urgency. For example, if credentials are actively being used to delete artifacts, IAM/registry containment may need to run concurrently with log export. What matters is recording the actual sequence and impact of each action.

## 16. Sample Hold Request Record

The template below standardizes scope, owners, and confirmation of effectiveness. This is an illustrative structure, not a mandatory schema for any single CI platform.

```yaml
incident_id: INC-<ID>
hold_id: HOLD-<ID>
requested_by: <AUTHORIZED_PRINCIPAL>
approved_by: <APPROVER_OR_POLICY_REFERENCE>
scope:
  repository: <REPOSITORY_ID>
  workflow: <WORKFLOW_PATH_AND_REVISION>
  ref: <BRANCH_OR_TAG>
  environment: <STAGING_OR_PRODUCTION>
  artifact_digest: sha256:<DIGEST_IF_KNOWN>
actions_blocked:
  - publish
  - promote
  - deploy
evidence:
  run_ids: [<CI_RUN_ID>]
  job_ids: [<CI_JOB_ID>]
  runner_ids: [<RUNNER_ID>]
  audit_references: [<AUDIT_EVENT_REFERENCE>]
  artifact_references: [<REGISTRY_REFERENCE>]
started_at: <RFC3339_TIMESTAMP>
review_at: <RFC3339_TIMESTAMP>
state: active
owners:
  ci_platform: <OWNER>
  identity: <OWNER>
  artifact: <OWNER>
  deployment: <OWNER>
```

Values in angle brackets are placeholders. Never record secrets or tokens in the record. If a scope field is unknown, write `unknown` with a verification owner; do not fill in guessed values. Every scope change or hold release should create a new audit event rather than overwriting the original history.

## 17. Verifying the Pause Took Effect

Sending a pause request does not prove activity has stopped. Verify directly from the actual control systems.

Confirmations should include:

- No new releases/jobs within scope are queued or started.
- Pending jobs cannot auto-restart while the freeze remains active.
- Cancelled jobs have terminated; associated processes/runners are inspected.
- New credentials/sessions cannot be issued from locked trust relationships.
- Old sessions are revoked or have a known expiration and corresponding containment controls.
- Quarantined artifacts/digests cannot be promoted/deployed through primary paths.
- Locked signer identities do not continue signing new requests.
- Deployment controllers do not continue rolling out outside documented decisions.
- Audit logs record the principal, timestamp, scope, and operation outcome.
- Other workflows/repositories sharing components are evaluated and not overlooked.

If a control plane does not respond or state cannot be verified, mark `unknown` and escalate. For production releases, do not assume permission to proceed simply because the pause API returned no error.

## 18. Common Mistakes When Pausing

| Mistake | Consequence | Remediation |
|---|---|---|
| Cancelling a workflow without saving run/job metadata | Loss of traceability or difficulty recovering logs | Record IDs, events, refs, runners, and export logs before/concurrently |
| Immediately deleting suspicious artifacts | Loss of evidence regarding content and publishing source | Quarantine by digest and retain controlled forensic copy |
| Deleting only tags | Old digests can still be pulled or deployed | Block digests and check downstream consumers |
| Deleting runners/workspaces before assessing evidence | Loss of logs, process state, and persistence traces | Drain/isolate; collect evidence when safe |
| Deleting only secrets in CI settings | Issued sessions/tokens may remain valid | Revoke at provider and inspect audits/sessions |
| Assuming cancelling a job stops the deployment controller | Rollouts may continue on target systems | Inspect actual controller and resource state |
| Rolling back immediately without recording revisions/digests | Loss of pre-rollback state information | Record runtime state, digests, and approvals before acting |
| Unscoped organization-wide freeze | Causes disruption outside incident scope | Scope by service, environment, identity, or artifact |
| Lifting freeze when alerts vanish | Root cause or persistence may still exist | Require explicit recovery criteria and approvals |
| Saving only screenshots | Lacks structured logs, metadata, and chain of custody | Export raw data, hash, and record source/collector |
| Recording secrets in incident tickets | Creates another credential exposure vector | Store IDs/references, never secret values |

## 19. Pausing and Evidence Preservation Checklist

- [ ] Incident ID, coordinator, rationale, and severity are recorded.
- [ ] Pause scope is defined by repository/workflow/ref/run/identity/digest/service/environment.
- [ ] Queued jobs, running jobs, publishing, and rollout states are verified.
- [ ] Run/job IDs, events, actors, commits, workflow revisions, and runner IDs are recorded.
- [ ] Raw logs/audits are exported or preserved per procedure before destructive actions when safe.
- [ ] Suspicious runners are drained/isolated; volatile evidence is evaluated before destroying instances.
- [ ] Affected credentials/sessions are revoked/rotated at the provider; IDs and timestamps saved.
- [ ] Artifacts/packages are quarantined by digest; tags, registry audits, and downstream consumers reviewed.
- [ ] Signing requests, signer identities, key/certificate IDs, and attestation references are preserved.
- [ ] Deployment controller/runtime state is verified; never assume CI cancel stopped the rollout.
- [ ] Rollback, deletion, and remediation are separated from the pause action.
- [ ] Evidence records source, timestamp, collector, checksum, storage location, and access permissions.
- [ ] Plaintext secrets/tokens/private keys do not appear in records or shared logs.
- [ ] Pause is verified across each control plane; unknown states are escalated.
- [ ] Freeze has an owner, review timestamp, and clear lifting conditions.

## 20. Conditions to Resume Publishing After a Pause

A pause should only be lifted when owners verify that related root causes have been addressed and release-readiness conditions are met. Never use elapsed time or alert disappearance as the sole criterion.

Before reopening:

- Root cause and impact scope are updated.
- Workflows, actions, runners, and toolchains are verified or rebuilt from trusted sources.
- Affected credentials/sessions/keys are revoked/rotated; trust policies are verified.
- Suspected artifacts are quarantined and release records specify permitted digests.
- New artifacts have matching provenance, SBOM, signatures, and test/scan evidence bound to the digest.
- Mandatory security gates run with scanner/database/policy versions meeting freshness requirements.
- Approvals are granted for the exact artifact digest and environment.
- Deployment controllers, identity scopes, and audits are confirmed.
- Heightened monitoring and an appropriate rollback/forward-fix plan are in place.
- An authorized individual lifting the freeze has recorded the decision and rationale.

Recover in stages: read-only/validation, trusted build, publish to a test area, deploy to staging, canary production, and then expand. If mismatched evidence, anomalous identities, or runner drift appear, return to the corresponding pause state and update the incident record.

Pausing publishing or deployment effectively is a controlled operation, not a wipe-clean action. Block the right queues, identities, digests, or environments; keep raw logs, artifacts, metadata, and runtime state needed for investigation; document chain of custody; and verify directly on actual control planes. Once recovery conditions are met, reopen only the approved scope and deploy exact artifacts with valid digests, provenance, signatures, and security evidence.
