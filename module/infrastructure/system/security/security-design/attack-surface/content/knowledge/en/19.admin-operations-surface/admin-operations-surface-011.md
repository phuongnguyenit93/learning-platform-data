# Batch Triggers

## Learning Objectives

After this lesson, you will be able to:

- Explain batch triggers and distinguish batch-launching APIs from per-request business APIs.
- Identify the attack surface across bulk operations, schedulers, job queues, workers, batch runners, and target systems.
- Design authentication, action/resource/tenant authorization, and approvals for high-impact batches.
- Control target lists, scopes, batch sizes, runtimes, and fan-out permissions.
- Apply idempotency, deduplication, concurrency limits, retry budgets, and safe cancellation.
- Handle partial failures, checkpoints, resumes, and compensation without creating duplicate side effects.
- Protect payloads, file imports, secrets, job parameters, and data inside queues/logs.
- Monitor batch triggers, job executions, privileged changes, and signs of abuse.
- Test batch triggers within approved scope and verify the entire job lifecycle.

## 1. What is a batch trigger?

A **batch trigger** is an API, event, or operational mechanism used to launch a batch processing task over a set of records, resources, tenants, or workloads. Instead of performing an operation on a single object, the trigger creates a job capable of processing hundreds, thousands, or more objects in batches.

Examples:

- Triggering end-of-day report calculations for a group of tenants.
- Synchronizing data from a source system to a target system.
- Replaying failed events or reindexing search indices.
- Sending notifications to a recipient list.
- Revoking sessions or credentials across a set of resources.
- Executing cleanup, archive, or retention jobs.
- Running migrations or maintenance tasks by namespace/region.
- Launching a rollout wave or reprocessing data by partition.

Batch triggers typically only accept the request and enqueue a job. Workers or job runners execute the work asynchronously. Consequently, the attack surface spans the launching API, scheduler, queue, job metadata, worker identity, input data, target systems, and cancel/retry/resume controls.

Batch triggers can generate far greater impact than an ordinary request. An authenticated request missing proper scope validation can trigger actions across multiple tenants or resources. A retry or fan-out flaw can cause massive load, send duplicate notifications, or mutate state at scale.

### 1.1. How do batch triggers differ from bulk APIs?

Bulk APIs typically execute multiple operations immediately within the request or return synchronous results. Batch triggers typically create jobs processed afterward. A system may combine both: an API accepts an ID list, validates scope, and spawns a job for workers to process.

The critical distinction lies in the timing of authorization and execution. A caller's permissions may change between job creation and worker execution. Systems must define when policies are evaluated, whether permissions are rechecked at execution time, and whether jobs continue if the initiator loses privileges.

### 1.2. Impact of batch operations

- Modifying unintended records or resources at scale.
- Generating floods of emails, notifications, payments, or webhooks.
- Exhausting workers, queues, database connections, or API quotas.
- Mixing data across tenants or environments.
- Repeating side effects on retries or resumes.
- Deleting, archiving, or exporting data with overly broad scope.
- Creating privileged execution paths through schedulers or job runners.
- Complicating investigations if actors, targets, and per-item outcomes are not recorded.

## 2. Batch trigger flow and trust boundaries

A typical architecture:

~~~text
Operator / Application / Scheduler
              |
              v
       Batch Trigger API
              |
      Authentication + Policy
              |
      Validate scope + approval
              |
              v
        Job record / Queue
              |
              v
       Batch orchestrator
              |
       +------+------+
       |             |
       v             v
    Worker A      Worker B
       |             |
       +------+------+
              |
              v
       Target services/data
              |
              v
       Results + audit trail
~~~

### 2.1. Boundaries to protect

- Human operators, client services, and schedulers.
- API gateways and batch trigger endpoints.
- Identity providers, authorization, and approval services.
- Job stores, queues, event buses, and scheduler metadata.
- Orchestrators and worker runtimes.
- Workers to databases, cloud APIs, or downstream services.
- Job results, logs, exports, and dashboards.
- Cancel, retry, resume, and redrive interfaces.

Each boundary must define principals, permissions, data, network paths, and auditing. Never assume workers share the same privileges as the person who created the job.

### 2.2. Threat modeling

For each trigger, answer:

- Who can launch the job?
- Which tenants, resources, regions, or environments can be selected?
- How is the target list verified?
- What is the maximum number of targets the job can affect?
- Does the action require approval or a change window?
- Under which identity does the job run?
- Are permissions checked at creation time or execution time?
- Can duplicate jobs be created or run concurrently?
- If a job fails midway, where does resume continue from?
- Who can view outputs, cancel, retry, or delete jobs?

### 2.3. Assets to protect

- Batch trigger APIs and policies.
- Job definitions, payloads, and parameters.
- Queues, schedulers, checkpoints, and job metadata.
- Worker images, runtime identities, and secrets.
- Target data/resources and downstream services.
- Approval records, execution logs, and audit evidence.
- Availability, quotas, and result integrity.

## 3. Inventorying batch triggers and job types

Not all batch jobs carry identical risk. Inventory every trigger and classify by action, scope, and reversibility.

### 3.1. Batch job categories

| Category | Examples | Risks to consider |
|---|---|---|
| Read/aggregate | Reports, analytics, reconciliation | Data exposure, query overload |
| Data transform | ETL, normalization, reindexing | Mis-mapping, corrupted data |
| Notification | Email, SMS, webhooks | Spam, duplicates, recipient leakage |
| State change | Status updates, owner assignment | Mass unauthorized modifications |
| Destructive | Purge, delete, archive | Data loss, hard recovery |
| Security action | Token revocation, key rotation | Service disruption, loss of access |
| Infrastructure | Restart, scale, rollout | Availability and blast radius |
| Recovery | Retry, replay, backfill | Duplicate side effects, load spikes |

### 3.2. Minimum inventory

For each batch trigger, record:

- API method/path or event name.
- Job type, version, and owner.
- Actors, service principals, and scheduler identities.
- Allowed target resources and tenant scope.
- Maximum batch size and fan-out.
- Execution windows, timeouts, and concurrency.
- Retry, checkpoint, idempotency, and cancellation behaviors.
- Approval requirements and change references.
- Worker images, secrets, and downstream dependencies.
- Output locations, retention, and access policies.
- Audit events, alerts, and runbooks.

### 3.3. Discovering hidden triggers

Batches may be launched by cron, event rules, webhooks, message consumers, admin dashboards, or internal scripts. Inventory triggers that do not traverse public APIs as well. A scheduler holding production permissions remains a privileged principal even without human interaction.

## 4. Authentication for humans and automation

Batch triggers are typically invoked by operators, services, or schedulers. Each caller requires a distinct identity.

### 4.1. Human operators

- Use a centralized identity provider.
- Require MFA aligned with impact.
- Use step-up authentication for destructive or cross-tenant jobs.
- Enforce session lifetimes and revocation policies.
- Bind actors to requests and approvals.
- Never use shared operational accounts.

### 4.2. Service and scheduler identities

Each scheduler or service should only be permitted to invoke needed job types. Never share a single admin token across all cron jobs. Prefer workload identities or short-lived credentials; bind issuer, subject, audience, and environment.

### 4.3. Token validation

Validate issuer, signature, audience, expiry, scope, and principal. Never trust role or tenant headers sent by clients unless verified and bound by a gateway. Staging tokens must never be accepted in production.

### 4.4. Worker identity

Workers hold dedicated identities to access target services. They should not inherit all of the operator's privileges. Scope permissions by job type, resource scope, and time; if a worker processes multiple tenants, enforce explicit tenant context controls.

## 5. Authorization by action, resource, and tenant

Batch triggers require multi-layered authorization.

### 5.1. Action-level authorization

A principal permitted to run reports may not be permitted to purge data. Roles must distinguish job types and actual actions, not merely generic privileges like `operator`.

### 5.2. Resource-level authorization

Verify permissions on every requested resource or resource set. Do not merely authorize endpoint access and blindly trust a client-sent ID list. A single request may mix IDs across multiple projects or tenants.

### 5.3. Tenant isolation

Tenant context must come from verified identity or trusted server-side context. Never treat a request's tenant ID as proof of authorization. Multi-tenant batches require explicit policies, owners, and approvals.

### 5.4. Creation-time vs. execution-time authorization

There are two main approaches:

- **Snapshot authorization:** records approved permissions and scope at job creation time. Ensure snapshots are tamper-proof and expire.
- **Execution-time authorization:** workers recheck permissions during execution. This reflects the latest privilege changes, though it can leave jobs partially complete if privileges are revoked mid-run.

Some systems combine both: checking and approving at creation time, then rechecking critical conditions at runtime. Explicitly define behavior when privileges change.

### 5.5. Deny by default

New job types, new resources, or new tenants are not automatically permitted. Deny by default and require explicit policies.

## 6. Target selection and batch scope

Incorrect scoping is one of the most dangerous failure modes of batch operations.

### 6.1. Do not trust client-supplied target lists

Clients may supply ID lists, filters, queries, or import files. The server must validate every target or enforce a policy-bounded selector. Never let arbitrary filters determine out-of-scope resources.

### 6.2. Canonicalizing targets

Before creating a job:

- Resolve IDs to authoritative resources.
- Verify account/project/region/environment.
- Verify tenant and owner.
- Deduplicate according to explicit rules.
- Check whether resources were deleted or changed state.
- Compute the actual target count.
- Save canonicalized snapshots or query criteria.

Never rely solely on display names or mutable caller-editable tags.

### 6.3. Maximum scope

Enforce maximum limits per job type, principal, tenant, and environment. Jobs exceeding thresholds require splitting, extra approvals, or separate workflows. Prohibit `all` or wildcard values without special guardrails.

### 6.4. Preview and dry run

Provide previews showing target counts, scopes, and expected impact before execution. Dry runs must execute the exact same target resolution and policy logic as actual execution. Preview results must expire; if resources change before execution, re-verify.

### 6.5. Snapshot vs. dynamic selection

Target lists can be captured at job creation or queried again when workers run. Snapshots pinpoint the exact approved scope; dynamic selection may pick up new resources created after approval. For high-risk operations, prefer immutable scopes or require re-approval if resolved targets change.

## 7. Input validation and job definitions

Batch requests often carry many parameters capable of heavily influencing execution.

### 7.1. Schema validation

- Validate job types and versions.
- Check types, ranges, enums, and formats.
- Bound payload sizes, target counts, and object nesting depth.
- Reject unsupported fields.
- Never bind requests directly into internal job models.
- Normalize timezones, timestamps, and durations.
- Validate file/import formats where applicable.

### 7.2. Job template allowlists

If the API accepts a job or task name, select from a server-side registry. Never let clients pass arbitrary executables, container images, shell commands, modules, or plugins.

### 7.3. Parameter injection

Never concatenate inputs into shells, SQL, templates, or query expressions. Use argument binding and parameterized APIs. For identifiers like tables, columns, namespaces, or operations, enforce allowlists and check permissions.

### 7.4. Versioned job schemas

Attach schema versions to jobs. Workers process only supported versions. When deploying new workers, maintain compatibility windows or migration strategies for queued jobs.

### 7.5. Immutable job specifications

Once approved and enqueued, actions, targets, parameters, and approval references should not be arbitrarily mutable. If changes are needed, create a new job or version with corresponding auditing and authorization.

## 8. Approvals and privileged batch workflows

Batches can affect resources at scale, so certain jobs require approvals or separation of duties.

### 8.1. When is approval required?

Consider requiring approvals for:

- Production or cross-region operations.
- Cross-tenant batches.
- Sensitive data exports.
- Deletes, purges, archives, or overwrites.
- Large-scale credential revocation/rotation.
- Notifications to large recipient counts.
- Jobs exceeding target or cost thresholds.
- Security policy or infrastructure modifications.

### 8.2. Approvals must bind to specific contents

Approvals must bind to:

- Requesting actor.
- Job type and version.
- Target scope or snapshot hash.
- Parameters and target counts.
- Environment and expiration window.
- Justification, ticket, or incident reference.
- Approver and timestamp.

If payloads, targets, or parameters change, prior approvals no longer apply automatically.

### 8.3. Separation of duties

For high-impact jobs, creators should not self-approve. Two approvers or two independent principals may be required. Never allow the same automation token to both create and self-approve jobs.

### 8.4. Emergency batches

Emergency operations require separate break-glass workflows with minimal scope, short lifetimes, immediate alerts, and post-event reviews. Emergencies never justify skipping audits.

## 9. Job queues, schedulers, and orchestrators

Once a trigger is accepted, jobs typically traverse queues or schedulers. These components must be protected as control planes.

### 9.1. Queue access

- Producers publish only permitted job types.
- Workers consume only appropriate queues.
- Operator read, cancel, and retry operations have separate permissions.
- Ordinary services cannot alter queued job messages.
- Protect dead-letter queues and retry queues.
- Use TLS and encryption at rest where supported by brokers.
- Control cross-account/namespace access.

### 9.2. Schedulers

Schedulers can launch jobs via cron, events, or one-time schedules. Protect permissions to create/edit schedules, timezones, recurrences, and targets. Unauthorized schedule edits can trigger continuous jobs or run outside change windows.

### 9.3. Orchestrators

Orchestrators manage dependencies, fan-out, checkpoints, and state. Require RBAC, network isolation, versioned workflow definitions, and auditing. Never expose management APIs or dashboards broader than needed.

### 9.4. Job message integrity

Job payloads must be generated by trusted APIs/orchestrators and unmodifiable by out-of-policy producers. If messages cross brokers or accounts, verify source, schema, and correlation. Never treat producer-asserted metadata as an authenticated actor.

## 10. Fan-out, concurrency, and quotas

Fan-out splits one job into many tasks or requests. This is useful but can amplify load and impact.

### 10.1. Fan-out budgets

Enforce limits on:

- Total targets per job.
- Concurrent tasks.
- Request rates to downstream services.
- Active jobs per principal/tenant.
- Total worker CPU/memory and runtime.
- Total data read/written or exported.
- Retry counts and total retry duration.

### 10.2. Tenant fairness

One tenant must not monopolize worker pools or queue capacity. Use quotas, fair scheduling, per-tenant concurrency limits, and backpressure.

### 10.3. Downstream protection

Batches must respect target system rate limits and capacity. Use token buckets, adaptive concurrency, or appropriate batch sizes. Avoid causing retry storms when downstream services are already overloaded.

### 10.4. Cost control

A job reading millions of records or calling external APIs can incur major costs. Estimate costs before running heavy jobs; cap durations, record counts, and output sizes. Alert when budgets are exceeded.

## 11. Idempotency, deduplication, and exactly-once assumptions

Batch jobs often span multiple workers and may retry after crashes or timeouts. Never assume every task executes exactly once.

### 11.1. Idempotency keys

Use stable keys scoped by job, target, and operation. The server stores state so retries do not duplicate side effects. Keys must be scoped by principal/tenant with appropriate retention.

### 11.2. Deduplication

Queues may deliver messages multiple times. Workers must check whether a task is already completed before performing side effects. Deduplication stores require atomic operations and must never leak across tenants.

### 11.3. Exactly-once

"Exactly-once" usually depends on transaction boundaries and broker/consumer semantics. Processing a message once inside a broker does not guarantee external API, email, or database side effects happen only once. Design around idempotency and reconciliation rather than assuming delivery guarantees cover all systems.

### 11.4. Side-effect boundaries

Separate preparation, intent recording, and side-effect commits where possible. For payments, notifications, or provisioning, use idempotency keys at target systems if supported.

## 12. Partial failures, checkpoints, and resumes

Batches typically process many targets. Partial success and partial failure are normal states that must be modeled.

### 12.1. Per-item status

Store per-target outcomes: `pending`, `running`, `succeeded`, `failed`, `skipped`, or `cancelled`. Do not track only one overall status for the entire job.

### 12.2. Checkpoints

Checkpoints must durably record positions or completed task sets. On worker restarts, resume only unfinished items per defined semantics. Protect checkpoints from unauthorized tampering.

### 12.3. Resume

Before resuming:

- Verify job and target scope.
- Identify items that already incurred side effects.
- Verify current permissions and whether approvals remain valid.
- Verify dependencies have recovered.
- Select retryable items.
- Bound concurrency and batch sizes.
- Record actor, reason, and resume timestamp.

### 12.4. Compensation

Not every operation can be rolled back. Multi-step workflows may require compensating actions such as cancelling reservations or flagging transactions for review. Compensation requires explicit policies rather than assuming all side effects are reversible.

## 13. Retries, cancellation, and timeouts

### 13.1. Retry policies

Distinguish transient failures from permanent failures. Use exponential backoff, jitter, retry budgets, and total duration caps. Never infinitely retry validation errors or authorization denials.

### 13.2. Cancellation

Cancelling can stop unstarted tasks but cannot undo completed tasks. APIs must accurately report cancellation state and support graceful stopping. Workers must check for cancellation between batches or at safe checkpoints.

### 13.3. Timeouts

Enforce timeouts for the overall job, individual tasks, and downstream calls. Client-side timeouts do not mean jobs stopped; APIs must provide status and job ID query mechanisms.

### 13.4. Retries after uncertain outcomes

If a worker loses connectivity after the target system committed but before recording a checkpoint, the outcome is uncertain. Use idempotency and reconciliation before re-executing.

## 14. Scheduling, recurrence, and time boundaries

Scheduled batches can run off-hours, loop unintentionally, or have schedules tampered with.

### 14.1. Schedule validation

- Validate cron expressions and timezones.
- Bound recurrences and expiration dates.
- Check job types and target scopes.
- Limit active schedule counts.
- Record owners and purposes.
- Review production schedule modifications.

### 14.2. Timezones and daylight saving

Specify timezones explicitly; never rely on worker default timezones. In multi-region systems, record timestamps in a consistent standard and display local times clearly.

### 14.3. Duplicate schedules

A job may be fired simultaneously by schedulers, events, and operators. Use deduplication keys scoped to schedule windows and job scopes. Never assume cron schedulers fire strictly once.

### 14.4. Change windows

For maintenance or production batches, enforce change freezes, business windows, and dependencies. Schedules must be disabled or updated when resource owners or policies change.

## 15. Payloads, file imports, and data privacy

Batch triggers may accept large payloads or references to files containing huge record sets.

### 15.1. Data minimization

Send only required fields. Avoid embedding passwords, tokens, private keys, or full personal data in job payloads. Prefer references to controlled objects fetched by workers using dedicated identities.

### 15.2. File imports

If triggers accept CSV, JSON, spreadsheets, or archives:

- Validate formats and schemas.
- Bound file sizes, row counts, and column counts.
- Validate encodings, delimiters, formulas, and nested structures.
- Never trust client-sent filenames, extensions, or MIME types.
- Scan and parse files in appropriate sandboxes.
- Store files in quarantine/private storage.
- Verify tenant and ownership of every record.
- Never execute macros, formulas, or embedded content.

### 15.3. Job payload encryption

Use TLS for APIs/brokers and encryption at rest for job stores where appropriate. Restrict who can peek at or export payloads. Encryption does not replace authorization once workers receive plaintext.

### 15.4. Retention

Job payloads, results, and error details may contain sensitive data. Enforce retention, redaction, and deletion policies. Never store payloads indefinitely merely for debugging convenience.

## 16. Worker isolation and execution security

Workers executing jobs may hold read/write permissions across many resources. Harden runtimes and bound blast radius.

### 16.1. Per-job-type identities

Separate worker identities by task type and environment. An email-sending worker needs no database delete permissions; an export worker needs no permission to modify network policies.

### 16.2. Runtime isolation

- Run non-root wherever possible.
- Restrict filesystems and writable paths.
- Drop unnecessary capabilities.
- Use approved containers/images.
- Cap CPU, memory, processes, and runtimes.
- Never mount host paths, Docker sockets, or unnecessary secrets.
- Separate production workers from untrusted jobs.

### 16.3. Network egress

Workers should connect only to required downstream services. Restrict access to metadata endpoints, control planes, and unrelated internal networks. Use egress allowlists or private endpoints per architecture.

### 16.4. Dynamic code and plugins

Never let job payloads choose arbitrary code, scripts, plugins, or images. Use job-type registries and signed/approved artifacts. If supporting user-defined tasks, apply dedicated sandboxes and threat models.

## 17. Observability, auditing, and job results

### 17.1. Audit events

Record:

- Actor and principal.
- Trigger source: API, scheduler, event, or manual.
- Job ID, job type, and version.
- Target scope, tenant, and environment.
- Approval/change reference.
- Payload hash or reference, without necessarily storing raw payloads.
- Creation, start, finish, cancel, and resume timestamps.
- Worker identity and artifact version.
- Counts of succeeded/failed/skipped items.
- Retries, checkpoints, and final outcomes.

### 17.2. Do not log secrets or full data

Redact tokens, passwords, PII, and unnecessary payloads. Job errors may contain connection strings, request bodies, or records. Never return raw stack traces or raw exceptions to callers.

### 17.3. Monitoring

Monitor:

- Triggered job counts by actor/type/tenant.
- Queue depth and oldest job age.
- Job durations, failure ratios, and partial failures.
- Fan-out, concurrency, and downstream rates.
- Retry counts and dead-letter counts.
- Cancel/resume/redrive frequencies.
- Resource consumption and costs.
- Schedule changes and triggers outside change windows.

### 17.4. Alerts

Alert when batches exceed scopes, new job types fire, target counts surge, many jobs hit one tenant, destructive actions lack approvals, or worker identities touch out-of-baseline resources.

## 18. Incident response for batch triggers

When batch abuse or erroneous execution is detected:

1. Identify job ID, trigger actor, scheduler, and worker identity.
2. Pause schedules or block new job creation if needed.
3. Cancel unstarted tasks at safe checkpoints.
4. Preserve audits, job metadata, payload references, and redacted worker logs.
5. Identify affected targets, tenants, records, and completed side effects.
6. Revoke potentially compromised tokens or credentials.
7. Inspect downstream services, databases, queues, and external providers.
8. Reconcile duplicates, partial updates, and exported data.
9. Execute compensation or recovery per runbooks.
10. Verify jobs cannot continue via retries/schedulers.
11. Fix authorization, target selection, quotas, or workflows.
12. Re-run tests in controlled environments and update alerts.

Never delete job records or purge queues before preserving sufficient evidence.

## 19. Scoped batch trigger testing

Testing must define APIs, job types, tenants, environments, target datasets, workers, and load limits. Use test data; never generate large batches, send real notifications, or execute destructive production actions outside approved plans.

| Category | Scenarios to verify | Expected outcome |
|---|---|---|
| Authentication | Caller missing/invalid token or wrong audience | Denied |
| Job authorization | Role unauthorized to trigger job type | Denied |
| Resource scope | Targets outside project/tenant/environment | Denied |
| Target selection | Duplicate, nonexistent, or transferred-owner IDs | Canonicalized/filtered per policy |
| Batch size | Target count exceeds threshold | Bounded or requires approval |
| Approval | Destructive/cross-tenant job lacking approval | Not enqueued |
| Approval binding | Targets/parameters altered after approval | Approval invalidated |
| Job integrity | Modifying job spec after enqueue | Detected or prevented |
| Queue ACL | Unauthorized principal consuming/peeking | Denied |
| Worker identity | Worker calling out-of-scope services | Blocked |
| Idempotency | Resubmitting identical trigger | No duplicate side effects |
| Concurrency | Multiple concurrent batches | Quotas/fairness enforced |
| Retries | Transient vs. permanent errors | Retried per policy |
| Partial failures | Subset of targets fail | Accurate per-item statuses |
| Resume | Resuming job after crash | Completed side effects not repeated |
| Cancel | Cancelling running job | Stops safely with clear status |
| Schedules | Cron/timezone/duplicate triggers | Accurate timing, no duplicate fires |
| File imports | Invalid schema/size/tenant file | Quarantined or rejected |
| Logging | Payloads with PII/secrets | Redacted |
| Auditing | Trigger, approve, run, cancel, resume | Actor and outcomes traceable |
| Abuse | Trigger spikes or large fan-outs | Rate/quota/alerts engage |

### 19.1. Post-change testing

Re-evaluate when:

- Adding job types or batch trigger endpoints.
- Changing target selectors, filters, or tenant models.
- Changing worker identities, images, or permissions.
- Changing queues, schedulers, orchestrators, or retry policies.
- Changing maximum batch sizes, concurrency, or quotas.
- Changing approval, break-glass, or change windows.
- Changing file imports, schemas, or payload formats.
- Changing idempotency, checkpoints, resumes, or compensation logic.
- Changing auditing, retention, monitoring, or alerts.

Link every finding to job type, endpoint, actor, target scope, worker identity, policy, evidence, and re-verification results.

## 20. Example: batch trigger for revoking expired sessions

A platform must revoke user sessions per security policy. An Operations API accepts requests, creates a job, and workers execute revocations against the session store.

### 20.1. Risky design

- API lets callers pass `all=true` or arbitrary user ID lists.
- Checks only the generic `operator` role.
- Job runner uses session store admin credentials.
- No preview of affected session counts.
- Retrying triggers spawns duplicate jobs.
- Workers retry after timeouts without checking revocation state.
- No per-item status tracking.
- Logs record full tokens/session identifiers.

These flaws can revoke other tenants' sessions, cause heavy load, or leak credentials.

### 20.2. Safer design

- Callers authenticate strongly and hold permissions for specific tenants/services.
- Server resolves targets per policy, never trusting request-supplied tenant IDs.
- Jobs capture scope snapshots, target counts, and expirations.
- Batches exceeding thresholds or spanning multiple tenants require approval.
- Job specs are immutable once approved.
- Worker identities hold permissions strictly to revoke sessions within required scope.
- Idempotency keys bind to session and job.
- Workers record per-item statuses and checkpoints.
- Concurrency, rates, and retry budgets are capped.
- Audits record actor, target count, worker identity, and outcome; session tokens are redacted.

### 20.3. Reference flow

~~~text
Operator request
       |
       v
Authenticate + authorize tenant
       |
       v
Resolve session targets
       |
       v
Preview count + impact
       |
       v
Approval if threshold exceeded
       |
       v
Create immutable job + idempotency key
       |
       v
Scoped worker / bounded batches
       |
       v
Revoke + record per-item result
       |
       v
Audit + reconcile + report
~~~

### 20.4. Layered controls

| Layer | Controls |
|---|---|
| Identity | Operator MFA and dedicated scheduler identities |
| API | Schema validation and job-type allowlists |
| Authorization | Tenant/resource scoping and action permissions |
| Approval | Thresholds, target snapshots, and expirations |
| Queue | ACLs, encryption, and message integrity |
| Worker | Minimal identities and runtime isolation |
| Execution | Idempotency, checkpoints, quotas, and cancellation |
| Operations | Auditing, alerts, reconciliation, and incident response |

## 21. Common mistakes

- **Authorizing only endpoint access:** skipping per-target authorization checks.
- **Trusting client-sent ID lists or tenants:** enables cross-tenant operations.
- **Permitting wildcard/`all`:** one request can impact the entire system.
- **Skipping scope previews:** operators cannot see actual target counts and impacts.
- **Binding approvals solely to job IDs:** payloads or targets can swap post-approval.
- **Running workers under operator identities:** prolongs and widens caller privileges.
- **Not separating scheduler identities:** automated schedules create overly privileged jobs.
- **Non-idempotent retries:** duplicate side effects occur.
- **Not storing per-item statuses:** hinders resuming and reconciling partial failures.
- **Treating cancellation as rollback:** completed tasks may be irreversible.
- **Not bounding fan-out:** downstream services get overloaded.
- **Lacking tenant fairness:** one tenant starves worker pools.
- **Trusting broker exactly-once delivery:** external side effects can still repeat.
- **Letting jobs pick arbitrary scripts/images:** creates uncontrolled code execution paths.
- **Logging full payloads:** leaks PII, tokens, and business data.
- **Not protecting schedules:** triggers can be altered to fire unexpectedly.
- **Not rechecking permissions at execution:** jobs may proceed after privilege revocation.

## 22. Batch trigger review checklist

- [ ] All batch trigger APIs, schedulers, event rules, and manual triggers are inventoried.
- [ ] Every job type has an owner, purpose, version, and data classification.
- [ ] Human, service, and scheduler identities are separated.
- [ ] Authentication checks issuer, audience, expiry, and scope.
- [ ] Authorization checks action, resource, tenant, and environment.
- [ ] Targets are resolved/canonicalized server-side; wildcards or unverified client IDs are rejected.
- [ ] Maximum batch size, fan-out, concurrency, runtime, and cost limits exist.
- [ ] Previews/dry runs display target counts and impact.
- [ ] Approvals bind to job type, target snapshot, parameters, and expiry.
- [ ] Job specs are immutable after approval/enqueueing.
- [ ] Queues, schedulers, and orchestrators enforce ACLs/RBAC and auditing.
- [ ] Worker identities follow least privilege by job type and target scope.
- [ ] Worker runtimes, images, filesystems, and egress are hardened.
- [ ] Job payloads are validated, size-bounded, and free of unnecessary secrets.
- [ ] File imports enforce quarantine, schema validation, and tenant checks.
- [ ] Idempotency/deduplication protects side effects from duplicates.
- [ ] Checkpoints and per-item statuses support resume/partial failures.
- [ ] Retries, timeouts, cancellations, and compensation have clear semantics.
- [ ] Schedules have owners, timezones, expirations, and duplicate protection.
- [ ] Job outputs, logs, and exports enforce redaction, access controls, and retention.
- [ ] Alerts exist for trigger spikes, fan-outs, backlogs, retries, and privileged actions.
- [ ] Audits record actor, job, target, approval, worker, and outcome.
- [ ] Runbooks exist to halt jobs, revoke credentials, reconcile, and recover.
- [ ] Testing runs within approved scope and after changes.

## Conclusion

Batch triggers unlock the ability to operate on many resources from a single request, meaning errors in authorization, target selection, or execution control can amplify into widespread incidents. Protection starts with inventorying job types, separate identities for humans and automation, per-target permission checks, scope previews, and approvals bound to immutable job specs. Queues, schedulers, and workers require ACLs, least privilege, quotas, idempotency, checkpoints, and auditing. When partial failures, retries, cancellations, and resumes are cleanly designed, organizations can run batches safely while maintaining control over impact, data, and recoverability.
