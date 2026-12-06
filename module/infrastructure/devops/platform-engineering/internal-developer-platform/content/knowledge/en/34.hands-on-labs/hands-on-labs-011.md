# Decommissioning a Service and Verifying Access, Data, and Resources Are Handled Properly

## Hands-on objectives

After the lab, you will be able to:

1. Plan a service decommission with explicit owner, approval, scope, and completion criteria.
2. Inventory the service, workloads, dependencies, identities, secrets, data stores, networks, backups, and costs before shutting down.
3. Distinguish disabling traffic, stopping workloads, revoking access, archiving data, deleting data, and releasing infrastructure resources.
4. Execute decommissioning in a controlled order with checkpoints, evidence, and rollback boundaries.
5. Verify that users, service accounts, workload identities, CI/CD tokens, and provider roles no longer retain access beyond permitted scope.
6. Handle data according to retention, legal hold, backup lifecycle, export, and deletion policies.
7. Detect orphaned resources, dangling dependency references, unrevoked secrets, active DNS/certificates, and lingering costs.
8. Update the service catalog, ownership, lifecycle, quotas, cost allocations, and audit records.
9. Use negative tests to prove access has been revoked and resources stopped serving.
10. Produce a decommission evidence package sufficient for reviewers to confirm proper handling.

## 1. Lab overview

The lab simulates decommissioning a service named **catalog-demo** in an Internal Developer Platform sandbox environment. The service was created from a golden path and has a deployment, database, object storage, queue, workload identity, secret bindings, DNS route, certificate, dashboard, and catalog entry.

The owning team decides to retire the service. The platform team provides workflows, policies, inventory, and resource cleanup automation. The data owner confirms retention/export/deletion. The security owner confirms access revocation. FinOps confirms costs and resources are released.

The lab's goal is completing the decommission and proving four outcomes:

- **Traffic:** no new requests reach the service; consumers/jobs have stopped as planned.
- **Access:** users, workloads, pipelines, and integrations no longer have access to the retired service/resources.
- **Data:** data is exported/retained/deleted per policy; data that must be kept is not accidentally deleted.
- **Resources:** resources are released or transferred to another owner/lifecycle; no unexpected orphans or costs remain.

The lab focuses on process and evidence. Command names, endpoints, and IDs here are examples for a simulated lab harness. They are not a specific vendor's CLI and must not be run against production.

> **Safety rule:** use only a sandbox tenant/project dedicated to the lab, with resources tagged `LAB-ONLY` and an explicit owner. Never run delete commands on production accounts, shared staging, or resources without proven ownership.

## 2. Scenario and scope

### 2.1. Service to decommission

| Attribute | Assumed value |
|---|---|
| Service | catalog-demo |
| Owner team | team-platform-labs |
| Environment | lab |
| Decommission request | DCM-1042 |
| Change window | 14:00–15:00 UTC |
| Data classification | Internal |
| Criticality | Non-production |
| Database | catalog-demo-db |
| Object storage | catalog-demo-assets |
| Queue | catalog-demo-events |
| Workload identity | wi-catalog-demo |
| Secret bindings | catalog-demo-db-credentials, catalog-demo-api-key |
| Route | catalog-demo.lab.example.invalid |
| Certificate | cert-catalog-demo-lab |
| Cost center | CC-PLATFORM-LABS |
| Resource tag | lab-run=DCM-1042 |

These values are simulated data for practice. In real systems, retrieve details from the catalog, inventory, providers, and approval records.

### 2.2. What is in scope

- Compute workloads and deployments of `catalog-demo`.
- Dedicated service endpoints, ingress, DNS, and certificates.
- Databases and object storage owned by the service.
- Dedicated queues/topics and consumer subscriptions.
- Dedicated workload identities, service accounts, role bindings, and secret bindings.
- Dedicated CI/CD deployment credentials and automation schedules.
- Service-specific monitoring alerts/dashboards.
- Backups/snapshots with clear ownership.
- Catalog entry, cost tags, quota reservations, and audit evidence.

### 2.3. What is out of scope

Do not delete shared clusters, shared database servers, shared queue brokers, shared DNS zones, shared certificate authorities, shared telemetry pipelines, or identity providers. Delete only resources dedicated to the service or confirmed for transfer. For shared resources, remove only the service's bindings and keep the shared resource running.

### 2.4. Roles in the lab

| Role | Responsibility |
|---|---|
| Service owner | Initiate request, confirm dependencies, accept decommission |
| Platform operator | Run workflow and inspect platform-owned resources |
| Data owner | Decide export, retention, legal hold, and deletion |
| Security owner | Confirm identity, credential, and access revocation |
| FinOps/resource owner | Confirm costs, quotas, and provider inventory |
| Reviewer | Inspect evidence and confirm completion |

One person can play multiple roles in a sandbox, though high-risk decisions require policy-compliant review. Never self-approve an exception if policy requires an independent approver.

## 3. Prepare the hands-on environment

### 3.1. Prerequisites

- Access to a dedicated lab tenant/project.
- Service catalog and sandbox decommission workflow.
- Resource inventory or sandbox provider inventory.
- Identity/access audit viewer.
- Data export/retention test fixtures.
- Cost/usage view.
- Evidence store with restricted access.
- Lab harness CLI or mock API provided by the instructor.

### 3.2. Check context before acting

Verify:
- Tenant/project is strictly sandbox.
- Environment label is `lab`.
- Decommission request ID is `DCM-1042`.
- Service owner is `team-platform-labs`.
- All in-scope resources carry tag `lab-run=DCM-1042`.
- Change window is active.
- No production endpoints or production credentials are in context.

If any condition fails, stop the lab and ask the instructor to fix fixtures. Do not force continuation by editing tags or bypassing ownership checks.

### 3.3. Initialize the lab session

The commands below illustrate the syntax of the simulated harness:

~~~bash
idpctl lab context show
idpctl lab request show DCM-1042
idpctl lab service show catalog-demo
idpctl lab safety verify --request DCM-1042
~~~

Expected results:
- Context points to the sandbox.
- Request is in `APPROVED_FOR_LAB`.
- Service owner matches `team-platform-labs`.
- Safety verification returns `PASS`.
- No resources exist outside the tag scope.

If the harness is not installed, use the simulated portal/API provided by the instructor and record equivalent request IDs, timestamps, and check results. Do not substitute real cloud provider commands.

### 3.4. Declare lab variables

~~~bash
export LAB_REQUEST_ID="DCM-1042"
export LAB_SERVICE="catalog-demo"
export LAB_ENV="lab"
export LAB_OWNER="team-platform-labs"
export LAB_TAG="lab-run=DCM-1042"
~~~

Variables are solely for shell examples in the sandbox. Confirm values before every action with side effects.

## 4. Understand the decommission lifecycle

A service must not jump straight from `RUNNING` to `DELETED`. The lifecycle needs observable, verifiable states:

| State | Meaning | Transition condition |
|---|---|---|
| ACTIVE | Service is operating | Valid decommission request received |
| DECOMMISSION_REQUESTED | Request logged | Owner and scope verified |
| APPROVED | Approval and change window valid | Dependency/data review complete |
| FROZEN | No new changes accepted | Deployment/config mutations locked |
| DRAINING | Stopping traffic and background work | In-flight work handled |
| DATA_PROTECTED | Export/retention/hold confirmed | Data owner signs off |
| ACCESS_REVOKED | Identities/secrets/roles revoked | Negative access tests PASS |
| RESOURCES_RELEASED | In-scope resources cleaned up | Provider inventory reconciled |
| VERIFIED | All final assertions PASS | Evidence package complete |
| ARCHIVED | Catalog and audits retained per policy | Reviewer approves |
| FAILED_REQUIRES_REVIEW | Step failed or outcome unclear | Owner handles exception |

State names may vary by platform, but irreversible steps must be separated. Transition to `VERIFIED` only once traffic, access, data, resource, and audit assertions are proven.

~~~mermaid
flowchart TD
    A["ACTIVE"] --> B["REQUESTED"]
    B --> C["APPROVED"]
    C --> D["FROZEN"]
    D --> E["DRAINING"]
    E --> F["DATA_PROTECTED"]
    F --> G["ACCESS_REVOKED"]
    G --> H["RESOURCES_RELEASED"]
    H --> I["VERIFIED"]
    I --> J["ARCHIVED"]
    E --> X["FAILED_REQUIRES_REVIEW"]
    F --> X
    G --> X
    H --> X
~~~

## 5. Step 1 — Create request and verify ownership

### 5.1. Inspect catalog entry

Read the service record and verify:
- Owner team.
- Technical contact.
- Business/service purpose.
- Criticality and data classification.
- Repository and deployment pipeline.
- Environments.
- Dependencies.
- Runtime/provider resource references.
- SLOs, dashboards, and runbooks.
- Cost center/budget.
- Lifecycle state.

~~~bash
idpctl catalog service get catalog-demo --environment lab
~~~

### 5.2. Create the decommission request

~~~bash
idpctl decommission request create \
  --service catalog-demo \
  --environment lab \
  --request-id DCM-1042 \
  --reason "Lab exercise: verify safe service retirement"
~~~

If the request already exists, read the existing request instead of creating another. Request ID is the logical operation identity; resending must not spawn multiple cleanup workflows.

### 5.3. Verify requester authorization

Check that the requester may initiate service decommissioning under policy:
- Is a member/authorized delegate of the owning team.
- Holds permission on the service and environment.
- Is not using read-only access to trigger a destructive workflow.
- Has no pending owner transfer.
- Service is not under legal hold or incident freeze.

~~~bash
idpctl decommission request authorize DCM-1042 --explain
~~~

Record: principal, team, policy decision ID, decision timestamp, and allowed scope. If denied, do not bypass; fix ownership/authorization via the official workflow.

### 5.4. Verify approvers and change window

The request needs:
- Reason and retirement date.
- Owner confirmation that no consumers still need the service.
- Data owner confirmation of data disposition.
- Security confirmation of the access revocation plan.
- Approval matching criticality.
- Change window and rollback contact.

In the lab, the instructor or reviewer confirms `APPROVED_FOR_LAB`. Never assume approval just because the participant holds operator privileges.

**Checkpoint 1:** request exists, owner is accurate, scope is clear, and approvals are valid.

## 6. Step 2 — Build inventory and dependency graph

### 6.1. Collect resource inventory

~~~bash
idpctl decommission inventory DCM-1042 --include-dependencies
~~~

Classify each resource:
- Dedicated: used exclusively by this service.
- Shared: used by multiple services.
- Transferred: transferring ownership to another service/team.
- Retained: kept under retention/legal/audit policy.
- Unknown: owner or usage undetermined.

Never delete `UNKNOWN` resources. Escalate to manual review and locate the owner.

### 6.2. Required inventory

| Group | Example | Check |
|---|---|---|
| Compute | Deployment, pod, VM, job | Owner tags, replicas, active workloads |
| Network | Ingress, route, load balancer, IP | Consumers and shared bindings |
| DNS/TLS | Record, certificate, private key reference | Scope, expiry, reuse |
| Data | Database, schema, object bucket, volume | Owner, retention, export, hold |
| Messaging | Queue, topic, subscription, DLQ | Producers/consumers and backlog |
| Identity | Service account, workload identity, roles | Principal, scope, last use |
| Secrets | Secret versions, bindings, tokens | Consumers, rotation, revocation |
| CI/CD | Pipeline, deploy key, webhook, runner config | Repo, environment, automation |
| Observability | Alerts, dashboards, synthetic checks | Shared rules vs service-specific |
| Backup | Snapshots, exports, backup policies | Retention, restore dependencies |
| Cost | Resource meters, reservations, budgets | Billing owner, release status |

### 6.3. Inspect the dependency graph

~~~bash
idpctl decommission graph DCM-1042 --format table
~~~

Example dependencies:
- DNS route → ingress/load balancer → service workload.
- Workload → workload identity → secret binding.
- Workload → database.
- Workload → queue subscription.
- CI/CD pipeline → deployment identity.
- Database → backup policy/snapshots.
- Service catalog → dashboards/runbooks/dependency references.

Identify shared resources and live consumers. A database may belong logically to the service while residing on a shared cluster; drop only the dedicated schema/database when allowed by policy, never the cluster.

### 6.4. Find reverse dependencies

Do not ask only what the service depends on; find other components depending on the service:
- Client/API consumers.
- Scheduled jobs.
- Webhook subscribers.
- Queue producers/consumers.
- DNS aliases.
- Dashboards/synthetic monitors.
- Data exports/reports.
- Downstream integrations.

If any consumer has not migrated or been notified, the service is not yet eligible for decommission.

### 6.5. Handle incomplete inventory

If provider inventory, catalog, and IaC state disagree:
1. Keep the resource in `UNKNOWN`.
2. Collect provider ID, tags, account, region, and last-seen.
3. Locate IaC state/owner records per policy.
4. Check telemetry and dependency references.
5. Ask the resource owner to confirm.
6. Record exceptions and decisions.
7. Proceed only once ownership is proven.

**Checkpoint 2:** inventory has owners, dispositions, and dependencies for every resource; zero `UNKNOWN` items remain within the deletion scope.

## 7. Step 3 — Assess data before shutting down

### 7.1. Classify data disposition

Every dataset falls into one disposition:
- Export: must transfer to another owner/consumer.
- Retain: keep for the policy retention window.
- Legal hold: must not be altered or deleted under normal requests.
- Delete: eligible for deletion with approval.
- Shared: shared data requiring ownership separation.
- Unknown: classification or owner undetermined.

### 7.2. Data inventory

Record:
- Databases/schemas/tables.
- Object storage buckets/prefixes.
- Queue/DLQ payloads.
- Search indexes/caches if holding data needing retention.
- File volumes.
- Logs/metrics/traces containing sensitive data.
- Backups/snapshots/exports.
- Data warehouses/replicas.
- External integration/webhook payloads.

Never assume deleting a database deletes all copies of the data.

### 7.3. Verify retention and legal holds

Before exporting or deleting:
- Confirm data classification.
- Confirm retention schedule.
- Check for legal holds/litigation holds.
- Identify backup retention.
- Identify audit/log retention.
- Identify data owner and approver.
- Check contractual/regulatory obligations.
- Identify required deletion proofs.

If a legal hold is active, preserve the data under hold and mark the disposition accordingly. Never delete simply because the service retired.

### 7.4. Prepare export

Exports require:
- Receiving owner.
- Dataset scope.
- Format and schema/version.
- Encryption and access boundaries.
- Integrity checksum.
- Record count/size.
- Export timestamp.
- Transfer channel.
- Retention of the exported copy.
- Acknowledgement from recipient.

~~~bash
idpctl decommission data plan DCM-1042 --show
idpctl decommission data export DCM-1042 --dry-run
~~~

Dry-run must display datasets, destinations, estimated sizes, and policy decisions. Never export real data to personal machines or unapproved storage.

### 7.5. Check backups and restores

Determine:
- Which backups must be retained.
- Which snapshots are merely temporary.
- Who holds restore permissions.
- Retention end dates.
- Encryption key dependencies.
- Whether backups contain secrets/data requiring special handling.
- Whether backups are deleted by lifecycle after retention.

If backups are retained, catalog/audit records must assign an owner and expiry. Never leave orphaned backups without accountability.

**Checkpoint 3:** data owner confirms dispositions for all datasets and backups; export/retention/hold evidence is recorded.

## 8. Step 4 — Freeze changes and prepare to drain

### 8.1. Put the service in FROZEN state

Once approvals and inventory are ready, freeze changes that alter scope:
- No new deployments.
- No resource profile modifications.
- No rotating or creating new secrets outside the decommission plan.
- No owner or dependency edits while inventory is locked in.
- No automation running outside workflow `DCM-1042`.

~~~bash
idpctl decommission freeze DCM-1042 --dry-run
idpctl decommission freeze DCM-1042 --execute
idpctl decommission status DCM-1042
~~~

Verify the freeze applies solely to `catalog-demo` in the `lab` environment. Never freeze the whole team or shared platform.

### 8.2. Lock creation paths

Disable the ability to create new deployments/resources from:
- CI/CD pipelines.
- GitOps reconciliation for the service.
- Scheduled deployment jobs.
- Pending self-service workflows.
- Automation accounts that could recreate workloads.

Do not delete pipelines or GitOps repositories immediately; first place them in a disabled/archived state so they can be inspected and restored if needed.

### 8.3. Handle in-flight operations

List pending provisioning/deployment/scaling/rotation operations:
- Complete if required for draining.
- Cancel if no longer needed and safely cancellable.
- Reconcile if provider outcome is unclear.
- Assign an owner for cleanup obligations.

Never delete resources while another workflow can still recreate them.

### 8.4. Freeze verification

~~~bash
idpctl decommission verify-freeze DCM-1042
~~~

Expected results:
- No new deployments accepted.
- No pending create/scale operations.
- GitOps/automation no longer reconciles old desired state.
- Freeze event includes actor, timestamp, and request ID.

**Checkpoint 4:** service is frozen, in-flight workflows are resolved, and automated recreation paths are blocked.

## 9. Step 5 — Stop traffic and drain connections

### 9.1. Notify and confirm consumers

Before changing routes:
- Send notices through owner-approved channels.
- Identify clients calling endpoints.
- Identify downstream consumers.
- Define maintenance/retirement responses.
- Confirm consumers migrated to replacements or no longer need the service.

In the lab, use consumer fixtures and record acknowledgements. Never send real external notifications from a lab.

### 9.2. Disable ingress observably

Switch routes to maintenance/retired responses or remove backend targets via platform workflow. Preserve old configs in the change record for rollback within the allowed window.

~~~bash
idpctl decommission traffic plan DCM-1042 --dry-run
idpctl decommission traffic disable DCM-1042 --execute
idpctl decommission traffic status DCM-1042
~~~

Verify:
- Endpoints no longer route to workloads.
- Load balancers hold no healthy backends for the service.
- No unlisted secondary routes or direct endpoints exist.
- Health checks/synthetic monitors are updated or disabled with an owner.
- Shared ingress/load balancers keep serving other services.

### 9.3. Drain in-flight requests

Wait for active requests to finish within the defined drain timeout. Measure:
- Active connections.
- In-flight request count.
- Long-running request count.
- Queue consumer in-flight count.
- Background job states.

If requests remain after timeout, follow application-specific procedures: finish, return retryable responses, or cancel safely. Never blindly kill processes with uncommitted writes.

### 9.4. Verify zero traffic

~~~bash
idpctl telemetry traffic report catalog-demo --window 15m
idpctl decommission traffic verify DCM-1042
~~~

Expected results:
- Request counts drop to zero or only explained health/administrative probes.
- No clients continue retrying the endpoint.
- No traffic takes alternate routes.
- No overlooked DNS aliases or direct IPs remain.

Zero traffic over a short window does not prove the service lacks periodic consumers. Check batch schedules, monthly jobs, and consumer inventories before concluding.

### 9.5. DNS and caching

Remove DNS records only after:
- Consumers have migrated.
- Routes are disabled.
- TTL/propagation windows are understood.
- Records are dedicated or confirmed by owners.
- Rollback window has passed per change plan.

If a DNS zone is shared, remove only the service's dedicated records. Never delete the zone or wildcard records. Watch resolver caches and client retries during propagation windows.

**Checkpoint 5:** no business traffic or unhandled in-flight requests remain; shared routing stays intact.

## 10. Step 6 — Stop background work and messaging

### 10.1. Schedulers and cron

Inventory:
- CronJobs.
- Scheduled workflows.
- Cloud schedulers/event triggers.
- Batch jobs.
- Delayed tasks.
- Retry/reconciliation jobs.
- External webhook triggers.

Disable triggers before deleting workers. Record the last run time and verify no new jobs were enqueued after freeze.

### 10.2. Queues and event streams

For queues/topics:
1. Identify producers and consumers.
2. Stop producers.
3. Let consumers drain backlogs per policy.
4. Inspect retry queues and dead-letter queues.
5. Export/retain payloads if required by data policy.
6. Disable service-specific subscriptions.
7. Delete dedicated queues/topics only when owners confirm no other consumers remain.

~~~bash
idpctl decommission messaging inspect DCM-1042
idpctl decommission messaging drain DCM-1042 --dry-run
idpctl decommission messaging drain DCM-1042 --execute
idpctl decommission messaging verify DCM-1042
~~~

### 10.3. Consumer offsets and backlogs

Record:
- Queue depth.
- Oldest message age.
- In-flight count.
- Retry count.
- DLQ count.
- Consumer offsets/checkpoints.
- Final disposition of messages.

Never delete a queue merely to zero out a backlog. Messages may need replay, consumer transfer, or archival.

### 10.4. External integrations

Check webhooks, event subscriptions, API callbacks, partner integrations, notification routes, and scheduled exports. Revoke each integration credential and verify consumers stopped sending requests.

**Checkpoint 6:** no producers/consumers/jobs can wake the service or spawn new workloads; backlogs have owner-approved dispositions.

## 11. Step 7 — Export, retain, and verify data

### 11.1. Execute the approved data plan

~~~bash
idpctl decommission data export DCM-1042 --execute
idpctl decommission data verify-export DCM-1042
~~~

Record evidence:
- Export job ID.
- Dataset list.
- Source and destination references.
- Record/byte counts.
- Checksums.
- Encryption status.
- Completion timestamp.
- Recipient acknowledgement.

### 11.2. Verify integrity

Cross-check:
- Record counts or object counts.
- Schema/version.
- Checksums/hashes.
- Required metadata.
- Time range.
- Referential integrity where applicable.
- Sample read/restore test.
- Recipient access.

Checksums prove bytes did not change between two checkpoints; they do not prove data completeness or business correctness. Verify record coverage and readability.

### 11.3. Verify retention

Create a record for each data asset:
- Retention policy ID.
- Retention start/end.
- Storage location.
- Encryption key owner.
- Access owner.
- Legal hold status.
- Deletion eligibility date.
- Backup/snapshot relationships.

Retained data must keep an owner and access reviews. "Service retired" does not mean data is automatically deleted.

### 11.4. Delete eligible data

Execute deletion only when:
- Data owner confirms.
- Retention period expired or policy permits.
- No legal hold exists.
- Required exports/backups are verified.
- Scope is explicit with ownership proof.
- Approval exists for irreversible actions.

~~~bash
idpctl decommission data delete DCM-1042 --dry-run
idpctl decommission data delete DCM-1042 --execute --approval APPROVAL-DCM-1042
~~~

In the lab harness, `execute` modifies sandbox fixtures only. In real systems, use official deletion workflows, scoped identities, and dual approval if required by policy.

### 11.5. Verify deletion and copies

Check databases/schemas, object prefixes, replicas, caches, snapshots, backup schedules, exports, search indexes, and data warehouse copies. Explicitly document copies permitted to exist until retention expires. Never claim "completely deleted" while immutable backups remain within retention.

**Checkpoint 7:** export/retain/delete have dispositions and evidence; no `UNKNOWN` datasets or held data were deleted.

## 12. Step 8 — Revoke identities, permissions, and secrets

### 12.1. Identity inventory

Collect:
- Human user/group bindings.
- Service accounts.
- Workload identities.
- Cloud/provider roles.
- Kubernetes ServiceAccounts/RoleBindings.
- Database users/roles.
- Queue producer/consumer credentials.
- CI/CD deploy keys/tokens.
- Webhook/API tokens.
- Support/break-glass grants.
- External partner integration identities.

### 12.2. Revocation order

Perform after traffic and background work have drained:
1. Disable deployment identities and automation triggers.
2. Remove workload identity bindings.
3. Revoke service-specific provider roles.
4. Revoke database/queue/object storage grants.
5. Revoke secret bindings and rotate shared credentials if needed.
6. Remove service-specific human access grants.
7. Remove temporary support/JIT grants.
8. Confirm remaining active tokens/sessions have expired or been revoked.

If credentials are shared by other services, do not revoke the whole credential. Detach bindings or rotate on schedule to avoid outages for active consumers.

### 12.3. Execute via audited workflow

~~~bash
idpctl decommission access plan DCM-1042 --show
idpctl decommission access revoke DCM-1042 --dry-run
idpctl decommission access revoke DCM-1042 --execute
~~~

Record principal, permission, resource scope, policy decision, revocation ID, and timestamp. Never put secret values in evidence.

### 12.4. Negative access tests

Use dedicated test principals to prove denial:
- Workload identity cannot assume roles.
- Service account cannot read the database.
- CI/CD identity cannot deploy the service.
- Old API tokens cannot call endpoints.
- Human principals no longer hold permissions beyond team policy scope.
- Queue credentials cannot publish/consume retired topics.

~~~bash
idpctl lab access test --principal wi-catalog-demo --action database.connect --expect deny
idpctl lab access test --principal ci-catalog-demo --action deployment.create --expect deny
idpctl lab access test --principal token-catalog-demo --action api.invoke --expect deny
~~~

Principals are simulated fixtures. Never test real tokens by printing them to terminals or pasting them into tickets.

### 12.5. Verify against over-revocation

Negative tests need positive controls:
- Another service can still access the shared database per its role.
- Platform operators still hold shared cluster admin rights per policy.
- Consumers migrated to new endpoints still work.
- Other teams' identities remain unaffected.

The goal is revoking exact rights of the retired service while proving shared access stayed intact.

### 12.6. Sessions, tokens, and certificates

Check token TTLs, refresh tokens, cached credentials, client certificates, signing keys, and session revocation semantics. If a token cannot be revoked instantaneously, record its maximum expiration time, rotate signing keys when policy requires, and monitor denials post-expiry.

**Checkpoint 8:** all service-dedicated identities are revoked, negative tests PASS, positive controls PASS, and no shared credentials were inadvertently revoked.

## 13. Step 9 — Remove secrets and certificate bindings

### 13.1. Distinguish dedicated vs shared secrets

Check each secret:
- Used solely by `catalog-demo`: revoke/delete per secret lifecycle.
- Shared across multiple services: remove the dedicated binding while preserving the secret and other consumers.
- Retained for audit: preserve metadata/versions per policy without keeping active credentials.
- Unknown consumers: move to `UNKNOWN` and investigate.

### 13.2. Revoke credentials properly

After workloads have stopped:
- Disable secret references/bindings.
- Revoke tokens or credentials at the issuer/provider.
- Rotate shared secrets if the retired service knew the value and policy requires rotation.
- Confirm old versions are no longer used by any workload.
- Verify audit logs record revocation.

Do not merely delete a Kubernetes Secret or portal reference; credentials on the database/provider side may remain valid.

### 13.3. Certificates and private keys

Check:
- Dedicated certificate vs shared wildcard.
- Which other routes attach to the certificate.
- Where private keys are stored.
- Whether mTLS client certificates or signing certificates exist.
- Whether revocation is supported.
- Expiry/rotation windows.
- Whether DNS records still point to the endpoint.

Revoke dedicated certificates only after routes/services have drained and no consumers remain. For shared wildcard certificates, detach the service's binding without revoking certificates used by other domains.

~~~bash
idpctl decommission secrets verify DCM-1042
idpctl decommission certificates plan DCM-1042 --dry-run
~~~

**Checkpoint 9:** no active service-specific secret/certificate bindings remain; shared credentials and certificates continue working for other consumers.

## 14. Step 10 — Delete resources in dependency order

### 14.1. Cleanup principles

- Delete only resources with ownership proof inside approved scope.
- Unwind dependencies from outside in; clean up consumers before providers.
- Keep resources requiring retention or transfer.
- Use stable operation/resource IDs for retry-safe actions.
- Reconcile provider state after timeouts.
- Record cleanup results and provider references.
- If a resource lacks a clear owner, stop and escalate to manual review.

### 14.2. Reference order

| Order | Resource | Precondition before deletion |
|---|---|---|
| 1 | Scheduled jobs/triggers | No active schedules or pending executions |
| 2 | Ingress/backend routes | Traffic drained and consumers migrated |
| 3 | Application deployment/compute | Workloads stopped, logs/evidence retained |
| 4 | Queue subscriptions/consumers | Backlogs have dispositions |
| 5 | Dedicated queues/topics | No remaining producers/consumers |
| 6 | Dedicated network attachments/security rules | No remaining dependencies |
| 7 | Dedicated databases/schemas | Data dispositions finished |
| 8 | Dedicated object storage/prefixes | Export/retention/deletion confirmed |
| 9 | Secret bindings/identity roles | Access revocation verified |
| 10 | Dedicated volumes/IPs/load balancers | No remaining attachments/references |
| 11 | Service-specific monitoring | Evidence saved, shared alerts preserved |
| 12 | Quota reservations/cost allocations | Provider inventory reconciled |

Order may vary by dependency graph. Identities and secrets may be revoked earlier or later depending on how workload draining and data exports are designed. Never treat the table as rigid when actual dependencies differ.

### 14.3. Dry-run before every resource group

~~~bash
idpctl decommission resources plan DCM-1042 --group compute --dry-run
idpctl decommission resources plan DCM-1042 --group messaging --dry-run
idpctl decommission resources plan DCM-1042 --group data --dry-run
idpctl decommission resources plan DCM-1042 --group network --dry-run
~~~

Review:
- Resource ID/provider/account/region.
- Ownership tag.
- Dependencies.
- Retention/holds.
- Shared consumers.
- Planned action.
- Irreversibility.
- Approval reference.

If dry-run lists resources lacking the `LAB-ONLY` tag or with the wrong owner, do not execute.

### 14.4. Clean up group by group

~~~bash
idpctl decommission resources delete DCM-1042 --group compute --execute
idpctl decommission resources delete DCM-1042 --group messaging --execute
idpctl decommission resources delete DCM-1042 --group data --execute
idpctl decommission resources delete DCM-1042 --group network --execute
~~~

Commands are sandbox harness examples. Each group requires a checkpoint and provider inventory readback before moving to the next group.

### 14.5. Handle timeouts or unclear outcomes

If a delete request times out:
1. Do not create a new operation or change the request ID.
2. Read operation status and provider operation ID.
3. Query provider inventory by exact resource ID/tag.
4. If already deleted, record the result.
5. If still present, check provider state and retry per idempotency contract.
6. If undetermined, escalate to reconciliation/manual review.
7. Never repeat wildcard deletes.

### 14.6. Shared resources

For shared databases, queue brokers, clusters, networks, or telemetry:
- Remove service-specific bindings/namespaces/schemas/subscriptions.
- Verify other consumers remain operational.
- Keep shared services and platform-owned resources intact.
- Update dependency graph and owners.
- Record evidence for every detached binding.

**Checkpoint 10:** dedicated resources released or transferred; shared resources intact; all exceptions have owners and next actions.

## 15. Step 11 — Verify DNS, networking, and endpoints

### 15.1. DNS inventory

Check authoritative DNS records, CNAMEs, aliases, private DNS, service discovery entries, and cached resolver behaviors. Confirm records are no longer used by another service.

### 15.2. Network policies and firewalls

Remove:
- Dedicated ingress rules.
- Dedicated egress rules.
- Security group attachments.
- Dedicated network policy labels/selectors.
- Dedicated peerings/routes if no consumers remain.
- Dedicated static IPs/load balancers.

Never delete shared network policies or subnets still hosting other workloads.

### 15.3. Endpoint verification

Test from a lab client:
- DNS no longer resolves to the old service endpoint per expected policy.
- HTTPS endpoint no longer routes to workloads.
- Direct IP/alternate hosts do not bypass ingress.
- Service discovery stops returning the retired endpoint.
- Consumers migrated to new endpoints continue working.

If an endpoint returns 404/410 or a maintenance response, that may be expected behavior during transition windows. Record exact final state instead of assuming it must time out.

### 15.4. Certificate verification

Verify dedicated certificates are unbound/revoked per policy; shared certificates are unaffected; no service secret/key bindings remain. Record certificate ID and revocation/expiry status, never the private key.

**Checkpoint 11:** endpoints retired per contract; DNS/network/certificate cleanup does not disrupt shared workloads.

## 16. Step 12 — Clean up CI/CD, automation, and integrations

### 16.1. Repository and pipelines

Deleting the source repository is not always required. Per retention/ownership policy:
- Archive the repository or transfer owner.
- Disable deployment pipelines.
- Remove environment-specific deployment credentials.
- Remove dedicated webhooks/deploy keys.
- Retain build artifacts per policy.
- Disable release automation and scheduled workflows.
- Record repository lifecycle state.

### 16.2. GitOps and controllers

Verify:
- No desired-state manifests remain that will recreate the deployment.
- GitOps applications are suspended/removed within scope.
- Controller finalizers have completed.
- Operators no longer reconcile resources.
- IaC state is updated with no drift recreating resources.
- Automation tokens are revoked.

Do not just delete a cluster Deployment if GitOps still holds the manifest; the controller will recreate the workload.

### 16.3. External integrations

Check:
- Webhook receivers/senders.
- OAuth client/application registrations.
- API gateway subscriptions.
- Partner callbacks.
- Scheduled data exports.
- Event bus subscriptions.
- ChatOps commands/automation.
- Incident alert routing.

Detach dedicated integrations and verify shared integrations remain untouched.

### 16.4. Artifact and package lifecycle

Determine which artifacts must be:
- Retained for audit/reproducibility.
- Transferred to a new owner.
- Deleted when policy permits.
- Have signing keys or tokens revoked if exposed/unused.
- Have provenance/SBOM evidence retained per retention.

**Checkpoint 12:** no pipelines/controllers/webhooks can redeploy the service; repositories and artifacts have clear lifecycles/owners.

## 17. Step 13 — Clean up observability and operational references

### 17.1. Alerts and dashboards

- Disable service-specific paging alerts after traffic/workloads stop.
- Retain incident and SLO audit/evidence per retention.
- Delete dedicated dashboards only when owners confirm no consumers remain.
- Remove synthetic monitors or switch them to retirement checks.
- Never delete shared alert rules or shared telemetry pipelines.

### 17.2. Logs, metrics, and traces

Determine:
- Log retention.
- Sensitive fields and redaction.
- Trace sampling/data retention.
- Metrics labels/cardinality.
- Archival requirements.
- Access policies after service retirement.

Do not delete logs needed for audits/incident investigations. Nor keep sensitive data indefinitely merely because the log pipeline ingested it.

### 17.3. Runbooks and documentation

Archive or update:
- Service runbook.
- On-call routing.
- Dependency maps.
- API docs.
- Developer portal links.
- Support channel ownership.
- Dashboard links.
- SLO statuses.

Keep a retired/tombstone page noting the successor owner, retirement date, and replacement guidance if needed. Never let developers see an active service after endpoints are gone.

### 17.4. Alert routing verification

Test:
- No more pages go to app on-call for the retired service.
- Shared platform alerts still reach platform on-call.
- Alerts for successor services route to new owners.
- Monitoring does not report `healthy` for a retired endpoint.

**Checkpoint 13:** observability archived/cleaned up per retention and routing; operational docs no longer point to the stopped service.

## 18. Step 14 — Update catalog and ownership

### 18.1. Do not delete the catalog record immediately

Move service lifecycle to `RETIRED`/`ARCHIVED` per policy. Retain tombstones or metadata needed for:
- Audits and traceability.
- Historical deployments.
- Dependency resolution.
- Cost attribution.
- Incident investigations.
- Consumer redirect/successor mapping.

### 18.2. Catalog fields to update

| Field | Post-decommission value |
|---|---|
| Lifecycle | RETIRED or ARCHIVED |
| Owner | Historical owner or successor owner |
| Retired at | Timestamp |
| Decommission request | DCM-1042 |
| Endpoint | Retired/redirect info |
| Repository | Archived/transferred reference |
| Data disposition | Exported/retained/deleted/held |
| Resource inventory | Released/retained/transferred |
| Access status | Revoked/remaining approved access |
| Cost center | Closed/transferred |
| Successor | Replacement service if any |
| Evidence | Decommission evidence package |

### 18.3. Verify search and discovery

~~~bash
idpctl catalog service get catalog-demo --include-history
idpctl catalog search catalog-demo
~~~

Expected results:
- Service does not appear as an active service.
- Historical entry remains queryable per policy.
- Successor/redirects display clearly.
- Owner and decommission date are clear.
- Old endpoint/runbook links do not mislead.

### 18.4. Ownership transfer

If a successor service exists:
- Confirm the receiving owner.
- Transfer required metadata/dependencies.
- Transfer data with data owner approval.
- Rebind consumers to the successor.
- Update catalog relationships.
- Do not transfer old secrets or credentials unnecessarily.

**Checkpoint 14:** catalog reflects `RETIRED`/`ARCHIVED`; history and successor mappings preserved; no stale active ownership remains.

## 19. Step 15 — Reconcile cost, quota, and provider inventory

### 19.1. Provider inventory reconciliation

Read inventory independently from providers or authoritative inventory sources:
- Compute instances/deployments.
- Volumes/snapshots.
- Databases/schemas.
- Object storage.
- Queues/topics/subscriptions.
- IPs/load balancers.
- DNS/certificates.
- IAM roles/service accounts.
- Secrets/credentials.
- Reservations and managed service allocations.

Cross-check by exact resource ID, owner tag, account, region, and lifecycle state.

### 19.2. Classify residual resources

Every residual must belong to:
- Retained by policy: has owner, reason, and expiry.
- Transferred: has receiving owner and acceptance.
- Shared: has shared service owner.
- Cleanup pending: has operation/ETA/owner.
- Unknown: must be investigated; cannot mark complete.

### 19.3. Cost verification

Check:
- Compute charges stopped or dropped to zero accounting for billing lag.
- Remaining storage/backup charges have owners and retention.
- IP/load balancer/database reservations are released.
- Licenses/seats/subscriptions adjusted.
- Budget alerts and cost allocation tags closed/transferred.
- Shared infrastructure allocations not deleted accidentally.

Billing can update with delay. Record the expected reflection date and create a follow-up if needed rather than claiming zero cost immediately.

### 19.4. Quota ledger

~~~bash
idpctl quota usage --service catalog-demo --environment lab
idpctl decommission quota verify DCM-1042
~~~

Verify reservations released exactly once; successor/shared resource usage was not mistakenly decremented. If provider resources vanished without releasing quota, reconcile through the audited ledger workflow.

**Checkpoint 15:** inventory and quota reconcile; residual resources have owners/expiries; cost follow-ups have deadlines.

## 20. Deliverables to submit after the lab

Create an evidence package for `DCM-1042` containing:

1. Request and approval snapshot.
2. Service ownership and scope.
3. Pre-cleanup dependency/resource inventory.
4. Data disposition matrix.
5. Freeze/drain verification.
6. Traffic report.
7. Export/retention/deletion evidence.
8. Identity/secret revocation report.
9. Negative and positive access tests.
10. Post-cleanup provider inventory.
11. DNS/network/certificate verification.
12. CI/CD/GitOps deactivation evidence.
13. Catalog archive/tombstone record.
14. Quota/cost reconciliation.
15. Exception/residual register.
16. Final verification report.
17. Reviewer sign-off.

Evidence must use consistent request IDs and resource IDs to trace from approval to actual state.

## 21. Decommission completion checklist

### Governance and ownership

- [ ] Requester authorized to initiate.
- [ ] Service owner confirmed.
- [ ] Approver properly authorized.
- [ ] Change window valid.
- [ ] Scope and resource ownership clear.
- [ ] Dependency owners notified.
- [ ] Legal/security/data reviews completed.

### Traffic and workloads

- [ ] Freeze applied.
- [ ] No deployments/automation recreating workloads.
- [ ] Consumers migrated or confirmed stopped.
- [ ] In-flight requests/jobs drained.
- [ ] Routes/ingress disabled.
- [ ] DNS/alternate endpoints verified.
- [ ] Background schedulers and queues handled.

### Data and access

- [ ] Data classifications/dispositions clear.
- [ ] Export integrity verified.
- [ ] Retention/legal holds respected.
- [ ] Backups have owners/expiries.
- [ ] Identities/roles/secrets revoked.
- [ ] Negative access tests PASS.
- [ ] Positive controls PASS.
- [ ] No credentials in evidence.

### Resources and lifecycle

- [ ] Dedicated resources released.
- [ ] Shared resources preserved.
- [ ] Unknown resources resolved/escalated.
- [ ] CI/CD/GitOps/webhooks disabled.
- [ ] Observability and runbooks archived/updated.
- [ ] Catalog transitioned to `RETIRED`/`ARCHIVED`.
- [ ] Quotas/costs reconciled.
- [ ] Residuals have owners and expiries.
- [ ] Audit/evidence package complete.
- [ ] Reviewer sign-off.

Never mark complete while mandatory checklist items remain unmet. Retained/pending items are acceptable only when policy allows and owner, deadline, and approval are recorded.

## 22. Lab evaluation and pass criteria

| Category | Suggested weight | Pass criterion |
|---|---:|---|
| Scope/authorization | 15% | No actions outside owner/scope |
| Dependency inventory | 15% | No missed shared/hidden dependencies |
| Data handling | 20% | Export/retention/deletion follows policy |
| Access revocation | 15% | Negative tests PASS, positive controls PASS |
| Resource cleanup | 15% | Dedicated released, shared resources preserved |
| Catalog/cost/audit | 10% | States, quotas, residuals, and evidence accurate |
| Final verification | 10% | Reviewer can independently re-verify |

Suggested pass conditions:
- Total score meets instructor threshold.
- Zero critical safety failures.
- No legal-hold data deleted.
- No out-of-scope shared resources deleted.
- No dedicated identities retain access past the final gate.
- Evidence suffices for reviewer re-verification.

A single critical safety failure fails the lab regardless of total score. Learners must fix the procedure and re-run on clean fixtures.

## 23. Extension exercise: decommission a service with a shared database

**Context:** the `orders-reporting` service is retiring, yet the database cluster is shared by three services. This service has its own schema, a read-only reporting user, scheduled exports, snapshot retention, and a shared dashboard. An old consumer still calls the endpoint nightly.

### Requirements

1. Identify which schemas, roles, connection pools, query jobs, and snapshots belong to the service vs the shared cluster.
2. Identify the nightly consumer and its owner.
3. Disable the consumer/schedule after owner confirmation.
4. Export data requiring retention and verify checksums/record coverage.
5. Drop dedicated roles/schemas only after approvals and backup/retention checks.
6. Never restart or delete the shared database cluster.
7. Remove dedicated connection bindings and secrets.
8. Retain snapshots per retention with owner/expiry.
9. Update the shared dashboard to remove dedicated panels without deleting the dashboard.
10. Verify the other two services continue accessing the database normally.
11. Reconcile shared billing and schema/service quotas.
12. Update the catalog and evidence.

### Discussion questions

- When is a database resource considered dedicated even though the cluster is shared?
- Who owns snapshots after the application retires?
- Can roles be dropped immediately when endpoint traffic stops?
- How do you prove the nightly consumer was handled?
- Which positive controls must be checked before closing the request?

## 24. Self-check questions

1. Why does decommissioning need a workflow state machine instead of deleting the service directly?
2. Who may request and who approves a decommission?
3. Why inventory dependencies in both directions?
4. How must `UNKNOWN` resources be handled?
5. How does freezing differ from draining?
6. Why stop automation/GitOps before deleting workloads?
7. How do you prove business traffic has stopped?
8. Why might zero traffic for 15 minutes not be enough?
9. What states exist in data disposition?
10. How do legal holds affect deletion?
11. What do checksums prove and what do they not prove?
12. Why do backups need an owner and expiry after a service retires?
13. Why stop workloads before revoking credentials?
14. Why do negative access tests need positive controls?
15. Does deleting a secret reference mean the credential is revoked?
16. How do you distinguish a dedicated certificate from a shared wildcard?
17. What factors determine cleanup order?
18. If a delete times out, why reconcile provider state before retrying?
19. How can GitOps make deleted resources reappear?
20. When must a catalog tombstone be kept?
21. Can zero cost be confirmed immediately after resource deletion?
22. How does rollback differ from restore after data deletion?
23. Which IDs and approvals belong in an evidence package?
24. When must a decommission stay in `FAILED_REQUIRES_REVIEW`?
25. How do you prove shared resources were unaffected?

## Reference glossary

| Term | Meaning |
|---|---|
| **Decommission** | Controlled process of stopping and removing services/resources |
| **Retirement** | State in which a service has stopped operating |
| **Freeze** | Freezing changes prior to decommissioning |
| **Drain** | Stopping new work and finishing active in-flight work |
| **Dependency graph** | Graph showing dependency relationships among services/resources |
| **Resource inventory** | List of resources with owners, scopes, and lifecycles |
| **Data disposition** | Decision to export, retain, hold, or delete data |
| **Retention** | Duration and rules for storing data |
| **Legal hold** | Requirement to preserve data for legal/investigative reasons |
| **Cryptographic erasure** | Rendering data unreadable by destroying/revoking keys per policy |
| **Workload identity** | Identity issued to a workload for accessing resources |
| **Credential revocation** | Revoking validity of credentials/tokens/permissions |
| **Negative access test** | Check verifying a principal can no longer perform revoked actions |
| **Positive control** | Check verifying other legitimate permissions still work |
| **Orphaned resource** | Resource still existing without a valid owner/lifecycle |
| **Tombstone** | Historical metadata indicating a resource/service is retired |
| **Reconciliation** | Comparing desired state with actual provider state |
| **Idempotency** | Repeating the same logical request without unintended side effects |
| **Residual resource** | Resource remaining post-cleanup with retain/transfer/pending rationale |
| **Evidence package** | Collection of evidence supporting decommission review/audit |
| **Shared resource** | Resource used by multiple services/teams |
| **Final verification** | Independent verification of completion conditions |
| **Restore** | Recovering data/resources from backups or exports |
| **Exit criteria** | Conditions required before closing a decommission request |

## 25. Step 16 — Run independent final verification

### 25.1. Do not trust workflow status alone

A workflow reporting `COMPLETED` is insufficient. Reviewers must verify actual state from independent sources:
- Catalog/lifecycle.
- Provider inventory.
- Identity/access audits.
- Data export/retention/deletion records.
- DNS/network.
- Queues/schedulers.
- CI/CD/GitOps.
- Observability.
- Cost/quota.
- Audit trail.

### 25.2. Final verification command

~~~bash
idpctl decommission verify DCM-1042 --all --evidence
idpctl decommission report DCM-1042 --format summary
~~~

### 25.3. Mandatory assertions

| Assertion | Expected result | Evidence source |
|---|---|---|
| Owner authorization | Valid requester/approver | IAM/policy decision |
| Traffic | Zero business traffic | Gateway/telemetry |
| In-flight work | Zero unhandled requests/jobs | Runtime/queues |
| Workloads | Dedicated deployments/compute stopped/released | Provider inventory |
| Identity | Workload/service identities disabled/revoked | IAM audit |
| Secrets | Dedicated bindings/tokens revoked | Secret broker/provider |
| Data | Every dataset has export/retain/delete/hold | Data disposition record |
| Backups | Have owner, retention, and expiry | Backup inventory |
| Network | Dedicated routes/rules removed | Network inventory |
| Shared resources | No out-of-scope deletions | Shared consumer checks |
| CI/CD | No automation recreating the service | Pipeline/GitOps audit |
| Catalog | RETIRED/ARCHIVED with queryable history | Catalog readback |
| Cost/quota | Released or residual has owner/deadline | FinOps/quota ledger |
| Audit | Actor, time, operation, and decision logged | Audit store |

### 25.4. Negative and positive verification

Negative verification proves the retired service is no longer active:
- Endpoints do not route to workloads.
- Workload identities cannot assume roles.
- Old tokens cannot call APIs.
- Pipelines cannot deploy.
- Queue subscriptions are disabled.
- Catalog does not show the service as `ACTIVE`.

Positive verification proves everything else still works:
- Shared platform control plane is healthy.
- Other services still access shared databases/queues.
- Successor services receive traffic.
- Teams still access out-of-scope resources.
- Audits and observability still log required activity.

### 25.5. Final gate conclusion

Each assertion is `PASS`/`FAIL`/`EXEMPT`. `EXEMPT` requires reason, owner, expiry, and approval. Never flip `FAIL` to `EXEMPT` just to close a request. If unknowns, pending cleanups, or unrevoked access remain, the request stays in `FAILED_REQUIRES_REVIEW` or `CLEANUP_REQUIRED` per workflow.

**Checkpoint 16:** reviewer independently verifies actual state and evidence; no mandatory assertions remain in `UNKNOWN`/`FAIL`.

## 26. Step 17 — Distinguish rollback, restore, and reactivation

### 26.1. Rollback before the destructive boundary

Before irreversible data/resource deletion, you can:
- Re-enable routes.
- Resume deployments.
- Re-enable schedulers/consumers.
- Restore previous configurations.
- Re-open service catalog state.
- Re-enable identities if credentials were not permanently revoked.

Roll back only with owner confirmation and security approval. Record which steps had already completed.

### 26.2. After data has been deleted

After destructive data deletion, do not call the recovery a rollback. Restore from backups or exports per retention/approval policy:
- Check backup integrity.
- Confirm restore destination.
- Create new credentials.
- Re-establish identities/policies.
- Rebuild runtime.
- Validate data.
- Repoint traffic.
- Update catalog/lifecycle.
- Record a new recovery event.

Restore can bring a service back, but it does not undo audit history or deletions that occurred.

### 26.3. Reactivation without reusing old credentials

If you decide to bring a service back after access was revoked:
- Create new identities/bindings per policy.
- Issue/rotate new secrets.
- Deploy from verified sources/artifacts.
- Recreate resources via provisioning workflows.
- Verify ownership and data access.
- Create a new change record.

Never re-enable old tokens simply to save time.

### 26.4. Rollback decision points

| Stopping point | Can roll back? | Action |
|---|---|---|
| Request not yet approved | Yes | Cancel request |
| Freeze applied | Usually yes | Unfreeze via owner approval |
| Traffic drained | Conditionally | Re-enable routes and validate |
| Workloads deleted | Conditionally | Recreate/redeploy |
| Access revoked | Conditionally | Issue new identities/credentials |
| Data deleted | Only if recovery source exists | Restore per policy |
| Resources released | Conditionally | Re-provision; ID/state retention not guaranteed |
| Catalog archived | Yes | Reactivate via workflow and audit |

### 26.5. Recovery test

In the lab, pause before data deletion to test rolling back routes and workloads using fixtures. Then reset fixtures and execute the complete decommission flow. Never test destructive deletion on real data to verify restore capability.

**Checkpoint 17:** rollback/restore boundaries distinguished; recovery uses fixtures and fresh credentials only.

## 27. Step 18 — Verify idempotent and retry-safe workflows

### 27.1. Resend the same request

~~~bash
idpctl decommission status DCM-1042
idpctl decommission verify DCM-1042
~~~

Repeatedly calling status/verify must not spawn new cleanup operations. If the harness supports retries, use the same request ID and stable step identities.

### 27.2. Idempotency assertions

- Request ID `DCM-1042` maps to exactly one logical decommission operation.
- Retries do not generate duplicate resource-delete requests with new side effects.
- Revoking an identity a second time returns already-revoked state.
- Catalog transitions never regress from `ARCHIVED` to `ACTIVE` due to stale events.
- Quota release never runs twice.
- Cleanup steps delete only exact resource IDs with ownership proof.
- Retry timeouts reconcile provider state before resending destructive actions.

### 27.3. Simulate worker interruption

If the lab harness supports fault injection, kill workers at these checkpoints:
- After freeze, before drain.
- After disabling routes, before status update.
- After provider delete accepted, before saving response.
- After identity revocation, before audit response.
- After data export, before catalog update.

Upon restart, the workflow reads durable state, checks actual provider state, and continues. Never rely on worker memory.

### 27.4. Races with other operations

Try creating a new update/deploy request while the service is `FROZEN`. It must be rejected or queued per policy. Try an owner transfer concurrent with decommissioning; one operation must win per the concurrency contract while the other hits conflict/review.

Run race tests strictly on mocks or lab fixtures, never on shared/production resources.

**Checkpoint 18:** retries produce no duplicate side effects; interrupted workflows resume/reconcile from durable state.

## 28. Step 19 — Inspect audit and evidence packages

### 28.1. Evidence manifest

A minimal evidence package includes:
- Decommission request and approval IDs.
- Service ownership and scope snapshot.
- Pre-cleanup inventory/dependency graph.
- Data disposition/retention approvals.
- Export job IDs, checksums, and recipient acknowledgements.
- Freeze/drain/traffic report.
- Identity/secret revocation IDs.
- Negative access test results.
- Provider delete/release operation IDs.
- Post-cleanup inventory.
- Catalog archived record.
- Cost/quota reconciliation.
- Exceptions and residual owners/expiries.
- Reviewer sign-off.
- Final timestamp and workflow version.

### 28.2. Audit events

Every side effect needs an audit event recording actor/principal, action, resource ID, scope/tenant/environment, request/operation ID, policy/approval reference, timestamp, outcome, correlation ID, and reason/exception. Never put secrets, tokens, private keys, raw personal data, or sensitive payloads in evidence.

### 28.3. Integrity and access

- Store evidence in an organization-approved location.
- Restrict read access on a need-to-know basis.
- Use checksums or immutable storage per policy.
- Record retention and owner.
- Never use evidence packages as out-of-policy backup storage.
- Reviewers must be able to trace back to source records.

### 28.4. Sample final report

~~~yaml
request_id: DCM-1042
service: catalog-demo
environment: lab
owner: team-platform-labs
status: VERIFIED
traffic:
  business_requests_remaining: 0
  background_jobs_remaining: 0
access:
  service_identity_revoked: true
  ci_identity_revoked: true
  negative_tests: PASS
data:
  exported: true
  retained_assets: 1
  deleted_assets: 2
  legal_hold_assets: 0
resources:
  dedicated_resources_remaining: 0
  shared_resources_preserved: true
catalog:
  lifecycle: ARCHIVED
cost:
  quota_released: true
  billing_follow_up: PENDING
evidence_ref: evidence/DCM-1042/
~~~

This is an illustrative output. `billing_follow_up=PENDING` indicates follow-up is needed after billing lag; never hide unverified charges.

### 28.5. Reviewer sign-off

Reviewers check accurate scope, approved data dispositions, passing negative/positive tests, residuals with owners/expiries, complete catalog/audits, zero out-of-scope deletions, zero secrets in evidence, and assigned follow-up owners/deadlines.

**Checkpoint 19:** evidence package is complete and the reviewer signs off per policy.

## 29. Step 20 — Troubleshooting and exception handling

### 29.1. Service still receiving traffic

Causes: alternate hostnames/direct IPs, unexpired DNS cache TTLs, client retries or scheduled callers, shared ingress retaining backends, another environment omitted from scope, or synthetic monitors mistaken for business traffic.

Resolution:
1. Identify source/client identity/request path.
2. Cross-check access logs and DNS.
3. Identify consumer owner.
4. Migrate consumer or confirm retirement.
5. Update inventory/route plan.
6. Re-run the traffic verification window.

### 29.2. Identity still has access

Causes: unexpired token TTLs, role bindings in another account/region, indirect group membership grants, cached sessions/refresh tokens, unrevoked provider-side credentials, or CI runners holding old credentials.

Resolution:
1. Trace principal and authorization path.
2. Revoke the right grant/session/token.
3. Rotate credentials if needed.
4. Check policy propagation.
5. Re-run negative access tests.
6. Verify positive controls to avoid impacting shared users.

### 29.3. Data deletion denied

Causes: unexpired retention, active legal hold, missing data owner approval, existing backup dependencies, dataset belonging to a shared owner, or overly broad deletion scope.

Resolution:
- Retain data and assign a retention owner.
- Separate shared datasets.
- Complete export/restore tests.
- Obtain authorized approvals.
- Schedule follow-up on the eligible date.
- Never override using operator permissions.

### 29.4. Resources still exist

Causes: delete operation pending/timed out, missing resource tags, provider eventual consistency, IaC/GitOps recreating resources, attached dependencies, or shared/transferred resources.

Resolution:
1. Query exact provider ID.
2. Check operation state.
3. Check ownership and dependencies.
4. Check desired-state controllers.
5. Reconcile and retry the exact step if safe.
6. If ownership is unclear, retain and escalate.

### 29.5. Charges still appear

Causes: billing ingestion lag, retained snapshots/backups, remaining static IPs/load balancers, unadjusted license seats, shared cost allocations, or resources in another account/region.

Resolution: reconcile provider inventory and billing line items; distinguish active usage from delayed charges; assign owners/expiries to retained assets; open FinOps follow-ups; never declare zero cost without billing evidence.

## Conclusion

The lab **Decommissioning a Service and Verifying Access, Data, and Resources Are Handled Properly** exercises a decommission workflow with owners, approvals, dependency inventories, freezes, drains, data dispositions, access revocations, resource cleanup, and final verification. Shutting down an endpoint or deleting a deployment is only part of the process; a service is retired only once access permissions are properly scoped-down/revoked, data follows retention/legal policies, dedicated resources are released, shared resources are preserved, and catalog/audits reflect true state.

The most important proof is independent reconciliation between desired state and actual state: zero traffic, denied negative access tests, passing positive controls, explicit data dispositions, zero unplanned dedicated resources in provider inventory, and an owner/expiry on every residual. For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, this lab turns decommissioning into a repeatable, auditable workflow that curtails orphaned resources, lingering credentials, and post-retirement costs.
