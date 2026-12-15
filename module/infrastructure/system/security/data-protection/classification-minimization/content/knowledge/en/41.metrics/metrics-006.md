# Data copy count — Measuring and governing data copies across the full lifecycle

## 1. What is Data copy count?

**Data copy count** is a metric reflecting **how many data copies are retained, where they live, for which purpose, and in which lifecycle state**, computed within a clearly defined asset scope and point in time. In data governance, this metric helps detect redundant storage, uncontrolled copy sprawl, broader-than-needed sharing, overretention, incomplete deletion risks, and blind spots in the data inventory.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, copy count is not a simple storage figure. It connects directly to **inventory, sensitivity classification, data labeling, processing purpose, recipient scope, masking, copy minimization, retention, deletion, and protection of logs, backups, and test data**.

For example, the same set of order records can exist simultaneously in multiple forms:

~~~text
Source order database
  ├── read replica
  ├── approved disaster-recovery backup
  ├── analytical warehouse export
  │     ├── materialized BI extract
  │     └── CSV shared to vendor
  ├── staging restore for debugging
  │     ├── developer Docker volume
  │     └── CI test artifact
  └── event stream
        ├── Kafka retained events
        ├── dead-letter queue
        └── downstream search index
~~~

Looking only at three tables in the source database and saying "one copy exists" misses copies served or stored across many systems. Conversely, counting every data block in an incremental backup as an "independent copy" inflates numbers artificially. **Before comparing or setting thresholds, publish counting rules, units, and evidence sources.**

### 1.1. Learning objectives

After this lesson, learners can:

1. Define a copy entity, dataset, representation, recipient, and physical replica.
2. Distinguish **logical data copy count**, **physical storage replica count**, **subject footprint**, and **derived-data copy count**.
3. Build a copy registry and lineage graph with stable identifiers, owners, classifications, purposes, tenants, retention, and copy relationships.
4. Compute active copies, unnecessary copies, orphan copies, expired copies, and copy amplification over a valid scope.
5. Explain why `count = 0` in the inventory does not absolutely prove zero copies remain.
6. Design discovery and telemetry across source databases, exports, cloud object versions, backups, CI, local dev, logs, brokers, SaaS, and AI.
7. Manage measurement error, coverage, unknown copies, update lag, and historical metric snapshots.
8. Use SQL and policy-as-code to generate reports by classification, purpose, owner, system, and retention.
9. Design alerts and remediation workflows when copies arise outside purpose or lack owners.
10. Test counting, reconciliation, deletion, and restore without creating extra raw sensitive data.

### 1.2. What not to conclude from one metric

- **Many copies** is not automatically wrong: a system may require multiple replicas or backups for approved recovery objectives.
- **Few copies** is not automatically safe: one public copy holding sensitive records can be far riskier than many well-governed copies.
- **Falling count** does not automatically prove data was erased from backups, exports, caches, third parties, or personal devices.
- **`Count = 0`** from an inventory API does not prove all physical bytes or files vanished if coverage is incomplete or backends have delayed deletion.
- **Optimizing copy count** must never break legal holds, disaster recovery, forensic evidence, or validly retained data.

## 2. What is a "data copy"? Defining the counting unit

No single definition fits every technology. Establish a **measurement contract** before computing.

| Concept | Example | Role in counting |
|---|---|---|
| **Source dataset** | `orders` in the primary database | Original asset or logical dataset |
| **Logical copy** | Independently queryable QA database clone | One separately served copy |
| **Physical replica** | Storage replica in another region | One physical/recovery replica |
| **Version** | Object V1/V2 under the same key | May exist separately under retention |
| **Snapshot** | DB/volume snapshot at T0 | Counted by snapshot identity and policy |
| **Incremental block set** | Changed blocks dependent on prior snapshot | Not automatically a full logical dataset |
| **Export** | Downloaded CSV/Parquet/JSON | New copy if holding in-scope data |
| **Materialized view/index** | Customer search index | Derived representation storing data |
| **Cache** | Redis key/edge cached response | Copy with TTL, scope, and linkability |
| **Event record** | Kafka order/customer event | Event unit; not a full dataset by default |
| **Backup archive** | Retained backup set | May carry copies per restore point |
| **Third-party copy** | SaaS contact / partner export | Reached another recipient |
| **Local copy** | File/dataset on a QA laptop | May lack centralized discovery |
| **Nonmaterialized view** | SQL view computed at query time | Not an independently stored copy |
| **Reference/alias** | Shortcut/link pointing to an object | Does not always create a new copy |
| **Encrypted representation** | Ciphertext of the same data | Decide whether counted as physical copy |
| **Redacted/aggregated derivative** | KPI cohort or masked PDF | May stay linkable and require counting |

### 2.1. Copy entities must have identity and scope

A copy entity is **a representation capable of existing or being served independently within a defined storage/recipient boundary**, tied to source lineage, identity, retention, and state. Independence does not require separate physical bytes: a copy-on-write clone shares blocks yet has its own data lifecycle and access controls.

### 2.2. Do not treat every dataset row as a copy

If a warehouse holds 1 million order rows from a source, under the measurement contract that is **one logical dataset copy**, not 1 million copies. Measuring `subject-copy footprint` requires a different metric counting how many **copy locations** hold a subject or their data categories.

### 2.3. Do not equate a reference with a copy

A symlink, object alias, or pointer may create no new data persistence. Yet a **public link** widening access to a copy remains an important security event. Separate `copy_count` from `exposure_surface_count` or `external_access_grant_count`.

### 2.4. A data transformation can still be a sensitive copy

Tokenized customer IDs, masked contact columns, embeddings, feature stores, or aggregated cells can retain linkability. Never drop derivatives from the inventory simply because they are "no longer raw"; assign classifications based on transformation and risk review, then decide whether they belong in copy-count scope or a derivative-specific metric.

## 3. Four measurement levels to keep separate

### 3.1. Logical copy count

Counts **stored logical representations** of a dataset/source across systems/recipients, where one target resource/representation identity equals one copy. Suited for tracking data minimization, purpose, and locations requiring deletion reconciliation.

### 3.2. Physical replica/version count

Counts objects, versions, snapshots, or physical replica entities per provider semantics. Useful for retention/DR/cost, though prone to double-counting when one logical copy spans multiple incremental versions or shared blocks.

### 3.3. Subject-data location count

For a synthetic subject or defined subject scope, counts how many logical locations still retain that subject's data or derived identifiers. Requires metadata lineage/access; never scan raw PII across the entire enterprise just to compute subject counts.

### 3.4. Access/distribution footprint

Counts recipients, external accounts, share links, downloads, or active access grants. This is a **related metric, distinct from data copy count**. One document stored in one object with 200 public links does not mean 201 stored copies. Conversely, 200 downloads can spawn many unobservable copies.

### 3.5. Illustrative distinction

Suppose dataset `orders-test` has:

- Source table in the primary database.
- One active read replica.
- Two approved restore points using incremental storage.
- One independent QA clone.
- One warehouse materialized extract.
- One confirmed vendor CSV download.
- One nonmaterialized SQL view and one shared link to the source object.

If the measurement contract treats the read replica, two snapshots, QA clone, warehouse, and vendor copy as **distinct logical copies**, including source gives 7 copies. Counting **non-source copies** gives 6. Measuring snapshots separately by restore point rather than logical serving copies yields a lower logical serving count. No number is "right" without stating the contract; do not turn this example into a universal formula.

## 4. Measurement contract for Data copy count

Definitions must be versioned and owned, because altering counting rules makes charts jump even when no copies were created or deleted.

~~~yaml
data_copy_count_contract:
  metric_id: data_logical_copy_count
  version: v1
  owner: data-governance
  observation_type: inventory_snapshot
  grain: dataset_ref_x_copy_ref_x_observation_time
  unit: logical_copies
  scope:
    include_source: true
    include_approved_backups: true
    include_known_external_recipients: true
    include_derived_linkable_representations: true
    include_local_dev_copies_when_registered: true
    exclude_pure_references_without_stored_data: true
    exclude_virtual_views_without_materialization: true
  unique_identity:
    - source_dataset_ref
    - copy_ref
    - representation_kind
  status_in_count:
    - active
    - retained
    - pending_deletion
    - held
  excluded_states:
    - verified_deleted_for_declared_scope
  unknown_scope: report_separately
  publish_with:
    - coverage_ratio
    - last_reconciled_at
    - definition_version
    - incomplete_provider_list
~~~

This is an illustrative policy/metric contract, not a prebuilt metrics library. If an existing system treats every snapshot as a separate asset, state the **unit** explicitly and align contracts before comparing with other units.

### 4.1. Scope bounds both data and time

A metric for Tenant A's contact dataset at 09:00 UTC counting only active + retained copies differs from an enterprise-wide month-end metric. Every data point needs scope, cutoff, and time semantics.

### 4.2. Copy count is an inventory stock metric

`copies_at_time(t)` measures **copies existing/known at time t**. `copies_created_during_period` and `copies_verified_deleted_during_period` are **flow metrics**. Do not sum created and deleted counts to infer stock when unknown discoveries, reassignments, dedup, or late events occur without reconciliation.

### 4.3. Do not derive counts from export API call counts

An export request may fail, produce multiple files, retry, cause duplicate vendor receipts, or emit a pre-signed URL without creating a new object. Count from **verified materialized entities** and copy lineage, never from API attempts alone.

## 5. Copy inventory: standardized data schema

### 5.1. Minimum fields

| Field | Meaning |
|---|---|
| `copy_ref` | Stable ID in the copy registry |
| `source_dataset_ref` | Original dataset lineage |
| `parent_copy_ref` | Direct copy source if known |
| `representation_kind` | raw/masked/tokenized/aggregate/backup/event/index |
| `provider_ref` | System/provider holding the copy |
| `location_ref` | Resource/account/region/bucket/table/cluster |
| `recipient_ref` | Team/vendor/tenant or workload |
| `owner_ref` | Accountable owner |
| `tenant_scope_ref` | Tenant/organization scope |
| `classification` | Label per content/provenance |
| `purpose_ref` | Approved purpose |
| `approval_ref` | Decision authorizing creation/sharing |
| `created_at` | Verified creation timestamp |
| `last_observed_at` | Most recent observation |
| `retention_policy_ref` | Retention/deletion rule |
| `hold_ref` | Preservation obligation if any |
| `state` | Active/pending/retained/verified deleted/unknown |
| `confidence` | Source and reliability |
| `evidence_ref` | Protected link to metadata evidence |

### 5.2. Illustrative copy record YAML

~~~yaml
data_copy:
  copy_ref: cp-opaque-42
  source_dataset_ref: catalog/commerce-customer-profile
  parent_copy_ref: cp-opaque-source
  lineage_transform_ref: transformations/approved-support-projection-v2
  representation_kind: masked_export
  provider_ref: managed-object-storage
  location_ref: protected-project/export-object-opaque-42
  environment: test
  tenant_scope_ref: TENANT-TEST-A
  recipient_ref: approved-support-team
  owner_ref: customer-operations
  classification: confidential
  purpose_ref: support-incident-42
  approval_ref: data-copy-approval-42
  created_at: 2026-11-30T09:00:00Z
  last_observed_at: 2026-11-30T09:05:00Z
  retention_policy_ref: policies/support-export
  hold_ref: none_verified_for_scope
  state: active
  observed_by_ref: object-inventory-adapter-v3
  evidence_ref: protected/evidence/copy-42
  raw_customer_values_in_inventory: false
~~~

Identifiers can remain sensitive through linkage; use opaque refs and proper catalog permissions. Never store raw emails, phones, signed object URLs, or SQL dumps to "prove a copy exists."

### 5.3. Having an origin does not mean having an owner

A file created by a service account has a clear creator yet no business/data owner. Do not auto-assign the creator as the accountable owner; use state `OWNER_MISSING` and follow up. If a copy is offboarded, track down the contract/vendor owner rather than the last admin who touched the resource.

### 5.4. Unknown must not default to absent

A shared drive unscannable due to missing permissions, an unresponsive vendor confirmation, or an offline laptop must be represented as `UNKNOWN/NOT_VERIFIED`. Do not invent fake copies to inflate counts, yet **never count unknown as 0** when interpreting results.

## 6. Copy lineage graph: avoiding double-counts and blind spots

### 6.1. Relationship model

~~~mermaid
flowchart TD
  A["Source customer DB"] --> B["Read replica"]
  A --> C["Incremental backup chain"]
  A --> D["Approved analytics extract"]
  D --> E["Materialized dashboard"]
  D --> F["External vendor CSV"]
  A --> G["Support search index"]
  A --> H["Staging restore"]
  H --> I["Local Docker volume"]
  H --> J["CI artifact"]
  A --> K["Kafka customer events"]
  K --> L["DLQ"]
~~~

An edge signifies a **derivation/copy relationship**; never assume both nodes contain identical data. A source may send fewer fields to a vendor and inherit classification after masking.

### 6.2. Deduplicate by identity, not whole-file hashes

Two datasets with identical hashes across two recipients/stores are still **two distinct governance copies**. One object with two aliases pointing to the same resource may be one copy. Content hashes assist evidence deduplication yet cannot establish recipient/location/lifecycle, and hashes of sensitive data remain linkable.

### 6.3. Logical dedup keys

~~~text
copy_identity =
  provider/account/workspace
  + stable resource identifier
  + representation/version boundary
  + independent recipient/lifecycle boundary
~~~

The system must map provider-specific IDs to `copy_ref` and preserve history across renames/moves. Never rely solely on mutable filenames or display titles as identity.

### 6.4. Distinguish fan-out from copying the same resource

A dataset replicated across three cloud regions typically creates three physical copy targets; an object with three share links creates three **access paths**, not three stored copies. A SaaS pipeline sending 1 million events to Kafka may be one event-stream copy location; track message counts in a separate metric.

### 6.5. The graph must represent missing edges

If you know a vendor receives exports without knowing what search indexes/backups they create, assign `DOWNSTREAM_COPY_SCOPE_UNKNOWN`. Never assert the vendor holds only one copy merely because a DPA lists one recipient.

## 7. Discovery: where do counting inputs come from?

Never count copies via one method alone. Combine **inventory APIs, data lineage, creation/deletion events, retention systems, and reconciliation**.

| Discovery source | Copies found | Limitations |
|---|---|---|
| Database catalogs/managed DB APIs | Replicas, clones, snapshots, restore resources | Misses downloaded exports |
| Object storage APIs | Objects, versions, replicas, lifecycles | May miss recipients/downloads |
| File/collaboration SaaS | Files, folders, links, versions | Permissions differ from stored copies |
| Cloud IAM/resource inventory | Shared snapshots, account grants | Insufficient to know data content |
| Containers/Kubernetes | Volumes, PVs, VolumeSnapshots, images | Storage/backups outside cluster |
| CI/CD providers | Build artifacts, screenshots, logs, caches | Runner/device copies and provider retention |
| Git/repository APIs | Repo versions, files, binary artifacts | Forks/mirrors outside control |
| Data warehouse/BI | Tables, materialized views, extracts | Virtual views vs caching need separation |
| Kafka/queues | Topics/retained streams, DLQs, archives | Event count ≠ dataset copy count |
| APM/SIEM | Raw/derived log representations | Vendor retention and exporter copies |
| Vendor management/DPA | Known third-party recipients | Contracts may omit per-copy locations |
| Data pipeline lineage | Source→target transformations | Does not prove target still exists |
| Endpoint management | In-scope managed local files/volumes | Cannot arbitrarily scan personal devices |
| Deletion receipts | Targets handled by vendors | Semantics and scope require verification |
| Backup catalogs | Restore points, replicas, retention | Does not imply physical purge |

### 7.1. Distinguish **authoritative** from **inferred** sources

A cloud API confirming a resource exists differs from an "export requested" event. A workflow ticket stating "file deleted" differs from confirming absence via provider APIs. Tag evidence type and confidence rather than treating all certainty as equal.

### 7.2. Scanners must not create new copies

A scanner downloading a raw customer DB onto an analysis machine to count copies turns monitoring itself into a copy generator. Prefer metadata APIs, manifests, authorized fingerprints, aggregate counters, and in-place classification checks. When content inspection is required, execute in protected scope without logging/exporting raw data.

### 7.3. Authority limits on employee devices

Inspect only managed workspaces or endpoint inventories within approved scope and policy. Never scan entire personal drives/photos/personal clouds to find copies without legal authority. Unobservable local copies must be reported as a gap, never used to justify intruding on employee personal data.

## 8. Lifecycle states of a data copy

A copy may exist while unused, pending deletion, or validly retained. Metrics must preserve this state rather than publishing bare totals.

~~~text
CREATION_REQUESTED
  -> MATERIALIZED_OBSERVED
  -> ACTIVE_FOR_APPROVED_PURPOSE
  -> RETENTION_OR_PURPOSE_REVIEW
  -> ELIGIBLE_FOR_DISPOSITION
  -> DELETE_REQUESTED
  -> PROVIDER_ACKNOWLEDGED
  -> LOGICAL_ABSENCE_VERIFIED
  -> BACKUP_OR_REPLICA_RECONCILIATION
  -> VERIFIED_DELETED_FOR_DECLARED_SCOPE
~~~

Other branches include `RETAINED_WITH_REASON`, `ON_LEGAL_HOLD`, `OWNER_UNKNOWN`, `COPY_LOCATION_UNKNOWN`, `PARTIALLY_VERIFIED`, and `FAILED_NEEDS_REVIEW`.

### 8.1. Which states are counted?

If the metric is **currently retained logical copies**, typically count `ACTIVE`, `RETAINED_WITH_REASON`, `ON_HOLD`, `PENDING_DELETE`, and copies observed still existing. Never drop a copy from counts solely upon `DELETE_REQUESTED` or `202 Accepted`.

### 8.2. Logical deletion and physical byte erasure are not simultaneous

An object hidden by a delete marker, a DB snapshot API returning success, or a soft-deleted SaaS contact may retain versions/backups/recycle bins. Separate **logical visibility**, **active copy retained**, **physical storage version**, **provider declaration**, and **deletion scope verified**.

### 8.3. Copies under legal hold remain visible

Do not exclude held copies from total counts simply because they are ineligible for deletion. Tag the state/exception so viewers understand why copies persist and whether access was narrowed.

### 8.4. Do not merge "unknown" into "pending"

`PENDING_DELETE` is a known copy with an active disposition request. `UNKNOWN_COPY_SCOPE` means copy counts or recipients are unknown. "3 pending" and "unknown vendor scope" mean very different things; keep them separate.

## 9. Core metrics and illustrative formulas

Let `D` be the set of in-scope source datasets and `C(d,t)` be the set of copy identities **verified and in countable states** for dataset `d` at time `t`. These formulas represent measurement design, not direct SQL/PromQL.

### 9.1. Data copy count

\[
\operatorname{CopyCount}(d,t)=|\operatorname{distinct}(C(d,t))|
\]

If one copy has two discovery events, count it once by stable identity.

### 9.2. Non-source copy count

\[
\operatorname{NonSourceCopies}(d,t)=
|\{c\in C(d,t): c.\mathrm{isSource}=\mathrm{false}\}|
\]

Separates primary sources from spawned copies. When source identity is unclear or multi-master, record `SOURCE_IDENTITY_REVIEW` instead of guessing.

### 9.3. Copy amplification factor

\[
\operatorname{Amplification}(d,t)=
\frac{\operatorname{CopyCount}(d,t)}
     {\operatorname{SourceCount}(d,t)}
\]

When source count = 1, amplification equals copy count. If source count = 0 or the metric defines multi-source/dedup differently, never divide by 0; return `N/A` and review the contract. Never average amplification factors blindly without weights/coverage.

### 9.4. Copies by risk or status

Useful slices:

- `active_copy_count`: copies actively serving approved purposes.
- `expired_copy_count`: copies past approved retention without valid hold/exemption.
- `unapproved_copy_count`: known copies lacking valid approval.
- `orphan_copy_count`: missing owner/source/purpose mapping.
- `third_party_copy_count`: known recipient copies outside organizational boundaries.
- `sensitive_copy_count`: copies classified at policy-defined sensitive tiers.
- `pending_delete_count`: copies with deletion requested awaiting sufficient evidence.
- `held_copy_count`: copies retained under legal/records/DR obligations.
- `unknown_scope_count`: number of unassessed inventory targets/provider accounts — **not actual copy counts**.

### 9.5. Coverage paired with counts

A simple inventory coverage ratio:

\[
\operatorname{Coverage}(t)=
\frac{\text{in-scope inventory targets successfully evaluated}}
     {\text{all known in-scope inventory targets}}
\]

This measures coverage **within known targets**, without guaranteeing zero shadow IT/unregistered vendors. Disclose scope and unknown-asset discovery sources.

### 9.6. Trends must explain definition changes

`CopyCount` rising can stem from discovering an old vendor rather than new copying. Drops can stem from lost scan permissions rather than deletion. Dashboards should separate **newly created**, **newly discovered historical**, **verified deleted**, **reclassified**, **deduplicated**, and **temporarily unobservable**.

## 10. Classification and risk levels: not all copies are equal

Some copies sit safely in restricted backup vaults; others are CSVs on public links or customer data on unmanaged laptops. Raw copy totals cannot dictate remediation priority.

### 10.1. Risk dimensions

| Factor | Analytical question |
|---|---|
| Classification | Contains PII, credentials, financial, contract, or free-text data? |
| Purpose | Does the copy still serve an approved purpose? |
| Recipient | Internal restricted, third party, public, or unknown? |
| Effective access | Restricted by tenant/role or broader? |
| Transformation | Raw, masked, pseudonymized, aggregate, or genuinely anonymized? |
| Volume | Full dataset, 10 rows, or a few fields? |
| Duration | How long retained; expired or on hold? |
| Recoverability | Can the copy be restored, replayed, or downloaded? |
| Replication | Versions, subprocessors, replicas, or offline copies? |
| Assurance | API verified, provider attested, inferred, or unknown? |
| Deletion scope | Selective deletion possible vs shared physical storage? |
| Data freshness | Does copy hold deleted records or pre-upgrade labels? |

### 10.2. Copy counts and weighted exposure must not be mixed

An organization can define `risk_weighted_copy_score`, e.g., weighting raw-confidential-external higher than internal synthetic fixtures. That is an **internal risk score**, not a copy unit count. Report separately:

~~~text
known_copy_count = 18 logical copies
known_unapproved_copy_count = 3 copies
risk_weighted_copy_score = 57 arbitrary policy points
inventory_coverage = 90% of known targets
critical_unknown_provider_scopes = 2
~~~

Figures are illustrative only. Never call `57` "57 copies," and never claim arbitrary weights reflect true risk without calibration and validation.

### 10.3. Data minimization at the copy level

Non-source copies can be reduced by:
- Skipping export creation when recipients need only scoped API queries.
- Exporting only allowed columns/rows/time ranges.
- Replacing raw production data with synthetic data in dev/test.
- Using ephemeral workspaces with TTLs.
- Consolidating redundant copies without breaking isolation/purpose.
- Deleting/archiving conditionally per retention schedules.
- Restricting logs/headers/AI prompts and SDK auto-capture.
- Governing downstream recipient and subprocessor copies.

### 10.4. Never optimize blindly toward the lowest count

Cutting three DR backups to one can violate recovery point objectives. Deleting retention-held logs can violate legal/forensic requirements. **Optimize only copies past purpose or outside scope** after approval and dependency checks; document reasons for retained copies.

## 11. Purpose and recipient mapping for copy metrics

### 11.1. Every copy must answer "what is it for?"

| Copy | Sample purpose | Constraint conditions |
|---|---|---|
| Primary DB | Operational transactions | RLS and authz |
| Read replica | Read scaling/HA | Approved regions and IAM |
| DR backup | Restore | Retention/recovery objectives |
| BI extract | Approved reporting | Projection, small-group controls |
| QA dataset | Regression testing | Synthetic/masked, TTL |
| Support export | Investigate one case | Scoped fields, recipient, expiry |
| Delivery vendor | Fulfill shipment | Contract fields, deletion confirmation |
| Kafka event archive | Event replay/operations | Data minimization, retention |
| SIEM logs | Security monitoring | No raw credentials/PII |
| AI evaluation dataset | Approved evaluation | Consent/purpose, restricted recipients |
| Search index | Authorized search | Field/row permissions and deletion gates |

A copy in the same format may serve multiple valid purposes, yet separate those use cases and permissions; never use "has some purpose" to justify keeping all data indefinitely.

### 11.2. Do not use owner as a proxy for approved purpose

A database owned by QA is not automatically authorized to hold production customer data; a contracted vendor is not automatically authorized to receive full profiles. `unapproved_copy_count` depends on **approval and actual data/recipient scope**, not just owner or master contract existence.

### 11.3. Tracking purpose transitions

When an incident closes or regression tests finish, copies transition from `ACTIVE` to `ELIGIBLE_FOR_DISPOSITION`. Track copies **past purpose-end date** and time to verified disposition, not merely file age.

### 11.4. Shared multi-purpose copies

A shared analytics warehouse holding multiple teams' data cannot be wiped wholesale when one purpose ends. Use targeted deletion, restricted views, or per-purpose dataset separation. Measurement contracts should record **shared targets** and purpose relationships to avoid mishandling.

## 12. Multi-tenant data copies and access boundaries

A single backup or CSV may hold tenants A/B/C. When someone asks "how many copies of Tenant A's data exist?", inspecting `copy_ref` alone is insufficient.

### 12.1. Two distinct metrics

- **Global copy entity count**: each logical copy target counted once regardless of how many tenants it holds.
- **Tenant-to-copy membership count**: for each tenant T, counts copy targets holding T's data.

The sum of tenant-copy memberships can exceed the global copy count when one copy spans multiple tenants. Never sum membership counts without explaining the grain.

### 12.2. Example

~~~text
Copy C1: orders DB contains tenant A and B
Copy C2: tenant A analytics extract
Copy C3: tenant B QA dataset

Global copy entities = 3
Tenant A copy membership = 2 (C1, C2)
Tenant B copy membership = 2 (C1, C3)
Sum of tenant memberships = 4, not 3
~~~

### 12.3. Prevent cross-tenant leakage inside metrics

One tenant must never view another tenant's copy IDs, names, regions, retention/legal holds, or recipients. Enforce trusted authorization, data aggregation, and server-side scope filters. Metric dashboards themselves are data products requiring classification and access control.

### 12.4. Never trust client-supplied tenant headers

If an app/API receives `X-Tenant-Id` from a client, verify it against trusted identity and resource membership before returning counts. Even a list of copy names can disclose asset existence without returning payloads.

## 13. Copy creation and deletion events: instrumenting at the source

End-of-period inventory scans can miss short-lived copies created and deleted in between. Emit **copy lifecycle events** where data is created or received for near-real-time updates.

### 13.1. Recommended events

- `copy.create.requested` — job requested copy creation; not yet counted as materialized.
- `copy.materialized` — target existence verified.
- `copy.shared` — recipient/access path opened; does not always create a data copy.
- `copy.transform.completed` — derived representation persisted.
- `copy.restore.completed` — new restored database or environment created.
- `copy.transfer.acknowledged` — recipient confirmed receipt; map copy state.
- `copy.retention.reviewed` — purpose/retention/deletion updated.
- `copy.delete.requested` — deletion dispatched; still remains in retained count.
- `copy.delete.acknowledged` — provider responded per semantics.
- `copy.logical_absence.verified` — absent along tested paths.
- `copy.deletion_scope.verified` — target-level controls completed for declared scope.
- `copy.discovered.historical` — pre-existing copy newly discovered.
- `copy.owner.or_lineage.changed` — metadata changed; does not create a new copy.
- `copy.inventory.unknown` — adapter lacks coverage.
- `copy.recreated.by_restore` — resurrected data requiring review.

### 13.2. Structured JSON event

~~~json
{
  "event_ref": "evt-copy-opaque-42",
  "event_type": "copy.materialized",
  "copy_ref": "copy-opaque-42",
  "source_dataset_ref": "catalog/customer-profiles",
  "parent_copy_ref": "copy-source-opaque",
  "representation_kind": "masked_export",
  "provider_ref": "approved-test-storage",
  "recipient_ref": "test-platform-team",
  "tenant_scope_ref": "TENANT-TEST-A",
  "classification": "confidential",
  "purpose_ref": "integration-regression",
  "policy_version": "data-copy-count-v1",
  "occurred_at": "2026-11-30T09:00:00Z",
  "observed_at": "2026-11-30T09:00:01Z",
  "resource_version": "version-1",
  "verification_method": "provider_resource_metadata",
  "raw_customer_data_in_event": false
}
~~~

### 13.3. Events must not spawn new copies

Event logs must never contain full CSVs, SQL query results, bearer tokens, signed URLs, emails, or customer payloads. A copy-tracking system emits many events and can leak sensitive data into SIEM if poorly designed. Use metadata allowlists and opaque refs.

### 13.4. Dedup, idempotency, and out-of-order delivery

Provider webhook retries or job retries emit duplicate events for the same copy. Registry updates must use stable `copy_ref`, event ID, resource version, and idempotent state transitions. When `delete.verified` arrives before `create.materialized` over the network, never flip states by arbitrary arrival order; reconcile current provider state.

### 13.5. Events do not replace inventory scans

`transfer.acknowledged` does not reveal how many internal replicas a vendor created. `delete.requested` does not prove data is gone. Events improve freshness; **periodic discovery/reconciliation** remains the source of state verification.

## 14. Reconciliation: inventory snapshots and event streams

### 14.1. Data architecture

~~~mermaid
flowchart TD
  A["Create/transfer/delete events"] --> D["Event normalization & dedupe"]
  B["Provider APIs & inventory scans"] --> E["Copy discovery & reconciliation"]
  C["Data catalog, owner, labels, purpose"] --> F["Copy registry / lineage graph"]
  D --> F
  E --> F
  F --> G["Measurement contract + policy engine"]
  G --> H["Snapshot metrics (counts + coverage)"]
  G --> I["Risk, retention and owner alerts"]
  H --> J["Dashboard with definition/version"]
  I --> K["Remediation/verification workflow"]
  K --> F
~~~

### 14.2. Reconciliation workflow

1. Resolve provider accounts, workspaces, regions, and inventory permissions.
2. Scan resources with pagination and API rate-limit controls.
3. Map resource IDs/versions to existing copy identities.
4. Identify newly found copies and mark `DISCOVERED_HISTORICAL` if exact creation time is unknown.
5. Reconcile lifecycle, source lineage, owner, classification, and purpose.
6. For unspotted copies, **do not delete from the registry immediately**; distinguish deleted, lost permissions, API failure, move/rename, and provider eventual consistency.
7. Inspect details via per-resource scans: object versions, replicas, snapshots.
8. Record scan timestamp, completeness, errors, and policy version.
9. Recompute stock metrics with a `snapshot ID`, avoiding mixing asynchronous scans.
10. Escalate unknown/overretention/unapproved copies per policy.

### 14.3. Missing from listing ≠ deleted

Cloud APIs may omit items due to IAM scope or pagination; SaaS may hide archived/recycle-bin items; local devices may be offline. `NOT_OBSERVED` differs from `VERIFIED_DELETED`. Require deletion receipts, provider operation status, version-aware checks, and copy-specific semantics.

### 14.4. Scan windows and consistent snapshots

If inventory scans run from 09:00 to 09:20, a copy created at 09:10 may appear in one resource group while missing from the source table. Do not stamp the metric at 09:00 as globally consistent. Store `scan_started_at`, `scan_completed_at`, per-target freshness, and watermarks/point-in-time semantics where supported.

### 14.5. Desynchronization is a measurement quality signal

If event counts say 500 copies while the resource catalog lists 480, investigate duplicate events, unmaterialized requests, deleted objects, or missed scans. Never "pick the smaller number" to make dashboards look cleaner.

## 15. Cloud object storage, versions, and replication

### 15.1. One key with multiple versions

Object storage versioning supports current versions, noncurrent versions, and delete markers. A delete command may only insert a delete marker or hide the current view without purging retained versions. If measuring `stored object versions`, query versions per provider semantics; if measuring `logical dataset copy`, model versions as child/version entities per contract.

### 15.2. Replication and cross-region

An object in Region A replicated to Region B is two physical storage targets, yet one logical data product. Counting data-copy locations by region gives two; counting source dataset representations may give one dataset with replication factor 2. Name metrics clearly.

### 15.3. Data copies from sharing and downloads

Presigned URLs or public links do not create storage copies inside the provider. Yet each external download can create a recipient-device copy invisible to the provider. Never multiply logical copy count by link count; track `external_download_observed_count` as a separate exposure signal and flag external copy footprint as unknown where needed.

### 15.4. Backend block deduplication

Cloud providers may deduplicate physical blocks across snapshots; thus `snapshot_count × snapshot_size` does not equal stored physical bytes. For cost/capacity, use provider billed bytes/storage-class metrics separately rather than inferring physical costs from logical copy counts.

### 15.5. Object locks and legal holds

An object version under retention lock is a **still-retained copy** and must remain in counts. Never treat it as unnecessary solely due to age; verify hold/retention validity. Once expired, lifecycle deletion requires evidence; status may remain pending.

## 16. Databases, snapshots, clones, and PITR

### 16.1. Physical and logical dependencies

A managed database has:
- Primary data store.
- One or more read replicas.
- Manual snapshots/automated backups.
- PITR log sequence and restore points.
- Database clones for dev/staging.
- Materialized views, full-text search indexes, CDC exports.

A physical backup chain supports restoring to many timestamps, yet does not mean the backend stores a full dataset copy for **every PITR minute**. Counting every restorable timestamp as a copy renders retention/physical counts meaningless. Use separate units like `restore_point_count` or `backup_retention_window`.

### 16.2. Replica vs backup vs restored clone

| Asset | Purpose | How to count |
|---|---|---|
| Read replica | HA/scaling | Logical/physical replica target per contract |
| Snapshot | Restore state | Snapshot identity; do not infer full bytes |
| PITR logs | Recovery timeline | Separate retention/log metrics |
| Restored QA DB | Independent test access | New logical copy |
| Materialized view | Stored derived rows | Derived copy/representation if in scope |
| Nonmaterialized view | Logical query definition | Not a stored copy by default |
| CDC stream | Event records | Stream/materialized topic; messages separate metric |

### 16.3. Where overcounting occurs

If a restored DB appears in both the cloud resource list and database catalog, they are the same target, not two copies. Use canonical resource IDs or mapping rules; never count each connector record as a separate copy.

### 16.4. Where undercounting occurs

A DB clone on a QA laptop won't appear in cloud provider accounts. An exported file emailed out won't link automatically to DB resources. Build lineage from export/workflow events and registered copies, paired with confidence/unknown metadata.

### 16.5. Test restore/delete state

If a subject was validly deleted yesterday while QA restores last week's snapshot without applying the deletion ledger, that copy holds outdated personal records. Copy count includes the target, paired with `restore_policy_noncompliant_copy_count` and alerts. Never substitute raw counts for restore-gate tests.

## 17. Local development, CI/CD, Git, and test data

### 17.1. Developer local copies sit outside standard inventories

Data may sit in SQL dumps, Docker volumes, mounted test databases, browser HARs, IDE query caches, notebook checkpoints, or encrypted external drives. Lacking monitoring authority is not proof of zero data; prioritize **blocking raw production copies**, synthetic fixtures, and approved managed workspaces to shrink unknowns.

### 17.2. CI artifacts and test reports

A test producing screenshots, JSON snapshots, heap dumps, or temp CSVs may upload them to the CI provider. Per metric contract, each artifact archive is one logical target, or internal files may be tracked if they carry distinct retention/sharing. Never count a test run as a copy if no artifact was stored.

### 17.3. Git history and forks

A PII fixture committed to a repository persists across commits, branches, and forks. Git objects deduplicate internally, while forks/remote mirrors are independent data recipients. Deleting a file at HEAD does not erase object history or downstream forks. Count repo copy locations/known fork targets by scope rather than counting every commit as a full dataset copy unless version-specific.

### 17.4. Container images and volumes

Stopping a container does not delete named volumes. Image layers can retain SQL dumps or secrets that were `COPY`'d and deleted in a later layer. Registry inventories, CI caches, and local images have distinct lifecycles; track copies with separate identities/retentions.

### 17.5. QA masking does not erase provenance

A QA dataset with masked emails yet stable IDs or rare features can stay linkable. Tag `masked_derived_copy` with review-based classification rather than excluding it from sensitive-copy counts.

## 18. Logs, brokers, APM, and telemetry copies

### 18.1. Log records can hold personal data copies

If HTTP middleware auto-logs full requests/responses, a copy is written to application logs and forwarded to SIEM, vendor APM, and archival storage. Counting each log line as a full dataset copy distorts metrics; measure **log storage locations containing the category**, plus separate `sensitive_log_event_count`/`raw_payload_capture_count`.

### 18.2. Kafka/AMQP and DLQs

A topic has 7-day retention, replication factor 3, a DLQ, and a mirror cluster. Distinguish:
- Logical stream/topic copy location.
- Physical broker replicas.
- Retained event message counts.
- Snapshot/archive/offline export targets.
- Consumer indexes/warehouses/materialized sinks.

One event is not automatically a full customer dataset copy; it may hold one subject ref or update. Classification and subject footprint depend on schema/payload.

### 18.3. APM traces and metric labels

A trace event carrying raw emails in baggage/span attributes or `user_id` in high-cardinality metric labels creates a sensitive copy at the vendor. Monitoring for `Data copy count` must avoid leaking raw identifiers into telemetry. Use bounded labels (classification band, provider class, state, environment); never use `copy_ref`/`customer_email` as global Prometheus labels.

### 18.4. Log retention and deletion exceptions

Security logs may carry legitimate retention; never label every log copy unnecessary. Yet raw credentials/PII are rarely needed for security detection; enforce structured allowlists, retention, and masking. When a subject deletion request touches logs, review policies/holds and copy semantics rather than wiping an entire SIEM index.

### 18.5. "One log pipeline" is rarely one copy

Application log → agent buffer → message queue → SIEM hot index → archive → vendor backup spans multiple persistence targets. Counting rules must pick the granularity rather than lumping everything into one when measuring deletion targets — while avoiding double-counting ephemeral in-memory buffers outside scope.

## 19. Third-party SaaS, vendors, and AI data

### 19.1. External recipient copies are more than one webhook

A support SaaS vendor holds contacts/tickets, search indexes, report exports, and backups. An analytics vendor holds events, profile stores, materialized datasets, and subprocessor copies. Once data transfers to a vendor, organizations typically know only **logical receipt/recipient**, lacking full visibility into provider physical replicas.

### 19.2. Do not assign count=1 with absolute certainty

If a provider confirms "we receive one feed," record one known logical recipient representation per contract while setting `internal_provider_replica_count=UNKNOWN`. Never assume the vendor holds one physical copy, and never invent "10 estimated copies" as observed fact.

### 19.3. Independent recipients and subprocessors

A vendor may act as a processor under a DPA, an independent recipient, or a reseller with downstream subprocessors. When a recipient sets retention under separate roles/obligations, separate `known_copies`, `downstream_scope`, `retention_state`, and `evidence_strength`. Never apply identical deletion actions across every role.

### 19.4. AI and machine learning: transformed data still needs inventory

| Copy/derivative | Examples | What to assess |
|---|---|---|
| Training extract | Raw/filtered CSV/Parquet | Scope, content classification, retention |
| Evaluation dataset | Prompts and expected outputs | Real PII/secrets vs synthetic? |
| Feature table | Offline/online user features | Linkability, owner, recipient |
| Model checkpoint | Parameters, optimizer states | Not directly equivalent to raw records |
| RAG chunks | Extracted text/snippets | May retain original content |
| Vector index | Embeddings + metadata | Linkability and deletion paths |
| Prompt/response logs | AI SDK/vendor traces | Retention and recipient terms |
| Notebook cache | Dataframes/output artifacts | Additional local/cloud copy |
| Vendor internal backup | Provider-managed retention | Scope known/unknown per terms |

### 19.5. Deleting a training extract does not mean the model forgot

Deleting a dataset file reduces data copies without proving information no longer influences model weights. If subject deletion applies to trained models, run appropriate retraining/unlearning assessments; **Data copy count is not proof of unlearning**.

### 19.6. Vendor contracts and deletion confirmation

Track `requested`, `acknowledged`, `active records deleted`, `retained under backup policy`, `subprocessor confirmation pending`, and `verified for declared scope`. A certificate stating active data was deleted does not verify all backup physical bytes disappeared.

## 20. Copy count in retention, deletion, and restore

### 20.1. Metrics must align with the data lifecycle

Copy-reduction targets must reflect approved purposes/retentions, never one rigid threshold for all classes. Expired QA exports should be cleaned up, whereas active DR backups remain required.

### 20.2. Deletion state must not decrement counts prematurely

~~~text
Copy discovered / ACTIVE
  -> purpose ended / review
  -> deletion approved
  -> delete requested
  -> provider accepted
  -> logical resource absent verified
  -> versions/replicas/recipients reconciled
  -> count removed for the specific declared metric scope
~~~

Publish two separate metrics when meaningful: **visible logical copy count** and **retained physical/version locations still pending**. Never pretend one boolean captures both.

### 20.3. Legal holds and restore dependencies

A backup holding expired test data may remain retained for DR or legal hold. That is a retained copy, not deleted; dashboards must display owner, policy, review date, and restrictions. Deleting a shared backup to lower counts can destroy another tenant's valid data.

### 20.4. Preventing data resurrection

Restoring from an old snapshot can reintroduce a deleted subject. The copy registry must record the new restored target; restore gates must apply the current deletion ledger/ACLs/labels before serving. Even if copy count stays flat (overwriting a target), privacy regressions can occur — maintain a separate `restored_copy_policy_violation_count` metric.

### 20.5. Deletion confirmation is case-level evidence

If the source and one vendor copy were deleted while an offline export remains unknown, do not conclude "zero data copies" just because the active registry shows no rows. Require case-specific reconciliation, versions, external recipients, and disclosure of uncertainty.

### 20.6. Reducing counts while increasing risk is failure

Merging four restricted copies into one shared public bucket cuts counts while raising exposure. Optimization must weigh risk/recipient/access, not counts alone.

## 21. Data model design for Data copy count

A metrics system should separate **copy entities**, **dataset memberships**, **copy observations**, and **measurement snapshots** so historical events never mix with current stock.

### 21.1. Illustrative PostgreSQL DDL

~~~sql
-- Illustrative schema for learning; not a production migration.
CREATE TABLE metrics_copy_entities (
    copy_ref text PRIMARY KEY,
    provider_ref text NOT NULL,
    resource_identity text NOT NULL,
    representation_kind text NOT NULL,
    owner_ref text,
    recipient_ref text,
    purpose_ref text,
    classification text NOT NULL,
    state text NOT NULL,
    created_at timestamptz,
    last_observed_at timestamptz,
    retention_policy_ref text,
    evidence_ref text,
    UNIQUE (provider_ref, resource_identity, representation_kind)
);

CREATE TABLE metrics_copy_dataset_memberships (
    copy_ref text NOT NULL REFERENCES metrics_copy_entities(copy_ref),
    source_dataset_ref text NOT NULL,
    tenant_scope_ref text,
    relationship_kind text NOT NULL,
    PRIMARY KEY (copy_ref, source_dataset_ref, relationship_kind)
);

CREATE TABLE metrics_measurement_snapshots (
    measurement_ref text PRIMARY KEY,
    contract_version text NOT NULL,
    measured_at timestamptz NOT NULL,
    scan_started_at timestamptz NOT NULL,
    scan_finished_at timestamptz NOT NULL,
    known_target_count integer NOT NULL,
    successfully_scanned_target_count integer NOT NULL,
    missing_or_unknown_target_count integer NOT NULL,
    completion_state text NOT NULL
);

CREATE TABLE metrics_copy_observations (
    measurement_ref text NOT NULL
      REFERENCES metrics_measurement_snapshots(measurement_ref),
    copy_ref text NOT NULL
      REFERENCES metrics_copy_entities(copy_ref),
    observed_state text NOT NULL,
    provider_version_ref text,
    observation_method text NOT NULL,
    confidence text NOT NULL,
    observed_at timestamptz NOT NULL,
    PRIMARY KEY (measurement_ref, copy_ref)
);
~~~

`resource_identity` or `copy_ref` can carry sensitive internal identifiers; real deployments require opaque IDs, protected mapping tables, RBAC/ABAC, tenant filtering, and retention/auditing. `UNIQUE` is illustrative; provider resource identity may need account/region/workspace/version in the canonical key.

### 21.2. Snapshot consistency and membership history

This simplified schema stores current memberships; if **exact historical state at snapshot t** is needed, version relationships or store membership observations per measurement. Otherwise, later owner/source/tenant changes rewrite historical dashboards inaccurately.

### 21.3. Counting distinct copy identities in a snapshot

~~~sql
-- Runs solely on metadata registry; never queries raw subject records.
SELECT
    m.source_dataset_ref,
    COUNT(DISTINCT o.copy_ref) AS retained_logical_copies
FROM metrics_copy_observations AS o
JOIN metrics_copy_dataset_memberships AS m
  ON m.copy_ref = o.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
  AND o.observed_state IN (
      'active',
      'retained_with_reason',
      'on_hold',
      'pending_deletion'
  )
GROUP BY m.source_dataset_ref
ORDER BY m.source_dataset_ref;
~~~

If one copy holds two datasets, it appears in both groups while `COUNT(DISTINCT copy_ref)` stays accurate per membership. **The sum of groups does not equal global distinct copy count** when copies are shared.

### 21.4. Grouping by classification and state

~~~sql
SELECT
    c.classification,
    o.observed_state,
    COUNT(DISTINCT o.copy_ref) AS copy_count
FROM metrics_copy_observations AS o
JOIN metrics_copy_entities AS c
  ON c.copy_ref = o.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
GROUP BY c.classification, o.observed_state
ORDER BY c.classification, o.observed_state;
~~~

When classifications change post-snapshot, read historical classification from observations/materialized snapshots instead of current `metrics_copy_entities.classification` to keep trends accurate.

### 21.5. Copies missing owner/purpose

~~~sql
SELECT
    c.classification,
    COUNT(*) AS known_copies_missing_required_context
FROM metrics_copy_entities AS c
JOIN metrics_copy_observations AS o
  ON o.copy_ref = c.copy_ref
WHERE o.measurement_ref = 'MEASURE-TEST-001'
  AND o.observed_state IN ('active', 'retained_with_reason', 'on_hold')
  AND (c.owner_ref IS NULL OR c.purpose_ref IS NULL)
GROUP BY c.classification;
~~~

This indicates a **metadata governance issue**, not an automatic unauthorized verdict. Verify owner/purpose approval and scope rather than deleting a copy simply because a catalog field is NULL.

### 21.6. Coverage calculation in SQL

~~~sql
SELECT
    measurement_ref,
    known_target_count,
    successfully_scanned_target_count,
    missing_or_unknown_target_count,
    CASE
      WHEN known_target_count > 0
      THEN ROUND(
        100.0 * successfully_scanned_target_count
        / known_target_count, 2
      )
      ELSE NULL
    END AS known_target_scan_coverage_percent
FROM metrics_measurement_snapshots
WHERE measurement_ref = 'MEASURE-TEST-001';
~~~

Return `NULL` when the denominator is insufficient; never output 100% when known targets = 0. Also assess shadow copies outside the catalog, not just the ratio within the table.

## 22. Prometheus/OpenTelemetry and metric cardinality

### 22.1. Data copy count should be a gauge

A stock count at observation time fits a **gauge** rather than a counter. Copy creation/deletion attempts or events fit counters. Because provider discovery is asynchronous, pair metrics with `last_successful_scan_timestamp` and coverage so stale counts are not mistaken for current.

~~~text
# Illustrative metric names and sample values only.
data_logical_copies{classification="confidential",environment="test",state="active"} 14
data_logical_copies{classification="confidential",environment="test",state="pending_deletion"} 3
data_copy_inventory_targets_known{provider_class="object_storage"} 120
data_copy_inventory_targets_scanned{provider_class="object_storage"} 116
data_copy_inventory_last_success_timestamp_seconds{provider_class="object_storage"} 1796030000
data_copy_discovery_failures_total{provider_class="object_storage",reason="permission_denied"} 2
data_copy_created_total{provider_class="database",kind="qa_clone"} 25
data_copy_verified_deleted_total{provider_class="database",kind="qa_clone"} 18
~~~

Sample timestamps/counts are **simulated values**, not real measurements or official specifications. Define export aggregation strategies, contract versions, and labels rather than treating samples as production facts.

### 22.2. Why not use `copy_ref` as a label?

One time series per copy explodes cardinality into the millions. `email`, `customer_id`, and `signed_url` also leak PII into monitoring. Use bounded labels: classification tier, environment, provider class, copy kind, state, and optionally RBAC-controlled organization aggregation. Keep full IDs in protected inventory/case stores, never Prometheus labels.

### 22.3. Counters cannot replace stock reconciliation

`data_copy_created_total - data_copy_verified_deleted_total` rarely equals active inventory due to discovered historical resources, lost events, deduplication, logical source reclassification, and held copies. Stock gauges must be built from **reconciled measurement snapshots**.

### 22.4. OpenTelemetry metrics and spans

In tracing, a `copy.materialized` event can carry an opaque operation ref and bounded metadata, never logging raw copy resource paths containing emails/PII. Span sampling/exemplars and baggage must likewise avoid sensitive identifiers. Metrics support operational visibility and must not become a data-copy leak themselves.

### 22.5. Handling stale time series

A gauge that stops updating when a connector dies holds old numbers looking normal. Track scan age, scrape health, adapter errors, and a dashboard "data stale/partial" state. Never treat missing metrics from an offline exporter as 0.

## 23. Dashboards: displaying counts with context

### 23.1. Suggested dashboard panels

| Panel | Question |
|---|---|
| Known logical copies | How many known copies remain in scope? |
| Copy count by classification | How many copies are sensitive? |
| Copy count by purpose | Which copies serve active vs ended purposes? |
| Copy count by recipient | Internal/vendor/public/unknown? |
| Retention exceptions | How many copies are held or pending? |
| Unapproved/orphan/expired | Which copies need urgent review? |
| Copy creation vs verified deletion | Is the creation/deletion balance improving? |
| Inventory scan coverage | Do counts cover enough known targets? |
| Newly discovered historical copies | Did counts rise due to late discovery? |
| Last successful reconciliation | Are metrics still fresh? |
| Active copy reconciliation backlog | How many targets remain open? |
| External confirmation pending | Which vendors/subprocessors haven't confirmed? |
| Data source→recipient graph | Where do copies originate and flow? |
| Copy ratio vs approved target | Which workstreams show excess growth? |

### 23.2. Drill-downs must be access-controlled

Business owners need totals by environment and category, whereas security/privacy teams need resource details. Never expose raw object keys, legal hold refs, customer subject IDs, or vendor access tokens to all dashboard viewers.

### 23.3. Every number needs metadata

A KPI tile "Data copies: 72" should display:
- Metric contract/version.
- Dataset/tenant/provider scope.
- Observation timestamp and scan window.
- Included states and whether source copies are counted.
- Inventory coverage/unknown targets.
- Change decomposition against prior periods.

### 23.4. Time-period reporting

A `Last 30 days` trend may show structural breaks from new connectors or copy-definition version changes. Annotate changes and **restate historical counts** under the same contract when data allows; never compare 20 logical copies last period with 40 physical versions this period as the same metric.

### 23.5. Never gamify "fewer is always better"

Teams can game charts by hiding copies from inventory, disabling monitoring, or deleting useful backups. KPIs should combine **fewer unapproved/expired copies**, **higher coverage**, **preserved legitimate retention**, **zero data resurrection**, and **copy-creation controls**.

## 24. Alerts, thresholds, and risk-based responses

### 24.1. Alert triggers

- New sensitive copy at an unapproved recipient.
- Production-derived copy created in dev/test outside exceptions.
- Owner/purpose missing past review deadline.
- Copy still materialized past retention expiry.
- Abnormal surge in external exports relative to approved workflows.
- Vendor copy deletion confirmation overdue per contract.
- Snapshot/volume persisting after test environment retirement.
- New downstream copy discovered after deletion case closed.
- Data resurrected by restore/replay.
- Unknown provider scope or unscannable inventory adapter.
- Sudden copy-count jump despite flat workload (requires verification).
- Abnormal drop in backup/DR copies risking recovery loss.

### 24.2. Severity must reflect classification and access

| Scenario | Response direction |
|---|---|
| Valid increase in known synthetic QA fixtures | Monitor capacity/TTL |
| Confidential CSV in public bucket | High-priority incident triage/containment |
| Full prod DB dump on unmanaged endpoint | Critical review depending on exposure |
| Legally held backups grow per policy | Retention review; do not delete |
| Vendor copy pending expiry | Follow up per SLA |
| Unknown source/owner copy | Governance investigation |
| Missing DR replicas after cleanup | Availability/BCP incident |
| Offline connector drops count to 0 | Monitoring failure, never report success |

### 24.3. Thresholds have no universal number

An engineering team may budget `non-source copies ≤ N` for QA datasets under approved policy, where N depends on architecture, availability, contracts, and data class. Never impose "max 2 copies per dataset" onto DR, multi-region HA, and legal records.

### 24.4. Alerts must not carry raw data in notifications

Alerts need copy ref, reason, owner, purpose, policy version, classification, state, protected console link, and observation time — never full CSVs, password-bearing DSNs, signed URLs, or customer samples in broad emails/tickets.

### 24.5. Never auto-delete merely for exceeding a budget

When counts exceed budget, block unapproved copy creation or trigger authorized review. Actual deletion must check retention, legal holds, DR dependencies, tenant scope, and provider semantics with per-target verification. Blindly deleting old copies causes data loss or compliance breaches.

## 25. Data quality, uncertainty, and metric reliability

### 25.1. Four quality dimensions

1. **Completeness:** Were all providers/accounts/versions/derived copies found?
2. **Accuracy:** Does the resource still exist, and are metadata and classification accurate?
3. **Uniqueness:** Is each copy counted once rather than duplicated across connectors?
4. **Timeliness:** Is the measurement fresh enough for current decisions?

Additional dimensions: source lineage validity, owner/retention accuracy, deletion-evidence strength, and authorization scope.

### 25.2. Common causes of inaccurate counts

| Condition | Resulting distortion | Check |
|---|---|---|
| Cloud API missing pagination | Undercount | Page completeness |
| Connector lost permissions | Artificial count drop | Scan health/coverage |
| Same resource in two collectors | Overcount | Canonical identity |
| Resource renamed/moved | Artificial jump/drop | Stable provider ID/version |
| Delete marker while old versions stay | Underreported retained versions | Version-aware reconciliation |
| Snapshot block dedup | Wrong storage byte estimate | Distinct copies vs physical blocks |
| Vendor attestation omits subprocessors | Downstream undercount | Unknown external scope |
| Raw events counted as full dataset | Overcount | Representation kind/grain |
| Unmaterialized export request | Overcount | Target existence check |
| Unregistered local workspaces | Undercount | Copy-creation policy/endpoint discovery |
| Classification changed after creation | Stale sensitive count | Label propagation |
| ETL rediscovers history | Artificial trend spike | Separate discovery vs creation |
| Async deletion pending | Premature decrement | Verification state |
| Missing owner | Missed retention alerts | Orphan-copy workflow |
| Unsynchronized snapshot times | Inconsistent counts | Scan window/watermark |

### 25.3. Unknown does not mean "hidden extrapolation"

If only 90/100 known targets scanned, publish **observed count and 90% known-target coverage** rather than multiplying by `1/0.9`, because targets hold uneven copy counts. When sampling-based estimation is needed, explicitly define model, assumptions, and uncertainty intervals separate from observed counts.

### 25.4. Do not mistake discovery date for creation time

A resource first seen today may have existed since last year. Record `first_observed_at` alongside `provider_created_at` when evidenced. Increases from newly discovered historical assets differ from copies created today.

### 25.5. Reporting quality gates

Never publish an unqualified KPI when critical provider coverage is missing or contract version is unrecorded. Publish **partial data** with unknowns/owners rather than blocking all reporting, provided labels remain transparent and prevent wrong deletion decisions.

## 26. Policy-as-code for Data copy count

~~~yaml
data_copy_metrics_policy:
  id: data-copy-count-v1
  owner: data-governance-and-platform-security
  effective_version: 2026-11-30-v1

  measurement:
    default_unit: logical_copy_entity
    include_source_copy: true
    count_materialized_only: true
    count_shared_link_as_stored_copy: false
    count_versions_and_replicas_in_separate_views: true
    distinct_resource_identity_required: true
    unknown_target_not_zero: true
    publish_coverage_and_freshness: required

  source_inventory:
    required:
      - source_dataset_ref
      - provider_and_account_ref
      - copy_ref
      - classification
      - purpose_ref
      - owner_ref
      - recipient_ref
      - tenant_scope_ref
      - retention_ref
      - lifecycle_state
      - evidence_ref
    source_and_derived_lineage: required
    historical_vendor_and_local_copy_review: required

  collection:
    lifecycle_events: enabled
    periodic_reconciliation: enabled
    provider_specific_adapters: required
    metadata_first_inventory: true
    raw_payload_in_metrics_or_logs: prohibited
    insufficient_provider_permissions: coverage_gap_not_zero
    event_duplicates: deduplicate_by_stable_identity

  copy_creation:
    synthetic_default_for_test: true
    production_export_requires_purpose_and_scope_approval: true
    external_recipient_registration: required
    expired_approval: block_or_review
    apply_data_minimization_before_materialization: true

  retention:
    legal_hold_and_dr_exception_review: required
    deletion_requested_not_completed: true
    provider_accepted_not_verified: true
    copy_version_and_backup_reconciliation: required
    restore_gate_deletion_ledger: required

  alerts:
    - unapproved_sensitive_copy
    - expired_copy_without_valid_hold
    - unowned_or_purposeless_copy
    - high_risk_external_materialization
    - copy_recreated_after_approved_deletion
    - inventory_coverage_drop
    - critical_restore_point_loss

  dashboards:
    report_metric_unit_and_definition_version: true
    separate_stock_and_flow: true
    separate_logical_and_physical_replica_counts: true
    separate_unknown_copies_and_known_target_gaps: true
    no_subject_or_copy_ids_in_time_series_labels: true

  change_review:
    - new_provider_or_vendor
    - new_copy_kind_or_storage_class
    - retention_hold_or_backup_change
    - dataset_classification_change
    - new_dev_ci_ai_export_flow
    - metric_counting_contract_change
    - deletion_or_restore_semantics_change
~~~

YAML is a **reference policy structure**, not executable directly by AWS, GCP, Azure, databases, Kafka, SaaS, or Prometheus. Each rule needs implementation and testing; never treat threshold config as proof that all copies are governed.

### 26.1. Policy version drift

If `data-copy-count-v1` changes to count incremental snapshots as separate entities, backfill/restate metrics or display a definition-change annotation. Prevent business stakeholders from mistaking a formula change for real data duplication.

### 26.2. Permissions and separation of duties

Inventory workers can read metadata without downloading raw datasets; deletion workers hold narrow permissions tied to approved manifests; security reviewers inspect risk states without altering policies/receipts unilaterally. Avoid a single service account able to scan, decrypt, export, and delete every copy.

## 27. Optimizing copy count without breaking functionality

### 27.1. Targeted interventions

| Issue | Suggested intervention | Verification metric |
|---|---|---|
| QA holds many prod-like dumps | Synthetic fixture generators, ephemeral DBs | Unapproved/expired QA copies drop |
| Manual exports forgotten | Managed scoped export service, TTL | Orphan export count drops |
| Two teams hold identical full copies | Approved shared restricted service if appropriate | Copy count/recipient scope review |
| Logs hold raw PII | Logging allowlists, masking at source | Sensitive log locations/raw capture drop |
| Full-row BI exports | Coarse aggregates and no raw drill-through | Derived sensitive copies drop |
| Excess Kafka topic retention | Schema minimization and purpose-based TTL | Retained event copy footprint drops |
| Vendor contacts outlive contracts | Deletion confirmation workflow | Pending vendor copies drop |
| QA restores reintroduce old records | Restore-gate deletion ledger | Resurrected copy violations drop to 0 |
| Unmanaged object versions | Provider lifecycle + hold-aware expiry | Expired version count drops |
| Public signed exports | Access revocation, minimize recipients | Exposure footprint drops |
| Excess/missing DR snapshot chains | Policy-based recovery design | Compliance + restore-test results |

### 27.2. Optimization is a constrained experiment

Before deleting a copy, check purpose, owner, active consumers, schema constraints, DR recovery points, legal holds, and tenant scope. Afterward, verify copy deletion **and** confirm services keep functioning without rehydrating data outside policy. Never make "cut counts at all costs" the goal.

### 27.3. Preventing copies at creation beats cleaning up later

Egress contracts sending only needed fields, ephemeral test workspaces, role-restricted queries, synthetic QA fixtures, and time-bound exports cut both cost and monitoring risk. Cleaning up a full production dump after 30 days still leaves 30 days of exposure; prevention at the source is usually more valuable.

### 27.4. Separate cost metrics

A logical snapshot count cannot estimate physical storage due to compression, deduplication, sparse data, replication, archival tiers, and billing models. For financial goals, pair with provider billed bytes/cost metrics rather than inferring costs from Data copy count.

## 28. Data copy count test matrix

### 28.1. Definition, identity, and counting tests

| Test | Scenario | Expectation |
|---|---|---|
| Single source | Original dataset has one target | Source-inclusive count = 1 |
| One source + one clone | Clone exists independently | Count = 2 per contract |
| Two events for same copy | Duplicate `copy.materialized` | Counted once by identity |
| Same resource via two collectors | Cloud API and DB catalog | One canonical target |
| Resource renamed | Stable ID, new name | Count unchanged |
| Resource moved | Account/location legitimately changes | Track identity/version, never duplicate |
| Alias to same object | Two URLs, one stored object | One stored copy, two access paths |
| Read replica | Replica still active | Per defined copy/replica view |
| Incremental backup | Shared blocks across snapshots | Do not infer physical bytes/full copies |
| PITR minutes | 1,440 restore timestamps | Never treated as 1,440 full copies |
| Nonmaterialized view | SQL query definition | Not automatically counted as stored copy |
| Materialized view | Stored derived data | Derived copy if in scope |
| Full export | One materialized CSV file | Independent copy target |
| Export requested but failed | API attempt produced no file | Not counted as materialized |
| Copy-on-write clone | Logical clone with own lifecycle | Counted per logical contract |
| Object V1/V2 | Two retained versions | Separate version-specific count |
| Delete marker | Current object hidden, old version stays | Retained version does not vanish |
| Cloud replica | Regions A and B | Physical view counts both; logical per contract |
| Same hash in two buckets | Identical content, independent recipients | Two independent copy targets |
| Same data via two path aliases | Both point to same object | No double count for same resource |
| Kafka 1M events | One retained topic location | Never called 1M full dataset copies |
| SIEM logs with PII | One persistence target holding sensitive traces | Copy location + separate event-count metric |
| Git many commits | One repository history/remote copy | Never treat every commit as full dataset |
| Newly discovered old copy | Created last month, found today | Trend change = discovery, not creation |
| Source-included flag off | Non-source copies metric | Excludes source per definition |
| Source ID unknown | Unresolved source | Explicit review, no silent selection |
| Unknown external vendor replicas | No count from provider | Unknown scope, no fabricated counts |

### 28.2. Identity, scope, and classification tests

| Test | Scenario | Expectation |
|---|---|---|
| Shared Tenant A/B DB | One resource holds both | Global count 1; memberships A=1, B=1 |
| Copy holds only Tenant A | Tenant B queries | B sees neither ref nor data |
| Client spoofs tenant header | Untrusted `X-Tenant-Id=B` | Deny/out-of-scope |
| Same dataset across multiple accounts | Distinct canonical resource IDs | Count distinct locations |
| Cross-region alias | Two inventory IDs point to one resource | Properly deduplicated |
| New restricted field | Dataset classification upgraded | Sensitive-copy count re-evaluated |
| Masked derivative | Stable customer IDs remain linkable | Classification not auto-Public |
| Fully synthetic fixture | Not derived from real people | Accurate data type/provenance |
| Mixed A/B export | Export scope wider than approved | Alert; no whole-tenant false claims |
| Copy contains two datasets | Memberships to A and B | Global distinct 1, grouped 2 memberships |
| Owner missing | Active resource, owner NULL | Orphan count/review |
| Purpose missing | Retention eligibility unknown | Review, no auto-delete |
| Approval expired | Active copy yet expired authorization | Unapproved/expired review |
| Retention hold | Copy required per policy | Included as held |
| Legal scope conflict | Tenant A expired, Tenant B on hold | No blind shared-resource deletion |

### 28.3. Inventory, event, and freshness tests

| Test | Scenario | Expectation |
|---|---|---|
| Event arrived | Materialization confirmed | Registry updated idempotently |
| Duplicate event | Same provider ID | Count unchanged |
| Delayed event | Delete confirmed before create event | Reconcile by version/current state |
| Provider 429 | Rate limiting | Backoff + incomplete coverage |
| API permission denied | Scan target unreadable | Unknown, not 0 |
| 10-page pagination | Asset sits on last page | Discovered and counted |
| Interrupted scan | Unscanned targets remain | Partial snapshot |
| Unregistered cloud account | Shadow inventory gap | Onboarding/inventory review |
| Historical vendor discovered | Vendor from old contract | Count updated with discovery reason |
| Offline endpoint | Laptop offline | Unknown local scope |
| Resource 404 | Could be wrong account/permissions | Not auto-verified deleted |
| Delete request queued | Status `PENDING_DELETE` | Remains in retained count |
| API 202 Accepted | Async deletion | No premature decrement |
| Logical absent, old versions stay | Current object gone | Version count retained/pending |
| Partial vendor certificate | Active only, backup pending | Separate copy states |
| Connector dies | Gauge stops updating | Stale indicator and health alert |
| Reconciliation mismatch | Events say 50, API lists 48 | Explicit discrepancy |
| 20-minute snapshot scan | Resources changed mid-scan | Timing uncertainty recorded |
| Measurement policy changed | Newly includes snapshots | Annotate definition break |
| Duplicate owner mapping | One copy has two contacts | Count stable, metadata updated |
| Source alias changed | Data catalog rename | Lineage stays stable |
| Scan returns 0 known targets | Denominator 0 | Coverage N/A, not 100% |

### 28.4. Deletion, restore, and external recipient tests

| Test | Scenario | Expectation |
|---|---|---|
| Copy retention expired | No hold/dependency | Eligible for review |
| Copy still needed for DR | Valid recovery policy | Retain with reason |
| Shared backup includes Tenant B | Deletion request from A | Do not delete shared B scope |
| Restore old snapshot | Subject deleted yesterday | Apply ledger before serving |
| Backup restored to QA | New logical clone created | Copy count updated |
| Vendor delete accepted | Job pending | Not verified |
| Vendor active removed | Backup still retained | Separate retained-copy state |
| Subprocessor unknown | Provider lacks exact replica count | Unknown chain, not 0 |
| Externally downloaded CSV | Link revoked; file may remain | Recipient copy follow-up |
| Git HEAD redacted | Old history/forks remain | Copy inventory not all clear |
| CI artifact UI deleted | Runner caches remain | Copy status pending/review |
| KMS key disabled | Reversible | Do not claim crypto-erased |
| Shared key destruction proposed | Other held data depends on it | Block/review |
| No resurrection on replay | Old CDC event arrives | Consumer guards enforced |
| Incident evidence held | Snapshot needed for investigation | Retain restricted |
| Timeout on delete | API outcome unknown | Reconcile before updating |
| Delete operation retry | Idempotency key reused | No duplicate wrong-target deletion |

### 28.5. Dashboard, privacy, and reporting tests

| Test | Scenario | Expectation |
|---|---|---|
| Full-scope dashboard | Known targets and counts | Unit/version/coverage shown |
| Partial scope | 2 of 10 providers offline | Partial badge/label, no false zero |
| Stock vs flow | Created 20/deleted 10 | Do not infer stock if discovery drifted |
| Logical vs physical | Incremental snapshot chain | Never sum arbitrarily |
| Risk score | Policy weights | Never labeled as copy count |
| PII in metric label | Customer email, signed URL | Test fails/denies |
| Cross-tenant drill-down | Tenant A views B's resource IDs | Authorization denies |
| Missing timestamp | Count lacks cutoff | Report invalid/needs review |
| Historical restatement | Contract version changed | Annotation/recomputed history |
| SLA lag | Provider receipt pending | Outstanding alert |
| Zero coverage denominator | No known targets | N/A, not full coverage |
| False all-deleted claim | Unresolved backups/copies | Fails report validation |
| New external recipient | Vendor missing from registry | Discovery and governance trigger |
| Count drops on API failure | Sensor health failed | Never reported as cleanup success |

### 28.6. Composite test fixture

~~~yaml
copy_metric_test_fixture:
  environment: isolated-test
  metric_contract_ref: data-copy-count-v1

  source:
    dataset_ref: DATASET-TEST-ORDERS
    tenant_memberships:
      - TENANT-TEST-A
      - TENANT-TEST-B
    classification: confidential
    copy_ref: SOURCE-COPY-TEST

  known_copies:
    - ref: SOURCE-COPY-TEST
      kind: source
      state: active
    - ref: READ-REPLICA-TEST
      kind: read_replica
      state: active
    - ref: QA-CLONE-TEST
      kind: qa_clone
      state: active
    - ref: EXPIRED-EXPORT-TEST
      kind: csv_export
      state: pending_deletion
    - ref: HELD-BACKUP-TEST
      kind: recovery_backup
      state: on_hold
    - ref: VENDOR-EXPORT-TEST
      kind: external_recipient_copy
      state: retained_with_reason

  duplicate_events:
    - copy_ref: QA-CLONE-TEST
      provider_event_id: EVT-TEST-001
    - copy_ref: QA-CLONE-TEST
      provider_event_id: EVT-TEST-001

  non_stored_references:
    - ref: LINK-TEST-ONE
      target_copy_ref: VENDOR-EXPORT-TEST
    - ref: LINK-TEST-TWO
      target_copy_ref: VENDOR-EXPORT-TEST

  scan_coverage:
    known_targets: 4
    successful_targets: 3
    unknown_targets: 1

  expected:
    known_retained_logical_copy_count: 6
    non_source_copy_count: 5
    duplicate_events_change_count: false
    shared_link_adds_stored_copy: false
    known_target_scan_coverage_percent: 75
    not_scanned_target_is_zero_copies: false
    held_backup_not_deleted: true
    export_delete_requested_still_counted: true
~~~

The fixture uses fake data/opaque refs with zero production rows or secrets. Count `6` matches the six `known_copies` in the fixture and does not represent a real system.

## 29. Case study: computing Data copy count on a multi-tenant commerce platform

### 29.1. Context

A commerce application serves customers in Tenants A/B with a primary order database, read replica, DR backups, support search, BI warehouse, test environments, CI, and vendor delivery. A review uncovers several copies outside the planned data map.

~~~mermaid
flowchart TD
  A["Source orders DB C0"] --> B["Read replica C1"]
  A --> C["DR snapshots C2, C3"]
  A --> D["Support index C4"]
  A --> E["QA clone C5"]
  A --> F["Warehouse extract C6"]
  F --> G["Vendor CSV C7"]
  A --> H["Legacy Git fixture C8"]
  E --> I["CI test artifact C9"]
  J["Discovery / events / owners"] --> K["Copy registry"]
  B --> K
  C --> K
  D --> K
  E --> K
  F --> K
  G --> K
  H --> K
  I --> K
  K --> L["Metrics and risk decisions"]
~~~

### 29.2. Reconciled copy inventory

| Ref | Representation | Purpose/state | Classification | Issue |
|---|---|---|---|---|
| C0 | Source DB | Active operations | Confidential | Approved |
| C1 | Read replica | Active HA/read | Confidential | Approved |
| C2 | DR snapshot T1 | Retained DR | Confidential | Approved |
| C3 | DR snapshot T2 | Retained DR | Confidential | Approved |
| C4 | Support search index | Active support | Confidential | Approved if scoped |
| C5 | QA clone | Migration test ended | Confidential | Expired review |
| C6 | Warehouse extract | Finance reporting | Confidential/linkable | Field review |
| C7 | Vendor CSV | External report | Confidential | Deletion confirmation pending |
| C8 | Legacy Git fixture | No current purpose | Confidential | Unauthorized historical copy |
| C9 | CI artifact | Test run closed | Confidential | Expired cleanup candidate |

**Case counting rule:** each resource C0–C9 is one known logical copy entity; snapshots C2/C3 are counted separately as restore-point copy targets; replication blocks are not added. All tenant memberships are managed in a separate table. All 10 entities currently exist or remain retained per case evidence.

### 29.3. Computing the metrics

- **Known retained logical copy count:** 10 (C0–C9).
- **Known non-source copy count:** 9 (C1–C9).
- **Known QA/CI copies requiring disposition review:** 2 (C5, C9).
- **Known unauthorized historical repository copy:** 1 (C8).
- **Known external vendor copy pending confirmation:** 1 (C7).
- **Known approved DR snapshot copies:** 2 (C2, C3), not deleted merely to reduce counts.
- **Sensitive copy count:** up to 10 per the example's classification; publishing an official number requires checking source/derived assessments and scope across all C0–C9.
- **Coverage:** suppose 9/11 known provider/resource target groups scanned successfully; coverage = 81.82% of **known targets**, not 81.82% of all actual data.

"10" is the **observed known count** in the illustrative inventory, not the complete enterprise total when two target groups remain unscanned.

### 29.4. Practice questions

1. Specify the measurement contract: source included, snapshots included, and what constitutes a distinct copy.
2. Draw graph C0–C9 distinguishing derived vs physical replica relationships.
3. Why aren't C2/C3 automatically deemed unnecessary despite holding the same customer data?
4. Distinguish expired retention on C5/C9 from immediate permission to delete.
5. If C7 has unknown provider backups, how should count and coverage be recorded?
6. If Git repo C8 was forked, which additional locations must be reconciled?
7. If C5 holds both A and B while A requests cleanup, can the whole clone be dropped?
8. Write SQL `COUNT(DISTINCT copy_ref)` for a measurement snapshot.
9. Design copy-creation instrumentation so new QA clones enter the catalog automatically.
10. For C6, design field minimization and BI drill-through limits.
11. If C7's provider returns `202 Accepted` on deletion, does the count drop immediately?
12. Why shouldn't a share link to C7 count as a new stored copy?
13. For C8, if a new commit removes the fixture, does the count drop to 0 automatically?
14. If a cloud scanner shuts down and C2/C3 vanish from the dashboard, how do you distinguish that from deletion?
15. Design alerts for expired exports, missing owners, and unexpected recipients.
16. Add source/tenant memberships so Tenant A's dashboard never leaks Tenant B.
17. Write a data-quality gate requiring all 11 known targets scanned or reporting partial.
18. Propose ways to cut copy count without breaking DR.
19. Write a runbook when restoring C2 resurrects a synthetic deleted subject.
20. Formulate "verified" vs "unverified" conclusions when closing a cleanup case.

### 29.5. Remediation plan

| Target | Appropriate action | Companion metric |
|---|---|---|
| C0 | Retain per purpose | Source count |
| C1 | Retain if HA/read purpose active | Approved replica count |
| C2/C3 | Retain per DR retention | Held/retained recovery copies |
| C4 | Audit search auth and deletion propagation | Derived sensitive copy count |
| C5 | Review owner/purpose; clean up when eligible | Expired QA copy |
| C6 | Filter projection/aggregation, retention review | BI derived copy count |
| C7 | Await vendor confirmation per contract | Third-party pending |
| C8 | Restrict repo, inspect history/forks and actual exposure | Unapproved historical copy |
| C9 | Clean up CI artifacts/caches per retention | Expired test copy |

There is no shortcut like "delete 5 copies immediately to hit target 5" without checking DR, holds, shared tenancy, and downstream recipients.

### 29.6. Illustrative case report

~~~yaml
copy_metric_case_report:
  case_ref: COPY-METRIC-COMMERCE-42
  metric_ref: data-logical-copy-count-v1
  observation_cutoff: 2026-11-30T09:00:00Z
  source_dataset_ref: catalog/commerce-orders

  observed:
    known_retained_copies: 10
    non_source_copies: 9
    known_unauthorized_historical_copies: 1
    expired_qa_ci_copies_under_review: 2
    external_pending_confirmation: 1
    approved_dr_snapshot_copies: 2

  inventory:
    known_target_groups: 11
    successfully_scanned_groups: 9
    coverage_percent: 81.82
    unscanned_target_groups: 2
    external_subprocessor_replica_scope: unknown

  open_actions:
    - review_qa_clone_and_ci_artifact
    - investigate_legacy_git_history_and_forks
    - follow_up_vendor_deletion_confirmation
    - recheck_missing_inventory_groups

  statement:
    metric_status: partial_observed_known_copies
    all_physical_copies_disposed: not_claimed
    raw_customer_data_in_report: false
~~~

### 29.7. Calibrated interpretation

"10 logical copies were inventoried under definition v1, of which 9 are non-source derivatives. Two inventory source groups remain unscanned and the vendor's internal replica scope is unverified; hence 10 is the **known count**, not a certain total." This conclusion is useful without overstating assurance.

## 30. Runbook when Data copy count spikes or drops abnormally

### 30.1. Distinguish real changes from measurement errors

| Signal | Possible cause | Action |
|---|---|---|
| Sudden count drop | Scanner lost permissions or real deletions | Check coverage and provider state |
| Count rises after vendor adapter onboarding | Historical copies newly discovered | Tag discovery origin |
| Expired copies rise | Purpose ended without cleanup running | Owner/retention review |
| Sensitive external copies rise | Export pipeline widened scope | DLP/egress and recipient review |
| DR copies drop abnormally | Bad cleanup or backup failure | Availability/DR incident |
| Vendor pending refuses to drop | Missing deletion receipts | Contract/SLA follow-up |
| Copy resurrected after restore | Old snapshot/backfill | Quarantine, deletion gate |
| Huge count in Kafka | Confused event messages with dataset copies | Fix metric grain |
| Costs don't drop with copy count | Shared blocks/compression/billing differ | Separate storage cost view |
| Copy count 0 yet unknown high | Incomplete inventory | Never claim all deleted |

### 30.2. Triage workflow

~~~text
metric anomaly detected
  -> identify contract version, time window, scope and freshness
  -> verify collectors, provider permissions and scan completion
  -> compare lifecycle events, provider listing and canonical identities
  -> classify changes: created, discovered, deleted, reclassified, stale
  -> assess classification, purpose, tenant, recipient and retention
  -> route copies to owner/security/privacy/DR as relevant
  -> contain unauthorized access/export only under approved authority
  -> reconcile copies and per-target evidence
  -> update metric and document uncertainty
  -> prevent recurrence at source and add regression tests
~~~

### 30.3. Never auto-delete when counts exceed budget

Snapshots kept for legal hold or DR must not be deleted just to make KPIs look prettier. Require approved manifests, dependency checks, and vendor-specific semantics. Prioritize blocking new unapproved copies and restricting permissions before deleting.

### 30.4. Do not create raw dumps just to investigate metrics

When one source dataset has 40 copies, you do not need to download 40 raw copies to compare hashes. Use object metadata, version IDs, source lineage, events, approved content fingerprints, and limited protected inspection only if truly needed. Investigations also carry purpose/retention and can themselves spawn copies.

### 30.5. Correcting reports when numbers erred

If counts change due to a discovery bug or identity deduplication, record the issue/correction, measurement contract/version, and affected historical windows. Never erase old numbers or frame counting bugfixes as deletion success.

## 31. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Leaving "copy" undefined | Teams count differently | Versioned measurement contract |
| Counting every row as a dataset copy | Inflated counts | Separate row count from location count |
| Counting share links as stored copies | Overcount | Separate access-footprint metric |
| Treating each PITR timestamp as a full backup | Massive overcount | Restore-point/window metric |
| Ignoring versions/replicas | Undercount | Provider-aware inventory |
| Counting incremental blocks as full datasets | Wrong physical/logical semantics | Separate version/physical views |
| Deduplicating solely by content hash | Merges distinct recipients | Canonical location identity |
| Counting each connector record | Double count | Cross-system ID mapping |
| Using mutable filenames as identity | Renames make counts jump | Stable resource refs |
| Counting export requests instead of materialized copies | False positives | Verify existence |
| Subtracting `created - deleted` as current | Drift/missing events | Reconciled inventory stock |
| Treating API delete accepted as deleted | Underreports retained copies | Per-target verification |
| Assuming source deletion deletes vendor copies | External retention remains | Recipient register |
| Treating vendor count=1 as all physical replicas | Overclaim | Unknown downstream scope |
| Not registering local dev copies | Shadow copies | Synthetic/managed dev policies |
| Assuming stopped Docker container deleted volume | Stale DB state | Volume inventory |
| Assuming deleting from Git HEAD erased everything | History/forks remain | Copy lineage review |
| Not treating logs/APM as data copies | PII enters telemetry | Egress and log inventory |
| Treating masked production data as anonymous | Linkability risk | Classification/risk review |
| Treating RAG embeddings as unrelated | Sensitive derivatives remain | AI data lineage |
| Treating retention-locked backups as "junk" | Violates legal/DR obligations | Hold-aware review |
| Purging shared multi-tenant snapshots | Accidentally wipes Tenant B | Granular dependency decisions |
| Scan fails → count=0 | False deletion success | Coverage health/unknowns |
| Scanning 80% of targets and reporting absolute total | Misleading KPI | Known count + coverage |
| Not separating historical discovery | Misread trends | Discovery vs creation |
| Changing definitions unannotated | False trends | Version/restate |
| Mixing stocks and flows | Invalid math | Separate gauges/counters |
| Putting `copy_ref`/customer ID in metric labels | Cardinality and data leak | Bounded labels |
| Treating count rise as confirmed breach | False severity | Assess audience/access |
| Treating count drop as privacy improvement | May be lost sensors | Risk and quality checks |
| Minimizing by deleting DR backups | Availability failure | Recovery guards |
| Tenant sees cross-tenant copy refs | Information leak | Trusted tenant auth |
| Reporting only total count | Unclear which copies need action | Breakdown by purpose/status |
| Metric reports expose raw file URLs | New exposure | Protected opaque refs |
| Not testing restores | Resurrected deleted data | Restore ledger barrier |
| Optimizing only storage cost | Misses risk/retention | Multi-objective governance |

## 32. Implementation checklist for Data copy count

### 32.1. Definitions and inventory

- [ ] Metric contract, owner, version, observation timestamp, and scope exist.
- [ ] Logical, physical/version, subject footprint, and access counts are clearly defined.
- [ ] Source-inclusive vs non-source convention is published.
- [ ] Canonical copy identity and deduplication rules exist per provider/recipient.
- [ ] Virtual references/views are distinguished from materialized copies.
- [ ] Registry includes source lineage, parent copy, representation, and recipient.
- [ ] Registry includes classification, purpose, owner, tenant, retention, hold, and evidence ref.
- [ ] Shared multi-tenant copy mappings avoid global double-counting.
- [ ] Discovery spans DBs, cloud storage, snapshots, object versions, CI, Git, logs, Kafka, SaaS, and AI.
- [ ] Historical vendors/offboarded integrations are reviewed.
- [ ] Local dev copies are governed within authorized device scope.
- [ ] Masked/pseudonymized data are not automatically excluded from classification/risk reviews.

### 32.2. Measurement and quality

- [ ] Metrics use reconciled stock snapshots rather than summing events alone.
- [ ] Group/count queries use distinct copy identities.
- [ ] Copy creation/deletion lifecycle events exist with idempotent handling.
- [ ] Periodic reconciliation, pagination, and provider scan health exist.
- [ ] Missing provider scans never default to zero copies.
- [ ] `first_observed_at` is tracked separately from `created_at` when needed.
- [ ] Scan started/finished/observation timestamps and lags are recorded clearly.
- [ ] Measurement versions or historical restatements apply when contracts change.
- [ ] Known copy counts publish alongside coverage, unknown target groups, and freshness.
- [ ] External subprocessor scope is reported separately.
- [ ] Counters and gauges match semantics without mixing stocks and flows.
- [ ] No sensitive identifiers appear in metric labels.
- [ ] Evidence stores contain no raw PII, credentials, or signed URLs.
- [ ] Negative tests cover duplicate events, version drift, API outages, and missing pagination.

### 32.3. Retention and minimization

- [ ] Approved, unapproved, expired, orphan, held, and pending copies are separated.
- [ ] DR/legal hold copies are never deleted solely because counts rose.
- [ ] Policies cover purpose expiry, TTLs, owner reviews, and exceptions.
- [ ] Irreversible deletions require approvals/manifests.
- [ ] Pending deletions are not subtracted from retained metrics prematurely.
- [ ] Object versions, replicas, backups, and vendor copies are reconciled.
- [ ] Restores/replays enforce current deletion ledgers/ACLs before serving.
- [ ] Follow-up exists for third-party deletion confirmations.
- [ ] Source-side prevention eliminates unneeded exports/logs/AI/QA copies.
- [ ] Raw datasets are never downloaded for inventory metrics when metadata suffices.
- [ ] External recipients, copy access, and data-sharing policies are reviewed.
- [ ] Cost metrics are evaluated separately from logical copy counts.

### 32.4. Dashboards, alerting, and governance

- [ ] Dashboards show scope, owner, contract version, and last scan.
- [ ] Trends break down by classification, recipient, environment, and purpose.
- [ ] Newly created copies are separated from newly discovered old copies.
- [ ] Coverage denominators and stale/partial statuses are displayed.
- [ ] Alerts are risk-based, not solely `total copies > arbitrary N`.
- [ ] Alerts contain no raw file paths, secret URLs, or customer records.
- [ ] Owners/escalation exist for missing inventory or external copies.
- [ ] Rules monitor unexpected drops in DR backups.
- [ ] Dashboard/asset drill-down access is enforced by tenant and role.
- [ ] Response runbooks handle counts shifting due to sensor failures.
- [ ] Synthetic tests verify dedup, deletion states, shared tenants, and provider gaps.
- [ ] Evidence explains unverified states rather than making all-deleted claims.
- [ ] Data governance, privacy, security, platform, vendors, and DR share relevant ownership.
- [ ] Copy-reduction reporting ties to **retaining the right necessary copies** without recreating out-of-purpose data.

## 33. Summary: Data copy count is a defined measurement, not an absolute number

**Data copy count** helps organizations answer **how many data copies are known, where they live, why they exist, who can access them, when they expire, and which require action**. Yet counts carry meaning only with explicit **copy identities, measurement grain, data lineage, classification, inventory coverage, and verification states**.

~~~text
Source inventory + purpose + classification
  -> canonical copy entities and lineage graph
  -> creation/transfer/delete lifecycle events
  -> provider inventory and periodic reconciliation
  -> logical count + physical/version/subject views
  -> retention, risk, owner and recipient breakdown
  -> coverage/freshness/unknowns alongside metrics
  -> approved reduction and deletion workflows
  -> per-target verification and restore safeguards
  -> trustworthy dashboard, alerts and continuous improvement
~~~

**Key takeaway:** *A known copy does not represent every copy that may exist; a copy requested for deletion is not yet deleted; and fewer copies is not always lower risk.* Strong metric design **distinguishes stored copies from links and physical replicas, separates source/tenant memberships from unique entities, tracks hold/delete states, and discloses coverage and freshness**. The ultimate goal is not shrinking totals at any cost, but **eliminating unneeded copies, preserving necessary business/DR/record copies, and transparently governing every path data takes**.
