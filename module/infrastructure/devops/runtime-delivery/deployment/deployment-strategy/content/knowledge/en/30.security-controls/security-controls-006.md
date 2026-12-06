# Tracking Approvers, Execution Actions, and Emergency Changes

## 1. Why Does Every Deployment Need an Evidence Chain?

A production deployment involves a sequence of connected actions: someone proposes a change, someone reviews the code, someone approves the release, a pipeline builds an artifact, a deployment controller calls cloud or Kubernetes APIs, a load balancer shifts traffic, and the service begins handling requests. During an incident, merely knowing that a deployment failed is not enough. Operations teams must be able to answer:

- Who requested the change and why?
- Who reviewed the contents, and who approved the production environment?
- Exactly which commit, artifact, and deployment scope did the approver inspect?
- Which identity actually ran the command or API call that changed the system?
- What request did the system receive, at what time, and with what result?
- Does runtime state match the approved change?
- If it was an emergency change, who activated emergency privileges, how long did those privileges last, and was a post-incident review completed?

A sound control process links three layers of evidence:

1. **Approval evidence:** proof that an authorized person permitted a specific change.
2. **Execution evidence:** proof of which human or workload identity executed a specific action.
3. **Outcome evidence:** proof of how the actual system changed and the state afterward.

An approved pull request proves only that code was reviewed according to process. It does not prove which artifact was deployed, who triggered the production deployment, or whether the cluster received the right manifest. Likewise, a log line saying a deploy command succeeded does not prove the caller held approval authority.

The objective is a continuous traceability chain from change request to runtime state—covering normal deployments, rollbacks, and emergency interventions alike.

## 2. Evidence Chain Model

Every change record should have a unique identifier, such as `CHG-2026-00421`. This identifier flows through pull requests, CI builds, approval requests, deployment jobs, cloud/Kubernetes audit events, and incident records.

~~~mermaid
flowchart TD
    R[Change request and reason] --> P[Pull request / change review]
    P --> B[Build, tests and artifact provenance]
    B --> A[Environment approval]
    A --> E[Deployment execution]
    E --> C[Cloud / Kubernetes control-plane audit]
    E --> O[Runtime and application outcome]
    C --> L[Central audit evidence store]
    O --> L
    P --> L
    A --> L
    L --> I[Incident investigation and compliance review]
~~~

Each link must reference the preceding link:

| Link | Evidence to Store | Reference Key |
| --- | --- | --- |
| Change request | Change ID, reason, owner, risk, ticket | Change ID |
| Code review | PR ID, commit SHA, reviewer, review decision | Change ID + commit SHA |
| Build | Build ID, source SHA, artifact digest, test results | Change ID + commit SHA + digest |
| Approval | Approver identity, scope, environment, expiry, decision | Change ID + digest |
| Execution | Actor identity, workload identity, command/action, target, timestamps | Change ID + deployment ID |
| Runtime audit | Cloud/Kubernetes request, resource, result, actor | Deployment ID + resource ID |
| Outcome | Health, traffic, errors, rollout status, rollback result | Deployment ID + release ID |

Do not rely on mutable release names or tags as the sole trace key. Commit SHAs, artifact digests, deployment IDs, and resource identities distinguish each deployment unambiguously.

## 3. Distinguishing Requesters, Approvers, and Executors

A single change may involve several identities:

| Identity | Role | Evidence Example |
| --- | --- | --- |
| Requester | Proposes the change and provides justification | Change ticket, PR author |
| Reviewer | Evaluates code, configuration, tests, and risk | Review decision, comments |
| Approver | Authorizes deployment to a specific environment or scope | Environment approval |
| Executor | Triggers or performs the operation | User/session/API identity |
| Workload identity | Pipeline/controller executing automated actions | OIDC subject, service account |
| Observer | Monitors and confirms the outcome | Release verification record |

One individual may hold multiple roles in small systems, yet policy must define when separation is required. For production or high-risk changes, require an approver independent from both the change author and anyone authorized to modify artifacts.

Do not record every action under a shared account like `deploy-admin`. When a pipeline uses a workload identity, logs must capture both the workload identity and the human who triggered the pipeline or approved the deployment.

## 4. Identity and Session Authentication

### 4.1. Human Identity

Human identities must tie to a centralized identity provider, individual accounts, and MFA. Never use shared accounts for production approvals or break-glass actions.

Authentication evidence can include:

- Stable user ID from the identity provider.
- Authentication method and MFA status.
- Session ID or sign-in correlation ID.
- Login timestamp and expiration timestamp.
- Device or network context per privacy policy.
- Impersonation/delegation details if applicable.

Store only attributes needed for auditing. Never log passwords, MFA codes, access tokens, refresh tokens, or private keys.

### 4.2. Workload Identity

CI/CD runners, deployment controllers, and automation should use dedicated, least-privilege, short-lived workload identities, such as:

- OIDC federation from CI runners to cloud roles.
- Kubernetes service accounts bound to specific workloads.
- Cloud service managed identities.
- Short-lived credentials issued by a secrets broker.

Never share long-lived access keys copied across multiple pipelines. If such a credential leaks, determining which pipeline or run used it becomes very difficult.

### 4.3. Recording Impersonation and Delegated Actions

If an operator impersonates a user, assumes a role, or uses delegated credentials, audit events must preserve both the original principal and the effective principal. You must know who started the session, who was represented, and which privileges were exercised.

## 5. Approvals Must Bind to the Exact Artifact and Deployment Scope

An approval is meaningful only when you know precisely what the approver approved. An approval record should bind:

- Change ID and PR/commit SHA.
- Artifact digest or immutable image digest.
- Service, environment, cluster/account/project, and region.
- Deployment strategy and traffic scope.
- Related database migrations or config revisions.
- Test, security scan, and policy results.
- Risk classification and rollback plan.
- Approver identity, decision, timestamp, and expiry.

For example, an approver approves `orders-api` with digest `sha256:abc...` for production cluster A. If the pipeline rebuilds a different digest or changes the target to cluster B, the previous approval no longer covers the deployment.

### 5.1. Approval Envelope

~~~yaml
changeId: CHG-2026-00421
service: orders-api
environment: production
target:
  cloudAccount: prod-account
  region: ap-southeast-1
  cluster: orders-prod
source:
  repository: platform/orders-api
  commitSha: 8a1c9e0d
artifact:
  image: registry.example.internal/orders-api
  digest: sha256:abc123...
deployment:
  strategy: canary
  initialTrafficPercent: 5
  rollbackTarget: orders-api-v2.7.4
risk:
  level: high
  reasons:
    - database schema change
    - payment dependency update
approval:
  decision: approved
  approverId: user-1842
  approvedAt: 2026-11-30T14:20:00Z
  expiresAt: 2026-11-30T18:20:00Z
~~~

This is an illustrative data example, not a standard schema for a specific CI provider. In real systems, approvals must be signed or stored in a controlled store and bound to the actual artifact digest.

### 5.2. Expired or Invalidated Approvals

Approvals should carry an expiry and invalidation conditions:

- Artifact digest changes.
- Commit SHA changes after review.
- Target environment or region changes.
- Deployment scope exceeds approved traffic/risk.
- Security scans or policy results expire.
- The change window closes or a new incident/freeze begins.

Never reuse an old approval for a new artifact merely because the version name is the same.

## 6. Separation of Duties and Risk-Based Approval Tiers

Not every change needs the same number of approvers. Classify based on blast radius, data sensitivity, rollback feasibility, and user impact.

| Risk Level | Example | Suggested Approval Controls |
| --- | --- | --- |
| Low | Documentation or config change with no runtime impact | Peer review or owner approval |
| Medium | Service deployment with no schema or access changes | Independent reviewer and deployment policy |
| High | Changes to databases, auth, networking, or payment flows | Service owner + independent approver; rollback verification |
| Very High | Production-wide changes, sensitive data, or security boundaries | Two independent approvers, change window, and live supervision |

Principles:

- PR authors do not self-approve their own PRs when policy requires independent review.
- People authorized to modify artifacts cannot alter approval outcomes.
- Approvers cannot approve a scope broader than what was reviewed.
- Production admin access does not automatically grant authority to approve any change.
- Emergency paths require dedicated policies, time limits, and post-incident reviews.

Separation of duties does not mean every action needs multiple people clicking buttons. Automated checks can verify compliance, reserving human approval for decisions matching appropriate risk and scope.

## 7. Change Lifecycle and Approval States

A change may transition through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> InReview
    InReview --> ChangesRequested
    ChangesRequested --> InReview
    InReview --> Approved
    Approved --> Scheduled
    Scheduled --> Executing
    Executing --> Verifying
    Verifying --> Completed
    Verifying --> Failed
    Failed --> Rollback
    Rollback --> Verified
    Completed --> [*]
    Verified --> [*]
    InReview --> Rejected
    Rejected --> [*]
~~~

Every state transition requires an actor, timestamp, reason, and evidence reference. Never overwrite approval history; if an approver revokes a decision, append a new event explicitly recording the revocation and reason.

Canceled or failed deployments must still retain records. Storing only successful deployments leaves audits unable to explain actions leading up to a failure.

## 8. Code Review and Deployment Approval Are Two Distinct Decisions

Code review answers: is the repository change sound, understandable, and compliant with engineering standards?

Deployment approval answers: is this specific artifact permitted to run in this specific environment and scope at this time?

A PR may be merged while deployment still awaits a change window, security scan, database approval, or production approver. Conversely, an emergency rollback may be triggered under a pre-approved runbook, yet must still record who triggered it and which conditions were met.

Maintain separate records for:

- PR review approvals and branch protection outcomes.
- Build/test/security scan attestations.
- Environment approvals.
- Deployment execution.
- Runtime audits and post-deployment verification.

## 9. Evidence from CI/CD Pipelines

CI/CD pipelines must retain:

- Pipeline ID, job ID, and runner identity.
- Repository, branch, commit SHA, and PR ID.
- Build artifact digest and provenance.
- Test suites, results, report references, and timestamps.
- Security scan/SBOM/signature/policy results.
- Approval request ID and approver decisions.
- Deployment target, strategy, parameters, and rollout steps.
- Start/end times, exit statuses, and output references.

### 9.1. Artifact Provenance

Artifacts should carry provenance showing which source built them, via which pipeline, and with which dependencies/toolchain. Digests identify the exact deployed contents.

If a pipeline rebuilds the same source after dependencies or build environments change, the digest may change. Binding approvals to digests prevents a different artifact from being deployed under an old approval.

### 9.2. Pipeline Logs Do Not Replace Control-Plane Audits

Pipeline logs record what the pipeline intended to do and command outputs. Cloud provider or Kubernetes API audits record the actual requests received by the control plane. Correlate both sources using deployment IDs, identities, timestamps, and resource IDs.

If a pipeline claims it scaled a deployment to 10 replicas while Kubernetes audit shows the request was denied, the outcome must be recorded as failed. If an operator makes manual edits after the pipeline runs, control-plane audits must expose the out-of-band change.

## 10. Execution Evidence and Audit Events

An execution event should record:

| Field | Purpose |
| --- | --- |
| `eventId` | Unique ID of the audit event |
| `changeId` | Links to the change request |
| `deploymentId` | Links to a single execution |
| `actor` | Initiating user or workload identity |
| `effectivePrincipal` | Principal actually holding permissions at call time |
| `action` | Action such as apply, update, scale, route, rollback |
| `target` | Account, cluster, namespace, service, resource |
| `artifactDigest` | Deployed artifact |
| `before/after reference` | Before/after snapshot or diff |
| `requestedAt/startedAt/completedAt` | Timeline |
| `result` | Accepted, denied, succeeded, failed, or partial |
| `reason/ticket` | Justification and change reference |
| `correlationId` | Links logs, traces, and incidents |

Example audit event:

~~~json
{
  "eventId": "audit-01JCHANGE421-007",
  "changeId": "CHG-2026-00421",
  "deploymentId": "DEP-2026-00881",
  "actor": {
    "type": "workload",
    "id": "ci-prod-deployer"
  },
  "initiatedBy": {
    "type": "user",
    "id": "user-1842"
  },
  "action": "update-deployment-image",
  "target": {
    "cluster": "orders-prod",
    "namespace": "production",
    "resource": "deployment/orders-api"
  },
  "artifactDigest": "sha256:abc123...",
  "result": "succeeded",
  "reason": "approved production release",
  "correlationId": "release-2026-11-30-42",
  "timestamp": "2026-11-30T14:35:12Z"
}
~~~

Never put access tokens, secrets, private keys, or full sensitive payloads into audit events. Reference a protected evidence store when detailed diffs or outputs must be kept.

### 10.1. Log Denied Actions Too

Denied actions are critical signals: they may indicate permission bugs, operator errors, or probing behavior. Log the actor, target, action, policy decision, and denial reason rather than collecting only successful actions.

### 10.2. Distinguish Request, Acceptance, and Outcome

An HTTP 200 API response or command exit code 0 may mean only that the control plane accepted the request. The rollout controller still needs time to create Pods, pass health checks, and update endpoints. Record separately:

- Request accepted.
- Reconciliation/operation started.
- Resource state changed.
- Workload ready.
- Traffic shifted.
- Business verification passed.

## 11. Cloud Control-Plane Audits

Cloud providers emit audit logs for administrative operations such as creating, modifying, or deleting resources, or altering IAM policies, security groups, load balancers, database configurations, and secret references.

Common sources:

| Platform | Control-Plane Audit Source | Examples to Trace |
| --- | --- | --- |
| AWS | CloudTrail management events | IAM, Auto Scaling, load balancers, deployment resources |
| Azure | Activity Log and resource-specific diagnostic logs | Role assignments, VM/VMSS, networking, deployment operations |
| Google Cloud | Cloud Audit Logs | IAM, instance groups, backend services, project/resource updates |
| Private cloud | API gateway, virtualization manager, and platform audits | VM lifecycle, network policies, image/template changes |

Distinguish control-plane audits from data-plane access logs. CloudTrail management events show who changed a bucket policy; S3 data events show who read or wrote objects. Azure Activity Log does not replace application access logs; GCP Admin Activity does not replace Data Access logs.

### 11.1. Fields to Correlate

- Principal/user/service account.
- API action/method and resource name.
- Source IP or caller context per policy.
- Request ID and provider event ID.
- Result/status/error code.
- Timestamp and region/project/account.
- Delegated/assumed role or impersonated principal.

### 11.2. Detecting Out-of-Pipeline Changes

Periodically reconcile cloud audit events against the deployment registry. If a resource change lacks a valid deployment ID/change ID, raise a drift/security alert. It might be an emergency console fix, another automation tool, or unauthorized activity; investigate rather than labeling it an incident blindly.

## 12. Kubernetes Audits and Runtime Evidence

Kubernetes API server audits record requests to the control plane. Key fields include user, verb, resource, namespace, object reference, request URI, source IP, user agent, response status, and audit stage.

### 12.1. Audit Stages

Audit events can appear at stages such as `RequestReceived`, `ResponseStarted`, `ResponseComplete`, and `Panic`. Depending on the audit backend, one request can emit multiple stage records. Use the request audit ID to group records belonging to the same operation.

### 12.2. Audit Levels

| Level | Primary Content | When to Use |
| --- | --- | --- |
| None | Do not log events matching the rule | Only for explicitly evaluated request types |
| Metadata | Logs request metadata, omitting request/response bodies | Secrets or resources holding sensitive data |
| Request | Logs metadata and request body | Only when bodies contain no sensitive data |
| RequestResponse | Logs both request and response bodies | Controlled debugging with narrow scope and short retention |

Never enable `RequestResponse` broadly for `Secrets`, `ConfigMaps`, or resources that may contain credentials. Design audit policies around data classification and log volume.

### 12.3. Minimal Audit Policy Example

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets", "configmaps"]
  - level: Metadata
    resources:
      - group: ""
        resources: ["pods", "pods/exec", "pods/attach"]
      - group: "apps"
        resources: ["deployments", "statefulsets", "daemonsets"]
  - level: Metadata
~~~

This is a starting illustration. Production configurations need rules tailored by user, namespace, resource, verb, and stage; rule order matters because Kubernetes applies the first matching rule. Do not treat this sample policy as a complete production configuration.

### 12.4. Kubernetes Audit Is Not Application Audit

Kubernetes audit records who called the API server to edit a Deployment or open `pods/exec`. It does not automatically record actions inside processes, SQL queries executed by the application, or end users modifying orders.

For complete evidence, combine:

- Kubernetes API audits.
- Cloud control-plane audits.
- CI/CD deployment logs.
- Container/runtime security events.
- Application audit events.
- Database audits and access logs.
- Ingress/service mesh access logs.

### 12.5. Linking Desired State and Live State

With GitOps, record the commit SHA of manifests/Helm values, controller reconciliation ID, and live resource UID/generation. If live state diverges from Git, emit a drift event containing a diff reference, actor, and timestamp.

Never overwrite audit logs with current state alone. History must be preserved to show every state transition a resource underwent.

## 13. GitOps and Controlling Out-of-Band Changes

GitOps provides desired-state history, reviews, and reconciliation. Yet Git history alone does not prove every runtime change originated from Git.

A GitOps evidence chain should capture:

1. Commit/PR modifying manifests or charts.
2. Reviewer and merge decision.
3. CI validation, policy results, and artifact digest.
4. Which revision the GitOps controller received.
5. Reconciliation operations and outcomes.
6. Live resource generation/UID post-reconciliation.
7. Alerts upon manual drift or reconciliation failure.

### 13.1. Manual Cluster Changes

If an operator edits a Deployment directly, Kubernetes audit logs the actor and request. The GitOps controller may revert the change per policy. If an emergency change must remain, the operator must capture the diff, reason, ticket, and timestamp, then bring the change into Git via a PR/hotfix so desired state reflects runtime.

Never disable reconciliation longer than necessary. If suspending a controller is unavoidable, document the resource/scope, approver, deadline, resume conditions, and who will verify afterward.

### 13.2. Drift Reconciliation

After codifying an emergency change:

- Compare live state against the merged manifest.
- Verify the controller reconciles the exact commit.
- Confirm no unintended manual fields or annotations remain.
- Ensure rollback targets and release metadata are updated.
- Close the emergency exception once drift reaches zero or an approved exception exists.

## 14. Emergency Changes and Break-Glass Access

Emergency changes are used to mitigate ongoing impact or prevent severe risk. Urgency may shorten the approval path, yet it never removes the traceability requirement.

### 14.1. When Is It Activated?

Examples:

- Major production outage impacting users.
- Security incident requiring immediate credential revocation or network blocking.
- Active data corruption.
- New deployment causing severe failures requiring rollback.
- Dependency or cloud capacity near exhaustion, threatening availability.

Never use the emergency path to bypass code review, change windows, or routine controls for convenience.

### 14.2. Break-Glass Identities

Break-glass accounts/roles require:

- Individual identity, never a shared account.
- Strong MFA and supplemental verification per policy.
- Permissions constrained to specific accounts/projects/clusters and resources.
- Short-lived credentials/sessions.
- Mandatory justification tied to an incident/change ID.
- Immediate alerts upon activation.
- Session/command recording where supported by tooling.
- Automatic revocation or expiration.
- Audit events shipped to a log store independent of the managed environment.

Never store emergency credentials in tickets, chat, or scripts. Periodically test break-glass procedures to verify they work even when the primary identity provider is impaired.

### 14.3. Emergency Approval

When the situation permits, at least one incident commander or authorized approver must confirm:

- Justification and current impact.
- Target and scope of the change.
- Planned actions and rollback/containment plan.
- Executor and supervisor.
- Expiration time for the emergency privileges.

In incidents demanding immediate reaction, runbooks may pre-authorize specific containment actions. Even then, record the trigger condition, actor, action, and mandatory post-incident review.

## 15. Recording Emergency Change Operations

During remediation, record:

- Incident ID and severity.
- Who activated break-glass, MFA/session ID, and approver.
- Granted permissions, grant timestamp, and revocation timestamp.
- Affected resources/clusters/accounts/regions.
- Commands/APIs/actions executed with non-sensitive parameters.
- Before/after diffs or snapshot references.
- Step start/end times and outcomes.
- Who verified health/business outcomes.
- Denied or failed actions.

Do not rely solely on terminal screenshots. Screenshots are hard to search, verify for integrity, or correlate to resources. Prefer structured audit events, command transcripts, and provider audit logs; treat screenshots as supplemental evidence.

### 15.1. Example Emergency Action Record

~~~json
{
  "incidentId": "INC-2026-0918",
  "changeId": "EMG-2026-0017",
  "severity": "SEV-1",
  "activatedBy": "user-1842",
  "approvedBy": "user-2201",
  "breakGlassRole": "prod-containment-operator",
  "scope": {
    "environment": "production",
    "service": "orders-api",
    "cluster": "orders-prod"
  },
  "action": "rollback-deployment",
  "reason": "candidate release caused elevated 5xx",
  "before": {
    "release": "orders-api-v2.8.0",
    "trafficPercent": 100
  },
  "after": {
    "release": "orders-api-v2.7.4",
    "trafficPercent": 100
  },
  "startedAt": "2026-11-30T15:02:00Z",
  "completedAt": "2026-11-30T15:04:18Z",
  "verification": "pending"
}
~~~

This example merely illustrates the record structure. Before/after values must come from runtime evidence, not pre-planned expectations.

## 16. Returning Emergency Changes to the Standard Configuration Source

If an emergency action altered runtime state outside Git, codify the change once stabilized:

1. Export or capture the before/after diff.
2. Strip runtime noise, generated fields, and secret values.
3. Identify the authoritative configuration source: Git manifest, Helm chart, Terraform, policy, or secret manager.
4. Create a branch/hotfix referencing the change ID and incident ID.
5. Review the diff, run validation, and execute policy checks.
6. Merge per emergency review policy.
7. Wait for GitOps/controllers to reconcile desired state.
8. Compare live state with the source after reconciliation.
9. Revoke break-glass roles/sessions and close exceptions.
10. Link the PR, commit, deployment, and incident record.

Never commit plaintext secrets or sensitive data to Git. If an emergency action rotated a secret, commit only the secret reference/version and update the secret manager via its dedicated workflow.

### 16.1. If Immediate Codification Is Not Possible

A temporary exception may be needed if the source format does not yet support the new state or the change depends on an ongoing incident decision. Record an owner, justification, scope, expiry, compensating controls, and review schedule. An unexpiring exception becomes uncontrolled configuration drift.

## 17. Rollbacks Also Require an Audit Trail

A rollback is a production-changing action and needs evidence equivalent to a forward deployment:

- Change/deployment ID linking to the failing release.
- User or workload identity triggering the rollback.
- Approval or runbook condition authorizing the rollback.
- Target version/artifact digest.
- Before/after traffic weights or resource revisions.
- Database/schema compatibility verification.
- Execution timestamp and health/business verification results.
- Any remaining side effects or data reconciliation.

Rollbacks can be pre-authorized by guardrails—such as error rates exceeding a threshold for a set duration—yet the guardrail, metric source, decision event, and executing controller must still be logged. Automated rollback does not eliminate audit requirements.

Never delete the failed deployment's record after rolling back. Keep both to reconstruct the timeline and understand root cause.

## 18. Protecting the Integrity of Audit Evidence

Audit logs hold value only when you can prove they were not tampered with or deleted without authorization. No single mechanism is sufficient alone; combine multiple layers:

- Ship logs to a central account/project or system independent of the workloads.
- Use append-only or immutable storage/WORM per retention policy.
- Separate log-write permissions from deletion/retention-change permissions.
- Audit accesses, exports, and configuration changes to the log store itself.
- Hash or sign batches/events when tamper detection is required.
- Synchronize clocks using a trusted time source and record UTC timestamps.
- Retain raw events alongside normalized events for investigation.
- Back up and test recovery of the audit store.

### 18.1. Hash Chains

One technique to detect reordering or content tampering is hash chaining:

~~~text
eventHash[n] = SHA256(canonicalEvent[n] + eventHash[n-1])
~~~

If an event is altered or deleted mid-chain, subsequent hashes fail to match. Protect anchors/checkpoints and signing keys independently; if an attacker can modify both logs and keys, a hash chain alone is insufficient.

### 18.2. Time Synchronization

Synchronize clocks across runners, cluster nodes, cloud workloads, and audit collectors. Store UTC timestamps alongside both source and ingestion timestamps where available. Clock skew can scramble ordering between approvals, executions, and runtime events.

### 18.3. Do Not Store Summaries Alone

Normalized audit events make querying convenient, yet keep raw provider events and references to original sources. When parser schemas change, raw events can be reprocessed to verify conclusions.

## 19. Access Rights, Sensitive Data, and Retention

Audit logs may contain usernames, IPs, resource names, command arguments, and internal metadata. Certain request bodies could even contain tokens or customer data.

Principles:

- Never log secrets, passwords, tokens, private keys, or MFA codes.
- Redact sensitive payloads before shipping to a SIEM.
- Restrict audit read access to investigative/compliance roles.
- Audit who reads, exports, or changes retention on the audit store.
- Encrypt at rest and in transit.
- Define retention according to legal, contractual, security, and investigative needs.
- Enforce legal holds when incidents or investigations require them.
- Purge expired data per policy and log the deletion.

Do not apply a single blanket retention period across all logs. Control-plane audits, application business audits, debug logs, and security events differ in purpose, cost, and retention requirements.

## 20. Correlation, Monitoring, and Detecting Out-of-Process Changes

An audit trail must be queryable by:

- Change ID / Incident ID.
- PR ID / commit SHA.
- Build ID / artifact digest.
- Approval ID / approver identity.
- Deployment ID / release ID.
- Cloud request ID / Kubernetes audit ID.
- Resource UID/generation.
- Correlation ID / trace ID.

### 20.1. Recommended Alerts

- Production deployment lacking valid approval.
- Artifact digest mismatch against approved digest.
- Production modification outside deployment pipelines.
- Break-glass role activated or not revoked on time.
- Role/IAM/security policy altered outside change windows.
- Audit logging disabled, policy changed, or retention shortened.
- GitOps drift persisting beyond permitted duration.
- Failed deployment continuing to receive traffic.
- Rollback missing outcome verification.

### 20.2. SIEM and Alert Routing

Forward audit events into a SIEM or centralized analytics system. Alerts must include resource, actor, action, change ID, and a link to raw evidence. Avoid vague alerts saying only "unauthorized change" without identifying the affected resource or principal.

## 21. Runbook for Investigating a Production Change

When an unexpected change or post-deployment incident occurs:

1. Record the incident ID, service, environment, resource, and UTC timeframe.
2. Query control-plane audit events by resource ID, request ID, and actor.
3. Locate deployment/pipeline records sharing the change ID or deployment ID.
4. Verify whether the artifact digest matches the approval envelope.
5. Check the PR, reviewers, approvers, expiry, and risk decision.
6. Compare before/after states or manifest diffs.
7. Inspect workload identities, assumed roles, and impersonation chains.
8. Cross-reference application, database, ingress, and runtime logs.
9. Identify out-of-pipeline actions or break-glass sessions.
10. Collect evidence following chain of custody without altering sources.
11. Select containment/rollback per runbook and compatibility.
12. After remediation, codify emergency changes and close temporary privileges.

If no approval record is found, do not immediately assume unauthorized action. The system may simply lack matching IDs or have a missing log source. Document evidence gaps explicitly and investigate remaining sources.

## 22. Hands-On Exercise: Tracing an Emergency Rollback

**Scenario:** `orders-api` v2.8.0 was deployed to production via Canary and scaled to 100%. Afterward, 5xx errors spiked. The on-call engineer used a break-glass role to roll back to v2.7.4. A GitOps controller manages the Deployment.

### Part A – Verify Approval

1. Locate change ID, PR, commit SHA, and artifact digest.
2. Verify approver, approval timestamp, environment, and scope.
3. Confirm the deployed digest matches the approval envelope.
4. Identify the approved deployment strategy and rollback target.

**Output to record:** approval evidence table.

### Part B – Trace Execution

1. Locate pipeline ID, runner identity, and deployment ID.
2. Locate cloud/Kubernetes audit events for the deployment.
3. Record actor, effective principal, resource, action, and result.
4. Determine timestamps for traffic shifts to 5%, 50%, and 100%.
5. Correlate 5xx metrics with the release ID.

**Output to record:** timeline from approval to runtime.

### Part C – Trace Emergency Rollback

1. Identify who activated break-glass and who approved it.
2. Record session ID, role, scope, and expiry.
3. Locate commands/API actions and before/after Deployment images.
4. Verify workload identity and Kubernetes audit actor.
5. Verify health, traffic, and business outcomes post-rollback.

**Output to record:** emergency action record and rollback verification.

### Part D – Codify and Close Incident

1. Capture the live diff and strip runtime-generated fields.
2. Create a hotfix PR referencing the incident/change ID.
3. Review, validate, and merge into the source of truth.
4. Verify GitOps reconciles to the exact revision.
5. Revoke break-glass access and close the exception.
6. Write the timeline, evidence links, root cause, and follow-up actions.

**Completion criteria:** learners demonstrate who approved which artifact, who executed the deployment/rollback, how runtime resources changed, how outcomes were verified, and how the emergency change was reconciled back into the canonical configuration source.

## 23. Checklist for Tracking Approvals, Execution, and Emergency Changes

### Approvals

- [ ] Change ID links PRs, commits, and incidents/tickets.
- [ ] Approver is an authenticated individual identity.
- [ ] Approval specifies service, environment, target, and scope.
- [ ] Approval binds to an immutable artifact digest.
- [ ] Risk classification, test evidence, and rollback plan exist.
- [ ] Approval has an expiry and invalidates if artifact/scope changes.
- [ ] Separation of duties matches risk level.

### Execution

- [ ] Pipeline ID, job ID, and workload identity are recorded.
- [ ] Human initiator and effective principal are distinguished.
- [ ] Action, target, timestamps, result, and correlation ID are logged.
- [ ] Cloud/Kubernetes audits are enabled and shipped to a central store.
- [ ] Before/after diffs or resource references exist.
- [ ] Denied/failed actions are also logged.
- [ ] Runtime outcomes are verified rather than relying solely on command exit codes.

### Emergency Changes

- [ ] Break-glass requires MFA, narrow scope, and short lifetime.
- [ ] Incident ID, justification, and approver/runbook condition exist.
- [ ] Session/command/API actions are recorded.
- [ ] Alerts fire whenever emergency privileges activate.
- [ ] An owner verifies the outcome.
- [ ] Live diffs are captured and merged back into Git/source of truth.
- [ ] Temporary privileges are revoked and exceptions closed.
- [ ] Post-incident review includes timeline, evidence, and corrective actions.

### Evidence Protection

- [ ] Audit logs are centralized outside the managed workloads/accounts.
- [ ] Append-only/WORM storage or tamper detection is in place.
- [ ] Clocks are synchronized and timestamps use UTC.
- [ ] Secrets/PII are redacted and read access is restricted.
- [ ] Retention, legal hold, backup, and deletion policies are defined.
- [ ] Alerts fire if audit logging or retention settings change.

**Key takeaway:** approval proves who permitted a change; execution audits prove which user or workload identity carried it out; runtime evidence proves how the system actually changed. All three layers must link via change ID, deployment ID, artifact digest, and resource identity. Emergency changes require bounded break-glass access, full action logging, post-incident review, and returning configuration to the source of truth.
