# Diagnosing Across Request, Identity, Workflow, and Provider State

## 1. Why Multi-Layer Diagnosis Is Necessary

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, an **Internal Developer Platform (IDP)** enables developers to create services, provision resources, and deploy along standardized paths (*golden paths*). An apparently simple action, such as creating a new service, can traverse the portal, API, identity provider, policy engine, workflow orchestrator, source control, CI/CD, IaC, cloud/Kubernetes, secrets manager, and service catalog.

When an action fails, the UI message is usually only the final symptom. The fault may stem from a bad request, an unauthorized actor, a wedged workflow, or a failing provider. Blindly retrying the entire task can spawn duplicate repositories/resources, repeat approvals, issue multiple credentials, or push catalog state out of sync with reality.

This lesson uses four diagnostic axes:

1. **Request:** What did the user request, with which inputs, target, environment, and approvals?
2. **Identity:** Who initiated it, which tokens/identities ran, and where were permissions evaluated?
3. **Workflow:** Which step is the operation on, is state durable, and how do retries/idempotency/compensation behave?
4. **Provider:** Did downstream systems receive the request, create resources, throttle, time out, or return a specific state?

The goal is isolating the failing layer, proving it with evidence, recovering safely, and updating data/state afterward. Diagnosis must protect production, credentials, and other teams' data.

### Learning Objectives

After this lesson, learners will be able to:

- Classify IDP incidents across request, identity, workflow, and provider.
- Collect operation IDs, correlation IDs, audits, events, and provider references.
- Distinguish input errors, authentication errors, authorization errors, and downstream errors.
- Diagnose stuck workflows, duplicates, partial failures, and state drift.
- Inspect live provider APIs, quotas, rate limits, health, and actual resource states.
- Decide when to retry, reconcile, compensate, cancel, or escalate.
- Follow runbooks and controlled incident communications.
- Capture lessons learned to prevent recurrence.

## 2. The Four-Layer Triage Model

### 2.1. Request

A request is the structured intent of a user or automation. Determine which resource the actor wants to create/modify/delete, in which account/project/environment, under which template/policy/version, and with which approvals.

Common failures:

- Missing or malformed inputs.
- Deprecated/unsupported template version.
- Invalid owner/team or environment.
- Nonexistent target resource.
- Duplicate requests or misused idempotency keys.
- Policy requires approval yet the request lacks one.

### 2.2. Identity

Identity answers who requested the action and under whose permissions it executed. Distinguish requester identity, platform service identity, connector identity, and workload identity.

Common failures:

- Expired token, wrong issuer/audience, or invalid signature.
- Stale group/team mapping.
- Requester lacks permission on the target.
- Backend uses the wrong service account.
- Expired or under-scoped connector credentials.
- Revoked permissions still cached.

### 2.3. Workflow

Workflows coordinate multi-step execution and persist operation state. Determine which steps ran, which side effects occurred, and what comes next.

Common failures:

- Operation never leaves `accepted`/`queued`.
- Worker crashes or lease expires.
- Retries produce duplicate side effects.
- Callbacks/webhooks fail to arrive.
- Workflow state and provider state diverge.
- Compensation fails to run or cleanup stays incomplete.

### 2.4. Provider

Providers are downstream execution systems or systems of record such as SCM, CI/CD, cloud APIs, Kubernetes, IAM, secrets managers, PKI, or observability platforms.

Common failures:

- Provider outage or API latency.
- HTTP `429`/quota exhaustion.
- `401`/`403` from credentials or permissions.
- `404` from wrong account/region/namespace/resource reference.
- Provider receives request yet response times out.
- Partially created resource or drift from desired state.

### 2.5. Triage Diagram

~~~mermaid
flowchart TD
    A[Developer reports failure] --> B[Capture operation and correlation IDs]
    B --> C{Request valid and approved?}
    C -- No --> R[Correct request or approval]
    C -- Yes --> D{Actor and execution identity authorized?}
    D -- No --> I[Resolve identity or permission]
    D -- Yes --> E{Workflow state progressing?}
    E -- No --> W[Inspect worker, queue, state and retries]
    E -- Yes --> F{Provider accepted and actual state correct?}
    F -- No --> P[Inspect provider API, quota and resource state]
    F -- Yes --> G[Reconcile catalog and verify outcome]
    R --> H[Verify and close]
    I --> H
    W --> H
    P --> H
    G --> H
~~~

This order is a suggested guide, not a rigid rule. If signs point to a security incident, unintended resource deletion, or credential exposure, prioritize containment and organizational incident response.

## 3. Initial Response Procedure

### 3.1. Confirm Impact

Before fixing, establish:

- Is one developer affected or multiple teams?
- One operation or an entire workflow type?
- One provider/account/region or widespread?
- Only portal/UI broken or APIs and automation too?
- Are production workloads impacted?
- Were resources/credentials created, modified, or deleted unintentionally?
- Are there signs of unauthorized access or secret exposure?

Never gauge severity solely from error message wording. The same `403` can block one request or halt all production deployments.

### 3.2. Capture Incident Context

Collect at minimum:

- Start time and timezone.
- Reporter/team/service/environment.
- Action and target resource.
- Operation ID and correlation/trace IDs.
- Portal/API request ID.
- Template/workflow/plugin version.
- Redacted error code/message.
- Involved provider/account/region/namespace.
- Recent changes.

Never ask developers to send access tokens, secret values, private keys, or config files containing credentials.

### 3.3. Determine Scope

Compare a failing request against:

- Similar requests that succeeded recently.
- Same-team requests targeting other resources.
- Other teams' requests using the same provider.
- Same provider with different actions.
- Unrelated workflows free of the suspected component.

Comparisons help isolate whether the fault lies with actor, target, workflow type, or provider.

### 3.4. Preserve Evidence

- Retain operation/audit/event references.
- Export redacted logs/traces.
- Record provider request IDs.
- Snapshot resource state if needed.
- Never delete operations or resources before confirming side effects.
- Log all remediation actions.

### 3.5. Avoid Blind Retries

Before retrying, answer:

1. Did the provider receive the request?
2. Did side effects already occur?
3. Does the operation carry an idempotency key?
4. Has current state been reconciled?
5. Could retrying create duplicates or delete data?

When uncertain, read state and reconcile first. Never rerun destructive operations merely because the UI timed out.

## 4. Evidence Chains and Correlation

Reliable diagnosis traces requests from the portal down to providers and back to the catalog.

### 4.1. IDs to Distinguish

| ID | Purpose |
| --- | --- |
| Request ID | One HTTP/API call |
| Operation ID | One durable workflow/lifecycle operation |
| Correlation ID | Connects requests/steps across a journey |
| Trace ID | Connects spans in distributed tracing |
| Event ID | Identifies a specific event |
| Provider request ID | Looks up requests inside downstream systems |
| Resource ID | Identifies actual resources |
| Idempotency key | Identifies repeated logical requests |

Never assume these IDs are identical. A single operation can emit multiple request IDs, events, and provider request IDs.

### 4.2. Evidence Chain

~~~mermaid
flowchart LR
    U[User action] --> Q[Request/API]
    Q --> A[Auth and policy decision]
    A --> O[Operation/workflow]
    O --> S[Step and connector]
    S --> P[Provider request]
    P --> R[Actual resource state]
    R --> C[Catalog/status projection]
~~~

### 4.3. Essential Log/Trace Fields

- UTC timestamp and event time.
- Request/operation/correlation/trace IDs.
- Actor identity reference.
- Service/team/environment.
- Workflow type/version and step.
- Plugin/connector name/version.
- Provider name/account/region.
- Result/status/error code.
- Retry count and idempotency reference.
- Resource reference.

Record enough actor/reference info to trace without ever logging raw tokens or secrets.

### 4.4. Logs, Metrics, Traces, and Audits Differ

- **Logs:** detailed timestamped events, messages, and errors.
- **Metrics:** trends, rates, latency, queue age, and saturation.
- **Traces:** request paths across components.
- **Audit:** who did what, on which target, under which policy/approval, and with what outcome.

Audits require integrity and policy-governed retention. Never use debug logs as a substitute for an audit trail.

### 4.5. When Correlation IDs Are Missing

Temporarily correlate via timestamps, actor pseudonyms, targets, request paths, and provider request IDs. Note your confidence level; avoid firm claims when concurrent operations overlap. Post-incident, add correlation propagation to connectors or workflows.

## 5. Diagnosing the Request Layer

### 5.1. Read the Request as a Contract

Check:

- Action/type.
- Actor/requester reference.
- Target resource and namespace.
- Owner/team.
- Environment/account/region.
- Template/module version.
- Input parameters.
- Policy/approval references.
- Idempotency key.
- Request timestamp.

Compare the request against active schema/API versions and golden paths.

### 5.2. Validation Failures

Symptoms:

- API returns `400`/`422`.
- Scaffolder task stalls at validation.
- Fields flagged invalid.
- Policy evaluation skipped due to bad input.

Diagnosis:

1. Retrieve sanitized request payload.
2. Check schema version and required fields.
3. Check enums, formats, lengths, and naming rules.
4. Check owner/template/environment references.
5. Compare against a valid request of the same version.
6. Determine whether failure lies in client or server validation.

Remediation:

- Fix inputs or template parameter mappings.
- Improve docs/error messages.
- Never strip validation just to push requests through.

### 5.3. Stale Templates or Unsupported Versions

Symptoms:

- Template not found.
- Action does not exist.
- Generated repository misses files or contains broken configs.
- Backend rejects API/action version.

Check template ID/version, plugin/action versions, source locations, and compatibility matrices. If deprecated, switch to a supported version or follow migration workflows.

### 5.4. Target/Environment Mismatches

Symptoms:

- Resources land in the wrong account/region/namespace.
- Policy denies due to invalid environment.
- Developers see resources in the portal yet miss them in the expected console.

Verify target references across requests, workflow inputs, connector configs, and provider responses. Never infer targets purely from display names.

### 5.5. Pending Approvals

Symptoms:

- Operation sits in `waiting_approval`.
- Request accepted yet provisioning has not started.
- Developers assume the workflow hung.

Inspect approval policies, reviewer groups, expiry, pending tasks, and notification delivery. If rejected or expired, never edit state manually to force execution; open a fresh request per policy if needed.

### 5.6. Duplicate Requests

Symptoms:

- Multiple operations for one intent.
- Duplicate repositories/resources.
- Developers clicked Submit multiple times on a slow UI.

Check idempotency keys, request fingerprints, client retries, and server deduplication. Reconcile side effects before deleting duplicates; another workload may already reference one.

## 6. Diagnosing the Identity Layer

Identity failures require separating authentication, authorization, identity mapping, and execution identity.

### 6.1. Four Identity Types

1. **Requester identity:** human or automation initiating the request.
2. **Platform service identity:** service account running the control plane/workflows.
3. **Connector/provider identity:** credentials calling downstream SCM, cloud, CI/CD, or APIs.
4. **Workload identity:** identity of the running application.

Never swap one for another as a quick fix. Granting cloud admin to requesters or running platform workflows under a service's workload identity can trigger privilege escalation.

### 6.2. Authentication Failures

Signs:

- `401 Unauthorized`.
- Invalid issuer/audience/signature.
- Expired or not-yet-valid tokens.
- OIDC callback/session failures.
- Expired mTLS certificates or broken trust chains.

Check:

- Issuer and audience.
- Clock skew.
- Token expiry and key rotation.
- Redirect/callback configs.
- Certificate chains and trust stores.
- Identity provider health.

Never ask users for raw tokens. Use safe token metadata or identity provider logs.

### 6.3. Authorization Failures

`403` generally indicates an authenticated caller barred from the action. However, providers return `403` for varied reasons.

Check:

- Subject/actor.
- Group/team membership.
- Resource owner.
- Action and environment.
- Role/policy version.
- Approval state.
- Provider-side IAM policies.
- Permission cache/propagation delays.

Never resolve `403`s by granting broad admin roles. Pinpoint the exact minimal permission needed.

### 6.4. Stale Group/Owner Mappings

Symptoms:

- User added to a team yet portal still denies.
- Catalog shows old owners.
- User left a team yet retains access.
- Broken nested group mapping.

Inspect directory sources, sync intervals, group resolvers, catalog entities, and authorization caches. Post-sync, test both positive and negative access to ensure stale rights vanished.

### 6.5. Connector Credential Failures

Symptoms:

- Requester holds permission while SCM/cloud API returns `401`/`403`.
- Multiple workflows against one provider fail together.
- Recent credential rotation.

Inspect service identities, token audiences/scopes, secret references/versions, expiry, rotation, and provider audits. Test credentials through controlled processes without pasting secrets into terminal output or chat.

### 6.6. Confused Deputy and Privilege Escalation

If the backend holds broad credentials, callers can trick the platform into executing beyond their authority. Check:

- Does actor context propagate?
- Does authorization verify target/action/environment?
- Are connectors scoped per team/account/resource?
- Can plugins hit admin endpoints?
- Can inputs alter owners/targets out of scope?

### 6.7. Break-Glass Identity

Break-glass applies strictly to emergencies:

- Documented reason and incident ID.
- Approver or dual control per policy.
- Short duration.
- Narrow scope.
- Full auditing.
- Revocation/rotation post-use.

Never use break-glass as routine operational credentials.

## 7. Diagnosing the Workflow Layer

Treat workflows as durable state machines. Before intervening, verify current state, side effects, and operation ownership.

### 7.1. State Model

Example:

`accepted → validating → waiting_approval → queued → running → succeeded`

Terminal or intervention states:

`rejected`, `failed`, `cancelled`, `partial`, `reconciling`, `timed_out`.

Exact state names vary by engine; what matters is explicit transitions rather than guessing from UI labels.

### 7.2. Stuck Operations

Symptoms:

- Operations linger in `queued`/`running`.
- No fresh step logs.
- Rising queue age.
- Workers idle or ignoring tasks.

Check:

- Queue depth and consumer counts.
- Worker health, leases, and heartbeats.
- Concurrency caps.
- Dead-letter queues.
- Scheduler/lock states.
- Dependency outages.
- Workflow versions.

Never delete operation records just to clear queues. Diagnose worker/lease bottlenecks first.

### 7.3. Step Timeouts

Distinguish:

- Timeout before reaching provider.
- Timeout while provider is processing.
- Provider completed while response dropped.
- Client timed out while workflow continued.

Fetch provider request IDs and check live resource state before retrying.

### 7.4. Retry Storms

Symptoms:

- Sudden surge in provider requests.
- HTTP `429`/`5xx`.
- Growing queue backlogs and workflow durations.
- Multiple operations retrying the same connector.

Check retry policies, exponential backoff, jitter, retry budgets, circuit breakers, and provider `Retry-After`. Throttle concurrency or pause workflow types per runbook; never blindly purge queues.

### 7.5. Duplicate Side Effects

Causes:

- Missing idempotency.
- Retrying after timeouts without checking provider state.
- Duplicate events.
- Mishandled worker leases/locks.
- Clients resubmitting requests.

Cross-check idempotency keys, operation IDs, provider resource IDs, and event IDs. Identify canonical resources and check active consumers before cleaning up.

### 7.6. Partial Failures

For example, repository creation succeeds while namespace provisioning fails. Workflows must record:

- Completed steps.
- Failed step.
- Existing side effects.
- Attempted compensation.
- Remaining resources.
- Next actions and owners.

Never display `failed` as if zero side effects occurred.

### 7.7. Compensation and Rollback

Compensation handles existing side effects; it cannot always restore prior state. Before executing:

- Check whether resources are already in use.
- Check dependencies/shared ownership.
- Assess data loss risks.
- Decide between rollback and forward recovery.
- Record approvals and audits if destructive.

### 7.8. Workflow Version Mismatches

Operations created under old workflow definitions may meet workers running newer code. Check version pinning, serialized state compatibility, plugin/action versions, and migration rules. Never deploy breaking workflow shifts mid-flight without compatibility handling.

### 7.9. Missing Callbacks/Webhooks

Check:

- Provider webhook delivery history.
- Signature validation.
- Endpoint reachability.
- Retry/replay behavior.
- Event ID deduplication.
- Consumer lag.
- Dead-letter queues.

If callbacks vanish, reconcile from provider APIs rather than manually forcing `succeeded`.

## 8. Diagnosing the Provider Layer

Providers hold final truth on action outcomes. Workflow and catalog statuses never replace live provider resource state.

### 8.1. Classifying Responses

| Response / Symptom | Direction to Check |
| --- | --- |
| `400`/`422` | Payload/schema/provider validation |
| `401` | Credentials, issuer, audience, expiry |
| `403` | IAM scope, resource policy, org policy |
| `404` | Account/region/namespace/resource reference |
| `409` | Conflict, duplicate, resource already exists |
| `429` | Quotas/rate limits, `Retry-After` |
| `5xx` | Provider incident, transient failure |
| Timeout | Unknown outcome; inspect resource state |

Status mappings differ across providers; read redacted error codes/bodies alongside provider docs.

### 8.2. Provider Health

Check:

- Status pages/health endpoints.
- API latency and error rates.
- Regional/zonal impacts.
- Service quotas.
- Maintenance windows.
- Network/DNS/TLS connectivity.
- Auth service health.

Never blame providers on a single failed API call. Cross-check sibling requests and provider-side evidence.

### 8.3. Quotas and Rate Limits

Check:

- Account/project/region quotas.
- Per-user/per-API rate limits.
- Resource limits.
- Concurrent operation caps.
- Provider `Retry-After`.
- Recent usage bursts.

Mitigations include queueing/backoff, dialing down concurrency, or requesting quota increases through proper channels. Never retry faster when providers throttle.

### 8.4. Live Resource State

Query via provider references:

- Does the resource exist?
- Which state is it in?
- Are owners/tags/labels accurate?
- Is there drift or partial configuration?
- Did another actor modify or delete it?
- Are dependencies/shared consumers attached?

Compare desired state, workflow state, and actual state prior to reconciliation.

### 8.5. Provider Eventual Consistency

Providers may accept creates while resources lag in list/query APIs. Understand consistency windows, operation status endpoints, and retry semantics. Never assume nonexistent resources purely from an immediate `404`.

### 8.6. Provider API Deprecations/Changes

Symptoms:

- Connectors suddenly return new schemas/errors.
- Specific regions/API versions fail.
- Auth flows change.

Check release/deprecation notices, connector versions, API versions, and contract tests. Pin/upgrade formally rather than hot-patching undocumented behavior without regression tests.

### 8.7. Multi-Provider vs Single-Workflow Failures

If disparate workflows fail against one provider, suspect shared provider/credential/connector faults. If one workflow fails alone, suspect request, permissions, or that workflow's definition. Use scope comparisons to narrow down.

## 9. Reconciling State Across Layers

An operation can simultaneously show conflicting views: workflow `running`, provider resource created, catalog still `pending`. Determine which state holds authority per domain.

### 9.1. Three States to Reconcile

- **Workflow state:** how far the operation/steps progressed.
- **Provider state:** live downstream resources/actions.
- **Catalog projection:** information surfaced to developers.

### 9.2. State Mismatch Matrix

| Workflow | Provider | Catalog | Possible Interpretation |
| --- | --- | --- | --- |
| Running | Absent | Pending | Provider hasn't received or request queued |
| Running | Created | Pending | Provider succeeded; callback/reconcile unfinished |
| Failed | Created | Failed | Side effects persist after failure |
| Succeeded | Absent | Ready | Corrupt state, resource deleted, or weak verification |
| Succeeded | Created | Stale | Catalog projection lagging |
| Unknown | Created | Unknown | Response timed out; needs reconciliation |

Do not substitute this matrix for provider-specific semantics; use it to frame questions.

### 9.3. Reconciliation

Reconciliation compares desired state to actual state and updates operations/catalog from evidence. Requirements:

- Resource identity/reference.
- Desired generation/version.
- Provider queries.
- Drift policies.
- Conflict handling.
- Audit records.
- Safe retries/repairs.

### 9.4. Catalog Is Not the Sole State Source

Catalogs cache/project status for fast display. During incidents, query authoritative provider/workflow sources. After resolving, refresh projections and check freshness.

### 9.5. Never Edit State Manually to Mask Failures

Flipping a catalog entity to `ready` or a workflow to `succeeded` without provider evidence destroys investigability and tricks developers into thinking unready resources work.

## 10. Symptom-Driven Decision Trees

Decision trees guide responders to next steps without replacing specialized policies or runbooks.

### 10.1. API Returns 400/422

1. Collect request ID and sanitized payload.
2. Check schema/API version.
3. Check required fields, types, enums, and references.
4. Check template parameter mappings.
5. Verify server-side validation.
6. Fix inputs or templates; run a new request once zero side effects are confirmed.

### 10.2. API Returns 401

1. Identify whether the caller is a user, platform service, or connector.
2. Check issuer, audience, expiry, signature, and clock skew.
3. Check key rotation/certificate trust.
4. Cross-check identity provider and provider audits.
5. Refresh credentials per process; never widen permissions to bypass errors.

### 10.3. API Returns 403

1. Pinpoint exact action and target.
2. Check actor/group/owner mappings.
3. Check policy version and approvals.
4. Check execution/connector identities.
5. Check provider-side IAM/resource policies.
6. Grant only the exact minimal permission if the request is legitimate.

### 10.4. Operation Queued/Running Too Long

1. Check operation age and last state transition.
2. Check queue age/depth and worker health.
3. Check leases, locks, concurrency, and dead-letter queues.
4. Check last step and dependencies.
5. Check provider request/resource states.
6. Reconcile prior to retrying.

### 10.5. Operation Failed Yet Resource Exists

1. Preserve operation and resource evidence.
2. Check provider state and owner.
3. Identify which step failed post-side-effect.
4. Check catalog consumers/dependencies.
5. Pick forward recovery or compensation.
6. Clean up only after verifying zero active usage.

### 10.6. Multiple Workflows Failing Together

Compare shared dependencies:

- One connector/plugin version?
- One service identity/credential?
- One provider account/region?
- One policy release?
- One workflow engine/queue?
- One network path/DNS/TLS link?

If failures cluster around a shared dependency, broaden the investigation beyond a single request.

## 11. Matrix of Symptoms, Suspected Layers, and Evidence

| Symptom | First Suspected Layer | Evidence to Gather |
| --- | --- | --- |
| `400`/`422` immediately on submit | Request | Sanitized payload, schema, validation errors |
| `401` across all actions | Identity | Issuer/audience/expiry, IdP logs |
| `403` on a single target | Identity/request | Actor, owner, policy, target |
| `403` across multiple workflows on one provider | Provider identity | Connector credentials/scopes, provider audits |
| Stuck waiting approval | Request/workflow | Approval policy, reviewer queue, expiry |
| Stuck queued | Workflow | Queue age, worker health, leases |
| Running with no step logs | Workflow | Worker heartbeats, traces, scheduler |
| Timeout with unclear outcome | Workflow/provider | Provider request ID, live resource state |
| Sudden spike in `429` | Provider/workflow | Quotas, `Retry-After`, retry rates |
| Duplicate resources | Request/workflow | Idempotency keys, provider IDs, duplicate events |
| Resource exists yet task failed | Workflow/provider | Step history, side effects, provider state |
| Stale catalog | Provider/catalog | Source timestamps, ingestion lag, reconciliation |
| Plugin failing after upgrade | Workflow/provider integration | Plugin/core/API versions, compatibility tests |
| Secret marker appears in logs | Security incident | Log references, task/trace IDs, access audits |

## 12. Safe Remediation: Retry, Reconcile, Compensate, Cancel

Choose actions based on actual state; these actions are not interchangeable.

### 12.1. Retry

Retry only when:

- Failure is classified as transient or retryable.
- Requests carry explicit idempotency semantics.
- Provider state was checked or the API guarantees deduplication.
- Retry budgets remain below limits.
- Zero unknown side effects exist.

Never auto-retry validation errors, authorization denials, sustained quota limits, or destructive operations with unknown outcomes.

### 12.2. Reconcile

Use when workflow/provider/catalog states may have diverged:

1. Read desired state and generation.
2. Query live provider state.
3. Confirm resource identity and owner.
4. Check drift/conflicts.
5. Choose updating projections, resuming operations, or repairing.
6. Log audits and evidence.

Reconciliation is the preferred choice when providers accepted requests yet responses/callbacks dropped.

### 12.3. Compensate

Use when part of a workflow produced side effects requiring counter-actions. Before running, inspect shared dependencies, resource usage, data retention, and approvals. Never delete a resource solely because a failed operation created it.

### 12.4. Cancel

Cancelling stops subsequent steps or requests workflow termination; it does not automatically undo prior side effects. Post-cancel, verify provider state and clean up as needed.

### 12.5. Resume

Resume operations only when the engine supports resume semantics and state is verified. Never edit workflow databases or manually force state transitions past failing steps without a supported process.

### 12.6. Disable/Contain

During plugin/connector compromise or retry storms:

- Temporarily disable affected extensions or workflows per runbook.
- Revoke impacted credentials/identities.
- Restrict egress/concurrency.
- Preserve evidence.
- Assess in-flight operations and existing resources.
- Notify owners and incident commanders.

Containment must shrink impact without destroying state needed for recovery.

## 13. Runbook 1: Service Creation Fails

### 13.1. Trigger

Developer submits a template/scaffolder task yet receives no repository, catalog entity, or completed provisioning.

### 13.2. Triage

1. Collect task ID, operation ID, request/correlation IDs.
2. Check template ID/version and input validation.
3. Check requester identity and group/owner mappings.
4. Check the last completed task step.
5. Inspect the repository in SCM.
6. Inspect provisioning operation/provider states.
7. Inspect catalog entity and ingestion status.

### 13.3. Remediation

- Bad input: fix request/template parameters.
- SCM auth failure: fix connector identity within scope.
- Provisioning timeout: look up provider state, then reconcile.
- Catalog ingestion error: fix provider/processor and refresh safely.
- Partial success: keep valid resources; resume or compensate per workflow contract.

### 13.4. Verify

- Repository has right owner/project.
- Resources live in the right account/region/namespace.
- Secret bindings expose zero values.
- Catalog has accurate owner and references.
- Operation state reflects real outcomes.

## 14. Runbook 2: Provisioning Timeout or Duplicate Resources

### 14.1. Trigger

Workflow times out calling cloud/Kubernetes/IaC providers; developer retries and discovers multiple resources serving the same intent.

### 14.2. Triage

- Collect operation ID, idempotency key, and provider request ID.
- Check whether the provider received the request.
- Query resources by immutable ID/tags/operation references.
- Inspect owner, creation timestamps, and dependencies.
- Compare workflow desired state against live provider state.

### 14.3. Remediation

- Resource properly created: reconcile workflow/catalog.
- Resource absent and provider confirms request inactive: retry under idempotency policy.
- Duplicates exist: verify canonical resource, consumers/dependencies, and owner before cleanup.
- Provider state unknown: wait out consistency windows or escalate to provider; stop firing fresh requests.

### 14.4. Verify

- Only intended resources remain.
- Owners/tags/policies are right.
- Workflow holds a terminal state.
- Catalog is up to date.
- Audits retain both creation and remediation.

## 15. Runbook 3: 401/403 from Provider

### 15.1. Trigger

IDP accepts a request yet the connector hits `401`/`403` calling SCM, cloud, CI/CD, or secrets manager.

### 15.2. Triage

1. Separate requester identity from connector identity.
2. Retrieve provider request ID and redacted error codes.
3. Check credential reference/version/expiry.
4. Check token issuer/audience/scope or certificate trust.
5. Check provider IAM/resource policies.
6. Identify recent changes: rotations, group edits, policy releases.

### 15.3. Remediation

- Rotate/reissue connector credentials via secrets manager.
- Update to least-privilege scope.
- Fix account/project/namespace mappings.
- Refresh caches via supported mechanisms.
- If permission changes require approvals, follow standard processes.

### 15.4. Verify

- Connector identity holds only necessary permissions.
- Authorized requests succeed.
- Out-of-scope requests still fail denied.
- Audits and credential rotation evidence are complete.

## 16. Runbook 4: Stuck Workflow or Retry Storm

### 16.1. Trigger

Operation queue age rises, workers fall behind, or connectors hammer providers with retries.

### 16.2. Triage

- Identify impacted workflow types/versions.
- Inspect queue depth, age, concurrency, and worker heartbeats.
- Inspect provider errors/`429`/`5xx` and `Retry-After`.
- Check retry/backoff configurations.
- Inspect dead-letter queues and poison messages.
- Determine whether impact hits one operation or an entire cohort.

### 16.3. Containment

- Lower concurrency or pause workflow types per runbook.
- Open circuit breakers if policy allows.
- Stop aggressive retries against throttled providers.
- Preserve operation and message evidence.
- Notify provider/connector owners.

### 16.4. Recovery

- Restore dependencies/credentials.
- Tune retry budgets/backoff.
- Requeue messages via supported tools.
- Process dead-letter messages after inspecting payloads.
- Reconcile operations holding unknown outcomes.

### 16.5. Verify

- Queue age drops steadily.
- Error/throttle rates return within thresholds.
- Operations create zero duplicate side effects.
- Dead-letter backlogs have assigned owners.
- Alerts and dashboards confirm recovery.

## 17. Runbook 5: Stale Catalog or Wrong Ownership

### 17.1. Trigger

Developers spot wrong owners, deployment statuses, dependencies, or resource states.

### 17.2. Triage

- Identify the wrong field.
- Trace source of truth and source references.
- Inspect last refresh/source timestamps.
- Inspect provider/processor errors.
- Check entity identity, duplicates, and renames.
- Check whether multiple producers overwrite the field.

### 17.3. Remediation

- Correct data at the source of truth.
- Trigger refresh/reconciliation via supported paths.
- Handle duplicates/orphans per lifecycle policy.
- Fix ownership mappings and group sync.
- Never manually edit caches/catalogs if sources will overwrite them.

### 17.4. Verify

- Fields match sources and owners.
- Freshness meets thresholds.
- Relationships point to valid entities.
- Permission-aware visibility stays intact.
- Stale/unknown states are resolved.

## 18. Runbook 6: Suspected Secret Exposure or Unauthorized Action

### 18.1. Trigger

Secret markers/tokens appear in logs/task output; resources change under unknown actors; plugins/connectors act out of scope.

### 18.2. Prioritize Containment

- Activate security escalation/incident response.
- Restrict access to logs/artifacts holding sensitive data.
- Revoke/rotate credentials per procedure.
- Disable affected plugins/connectors or workflows if needed.
- Preserve audits, traces, and artifact references.
- Determine blast radius and impacted resources/tenants.

### 18.3. Investigation

- Actors, identities, and permission decisions.
- Secret references/versions and usage locations.
- Log sinks, traces, task histories, artifacts, and retention copies.
- Plugin/connector versions and dependencies.
- Provider audit events.
- Exposure start/end timestamps.

### 18.4. Verify and Recover

- Old credentials are invalidated.
- Fresh credentials carry minimal scopes.
- Outputs/logs are remediated per security policy.
- Unauthorized access is contained.
- Plugins/connectors pass review before re-enabling.
- Incident owner approves closure.

Never delete logs/audits needed for investigation arbitrarily. Remediating secret-tainted copies must obey organizational security and retention policies.

## 19. Incident Severity, Ownership, and Communication

Technical diagnosis must pair with incident coordination. Users need clear impact, safe workarounds, and update cadences.

### 19.1. Assessing Severity

Factors:

- Number of affected developers/teams/services.
- Criticality of impacted workflows.
- Production impact.
- Security/data exposure.
- Resource corruption or unintended deletions.
- Outage duration and workaround availability.
- Blast radius of shared identities/providers.

Specific severity tiers follow organizational policy. Never assign severity purely from HTTP status codes.

### 19.2. Roles

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates, sets severity, prioritizes, drives communication |
| Technical lead | Directs technical investigation and remediation |
| Platform owner | Portal/API/workflows/catalog |
| Identity/security owner | IAM, credentials, policies, containment |
| Provider owner | Cloud/SCM/CI/CD/secrets manager |
| Scribe | Timeline, decisions, evidence, action log |
| Communications owner | Updates developers/stakeholders |

One person may wear multiple hats in smaller incidents, yet authority over destructive remediation must stay explicit.

### 19.3. Communication Updates

An update should include:

- Known impact.
- Affected workflows/providers.
- Start time.
- Safe workarounds if available.
- Current investigation focus.
- Risks/side effects to avoid.
- Time of next update.

Never publish tokens, secrets, sensitive internal endpoints, or personal data in broad channels.

### 19.4. Developer-Facing Status

The portal can show incident banners or status messages clearly stating:

- Which journeys are impacted.
- Whether new requests should proceed.
- Whether running operations should wait.
- Whether approved workarounds exist.
- Where to get support.

Discourage developers from mass-retrying while providers throttle or workflows await reconciliation.

### 19.5. Escalation

Escalate when:

- Security incidents or credential exposures occur.
- Production data/resources are impacted.
- Provider outages/quotas require provider owners.
- Operation states cannot recover safely.
- Blast radius remains unclear.
- Incidents breach SLOs or response windows.

## 20. Practice: Reading Logs, Metrics, and Traces

### 20.1. Start from One Operation

Pick a failed operation and trace:

1. When was the request received?
2. Who was the actor and what was the policy decision?
3. When did the workflow start?
4. What was the last successful step?
5. Which provider did the connector call?
6. Which request ID/error did the provider return?
7. What state is the live resource in?
8. Has the catalog updated?

### 20.2. Metrics to Scope Impact

- Request and error rates per endpoint.
- `401`/`403` rates by identity/provider.
- Workflow queue age and duration.
- Retry counts per connector.
- Provider `429`/`5xx` rates.
- Catalog ingestion lag.
- Plugin error rates.
- Secret scan findings.

Keep metric labels bounded in cardinality. Never put tokens, user emails, or sensitive secret references into labels.

### 20.3. Traces to Pinpoint Failing Boundaries

Traces should carry spans for request, policy evaluation, workflow steps, connector calls, and provider responses. When spans drop, check header propagation and async context passing.

### 20.4. Audits to Prove Actor/Action

Audits must capture:

- Actor/requester.
- Effective execution identity.
- Action/target.
- Approval/policy decision.
- Timestamp.
- Outcome.
- Correlation/operation references.

Never use application logs instead of audits when proving who executed an action.

### 20.5. Example Interpretation

Suppose:

- API returned `202` and created an operation ID.
- Policy decision was `allow`.
- Workflow called the cloud connector.
- Connector got `429` and retried.
- Provider resource does not yet exist.
- Catalog stays `pending`.

The sound conclusion is that request and authorization passed while the workflow is throttled by the provider; apply backoff/queueing and monitor provider state. Do not tell the developer to tweak their request or add permissions.

## 21. Case Study A: Service Creation Fails Due to Invalid Owner

### 21.1. Context

A developer selects the API template and enters an owner group that was recently renamed. The portal fails creating the catalog entity; no repository or cloud resources exist yet.

### 21.2. Investigation

- Request payload carried the old owner reference.
- Validation reported entity reference not found.
- Workflow never called SCM or cloud providers.
- Zero downstream side effects exist.

### 21.3. Root Cause

The group rename had not synced into template options/catalog identity mappings. This is a request/metadata issue, not a provider outage.

### 21.4. Remediation

- Refresh group mappings/sources of truth.
- Fix dynamic template options.
- Enforce server-side owner reference validation.
- Add tests for group renames/deprovisioning.

### 21.5. Verify

Developer resubmits with the valid owner; catalog entity links to the right group; zero duplicate operations/resources exist.

## 22. Case Study B: Expired Connector Credentials

### 22.1. Context

Multiple teams cannot create new repositories. Portal logins work; requests get accepted yet the SCM API returns `401`.

### 22.2. Investigation

- Requester identities are valid.
- Platform policy decision is `allow`.
- Workflows fail at the SCM connector.
- Provider audits show the service credential expired.
- Catalog reads remain unaffected.

### 22.3. Root Cause

Connector credentials missed rotation deadlines, or secret references stayed pinned to an old version.

### 22.4. Remediation

- Reissue/rotate credentials per process.
- Update secret references/versions.
- Verify scopes cover only needed operations.
- Run sandbox read/write tests.
- Reconcile failed operations to prevent duplicate repositories.

### 22.5. Lesson Learned

Monitor credential expiry, rotation success, and connector health. Separating requester identity from connector identity pinpoints the failing layer cleanly.

## 23. Case Study C: Workflow Times Out After Resource Creation

### 23.1. Context

A developer requests namespace creation. The provider receives the request and creates the resource, yet the connector times out before reading the response. The workflow marks `failed`; the developer resubmits and creates a second namespace.

### 23.2. Investigation

- Two operations share identical request intent.
- Provider audits confirm the first request succeeded.
- The first operation lacks a provider response.
- The second request lacked a shared idempotency key.
- Catalog holds two resource references.

### 23.3. Root Cause

Timeouts were treated as definitive failures. Workflows did not query provider state before retrying, and APIs did not deduplicate logical requests.

### 23.4. Remediation

- Identify the canonical resource by owner/operation intent.
- Verify whether workloads/dependencies use either resource.
- Clean up duplicates only after approvals and evidence.
- Reconcile the initial operation and catalog.
- Implement idempotency keys and provider lookup/reconciliation.

### 23.5. Lesson Learned

Timeouts represent unknown outcomes until provider state is verified. Retries require idempotent semantics.

## 24. Case Study D: Provider Throttling Triggers a Retry Storm

### 24.1. Context

Following a major onboarding wave, concurrent workflows create cloud resources simultaneously. The provider returns `429`; workflows retry aggressively, backing up queues and slowing unrelated tasks.

### 24.2. Investigation

- Provider `429` error rates climb per account/region.
- Queue age and retry counts spike.
- Some requests succeed when paced slower.
- Zero signs of request validation or auth failures.

### 24.3. Root Cause

Concurrency exceeded quotas; retry policies ignored `Retry-After` and lacked retry budgets.

### 24.4. Remediation

- Cap concurrency per provider/account.
- Apply backoff with jitter and honor `Retry-After`.
- Partition queues by provider or workload class.
- Request quota increases formally if needed.
- Monitor backlogs and drain smoothly.

### 24.5. Lesson Learned

Rate limiting belongs in workflow design, not just provider error handling. Conduct capacity planning and burst load tests.

## 25. Case Study E: Catalog Reports Ready Even Though Deployment Failed

### 25.1. Context

A developer sees their service `Ready` in the catalog while the latest deployment actually failed. SRE opens the service page assuming the workload is healthy.

### 25.2. Investigation

- Catalog status updated from an older event.
- Consumers ignored sequence/version checks.
- `DeploymentFailed` arrived before a retried/out-of-order `DeploymentSucceeded`.
- Catalog projection overwrote newer status with stale events.

### 25.3. Root Cause

Event consumers lacked ordering/version enforcement, and the catalog failed to reconcile against the CI/CD source of truth.

### 25.4. Remediation

- Enforce deployment generations/sequences.
- Discard stale events.
- Reconcile against the CI/CD API.
- Surface status timestamps/sources.
- Add duplicate/out-of-order event tests.

### 25.5. Lesson Learned

The catalog is a projection for developers. Statuses require freshness/provenance and cross-checking against authoritative systems.

## 26. Case Study F: Compromised or Overprivileged Plugin

### 26.1. Context

After installing a new plugin, audits reveal it calling APIs outside approved scope using a broad shared credential.

### 26.2. Investigation

- Plugin ID/version and artifact digest.
- Publisher/release provenance.
- Manifest permissions vs runtime API calls.
- Network egress and identity usage.
- Provider audit events.
- Accessed resources/teams.

### 26.3. Containment

- Disable the plugin per emergency runbook.
- Revoke compromised credentials.
- Assess resource/data exposure.
- Retain logs/audits/artifact references.
- Notify security incident owners.

### 26.4. Recovery

- Replace shared credentials with narrowly scoped identities.
- Audit dependencies/source/build pipelines.
- Test the plugin in a sandbox.
- Re-enable only after security approval.
- Monitor behavior post-recovery.

### 26.5. Lesson Learned

Plugins are code capable of side effects. Require provenance, least privilege, isolation, egress controls, and emergency kill switches.

## 27. Post-Incident Reviews and Corrective Actions

Post-incident reviews aim to uncover systemic conditions allowing incidents and reduce recurrence. Never stop at "developer made a mistake" or "provider errored" when validation, retries, visibility, or recovery can be strengthened.

### 27.1. Timeline

Record:

- First symptom.
- Detection/alert.
- Incident declared.
- Triage findings.
- Containment.
- Recovery.
- Service restored.
- Follow-up verification.

### 27.2. Review Questions

- Which request triggered the incident?
- Which identities/permissions were involved?
- What were the workflow state and side effects?
- What was actual provider state?
- Why did alerts/detection not fire sooner?
- What information reached developers?
- Were runbooks helpful?
- Were retry/reconcile/compensation safe?
- Were recent changes related?
- Which guardrails or evidence were missing?

### 27.3. Corrective Actions

Categorize:

- **Prevent:** validation, policies, idempotency, quotas.
- **Detect:** metrics, alerts, audits, freshness checks.
- **Contain:** disable plugins, circuit breakers, credential revocation.
- **Recover:** reconciliation, compensation, retry/resume.
- **Learn:** docs, training, runbooks, architecture updates.

### 27.4. Action Item Quality

Every action item needs:

- Concrete description of change.
- Owner.
- Priority/risk.
- Due date.
- Acceptance evidence.
- Dependencies.
- Tracking status.

"Be more careful" or "monitor better" are not verifiable action items.

### 27.5. Blameless Yet Accountable

Reviews examine decisions, signals, design, and working conditions. Blameless does not mean dropping accountability to fix the system; owners and deadlines remain essential.

## 28. Metrics for IDP Diagnosis and Operations

Metrics should surface issues early, scope impact, and measure recovery quality.

### 28.1. Request Metrics

- Request validation failure rate.
- Duplicate submission rate.
- Approval wait times.
- Request rejection reasons.
- Template/version failure counts.

### 28.2. Identity Metrics

- Authentication failure rate.
- Authorization denial rates by action/resource class.
- Connector credential expiry/rotation status.
- Group sync lag.
- Permission cache propagation delay.
- Break-glass usage.

### 28.3. Workflow Metrics

- Queue depth/age.
- Operation durations.
- Step failure/retry counts.
- Timeout/partial failure rates.
- Reconciliation success rates.
- Dead-letter queue sizes.
- Duplicate side-effect incidents.

### 28.4. Provider Metrics

- API latency/error/throttle rates.
- Quota utilization.
- Provider operation completion times.
- Resource drift.
- Credential failures.
- Regional availability.

### 28.5. Recovery Metrics

- Mean time to detect (MTTD).
- Mean time to acknowledge (MTTA).
- Mean time to restore (MTTR).
- Time to identify failing layer.
- Percentage of incidents carrying correlation IDs.
- Reopened incidents.
- Repeat incident rates.

### 28.6. Guardrails

- Secret leakage findings.
- Unauthorized action attempts.
- Resource cleanup failures.
- Orphaned resources.
- Audit gaps.
- Stale catalog statuses.

Never optimize MTTR by closing incidents before verifying provider state and catalog accuracy.

## 29. Self-Check Questions

1. Why can one portal error stem from multiple layers?
2. How do the four axes—request, identity, workflow, and provider—differ?
3. How are Request ID, Operation ID, Correlation ID, and Provider Request ID used?
4. Why distinguish requester identity from connector identity?
5. Which investigation paths do `401` and `403` typically point toward?
6. Why shouldn't `403` errors be solved with admin credentials?
7. How should queues, workers, and leases be checked for stuck workflows?
8. Does a timeout always mean the provider skipped the action?
9. How does idempotency reduce duplicate side effects?
10. How should partial failures be surfaced and handled?
11. When do you choose retry, reconcile, compensate, cancel, or resume?
12. Why does catalog status not replace provider state?
13. How should HTTP `429` drive retry/backoff?
14. How can out-of-order events corrupt catalog state?
15. When are containment and security escalation mandatory?
16. What roles do Incident Commander, Technical Lead, and Scribe play?
17. Which attributes must post-incident action items carry?
18. Which metrics reveal retry storms?
19. How do you verify an incident is fully resolved?
20. How do design improvements and runbooks cut repeat incidents?

## 30. Acceptance Checklist for Diagnostic Processes

### 30.1. Request

- [ ] Action, target, owner, environment, and inputs verified.
- [ ] Template/API/workflow versions recorded.
- [ ] Approvals and policy decisions checked.
- [ ] Idempotency/duplicate requests checked.
- [ ] Pre-retry side effects verified.

### 30.2. Identity

- [ ] Requester identity identified.
- [ ] Platform service identity identified.
- [ ] Connector/provider identity identified.
- [ ] Workload identity distinguished.
- [ ] Authentication and authorization checked separately.
- [ ] Group/owner mappings and cache freshness checked.
- [ ] Credential scopes/expiry/rotation checked.

### 30.3. Workflow

- [ ] Operation ID and state transitions traced.
- [ ] Last successful step identified.
- [ ] Queues/workers/leases/dead-letters checked.
- [ ] Retry/idempotency/timeout semantics evaluated.
- [ ] Partial side effects and compensation identified.
- [ ] Callbacks/events/reconciliation checked.

### 30.4. Provider

- [ ] Provider request IDs/error codes gathered.
- [ ] Health, quotas, rate limits, and regions checked.
- [ ] Live resource state verified.
- [ ] Provider eventual consistency accounted for.
- [ ] Desired/workflow/provider states compared.
- [ ] Provider owners engaged when needed.

### 30.5. Recovery and Closure

- [ ] Retry/reconcile/compensate/cancel chosen with rationale.
- [ ] Destructive actions carry proper owners/approvals.
- [ ] Zero unintended duplicate/orphan resources remain.
- [ ] Credentials/permissions safely restored.
- [ ] Catalog projections and freshness verified.
- [ ] Developers received status and next actions.
- [ ] Evidence and audits retained per policy.
- [ ] Corrective actions carry owners and acceptance criteria.

## 31. Applied Conclusion

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, effective incident diagnosis begins with a specific operation and traces four layers: request, identity, workflow, and provider. Requests capture intent and inputs; identity confirms actors and execution permissions; workflows reveal state and side effects; providers confirm what actually happened. Correlation IDs, audits, traces, operation history, and resource references bind those layers into a single evidence chain.

Recovery must rest on actual state. Retries apply only when outcomes are known and idempotent; reconciliation resolves desired/actual divergence; compensation addresses existing side effects; cancellation never implies automatic rollback. On credential exposure or unauthorized actions, prioritize containment and security incident response. Post-recovery, verify provider resources, workflow state, and catalog projections together.

**A sound diagnostic process does not stop at making an error message disappear. It proves root cause, restores accurate state, preserves audits, and drives corrective actions so incidents stay rare.**
