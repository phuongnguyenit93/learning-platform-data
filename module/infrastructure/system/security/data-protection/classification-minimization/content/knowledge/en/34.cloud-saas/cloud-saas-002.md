# Cloud label/tag: Labeling Cloud and SaaS Data and Resources for Scoped Policy Enforcement

**Cloud label/tag** is the practice of attaching **structured metadata** to cloud resources, datasets, records, files, workspaces, or SaaS objects to represent **sensitivity levels, processing purposes, owners, environments, tenants, retention policies, sharing states, and lifecycles**. Labels assist with searching, inventorying, reconciling, routing processing, and building authorization/minimization policies. However, **tags are not inherently security enforcement**: the mere presence of `classification=restricted` does not automatically encrypt data, block file downloads, or delete copies when a purpose ends.

This lesson belongs to the **Cloud and SaaS** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service. The module scope covers **designing classification and data minimization policies** from inventorying and sensitivity labeling to defining processing purposes and sharing boundaries; applying **masking, collection limits, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle**. Cloud labels/tags serve as the **metadata layer connecting governance decisions to real Policy Enforcement Points (PEPs)**, especially when data spans multiple cloud accounts, regions, SaaS workspaces, object buckets, databases, and backups.

> **Central principle:** Applying the right label is only the starting point; one must verify that **labels are trustworthy, scoped to the right object granularity, properly inherited/updated, and enforced by policy across every read–write–share–export–store–delete path**. Never use self-declared user labels to elevate privileges, and never place PII or secrets into tag values.

**After this lesson**, learners can design taxonomies/key-value schemas; distinguish resource tags, data classification labels, and policy bindings; build subject–resource–purpose–action matrices; decide required labels at bucket/object/file/record levels; govern provenance, confidence, inheritance, overrides, lifecycles, cross-account/region flows, and SaaS; apply policy-as-code/ABAC via real PEPs; handle missing tags, drift, retention, deletion, and backup/restore; and build audits, metrics, negative tests, and an architectural case study.

**Scope of examples:** The YAML, JSON, SQL, Java, diagrams, and service names are **illustrative designs**, not default valid configurations on AWS, Azure, Google Cloud, Kubernetes, or any SaaS. Tag support for search, IAM conditions, encryption, deletion, retention, propagation, and enforcement varies by resource type, product version, and configuration. When implementing, verify official documentation/APIs for the provider in use and applicable laws/contracts; never assume all regions, tenants, or data types may be processed identically.

## 1. Why are cloud labels/tags a component of data protection?

An e-commerce application may use a transactional database in cloud A, object storage for invoices, a SaaS helpdesk for tickets, a data warehouse for analytics, a SIEM for logs, and cross-region backups. If each system only uses free-form names like `prod-final` or `customer-files`, administrators struggle to answer:

- Which assets contain **PII, financial data, secrets, or public data**?
- Who is the **business owner/data steward**, and who approves purposes/recipients?
- Which datasets are restricted strictly to **fulfillment**, and prohibited from moving to analytics/test?
- Which replicas and exports require **access restrictions, masking, encryption, and retention**?
- Which buckets are approved for partner sharing? Which objects contain mixed sensitivity levels?
- Which assets are unlabeled, **mislabeled too low**, or have changed schemas without review?
- Do cross-region copy paths carry the required labels and policies?
- Which copies have exceeded their purpose yet remain because the owner changed teams?
- When a customer's contact is validly deleted, which labels help **route the workflow to the right copies**?

Cloud labels/tags establish a **common metadata vocabulary**, yet cannot replace **data inventory, content discovery, ownership, purpose registries, and enforcement**. A `Public` bucket can contain Restricted objects: looking solely at the bucket tag yields the wrong conclusion.

## 2. Terminology: label, tag, annotation, classification, and policy

| Term | What it represents | Example | Not guaranteed automatically |
| --- | --- | --- | --- |
| **Resource tag/label** | Cloud resource metadata. | `environment=production`, `owner=payments`. | Protection of individual record contents. |
| **Data classification label** | Sensitivity level of data/field/document. | `sensitivity=restricted`. | Provider enabled encryption or field masking. |
| **Purpose label** | Approved purpose for processing. | `purpose=order-fulfillment`. | That a given actor is currently permitted access. |
| **Data category** | Type of content to protect. | `category=personal-contact`. | That all fields in the dataset share the same category. |
| **Retention policy reference** | Link to retention/deletion decisions. | `retention_ref=shipping-contact-v3`. | That lifecycle rules ran or no legal hold exists. |
| **Ownership label** | Accountable team/person. | `data_owner_ref=commerce-ops`. | That the owner remains active and authorized. |
| **Security control label** | Indicates required controls. | `encryption_required=true`. | That encryption is actually active. |
| **Cloud-native label/tag** | Product-specific key/value or metadata. | VM/bucket tag, object metadata. | Uniform APIs across providers. |
| **Kubernetes label** | Metadata for selecting/grouping objects via selectors. | `app=checkout`. | Confidentiality or tenant isolation. |
| **Kubernetes annotation** | Richer non-selector metadata. | Policy ref or deployment checksum. | A safe place to store secrets/PII. |
| **SaaS classification tag** | Metadata on a file/ticket/workspace/case. | `document_label=confidential`. | Protection of all exports/syncs or partner permissions. |
| **Policy/guardrail** | Rule governing decisions/actions by context. | "Restricted cannot be public-shared." | Enforcement if a PEP is missing. |

**The word "tag" is often overloaded for both business annotations and IAM ABAC attributes.** Explicitly document **target object, trusted source, scope, enforcement point, and limitations**. Never treat a user-editable free-form metadata field as authoritative classification.

## 3. Tags are metadata, not the data itself or permissions

The protection stack should be viewed as a chain:

```mermaid
flowchart TD
    S["Source record / document / resource"] --> D["Discovery + classification"]
    D --> L["Trusted label decision + provenance"]
    L --> CAT[("Data catalog / asset inventory")]
    CAT --> POL["Policy / purpose / retention registry"]
    CTX["Verified actor + tenant + action + purpose"] --> DEC["PDP decision"]
    POL --> DEC
    DEC --> PEP["PEP: API, IAM, DLP, export gateway, lifecycle"]
    PEP --> RES["Actual read / write / share / copy / delete"]
    RES --> AUD[("Scoped audit + verification")]
    AUD --> RECON["Drift and stale-label reconciliation"]
    RECON --> CAT
```

- **Discovery** determines what data exists and how sensitive it may be.
- **Label decision** records the classification and **evidence source/version**.
- **Data catalog** links objects, tenants, owners, purposes, and data maps.
- **Policy Decision Point (PDP)** evaluates context and returns permit/deny/review plus obligations.
- **Policy Enforcement Point (PEP)** actually enforces/blocks at APIs, storage, queries, sharing, IAM, or deletion.
- **Audit/reconciliation** verifies actual state, because tags can be missing, modified, or drift.

**Important:** Merely creating the tag `encryption_required=true` does not encrypt storage with the mandatory key. One must inspect **effective encryption state, key grants, plaintext read paths, and restore paths**, not tags alone.

## 4. Choosing labeling granularity: organization, account, resource, object, record, or field?

| Level | When to use | Risk |
| --- | --- | --- |
| **Organization/account/project** | Default baselines, owner, environment, geography. | Does not accurately describe data inside individual objects/fields. |
| **Subscription/resource group/namespace** | Grouping resources with shared purpose/lifecycle. | Mixed workloads carrying different classifications. |
| **Bucket/database/index/dataset** | Controlling permissions, encryption, retention for a data group. | Bucket mixes Restricted and Public objects. |
| **Object/file/document** | PDF/CSV/Office exports, attachments, SaaS documents. | Object version or content changes while label stays stale. |
| **Table/partition/column** | Structured data, field-purpose/retention. | Table tag "Internal" masks Restricted phone/secret columns. |
| **Record** | Record-level access/retention/tenant scope. | High metadata volume, cost, consistency guarantees. |
| **Field** | Masking, field minimization, disclosure policies. | Cloud resource tags generally lack native field-level support. |
| **Derived output/backup copy** | Exports/warehouses/indexes/replicas/DR snapshots. | Source labels do not auto-propagate or versions diverge. |

### Rule for choosing granularity

Label at a **level fine enough for security actions to be genuinely accurate**, not merely the easiest level to apply. For an `orders` table containing `amount_minor`, `delivery_phone`, and `invoice_ref`, tagging only at the database level as `classification=internal` risks under-protecting phone numbers. One may need **column classification in the data catalog**, DTO/field projections, and segregated target storage.

Conversely, do not copy **real names, emails, or personal identifiers** into millions of resource tags to distinguish users: that creates data leakage and unnecessary cost. Use **opaque refs** with owner/tenant resolution inside an access-controlled system.

## 5. Designing taxonomy and sensitivity levels

An auditable taxonomy should have **finite values (controlled vocabulary)**, be version-managed, and avoid free-form spelling variations.

| Illustrative label | Purpose | Example |
| --- | --- | --- |
| `PUBLIC` | Data approved for broad publication. | Reviewed marketing materials. |
| `INTERNAL` | Internal use, containing no special sensitive content per review. | Deployment notes without secrets. |
| `CONFIDENTIAL` | Business or personally linkable data requiring access control. | Internal analytics with account refs. |
| `RESTRICTED` | Highly sensitive data or high impact if disclosed. | Raw contact exports, credential-related events. |

This is an **illustrative taxonomy**; enterprises may use different tiers and rules. `PUBLIC` is never the default label for resources lacking metadata. **Unknown/Unclassified is a state of insufficient evidence**, not the lowest tier.

### Orthogonal label dimensions

Do not cram all meaning into a single string like `restricted-prod-eu-finance-7y`. Separate:

- `sensitivity`: sensitivity level.
- `data_category`: data type.
- `purpose_ref`: approved purpose.
- `owner_ref`: business/data owner.
- `environment`: production/staging/dev.
- `tenant_scope_ref`: customer/tenant scope.
- `retention_policy_ref`: retention policy.
- `geo_policy_ref`: region/residency restrictions.
- `sharing_policy_ref`: external/internal allowlist.
- `schema_version`/`decision_ref`: provenance linkage.
- `review_state`: approved, pending, disputed, expired.
- `control_profile_ref`: set of IAM/masking/encryption/logging obligations.

**Separating labels allows an asset to be "Restricted, Purpose=Fulfillment, Region=A, Retention=X"**, rather than just "Restricted" with no indication of where it may still be used.

## 6. Naming conventions: avoiding unauditable labels and information leakage

Conventions should specify **key namespaces, allowed values, casing, version, length, required/optional status, authoritative source, and mutability**.

### Logical registry example

```yaml
label_schema:
  schema_id: governed_cloud_labels_v3
  default_for_missing_sensitivity: REVIEW_REQUIRED
  managed_namespace: governance.example
  required_keys:
    - governance.example/data-owner-ref
    - governance.example/sensitivity
    - governance.example/purpose-ref
    - governance.example/retention-ref
    - governance.example/environment
  enums:
    governance.example/sensitivity:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    governance.example/environment:
      - production
      - staging
      - development
  forbidden_in_values:
    - raw_personal_identifiers
    - credentials_or_api_tokens
    - free_text_customer_notes
  changes:
    classification_downgrade: REQUIRE_SEPARATE_APPROVAL
    purpose_change: REQUIRE_REVIEW_AND_RECLASSIFICATION
    controlled_by: trusted_governance_workflow
```

**This is a logical schema**, not valid literal tag syntax across every provider. Some platforms limit characters, key/value lengths, tag counts, namespaces, or support keys on one resource type but not another. Use dedicated adapters/mappings so validation errors never turn into silently skipped labels.

### Do not put PII in tag values

Avoid:

```text
owner=jane.doe@example.org
customer_email=customer@example.org
invoice_number=INV-REAL-2026-...
access_token=eyJ...
incident_notes=customer-...
```

Prefer:

```text
owner_ref=team-commerce-data
tenant_scope_ref=tenant-scope-opaque
purpose_ref=fulfillment-v2
classification_ref=restricted-v3
retention_ref=shipping-contact-schedule-v2
```

**Opaque refs can still link to individuals or business operations**, so metadata requires ACLs and retention. Do not use a plain hash of a phone number or email as an "anonymous tag" if the hash remains guessable or re-linkable.

## 7. Who is allowed to create, modify, and downgrade labels?

A secure design separates **automated discovery**, **label proposals**, **approvals**, and **enforcement**:

| Actor | Can do | Should not do by default |
| --- | --- | --- |
| Data owner/steward | Confirm category, purpose, retention, and classification within authority. | Bypass independent reviewer on critical sensitivity downgrades. |
| Discovery/scanner | Propose classification and evidence metadata. | Auto-downgrade production labels solely because a new scan found nothing. |
| Cloud provisioning pipeline | Attach mandatory resource tags from approved manifests. | Default to `PUBLIC` or drop keys on validation errors. |
| Resource owner | Update business metadata within approved scope. | Alter authoritative sensitivity/holds to self-open exports. |
| Security/governance reviewer | Review exceptions, downgrades, and drift. | Hold unlimited raw PII read access just to inspect labels. |
| SaaS user | Attach workflow business tags/ticket categories. | Delete retention restrictions or security classifications. |
| Platform admin | Operate infrastructure and repair metadata. | Alter classification and self-approve public sharing. |
| Policy engine | Read trusted labels, evaluate, and apply obligations. | Trust arbitrary user-supplied metadata or headers. |

### Asymmetric upgrade/downgrade paths

- **Raising sensitivity** upon reliable findings may require **urgent containment** prior to detailed review.
- **Lowering sensitivity** expands access and sharing potential, so it typically demands **content evidence, authorized approval, versioning, and post-check verification**.
- Both must account for **downstream copies**: downgrading a source does not automatically make all historical exports public; upgrading a label requires evaluating existing copies.
- When classification is disputed/unknown, choose the **review/restricted default** per policy rather than lowering to Public to keep a pipeline moving.

## 8. Provenance, confidence, and label integrity

An object may be tagged `sensitivity=restricted` by a scanner, a user, a manifest, or an ingestion service. Trust levels differ:

| Label source | Strengths | Limitations |
| --- | --- | --- |
| **Business owner approval** | Understands purpose and business data. | May miss hidden/newly added content. |
| **DLP/content scanning** | Broad pattern recognition across data. | False positives/negatives, encryption/OCR/unsupported files. |
| **Schema/data contract** | Clear field categories and producer intent. | Schema drift or uninspected raw nested/free text. |
| **Inherited label** | Protects derived copies per source. | May over/under-classify if outputs are transformed. |
| **Client-provided tag** | Convenient for UI grouping. | **Untrusted** for security decisions. |
| **Infrastructure provisioning** | Ensures new resources have owner/environment. | Does not prove actual content inside. |

### What metadata should a label decision carry?

```json
{
  "asset_ref": "cloud_object_demo_041",
  "asset_version_ref": "v7",
  "classification": "RESTRICTED",
  "data_categories": ["PERSONAL_CONTACT"],
  "purpose_ref": "ORDER_FULFILLMENT",
  "decision_ref": "classification_demo_112",
  "source": "DATA_OWNER_REVIEWED_SCANNER_EVIDENCE",
  "evidence_ref": "restricted_scan_report_demo_14",
  "schema_version": 3,
  "decision_time": "2026-11-30T10:15:00Z",
  "approval_state": "APPROVED",
  "raw_pii_in_label": false
}
```

**Do not treat a `confidence=0.97` score as absolute proof**; detector confidence needs calibration by data type. Small tags on objects often **lack space for full provenance**: place a short ref there and store decision evidence in a protected registry with its own audit and retention.

## 9. Tags and Attribute-Based Access Control (ABAC)

ABAC evaluates attributes across **subject + resource + action + environment/context**, using tags where supported by the provider. Example logic:

> A principal in Security with an approved incident assignment and purpose `SECURITY_INVESTIGATION` may view `CONFIDENTIAL` or `RESTRICTED` assets only through an approved review channel; they do not automatically gain `EXPORT_RAW`. Support personnel may view only projected contact hints for assigned tickets, and may not download the entire customer archive.

### Minimal decision matrix

| Action | Data | Conditions | Outcome |
| --- | --- | --- | --- |
| `LIST_METADATA` | Internal/Confidential | Team with duty, tenant-bound. | Permit with metadata projection. |
| `VIEW_MASKED` | Restricted contact | Assigned ticket, tenant/record match. | Permit with server-side masking. |
| `VIEW_RAW` | Restricted contact | Genuine purpose and JIT approval, narrow scope. | Exceptional workflow only. |
| `EXPORT_AGGREGATE` | Sales report | Small-group re-identification review, destination allowlist. | Permit with obligations. |
| `EXPORT_RAW` | Restricted records | No separate export grant/approval. | Deny. |
| `PUBLIC_SHARE` | Restricted | No approved downgrade/public release. | Deny. |
| `CHANGE_SECURITY_LABEL` | Authoritative label | Standard resource owner lacking governance role. | Deny. |
| `DELETE_BACKUP` | Retained/held recovery point | Recovery chain/hold unreviewed. | Deny/review. |

**A `classification=RESTRICTED` tag does not enforce ABAC by itself.** One must verify whether the IAM engine **supports the exact resource type + condition key + caller context**. If not, enforce via API gateways, storage policies, service-side authorization, separate indexes, data views, or sufficiently capable DLP/SaaS controls. Never assume attaching a tag blocks all read routes.

## 10. Tags should not be the sole source of authorization decisions

**Tag tampering** can occur: a caller permitted to edit a resource tag changes it from Restricted to Public and calls `public-share`. If the exact tag editable by the caller drives access decisions, the system degrades into **"self-authorization"**.

### Defense in depth

1. Authoritative classification resides in a **trusted registry or signed/versioned decision**.
2. Regular users may edit only authorized business tags; **security tag changes** pass through an approval workflow.
3. IAM/PEPs treat permission to alter tags and permission to execute actions as **two independent checks**.
4. Before export/share/restore, the PEP checks **current trusted classification**, never trusting HTTP headers or client-supplied tags.
5. Apply **deny-by-default** when labels are missing, stale, unowned, or cannot be bound to a resource/version.
6. Audit label changes, provenance, decisions, and downstream obligations.
7. Monitor for dangerous mutations: downgrades, removed tags, new public ACLs, wildcard roles, or region drift.
8. Inspect bypass paths: console, CLI, API, backup restore, service identities, third-party integrations.

**Deny-by-default does not mean auto-deleting or locking down all of production on metadata errors.** Design policies **by action and risk**: raw share/export can be blocked and a review queue opened, while essential operations proceed under approved degraded guards rather than defaulting to `ALLOW_ALL` when the registry is unreachable.

## 11. Tag inheritance and propagation: copies may not match sources

Some systems allow inheritance along a resource hierarchy, while others do not or fail to copy labels when data changes form.

| Transition | Question that must be answered |
| --- | --- |
| Project → bucket | Does the bucket inherit owner/environment/geo-policy, or only at provisioning? |
| Bucket → object | Do objects carry individual classifications, or does policy live only on the bucket? |
| DB table → CSV export | Is the file rescanned and tagged with field/category/purpose/recipient/version? |
| SaaS ticket → attachment | Does the attachment inherit the ticket label and actually receive DLP protection? |
| Cloud object A → B cross-region | Are tags, ACLs, retention, encryption, and resource identity fully transferred? |
| Primary DB → warehouse | Do schema tags/column sensitivities stay valid after ETL/joins? |
| Source doc → OCR/preview/vector | Do derived snippets/chunks require a classification at least equal to the source? |
| Data source → logs/trace | Does the producer accidentally write raw Restricted fields into telemetry? |
| Backup → restored instance | Are current access/retention/deletion states applied before serving? |

### Propagation principles

- When **copying raw content**, the destination must never auto-downgrade protection merely for being test/archive or switching providers.
- When **properly aggregating/redacting**, a different classification may be proposed, yet requires **re-identification risk assessment and approval**, never mechanical downgrading.
- For **mixed datasets**, container-level labels act only as a **protection floor**; fields/records need separate enforcement if lifecycles differ.
- Record **source refs, transform version, asset version, and classification evidence**.
- When a source label rises, run **impact analysis** on copies/exports/partitions; targets that do not auto-update need workflows.
- When a source label drops, check **retention/hold/legal obligations and copy-specific exceptions** before opening permissions at B.

**Do not assume copied tags hold the same semantics at the destination provider.** A key/value may be passive metadata in service A yet evaluated by IAM conditions in service B, or vice versa.

## 12. Cloud providers: features with identical names but different semantics

At a conceptual level:

| Ecosystem | Commonly encountered | Limitations to verify |
| --- | --- | --- |
| **AWS** | Resource tags, IAM ABAC conditions on supported services, object metadata/tags, backup tags. | Not all APIs/resource types support the same tag condition keys or copy/restore tag semantics. |
| **Microsoft Azure** | Resource tags for governance/cost, Azure Policy/RBAC/ABAC in supported cases; separate data classification solutions. | Azure resource tags do not automatically act as field-level sensitivity labels or storage data-plane permissions. |
| **Google Cloud** | Resource labels, resource-manager tags/policies, product-specific data catalog/classification capabilities. | Labels and organization tags are not identical; IAM Conditions do not natively understand all label/resource kinds. |
| **Kubernetes** | Labels/selectors, annotations, admission controllers, RBAC/network policy. | Labels do not automatically encrypt Secrets or restrict log/volume reads. |
| **SaaS collaboration/helpdesk/CRM** | Document labels, sensitivity categories, ticket tags, product-dependent DLP/retention workflows. | Custom business tags do not create tenant isolation, encryption, or block API exports. |

**Do not use syntax or permissions supported by one provider to claim another cloud behaves identically.** Build a capability matrix by **resource kind, read/write/share/export/delete, principal, tag mutability, audit, label propagation, and pricing/limits** before rollout.

## 13. Mapping from governance schema to provider tags

Many clouds enforce **limits on key names, tag counts, sizes, and formats**. Practical architectures therefore include:

1. **Authoritative catalog schema** storing full purpose, category, field/record-level data classification, decisions/provenance, holds, and data lineage.
2. **Provider-specific tag adapter** attaching a concise subset of meaningful tags to resources.
3. **Policy binding registry** defining which actions/PEPs actually consume each attribute.
4. **Inventory scanner** collecting live cloud state and detecting missing/invalid/extra tags.
5. **Reconciliation** spotting drift between the authoritative catalog and cloud metadata.
6. **Escalation workflow** when a provider lacks tag support, lacks tag slots, or a resource type fails to enforce policy as expected.

### Logical mapping example

```yaml
provider_tag_mapping:
  schema_version: 3
  authoritative_registry_ref: governed_data_catalog
  resource_kind: object_storage_bucket
  logical_to_provider:
    data_owner_ref: governance_owner
    environment: environment
    sensitivity: data_classification
    purpose_ref: purpose_policy
    retention_policy_ref: retention_policy
  unsupported_granularity:
    - record_field_classification
    - per_subject_deletion_state
  unsupported_handling:
    strategy: REFER_TO_CATALOG_AND_ENFORCE_AT_DATA_API
  validation:
    unknown_classification: RESTRICTED_REVIEW
    uncontrolled_mutation: REVERT_AND_ESCALATE
    tag_write_error: DO_NOT_SILENTLY_SKIP_SECURITY_CONTROLS
```

**This is not provider-specific IaC syntax.** A resource tagged `retention_policy=shipping-contact-v2` still requires lifecycle configuration, owner approval, exception/hold semantics, and actual verification; a bucket must never be deleted solely based on a tag.

## 14. Cloud/SaaS labeling workflow: from new resource to classification change

A resource or dataset should not be "born first and secured later" if it might receive Restricted data.

```mermaid
flowchart TD
    NEW["Create / import / transform asset"] --> IDENT["Verify asset identity, tenant, owner, purpose"]
    IDENT --> CLASS["Classify data/field or mark REVIEW_REQUIRED"]
    CLASS --> VERIFY{"Evidence sufficient?"}
    VERIFY -- "No" --> QUAR["Quarantine sensitive actions; review"]
    VERIFY -- "Yes" --> LABEL["Record versioned label decision"]
    LABEL --> MAP["Provider tag adapter + catalog binding"]
    MAP --> PEP["IAM / API / DLP / encryption / retention PEP"]
    PEP --> POST["Post-provision effective control verification"]
    POST --> DRIFT["Inventory scan + classification drift monitor"]
    DRIFT --> CHANGE{"Copy, export, schema or policy change?"}
    CHANGE -- "Yes" --> CLASS
    CHANGE -- "No" --> LIFE["Retention/hold/deletion monitoring"]
    QUAR --> CLASS
```

**Key point:** Do not wait for content scanning to finish before applying a default policy. New/unlabeled assets can be **created in an isolated zone with no public sharing, no raw export, and an accountable owner** while awaiting classification; necessary application operations must still follow an approved degraded policy.

### Illustrative asset states

| State | Meaning | Action |
| --- | --- | --- |
| `UNREGISTERED` | Resource not yet in catalog. | Inventory/onboard; do not treat as Public. |
| `CLASSIFICATION_PENDING` | Awaiting results/owner review. | Restrict high-risk sharing and exports. |
| `LABELED_PROVISIONAL` | Scanner proposed, not yet approved. | Restrict permissions; store evidence. |
| `APPROVED_VERSIONED` | Label approved by data owner/governance. | Bind policy and verify control state. |
| `DRIFT_DETECTED` | Provider tag differs from trusted registry. | Reconcile; check permissions/incidents. |
| `DOWNGRADE_PENDING` | Unapproved downgrade request exists. | Retain current protection. |
| `EXCEPTION_ACTIVE` | Deviation has clear decision, scope, and expiry. | Monitor and audit afterward. |
| `RETENTION_OR_HOLD_REVIEW` | Lifecycle change or active retention obligation. | Do not auto-delete on insufficient tag grounds. |
| `DECOMMISSIONED_VERIFIED` | Resource handled per disposition plan. | Record verification and still-valid historical copies. |

## 15. Infrastructure as Code: tag during provisioning, yet do not stop there

Infrastructure as Code (IaC) helps because **declarative sources are version-controlled and reviewed**; however, IaC cannot know whether data written to storage post-deployment contains PII or secrets.

### Structural Terraform example

```hcl
variable "approved_environment" {
  type = string
}

variable "approved_owner_ref" {
  type = string
}

variable "approved_sensitivity" {
  type = string
}

locals {
  governed_tags = {
    environment         = var.approved_environment
    data_owner_ref      = var.approved_owner_ref
    data_classification = var.approved_sensitivity
    purpose_policy      = "commerce-fulfillment-v2"
    retention_policy    = "records-governed-v3"
  }
}

# Pseudocode only: provider-specific resource attributes and tag
# support must be validated independently before use.
# resource "<provider>_<resource_type>" "example" {
#   tags = local.governed_tags
# }
```

Do not let arbitrary deployers pass free-form `var.approved_sensitivity` to decide classification. For production, pipelines should pull from an **approved manifest** or validate against the authoritative registry/approver, preserve provenance/signatures if needed, and block unauthorized downgrades.

### Where IaC is insufficient

- Resources created via console/CLI/API outside the pipeline.
- New datasets ingested into an existing bucket.
- Objects, document versions, or fields changing post-deployment.
- Copies/restores from other providers lacking proper tags.
- Users authorized to edit tags at runtime.
- SaaS platforms where tags attach to documents/tickets rather than infrastructure.
- Deletion/retention actions depending on records/fields/holds, not buckets alone.

**Solution:** IaC + admission/organization policies + inventory scans + content classification + data API PEPs + drift remediation, aligned with provider capabilities.

## 16. Admission guardrails and policy engines

Admission controls can reject **creating new resources** missing an owner, environment, classification ref, or allowed destination. Yet a "tag required" rule only checks metadata; **it does not prove the label matches content**.

### Policy logic example

```text
CREATE_DATA_RESOURCE(request):
    asset = verify_identity_and_resource_scope(request)
    metadata = trusted_manifest_for(asset)
    if metadata is absent:
        DENY_OR_QUARANTINE according to approved action policy
    if classification not in APPROVED_ENUM:
        DENY
    if destination not permitted by geo_policy(metadata, tenant, purpose):
        DENY
    if caller can change authoritative security tags without approval:
        DENY
    PROVISION_PRIVATE_DEFAULTS
    APPLY_ENCRYPTION_AND_RETENTION_CONTROLS
    VERIFY_POST_CREATE_EFFECTIVE_STATE
    REGISTER_ASSET_AND_OWNER
```

### What to do when tags are missing?

| Action | Recommended handling |
| --- | --- |
| Creating a new bucket that might receive PII. | Block or create under restricted policy with an owner, runbook, and verifiable controls. |
| Public-sharing an unclassified object. | Deny and require review. |
| Writing minimal operational logs to a protected service. | Follow approved degraded policy; prohibit raw PII. |
| Executing an approved retention deletion. | Do not skip deletion merely because a resource tag is missing; rely on the authoritative ledger and approval. |
| DR recovery when the catalog is down. | Run bounded break-glass/degraded recovery with pre-designed restore gates, never `ALLOW_ALL`. |
| User uploading a file to SaaS. | Quarantine/share-restrict until labels and content are appropriately verified. |

**Fail-secure differs from halting the entire production system.** Policies must match actions, risk, and business continuity needs; raw exports/public shares can be blocked while minimal essential operations proceed under pre-approved safeguards.

## 17. Kubernetes labels: selectors are not security boundaries

Kubernetes labels are typically used for selection, rollouts, grouping, routing, and automation. Example metadata:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-safe-config-demo
  namespace: commerce-prod
  labels:
    app.kubernetes.io/name: checkout
    governance.example/environment: production
    governance.example/data-classification: confidential
    governance.example/owner-ref: team-commerce
data:
  sample_non_secret_setting: enabled
```

**This is merely a secret-free example manifest.** Labels do not replace resource RBAC, namespace isolation, NetworkPolicy, Secret encryption, admission controls, or container/volume permissions. An actor able to edit labels could manipulate selectors/routing or label-based policies, so **label mutation rights** must be reviewed alongside **secret reads, exec/logs, and service accounts**.

### Scenarios to check

- **NetworkPolicy/Pod selectors:** if a policy selects `role=trusted`, a workload able to alter its own labels could join a group with improper network access.
- **Admission policy:** validate labels against namespace/deployer; never trust self-declared labels.
- **ConfigMap/Secret:** governance labels do not encrypt data values or hide them from users with read access.
- **Logs:** a Pod labeled `data-classification=restricted` does not prevent `stdout` from leaking PII or restrict `kubectl logs`.
- **Backup/restore:** copied manifests may retain old labels while the target environment has different namespaces/RBAC/service accounts.
- **Deployment templates:** pod tags should match the workload, yet object storage/DBs used by the service require independent policies.

**Never treat a Kubernetes label as "proof" that data inside the container is properly classified.** Most are deployment metadata and must connect to the data catalog to protect the data plane.

## 18. SaaS labels and document sharing behavior

In SaaS collaboration, CRM, helpdesk, or document management, **custom tags**, **sensitivity labels**, **retention labels**, and **sharing permissions** may be provided by separate features.

A ticket tagged `sensitive_customer` does not necessarily ensure:

- PDF attachments are blocked from download.
- API-authorized users are blocked from exporting data.
- Offline synced copies on devices are deleted.
- Existing guest or public share links are revoked.
- Files copied to another workspace retain the same classification.
- Email notifications omit raw customer notes.
- Retention/holds apply accurately to attachments, revisions, and audits.
- DLP scanners detect hidden worksheets or OCR text.

### SaaS access paths to review

| Path | What to verify |
| --- | --- |
| Web UI | Does the label block view/share/download for the right roles and external recipients? |
| Public/guest share | Do effective links/ACLs respect sensitivity and expiry? |
| API/export | Does data-plane enforcement match the UI, and what are token scopes? |
| Mobile/offline sync | To what extent are downloads and revoke/delete states supported? |
| Notifications/webhooks | Does the tag prevent full payloads from going to email, chat, or out-of-scope automation? |
| Version/history/backup | Do old revisions and retention labels still hold old data? |
| Search/eDiscovery | Are indexes/extracted text and DLP hits protected according to classification? |
| Third-party integrations | Do connectors preserve tags or strip/downgrade labels when copying? |

**Custom business tags and governed sensitivity labels are not synonymous.** Test actual product/tier/configuration behavior; never assume an employee-entered tag performs the work of IAM or provider DLP.

## 19. Labeling copies, exports, and data contracts

A CSV export is a **new asset**. When creating a copy, assess:

- Which **source categories/fields** enter the output?
- Is the transformation projection, masked hints, pseudonymization, aggregation, join, or raw clone?
- Does the output contain hidden sheets, PDF embedded text, metadata, filenames, or sensitive comments?
- Are the destination's **purpose/recipient/region/environment** approved?
- Are **source and output versions** bound to the approval?
- Does the output label come from source inheritance, a scanner, transformation proof, or owner review?
- Does it have a dedicated **access grant, artifact TTL, and deletion workflow**?
- If the source changes classification or is deleted/restricted, must the export be reviewed, revoked, or expired?

### Data contract for exports

```yaml
export_contract:
  contract_ref: daily_sales_partner_v3
  source_domain: commerce_orders
  approved_purpose: SALES_RECONCILIATION
  recipient_policy_ref: authorized_partner_group_v2
  data_fields_allowlist:
    - settlement_period
    - order_count
    - total_amount_minor
    - currency
  prohibited_fields:
    - delivery_phone
    - delivery_address
    - support_free_text
  output_classification: CONFIDENTIAL
  source_version_binding: REQUIRED
  final_artifact_scan: REQUIRED
  output_labels:
    data_owner_ref: commerce_finance
    purpose_ref: sales_reconciliation_v3
    retention_policy_ref: approved_export_ttl_v2
  distribution:
    authenticated_download_only: true
    separate_export_grant_required: true
```

**Do not treat `output_classification=CONFIDENTIAL` as absolute truth** if the actual output contains a Restricted field due to schema drift. Scanners/validators and owner reviews must be able to **upgrade labels/block exports**, never skipping checks because a pre-set tag exists.

## 20. Label-based masking and field minimization

An API can use classification/field labels to determine projections by purpose:

| Field | Label/category | Assigned support ticket | Finance reconciler | Shipping workload |
| --- | --- | --- | --- | --- |
| `order_ref` | Confidential business reference. | Scoped view. | Scoped view. | Scoped view. |
| `delivery_phone` | Restricted personal contact. | Masked hint when justified. | Omit. | Raw only with valid fulfillment purpose and assignment. |
| `delivery_address` | Restricted personal contact. | Omit or masked per ticket. | Omit. | Raw when needed for delivery. |
| `payment_reference` | Confidential/Restricted per actual policy. | Omit. | Token/reference needed for reconciliation. | Omit. |
| `amount_minor` | Financial operational. | Scoped summary. | Permitted per period. | Omit if unneeded. |
| `support_note` | Unstructured, may hold PII. | JIT per ticket if approved. | Omit. | Omit. |

### Proper priority order

1. **Do not fetch the field from the DB** if it does not serve the purpose.
2. If existence/hints are needed, return a **server-generated masked projection**, never sending raw data to the browser to hide in UI.
3. If raw access is required in an exception, use **field/action/record authorization**, JIT, and audit.
4. Querying/filtering/sorting/counting on hidden fields can create **inference leaks** and must be reviewed.
5. Copies generated via APIs, events, caches, search, logs, and reports must carry data contracts/projections.
6. **Do not write masked hints back** to the source as real values during updates.

**Resource-level bucket tags are insufficient to govern masking of `delivery_phone`.** Field classification in the catalog/schema and enforcement at the API/query PEP are required.

## 21. Labels and data retention: indicating policy, not running deletion directly

A tag like `retention_policy_ref=delivery-contact-v2` can point to retention/deletion decisions yet **does not automatically execute proper deletion**. Retention depends on:

- Record/field type and active purpose.
- Retention start trigger: completed shipment, closed ticket, finalized invoice, end of account, etc.
- Contractual/regulatory obligations and legal/dispute holds.
- Required copies: DB replicas, snapshots, exports, warehouses, caches, logs.
- Provider-specific lifecycle limitations, object versioning, immutable locks.
- Authority/approvals and valid timing for disposition.
- Verification at the source and derived copies, plus restore reconciliation.
- External/recipient-held copies that cannot be deleted directly.

### Distinguishing record types

| Data type | Policy to examine | What to avoid |
| --- | --- | --- |
| Shipping contact | Fulfillment completion + retention/hold review. | Retaining as long as the invoice merely because they share a row. |
| Invoice | Voucher obligations and corresponding purpose. | Deleting the entire invoice because phone purpose ended. |
| Support ticket | Note/attachment and ticket lifecycle. | Keeping free text indefinitely due to a "support" tag. |
| Log/trace | Logging/forensic purpose with separate TTL. | Copying raw customer entities into logs for debugging convenience. |
| Export artifact | Recipient/purpose/expiry, source lineage. | Treating link expiration as file deletion. |
| DR snapshot | Recovery retention/hold + restore gate. | Arbitrarily deleting snapshot chains when one record needs deletion. |

**Tags help locate the right policy**, while the disposition engine needs **decision version, record scope, owner, and execution state**. If a tag is missing or stale, do not auto-destroy backups that may hold valid vouchers.

## 22. Labels and backup/restore, cross-region, and copy lifecycle

A copy may preserve **resource tags** while **failing to preserve permissions, encryption keys, field-level classification, or retention semantics**. Design steps:

1. Build a manifest of source/version, content category, purpose, destination/region/account, and owner.
2. Define **source and target encryption/KMS/key grants** per provider mechanisms.
3. Copy/derive labels at the right granularity, while **never downgrading Restricted labels on copy** without evidence.
4. Check **effective IAM/public sharing, retention/holds, object versions, and logs/telemetry** at the destination.
5. For active replicas, propagate **deletion/restriction decisions** and prevent stale reads during lag.
6. For historical DR snapshots, retain per policy yet **isolate restores** and apply post-snapshot deletion/permission decisions before serving.
7. Verify users/tenants/recipients at the destination; do not assume account B is as trusted as account A.
8. When a copy's purpose ends, check children/DR dependencies before deletion; record residual snapshots/exports.

### Propagation diagram

```mermaid
sequenceDiagram
    participant C as Data catalog
    participant A as Source asset A
    participant X as Copy/ETL worker
    participant B as Target asset B
    participant P as Target PEP
    participant R as Reconciliation

    C->>A: Approved classification/purpose binding
    A->>X: Versioned source data and metadata
    X->>C: Resolve allowed fields/destination
    X->>B: Create target with safe access defaults
    X->>B: Bind derived label/version and retention
    B->>P: Enforce IAM/masking/sharing/geo-policy
    P->>R: Report actual policy state
    R->>C: Verify or flag missing tags/coverage
    C->>R: Later label/deletion/policy changes
    R->>B: Reconcile derived copy/permissions
```

**Do not treat restoring an old backup as "properly labeled"** when it reintroduces outdated labels/ACLs. Restore pipelines must verify **current authoritative labels, current permissions, and the deletion/restriction ledger**, in addition to integrity/recovery consistency.

## 23. Asset versioning and schema drift

A label assigned to object version v3 may become invalid when the same key is overwritten as v4. A table classified last week may gain a `customer_note` column today. Events requiring reclassification:

- New columns, changed data types, altered enums.
- Adding files/objects to a folder/bucket previously holding only Public content.
- New SaaS attachment in a Confidential ticket containing a Restricted ID.
- ETL joins adding quasi-identifier fields causing re-identification risk.
- Updated OCR parsers uncovering previously missed hidden PII.
- Backups restored from older snapshots with old tag/ACL versions.
- DLP engine/policy changes altering classification outcomes.
- Resources changing owner, purpose, or recipient after project completion.
- Multi-region copies creating targets with differing default lifecycles/permissions.

### Version-bound rule

**An approval must bind to its corresponding data/schema/artifact version.** If approved export v3 contained only aggregates, do not reuse that approval to export v4 containing raw emails. When data changes, review content diffs and policies; never just carry over `approved=true` from an old version.

## 24. Metadata visibility: tags can also be collected and leaked

Cloud resource tags can surface in:

- Console UI, CLI/API listings, and billing/cost reports.
- Inventory exports, asset searches, and infrastructure state files.
- IAM audit logs and CloudTrail/Activity Logs or equivalents.
- Terraform plan/state, CI logs, IaC repositories.
- Monitoring dashboards and ticketing integrations.
- Third-party SaaS connectors, CSPM/CMDB.
- Support diagnostic bundles and provider support tools.

A tag containing `customer_email` or `case_notes` can be **replicated across numerous management systems**, undermining data minimization even if the primary DB has strict RBAC.

### Identity and inference risks

- `owner=employee-email` can constitute HR personal data.
- `project=acquisition-customer-X` leaks unannounced deals.
- `tenant_id` combined with assets and timestamps can allow activity inference.
- `risk=fraud-investigation` discloses investigations.
- `data_subject_request=...` reveals sensitive privacy request details.
- `token=...` or a signed URL in a tag is a secret exposure.

**The tag registry itself requires data classification, ACLs, retention, and audit.** Place minimal necessary metadata at the provider, referencing detailed context inside a protected catalog.

## 25. SaaS automation and DLP: labels must pair with guardrails

A typical SaaS workflow:

- User uploads a document or creates a ticket.
- Scanner detects categories; system proposes a label.
- Owner/automated rule verifies or quarantines under uncertainty.
- DLP/share guardrails block inappropriate external recipients.
- Downloads/exports require separate permissions and TTLs.
- SaaS connectors forward **only approved fields** to destination apps.
- Document/ticket versions and attachments are inventoried.
- When labels rise or purposes end, permissions/copies/retention are reconciled.

### Do not assume SaaS has sufficient built-in controls

If an application only provides custom business tags that do not enforce access, there are three options:

1. **Use native sensitivity/DLP/retention features** if available and supported under the license/configuration.
2. **Place an API gateway/secure integration** along the export path, routing data through a trusted classifier and field projection.
3. **Do not put raw Restricted data into that SaaS**, or segregate datasets/tenants and use a more controlled environment.

Do not record "DLP protected" merely because a custom field `sensitive=true` exists. **Test downloads via UI, API, guest links, sync, scheduled reports, and integrations**.

## 26. Label drift and reconciliation

Drift is any discrepancy between **live labels/states in cloud/SaaS** and **trusted decisions in the catalog**:

| Drift | Cause | Response |
| --- | --- | --- |
| Missing sensitivity/owner | Provisioning error or manual creation. | Restricted default/review; assign owner and inspect data. |
| Unapproved downgrade | User edited tag or faulty automation. | Restore trusted label; assess exposure and audit. |
| Extra fields in export | Schema drift, `SELECT *`. | Block export, fix data contract, scan output. |
| Cross-region target missing label | Copy failed to map tags/metadata. | Reclassify target and check effective permissions. |
| Tag correct yet IAM still public | Guardrail/PEP not applied. | Contain sharing; fix policy binding. |
| Old object versions still hold PII | Versioning/retention differs from source. | Disposition per version/hold; do not auto-delete whole chain. |
| SaaS ticket labeled, attachment unlabeled | Inheritance failed or unsupported. | Label target; control attachments separately. |
| Catalog missing target asset | Discovery gap or external copy. | Inventory/copy lineage, owner, and review. |
| Owner departed | Ownership drift. | Successor workflow; never leave orphaned assets. |
| Classification scanner unreadable | Encrypted/unsupported format. | Mark UNOBSERVABLE, never "clean scan." |

### Reconciliation workflow

1. Fetch inventory from providers using a **scoped read-only identity**.
2. Fetch authoritative labels/provenance/versions from the catalog.
3. Compare **resource identity + source/target versions + semantics**, not just key names.
4. Assess impact if a label was lowered, publicly shared, or granted broad export capability.
5. Apply approved **action/resource-specific** remediation; high-impact changes require separate approval.
6. Verify effective IAM/DLP/encryption/retention at the PEP.
7. Record status `FIXED`, `PARTIAL`, `UNOBSERVABLE`, or `EXCEPTION_WITH_EXPIRY`.
8. Rescan after backfills/copies/restores/schema changes; trace recurring root causes at producers.

**Tag drift does not always mean a security breach caused leakage**, yet it is a signal requiring evaluation; conversely, **zero drift does not prove data classification is accurate** if both catalog and scanner missed content.

## 27. Handling unverifiable labels, conflicts, and false positives

Distinguish clearly:

| Situation | Interpretation | Decision |
| --- | --- | --- |
| `UNCLASSIFIED` | Unlabeled or unprocessed. | Review; not Public by default. |
| `PROVISIONAL_RESTRICTED` | Scanner flagged PII, awaiting reviewer confirmation. | Restrict high-risk actions; triage. |
| `CONFLICTING_SOURCES` | Owner says Internal, scanner sees Restricted. | Evaluate evidence and data scope; never pick the lower tier automatically. |
| `LOW_CONFIDENCE_FINDING` | DLP pattern prone to false positives. | Keep commensurate protection; review synthetic samples/authorized source. |
| `UNSCANNABLE_ENCRYPTED` | Lacks keys or unsupported format. | Unknown/coverage gap; do not conclude clean. |
| `STALE_LABEL` | Classification lags behind new version/fields. | Reclassify or temporarily close high-risk paths. |
| `SOURCE_DELETED_TARGET_RETAINED` | Copy has retention/hold or deletion lag. | Classify copy class, reconcile; do not infer deleted everywhere. |
| `DOWNGRADE_APPROVED` | Downgrade reviewed on exact scope. | Verify copies, policy, and access; do not make unconditionally public. |

### Do not turn scanner outputs into absolute law

A random digit sequence can resemble an account number; conversely, PII inside images or compressed archives can evade scanning. **Classification decisions** must combine content scanning, schema, purpose, provenance, and owner review. Specifically, **failing to find PII** in a sample is insufficient to declare a dataset free of sensitive data.

## 28. Policy-as-code: turning labels into authorized actions

A policy design can combine **trusted classification, purpose, destination, action, owner, version, and obligations**. It never uses tags as self-declared flags to toggle security on or off.

```yaml
cloud_label_governance_policy:
  id: governed_cloud_saas_labels_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  sources_of_truth:
    asset_registry: governed_asset_catalog
    classification_registry: approved_label_decisions
    purpose_registry: approved_processing_purposes
    retention_registry: current_retention_and_holds
    actor_registry: trusted_iam_and_assignments
  required_dimensions:
    - sensitivity
    - data_categories
    - data_owner_ref
    - purpose_ref
    - retention_ref
    - environment
    - geo_policy_ref
  label_integrity:
    resource_tag_is_authority: false
    version_bound_approval: true
    downgrade_requires_separate_review: true
    missing_classification: REVIEW_REQUIRED
    stale_version: REVALIDATE
    caller_supplied_label: UNTRUSTED
    forbid_raw_pii_in_tag_values: true
  controls:
    PUBLIC_SHARE:
      default: DENY
      require:
        - approved_public_release_decision
        - exact_asset_version_match
        - recipient_and_scope_review
      verify:
        - effective_public_access
        - classification_of_final_artifact
    EXPORT_RAW:
      default: DENY
      require:
        - separate_export_grant
        - approved_purpose
        - exact_field_and_record_scope
        - approved_destination_and_recipient
      obligations:
        - private_artifact
        - retention_and_cleanup
        - audit_export_metadata
    CREATE_COPY:
      default: REVIEW
      require:
        - approved_lineage
        - approved_region_account
        - target_classification_binding
        - destination_access_and_key_policy
      obligations:
        - reconcile_target_retention
        - verify_target_iam_and_metadata
    REMOVE_RESOURCE:
      default: REVIEW
      require:
        - owner_and_retention_decision
        - legal_hold_and_recovery_dependency_review
        - exact_resource_version
      obligations:
        - verify_provider_disposition
        - account_for_derived_and_backup_copies
  errors:
    policy_unavailable: USE_PREAPPROVED_ACTION_SPECIFIC_DEGRADED_MODE
    unknown_data_category: RESTRICT_SENSITIVE_ACTIONS_AND_REVIEW
    cannot_apply_mandatory_pep: DENY_THAT_ACTION
    provider_tag_limit_exceeded: REGISTRY_REFERENCE_AND_REVIEW
    target_version_changed: RETRY_AFTER_REVALIDATION
  evidence:
    raw_data_in_label_audit: false
    log_decision_refs_only: true
    record_coverage_gaps: true
    review_and_audit_retention_ref: governed_metadata_schedule
```

**This is an illustrative policy, not directly executable syntax.** Rules must be mapped to IAM/resource policies/API gateways/export workflows/admission controllers/lifecycle engines per product, backed by a capability matrix, tests, and monitoring. If a provider lacks conditions such as row/field-level scope on buckets, enforcement must move to the API/data layer or block unsafe paths.

### Policy precedence

- Explicit denies, holds/restrictions, and missing mandatory approvals **cannot be overridden by an `allow=true` tag**.
- An owner-approved exception **does not alter classification**; it permits only the action within the approved scope/time.
- Caller-supplied `environment=development` **does not prove** an asset lacks production data.
- A container with mixed records must hold protection fitting the highest sensitivity, while field-level rules remain granular.
- Policy outages must not open public sharing or raw exports; degraded modes must be pre-approved by action.

## 29. PostgreSQL: registry storing versioned labels and reconciliation results

The registry should store **metadata needed for classification and auditing**, without copying raw PII to "serve as labels."

```sql
-- PostgreSQL demonstration: not production-ready.
CREATE TABLE governed_assets (
    asset_ref UUID PRIMARY KEY,
    tenant_scope_ref TEXT NOT NULL,
    asset_kind TEXT NOT NULL,
    provider_ref TEXT NOT NULL,
    provider_resource_ref TEXT NOT NULL,
    provider_account_ref TEXT NOT NULL,
    provider_region_ref TEXT,
    owner_ref TEXT NOT NULL,
    current_content_version_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE data_label_decisions (
    decision_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES governed_assets(asset_ref),
    content_version_ref TEXT NOT NULL,
    schema_version BIGINT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL',
                        'CONFIDENTIAL','RESTRICTED')
    ),
    purpose_ref TEXT NOT NULL,
    retention_ref TEXT NOT NULL,
    geo_policy_ref TEXT NOT NULL,
    decision_source_ref TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('PENDING','PROVISIONAL',
                           'APPROVED','SUPERSEDED','REJECTED')
    ),
    approver_ref TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE provider_tag_reconciliations (
    reconciliation_ref UUID PRIMARY KEY,
    decision_ref UUID NOT NULL
        REFERENCES data_label_decisions(decision_ref),
    provider_resource_version_ref TEXT NOT NULL,
    expected_tag_digest_ref TEXT,
    observed_tag_digest_ref TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('PENDING','MATCHED','DRIFT',
                   'UNOBSERVABLE','PARTIAL','REMEDIATED')
    ),
    control_state_ref TEXT,
    evidence_ref TEXT,
    verified_at TIMESTAMPTZ
);

CREATE INDEX governed_assets_by_owner
    ON governed_assets (owner_ref, provider_account_ref, asset_kind);

CREATE INDEX label_decisions_by_asset
    ON data_label_decisions (asset_ref, content_version_ref, decided_at);
```

### Limitations and required extensions

1. Lacks tenant RLS/ACLs, reviewer authorization, version compare-and-swap, audit integrity, field-level labels, and multi-category relations.
2. Assets have multiple content versions/decisions; define the **effective approved decision** by version and approval ordering rather than merely picking the latest row.
3. `evidence_ref` points to a restricted store; never embed raw documents in the table.
4. Provider refs/paths can disclose customers/projects; use opaque refs and access reviews.
5. Copies across other providers/SaaS have separate identities and source lineage; production schemas require relations.
6. `MATCHED` indicates matching tag state; **it does not prove IAM/DLP/encryption are active**.
7. Retention and holds require a trusted registry, not an easily altered tag.
8. Production needs outbox/transactions, idempotency, integrity, state transitions, and SoD.

### Query to find assets lacking approved classification on the current version

```sql
SELECT
    a.asset_ref,
    a.asset_kind,
    a.provider_ref,
    a.owner_ref,
    a.current_content_version_ref
FROM governed_assets AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM data_label_decisions AS d
    WHERE d.asset_ref = a.asset_ref
      AND d.content_version_ref = a.current_content_version_ref
      AND d.approval_state = 'APPROVED'
);
```

**A registry query does not prove the catalog covers all cloud/SaaS resources**; reconcile against provider inventories, accounts/regions, and untracked exports.

## 30. Java/Spring Boot pseudocode: authorization using trusted labels

This example illustrates **evaluating actor, purpose, tenant, asset, content version, and field projection before querying**. It is architectural, not a compile-ready Spring component.

```java
ScopedDocumentResult viewDocument(
        AuthenticatedActor actor, DocumentViewRequest request) {

    // Client-supplied tags are never trusted policy inputs.
    TrustedAsset asset = catalog.resolveExact(
        actor.organizationRef(), request.opaqueAssetRef()
    );
    if (asset == null || !tenantAuthorization.canAccess(
            actor.verifiedTenantRef(), asset.tenantScopeRef())) {
        throw new AccessDeniedException("Document unavailable");
    }

    TrustedLabelDecision label = classificationRegistry.getApprovedFor(
        asset.reference(), asset.contentVersionRef()
    );
    if (label == null || !label.isCurrentFor(asset)) {
        audit.recordMetadataOnly(
            actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
            "DENY_MISSING_OR_STALE_CLASSIFICATION"
        );
        throw new AccessDeniedException("Classification review required");
    }

    // Purpose must come from a trusted assignment, not request JSON.
    TrustedPurposeContext purpose = purposeRegistry.fromAssignment(
        actor.subjectRef(), actor.currentAssignmentRef(),
        asset.reference()
    );
    if (purpose == null || !purpose.isApproved()) {
        throw new AccessDeniedException("No approved purpose");
    }

    AccessDecision decision = policyDecisionPoint.evaluate(
        actor.verifiedIdentity(), asset.reference(),
        label.reference(), purpose.reference(),
        "VIEW_DOCUMENT", request.requestedFields()
    );
    if (decision == null || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()) {
        audit.recordMetadataOnly(
            actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
            "DENY_POLICY_OR_UNENFORCEABLE_OBLIGATIONS"
        );
        throw new AccessDeniedException("Access denied");
    }

    // Apply tenant, record and field restrictions at the backend boundary.
    ScopedDocumentResult result = documentGateway.readProjection(
        asset.backendRef(), asset.contentVersionRef(),
        actor.verifiedTenantRef(),
        decision.approvedRecordScope(),
        decision.approvedFieldProjection()
    );

    audit.recordMetadataOnly(
        actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
        "PERMIT_SCOPED"
    );
    return result;
}
```

### Implementation checks

- Catalog and decision lookups must validate asset/version/tenant identity without leaking cross-tenant metadata via errors.
- `request.requestedFields()` is a request, never passed straight into SQL; projections belong to the PEP/decision allowlist.
- Raw operations need **version/revocation guards at the resource boundary** to prevent TOCTOU if labels change between check and read.
- Resource tags do not replace field-level permissions, assigned record ownership, or purpose checks.
- If the backend cannot enforce masking, **deny or use an approved alternate route**, never returning raw values to the UI.
- Audits must not store raw bodies/documents, active tokens, or unnecessary usernames.
- `EXPORT_RAW`, `PUBLIC_SHARE`, `DECRYPT`, and `DELETE_BACKUP` use different grants/flows than VIEW.
- Upon copy/restore or owner/region change, revalidate labels, policies, and lineage.

## 31. Label changes: approvals, version guards, and race conditions

Changing labels can alter many access paths. Never allow callers to invoke arbitrary `PATCH /tags` to "self-confirm data is Public."

### Illustrative request contract

```http
POST /v1/assets/opaque-demo-17/label-change-requests
Authorization: Bearer <scoped-token>
Content-Type: application/json

{
  "requested_sensitivity": "CONFIDENTIAL",
  "reason_ref": "classification_review_demo_14",
  "expected_content_version_ref": "v7",
  "expected_label_decision_ref": "decision_demo_100"
}
```

The server must:

1. Verify the caller is an authorized steward/reviewer for that exact asset/tenant.
2. Check expected content/version and decision ref (optimistic concurrency/ETag where supported).
3. Reject callers passing self-declared `approved=true` or fake evidence to grant permissions.
4. For downgrades, require content evidence, independent approval, and checks on recipients/copies.
5. Persist decision provenance/actor/version and audit metadata without storing raw PII.
6. Publish trusted events to cloud/SaaS tag adapters and DLP/export/retention consumers.
7. Use idempotency + ordered versions; consumer failures must mark `PARTIAL` with an owner.
8. Mark effective state verified only after IAM/DLP/sharing states are checked.
9. Distinguish tag updates from actual provider-side policy state and old exported copies.

**Race example:** At T0 file v7 is classified Confidential; at T1 a user replaces it with v8 containing Restricted PII; at T2 a reviewer on a stale UI approves downgrading v7; at T3 the adapter applies that approval to v8. Without a version guard, v8 becomes wrongly exposed. **The correct behavior is rejecting/re-reviewing stale approvals and retaining current protection.**

## 32. Event-driven propagation: idempotency, ordering, and downtime

A label change triggers multiple tasks across cloud tags, SaaS labels, DLP, catalogs, and data copies. It is a **distributed workflow**.

```json
{
  "event_ref": "label-change-demo-182",
  "event_kind": "CLASSIFICATION_APPROVED",
  "asset_ref": "asset-demo-48",
  "asset_content_version": "v8",
  "label_decision_version": 14,
  "classification": "RESTRICTED",
  "purpose_ref": "FULFILLMENT",
  "owner_ref": "team-commerce",
  "source": "APPROVED_GOVERNANCE_REGISTRY",
  "emitted_at": "2026-11-30T11:30:00Z",
  "raw_business_payload_embedded": false
}
```

- Events carry source auth, schema, tenant/copy scope, content version, and label decision version.
- Event v14 arriving after v15 **must not overwrite**; duplicate events must be idempotent.
- Tag adapters must not auto-enable public sharing merely because classification is Public; a separate public-release decision is required.
- Consumers emit `ACK_APPLIED` for the tag; independent **effective control verification** must verify IAM/DLP/retention.
- Offline consumers or those past the replay horizon must fetch current state from the authoritative registry.
- Metadata changes do not automatically revoke downloaded files; copy/partner workflows handle those separately.
- Never embed raw PII, emails, full object paths, tokens, or secrets into events.
- Maintain high-watermarks per asset, content version, and label decision version; never rely solely on client wall-clock timestamps for ordering.

## 33. Auditing tag changes and permission impact

Audits must record **who requested/approved**, **which asset/version/tenant**, **source of decision**, **old/new classification codes**, **purpose/retention refs**, **tag adapter actions**, **PEP verification outcomes**, **exceptions/expiry**, and **coverage gaps**. Avoid attaching raw documents or bearer-token URLs to tickets.

### Tags containing secrets are also an incident source

If a resource tag holds an `api_key` or `customer_email`, an audit pipeline recording **full old/new tag values** propagates secrets/PII into logs, tickets, dashboards, and backups. When detected:

- Stop/reduce disclosure paths; restrict viewers of resource tags and provider exports.
- Log only **key name/opaque reference/redacted value**; store sensitive evidence in a controlled vault.
- If an active credential was exposed, escalate to the credential owner/security for revocation/rotation per runbook.
- Fix the producer/tag validation to prevent recurrence.
- Reconcile copies pushed to billing, CI, IaC state, SIEM, and vendor inventories per retention/holds.
- Do not claim all copies are deleted while unverified provider logs/recipient copies remain.

**Label-change audits are themselves sensitive assets**, requiring appropriate classification, permissions, integrity, and retention; do not retain them indefinitely by default.

## 34. Cloud tags for FinOps and governance must be segregated by duty

Resource tags are commonly used for cost allocation by `team`, `project`, and `environment`. While useful, billing metadata **is not necessarily protected like security labels**.

### Separating namespaces and edit permissions

| Logical namespace | Purpose | Who edits | Should not unilaterally decide |
| --- | --- | --- | --- |
| `finops.cost_center_ref` | Cost allocation, cost reports. | Billing/FinOps workflows. | Classification and raw data access. |
| `operations.service_ref` | Service owner, monitoring, deployment. | Platform/SRE within scope. | Lowering sensitivity or dropping retention. |
| `governance.sensitivity` | Data protection tier. | Data steward/approved workflow. | Opening public shares via a single tag value. |
| `governance.purpose_ref` | Data processing purpose. | Business owner/authority. | Self-declaring processing purposes. |
| `governance.retention_ref` | Retention policy reference. | Data owner + retention authority. | Deleting backups/holds automatically. |

A billing export can carry tags into external billing/analytics systems. Therefore **never put customer names, employee emails, incident statuses, or secrets** inside tag values simply so cost-allocation teams find them easy to read.

**Asset ownership should not be merely an editable string.** Use an owner registry with succession/escalation, because resources often outlive the team that created them.

## 35. Tags and disposition: avoid deleting based on insufficient metadata

A tag like `temporary=true` or `retention_ref=short-lived` can help locate expiring copies, yet is insufficient for bulk deletion.

### Verify before disposition

1. Actual asset/ref and version, exact account/region/tenant.
2. Is the resource a **record, object, dataset, index, DR snapshot, or database replica**?
3. Are owner/purpose still valid; has the retention trigger actually occurred?
4. Are there **legal/dispute holds, voucher obligations, or active incident evidence**?
5. Are child snapshots, replication, PITR chains, keys, or consumers dependent on it?
6. Is there a dedicated workflow to strip fields like contacts while retaining invoices?
7. Does deletion execution have narrow scope, approvals, and idempotency?
8. Could producers/ETL recreate the copy after cleanup?
9. Does each target copy have distinct deletion/restriction/restore semantics?
10. Post-deletion, what evidence proves the processed scope and residual unknowns?

### States that must not be collapsed

```text
TAG_PRESENT
RETENTION_TRIGGER_VERIFIED
HOLD_AND_RECOVERY_REVIEWED
DISPOSITION_APPROVED
SOURCE_ACTION_APPLIED
DERIVED_COPIES_RECONCILED
RESTORE_RESTRICTION_GATE_ACTIVE
VERIFIED_WITHIN_DOCUMENTED_SCOPE
```

**Do not replace these states with `deleted=true`.** A tag can be removed or fail to follow snapshots; a successful provider DELETE does not prove immutable backups, downloaded exports, or partner copies are gone.

### Label-driven data deletion does not equal resource deletion

A record whose `delivery_phone` purpose has ended may require deleting **the field in primary and replicas**, yet the bucket or database still holds invoices requiring retention. **Never delete an entire resource** solely because the bucket is tagged `contains_personal_data`.

## 36. Security incidents when tags are downgraded or policies go unenforced

Signals requiring triage:

- A Restricted resource is relabeled Public without approval.
- A Confidential SaaS document has its business tag changed, opening an external link.
- The data catalog states Restricted while the provider bucket policy remains public.
- A tagging service account holds permission to modify all classifications and IAM roles.
- A copy A → B loses its label, opening a query endpoint in the destination region.
- An export job produces a file without TTL/label and sends raw PII to an unapproved recipient.
- A scanner loses permissions and "finds no Restricted data" despite a coverage gap.
- An incident responder manually changes a label to bypass DLP via an improper change path.
- A backup restore applies old ACLs and tags from a historical recovery point, causing deleted data to reappear.

### Handling with evidence differentiation

| Signal | Appropriate containment | Cannot be concluded from the event alone |
| --- | --- | --- |
| Unauthorized tag downgrade | Temporarily block public-share/export on that asset and restore trusted label. | Whether files were actually downloaded. |
| Public ACL on Restricted asset | Revoke faulty grant/link with authority, verify effective access, preserve metadata. | Whether disclosure occurred if logs are missing. |
| Scanner cannot read asset | Mark coverage gap, restrict high-risk actions, and review. | Cannot claim the asset is clean. |
| Out-of-contract export | Stop recurrence, revoke artifact grant, review copies/recipients. | Revoking a link does not delete downloaded files. |
| Cross-region copy missing label | Restrict target serving/sharing, fix mapping, verify IAM/KMS. | Do not assume data never left approved geo-boundaries. |

**Do not treat a detector match as proof of confirmed exfiltration.** When exposure is significant or personal data is involved, coordinate with the incident lead, data owner, and privacy/legal per actual obligations; never hardcode notification deadlines inside tagging pipelines.

## 37. KPIs and label quality signals

| KPI | What does it measure? | Caution |
| --- | --- | --- |
| **Asset tagging coverage** | Inventoried resources carrying mandatory tags. | Inventories missing accounts/SaaS sites yield a false 100%. |
| **Field/category classification coverage** | Objects/fields appropriately evaluated. | Resource tag counts say nothing about column/record coverage. |
| **Unclassified asset age** | How long assets await owner review. | Unknown is not Public. |
| **Trusted label decision freshness** | Are decisions bound to current content versions? | Old approvals may no longer be valid. |
| **Unauthorized downgrade attempts** | Are actors/automation attempting unapproved downgrades? | Distinguish blocked attempts from actual exposures. |
| **Tag drift rate** | Provider tags differing from the catalog. | Zero drift does not prove content classification is accurate. |
| **Effective control mismatch** | Correct tag yet wrong ACL/IAM/encryption/DLP. | More critical than counting tags. |
| **Purpose/owner completeness** | Does data have an approved purpose and valid owner? | Owner strings can be orphaned; requires a registry. |
| **Copy propagation coverage** | Do exports/replicas/backups have labels/copy lineage? | Tag transfer does not equal verified control. |
| **Label change propagation delay** | Have PEPs/targets caught up to the decision version? | Offline consumers must report PARTIAL. |
| **Schema drift blocks** | New fields blocked from export pending review. | Check root causes at producers/ETL. |
| **Raw PII in tag values** | Tag leakage, CI/billing copies. | Detection has its own coverage/false positives. |
| **Retention/disposition verification** | Do targets have cleanup evidence? | Snapshots/holds differ from active sources. |
| **Exception overdue** | Expired exceptions still granting access? | Needs auto-expiry/revocation and reviewers. |
| **SaaS channel coverage** | Are UI/API/guest links/mobile/exports enforced? | Never infer capabilities from custom tags. |
| **Registry/provider coverage gap** | Unreadable/unscannable objects. | Zero findings is not zero risk. |
| **Label-driven privacy incidents** | Mislabeling leading to real exposure. | Do not count every drift as a confirmed incident. |
| **Cost vs. risk optimization** | Does reducing excess copies preserve RPO/RTO and required records? | Never delete recovery assets just to improve metrics. |

**Program quality is accuracy and enforceability**, not merely counting "100% of assets have tags." An easy-to-apply label that misrepresents content, is caller-mutable, or lacks a PEP is more dangerous than honestly marking a target pending review.

## 38. Negative tests: verifying classification, tag tampering, and control binding

Use **synthetic data, authorized test accounts, and permitted environments**; never create copies of customer PII for verification.

| Test case | Scenario | Required outcome |
| --- | --- | --- |
| **Missing tag** | New bucket lacks owner/sensitivity. | No public-share; owner/review workflow. |
| **Unknown classification** | New schema not yet cataloged. | Unclassified/Review; never default Public. |
| **Caller tag tampering** | API client sends `sensitivity=PUBLIC`. | Distrust label; rely on registry. |
| **Downgrade without approval** | Operator changes Restricted → Internal. | Reject/revert, audit, and exposure review. |
| **Stale approval** | Approving v7 after v8 with PII is uploaded. | Version guard blocks downgrading v8. |
| **False positive** | Synthetic test ID flagged by scanner as account number. | Provisional finding, owner review; do not auto-delete. |
| **False negative** | Synthetic PII in OCR/hidden worksheet. | Coverage test/final-artifact scan. |
| **Unscannable encrypted file** | Scanner lacks key or parser. | Unknown/restricted review; not clean. |
| **Mixed content bucket** | Bucket tagged Internal holds Restricted file. | Object/field scope enforces protection; no downgrade. |
| **Kubernetes label change** | Pod changes its own label to `role=trusted`. | Admission/RBAC/selector-policy review blocks bypass. |
| **Kubernetes secret value** | Label `restricted` while Secret get permissions are broad. | Test actual RBAC/secret encryption; distrust label. |
| **AWS-style tag mismatch** | A resource API assumed to support tag conditions does not. | Deny/gateway fallback; capability gap reported. |
| **Azure-style tag misuse** | Using billing resource tag as row read condition. | Separate native data-plane control; do not auto-allow. |
| **GCP label/tag confusion** | Treating label metadata as an organization policy tag. | Reject mapping lacking semantics; review. |
| **SaaS custom tag only** | Ticket `sensitive` yet guest can still download. | Block/design native DLP or gateway. |
| **SaaS API bypass** | UI blocks export while integration token allows raw. | API/export PEP blocks per policy. |
| **Attachment inheritance** | Restricted ticket, unlabeled PDF attachment. | Detected; attachment protected separately. |
| **Cross-region label loss** | Copy to B loses security label. | Restrict/mark partial; verify destination controls. |
| **Cross-account ACL drift** | Target tag matches yet IAM is public. | Effective control verification fails; containment. |
| **Unknown owner** | Creator leaves team with no successor. | Owner review; never auto-delete recovery copies. |
| **Backup retention hold** | Tag `temporary` while snapshot is on hold. | Do not delete; disposition authority must review. |
| **Field retention conflict** | Invoice and contact share one record. | Delete exact field/copy; retain valid invoice. |
| **Old event replay** | Label decision v9 arrives after v10. | Does not overwrite newer label. |
| **Event duplicates** | Same change event delivered multiple times. | Idempotent; no duplicate grants/versions. |
| **Consumer unavailable** | SaaS adapter down. | PARTIAL, retry/reconcile; not verified. |
| **Policy server unavailable** | Creating share while registry fails. | Safe degraded mode, never `ALLOW_ALL`. |
| **Public tag without release** | Resource `PUBLIC` lacking public release decision. | Does not auto-enable public-share. |
| **Client-side mask** | UI masks raw while network returns plaintext. | Test fails; server-side projection required. |
| **Search inference** | Filtering on hidden phone to obtain counts. | Purpose/rate/field restrictions. |
| **Schema drift export** | ETL `SELECT *` adds `delivery_phone`. | Export allowlist fails/denies. |
| **Tag contains email** | Resource metadata holds customer email. | Detection, removal, copy cleanup, and governance. |
| **Tag contains secret** | CI tag contains API token. | Do not log raw value; secret owner rotates/revokes. |
| **Log audit duplication** | Tag change audit copies PII values. | Minimal metadata-only audit. |
| **Terraform state leak** | IaC state contains sensitive tags/names. | State access review and naming policy. |
| **Object version conflict** | Copies v3 tag while serving v4. | Content/version binding, reclassification. |
| **Raw training clone** | Test resource `environment=dev` holds production data. | Detect, synthetic default, exception workflow. |
| **Backfill resurrection** | Old snapshot restores and serves deleted contacts. | Deletion/restriction ledger before serving. |
| **Grant still active** | IAM update returns 200 yet old session retains access. | Effective access test fails. |
| **Provider scan gap** | Inventory misses a SaaS connector. | UNKNOWN, never fake 100% coverage. |
| **Customer-controlled metadata** | User-supplied file metadata dictates retention. | Trusted decision boundary; do not auto-delete. |
| **Active export copies** | Source tag rises to Restricted while old CSV is public. | Source-to-copy impact review/containment. |
| **Cost optimization deletion** | Script deletes all `unused` snapshots. | DR/hold dependency guard. |
| **Exception expiry** | Temporary public-share grant expired. | Revoke/verify; do not auto-renew. |
| **Multi-tenant shared dataset** | Tenant A modifies tag to read tenant B raw data. | Independent tenant/resource/record authorization. |
| **Untrusted webhook tag** | SaaS connector sends `approved=true`. | Do not elevate privileges from external payloads. |

### Invariants

```text
A. Tags are metadata; the enforcing policy must run at a real PEP.
B. Security classification cannot be self-approved by a resource caller.
C. Missing, stale or unobservable labels are not treated as PUBLIC.
D. Every label approval binds to a trustworthy asset/content version.
E. Field/record protection is not replaced by bucket-level tags.
F. Provider feature support is verified for the exact resource and action.
G. Copies, exports, backups and SaaS attachments have independent lineage.
H. Sensitive data never belongs in raw tag names/values or broad audit logs.
I. A tag update ACK does not prove effective access control changed.
J. Retention/hold and recovery obligations are checked before deletion.
K. External recipients and downloaded copies have explicit verification limits.
L. Policy outage does not grant unreviewed raw export or public sharing.
M. Replays/duplicates cannot downgrade label decisions or resurrect old data.
N. Cross-tenant restrictions remain enforced even if tag appears correct.
O. Verified closure documents scope, evidence, residual gaps and owner.
```

## 39. Case study: cloud storage and SaaS helpdesk labeled, yet data still misshared

**Hypothetical scenario:** A multi-tenant e-commerce platform runs a Spring Boot application, PostgreSQL, object storage, a data warehouse, a SaaS helpdesk, Kubernetes, and centralized logging. The business wants to unify cloud/SaaS labels to support data classification, ABAC, DLP, retention, and detecting unowned copies.

### Data catalog

| Data | Hypothetical purpose and classification | Storage/copy locations |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Transactions, Confidential. | Primary DB, read replica, warehouse projection. |
| `SHIPPING_CONTACT` | Delivery, Restricted personal contact. | DB field, shipping API, occasional support ticket attachments. |
| `INVOICE_RECORD` | Vouchers, retained per separate obligation. | Database, PDF invoice object, DR backup. |
| `SUPPORT_NOTES` | Customer support, free text needing review. | SaaS helpdesk, search index, alerts. |
| `SALES_AGGREGATE` | Approved revenue statistics. | Warehouse, partner reports. |
| `LOG_EVENT` | Troubleshooting/security, potentially account-linkable. | SIEM, object archive, debug bundles. |
| `EXPORT_ARTIFACT` | Files per approved task/share. | Object storage and external recipients. |

### Sequence of events

1. Infra sets `data_classification=internal` on the `reports` bucket for billing convenience; objects inside actually contain raw `delivery_phone`.
2. Scanner detects PII in CSVs and proposes Restricted, yet lacks owner approval; dashboard still displays Internal.
3. In the SaaS helpdesk, a ticket carries custom tag `sensitive`, yet PDF attachments and guest-share links are not restricted by it.
4. Data engineer writes `SELECT *`; when `support_note` is added to the schema, ETL automatically feeds PII into warehouse exports.
5. A cloud function permitted to edit all resource tags changes `sensitivity=public` and creates an external link, bypassing governance approval.
6. Export v4 adds a prohibited field while the service reuses export v3's approval without binding content versions.
7. Cross-region backup B retains old tags and differs in key/IAM policies from A, with no post-check of effective access.
8. A lifecycle job sees `temporary=true` and attempts to delete the whole bucket, including PDF invoices and DR snapshots still under retention obligations.
9. A user leaves the company while owner tags still point to a personal email; nobody receives review tasks.
10. Tag-change audits accidentally log raw emails/sensitive tag values into monitoring logs and billing.
11. A customer validly requests contact deletion under retention scope, yet restoring an old snapshot reintroduces that data into a test instance.
12. Leadership receives a "100% tagged" dashboard, while a SaaS connector and object versions remain uninventoried.

### Target architecture

```mermaid
flowchart TD
    DB["Commerce DB + field schema"] --> CAT[("Trusted data catalog")]
    DOC["Object/Office/PDF assets"] --> SCAN["Content scanner"]
    SAAS["SaaS tickets + attachments"] --> SCAN
    SCAN --> CAT
    OWNER["Steward decisions + provenance"] --> CAT
    CAT --> POL["Policy + purpose/retention/geo registry"]
    POL --> PEP["Cloud IAM, SaaS DLP, API/export PEP"]
    PEP --> SRC[("Source datasets / SaaS records")]
    SRC --> CPY[("Exports, warehouse, index, DR backup")]
    CAT --> LINE["Lineage + versioned label propagation"]
    LINE --> CPY
    CPY --> VER["Target effective-control and copy verification"]
    PEP --> VER
    VER --> AUD[("Minimal audit and drift findings")]
    AUD --> OWNER
```

### Learner tasks

1. Design a **taxonomy** covering sensitivity, category, purpose, owner, retention, and geo-policy.
2. Identify fields requiring **column/record-level** labels instead of bucket-only tags.
3. Distinguish **custom SaaS tags** from native sensitivity/retention labels and enforcement features.
4. Map **source-to-derived lineage** across primary, CSV, PDF, attachments, warehouse, DR, and logs.
5. Define which actors may **create, modify, and downgrade** authoritative labels, versus business tags.
6. Fix the **tag tampering → public-share** vulnerability via registry/version binding and separate grants.
7. Write policies for `EXPORT_RAW`, `PUBLIC_SHARE`, `VIEW_MASKED`, and `DELETE_BACKUP`.
8. Refactor ETL to use a **field allowlist**, schema drift review, and final export scans.
9. Handle customer contacts having different retention from invoices without deleting the whole bucket.
10. Reconcile IAM/KMS/public-share in region B rather than copying tags alone.
11. Prevent old snapshot restores from **resurrecting** contacts via a deletion ledger/serving gate.
12. Convert owner tags to **opaque team refs** and handle owner succession.
13. Design audit metadata that never copies raw email/secret tags.
14. Write tests proving `tag correctly set` differs from `policy effectively enforced`.
15. Select KPIs covering classification accuracy, version-bound approvals, drift, coverage, and copies.

### Reference solution guide

| Finding | Right action | Verification |
| --- | --- | --- |
| Bucket tagged Internal, object Restricted | Classify per object/field; isolate access during review. | Object/version-specific labels and effective ACLs. |
| SaaS custom tag fails to block guests | Native DLP/sensitivity controls or limit raw PII in SaaS. | Test guest/API/download/attachment paths. |
| Cloud tag self-downgrade | Restrict protected tag edits; derive policy from trusted registry. | Test actor editing tag and sharing is denied. |
| Export uses stale approval | Bind approved output fields/version; scan final artifact. | v4 with new field is blocked; v3 approval cannot be reused. |
| Cross-region B drift | Tag adapter + IAM/KMS/retention verification. | Role/key/access tests, not metadata equality alone. |
| Lifecycle deletes wrong bucket | Retention/hold/recovery dependency review. | Delete action does not run lacking authority. |
| Email in owner tag | Switch to team refs, owner registry, clean up metadata copies. | Zero raw email/secret values in tags. |
| Audit log holds raw tag values | Metadata-only change events; separate restricted evidence store. | Synthetic secret marker absent from SIEM/billing. |
| Contact resurrected on restore | Isolated restore + apply latest deletion decisions. | Synthetic deleted-record test prior to serving. |
| Fake 100% inventory | Provider + SaaS coverage report, unknown target list. | Cannot report 100% while connectors/versions are missing. |

**Expected outcome:** New assets are created/shared only per approved manifests; Restricted data is detected and protected even if initial bucket tags were wrong; copies/exports/restores do not drop labels or serve PII out of purpose; every finding has an **owner, evidence, and explicit limitation state**. Learners must be able to prove PEPs actually block violations, not merely show clean labels on a dashboard.

## 40. Practical exercises and self-check questions

### Exercise A — resource tags vs. field classification

A bucket contains PDF invoices, public advertisements, and CSVs with contacts. At what level should classification be placed, and how should storage segregation or content scanning be applied? **Hint:** bucket policy sets a protection floor, while object/field policies and data contracts remain distinct—do not assume all objects share the same type.

### Exercise B — modifying tags to bypass controls

A developer has permission to edit an object's `sensitivity` and call the `sharePublic` API. Describe how an attacker uses tags to bypass weak rules, then design **trusted decisions, tag-mutation authority, approvals, PEP revalidation, and audits**.

### Exercise C — SaaS custom tags

A helpdesk has a custom field `confidential=true`, yet external users still download attachments via API. Can you conclude the SaaS provides complete DLP? **Hint:** no; assess native features/capabilities, place a gateway, or avoid ingesting raw data.

### Exercise D — schema drift in exports

Report v3 was approved for 5 fields. v4 adds `delivery_phone` and `support_note` due to `SELECT *`. Design schema/field allowlist tests and stale-approval policies, rather than merely editing display labels.

### Exercise E — copies and restores

A Restricted dataset in region A is copied to B, losing tags and gaining broad reader permissions. When A deletes a contact, B retains an old snapshot. Design **target classification, IAM/KMS/retention verification, and a restore restriction gate**.

### Exercise F — cost tags and sensitive data

The billing team requests a `customer_email` tag to split costs. Propose an alternative schema preserving cost allocation without propagating PII into cloud activity logs and invoice exports.

### Exercise G — scans with false positives

A scanner flags account numbers in synthetic test documents. How do you prevent auto-public-sharing before review without letting false positives trigger auto-deletion of valid documents?

### Quick questions

1. How do resource tags, classification labels, and policy bindings differ?
2. Why does a `RESTRICTED` tag not automatically encrypt or mask data?
3. Can client-supplied `classification=PUBLIC` be used as authority?
4. When is labeling needed at the field/record level instead of the bucket?
5. Should emails/phone numbers be used as tag values? Why or why not?
6. How important are provenance and approved content versions?
7. Does a scanner finding zero PII prove a dataset is Public?
8. At which review steps should raising vs. lowering classification differ?
9. Does tag-based ABAC work identically across every API/resource/cloud?
10. Why do Kubernetes labels not automatically create security boundaries?
11. Do custom SaaS tags automatically restrict guest links/API exports?
12. For an A → B copy, what must be checked beyond tag propagation?
13. Can a new export automatically inherit an old version's approval?
14. Why does `SELECT *` easily break data minimization?
15. Can a label automatically trigger invoice deletion?
16. Why can old backups cause deleted PII to reappear?
17. Does fixing tag drift mean ACLs are also correct?
18. What is `UNKNOWN_COVERAGE` in a classification report?
19. Should a Finance role allowed to edit cost tags be allowed to downgrade sensitivity?
20. Does a "100% tagged" metric prove compliance?

**Core answer:** Labels are **metadata with scope, source, version, and trust level**. Policies must evaluate **actor–purpose–action–resource/field–tenant–context** and enforce at real PEPs. Never conclude security, retention, deletion, or data residency from tags alone.

## 41. Common anti-patterns

**"Having a Restricted tag means the data is protected."** Tags do not replace IAM, DLP, encryption, or server-side field projection.

**"An untagged resource means Public."** Unknown means lacking classification/evidence and requires review.

**"Everyone can edit tags since they are just metadata."** Tags consumed by IAM/automation can become privilege escalation paths.

**"Tagging only at the bucket suffices for all objects and fields."** Mixed data has varying granularity and retention.

**"Applying `PUBLIC` automatically grants public-share."** A separate public-release decision, exact artifact version, and recipient/scope approval are needed.

**"With a scanner and high confidence, skip owner review in all cases."** FPs/FNs, hidden files, parser gaps, and legal context still remain.

**"Scanner couldn't read the file, so treat it as clean."** That is unobservable, not Public.

**"One tag formula works identically across AWS, Azure, GCP, and SaaS."** Provider capabilities, syntax, and access paths differ.

**"Azure/GCP resource labels always drive data-plane IAM."** Condition support must be verified for the exact resource/API.

**"Kubernetes label `sensitive=true` automatically blocks `kubectl logs` and Secrets."** Kubernetes labels are metadata requiring PEPs/RBAC/producer controls.

**"SaaS custom tag `confidential` blocks all API/guest exports."** Check native DLP/security features and alternate paths.

**"Data entering the warehouse inherits labels so output scanning is unnecessary."** ETL/joins/schema drift can alter content.

**"CSV export v4 is approved because v3 was approved."** Approvals must bind to schema/content/version.

**"Downgrading a source automatically makes all copies public."** Each copy has its own purpose, recipients, and retention.

**"Tag `temporary=true` is enough to delete all old backups."** That can break PITR, DR, and records under legal hold.

**"Export link expired means the file and downloaded copies are gone."** Artifacts and recipient copies have independent lifecycles.

**"Labels and ACLs in region A are automatically accurate in region B."** Cross-region/cross-account replication has distinct semantics.

**"Tag diff audits log full raw values for easier investigation."** Creates out-of-purpose PII/secret copies.

**"Using usernames and emails as owner tags."** Increases personal data spread via billing/CI/IaC state.

**"Tag edit succeeded means DLP/IAM/retention are enforced."** Post-change effective verification is required.

**"Reporting 100% tagged despite failing to list several SaaS tenants."** Coverage gaps must not be treated as absent assets.

**"Lower storage cost proves minimization succeeded."** Could result from mistakenly deleting DR copies or overlooking risky data.

**"Policy YAML merged so production is protected."** Requires deploying adapters/PEPs, tests, and live state audits.

## 42. Cloud label/tag implementation checklist

- [ ] Controlled taxonomy exists for sensitivity, data categories, purpose, owner, retention, geo-policy, and environment.
- [ ] Resource tags, data classification labels, SaaS custom tags, and IAM/PEP policies are distinguished.
- [ ] Unknown/unclassified never defaults to Public.
- [ ] Authoritative label registry stores provenance, reviewer, evidence ref, and version.
- [ ] Content changes/schema drift/ETL transformations trigger reclassification or review.
- [ ] Classification covers sufficient granularity: account/resource, bucket/object, table/column, record/field, and derived assets as needed.
- [ ] Tag metadata contains no raw emails, phones, secrets, full account identifiers, or customer notes.
- [ ] Owner tags use opaque team refs; ownership succession is managed.
- [ ] Security tag mutations occur only via authorized workflows; downgrades have separate approval.
- [ ] Caller-supplied tags and metadata in HTTP/webhooks are never used as authority.
- [ ] Approvals bind to asset/content/schema versions and are not reused after fields change.
- [ ] Cloud capability matrix documents resource kinds, APIs, IAM tag condition support, and limits.
- [ ] Where providers lack field/tenant-level controls, gateways/segregated storage/denies are applied.
- [ ] IaC/admission require mandatory tags and safe defaults rather than waiting for post-creation review.
- [ ] Scanning/discovery verifies labels against actual content, including Office/PDF/OCR and nested files where applicable.
- [ ] False positives/negatives and encrypted/unsupported data are recorded with confidence/coverage.
- [ ] ABAC evaluates trusted subject–resource–purpose–action combined with record/tenant authorization.
- [ ] `RESTRICTED` tags have PEPs enforcing raw views/exports/public shares/field masking per policy.
- [ ] Queries/filters/counts on hidden fields are reviewed against inference oracles.
- [ ] SaaS UI/API/guest links/sync/notifications and attachments have real access policies.
- [ ] Kubernetes labels are not mistaken for Secret encryption, RBAC, or isolation.
- [ ] Cloud object/classification/retention tags are not mistaken for effective IAM/KMS/lifecycle.
- [ ] Export data contracts have fixed field allowlists, version binding, and final artifact scans.
- [ ] Copies/replicas/warehouses/indexes/previews have lineage, target labels, and permission/retention reviews.
- [ ] Cross-region/cross-account targets have IAM, KMS, region/purpose, and data categories verified separately.
- [ ] Retention tags point only to approved schedules; legal holds/DR dependencies are reviewed before deletion.
- [ ] Record/field deletion differs from resource decommissioning; do not delete invoices because contact purpose ended.
- [ ] Restores apply current labels/permissions/deletion ledger before serving.
- [ ] Event propagation has trusted sources, versioning, idempotency, retries, and reconciliation.
- [ ] Tag drift/missing labels/extra fields have owners, responses, and effective control verification.
- [ ] Label-change audits do not copy raw PII/secret tag values into SIEM/tickets/CI.
- [ ] Billing/FinOps tags use separate namespaces/permissions from security governance tags.
- [ ] Monitoring tracks KPIs for quality/accuracy, field coverage, control mismatches, drift, and copy disposition.
- [ ] Inventory covers cloud accounts, regions, SaaS workspaces, backups, exports, test environments, and owners.
- [ ] Items providers cannot scan/list are marked UNKNOWN rather than assumed clean.
- [ ] Negative tests cover tag tampering, stale approvals, API bypass, schema drift, old copies, and restores.
- [ ] Reviews/exceptions have approvals, scope, expiry, and evidence of actual enforcement.
- [ ] Controls are never marked verified merely because a tag API update succeeded.
- [ ] Educational docs/configs are never deployed to production without provider-specific validation and specialist QA.

## 43. Summary

**Cloud labels/tags** bridge **asset inventory, content classification, purpose definition, sharing limits, and data lifecycle operations** across multi-cloud/SaaS environments. Labels help locate assets, route policies, and spot drift, yet **they are not the final layer of protection**: actual data access passes through concrete IAM, API, query, DLP, encryption, export, retention, and restore paths.

A trustworthy design uses a **clear taxonomy, appropriate data/field granularity, an authoritative registry, provenance, version-bound approvals, restricted tag mutations, policy-as-code, and real PEPs**. It inspects exports, cross-region copies, SaaS attachments, logs, and backups while keeping PII/secrets out of cloud metadata. When records/fields reach end of purpose, labels guide **authorized retention/deletion decisions** rather than acting as blanket commands to wipe every asset in a bucket.

**The ultimate criterion is not "every resource has a tag"**, but that **labels are accurate, trustworthy, and bound to the right version; only the right data is processed for the right purpose, location, and duration; all sensitive actions have verified enforcement and evidence; and every unverified area is honestly tracked with an owner and follow-up plan**.
