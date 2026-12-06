# Dependency Checks Before Deletion to Prevent Disrupting Other Services

> **Chapter:** Shared Services  
> **Module context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — designing an Internal Developer Platform as an internal product helping developers create services, provision resources, and deploy via golden paths; integrating service catalog, software templates, self-service APIs, guardrails, platform operations, and measuring developer experience.  
> **Focus:** Detecting and evaluating direct, indirect, synchronous, asynchronous, and latent dependencies prior to reclaiming databases, caches, queues/event streams, object storage, networks, identities, or backing services; executing approved, verified decommissioning.  
> **Convention:** Resource names, APIs, states, timelines, and figures in this lesson are hypothetical examples for learning, not mandatory procedures or commitments of any specific provider.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why deleting a resource can disrupt multiple applications even when the resource shows zero live traffic.
2. Distinguish direct/indirect, runtime/deployment, synchronous/asynchronous, active/latent, and hard/soft dependencies.
3. Build resource dependency graphs identifying dependency direction, owners, criticality, failure domains, and blast radius.
4. Gather evidence across the service catalog, bindings, IAM, networking, DNS, telemetry, logs, deployment manifests, scheduled jobs, and owner confirmations.
5. Uncover low-frequency consumers such as cron jobs, batches, DR workflows, replay consumers, analytics, and external integrations.
6. Analyze deletion impact across data, APIs, identities, networks, secrets, certificates, DNS, backups, retention, and costs.
7. Distinguish resource retirement, decommissioning, detaching, revoking, deleting, purging, and data erasure.
8. Design pre-delete dry-runs/plans, policy gates, approvals, change records, and expirations.
9. Execute draining, cutovers, revocations, and deletions in a controlled sequence.
10. Manage shared resources, multi-tenant boundaries, and unowned dependencies.
11. Design self-service APIs/state machines with idempotency, reconciliation, auditing, and partial-failure handling.
12. Verify post-deletion via positive/negative tests, telemetry, owner sign-offs, and cleanup.
13. Prepare rollback/recovery paths, retention reviews, and notification responsibilities.
14. Measure dependency inventory quality, decommission safety, disruptions, residual resources, and developer experience.
15. Build checklists letting developers reclaim resources themselves without accidentally breaking other services.

## 1. Why Can Deleting a Resource Cause Unexpected Outages?

A team notices a dev database has had no connections for several days and clicks Delete. Yet that database was still used by:
- A batch job running on weekends.
- An internal dashboard querying at month-start.
- Another service reading a read-only view.
- A periodic DR workflow restoring or verifying backups.
- A pipeline exporting data into object storage.
- An application holding an old connection string in a secret.
- A consumer connecting only during incidents.
- An operations script running from a runner outside the catalog.

Similarly, deleting a queue drops queued messages; deleting a bucket breaks issued URLs; deleting a DNS record breaks endpoints for multiple services; revoking a certificate or IAM role locks out other workloads.

**Zero visible traffic does not mean zero dependencies.** Safe deletion combines inventories, telemetry, ownership, and properly scoped confirmations.

### 1.1. One Delete Action Carries Many Consequences

| Action | Direct Consequence | Potential Indirect Consequences |
| --- | --- | --- |
| Delete database | Apps lose connectivity | Batches/reports fail, exports halt, restore paths break |
| Delete cache | Cache misses spike | Source DB overloads, logins/sessions break if cache held state |
| Delete queue | Producers/consumers error | Lost jobs, retry storms, downstream misses events |
| Delete event stream | Consumers cannot read | Analytics/replay/audit pipelines lose data |
| Delete object bucket | Files become inaccessible | Invoices, images, presigned URLs, and batch exports fail |
| Delete IAM role | Credentials lose permissions | Workloads fail reading secrets, DBs, or objects |
| Delete secret | Consumers cannot load config | New deploys/restarts fail |
| Delete certificate | TLS handshakes fail | Multiple services/APIs lose connections |
| Delete DNS record | Hostnames stop resolving | Clients, proxies, webhooks, or jobs break |
| Delete shared network endpoint | Connectivity cut | Multiple tenants/resources lose routes |
| Delete service account | Workload identity vanishes | Both automation/controllers and runtimes fail |

### 1.2. Deletion Safety Is an IDP Capability

A mature IDP provides more than Create/Bind/Scale. It supports:
- Discovering dependencies.
- Explaining impact.
- Identifying owners.
- Checking policies/retention.
- Previewing deletion plans.
- Obtaining required approvals.
- Draining and detaching.
- Deleting in safe order.
- Verifying zero unintended disruption.
- Reconciling partial failures.
- Preserving audit and recovery evidence.

Developers need to know **what is being deleted, who still depends on it, what will stop working, and who approved it** before an action takes effect.

## 2. Separating Resource Lifecycles from Dependency Lifecycles

| Concept | Meaning |
| --- | --- |
| Provision | Create a resource |
| Bind/attach | Grant references, identities, or connectivity to a consumer |
| Use | Consumer actively uses the resource |
| Detach/unbind | Remove a single consumer's connection or binding |
| Retire | Mark no longer for new use and begin wind-down |
| Decommission | Stop serving, reclaim operations, and resolve dependencies |
| Delete | Remove the resource from provider/control plane |
| Purge/erase | Erase data per semantics and policy |
| Archive | Move data to long-term retention storage |
| Transfer ownership | Shift accountability and governance rights |
| Orphan | Resource lacks clear owner/dependencies yet persists |

### 2.1. Never Equate Deleting a Service with Deleting Its Database

An application might rely on:
- A dedicated database.
- A shared database instance with a dedicated schema.
- A dedicated queue on a shared broker.
- A dedicated bucket in a shared account.
- An IAM role shared across workloads.
- Platform-managed secrets issued via bindings.

When retiring an application, only resources confirmed scoped exclusively to that app qualify for deletion. Deleting a shared database instance because one service retired causes a wide outage.

### 2.2. Dependency Lifecycles Can Run Independently

Suppose `invoice-api` retires:
- App deployments can delete right after cutover.
- The database may stay read-only during reconciliation.
- The bucket must keep invoices per retention.
- The queue needs draining/DLQ review.
- The IAM role revokes only after batch exports conclude.
- DNS records may stay through a compatibility window.
- Audit evidence follows separate retention.

A decommission plan tracks distinct milestones instead of relying on one coarse Delete button.

## 3. Dependency Graph Modeling

### 3.1. Nodes and Edges

**Nodes** can represent:
- Applications/services.
- Deployments, jobs, crons, or workflows.
- Resources: DBs, caches, queues, streams, buckets.
- Identities: workload identities, roles, service accounts.
- Network objects: endpoints, subnets, DNS, certificates.
- Secrets/configurations.
- Provider accounts/projects/regions.
- Backups, snapshots, archives, or external integrations.
- Teams, owners, support groups.

**Edges** describe relationships:
- Reads from / writes to.
- Publishes to / consumes from.
- Authenticates with / assumes role.
- Resolves / routes to.
- Mounts / references.
- Exports to / imports from.
- Depends on / managed by.
- Backed up by / restored from.
- Owned by / supported by.

A rich edge records source, target, type, direction, environment, owner, evidence, last-observed timestamp, and confidence.

### 3.2. Dependency Direction Must Be Read Accurately

If `order-api` **depends on** PostgreSQL, PostgreSQL has an inbound dependency from `order-api`. Before deleting PostgreSQL, query every consumer depending on it.

Graphs can be viewed in two directions:
- **Upstream dependencies:** what the resource needs to operate.
- **Downstream dependents:** consumers impacted if the resource disappears.

Pre-delete checks focus primarily on **downstream dependents**, yet still check upstream graphs to ensure decommissioning does not ignore systems the resource connects to.

### 3.3. Example Graph

~~~mermaid
flowchart TD
    API["order-api"] -->|SQL read/write| DB["orders database"]
    WORKER["billing-worker"] -->|read view| DB
    JOB["nightly-report job"] -->|scheduled query| DB
    DB -->|export| BUCKET["invoice export bucket"]
    API -->|publish| QUEUE["order-events queue"]
    WORKER -->|consume| QUEUE
    QUEUE -->|trigger| NOTIFY["notification service"]
    API -->|workload identity| ROLE["orders-runtime role"]
    ROLE -->|read secret| SECRET["db-credentials reference"]
    API -->|resolve| DNS["orders-db.private DNS"]
    DNS --> DB
~~~

Deleting the DB impacts not only `order-api`. Billing, reporting, exports, and DNS/bindings require handling. Deleting the queue halts or loses messages in the notification pipeline.

### 3.4. Dependency Graphs Are Rarely Complete

Graphs often miss:
- Unregistered external consumers.
- Manual scripts.
- Credentials copied outside the IDP.
- Very infrequent jobs.
- Idle failover/DR paths.
- Incident-only consumers.
- Uninstrumented dynamic service discovery.
- Human workflows or downstream vendor integrations.

Pair graphs with uncertainty/confidence ratings and owner confirmations. **Never treat "no edges" as proof of zero dependencies** when inventory coverage has blind spots.

## 4. Types of Dependencies to Detect

### 4.1. By Usage Cadence

| Type | Example | Why Easily Missed |
| --- | --- | --- |
| Runtime active | API holds steady connections | Easy to spot in metrics |
| Intermittent | App connects on sparse requests | Silent for days |
| Scheduled | Nightly/weekly/monthly cron/batch | Zero traffic between runs |
| Event-driven | Consumer wakes only on messages | Idle for long stretches |
| Recovery-only | Backup restore/DR/failover workflows | Runs only in drills or incidents |
| Administrative | DBAs, support scripts, operators | Outside app runtimes |
| External | Partners, webhooks, vendors, external clients | Often absent from catalog |
| Human/manual | Manual report downloads, runbooks | No automated telemetry |
| Latent | Stale secrets, URLs, or configs unused recently | Triggered on releases/incidents |

### 4.2. By Interaction Style

- **Synchronous:** requests expect immediate answers; removing the dependency fails live requests.
- **Asynchronous:** messages/events process later; removing the resource loses backlogs or replay paths.
- **Batch:** scheduled reads/writes; account for run calendars and business cycles.
- **Control-plane:** operators/controllers/automation rely on resources to reconcile.
- **Data-plane:** workloads access resources to serve users.
- **Recovery dependencies:** backups, replicas, restores, DR, and auditing.
- **Security dependencies:** IAM, KMS, secrets, certificates, trust relationships.
- **Network dependencies:** DNS, endpoints, routes, firewalls, private links.

### 4.3. By Criticality

| Type | Meaning | Example |
| --- | --- | --- |
| Hard dependency | Cannot function without the resource | API needs DB for transactions |
| Soft dependency | Can degrade or fall back | Cache can rebuild from DB |
| Optional | Specific feature impacted | Analytics export |
| Replaceable | Verified replacement exists | Endpoint switches to new resource |
| Unknown | Insufficient evidence | Unowned external integration |

A cache labeled a soft dependency yet holding sessions/tokens or distributed locks is actually a hard dependency. Judge by real behavior, not just resource type.

## 5. Data Sources for Dependency Discovery

No single source covers every dependency type.

### 5.1. Service Catalog and Resource Metadata

Gather:
- Service owner/team.
- Resource owner.
- Environment/criticality/data class.
- Offering and resource ID.
- Registered bindings and consumers.
- Declared dependencies.
- SLO/support tier.
- Backup/retention policies.
- Lifecycle/TTL/decommission state.

Catalogs provide valuable declarations yet go stale; cross-check against runtime evidence.

### 5.2. Deployments and Configurations

Inspect:
- Kubernetes Deployments/StatefulSets/CronJobs.
- Container env vars and mounted references.
- Helm values/Kustomize/IaC state.
- CI/CD workflows and release manifests.
- Job scheduler definitions.
- Service mesh routes and network policies.
- Application configs/connection references.
- Secret references, certificate mounts, and DNS names.

Never print secret values or copy credentials into reports. Record only references/identity metadata.

### 5.3. Runtime Telemetry

Draw from:
- Database connection/client metrics.
- Query audits and access logs.
- Broker producer/consumer metrics.
- Queue depth, lag, and DLQs.
- Object storage access logs/inventories.
- Cache command/client metrics.
- DNS query logs.
- Network flow logs.
- IAM assume-role/audit events.
- Service mesh traces.
- API gateway logs.
- Scheduler execution histories.

Telemetry has retention and sampling limits. Quiet periods prove inactivity only within the observed window, never absolute absence.

### 5.4. Owner Confirmation

Send consumer lists to owners asking:
- Still in use?
- Used at runtime or in batch/DR?
- Is there a replacement?
- When can it detach?
- Who verifies after shutdown?
- Are external contracts involved?
- Must any data stay preserved?

Bind owner confirmations to specific resources and expirations; confirmation from someone lacking authority does not replace data/resource-owner approval.

### 5.5. Discovery Confidence

| Confidence | Evidence |
| --- | --- |
| High | Active binding + recent telemetry + owner confirmation |
| Medium | Config/deployment reference or partial-window telemetry |
| Low | Historical records, stale docs, or unconfirmed owners |
| Unknown | No reliable source or out-of-inventory scope |

Critical resources must never be deleted when downstream dependencies read `Unknown/Low` without an approved risk resolution.

## 6. Observation Windows Must Match Workload Cadences

Watching metrics for 24 hours misses:
- Weekly jobs.
- Payroll/month-end batches.
- Quarterly reports.
- Quarterly DR drills.
- Certificate renewals.
- Annual data exports.
- Disaster failovers or incident-only scripts.

### 6.1. Choosing an Observation Window

Base the window on:
- Longest known execution period.
- Business cycles and batch calendars.
- Message retention/replay windows.
- DR/restore drill schedules.
- External consumer contracts.
- Release/maintenance cadences.
- Available telemetry retention.

For monthly jobs, 7 days of silence proves nothing. Combine owner attestations, scheduler inventories, and controlled dry-runs instead of waiting idly for a month.

### 6.2. Negative Evidence Has Limits

"Zero connections observed" may mean:
- Metrics collection is disabled.
- Clients use a different endpoint.
- NAT/proxies strip client attribution.
- Sampling dropped sparse traffic.
- Credentials sit in secrets unused until needed.
- The job has not hit its scheduled run yet.
- Consumers run only during incidents.
- Telemetry retention expired.

Document **what was observed, over what window, from which sources, and what blind spots remain**.

## 7. Ownership and Accountability for Dependencies

A resource may have:
- Infrastructure owner operating the backend.
- Application owner consuming it.
- Data owner governing data decisions.
- Platform owner delivering the offering.
- Security owner controlling keys/permissions.
- Cost owner paying bills.
- External partner consumers.

### 7.1. Sample Ownership Matrix

| Target | Owners to Identify | Questions Before Deleting |
| --- | --- | --- |
| Database/schema | Data owner + app owner | Who needs the data, views, backups, restores? |
| Cache | Service owner | Does it hold state/sessions/locks? |
| Queue/topic | Producer & consumer owners | Are backlog/DLQ/replay still needed? |
| Bucket/prefix | Data owner | Objects/versions/retention/URLs? |
| IAM role | Workload/security owner | Which workloads assume this role? |
| Secret | Secret consumer owner | Are any references still active? |
| Certificate | Service/security owner | Do SANs/chains serve other endpoints? |
| DNS record | Endpoint owner | Which consumers resolve this name? |
| Network endpoint | Network/platform owner | Which routes/tenants rely on it? |
| Backup/archive | Data governance + platform | Retention/hold/restore obligations? |

### 7.2. Orphaned Resources Are Not Automatically Safe to Delete

An ownerless resource may still power live services. Identify accountable parties first, quarantine or freeze modifications per policy, and investigate consumers. Never auto-delete merely because nobody answered.

### 7.3. Verify Ownership Against Trusted Sources

Self-declared tags like `owner=team-a` go stale or get mistyped. Cross-check the catalog, IAM groups, CMDB/resource registries, and approval records per organizational sources.

## 8. Impact Analysis and Blast Radius

### 8.1. Minimum Impact Analysis

For every downstream dependent, evaluate:
- Service/environment and criticality.
- Interaction pattern and cadence.
- Affected business function.
- Data-loss/downtime risk.
- Available fallbacks/replacements.
- Independent detachability.
- Transition duration and validation.
- Owner/support availability.
- Security/compliance implications.
- Affected shared tenants/regions.

### 8.2. Impact Matrix

| Level | Scenario | Action |
| --- | --- | --- |
| Critical | Production transactions or mandatory data depend on it | Do not delete until migration/approvals/validation finish |
| High | Many consumers or business batches | Change plan, owner sign-off, and controlled cutover |
| Medium | One service with fallback yet degraded mode | Test fallback and notify |
| Low | Dev/test resource, reproducible data, clear owner | Self-service deletion post-policy checks |
| Unknown | Unclear consumers/owners or data scope | Block/hold for discovery or assisted review |

### 8.3. Blast Radius Is More Than Consumer Count

A resource with one single consumer—if that consumer is the payment API—can be more critical than 50 dev dashboards. Weigh:
- Business criticality.
- Data sensitivity.
- Failure domains.
- Recovery capability.
- External contractual impact.
- Time of day/business cycles.
- Consumer fan-out and dependency depth.

### 8.4. Transitive Dependencies

Deleting service A starves service B of data, breaking service C downstream. Graph traversal must walk multiple hops while explaining far-hop impacts through concrete dependency chains.

Example: delete object bucket → export job fails → analytics dataset goes stale → executive reporting breaks. Indirect impacts matter, though severities vary per edge.

## 9. Distinguishing "Unused," "Unbound," and "Safe to Delete"

| State | Meaning | Valid Conclusion |
| --- | --- | --- |
| No recent traffic | Zero observed traffic in window | Verify window and telemetry coverage |
| No catalog binding | Zero registered bindings | Manual/external consumers may remain |
| No deployment reference | Absent from deployment inventory | Batch/DR/secret refs may remain |
| Owner says unused | Owner confirms unneeded | Verify authority/scope/other owners |
| Detached from one app | One consumer unbound | Other consumers may persist |
| Retired | Accepts no new workloads | Data/backups may still need retention |
| Decommission-ready | Gates passed, dependencies resolved | Eligible to start planned deletion |
| Deleted | Provider reports resource gone | Data copies/permissions may still linger |
| Verified decommissioned | Resource and dependencies resolved per scope | Evidence and owner sign-off archived |

**Safe to delete** is a time-bound conclusion tied to a plan/version/evidence, never a permanent property of a resource.

## 10. Resource-Specific Dependency Checks

### 10.1. Databases

Look for:
- Apps, read/write consumers, reporting jobs.
- Schemas, views, functions, triggers, extensions.
- Foreign keys/cross-database links.
- CDC/replication subscribers.
- Backup/restore and DR workflows.
- Migration jobs, schema registries if used.
- Connection pools, proxies, and private DNS.
- Read replicas and downstream exports.
- Audits/data retention/legal holds.
- Service accounts/roles/grants.

A DB with zero app writes may still feed analytics or regulatory reporting.

### 10.2. Caches

Check:
- Can data rebuild completely from sources?
- Does it hold sessions, locks, tokens, idempotency keys, or job state?
- Shared multi-tenant keyspaces?
- Consumers hardcoding key formats?
- Failover/cluster clients?
- Will cache warm-up stampede the DB?
- Do TTL/eviction behaviors affect business logic?
- Published persistence/backups in the offering?

Never delete a cache holding distributed locks or unrecoverable state lacking a recovery path.

### 10.3. Queues and Event Streams

Check:
- Producers/consumers and consumer groups.
- Backlogs/in-flight messages.
- DLQs/retry queues.
- Retention and replay needs.
- Offsets/checkpoints.
- Schema registry references.
- Connectors/bridges/stream processors.
- Ordering/partition keys.
- Audit/analytics subscribers.
- Idempotency/dedup stores.
- External webhook/notification consumers.

Never purge a queue to "clean up" before deletion without data-owner and message-retention approval.

### 10.4. Object Storage

Check:
- Current objects and object versions.
- Delete markers, incomplete multipart uploads.
- Prefix/bucket consumers.
- Public/private URLs, presigned URLs, and CDN caches.
- Lifecycles/retention/legal holds/object locks.
- Cross-region replication.
- Data catalogs/analytics jobs.
- Backup/export/archive copies.
- KMS keys and IAM.
- External links stored in DBs or sent to customers.

### 10.5. IAM, Secrets, Certificates, and Networking

Common indirect dependencies:
- One IAM role assumed by multiple services.
- Secrets mounted across multiple deployments.
- Certificates carrying multiple SANs/hostnames.
- DNS zones/records serving multiple clients.
- Shared security groups/firewall rules.
- Private endpoints serving multiple tenants.
- KMS keys encrypting multiple datasets/backups.

Never delete a security object solely by resource name or owner tag; verify actual references and usage under permissions.

## 11. Configuration and Secret Dependencies

### 11.1. References Are Not Always Formal Bindings

Connection strings hide inside:
- Secret managers.
- CI/CD variables.
- Container image configs.
- Helm values.
- Environment files.
- External schedulers.
- Developer scripts.
- Partner integration portals.

Catalog bindings miss out-of-band references without broader discovery/integration.

### 11.2. Secret Deletion Risks

Before deleting a secret:
- Locate all consumer references.
- Check mounted secret versions and rotation.
- Assess rollout/restart dependencies.
- Check scheduled jobs and rollback deployments.
- Separate secret values from metadata/versions.
- Determine audit history retention needs.
- Revoke upstream credentials where applicable.
- Ensure no copies exist outside the secret manager.

A secret untouched for days will still break old workloads on restart or autoscale.

### 11.3. Certificate Deletion Risks

Certificates serve:
- Ingress/API gateways.
- Service mesh sidecars.
- Mutual TLS clients.
- Webhook endpoints.
- Multiple hostnames/SANs.
- External consumers pinning chains.

Before revoking/deleting, verify certificate inventories, expirations, trust chains, rotation state, and all hostnames/consumers. Deleting keys/certs prematurely breaks handshakes across systems.

### 11.4. DNS and Endpoint References

Short DNS TTLs do not make clients switch instantaneously. Account for:
- Resolver caches.
- App-level DNS caches.
- Connection pools.
- Hardcoded IPs.
- CNAME chains.
- External partner DNS.
- Certificate hostnames.
- Endpoint allowlists.

When keeping an old endpoint as a compatibility alias, assign an owner, expiry, and access policy—never leave unowned aliases forever.

## 12. Shared Resources and Multi-Tenant Deletion

An IDP may run shared PostgreSQL instances, broker clusters, cache clusters, bucket accounts, or networks. When one tenant leaves, isolate **only tenant-scoped resources** belonging to them.

### 12.1. Sharing Layers

| Layer | Example | Risk When Deleted |
| --- | --- | --- |
| Shared platform/control plane | Provisioning controller | Multiple offerings halt |
| Shared cluster/instance | DB server, broker cluster | Multiple tenants suffer outages |
| Logical tenant resource | Database/schema/queue/topic | Other consumers may exist |
| Shared IAM/network | Roles, endpoints, security policies | Multiple apps lose permissions/routes |
| Shared backup/vault/key | Backup repository/KMS key | Multiple datasets lose recoverability |
| Shared bucket/account | Account-level object service | Shared quotas, policies, and data scopes |

### 12.2. Tenant Deletion Is Not Backend Deletion

Suppose `team-a` deletes queue `orders-a` on a shared broker:
- Delete/retire only that tenant-scoped queue once authorized.
- Handle backlogs, DLQs, and retention.
- Revoke `team-a`'s producer/consumer grants.
- Keep the broker cluster running for `team-b` and `team-c`.
- Do not delete shared IAM roles used by other workloads.
- Reconcile chargeback and audits.

### 12.3. Negative Dependency Checks

Before deleting a shared resource or tenant scope, prove:
- Authorized consumers detached or migrated.
- Out-of-scope consumers stay unaffected.
- Tenant A cannot access Tenant B.
- Deleting Tenant A leaves B's resources intact.
- Remaining IAM/ACLs stay accurate.
- Network routes and service bindings were not over-revoked.

Use test resources, policy simulations, or dry-runs. Never run negative tests by deleting real production data.

## 13. External Dependencies and Outside Consumers

A service may serve:
- Partners/vendors.
- Mobile/web clients.
- Customer integrations.
- Webhook subscribers.
- Data export recipients.
- External BI tools.
- CI runners or automation accounts.
- Third-party monitoring/backup tools.

### 13.1. Questions to Ask

- Are there external contracts or SLAs?
- Were endpoints, tokens, certificates, or allowlists issued?
- Do consumers rely on fixed DNS/IPs?
- Must data be exported prior to retirement?
- Do contracts mandate deprecation notices/transition windows?
- Are owners identified on both sides?
- Is access revocation audited?
- Are there uncatalogued consumers?

Never assume an internal platform can terminate external contracts simply because a resource vanished from the internal catalog.

### 13.2. Deprecate Before Deleting

If external parties call an endpoint/API:
- Announce deprecation.
- Gather usage telemetry and identify consumers.
- Publish migration guides and target endpoints.
- Set sunset dates and reminders.
- Provide bounded compatibility aliases/proxies.
- Establish support channels.
- Verify zero traffic at sunset.
- Revoke credentials and delete per approval.

## 14. Risk Scoring and Deletion Decisions

Scoring helps prioritize reviews yet never replaces hard policy gates.

### 14.1. Assessment Factors

- Consumer criticality.
- Data classification and sensitivity.
- Count of downstream dependents.
- Dependency depth and shared failure domains.
- Observation coverage/confidence.
- Lowest consumer cadence.
- Availability of fallbacks/replacements.
- RPO/RTO and restore capability.
- External/contractual obligations.
- Ownership completeness.
- Retention/legal holds.
- Reversibility and delete semantics.

### 14.2. Auxiliary Scoring Example

| Criterion | Example Weight | Score 1–5 |
| --- | ---: | ---: |
| Business criticality | 25% | 1 = low, 5 = very high |
| Data/security sensitivity | 20% | 1 = low, 5 = very high |
| Dependency breadth/depth | 20% | 1 = narrow, 5 = broad |
| Discovery uncertainty | 15% | 1 = strong evidence, 5 = severe gaps |
| Recovery difficulty | 10% | 1 = easy, 5 = hard |
| External obligation | 10% | 1 = none, 5 = strict |

Higher scores warrant deeper review. Weights are illustrative, not a universal formula.

### 14.3. Hard Gates

Even with low scores, block deletion if:
- Accountable data/resource owner is missing.
- Unresolved legal holds/retention exist.
- Unresolved critical dependents remain.
- Shared resource scope is ambiguous.
- Backup/recovery obligations remain unresolved.
- Destinations/replacements remain unverified.
- Approvals expired or plan scope shifted.
- Related incidents/change freezes are active.
- Deletion revokes shared identities/keys/networks.
- Mandatory policies fail.

### 14.4. Decision Outcomes

- **ALLOW_SELF_SERVICE:** small scope, clear dependencies, reversible/low risk, policies pass.
- **REQUIRE_APPROVAL:** medium/high impact, persistent data, or shared dependencies.
- **ASSISTED_DECOMMISSION:** complex, multi-consumer, migration/cutover needed.
- **BLOCKED:** fails hard gate, unknown critical dependency, or missing owner.
- **REVIEW_REQUIRED:** thin evidence requiring further discovery.

Never downgrade `BLOCKED` to a "yellow warning" users can click past to Delete anyway.

~~~mermaid
flowchart TD
    A["Collect dependency evidence"] --> B["Traverse direct and transitive dependents"]
    B --> C["Classify criticality, data, and confidence"]
    C --> D{"Any unresolved hard gate?"}
    D -->|Yes| E["BLOCKED / assisted discovery"]
    D -->|No| F["Build versioned deletion plan"]
    F --> G["Owner confirmations and approvals"]
    G --> H{"Evidence still fresh?"}
    H -->|No| A
    H -->|Yes| I["Eligible for staged decommission"]
~~~

## 15. Pre-Delete Checklist and Dry-Run Plan

### 15.1. What a Dry-Run Should Answer

- Which exact resource will be deleted?
- Is the provider scope an instance, logical DB, bucket, role, or cluster?
- Which downstream dependents were detected?
- Are there scheduled/latent/external consumers?
- Are there data, messages, objects, versions, backups, or holds?
- Which bindings/IAM/network/secrets/DNS are affected?
- Are other shared tenants present?
- Can consumers detach individually?
- What is the decommission sequence?
- Which approvals are missing?
- What remains unobserved by discovery?
- What recovery/rollback options exist?
- Which residual costs/resources persist?
- Who owns each step?

### 15.2. Example Dry-Run Output

~~~text
Deletion plan: del-plan-204
Target: db-orders-shared-01 / logical database orders
Scope: tenant database only

Detected dependents:
  - order-api (production)          HIGH / active
  - billing-worker (production)     HIGH / active
  - nightly-report (scheduled)      MEDIUM / owner confirmation pending
  - analytics-export (CDC)          MEDIUM / lag observed
  - backup-policy reference         RETAINED / data owner review

Shared resources preserved:
  - PostgreSQL cluster pg-shared-01
  - Private endpoint db-shared.internal
  - Shared workload identity issuer

Required actions:
  1. Confirm nightly-report owner
  2. Move CDC/export consumer to approved target
  3. Drain application connections
  4. Verify final backup/retention policy
  5. Obtain data-owner and application-owner approval

Decision: BLOCKED
Reason: scheduled consumer owner not confirmed
~~~

This is illustrative. Dry-runs must surface evidence sources and discovery timestamps; never claim "all dependencies found" when blind spots exist.

### 15.3. Versioned and Expiring Plans

Plans must record:
- Target resource ID and provider identifier.
- Dependency graph snapshot/version.
- Evidence timestamps and confidence.
- Owners/approvals.
- Deletion scope and action list.
- Expected impact and communications.
- Recovery/retention plan.
- Expiration timestamp.
- Plan hash/version.

If new deploys, bindings, queue backlogs, or policy updates occur after the dry-run, re-run the plan. Never treat stale preflight output as permanent permission.

## 16. Principles of Safe Decommissioning

Resources should enter deletion only once dependent consumers are resolved per scope and owner.

### 16.1. Four Principles

1. **Discover before delete:** combine multiple sources and log blind spots.
2. **Detach before destroy:** unbind/migrate consumers incrementally before backend deletion.
3. **Preserve recoverability:** hold backups/data/evidence per policy and establish recovery windows.
4. **Verify after action:** verify both surviving consumers and retired targets.

### 16.2. Conceptual Sequence

~~~mermaid
flowchart TD
    A["Request retirement"] --> B["Discover dependents and owners"]
    B --> C["Impact analysis + dry-run"]
    C --> D{"Hard gates and approvals pass?"}
    D -->|No| X["BLOCKED / assisted review"]
    D -->|Yes| E["Notify owners and prepare replacement"]
    E --> F["Drain / detach consumers"]
    F --> G["Verify no required dependency remains"]
    G --> H["Revoke scoped access and delete target"]
    H --> I["Verify residual data, permissions, and cost"]
    I --> J["Close with audit evidence"]
~~~

This sequence is general. Some incident responses revoke credentials before cutover; other cases migrate consumers first. Adapt exact order to threat models, data semantics, and recovery plans.

### 16.3. Avoid Ambiguous Delete Buttons

Portals should state exact actions:
- Detach one application binding.
- Retire one logical database/schema.
- Delete one tenant queue.
- Remove one bucket after retention review.
- Revoke one workload identity.
- Delete one dedicated cluster.
- Retire an entire shared offering.

Display scope clearly before confirmation. Never let "Delete service" silently wipe shared clusters/accounts/networks.

## 17. Preflight API and Deletion Plans

### 17.1. Dry-Run API

Reference request:

~~~http
POST /v1/resources/db-orders-01/deletion-plans
Authorization: Bearer <trusted-user-token>
Idempotency-Key: preflight-db-orders-01-2026-12
Content-Type: application/json

{
  "scope": "logical-database",
  "reason": "Application retirement",
  "requestedByTeam": "team-orders",
  "includeDependents": true,
  "includeDataLifecycle": true
}
~~~

The server must authenticate requester and resource ownership, query the dependency graph, provider metadata, IAM, retention, and telemetry within permitted scope.

Response returns plan ID and async state:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/deletion-plans/del-204
Content-Type: application/json

{
  "planId": "del-204",
  "state": "DISCOVERING",
  "targetResourceId": "db-orders-01",
  "planVersion": 1,
  "statusUrl": "/v1/deletion-plans/del-204"
}
~~~

### 17.2. Deletion Plan Response

~~~json
{
  "planId": "del-204",
  "planVersion": 1,
  "target": {
    "resourceId": "db-orders-01",
    "providerScope": "logical-database",
    "ownerTeam": "team-orders"
  },
  "dependencies": [
    {
      "consumer": "order-api",
      "type": "database-client",
      "environment": "production",
      "criticality": "high",
      "evidence": ["catalog-binding", "connection-metrics"],
      "ownerConfirmation": "pending"
    },
    {
      "consumer": "nightly-report",
      "type": "scheduled-query",
      "criticality": "medium",
      "evidence": ["scheduler-manifest"],
      "ownerConfirmation": "pending"
    }
  ],
  "dataLifecycle": {
    "backupRetentionReview": "required",
    "legalHold": "unknown"
  },
  "decision": "BLOCKED",
  "blockers": [
    "DEPENDENT_OWNER_CONFIRMATION_PENDING",
    "DATA_HOLD_STATUS_UNKNOWN"
  ]
}
~~~

Never leak secrets, raw data, or unauthorized dependency metadata to callers lacking view rights. Example fields illustrate structure only.

### 17.3. Evidence Freshness

Deletion plans should capture:
- Discovery snapshot timestamp.
- Evidence sources and observation window.
- Last observed activity.
- Confidence.
- Owner confirmations.
- Dependency graph version.
- Resource/provider version.
- Policy version.
- Approval expiration.
- Plan hash/version.

If deployments, bindings, queue backlogs, or policies update post-dry-run, re-run the plan. Never treat old preflight outputs as perpetual permission.

### 17.4. A Plan Is Not a Delete Command

Dry-runs only analyze and propose actions; they never detach, revoke, or delete. Only an approved execution referencing the exact plan version initiates mutations.

## 18. Approval Gates and Authorization

### 18.1. Mandatory Gates

| Gate | Requirement |
| --- | --- |
| Resource ownership | Requester holds rights on resource/scope |
| Dependency resolution | Critical dependents detached, migrated, or approved |
| Data governance | Retention/legal holds/data classification resolved |
| Shared resource scope | No accidental deletion of shared backends/tenants |
| Security | IAM, keys, secrets, certificates, and networking reviewed |
| Recovery | Backup/restore evidence and recovery windows clear |
| Change management | Change windows/incident freezes checked |
| Receiving owner | Replacement/target accepted if applicable |
| Cost | Billing/residual owners clear |
| Final delete | Authorized approver and valid plan |

### 18.2. Risk-Based Approvals

- Dev resources with synthetic data, clear owners, and zero dependents: eligible for self-service.
- Dedicated production resources: require owner, data/retention review, and change approval.
- Shared clusters/accounts/keys/networks: require platform owner and impacted owners.
- Resources with legal holds or external contracts: block until authorized resolution.
- Unknown critical dependencies: assisted discovery; disallow user self-bypass.

### 18.3. Approvals Must Bind to Exact Plans

Approval records bind:
- Plan ID/version/hash.
- Resource ID and deletion scope.
- Dependency snapshot.
- Data/retention decision.
- Authorized actions.
- Approver identity and timestamp.
- Expiration.
- Conditions/compensating controls.

Changing scope from logical DB to whole cluster invalidates prior approvals.

### 18.4. Never Use a Checkbox as Sole Evidence

An "I confirm no dependencies" checkbox does not prove a developer checked external consumers, scheduled jobs, or data retention. Combine server-side evidence with policy-governed owner approvals. User attestation supplements—never replaces—trusted data sources.

## 19. Lifecycle State Machine for Decommissioning

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DISCOVERING
    DISCOVERING --> IMPACT_REVIEW
    IMPACT_REVIEW --> BLOCKED
    IMPACT_REVIEW --> WAITING_APPROVAL
    WAITING_APPROVAL --> APPROVED
    WAITING_APPROVAL --> REJECTED
    APPROVED --> RETIRING
    RETIRING --> DRAINING
    DRAINING --> DETACHING
    DETACHING --> VERIFYING_DEPENDENCIES
    VERIFYING_DEPENDENCIES --> BLOCKED
    VERIFYING_DEPENDENCIES --> READY_TO_DELETE
    READY_TO_DELETE --> DELETING
    DELETING --> VERIFYING_DELETION
    VERIFYING_DELETION --> COMPLETED
    VERIFYING_DELETION --> PARTIAL
    BLOCKED --> DISCOVERING
    PARTIAL --> RECONCILING
    RECONCILING --> VERIFYING_DELETION
    COMPLETED --> [*]
    REJECTED --> [*]
~~~

### 19.1. Operation State Differs from Resource State

Track separately:
- Decommission operation state.
- Resource provider state.
- Dependency resolution state.
- Approval state.
- Data retention/backup state.
- Access revocation state.
- Cost cleanup state.
- Owner/handover state.

An operation can read `FAILED` while the resource still exists and serves workloads. Never infer deletion completed from an operation timeout.

### 19.2. Explainable States

| State | Meaning | Next Action |
| --- | --- | --- |
| DISCOVERING | Gathering dependencies | Wait for inventory or address blind spots |
| IMPACT_REVIEW | Assessing blast radius | Confirm owners/risks |
| BLOCKED | Hard gate unmet | Add evidence or remediate |
| WAITING_APPROVAL | Awaiting authorized decision | Approve/reject/expire |
| RETIRING | Blocking new usage | Prepare replacements |
| DRAINING | Halting new work and finishing in-flight | Wait for drain criteria |
| DETACHING | Unbinding consumers | Verify per consumer |
| READY_TO_DELETE | Dependencies resolved | Final approval |
| DELETING | Provider operation running | Track actual provider state |
| VERIFYING_DELETION | Inspecting aftermath | Check resource/consumers/residuals |
| PARTIAL | Some steps finished, some failed | Reconcile, avoid blind retries |
| COMPLETED | Decommission verified | Audit and close request |

## 20. Staged Execution: Retire, Drain, Detach, Revoke, Delete

### 20.1. Retire First

When marked `RETIRING`:
- Block new bindings/consumers per policy.
- Do not abruptly sever existing traffic.
- Surface owners and deadlines.
- Notify consumers.
- Allow completing migrations/decommission plans.
- Watch for new dependencies appearing post-snapshot.

### 20.2. Drain and Detach

By resource type:
- Stop producers, then drain consumers.
- Wait for in-flight transactions.
- Shift read/write traffic to replacements.
- Unbind apps from the resource.
- Migrate scheduled jobs.
- Repoint exports/replication.
- Confirm zero active sessions or pending tasks.

### 20.3. Revoke Access at the Right Time

Once consumers migrate:
- Revoke dedicated roles/grants of legacy consumers.
- Rotate or revoke credentials per plan.
- Delete old bindings/secret references.
- Retain operator permissions needed for backups/retention if policy requires.
- Never revoke shared roles/keys used by other consumers.

### 20.4. Delete and Verify

Delete only when:
- Required dependencies are resolved.
- Scope and approvals remain valid.
- Retention/backups/holds are settled.
- Zero active workloads depend on the resource.
- Provider deletion semantics are understood.
- Recovery paths/evidence are preserved.

Post-deletion, check actual provider state, residual copies, IAM/network refs, billing, and dependent health.

## 21. Draining and Cutover for Live Workloads

### 21.1. Databases

- Identify running transactions and connection pools.
- Block new writes per change plan.
- Wait for in-flight transactions to finish or handle timeouts.
- Capture a final backup/checkpoint if policy mandates.
- Switch app bindings to target.
- Verify reads/writes, schemas, and business invariants.
- Set source read-only if keeping a rollback window.
- Retire/delete only post-approval.

Never kill sessions or drop databases without assessing committing transactions.

### 21.2. Queues/Event Streams

- Pause/redirect producers.
- Watch queue depth and consumer lag.
- Handle retries/DLQs per owner approval.
- Record offsets/checkpoints and retention.
- Switch consumer groups/topic subscriptions.
- Test event publish/consume and idempotency.
- Confirm zero lingering consumer replays or audits.
- Retain streams/archives per data policy.

Never purge backlogs just to speed up deletion.

### 21.3. Object Storage

- Pause writers or redirect uploads.
- Copy/verify current and noncurrent versions per scope.
- Update database references, CDNs, and presigned URL issuers.
- Wait out URL/client compatibility windows if needed.
- Check retention, legal holds, object locks, and lifecycles.
- Verify target access and checksums.
- Retire source post-owner approval.

### 21.4. Caches

- Identify rebuildable state.
- Switch readers/writers and key namespaces.
- Throttle warm-up load.
- Verify session/lock/idempotency dependencies.
- Watch source DB load and cache hit rates.
- Invalidate/delete strictly within tenant scope.

## 22. Decommissioning Identities, Secrets, Certificates, and Networking

### 22.1. IAM Roles/Service Accounts

Before deleting:
- Find principals/workloads assuming the role.
- Check trust policies and cross-account usage.
- Check automation/controllers and break-glass access.
- Inspect last-used metrics over a long-enough window.
- Move consumers to new identities first.
- Revoke legacy grants on schedule.
- Verify negative access and positive access for surviving workloads.

A role named after one service might be reused by another deployment or automation; never rely solely on naming conventions.

### 22.2. Secrets and Credentials

- Locate all secret references, mounts, and CI/CD uses.
- Determine whether credentials exist at upstream providers.
- Rotate/revoke in sequence to prevent lockouts.
- Clean references from runtime manifests and rollback versions.
- Retain metadata/audits per retention.
- Never log or export secret values in deletion reports.

### 22.3. Certificates

- Inventory hostnames/SANs, ingresses, mTLS clients, and trust chains.
- Check rotation/replacement certs.
- Switch endpoints before revoking old certs.
- Confirm external clients do not pin old certs.
- Delete private keys/certs per policy while keeping required audits.

### 22.4. DNS/Networking

- Identify all records/aliases/zone consumers.
- Check TTLs, resolver/app caches, and hardcoded endpoints.
- Adjust routes/private endpoints/firewall rules within scope.
- Keep expiring aliases if compatibility requires.
- Verify zero traffic still hits old endpoints.
- Never delete shared subnets/security groups/route tables just because one app retires.

## 23. Deletion in Shared Services and Tenant Isolation

### 23.1. Scope Actions Before Executing

Requests may target:
- Logical databases/schemas.
- Queues/topics.
- Cache namespaces/keyspaces.
- Buckets/prefixes.
- Workload bindings.
- Dedicated instances.
- Shared clusters/accounts/networks.
- Platform controllers/provider integrations.

UIs must display exact scope and blast radius. If a tenant request targets a shared backend, policies must block or route to an assisted path.

### 23.2. Tenant-Scoped Deletion

Suppose `team-a` leaves a shared broker:
1. Identify queues/topics owned by `tenant-a`.
2. Locate producers/consumers and owners.
3. Drain or handle backlogs/DLQs.
4. Revoke `tenant-a`'s ACLs.
5. Verify `tenant-b` and `tenant-c` still publish/consume.
6. Delete `tenant-a`'s logical resources.
7. Keep the broker cluster, shared networking, and shared operators alive.
8. Update chargeback and audits.

### 23.3. Shared Keys and Backup Vaults

One KMS key or backup vault may protect multiple tenants. Deleting a key/vault ruins recoverability even while primary resources keep running.

Check:
- Key references and encrypted objects/snapshots.
- Rotation/alias dependencies.
- Cross-account grants.
- Backup/restore requirements.
- Retention/holds.
- Consumers using shared encryption profiles.

## 24. Observability and Post-Decommission Verification

### 24.1. Signals to Watch

- Dependency discovery coverage and confidence.
- Active connections/requests/consumers.
- Queue depth, lag, DLQs.
- Scheduled job outcomes.
- IAM assume-role and access-denied spikes.
- DNS failures, TLS handshake errors.
- Object 404/403s, storage and version counts.
- Database connection/query errors.
- Downstream application SLOs.
- Residual resources, backups, keys, and costs.

### 24.2. Positive and Negative Verification

**Positive verification:** surviving consumers continue operating normally after detach/delete.

**Negative verification:** retired consumers can no longer reach the resource or use revoked credentials.

Verify both:
- App A switched to the new DB and test transactions pass.
- App A's old role gets denied.
- App B still connects to the shared DB.
- Tenant A's queue deleted while Tenant B still consumes.
- Source bucket blocks writes; target serves objects accurately.
- Old DNS stops receiving valid consumer traffic.

Never run destructive production tests to prove denials. Use test identities, policy simulations, staging, or safe probes.

### 24.3. Observe Long Enough Post-Delete

Certain breakages surface only when:
- Scheduled batches hit run time.
- Tokens/certificates expire.
- Autoscaling spins up new pods.
- Consumers replay messages.
- Backup/restore drills run.
- Partners fire webhooks.
- Monthly/quarterly reports run.

Match verification windows to workload cadence and risk. One healthy day does not guarantee monthly jobs survived unscathed.

## 25. Partial Failures and Reconciliation

### 25.1. Failure Modes

- New dependencies appear after the dry-run.
- Owners deny approval after a resource enters `RETIRING`.
- Draining stalls because consumers stop acking.
- One binding detaches while another fails.
- IAM revocation succeeds while provider delete times out.
- Provider times out even though deletion succeeded.
- Backup/retention review uncovers a legal hold.
- Another shared tenant suffers unexpected disruption.
- Clients keep old DNS/endpoints cached.
- Cost cleanup stalls because snapshots remain.

### 25.2. Reconciliation Procedure

1. Read operation ID, plan version, and step checkpoints.
2. Query actual resource/provider state.
3. Query current dependency graph and bindings.
4. Identify which actions truly committed.
5. Preserve resources/data needed for recovery.
6. Retry only idempotent, state-checked steps.
7. Re-run impact analysis if graph or scope shifted.
8. Re-open approvals if plan version changed.
9. Check positive/negative consumer behavior.
10. Audit and inform owners of partial state.

### 25.3. Never Auto-Proceed Past New Blockers

If a new consumer surfaces or an owner reports ongoing usage, pause/block for review. Never implement logic saying "approval was already granted, so delete anyway" when fresh evidence alters the blast radius.

## 26. Communications, RACI, and Support

### 26.1. Stakeholder Communications

Notices should state:
- Resource/scope retiring.
- Rationale and timeline.
- Affected consumers/teams scoped by permissions.
- Actions required from owners.
- Cutover/drain windows.
- Expected impact and fallbacks.
- Approval/support routes.
- Deadlines/retention/deletion behavior.
- Final completion outcome.

Never expose dependency metadata or team data to unauthorized viewers.

### 26.2. Reference RACI

| Activity | Requesting App Owner | Dependent App Owner | Platform Owner | Data/Security Owner | SRE/Provider |
| --- | --- | --- | --- | --- | --- |
| Request retirement | R | I | C | C | I |
| Discover dependencies | C | C | A/R | C | R |
| Confirm consumer impact | C | A/R | C | C | I |
| Approve data/retention | C | I | C | A/R | C |
| Approve shared resource delete | C | C | A/R | C | C |
| Drain/detach consumers | R | A/R | C | I | C |
| Execute provider delete | I | I | A | C | R |
| Verify surviving services | C | A/R | R | C | R |
| Cleanup and audit | C | I | A/R | C | R |

Tailor RACI to your org; assign one clear accountable owner per decision.

### 26.3. Escalation When Owners Are Unresponsive

Never auto-delete critical resources because nobody answered. Instead:
- Escalate to team managers/service owners.
- Hold the resource in `RETIRING/DELETE_BLOCKED`.
- Pause new binding creation.
- Bound costs/capacity per policy without breaking workloads.
- Set review deadlines and record audits.
- Use governance channels to assign ownership.

## 27. Recovery and Rollback When Deletion Causes Impact

### 27.1. Is Deletion Reversible?

| Resource/Action | Recoverability |
| --- | --- |
| Unbind app | Usually rebindable while resource exists |
| Disable consumer | Re-enableable, yet inspect message backlog |
| Revoke credential | Can mint/rotate new credential; cannot restore old secret |
| Remove DNS record | Re-creatable, yet caches/TTLs delay recovery |
| Delete logical DB | Restorable if valid backups/retention exist |
| Delete queue | Messages may be lost without archives/replay |
| Delete bucket | Depends on versioning, retention, backups, and provider |
| Delete KMS key | Encrypted data may become permanently unreadable |
| Delete shared cluster | Recovery complex, slow, and risks data loss |

### 27.2. Recovery Plans Must Exist Pre-Delete

- Recovery point/backup references.
- Owner authorized to request restores.
- Estimated recovery duration/cost.
- IAM/networking/keys needed to restore.
- Data validation and app smoke tests.
- Communications and incident command.
- Irreversible conditions.
- Retention windows and deadlines.

Never assume a snapshot suffices without checking keys, restore paths, and compatibility.

### 27.3. If Deleted by Mistake

1. Halt further cleanup immediately.
2. Declare an incident and identify resource/provider scope.
3. Preserve logs/audits/evidence.
4. Check backup/version/recovery options.
5. Contact owners and support routes.
6. Restore into a safe environment per approval.
7. Restore identities/networking/bindings.
8. Verify data/application behavior.
9. Reconcile downstream effects.
10. Post-incident, tighten guardrails and review deletion plans.

## 28. Retention, Residual Resources, and Cost Cleanup

### 28.1. Residual Inventory

Inspect:
- Snapshots/backups.
- Object versions/delete markers.
- Queue archives/DLQs.
- CDC/replication slots.
- Staging/export files.
- Recovery instances.
- IAM roles, secrets, certificates.
- DNS aliases, endpoints, firewall rules.
- Monitoring agents/dashboards.
- Provider reservations and billing tags.

### 28.2. Retention and Legal Holds

- Data owners decide what data persists.
- Backup retention can differ from primary resource TTL.
- Legal holds block routine deletions.
- Audit logs keep separate retention.
- Destroying keys can make backups unreadable.
- Cross-region copies follow residency policy.
- Deletion evidence logs remaining copies and why.

Never delete backups/objects solely to save costs until authorized owners clear retention/holds.

### 28.3. Cost Closure

Complete decommissioning requires:
- Updating billing/cost-center owners.
- Attributing residual backup costs to owners.
- Setting expirations on temporary resources.
- Inventorying orphaned resources.
- Reviewing reservations/commitments.
- Measuring realized savings after billing cycles settle.

Never claim full cost savings immediately on instance deletion while snapshots and network charges keep accruing.

## 29. Case Study: Deleting a Shared PostgreSQL Database Without Disrupting Peers

**Hypothetical context:** Hai Dang Company's IDP offers shared PostgreSQL for dev and legacy workloads. `team-orders` wants to delete logical database `orders-old` after migrating to a dedicated instance. The shared cluster still serves `team-billing` and `team-reporting`.

Initial inventory:
- `order-api` reads/writes `orders-old`.
- `billing-worker` queries a reconciliation view.
- `monthly-report` runs on the first of each month.
- `analytics-export` consumes CDC.
- A DR runbook includes a DB verification step.
- A shared broker receives events post-order commit.
- Backup policy snapshots the whole instance.

### 29.1. Pre-Delete Analysis

| Dependency | Evidence | Owner | Action |
| --- | --- | --- | --- |
| order-api | Active connections + binding | team-orders | Migrate target and verify |
| billing-worker | Query/audit logs | team-billing | Move read contract or confirm retirement |
| monthly-report | Scheduler manifest | finance-data | Wait for cycle/controlled test |
| analytics-export | CDC subscription | data-platform | Switch checkpoint/consumer |
| DR runbook | Recovery procedure | SRE | Update and rehearse |
| Shared cluster | Resource graph | platform-data | Preserve untouched |
| Instance backups | Backup inventory | data owner | Retain per retention policy |

### 29.2. Procedure

1. Create deletion plan targeting **logical database** `orders-old`, not the cluster.
2. Discover bindings, DB sessions, grants, CDC, jobs, backups, and DR.
3. Request owner confirmations from `team-orders`, `team-billing`, `finance-data`, `data-platform`, and SRE.
4. Switch `order-api` to dedicated target and verify transactions.
5. Move `billing-worker` to approved read view/API or confirm unneeded.
6. Switch `analytics-export` checkpoint; watch CDC lag.
7. Run `monthly-report` in a test window or await owner cycle sign-off.
8. Update DR runbooks and restore references.
9. Set DB read-only/drain connections during change window.
10. Verify zero required consumers remain; take final approval.
11. Drop logical database per provider/engine semantics.
12. Keep shared cluster and peer tenants running smoothly.
13. Retain snapshots/backups per policy; never delete instance-level backups holding other tenants' data.
14. Verify app health, reports, billing, CDC, IAM, and residual costs.

### 29.3. A Blocker Scenario

Discovery reveals `monthly-report` lacks an owner confirmation and runs only monthly. Despite 20 days of zero queries, the plan stays **BLOCKED**. Platform finds the `finance-data` owner via scheduler/catalog, runs a controlled target test, and updates evidence.

Never bypass blockers using "no connections in last 20 days."

### 29.4. Closure Criteria

Decommission reaches `COMPLETED` only when:
- `order-api` and billing/reporting dependencies are resolved.
- CDC/DR paths migrated or retired with approval.
- Shared cluster and peer tenants remain healthy.
- Backups/retention and legal holds resolved.
- Logical database deleted at exact scope.
- Audits and cost owners updated.
- Zero legacy consumer credentials/bindings linger.
- Owner sign-offs archived.

## 30. Metrics and Scorecards for Deletion Safety

### 30.1. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| Dependency discovery coverage | Share of resources with complete inventory and owner/evidence |
| Unknown dependency rate | Share of dependencies missing owner/usage clarity |
| Dry-run blocker rate | Share of plans blocked by policy/evidence |
| Owner confirmation lead time | Time to collect owner sign-offs |
| Decommission completion rate | Share of operations ending verified |
| Deletion-caused incident rate | Incidents rooted in delete/decommission |
| Dependent service SLO impact | Count/duration of downstream disruptions |
| Rollback/recovery rate | Share requiring post-delete restoration |
| Residual resource count | Leftover backups/roles/staging |
| Orphaned resource age | Age of unowned resources |
| Manual toil | Manual handoffs and steps |
| Cost closure time | Time to close residual billing |
| False-positive blocker rate | Plans wrongly blocked by stale graphs |
| False-negative dependency rate | Missed dependencies |

### 30.2. Metric Segmentation

Segment by:
- Resource type.
- Shared vs. dedicated.
- Environment/criticality.
- Delete scope: binding/logical resource/instance/cluster/account.
- Dependency type.
- Discovery source/confidence.
- Self-service vs. assisted.
- Owner response time.
- Reversible vs. irreversible actions.
- Provider/account/region.

High decommission success alongside rising post-delete incidents means guardrails are too weak.

### 30.3. Never Optimize Raw Deletion Counts

Deleting more resources is not a product win if safety breaks. IDP value comes from retiring the right resources faster with understood impact and solid evidence.

## 31. Anti-Patterns in Pre-Deletion Dependency Checks

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| Deleting after 24h of zero traffic | Misses batch/DR/external consumers | Observation windows matching workload cadence |
| Relying solely on catalog bindings | Misses manual configs and external refs | Combine telemetry, configs, schedulers, owners |
| Deleting everything sharing an app tag on app delete | Wipes shared dependencies | Scope by resource ownership and dependency graph |
| Treating user-typed owner tags as authoritative | Wrong-owner deletions | Verify via catalog/IAM/governance |
| Not querying downstream dependents | Disrupts consumers | Traverse reverse dependency graphs |
| Skipping transitive dependencies | Downstream analytics/reporting breaks | Multi-hop impact analysis |
| Deleting shared clusters when one tenant retires | Multi-app outages | Tenant-scoped deletions |
| Deleting IAM roles by name | Other workloads lose access | Principal/assume-role inventory |
| Deleting secrets without checking restart paths | Autoscale/redeploy failures | Reference inventory and staged revocations |
| Deleting certificates before rotation completes | TLS outages | SAN/consumer inventory and rotation |
| Deleting DNS ignoring caches | Clients keep hitting old endpoints | TTL/connection/cache transitions |
| Purging queues to delete faster | Message loss | Drain, archive, DLQ owner approvals |
| Deleting buckets without checking object versions | Lost data/retention evidence | Version, hold, lifecycle inventories |
| Ignoring backup/restore dependencies | Broken recovery | Backup/vault/key dependency graphs |
| Dry-runs lacking expirations | Stale approvals applied to new states | Versioned plans and freshness checks |
| Blanket approvals across scopes | Unauthorized scope expansion | Approvals bound to plan hashes/versions |
| Using checkboxes instead of discovery | Bypasses hard gates | Server-side evidence and owner reviews |
| Immediately retrying timed-out deletes | Duplicate destructive actions | Reconcile actual provider state |
| Treating operation SUCCESS as total cleanup | Residual data/costs persist | Verify provider, backups, IAM, and billing |
| Dropping source inside rollback windows | Hard post-cutover recovery | Recovery-aware retention plans |
| Deleting sources before moving scheduled jobs | Next batch cycle fails | Scheduler inventories and owner sign-offs |
| Not notifying dependent owners | Nobody prepares fallbacks | Change communications |
| Deleting shared keys | Backups/objects become unreadable | KMS key reference inventory |
| Decommissioning only via owner tags | Alerts/secrets/billing stay on old teams | Handover and access verification |
| Not tracking false negatives | Repeats missed-dependency outages | Post-incident graph corrections |

## 32. Practice Exercise: Evaluating a Deletion Plan with Shared Dependencies

**Hypothetical context:** A company has 20 application teams. Its IDP provides shared PostgreSQL, a shared broker, caches, object storage, workload identities, and private networking. `team-media` wants to retire an old upload service and its resources created two years ago.

Initial inventory:
- Media API shows zero requests for 10 days.
- A scheduled export runs on the last day of each month.
- Billing service reads `media_asset` table for reconciliation.
- One queue holds a backlog of 4,200 messages and 18 DLQ messages.
- Bucket holds 1.2 million objects with versioning and retention.
- One IAM role is assumed by 3 deployments.
- A certificate carries SANs for both the old endpoint and another webhook.
- A private DNS alias is used by a partner.
- One batch job owner is unknown.
- Shared DB instance snapshots contain other teams' data.

### 32.1. Tasks

1. Draw a dependency graph including direct and transitive dependencies.
2. Classify runtime, scheduled, event-driven, external, security, and recovery dependencies.
3. Choose an observation window matching the monthly export.
4. List evidence to pull from catalog, deployments, schedulers, IAM, DNS, certificates, and telemetry.
5. Distinguish deletable scope from shared resources to preserve.
6. Build an impact matrix across criticality, confidence, and reversibility.
7. Design a deletion plan/dry-run response listing concrete blockers.
8. Identify required approvals from data owners, billing, partner owners, and platform.
9. Sequence retire, drain, detach, revoke, and delete steps.
10. Handle the 4,200 backlog messages and 18 DLQ messages; state owners and retention decisions.
11. Transition or retire bucket data verifying object versions, URLs, and legal holds.
12. Split IAM roles without disrupting the two surviving deployments.
13. Rotate certificates/DNS aliases over compatibility windows.
14. Write state machine and partial-failure/provider-timeout handling.
15. Define positive/negative post-delete tests.
16. Define recovery paths and residual costs.
17. Propose 8 metrics and 6 guardrails.

### 32.2. Solution Hints

- **Do not delete now:** 10 quiet days never cover a monthly export.
- **Billing dependency:** requires owner sign-off to move the read contract or retire.
- **Queues:** backlogs/DLQs need approved drain/replay/archive/purge decisions.
- **Buckets:** inventory object versions/retention/URLs; retiring an app never erases data obligations.
- **IAM:** split roles across the 3 deployments; revoke the old principal only post-verification.
- **Certificates/DNS:** SANs and partner aliases widen scope beyond the upload service.
- **Shared DB backups:** never delete instance-level snapshots holding peer tenants' data.
- **Unknown batch owner:** remains a blocker until an accountable owner is found or governance decides.
- **Completion:** prove surviving services stay healthy, old endpoints reject retired consumers, and residual resources carry owners/expirations.

## 33. Pre-Deletion Checklist

| Question | Required Evidence |
| --- | --- |
| Are resource ID and provider scope exact? | Instance/logical resource/tenant/account |
| Is requester authorized on scope? | IAM/catalog authorization |
| Are resource owner and data owner clear? | Owner records and authority |
| Were downstream dependencies discovered? | Graph, bindings, configs, telemetry |
| Are transitive dependencies covered? | Multi-hop impact paths |
| Were scheduled/batch/DR jobs checked? | Schedulers, runbooks, owner confirmations |
| Were external consumers/contracts checked? | Partner/API/URL inventories |
| Is the observation window long enough? | Workload cadence and telemetry retention |
| Are confidence/blind spots logged? | Evidence sources, timestamps, uncertainty |
| Is shared resource scope defined? | Tenant boundaries and backend ownership |
| Are database dependencies resolved? | Sessions, views, CDC, replicas, backups |
| Are queue/stream backlogs/DLQs resolved? | Owner decisions, offsets, replay |
| Are object versions/retention/URLs resolved? | Inventories, legal holds, lifecycles |
| Were cache/session/lock semantics checked? | Rebuild/fallback tests |
| Does the IAM role have other consumers? | Assume-role/principal inventories |
| Were secret references and restart paths checked? | Secret refs and deployment histories |
| Were certificate SANs/clients checked? | Certificate inventories/rotation |
| Were DNS/network references checked? | Resolvers, routes, endpoints, aliases |
| Were backup/vault/key dependencies checked? | Restore/retention/KMS references |
| Is a recovery/rollback plan real? | Tested recovery paths and owners |
| Do hard policy gates pass? | Data, security, compliance, change |
| Are dry-runs versioned/expiring? | Plan hashes, graph snapshots, evidence age |
| Do approvals bind to exact plans/scopes? | Approvers, timestamps, expirations |
| Were consumers notified? | Communication records |
| Did drain/detach finish? | Per-consumer status |
| Do positive tests on surviving services pass? | Smoke/SLO checks |
| Do negative tests on old access pass? | Policy simulations/test identities |
| Was provider deletion verified? | Actual provider state |
| Do residual backups/data have owners? | Retention, legal holds, expirations |
| Were temporary credentials revoked? | IAM/secret audits |
| Are cost owners and residual charges clear? | Billing tags/FinOps reports |
| Is audit evidence archived? | Operations, approvals, outcomes |
| Is there a post-decommission observation window? | Scheduled job/partner/DR monitoring |
| Are all required owner sign-offs collected? | App, data, platform, dependent owners |

## 34. Key Takeaways

- **Zero traffic never proves zero dependencies.** Scheduled jobs, DR, replays, external consumers, and latent credentials activate periodically.
- Dependency graphs must record nodes, edges, directions, owners, evidence, freshness, and confidence; walk downstream dependents and transitive impact before deleting.
- Catalog bindings are just one source; reconcile against deployments/configs, IAM, networks, DNS, secrets, certificates, telemetry, schedulers, and owner confirmations.
- Separate **unused, unbound, retired, decommission-ready, deleted, and verified decommissioned**. One state never proves the next.
- Delete at exact scope: logical databases/queues/bucket prefixes/tenant resources differ from shared clusters/accounts/networks/keys.
- Data, backups, retention, legal holds, and recovery follow independent lifecycles; deleting compute never erases every copy.
- Pre-delete dry-runs must list dependents, impact, blind spots, approvals, action order, recovery, and residual costs; plans need versioning, expiration, and freshness.
- **Retire, drain, detach, revoke, delete, and verify** are distinct steps. Move workloads before deleting backends, revoke scoped rights, and check surviving consumers.
- IAM, secrets, certificates, DNS, networks, KMS, and backup vaults can be shared dependencies; never delete by name or tag alone.
- Deletion APIs require server-side authorization, idempotency, operation states, auditing, reconciliation, and partial-failure handling.
- Shared resource deletions must protect surviving tenants via positive/negative checks and tenant-scoped actions.
- Recovery plans belong before irreversible steps; recreating an empty resource never restores lost messages, keys, data, or external state.
- Measure discovery coverage, unknown dependencies, deletion-caused incidents, owner responsiveness, residual resources, cost closure, and downstream SLO impacts.
- A mature IDP empowers developers to **understand impact, get the right approvals, unwind every dependency, and prove zero disruption to peer services**.

**Self-check question:** A database shows zero connections for 14 days and zero catalog bindings, yet still has backups, a monthly batch job, and an IAM role assumed by two other workloads. What state should the deletion plan stay in, which evidence/approvals must be gathered, and in what order may decommissioning proceed?
