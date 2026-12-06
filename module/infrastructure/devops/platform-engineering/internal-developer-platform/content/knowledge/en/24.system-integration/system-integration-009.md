# Testing the Ability to Remove or Replace a Provider Without Data Loss

A system can integrate quickly with a cloud provider, database, SaaS, identity provider, artifact registry, or observability service. Yet once that service becomes part of the product, leaving the provider can be far harder than starting with it. Data locked in proprietary formats, quirky API behaviors, workflows tied to exclusive features, provider-managed encryption keys, and data egress fees can turn replacement into an expensive or risky undertaking.

An Internal Developer Platform (IDP) should help teams evaluate how easily they can exit a service before building deep dependencies on it. That does not mean every component must be swappable instantaneously. The goal is knowing who owns the data, how it can be exported, which dependencies must change, how long transition takes, and what conditions prove data transferred completely.

In `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, exit readiness should be treated as a first-class property of integrations and catalog services. This lesson explains how to evaluate portability, prepare data and integration contracts, plan migrations, execute cutovers, and verify service termination without losing data or leaving stale access behind.

## 1. Why Test the Ability to Leave a Provider?

A provider that fits well at selection time may cease to fit later due to pricing, security requirements, data residency, performance, strategic shifts, or service quality. Organizations may also need to move from SaaS to self-hosted systems, switch cloud regions, or consolidate multiple platforms.

Without early preparation, replacement can run into:

- Inability to export all data or metadata via API.
- Data stored in proprietary formats difficult to convert to another system.
- Rate-limited export APIs lacking consistent snapshots.
- Inability to migrate encryption keys, secrets, identities, or permissions.
- Workflows relying on proprietary features absent from the target system.
- Applications tightly coupled to vendor-specific endpoints, event schemas, or retry semantics.
- Egress, licensing, or migration support costs far higher than anticipated.
- Prolonged dual-run periods causing data divergence between systems.
- Inability to prove all data moved cleanly or was safely deleted at the old source.

Exit readiness testing surfaces these risks before a migration becomes urgent. Once limits are clear, platform teams can choose to reduce coupling, keep data replicas, standardize interfaces, or accept intentional lock-in with an explicit plan.

## 2. Distinguishing Portability, Interoperability, and Replaceability

Three related concepts that are not identical:

| Concept | Meaning | Example |
|---|---|---|
| Portability | Ability to move data, config, or workloads to another environment | Exporting a database into a format importable by another DBMS |
| Interoperability | Ability of distinct systems to exchange data and coordinate | Two services exchanging events per a published schema |
| Replaceability | Ability to swap one provider for another with bounded change and disruption | Replacing a ticketing SaaS while apps keep using a stable adapter and contract |

A system with a clean API does not automatically have portability. An API might allow reading individual records while lacking full exports of history, attachments, or audit metadata. Nor does an open file format guarantee easy replacement if applications rely deeply on provider-specific transactions, queries, or workflows.

Evaluate data, APIs, behavior, operations, security, and contracts together. Exit readiness is more than asking "is there an export button?"

## 3. Defining the Scope That Must Be Portable

Before evaluating a provider, identify what must be preserved or recreated upon leaving the service.

### 3.1. Business Data

Includes primary records, relationships, states, histories, attachments, files, and metadata required to continue operating. For instance, replacing a ticketing SaaS requires exporting not only open tickets, but also comments, statuses, assignees, links, attachments, and change histories if business workflows depend on them.

### 3.2. Configuration and Metadata

Includes schemas, indexes, constraints, retention, routing, dashboards, alerts, automation rules, templates, workflows, and tenant configurations. Exporting raw data without the supporting configuration may fail to reproduce prior behavior.

### 3.3. Identities and Permissions

Inventory users, groups, service accounts, workload identities, role mappings, permissions, API clients, and trust relationships. Not all credentials can or should be exported verbatim. Typically, fresh identities are provisioned on the target provider, permissions mapped across, and old credentials revoked post-cutover.

### 3.4. Integrations and Events

Includes API consumers, webhooks, event subscriptions, queues, scheduled jobs, callbacks, DNS, certificates, network rules, and connectors. These integrations may continue sending data to the old provider even after the primary application moves.

### 3.5. Evidence and Operational Data

Identify logs, audit events, metrics, traces, backups, snapshots, SBOMs, provenance, and reports required for compliance or operations. Moving all raw telemetry may be unnecessary, yet retention windows and storage locations for required evidence must be defined.

### 3.6. What Cannot or Should Not Be Moved

Some data can be regenerated, expires naturally, or loses value upon leaving the provider. Some secrets must rotate rather than export. Document exclusions, reasons, and approvers so "intentionally unmigrated" is never mistaken for "accidentally missed."

## 4. Building an Inventory and Dependency Map

An exit plan must know which services depend on the provider and where data flows. An IDP can use its service catalog and dependency registry to assemble this map.

The inventory should record:

- Provider, product/service, tenant/account, and region.
- Technical owner, business owner, and cost-center team.
- Service ID, environment, and criticality tier.
- Data classification, retention, and residency requirements.
- Related APIs, endpoints, event topics, webhooks, and credentials.
- Data volume, growth rate, and rate of change.
- Proprietary features actively in use.
- Backup/export mechanisms and date of last restore test.
- Contract renewal dates, notice periods, egress fees, and expiration terms if any.
- Affected downstream and upstream systems.

### 4.1. Direct and Indirect Dependencies

Direct dependencies are applications calling the provider's API or connecting to its database. Indirect dependencies include pipelines reading artifacts from a registry, dashboards querying metrics from an observability vendor, automations triggered by webhooks, or another provider consuming events from the service being replaced.

Never rely solely on searching source code for endpoints. Combine the catalog, runtime configs, network flows, API audits, DNS, secret inventories, and owner interviews. Because each source may be incomplete, record the confidence level of the dependency map.

### 4.2. Identifying the Authoritative Data Source

For every data category, designate which system is the source of truth. During migration, both old and new systems may hold copies; without defining authority at each phase, the two sides risk overwriting each other.

### 4.3. Prioritizing by Blast Radius

A shared provider serving dozens of services needs a higher-priority exit plan than an isolated experimental tool. Rank by consumer count, data sensitivity, criticality, replaceability, and recovery time.

## 5. Evaluating Data Export Capabilities

Export capabilities must be tested in practice, not taken on faith from marketing docs or broad promises.

### 5.1. Completeness

Verify whether exports include:

- All active records plus archived records that must be retained.
- Relationships between records and foreign references.
- Attachments, objects, and large files.
- History, versions, comments, and audit metadata as needed.
- Timestamps, timezones, states, and owners.
- Schemas, custom fields, and business configurations.
- Per-tenant or per-partition slices.
- Encryption, classification, and retention metadata where reproducible.

### 5.2. Consistency

An export taking hours can yield an inconsistent snapshot if data mutates mid-flight. Check whether the provider supports snapshots, export cursors, change logs, CDC, or watermarks to capture edits occurring during export.

### 5.3. Format and Readability

Prefer publicly specified formats with standard tooling such as JSON, CSV, Parquet, SQL dumps, or industry-standard formats where appropriate. Even open formats require explicit schemas, encodings, timezone rules, null semantics, and mapping rules.

### 5.4. Limits and Costs

Inspect API rate limits, pagination, export job concurrency, max file sizes, export retention windows, egress costs, and resumability on failure. Estimate export duration from real volume and achievable throughput, adding buffer for retries.

### 5.5. Testing with Representative Data

Run a test export covering edge cases: old/new records, Unicode, large attachments, null fields, multi-level relationships, soft-deleted records, and multi-tenant slices. Practice importing into a target test environment and reconcile results.

## 6. Open Formats and Data Contracts

Open formats reduce tool lock-in, yet data contracts are still required to preserve meaning.

A contract should specify:

- Field names, data types, and requiredness.
- Stable identifiers and relational keys.
- Timezone, timestamp, and precision rules.
- Representations of null, empty, deleted, and archived states.
- Encoding, compression, and schema versions.
- Enum, status, and custom-field representations.
- Duplicate handling and idempotency rules.
- ID mappings between old and new providers.
- Handling fields lacking a target equivalent.

### 6.1. Moving More Than Just Bytes

Two systems can both use JSON while interpreting values differently. One might store money as decimals with a currency code; another stores integers in minor units. Without explicit mappings, imports can succeed structurally while corrupting meaning.

### 6.2. Schema Evolution

Record schema versions and cross-version transforms. During migration, supporting both old and new schemas may be necessary. Avoid incompatible field or enum changes in the middle of a dual-run.

### 6.3. Custom Fields and Extension Data

SaaS tools often allow custom fields and bespoke workflows. The inventory must list active custom fields, types, semantics, and consumers. If the new provider lacks an equivalent feature, decide whether to map it, store it in an extension, or adjust the business workflow.

## 7. Evaluating Provider APIs and Behavior

APIs differ in pagination, filtering, consistency, rate limits, retries, webhooks, transactions, and error semantics. An adapter standardizes invocation syntax yet cannot fabricate semantics the provider lacks.

Questions to assess:

- Is there a bulk or time-bounded export API?
- Does pagination use stable cursors or offset only?
- Can changes be queried since a watermark?
- Are webhooks/events available for change sync?
- Do events guarantee ordering, delivery, and replay?
- Do write APIs support idempotency keys?
- Are bulk import/export APIs available?
- What are request, payload, concurrency, and processing limits?
- Are versioning, deprecation policies, and notice windows published?
- Can audit logs and job statuses be retrieved?

### 7.1. Contract Tests

Build contract tests for APIs used by the IDP or applications. Verify request/response schemas, authentication, error codes, pagination, timeouts, and critical behaviors. When swapping providers, run the same suite against the new adapter to expose behavioral differences.

### 7.2. Idempotency and Retries

Retries can resend create or update requests. If the target API lacks idempotency keys, the adapter must design state lookups prior to retrying. Never assume a first-attempt HTTP 200 or timeout means an action occurred exactly once.

### 7.3. Events and Webhooks

Webhooks can duplicate, reorder, or drop. Verify event IDs, timestamps, replay mechanisms, and dead-letter strategies. During provider cutovers, parallel subscriptions with reconciliation may be briefly needed to avoid missed changes.

## 8. Measuring Dependency on Proprietary Features

Providers offer helpful features that are hard to replace: custom query languages, workflow engines, proprietary event formats, serverless triggers, identity models, policy syntaxes, or dashboard queries.

Catalog them:

| Dependency Group | Example | How to Reduce Coupling |
|---|---|---|
| Data model | Custom fields or proprietary relations | Canonical models and versioned mappings |
| API | Proprietary endpoints and error semantics | Adapters, contract tests, and API boundaries |
| Query | Vendor-specific query language | Store critical queries, standardize logic, or budget conversion |
| Workflow | Provider-specific triggers/actions | Move business logic into services or an independent workflow layer |
| Identity | Proprietary user/role mappings | Federation, workload identities, and standardized role mappings |
| Events | Proprietary event schemas or delivery semantics | Canonical event contracts, schema registries, and replay |
| Encryption | Provider-only managed keys | Clarify key ownership, exportability, and re-encryption plans |
| Operations | Proprietary monitoring/backup/restore | Independent runbooks, exported telemetry, and recovery procedures |

Not every proprietary feature must be eliminated. Document criticality, replacement cost, and make explicit, deliberate dependency decisions.

## 9. Designing Bounded Abstractions and Adapters

Adapters or provider interfaces reduce coupling between applications and vendors. Applications call an internal contract; the adapter translates requests/responses to the provider API.

Example:

```text
Application
    |
    v
Internal service contract
    |
    +---- Provider adapter A ---- Vendor A API
    |
    +---- Provider adapter B ---- Vendor B API
```

Adapters help when providers share equivalent business semantics. Avoid overly broad abstractions that mask critical differences. One database supports different transaction isolation or query capabilities than another; an `executeQuery` interface does not make them equivalent.

### 9.1. Canonical Models

A canonical model is an internal data schema defined to decouple systems from vendor schemas. It needs an owner, schema version, mapping rules, and extension points. Too thin, and apps lose key attributes; too wide, and it mirrors every vendor's complexity.

### 9.2. Anti-Corruption Layers

An anti-corruption layer translates provider concepts and behaviors into the organization's internal domain model, keeping vendor terminology and rules from leaking into application logic.

### 9.3. Keep Boundaries Pragmatic

Do not build adapters for every API if maintenance outweighs benefits. For minor tools, export docs and a migration runbook may suffice. For shared core providers with high lock-in risk, adapters, canonical models, and contract tests are worthwhile investments.

## 10. Planning Zero-Data-Loss Migrations

Migration design depends on data type and mutation rate during the move. A general plan follows these phases:

```mermaid
flowchart TD
    A[Inventory data and dependencies] --> B[Prepare target provider]
    B --> C[Initial snapshot export]
    C --> D[Transform and import]
    D --> E[Data reconciliation]
    E --> F[Delta / CDC sync]
    F --> G[Freeze writers and final sync]
    G --> H[Cutover consumers to new provider]
    H --> I[Verify business logic and SLOs]
    I -->|Pass| J[Stabilize and monitor]
    I -->|Fail| K[Rollback or forward fix per data state]
    J --> L[Decommission old provider]
```

This diagram shows the general flow. Specific strategies may skip delta sync if downtime is acceptable, or use continuous replication to minimize write freezes.

1. **Discover:** inventory data, dependencies, consumers, owners, and constraints.
2. **Prepare target:** provision tenants, schemas, identities, policies, networking, and capacity on the new provider.
3. **Initial export:** extract baseline data from the old source.
4. **Transform:** normalize schemas, encodings, IDs, and relations.
5. **Initial import:** load baseline data into the new system.
6. **Reconcile:** verify counts, checksums, relations, and states.
7. **Capture delta:** collect changes occurring after the initial export.
8. **Cutover:** switch writers, consumers, or traffic in sequence.
9. **Final reconciliation:** confirm zero unsynced changes remain.
10. **Stabilize:** monitor the new system and resolve discrepancies.
11. **Decommission:** shut down the old service, revoke access, and handle data per retention.

### 10.1. Defining RPO and RTO

Recovery Point Objective (RPO) is the maximum acceptable data loss; Recovery Time Objective (RTO) is the maximum acceptable recovery duration. Set both targets before picking snapshots, replication, CDC, or write-freeze windows.

If cutover RPO is zero, ensure all writes sync before switching writers. If a brief loss window is acceptable, assess, approve, and communicate it clearly—never let tool limits dictate data loss by accident.

### 10.2. Backups Before Migration

Take independent backups/snapshots before starting and test restoring them. Ensure backups have required encryption keys, metadata, and access rights. Never treat an untested export file as a recoverable backup.

### 10.3. Data Mapping and Transformation

Specify mappings for fields, enums, IDs, timezones, precision, attachments, relations, and deletion states. Transforms should be versioned, error-logged, and idempotent on re-run. Unconvertible records go to an exception queue with an assigned owner and resolution path.

## 11. Selecting Synchronization and Cutover Strategies

Choice depends on volume, mutation rate, downtime tolerance, and both systems' sync capabilities.

### 11.1. Offline Migration

Stop writes on the old system, export everything, import to the new system, verify, and open the new service. Simple and easy to verify, at the cost of longer downtime.

### 11.2. Snapshot and Delta Export

Export an initial snapshot, then fetch changes since a watermark or timestamp. Reduces downtime when the provider offers reliable change feeds. Define clear semantics for deletes, concurrent updates at the same timestamp, and event ordering.

### 11.3. Change Data Capture or Replication

For databases, CDC or logical replication streams continuous changes from source to target. Monitor replication lag, schema compatibility, transaction ordering, and DDL support. Cut over only when lag drops within acceptable bounds and writes are controlled.

### 11.4. Dual-Run

Both systems operate concurrently during transition. Keep one primary writer replicating to the other; avoid unrestricted dual-writing to both unless robust conflict resolution exists.

Application dual-writes risk succeeding in system A while failing in B. If dual-writing is unavoidable, use outboxes, idempotency, retries, reconciliation, and conflict rules. Never treat two independent API calls as an atomic transaction.

### 11.5. Controlled Cutover

A cutover plan should specify:

- Exact freeze or writer-stop timestamp.
- Final watermark and sync verification status.
- Sequence for switching endpoints, DNS, credentials, and consumers.
- Health, business, and data validation checks.
- Decision maker authorized to proceed or abort.
- Rollback triggers and acceptable data-loss limits.
- Window to keep the old system read-only if appropriate.

## 12. Reconciliation and Proving Zero Data Loss

Successful imports do not prove data completeness. Reconcile using multiple complementary checks.

### 12.1. Record Counts

Compare counts per table, record type, tenant, partition, or time bucket. Matching counts are necessary yet insufficient: one missing record plus one duplicate yields the same sum.

### 12.2. Checksums and Hashes

For files or objects, compare content checksums. For databases, compute hashes over normalized partitions or batches. Agree on canonical serialization, field order, encoding, and null formatting before hashing.

### 12.3. Relationships and Constraints

Validate foreign keys, parent-child links, reference IDs, unique constraints, and attachment links. Record counts may match while relationships are broken or point to wrong IDs.

### 12.4. Business Invariants

Check domain rules: financial totals, balances, workflow states, invoice counts per period, or ticket counts by status. Invariants catch semantic mapping errors that file-level checksums miss.

### 12.5. Deltas and Late-Arriving Changes

Post-cutover, check late updates, event retries, queued webhooks, and records edited mid-export. Define watermarks, max lag windows, and handling for events arriving after the old source went read-only.

### 12.6. Reconciliation Report

Record results per data category:

- Source vs. target total counts.
- Successfully migrated records.
- Intentionally skipped records with reasons.
- Duplicate or conflicting records.
- Invalid relationships or attachments.
- Checksum mismatches.
- Outstanding deltas.
- Failed business invariants.
- Owner and resolution decision for every exception.

Never declare migration complete while unexplained discrepancies remain. Any approved exclusions must carry an explicit list, rationale, owner, and sign-off.

## 13. Protecting Data During Migration

Migrations create extra copies of data in export storage, staging buckets, migration runners, and target providers. Every copy must be secured.

- Encrypt data in transit and at rest.
- Restrict export read permissions to the migration group.
- Use short-lived credentials and workload identities.
- Never log payloads or secrets.
- Isolate tenant and environment data where required.
- Protect encryption keys and plan target re-encryption.
- Enforce TTLs on temporary buckets, snapshots, and staging files.
- Audit who exports, imports, downloads, or deletes data.
- Enforce data residency and processing locations.
- Follow policies for sensitive data or legal-hold datasets.

### 13.1. Encryption Keys and KMS

If data uses provider-managed keys, confirm whether plaintext can be exported via API, keys can transfer, or re-encryption is required. Never assume keys are exportable. A typical plan reads data under authorized access, decrypts inside a controlled environment, and re-encrypts with target-managed or customer-managed keys.

### 13.2. Secrets and Credentials

Never copy old credentials verbatim to a new provider when fresh credentials can be minted. Issue new identities and secrets, update consumers, verify connectivity, then revoke old credentials. This prevents previously leaked secrets from persisting.

### 13.3. Audit and Chain of Custody

Log request IDs, datasets, sources, destinations, timestamps, tool/versions, executor identities, record counts, and checksums. For sensitive datasets, restrict migration log access and never write record contents into audit trails.

## 14. Evaluating Exit Costs and Commercial Terms

Exit readiness covers both technical effort and commercial terms:

- Data egress fees or export charges.
- API, snapshot, backup restore, and temporary storage fees.
- Licensing or early termination/renewal penalties.
- Notice periods and vendor migration support windows.
- Post-termination data availability window.
- Access to audits/exports after contract end.
- Bulk export tooling, professional services, or migration support availability.
- Data disposal conditions and deletion certifications post-exit.
- Dual-run and parallel operations costs.

Clarify these terms before signing or renewing contracts. When evaluating new vendors, include exportability, open formats, APIs, egress fees, and exit support in selection criteria.

### 14.1. Estimating Transition Time and Cost

Estimate from data volume, export/import throughput, dependency count, consumer count, testing effort, dual-run duration, and cutover windows. Pad for API throttling, retries, bad data, and approvals. Budget not just data transfer, but also updating apps, pipelines, dashboards, runbooks, and operator training.

### 14.2. Accepting Intentional Lock-In

A proprietary feature may deliver value outweighing replacement costs. An organization may accept that dependency if it documents the rationale, risks, owner, estimated exit cost, and review triggers. Deliberate decisions beat accidental lock-in.

## 15. Decommissioning the Old Provider

Terminate the old service only after data, consumers, credentials, and retention obligations are settled.

Decommissioning checklist:

1. Confirm the new system is the authoritative source of truth.
2. Confirm all consumers migrated or have owner-approved exceptions.
3. Set the old system read-only or stop accepting mutations.
4. Complete final delta sync and final reconciliation.
5. Export required audits and archival evidence.
6. Revoke users, service accounts, API tokens, certificates, and integration credentials.
7. Remove unneeded webhooks, scheduled jobs, DNS, network rules, and connectors.
8. Delete or archive data per retention policies and legal holds.
9. Request vendor deletion confirmation where contract/policy requires it.
10. Verify billing, subscriptions, and auxiliary resources are closed.
11. Update the service catalog, dependency map, runbooks, and owners.
12. Close the change/incident record with evidence and lessons learned.

### 15.1. Retention and Legal Holds

Not all data can be deleted immediately upon leaving a provider. Policies or legal obligations may mandate keeping records. Distinguish archived data, legal-hold data, and data requiring deletion. Define archive access controls and final deletion schedules.

### 15.2. Verifying Data Deletion

When a provider promises deletion, verify scope across primary storage, replicas, backups, caches, and logs. Obtain deletion certificates or contractual confirmations if required. Where immutable backups age out over a retention window, record expiration dates and access barriers.

### 15.3. Preventing Orphan Integrations

A service may have moved while a stray webhook or scheduled export keeps sending data to the old provider. Post-decommission, sweep network flows, secret usage, API audits, and DNS to catch lingering integrations.

## 16. Exit Readiness Scorecard

Assess readiness across these dimensions:

| Dimension | Question | Expected Evidence |
|---|---|---|
| Data ownership | Does the org hold rights to extract all needed data? | Data inventory, export rights, and owner |
| Export completeness | Does export cover all records, relations, attachments, and metadata? | Export tests and reconciliation reports |
| Format portability | Can formats and schemas be read/imported elsewhere? | Schema contracts, sample exports, importer tests |
| API portability | Are consumers decoupled from proprietary APIs? | API inventory, adapters, and contract tests |
| Dependency visibility | Are all consumers and integrations known? | Catalog, dependency graph, network/API evidence |
| Identity portability | Can identities and permission mappings be recreated? | Role mappings, workload identity plan, revoke steps |
| Operational portability | Are runbooks, monitoring, and restore plans ready? | Runbooks, dashboards, SLOs, restore tests |
| Cost transparency | Are egress, dual-run, and exit costs known? | Cost estimates, contract terms, and timelines |
| Deletion assurance | Can termination and data deletion be verified? | Retention plan, vendor confirmation, and audits |

Score each dimension from 0–3:

- `0`: Unknown or no evidence.
- `1`: Documented only, untested.
- `2`: Partially tested with representative data or consumers.
- `3`: Rehearsed end-to-end with measured results and owner sign-off.

Scores help compare and prioritize, never replace risk judgment. A score of `0` on data export or key access can be a blocker despite a high total score.

## 17. Embedding Exit Readiness into the Service Catalog and Golden Paths

The service catalog should record the metadata teams need when exiting a provider.

Illustrative metadata record:

```yaml
provider:
  name: managed-data-service
  service_id: svc-invoice-data
  owner_team: team-finance
  environment: production
exit_readiness:
  data_export_supported: true
  export_format: jsonl
  export_api: bulk-export-v2
  export_tested_at: "2026-10-15"
  restore_tested: true
  portability_score: 2
  known_vendor_specific_features:
    - proprietary-search-index
  egress_cost_reviewed: true
  exit_runbook: docs/exit/managed-data-service.md
  owner: team-finance
```

Illustrative metadata only, not a mandatory schema. Never store sensitive data or credentials in the catalog; store statuses, references, owners, and test evidence.

### 17.1. Provider Integration Templates

When a team adds a new dependency through a golden path, templates can require declaring data owner, export mechanism, schema, retention, backups, API contracts, and exit owner. For high lock-in providers, require extra review before production approval.

### 17.2. Periodic Re-Testing

Exit plans go stale as providers change APIs, pricing, or terms. Periodically re-test exports, restores, credential rotations, and dependency inventories. For critical systems, run migration rehearsals or tabletop exercises.

### 17.3. Re-Evaluation Triggers

Re-evaluate when:

- Costs exceed thresholds.
- The provider alters APIs, pricing, or contracts.
- A security incident or trust shift occurs.
- Data or traffic volume spikes sharply.
- The service misses SLOs.
- Organizational residency, retention, or compliance rules change.
- Another provider becomes the platform standard.

## 18. Example: Replacing a Managed Database Without Data Loss

Suppose `invoice-api` runs on Provider A's managed PostgreSQL and the org wants to move to Provider B.

**Discovery.** Inventory schemas, extensions, stored procedures, indexes, roles, DB size, backups, replication, connection strings, and consumers. Check which extensions are Provider A–exclusive and whether Provider B offers equivalents.

**Prepare target.** Provision the Provider B database with encryption, networking, backups, monitoring, and role mappings. Check version compatibility and test-import the schema.

**Initial export/import.** Use snapshots or logical dumps per source capabilities. Transfer schema and data, transforming types or extensions as needed. Record watermarks and reconciliation baselines.

**Change synchronization.** For low downtime, use logical replication or CDC. Monitor lag, DDL compatibility, and apply errors. Never let both databases accept free writes without a conflict strategy.

**Rehearse cutover.** Practice in staging or a secured production clone. Time the freeze, delta sync, validation, and connection swap. Define rollback criteria.

**Cutover.** Stop writes on A, wait for replication lag to hit zero or approved bounds, run final reconciliation, switch secrets/endpoints to B, and open traffic. Verify queries, transactions, business invariants, and SLOs.

**Stabilize.** Keep A read-only during the defined rollback window if policy allows. Monitor errors, latency, independent backups, and cost.

**Decommission.** Upon owner sign-off, export retained audits, revoke A's credentials, remove network rules, handle backups/retention, and obtain vendor deletion confirmation per policy.

If discrepancies appear post-cutover, rollback viability depends on whether B already accepted new writes. If new writes landed on B, reverse-sync or run a controlled forward fix—never blindly point traffic back to A while dropping writes made on B.

## 19. Example: Replacing a Work Management SaaS

An organization migrates from SaaS A to SaaS B. Retained data includes projects, tasks, comments, attachments, user mappings, status histories, and automation rules.

1. Inventory projects, custom fields, workflows, webhooks, and users/groups.
2. Export per-project data, keeping source IDs mapped to target IDs.
3. Download attachments and verify checksums.
4. Map users/groups, roles, and statuses to the new model.
5. Create target projects and run test imports.
6. Reconcile counts, relations, comments, attachments, and states.
7. Sync deltas while both tools stay active.
8. Freeze edits, switch webhooks/API consumers, and notify users.
9. Verify end-to-end business workflows on SaaS B.
10. Keep SaaS A read-only for the allowed window, then decommission per retention.

Automation rules may lack direct equivalents. Classify rules to rewrite, rules moved into IDP workflows, and rules retired with owner consent. Never call migration successful merely because task counts match.

## 20. Measuring Provider Exit Readiness

Metrics should reflect ability to export, convert, verify, and terminate services.

| Metric | Meaning |
|---|---|
| Exit inventory coverage | Share of critical providers/services with inventory and owner |
| Export test coverage | Share of critical datasets with tested exports |
| Restore/import test success | Share of exports successfully imported and usable in test targets |
| Data reconciliation pass rate | Share of batches/datasets passing reconciliation |
| Consumer discovery coverage | Share of dependencies and consumers mapped |
| Portability score | Readiness across data, API, identity, and operational dimensions |
| Estimated exit duration | Projected time from decision to cutover and decommission |
| Exit cost estimate | Egress, migration, dual-run, and app refactoring costs |
| Migration data loss count | Number of records/objects/events lost without explanation |
| Cutover rollback rate | Share of migrations rolled back post-cutover |
| Orphan integration count | Webhooks, credentials, or dependencies still pointing to old providers |
| Deletion verification coverage | Share of retired systems with required disposal/deletion proof |

For critical data, target `Migration data loss count` = 0 within the preserved scope. Approved exclusions must be tracked separately, never hidden inside success totals.

## 21. Common Mistakes

**Checking only for an export button.** Exports may omit attachments, history, or custom fields. Test with representative data and reconcile.

**Comparing only total record counts.** Matching counts do not prove relationships or content integrity. Check checksums, relations, and business invariants.

**Overlooking indirect dependencies.** Webhooks, scheduled jobs, caches, or pipelines may still hit the old provider. Inventory multiple sources and verify with owners.

**Assuming open formats guarantee portability.** JSON or CSV do not preserve semantics without clear schemas, timezones, IDs, and null rules.

**Dual-writing without reconciliation.** Writes can succeed in one system and fail in the other. Use outboxes, idempotency, and reconciliation.

**Cutting over with unsynced deltas.** Switching endpoints too soon drops final updates. Freeze writers or use CDC/watermarks and final reconciliation.

**Rolling back to the old source after the target took writes.** Data diverges. Plan reverse synchronization or forward fixes.

**Forgetting keys and identities.** Exported data cannot be decrypted, or consumers fail to authenticate at the target. Plan re-encryption and role mappings.

**Ignoring egress and dual-run costs.** Transition expenses blow past budgets. Review commercial terms, volumes, and parallel-run windows upfront.

**Terminating contracts before saving evidence.** Audits or backups may become inaccessible. Export and verify retained records prior to termination.

**Failing to verify deletion at the old provider.** Replicas, backups, or tokens can linger. Enforce concrete decommission criteria and proof.

## 22. Exit Readiness Checklist

### Before Selecting a Provider

- [ ] Data ownership and export rights are defined.
- [ ] Export APIs, formats, limits, and costs are evaluated.
- [ ] Data residency, retention, and deletion terms are reviewed.
- [ ] APIs, events, identities, and dependencies are documented.
- [ ] Proprietary features and lock-in risk are assessed.
- [ ] Owner, estimated exit duration, and exit cost are recorded.

### Before Migration

- [ ] Data and consumer inventories are complete within scope.
- [ ] Source of truth per migration phase is explicitly defined.
- [ ] Backups and restores/imports have been tested.
- [ ] Schema mappings, ID mappings, and transforms are versioned.
- [ ] RPO, RTO, and downtime budgets are agreed.
- [ ] Credentials, identities, encryption keys, and network plans are ready.
- [ ] Delta sync/CDC or an appropriate freeze window is prepared.
- [ ] Reconciliation criteria and exception owners are assigned.
- [ ] Cutover, rollback, and communication plans are approved.

### Before Decommissioning

- [ ] All consumers moved or hold approved exceptions.
- [ ] Final delta and reconciliation passed.
- [ ] Retained audits/evidence are exported and verified.
- [ ] Old credentials, webhooks, DNS, network rules, and integrations are cleaned up.
- [ ] Retention/legal holds are verified.
- [ ] Vendor deletion confirmation or backup expiry schedule is documented.
- [ ] Billing, subscriptions, and auxiliary charges are reconciled.
- [ ] Catalog, dependency map, and runbooks are updated.

## 23. Applied Exercise

Pick a service currently used by an IDP module, such as a managed database, artifact registry, or ticketing SaaS. Inventory its data, owners, consumers, APIs, identities, proprietary features, and export terms. Score exit readiness across data ownership, export completeness, format, API, dependencies, identities, operations, cost, and deletion assurance.

Next, design a migration plan covering initial export/import, delta sync, cutover, reconciliation, and rollback. List the checks proving zero data loss: counts, checksums, relations, business invariants, and late-arriving changes. Finally, specify what evidence must be saved prior to decommissioning and the criteria to retire the old provider safely.

## Conclusion

The ability to leave or replace a provider must be engineered from the moment an integration is designed. An IDP needs to know who owns the data, whether exports are complete and consistent, which APIs/features applications rely on, what switching costs, and who is accountable. When migrations designate clear sources of truth, test backups/restores, sync deltas, execute controlled cutovers, and reconcile completeness, an organization can swap providers without sacrificing data integrity. Decommissioning completes only once consumers, credentials, retention, billing, and deletion evidence are all verified.
