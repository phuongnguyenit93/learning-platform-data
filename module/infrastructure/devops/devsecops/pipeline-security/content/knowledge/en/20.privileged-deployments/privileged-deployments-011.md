# Preparing Emergency Stop Mechanisms Without Creating Permanent Bypasses

In the `DEVSECOPS_PIPELINE_SECURITY` module, pipelines can automatically build, sign, publish, and deploy artifacts across multiple environments. When an artifact shows signs of compromise, a signer leaks, a runner is hijacked, or a release workflow malfunctions, organizations need a way to halt releases and deployments fast enough to prevent damage from spreading. This mechanism is commonly called an *emergency stop*, *deployment freeze*, or *kill switch*.

An emergency stop requires clear activation authority, explicit impact scope, a control path independent of the failing pipeline, and a controlled recovery process. It must block dangerous activity without turning into a permanent shortcut to bypass approvals, security gates, or release procedures. Emergency stop authority and control-bypass authority are two distinct capabilities; by default, only stop authority is needed, while any release exception requires separate approval, time limits, and auditing.

## 1. When Must Pipelines or Deployments Be Stopped?

An emergency stop should not merely be a "cancel workflow" button. Incidents can occur across multiple layers: source, workflow, runner, credential, registry, artifact, signer, or target environment. Stop actions must correspond to observed indicators and impact scope.

Situations typically requiring activation:

- An artifact or dependency shows signs of tampering, poisoning, or containing unverified payloads.
- A signing key, workload identity, or deploy credential leaks, is used out of policy, or shows signs of compromise.
- A release workflow executes from an unauthorized branch, tag, repository, or reusable workflow.
- A privileged runner is compromised, spawns unknown processes, or executes untrusted source code.
- Provenance, digests, signatures, or test evidence mismatch the artifact queued for publish/deploy.
- Security scanners, policy engines, or approval services fail, rendering mandatory gates unverifiable.
- Unauthorized edits appear on deployment manifests, environment protections, IAM/RBAC, or OIDC trust policies.
- An active deployment causes severe outages or alters data in ways requiring halting subsequent rollouts.
- Incident response orders a release freeze while assessing blast radius.

Not every build failure warrants halting the entire organization. Identify involved environments, repositories, artifacts, services, runner pools, and credentials. If only one staging service is affected, halting just staging or that service's releases avoids collateral disruption. If a shared signer or organization-wide trust policy shows signs of compromise, broader scope may be needed.

## 2. Distinguishing Stopping Releases from Stopping Running Systems

"Emergency stop" can mean different things. Without distinguishing them, an action could shut down production services when the goal was merely blocking new artifacts from deploying.

| Action | Goal | Impact to consider |
|---|---|---|
| Freeze release | Block new release creation or artifact promotion | Current services keep running; new patches may be delayed |
| Pause deployment queue | Prevent queued deploy jobs from starting | Must determine which jobs already entered mutation stages |
| Cancel in-flight deployment | Halt ongoing rollout | Can leave partial state; inspect controller and rollback behavior |
| Revoke deployment identity | Stop principal from calling deploy APIs | May impact other legitimate jobs sharing that principal/session |
| Quarantine artifact | Prevent specific digest from being consumed | Does not automatically remove artifacts already copied or deployed |
| Disable compromised runner | Prevent runner from picking up new jobs and isolate host | Preserve evidence before rebuilding or terminating machine |
| Rollback | Revert to a previously known version | May be unsafe if schemas/data changed or the older version has vulnerabilities |
| Stop production workload | Shut down running application | Can cause outages or loss of transaction processing |

By default, pipeline emergency stops should prioritize blocking releases/promotions and halting new deploys. Never automatically shut down production processes or roll back every service without impact assessment. Rollback is a distinct operational decision requiring target version identification, data compatibility checks, and authorized approval.

## 3. Designing Independent Stop Layers

A kill switch living solely inside workflow YAML can fail if the workflow or repository itself is compromised. Multiple control layers are needed, each with distinct scope and permissions.

Common layers:

1. **Release control:** place a freeze state on a repository, service, environment, or entire release train.
2. **CI orchestration:** pause queues, reject new release jobs, or cancel queued/running deploy jobs per policy.
3. **Identity control:** disable trust relationships, revoke sessions, or block suspected compromised deploy/sign roles.
4. **Artifact control:** quarantine digests, block tag promotion, or reject artifacts missing from allowlists.
5. **Runner control:** drain runners from pools, block new job pickup, and isolate suspicious instances.
6. **Deployment control plane:** reject mutations on specific environments or resources while a freeze remains active.
7. **Network control:** restrict runner connectivity to control planes, registries, or production endpoints if containment demands it.

Not every layer needs activation in every incident. Runbooks must map indicators to specific actions and designate who holds execution authority. Critical layers should be controlled from an independent administrative system with MFA, auditing, and access separated from suspected compromised runners/jobs.

## 4. Freeze Mechanisms Must Be Independent of Halted Workflows

If a workflow reads an `EMERGENCY_STOP` variable inside the same repository, anyone able to edit workflows or run code in the job can bypass the check. If secrets controlling the kill switch reside on the same runner, runner compromise disables the stop mechanism.

Design principles:

- Store freeze state inside an independently protected control plane or policy service.
- Allow only administrative principals to activate or lift freezes; regular CI jobs get read-only state access if needed.
- Workflows must never have permission to edit policies, clear freezes, or swap approvers.
- Stop APIs require strong authentication, scoped authorization, and immutable auditing.
- Deployment services must verify freeze state before accepting mutations, rather than relying solely on a YAML step.
- If the policy service cannot verify state for production releases, fail closed: accept no new deploys until verified.
- Maintain an out-of-band administrative path for when the CI platform or repository fails.

Freeze state can live in a policy engine, deployment controller, or change management system. Crucially, the halted job lacks write access to that decision store. Never use workspace files, branch variables, or caller-supplied inputs as the sole source of a kill switch.

## 5. Defining Stop Scope Before Activation

Overly broad scopes can cause unnecessary outages; overly narrow scopes leave attack paths open. Every stop request must specify blocked targets and actions.

| Scope | Example | Questions to answer |
|---|---|---|
| Single job/run | A deployment run carrying a wrong digest | Has the job already created sessions or altered resources? |
| Single workflow | Release workflow using a compromised action | Do other workflows invoke the same reusable workflow/action? |
| Single repository | Repository with compromised source or credentials | Do other services consume packages/artifacts from this repo? |
| Single service | Specific API with suspect artifacts | Does the service share signers, registries, or deploy roles? |
| Single environment | Production releases impacted | Should staging/test stay open for investigation or remediation? |
| Runner pool | Self-hosted runners showing compromise signs | Is the pool shared across repositories or trust levels? |
| Signer/identity | Signing key or role suspected leaked | Which artifacts/digests did that identity sign during which window? |
| Organization-wide | Shared trust root or control plane compromised | Are any isolated services still safe and required to stay up? |

Runbooks should pre-define valid scopes like `service/staging`, `service/production`, `release-workflow`, `runner-pool`, or `signer-identity`. Avoid untargeted "stop everything" commands lacking criteria or impact assessment. If organization-wide scope is necessary, record explicit justification and authorized approvers.

## 6. Activation Authority and Segregation of Duties

Emergency stop activation permissions must be broad enough for on-call responders to act swiftly, yet must not be handed to every developer or every CI job. Activation authority does not equate to permissions to edit IAM, alter release policies, or self-issue production credentials.

Roles may include:

- **Incident commander:** determines incident severity and freeze scope.
- **Security/on-call responder:** verifies signals, triggers containment, and preserves evidence.
- **Release/platform owner:** manages queues, runners, artifact promotion, and deployment controllers.
- **Environment owner:** assesses staging/production impact and recovery prerequisites.
- **Independent approver:** confirms lifting freezes or authorizes privileged recovery operations.
- **Auditor/reviewer:** inspects timeline, exercised privileges, and post-incident evidence completeness.

During emergencies, authorized responders may activate a freeze immediately to contain damage, followed by mandatory confirmation/review within a short window. Lifting freezes or granting release exceptions requires stricter independent controls, especially for production.

Never allow the same workflow to detect an error, set a freeze, lift the freeze, and redeploy without approval. Separate stop authority from recovery and release authority to prevent a single identity from controlling the entire chain.

## 7. Break-Glass Is a Time-Limited Exception, Not a Permanent Bypass

Some incidents require emergency access to control planes or production environments when normal workflows are unavailable. This is *break-glass access*. It must be separately engineered, tightly bounded, and auto-expiring.

A secure break-glass process requires:

- Strongly authenticated individual identities, MFA, and controlled devices/access conditions.
- Temporary Just-in-Time (JIT) roles, never standing administrative privileges.
- Explicit resource/action scopes and target environments.
- Mandatory justification, incident/ticket ID, and accountable owner.
- Short durations with automatic expiration and session/credential revocation.
- Independent approval or mandatory post-incident review when circumstances cannot wait.
- Session recording/audit logs and alerts when privileges activate.
- Prohibiting trust policy changes or audit log deletion within the same session.
- Immediate post-incident review and deletion of temporary rights upon completion.

Break-glass must never create a shared account with a fixed password, a non-expiring access key, or an always-runnable `force-deploy` workflow. If an emergency account must be maintained, protect credentials in a vault, enforce dual custody, test periodically, and ensure it is never used in daily operations.

## 8. Halting Queued Jobs, Active Queues, and In-Flight Deployments

Incidents can strike when new jobs are queued, jobs have started without mutating resources yet, or rollouts have partially applied. Each state demands different handling.

| State | Recommended action | Post-action verification |
|---|---|---|
| Release job not started | Block dispatch/queue or activate release freeze | No new jobs clear gates |
| Job building/testing | Let finish if no execution/credential risk; otherwise cancel and isolate runner | Processes stopped, outputs marked untrusted |
| Job awaiting deploy | Cancel or hold before state-mutation step | Queues do not auto-resume while freeze stays active |
| Deployment pre-resource-mutation | Stop prior to API mutation | No unexpected changes in audit logs |
| Rollout partially applied | Pause rollout via controller; assess state | Identify updated revisions/pods/instances |
| Migration running | Assess atomicity and data state; do not kill blindly | Check transactions, schemas, and resume/rollback options |
| Deployment completed | Freeze new releases; decide rollback/forward-fix separately | Inspect actual digest, health, and data |

Never assume canceling a workflow cancels all effects. API calls may already have been accepted; cloud operations or Kubernetes controllers can continue after jobs exit. Runbooks must verify control-plane and resource states after issuing stops.

For migrations or data changes, never kill processes automatically if doing so risks corrupting state. Follow application/database procedures to inspect transactions, locks, checkpoints, and recovery options.

## 9. Scoped Identity and Credential Revocation

When credential exposure is suspected, prevent the principal from acting further. However, revoking a shared identity can disrupt multiple legitimate services.

Prioritize:

1. Identify affected principals, roles, sessions, token/key IDs, and resource scopes.
2. Stop issuing new sessions by disabling trust mappings or blocking principals.
3. Revoke existing sessions/tokens where providers support it; note some issued tokens remain valid until TTL expiry.
4. Rotate static credentials or revoke keys per provider procedures.
5. Check whether other services/jobs share the same principal.
6. Replace with dedicated identities carrying narrow scopes and verified trust policies.
7. Audit logs for actions taken during the potential exposure window.

Do not merely remove secrets from CI settings and assume old tokens lost validity. Revoke at the credential issuer and inspect active sessions. For OIDC, blocking trust policies prevents new sessions yet may not immediately kill existing sessions; account for session durations and provider revocation capabilities.

## 10. Quarantining Artifacts and Blocking Promotion by Digest

When a specific artifact is suspected compromised, block its digest rather than merely deleting or moving tags. Tags can be recreated or pointed to other digests; consumers can still pull old artifacts directly by digest.

Quarantine measures:

- Flag the digest as blocked/revoked in release policy or the artifact registry.
- Block signing, promotion, and deployment of that digest.
- Record justification, incident ID, timestamp, and decision-maker.
- Identify all tags, package versions, and image manifests referencing the digest.
- Identify services/environments that consumed the digest prior to blocking.
- Preserve forensic evidence; keep a copy in an isolated read-only store if needed.
- Rebuild from verified sources/toolchains, produce a new digest, and re-run gates.

Registry quarantine does not automatically recall artifacts already downloaded or running. Deployment inventories must reveal where digests exist across environments. If already deployed, decisions to roll back, forward-fix, or isolate workloads must rest on service risk assessment.

## 11. Isolating Suspected Compromised Runners and Workflows

Compromised runners can retain tokens in memory, processes, filesystems, or network sessions. Canceling jobs alone fails if the host keeps accepting jobs or holding credentials.

Containment actions:

- Drain runners from pools and block new job pickup.
- Revoke runner registrations/tokens and associated identities.
- Isolate networking per runbook to stop outbound connections or lateral movement.
- Terminate process trees/job containers per runner management mechanisms.
- Preserve necessary snapshots/logs/evidence before deleting or rebuilding instances.
- Identify caches, workspaces, volumes, and artifacts potentially written by the runner.
- Rebuild runners from verified images; never return old machines to pools merely because jobs finished.
- Audit runner group access and repository/workflow allowlists.

Even for ephemeral runners, confirm disks, volumes, caches, and snapshots were destroyed or isolated. For persistent runners, inspect for leftover state before accepting new jobs. Never investigate on a production-privileged runner by running further uncontrolled scripts.

## 12. Freeze State Model and Expiration Rules

A freeze should be a structured state, not an unowned environment variable. Every record requires scope, reason, activator, timestamps, expiration rules, and current state.

A record can include:

| Field | Purpose |
|---|---|
| `freeze_id` | Unique identifier for the stop event |
| `scope` | Repository, service, environment, runner pool, signer, or digest |
| `actions_blocked` | Publish, sign, deploy, promote, or accept jobs |
| `reason` | Incident summary and activation criteria |
| `incident_id` | Linked incident/ticket |
| `activated_by` | Principal who activated the freeze |
| `activated_at` | Start timestamp |
| `expires_at` | Expiration timestamp or mandatory review deadline |
| `approver` | Independent reviewer/approver if applicable |
| `state` | Active, under-review, cleared, or expired per internal schema |
| `evidence_refs` | Logs, alerts, digests, run IDs, and related records |

Never allow freezes to auto-expire and silently reopen production deploys while incidents remain unresolved. Deadlines should transition to `under-review` or hold the freeze until explicit extension/clearance decisions occur. Auto-expiration suits temporary credentials/sessions; for freezes shielding production, prevent reopening merely because a timer elapsed.

Lifting a freeze must be an audited action with an accountable owner, justification, and verified recovery criteria. Never let frozen workflows auto-extend or clear their own freeze states.

## 13. Emergency Stop Activation Procedure

A short, clear, rehearsed runbook helps responders act consistently under pressure.

1. **Confirm signals:** identify alerts, findings, or anomalous actions; record timestamps and sources.
2. **Select scope:** affected repositories/services/environments/digests/identities/runner pools.
3. **Select stop targets:** new releases, queues, in-flight deployments, credentials, artifact promotion, or runners.
4. **Notify incident commander:** designate coordinator and environment owners.
5. **Activate freeze:** use independent control plane, authorized principal, and incident ID.
6. **Additional containment:** revoke identities, quarantine digests, drain runners, or restrict networks per indicators.
7. **Verify effectiveness:** check queues, APIs, registries, cloud/Kubernetes audits, and deployment controllers.
8. **Preserve evidence:** capture run IDs, commits, digests, role sessions, logs, and resource states.
9. **Assess blast radius:** identify other involved artifacts/deployments/credentials.
10. **Recovery decision:** lift freeze only after root cause is resolved and gates/identities are verified.

If freeze state cannot be verified or the control plane is unresponsive, new production releases should be denied until status is confirmed. Never build a bypass workflow to keep releasing while control systems are broken.

## 14. Controlled Unfreeze and Recovery Procedure

Lifting a freeze is not simply toggling a queue back on. Before recovery, prove incident vectors are closed and new artifacts comply with policy.

Recovery checklist:

- Root cause and impact scope are documented.
- Affected runners/identities/keys are isolated, revoked, or rebuilt.
- Trust policies, workflows, actions, and runner images are fixed and reviewed.
- Suspect artifacts are quarantined; permitted release digests are identified.
- New builds run from trusted sources and builders.
- Provenance, SBOMs, signatures, tests, and security gates are verified on new digests.
- Approvals are issued for exact digests and environments.
- Canary or partial rollouts execute where appropriate.
- Health checks, metrics, and audits are monitored after reopening.
- Freeze is cleared by an authorized principal with approval/auditing.

Never reuse credentials or runners solely because alerts quieted down. If full remediation cannot finish immediately, a narrow scope may reopen with approved compensating controls, yet never skip basic integrity checks, signer identity validation, or artifact verification.

## 15. Example Policy Blocking Deploys During an Active Freeze

The pseudocode below illustrates how a deployment controller or policy service checks freeze state independently of workflows:

```text
function authorize_deployment(request):
    freeze = trusted_control_plane.get_freeze_state(
        repository=request.repository,
        service=request.service,
        environment=request.environment,
        artifact_digest=request.artifact_digest
    )

    if freeze.state == "active" and freeze.scope_matches(request):
        audit.deny(
            request_id=request.id,
            freeze_id=freeze.id,
            reason="emergency-freeze"
        )
        return DENY

    require request.identity is approved_for(request.environment)
    require request.artifact_digest is verified_and_allowed
    require request.provenance_and_security_gates are valid
    require request.approval matches request.artifact_digest

    return ALLOW
```

This is pseudocode, not a platform-specific API. `trusted_control_plane` must be a protected state store outside workflow write access; `scope_matches` must cleanly handle wildcards, inheritance, and precedence. If the service cannot read freeze state for production, policy should deny new deploys rather than default to allow.

Never allow callers to supply `freeze.state=cleared` or self-assert `approved`. Freeze records and approvals must be authenticated by separate identities, stored in audited repositories, and protected with write controls.

## 16. Example Activation and Unfreeze Runbook

A runbook can adopt the following structure to prevent missing critical details during incidents:

```text
EMERGENCY STOP REQUEST

Incident: INC-<ID>
Requested by: <AUTHORIZED_PRINCIPAL>
Reason: <OBSERVED_SIGNAL>
Scope: <REPOSITORY | SERVICE | ENVIRONMENT | RUNNER_POOL | DIGEST>
Blocked actions: <PUBLISH | SIGN | DEPLOY | PROMOTE | NEW_JOBS>
Affected refs/digests: <EXACT_REFS_AND_DIGESTS>
Start time: <RFC3339>
Review deadline: <RFC3339>
Incident commander: <OWNER>
Evidence: <LOGS_ALERTS_RUN_IDS>

Verification:
- Release queue blocked: <YES/NO>
- In-flight deployment status checked: <YES/NO>
- Identity/session contained: <YES/NO/NOT_APPLICABLE>
- Artifact quarantine applied: <YES/NO/NOT_APPLICABLE>
- Runner isolated: <YES/NO/NOT_APPLICABLE>

RECOVERY APPROVAL
- Root cause addressed: <REFERENCE>
- New artifact digest: <DIGEST>
- Required gates verified: <REFERENCES>
- Environment approval: <APPROVER_AND_TIME>
- Freeze removal approved by: <INDEPENDENT_PRINCIPAL>
- Monitoring window: <DURATION>
```

Bracketed values are fields to fill in, not credentials or runnable commands. Store runbooks inside incident/change management systems with access controls and auditing; never place secrets in tickets or public logs.

## 17. Testing Kill Switches Without Causing Outages

An unrehearsed stop mechanism can fail when needed: activation permissions expired, control-plane APIs unreachable, queues keep draining, or freezes fail to propagate to deployment controllers.

Testing should occur in test/staging environments or via non-disruptive simulations:

- Activate a freeze for a test service and confirm new deploys are rejected.
- Confirm out-of-scope services/environments keep operating.
- Confirm queued jobs do not auto-resume after freeze activation.
- Inspect handling of running jobs and partial rollouts.
- Test session/credential revocation and propagation latency.
- Confirm drained runners pick up no new jobs.
- Confirm quarantined digests cannot be promoted/deployed.
- Simulate unresponsive control plane and confirm fail-closed behavior for production releases.
- Lift freeze using an authorized principal, require approval, and verify audits.
- Confirm break-glass roles expire and lose access after the configured window.
- Verify logs contain incident ID, scope, actor, timestamps, and actions.

Never test kill switches by revoking live production credentials or halting live services during business hours without an approved change plan. Use test resources, dummy tokens, sample digests, and tabletop exercises. For production, verify read/status permissions and rehearse approval flows without running disruptive actions.

## 18. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Kill switch lives inside the halted workflow | Compromised workflows can skip or edit checks | Use an independent control plane/policy service |
| Single unscoped global stop button | Can cause broader outage than the incident | Scope by service, environment, identity, or digest |
| Canceling workflows only | API calls/controllers can keep mutating resources | Inspect queues, cloud/Kubernetes state, and rollouts post-cancel |
| Stopping production workloads by default | Causes outages when only new releases needed blocking | Distinguish freeze release, pause rollout, and stop workload |
| Shared long-lived break-glass accounts | Credentials become permanent bypasses | JIT, MFA, narrow scope, TTL, audits, and revocation |
| Activator self-clears freeze | A single identity can stop and reopen unchecked | Separate activation authority from unfreeze/approval authority |
| Auto-expiring freezes reopening deploys | Systems can release while incidents remain active | Transition expiry to review; never auto-clear production freezes |
| Deleting suspect artifact tags only | Old digests remain pullable or deployable | Quarantine by digest and inspect deployment inventories |
| Deleting secrets from CI only | Issued sessions/tokens may remain active | Revoke at provider, inspect sessions, and audit |
| Untested kill switches | Runbooks fail during live incidents | Rehearse periodically; test scopes and propagation |
| Missing audit trails | Cannot determine who stopped/cleared or what changed | Immutable audits with incident, actor, scope, and resources |

## 19. Checklist for Preparing Emergency Stop Mechanisms

- [ ] Activation criteria exist by incident type and severity.
- [ ] Release freeze, queue pause, deployment cancel, identity revocation, artifact quarantine, and workload stop are distinguished.
- [ ] Explicit scopes exist by repository, service, environment, runner pool, signer, or digest.
- [ ] Freeze state resides in a control plane independent of affected workflows/runners.
- [ ] Deployment controllers or policy services check freeze state prior to applying changes.
- [ ] Production releases fail closed when freeze state cannot be verified.
- [ ] Activation authority is granted to authorized responders and audited.
- [ ] Unfreeze/recovery approval is separated or requires independent approval.
- [ ] Break-glass uses MFA, JIT, narrow scope, TTL, and automatic revocation.
- [ ] No permanent bypass accounts, tokens, or workflows exist.
- [ ] Procedures cover queues, in-flight jobs, partial rollouts, and running migrations.
- [ ] Suspected compromised identities/sessions can be blocked/revoked; remaining validity windows are assessed.
- [ ] Artifacts are quarantined by digest, with deployment inventories tracing consumption.
- [ ] Runners can be drained/isolated, preserving evidence and rebuilding from clean images.
- [ ] Freeze records capture incident ID, scope, actor, timestamps, justification, and review deadlines.
- [ ] Lifting freezes requires root cause resolution, new artifacts, gates, approvals, and re-verification.
- [ ] Kill switches are rehearsed safely, including confirming unaffected scopes.
- [ ] Immutable audits link CI runs, principals, digests, resources, and stop/recovery actions.

An effective emergency stop must prevent pipelines from continuing to release when evidence or identities are no longer trustworthy, while keeping responses scoped and traceable. Place kill switches in independent control planes, constrain activation rights, separate stop rights from lift rights, and keep break-glass temporary with approval, TTL, and auditing. During recovery, reopen only the exact scope after identities, runners, artifact digests, provenance, and security gates are verified; never let emergencies become permanent bypasses around release controls.
