# Catalog Has Wrong Owners or Displays Stale Source State

> **Chapter:** Pitfalls and Incidents  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) helps developers create services, provision resources, and deploy via a service catalog, templates, self-service APIs, policy guardrails, and golden paths. The catalog is the context layer used to find services, identify owners, understand dependencies, inspect operational state, and trigger workflows. If the catalog assigns the wrong owner or presents stale state as though it were current, the platform can route incidents to the wrong team, grant permissions to the wrong group, deploy to the wrong environment, or miss resources modified at the provider.

## 1. Symptoms: The Catalog Says One Thing, Reality Says Another

A service `invoice-api` moved from the Payments team to the Billing team after a reorganization. The repository `CODEOWNERS` changed and the on-call group changed, yet the catalog still displays Payments as the owner. When an incident occurs, alerts go to the old team. Another developer sees a database marked `Ready` in the catalog and proceeds to deploy, while the provider has already placed the resource into maintenance.

Common manifestations:

- Service owner no longer exists or is no longer accountable.
- The catalog shows the previous team after a service handoff.
- Repository, cloud resources, Kubernetes namespace, and catalog show different owners.
- The catalog reports `Ready` even though the provider deleted, suspended, or modified the resource.
- The catalog reports `Healthy` even though the latest health check is overdue.
- Dependency lists miss new resources or retain retired dependencies.
- Approvals route to a team that no longer holds authority.
- Access policies rely on stale owner/team membership.
- Search and dashboards direct users to obsolete endpoints or runbooks.
- Nobody knows which data is authoritative or who may fix conflicting sources.

This is not merely a display bug. The catalog participates in authorization, routing, incident response, cost allocation, and lifecycle decisions. Wrong metadata can become a platform control-plane failure.

**The catalog must surface the data source, update timestamp, confidence level, and owner of each attribute.** Stale state must never be presented as verified current state.

## 2. The Catalog Is Control-Plane Metadata, Not Just a Service List

A service catalog aggregates entities and relationships that help the platform understand internal systems. A useful catalog may contain:

- Services, applications, components, and systems/domains.
- Teams, individual contacts, on-call schedules, and escalations.
- Repositories, artifacts, deployments, and runtime workloads.
- Cloud accounts/projects, clusters, namespaces, and resources.
- Databases, queues, APIs, networks, and secret references.
- Environments, lifecycles, criticality, and data classification.
- SLOs, dashboards, alerts, runbooks, and incident references.
- Template versions, capability profiles, and operation history.

### The Catalog Supports Multiple Decisions

| Use Case | Metadata Used |
|---|---|
| Service discovery | Name, description, tags, domain |
| Ownership routing | Owner team, on-call, escalation |
| Authorization | Owner, tenant, environment, resource scope |
| Provisioning | Runtime profile, dependencies, capabilities |
| Incident response | Service map, dependencies, runbooks, contacts |
| Cost allocation | Team, cost center, resource references |
| Governance | Lifecycle, data class, criticality, exceptions |
| Retirement | Consumers, resources, owner, retention |

Wrong catalog data affects multiple workflows simultaneously. Metadata must therefore be managed as a data product with schemas, authority, freshness, and reconciliation.

## 3. Distinguishing Source of Truth, Catalog Projection, and Observed State

A common mistake is treating the catalog as the sole source of truth for every attribute. In practice, each domain may have a different authoritative system.

| Data | Potentially Authoritative Source | What the Catalog Should Do |
|---|---|---|
| Team membership | Identity provider / HRIS | Store references and projection |
| Service ownership | Service registry or ownership workflow | Display owner and provenance |
| Repository permissions | Git provider | Sync observed access |
| Deployment status | Deployment controller/provider | Display conditions and last observed |
| Cloud resource state | Cloud API/inventory | Store resource reference and observation |
| Kubernetes workload health | Cluster/controller/health observer | Aggregate timestamped conditions |
| On-call schedule | Paging/on-call system | Link and cache with TTL |
| Data classification | Data governance registry | Enforce policies per authoritative classification |
| Cost | Billing provider | Display data period and ingest time |

### Not Being Source of Truth Does Not Make the Catalog Useless

The catalog is a projection that joins data across sources to provide a unified view. However, each field must know which source holds authority. The catalog must not silently overwrite team membership or provider status with user-entered values.

### Desired and Observed Are Different Kinds of Information

Desired state describes what the platform or owner wants. Observed state describes what the provider/observer actually sees at a point in time. The catalog should retain both where meaningful, along with conditions and timestamps. Never infer observed `Ready` from a stored desired profile.

## 4. Ownership Is a Relationship with Lifecycle and Evidence

An owner field should not just be a team name string. Ownership involves authority, operational accountability, data stewardship, and escalation handling.

### Distinguishing Roles

- Business owner: accountable for business purpose and lifecycle decisions.
- Service owner: team accountable for the service and acceptance.
- Technical owner: current technical point of contact.
- On-call owner: group receiving pages and handling incidents.
- Data owner/steward: authority for data access, retention, and classification.
- Platform capability owner: accountable for adapter/provider capabilities.
- Resource owner: accountable for a specific resource if different from service owner.

One team may hold multiple roles, but the catalog must preserve clear semantics. Never infer the on-call owner from the repository creator or the data owner from a cloud billing tag.

### Ownership Needs Stable References

Use team IDs from the team registry instead of free-form display names. Display names can change; stable IDs preserve links. Record source, `valid-from`, `valid-to`, `last-verified`, and transfer events. For critical services, require an owner team and backup contact rather than an individual.

## 5. Why Catalog Ownership Goes Wrong

Common causes:

- Teams reorganize, but the catalog does not receive events.
- A repository moves groups, yet service metadata stays unchanged.
- A service is forked/renamed and a new record collides with an old one.
- The project creator defaults to permanent owner.
- A team is disabled while records remain active.
- Ownership is updated in only one system without a transfer workflow.
- Multiple sources write owner values with no precedence rules.
- Team registry or identity sync breaks.
- Manual edits bypass approval and auditing.
- Service merges/splits fail to update component/system relationships.
- On-call schedules change while the catalog serves stale cache.
- Resources move tenants/accounts while old references linger.

### Root Cause Is Often Missing Lifecycle Events

Ownership changes are business events that require proper processing. Relying on users to remember to edit a portal field guarantees catalog drift over time. An ownership transfer workflow, source authority, and reconciliation are needed.

## 6. Ownership Transfers Must Have an Acceptance Workflow

Transferring an owner is not just changing a team string. The receiving team must accept responsibility, understand dependencies, obtain necessary permissions, and confirm support readiness.

### Transfer Workflow

1. Initiator requests transfer of the service/resource with reason and effective date.
2. Catalog resolves current owner and proposed owner from the team registry.
3. Policy checks authority, service criticality, tenant, and data ownership.
4. Current owner confirms handoff; new team accepts responsibility.
5. Transfer on-call routing, escalation, and operational contacts.
6. Review repository/cloud/Kubernetes/resource access.
7. Update cost center, data steward, and support contracts as needed.
8. Reconcile authoritative sources and record the transfer event.
9. Verify alert routing, access, and catalog projections.
10. Close transfer only once required evidence passes.

### Do Not Lock Transfers to Someone Who Left the Organization

If the current owner team is no longer active, apply policy-defined fallback authority: domain owner, platform governance, or designated service steward. Record the exception, approver, and evidence; do not leave records unowned indefinitely.

### Transfers Do Not Automatically Transfer Every Permission

Resource owners, data owners, cloud account boundaries, and compliance responsibilities may differ. Each permission must be evaluated separately; avoid copying all legacy permissions blindly to the new team.

## 7. Freshness: Accurate Data Becomes Wrong Over Time

Data accurate at 10:00 may no longer be accurate at 10:30. The catalog must represent freshness, not just values.

### Freshness Metadata

Each field/observation should include:

- `sourceSystem` and `sourceRecordRef`.
- `observedAt` or `sourceUpdatedAt`.
- `ingestedAt`.
- `lastVerifiedAt`.
- `freshnessTTL` or policy class.
- `syncStatus` and `lastSyncError`.
- Confidence/verification state where applicable.
- `sourceVersion`/ETag/resource generation.
- `validFrom`/`validTo` when data is time-bounded.

### Do Not Use One TTL for Every Field

| Data | Freshness Consideration |
|---|---|
| Team membership | Sync rapidly on joiner/mover/leaver events |
| On-call schedule | Short cache; refresh before routing critical pages |
| Deployment health | Continuous or near-real-time observation |
| Cloud resource state | Poll/event frequency based on criticality and provider capability |
| Cost allocation | Follows billing period and ingest delay |
| Service description | Can tolerate slower refresh |
| Data classification | Changes require governance workflow and effective date |
| Owner transfer | Needs event-driven updates and verification |

TTL is a policy for display and action, not proof that data remains true. Critical fields whose freshness expires must transition to `Unknown`/`Stale` and may block dependent workflows.

## 8. State Model: Ready, Stale, Unknown, and Unavailable Are Not the Same

If the UI only has green/red badges, users will mistake stale data for healthy state or treat a source outage as a service failure.

| State | Meaning | Behavior |
|---|---|---|
| Current | Observation is fresh within policy | Usable per policy |
| Stale | Value exists but exceeds TTL | Display data age; restrict sensitive decisions |
| Unknown | No trustworthy observation yet | Do not infer Ready/Healthy |
| Unavailable | Source temporarily unreachable | Keep last-known value with warning |
| Conflict | Authoritative sources disagree | Route to review/reconciliation |
| Deleted/Tombstoned | Source confirms record deletion | Keep tombstone and handle links |
| Unverified | Data exists but not yet validated | Do not use as policy evidence |
| Current-Degraded | Source reports degraded with fresh observation | Display actual condition |

### Last-Known-Good Is Not Current

During a source outage, last-known-good values may be shown to assist discovery, but must clearly state the timestamp and `unavailable` status. Never allow last-known-good to grant production access or confirm readiness if policy demands a current observation.

## 9. Synchronization: Event-Driven, Polling, and Reconciliation

The catalog can update via webhooks/event buses, polling APIs, or both. Each method has distinct limits.

### Event-Driven Sync

Pros:
- Low latency when sources emit reliable events.
- Quick reaction to owner transfers, revocations, or resource changes.
- Reduces unnecessary polling.

Risks:
- Events can be duplicated, reordered, delayed, or lost.
- Webhooks can be spoofed or retried.
- Consumers may be down when the source emits events.
- Event payloads may omit fields or change schemas.

### Polling Sync

Pros:
- Detects missed changes.
- Does not rely entirely on webhooks.
- Supports periodic full reconciliation.

Risks:
- Introduces ingest lag and rate limits.
- Can generate heavy load.
- Snapshots between polls miss transient changes.
- Pagination/incremental cursors can be misused.

### Hybrid Model

Use events for fast updates and polling/reconciliation to catch gaps. Consumers need idempotency, sequence/version checks, retry/backoff, dead-letter queues, and lag metrics. Do not treat successful webhook delivery as proof that the catalog updated properly.

## 10. Event Ordering, Duplicates, and Stale Updates

An older event can arrive after a newer event and overwrite the right value if the consumer processes solely by arrival time.

### Example

- 09:00: event owner = team Payments, version 41.
- 09:05: transfer completes, owner = team Billing, version 42.
- 09:07: webhook version 42 reaches catalog.
- 09:09: delayed retry of event version 41 reaches catalog.
- Catalog reverts owner back to Payments if source version is not checked.

### Controls

- Use source version, sequence, or generation as the ordering key.
- Apply updates only if newer under source semantics.
- Deduplicate by event ID and source record version.
- Never compare timestamps from two unsynchronized clocks as the sole ordering source.
- For events lacking versions, re-read the authoritative source before overwriting critical fields.
- Audit events rejected as stale for investigation.
- Process out-of-order events serially per entity key to prevent races across consumers.

### Idempotency

Applying the same event multiple times must yield the same projection. Use event IDs/versions, transactional upserts, and deterministic mapping. Duplicate events must never create duplicate services/resources or dispatch duplicate approval tasks.

## 11. Reconciliation: Fixing Drift Against Authoritative Sources

Event sync enables fast updates, but cannot guarantee every event arrives. Periodic reconciliation compares catalog projections against sources of truth and observed provider state.

### Reconciliation Loop

1. Select entity/domain and source authority.
2. Fetch snapshot or incremental cursor from the source.
3. Normalize IDs, field semantics, and source versions.
4. Compare projection with authoritative record.
5. Classify differences: missing, stale, conflict, invalid mapping, or deleted.
6. Apply automatic updates where policy permits.
7. Send sensitive conflicts to a review queue.
8. Record reconciliation result, source version, and action.
9. Verify projection after update.
10. Track unresolved drift by owner and age.

Do not overwrite every difference blindly. A discrepancy may stem from source lag, a valid manual override, or a mapping bug. Determine authority and policy before fixing. Provider observed state should not overwrite desired state; it must update the corresponding conditions.

Reconciliation must be idempotent: rerunning the same snapshot must not emit extra business events, duplicate tasks, or side effects. Use source version, projection version, and deterministic diffs.

## 12. Conflict Resolution: When Multiple Sources Claim Different Values

A service owner might appear in the service registry, repository metadata, team registry, and cloud tags. When sources disagree, the catalog needs precedence rules and a resolution process.

| Attribute | Primary Authority | Secondary Source | On Conflict |
|---|---|---|---|
| Team identity/status | Team registry | HRIS/IdP projection | Follow registry, flag sync lag |
| Service owner | Ownership workflow/registry | Repository CODEOWNERS | Review transfer or mapping |
| Repository path | Git provider | Catalog link | Refresh source reference |
| Runtime health | Runtime observer/provider | Dashboard cache | Current observer takes precedence |
| Resource existence | Provider inventory/API | IaC state | Reconcile; do not rely solely on IaC |
| Desired configuration | Approved platform config/IaC | Provider observed config | Keep desired, create drift finding |
| Data classification | Governance registry | Repository label | Governance authority decides |
| On-call schedule | Paging system | Catalog cache | Refresh schedule prior to routing |

### Field-Level Authority

One source does not have to win for the entire entity. The service registry may be authoritative for owner, the Git provider for repository existence, and the runtime observer for health. Maintain a field/domain authority matrix.

### Controlled Manual Overrides

Some sources lack APIs or transfer workflows. Overrides may be permitted with reason, requester, approver, expiry, and source reference. Overrides must be stored separately; never disguise them as authoritative data. Once the official source catches up, reconciliation resolves overrides per policy.

## 13. Rename, Merge, Split, and Delete: Managing Stable Identity

Service, repository, or team names can change. If the catalog uses display name as the primary key, a rename can create duplicate records or break dependencies.

### Stable Identity

- Use immutable service IDs/resource IDs when supported by the source.
- Display names and slugs are mutable attributes.
- Store aliases and redirects from legacy identifiers.
- Record rename events with previous/current values.
- Preserve lineage when services merge or split.
- Never reuse retired IDs for new services.

### Merge and Split

When two services merge, determine the canonical service and migrate dependencies, ownership, dashboards, costs, and resource references. When a service splits into two, create new identities and map which resources/data belong to each. Do not merely rename a single record to represent every structural change.

### Delete and Tombstones

If a source reports record deletion, the catalog should record a tombstone with source, deletion time, reason/version, and retention policy. Tombstones help discard late old events and prevent unintended record resurrection.

### Do Not Delete Links Immediately on Transient Source Failures

`404`, `permission denied`, and `timeout` have different semantics. A single `404` fetch may reflect eventual consistency or a wrong endpoint; confirm against the provider contract before tombstoning. Never turn an outage into a deletion.

## 14. Data Contracts and Schema Evolution

Catalog integrations require clear contracts between producers and consumers. If each adapter invents field names or interprets statuses differently, data loses consistency.

### Contract Specifications

- Entity type and stable identifier.
- Field names, types, semantics, and sensitivity.
- Authority/source system per field.
- Required/optional rules and default behavior.
- Timestamp/version/freshness semantics.
- Allowed values and enum evolution.
- Deletion/tombstone semantics.
- Compatibility and deprecation policies.
- Error/retry behavior and rate limits.
- Ownership of producer, consumer, and mapping.

### Schema Versioning

Breaking changes require a new version and migration window. Consumers must ignore unknown optional fields without misinterpreting existing ones. Enum changes must define unknown-value handling; never map an unknown state to `Ready`.

### Contract Tests

Producers validate payloads against schemas. Consumers test backward compatibility, null/missing fields, unknown enums, duplicate events, out-of-order versions, and deletion semantics. Schema registries or contract test pipelines catch breaking shifts before production.

## 15. Cache and Degraded Mode: Staying Available Without Misleading Users

Caching speeds up the portal and reduces load on source APIs. Yet caching can cause stale data to persist in use after owners or resource states change.

### Cache Metadata

Every cache entry should store value, source reference, `fetchedAt`/`observedAt`, `sourceVersion`/ETag, TTL, freshness class, last refresh status/error, `staleSince`, refresh attempts, and invalidation key/event.

### Stale-While-Revalidate

For low-risk discovery metadata, the portal may display last-known values while refreshing. The UI must flag `Stale` and display the timestamp. For authorization, critical owner routing, or destructive operations, revalidate the authoritative source or deny/hold if data is expired.

### Do Not Authorize Using Cache

Cached group membership or ownership can lag behind offboarding/transfers. The authorization engine needs its own freshness policy, authoritative lookup, or event-driven revocation. A cache hit is not proof of current membership.

### Degraded Modes Must Reflect Risk

- Discovery: may display last-known data with a warning.
- Documentation: can tolerate longer caching.
- Incident routing: refresh on-call source; if unavailable, use escalation fallback.
- Production authorization: fail closed or require explicitly approved fallback.
- Destructive operations: require current ownership/resource state.
- Billing: show period/source lag rather than claiming real-time figures.

## 16. Ownership and Status Cannot Update via an Imaginary Transaction

The catalog aggregates multiple independent systems. You cannot assume updates to owner, IAM, on-call, and provider resources happen atomically.

### Saga for Ownership Transfers

- Create a transfer operation and snapshot current state.
- Validate the new owner and approvals.
- Update catalog authority.
- Sync repository teams/permissions.
- Update on-call/escalation.
- Review resource access and data stewardship.
- Reconcile each system and verify.
- If a step fails, keep the operation in `Partial`/`RecoveryRequired` and assign an owner to resolve.

### Do Not Blindly Roll Back to the Old Owner

If the catalog update succeeded while the Git permission update failed, you may need to keep the owner transfer in a partial state and continue remediation. Rolling back can introduce further drift if the new team has already started assuming responsibility. Compensation decisions must rest on current observed state and authority.

### Effective Date

A transfer may have a future `effectiveAt`. Distinguish proposed owner, accepted owner, and active owner. Before `effectiveAt`, the current owner remains accountable; after `effectiveAt`, policy enforces the new owner per the confirmed workflow.

## 17. Data Quality: Measuring Completeness, Accuracy, and Freshness

Catalog quality cannot be measured solely by record count. A fully populated record with the wrong owner or stale health still creates risk.

- Completeness: required fields have values.
- Validity: values match schemas and allowed sets.
- Accuracy: matches authoritative source or evidence.
- Consistency: no contradictions across authoritative projections.
- Freshness: updated within TTL.
- Uniqueness: no duplicate entities.
- Lineage: known origin and transformations.
- Timeliness: delay from source change to catalog update.
- Accountability: an owner is assigned to resolve quality issues.

### Quality Rules

- Production services must have an active owner team and on-call route.
- Owner team must exist in the team registry.
- Critical services must have a verified dependency graph.
- Runtime status must have `observedAt` within the freshness window.
- Retired services must not retain active deployments or credentials without an exception.
- Every resource reference must map to the right tenant/account.
- Duplicate stable IDs must be quarantined.

Do not substitute completeness for accuracy. Always having a populated owner field does not mean the owner is right. Quality scores should separate dimensions and attach evidence.

## 18. Authorization and Workflows Must React to Stale Metadata

Catalog metadata may decide who can approve, who can deploy, and which tenant owns a resource. Therefore, stale metadata must have explicit policy semantics.

### Freshness-Based Policy

- Stale owner field: do not auto-route approvals to the old owner.
- Stale team membership: revalidate with IdP or hold the request.
- Resource tenant conflict: deny/hold the operation and trigger reconciliation.
- Stale health: do not declare the service Ready; check the observer.
- Unknown data classification: apply higher protection or require steward review.
- Stale on-call cache: use paging source/fallback escalation.

### Revalidation Points

Revalidate when creating or modifying production resources, granting/renewing privileged access, approving/executing operations, transferring ownership, deleting/retiring resources, accessing cross-tenant, or performing destructive actions.

Do not turn every stale field into a hard failure. A stale description may warrant only a warning; a stale owner when granting production permissions requires a hold. Policies should emit reason codes, freshness thresholds, and fallback paths so developers know what to do next.

## 19. Observability for Catalog Synchronization

The catalog must monitor its own ingestion and reconciliation quality, not only display the state of cataloged services.

### Metrics

- Sync lag by source/domain.
- Event delivery success/retry/dead-letter rates.
- Stale field/entity counts and age.
- Conflict counts and unresolved conflict age.
- Reconciliation drift counts.
- Duplicate/orphan entity counts.
- Tombstone/resurrection attempts.
- Source API errors/rate limits.
- Projection update latency.
- Owner routing failures.
- Critical actions blocked due to stale metadata.
- Last successful full reconciliation.

### Dashboards and Alerts

Segment by source, entity type, criticality, and team. Display oldest stale records, conflict queues, source outages, event lag, and reconciliation backlogs. Alert when critical sources breach freshness SLOs, owner transfers fail to propagate, event sequence gaps go unreconciled, production services lack active owners/on-call, or provider states diverge from the catalog beyond thresholds.

## 20. Catalog API and User Experience

The portal should help users distinguish current data, cached data, and unverified data. Never hide uncertainty behind a green badge.

### What the UI Must Show

- Owner team and owner role.
- Source/provenance for critical fields.
- Last verified/observed timestamp.
- Freshness state: `Current`, `Stale`, `Unknown`, `Unavailable`, `Conflict`.
- Desired state separate from observed state.
- Dependencies and source links.
- Ownership transfer actions or report-issue workflows.
- Error/next action when sync fails.

### API Responses Should Carry Freshness

~~~json
{
  "serviceId": "svc-271",
  "owner": {
    "teamId": "team://billing",
    "source": "ownership-registry",
    "sourceVersion": 42,
    "observedAt": "2026-12-01T11:00:00Z",
    "freshness": "CURRENT"
  },
  "runtime": {
    "desired": "RUNNING",
    "observed": "HEALTHY",
    "observedAt": "2026-12-01T10:59:30Z",
    "freshness": "STALE"
  }
}
~~~

This example shows a current owner alongside a stale runtime observation. Consumers must evaluate freshness field-by-field; never infer the entire service is `Current` from a single field.

### Error Messages

Messages must state which source is out of sync, which fields are affected, the latest timestamp, which workflows are held, and who is accountable. Never expose provider tokens or sensitive data in the UI.

## 21. Incident 1: Incident Routed to the Previous Owner Team

### Symptoms

Service `invoice-api` moved from Payments to Billing. The catalog still showed Payments, so alerts, access requests, and incident tickets went to the old team. The old team was no longer on-call for the service; the new team never saw the event.

### Root Cause

- Ownership transfer changed only in the repository or chat.
- The catalog had no authoritative ownership registry.
- Team renames/disables did not emit events to consumers.
- On-call schedule and service owner were collapsed into a single field.
- No freshness check existed when routing alerts or approvals.

### Recovery

1. Identify the business/service owner holding authority at incident time.
2. Cross-check ownership workflow, team registry, and on-call source.
3. Route the incident to the accountable team, using escalation fallback if necessary.
4. Fix ownership via an acceptance-backed transfer workflow.
5. Synchronize repository, access bindings, cost allocation, and support routes.
6. Reconcile catalog projections and verify owner/on-call.
7. Record audit events for the discrepancy and misrouted requests/alerts.

### Prevention

Ownership transfers must be workflows with effective dates, acceptance, audit, and reconciliation. Critical routing must read the live on-call source or use an explicit fallback when the source is unavailable.

## 22. Incident 2: Catalog Reports Ready While Provider Deleted the Resource

### Symptoms

The catalog displays a database as `Ready`. The developer proceeds to deploy and the application fails with connection errors. Provider inventory reveals the database was deleted during an earlier cleanup operation.

### Root Cause

- The catalog updated to `Ready` upon receiving the create response without observer verification.
- The provider deletion event was lost.
- The polling job stopped without the UI marking data as stale.
- Cache lacked timestamps/freshness state.
- Downstream workflows trusted a catalog boolean without revalidating resource existence.

### Recovery

- Set observed state to `Unknown`/`Stale` or `Deleted` after confirming with the provider.
- Block workflows dependent on the database until the resource is restored or recreated per policy.
- Assess backup/restore and data loss exposure.
- Reconcile IaC, catalog, provider inventory, and the dependency graph.
- Page the resource owner and service owner.
- Update to `Ready` only after connectivity and postconditions are verified.

### Prevention

Separate desired/observed state and record `observedAt` and source. Production workflows must check freshness/existence at the time of use; never rely on an untimestamped `Ready` badge.

## 23. Incident 3: Late Old Owner Event Overwrites a New Transfer

### Symptoms

Ownership transfer to Billing completed. A few minutes later the catalog reverted to Payments. Every time reconciliation ran, the owner flipped back and forth and approval tasks went to the wrong team.

### Root Cause

- Consumers processed events by `receivedAt` instead of source version.
- Events were not deduplicated.
- Parallel workers updated the same entity without per-entity ordering.
- Manual edits and webhooks wrote to the same field.
- Rejected stale events were not audited.

### Recovery

1. Pause the overwriting consumer if it is causing further side effects.
2. Identify the current authoritative owner/version.
3. Correct the projection using the latest source version.
4. Clean up duplicate approvals/notifications per operation state.
5. Reprocess events after adding version guards and idempotency.
6. Run full reconciliation for affected entities.
7. Inspect workflows that relied on the wrong owner during the window.

### Prevention

Use monotonic versions/generations, per-entity ordering, deduplication, and conflict queues. Event receipt timestamps must never replace source ordering when clocks or delivery are unguaranteed.

## 24. Incident 4: Identity Source Outage Causes Catalog to Authorize Stale Membership

### Symptoms

A member was removed from a team while identity sync suffered an outage. The catalog cache still showed that user as service owner/approver. A production request was approved based on stale membership.

### Root Cause

- Authorization relied on the catalog projection as its sole source.
- The membership cache lacked risk-based TTL/freshness policies.
- Sync failures triggered no alerts.
- Workflows did not revalidate before privileged actions.
- The UI did not indicate membership was stale.

### Recovery

- Hold/revoke grants and pending operations reliant on stale membership.
- Revalidate actors/approvers directly with the identity authority once restored.
- Inspect executed provider actions and assess impact.
- Refresh owner/membership projections from the authoritative source.
- Revoke sessions/credentials per provider semantics if necessary.
- Open an incident audit and log the duration of source staleness.

### Prevention

Membership used for authorization requires strict freshness policies. When the source is unavailable, production privilege requests must fail closed or transition to `PendingRevalidation`; discovery can display last-known values with warnings.

## 25. Runbook for Catalog Drift and Stale State

### Triage

1. Identify entity ID, wrong field, and affected workflows/incidents.
2. Check source, source version, `observedAt`, `ingestedAt`, and sync status.
3. Check the authority matrix for that field.
4. Compare the source record, catalog projection, and observed provider state.
5. Determine whether the cause is an event gap, out-of-order delivery, mapping bug, manual override, or source outage.
6. Assess risk: discovery, routing, authorization, destructive action, or billing.
7. Hold sensitive workflows if evidence is not fresh enough.
8. Fix the mapping/consumer or update via the authoritative workflow.
9. Run reconciliation and verify the projection.
10. Audit side effects triggered by incorrect metadata.
11. Notify owners/requesters and update the incident record.
12. Close the incident once freshness, consistency, and downstream workflows are verified.

### Do Not Edit Projections Directly to Close Incidents

Manual database edits may mask symptoms without fixing the source or mapping. If an emergency override is needed, record reason, actor, approver, expiry, and a remediation task, then reconcile with the authority.

### Evidence to Preserve

Save source snapshots/versions, event IDs, timestamps, rejected stale updates, before/after projections, affected decisions/operations, provider states, and verification results. Never store raw secrets/tokens.

## 26. Roadmap for Building a Trustworthy Catalog

### Phase A — Inventory and Authority

- List cataloged entity types and fields.
- Assign an authoritative source per field.
- Identify owners, consumers, and risk when data is wrong.
- Measure baseline stale, conflict, duplicate, and orphan records.
- Select critical fields: owner, tenant, membership, resource existence, runtime health.

**Deliverable:** Authority matrix and data quality baseline.

### Phase B — Contracts and Freshness

- Standardize stable IDs, schemas, enums, and timestamps.
- Add source reference, version, `observedAt`, and `ingestedAt`.
- Define freshness classes/TTLs by use case.
- Standardize event IDs, sequencing, idempotency, and tombstones.
- Add contract tests and schema compatibility checks.

**Deliverable:** Catalog projection with provenance and freshness.

### Phase C — Sync and Reconciliation

- Combine event-driven updates with periodic polling.
- Add per-entity ordering, deduplication, and retry/DLQ.
- Build reconciliation loops and conflict queues.
- Separate desired state from observed state.
- Add an owner transfer workflow and auditing.
- Alert on sync lag, stale critical fields, and reconciliation gaps.

**Deliverable:** Drift detected and corrected in a controlled manner.

### Phase D — Policy and Operations Integration

- Enforce freshness policies at authorization and privileged workflows.
- Revalidate owner/membership/resource before sensitive actions.
- Display `Current`/`Stale`/`Unknown`/`Conflict` in the portal/API.
- Route incidents/approvals by authority and on-call source.
- Rehearse source outages, out-of-order events, and provider mismatches.
- Measure SLOs for catalog freshness and owner routing.

**Deliverable:** A trustworthy catalog for discovery, workflows, and operations.

## 27. Developer Experience: Displaying Source and Freshness in Context

Developers need to know whether they can trust what they see and what to do when the catalog cannot verify data.

### Desired Experience

- Owner shows clear team ID/name and owner role.
- Critical fields show source/provenance and last verified time.
- Desired state and observed state are separated.
- `Stale`/`Unknown`/`Conflict` states include explanations and next actions.
- Report-issue or request-ownership-transfer buttons launch audited workflows.
- Deep links to authoritative sources when the user has permissions.
- Search does not return tombstoned records as active services.
- Catalog API returns freshness metadata so CLI and automation behave identically to the portal.

### Do Not Turn Developers Into Data Stewards

Developers can report wrong owners or stale resources. Platform/data owners are responsible for verifying, fixing mappings, and reconciling. Do not force developers to manually update four different systems just to change one ownership field.

### Do Not Hide Uncertainty

If a source is unreachable, state clearly that the catalog is showing a last-known value as of a specific timestamp. Users may continue reading docs, while sensitive actions follow freshness policies.

## 28. Metrics: Measuring Catalog Quality and Downstream Impact

| Metric | How to Measure | Meaning |
|---|---|---|
| Critical field freshness | Percentage of critical fields within TTL | Data freshness |
| Owner accuracy | Percentage of owners matching authority | Routing quality |
| Owner transfer propagation | Time from accepted transfer to all projections | Handoff efficiency |
| Sync lag p50/p95 | Source update to catalog ingest | Latency |
| Reconciliation drift rate | Entities/fields diverging per period | Drift level |
| Conflict resolution age | Duration conflicts remain open | Resolution capacity |
| Duplicate/orphan rate | Duplicate or unowned entities | Identity quality |
| Event gap/reorder rate | Sequence gaps and rejected stale events | Pipeline reliability |
| Source availability | Uptime/latency/rate-limits of sources | Dependency health |
| Stale-data authorization blocks | Workflows held due to stale evidence | Policy impact |
| Misrouted incident rate | Incidents routed to wrong owner/on-call | Operational impact |
| False Ready rate | Catalog Ready while provider/health fails | Status reliability |
| Tombstone resurrection | Deleted records unintentionally recreated | Delete-handling quality |
| Manual correction volume | Number of manual overrides/edits | Toil and automation gap |
| Catalog issue resolution time | From report to verified fix | Developer experience |

### Segmenting Metrics

Segment by source, field, entity type, criticality, tenant, and consumer workflow. A high overall freshness rate can still mask stale owners or production memberships for a critical group of services.

### Set SLOs by Risk

Owner/on-call routing and authorization metadata need tighter freshness SLOs than service descriptions. If a source provider cannot meet them, document the dependency limitation and design a fallback; never promise real-time if the architecture polls hourly.

## 29. Anti-Patterns and Maturity Signals

| Anti-Pattern | Symptom | Improvement |
|---|---|---|
| Catalog as source of everything | Every field edited directly in portal | Per-field authority matrix |
| Owner as free text | Team names fail to resolve | Stable team IDs and registry |
| Creator owns forever | Creator leaves team yet stays owner | Transfer lifecycle |
| Ready without timestamp | Status lacks source/`observedAt` | Observed state and freshness |
| One TTL for all | Description and membership share cache policy | Risk-based freshness |
| Webhook is truth | Lost events corrupt projections permanently | Polling/reconciliation |
| Last event wins | Old events overwrite new events | Source version/sequence |
| 404 means delete | Source outage deletes records | Tombstone confirmation |
| Cache authorizes | Stale membership grants permissions | Authoritative revalidation |
| Manual edit hides drift | Catalog edited while source stays wrong | Audited override + reconcile |
| Green badge hides unknown | UI fails to separate stale/unavailable | Explicit freshness states |
| No data owner | Conflicts pile up with nobody resolving them | Quality owner and SLA |

### Maturity Progression

1. **Directory:** catalog stores service names and links.
2. **Owned catalog:** entities have stable IDs, owners, and lifecycles.
3. **Provenance-aware:** fields carry source, version, and timestamps.
4. **Freshness-aware:** stale/unknown/conflict have explicit semantics and UI.
5. **Reconciled:** event sync, polling, ordering, and drift correction.
6. **Policy-integrated:** authorization/workflows revalidate critical metadata.
7. **Operational data product:** clear SLOs, owners, quality metrics, incident processes, and feedback loops.

## 30. Acceptance Checklist: Accurate Catalog Owners and Trustworthy State

- [ ] Every entity has a stable ID; display names are never primary keys.
- [ ] An authority matrix is defined per field/domain.
- [ ] Service owner, business owner, data owner, on-call, and capability owner are distinguished.
- [ ] Owner references resolve to the team registry and have lifecycles.
- [ ] Ownership transfers have requester, approver, acceptance, effective date, and audit.
- [ ] Team disables/renames and membership changes propagate to consumers.
- [ ] Every critical field has source, source version, `observedAt`, and `ingestedAt`.
- [ ] Freshness TTLs are tiered by risk/use case.
- [ ] `Current`, `Stale`, `Unknown`, `Unavailable`, `Conflict`, and `Tombstoned` have clear semantics.
- [ ] Desired state is separated from observed provider state.
- [ ] Last-known values carry timestamps and are never disguised as current.
- [ ] Event sync includes signatures/authentication, event ID, version/sequence, and idempotency.
- [ ] Out-of-order/duplicate events do not overwrite newer projections.
- [ ] Polling/reconciliation detects event gaps and stale projections.
- [ ] Field-level conflicts have precedence, owners, and review paths.
- [ ] Manual overrides have reason, approver, expiry, and audit.
- [ ] Renames/merges/splits/deletes preserve lineage and stable references.
- [ ] Tombstones cannot be resurrected by old events.
- [ ] `404`, `permission denied`, and `timeout` are distinguished before deleting.
- [ ] Caches track TTL, source version, refresh status, and invalidation.
- [ ] Degraded modes differ across discovery, routing, authorization, and destructive actions.
- [ ] Authorization revalidates owner/membership/resource metadata when required.
- [ ] Catalog `Ready` rests on timestamped observed evidence.
- [ ] Dashboards track sync lag, stale fields, conflicts, and reconciliation backlog.
- [ ] Alerts trigger when critical owner/on-call is stale or production resources mismatch.
- [ ] Runbooks handle source outages, event gaps, owner drift, and false `Ready`.
- [ ] Incident response checks downstream decisions/operations affected.
- [ ] Catalog API returns provenance/freshness for portal, CLI, and automation.
- [ ] Data quality metrics separate completeness, validity, accuracy, freshness, and uniqueness.
- [ ] Owners/SLOs exist for the catalog data product and each source integration.

### Conclusion

**A catalog with wrong owners or stale source state** can corrupt multiple Internal Developer Platform decisions: routing incidents to the wrong team, granting permissions from old memberships, deploying against deleted resources, or missing drift. The core problem is that catalogs aggregate data across systems without making clear the authoritative source, observation timestamp, state semantics, and conflict resolution accountability.

A trustworthy catalog requires **stable identity, field-level authority, ownership lifecycles, provenance, freshness metadata, desired/observed separation, event ordering, idempotent sync, reconciliation, tombstones, risk-based degraded modes, and quality SLOs**. When the catalog surfaces both a value and the trustworthiness of that value, the portal, authorization, provisioning, and incident response can share context without turning old data into current truth.
