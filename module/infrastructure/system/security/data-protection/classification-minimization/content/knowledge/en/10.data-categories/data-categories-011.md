# Derived data

## Learning Objectives

After completing this lesson, learners can:

- Explain what **derived data** is, distinguishing it from source data, verbatim copies, metadata, and anonymized data.
- Identify derived data across ETL/ELT, reports, search indexes, OCR, logs, caches, behavioral analytics, and AI/RAG systems.
- Design **data lineage/provenance** to track which sources produced a derivation, via what transformation, for what purpose, and under whose accountability.
- Re-evaluate **classification labels, disclosure risks, re-identification potential, access controls, and purposes** for derived artifacts; avoid automatically downgrading labels simply because data was transformed.
- Apply data minimization, masking, redaction, aggregation, and egress controls when generating or sharing derived data.
- Connect retention, permission revocation, data corrections, and source deletion to derived artifacts, copies, caches, indexes, backups, and processors.
- Build verifiable metadata, control policies, and test cases within a real data flow.

This lesson belongs to the **Data Categories** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is inventorying, classifying, defining purposes, and minimizing data, then protecting sharing, logs, test data, copies, retention, and deletion across the **entire lifecycle**. Derived data is a special category because it is **created from other data yet can still carry the information and risks of its sources**.

## 1. What is derived data?

**Derived data** is data **computed, extracted, combined, transformed, aggregated, or inferred** from one or more existing data sources. The output may differ in format, granularity, structure, or semantics from the original sources.

Examples:

- A set of transactions computed into **weekly revenue**.
- An ID document photo **OCR'd** into text.
- A long ticket **summarized** into key points.
- Customer and order records **JOINed** into an analytical table.
- Access events used to compute an **account risk score**.
- A document split into **chunks** and converted into **embeddings** in a RAG system.
- Source records turned into a **search index table** for faster queries.
- Sensitive fields **masked** when generating a view or export copy.

Conceptual formula:

```text
D1, D2, ... Dn --[transformation T; purpose P]--> D_derived

Input:   source data, versions, and labels
T:       transformation, configuration, code, model, parameters
P:       approved usage purpose
Output:  new data requiring inventory, labels, permissions, retention, and owner
```

**Derived data does not mean anonymous data.** An OCR output retains ID document numbers; a summary can disclose a medical condition; embeddings can enable inference or source content retrieval. Conversely, a well-designed and verified aggregate statistic can substantially reduce identification risk. Always evaluate **the actual output and access context**, rather than inferring safety from a technical label.

### Distinguishing Four Easily Confused Concepts

| Concept | Nature | Example | Key Takeaway |
| --- | --- | --- | --- |
| **Source data** | Data used as input to an activity | Scanned file, original transaction | Requires knowing storage, owner, purpose, and label |
| **Copy/replica** | Copy retaining essentially identical content | File synced to backup | Typically inherits original risk; does not create a new purpose |
| **Derived data** | New content formed through transformation or inference | OCR text, summary, feature, report | Must assess remaining source info and newly inferable info |
| **Metadata** | Information describing data/assets | `source_id`, file type, timestamp | Metadata can also be personal/sensitive depending on content and linkability |

A dataset can be **derived data** at one step and a **copy** at another. For example, an SQL summary table is derived from raw transactions; replicating that summary table to a BI warehouse creates a replica of the derived asset. Both relationships belong on the data map.

## 2. Common Categories of Derived Data

| Derived Group | Source and Transformation | Output | Typical Risks |
| --- | --- | --- | --- |
| **Extraction** | OCR on images/PDFs, ASR on audio, email parsers | Text, transcripts, identified fields | Converts hard-to-search media into easily copied text |
| **Normalization/conversion** | Changing encoding, units, formats, schemas | Normalized records | Carries raw identifiers or secrets into new systems |
| **Combination/enrichment** | JOINing profile and behavioral data | Consolidated profiles, customer 360 | Increases identifiability and sensitive inference |
| **Aggregation** | COUNT, SUM, AVG, grouping | Reports, dashboards, metrics | Small cohorts and differencing queries can expose individuals |
| **Scoring/classification** | Rules or ML over source data | Fraud scores, segments, predicted labels | Outputs can be sensitive or drive consequential decisions |
| **Generated content** | AI summaries, translations, document tagging | Summaries, translations, answers | Can retain/hallucinate source info and introduce errors |
| **Search/RAG** | Chunking, tokenization, embedding, indexing | Chunks, vectors, indexes, snippets | Unauthorized retrieval; leaks via caches or search hits |
| **Display views** | Controlled masking/redaction | Previews, shared copies | Flawed masking can leave raw streams, text layers, or metadata intact |
| **Test datasets** | Transforming production data | Pseudonymized/substituted datasets | May retain indirect IDs, mapping tables, and real correlations |
| **Derived logs/telemetry** | Generating events, traces, exceptions, metrics | Audit records, events, charts | Payloads, IDs, or tokens copied into observability tools |

A single transformation can emit **multiple artifacts simultaneously**. Processing a PDF may produce OCR text, preview images, thumbnails, snippets, embeddings, and audit events. Inventorying only the original file misses assets holding near-equivalent content in other systems.

## 3. Derived Data Can Create New Information

Not every transformation reduces risk. Evaluate at least three types of changes:

1. **Retention:** the output preserves part or all of the sensitive source information, such as translations or OCR.
2. **Combination:** from multiple isolated sources, the system builds a profile with greater inferential power—such as linking purchase history, location, and email.
3. **Inference:** models generate new claims about people/entities from input signals, such as fraud risk scores or inferred interests.

This directly impacts **classification**: a short summary is not automatically less sensitive; a prediction may warrant protection even when individual input fields carry low labels.

### Example of Combining Indirect Identifiers

Suppose system A holds user IDs and access histories, system B holds a mapping from user IDs to emails, and system C holds order details. Joining all three reveals the shopping behavior of an identified person.

Even if the output drops the `email` column, records remain linkable backward via `user_id` or rare attributes. Dropping full names is **insufficient** to declare derived data anonymous.

### Example of Small-Group Statistics and Differencing Queries

A dashboard returns only headcounts in a cohort. However, if a user can sequentially filter "all customers in group" and "all except person X" and subtract the two counts, they can infer information about X.

For aggregated data, evaluate **group sizes, combinable filters, repeated queries, external reference data, and publication thresholds**. Controls such as minimum group thresholds, query limits, or differential privacy may suit specific problems, yet no single threshold guarantees anonymity universally.

## 4. Lineage and Provenance: Never Lose Track of Sources

**Data lineage** describes which sources, transformations, and systems data passes through. **Provenance** emphasizes origin and evidence of **how an output was created**: source, version, timestamp, job, configuration, and accountable person/unit.

Useful lineage answers:

- Which `asset_id`s and versions did this output originate from?
- Was the transformation SQL, ETL, OCR, an algorithm, or a model? Which version?
- Who ran the job, when, and under which approved purpose/scope?
- Where does the output reside, who receives it, which tenant owns it, and what copies exist?
- If the source is corrected, relabeled, permission-revoked, or deleted, **which derivations are affected**?
- Can the output be rebuilt from trusted sources? If not, to what extent must it be governed as an independent asset?

### Illustrative Lineage Diagram

```mermaid
flowchart LR
  S1["Attachment: ID-IMAGE"] --> OCR["OCR / parser"]
  OCR --> TXT["OCR-TEXT"]
  TXT --> EXTRACT["Field extractor"]
  EXTRACT --> FIELDS["IDENTITY-FIELDS"]
  FIELDS --> VERIFY["Verification workflow"]
  VERIFY --> FLAG["VERIFICATION-STATUS"]
  TXT --> CHUNK["Chunking / embedding"]
  CHUNK --> INDEX["RAG-INDEX"]
  TXT --> PREVIEW["Masked preview"]
  FLAG --> TICKET["Ticket"]
  TXT -. "Audit metadata, no raw text" .-> LOG["Monitoring"]
  INDEX --> CACHE["Search / answer cache"]
```

In this diagram, `VERIFICATION-STATUS` carries less info than the scan, while `OCR-TEXT` and `RAG-INDEX` require strict evaluation. The remaining assets are not automatically deleted simply because the app UI switched to displaying a status badge.

### Data-Level vs. Asset-Level Lineage

- **Asset-level lineage:** links tables, files, data stores, pipelines, and models. Useful for inventory and blast-radius scoping.
- **Column/field-level lineage:** tracks which output fields come from which input fields. Vital for data minimization and masking.
- **Record/document-level lineage:** maps a derived artifact back to specific records or documents. Vital for permission revocation, corrections, and subject deletions.
- **Model/version lineage:** tracks which model, prompt template, config, or version generated an output. Useful for explainability and re-evaluation when models change.

Do not store full sensitive payloads inside lineage catalogs. Use reference IDs, versions, and authorized metadata; protect mappings between IDs and users.

## 5. Label Inheritance: A Safe Starting Rule, Not the Final Answer

A common design pattern is **never automatically downgrading labels** when creating derived data. During unvetted processing, apply a **minimum protection baseline no lower than the relevant sources**, combined with tenant, purpose, and permission policies. Then assess the actual output to assign its specific policy.

For example, an organization uses four labels: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` (purely an internal example). Combining `CONFIDENTIAL` and `RESTRICTED` sources and labeling the output `PUBLIC` merely because the format changed is wrong. Conversely, a rigorously designed and verified aggregation **can** produce a less sensitive output if approved by authorized owners and governed by its own access rules.

| Transformation Type | Initial Label Assessment Rule | When to Consider Changing the Label? |
| --- | --- | --- |
| Copy, OCR, translation, reformat | Retain protection matching source info | Only if the output genuinely strips sensitive info and passes verification |
| JOIN/enrichment | Protect at least commensurately with source sets while checking new inference risks | May need to **raise** protection because linkage increases identifiability |
| Summary/AI-generated answer | Account for all retained or inferred info; do not downgrade by default | Evaluate output content, cited sources, and recipients |
| Aggregation | Apply source protections during processing | Downgrade only after checking small groups, differencing, and re-identification |
| Masked view | Original protection remains intact | Can classify and grant separate permissions **for the verified masked view** |
| Verified redaction | Protect like source until verified | Can reclassify the **export copy** once sensitive data is genuinely scrubbed |
| Embeddings/vectors | Treat as derived assets linked to sources with disclosure risk | Never treat vectors as anonymous merely because they look unreadable |
| Scoring/profiling | Assess newly inferred content, impact, and usage context | May need higher protection than individual raw inputs |

**Do not treat `MAX(label)` as the entire policy.** Labels may represent partially ordered sets or incomparable compartments/attributes. Beyond sensitivity level, preserve **tenant, purpose, permission origin, recipients, and sharing conditions**. A `CONFIDENTIAL` report for Tenant A must never be shared with Tenant B simply because both share the same clearance tier.

### Declassification or Relabeling

A process for approving a less sensitive derivative should include:

1. **Sharing purpose** and the recipient's required data categories.
2. **Transformation mechanism** (redaction, aggregation, or field removal) with config/version.
3. **Output inspection**: visible content, hidden layers, metadata, recoverability, inferences, and small groups.
4. **Authorized approver/group** signing off on label and sharing scope.
5. **Evidence, version, and validity** bound strictly to the inspected artifact.
6. **Re-evaluation triggers** if outputs, sources, schemas, models, or joinable data change.

Never downgrade the **original source** simply because a sanitized export was created.

## 6. Derived Data and Purpose Limitation

A derived asset may be created for **one specific purpose** and later reused for another. This remains an issue even when both teams hold technical system access.

Examples:

- Creating `verification_status` to verify account-change requests may fit an approved support workflow.
- Using `verification_status` alongside contact history to drive marketing campaigns is a new purpose requiring evaluation.
- Using ticket summaries to help assigned agents resolve cases faster does not automatically authorize feeding summaries into AI training sets.
- Aggregate revenue charts for business management cannot be handed to external partners with filters enabling individual identification.

A derived record must link to a **processing activity**, `allowed_purposes`, `prohibited_reuses`, and **processing condition assessments** under applicable rules. Automated generation does not exempt governance duties.

**Never treat a client-supplied purpose as proof:** workflows must be identified and verified server-side. Every export, query, training run, or sharing step must re-verify purpose scope.

### When to Split Out a New Activity

Consider defining a separate processing activity when changing:

- Output or use case (e.g., from profile verification to profiling).
- Data sources or derived categories carrying new sensitivity.
- Recipients, processors/subprocessors, or processing regions.
- Processing conditions and affected data subject rights.
- Retention or copy storage models.
- Export rights or usage for model training or large-scale analytics.

In each case, data inventories and lineage pinpoint which source and derived assets fall under the change.

## 7. Data Minimization Before, During, and After Transformation

A transformation is not automatically minimization. Summarizing a whole 30-page contract can still leak sensitive clauses; generating embeddings for every file can broaden search exposure even without handing users raw PDFs.

Evaluate at least three stages:

| Stage | Questions | Controls |
| --- | --- | --- |
| **Before transformation** | Must all sources, pages, columns, and records be read? | Select exact assets, query projections, tenant filters, page/field selection |
| **During transformation** | Are unnecessary temp files, logs, caches, staging tables, or intermediates created? | In-memory processing where suitable, temp-file limits, log sanitization, worker permissions |
| **After transformation** | Does output contain extra info or remain linkable to individuals? | Suitable masking/redaction/aggregation, export caps, output inspection |

### Example 1 — From ID Photo to Verification Result

Instead of letting every team view original photos or OCR text, systems can emit `VERIFIED` or `REVIEW_REQUIRED` when that suffices for the task. Verification services may still need image access within approved bounds; minimization must reflect real functional needs without causing false determinations.

### Example 2 — From Transactions to Dashboards

Monthly order count dashboards typically do not need phone numbers, addresses, and receipt files. Data pipelines should **select minimal fields and groupings** at the source rather than shipping full records to analytics and merely hiding columns on charts.

### Example 3 — From Tickets to RAG

If a user asks "Is the ticket closed?", return only the status from the authoritative source. Do not stuff entire conversations holding identity documents into prompts. When ticket content lookup is needed, retrieval must check record permissions **before** supplying chunks to the model.

## 8. Risk-Reducing Transformations: Value and Limits

| Technique | Objective | What Not to Misconceive |
| --- | --- | --- |
| **Masking** | Hide values on view or export | Backend and raw copies may persist unchanged; frontend masking does not protect APIs |
| **Redaction** | Scrub content from shared copies | PDFs with black rectangles over intact text layers/comments still leak |
| **Pseudonymization** | Replace direct IDs with codes while preserving controlled linkage | Data remains re-linkable; not automatically anonymous |
| **Tokenization** | Replace sensitive values with vault/mapping tokens | Vaults, lookup rights, and token lifecycles still need protection |
| **Aggregation** | Report group statistics instead of individuals | Small cohorts, repeated filters, or differencing can leak |
| **Generalization/bucketing** | Coarsen timestamps, ages, locations, etc. | Attribute combinations can still identify |
| **Sampling** | Use a subset of source data | Sampled rows can still contain full personal data |
| **Differential privacy** | Bound any single record's effect on outputs probabilistically | Requires privacy budgets, query rules, and utility assessment; not a universal toggle |
| **Hash/HMAC** | Generate matching digests/keys in specific cases | Low-entropy hashes are guessable; rarely makes data anonymous |
| **Encryption** | Protect content at rest/transit or within suitable schemes | Recipients allowed to decrypt can still misuse data out of purpose |

Never pick a technique just to claim a nice label. Test with **representative or synthetic data** and assess recipient context. A vetted aggregate report may be shared more broadly, while originals, staging tables, and mappings remain under separate policies.

## 9. Protection Policies: Source, Transformation, and Output

A governance architecture should enforce three independent gates:

1. **Can read source?** Is the job or user authorized to read the sources needed for the approved activity?
2. **Can derive?** Are the purpose, transformation, and created output scope/destination valid?
3. **Can release output?** Is the recipient authorized to view, download, share, or reuse **this output**?

```mermaid
flowchart TD
  REQ["Request to create/share derivation"] --> ACT["Verify activity, subject, and purpose"]
  ACT --> SRC["Look up source IDs, labels, tenant, permissions"]
  SRC --> A{"Allowed to read and transform sources?"}
  A -- "No / missing attributes" --> DENY["DENY / REVIEW"]
  A -- "Yes" --> MIN["Read only needed fields/records"]
  MIN --> TRANS["Transform in controlled environment"]
  TRANS --> META["Attach lineage, owner, version, provisional label"]
  META --> ASSESS{"Assess output content/risk"}
  ASSESS -- "Insufficient" --> HOLD["Restrict access, require review"]
  ASSESS -- "Passed" --> POLICY["Attach approved label, purpose, permissions, retention"]
  POLICY --> OUT{"Recipient/action/destination allowed?"}
  OUT -- "No" --> DENY
  OUT -- "Yes" --> SERVE["Serve minimal data / controlled share"]
  SERVE --> AUDIT["Audit metadata, no raw payloads"]
  POLICY --> LIFE["Track source edits/deletions and derived copies"]
```

When source metadata is missing, policy engines fail, outputs are uninspected, or parsers fail, never default to public. Take the **deny/review** branch per policy while giving workflows a path to remediate metadata and handle errors.

### Action Control Model

| Action | Conditions to Evaluate |
| --- | --- |
| `derive` | Source read access, purpose, approved transformation, scope limits |
| `read` | Output label, subject, tenant, job relationship, purpose |
| `download` | Explicit download rights, file scope, label, endpoint policy |
| `share` | Recipient, sharing purpose, output safeguards, trust boundaries |
| `index` | Is indexing/search allowed from this source? How do chunks inherit policy? |
| `train` | May derived datasets be used for training, under what conditions? |
| `update` | Can derivations be recomputed; who may alter data/scores? |
| `delete` | Obligations, lineage, copies, execution rights, and evidence |
| `restore` | Prevent reopening permissions or resurrecting restricted/deleted data against policy |

Authorization to view a `masked` output does not imply rights to read raw sources; ETL job permissions must never leak to end-user UIs.

## 10. Inventory Template for Derived Data

Treat every governable derivation as a **data asset** with its own ID linked to multiple sources (if applicable). Keep real personal info out of governance records.

| Field | What to Store | Rationale |
| --- | --- | --- |
| `derived_asset_id` | Stable output ID | Target for permissions, deletion, and sharing |
| `source_asset_refs` | Sources and corresponding versions | Trace origin and blast radius on changes |
| `transformation_ref` | Job/model/code/prompt/config version | Reproduce or verify outcomes |
| `processing_activity_id` | Approved activity and purpose | Prevent arbitrary reuse purely on technical feasibility |
| `classification` and `status` | Output label and review state | Pick right policy; separate unapproved artifacts |
| `sensitive_features` | Source info categories remaining/inferred | Explain why output still needs protection |
| `tenant_scope` / `compartments` | Authorized subject scope | Prevent cross-tenant or cross-project leaks |
| `recipients` / `egress_points` | Who receives outputs and via what path | Track data leaving systems |
| `retention_policy_ref` | Output-specific retention policy | Match purpose rather than blindly copying source TTL |
| `source_change_behavior` | Rebuild/invalidate/delete/review | Handle source edits or revoked permissions |
| `copies` / `processors` | Caches, indexes, backups, vendors | Complete lifecycle coverage |
| `owner` / `evidence_ref` | Decision-maker and evidence | Accountability for label changes |

### YAML Example

The following is **synthetic educational metadata**, not a standard config for IAM, DLP, OPA, or a specific data catalog product:

```yaml
derived_asset_id: DER-CASE-SUMMARY-001
name: authorized-support-case-summary
asset_type: ai_generated_summary
owner_team: support-platform
environment: production

processing:
  activity_id: ACT-CASE-RESOLUTION
  purpose: assist_assigned_case_agent
  prohibited_reuses:
    - general_model_training
    - unrelated_marketing

lineage:
  source_assets:
    - asset_id: SUPPORT-TICKET
      source_field_groups: [case_text, case_status]
    - asset_id: SUPPORT-ATTACHMENT
      source_field_groups: [approved_excerpts]
  transformation:
    type: summarize
    pipeline_ref: support-summary-pipeline
    pipeline_version: v3
    model_ref: approved-model-reference
    prompt_template_ref: approved-summary-template
  source_version_tracking: required

classification:
  provisional_level: RESTRICTED
  approved_output_level: null
  review_status: REVIEW_REQUIRED
  possible_sensitive_content: [identity_data, account_context]
  declassification_requires_approval: true

access:
  tenant_isolation: true
  case_assignment_required: true
  permitted_actions: [read_authorized, correct, delete_per_policy]
  original_document_export: forbidden
  egress_destinations: [approved-support-ui]

lifecycle:
  output_retention_policy_ref: SUPPORT-SUMMARY-RETENTION
  invalidate_on_source_permission_change: true
  refresh_on_source_update: true
  delete_when_source_deleted_if_required_by_policy: true
  derived_copies: [search_cache, ai_output_store, backup_per_policy]
  processor_deletion_ref: PROVIDER-DELETION-REVIEW-PENDING

controls:
  raw_prompt_logging: false
  source_payload_in_audit: false
  test_data_policy: synthetic_preferred

review:
  privacy_owner_role: data-governance
  decision: PENDING
  evidence_ref: null
```

**Proper interpretation:** `approved_output_level: null` and `REVIEW_REQUIRED` indicate the output **is not yet approved for label downgrade or broad sharing**. `raw_prompt_logging: false` states an intended control requiring verification via configs and tests—it does not prove the provider logs nothing. `delete_when_source_deleted_if_required_by_policy` must be implemented per applicable laws/policies; do not assume deletion executes instantaneously in every backup or trained model.

## 11. Pseudocode Protecting Derivation Pipelines

```python
# Pseudocode illustrating concepts, not production implementation.
def create_derived_asset(subject, sources, transformation, activity_id):
    activity = activity_registry.get_approved(activity_id)
    if activity is None:
        return deny("ACTIVITY_NOT_APPROVED")

    metadata = data_catalog.load_authoritative(sources)
    if not metadata or any(x.classification_status != "CLASSIFIED" for x in metadata):
        return review("SOURCE_CLASSIFICATION_REQUIRED")

    if not access_policy.may_derive(
        subject=subject,
        sources=metadata,
        transformation=transformation,
        purpose=activity.purpose,
    ):
        return deny("DERIVATION_NOT_ALLOWED")

    minimal_inputs = select_allowed_fields(sources, activity, transformation)
    output = controlled_transform(minimal_inputs, transformation)

    output_metadata = build_lineage(
        sources=metadata,
        activity=activity,
        transformation_version=transformation.version,
    )
    # Conservative initial label: not released until output is reviewed.
    output_metadata.review_status = "REVIEW_REQUIRED"
    output_metadata.restrictions = combine_source_restrictions(metadata)

    data_catalog.register(output, output_metadata)
    return restricted_handle(output_metadata.derived_asset_id)


def release_derived_asset(subject, asset_id, action, destination):
    asset = data_catalog.load_authoritative(asset_id)

    if asset is None or asset.review_status != "APPROVED":
        return deny("OUTPUT_NOT_APPROVED")

    if not access_policy.may_release(subject, asset, action, destination):
        return deny("OUTPUT_EGRESS_NOT_ALLOWED")

    return deliver_minimal_approved_view(asset, destination)
```

This is pseudocode: `combine_source_restrictions` does not simply take the highest label. It must combine non-comparable constraints such as tenants, compartments, purposes, sharing bans, relationship checks, and destination conditions. Real systems also need transactions, error handling across data stores and catalogs, idempotency, cache invalidation, mid-flight permission changes, and revocation of unapproved assets.

## 12. Derived Data in ETL/ELT, BI, and Feature Pipelines

ETL/ELT pipelines generate new datasets via extraction, normalization, joins, and aggregation. Risk lies not only in the final warehouse, but across **every intermediate tier**:

```text
Operational DB
    -> Extract / CDC / staging
    -> Clean / Join / Enrich
    -> Curated dataset
    -> Aggregation / BI export
    -> Cache / download / report
```

At every tier, know:

- **Who can read** source data and create derived datasets?
- **Which fields move?** Must staging retain identifier columns?
- **Can new user groups** view the output?
- **What are retention caps** across staging, warehouses, exports, and intermediate tables?
- **Do sources and outputs synchronize** on edits, deletions, or permission shifts?
- **How is data quality verified** to prevent joining wrong people, misaligning timestamps, or mixing tenants?

### Feature Data for ML Models

A `feature` like 30-day transaction count or service usage frequency can constitute personal derived data. It requires an owner, purpose, label, retention, and authorization—not merely treatment as a harmless number.

When feature stores serve multiple models, prevent **an extraction approved for fraud detection** from automatically serving unrelated models or purposes. Access control should combine `model_use_case`, `processing_activity`, environment, and authorized subject groups.

### Data Quality Is Also Protection

A faulty JOIN key can merge two individuals' records; a pipeline computing `risk_score` on stale inputs can produce wrong decisions. Derived data must test **integrity and provenance** alongside confidentiality:

- Join on verified keys, never fuzzy name matching without justification.
- Check duplicates, nulls, schemas, timezones, units, and source versions.
- Define acceptable staleness and fallback behavior when sources fail or lag.
- Support correcting/rebuilding derivations when source records are edited.
- Audit changes to transformations/models without logging raw identity data broadly.

## 13. Unstructured Derived Data and AI/RAG

For documents, images, audio, or chats, a single pipeline can spawn multiple sensitive derivations:

| Derivation | Examples | Key Controls |
| --- | --- | --- |
| OCR/ASR transcripts | ID scans, customer support audio | Labels, permissions, and retention matching extracted content |
| Document chunks | Contract or ticket passages | Attach `source_id`, `tenant_id`, version, permissions, and purpose |
| Embeddings | Chunk vectors | Restrict querying, isolate by permission/tenant; assess inference |
| Search snippets | Short excerpts shown in search results | Never expose sensitive titles/snippets without authorization |
| Summaries | Model-generated summaries | Evaluate remaining and inferred info; avoid treating as source of truth |
| Model/tool outputs | Answers, JSON extracts, recommendations | Validate schemas, accuracy, impact, and log/cache persistence |
| Conversation caches | Reused prompts/answers | Scope by user/case/permission, TTL, and invalidation |
| Training/eval datasets | Curated sample documents | Dedicated purpose, legal conditions, checks for personal info/secrets |

### RAG: Filter Permissions Before Using Data

A safe flow typically includes:

1. Authenticate the requester and determine documents/chunks **authorized for retrieval** by tenant, role, record relationship, and purpose.
2. Filter during retrieval and verify permissions against authoritative metadata before placing chunks into context.
3. Never feed out-of-scope chunks to the model and rely on prompts saying "do not disclose."
4. Check answer contents and citations; source file download paths still need separate authorization.
5. Restrict persistence of prompts, outputs, traces, and caches; bind lineage to sources and handle source edits/deletions.
6. Assess provider terms: usage for training/service improvement, subprocessors, processing regions, and retention.

**Embeddings are not automatically anonymous data.** Vectors may not read like plaintext, yet still carry inference, membership, or reconstruction risks under certain conditions. Evaluate specific designs—never claim every embedding allows full text recovery, nor assume every embedding is safe to publish.

### Model-Generated Derivations Can Be Wrong

An AI summary can misattribute an action to a customer; a score can reflect missing data or bias. When outputs drive high-impact decisions, identify the source of truth, evaluate reliability, establish human review workflows, and support corrections. Never let unverified summaries replace confirmed transaction records.

## 14. Governing Sharing Rights and Egress Points for Derived Data

Derived data is often created **to make sharing easier**, which is precisely when trust boundaries shift. Evaluate recipients and actions, not labels alone.

| Egress Point | Questions to Ask | Typical Controls |
| --- | --- | --- |
| API returning summaries | Does caller have rights to source docs or approved outputs? | Resource/tenant/purpose authz, field allowlists |
| BI dashboards | Are cohorts too small; can filters expose individuals? | Release thresholds, aggregate metrics, filter caps |
| CSV/PDF exports | Do exports carry sensitive metadata or text layers? | Redaction tests, dedicated export rights, scope, auditing |
| Search snippets | Could titles/excerpts leak restricted data? | Permission filtering prior to returning results |
| AI prompts/APIs | Does vendor get raw chunks/prompts or minimal excerpts? | Egress review, minimization, vendor controls |
| Events/webhooks | Do transformed payloads carry unneeded columns or IDs? | Schema allowlists, contract tests, destination policies |
| Logs/monitoring | Are derivations copied into traces, debug logs, or exceptions? | Source sanitization, restricted access, retention |
| Backups/restores | Can derived data reappear after deletion? | Backup policies and post-restore permission/deletion handling |

**Encryption in transit** never compensates for sharing with the wrong party or beyond purpose. **Permission to view originals** does not grant exporting derivations to external partners. **Permission to view masked copies** does not grant downloading raw sources.

When creating redacted copies for publication, record `approved_output_version` and verification evidence **for that exact version**; modifying a PDF page, summary model, or record set can invalidate prior approval.

## 15. Retention: Derived Data Has Its Own Lifecycle Yet Depends on Sources

Derived data is both a **new asset with potentially distinct purposes/retention** and source-dependent. There is no universal rule that "deleting source always deletes every derivation immediately" or "derivations live forever." Evaluate policies, obligations, and real informational dependencies.

Three common patterns:

1. **Derivations serving only the source:** temporary OCR copies, thumbnails, or caches for a ticket; when the ticket reaches end-of-purpose without remaining obligations, handle them under closure policies.
2. **Derivations with an independent permitted purpose:** aggregate reports or minimal justified evidence; may carry separate retention and conditions, provided scope and risk are justified.
3. **Inseparable derivations:** trained models, released reports, periodic backups, or user-downloaded files; assess retrievability, technical constraints, and applicable obligations without promising "instant deletion" where unverifiable.

Records should include `source_change_behavior` covering at least:

| Source Event | Actions to Evaluate for Derivations |
| --- | --- |
| Fixing inaccurate data | Recompute/reindex; prevent stale summaries/features acting as truth |
| Raising sensitivity label | Restrict permissions, invalidate caches, review shared copies |
| Revoking user permissions | Stop serving chunks/snippets/cached outputs to revoked users |
| Changing purpose or processor | Re-review scope of generating and sharing derived artifacts |
| Policy/request deletion | Identify remaining relevant derivations, required deletions/restrictions, and evidence |
| Output retention expires | Delete or handle outputs and copies per separate policy |
| Restoring from backup | Reapply latest deletion/restriction states and consistency |
| Changing model/pipeline | Recompute/re-evaluate output quality, labels, and scope |

### Illustrative Deletion Flow Graph

```mermaid
flowchart TD
  A["Request to edit/delete source asset"] --> B["Look up lineage and related purposes"]
  B --> C["Check retention obligations, exceptions, permissions"]
  C --> D["Build list of affected derivations"]
  D --> E["OCR / transcripts / summaries"]
  D --> F["Chunks / embeddings / indexes / caches"]
  D --> G["Reports / features / exports"]
  D --> H["Processors / subprocessors / backups"]
  E --> I["Delete / restrict / recompute per policy"]
  F --> I
  G --> I
  H --> I
  I --> J["Verify effectiveness and record completion scope"]
```

**Never arbitrarily delete records tied to active business relationships** if doing so corrupts transaction integrity or mandatory evidence. Equally, never keep all derivations indefinitely simply because they "might come in handy." Have data owners and privacy/legal resolve conflicts across purposes, obligations, and technical feasibility.

### Backups and Trained Models

Backups may not support immediate selective per-record erasure; procedures must define retention, access limits, periodic expiration, and post-restore handling.

For models trained on data subject to deletion, never assume **deleting the training set automatically removes all influence of that data from the model**. Assess the model, data pipeline, memorization/extraction risks, retraining or unlearning options where feasible, and specific requirements. Never claim one universal perfect erasure mechanism exists for all models.

## 16. Logs, Copies, Test Environments, and Processors

These are four places derived data routinely slips out of inventory:

### Logs and Traces

Pipelines may log raw inputs/outputs while debugging—e.g., parsers printing full PDF text, model clients logging prompts and responses, or BI jobs logging sample rows. These values can carry identifiers, secrets, or financial info.

Design **allowlisted log schemas**: job ID, asset ID, transformation version, record counts, timestamps, status, error codes, and policy decisions. Never log raw files, tokens, or full prompts/responses just for easier debugging. Verify logging **at the source before shipping** to collectors rather than merely masking in monitoring UIs.

### Backups, Snapshots, and Caches

Derivations can live in caches, object storage, snapshots, warehouses, or backups separate from primary stores. Each store has distinct permissions, TTLs, retention, and recovery behavior. In particular, avoid serving user A's cached RAG/summary answers to user B by keying caches solely on the question text.

### Tests and Synthetic Data

Prefer **synthetic data** with accurate schemas and invariants to test ETL, OCR, mappings, model outputs, and deletion. Copying production and merely hashing emails can preserve rare transaction histories, locations, timestamps, and linkable relationships that still identify individuals.

When real-derived test sets are needed, assess purpose and risk **post-transformation**, mapping-table permissions, retention, logs, backups, and vendor recipients.

### Processors, Subprocessors, and External Services

An OCR or AI vendor receiving data to produce derivations may act as a **processor** in a specific activity when processing on a controller's behalf, depending on actual roles and applicable regulations. Record recipients, input/output types, purpose, processing region, subprocessors, retention, support access, own-purpose usage, and return/deletion mechanisms.

A vendor holding security certifications does not prove every data flow is permitted or free of logging/training; verify contracts, settings, and evidence for **the exact activity under review**.

## 17. Testing Accuracy and Protection for Derived Data

Testing derived data goes beyond comparing input and output values. Verify **security, privacy, accuracy, lineage, and lifecycle**.

| Scenario | Expected Result |
| --- | --- |
| OCR of scanned file containing ID number | OCR text recognized as linkable data; never auto-labeled `PUBLIC` |
| Short model summary mentions name and health condition | Summary still evaluated as sensitive per actual content |
| JOIN of user IDs with transaction history | Assess linkage/re-identification risk; attach multi-source lineage |
| Aggregate report for a single-person cohort | Blocked from automatic release; review small-group and differencing risks |
| PDF covering document number with a rectangle | Redaction test detects remaining text layer/metadata |
| Unassigned agent matches relevant chunk via vector search | Chunk excluded from prompt and omitted from snippets/citations |
| User with `read_masked` calls API to download OCR/raw source | **DENY** due to lacking action permission |
| Same role in another tenant views detailed report | **DENY** or allow only approved aggregate view |
| Source lacks label or parser fails | `REVIEW_REQUIRED`; output never released automatically |
| ETL logs capture raw IDs/tokens inside exceptions | Sanitizer/test detects and blocks leakage to monitoring |
| Source relabeled from `INTERNAL` to `RESTRICTED` | Policies, caches, and egress points for derivations are re-evaluated |
| Source corrected while dashboard shows stale value | Data quality/lineage flags staleness and updates or alerts |
| Source deleted while OCR/search index remains queryable | Lifecycle test detects drift and remediates related artifacts |
| Backup restores restricted data | Reapplies permissions and restriction states post-restore |
| Shared RAG cache across two customers | No cross-customer answers served due to tenant/user scoping |
| Using derived dataset for out-of-purpose training | **DENY/REVIEW** per permissions and approved activities |
| New processor receives derived data before review | Egress blocked until controls are finalized |
| Verified redacted copy cleared for sharing | **ALLOW** for exact version, recipient, and purpose |

Testing requires both **allowed paths** and **denied paths**. Blocking every report cuts leaks yet fails business purposes; the goal is **right recipient, right output, right purpose, and right policy**.

### Useful Observability Metrics

- % of derived assets with `source_asset_refs`, version, owner, purpose, and label.
- % of outputs reviewed before sharing more broadly than their sources.
- % of pipelines with contract tests enforcing allowed fields and tenant isolation.
- Count of OCR/summary/log snippets found holding unexpected sensitive data.
- Time to update/invalidate derivations after source edits or permission revocations.
- % of deletion/correction requests with confirmed handling across derivations and exceptions.
- % of search/RAG chunks carrying provenance and enforcing permissions.
- % of reports/test datasets with re-identification risk assessments.

Metrics highlight gaps; they do not replace content reviews or prove legal compliance.

## 18. Process for Creating and Approving a Derived Asset

```text
1. Identify approved activity and purpose
2. List sources, owners, labels, permissions, tenants, and usage conditions
3. Define required fields, transformations, models/jobs, and target output
4. Analyze new disclosure/inference risks and planned egress points
5. Design lineage, provisional labels, permissions, logs, caches, retention, and deletion
6. Implement in controlled environment; test with appropriate synthetic data
7. Review outputs, re-identification risks, and any relabeling requests
8. Approve exact version, recipients, purpose, and technical conditions
9. Monitor schema/source/model drift; re-assess affected segments
10. Handle end-of-life, permission revocations, edits/deletions, backups, and vendor copies
```

An approval decision should capture **`approved_asset_id`, `output_version`, `purpose`, `allowed_recipients`, `conditions`, `reviewer`, and `evidence_ref`** or equivalent fields. When outputs are regenerated from new models/prompts, prior approvals do not automatically cover content-altered outputs.

## 19. Common Design Pitfalls

1. **Treating all derivations as "sanitized":** OCR, summaries, vectors, and scores can retain or invent sensitive info.
2. **Automatically downgrading labels post-transformation:** changing formats or counting rows does not prove anonymity.
3. **Using highest label as the sole decision:** ignores tenants, purposes, case permissions, cross-source constraints, and inferences.
4. **Omitting lineage:** leaves teams unable to update or delete derivations when sources change.
5. **Enforcing permissions only in UIs:** APIs, caches, search snippets, downloads, and vendor calls still leak content.
6. **Redacting without stripping text layers/metadata:** shared copies allow recovering hidden text.
7. **Over-relying on hashing:** low-entropy identifiers or remaining mapping tables keep data re-identifiable.
8. **Small-cohort aggregate reports:** filters and differencing queries expose individuals.
9. **Confusing outputs with sources of truth:** stale summaries/features used as authoritative transaction records.
10. **Lacking purpose limitation:** derived datasets built for support get reused for marketing or AI training.
11. **Ignoring intermediate artifacts:** temp files, staging, logs, queues, snapshots, and tests retain differing copies.
12. **Equating source deletion with full deletion:** failing to verify caches, indexes, vendors, backups, and models.
13. **Keeping derivations forever:** omitting retention because "it's decoupled from source," while still describing individuals.
14. **Assuming model outputs are fully explainable:** track versions, provenance, non-determinism, and error rates.
15. **Changing labels without updating enforcement:** caches, exports, search, and downstream sets keep running on stale metadata.

## 20. Comprehensive Practice Exercise

A company operates a customer support portal, an e-commerce app, a BI platform, and a RAG assistant. These sources and derivations exist:

- **A — `identity_scan.pdf`:** ID image uploaded by customers when requesting contract edits.
- **B — `identity_ocr_text`:** OCR text extracted from A, holding names and document numbers.
- **C — `verification_flag`:** verified status generated after an authorized agent finishes matching.
- **D — `ticket_summary`:** AI summary generated from chats and partial attachments, potentially holding personal names.
- **E — `rag_chunks` and `rag_embeddings`:** ticket index currently lacking permission/tenant metadata.
- **F — `weekly_support_dashboard`:** weekly ticket counts filterable by customer ID and status.
- **G — `analytics_feature_customer`:** features combining transaction counts, ticket counts, and behavioral info.
- **H — `etl_debug_log`:** logs holding sample rows and raw OCR text when pipelines fail.

Product wants to share **C** with a partner to finish workflows, give support agents **D** and **E**, use **F** for reporting, and feed **G** into a new marketing model. They also propose deleting A after completion without knowing whether B/D/E/H persist.

### Tasks

1. Record sources, transformations, purposes, and data categories for B–H; distinguish copies from derivations.
2. Assign **provisional** protection labels and state conditions required to consider less sensitive outputs.
3. Propose field minimization for sharing C; separate read/export permissions for D and E.
4. Explain re-identification risks in F/G and why G cannot enter marketing simply because it is already a feature.
5. Design an edit/deletion graph for A covering affected derivations, including providers, logs, indexes, and backups.
6. Write two positive tests and at least four negative tests alongside approval evidence.

### Suggested Solution

| Asset | Derivation Assessment | Priority Controls |
| --- | --- | --- |
| **B — OCR** | Nearly preserves source identifiers in more searchable form | Labels and permissions matching A; restrict processors, logs, retention |
| **C — Status** | Minimal-field output; still ties to a person/ticket | Send only request ID and status when purpose/recipient approved; review output label |
| **D — Summary** | May hold or infer personal data from tickets/attachments | Classify by content; case/tenant authorization; cache and source version controls |
| **E — Chunks/embeddings** | Derived from sensitive content; missing permission metadata is risky | Attach source, tenant, label, ACL, and version; block retrieval until fixed |
| **F — Dashboard** | Aggregated yet individual filters can re-identify | Restrict filters, small groups, and exportable fields; review prior to sharing |
| **G — Features** | Combines multiple sources and infers personal behavior | Separate activity/purpose, permission checks, profiling risks, legal conditions |
| **H — Debug log** | Derived copy capturing raw source, opening a new leak store | Stop raw logging, secure/remediate existing logs, separate retention and access |

**Two positive tests:** assigned agent reads D for the right ticket once labels/permissions exist; approved partner receives C containing only minimal request ID and status. **Four negative tests:** cross-tenant retrieval from E; masked-view user downloading raw A or B; pipeline writing OCR text to H; training marketing model with G without purpose review; F returning single-person cohort counts outside release policy.

Upon deleting A, identify **B, D, E, H**, plus caches, OCR/AI processors, backups, and related exports. **C** may carry independent retention purposes/obligations requiring separate evaluation—neither delete nor keep forever by default. When data is deleted or corrected, lineage enables addressing affected artifacts and verifying outcomes.

## Key Takeaways

**Derived data is not automatically safer than source data.** Extraction, combination, aggregation, or inference can retain, expose, or synthesize sensitive information. For sound governance, every derivation needs **provenance/lineage, purpose, owner, evaluated label, action- and recipient-based authorization, data minimization, retention, edit/deletion paths, and evidence**. Policies must span end-to-end from sources through ETL/BI, OCR, summaries, embeddings, RAG, logs, caches, backups, test data, and processors rather than stopping at the initial file or table.
