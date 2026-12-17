# Tracking Changes to Permissions, Secrets, Runners, and Pipeline Configuration

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD logs must answer who changed permissions, who accessed secrets, which runner executed a job, and which pipeline definition built an artifact. If only build command logs are stored, an organization can see that a job failed without knowing who granted deploy rights, which secret was read, whether the runner image changed, or which workflow bypassed a security gate.

Security logs and evidence must connect administrative events with execution activity. A repository permission change can open the door to workflow edits; a modified workflow can request broader tokens; a runner can be registered with privileged labels; a job can read secrets and publish artifacts. When systems log separately, you need a way to link them by actor, resource, run ID, time, source revision, and artifact digest.

The goal of this lesson is to design telemetry tracking four critical change areas: **permissions and identities, secrets, runners/execution machines, and pipeline configuration**. Evidence must include the emitter, trustworthy timestamps, outcomes, before/after state, and links to associated jobs or releases. Logs must never contain secret values, and the evidence store must be protected from the very accounts holding pipeline administrative privileges.

## 1. Distinguishing Operational Logs, Audit Trails, and Evidence

These three data types are related but serve different purposes:

- **Operational logs:** describe activities of jobs, runners, scanners, deploy tools, and supporting services. Examples: checkout started, tests failed, image pushed.
- **Audit trails:** record actions by an actor or service identity against a resource. Examples: who modified `GITHUB_TOKEN` permissions, who added a protected environment reviewer, who read a secret or registered a runner.
- **Evidence:** protected, verifiable data proving an event or state occurred. Examples: signed audit events, configuration snapshots, deployment records bound to artifact digests, provenance verification results.

A `deployment succeeded` log line does not prove the deployment was approved or used a scanned artifact. A `secret accessed` audit event does not prove the secret value stayed out of console output. A workflow snapshot does not prove that workflow actually executed. Combine sources and link them via shared identifiers.

| Audit question | Appropriate data source |
|---|---|
| Who changed repository or project permissions? | Source control/CI platform and identity provider audit logs |
| Which workflow revision was executed? | Run metadata, source commit, workflow path/revision, and reusable workflow references |
| Which secret was accessed, and by which job? | Secret manager audits, workload identity logs, and CI run metadata |
| Which runner executed the job? | Runner control plane, host/VM inventory, image digest, and job assignment logs |
| What permissions did the job hold at runtime? | Token/permission settings, OIDC claims, IAM decisions, and policy snapshots |
| Which artifact was published and deployed? | Registry audits, artifact digests, provenance, approvals, and deployment records |
| Under which policy did the security gate run? | Scanner execution records, report digests, policy versions, and gate decisions |

## 2. Defining the Scope of Events to Track

Do not collect only what the CI platform shows in its UI. Identify resources and actions capable of altering trust boundaries.

### Permissions and Identities

- Adding, removing, or modifying members, teams, groups, roles, and service accounts.
- Changing repository/project visibility or ownership.
- Changing default token permissions, job token allowlists, and workflow permissions.
- Granting, editing, or revoking cloud IAM, Kubernetes RBAC, registry roles, and secret manager policies.
- Modifying OIDC trust policies, issuers, audiences, subject conditions, or federated credentials.
- Adding new bots, deploy keys, app installations, or integrations.
- Modifying branch protection, tag protection, CODEOWNERS, and required reviews.

### Secrets and Credentials

- Creating, updating, rotating, disabling, revoking, or deleting secrets.
- Changing secret scopes, environment bindings, access policies, or secret references.
- Secret manager issuing tokens/sessions/certificates to workloads.
- Jobs or principals reading secrets, fetching secret versions, or invoking signing operations.
- Denied secret accesses, access spikes, or requests from unfamiliar runners/identities.
- Expired credentials, failed rotations, or keys flagged as compromised.

### Runners and Execution Machines

- Runners being created, registered, deregistered, paused, resumed, or transferred across owners.
- Changes to labels, groups, executors, service accounts, networks, volumes, or privileges.
- Runner image/base image updates; changes to image digests or bootstrap scripts.
- Job assignments to runners; runners receiving source, artifacts, or secrets.
- Runner reuse, failed cleanup, anomalous processes, or out-of-policy network connections.
- Upgrades to runner agents, plugins, toolchains, or host access rights.

### Pipeline Configuration

- Workflows, `Jenkinsfile`, `.gitlab-ci.yml`, or build definitions added, modified, deleted, or switching revisions.
- Changes to triggers, event filters, branch/tag rules, schedules, and reusable workflow references.
- Changes to job permissions, environments, secret mappings, runner selectors, and cache/artifact paths.
- Security gates disabled, made optional, adding `continue-on-error`, or relaxing thresholds.
- Changes to deployment targets, commands, manifests, Terraform plans, or release approval rules.
- Pipeline actions/plugins/dependencies changing versions or becoming unpinned.

## 3. Building a Unified Event Model

Systems often use different schemas. Normalizing events aids querying and correlation, while raw events must be preserved for investigations if a mapping is flawed.

An audit event should contain these fields:

| Field | Meaning |
|---|---|
| `event_id` | Unique identifier of the event |
| `event_time` | UTC occurrence timestamp with clock source |
| `ingest_time` | Timestamp when the logging system received the event |
| `source_system` | CI platform, SCM, IAM, secret manager, runner controller, or cloud audit |
| `actor` | User, bot, service principal, or workload identity performing the action |
| `actor_type` | Human, service, runner, automation, or system |
| `auth_context` | Issuer, subject, session ID, authentication method, and MFA context if any |
| `action` | Specific action: grant, revoke, read, update, register, deploy, etc. |
| `target` | Affected resource ID/URI |
| `change` | Before/after state or diff filtered of sensitive data |
| `result` | Success, denied, failed, or partially applied |
| `reason` | Reason, ticket/change ID, or policy decision |
| `repository/project` | Stable ID of the related project |
| `workflow/run/job` | Workflow identity, run ID, and job ID |
| `source_revision` | Commit SHA or build definition revision |
| `runner_identity` | Runner/VM/pod ID and image digest |
| `artifact_digest` | Artifact digest if the event relates to build/release/deploy |
| `policy_version` | Policy version enforced at decision time |
| `correlation_id` | Key linking events across systems |
| `integrity_metadata` | Signature, sequence number, or hash chain reference if supported |

Not every source provides all fields. Never fill in speculative values; retain `null` or `unknown` status and record which source lacked data. Keep event time separate from ingest time to detect delayed logs or clock skew.

### Example Normalized Event

```json
{
  "event_id": "evt-01JXYZ123",
  "event_time": "2026-12-14T09:32:11Z",
  "ingest_time": "2026-12-14T09:32:13Z",
  "source_system": "ci-control-plane",
  "actor": "user:release-admin-42",
  "actor_type": "human",
  "action": "workflow_permission_changed",
  "target": "repo:payments-api/.github/workflows/release.yml",
  "change": {
    "before": {"contents": "read"},
    "after": {"contents": "write", "id-token": "write"}
  },
  "result": "success",
  "reason": "change-REQ-1842",
  "repository_id": "repo-184",
  "workflow_revision": "<WORKFLOW_COMMIT_SHA>",
  "correlation_id": "release-change-1842"
}
```

This example contains no credentials. In production, actor IDs and targets must come from authoritative audit sources; diffs must be scrubbed before ingestion to prevent exposing secret values or unnecessary personal data.

## 4. Tracking Permission and Identity Changes

Permissions can change across multiple layers: source control, CI platforms, cloud IAM, Kubernetes, registries, and secret managers. Collect audit logs from each control plane, then join them by actor, resource, and change request.

### Changes Requiring Alerts

- Members elevated from read/write to admin/owner.
- Bots or service accounts added to groups with deploy permissions.
- Default workflow token permissions broadened.
- Job tokens or project access tokens granted access to other projects.
- Branch protection or required reviews disabled.
- Protected environment reviewers removed or approval counts reduced.
- OIDC trust conditions widened to all branches/workflows.
- Cloud roles granted wildcard permissions or IAM administration privileges.
- Kubernetes service accounts bound to `cluster-admin` or sensitive roles.
- Registry credentials shifted from pull-only to push/delete.

### Recording Before and After State

An event stating only `permission updated` rarely suffices to assess impact. Store permission/role names, scopes, resources, principals, before/after states, and approvers. For large JSON/YAML policies, store digested snapshots or diffs in the evidence store; log events need only keep references and filtered summaries.

Never log full access tokens or credentials inside diffs. If policies contain embedded secrets or certificate private material, strip them before storage. Keep secret version digests/IDs if linking is needed.

### Comparing Against Permission Baselines

Store approved permission snapshots for repositories, runner pools, and environments. Periodically compare current state against baselines. Alert on drift, including changes made outside pipelines or via admin consoles. Permission baselines need owners and reviews; never auto-update baselines upon detecting drift.

## 5. Tracking Secret Lifecycles and Accesses

Secret audits must answer which secret was used, by which principal, through which mechanism, at what time, and for which workload. Secret values must neither need to be nor ever be logged.

Key events:

- `secret.created`, `secret.version_added`, `secret.rotated`, `secret.disabled`, `secret.revoked`, `secret.deleted`.
- `secret.read`, `secret.access_denied`, `secret.lease_issued`, `secret.lease_expired`.
- `certificate.issued`, `certificate.renewed`, `certificate.revoked`.
- `signing.requested`, `signing.completed`, `signing.denied`.
- `oidc.token_issued`, `federation.exchange_succeeded`, `federation.exchange_denied`.
- Changes to ACLs, environment bindings, secret scopes, and rotation schedules.

A secret access event should record the secret identifier, version/reference, actor/workload identity, run/job ID, authentication context, action, timestamp, outcome, and target resource. Never log tokens, passwords, private keys, secret payloads, or bearer-token headers.

### Linking Secret Accesses to Jobs

If the secret manager supports workload identity, use claims to tie requests to repository, workflow, job, environment, and audience. Sharing one service account across many runners weakens accountability; separate identities or issue short-lived per-job credentials. Secret manager logs and CI logs need shared correlation IDs or session references.

### Never Treating Masking as Full Protection

Masking only attempts to hide certain strings in logs. Secrets can be encoded, split, transformed, or written to artifacts, caches, process arguments, or temporary files. Control secret provisioning, read permissions, transport, log policies, and cleanup. If a secret value appears in a log, treat it as a credential exposure incident: revoke/rotate and assess who could read the log.

## 6. Tracking Pipeline Configuration Changes

Workflow definitions are code that can grant permissions and define release paths. Every configuration change must be logged as a security change.

Monitor these files and settings:

- GitHub Actions: `.github/workflows/**`, action references, reusable workflows, environments, repository permissions, and branch protection.
- GitLab CI: `.gitlab-ci.yml`, included templates, variables, runner tags, protected branches/environments, and job token allowlists.
- Jenkins: `Jenkinsfile`, shared libraries, folder/job configuration, plugins, credential bindings, and agent labels.
- Tekton/Argo/Spinnaker: Pipelines/Tasks/Workflows/Triggers/Templates, service accounts, RBAC, and deployment policies.
- Build/container: `Dockerfile`, build scripts, build args, base images, package manager configs, and BuildKit settings.
- Release/deploy: Helm charts, Kubernetes manifests, Terraform modules/plans, approval rules, and target environments.

Particularly sensitive changes:

- Adding new triggers or widening branch/tag filters.
- Adding `write`, `id-token`, cloud roles, or secret mappings.
- Removing required checks, scan steps, approvals, or policy evaluations.
- Adding `continue-on-error`, `allow_failure`, or gate skip conditions.
- Switching runner labels to higher-privilege pools.
- Switching actions/plugins from pinned SHAs to mutable tags/branches.
- Adding scripts that fetch and execute code from the Internet.
- Changing artifact sources, cache paths, or dotenv/output propagation.
- Changing deployment targets, clusters, accounts, or namespaces.

### Linking Changes to Reviews

Record commit SHA, pull request/merge request ID, reviewers/approvers, CODEOWNERS decisions, and policy checks. Changes to privileged workflows require pipeline/security owner review. A successful merge log lacking review evidence represents a control gap.

## 7. Tracking Runners and Execution Machines

Runners are where source code and dependencies execute, so machine state must be audited alongside job metadata.

Collect these events:

- Provision/create, register, assign, pause, resume, deregister, and destroy.
- Runner group, labels, executor, service account, owner, and project scope.
- OS image, AMI/container image digest, agent version, plugins, and toolchain inventory.
- Network/security group, subnet, egress gateway, DNS policy, and mounts/volumes.
- Job assignment, source revision, workflow/job ID, start/end times, and exit status.
- Secrets/identities issued to the runner and revocation timestamps.
- Cleanup outcomes, workspace removal, volume deletion, and ephemeral teardown.
- Host security events: privilege escalation, anomalous processes, persistence, file integrity, or out-of-policy outbound connections.

### Runner Images and Configurations Must Have Identifiers

Do not record only `ubuntu-latest`, `windows-runner`, or custom labels. Record image digests/versions, runner agent versions, toolchain manifests, and hardening configurations. When images change, identify which jobs ran on old versus new images. For self-hosted runners, inventories must reflect patch levels, endpoint protection, local admins, Docker daemons, and network placement.

### Ephemeral Runners and Teardown

For ephemeral runners, record creation time, assigned job, identity, image digest, and destruction outcome. If teardown fails, alert and prevent machine reuse for other jobs until resolved. Reusable runners must record cleanup state, workspace paths, and cache scopes; a `job completed` line does not prove the machine is clean.

## 8. Linking Events Across a Run

An incident may begin with a workflow edit, followed by a runner picking up a job, the secret manager issuing a token, the registry receiving a push, and the deployment API modifying an environment. Without linking keys in logs, investigations must stitch timelines manually.

Use an end-to-end identifier chain:

```text
change_request_id
  -> repository_id + commit_sha
  -> workflow_id + run_id + job_id
  -> runner_id + runner_image_digest
  -> workload_identity_session_id
  -> secret_version_reference
  -> artifact_digest + provenance_id
  -> approval_id
  -> deployment_id + environment/resource
```

Correlation IDs should be generated at the control plane or release orchestrator and propagated across systems as non-sensitive metadata. Never use secrets/tokens as correlation IDs. When a system does not support custom correlation IDs, retain native identifiers such as run ID, request ID, and session ID and map them in the logging system.

### Time Synchronization

Synchronize clocks across runners, CI control planes, cloud audits, secret managers, and SIEMs using trusted time sources. Store UTC timestamps and ingest times; record drift if present. When a runner may be compromised, runner-emitted timestamps cannot alone establish event ordering; cross-check against control planes, network gateways, and target services.

## 9. Protecting Log and Evidence Integrity

If the same administrator can modify workflows, runners, and delete logs, evidence can be tampered with post-incident. Separate pipeline administration permissions from audit store administration permissions.

Protection layers:

- Ship logs off runners and repositories immediately upon generation; never store only in workspaces.
- Use centralized storage with append-only or immutable/WORM permissions where appropriate.
- Restrict delete, edit, retention, and log-policy permissions to an independent team.
- Use hash chains, signatures, or integrity metadata to detect tampering where supported.
- Store raw events alongside normalized events; record parser/mapping versions.
- Protect audit exports, policy snapshots, and deployment records with digests/signatures.
- Monitor log delivery pipelines and alert when ingestion breaks.
- Back up logs and test restoration for investigative requirements.

Hash chains do not stop an administrator from deleting the entire chain or replacing the store if keys and storage share permissions. Independent external anchoring, separation of duties, and independent auditing are required. Immutable storage also requires sound access control and retention policies; retaining logs indefinitely is not safe by default.

### Evidence Must Have Provenance

A JSON report generated by a job can be helpful, yet is not inherently trustworthy. Record who/what generated the report, source run, schema version, digest, signer identity if any, and storage location. For deployment approvals or provenance, rely on authoritative systems and verified signatures/attestations rather than trusting files inside artifacts.

## 10. Avoiding Logging Secrets and Sensitive Data

Audits need enough detail for traceability without copying secrets. This balances investigability with data protection.

Do not log:

- Secret values, passwords, access tokens, refresh tokens, private keys, or cookies.
- Authorization headers, session cookies, or credential-bearing request bodies.
- Full environment dumps (`set`, `printenv`, or `env`) in jobs holding secrets.
- Command lines containing passwords/tokens; URLs with userinfo or query tokens.
- Terraform state contents, database dumps, or config files holding secrets.
- Customer data or personal data unnecessary for audits.

Safe to log:

- Secret identifiers/names, version IDs, or non-disclosing references.
- Actor/workload identity, job/run ID, action, timestamp, and outcome.
- Token issuer/audience/subject or key ID, provided no bearer credential is included.
- Digests of policies/configs/artifacts and references to protected evidence.
- Secret type or credential type accessed, without contents.

### Multi-Layer Redaction

Apply redaction in CI loggers, runner agents, proxies, secret managers, application logs, and SIEM ingest. Do not rely solely on a final regex pass. Restrict log read access too, because hostnames, repository names, workflow paths, and release metadata can also be internal data.

If a secret leaks into logs, do not just delete log lines. Revoke the credential, identify who accessed the log copy, purge/rotate copies per policy, and open an incident record.

## 11. Collecting Configuration Snapshots and Diffs

Audit events show that a change occurred; snapshots establish the actual state. Store snapshots periodically and at key milestones.

Snapshots should cover:

- Repository permissions, team memberships, branch protection, and CODEOWNERS.
- Workflow definition revisions, action pinning, triggers, permissions, and environment rules.
- Secret metadata/access policies, excluding secret values.
- Runner inventory, image digests, labels, executors, network placement, and service accounts.
- Cloud IAM/OIDC trust policies, Kubernetes RBAC, and registry access policies.
- Security gate policies, scanner configs, thresholds, and exception metadata.
- Deployment environments, approval rules, target mappings, and release configs.

Compute digests for snapshots and store them in the audit store. On change, produce filtered diffs linked to change requests. For large configs, keep full snapshots in the evidence store and log summaries/references. Never store full secret manager configs if they embed values or credentials.

### Distinguishing Approved Drift from Out-of-Process Drift

Having a ticket does not automatically make a change valid. Cross-check diffs against change requests, reviewers, policies, and deployment states. If current state differs from baseline without a corresponding audit event or approval, treat it as unmanaged drift requiring investigation.

## 12. Monitoring Security Gate and Policy Changes

A tiny CI configuration change can disable major controls. Monitor separately for changes that weaken protection.

Examples:

- SAST/SCA/image scans removed or changed to manual or optional.
- `continue-on-error`, `allow_failure`, or `|| true` added to gates.
- Severity thresholds raised or categories excluded.
- Bulk updates to suppressions/baselines.
- Required status checks removed from branch protection.
- Environment approvals reducing reviewer counts or altering actor allowlists.
- Action/scanner versions downgraded or switched to unpinned sources.
- Artifact verification/provenance steps removed.
- Deployment jobs allowed to proceed despite missing or unverified scan reports.

Each change must record before/after state, owner, review, policy version, and rationale. If a change weakens controls, require security owner review and optionally enforce waiting periods or additional approvals.

## 13. Detection and Alerting Rules

Logs gain value when turned into actionable detections. Write rules around behaviors and trust boundaries rather than simple keyword matching.

| Detection | Example condition | Response |
|---|---|---|
| Permission escalation | Principal granted admin/write/deploy outside change window | Alert, verify actor, and roll back permissions if unauthorized |
| Branch protection weakened | Required reviews/checks removed or relaxed | Block release and require owner review |
| Secret access anomaly | Production secret read from non-allowlisted repo/job/runner | Isolate job, revoke session, and investigate |
| Secret enumeration | One identity reads unusually many secret versions/namespaces | Block identity or rate-limit per incident policy |
| Runner drift | Image digest, labels, service account, or network altered out-of-process | Pause runner and verify host |
| Runner persistence | Runner fails teardown or processes linger post-job | Isolate/destroy runner |
| Workflow privilege increase | Workflow adds `write`, OIDC, or secret mappings | Require security review and inspect subsequent runs |
| Gate bypass | Scanner skipped or policy thresholds relaxed | Block release, preserve diff and approvals |
| Unpinned dependency | Action/plugin/build tool switched to mutable ref | Alert or fail policy |
| Unusual deployment | Deploy outside change window or from unfamiliar workflow/ref | Pause rollout, verify approval and artifact |
| Audit pipeline gap | Log source stops emitting or sequence breaks | Alert on telemetry failure; do not assume no events occurred |

### Contextual Prioritization

An admin changing permissions inside a change window with full approval differs from an unfamiliar bot elevating privileges off-hours. Detections should combine actor, target, asset criticality, change ticket, source IP/device, MFA context, workflow run, and outcome. Never auto-close alerts merely because a ticket exists; verify that ticket scope matches the diff.

## 14. Example Queries for Detecting Suspicious Behavior

The pseudocode below illustrates detection logic independent of any specific SIEM:

```text
FROM audit_events
WHERE action IN (
  'repository_permission_changed',
  'workflow_permission_changed',
  'environment_protection_changed',
  'oidc_trust_policy_changed'
)
AND result = 'success'
AND NOT approved_change_matches(
  actor,
  target,
  change_digest,
  change_request_id,
  event_time
)
GROUP BY actor, target
WINDOW 15 minutes
EMIT alert('unapproved_pipeline_privilege_change')
```

A secret access rule might catch a PR job reading a production secret, or a newly registered runner reading multiple secrets rapidly. Define the relationship between secret manager events and run/job identities; without correlation, emit a telemetry gap alert rather than guessing with certainty.

### Alerting on Missing Logs

Absence of events does not mean absence of actions. Monitor heartbeats/sequences from log sources, ingest delays, dropped event counts, and audit configuration changes. If an audit source is disabled or a pipeline stops shipping logs, treat it as a security event requiring response.

## 15. Platform-Specific Log Sources

Platforms differ in naming and audit capabilities. Verify versions, service tiers, retention, and current APIs in your deployment environment.

| Platform | Sources to collect | Notes |
|---|---|---|
| GitHub | Organization/repository audit logs, workflow run/job metadata, environment/repository settings, artifact/package audits | Audit availability and retention depend on plan; combine webhooks/APIs and cloud logs |
| GitLab | Audit events, project/group settings, runner events, pipeline/job metadata, protected environment and CI variable changes | Distinguish instance/group/project scopes; feature availability varies by tier/version |
| Jenkins | Controller/system logs, job configuration history, security realm/authorization changes, credential access plugin events, agent lifecycles | Requires extra plugins/configs; protect controller logs and shared library history |
| Kubernetes runners | Kubernetes audit logs, API server events, pod lifecycles, RBAC changes, admission decisions | NetworkPolicy and CNI telemetry may come from separate sources |
| Cloud CI/runners | Cloud audit trails, instance lifecycles, IAM/STS/OIDC events, security group/route changes | Join with CI job IDs and workload identity claims |
| Secret manager/KMS | Secret version/access logs, lease events, key usage/signing events, policy changes | Never log secret payloads; link workload identities/sessions |
| Registry/artifact store | Push/pull/delete/tag mutations, digests, principals, repository policies | Identify artifact digests and run/source provenance |

Do not rely on job console logs to replace administrative audit logs. Consoles can be trimmed by workflows, limited in retention, or miss changes made outside CI.

## 16. GitHub Actions: Monitoring Permissions and Workflows

For GitHub Actions, collect organization/repository audit logs, webhook events, workflow run metadata, environment protection settings, and repository permission changes. Link administrative events to run IDs and commit SHAs.

Monitoring points:

- Changes to default workflow permissions and `GITHUB_TOKEN` permissions.
- Changes to Actions policies, allowed actions, and reusable workflow policies.
- Adding/removing self-hosted runners, runner groups, labels, and repository access.
- Changes to environment reviewers, deployment branch/tag restrictions, and protection rules.
- Changes to repository/organization secrets and variables, metadata scopes, and access policies.
- Changes to branch protection, required status checks, rulesets, and CODEOWNERS.
- Workflow runs from unusual events/refs/actors; workflow revisions and reusable workflow SHAs.
- Artifact uploads/downloads, release/package publications, and deployment events.

Example audit workflow:

1. Receive audit events via API/webhook or managed export.
2. Normalize actor, action, repository ID, target, and event time.
3. Fetch associated workflow/permission snapshots at the relevant commit SHA or settings version.
4. Join with workflow runs, runners, and artifact digests.
5. Reconcile against change requests/approvals and alert on mismatches.

Do not assume every event is available on every GitHub plan or shares identical retention. Verify organization settings, audit read permissions, and API rate limits; alert when a source stops emitting events.

## 17. GitLab CI: Monitoring Variables, Runners, and Downstream Pipelines

GitLab has multiple configuration scopes: instance, group, project, environment, and runner. Determine precisely where variables or permissions are defined and how they can be overridden.

Monitor:

- Project/group membership changes, access levels, and deploy tokens.
- CI/CD variable creates/updates/deletes, protected/masked/hidden flags, and environment scopes.
- Runner registrations, tags, protected status, locked projects, executors, and versions.
- Protected branches/tags/environments, approval rules, and deployment permissions.
- Edits to `.gitlab-ci.yml`, included templates, trigger/downstream variables, and job token allowlists.
- Pipeline source, project ID, ref, commit SHA, and parent/child pipeline IDs.
- Artifact/package registry uploads, downloads, expirations, and deletions.
- Job trace accesses and audit exports.

When dotenv reports or downstream variables are used, record the producing job and pipeline ID. Do not treat variable values generated by scripts as control-plane truth. Audits must evaluate precedence and scope to spot overrides of sensitive variables.

## 18. Jenkins and Self-Hosted Runners

Jenkins typically requires active audit configuration because many actions flow through the controller, plugins, and shared libraries.

Collect:

- Authentication/logins, group memberships, and role mappings.
- Job/folder configuration changes and `Jenkinsfile`/shared library revisions.
- Credential create/update/delete/use events from supporting credential stores/plugins.
- Plugin installs/upgrades/downgrades, controller config, and script approvals.
- Agent/node registrations, labels, executors, cloud templates, and provisioning events.
- Job build/run IDs, agent IDs, workspaces, source revisions, and artifacts.
- Input/approval submitters, timestamps, parameters, and deployment outcomes.

For self-hosted runners, add host audits: OS logins, privilege escalations, package installs, service changes, firewall/network routes, container runtimes, mounts, and file integrity. Logs must ship off the host so runners cannot erase them by deleting local logs. Restrict controller and runner host admin access; keep it separate from log backend administration.

## 19. Monitoring OIDC, IAM, and Target System Permissions

CI audits show only that a job requested an identity; cloud/IAM audits show which role/session the token exchanged into and which APIs were called.

Correlate events:

- OIDC token issued: issuer, subject, audience, repository/workflow/ref claims, and lifetime.
- Federation exchange: resulting principal, role/session name, audience, and trust policy version.
- IAM decisions: action, resource, allow/deny, policy ID, and session identity.
- Resource changes: deployments, IAM modifications, secret reads, network updates, or data operations.
- Session expiration/revocation and credential rotations.

Never log bearer tokens or intact JWTs. Hash/token IDs may be logged if supported by the provider and allowed by policy, though hashes must not replace subject/audience. Ensure cloud logs carry request IDs or session IDs to join with CI run/job IDs.

### Effective Permissions Matter More Than Declared Permissions

A workflow may declare `contents: read`, while the runner host carries an instance role or credential file granting cloud access. Conversely, OIDC permissions might be granted while a trust policy denies exchange. Audits must record workflow configuration, issued identity, and actual actions at target systems.

## 20. Retention, Access Control, and Privacy

CI/CD logs can disclose system architecture, repository names, internal dependencies, hostnames, release schedules, and actor details. Retention must be grounded in investigative needs, regulations, and data risks.

Retention design:

- Classify admin audit logs, runner telemetry, job consoles, release evidence, and security findings.
- Set retention per legal obligations, incident response, and artifact lifecycles.
- Retain critical evidence longer than caches/job logs when release traceability requires it.
- Restrict read permissions by role; developers do not read org-wide secret access audits by default.
- Audit log reads, exports, deletions, and retention changes.
- Encrypt in transit/at rest and manage keys separately.
- Redact sensitive data before ingest; maintain procedures for logs that exposed secrets.
- Verify legal holds and evidence preservation during incidents.

Do not set infinite retention for every console log. Excess data raises costs and exposure risks. Conversely, purging administrative audit logs too early can make it impossible to determine the origin of a production change.

## 21. Checking Telemetry Quality

A logging system is trustworthy only when you know which sources are active, which events are missing, and whether data suffices for correlation.

Checks:

- Every source has an owner, ingestion method, schema version, and retention.
- Heartbeats or event sequences detect disconnected sources.
- Measure ingestion delay, dropped events, parse failures, and duplicates.
- Synchronize timestamps and record ingest time separately.
- Emit test events for key permission/secret/runner/workflow actions.
- Reconcile audit events against actual resource states.
- Check logs for secrets using synthetic canary tokens.
- Verify log storage cannot be deleted by runners or repository admins.
- Test evidence recovery and verify signatures/hashes post-restore.

### Canary Secrets

Identifiable synthetic credentials with zero data access permissions can test whether loggers or scanners catch printed/logged secrets. Never use production secrets as canaries. When a canary appears in logs/caches/artifacts, trigger an alert and fix the data path before broad rollout.

## 22. Testing Audits and Detections

Testing should execute controlled actions in a sandbox to verify events are emitted, stored, correlated, and alerted properly.

| Scenario | Expected evidence |
|---|---|
| Elevating a repository member's permissions | Actor, before/after role, target repo, request ID, and outcome |
| Disabling required checks or environment reviewers | Config diff, approver, policy version, and alert |
| Reading a secret from an authorized job | Secret reference/version, workload identity, run/job ID; no value |
| Unauthorized job reading a secret | Denied event and alert if resource is sensitive |
| Rotating/revoking a token | Version transition, actor, reason, and timestamp |
| New runner registered | Runner ID, owner, labels, image digest, and network scope |
| Runner teardown failure | Runner state, job ID, volume/workspace, and alert |
| Workflow permission edit | Commit SHA, review evidence, before/after permissions |
| Gate relaxed or scanner skipped | Workflow diff, policy change, and release block/alert |
| Artifact pushed/deployed | Digest, principal, run ID, provenance, approval, and target |
| Audit source stops emitting | Heartbeat/sequence gap and telemetry alert |
| Logs contain a canary secret | Detection event, location, and incident reference; no real value stored |

### Testing Investigability

Pick a test deployment and task operations with tracing backward from the production-like resource to its artifact digest, approval, run ID, workflow revision, runner image, secret identity, and change request. If any link breaks, add the missing correlation or audit source.

## 23. Investigation Procedure for Suspicious Changes

When detections flag out-of-process changes to permissions, secrets, runners, or pipelines:

1. Identify actor, resource, event time, ingest time, and correlation ID.
2. Collect raw audit events alongside before/after snapshots/diffs.
3. Verify whether a change request/approval matches the actor, target, and change content.
4. Locate workflow runs/jobs executed after the change and identify runners/source revisions.
5. Inspect secret accesses, OIDC exchanges, IAM actions, registry operations, and deployment events.
6. Identify artifact digests, provenance, scan evidence, and environments that received artifacts.
7. If permissions/secrets may have been abused, revoke sessions/credentials and isolate runners.
8. Preserve logs/evidence, document the timeline, and notify owners/incident commanders per procedure.
9. Restore safe configurations via reviewed changes; never erase traces by editing logs.
10. Create new detections/tests to prevent recurrence.

Do not conclude an actor caused an action solely from an IP address or display name. Inspect identities/sessions, MFA, token issuers, automation accounts, and possible credential compromise. Preserve original evidence intact and state the confidence level of each source.

## 24. Operational and Coverage Metrics

Measure detection and traceability rather than just collected log volume:

- Percentage of repositories/projects with administrative audit events ingested.
- Percentage of secret managers, IAMs, runner controllers, and registries connected.
- Percentage of workflows/runs carrying source SHA, workflow revision, and runner identity.
- Percentage of deployments with artifact digest, approval ID, and provenance reference.
- Ingestion delay p50/p95 and dropped/parse-error event rates.
- Percentage of permission changes backed by valid change requests and approvals.
- Percentage of secret accesses correlated with workload identities and runs/jobs.
- Ephemeral runner teardown success rate.
- Number of gate-weakening pipeline changes caught prior to release.
- Time from anomalous event to alert, containment, and credential revocation.
- Percentage of audit queries/incidents fully traceable from source to deployment.

Do not claim 100% coverage merely because every source has an integration. Inspect actual events, log read permissions, retention, schemas, and potentially omitted action types.

## 25. Logging and Evidence Implementation Checklist

- [ ] Maintain a log source inventory: SCM/CI, IAM/OIDC, secret manager, runners, registries, cloud, and deployments.
- [ ] Monitor changes to permissions, memberships, token policies, branch protection, and environment approvals.
- [ ] Monitor secret lifecycles/accesses without logging secret values.
- [ ] Monitor runner registration, image digests, labels, job assignments, networking, and teardown.
- [ ] Monitor workflows, triggers, reusable workflows, permissions, gates, caches, and deployment configs.
- [ ] Event schemas include actor, action, target, time, result, source revision, and correlation ID.
- [ ] Logs include event time and ingest time; time sources are synchronized.
- [ ] Configuration snapshots/diffs have digests and link to change requests/reviewers.
- [ ] Raw events are preserved; normalized events record parser/schema versions.
- [ ] Logs/evidence ship off runners into stores with access control and tamper protection.
- [ ] Secrets, tokens, private keys, and personal data are redacted before ingest.
- [ ] Detections cover permission escalation, secret anomalies, runner drift, gate bypasses, and audit gaps.
- [ ] Alerts fire when log sources stop emitting or ingestion fails.
- [ ] Retention, legal holds, backups, and export/deletion permissions are defined.
- [ ] Test events, canary secrets, restore tests, and incident investigation drills are performed.
- [ ] Deployments can be traced back to source SHA, workflow, runner, identity, approval, and artifact digest.

## 26. Self-Assessment Questions

1. If someone widens `GITHUB_TOKEN`, CI job token, or cloud role permissions, which system records the change and before/after diff?
2. Can you identify which job read a specific secret version without logging the secret value?
3. Are runner image, labels, service account, and network scope recorded at job execution time?
4. When a workflow removes a security gate or switches an action to a mutable tag, which detection catches it?
5. Do audit events link to repository ID, commit SHA, workflow revision, run ID, and artifact digest?
6. If a runner is compromised and deletes local logs, where does the evidence live and who has permission to delete that store?
7. How do you detect a disabled audit source or dropped events before an incident occurs?
8. Could logs accidentally capture tokens in command lines, URLs, environment dumps, or diagnostic bundles?
9. Can you trace a deployment from a production resource back to approvals, provenance, runner, and change request?
10. When anomalous credential access is detected, how fast can the organization revoke sessions, isolate runners, and preserve evidence?

Tracking changes to permissions, secrets, runners, and pipeline configuration provides the ability to explain why a job was authorized to act, who approved it, and which artifact entered an environment. When audit events are collected from control planes and target systems, linked by consistent identifiers, protected from tampering, and stripped of secret values, logs become actionable evidence for detection, investigation, and continuous improvement of CI/CD controls.
