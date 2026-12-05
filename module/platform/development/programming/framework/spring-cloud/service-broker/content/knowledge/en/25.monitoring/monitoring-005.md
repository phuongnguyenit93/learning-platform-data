# Monitoring Quotas, Orphan Resources, and Reconciliation Errors

A service broker needs to know more than whether a provision request returned success. The broker also needs to know how much capacity a tenant has consumed, how much quota remains, which resources the provider currently holds, and whether actual state still matches the data stored by the broker. Looking only at HTTP responses and operation statuses can miss half-created databases, uncleaned volumes, lingering binding credentials, or leaked quota reservations after failed operations.

In the `SPRING_CLOUD_SERVICE_BROKER` module, quota monitoring and reconciliation must bridge three views: **usage/quota in the broker**, **desired state of service instances/bindings**, and **actual inventory from the cloud provider**. Reconciliation detects discrepancies across these views, classifies orphan resources, and drives controlled recovery actions. The goal is to catch resource leaks and drift early, keep accounting accurate, and avoid accidentally deleting valid resources.

## 1. Three Types of Data to Monitor

A broker typically manages three related but non-interchangeable categories of data:

| Category | Primary Source | Question to Answer |
|---|---|---|
| Quota and usage | Broker state store, quota ledger, reservation records | How much has been allocated to the tenant, how much is reserved, and how much capacity remains? |
| Desired state | Service instance, binding, operation, and ownership metadata in the broker | Which resources does the broker intend to exist, and with what plan/configuration/state? |
| Actual inventory | Provider API/listing, Kubernetes, or cloud control plane | Which resources does the provider actually hold and what are their statuses? |

For example, the broker may record instance `inst-42` as `ACTIVE` with `100 GB` of storage. Meanwhile, provider inventory shows two volumes tagged with instance `inst-42`, totaling `200 GB`. The usage ledger may still record only `100 GB`. Looking only at the broker database fails to detect the extra resource. Looking only at the provider fails to show which resource was legitimately created and which is a leak.

Each source must carry an identifier and observation timestamp. An inventory snapshot at 10:00 does not necessarily reflect provider state at 10:05. Dashboards must display data freshness so operators do not mistake a stale snapshot for real-time state.

## 2. Defining Quotas by Resource Type

Quotas are not limited to service instance counts. Depending on the service and plan, the broker may manage:

- Service instance count per tenant.
- Total storage, memory, CPU, or replica count.
- Number of bindings or database principals.
- Number of endpoints, routes, or network attachments.
- Concurrent running operations.
- Number of provider calls within a time window.
- Snapshot count, backup count, or backup capacity.

Quotas should be defined with explicit scopes: tenant, service, plan, region, provider account, or global broker. For example, tenant A has a limit of 10 PostgreSQL instances, 2 TB of storage, and 20 bindings; the provider-wide limit might be 500 instances and 100 concurrent operations.

| Quota Type | Unit | Example Scope | Calculation |
|---|---|---|---|
| Instance count | instance | Tenant + service | Instances currently counted against quota |
| Storage | GB | Tenant + plan | Sum of committed capacity and active reservations |
| Replica | replica | Instance/tenant | Desired replicas per configuration |
| Binding | binding | Instance | Active bindings and in-flight reservations |
| Concurrent operation | operation | Provider/tenant | Operations currently holding processing slots |
| API rate | request/window | Provider account | Provider requests within a time window |

Do not sum incompatible units into a single quota. Also do not assume all instance states consume quota identically. For instance, a `PROVISIONING` instance may already hold a reservation; a `DEPROVISIONING` instance may still consume storage until the provider confirms deletion.

## 3. Separating Reserved, Committed, and Observed Usage

A clear quota calculation must distinguish:

- **Reserved usage:** quota held for an in-flight operation whose resource is not yet confirmed complete.
- **Committed usage:** quota for resources the broker has confirmed and actively manages.
- **Observed usage:** actual consumption reported by the provider via inventory or metrics.

Example of a tenant with a `500 GB` storage quota:

| Component | Capacity |
|---|---:|
| Two ACTIVE instances | 200 GB |
| One provision in progress, reserved | 100 GB |
| Other reservations | 0 GB |
| Total accounted quota | 300 GB |
| Observed provider inventory | 310 GB |

The `10 GB` difference may stem from temporary volumes, snapshots, metadata overhead, or orphan resources. Classify auxiliary resources according to the service's billing/quota model rather than blindly adding or ignoring all of them.

Quota usage equals committed usage plus active reservations. Observed usage is a separate reconciliation measurement. If the provider creates auxiliary resources that consume quota, policy must specify which quota they count toward.

## 4. Safe Quota Reservation and Updates

Quota must be reserved atomically before starting side effects that can allocate resources. If two concurrent requests both read `100 GB` remaining and each reserves `80 GB`, total reservations can exceed the limit without a transaction or atomic counter.

Reservation flow:

1. Determine tenant, service, plan, and requested resources after validation.
2. Inside a transaction, lock or atomically update the quota ledger.
3. Verify `committed + reserved + requested` does not exceed the limit.
4. Record the reservation linked to the operation ID.
5. Commit before dispatching the worker.
6. When provision succeeds, convert the reservation to committed usage.
7. When it definitively fails, release the reservation.
8. When deprovision succeeds, decrement committed usage according to the resources actually reclaimed.

Do not release quota solely because an HTTP request timed out. The worker may have created the provider resource without recording the outcome yet. Reconcile the operation before deciding to release the reservation.

Pseudocode example:

~~~java
@Transactional
public QuotaReservation reserve(
        String tenantId,
        String operationId,
        ResourceRequest request) {

    QuotaAccount account = quotaRepository.lockByTenant(tenantId);
    QuotaAmount required = quotaPolicy.calculate(request);

    if (!account.canReserve(required)) {
        throw new QuotaExceededException();
    }

    account.reserve(required);
    quotaRepository.save(account);
    reservationRepository.insert(
            tenantId, operationId, required, ReservationStatus.ACTIVE);

    return new QuotaReservation(operationId, required);
}
~~~

This is pseudocode; `QuotaAmount`, repositories, and transaction managers belong to the application. Enforce a unique constraint on `operationId` so retried requests do not create a second reservation. If the ledger and operation reside in the same database, write them in a single transaction.

## 5. Reservation Lifecycle and Stuck Reservations

Reservations should have explicit states:

| State | Meaning | Quota Accounting |
|---|---|---|
| ACTIVE | Quota held for an in-flight operation | Counted in reserved usage |
| COMMITTED | Resource confirmed | Moved to committed usage |
| RELEASED | Operation failed or safely compensated | No longer counted |
| EXPIRED_PENDING_REVIEW | Exceeded expected duration with unclear provider outcome | Kept held or quarantined per policy |

Do not set a TTL and automatically delete `ACTIVE` reservations. An operation may genuinely be long-running or a worker may be recovering from an outage. Overdue reservations must be detected and reconciled against the operation and provider inventory before release.

A useful alert is an `ACTIVE` reservation age exceeding a threshold per operation type. For instance, normal provisioning may take a few minutes, though exact thresholds must reflect SLAs and real duration distributions. Backup-heavy deprovisioning may need more time.

## 6. What Is an Orphan Resource?

An orphan resource is a resource existing at the provider that is no longer managed by the broker via a valid instance, binding, or operation. Some examples:

- A database was created successfully, but the broker crashed before saving the provider resource ID.
- A volume remained after deprovisioning failed halfway through.
- A binding principal or secret was not revoked after unbinding.
- A temporary snapshot was not cleaned up after an update/migration.
- A resource still carries an instance ID tag that was deleted or is absent from the broker database.
- A resource was created manually or by another system but happened to match the broker's naming convention.

Not every unmatched resource is an orphan. The inventory API may be lagging, a record may be mid-creation, an operation may not yet have committed, tags may be missing, or the resource may belong to a different broker deployment. Therefore, orphan detection requires multiple signals and a `suspected orphan` state before drawing conclusions.

## 7. Classifying Orphans and Drift

Reconciliation should distinguish at least these discrepancy types:

| Discrepancy Type | Broker State | Provider Inventory | Handling Approach |
|---|---|---|---|
| Orphan candidate | No valid owner/operation | Resource exists | Verify ownership and age before quarantine |
| Missing resource | Instance ACTIVE | Resource missing | Check provider outages/out-of-band deletions; reconcile instance |
| Duplicate resource | One resource expected | Multiple resources with same ownership | Identify primary resource and handle extras safely |
| Configuration drift | Expected plan/size A | Actual provider B | Compare desired vs. actual and decide to repair or update broker state |
| Stale broker record | Broker holds instance/binding | Provider confirms resource gone | Mark drift, recover, or update state per policy |
| Stuck transitional state | Operation/instance still PENDING/RUNNING | Provider reached terminal state | Reconcile operation and complete state transition |
| Untracked child resource | Instance still valid | Unrecorded volume/snapshot/principal | Re-link if verified, otherwise quarantine |

Orphan detection and quota reconciliation are related but not identical. An extra volume can push observed usage over quota; a stuck reservation can make the broker report quota exhaustion even when no corresponding provider resource exists.

## 8. Ownership Metadata for Reconciliation

Every resource created by the broker should carry enough metadata to identify its origin and owner, if the provider supports tags/labels:

- `managed-by`: broker deployment or controller identifier.
- `broker-id`: broker/service identifier.
- `tenant-ref`: protected tenant reference code.
- `instance-id`: service instance ID.
- `binding-id`: binding ID if the resource belongs to a binding.
- `operation-id`: operation that created or modified the resource.
- `resource-kind`: database, volume, snapshot, principal, etc.
- `created-at` or generation/version if needed.

Do not place passwords, tokens, personal information, or sensitive parameters in tags. Tags can be visible to many operators and are often stored by the provider in inventories/logs.

A resource name alone is insufficient proof of ownership. Two tenants might use the same database name; a resource might have been imported or created manually. Combine provider account/project, region, resource ID, broker marker, and instance reference.

If the provider does not support tags, maintain durable mappings inside the broker and leverage external resource IDs. When the broker loses a mapping due to an error, never claim ownership of a resource based solely on a similar name.

## 9. The Reconciliation Loop

Reconciliation is a periodic loop comparing desired state with actual state, then repairing or recording discrepancies. A safe loop:

1. Fetch a batch of instances/operations to inspect.
2. Fetch provider inventory per account/project/region with pagination.
3. Normalize resource type, ID, status, tags, and observed timestamp.
4. Match provider resources to broker records via external ID and ownership metadata.
5. Classify missing, orphan candidate, duplicate, drift, or transitional state.
6. Record a reconciliation finding with evidence and observation timestamp.
7. Run automatic remediation only for policy-approved cases; otherwise create an alert/case for operator review.
8. Record outcome, retry metadata, and metrics.

Do not run an unbounded scan across the entire provider inventory inside an HTTP request. Use background jobs, small batches, cursors, and concurrency limits. For large accounts, partition by provider account, region, or resource type.

## 10. Reconciling with Eventual Consistency

Cloud providers may return success before a resource appears in list APIs, or return delete accepted before the resource fully disappears. Kubernetes controllers can also take time to converge to desired state.

Therefore, a single observation is insufficient to conclude an orphan or missing resource:

- Apply a grace period after provision/update/deprovision.
- Store `observed_at` and provider request/operation references.
- Retry inventory reads when the provider returns transient errors.
- Confirm across multiple scans or direct resource lookups before remediation.
- Distinguish definite `NOT_FOUND` from timeout/permission errors.
- Never treat an unavailable inventory API as proof that resources are missing.

For example, a newly provisioned volume may be 30 seconds old and not yet visible in the list API. If the broker marks it missing immediately and runs compensation, it could delete or roll back an operation that is actively completing. Grace periods should follow provider semantics and be configurable per resource type.

## 11. Classifying Findings Before Remediation

A reconciliation finding should store:

| Field | Purpose |
|---|---|
| `finding_id` | Finding identifier |
| `resource_ref` | Provider account/region/resource ID |
| `broker_instance_id` | Related instance if identifiable |
| `finding_type` | ORPHAN_CANDIDATE, MISSING, DUPLICATE, DRIFT, etc. |
| `confidence` | Confidence level of the finding |
| `evidence` | Compared signals, containing no secrets |
| `first_seen_at` | First detection timestamp |
| `last_seen_at` | Most recent observation timestamp |
| `status` | OPEN, VERIFYING, QUARANTINED, REMEDIATING, RESOLVED |
| `remediation_id` | Action reference if any |

Separate findings from operations. A finding is an observation result; remediation is a separate workflow that can be audited and retried. Do not use an `orphan=true` flag on a resource to hold the entire reconciliation history.

## 12. Safe Remediation

Do not automatically delete every suspected orphan resource. A matching bug or stale inventory snapshot could cause the broker to delete another tenant's resource or one managed by an external system.

Action levels:

1. **Observe:** record only findings and metrics.
2. **Verify:** query the provider directly; verify ownership, age, and operation history.
3. **Quarantine:** label/place on a review list; if supported by the provider, block new allocations or restrict usage without deleting.
4. **Remediate:** execute cleanup under an approved policy, with an idempotency key and audit record.
5. **Resolve:** verify the resource has been handled and close the finding.

Automatic remediation is appropriate only when ownership is certain, no operation is active, the resource has passed the grace period, no active dependencies remain, and the action is safely repeatable. Resources with unclear owners, customer data, or backup constraints should require operator approval per system procedures.

Cleanup actions need their own operation ID, state, attempts, timeouts, audit trail, and final outcome. Never delete directly from the reconciliation scanner with an untracked provider command.

## 13. Reconciling Quotas Against Provider Inventory

The quota ledger is the authoritative source for admission decisions because it must support atomic reservations. Provider inventory is an observational source to detect discrepancies and actual resource consumption.

Periodically compare:

- Broker committed usage against total verified broker-owned resources.
- Active reservations against still-valid operations.
- Binding counts against actual principals/credential resources.
- Desired storage/replica values against provider configuration.
- Resources deleted at the provider that still hold committed usage.
- Resources existing at the provider without a broker owner.

Do not blindly overwrite the quota ledger with total provider inventory. Inventory may contain resources created by operators or other systems. Before adjusting usage, match ownership and exclude auxiliary resources exempt from quota.

A quota reconciliation workflow:

1. Snapshot usage by tenant/service/plan.
2. Snapshot provider inventory filtered by broker ownership.
3. Compute deltas in compatible units.
4. Classify causes: stale reservation, orphan, missing, duplicate, or drift.
5. Write an adjustment ledger entry referencing the finding/remediation.
6. Update metrics and alerts.

Adjustments must include an audit record, actor/reason, and idempotency key. Never edit committed usage figures directly without an explanatory history.

## 14. Metrics for Quotas and Reconciliation

A useful metric set can include:

| Metric | Meaning | Recommended Labels |
|---|---|---|
| `broker_quota_limit` | Quota limit | `service`, `resource_type`, `scope_tier` |
| `broker_quota_committed` | Committed usage | `service`, `resource_type` |
| `broker_quota_reserved` | Reserved usage | `service`, `resource_type` |
| `broker_quota_rejections_total` | Requests rejected due to quota | `service`, `plan`, `reason` |
| `broker_orphan_candidates` | Open orphan candidates | `provider`, `resource_type`, `finding_type` |
| `broker_reconciliation_findings` | Findings by status | `provider`, `finding_type`, `status` |
| `broker_reconciliation_last_success_timestamp` | Last successful reconciliation | `provider`, `region` |
| `broker_reconciliation_duration_seconds` | Duration of one reconciliation pass | `provider`, `resource_type` |
| `broker_reconciliation_errors_total` | Inventory call or reconciliation errors | `provider`, `operation` |
| `broker_reservation_age_seconds` | Age of active reservations | `operation_type` |
| `broker_inventory_observed_timestamp` | Inventory snapshot timestamp | `provider`, `region` |

Do not use tenant ID, instance ID, binding ID, or resource ID as unbounded metric labels. Place those identifiers in controlled logs/traces or findings tables with restricted access.

## 15. Operational Dashboards

Dashboards should help operators quickly answer:

- Which tenant/service is close to exhausting quota?
- How much quota is committed vs. reserved?
- Which reservations have existed longer than the threshold?
- How many orphan candidates exist per provider and resource type?
- Which findings recur across multiple scans?
- When was the last successful reconciliation?
- Is the current provider inventory fresh or stale?
- Are any missing or duplicate resources affecting `ACTIVE` instances?
- Which cleanup/remediation tasks are running, failing, or awaiting approval?

An overview table:

| Panel | Contents | Used For |
|---|---|---|
| Quota headroom | Limit, committed, reserved, remaining | Detecting near-exhausted quotas |
| Reservation aging | Age and status of reservations | Finding stuck operations |
| Inventory coverage | Matched/unknown/missing resources | Assessing reconciliation quality |
| Orphan findings | Findings by age, confidence, owner scope | Prioritizing investigations |
| Drift | Desired vs. actual plan/size/state | Detecting configuration discrepancies |
| Reconciliation health | Last success, duration, errors, backlog | Detecting failing scanners or provider APIs |
| Remediation status | Pending, running, failed, resolved | Tracking safe cleanup |

Always display `last_success` and `observed_at`. A green dashboard built on a stale inventory snapshot is not a sign of a healthy system.

## 16. Alerts and Alert Thresholds

Thresholds must reflect baselines, quota contracts, and SLAs. Examples:

- Quota headroom falls below warning level or is projected to run out before capacity expansion lead time.
- An `ACTIVE` reservation exceeds normal duration for its operation type.
- An orphan candidate persists across multiple scans and exceeds the grace period.
- An `ACTIVE` instance has a missing provider resource across multiple verifications.
- Reconciliation has no recent success within the allowed interval.
- Inventory API error rates or scan durations spike sharply.
- Remediation fails or repeats beyond allowed retries.
- Usage ledger and observed inventory diverge beyond defined tolerance.

Do not alert using the exact same absolute value across all plans. A tenant with a `10 GB` quota and a tenant with a `10 TB` quota operate at different scales. Combine quota percentages, absolute amounts, and usage growth rates.

Alerts should include the finding ID or link to the dashboard/query, appropriately masked provider account/region, resource type, and investigation steps. Never include credentials or sensitive data in notifications.

## 17. Protecting Provider APIs and Monitoring Data

Reconciliation can generate many API calls to list and describe resources. You should:

- Use read-only credentials for inventory scans whenever possible.
- Use separate cleanup permissions for remediation workers.
- Isolate provider accounts/projects by tenant or environment.
- Limit pagination, concurrency, and API rate.
- Apply backoff when the provider rate-limits or is unavailable.
- Never log secrets, raw provider responses, or unnecessary customer data.
- Encrypt findings/evidence if they include sensitive resource metadata.
- Restrict access to dashboards and audit trails.

A scanner that only reads inventory should not have permission to delete resources. Role separation reduces blast radius if orphan detection logic has a bug. The remediation service must perform a final ownership verification before calling delete.

## 18. Testing Quotas and Reconciliation

Tests must cover both accounting and provider drift:

| Test Case | Expected Result |
|---|---|
| Two concurrent reservations exceed quota | Only the valid reservation commits |
| Retry with same operation ID | Does not create a duplicate reservation |
| Provision succeeds | Reservation converts to committed usage exactly once |
| Provision definitively fails | Reservation is released |
| Backend times out after side effect | Reservation held until reconciliation determines outcome |
| Deprovision accepted but provider hasn't deleted yet | Committed usage not released yet if policy counts existing resources |
| Provider inventory has valid resource | Matched via external ID/ownership metadata |
| Resource has no broker owner | Orphan candidate created, not deleted immediately |
| New resource absent due to eventual consistency | Grace period prevents false positive |
| Instance ACTIVE but provider resource missing | `MISSING` finding, does not assume success |
| Provider inventory API unavailable | Marks scan failed/stale, does not flood orphan findings |
| Two scanners run concurrently | Claim/partition prevents duplicate findings or remediations |
| Resource belongs to another broker deployment | Does not misclaim ownership |
| Remediation runs repeatedly | Idempotent, does not delete unrelated resources |
| Quota adjustment | Includes audit reference and applies exactly once |

Use a fake provider inventory that can control when resources appear/disappear, pagination, timeouts, duplicate responses, and eventual consistency. Integration tests against a provider sandbox can confirm tag/ownership mapping without running destructive cleanup in production.

## 19. Example Reconciliation Flow

A reconciliation job can be structured into clear steps:

~~~java
public Mono<ReconciliationSummary> reconcile(
        ProviderScope scope) {

    return inventoryClient.listAll(scope)
            .collectList()
            .flatMap(inventory ->
                    brokerStateRepository.loadManagedResources(scope)
                            .collectList()
                            .map(managed -> matcher.compare(
                                    managed, inventory)))
            .flatMap(findings ->
                    findingRepository.upsert(findings)
                            .thenReturn(summaryOf(findings)));
}
~~~

This is illustrative pseudocode for a small scope. For large inventories, do not collect all data into memory; use pagination, streaming, partitioning, or external sort/join as appropriate. `upsert` must be idempotent by resource reference + finding type + observed state so each scan does not create endless duplicate findings.

Remediation should be a separate pipeline:

~~~java
public Mono<RemediationResult> remediate(
        ReconciliationFinding finding) {

    return ownershipVerifier.verify(finding)
            .filter(OwnershipProof::isCertain)
            .switchIfEmpty(Mono.error(
                    new ManualReviewRequiredException()))
            .flatMap(proof -> remediationService.execute(
                    finding, proof));
}
~~~

Before deleting a resource, `ownershipVerifier` must verify the broker marker, provider account, external resource ID, absence of active operations, and elapsed grace period. If proof is insufficient, stop at manual review. Never let the matcher call provider delete directly.

## 20. Common Mistakes

- Monitoring only quota limits without separating reserved and committed usage.
- Releasing reservations immediately upon HTTP timeout.
- Using provider inventory as the quota ledger without verifying ownership.
- Treating every unmatched resource as an orphan and deleting it automatically.
- Lacking a grace period for eventual consistency.
- Confusing provider API timeouts with resource `NOT_FOUND`.
- Relying on resource names instead of external IDs and ownership metadata.
- Running cleanup directly from the read-only inventory scanner.
- Failing to bound pagination/concurrency, causing reconciliation to overload the provider.
- Overwriting quota usage without an adjustment ledger/audit trail.
- Using tenant/instance/resource IDs as high-cardinality metric labels.
- Failing to display snapshot timestamps, causing operators to trust stale data.
- Skipping active-operation checks before remediation.
- Failing to test worker restarts or two scanners running concurrently.

## Conclusion

Monitoring quotas, orphan resources, and reconciliation errors requires combining the quota ledger, the broker's desired state, and actual inventory from the provider. Separating reserved, committed, and observed usage enables accurate admission control; ownership metadata and a reconciliation loop uncover missing resources, duplicates, orphan candidates, and configuration drift. Because providers exhibit eventual consistency, findings need evidence, grace periods, and confidence levels before remediation. Cleanup requires its own idempotent, auditable workflow that runs only after ownership is verified. Metrics for quota headroom, reservation age, inventory freshness, finding backlog, and reconciliation health enable operators to detect resource leaks early while preventing accidental deletion of valid resources.
