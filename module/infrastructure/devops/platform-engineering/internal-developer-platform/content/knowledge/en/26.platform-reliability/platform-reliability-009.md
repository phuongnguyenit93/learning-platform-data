# Preparing Operational Procedures When the Portal Is Unreachable

## A Portal Disruption Does Not Mean the Entire Platform Stopped Working

The Developer Portal is typically the familiar entry point where developers create services, request resources, view deployment status, look up documentation, and manage permissions. When the Portal becomes unreachable, users cannot perform self-service operations even while production applications keep serving customers normally. Conversely, an incident in the control plane, identity provider, or runtime can impact both the Portal and the operational capabilities behind it.

Therefore, operational procedures for when the Portal is unreachable must pinpoint exactly which component failed, which capabilities remain operational, and which alternative actions are permitted. The goal is to keep running services healthy, support critical incident response, protect access controls, and restore self-service under control.

In the DEVOPS_INTERNAL_DEVELOPER_PLATFORM module, the Developer Portal is the interface to a broader system comprising APIs, a service catalog, identity, a policy engine, a workflow engine, provisioners, runtimes, observability, and audits. The Portal can go down while everything behind it keeps running; equally, the Portal may load while failing every request due to broken backend APIs or dependencies.

A solid procedure must help the Platform team and development teams answer:

- Is the Portal unreachable due to frontend, API, authentication, or control plane?
- Do current production workloads continue running and serving traffic?
- Can users view information in read-only mode or via an alternative channel?
- Through which path are emergency production operations executed and who is authorized?
- Where are pending requests stored, and is there a risk of duplicate execution or lost state?
- Once the Portal returns, how are requests, resources, and audits reconciled?
- Which RTO/RPO targets apply to the Portal, catalog, workflow state, and platform components?

Never assume every task can simply switch to a CLI or direct API calls. Alternative channels must enforce equivalent authentication, authorization, policies, audits, and scope boundaries as normal workflows.

## Distinguishing Portal, Control Plane, and Runtime

### Component Layers

A typical IDP can be viewed in layers:

| Layer | Components | Role |
|---|---|---|
| Experience | Developer Portal, CLI, documentation | User interface and self-service entry point |
| API/control plane | API gateway, service APIs, policy engine | Accepts requests, authenticates, authorizes, and coordinates |
| Metadata | Service catalog, tenant registry, template registry | Stores ownership, dependencies, configurations, and definitions |
| Workflow | Queues, workflow engine, operation store, workers | Coordinates async tasks and tracks progress |
| Provisioning | Controllers, provisioners, cloud/Kubernetes adapters | Creates and updates resources |
| Runtime/data plane | Clusters, databases, networks, application workloads | Runs services and processes traffic |
| Shared dependencies | Identity provider, DNS, secrets, artifact registries, observability | Provides shared capabilities |

The Portal usually sits outside the request path of production applications. If the Portal breaks while runtimes and app dependencies stay healthy, end-user traffic proceeds normally. However, development teams may lose visibility into dashboards, release deployments, or infrastructure changes.

### Distinguishing Incident Types

| Incident type | Symptoms | Capabilities still working |
|---|---|---|
| Portal frontend | Blank page, asset load errors, JavaScript or CDN errors | APIs, CLI, and workloads may still operate |
| Portal/API gateway | Self-service endpoints unreachable | Current runtimes usually keep running; direct APIs may also fail |
| Identity provider | Unable to log in or refresh tokens | Current workloads can run; operations needing fresh auth block |
| Catalog/metadata store | Unable to look up owners, services, or dependencies | Runtimes can run; provisioning and metadata-dependent auth fail |
| Policy engine | Unable to evaluate permissions or policies | Sensitive actions must halt per fail-closed |
| Workflow/queue/store | Requests undispatched or status lagging | Current workloads can run; new tasks stay pending |
| Provisioner/runtime API | Unable to create or update resources | Current workloads may continue, yet rollouts/scaling suffer |
| Shared runtime/network | Cluster, DNS, network, or cloud region incident | Can directly impact production applications |

Portal incidents and runtime incidents carry different blast radii. Procedures must avoid causing a larger incident through poorly scoped manual workarounds before the root cause is known.

### Portal Health Does Not Represent Overall Platform Health

An HTTP 200 from the homepage only proves part of the experience layer responded. It does not prove APIs can provision resources, the policy engine can evaluate permissions, or workflows can finish.

Monitor health separately for:

- Portal availability and page loads.
- API availability, latency, and error rates.
- Identity authentication/token issuance.
- Catalog reads/writes and metadata freshness.
- Policy decision availability.
- Workflow queue lag and worker health.
- Provisioning success and reconciliation backlogs.
- Runtime health and application SLOs.

Health dashboards and alerts for critical components must have an access path independent of the main Portal. If the Portal is the only place displaying its own health, operators go blind precisely when they need visibility most.

## Assessing Impact and Prioritizing Response

### Evaluating Affected Capabilities

Upon receiving a report that the Portal is unreachable, verify:

1. Is one user, one team, one region, or everyone affected?
2. Does the error affect only browsers or also CLI/APIs?
3. Does authentication work?
4. Are both reads and writes failing?
5. Are already-running workflows still progressing?
6. Are production workloads and application SLOs impacted?
7. Are there signs of data loss, broken permissions, or duplicate operations?

Business scope and impact matter more than raw HTTP error counts. A Portal outage affecting all developers may leave runtimes untouched; a provisioning API bug affecting one tenant may block a critical service from recovering post-incident.

### Reference Severity Levels

| Level | Reference criteria | Response approach |
|---|---|---|
| SEV-1 | Platform incident directly impacting multiple production services or threatening major data/control loss | Activate incident command; prioritize restoring services and protecting data |
| SEV-2 | Widespread self-service outage blocking multiple teams from deploying or operating; limited workarounds | Coordinate Platform and relevant owners; send regular updates |
| SEV-3 | Single feature or user cohort impacted with a safe workaround | Route to owner; monitor backlog and communicate scope |
| SEV-4 | Minor bug, negligible degradation, or confined to dev environments | Track and resolve via standard processes |

This is an illustrative framework. Organizations must define severity criteria, classification authority, response SLAs, and escalation paths per incident policy.

### Prioritizing by End-User Impact

During a Portal outage, prioritize:

- Keeping customer-facing production workloads healthy and restoring any degraded ones.
- Supporting active incident response and approved recovery actions.
- Protecting identities, secrets, policies, and audits.
- Restoring the ability to ship critical production hotfixes.
- Handling pending self-service requests.
- Restoring non-urgent tasks such as creating new workspaces or routine metadata edits.

Do not let sheer volume of queued provisioning requests outrank customer-impacting services.

## Designing Safe Degraded Modes

### Classifying Capabilities by Operating Mode

A platform can define modes:

| Mode | Capabilities |
|---|---|
| Normal | Portal and self-service APIs operate normally |
| Degraded read-only | Allows viewing existing data; blocks or defers mutations |
| Limited operations | Permits only predefined operations via alternative channels |
| Emergency operations | Permits approved emergency actions with narrow scope and enhanced audits |
| Recovery | Restores dependencies, reconciles state, and drains backlogs |

Select operating mode based on the broken component. If only the frontend is broken, CLI or APIs can continue. If the policy engine or identity provider fails, privileged operations must block unless an emergency procedure was specifically built for it.

### Capabilities That Can Continue

During certain incidents, the Platform can still:

- Serve traffic for existing workloads.
- Run independent health checks and monitoring.
- Continue workflows whose workers and dependencies stay healthy.
- Serve views from read replicas or timestamped snapshots.
- Accept requests into durable queues if policy allows.
- Use authenticated, audited alternative CLI/APIs.
- Execute approved recovery runbooks.

Not every capability will always remain available. Runbooks must state activation conditions, required dependencies, and limits for each alternative path.

### Operations to Pause When Dependencies Are Missing

If permissions, tenant scope, owners, or resource states cannot be verified, halt:

- Granting new production permissions.
- Reading or rotating sensitive secrets.
- Deleting resources or data.
- Changing IAM/RBAC or network policies.
- Creating high-cost resources or resources affecting other tenants.
- Running workflows with unverifiable side effects.

Follow fail-closed for sensitive actions. When uncertain whether a prior operation succeeded, query and reconcile before retrying.

### Read-Only Mode Must Show Data Freshness

A catalog snapshot or dashboard cache helps developers look up information when the main Portal/API is down. However, data may be stale. Alternative UIs or exports must display:

- When the snapshot was generated.
- Data source.
- Tenant/service scope.
- Last synchronization status.
- Which operations are disallowed based on the snapshot.

Never use stale snapshots as sole authority to grant permissions, delete resources, or transfer ownership.

## Preparing Alternative Access Channels

### Fallback CLI or API

A CLI/API provides another route when the Portal frontend breaks—only if it does not depend entirely on the same broken component.

Before relying on a CLI as a fallback, verify:

- Does the CLI call the exact failing API gateway?
- Do the APIs depend on the failing identity provider or policy engine?
- Under what scopes and lifetimes are credentials issued?
- Do requests record operation IDs and audit events?
- Can operation status be queried without the Portal?
- Are CLI versions and API contracts compatible?
- Is there a way to revoke credentials and sessions post-incident?

If the CLI hits the exact broken API, it does not bypass a control-plane outage. If the CLI talks directly to cloud providers or Kubernetes, enforce equally strict permissions and procedures.

### Runbooks for Direct Operations

In some situations, operators must access target systems directly to restore service. Runbooks must define:

- Preconditions permitting direct access.
- Who holds authority to activate it.
- Which identity or role is used.
- In-scope resources and environments.
- Supported commands/APIs or operations.
- Pre- and post-checks for state verification.
- Required audit logs to collect.
- How to update operation records and the catalog afterward.
- How to revoke temporary access.

Runbooks must never embed static passwords, tokens, or private keys. Reference secret managers or short-lived credential issuers.

### Break-Glass Access

Break-glass is reserved for emergencies where standard access fails and severe impact looms. It is never a routine shortcut for self-service tasks.

Guardrails typically include:

- Dedicated, protected emergency identities with strong authentication.
- Least-privilege permissions scoped to the incident.
- Short TTLs and automatic revocation.
- Mandatory reason, incident ID, and resource scope.
- Immediate alerts when activated.
- Audits from both identity providers and target systems.
- Independent post-incident reviews.
- Credential rotation if exposure or anomalous usage occurred.

If the primary identity provider is down, emergency mechanisms must be designed and tested beforehand. Never rely on shared admin accounts or credentials pasted in documentation.

### Do Not Bypass Policy Just Because the Portal Is Down

The Portal is just an interface; policy enforcement lives in backends and target systems. An unreachable Portal does not entitle developers to call cloud APIs with broader permissions.

Every alternative path must:

- Authenticate the actor.
- Verify tenant and resource scope.
- Enforce allowed actions.
- Bound durations and permissions.
- Record request/operation IDs.
- Persist audit events and execution outcomes.

If these conditions cannot be met, defer the action unless a proper break-glass workflow applies.

## Portal-Independent Runbooks

### Essential Runbook Contents

A useful runbook includes:

- Service/component name and owner.
- Impact scope and dependencies.
- Symptoms, dashboards, and related alerts.
- How to isolate whether faults lie in frontend, API, identity, policy, workflow, or runtime.
- Incident trigger and escalation criteria.
- Safe actions for each failure mode.
- Alternative channels and required permissions.
- How to handle running or pending requests.
- Recovery and verification steps.
- Rollback or fallback steps if actions fail.
- Links to audits, status communications, and incident records.

Runbooks need versions, owners, last-reviewed dates, and dependency references. Unreviewed runbooks quickly rot with outdated endpoints, commands, or permissions.

### Keep Copies Accessible When the Portal Fails

Runbooks and incident contacts must not live solely inside the Portal. Maintain:

- Static docs in an independent documentation system.
- Controlled read-only mirrors in a separate internal repository.
- Offline copies or exports for on-call teams.
- Independently managed escalation phone numbers/contact channels.
- An independent status page or incident communication channel.

Copies must stay synchronized and timestamped. Never embed secrets or sensitive data inside offline copies for convenience.

### Dependency and Contact Directory

The Platform team must know who owns:

- Portal frontend and CDN.
- API gateway and service APIs.
- Identity provider and federation.
- Catalog database and search index.
- Policy engine and entitlement store.
- Workflow engine, queues, and operation database.
- Cloud accounts, Kubernetes clusters, and networking.
- DNS, certificates, and secret managers.
- Artifact registries and source-control integrations.
- Observability backends and audit storage.

Contacts need both primary and backup owners. If the primary owner is simultaneously knocked out by the incident, an alternate escalation path is essential.

## Incident Response Procedure When the Portal Is Unreachable

### Detection and Opening an Incident

Incidents surface via synthetic checks, availability alerts, developer reports, or error spikes. Responders should record:

- Start time and detection source.
- Failing URLs/APIs or features.
- Affected users, tenants, regions, and environments.
- Request IDs or correlation IDs if available.
- Symptoms and error messages.
- Recent changes: deployments, configs, certificates, or identity policies.
- Impact on production workloads and running workflows.

Never ask users to paste tokens, passwords, or sensitive payloads into incident tickets.

### Ordered Triage

A reference triage sequence:

1. Check synthetic availability across independent networks and locations.
2. Verify frontend, DNS, CDN, and certificates.
3. Check API health, gateway errors, and dependency latency.
4. Verify identity provider and token issuance.
5. Check catalog, policy engine, and operation store.
6. Check queue lag, worker heartbeats, and workflow states.
7. Verify runtime health and application SLOs.
8. Assess read-only or fallback path viability.

Triage using independent dashboards and telemetry. Avoid mass-restarting every component before isolating the failure domain; blind restarts prolong downtime and destroy forensic evidence.

### Incident Roles

For widespread outages, assign:

- Incident Commander: coordinates priorities, decisions, and escalation.
- Technical Lead: drives technical diagnosis and restoration.
- Communications Lead: updates developers and stakeholders.
- Service/Dependency Owners: handle components in their scope.
- Scribe: logs timelines, decisions, and evidence.

In smaller incidents, one person may wear multiple hats. Still, keep coordination, technical execution, and communications distinct so multiple responders do not apply conflicting changes.

### Communicating with Developers

Notices should clearly state:

- Whether the whole Portal is down or specific features are degraded.
- Whether production workloads are affected, once verified.
- Which operations are currently paused.
- Approved alternative channels.
- Which actions users must not retry.
- Next scheduled update time.
- Emergency reporting channel.

If root cause is unknown, state clearly that investigation is underway. Never speculate that data is safe or requests failed without proof.

### Designating an Independent Status Channel

Status pages or incident channels should operate independently of the Portal and primary dependencies wherever possible. They tell developers the outage is acknowledged, its scope, and when updated guidance arrives.

Never tell developers to keep retrying a request just to test if the Portal is back. Instruct them to check operation IDs or await Platform updates.

## Handling In-Flight and New Requests

### Classifying Requests by State

During Portal or API outages, requests fall into multiple states:

- Not yet sent to backend.
- Sent without acknowledgement.
- Durably persisted yet unclaimed by workers.
- Currently processing.
- Side effects occurred yet operation store un-updated.
- Completed yet Portal never received results.
- Failed with evidence.

Never treat every unanswered request as failed. Client timeouts frequently occur after the backend accepted and executed side effects.

### Never Blindly Retry Side-Effecting Operations

Before resending requests to create resources, grant permissions, deploy, or delete data, look up operation IDs or idempotency keys. If no operation ID exists, reconcile business keys and actual resource state in target systems.

Operations requiring idempotency include:

- Creating workspaces or namespaces.
- Creating databases, buckets, or queues.
- Granting entitlements or role bindings.
- Creating deployments or rollbacks.
- Issuing certificates or secret references.
- Deleting resources or revoking permissions.

Retries must preserve the same operation identity when representing the same logical request. If a user truly wants a separate action, create a new request with its own justification and scope.

### Queue or Reject New Requests?

Requests can be queued when:

- The request is authenticated and durably persisted.
- Policies can be safely evaluated at intake or will re-evaluate prior to execution.
- The user receives an operation ID.
- Queues enforce bounds, TTLs, and backpressure.
- Users understand the request is pending rather than executed.

Requests should be rejected or paused when:

- The actor cannot be authenticated.
- Tenant/resource scope cannot be determined.
- The policy engine is unavailable for sensitive actions.
- Durable persistence is unavailable.
- Queues exceed bounds or risk running stale operations.

If requests queued during a Portal outage, revalidate policies, ownership, quotas, and resource states right before execution. Permissions or conditions at intake time may have changed since.

### Pausing Workflows and Handling Leases

Workers may lose connectivity to the operation store mid-flight. Use leases or heartbeats to track which worker owns an operation. Lease expiration never proves side effects did not happen; new workers must query target systems before proceeding.

When pausing workflows:

- Save committed checkpoints.
- Record active step and dependency statuses.
- Never clear leases before resolving uncertain states.
- Allow resuming by operation ID.
- Log retry attempts and actors.

Never auto-cancel all workflows merely because the Portal frontend went down. Workers and backends may still be running fine.

## Restoring the Portal and Reconciling State

### Restoring by Failure Domain

Once root cause is identified, restore components in dependency order. For example:

- Fix DNS, certificates, or CDN if edge failed.
- Restore identity integration if login broke.
- Restore API gateway and health checks before reopening write traffic.
- Verify catalog and policy engine before enabling provisioning.
- Restore workflow workers by cohort while watching queue lag.
- Reopen the Portal once APIs and dependencies meet readiness criteria.

Do not open full write functionality the instant the homepage loads. Verify each capability and throttle traffic while systems stabilize.

### Reconciling Operations and Resources

Post-incident, compare:

- Requests received in API/inbox.
- Operation records and workflow states.
- Events in queues and dead-letter queues.
- Actual resources in cloud/Kubernetes.
- Entitlements, role bindings, and secret references.
- Catalog metadata and ownership.
- Deployment states and artifact references.
- Audit events from target systems.

Aim to uncover:

- Requests finished yet un-updated in the Portal.
- Requests accepted yet never run.
- Side effects executed while operations sit in RUNNING/UNKNOWN.
- Duplicate operations or duplicate resources.
- Granted permissions unrecorded by workflows.
- Deleted resources still listed in the catalog.

Prioritize sensitive operations and production resources during reconciliation. Never auto-delete duplicate resources or reassign owners before confirming provenance and impact.

### Safely Draining Backlogs

When reopening queues:

1. Classify events/requests by age, tenant, action, and state.
2. Drop or quarantine expired requests per policy.
3. Revalidate authorization and approvals.
4. Check idempotency keys and current resource state.
5. Rate-limit processing to protect downstream dependencies.
6. Watch retries, dead-letter queues, and reconciliation mismatches.
7. Notify users which operations succeeded, failed, or need resubmission.

Never replay an entire queue at once if it can burst cloud APIs, databases, or runtimes. Rate-limit and prioritize by impact.

### Verifying Recovery

Before declaring the Portal recovered, verify:

- Synthetic logins and page loads.
- Read/write APIs for each critical capability.
- Policy allow/deny checks with test identities and scopes.
- End-to-end test operations in a safe environment.
- Workers claiming and finishing operations.
- Catalog updates accurately.
- Audit events written and queryable.
- Queue lag, error rates, and latency back within thresholds.
- Zero severe reconciliation mismatches remaining.

Continue observing across a stability window after reopening. A single passing check does not prove every tenant or region recovered.

## Designing High Availability and Disaster Recovery

### Setting RTO and RPO per Component

RTO (Recovery Time Objective) is the target duration to restore usability. RPO (Recovery Point Objective) is the maximum acceptable data loss measured in time. Do not assign one number across all components, as criticality and recoverability differ.

Example classification framework:

| Component | RTO considerations | RPO considerations |
|---|---|---|
| Portal frontend | Fast recovery so developers regain self-service | Usually redeployable from managed artifacts/configs |
| Service catalog | Must restore ownership, dependencies, and metadata | Low, as lost metadata edits affect permissions and ops |
| Identity/entitlements | Must restore accurate auth and permissions | Very low; never resurrect revoked permissions |
| Policy bundles | Must restore approved policy versions | Must preserve versions and change history |
| Workflow/operation store | Must restore progress to avoid lost or duplicate effects | Low; must preserve operation IDs and checkpoints |
| Audit store | Must retain evidence per retention | Very low; lost audits impair investigations |
| Template/artifact registry | Restore ability to create/deploy approved versions | Must preserve artifact digests and template versions |

Organizations must choose exact targets based on SLOs, criticality, cost, and data obligations. The table above shows only relative priorities.

### Backups and Restores

Backups must cover critical data and configurations:

- Catalog databases and tenant registries.
- Workflow/operation databases and checkpoints.
- Policy bundles and versions.
- Template registries, configurations, and metadata.
- Audit events and retention metadata.
- Encryption key metadata and secret manager recovery procedures.
- Portal/API configurations and deployment artifacts.

Not all secrets should be exported into ordinary backup files. Use secret manager backup mechanisms, protect encryption keys, and tightly control restore permissions.

Backups are trustworthy only once restores are tested. Check consistency across catalog, operation stores, and audits, and verify permissions, owners, and policies post-restore.

### High Availability and Failure Isolation

Reduce risk by:

- Running multiple Portal/API instances across failure domains.
- Decoupling the frontend from workflow workers and runtimes.
- Using durable queues and backed-up/replicated databases.
- Never making the Portal a runtime dependency of production applications.
- Providing independent health checks and monitoring.
- Using circuit breakers, timeouts, and backpressure on slow dependencies.
- Containing blast radius by tenant or capability.
- Maintaining independent status communication channels.

High availability does not replace disaster recovery. Multiple replicas can still fail together if they share an identity provider, database, region, or bad config. Test real failure domains and full-region loss scenarios.

### Carefully Restoring Permissions and Policies

Post-restore, never assume every old entitlement remains valid. Cross-check grant/revoke events, expirations, and policy versions. If audits show a permission was revoked after the backup timestamp, restoring an old DB can accidentally resurrect that permission.

Certain data must replay from audit/event logs or reconcile against identity providers and authoritative entitlement stores. DR procedures must verify revoked permissions, rotated credentials, and expired sessions.

## Testing Procedures Before Incidents Strike

### Tabletop Exercises

Tabletops walk through hypothetical scenarios to test roles, decisions, and communication channels without touching live systems.

Scenarios to run:

- Portal frontend breaks while APIs stay up.
- Identity provider loses connectivity.
- API gateway returns 5xx across an entire region.
- Catalog reads work while writes fail.
- Workflow queues back up.
- Portal recovers while operation state is out of sync.
- Break-glass activates during a production incident.
- Primary status page channel is also impacted.

Participants practice declaring incidents, setting severity, locating runbooks, notifying developers, picking fallbacks, and verifying recovery criteria.

### Bounded Game Days

Game days inject faults in staging or a controlled failure domain. Never cause unapproved, unplanned production outages.

Examples:

- Shut down a Portal instance to verify failover.
- Sever staging connectivity to the catalog to test degraded mode.
- Throttle queue consumers in a test environment.
- Simulate identity token expiry.
- Restore the operation store from a test backup.
- Replay events bearing idempotency keys to prove zero duplicate resources.

Every experiment needs a blast radius, coordinator, abort conditions, pass criteria, and a rollback plan.

### Measuring Exercise Effectiveness

Metrics can include:

- Time to detect.
- Time to classify failure domain.
- Time to communicate initial notice.
- Time to restore capability.
- Fallback success rate.
- Pending operation reconciliation time.
- Duplicate or orphaned resources post-recovery.
- Break-glass review completion.
- Runbook accuracy and outdated step counts.

Exercises must produce action items with owners and deadlines. A successful drill does more than bring the Portal back up—it exposes and fixes weak spots.

## End-to-End Walkthrough: Portal Unreachable During a Production Hotfix

A new release breaks `orders-api`. On-call needs to roll back, yet the Developer Portal returns 502 and fails to load.

**1. Detection:** Synthetic checks confirm the Portal is failing across multiple networks. Monitoring shows the API gateway is healthy, the identity provider works, and production Kubernetes clusters show no degradation. The incident is classified SEV-2 because self-service is disrupted while runtimes keep serving.

**2. Coordination:** An Incident Commander is appointed. The Communications Lead notifies developers that the Portal is down, production workloads appear unaffected, and developers must not resubmit requests with unknown states.

**3. Fallback selection:** The CLI is verified against live API operations. On-call authenticates with personal identity + MFA and submits a rollback request tied to the incident ID. The policy engine verifies group membership and production scope; an independent approver signs off.

**4. Execution:** The PEP records an operation ID. Workers deploy the approved artifact digest. Kubernetes rollouts and health checks confirm the prior version is serving. Platform and cluster audit logs correlate via request/session references.

**5. Portal recovery:** The Portal team isolates a bad frontend deployment and rolls back the Portal image. After synthetic logins, read APIs, and staging write tests pass, the Portal reopens under control.

**6. Reconciliation:** The Platform team reviews requests that timed out during the outage, checking the operation store against runtime resources. Completed requests are marked accurately; unreceived requests ask users to resubmit; uncertain requests reconcile prior to retrying.

**7. Closure:** The incident closes after a stability window. Break-glass was never needed because the CLI and policy engine stayed healthy. The post-incident review logs root cause, recovery duration, impact, and follow-up items.

Response flow:

~~~mermaid
flowchart TD
    A[Portal unavailable alert] --> B[Open incident and classify scope]
    B --> C{Runtime production affected?}
    C -->|Yes| D[Prioritize service recovery]
    C -->|No| E[Check API, identity, policy and workflow]
    E --> F{Approved fallback available?}
    F -->|No| G[Pause sensitive operations and communicate]
    F -->|Yes| H[Use scoped CLI/API or runbook]
    H --> I[Record operation and audit evidence]
    I --> J[Verify target state]
    D --> J
    G --> K[Restore failed dependency]
    K --> J
    J --> L[Restore Portal capability]
    L --> M[Reconcile pending requests and resources]
    M --> N[Validate and close incident]
~~~

This walkthrough shows a Portal outage does not automatically equal a production outage. Outcomes depend on failure domains, alternative paths, policy enforcement, and post-action state verification.

## Common Mistakes

- **Treating the Portal as the entire IDP**: leaving operators blind to whether runtimes and control planes still work. Separate experience, API, workflow, and runtime layers.
- **Putting the only dashboard inside the Portal**: losing observability during Portal outages. Maintain independent monitoring.
- **Using a CLI hitting the exact broken API without checking dependencies**: creates a non-independent fallback. Verify failure domains.
- **Allowing cloud API calls with shared admin credentials**: destroys accountability and widens blast radius. Use personal identities or narrowly scoped workload identities.
- **Bypassing policies when the Portal is down**: opens a backdoor for sensitive actions. Enforce policies in backends and target systems.
- **Retrying every timed-out request**: spawns duplicate resources or deployments. Check operation IDs, idempotency keys, and actual state.
- **Marking requests complete on HTTP 202**: operations may not have succeeded. Verify resources and health conditions.
- **Queueing all requests regardless of dependencies**: stale requests may run after permissions or quotas changed. Revalidate before execution.
- **Restarting the entire control plane on Portal errors**: widens blast radius and destroys evidence. Isolate the failure domain first.
- **Restoring the Portal without reconciling operations**: UI state diverges from runtime. Reconcile queues, operation stores, and resources.
- **Restoring entitlements from backup without replaying revocations**: resurrects revoked permissions. Reconcile against identity and audits.
- **Storing runbooks only inside the Portal**: operators lose access during outages. Maintain reviewed external copies.
- **Having no independent status channel**: developers stay in the dark and keep retrying. Prepare out-of-band communications.
- **Drills testing only page loads**: misses policies, workflows, audits, and reconciliation. Test fallbacks and recovery end-to-end.

## Operational Readiness Checklist for Portal Unavailability

- [ ] Architecture diagram separating Portal, API/control plane, metadata, workflow, provisioning, and runtime.
- [ ] Independent health checks and alerts for each failure domain.
- [ ] Defined severity criteria, incident roles, and escalation paths.
- [ ] Verified whether production workloads keep running during Portal outages.
- [ ] Independent status page or notification channel.
- [ ] Versioned, owned, recently reviewed runbooks with copies outside the Portal.
- [ ] Up-to-date dependency map and primary/backup owner contacts.
- [ ] CLI/API fallbacks checked for dependencies, authentication, and authorization.
- [ ] Direct operations equipped with explicit preconditions, scope, audits, and verification.
- [ ] Break-glass with TTLs, alerts, least privilege, and post-incident reviews.
- [ ] Read-only snapshots displaying timestamps and usage boundaries.
- [ ] Requests carrying operation IDs, idempotency keys, and durable state.
- [ ] Timeouts distinguished from failures; no blind retries on side effects.
- [ ] Queues with backpressure, TTLs, retries, and dead-letter handling.
- [ ] Workflows with leases/checkpoints and safe resume mechanics.
- [ ] Recovery including reconciliation of operations, resources, entitlements, and audits.
- [ ] Backlogs drained in batches with rate limits and revalidation.
- [ ] RTO/RPO defined for Portal, catalog, identity, policies, workflows, and audits.
- [ ] Backups/restores tested and protected against resurrecting revoked permissions.
- [ ] Game days/tabletops with blast radius, pass criteria, and action items.
- [ ] Post-incident reviews capturing root cause, impact, timeline, and improvements.

Preparing operational procedures for when the Portal is unreachable keeps an IDP serving and controlled during self-service disruptions. When failure domains are isolated, fallbacks enforce policies and audits, requests are idempotent, runbooks remain independent, and recovery includes reconciliation, Platform teams can restore required capabilities while protecting workloads, data, and access controls.
