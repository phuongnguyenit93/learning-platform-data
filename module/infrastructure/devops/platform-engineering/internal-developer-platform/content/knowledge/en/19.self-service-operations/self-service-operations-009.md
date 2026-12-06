# Decommissioning Services, Revoking Permissions, and Cleaning Up Resources by Procedure

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is an **internal product** enabling developers to self-create services, provision resources, and deploy through standardized paths. The service catalog, templates, self-service APIs, policies, and automation support the full lifecycle from creation, operation, and ownership transfers through retirement. A mature platform manages the end of a service's life as rigorously as its beginning.

Retiring a service means far more than deleting a Deployment or disabling a pipeline. A service may still hold consumers, traffic, scheduled jobs, queues, database records, backups, DNS records, certificates, cloud resources, service accounts, tokens, vendor integrations, budget commitments, and data retention obligations. Deleting too early causes data loss or outages for other services; keeping resources too long wastes money, enlarges attack surfaces, and leaves orphaned permissions and unowned infrastructure.

The topic **“Decommissioning Services, Revoking Permissions, and Cleaning Up Resources by Procedure”** belongs to the **Self-Service Operations** chapter. It focuses on controllable, verifiable, auditable decommission workflows: confirming rationale and decision makers, mapping dependencies, migrating consumers, handling data per retention/legal holds, revoking permissions, deleting resources in dependency order, and closing the service catalog entry with evidence.

After this lesson, you will be able to:

1. Distinguish deprecation, retirement, disablement, shutdown, and decommission.
2. Identify business owners, service owners, data owners, security owners, and authorities required to approve service retirement.
3. Inventory services, consumers, dependencies, jobs, identities, data stores, and cloud resources.
4. Build migration/communication plans, drain traffic, and verify consumer migration.
5. Classify data to retain, archive, export, or delete per retention and legal holds.
6. Revoke human access, workload identities, credentials, secrets, certificates, and vendor access.
7. Clean up infrastructure following dependency graphs, IaC state, and provider lifecycles.
8. Preserve audit evidence and prove zero remaining traffic, privileges, or orphaned resources.
9. Design state machines/APIs with approvals, idempotency, retries, compensation, and manual gates.
10. Test destructive paths, data deletion, orphan detection, and measure decommission effectiveness.

**Running scenario:** The `legacy-catalog-api` service has been replaced by `catalog-platform-api`. The team must migrate consumers, gradually drain traffic, handle the database and backups, revoke deploy/runtime identities, clean up old infrastructure, retire DNS/certificates, and close chargeback. One unmigrated monthly batch consumer and a backup still inside its retention window illustrate why everything cannot be deleted at once.

Service names, actions, resources, timelines, and APIs in this lesson are **design examples** to be adapted to real policies, providers, and procedures.

## 1. Distinguishing End-of-Lifecycle States

### 1.1. Deprecation Is Not Decommission

| State | Meaning | What Happened | What Must Not Be Assumed |
|---|---|---|---|
| **Active** | Service normally supported | Has owner, runtime, and operational coverage | Does not mean all consumers are active |
| **Deprecated** | Announced future replacement/retirement | Migration path and sunset date published | Service may still serve live traffic |
| **Retiring** | Migration and usage reduction underway | Consumers moving; features may close | Runtime/data have not been deleted yet |
| **Disabled** | New traffic or selected capabilities blocked | Entry point/action turned off | Background jobs, credentials, storage may persist |
| **Shutdown** | Workloads stopped or no longer serving | Runtime processes/replicas halted | Resources, data, identities may still exist |
| **Decommissioned** | Passed gates; in-scope access/resources handled | Catalog/lifecycle closed with evidence | Retained backups/records may persist per policy |
| **Archived** | Metadata/artifacts/evidence kept read-only | Historical lookup supported | Does not mean runtime is running |

Never use the word “deleted” for a service that was merely scaled to zero. Record precisely **which layers stopped, which persist, and which obligations continue**.

### 1.2. Decommissioning Spans Multiple Scopes

- **Application retirement:** stopping APIs, workers, frontends, or batch jobs.
- **Environment retirement:** tearing down an environment like staging/test.
- **Resource retirement:** cleaning up databases, queues, storage, IPs, load balancers, or VMs.
- **Identity retirement:** revoking user/group grants, service accounts, tokens, and certificates.
- **Product retirement:** closing entire capabilities, consumer contracts, support, and budgets.
- **Vendor exit:** ending access, integrations, contracts, and data processing.
- **Data retirement:** archiving, anonymizing, or deleting data per policy.

A service may be shut down while its database remains in retention; a product may be retired while a shared platform resource still serves other teams. Scope must be stated explicitly.

### 1.3. Zero Resource Count Is Not the Sole Definition of Done

A valid decommission may legitimately retain:
- Immutable backups within mandatory retention periods.
- Audit evidence and ownership history.
- Restricted-access data archives.
- Shared DNS zones or certificate authorities.
- Shared database clusters or storage buckets.
- Minimal tombstone metadata in the service catalog.

The objective is zero remaining **active service capability, unauthorized access, unowned operational resources, or unowned spend**, while retained data/evidence fulfills obligations.

## 2. Triggers, Ownership, and Decision Authority

### 2.1. Reasons to Retire a Service

- Service replaced or consolidated.
- Product/feature no longer needed.
- Migration to a new platform or architecture completed.
- Vendor contract ended.
- Service lost ownership or supportability.
- Security/compliance risk forces retirement.
- Operational costs exceed value.
- Temporary test environment or ephemeral resource expired.
- Data retention/deletion policy mandates retiring a legacy system.

### 2.2. Required Roles

| Role | Responsibility in Decommissioning |
|---|---|
| **Business owner** | Decides service/product can retire and accepts business impact |
| **Service owner** | Accountable for inventory, migration, runtime shutdown, and closeout |
| **Receiving service owner** | Absorbs consumers, API contracts, data flows, or replacement capabilities |
| **Data owner** | Approves archival, retention, anonymization, deletion, and legal holds |
| **Security/IAM owner** | Approves access revocation, credential rotation, and security closure |
| **Platform/resource owner** | Verifies cloud, cluster, network, storage, and shared dependencies |
| **Finance/cost owner** | Closes budgets, reservations, licenses, and chargeback |
| **Compliance/legal** | Confirms retention mandates, litigation holds, and regulatory needs |
| **Incident/change manager** | Coordinates if retirement intersects incidents/changes or outage windows |

No single person should decide everything merely because they hold delete permissions. Data owners, security owners, or legal may hold independent sign-off authority.

### 2.3. Decommission Requests Need Scope and Rationale

A request should specify:
- Service ID, display name, environment, and resource scope.
- Retirement reason and replacement service if applicable.
- Current owner and receiving owner.
- Proposed retirement date, sunset date, and deadline.
- Business impact, consumers, and dependency scope.
- Data classification, retention, and legal hold status.
- Open incidents, changes, contracts, and known risks.
- Approval requirements and rollback/hold criteria.
- Coordinator and workstream owners.

If a service lacks an owner, trigger an **orphan service escalation** and appoint an interim accountable owner with mandate before running destructive workflows.

### 2.4. Never Decommission While Unresolved Blockers Remain

| Blocker | Handling |
|---|---|
| Production consumer unmigrated | `BLOCK` traffic shutdown unless business-approved exception |
| Data owner unconfirmed | `BLOCK` data archival/deletion |
| Legal hold unclear | `BLOCK` deletion, preserve evidence |
| Shared resource lacks owner | `BLOCK` resource deletion |
| Active credential compromise | Security-led immediate revocation/containment may take priority |
| Open critical incident | Incident commander decides hold vs. emergency retirement |
| Backups/restores unverified | Do not delete source data until recovery obligations are met |
| Vendor contract still open | Confirm support/data-processing obligations |
| Cost commitments unclear | Assign to finance owner; never assume deleting resources ends billing |

Workflows can split by workstream when one blocker does not block another—e.g., shutting down traffic while holding the database read-only awaiting a legal retention ruling.

## 3. Inventory and Dependency Graphs Before Acting

### 3.1. Service Catalog as Starting Point

Gather:
- API endpoints, domains, routes, ingress/gateway mappings.
- Deployments, StatefulSets, Jobs, CronJobs, functions, and containers.
- Cloud accounts/projects, clusters, namespaces, resource IDs.
- Databases, schemas, tables, queues, topics, caches, and object stores.
- Secrets, certificates, service accounts, workload identities, and API tokens.
- Repositories, pipelines, runners, registries, and artifacts.
- Dashboards, alerts, SLOs, on-call schedules, and incident tooling.
- DNS records, IPs, load balancers, WAF/firewall rules, and network policies.
- Vendor accounts, webhooks, SaaS integrations, and licenses.
- Backups, snapshots, replicas, exports, and archive locations.

Catalogs may be incomplete. Cross-check cloud inventories, runtime labels, billing, IAM, DNS, networking, provider audits, and telemetry.

### 3.2. Classifying Dependencies

| Type | Examples | Question |
|---|---|---|
| **Inbound consumer** | Frontend, mobile app, partner, scheduled client | Who still calls this service? |
| **Outbound dependency** | Database, queue, identity provider, vendor API | What does this service depend on during shutdown? |
| **Shared resource** | Cluster, database, bucket, DNS zone | Does anything else use this resource? |
| **Operational dependency** | Monitoring, paging, secrets manager | Does any automation still interact with it? |
| **Data dependency** | ETL, analytics, reporting, backups | Where is data read or restored? |
| **Identity dependency** | CI runners, service principals, federated roles | Does another workload use this principal? |

### 3.3. Graphs Reveal Ordering and Blast Radius

~~~mermaid
flowchart TD
    ConsumerA["web-store"] --> Legacy["legacy-catalog-api"]
    ConsumerB["batch-reconcile"] --> Legacy
    Legacy --> DB["inventory-db schema"]
    Legacy --> Queue["catalog-events topic"]
    Legacy --> Vendor["vendor-search API"]
    Legacy --> Secret["legacy-api credential"]
    Legacy --> DNS["catalog.internal DNS"]
    NewAPI["catalog-platform-api"] --> DB2["catalog-db"]
    ConsumerA -. "migrate" .-> NewAPI
    ConsumerB -. "pending migration" .-> Legacy
~~~

Graphs should annotate owner, criticality, data classification, and shared status per node/edge. Consumer graphs are often incomplete due to hardcoded URLs, scheduled scripts, dormant clients, or vendor callbacks.

### 3.4. Finding Hidden Consumers

Do not search source code alone. Inspect:
- API gateway access logs and service mesh telemetry.
- DNS query logs and network flow logs.
- Queue producer/consumer inventories.
- Database connection history.
- Scheduled jobs and automation repositories.
- Partner allowlists/webhooks.
- Mobile apps or long-lived client versions.
- Offline batch/DR/failover workflows.
- Credential usage / last-used telemetry.

Seeing zero traffic for a few days does not prove no consumers remain—think monthly reports, quarterly jobs, seasonal workloads, or DR paths. Verify **business cadence and owner attestation** before declaring a consumer dormant.

### 3.5. Assigning Resource Dispositions

Every resource needs a disposition:
- **Migrate:** move to replacement service/resource.
- **Retain:** keep within policy/contract window.
- **Archive:** move to read-only storage.
- **Delete:** approved deletion.
- **Shared:** retain and transfer ownership cleanly.
- **Unknown:** unclear owner/usage; never delete until investigated.

An inventory tracking resource ID, provider, owner, consumers, classification, disposition, dependency order, approver, deletion eligibility, and evidence reference keeps items from falling through the cracks.

## 4. Deprecation and Consumer Migration Plans

### 4.1. Deprecation Requires Clear Notice

Communicate to consumers:
- Which service/API is retiring.
- Replacement endpoint/capability and migration guide.
- Sunset date, shutdown windows, and support contacts.
- Breaking changes and compatibility notes.
- How to test migrations.
- Exception deadlines for straggler consumers.
- Whom to contact if residual traffic persists.

Communicate via catalog/API docs, changelogs, owner contacts, and agreed channels—never relying on a single email when external consumers or slow-updating clients exist.

### 4.2. Versioning and Migration Paths

For versioned APIs:
- Publish deprecation/sunset metadata.
- Maintain contract tests and compatibility windows.
- Provide adapters/redirects where appropriate.
- Document auth scope, schema, error handling, and rate-limit migrations.
- Track traffic by client/consumer identity.
- Define cutover plans and rollback paths.
- Never keep compatibility alive indefinitely if it introduces security risks.

### 4.3. Dual-Run and Cutover

A migration sequence:
1. Deploy replacement service.
2. Sync/copy data per approved strategy.
3. Run contract/integration tests.
4. Shift a canary cohort of consumers.
5. Compare responses, latency, errors, and data correctness.
6. Gradually ramp traffic onto the replacement.
7. Keep the old service in read-only/drain mode briefly if policy allows.
8. Confirm zero valid consumers remain on the old endpoint.
9. Shut down the old service within the change window.

Never run dual-writes without clear conflict resolution, idempotency, and reconciliation. Sensitive data copies and deletions require data owner approval.

### 4.4. Traffic Drain and Graceful Shutdown

Before scaling down:
- Stop accepting new work at gateways/ingress or inside the app.
- Return appropriate status/deprecation headers while still reachable.
- Drain active requests and connections.
- Halt scheduling new jobs.
- Let workers finish or safely requeue in-flight messages.
- Monitor retries, DLQs, unacked messages, and queue lag.
- Confirm session/database connection pools close cleanly.
- Stop consumers in producer-before-consumer dependency order.

Killing workers mid-message risks duplicate or lost work. Understand delivery semantics, ack/lease timeouts, and consumer idempotency.

### 4.5. Zero Traffic Is a Signal, Not Absolute Proof

Size observation windows for:
- Traffic seasonality.
- Job cadences.
- Client release cycles.
- Retry/backoff windows.
- DR/failover test schedules.
- Partner webhook cadences.
- Business reporting cycles.

Combine telemetry with owner attestation. If unexpected traffic surfaces, keep endpoints returning controlled migration errors per plan rather than deleting resources after a brief idle spell.

## 5. Data: Retention, Archival, Anonymization, and Deletion

### 5.1. Data Disposition Requires Separate Approval

Service owners do not unilaterally decide every data fate. Data owners and legal/compliance determine:
- Data category/classification.
- Remaining business purpose.
- Retention periods and legal/regulatory duties.
- Legal holds/litigation/investigations.
- Data-subject deletion requests.
- Data residency/regional constraints.
- Backups/snapshots/replicas/export copies.
- Encryption keys and key retention.
- Archive retrieval SLAs.
- Deletion or archival proof requirements.

### 5.2. Four Data Dispositions

| Disposition | When Used | What Must Be Verified |
|---|---|---|
| **Migrate** | Replacement needs data to operate | Completeness, consistency, access, reconciliation |
| **Retain in place** | Waiting out retention or legal hold | Owner, access controls, cost, deletion date |
| **Archive** | Offline storage for lookup | Integrity, encryption, retrieval tests, retention |
| **Delete/anonymize** | Purpose ended and deletion authorized | Scope, replicas/backups, verification, evidence |

True anonymization must prevent re-identification under the target threat model; swapping names for IDs may only be pseudonymization. Never call data anonymous while mapping tables or re-identification keys persist.

### 5.3. Backups Do Not Vanish When Databases Are Deleted

Inventory:
- Automated backups and PITR logs.
- Manual snapshots and golden images.
- Cross-region replicas.
- Export files in object storage.
- Analytics/data warehouse copies.
- Developer/test dumps.
- Local caches and CI artifacts.
- Vendor-held copies.
- Backup catalogs and retention schedules.

Retained backups need locked access, encryption, owners, and expiry/deletion dates. Prohibited backups must follow provider retention/deletion contracts with documented technical limits.

### 5.4. Legal Holds Override Retention Deletion

When a legal hold applies:
- Halt deletion for the exact hold scope.
- Preserve originals, metadata, logs, and chain of custody.
- Restrict access per legal/security instructions.
- Record hold ID, owner, scope, and start/release conditions.
- Never delete data merely because the app runtime retired.
- Once released, re-evaluate deletion rules.

Never widen legal holds onto unrelated resources—and never lift holds merely because an owner wants to trim storage spend.

### 5.5. Data Deletion Can Be Its Own Workflow

A deletion request should record:
- Dataset/table/object scope and resource IDs.
- Authority/purpose and approver.
- Retention/legal hold check results.
- Primary, replica, backup, cache, and derived data scope.
- Deletion method and provider operation ID.
- Verification method and known limitations.
- Tombstone/audit evidence and completion timestamp.

Never store raw deleted payloads inside audit evidence; record references, counts, hashes/checksums, or provider receipts per policy.

### 5.6. Never Delete Databases Before Checking Consumers and Restore Duties

Before deletion:
- Inspect app traffic and connection history.
- Inspect ETL, reporting, reconciliation, DR, and backup jobs.
- Confirm migrated/replacement data reconciled cleanly.
- Run a restore test if archiving for retrieval.
- Confirm retention/legal hold clearance.
- Verify data owner approval.
- Choose a deletion window and rollback/restore plan.

## 6. Layered Access and Identity Revocation

### 6.1. Human Access

Inventory human/group permissions:
- Service catalog owners/maintainers.
- Source repos, `CODEOWNERS`, and branch permissions.
- CI/CD environments, deployment approvals, and runners.
- Cloud project/account roles.
- Kubernetes RBAC and namespace/cluster bindings.
- Database users, schemas, and privileged roles.
- Observability dashboards, log stores, and incident tooling.
- VPN, bastions, SSH certificates, and support portals.
- Break-glass memberships, JIT grants, and active sessions.

Remove service-specific access per owner and policy—without deleting employee identities needed for other services. Check inherited/nested group memberships and parent-account roles.

### 6.2. Workload Identities

A service may use:
- Kubernetes `ServiceAccount`s.
- Cloud workload identities/federated roles.
- CI/CD service principals.
- Database users and connection identities.
- Queue producer/consumer principals.
- API client registrations.
- Webhook signing identities.
- Scheduled job identities.

Each principal needs an owner, audience, target scope, last-used telemetry, dependent workloads, and revocation procedure. Never revoke a shared principal solely because its name matches the old service; confirm no other workloads use it first.

### 6.3. Credentials and Secrets

Handle:
- API keys, OAuth clients/secrets, PATs, deploy keys.
- SSH keys/certs, mTLS certs, trust bundles.
- DB passwords, queue credentials, signing keys.
- Webhook secrets and vendor tokens.
- Cached credentials in runners, agents, sidecars, and local scripts.

Safe sequence:
1. Locate authoritative secret manager and references.
2. Identify all consumers and last-used signals.
3. If shared, issue replacements or split principals first.
4. Revoke/rotate in dependency order per maintenance plan.
5. Check active sessions, pools, caches, and token expiry.
6. Verify providers reject old credentials.
7. Delete secret versions once retention/security policies allow.
8. Record fingerprints/versions/references—never plaintext.

On active compromise, security containment may require immediate revocation, accepting availability impacts under emergency procedures.

### 6.4. Do Not Confuse Deleting an Identity with Revoking Permissions

User/service principals may need to remain for auditing or other workloads. Separate:
- Disable authentication.
- Remove service-specific grants.
- Revoke tokens/certificates.
- Disable client registration.
- Delete principal object.
- Preserve immutable audit identity mappings.

Delete principals only once owners/providers confirm zero dependencies and retention constraints. Keep tombstone subject references so historical audits stay readable.

### 6.5. Verify Permissions Are Truly Gone

Evidence should include:
- IAM/group membership change IDs.
- Provider policy/role binding references.
- Token/certificate revocation or expiration results.
- Active session termination status.
- Last-used/denied-attempt evidence where applicable.
- Reconciliation checks for inherited permissions.
- Confirming owner and timestamp.

An internal “revoke requested” event does not prove provider removal. On provider timeout, enter **`REVOCATION_PENDING`** with a reconciler and owner.

## 7. Cleaning Up Runtime and Infrastructure in Dependency Order

### 7.1. Shutdown Order Must Match Architecture

Reference sequence:

1. Stop onboarding new consumers and publish sunset notices.
2. Migrate traffic/clients and verify replacement health.
3. Stop scheduled producers, cron jobs, and external triggers.
4. Drain workers/queues and active requests.
5. Put service in read-only/maintenance mode if needed.
6. Stop application workloads.
7. Retain/archive data/backups per policy.
8. Revoke identities and external access once consumers finish.
9. Delete service-specific runtime/network resources.
10. Reassign shared resources once zero legacy consumers remain.
11. Close contracts, DNS, certificates, budgets, and catalog lifecycle cleanly.
12. Verify zero residual resources/access and close.

Order may shift if security containment demands early revocation or dependencies dictate otherwise. Every step needs preconditions and evidence.

### 7.2. Kubernetes Resources

Inventory:
- Deployments, StatefulSets, DaemonSets, ReplicaSets.
- Jobs, CronJobs, HPA, KEDA `ScaledObject`s.
- Services, Ingresses, Gateway API routes.
- ConfigMaps, Secrets, PVCs, PVs, StorageClasses.
- ServiceAccounts, Roles, RoleBindings.
- NetworkPolicies, PodDisruptionBudgets.
- Custom Resources, operators, finalizers.
- Service mesh policies, VirtualServices/DestinationRules.
- Namespaces, quotas, ResourceQuotas.

Never delete a namespace before checking PVC/PV reclaim policies, external load balancers, finalizers, operators, and shared resources. Deleting a namespace can cascade-delete assets beyond the service scope.

### 7.3. Cloud Resources and Resource Graphs

Check:
- Compute instances, node pools, functions, containers.
- Load balancers, target groups, gateways, NAT.
- Databases, caches, queues, buckets, disks.
- Firewalls/security groups, routes, private endpoints.
- IP addresses, DNS zones, certificates, KMS keys.
- Autoscaling groups, scheduled actions, reservations.
- Monitoring, log sinks, backups, snapshots.
- IAM roles, policies, trust relationships, service principals.

Use immutable provider resource IDs and dependency graphs—not just names or tags, since tags go stale and names get reused.

### 7.4. IaC Sources and State

Before deleting:
- Resolve authoritative Terraform/OpenTofu workspace/module or platform source.
- Inspect state backend, locks, resource addresses, and imports.
- Review the plan to see every destroyed object and affected dependency.
- Review replacement/retention settings and provider deletion behavior.
- Execute destroy via an approved pipeline.
- Verify live provider objects are absent or retained as planned.
- Retain state/history per policy and log apply identity and plan reference.

Never delete state files or hand-remove state addresses to clean up. Never drop a resource from config without understanding lifecycle consequences: depending on workflow/provider, that either destroys it unexpectedly or orphans it.

### 7.5. Transfer or Retain Shared Resources

If a database cluster, bucket, namespace, DNS zone, or log sink serves other consumers:
- Transfer ownership and billing to a shared/common owner.
- Split off service-specific schemas, roles, prefixes, or queues safely.
- Delete only service-specific data/permissions.
- Keep the shared resource and update catalog/dependency graphs.
- Record new owner, cost allocation, and operational support.

Never delete a shared bucket just because the retiring service created it. **The creator is not always the sole owner.**

## 8. DNS, Networking, Certificates, and External Integrations

### 8.1. DNS and Endpoints

Before deleting DNS:
- Confirm clients migrated and old endpoint traffic hit zero over the observation window.
- Account for TTLs, caching, and resolver propagation.
- Check CNAME/A/AAAA/SRV records, private zones, and service discovery.
- Check certificate SANs and hostname-bound consumers.
- Check webhook callbacks, allowlists, and partner integrations.
- Keep tombstones or redirects if required by migration contracts.

DNS records may be managed by IaC or platform automation; manual deletion risks controllers recreating them.

### 8.2. Load Balancers, Firewalls, and Networks

Clean up:
- Listeners/rules, target groups, backend pools.
- Security groups/firewall rules and network policies.
- Private endpoints, peering routes, NAT dependencies.
- WAF policies, rate limits, allowlists.
- Static IPs, reserved addresses, public endpoints.

Check for shared rules and traffic paths used by other services. Inspect flow logs and owners before deleting firewall rules.

### 8.3. Certificates and Trust

- Inventory certificates, issuers, SANs, expiries, and consumers.
- Remove service-specific certificate bindings post traffic cutover.
- Revoke certificates upon key compromise or policy mandate.
- Update trust stores and mTLS peer configs.
- Retain certificate metadata/fingerprints for auditing—never private keys.
- Disable auto-renewal jobs/cert controllers so retired certs don't silently reissue.

Removing a certificate binding does not revoke copied certificates; on compromise, revoke at the CA/provider and verify consumers.

### 8.4. Vendor and SaaS Integrations

Inspect:
- Vendor accounts, API clients, delegated OAuth grants.
- Webhooks, callback URLs, signing secrets.
- SFTP accounts, VPN access, support tunnels.
- SaaS seats/licenses and scheduled exports.
- Data processing agreements and retention/deletion attestations.
- Support tickets, escalation contacts, and contract end dates.

Disabling logins is insufficient if API tokens or automation identities remain active. Obtain vendor data deletion/return confirmations per contract and archive proof.

## 9. Costs, Quotas, and Lingering Operational Assets

### 9.1. Billing Doesn't Stop Immediately Upon App Shutdown

Charges can continue from:
- Database storage, backups, snapshots.
- Reserved capacity/committed use.
- Load balancers, NAT gateways, IP addresses, egress.
- Log ingestion, retention, high-cardinality metrics.
- Object storage, archive retrieval, replication.
- Container images, artifacts, build caches.
- SaaS seats, licenses, vendor minimums.
- Support plans, certificates, managed service fees.

Finance owners must distinguish **resource deleted**, **billing stopped**, **commitment released**, and **cost allocation moved**.

### 9.2. Cost Closeout

- Confirm cost center and budget owner.
- Forecast ongoing archive/retention spend.
- Cancel unneeded reservations/commitments where beneficial and permitted.
- Delete approved idle resources.
- Reassign shared resource spend to active owners.
- Reconcile billing across at least one full invoice cycle.
- Record residual recurring costs and accountable owners.

Never cancel a shared commitment simply because one service retired.

### 9.3. Verified Quota and Capacity Release

Once resources delete, update:
- Cloud quotas/limits.
- Cluster capacity allocations.
- Database connection/storage quotas.
- Queue/topic limits.
- IP/address allocations.
- License seats.
- Platform catalog capacity reservations.

Released quota may be claimed by other services; record freed limits to avoid double-counting or misleading capacity reports.

### 9.4. Artifacts and Image Registries

Determine:
- Which images/tags belong exclusively to the service and can delete.
- Whether artifacts share base images or libraries.
- Whether release evidence or SBOMs must be retained.
- Whether rollback windows remain open.
- Registry retention policies and immutable tags.
- Whether any consumer pulls images directly.

Keep artifacts needed for audits/rollbacks within retention windows. Never bulk-delete images by prefix if other services share them.

## 10. Cleanup Order and Safety Gates

### 10.1. Dependency-Aware Cleanup Plan

Each resource entry carries:
- Resource ID/provider.
- Service owner and actual owner.
- Upstream/downstream dependencies.
- Consumer counts / last-used evidence.
- Data classification/retention.
- Disposition: `migrate`/`retain`/`archive`/`delete`/`shared`/`unknown`.
- Destructive action, approver, and preconditions.
- Expected deletion behavior/provider operation.
- Verification method and rollback/restore path.

### 10.2. Example Cleanup Order

| Order | Action | Gate Before Proceeding |
|---:|---|---|
| 1 | Freeze new consumers/changes | Owner and sunset notice confirmed |
| 2 | Migrate consumers/traffic | Contract, SLI, and data checks pass |
| 3 | Stop schedules/producers | Zero scheduled dependencies remain |
| 4 | Drain workers/queues | In-flight work finished |
| 5 | Shut down application runtime | Traffic/health gates confirmed |
| 6 | Archive/retain/delete data | Data owner/legal approvals |
| 7 | Revoke workload/human access | Zero consumers using principals |
| 8 | Delete service-specific infra | Dependency graph shows no shared users |
| 9 | Remove DNS/certs/integrations | Client/cache/trust checks pass |
| 10 | Close cost/quota/catalog | Billing, residual resources, evidence verified |

Security responses can reorder steps—e.g., immediate credential revocation/rotation ahead of consumer migration upon compromise.

### 10.3. Destructive Gates

Before irreversible actions:
- Verify actor/approver and target identity.
- Check legal holds and retention.
- Take snapshots/exports where required and permitted.
- Confirm replacement/migration completeness.
- Check shared dependencies and consumer inventory.
- Review provider plan/diff.
- Verify backup/restore and deletion contracts.
- Require independent confirmation for high-risk deletions.
- Log operation ID and pre/post audit events.

Never replace preflight checks with one blanket dialog. For bulk deletions, display clear resource/object counts, scopes, and exceptions.

## 11. Service Lifecycle API and State Machine

### 11.1. Decommission Request

~~~json
{
  "decommissionId": "DEC-901",
  "serviceId": "legacy-catalog-api",
  "ownerTeam": "team-catalog",
  "reason": "replaced-by-catalog-platform-api",
  "replacementServiceId": "catalog-platform-api",
  "targetDate": "2027-03-01T00:00:00Z",
  "scope": {
    "environments": ["staging", "production"],
    "regions": ["region-a"],
    "resourceGroups": [
      "legacy-catalog-runtime",
      "legacy-catalog-data",
      "legacy-catalog-identities"
    ]
  },
  "dataDisposition": "REVIEW_REQUIRED",
  "legalHoldCheck": "PENDING",
  "consumerMigration": "PENDING"
}
~~~

This JSON is illustrative. The backend must resolve service/resource inventories from catalog and provider sources; clients cannot add out-of-scope resources or bypass data/legal gates.

### 11.2. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DEPRECATION_REQUESTED: owner requests retirement
    DEPRECATION_REQUESTED --> ASSESSING: authority and scope confirmed
    ASSESSING --> BLOCKED: consumer/data/legal/resource blocker
    BLOCKED --> ASSESSING: blocker resolved
    ASSESSING --> DEPRECATED: approvals and notice
    DEPRECATED --> MIGRATING: consumers move
    MIGRATING --> MIGRATION_VERIFIED: traffic and data checks pass
    MIGRATION_VERIFIED --> DRAINING: stop new work and drain
    DRAINING --> SHUTDOWN: runtime stopped
    SHUTDOWN --> DATA_FINALIZATION: archive/retain/delete approved
    DATA_FINALIZATION --> ACCESS_REVOCATION: data disposition verified
    ACCESS_REVOCATION --> RESOURCE_CLEANUP: identities revoked
    RESOURCE_CLEANUP --> VERIFYING: provider resources reconciled
    VERIFYING --> DECOMMISSIONED: evidence and residual checks pass
    VERIFYING --> BLOCKED: residual dependency/resource found
    DEPRECATED --> CANCELLED: retirement withdrawn
    MIGRATING --> ROLLBACK_REQUIRED: migration failed
    ROLLBACK_REQUIRED --> ACTIVE: restore service path
    DECOMMISSIONED --> [*]
    CANCELLED --> [*]
~~~

`SHUTDOWN` does not mean data was deleted; `DATA_FINALIZATION` does not mean credentials were revoked; `RESOURCE_CLEANUP` does not mean all provider resources are gone. Every transition needs its own gate and evidence.

### 11.3. Lifecycle API

~~~http
POST /platform/v1/services/legacy-catalog-api/decommission
Content-Type: application/json

{
  "reason": "replaced-by-catalog-platform-api",
  "targetDate": "2027-03-01T00:00:00Z",
  "replacementServiceId": "catalog-platform-api"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/decommissions/DEC-901
~~~

Polling status:

~~~http
GET /platform/v1/decommissions/DEC-901
~~~

Responses should include lifecycle state, blockers, consumers, data disposition, legal hold, identity/resource inventory, provider operations, approvers, deadlines, and residual costs—never returning plaintext secrets, raw customer data, or out-of-scope permission details.

### 11.4. Durable Orchestration and Idempotency

Decommissions span multiple providers and can be interrupted. Orchestrators need:
- Durable workflow state and per-step operation IDs.
- Idempotent adapters for drain/disable/revoke/delete/verify.
- Bounded retries with backoff and rate limits.
- Actual-provider-state reconciliation before retrying.
- Dependency-aware ordering.
- Human approval gates for data/destructive steps.
- Compensation/restore for reversible steps.
- Manual intervention for unrecoverable steps.
- Deadlines, owners, and escalations for blockers.

If a delete API times out, never spam blind retries; query the provider to see whether the resource deleted, is deleting, or stays active.

### 11.5. Tombstones and Service Catalog History

Post-decommission, retain a minimal record:
- Service ID, prior owners, lifecycle timestamps.
- Replacement service and migration references.
- Decommission ID, rationale, and approvals.
- Retained data/archive refs and scheduled deletion dates.
- Provider resources deleted, shared, or retained.
- Identity revocation evidence.
- Residual costs or legal holds.
- Audit/evidence references.

Tombstones prevent accidentally reusing retired service IDs and preserve historical traceability—without storing secrets or unnecessary data.

## 12. Audit Evidence and Proving Decommission Completion

### 12.1. Event Taxonomy

| Event | Meaning |
|---|---|
| `service.deprecation.requested` | Requester and rationale |
| `service.decommission.approved` | Business/owner approvals |
| `service.inventory.snapshot` | Inventory/resource graph snapshot |
| `consumer.migration.started`/`completed` | Consumer migration progress |
| `traffic.drain.started`/`completed` | Drain status and observed traffic |
| `workload.shutdown` | Runtime shutdown result |
| `data.archive.created` | Archive reference and integrity |
| `data.deletion.requested`/`completed` | Scope and provider deletion proof |
| `access.revocation.requested`/`completed` | Principal and provider outcome |
| `resource.deletion.requested`/`completed` | Resource/provider operation |
| `dns.record.removed` | DNS update proof |
| `certificate.revoked` | CA/provider verification |
| `vendor.access.terminated` | Vendor grants/contracts closed |
| `cost.allocation.closed` | Finance closeout |
| `service.decommission.verified` | Residual verification checks |
| `service.decommission.completed` | Final lifecycle closure |

### 12.2. Evidence Records

Each event should capture:
- Event ID, type, and schema version.
- `occurredAt`, `observedAt`, `ingestedAt`.
- Actor, approver, executing principal.
- Service ID, resource UID/provider ID, and owner.
- Decommission ID, incident/change/legal hold references.
- Disposition, policy version, and approval reference.
- Provider operation ID and outcome.
- Evidence reference/hash and verification method.
- Retention classification and redaction metadata.

### 12.3. Multiple Independent Sources

Correlate:
- IDP workflow/catalog state.
- Cloud provider inventory/audits.
- Kubernetes API/runtime observations.
- IAM effective-permission queries.
- DNS/network flow and gateway logs.
- Database/queue/backup inventories.
- Billing/cost reports.
- Vendor closeout confirmations.
- Data deletion/archive receipts.

An internal `resource.deleted` event means little if the cloud provider still holds the object. A zero-traffic dashboard doesn't disprove a monthly batch job. Evidence must document **observation source and limits**.

### 12.4. Completeness and Integrity

- Append-only audit events for state transitions.
- Correlation IDs tying service, decommission, resources, and provider ops.
- Deduplication and retry reconciliation.
- Inventory/telemetry gap detection.
- Immutable evidence where policy dictates.
- Access auditing for archives and deletion records.
- Ownership history/tombstones retained per policy.
- Explicit `UNKNOWN` flags whenever a provider cannot be verified.

Never mark `COMPLETED` while a critical resource remains `UNKNOWN`; transition to `BLOCKED` or `RESIDUAL_REVIEW` with owner and deadline.

### 12.5. Proving Zero Residual Access and Resources

A closeout report should break down:
- Runtime workloads: absent/stopped/retained.
- Traffic/consumers: zero or migrated, plus observation window.
- Human access: service-specific grants removed.
- Workload identities: disabled/revoked or shared owner confirmed.
- Credentials/certs: revoked/expired and verified.
- Data: deleted/archived/retained with owner and expiry.
- Infrastructure: deleted/shared/retained by resource ID.
- DNS/network/vendor: removed/retained with rationale.
- Cost: stopped/transferred/remaining commitments.
- Audit/catalog: tombstone and evidence retained.

Avoid a blanket “all clean” status when legitimate retained resources exist; state their explicit dispositions.

## 13. Rollback, Cancellation, and Recovery Boundaries

### 13.1. Before Shutdown

While deprecation/migration is incomplete:
- Cancel the retirement request per approval.
- Retain existing source, runtime, and permissions.
- Notify consumers and owners.
- Close or maintain migration tasks as needed.
- Record cancellation rationale and evidence.

### 13.2. Post-Shutdown, Pre-Deletion

Recovery options:
- Restart/redeploy workloads from retained artifacts.
- Restore configuration and traffic routes.
- Re-enable valid non-compromised credentials/permissions if not yet revoked.
- Repoint DNS/gateways.
- Verify data consistency and replay safety.

Never automatically re-enable credentials revoked for security incidents; issue fresh credentials and update consumers instead.

### 13.3. Post Data Deletion or Key Destruction

Some steps cannot be undone:
- Hard-deleted databases/objects past retention.
- Crypto-shredding after key destruction.
- Purged backups past retention.
- Vendor-side data deletion.
- Released IPs/hostnames claimable by third parties.
- Certificate revocation.

Recovery then requires restoring from surviving backups/replicas, reconstructing from upstream systems, or accepting business data loss. **Never promise rollback once data or encryption keys are gone.**

### 13.4. Cancellation Must Halt Unstarted Destructive Steps

If a decommission is cancelled:
- Halt pending destructive actions.
- Query status of in-flight provider deletions.
- Never assume deletion stopped just because the workflow cancelled.
- Restore routing/ownership where needed.
- Preserve legal/retention states.
- Record which resources deleted and which remain.
- Build a recovery plan for partial deletions.
- Notify affected owners and consumers.

## 14. Case Study — Retiring `legacy-catalog-api`

### 14.1. Context

`catalog-platform-api` replaced `legacy-catalog-api`. Two consumers migrated; a monthly batch job still hits the old endpoint. The old database schema contains records still within retention. The legacy API still holds a service account, DNS record, certificate, and cloud load balancer.

### 14.2. Inventory and Migration

1. Business owner approves sunset date; service owner initiates `DEC-901`.
2. Catalog resolver maps APIs, runtimes, DB schema, queue, secrets, pipeline, and network resources.
3. Access logs show `web-store` migrated while `batch-reconcile` still calls monthly.
4. Batch team accepts migration task and runs contract tests against `catalog-platform-api`.
5. Dual-read/compare runs per data policy, verifying records and error handling.
6. Batch job cuts over and completes one clean monthly cycle.
7. Traffic, DNS, and DB connections are observed over the cadence window.

Never treat a quiet first week as proof when a monthly batch job hasn't run yet.

### 14.3. Shutdown and Data Disposition

1. Stop scheduling new work once batch migration verifies.
2. Drain queues and let in-flight messages finish.
3. Put the legacy API into maintenance/read-only mode during the announced window.
4. Stop workloads and confirm gateway routes are removed.
5. Data owner confirms the schema needs archiving for retention; no legal hold applies.
6. Create encrypted archive, verify checksums, and test retrieval.
7. Retain existing backups until approved expiry; do not delete early.
8. Schedule post-retention deletion task.

### 14.4. Identity and Resource Cleanup

1. Revoke the service account/API token exclusive to the legacy API.
2. Confirm `batch-reconcile` no longer touches old credentials.
3. Remove service-scoped deployment/pipeline permissions.
4. Delete load balancer/target groups after gateway migration completes.
5. Remove DNS records after TTL/consumer validation.
6. Revoke unused certificates and archive CA proof.
7. Destroy cloud resources via IaC pipeline after plan review.
8. Transfer shared DB cluster, archive, and audit records to their ongoing owners.

### 14.5. Definition of Done

- Zero valid consumers call legacy endpoints.
- Monthly batch migrated and ran successfully.
- Runtime shut down with zero active traffic/workers.
- Data archival/retention approved with owners and expiries.
- Service-specific human/workload access revoked and verified.
- Service-specific infra/DNS/certs/vendor access resolved.
- Shared resources transferred rather than deleted.
- IaC/catalog/billing reflect final state.
- Tombstone, evidence, and future deletion tasks persisted.

## 15. Failure Modes and Recovery

### 15.1. Scenario Table

| Failure | Consequence | Response |
|---|---|---|
| Unmigrated consumer | Outage post-shutdown | Hold, notify owner, migrate or approve exception |
| Missed dormant monthly job | Periodic outage | Match observation window to business cadence |
| Unfinished in-flight queue work | Duplicate/lost messages | Drain/requeue and verify delivery semantics |
| Unclear data owner/legal hold | Non-compliant deletion | Block deletion, preserve scope |
| Backup purged prematurely | Unrecoverable data | Halt deletion, restore if possible, escalate incident |
| Shared resource deleted accidentally | Multi-service outage | Halt/restore, dependency incident |
| IAM revoke times out | Access may linger | `REVOCATION_PENDING`, provider query/reconcile |
| Shared workload identity | Breaks sibling services | Split principals or transfer ownership |
| External secret re-syncs | Old credential returns | Update authoritative secret store and verify |
| Stale IaC destroy plan | Destroys out-of-scope assets | Replan/review; cancel before apply |
| K8s namespace delete cascade | Wipes PVCs/CRs/shared objects | Preflight dependencies/finalizers/reclaim policies |
| Unexpired DNS cache | Clients still hit old endpoint | Keep safe response/compatibility window |
| Premature cert revocation | Breaks mTLS consumers | Inventory SANs/consumers, stage trust migration |
| Active vendor token | Unintended lingering access | Revoke API grants/tokens/sessions and verify |
| Billing persists post-shutdown | Ongoing spend | Inventory residual resources/commitments |
| Lost audit events | Unprovable closeout | Outbox/provider log reconciliation/gap record |
| Workflow cancelled mid-delete | Partial deletion | Query provider state and plan recovery |
| Reused resource name | Confused audits/tombstones | Rely on immutable IDs and tombstones |

### 15.2. Partial States Must Be Visible

States can include:
- **MIGRATION_PENDING:** consumers unfinished.
- **SHUTDOWN_VERIFIED:** runtime halted, data/access pending.
- **DATA_RETAINED:** data held for retention/legal hold.
- **ACCESS_REVOCATION_PENDING:** provider revocation unconfirmed.
- **RESOURCE_DELETE_PENDING:** provider deleting or timed out.
- **RESIDUAL_REVIEW:** shared/unknown resources remain.
- **COST_CLOSE_PENDING:** billing/commitments open.
- **DECOMMISSION_BLOCKED:** blocker awaits owner decision.

Never display `COMPLETED` simply because a Deployment scaled to zero or a delete API returned 202.

### 15.3. When Should a Service Stay Read-Only?

A read-only/drain phase is warranted when:
- Consumers still need historical lookups.
- Migration is incomplete yet new writes must stop.
- Data reconciliation requires comparison.
- Legal/compliance requires accessible records.
- The replacement service still lacks full compatibility.

Read-only mode needs access scope, expiry, owner, and auditing—it remains an operational service with ongoing costs and security duties.

## 16. Testing Decommission and Destructive Workflows

### 16.1. Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Approval | Owner/business/data/security approve | Unauthorized requester |
| Inventory | Full resource graph | Stale catalog/missing provider resource |
| Consumer migration | Contract and traffic checks pass | Dormant monthly consumer |
| Traffic drain | Active requests/jobs drain | Killing in-flight work |
| Queue | Clean ack/requeue | Lost/duplicate messages |
| Data | Policy-compliant archive/delete | Active legal hold or unexpired retention |
| Backup | Verified restore/retrieval | Missing/unreadable snapshot |
| Identity | Verified scoped revocation | Nested/shared workload identity |
| Credentials | Old tokens/certs rejected | Cached credentials/sessions survive |
| Infrastructure | Properly scoped IaC plan | Shared resource in destroy plan |
| DNS/network | Endpoints/rules cleanly removed | Active caches/partner callbacks |
| Vendor | Delegated grants ended | Active tokens/VPN |
| Cost | Billing stopped/transferred | Lingering reservations/backups |
| Audit | Events/provider receipts linked | Missing evidence/gaps |
| Cancellation | Halts/compensates destructive steps | Provider deletion keeps running |
| Catalog | Tombstone and retained items listed | Service ID reused early |

### 16.2. Priority Negative Tests

1. Owner requests decommission without business approval → never enters destructive phase.
2. Service with monthly consumer hasn't passed observation window → migration gate fails.
3. Legal hold status `UNKNOWN` → blocks delete/archive mutations.
4. Shared database cluster appears in destroy plan → policy forces platform/data review.
5. Service account used by another workload → blocks revoking/deleting principal.
6. Human user removed from service group while nested group retains access → revocation incomplete.
7. Credential revoke API times out → stays pending and reconciles.
8. Queue holds unacked messages → blocks forced worker shutdown.
9. Archive checksum mismatches → blocks deleting source data.
10. Archive fails retrieval test → holds blocker open.
11. DNS queries appear during monthly job window → blocks deleting record.
12. Certificate SAN shared by another service → blocks full cert revocation.
13. Terraform plan includes out-of-scope resources → cancels/flags review.
14. Namespace delete affects unclear Retain/Delete PVCs → blocks.
15. Vendor login disabled while API token stays live → access closure fails.
16. Cost dashboard shows ongoing charges post-deletion → opens residual cost task.
17. Workflow cancels while provider delete runs → reconciles operation state.
18. Duplicate `data.deleted` event → idempotency prevents deleting another object.
19. Request to reuse service ID before tombstone retention expires → rejects or requires explicit successor link.
20. Audit source stops emitting → closeout refuses assuming success.

### 16.3. End-to-End Rehearsal

~~~text
1. Create decommission request on sandbox service.
2. Resolve owner, resource inventory, and consumer graph.
3. Run readiness/legal/data/security approvals.
4. Migrate test consumer and verify contract/traffic.
5. Stop schedules, drain requests/queues, and shut down workload.
6. Archive synthetic data and verify retrieval/checksums.
7. Revoke test human/workload identities and credentials.
8. Delete service-specific infra via IaC test plan.
9. Verify DNS/network/vendor/cost dispositions.
10. Simulate provider timeouts, shared resources, and cancellations.
11. Reconcile actual provider state and residual inventory.
12. Save tombstone, evidence, and closeout report.
~~~

Use synthetic data, sandbox identities, and disposable resources. Never test destructive workflows on live production data or resources.

## 17. Measuring Decommission Effectiveness

### 17.1. KPIs

| Metric | Meaning |
|---|---|
| **Decommission lead time** | Accepted request to verified close |
| **Consumer migration coverage** | Share of consumers migrated or granted approved exceptions |
| **Residual traffic rate** | Traffic still hitting endpoints past shutdown target |
| **Access revocation completion** | Share of grants/credentials provider-verified revoked |
| **Orphan identity count** | Unowned or consumerless principals/credentials |
| **Residual resource count** | Active/unknown resources left after closeout |
| **Residual cost** | Ongoing spend post-effective-shutdown |
| **Data disposition completeness** | Data scope with approved migrate/retain/archive/delete plan |
| **Backup retention compliance** | Backups kept/purged per retention and legal holds |
| **Evidence completeness** | Workflows holding full approvals, receipts, and verification |
| **Shared resource misclassification** | Resources tagged dedicated despite having other consumers |
| **Post-shutdown incident rate** | Incidents from missed consumers/dependencies |

### 17.2. Metric Definitions

~~~text
access_revocation_completion =
  service_grants_and_credentials_provider_verified_revoked
  / service_grants_and_credentials_requiring_revocation

consumer_migration_coverage =
  consumers_migrated_or_approved_exception
  / identified_consumers_in_scope

residual_resource_rate =
  active_or_unknown_service_resources_after_closeout
  / inventoried_service_resources

residual_cost =
  billed_cost_for_retired_service_scope
  after_shutdown_effective_date

data_disposition_completeness =
  data_objects_with_approved_final_disposition
  / identified_data_objects
~~~

Define denominators cleanly. Do not count policy-retained backups as cleanup failures—yet track their spend and expiry.

### 17.3. Hypothetical Scorecard Example

In a month with 12 decommission requests:
- 7 verified `COMPLETED`.
- 2 `BLOCKED` by unmigrated consumers.
- 1 `DATA_RETAINED` awaiting retention expiry.
- 1 `ACCESS_REVOCATION_PENDING` due to a shared workload identity.
- 1 `RESIDUAL_REVIEW` due to ongoing DNS traffic.

Do not cite 7/12 as a simple success rate without breaking down the other states. The 2 consumer blockers reflect migration work; retained data is a valid obligation; shared identities and residual DNS need owner action. Dashboards should separate **blocked for safety, pending retention, pending revoke, residual traffic, and verified complete**.

### 17.4. Measuring Risk Reduction and Developer Experience

Track:
- Time spent hunting owners, resources, and dependencies.
- Manual platform-team interventions.
- Share of decommissions with automated resource inventories.
- Discovered orphan identities/permissions.
- Accuracy of shared resource classification.
- Real cost savings across one or more billing cycles.
- Share of migrations/transfers with acceptance evidence.
- Audit retrieval latency.

Never optimize for faster deletion by skipping retention checks, consumer cadence windows, or provider verification.

## 18. Anti-Patterns and Design Principles

| Anti-Pattern | Risk | Better Approach |
|---|---|---|
| Only scaling workloads to zero | Data, IAM, DNS, spend persist | Full lifecycle inventory |
| Deleting by name/tag | Destroys shared resources | Immutable provider IDs and dependency graphs |
| Trusting brief zero-traffic windows | Misses monthly/seasonal jobs | Cadence-matched observation windows |
| Deleting databases before data approval | Data loss/retention violations | Data disposition and legal-hold gates |
| Assuming backups self-expire | Uncontrolled shadow copies | Backup inventory, owners, expiries |
| Revoking shared service accounts | Outages for sibling workloads | Consumer mapping and identity splitting |
| Disabling login while keeping API tokens | Lingering access | Credential/token/session inventories |
| Deleting namespaces without checking PVCs | Lost storage/shared objects | Inspect reclaim/finalizers/operators |
| Destroying shared cloud infra | Multi-service outages | Shared-owner reviews and resource graphs |
| Hand-deleting IaC state | Orphaned resources or wrong destroys | Provider-aware plan/destroy workflows |
| Deleting DNS immediately | Cached/slow clients break | Drain, TTLs, observation, fallbacks |
| Revoking shared certificates | Breaks mTLS consumers | SAN/consumer inventory and staged trust rotation |
| Only disabling vendor logins | API tokens/VPNs stay active | Full delegated access revocation |
| Ignoring residual billing | Ongoing cloud charges | Cost closeout and billing checks |
| No tombstones | Lost ID/owner history | Retained lifecycle metadata |
| Marking `COMPLETED` while revokes pend | Lingering privileges | Provider-confirmed revocation gate |
| Blindly retrying deletes on timeout | Unpredictable side effects | Query/reconcile actual provider state |
| Auto-deleting on expiry | Can wipe legal-hold data | Human gates and explicit dispositions |
| Missing cancellation/partial states | Unrecoverable workflows | Durable state machines/compensation |
| Not tracking orphan resources | Accumulating risk and spend | Residual inventories and alerts |

Core principle: **a service decommission is complete only when consumers, data, identities, resources, costs, and ownership all have explicit, verified dispositions**.

## 19. Implementation Roadmap in an IDP

### Phase 1 — Inventory and Lifecycle Model

1. Standardize service lifecycle states and decommission triggers.
2. Identify business/service/data/security/platform owners.
3. Connect catalog with cloud/runtime/IAM/DNS/billing inventories.
4. Build dependency graphs and consumer discovery.
5. Classify resource dispositions.
6. Pick a clearly bounded pilot service.

**Output:** inventory with owners, consumers, dispositions, and evidence references.

### Phase 2 — Policies and Approvals

1. Define sunset/notice requirements.
2. Define data retention, legal hold, and deletion policies.
3. Define access/identity revocation policies.
4. Build destructive gates and separation of duties.
5. Set observation windows by service cadence.
6. Define shared-resource, vendor, and cost-owner approvals.

**Output:** decommission policies parameterized by service criticality and data class.

### Phase 3 — Workflows and Provider Adapters

1. Build request APIs and durable state machines.
2. Build adapters for traffic drain, shutdown, archival, revocation, and deletion.
3. Integrate IaC plan/destroy and provider resource verification.
4. Integrate IAM effective permissions and token/cert revocation.
5. Integrate DNS/network/vendor/cost closeout.
6. Add idempotency, retries, reconciliation, and compensation.
7. Persist audit evidence and tombstones.

**Output:** end-to-end executable decommission workflow in a sandbox.

### Phase 4 — Pilot and Testing

1. Pilot a service with an existing replacement and clear owner.
2. Rehearse consumer migration, queue draining, and rollback.
3. Test legal holds, backup retention, and archive retrieval.
4. Test shared resources, nested groups, and workload identities.
5. Simulate provider timeouts, cancellations, and partial deletions.
6. Measure residual traffic, access, resources, and costs.

**Output:** support matrix, runbooks, and per-gate evidence.

### Phase 5 — Continuous Operations

1. Apply workflows across deprecations, vendor exits, and env cleanups.
2. Periodically scan for orphaned services, identities, and resources.
3. Track pending revocations, deletions, retention expiries, and costs.
4. Audit tombstones and evidence retention.
5. Keep consumer/dependency graphs current as services change.
6. Embed decommission readiness into onboarding templates.
7. Conduct postmortems on any accidental or incomplete cleanups.

**Output:** decommission operated as a managed lifecycle capability alongside creation and runtime operations.

### 19.1. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Business owner | Approves retirement and accepts business impact |
| Service owner | Coordinates inventory, migration, shutdown, and closeout |
| Receiving service owner | Absorbs consumers, data, or capabilities |
| Data owner | Retention, legal holds, archival, and deletion |
| Security/IAM | Revokes access, credentials, and certificates |
| Platform/resource owner | Runtime/cloud/network cleanup and shared resources |
| Finance/cost owner | Budgets, billing, reservations, and quotas |
| Legal/compliance | Holds, records, and regulatory mandates |
| Vendor manager | Contracts, vendor access, and data return/deletion |
| IDP product owner | Workflows, APIs, adapters, evidence, and metrics |

## 20. Checklist and Practical Exercises

### 20.1. Pre-Decommission Checklist

**Decisions and Ownership**
- [ ] Business owner and service owner approve retirement.
- [ ] Receiving owner/replacement service confirms capability.
- [ ] Data, security, platform, finance, and legal owners identified.
- [ ] Scope, target date, sunset date, and rationale recorded.
- [ ] Open incidents/changes/contracts assigned owners and decisions.

**Inventory and Consumers**
- [ ] Catalog reconciled against runtime/cloud/IAM/DNS/billing inventories.
- [ ] APIs, scheduled jobs, batch, partners, and dormant consumers discovered.
- [ ] Dependency graph tags owners and shared resources.
- [ ] Resources carry dispositions: `migrate`/`retain`/`archive`/`delete`/`shared`/`unknown`.
- [ ] Observation window covers monthly/seasonal/DR cadences.

**Migration and Shutdown**
- [ ] Replacement service and contract tests pass.
- [ ] Data migration/reconciliation approved by data owner.
- [ ] Consumer traffic migrated and verified.
- [ ] Schedules/producers halted in order.
- [ ] Requests, queues, and active sessions drained.
- [ ] Runtime shutdown verified.

**Data and Security**
- [ ] Retention/legal holds checked.
- [ ] Backup/snapshot/replica/export/archive inventory complete.
- [ ] Archive retrieval/checksums tested if applicable.
- [ ] Data deletion scope/approval/evidence clear.
- [ ] Human/workload identities and shared principals classified.
- [ ] Secrets/tokens/certificates/vendor access revoked/rotated.
- [ ] Provider-side permission/revocation states verified.

**Infrastructure and Closeout**
- [ ] IaC plan/destroy reviewed against resource IDs.
- [ ] Kubernetes finalizers, PVCs, PVs, and shared resources checked.
- [ ] DNS, networks, load balancers, and certificates verified.
- [ ] Registry artifacts, logs, and backups carry clear dispositions.
- [ ] Billing, reservations, licenses, and quotas closed or transferred.
- [ ] Residual resources/costs carry owners and expiries.
- [ ] Tombstone, audit evidence, and closeout report preserved.
- [ ] Decommission blocked from `COMPLETED` while critical states remain `UNKNOWN`.

### 20.2. Exercise A — Retiring a Replaced Service

`legacy-catalog-api` was replaced by `catalog-platform-api`. `web-store` migrated, while monthly `batch-reconcile` still calls the old endpoint. The database holds data still under retention.

Do the following:
1. Define consumer discovery and observation window.
2. Design batch migration and contract tests.
3. Choose timing for traffic drain and shutdown.
4. Determine data disposition and backup expiry.
5. List identities, DNS, certificates, and resources to revoke/delete.
6. Write Definition of Done and residual tasks.

**Passing criteria:** never shut down before verifying the monthly consumer, and never delete data ahead of retention gates.

### 20.3. Exercise B — Shared Workload Identity

A service account for `legacy-catalog-api` is also used by `reporting-job` and an old CI runner.

Do the following:
- Inventory real consumers and effective permissions.
- Design separate new principals per workload.
- Migrate the job and runner.
- Revoke the old principal once zero dependencies remain.
- Verify providers reject old tokens.
- Keep audit subject mappings without storing secrets.

### 20.4. Exercise C — Legal Hold and Backups

The primary database can be deleted post-migration, yet one snapshot sits under a legal hold and automated backups retain for 30 days.

Do the following:
1. Separate dispositions for primary DB, held snapshot, and backups.
2. Specify who can release the legal hold.
3. Design encrypted archive/access policies.
4. Schedule post-retention deletion tasks.
5. Select evidence proving archive integrity and deletion.
6. Assign cost ownership during backup retention.

### 20.5. Exercise D — Partial Deletion and Provider Timeouts

An IaC destroy times out after deleting a load balancer; the database stays active, IAM revocation status is unclear, and the workflow cancels.

Do the following:
- Query live provider state per resource.
- Identify remaining operation IDs and dependency order.
- Decide between rollback/restore vs. resuming decommission.
- Avoid blind delete retries.
- Assign owners to `REVOCATION_PENDING` and `RESOURCE_DELETE_PENDING`.
- Update catalog state and audit timeline.

### 20.6. Exercise E — Scorecard Evaluation

In one month with 12 requests: 7 completed, 2 consumer-blocked, 1 data-retained, 1 access revocation pending due to shared identity, 1 residual DNS traffic.

Do the following:
1. Categorize states and decide which are protective blockers.
2. Calculate metrics with explicit denominators.
3. Propose alerts for orphan identities and residual traffic.
4. Suggest one catalog/dependency discovery improvement.
5. Explain why retained data is not a cleanup failure yet still carries cost and ownership.

### Self-Check Questions

1. How do deprecation, shutdown, and decommission differ?
2. Why does scaling workloads to zero not complete retirement?
3. Which owners must participate in retirement decisions?
4. How do you find hidden consumers outside source code?
5. When is zero observed traffic insufficient to delete an endpoint?
6. Why must data disposition stay separate from service shutdown?
7. How do legal holds affect deletion?
8. Where can backups and snapshots hide?
9. Why does deleting an identity differ from revoking permissions?
10. How do you handle shared workload identities?
11. Why drain queues before stopping workers?
12. What cascades can deleting a Kubernetes namespace trigger?
13. How should Terraform state, config, and destroy plans coordinate?
14. How do DNS caches and certificate trust affect cutovers?
15. Why can billing persist after application shutdown?
16. What purpose does a tombstone serve?
17. When a provider delete times out, why not retry blindly?
18. What criteria permit marking `COMPLETED`?
19. How do you distinguish validly retained resources from orphaned ones?
20. Which KPIs reflect safe decommissioning and real cost savings?

**Completion criteria:** connect **retirement decision → owner/consumer inventory → migration and traffic drain → data disposition → identity revocation → dependency-aware resource cleanup → cost/catalog closeout → provider verification → tombstone and audit**.

## Conclusion

**Decommissioning services, revoking permissions, and cleaning up resources by procedure** is an indispensable part of IDP lifecycle management. A service may stop serving live requests while scheduled jobs, data, backups, identities, certificates, DNS, shared infrastructure, and billing keep running. Therefore, decommissioning must start with inventories and dependency graphs, secure owner/approver sign-offs per disposition, migrate consumers and drain work before shutting down, and process data under retention and legal holds.

Permissions must be revoked across human and workload identities, credentials, sessions, and provider grants; infrastructure must tear down via dependency-aware plans, reviewed IaC destroys, and provider-state verification. Shared resources and retained archives require new owners or clear expiries. Whenever providers time out, legal holds are unclear, or consumers linger, workflows must surface `BLOCKED`/`PENDING` states with owners rather than assuming completion.

A complete decommission does not mean everything was deleted. It means **every service capability ended on plan, consumers migrated safely, unneeded access was revoked with proof, remaining assets have clear owners and retention limits, and the entire lifecycle is auditable**.
