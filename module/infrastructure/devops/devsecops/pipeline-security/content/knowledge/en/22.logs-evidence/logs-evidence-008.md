# Alerting on Anomalous Behavior Instead of Alerting on Every Failed Run

A CI/CD pipeline failure can happen due to test errors, timeouts, temporary dependency registry outages, or runner resource exhaustion. These events matter for operations, yet are not always security incidents. Conversely, a succeeded run can still be suspicious if an unfamiliar actor accesses secrets, a workflow suddenly requests write permissions, a runner connects to a never-used host, an artifact is published from an unapproved branch, or a deploy step bypasses approval. If the system only alerts when a job fails, dangerous actions that finish successfully can go undetected.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, alerting must be built on pipeline behavior and context. Detections need to examine which actor or workload acted, which repository/workflow was affected, which permissions were used, whether runners or networks changed, which artifacts were produced, and which environment received the deployment. Combine baselines, multi-event correlation, and asset criticality to surface meaningful anomalies. The goal is to alert on risky actions requiring targeted investigation rather than turning every operational failure into a security alert.

## 1. Distinguishing Operational Failures from Anomalous Behavior

An operational failure describes a step not completing as expected. Anomalous behavior describes an action, identity, permission, or data flow deviating from established trust rules. The two can overlap, but should not be conflated.

| Event | Possible operational failure | Possible security signal |
|---|---|---|
| Test failure | Regression or unstable test environment | Tests skipped, results tampered with, or security jobs abnormally disabled |
| Runner timeout | Resource exhaustion or infrastructure fault | Runner compromised, network-isolated, or processes intentionally terminated |
| Workflow cancelled | User accidentally stopped run or timeout | Unusual actor cancels scan/approval before release step |
| Publish failure | Registry unavailable | Token revoked, publish permissions changed, or registry rejected anomalous content |
| Build succeeded | Normal outcome | Build from unfamiliar fork/branch, unknown runner, new permissions, or dependency pulled from non-allowlisted source |
| Deploy succeeded | Normal release | Deploy outside change window, missing approval, digest mismatch, or actor using unusual identity |

Do not send a security alert for every test failure. However, detect disabling of tests/security gates, policy edits, approval bypasses, or selective workflow cancellations. A succeeded event does not equal a trustworthy event.

## 2. Defining Normal Behavior and Trust Boundaries

Anomaly detection requires knowing legitimate activity for each repository, workflow, runner pool, and environment. No single baseline fits every pipeline: a documentation build workflow may run frequently from pull requests, whereas an artifact signing or production deployment workflow should run rarely with tighter permissions.

Establish baselines across these dimensions:

- **Identity:** users, service accounts, workload identities, issuers, audiences, and groups permitted to trigger workflows.
- **Source:** repositories, protected branches, tags, pull request sources, workflow definitions, and approved commits.
- **Permissions:** permission scopes, secret references, environment approvals, and cloud/registry roles.
- **Runners:** pools, image digests, OS, architectures, labels, network zones, and ephemeral state.
- **Network:** domains/endpoints, registries, package mirrors, cloud APIs, and destinations normally contacted.
- **Artifacts:** types, repositories, digests, signing identities, provenance, and promotion flows.
- **Deployment:** environments, schedules, approvers, deployer identities, changes/tickets, and rollout patterns.
- **Timing:** frequencies, durations, operating hours, and job relationships per workflow type.

Baselines should be built from verified legitimate activity, owned, and reviewed. Never treat all repeated activity as automatically safe; if malicious behavior recurs multiple times, baselines learned from unverified data can normalize it.

## 3. Collecting Telemetry with Sufficient Context

A useful alert needs data answering who did what, where, when, with which permissions, and impacting which artifacts/environments. Logging only `job failed` or `workflow completed` is insufficient for behavioral analysis.

Telemetry sources that typically require correlation:

| Source | Events to collect | Key linking fields |
|---|---|---|
| CI platform | Workflow dispatches, runs, attempts, jobs, steps, cancels, reruns, permission changes | Repository, workflow revision, run ID, attempt, actor, trigger |
| Source control | Branch/tag protection, PR approvals, code owners, workflow file edits, token usage | Commit SHA, PR ID, actor, branch/ref, review event |
| Identity provider | OIDC token issuance, role assumptions, logins, MFA, credential revocations | Subject, issuer, audience, role, source IP, session ID |
| Secret manager | Secret reads, version changes, policy changes, rotations, denied accesses | Secret reference, principal, workload, request ID, result |
| Runner/orchestrator | Runner provisioning, images, registrations, job assignments, network and process metadata | Runner ID, image digest, pool, job/run ID, host identity |
| Network/proxy/DNS | Outbound connections, DNS lookups, denied requests, unusual transfers | Runner/job identity, destination, port, bytes, timestamp |
| Registry/artifact store | Pulls, pushes, overwrites, deletions, tag moves, attestation accesses | Repository, digest, tag, actor, run ID, operation |
| Deploy platform | Approvals, rollouts, rollbacks, policy evaluations, runtime image pulls | Environment, digest, deployer, approver, change ID |

Normalize timestamps to UTC and use correlation IDs to connect events across CI, identity, runners, registries, and deployments. Synchronize system clocks; if clocks skew, event ordering can flip and hinder investigation.

## 4. Behavior Categories to Monitor

### Identity and Trigger Sources

- New or rarely used user/service account triggering sensitive workflows.
- Release workflows manually triggered from unprotected refs.
- Token/OIDC subjects mismatching allowed repositories, workflows, branches, or environments.
- One identity accessing multiple unrelated repositories or projects within a short span.
- Workflows repeatedly rerun, cancelled, or dispatched by unusual actors.

### Permissions and Secrets

- Workflow/job permissions escalating from read to write or adding admin privileges.
- Jobs newly requesting production secrets or broad-scope tokens.
- Secrets read by workflows/runners that never previously used them.
- Multiple distinct secrets accessed in a single run without approved need.
- Unexpected changes to secret manager policies, trust relationships, or OIDC audiences.
- Tokens used after a run finishes or from an origin outside the runner issued the token.

### Runners and Execution Environments

- New runners, unfamiliar image digests, or unapproved pools running release workflows.
- Sensitive jobs executing on self-hosted runners shared with untrusted workloads.
- Runners exhibiting processes, services, mounts, or system privileges outside baseline.
- Runners failing teardown after ephemeral jobs or retaining lingering workspaces/caches.
- Release jobs running on architectures/regions/network segments differing from approved configs.

### Network and Dependency Fetching

- Runners connecting to non-allowlisted domains/IPs or newly registered domains.
- Jobs downloading binaries/scripts directly from URLs outside approved registries.
- Sudden egress spikes or large data transfers to unrelated endpoints.
- Unexpected changes in DNS lookups, redirects, or proxy routes.
- Scanner/build jobs opening connections to metadata endpoints or production networks unnecessarily.

### Artifacts and Deployment

- Artifacts published outside allowlisted workflows or repositories.
- Pushes/overwrites/deletions against existing release tags or digests.
- Same version label changing digest.
- Artifacts missing SBOMs, provenance, or signatures required by policy.
- Provenance subjects mismatching digests in the registry.
- Unpermitted builder identities or source commits.
- Promotions to production lacking corresponding decision records/approvals.
- Runtime image digests differing from digests in deployment requests.
- Rollbacks to revoked artifacts or artifacts flagged as compromised.

## 5. Rule-Based Detection and Multi-Event Correlation

A single event rarely suffices to conclude an incident occurred. Correlation separates routine actions from suspicious sequences.

Example signal chain needing investigation:

1. A workflow definition is edited to add write permissions.
2. A rarely active actor triggers the workflow from an unprotected ref.
3. The job receives broad-permission tokens or reads a new secret.
4. The runner connects to a domain outside the allowlist.
5. An artifact is published without valid provenance.
6. A production deployment uses the newly produced digest.

Each event might have an individual explanation, yet their combination within the same run or timeframe raises risk. Detection systems should join events using run ID, attempt, runner ID, identity subject, artifact digest, and deployment ID.

### Example Conceptual Detection Rule

```yaml
rule:
  id: release-workflow-unusual-credential-access
  description: Secret access outside the approved release workflow context
  match:
    event_type: secret.read
    secret_class: production
  context:
    require_repository: approved-release-repository
    require_workflow: protected-release-workflow
    require_environment: production
  alert_when:
    any:
      - workflow_not_in_allowlist
      - actor_not_expected_for_release
      - runner_pool_not_approved
      - oidc_subject_mismatch
  severity: high
  response: investigate_and_restrict_credential
```

This is logical pseudocode, not a specific SIEM schema. Map to real event fields, verify data cannot be self-asserted by untrusted jobs, and test rules against historical logs before enabling production alerts.

## 6. Assessing Anomaly Risk by Context and Criticality

Not every baseline deviation carries identical risk. A new runner running a documentation job may merely need confirmation; an unfamiliar runner executing a production artifact-signing job warrants a high-severity alert.

Evaluate using these factors:

- Criticality of the repository, artifact, and environment.
- Actor/workload privileges and secrets accessible to the job.
- Trigger origin and trust level of the branch/ref.
- Novelty of the runner, image, network destination, or identity.
- Potential for untrusted code execution in the same context.
- Potential impact if the action succeeds.
- Combinations with other events and recent history.

A risk-scoring model can combine rule severity with asset criticality, privilege, and confidence. Never let a single numeric score automate every decision; sensitive actions like reading production secrets, signing artifacts, or deploying may require explicit verification/approval even if the anomaly score is low.

## 7. Alerting on Permission and Pipeline Configuration Changes

Workflow files and runner configs form part of the security surface. Monitor changes capable of expanding privileges or weakening gates:

- Changes to default permissions or job token scopes.
- Adding secrets to new environments/jobs.
- Changing runner labels, images, container privileges, or volume mounts.
- Changing action/plugin references or reusable workflow revisions.
- Disabling SAST/SCA/secret scans, changing thresholds, or dropping required checks.
- Adding skip conditions, `continue-on-error`, or approval bypasses.
- Modifying protected branches, environment reviewers, or deployment policies.
- Changing registry destinations, signing identities, or provenance requirements.

Link changes to pull requests, reviewers, commits, and policies. Even changes merged through review can introduce risk; alerts should help reviewers understand privilege and deployment-path impacts rather than merely notifying that a YAML file changed.

## 8. Detecting Anomalies in Runner Behavior

Runners execute pipeline code and can reach tokens, secrets, workspaces, caches, and networks. Runner telemetry catches changes in the execution environment.

Signals to monitor:

- Runner registrations or deregistrations outside provisioning workflows.
- Changes to image digests, boot configs, or agent versions.
- Privileged jobs scheduled onto improper runner pools.
- Process trees containing executables outside approved toolchains.
- Privileged containers, host-path mounts, or out-of-policy access to admin sockets.
- Residual data in workspaces/caches after ephemeral runners terminate.
- Runners failing to send heartbeats or logs while jobs still report success.
- One runner sequentially processing workloads from differing trust zones.

Do not collect entire process contents or files that could hold secrets. Pick metadata sufficient to identify behavior, bounding retention and access. If deep investigation is needed, preserve snapshots/logs per incident procedures and avoid leaking sensitive data in alerts.

## 9. Detecting Anomalies in Secret and Identity Access

Certain actions must be treated as sensitive even when requests are authorized:

- Production secrets read by non-allowlisted workflows.
- OIDC tokens requested from branches/subjects misaligned with trust policies.
- Cloud roles assumed from unapproved runners or repositories.
- Secrets read repeatedly or across multiple jobs outside normal patterns.
- Credentials used after job completion or from different IPs/agents.
- Secret manager policies or trust relationships modified right before a publish/deploy.

Alerts should include scrubbed secret references, principal, workload/run ID, scope, timestamp, and outcome. Never include secret values, tokens, authorization headers, or private keys in alerts. If unauthorized credential access is possible, prioritize revocation/rotation and assess reachable resources.

## 10. Detecting Anomalies in Network and Data Flows

Network telemetry reveals whether runners contact expected registries, package mirrors, and cloud APIs or unexpected endpoints. Combine DNS, proxy, firewall, and runner metadata to attribute connections to jobs.

Patterns requiring investigation:

- Build/scanner jobs connecting to hosts outside allowlists.
- Workflows newly contacting internal services or cloud metadata endpoints previously unneeded.
- Sudden spikes in outbound data compared to similar jobs.
- Connections to paste/file-sharing endpoints or personal storage unrelated to workflows.
- Repeated failed DNS lookups, redirects, or unusual endpoint shifts.
- Runners reaching registries outside approved namespaces.

Do not conclude data exfiltration from a single new connection. Verify the owner, purpose, dependency updates, and configuration changes. However, if a job holding secrets/credentials transfers large data volumes to an unapproved endpoint, escalate investigation priority.

## 11. Detecting Anomalies in Artifacts, Registries, and Deployments

A succeeded build should be trusted only when outputs match approved sources and policies. Monitor:

- Publications outside allowlisted workflows or repositories.
- Pushes/overwrites/deletions on existing release tags or digests.
- Same version label changing its digest.
- Artifacts missing policy-mandated SBOMs, provenance, or signatures.
- Provenance subjects mismatching registry digests.
- Unpermitted builder identities or source commits.
- Promotions to production lacking matching decision records/approvals.
- Runtime image digests differing from deployment request digests.
- Rollbacks to revoked artifacts or artifacts flagged as compromised.

Registry events must link back to producer runs and deployments. Tag-mutation alerts should report old/new digests, actor, repository, and affected releases/environments so teams can decide whether to block pulls or roll back.

## 12. Reducing False Positives and Alert Fatigue

If every minor deviation triggers a high-urgency alert, teams struggle to notice critical signals. Tuning must cut noise without blinding detection.

- Start in observation mode to gather baselines and evaluate rules on real data.
- Separate operational alerts from security alerts; route to the proper owners.
- Use allowlists with owners, rationales, and expiry dates; avoid broad wildcards solely to quiet alerts.
- Group related events by run ID/attempt, runner, identity, and digest.
- Apply cooldowns or deduplication for repeated identical events while keeping counts and history.
- Adjust thresholds by workflow type and asset criticality.
- Review false positives periodically with pipeline owners and security.
- Never suppress behaviors merely because the actor is an admin; privileged accounts require monitoring too.
- Measure confirmed alert rates, triage times, and missed incidents in exercises.

Every detection rule exception needs an owner, scope, expiration date, and justification. Permanent allowlists can become blind spots if runners, accounts, or endpoints are compromised.

## 13. Alert Classification and Response Workflows

Classify by potential impact and signal confidence. Four internal tiers work well when clearly defined:

| Tier | Examples | Suggested response |
|---|---|---|
| Critical | Production secret read from untrusted workflow; production artifact digest altered; unauthorized deploy | Trigger incident response, restrict identity/runner, preserve evidence, and assess artifacts/environments |
| High | Unusual job privilege escalation, unfamiliar runner executing release, suspicious egress paired with credentials | Priority investigation, pause workflow or revoke permissions per policy |
| Medium | Out-of-pattern workflow/runner change with valid PR or unclear impact | Verify with owner, review change, and increase monitoring |
| Low/Informational | Explained baseline deviation, policy events, or routine auditable changes | Log, track trends, and avoid paging urgent incident response |

Alerts must specify clear next steps. For example, "unfamiliar runner" is insufficient; state runner ID, pool, job/run ID, repository, image digest, actor, active permissions, and why it was flagged.

## 14. Playbook for Investigating a CI/CD Alert

Upon receiving an alert:

1. Identify alert ID, rule/version, severity, confidence, and timestamp.
2. Locate CI run ID/attempt, workflow revision, repository, commit, and actor.
3. Verify trigger, branch/ref, PR approvals, and recent workflow edits.
4. Inspect workload identity, token issuance, secret accesses, and permission scopes.
5. Check runner ID/image digest, process metadata, network/DNS, and caches.
6. Check artifact digests, registry operations, provenance, signing, and deploy events.
7. Determine which actions completed, which data/resources may have been accessed, and which environments were affected.
8. If signs of compromise exist, isolate runners, halt related pipelines, revoke/rotate credentials, and preserve logs/artifacts per incident procedures.
9. Record conclusions, owner, containment, remediation, and post-incident detection tuning.

Do not delete suspicious runners, caches, or artifacts before preserving needed evidence, unless emergency action is required to halt ongoing impact. Record containment actions and their timestamps.

## 15. Designing Actionable Alerts

A useful alert carries enough minimum context for an analyst to start investigating without manually hunting across multiple tools.

Fields to include:

- Alert/rule ID, rule version, severity, confidence, and trigger condition.
- UTC timestamp, telemetry sources, and correlation ID.
- Repository/project, workflow ID/revision, run ID/attempt/job.
- Actor/workload identity, issuer/audience, and relevant permissions.
- Runner ID/pool/image digest and network destination if applicable.
- Scrubbed secret reference, artifact digest, or affected environment.
- Comparison baseline and related preceding/subsequent events.
- Link to raw logs/reports with appropriate access controls.
- Recommended actions, owner/queue, and triage SLA.

Never embed secret values, tokens, private keys, raw requests holding sensitive data, or unnecessary code snippets inside notifications. Alerts should point to the protected evidence store.

## 16. Example Detection and Response Flow

```mermaid
flowchart TD
    A[Collect CI, identity, runner, network, registry and deploy events] --> B[Normalize timestamps and identities]
    B --> C[Correlate by run, attempt, runner and digest]
    C --> D[Compare with approved baseline and policy]
    D --> E{Suspicious behavior?}
    E -->|No| F[Retain telemetry and update baseline under review]
    E -->|Yes| G[Enrich alert with asset and privilege context]
    G --> H[Route to responsible owner/SOC]
    H --> I{Potential compromise?}
    I -->|No| J[Validate change and tune rule with expiry]
    I -->|Yes| K[Contain runner/identity and preserve evidence]
    K --> L[Investigate artifacts, secrets and deployments]
    L --> M[Remediate and verify clean state]
    M --> N[Update detection and audit record]
```

Baselines should be updated only after owners verify the new activity is legitimate. Never auto-learn from every event, lest malicious behavior become normalized.

## 17. Anomalous Behavior Alerting Checklist

- [ ] Distinct baselines exist for critical repositories, workflows, runner pools, and environments.
- [ ] CI run, identity, secret manager, runner, network, registry, and deploy events are correlated.
- [ ] UTC timestamps, run IDs/attempts, runner IDs, artifact digests, and correlation IDs are normalized.
- [ ] Actor/trigger, workflow edits, privilege escalation, and bypasses are monitored.
- [ ] Anomalous secret access, OIDC subject/audience, and role assumptions are monitored.
- [ ] Anomalous runner image/pool/process/network and cleanup behaviors are monitored.
- [ ] Out-of-allowlist egress, DNS, registry access, and binary downloads are monitored.
- [ ] Unapproved pushes/overwrites/tag moves, provenance mismatches, and deploy digest mismatches are monitored.
- [ ] Alerts are triaged by asset criticality, privilege, exposure, and confidence.
- [ ] Routine operational failures route separately; risky behaviors are detectable even in succeeded runs.
- [ ] Rules are tested on historical data or observation mode before enabling enforcement.
- [ ] Allowlists/suppressions have owners, rationales, scopes, and expiration dates.
- [ ] Alerts provide context, evidence links, and next actions without exposing secrets.
- [ ] Playbooks exist for containment, credential rotation, artifact quarantine, and evidence preservation.
- [ ] False positive rates, actionable rates, triage times, and exercise results are measured regularly.

## 18. Audit Records to Retain

For each alert or decision not to alert, store:

1. **Detection:** alert ID, rule/version, severity, confidence, trigger condition, and timestamp.
2. **Baseline/policy:** baseline scope, policy version, allowlist, owner, and change history.
3. **CI context:** platform, repository, workflow revision, run ID, attempt, job, trigger, and commit.
4. **Identity/secrets:** actor/workload, issuer/audience, role, scrubbed secret reference, and audit events.
5. **Runner/network:** runner ID, pool, image digest, process metadata, DNS/egress, and destinations.
6. **Artifact/deploy:** artifact digest, registry action, provenance/signature, environment, approver, and runtime digest.
7. **Triage/response:** analyst, owner, conclusion, incident/ticket, containment, credential rotation, and remediation.
8. **Tuning:** false-positive rationale, rule updates, suppression scope, approver, and expiry.
9. **Retention:** log/report references, digests, access permissions, retention periods, and associated holds.

Review rules whenever CI platforms, runner architectures, identity providers, registries, network paths, or deployment workflows change. Effective alerts focus on meaningful behavioral shifts across trust boundaries, correlate multiple evidence sources, and prescribe concrete next steps. The objective is to catch risky behavior even in succeeded runs while keeping routine operational errors in their proper channels.
