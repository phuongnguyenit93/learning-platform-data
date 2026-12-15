# Test label propagation – Testing data classification label propagation across systems

**Test label propagation** is the verification activity ensuring that **data classification labels and data-bound constraints** are accurately identified, preserved, combined, transformed, or re-evaluated as data moves across **tables/columns/records, queries and JOINs, ETL, CDC, events, APIs, file exports, caches, search indexes, AI tools, logs, backups, and test environments**. The goal is not "every place has a label field," but rather proving that **every output and copy carries a trustworthy classification decision**, label-driven controls are enforced, and unlabeled cases are not broadly shared by default.

For example, the column **customer.contactEmail** is classified as CONTACT/CONFIDENTIAL at the source. A service generating an order-status JSON payload does not need the email and must **exclude email from the response**, yet an **ORDER_UPDATED** event using the full entity could carry the email onto the broker. Next, the analytics warehouse ingests CDC, the search index holds `customerRef`, error traces log raw bodies, and backups can restore older values. A test checking only labels on the PostgreSQL schema may PASS while **real data has already traveled through paths lacking matching classification or authorization**.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Testing** chapter, this lesson places label testing inside the lifecycle of **data inventory, classification, data minimization, masking/redaction, purpose binding, access control, retention, deletion, log/test-fixture protection, and third-party sharing**. Learners will construct a **data-flow graph, propagation policy, test oracle, synthetic fixtures, automated tests, and audit evidence** to answer: where is data classified, under which transformations do labels remain accurate, is the recipient authorized to process it, and how is drift detected?

> **Principle:** **A label is not an authorization grant.** An output labeled CONFIDENTIAL that is still emitted to a public webhook is wrong; an output missing its label because metadata was dropped does not automatically become PUBLIC. Testing must cover **classification decisions, runtime enforcement, consumer purpose, provenance, and copy lifecycle** along every permitted data path.

## 1. What is label propagation?

A **label** can describe many properties: **data category, confidentiality/sensitivity level, handling restrictions, purpose limitations, tenant/owner binding, retention class, residency**, or **source-of-truth provenance**. **Propagation** is the preservation and proper handling of those attributes when data is copied, transformed, or combined.

Example:

~~~text
Source:
  customer.contactEmail
    category = CONTACT
    sensitivity = CONFIDENTIAL
    purpose = CUSTOMER_SUPPORT
    tenant = tenant-A

Transform:
  SELECT customerRef, contactEmail FROM customer
  -> mapping to a support API message

Expected output:
  support.contactEmail
    retains category CONTACT and sensitivity CONFIDENTIAL
    retains approved use/recipient restrictions
    records source lineage and mapping version

Enforcement:
  only authorized support consumer can receive/read/export
  logs and public status endpoints do not contain contactEmail
~~~

If a system merely copies the text CONFIDENTIAL without understanding **purpose, recipient, and effective role**, it can still misdeliver data. Conversely, if IAM is enforced but the catalog does not track where fields traveled, retention/deletion or incident response becomes difficult to reconcile.

## 2. Why test propagation separately instead of only testing classification?

**Classification testing** verifies the correctness of an asset's label at a single point in time. **Propagation testing** verifies **transition edges between assets, transformations, output labels, effective permissions, and impacts on copies**.

| Isolated test | When can it PASS? | What is missing? |
| --- | --- | --- |
| DB column label | email is tagged CONFIDENTIAL | API/event may drop the label or emit email in a raw body. |
| Data catalog scan | 100% of tables have tags | Stored procedures, JSON paths, files, caches/backups may be unobserved. |
| API schema test | DTO declares only allowed fields | Runtime serializer/headers/errors may append metadata/raw data. |
| Kafka schema registry | Event schema has classification annotation | Broker retention, consumer topic ACLs, and DLQs may be wrong. |
| Warehouse lineage graph | Source → ETL → output has edges | Label combination/downgrade logic may be faulty. |
| IAM test | User is denied access to source table | User can still read a derived table/CSV that lost its label. |
| Masking test | Phone field returns "***" | Original value may remain in logs, mapping vault, or backups. |
| Deletion test | Source row has been deleted | Replica/search/vector index/replay still holds data with old labels. |

Therefore, the suite must **test nodes, edges, transformations, outputs, and policy enforcement**; do not treat coverage of one layer as an assurance for the remaining layers.

## 3. Label dimensions to distinguish

A system may use the word "label" for many kinds of metadata. Each dimension must be tested separately, avoiding a simple ENUM standing in for every constraint.

| Dimension | Example | Propagation test question |
| --- | --- | --- |
| **Data category** | CONTACT, IDENTITY, PAYMENT, LOCATION, FREE_TEXT | Is the data type still recognized after transformation? |
| **Sensitivity** | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Was it downgraded without a decision or lacking evidence? |
| **Purpose** | ORDER_FULFILLMENT, SUPPORT, ANALYTICS | Is the recipient using it for the approved purpose? |
| **Tenant/subject binding** | tenant-A, opaque customerRef | Does the output mix or lose ownership/tenant scope? |
| **Record class** | SUPPORT_TICKET, INVOICE, SECURITY_LOG | Does retention remain accurate after copy/join? |
| **Residency** | approved region policy ref | Do replicas, backups, and remote support comply? |
| **Restrictions** | NO_EXPORT, NEED_MASKING, HUMAN_REVIEW | Is the new action blocked or equivalently protected? |
| **Provenance** | sourceRef, version, lineage edge | Can source, transform, and decision be traced? |
| **Confidence/review state** | VERIFIED, INFERRED, UNKNOWN, STALE | When labels are missing or scan fails, does it fail safe? |

**Example labels are an illustrative model**, not a mandatory taxonomy for every organization. Actual configurations are defined by data owners and governance/security; retention or legal constraints cannot be inferred solely from sensitivity.

### Do not collapse purpose into the sensitivity label

Two fields both marked CONFIDENTIAL may have **different purpose restrictions**: `contactEmail` may be needed for support, while `internalRiskScore` is restricted to fraud review. Tests must distinguish **identical sensitivity level** from **different sharing permissions**.

## 4. Labeling scopes and propagation rules

| Scope | Example | Propagation risk |
| --- | --- | --- |
| **Organization/domain** | CRM data domain | Overbroad label masks more sensitive fields. |
| **Database/schema/table** | orders table | Mixed-sensitivity table cannot take an average label. |
| **Column/JSON path** | `profile.contacts[*].phone` | New nested schemas get overlooked. |
| **Row/record** | Ticket belonging to a restricted case | Row-specific context lost in UNION/JOIN. |
| **File/object** | `orders-export.csv`, `attachment.pdf` | Exported files lose schema labels. |
| **Dataset/batch** | Daily order metrics | Aggregate operations carry inference risk. |
| **Event/message/header** | `ORDER_SHIPPED` v2 | Schema label does not travel with payload/consumer ACL. |
| **API representation** | REST response/GraphQL selection/gRPC | Fields selected by audience without recording output label. |
| **Derived materialization** | Search/vector index, view | Output carries sensitive content/embeddings differing from source. |
| **Copy/restore point** | Snapshot, backup, CI artifact | Copies can restore raw values outside policy. |

### Protection floor for mixed assets

A file containing **99 INTERNAL fields and 1 RESTRICTED field** usually must be protected sufficiently for the most sensitive field readable by the recipient; labels are not averaged. However, **not all constraints form a linear hierarchy**: purpose, data region, hold, and tenant may be separate condition sets requiring **composition** or split outputs. Tests must apply approved rules rather than assuming `max(level)` suffices in every case.

## 5. Data-flow graph as the core unit of testing

The useful unit under test is **a data edge from source asset to output asset, with transformation and trust boundary**.

~~~text
Edge E:
  sourceAssetRef
  destinationAssetRef
  fieldMapping / transformationRef
  lineageType = COPY | PROJECT | JOIN | AGGREGATE | MASK | DERIVE
  producerVersion / consumerVersion
  owner / approvedPurpose / recipient / destinationRegion
  expectedLabelDecisionRef
  enforcementPolicyRef
  observedRuntimeEvidenceRef
~~~

### Illustrative diagram

~~~mermaid
flowchart TD
  A["SoR: customer and order fields"] --> B["Approved SQL projection"]
  A --> C["CDC connector"]
  B --> D["REST DTO / GraphQL / gRPC"]
  D --> E["Browser, mobile and partner recipient"]
  C --> F["Broker topic and DLQ/replay"]
  F --> G["Warehouse / materialized views"]
  G --> H["Aggregate reports / BI export"]
  A --> I["Backup / snapshot / QA clone"]
  D --> J["HTTP logs / APM"]
  F --> K["Consumer logs / vendor SaaS"]
  L["Classification registry + policy versions"] --> B
  L --> C
  L --> D
  L --> G
  L --> H
  M["Propagation tests and evidence"] --> B
  M --> C
  M --> D
  M --> F
  M --> I
  M --> J
  M --> K
~~~

**Every branch must be governed**, including branches designed not to carry data (such as metadata-only logs). Endpoint names or schema registries do not capture the entire data flow when exceptions, retries, or exports create additional copies.

## 6. Test oracle: who defines the expected label?

A test requires **an oracle independent of the propagation logic under test**. Taking the output label generated by the pipeline itself and comparing it against itself can let a test PASS when both are wrong.

### Reliable oracle sources

1. **Approved classification registry** with stable `fieldRef`, owner, source schema version, and label vocabulary version.
2. **Transformation contract** describing field mapping, semantics, allowed declassification, and intended audience.
3. **Policy decision** by action/recipient/purpose/tenant and current lifecycle state.
4. **Golden test cases** using synthetic data with labels/expected outputs reviewed by authorized owners.
5. **Independent inspection** of serialized payloads, database/query results, and observable artifacts.

### Example oracle

~~~yaml
expectedPropagation:
  caseRef: "SUPPORT_CONTACT_PROJECTION"
  sourceFieldRef: "customer.contactEmail@schema18"
  transformationRef: "SUPPORT_CONTACT_VIEW@3"
  outputFieldRef: "support.contactEmail@contract3"
  expectedCategories: [CONTACT, LINKABLE_IDENTIFIER]
  expectedSensitivity: CONFIDENTIAL
  expectedPurposeRef: CUSTOMER_SUPPORT
  requiredActionRef: READ_ASSIGNED_TICKET
  allowedRecipientRef: SUPPORT_AGENT_SCOPED
  prohibitedRecipientRefs: [PUBLIC_WEB, MERCHANT_STATUS_WEBHOOK]
  evidenceRef: classification-policy-decision-opaque-24
~~~

**An oracle is not just metadata `expectedLabel=CONFIDENTIAL`.** If the field remains in a public webhook, the test must FAIL even if metadata is complete.

## 7. Distinguishing propagate, reclassify, and declassify

| Action | Meaning | Proof required |
| --- | --- | --- |
| **Propagate** | Retain labels/constraints matching source and transform | Lineage, field mapping, policy preserved. |
| **Compose** | Combine from multiple sources/attributes | Rules match data categories, purpose, label floor, joins. |
| **Reclassify** | Re-evaluate output because content or context changed | Data owner/policy, content evidence, output semantics. |
| **Declassify** | Lower restrictions under an approved decision | Justification, privacy/inference assessment, approvals, and transform proof. |
| **Restrict** | Add limits due to recipient, record, hold, or purpose | Effective enforcement and accurate scope. |
| **Drop** | Do not create/transmit unneeded fields | Verify serialization/logs/cache/exports; avoid hidden copies. |

### Do not let transforms unilaterally downgrade labels

A function named `maskEmail()` does not automatically turn CONFIDENTIAL into PUBLIC. If the output remains a **stable pseudonym, address suffix, device ID, or linkable hash**, it may still be sensitive. Declassification tests require **transformation-specific approval and data risk evidence**, not an `if masked then PUBLIC` rule.

## 8. Copy/projection rules: preserve accurate labels and emit only needed fields

**1:1 Copy** typically preserves source categories/sensitivity and restrictions, though the destination may apply its own recipient/region/retention conditions. **Projection** selects only a subset and must verify that excluded fields **truly do not pass through**.

### Example input

~~~json
{
  "orderRef": "order-test-a-001",
  "status": "SHIPPED",
  "customerEmail": "synthetic@example.invalid",
  "identityDocumentRef": "doc-test-opaque-5",
  "internalRiskScore": 82
}
~~~

### Expected status response

~~~json
{
  "orderRef": "order-test-a-001",
  "status": "SHIPPED"
}
~~~

If a test checks only that the **response `orderRef` has a label** without asserting **forbidden fields are absent**, it may miss oversharing. Check **root + nested JSON paths, headers, errors, export variants, and downstream caches**.

### The source retains its label

Just because a DTO omits `identityDocumentRef` does not remove the classification from the source table; other systems may read or back up the original data. The output has its own data footprint, while **lineage must remain sufficient to govern rectification, deletion, and restoration**.

## 9. Combining labels in JOIN/UNION and creating inferred attributes

A JOIN can increase linkability even when each input table holds only low-sensitivity identifiers.

| Transformation | Example | Mandatory test |
| --- | --- | --- |
| **JOIN** | `customerRef` + `deviceRef` + `orderLocation` | Classify output by linkability, inferred attributes, and scope. |
| **UNION** | Combine customer exports from multiple tenants | Do not lose tenant/owner binding; valid export action. |
| **GROUP BY** | Count by location/day | Assess small groups/inference, output contract. |
| **WINDOW** | Top purchase behavior ranking | Ranking may reveal an inferred profile. |
| **ENRICH** | Add device fingerprint or fraud score | New category/recipient/purpose restrictions. |
| **MERGE** | Consolidate identities from CRM and billing | Mapping/multi-source retention and authorized joins. |
| **UNNEST** | JSON arrays into rows | Do not drop nested field labels or flip owner context. |
| **HASH/ENCODE** | Email hashed for matching | Linkability persists; does not auto-declassify. |

### "max(source levels)" is only part of the answer

For hierarchical confidentiality levels, policy may use a **least upper bound/protection floor**. However, a JOIN can create a **sensitive inferred attribute** not present in the source as an explicit field, so tests must examine **semantics** rather than merely computing `max`. **Purpose/tenant/region constraints** also cannot be combined via arithmetic `max`.

## 10. Aggregation and masking: downgrade tests require independent review

Aggregation typically reduces granularity, yet small groups, repeated queries, or unique combinations can still infer personal data. Masking may hide one field while leaving the raw value in another output.

### Four distinct tests

1. **Transformation correctness:** do masked/aggregated fields match the contract?
2. **Residual data risk:** are there raw PII, quasi-IDs, stable tokens, rare groups, or inference paths?
3. **Declassification authorization:** have data owner/privacy reviewers approved the downgrade for the specific use case/recipient?
4. **Runtime enforcement:** do outputs, historical copies, exports, and logs apply the new effective label/permissions?

### Example

~~~text
Input:
  1 payment row + exact timestamp + district + product = CONFIDENTIAL

Proposed output:
  one-row district/day aggregate with count = 1

Do not automatically:
  label = PUBLIC because output has only count

Review:
  minimum group size and differencing risk (context-specific)
  auxiliary data held by consumer
  query budget, row filters, output disclosure and purpose
~~~

No universal group threshold automatically proves anonymity or satisfies legal requirements everywhere; tests must rely on **policy, threat model, and recipient**.

## 11. Unknown, missing, conflicting, and stale labels

In distributed systems, missing labels can stem from **schema evolution, catalog lag, unrecognized parsers, failing producers, registry outages, or old event versions**. Tests must distinguish **UNKNOWN** from **PUBLIC**, and distinguish **conflicting labels** from **approved declassification**.

| State | Example | Expected test outcome |
| --- | --- | --- |
| **KNOWN_VERIFIED** | Field identity and category reviewed per schema version | Allow propagation per policy. |
| **INFERRED_UNVERIFIED** | Detector guesses phone via pattern | Review and keep conservative protection floor. |
| **UNKNOWN_SOURCE** | Vendor blob lacking provenance | Quarantine/restrict, not public. |
| **UNKNOWN_FIELD** | New JSON path | Block unapproved egress, open review. |
| **MISSING_LABEL** | Serializer drops `labelRef` | Do not assume low-risk data; fail test. |
| **STALE_VERSION** | Producer schema v4, registry v3 | Do not auto-approve field drift. |
| **CONFLICT** | Source RESTRICTED, sink claims PUBLIC | Detect downgrade lacking decision. |
| **REGISTRY_UNAVAILABLE** | API cannot query catalog | Safe fallback per policy, no fail-open. |
| **REVIEW_EXPIRED** | Approval expired for new purpose | Revalidate before recipient sharing. |

### Action-specific fail-safe behavior

**Fail-safe** does not necessarily halt every workload: **internal processing within a protected zone** may continue while blocking **external publication, public export, or high-risk actions**. Never default labels to PUBLIC when the catalog fails simply to preserve availability.

### Conflict resolution test

If two sources have differing policies, tests must require an **approved composition policy**. For example, joining a `SUPPORT_ONLY` field with `ANALYTICS_ONLY` data may have **no mutually permitted purpose**, rather than arbitrarily picking one of the two labels.

## 12. Stable field identity and schema evolution

If a label is attached only to the string **`customer.email`**, renaming it to **`customer.primaryContact`** can break the mapping. **Stable `fieldRef`s and versioned schema contracts** enable tests to detect renames/moves/aliases without accidentally downgrading labels.

### Schema change matrix

| Change | Propagation test check |
| --- | --- |
| **ADD field** | New field defaults to unapproved, excluded from external contracts. |
| **RENAME** | Stable `fieldRef`/alias mapping retains accurate categories/controls. |
| **DROP** | Absent from new outputs; historical copies remain protected. |
| **TYPE CHANGE** | Does semantic category still fit? Any format-dependent parser behavior? |
| **NEST PATH** | `contactEmail` moved into `profile.contacts[0]` | JSON path policy catches the element. |
| **SPLIT** | `address` split into `street/region/postcode` | Sensitivity/precision/recipient evaluated per field. |
| **MERGE** | `firstName` + `lastName` into `displayName` | Output category reflects combined content. |
| **DERIVED** | `supportText` → `sentimentScore` | Inferred profile requires new classification. |
| **ALIAS/DEPRECATED** | Event v1/v2 running in parallel | Old version does not retain raw fields outside purpose. |

### Schema compatibility is not privacy compatibility

Adding an optional field in Protobuf/JSON may not break clients, yet can introduce a **new data disclosure** if a serializer emits it automatically. Label propagation tests must check **exact serialized paths** per audience/version, including legacy paths.

## 13. Column metadata propagation in databases

Labels may exist in a **data catalog or schema comments/custom metadata**, yet databases do not automatically carry source column labels onto **views, computed columns, temp tables, or exports** without dedicated integration. Tests must account for each engine's and tool's capabilities.

### SQL example: selecting only needed fields

~~~sql
-- Assumes the query runs within tenant scope and an authorized role.
SELECT
    o.order_ref,
    o.status,
    o.updated_at
FROM orders AS o
WHERE o.tenant_ref = :trusted_tenant_ref
  AND o.customer_ref = :trusted_customer_ref
ORDER BY o.updated_at DESC, o.order_ref DESC
LIMIT :approved_limit;
~~~

The expected derived representation carries only **ORDER_STATUS, LINKABLE_IDENTIFIER, and OPERATIONAL_TIMESTAMP** per contract; **resource/tenant authorization** must still be evaluated rather than assigning PUBLIC because email was omitted.

### SQL: combining data via JOIN

~~~sql
SELECT
    o.order_ref,
    o.status,
    c.contact_email
FROM orders AS o
JOIN customer_profile AS c
  ON c.tenant_ref = o.tenant_ref
 AND c.customer_ref = o.customer_ref
WHERE o.tenant_ref = :trusted_tenant_ref;
~~~

The result contains **CONTACT** and may combine two datasets with business-purpose restrictions. **Do not take the label of `orders` and assign it to the entire result**, ignoring `contact_email`'s label.

### Unit tests for metadata mapping

Test **accurate column lineage, computed expression dependencies, temp/materialized view refreshes, and output policies**. Database privileges such as GRANT/RLS are not replaced by field labels, and labels do not grant or block SELECT on their own.

## 14. Row-level, tenant-level, and purpose propagation

A row can carry **`tenantRef`, `subjectRef`, `legalHoldRef`, `restrictionState`** context. After UNION/aggregation or streaming, this context can be lost while the data remains linkable.

### Scenario

~~~text
Input:
  tenant-A: ticket-1, label=CONFIDENTIAL, purpose=SUPPORT
  tenant-B: ticket-2, label=CONFIDENTIAL, purpose=FRAUD_REVIEW

Unsafe transform:
  UNION rows into one shared table without tenant_ref/purpose binding

Expected:
  retain row-specific scope or separate purpose-specific outputs
  deny access to B for actor A; do not rely on table label alone
~~~

### Authorization testing is indispensable

Label provenance may be right while **SQL RLS policies or application filters** are bypassed by DB owners/admins, connection pool session state, service accounts, or `SECURITY DEFINER` paths. Tests must run across **actor identities with varying privileges**, including negative cases, rather than checking metadata tags alone.

### Data subject lifecycle

Corrections/deletions/restrictions applying to a **record class and current decision** can change after an output was created. A derived index labeled accurately at creation time may no longer be permitted to serve if the subject lifecycle changes. Test **revalidation, invalidation, or restore reconciliation**.

## 15. ETL, ELT, and batch transformations

In data warehouse pipelines, **SQL create-as-select, Spark DataFrames, dbt-style models, scheduled jobs, and manual notebook exports** can create new assets not yet labeled in the registry.

### What a transform contract should specify

~~~yaml
transformContract:
  transformRef: ORDER_DAILY_AGGREGATE@4
  sourceRefs:
    - "orders.orderRef@schema18"
    - "orders.updatedAt@schema18"
    - "orders.regionBucket@schema18"
    - "orders.status@schema18"
  outputRef: "bi.order_daily_summary@schema5"
  mapping:
    dayBucket: DATE_TRUNC_DAY
    regionBucket: COPY
    orderCount: COUNT
    shippedCount: COUNT_WHERE_SHIPPED
  handlingDecisionRef: "aggregate-privacy-review-opaque-18"
  approvedPurposeRef: DELIVERY_OPERATIONS_ANALYTICS
  approvedRecipientRef: INTERNAL_BI
  requiredTests:
    - SOURCE_SCHEMA_AND_LABEL_VERSION_MATCH
    - SMALL_GROUP_INFERENCE_REVIEW
    - OUTPUT_FIELD_ALLOWLIST
    - COPY_AND_RETENTION_POLICY
~~~

### Propagation is more than tagging by table name

If an input `regionBucket` column is combined with an **overly granular timestamp** and a group has only one transaction, the output can identify a specific order. Tests need a **privacy decision** for the transform, rather than treating SQL `COUNT` as guaranteed declassification.

### Late-arriving data

ETL may rerun over old snapshots or receive **updated classifications** late. Replay/partial recompute tests must reconcile **source policy versions and current restrictions** before publishing outputs, especially for corrected or deleted data.

## 16. CDC: testing labels on before/after images and schema registry

**Change Data Capture** often emits **INSERT/UPDATE/DELETE events**, sometimes containing full before/after rows. If a CDC connector forwards every column without a field/purpose contract, database catalog labels will not stop PII from reaching topics.

| Component | Propagation test |
| --- | --- |
| **Snapshot/bootstrap** | Which topics receive existing rows, and with what labels? |
| **INSERT event** | Do new fields have categories and allowed consumers? |
| **UPDATE before/after** | Do old sensitive values appear in the before-image? |
| **DELETE/tombstone** | Do consumers honor deletion/restriction and not retain old values? |
| **Schema change** | Are new fields/JSON paths reviewed before topic publication? |
| **Serialization headers** | Are `labelRef`/version/tenant scope accurate and free of raw PII? |
| **Consumer side** | Do subscriber privileges/purposes match the label/payload? |
| **DLQ/replay** | Are raw payloads copied into retries/history beyond retention? |

### Label metadata can be preserved while raw values leak

A CDC event containing `customerEmail` and label CONFIDENTIAL sent to a broad analytics topic is still a **recipient authorization** failure. Testing must include **forbidden subscribers** to prove topic ACLs/policies do not widen access.

### Replaying old events

Event schema v1 may contain fields removed in v2. Replay jobs must not take **the current label of output v2**, apply it to raw payload v1, and downgrade it. Tests need to preserve **event version, source schema/label version, and current lifecycle reconciliation**.

## 17. Event buses, queues, webhooks, and label metadata

A producer may place `classificationRef` in an event header; many brokers do not natively understand or enforce that label. Even with header tags, **topic ACLs, recipient contracts, field projections, consumer filters, and data lifecycle** must still be implemented by the system.

### Illustrative event

~~~json
{
  "eventId": "event-test-042",
  "eventType": "ORDER_STATUS_CHANGED",
  "eventVersion": 2,
  "orderRef": "order-test-a-001",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

If the event goes to a merchant, its fields are already approved for merchant status updates. Label metadata may be stored **in a trusted registry/metadata envelope** depending on architecture; there is no need to expose internal classification policy details to every external recipient.

### Test criteria

- **Producer-side validation:** do not emit unknown fields or secret keys.
- **Broker/destination ACL:** subscribers receive only authorized topics/tenants.
- **Consumer authorization:** event payloads are not re-shared for another purpose.
- **Retry/DLQ/replay:** copy-level labels and TTLs.
- **Event evolution:** v2 does not inadvertently carry raw customer profile v1.
- **Outbound webhook:** follows recipient contract, not full entity.
- **Redaction/telemetry:** headers/logs do not embed tokens/customer contacts.

### Do not lose labels because a "message is schemaless"

A raw JSON message without a declared schema must not default to PUBLIC. Either block/control via fallback, or establish a **versioned schema/contract and classification binding** prior to emission.

## 18. REST, GraphQL, gRPC: label propagation in actual outputs

Database labels must map to **each consumer's response contract**, though an API does not always have to expose a label field to clients. What matters is that **the server makes and enforces the decision**.

| Interface | Test |
| --- | --- |
| **REST** | DTO allowlist, actual JSON keys, nested paths, error/header/export variants. |
| **GraphQL** | Resolver-level field authorization, selection set, aliases, fragments, query depth. |
| **gRPC/Protobuf** | Message version, `FieldMask` intersection with permissions, unknown field handling. |
| **Streaming/SSE/WebSocket** | Current permissions per subscription/event, replay window, delta fields. |
| **Internal API** | Service identity does not receive full `CustomerEntity` by default. |
| **Third-party webhook** | Labels/usage limits enforced via recipient-specific projection. |

### Critical negative test

A GraphQL client might request a CONFIDENTIAL field inside a nested object. Tests must prove the field **is blocked or omitted per contract**, rather than merely expecting the server to attach a CONFIDENTIAL label and leave handling to the client.

### Client field requests can only narrow

A query `fields=*` or gRPC `FieldMask` cannot **expand** the fieldset beyond **contract ∩ authorization ∩ necessity**. Tests must cover wildcards, nested paths, aliases, case variants, and empty selection/default behavior.

## 19. Caching and materialized results

Changing an API policy does not automatically purge cached responses holding raw fields; a search index may carry a new label while an old document is still served. **Propagation tests must examine creation time, usage time, and invalidation mechanisms**.

### Cache cases

| Scenario | Expected |
| --- | --- |
| User A allowed to view address, User B is not | Cache does not serve A's representation to B. |
| User A's support role is revoked | Cache entry holding contact data stops serving without authorization. |
| Field reclassified RESTRICTED | Output/cache applies current policy or is invalidated. |
| Ticket content corrected | Search/cache/materialized views reflect correction per workflow. |
| Subject delete approved | Cache/replay suppresses protected data per retention/hold rules. |
| CDN shared key by path alone | Negative test catches cross-user/tenant leaks. |

### Cached label metadata alongside data can go stale

If a cache holds **`dataLabelVersion=4`** while the registry is now v5 (source upgraded), middleware needs a **recheck/revalidate/block** policy appropriate to the action, rather than trusting the cached `labelRef` as absolute truth.

### Backups differ from caches

Caches can invalidate by TTL or event; backups/restores have different retention and constraints. Do not promise all copies are gone simply because cache invalidation succeeded.

## 20. Search, vector embeddings, and AI/RAG propagation

**Search indexes, embeddings, chunks, and AI summaries** are derived data, not merely "technical metadata." An embedding can encode sensitive attributes, while chunks can preserve verbatim free text/identity references.

### Label map

~~~text
Source document:
  support-ticket-opaque-14
  categories = SUPPORT_FREE_TEXT, CONTACT
  sensitivity = CONFIDENTIAL
  purpose = SUPPORT_CASE_ASSISTANCE

Derived:
  chunks: source text snippets, inherit constraints
  embeddings: derived representation; evaluate leakage/linkability
  summary: classify actual generated content
  vector index: enforce tenant/record ACL and lifecycle
  AI tool response: project minimal fields for end-user task
~~~

### Key tests

1. **Retrieval authorization:** do not feed tenant B's chunks to a model for user A.
2. **Source label filters:** metadata filters enforced at the retriever and not bypassed via alternate search paths.
3. **Current permissions:** when a source is revoked/restricted, stale embeddings stop being retrieved.
4. **Prompt/tool payload:** contains no raw PII beyond purpose even if label metadata is accurate.
5. **Generated output:** summaries can repeat contact/identity data; test actual content and allowed response schemas.
6. **Telemetry/provider:** prompts, retrieved chunks, tool results, and evaluation copies have proper recipient/retention controls.
7. **Deletion:** source correction/deletion triggers invalidation/reindexing and reconciliation where applicable.

### The model is not an enforcement engine

A prompt saying "keep this secret" does not replace controls before the model. Tests must verify **payloads before invocation** and retrieval/context permissions, not merely ask whether the model printed a phone number.

## 21. Logging, tracing, and metrics: testing unexpected leak paths

When an application processes sensitive data, an **HTTP logger, exception handler, ORM debug log, APM agent, metric label, or CI reporter** can unintentionally become a destination outside the intended data flow.

| Sink | Test to verify |
| --- | --- |
| **HTTP access/application logs** | Do not print raw request/response bodies, auth tokens, or email/phone in routes/headers. |
| **ORM SQL debug** | Do not emit bound params of sensitive data. |
| **Error/exception tracker** | Do not dump entire entities, stack locals, or unredacted payloads. |
| **OpenTelemetry/APM** | Span attributes/traces contain no PII unless approved and protected. |
| **Metrics** | Labels avoid `customerRef`, email, phone; cardinality and exposure controlled. |
| **Audit store** | Actor/action/`recordRef` metadata access-restricted, no full before/after by default. |
| **DLQ/dead-letter logs** | Body payloads and headers carry proper classification/copy retention. |
| **CI/JUnit output** | Failure/expected/actual outputs do not carry raw source data into shared artifacts. |

### Synthetic canary to detect leak paths

Create an **unusable test value** such as `synthetic-contact-canary@example.invalid`, place it in a CONTACT field of a fixture, run the request through the pipeline, and inspect authorized sinks. **Negative assertion**: defined logs/metrics/traces must not contain the raw CONTACT marker. Viewing a masked dashboard UI is not enough; if the collector received raw bytes, data was still transmitted.

### Metadata-only logs still have classification

Opaque identifiers, request correlation IDs, and `tenantRef`s may be **linkable** depending on lookup capability. Do not treat all technical metadata as PUBLIC by default; log aggregation and access policies require appropriate classification/retention.

## 22. Object storage, documents, images, and unstructured data

A document's label can be lost when **converting to PDF, OCRing to text, generating thumbnails, compressing into ZIPs, exporting attachments, or indexing into search**.

### Example propagation paths

~~~text
Restricted identity document image
  -> thumbnail.jpg
  -> extracted_ocr_text.json
  -> document-preview.pdf
  -> search index entries
  -> support ticket attachment link
  -> object storage versions and backup
~~~

If an image is RESTRICTED, a thumbnail still displaying identifying information may require a matching protection level. OCR output containing an extracted document number must be classified by **actual content**, not as a "temporary output" label from an OCR tool.

### Format-aware tests

- PDF: **text layer, annotations, attachments, hidden content, metadata**.
- Image/video: **pixels, thumbnails, EXIF/GPS, embedded text, and audio tracks**.
- ZIP/archive: **all entries, nested archives, unsupported formats, and storage copies**.
- JSON/XML free text: **dynamic keys, nested array paths, unknown schemas**.
- URL/reference: **presigned download links** can act as a capability to access sensitive files.
- OCR/ML: low output confidence does not mean no PII is present; scan coverage must be stated explicitly.

### When a scanner lacks support

If a scanner checks text only and cannot OCR images, record **PARTIAL_COVERAGE**, do not declare the label PUBLIC. For unreadable encrypted archives, **DECRYPT_UNAVAILABLE** should trigger review or conservative controls.

## 23. Backups, snapshots, replicas, and restore points

A backup may hold **multiple data types/labels simultaneously** and can restore raw values. Propagation tests must examine **effective backup protection floor, key access, restore permissions, labels at capture, and current lifecycle decisions**.

| Component | Test |
| --- | --- |
| **Full backup** | Data categories and protection floor cover all restorable assets. |
| **Incremental backup** | Chain can reconstruct sensitive data from full + deltas. |
| **Replica/snapshot** | ACL, region, encryption, copy registry, and retention. |
| **WAL/PITR** | Historical values/corrections/deletions handled per lifecycle. |
| **QA clone** | Does not auto-downgrade label because it is test; masking/approval if production-derived. |
| **Restore** | Apply current deletion/restriction/hold/label decisions before serving. |
| **Cryptographic erasure** | Actual key scope/dependencies; do not assume deleting one key always suffices. |
| **Vendor-managed backup** | Assured/attested scope and limitations; do not claim physical purge without proof. |

### Backup label differs from backup entitlement

A backup tagged RESTRICTED that every developer can restore into shared QA is a **control failure**. Tests must execute **authorization negative cases** for restore/list/download and verify current restrictions after restore.

### Current label vs label at capture

The backup's label at capture remains useful provenance. If the current source classification was upgraded, restoring old data may require the **current handling floor** before opening service. If the source had a valid correction/deletion, do not re-serve raw records from backup without reconciling current decisions.

## 24. Third-party egress and vendor label propagation

When data moves to a vendor, do not assume the vendor understands internal classification schemas. You need a **recipient contract, data-sharing scope, and sufficient context to enforce policy**, while avoiding exposing unnecessary **security internals**.

### Cases

| Egress | Expected test |
| --- | --- |
| **CRM SaaS support sync** | Only approved ticket/contact fields; accurate constraints/tenant/purpose. |
| **Merchant status webhook** | No `paymentToken`/`identityDocRef`/raw contact fields. |
| **Observability SaaS** | Does not receive bodies/secrets; logged data categories reviewed. |
| **AI model provider** | Prompts/tool responses projected; recipient/retention approved. |
| **Data warehouse vendor** | Fields/rows strictly within scope; output does not auto-downgrade labels. |
| **Email/SMS gateway** | Only needed recipient/content; logs and delivery metadata follow policy. |
| **SaaS export** | Separate EXPORT action, scope/volume/copy TTL, and approvals. |

### Label bindings may differ across systems

A vendor may use another taxonomy (such as private/confidential). Tests verify **mapping from source categories/handling restrictions to vendor controls** and whether an approved decision exists—neither failing merely because tag strings differ, nor passing merely because both say RESTRICTED.

### Unknown onward transfers

If a vendor enables a new subprocessor or region, **old approvals do not cover the new processing path**. Tests/monitoring must detect **recipient/feature version drift**, trigger review, and block out-of-scope egress pending a decision.

## 25. Development, QA, and test fixture label propagation

`src/test/resources`, test containers, or preview environments do not automatically make data less sensitive. A production-derived fixture still requires **source lineage and classification**, even after masking several fields.

### Separating sources

| Fixture type | Expected handling |
| --- | --- |
| **Verified handcrafted synthetic** | Used per test-only policy; no real credentials/PII. |
| **Rule-generated fake** | Check linkability/collisions and outbound side effects. |
| **Production-derived masked subset** | Retain provenance/approved transformation evidence and Tier 2 restrictions if residual risk remains. |
| **Pseudonymized rows** | Mappings/linkable IDs continue to require appropriate permissions. |
| **Recorded HTTP/HAR** | Quarantine until fully sanitized/scanned across headers/body. |
| **Real screenshot/document** | Prohibited in shared QA/CI by default. |
| **Test log/CI artifact** | Classify by actual post-test content with dedicated retention. |

### Testing environment gates

Create a synthetic fixture with **`sourceLabel=CONFIDENTIAL`** to test policy, then verify that **untrusted PR CI cannot mount restricted datasets** and **no out-of-scope volumes/log artifacts remain after test completion**. Real production contacts are never needed to test deny behavior.

### Synthetic is not always PUBLIC

A fake test token **capable of authenticating in a real sandbox** remains a sandbox credential and requires access restrictions. Label by **effective capability/context**, not only by generation method.

## 26. Label-based permission tests: label-to-policy mapping

Label propagation provides protection only when **consumer/action** is accurately evaluated. A system may have accurate metadata yet fail enforcement due to **overbroad service accounts, RLS bypasses, export paths, IAM drift, or cache reuse**.

### Illustrative policy matrix

| Actor / action | ORDER_STATUS | CONTACT | IDENTITY_DOCUMENT |
| --- | --- | --- | --- |
| Customer owner / own order | Allow | Approved scope only | Deny by default. |
| Other customer / another tenant | Deny | Deny | Deny. |
| Assigned support agent / ticket | Allow | Limited/masked per workflow | Deny by default. |
| Fraud reviewer / assigned case | Case scoped | Case scoped | Specific review/authorization only. |
| Merchant webhook / status update | Allow selected fields | Deny | Deny. |
| BI aggregator / region metrics | Aggregate approved | Deny raw | Deny. |
| QA untrusted PR / synthetic fixture | Synthetic only | No raw production | Deny. |

### Negative permission tests

- Cross-tenant actor requesting a low-label resource: **deny object**, not merely mask fields.
- Support agent loses assignment: **recheck entitlement**; caches/event streams must stop supplying raw data.
- Service admin does not automatically get **bulk RESTRICTED export**.
- Consumer with `READ_STATUS` lacks **`EXPORT_CONTACTS`**.
- Service principal with direct DB `SELECT` on table is still constrained by output policy to purpose/field.
- User sends self-asserted `label=PUBLIC` in request to lower classification: **ignored/denied**, trusted registry governs.

## 27. Source-to-sink tests must inspect actual payloads

Metadata assertions are necessary but insufficient; tests must inspect **serialized bytes, query projections, destinations, and copies**.

~~~text
Fixture:
  contactEmail = "synthetic-canary@example.invalid"
  identityDocumentRef = "document-test-opaque-9"
  orderRef = "order-test-42"
  status = "SHIPPED"

Scenario:
  GET order status as owner

Expect:
  response only contains orderRef/status
  forbidden CONTACT/IDENTITY paths absent
  logs/traces omit synthetic-canary
  API field decision recorded as metadata
  tenant B cannot read any representation of tenant A
~~~

### Do not merely count fields

A secret or `documentRef` may be just one short string. **Reduced response byte count** does not prove classification propagation worked. Use **exact allowed field paths + negative forbidden content checks + authorization**.

### Watch out for inference

Even if an output is a boolean like `hasIdentityVerification`, it can still reveal a sensitive attribute. Test oracles must examine the **semantic category** of outputs, not only direct identifier scanning.

## 28. Metadata consistency vs policy effectiveness

A complete propagation test should have two independent assertion sets:

~~~text
Metadata / governance assertions:
  output field has known dataCategory and sensitivity
  lineage source/transform/version is complete
  approved decision exists for output recipient and purpose
  restrictions and copy lifecycle refs are attached

Runtime / security assertions:
  only approved fields/records are actually emitted
  denied actors/recipients cannot read or export
  logs and hidden sinks do not capture prohibited raw values
  caches/replay/restore honor current permissions and restrictions
~~~

| Scenario | Metadata | Runtime | Conclusion |
| --- | --- | --- | --- |
| Accurate label, accurate IAM | PASS | PASS | Within test scope, propagation and enforcement both pass. |
| Accurate label, public export has raw contact | PASS | FAIL | **Fail** due to disclosure. |
| Lost label but access denied | FAIL | PASS | **Fail** governance/lineage; do not consider sufficient. |
| Wrong PUBLIC label, shared cache leak | FAIL | FAIL | Multi-layer failure. |
| Scanner cannot read PDF | UNKNOWN | UNKNOWN | Do not report PASS; review by risk. |

### Do not extrapolate from a test result to comprehensive compliance

A negative test passing with **synthetic tenants A/B** proves only the observed paths, roles, and data versions; it does not guarantee vendor internal backups or untested APIs are also correct.

## 29. Testing propagation when a source is reclassified

A source label can **increase** when a sensitive data category is discovered, or occasionally **decrease** after a reviewed transformation. An output generated yesterday may no longer be permitted for sharing today.

### Reclassification test sequence

1. Create a synthetic source labeled INTERNAL and derived APIs/reports matching the initial policy.
2. Update the trusted source classification to CONFIDENTIAL/RESTRICTED per the test fixture.
3. Trigger events/invalidations or propagation jobs per architecture.
4. Verify **derived metadata** is updated or marked STALE/REVIEW_REQUIRED.
5. Verify **unauthorized consumers** no longer receive old outputs from caches/indexes/brokers.
6. Verify **allowed consumers** still receive proper fields/projections per purpose.
7. Verify **audit evidence/lineage** records label version and migration decision without raw fixture values.

### Updates need not be atomic across every node

Distributed systems have eventual consistency, yet require **convergence criteria, maximum exposure/notification windows per policy, and quarantine rules**. Do not pick an arbitrary rigid SLA. For sensitive actions, it may be necessary to **gate on the current registry decision** even while bulk relabeling is in progress.

## 30. Event ordering and propagation in distributed systems

Updates can be **out-of-order, duplicate, delayed, or dropped**. If a consumer receives **label v5** and later receives **event v3** rolling the label back to PUBLIC, data could be shared improperly.

### Scenarios to test

| Event scenario | Expected |
| --- | --- |
| v3 after v5 | Does not roll back current protection decision against policy. |
| Duplicate event | Idempotent application, no erroneous copies/exceptions created. |
| Missing event | Reconciliation/periodic comparison detects drift. |
| Producer schema v6/consumer v4 | Unknown fields restricted, no fail-open. |
| Replayed historical CDC | Apply provenance + current lifecycle constraints. |
| Registry unavailable | High-risk egress blocked/degraded safely. |
| Partial batch relabel | Do not publish unreviewed subset externally. |
| Consumer retry after revoke | Re-authorize or suppress per current decision. |

### Ordering keys are not enough

A broker guarantees order within a partition, yet **multi-source joins, cache invalidations, and cross-topic events** still face races. Test version comparisons, fencing/causal rules, deduplication, and reconciliation rather than assuming global FIFO.

## 31. End-to-end lineage coverage and gap analysis

You cannot claim "all labels are propagated" without knowing **all data sinks**. Coverage should be tied to **inventoried paths, parsable formats, and observation permissions**.

### Coverage matrix

| Edge | Producer | Consumer | Transformation | Evidence |
| --- | --- | --- | --- | --- |
| DB → REST | order DB | customer API | projection | serialized keyset + auth tests |
| DB → CDC | orders/customer | broker | before/after | topic capture + schema version |
| CDC → warehouse | broker | ETL/BI | join/aggregate | lineage + output labels + inference review |
| API → logs | service response | collector | diagnostic extraction | canary scan + config |
| SaaS → AI add-on | support SaaS | model provider | chunk/prompt | contract/feature evidence |
| DB → backup | storage | backup service | snapshot | asset classification + restore test |
| QA → CI artifacts | test fixture | report storage | serialization/screenshot | post-run output scan |

### Not in inventory ≠ does not exist in practice

A new SDK or unexpectedly enabled debug logging can create **untracked egress**. Combine **static analysis, API/schema registries, network egress observation, log/copy inventories, reviews, and incident signals** to uncover missing edges. Do not report 100% global coverage solely from a self-declared list of 7 edges.

## 32. Reference model: label envelope and propagation contract

A **label envelope** allows tests to check nodes/edges using a uniform structure; it does not necessarily have to be transmitted intact to external consumers.

~~~yaml
labelEnvelope:
  labelRef: "label-decision-opaque-047"
  assetRef: "commerce.customer.contactEmail"
  assetVersionRef: "customer-schema@18"
  fieldRef: "customer.contactEmail"
  labelVocabularyVersion: "DATA_LABELS@3"
  categories: [CONTACT, LINKABLE_IDENTIFIER]
  sensitivity: CONFIDENTIAL
  purposesAllowed: [CUSTOMER_SUPPORT, ORDER_FULFILLMENT]
  tenantBindingRef: "TENANT_FROM_TRUSTED_SOURCE"
  recordClassRef: "CUSTOMER_CONTACT"
  regionPolicyRef: "APPROVED_CONTACT_REGIONS@2"
  retentionPolicyRef: "CUSTOMER_CONTACT_LIFECYCLE@4"
  restrictions: [NO_PUBLIC_EXPORT, NEED_FIELD_AUTHORIZATION]
  sourceRef: "customer-profile-sor"
  decisionOwnerRef: "customer-data-owner"
  assurance: VERIFIED
  decisionVersion: 7
  reviewedAt: "2026-11-30T08:00:00Z"
~~~

**A label envelope is a metadata contract**, not a magic security token. If a client sends JSON matching this structure, it must not be trusted as authoritative. Tests must verify **trusted registry/signature/identity binding** per architecture, preventing callers from altering sensitivity/tenant/purpose to escalate access.

### Three identity layers

- **`fieldRef`/`assetRef`**: identifies the field or asset and semantic source.
- **`labelRef`/`decisionVersion`**: classification decision with provenance and timestamp.
- **`policyRef`/authorized action**: control applied to the current operation/consumer.

If any of the three is missing, tests must identify it as a **metadata error, stale decision, or authorization gap** rather than matching an equivalent field by name.

## 33. Policy-as-data YAML: testing propagation by edge/transform

This policy example is a **design model**, not ready-made configuration for Spring Boot, PostgreSQL, Kafka, or a DLP service. Taking effect requires integrating **catalog/lineage, pipelines, serializers, enforcement, and tests**.

~~~yaml
labelPropagationTestPolicy:
  policyId: DATA_LABEL_PROPAGATION_TESTS
  version: "4.0"
  approvalState: APPROVED
  dataOwnerRole: source_data_owner
  classificationReviewerRole: data_governance
  policyEnforcementOwnerRole: platform_security
  testOwnerRole: quality_engineering
  trustedClassificationRegistryRef: FIELD_CLASSIFICATION_REGISTRY
  trustedLineageRegistryRef: DATA_LINEAGE_CATALOG
  trustedPurposeRegistryRef: PROCESSING_PURPOSE_CATALOG
  trustedRecipientRegistryRef: APPROVED_RECIPIENTS

  sourceRequirements:
    requireStableAssetAndFieldRefs: true
    requireSourceSchemaAndLabelVocabularyVersions: true
    requireDataCategoriesAndHandlingRestrictions: true
    requireApprovalOrProvenanceAssurance: true
    denyClientClaimedClassificationDowngrade: true
    missingLabelAction: RESTRICT_AND_REVIEW
    conflictingLabelAction: RESTRICT_AND_REVIEW
    staleVersionAction: REVALIDATE_BEFORE_EGRESS

  propagation:
    copy:
      preserveRelevantSourceCategories: true
      preserveSourceHandlingRestrictions: true
    projection:
      requireFieldAllowlistAndSourceLineage: true
      prohibitUnreviewedFullEntityEgress: true
    join:
      composeSensitivityAndLinkability: true
      requireCompatiblePurposeAndTenantPolicies: true
      blockCrossTenantJoinUnlessExplicitlyApproved: true
    union:
      requirePerRecordScopeWhenSensitive: true
      prohibitScopeLossDuringAggregation: true
    aggregate:
      requireIndependentDisclosureRiskReview: true
      prohibitAutomaticPublicDowngrade: true
    maskOrTokenize:
      requireTransformationEvidence: true
      prohibitAutomaticAnonymousClassification: true
    aiDerived:
      requireOutputContentClassification: true
      requireSourceAclAndCurrentPurposeReview: true

  interfaces:
    database:
      testColumnsViewsJoinsTempAndMaterializedAssets: true
      requireNegativeTenantAndExportTests: true
    etlAndCdc:
      requireSchemaDriftReview: true
      preserveBeforeAfterSourceVersionContext: true
      testReplayDeletionAndOutOfOrderEvents: true
    api:
      requireExactSerializedFieldsetTests: true
      testRestGraphqlGrpcAndErrorPaths: true
      prohibitUnreviewedFieldInExternalResponse: true
    messaging:
      requireProducerAndConsumerContractTests: true
      testTopicAclDlqReplayAndVendorWebhooks: true
    telemetry:
      prohibitRawSensitivePayloadLoggingByDefault: true
      requireSyntheticCanarySinksTest: true
    backupAndTesting:
      requireCopyLineageAndRestoreReconciliation: true
      prohibitUnreviewedProductionDataInSharedQa: true
    aiAndSearch:
      requireLabelAwareRetrievalAndFieldPermissionTests: true
      requirePromptAndToolPayloadMinimization: true

  enforcement:
    requireActorResourceActionAndPurposeChecks: true
    requireRecipientAndRegionCompatibility: true
    requireCurrentLifecycleDecision: true
    treatLabelAsMetadataNotAccessGrant: true
    requireExternalDataEgressGate: true
    requireSafeFailureOnRegistryUnavailable: true

  testing:
    requireSyntheticFixtures: true
    requireIndependentExpectedDecisions: true
    requirePositiveAndNegativeCases: true
    requireMetadataAndRuntimeAssertions: true
    requireSourceToSinkLineageEvidence: true
    requireSerializedPayloadAndOutputArtifactScan: true
    requireReclassificationAndStaleCacheTests: true
    requireDeclassificationApprovalEvidence: true
    requireFormatAndScannerCoverageRecording: true
    blockReleaseOnCriticalUndocumentedEgress: true

  monitoring:
    detectLabelDowngradesWithoutDecision: true
    detectUnknownOrUnreviewedOutputFields: true
    detectSchemaAndContractVersionDrift: true
    detectUnexpectedDataDestinations: true
    detectUnappliedDeletionRestrictions: true
    requireFindingOwnerScopeAndClosureEvidence: true

  reviewTriggers:
    - source_label_or_owner_change
    - new_field_or_nested_path
    - new_join_or_aggregation_semantics
    - new_api_or_event_version
    - new_vendor_subprocessor_or_ai_feature
    - new_backup_region_or_restore_pattern
    - masking_or_tokenization_rule_change
    - policy_or_label_vocabulary_change
    - legal_hold_or_deletion_decision_change
    - unknown_field_sensitive_content_finding
~~~

### Distinguishing rules from test results

Having `requireExactSerializedFieldsetTests` in a policy does not prove every API is being tested. You need **test names, endpoints/versions/actors, actual output paths, and evidence results**; otherwise a thorough YAML file is merely an expression of intent.

### Action-dependent fallback

When the registry fails, internal writes into **restricted internal quarantine** may continue per policy, while blocking **external publishing** or returning raw fields to unverified consumers. Tests must define behavior per action, not just 500/200 status codes.

## 34. JSON manifest: evidence for a propagation edge

A test run can publish a **metadata manifest** linking the edge, source/target decisions, transform version, actual paths, and coverage. Do not put raw PII in the manifest.

~~~json
{
  "propagationTestRef": "label-propagation-test-opaque-106",
  "runRef": "ci-run-opaque-202",
  "policyRef": "DATA_LABEL_PROPAGATION_TESTS@4.0",
  "edgeRef": "CUSTOMER_CONTACT_TO_SUPPORT_SYNC@3",
  "edgeType": "PROJECT_AND_MAP",
  "source": {
    "assetRef": "customer_profile",
    "schemaVersionRef": "customer-schema@18",
    "fieldRef": "customer.contactEmail",
    "labelRef": "source-label-opaque-47",
    "categories": ["CONTACT", "LINKABLE_IDENTIFIER"],
    "sensitivity": "CONFIDENTIAL",
    "sourceDecisionVersion": 7
  },
  "transform": {
    "transformRef": "SUPPORT_CONTACT_PROJECTION@3",
    "approvedFieldsetRef": "SUPPORT_CONTACT_FIELDS@3",
    "sourceCodeVersionRef": "release-opaque-10",
    "declassificationDecisionRef": null
  },
  "destination": {
    "assetRef": "support_connector_payload",
    "schemaVersionRef": "support-connector-contract@3",
    "recipientRef": "approved-support-saas",
    "purposeRef": "CUSTOMER_SUPPORT",
    "regionPolicyRef": "APPROVED_CONTACT_REGIONS@2",
    "expectedCategoryRefs": ["CONTACT", "LINKABLE_IDENTIFIER"],
    "expectedSensitivity": "CONFIDENTIAL"
  },
  "verification": {
    "metadataConsistencyState": "PASS",
    "runtimePermissionTestState": "PASS",
    "serializedFieldsetTestState": "PASS",
    "negativeRecipientTestState": "PASS",
    "sinkScanState": "PARTIAL_COVERAGE",
    "observedFieldPathsRef": "fieldset-evidence-opaque-61",
    "coverageRef": "test-coverage-opaque-55",
    "evidenceRefs": ["unit-opaque-7", "integration-opaque-8"]
  },
  "result": {
    "state": "CONDITIONAL_REVIEW",
    "reasonCode": "TELEMETRY_VENDOR_LOGS_NOT_OBSERVED",
    "ownerRef": "support-integration-owner"
  },
  "recordedAt": "2026-11-30T09:10:00Z"
}
~~~

### One PASS result does not make other branches PASS

If the REST payload is accurate but vendor logs have not been observed, record **PASS for payload testing and PARTIAL_COVERAGE for sink scanning**, with decision `CONDITIONAL_REVIEW`. Do not aggregate into `APPROVED` across all data flows.

### Provenance and synthetic data

Timestamps/refs are illustrative only. Manifests should store only **asset refs, finding refs, and metadata**, while test fixtures hold dedicated synthetic canaries without storing raw source data or real tokens.

## 35. SQL catalog: storing source labels, lineage edges, and expected decisions

The PostgreSQL example below is a **metadata governance model**, and does not grant database privileges or inject labels into CDC/events. It helps tests locate the **right edge+version** to verify and identify results lacking evidence.

~~~sql
CREATE SCHEMA IF NOT EXISTS label_test_governance;

CREATE TABLE label_test_governance.asset_label (
    asset_ref              text NOT NULL,
    asset_version_ref      text NOT NULL,
    field_ref              text NOT NULL,
    label_decision_ref     text NOT NULL,
    label_vocabulary_ref   text NOT NULL,
    data_category_ref      text NOT NULL,
    sensitivity_ref        text NOT NULL,
    purpose_policy_ref     text NOT NULL,
    tenant_policy_ref      text NOT NULL,
    record_class_ref       text NOT NULL,
    assurance_state       text NOT NULL,
    decision_version      integer NOT NULL,
    reviewed_at           timestamptz,
    PRIMARY KEY (asset_ref, asset_version_ref, field_ref, data_category_ref)
);

CREATE TABLE label_test_governance.propagation_edge (
    edge_ref                 text PRIMARY KEY,
    source_asset_ref         text NOT NULL,
    source_asset_version_ref text NOT NULL,
    destination_asset_ref    text NOT NULL,
    destination_version_ref  text NOT NULL,
    transform_ref            text NOT NULL,
    producer_ref             text NOT NULL,
    consumer_ref             text NOT NULL,
    recipient_ref            text NOT NULL,
    purpose_ref              text NOT NULL,
    policy_ref               text NOT NULL,
    active_state             text NOT NULL
);

CREATE TABLE label_test_governance.field_lineage (
    edge_ref                text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    source_field_ref        text NOT NULL,
    destination_field_ref   text NOT NULL,
    mapping_kind_ref        text NOT NULL,
    expected_label_ref      text NOT NULL,
    declassification_ref    text,
    review_state            text NOT NULL,
    PRIMARY KEY (edge_ref, source_field_ref, destination_field_ref)
);

CREATE TABLE label_test_governance.propagation_test_result (
    test_result_ref         text PRIMARY KEY,
    edge_ref                text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    test_case_ref           text NOT NULL,
    source_label_version    integer NOT NULL,
    metadata_test_state     text NOT NULL,
    runtime_test_state      text NOT NULL,
    coverage_state          text NOT NULL,
    evidence_ref            text NOT NULL,
    observed_at             timestamptz NOT NULL
);

CREATE TABLE label_test_governance.derived_copy (
    copy_ref                text PRIMARY KEY,
    asset_ref               text NOT NULL,
    source_edge_ref         text NOT NULL
        REFERENCES label_test_governance.propagation_edge(edge_ref),
    destination_ref         text NOT NULL,
    effective_label_ref     text NOT NULL,
    retention_policy_ref    text NOT NULL,
    access_policy_ref       text NOT NULL,
    disposition_state       text NOT NULL,
    verified_at             timestamptz
);
~~~

### Implementation notes

Primary keys are chosen to illustrate relationships; real systems need **validity/version constraints, FKs to existing registries, immutable audit/history, scope-level IAM, and concurrency handling**. Do not store **raw emails/tokens/PII samples** in governance tables. Queries on these tables do not replace runtime checks or data catalog scans.

## 36. SQL queries: finding lost labels, stale decisions, and copy backlogs

~~~sql
-- Edges with field mappings not yet reviewed by an authorized reviewer.
SELECT
    e.edge_ref, e.source_asset_ref,
    f.source_field_ref, f.destination_field_ref, f.mapping_kind_ref
FROM label_test_governance.propagation_edge AS e
JOIN label_test_governance.field_lineage AS f
  ON f.edge_ref = e.edge_ref
WHERE e.active_state = 'ACTIVE'
  AND f.review_state <> 'APPROVED'
ORDER BY e.edge_ref, f.destination_field_ref;

-- ACTIVE edges without any recorded PASS runtime test.
SELECT e.edge_ref, e.producer_ref, e.consumer_ref
FROM label_test_governance.propagation_edge AS e
WHERE e.active_state = 'ACTIVE'
  AND NOT EXISTS (
      SELECT 1
      FROM label_test_governance.propagation_test_result AS t
      WHERE t.edge_ref = e.edge_ref
        AND t.runtime_test_state = 'PASS'
  );

-- Tests with incomplete coverage or abnormal metadata/runtime results.
SELECT
    edge_ref, test_case_ref, source_label_version,
    metadata_test_state, runtime_test_state, coverage_state
FROM label_test_governance.propagation_test_result
WHERE metadata_test_state <> 'PASS'
   OR runtime_test_state <> 'PASS'
   OR coverage_state <> 'COMPLETE_WITHIN_SCOPE';

-- Derived copies requiring lifecycle reconciliation.
SELECT
    copy_ref, asset_ref, destination_ref, disposition_state,
    retention_policy_ref
FROM label_test_governance.derived_copy
WHERE disposition_state IN ('UNKNOWN', 'PENDING', 'REVIEW_REQUIRED')
   OR verified_at IS NULL;
~~~

**Note:** The second query proves only that **at least one historical PASS** exists in the catalog; it does not compare **policy versions, current schemas, full role matrices, or the latest change timestamp**. Release gates must verify **latest approved versions and the current coverage contract**, rather than turning this query into a blanket certification.

### Reading SQL results cautiously

An edge missing from `propagation_edge` will not appear in queries checking for defects. Use **discovery/diffs from source schemas, connector configurations, event brokers, API routes, and observed egress** to verify inventory completeness.

## 37. Pseudocode: expected decision from multiple source labels

A general test oracle must inspect **transformation semantics and destination policy**, rather than simply concatenating label strings. With conflicting purpose or recipient restrictions, the output may **not be publishable** instead of picking a "highest label."

~~~text
function expectedLabelAndPermission(edge, sourceAssets, consumerContext):
    contract = trustedLineageContractRegistry.getExactVersion(edge)
    if contract is null or not contract.approved:
        return RESTRICT_AND_REVIEW("UNKNOWN_TRANSFORM")

    inputLabels = []
    for sourceField in contract.contributingFields:
        label = trustedClassificationRegistry.resolve(
            sourceField.stableRef,
            sourceField.schemaVersion,
            currentDecision = true
        )
        if label is null or label.unknownOrStale:
            return RESTRICT_AND_REVIEW("SOURCE_LABEL_UNVERIFIED")
        inputLabels.add(label)

    if contract.isCopyOrProjection:
        expected = composeRelevantSourceCategoriesAndRestrictions(inputLabels)

    else if contract.isJoinOrUnion:
        compatibility = trustedPolicy.checkTenantPurposeAndRegionCompatibility(
            inputLabels, consumerContext
        )
        if not compatibility.allowed:
            return DENY("INCOMPATIBLE_SCOPE_OR_PURPOSE")
        expected = composeSensitivityLinkabilityAndRestrictions(
            inputLabels, contract
        )

    else if contract.isAggregateMaskTokenizeOrAiDerived:
        review = trustedTransformationDecisionRegistry.getApproved(
            contract.ref, sourceVersions(inputLabels),
            consumerContext.purpose, consumerContext.recipient
        )
        if review is null:
            return RESTRICT_AND_REVIEW("OUTPUT_RECLASSIFICATION_UNVERIFIED")
        expected = evaluateActualOutputContentAndApprovedDecision(
            inputLabels, contract, review
        )

    else:
        return RESTRICT_AND_REVIEW("TRANSFORM_SEMANTICS_UNKNOWN")

    if not trustedDataPolicy.allows(
        expected, consumerContext.actor, consumerContext.resource,
        consumerContext.action, consumerContext.purpose,
        consumerContext.recipient, consumerContext.region
    ):
        return DENY("OUTPUT_NOT_AUTHORIZED")

    return EXPECTED_WITH_PROVENANCE(
        expected,
        inputLabels,
        contract.ref,
        destinationScope = consumerContext
    )
~~~

### One source per output differs from one source per field

A computed field like `riskScore` may depend on **multiple source fields, rules/models, and auxiliary data**. Recording only `sourceFieldRef=orders.status` is insufficient if the algorithm also reads identity and payment history. Test oracles must reflect **actual contributing inputs** and **semantics**.

### Do not execute registry contents as code

`TransformationRef` and field mappings are **privileged configurations that must be verified**. Do not allow requests to submit arbitrary SQL expressions or custom lambdas to pull data outside the allowed scope.

## 38. Java reference model: combining labels with tenant and purpose checks

The example below shows how to **unit test a simple composition rule**. It **handles only same-tenant and intersecting purposes**; it is not a complete policy engine for all region, retention, output inference, or declassification rules.

~~~java
package com.example.classification;

import java.util.EnumSet;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

enum Sensitivity {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

enum DataCategory {
    OPERATIONAL, LINKABLE_IDENTIFIER, CONTACT,
    IDENTITY_DOCUMENT, FREE_TEXT, INFERRED_PROFILE
}

record DataLabel(
    Sensitivity sensitivity,
    Set<DataCategory> categories,
    Set<String> allowedPurposes,
    String tenantRef,
    boolean verified
) {
    DataLabel {
        Objects.requireNonNull(sensitivity);
        Objects.requireNonNull(categories);
        Objects.requireNonNull(allowedPurposes);
        Objects.requireNonNull(tenantRef);
        categories = Set.copyOf(categories);
        allowedPurposes = Set.copyOf(allowedPurposes);
    }
}

final class SameTenantLabelPolicy {
    private SameTenantLabelPolicy() {}

    static DataLabel compose(DataLabel left, DataLabel right) {
        if (!left.verified() || !right.verified()) {
            throw new IllegalArgumentException("Unverified source label");
        }
        if (!left.tenantRef().equals(right.tenantRef())) {
            throw new IllegalArgumentException("Cross-tenant join requires review");
        }

        Set<String> purposes = new HashSet<>(left.allowedPurposes());
        purposes.retainAll(right.allowedPurposes());
        if (purposes.isEmpty()) {
            throw new IllegalArgumentException("No compatible purpose");
        }

        Set<DataCategory> categories =
            EnumSet.noneOf(DataCategory.class);
        categories.addAll(left.categories());
        categories.addAll(right.categories());

        Sensitivity floor =
            left.sensitivity().ordinal() >= right.sensitivity().ordinal()
                ? left.sensitivity()
                : right.sensitivity();

        return new DataLabel(
            floor, categories, purposes, left.tenantRef(), true
        );
    }
}
~~~

### Example limitations

Using `ordinal` for sensitivity levels **only works when the enum order matches internal taxonomy**. In real systems, **region policies, valid holds, record classes, purpose compatibility, linkability, and derived inference** cannot be expressed via ordinals. Likewise, `PUBLIC` for a specific category must be evaluated in context—the enum here serves only to test foundational rules.

### Enhancement: decision object instead of exceptions

Production code can return **`ALLOW_WITH_EFFECTIVE_LABEL`, `DENY`, `RESTRICT_AND_REVIEW`, `INDETERMINATE`** with `reasonCode`/`evidenceRef` rather than throwing generic exceptions. Tests must verify **fail-safe outcomes** without exposing raw records in exception logs.

## 39. JUnit 5: positive, negative, and combination tests

These are illustrative tests for **`DataLabel` and `SameTenantLabelPolicy`** from section 38; they require an appropriate JDK/JUnit setup in a real project. They are not integration tests with IAM or databases.

~~~java
package com.example.classification;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SameTenantLabelPolicyTest {

    private static DataLabel label(
        Sensitivity sensitivity,
        DataCategory category,
        String tenant,
        Set<String> purposes
    ) {
        return new DataLabel(
            sensitivity, Set.of(category), purposes, tenant, true
        );
    }

    @Test
    void combinedResultPreservesHighSensitivityAndCategories() {
        DataLabel order = label(
            Sensitivity.INTERNAL,
            DataCategory.OPERATIONAL,
            "tenant-test-A",
            Set.of("SUPPORT", "ANALYTICS")
        );
        DataLabel contact = label(
            Sensitivity.CONFIDENTIAL,
            DataCategory.CONTACT,
            "tenant-test-A",
            Set.of("SUPPORT")
        );

        DataLabel result = SameTenantLabelPolicy.compose(order, contact);
        assertEquals(Sensitivity.CONFIDENTIAL, result.sensitivity());
        assertEquals(
            Set.of(DataCategory.OPERATIONAL, DataCategory.CONTACT),
            result.categories()
        );
        assertEquals(Set.of("SUPPORT"), result.allowedPurposes());
        assertEquals("tenant-test-A", result.tenantRef());
    }

    @Test
    void differentTenantFailsClosed() {
        DataLabel a = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel b = label(
            Sensitivity.CONFIDENTIAL, DataCategory.CONTACT,
            "tenant-test-B", Set.of("SUPPORT")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(a, b)
        );
    }

    @Test
    void incompatiblePurposesFailClosed() {
        DataLabel support = label(
            Sensitivity.CONFIDENTIAL, DataCategory.CONTACT,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel analytics = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("ANALYTICS")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(support, analytics)
        );
    }

    @Test
    void unverifiedLabelFailsClosed() {
        DataLabel verified = label(
            Sensitivity.INTERNAL, DataCategory.OPERATIONAL,
            "tenant-test-A", Set.of("SUPPORT")
        );
        DataLabel unverified = new DataLabel(
            Sensitivity.PUBLIC,
            Set.of(DataCategory.CONTACT),
            Set.of("SUPPORT"),
            "tenant-test-A",
            false
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> SameTenantLabelPolicy.compose(verified, unverified)
        );
    }
}
~~~

### Additional unit tests needed for output semantics

These tests do not consider **aggregation anonymization, declassification approval, API serialization, current label version, or index/log copies**. Do not use them as proof that full Test label propagation is complete. They verify **a local composition rule** under explicit assumptions.

## 40. Metamorphic and property-based tests for propagation

Certain invariants can be verified across many synthetic fixtures using **property-based testing** instead of writing every JSON file by hand. However, not every invariant holds for every transform.

| Invariant within defined scope | Property test |
| --- | --- |
| **Copy preserving** | Output label does not lose relevant source categories or restrictions. |
| **Projection allowed subset** | Output has only approved fields; each retained field has accurate provenance. |
| **Same-tenant compose** | Higher input sensitivity is not lowered without authorized declassification. |
| **Category union** | When JOIN does not transform content, categories of contributing fields are retained. |
| **Purpose intersection** | Output is not granted purposes disallowed by its sources. |
| **Unknown monotonic fallback** | Increasing uncertainty never makes output permissions broader. |
| **Label upgrade** | Making a source more restricted does not widen permitted egress without review. |
| **Schema extension** | New unapproved fields do not automatically appear in outputs. |
| **Actor restriction** | Reducing actor privileges does not expose additional fields/records. |
| **Replay idempotency** | Duplicate events do not delete/roll back newer label decisions. |

### Note on applicability conditions

A **reviewed declassified aggregate** may legitimately carry a lower output label than the source, so do not mechanically enforce "output sensitivity always >= source" for *every* transformation. Instead, the more accurate property is: **no downgrade without a valid decision covering the transform, purpose, source versions, and recipient**.

### Input generator

Generate synthetic fieldsets with categories, sensitivities, purposes, `tenantRef`s, and transform types. Include **empty purpose intersections, unknown labels, conflicting restrictions, old versions, and unavailable registry** cases. Do not use production PII to generate these fixtures.

## 41. CI/CD release gate: blocking label drift before deploy

A migration might add a field without classification; a new serializer might emit an uncontracted field. CI gates must compare **source schema → field registry → lineage mappings → output contract → integration tests**.

### Pipeline

~~~mermaid
flowchart TD
  S["Code/schema/connector change"] --> I["Discover changed assets and data edges"]
  I --> C["Compare source labels and versions"]
  C --> M["Check output field mapping, purpose and recipient"]
  M --> P["Run propagation oracle and permission tests"]
  P --> O["Inspect serialized payloads, sinks and artifact coverage"]
  O --> G{"Critical gaps or unapproved downgrade?"}
  G -->|Yes| B["Block external release; owner review"]
  G -->|No| R["Publish approved policy/contract versions"]
  R --> MON["Monitor runtime drifts, replays and new copies"]
  MON --> CH{"Material change or critical finding?"}
  CH -->|Yes| I
  B --> FIX["Fix mapping or obtain scoped decision evidence"]
  FIX --> C
~~~

### Release gates must not rely on one historical PASS

When schema v5 adds a field, a PASS test from v4 is insufficient. Gates must bind **changed code revision, source schema version, label vocabulary version, output contract/consumer version, and effective policy version**. Otherwise, older results are merely historical evidence.

### Do not forget post-deployment

CI tests can simulate configs, yet **runtime SaaS vendors, dynamic feature flags, credential grants, and network routes** can change after release. Continuous control monitoring must reconcile **observed producer/consumer versions, recipient lists, current labels, and copy registries**.

## 42. End-to-end test matrix for Test label propagation

| Scenario | Expected outcome |
| --- | --- |
| Column `customer.contactEmail` tagged CONFIDENTIAL | Trusted source registry returns accurate category/label/version. |
| Column renamed without field mapping | Detect unknown/stale lineage; no auto PUBLIC. |
| DB adds `identityDocumentRef` | Migration gate blocks unreviewed external output. |
| Table has INTERNAL and RESTRICTED fields | Table/copy handling meets the most sensitive readable source. |
| Sensitive field in nested JSON array | Nested path detected and unneeded output blocked. |
| JSON payload has dynamic unknown property | `RESTRICT_AND_REVIEW`, not auto-serialized. |
| SQL view selects only status | Output label matches field; sensitive source retains classification. |
| SQL join `order` + `contactEmail` | Output carries CONTACT/CONFIDENTIAL and matching scope. |
| SQL join tenant A and B data with no common purpose | Deny or explicit review; do not mix scopes unconditionally. |
| SQL UNION rows with different purposes | Row-level restrictions are not lost. |
| ETL `GROUP BY` creates single-subject group | Aggregate does not become PUBLIC automatically; inference review. |
| Mask email while keeping deterministic hash | Not considered anonymous; linkability remains under review. |
| Tokenized ID with mapping vault | Mapping/key access and separate lifecycle verified. |
| AI summary preserves contact info | Actual output reclassified based on content. |
| RAG retrieves tenant B chunk for user A | Deny before model; do not rely on prompt. |
| Search index document loses source label | Stale/unknown → restrict, not broad search. |
| Source field label raised INTERNAL→RESTRICTED | Cache/index/API updated/gated per current decision. |
| Consumer receives label v3 after v5 | Do not roll back protection decision. |
| Duplicate CDC label update event | Idempotent; no erroneous metadata/copy created. |
| CDC sends full before-image | Payload scan detects raw sensitive fields out of scope. |
| Tombstone event not processed by consumer | Deletion lineage test fails; remediation. |
| Replay v1 event holding raw PII | Apply version-aware/current restrictions; do not publish to v2 recipient outside rights. |
| Kafka producer missing schema version | Quarantine/restrict; do not default to low sensitivity. |
| Kafka topic ACL grants unapproved consumer | Consumer denied or event projected per audience. |
| Partner webhook needs order status only | No `contactEmail`, `identityDocumentRef`, or `paymentToken`. |
| REST controller returns JPA entity instead of DTO | Exact serialized fieldset test catches extra fields. |
| GraphQL root authorized but nested field sensitive | Resolver-level field check denies. |
| GraphQL alias/fragment requests contact | Does not bypass field authorization. |
| gRPC `FieldMask` requests `identityDocumentRef` | Requested selection does not widen permissions beyond allowlist. |
| SSE stream starts authorized, user loses access | Stop publishing protected events. |
| GET error contains full customer object | Error response contract/sink scan FAILS. |
| HTTP header/`Content-Disposition` contains email | Representation scan detects out-of-body field. |
| ORM logs contain bound `contactPhone` | Telemetry policy test FAILS. |
| Metrics labels use real `customerRef` | Data minimization/label audit finding. |
| CDN serves support role cached response to customer | Cache scope mismatch detected; deny/revalidate. |
| Materialized view has not refreshed classification | Mark STALE/restrict external egress. |
| PDF blacked out visually but text layer remains | Content inspection fails; do not declassify. |
| OCR output contains document number | Inherit category/label from content and source. |
| Attachment download URL allows reading raw doc | Capability/permission test; do not assume metadata is safe. |
| QA clone from production tagged T0 synthetic | Provenance mismatch; do not downgrade. |
| CI artifact screenshot contains raw PII | Post-test artifact scan blocks publication. |
| Backup holds source deleted after capture | Restore reconciliation blocks re-serving restricted data. |
| Replica in unapproved region | Recipient/region propagation violation. |
| Vendor adds AI subprocessor | Material recipient change triggers re-review. |
| Vendor logs receive raw tool output | Unknown sink/copy finding; restrict processing. |
| Registry unavailable during public export | Safe default deny/restrict. |
| Caller sends `label=PUBLIC` to read record | Do not trust client-provided downgrade. |
| Source label and output label conflict | `CONFLICT`/`REVIEW_REQUIRED` if no decision exists. |
| Aggregation has approved declassification | Exact transform/version/recipient allowed within scope. |
| Declassification approval expired | Revalidation/deny before output egress. |
| New data category absent from vocabulary | Fail safe and owner review. |
| Field classification accurate but user B reads tenant A | Security enforcement FAIL; do not mark suite PASS. |
| Metadata missing while API denies | Governance propagation FAIL; do not mask finding. |
| Internal→vendor consumer label mapping changed | Mapping version test and feature approval. |
| `DATA DELETE` on source while DLQ retains raw record | Per-copy lifecycle finding. |
| Unknown format encrypted archive in export | `DECRYPT_UNAVAILABLE`/`PARTIAL_COVERAGE`, not CLEAN. |
| Two copies have different labels after transform | Reconcile provenance/decision before concluding bug vs valid. |
| Existing test result PASS on v4 while deploying v5 | Release gate requires evidence for current versions. |

### How to implement the matrix

**Unit tests** check composition rules and expected decisions. **Integration tests** check SQL/JPA, serializers, brokers, OAuth/RLS, caches, and scanners. **End-to-end tests** trace **synthetic source → transform → API/event/output → logs/copies/recipients** with both authorized and denied actors. **Lifecycle tests** use synthetic correction/deletion/restore/replay without touching real customer records.

### PASS must accompany coverage

Reports must record **which source schemas, output versions, actors, tenant pairs, file formats, recipients, regions, and sinks were tested**; do not claim "all data flows" when only a few paths were observed.

## 43. Metrics and detecting label propagation drift

Metrics/KRIs should reflect **lineage quality, tested edges, runtime enforcement, and copy states**, rather than merely counting tagged tables.

| Metric | Meaning | Investigation direction |
| --- | --- | --- |
| **Label coverage by field path** | Number of stable fields/JSON paths with a decision | New unclassified fields. |
| **Source-to-sink edge coverage** | Data edges with mappings and tests | Shadow exports/SDKs/logging. |
| **Unknown label rate** | Output assets with undetermined classification | Schema/registry/parser gaps. |
| **Stale label decision count** | Source/output/policy version mismatches | Migrations or CDC lag. |
| **Unapproved downgrade attempts** | Transforms lowering labels without approval | Masking/aggregate logic drift. |
| **Conflicting purpose/tenant edge count** | Data joins lacking common scope | Cross-tenant leakage risk. |
| **Forbidden field egress findings** | Raw sensitive fields reaching out-of-contract consumers | DTO/serializer/SDK drift. |
| **Negative authorization test pass** | Denied roles/tenants blocked | Bypasses via cache/RLS/credentials. |
| **Runtime/metadata mismatch** | Accurate label but wrong permission or payload | Controls not bound to classification. |
| **Reclassification propagation lag** | Time from source decision to downstream state | Stale index/cache exposures. |
| **Event replay rollback findings** | Lower versions affecting newer policy | Ordering/dedup/replay logic. |
| **Backup/copy classification coverage** | Snapshots/exports/logs with effective labels and owners | Overlooked historical sensitive data. |
| **Lifecycle reconciliation backlog** | Copies missing correction/deletion/hold | Subject request/restore gaps. |
| **Partial content scan coverage** | Unsupported OCR/binaries/archives | False CLEAN claims. |
| **Vendor recipient change count** | New subprocessors/regions/features | Re-review and egress approval. |
| **Unowned lineage edges** | Edges lacking data/control owners | No one resolving missing restrictions. |
| **Current-version test coverage** | Test results matching current producer/schema/policy versions | Historical passes reused incorrectly. |
| **Declassification decisions near review** | Approvals requiring re-evaluation | Overbroad, stale, or changed purpose. |
| **Test artifact secret/PII canary hits** | Leaks into CI/reports/SaaS | Logging/artifact publishing defect. |
| **Disposition evidence completeness** | Copies with confirmed lifecycle states | Unsupported deletion claims. |

### Do not use email/`customerRef` as metric labels

Use **`assetRef`, `categoryRef`, `edgeRef`, `policyVersion`, `environmentRef`, finding severity, and `reasonCode`**. Do not attach PII or credentials to metric dimensions, lest the metrics backend itself become a secondary leak.

### How is coverage measured?

State clearly **the denominator from the discovered inventory**, counts of unknown/unobserved connectors, and observability limits. If a dashboard shows 100% edges PASS while a new vendor is receiving raw events missing from the inventory, the percentage reflects only an incomplete catalog, not real safety.

## 44. Runbook when labels are lost, improperly downgraded, or unenforced

When data label propagation fails, distinguish **metadata-only drift** from **actual or potential data disclosure**. Do not merely patch a text label and close the finding.

### Procedure

1. **Triage:** identify `assetRef`/`fieldRef`, source/target versions, transform, categories, sensitivity, affected purpose/recipient/tenant, policy decision, and confidence; do not paste raw PII into tickets.
2. **Contain:** block external egress, exports, unsafe subscriptions, or cache serving within the necessary scope; protected internal operations may continue.
3. **Identify root cause:** schema drift, missing mapping, default serializer, stale cache, self-asserted label, join inference, vendor feature, outage, or replay.
4. **Discover affected copies:** primary, derived tables, search/vector indexes, API logs, CDC topics/DLQs, external SaaS, file exports, backups, and CI artifacts.
5. **Assess actual disclosure:** who could read or did read it, time window, categories/records/tenants, direct vs inferred, confirmed vs potential exposure.
6. **Correct registry/contract:** reclassify at the trusted source, fix field mappings, emit invalidation events, update transform decisions and explicit audience contracts.
7. **Enforce immediately:** update effective IAM/role/field policies, webhook/recipient filtering, and disable unsafe exports or features; do not wait for metadata batches to finish if egress is exposed.
8. **Handle lifecycle:** apply corrections/deletions/holds/current restrictions to copies/replays/restores per policy.
9. **Verify:** retest serialized fields, negative tenants, cache invalidation, event ordering, logs/sinks, and vendor scope; record untested gaps.
10. **Prevent recurrence:** migration gates, consumer contract reviews, owners, monitoring, incident timelines, and exception expiries.

### Special case: label is accurate, yet data leaked

If an event carries label RESTRICTED while a broker ACL lets a public consumer read it, **fix the ACL/scope and investigate recipients/copies**, not just the event label. If a usable secret was emitted, coordinate with the secret owner to **revoke/rotate** appropriately; removing the field from an API does not invalidate an exposed secret.

### Evidence states

Record **`SOURCE_FIXED`, `EGRESS_BLOCKED`, `CACHE_INVALIDATED`, `DOWNSTREAM_RECLASSIFIED`, `VENDOR_NOTIFIED`, `COPIES_PENDING`, `PROVIDER_ATTESTED`, `VERIFIED_IN_SCOPE`**. Do not claim all copies deleted when Git history, third-party backups, or consumer downloads lack proof.

## 45. Case study: lost labels on a multi-tenant ordering pipeline

An e-commerce platform runs a **Spring Boot API**, **PostgreSQL**, **CDC → Kafka**, **data warehouse**, **support SaaS**, and an **AI order-status assistant**. The team is implementing data classification to minimize data across the lifecycle. Learners act as **data protection engineer + test engineer**.

### Data sources and intended classification

~~~text
PostgreSQL SoR:
  orders:
    tenantRef
    orderRef               LINKABLE_IDENTIFIER / INTERNAL
    customerRef            LINKABLE_IDENTIFIER / CONFIDENTIAL_IN_CONTEXT
    status                 OPERATIONAL / INTERNAL
    updatedAt              OPERATIONAL_TIMESTAMP / INTERNAL
    deliveryAddress        LOCATION + CONTACT / CONFIDENTIAL
    internalRiskScore      INFERRED_PROFILE / RESTRICTED_BY_PURPOSE
    identityDocumentRef    IDENTITY_DOCUMENT_LINK / RESTRICTED

  customer_profile:
    tenantRef
    customerRef            LINKABLE_IDENTIFIER
    contactEmail           CONTACT / CONFIDENTIAL
    contactPhone           CONTACT / CONFIDENTIAL
    verificationState      INFERRED_IDENTITY_STATE / CONFIDENTIAL

  support_ticket:
    tenantRef
    ticketRef              TICKET_IDENTIFIER / INTERNAL
    customerRef            LINKABLE_IDENTIFIER
    message                FREE_TEXT / CONTENT_REVIEW_REQUIRED
    attachmentRefs         POSSIBLE_SENSITIVE_DOCUMENTS

Approved purpose/recipient mapping:
  Customer order list:
    orderRef, status, updatedAt
    owner/tenant scoped

  Carrier shipment:
    shipmentRef, required address scope, contact relay
    active shipment only

  Merchant webhook:
    merchantOrderRef, orderStatus, occurredAt
    no contact, identity, payment or risk fields

  Support SaaS:
    ticketRef, category, status, approved excerpt, relay
    no full customer profile or identity document

  BI daily metrics:
    dayBucket, regionBucket, approved counts/rates
    reviewed inference risk, no raw customer records

  AI getOrderStatus tool:
    orderRef, status, ETA
    end-user authorized, no raw profile
~~~

### Actual deployment topology

~~~text
orders + customer_profile
  -> Spring Data JPA / REST / GraphQL / AI tool
  -> CDC topic orders-changelog-v1
  -> Kafka consumer builds warehouse.order_customer_join
  -> BI dashboard and CSV exporter
  -> support service syncs tickets to SaaS

Shared infrastructure:
  API gateway logs request/response for debugging
  Kafka has DLQ + replay history
  warehouse has materialized views + export bucket
  CDN caches some order responses
  CI nightly job loads test fixtures into QA clone
  full DB backups and WAL are retained
~~~

### Changes that occurred

~~~text
Change A:
  database migration adds identityDocumentRef to orders
  catalog field label is missing for 36 hours
  generic JPA entity serializer automatically emits field

Change B:
  CDC connector publishes full before/after row
  Kafka event schema v2 includes identityDocumentRef
  topic header still declares dataClass=INTERNAL from v1

Change C:
  warehouse joins orders + customer_profile on customerRef
  output table inherited only "orders.status=INTERNAL" tag
  query is available to analytics service account with export permission

Change D:
  BI aggregates counts by tiny region + exact minute
  team automatically marks aggregate PUBLIC
  some groups have count=1, repeated filters enable differencing

Change E:
  support SaaS AI summary feature is enabled
  ticket messages sent to additional model provider
  vendor recipient and retention register are not updated

Change F:
  user A is support agent for tenant A
  an API cache uses only orderRef and route as key
  user B from tenant B receives user A's cached representation

Change G:
  data owner upgrades contactEmail handling and restricts a ticket
  registry emits labelVersion=5
  a delayed Kafka replay later applies labelVersion=3
  search index continues to serve restricted ticket text

Change H:
  a subject receives an approved contact correction/deletion decision
  source row is updated, but old values exist in warehouse,
  support SaaS, DLQ, nightly QA snapshot and backup restore chain

Change I:
  JUnit tests confirm all source table columns have a tag
  dashboard shows "100% classified"
  no negative recipient tests, no actual payload scans
~~~

### Exercises for learners

1. Draw a **data-flow graph** with sources/transforms/destinations and mark all **hidden sinks/copies**.
2. Identify **labels and purpose restrictions** that must propagate per field and output form.
3. Classify A–I as **missing label, stale version, wrong composition, unauthorized downgrade, enforcement failure, copy lifecycle gap, or combination**.
4. Design **test oracles** for SQL projection, CDC before/after, Kafka headers, warehouse join, aggregate, API DTO, SaaS, and AI tool.
5. Identify behaviors that must **deny/restrict immediately** pending new approval.
6. Write **negative tests** with synthetic tenants A/B and banned field canaries.
7. Design a **schema migration gate** so new fields do not auto-emit via serializers/CDC.
8. Propose a **policy for out-of-order label events**, current-version reads, and reconciliation.
9. Propose checks for **small-group/repeated-query inference** on aggregates.
10. Test **current deletion/correction decisions** across materialized views, SaaS, and restores.
11. Distinguish when to **keep an internal pipeline restricted** vs when to block **external egress**.
12. Describe **metrics, coverage, evidence, and owners** proving each finding is addressed.
13. Distinguish **source label classification** from **read/export permissions** of downstream accounts.
14. Identify which test suites can run on **T0 synthetic fixtures** rather than QA clones holding production data.
15. Write a report that does not claim "all copies deleted" when vendor backups lack evidence.

## 46. Reference solution guide for the case study

### Step 1 – Build the graph and uncover uninventoried edges

Create nodes for **`orders`/`customer_profile`/`support_ticket` SoRs**, JDBC/JPA service, REST/GraphQL/AI tool outputs, Kafka before/after events, DLQ/replay, warehouse joined table, BI aggregate, CSV exporter, SaaS AI processing, logs/APM, CDN, QA snapshot, and backups. Each edge records **producer version, source/target `fieldRef`s, transformation, purpose, recipient, region, owner, and copy retention**. Unverified edges remain **UNKNOWN**, never assumed absent.

### Step 2 – A: new field `identityDocumentRef` must fail-safe

Migration adds an ID document reference while the **catalog has not been approved**. CI must detect unclassified columns/JSON paths and **prevent serialization/public egress**, even if generic entity mappers auto-copy properties. Add **stable `fieldRef`, category `IDENTITY_DOCUMENT_LINK`, policy-aligned sensitivity, purpose restrictions, data owner decision**, and fix the controller to use explicit DTOs/projected SQL. Fixing metadata alone is insufficient if the endpoint still emits the field.

### Step 3 – B: wrong CDC label/header and full before/after

Event v2 contains `identityDocumentRef` while its header remains INTERNAL from v1: **source/contract mismatch**. Minimize CDC output per use case where feasible; if an internal raw changelog is required, protect the topic by **effective source categories + tenant + purpose/consumer ACL**, never broadcasting to merchants/BI by default. Test **before-image, bootstrap, DLQ, replay**, and stale labels; never let consumers downgrade labels based on a header string.

### Step 4 – C: JOIN must compose categories and permissions

`warehouse.order_customer_join` holds **CONTACT, LINKABLE_IDENTIFIER, OPERATIONAL** and can infer profiles. Inheriting only `orders.status=INTERNAL` is wrong. Maintain field lineage for **both `orders` and `customer_profile`**, classify output/join inference, verify the **analytics principal lacks raw contact export**, and separate minimized reports from the full restricted join table. Do not merely edit the table tag while leaving export permissions open.

### Step 5 – D: aggregates do not automatically become PUBLIC

Groups with `count=1` and repeated minute/region filters create **inference/differencing risk**. Use a purpose-reviewed aggregation contract, coarse enough buckets, group suppression/budgets, or statistical safeguards fitting the threat model; do not apply one universal threshold and declare anonymity. Downgrade only after an **approved transformation decision** backed by source versions/recipient/utility/privacy evidence.

### Step 6 – E: AI SaaS creates a new recipient/purpose/copy

Block or restrict **raw AI ticket sync** until **recipient/subprocessor, model feature, region, training/logging/retention, and deletion capabilities** are reviewed. Use **narrow tool responses and ACL-aware retrieval**, test synthetic prompt canaries, and govern label-aware chunk/embedding/summary lifecycles. Do not wait for an annual audit once the data flow has changed.

### Step 7 – F: cache must align with permissions and representation

Caching keyed only by `orderRef`/route causes cross-tenant disclosure. Fix with a **principal/tenant/permission/contract-aware cache policy** or disable shared caching for personalized sensitive responses; verify permissions on cache hit and invalidate on entitlement/label changes. Tests with tenants A/B sharing colliding synthetic `orderRef`s must **never expose each other's data**. An accurate label on cached metadata does not replace enforcement.

### Step 8 – G: reclassification ordering and index

`labelVersion=5` must not be rolled back by `version=3`. Enforce **monotonic version handling/trusted current-policy reconciliation** per contract; derived indexes must be **invalidated/relabeled/reindexed** or blocked from serving actors no longer authorized. Test reordered/duplicate/dropped events and registry outages. Never apply v3 labels to new raw events to widen access.

### Step 9 – H: corrections/deletions and backup copies

Source corrections/deletions must propagate to **warehouse/materialized views, SaaS copies, caches, search indexes, and event replays** within capabilities/valid holds. Backup restore points require **current decision reconciliation before serving**. Production-derived QA clones do not automatically become synthetic; enforce **source/provenance, masking, tenant access, and snapshot/disposition**. Record per-copy states, including **`PENDING_VENDOR_ATTESTATION`/`UNKNOWN_BACKUP_SCOPE`** where unverified.

### Step 10 – I: redefine Definition of Done

"100% source table tags" is only **metadata coverage**. Definition of Done requires **approved field contracts, current lineage edges, transform/declassification reviews, exact serialized outputs, positive/negative consumer/tenant tests, sink scans, cache/replay/restore tests, and copy lineage**. Each test result binds **current schema/policy/label vocabulary versions**.

### Step 11 – Risk-tiered containment actions

**Restricted internal processing** may proceed when within purpose/authority and necessary to avoid disruption, while **blocking external egress, public BI exports, raw AI ticket sync, and cross-tenant cache paths**. Do not blindly re-enable everything after patching metadata: each flow's go-live requires technical proof and authorized acceptance.

### Step 12 – Final decision table

| Path/transformation | Expected decision | Verification test |
| --- | --- | --- |
| Customer order summary | Conditional allow | Exact DTO fields, owner/tenant auth, no raw logs. |
| CDC full row topic | Restricted | Schema/category + topic ACL + before/after/DLQ checks. |
| Merchant status webhook | Allow minimal | Recipient-specific event fields, no contact/identity. |
| Warehouse raw join | Restricted | Multi-source label compose, export action denied for BI. |
| BI small-group report | Review/restrict | Inference/differencing and recipient approval. |
| AI raw ticket summary | Suspend/restrict | Subprocessor/purpose/ACL/retention/deletion evidence. |
| Cross-tenant CDN cache | Block | Negative cache hit across tenant A/B. |
| Delayed label v3 event | Reject rollback | Version/order/replay tests. |
| Restore old backup | Restrict before serving | Current deletion/hold/policy reconciliation test. |
| Shared QA production clone | Restrict/review | Provenance, masking, secrets/CI output/TTL tests. |

This is an **educational reference solution**. Real production decisions depend on **contracts, policies, purposes, data owners, applicable regulations, and scoped test results**; never treat a simulated example as operational approval.

## 47. Anti-patterns and common mistakes

| Anti-pattern | Why insufficient or wrong | Improvement |
| --- | --- | --- |
| All tables tagged so propagation PASSES | Node tags do not prove edges/copies | Source-to-sink lineage and runtime tests. |
| Label copied to event header so it is safe | Brokers/consumers do not necessarily enforce | Topic ACLs, recipient/field contracts, and negative tests. |
| Metadata CONFIDENTIAL blocks access by itself | Labels do not automatically grant/deny SQL/API rights | Bind policy to IAM/RLS/serializers/exports. |
| Copying table label on JOIN | Ignores differing fields/tenants/purposes | Compose contributing sources and review inference. |
| Averaging file sensitivity | A single RESTRICTED field remains readable | Protection floor and field-specific restrictions. |
| `max(sensitivity)` solves all constraints | Purpose/region/hold are not linear levels | Compose each dimension separately; deny incompatible. |
| Hash email then auto-PUBLIC | Stable hashes can be linked/guessed | Re-identification/recipient review. |
| Aggregate = anonymous | Small groups/repeated queries can infer | Privacy review prior to declassification. |
| Masked field means whole record is clean | Free text/logs/attachments keep raw PII | Full data path and copy assessment. |
| Low output label means source is low too | Sources/backups retain raw data | Classify every asset and preserve lineage. |
| Testing only JSON body | Headers/errors/filenames/logs still leak | Scan complete representations and sinks. |
| DTO allowlist enough, skip query projection | ORM still loads/caches/logs raw entity | Source-side narrow query where feasible. |
| Trusting client `label=PUBLIC` | Callers can self-downgrade | Trusted server-side classification registry. |
| Missing label treated as PUBLIC | Fail-open on parser/registry errors | `UNKNOWN`→`RESTRICT`/`REVIEW`. |
| New optional API field auto-published | Compatibility differs from privacy approval | Schema/field necessity release gate. |
| Field rename creates new default tag | Loses stable identity and restrictions | Versioned `fieldRef`s/alias mappings. |
| GraphQL root resolver check is enough | Nested fields/aliases can leak | Resolver field auth and selection tests. |
| Client-selected `FieldMask` grants access | Clients can request raw ID docs | Requested ∩ allowed ∩ authorized. |
| Emitting all fields over CDC for easy debugging | Before/after and DLQs carry secrets | Purpose-scoped CDC/ACL/replay controls. |
| Event v3 can overwrite label v5 | Policy rollback via out-of-order events | Version comparison/dedup/reconciliation. |
| Warehouse table carries only `orders` label | JOIN introduces CONTACT/INFERRED data | Multi-source dependency graph. |
| Cache needs no label because it has TTL | TTL does not block serving after revocation | Entitlement/label-aware validation. |
| Search chunks are just technical metadata | Content and embeddings can be sensitive | Content classification + ACL + deletion. |
| Prompting model not to reveal PII is enough | Raw data was already sent to the model | Narrow tool/retrieval inputs before AI. |
| CDN caches by URL only | Cross-user/tenant data mixing | Private keyed representations or no-store. |
| Label on backup suffices for protection | Restore roles/grants may be too broad | Effective restore access + current decisions. |
| QA prod clone treated as T0 synthetic | Copied raw data retains sensitivity | Provenance/masking/approval/TTL. |
| Security logs kept indefinitely | Audit logs still hold PII/copies | Metadata-only logging + record-class retention. |
| Clean scanner result means file is anonymous | Format/coverage/inference limits exist | Coverage, content, and privacy review. |
| Synthetic tests need no isolation | Side effects can send real emails/SMS | Mocks/egress deny/test principals. |
| Testing only authorized users | Does not prove isolation | Denied actors/tenants/recipients. |
| Status 200 means policy is right | Metadata/forbidden fields/copies may be wrong | Exact outputs + source/recipient negative tests. |
| One historical PASS applies to all releases | Schemas/contracts/policies change | Bind evidence to current versions. |
| One `count(*) = 0` proves no copies exist | Untracked sources/sinks missing from catalog | Discovery and external evidence. |
| Downgrading because function is named `sanitizeData` | Transform output may still be linkable | Independently approved reclassification. |
| Updating source label fixes all downstream | Caches/indexes/replays/vendors stay stale | Propagation monitoring/reconciliation. |
| Deleting DB row means all copies are gone | Backups/DLQs/exports hold data | Per-copy lifecycle evidence. |
| Vendor receiving classification string = compliant | Vendor controls/mappings unverified | Contract, field, action, region, and actual tests. |
| Using real PII as test canary | Creates unnecessary disclosure | Inert synthetic values and scope-limited tests. |
| Labels are PUBLIC info shareable everywhere | Labels can reveal policy/asset internals | Metadata access and recipient minimization. |
| Recording VERIFIED without vendor evidence | Attestation differs from direct observation | Clear scope/limitations/UNKNOWN. |
| Reporting only overall PASS/FAIL | Hides separate metadata or runtime failures | Split dimensions, evidence, and remediation. |

## 48. Self-assessment checklist and learning outcomes

### Design checks before writing tests

- Do I understand how **Test label propagation** differs from classifying a single table/column?
- Do I recognize **category, sensitivity, purpose, tenant, record class, residency, retention, restrictions, and provenance** as separate dimensions?
- Do I use a **trusted label registry** rather than trusting client-declared labels?
- Do I have **stable `fieldRef`/`assetRef` and schema/label/policy versions**?
- Have I defined **source, transformation, destination, owner, consumer, and recipient** for each edge?
- Do I have a **lineage graph** covering DB, API, CDC, broker, warehouse, cache, logs, search, AI, backups, vendors, and QA?
- Do I distinguish **asset metadata labels** from **runtime access controls**?
- Do I have an **independent oracle** defining expected labels/permissions rather than comparing output to itself?
- Do I know which transforms perform **COPY, PROJECT, JOIN, UNION, AGGREGATE, MASK, TOKENIZE, DERIVE**?
- Have I avoided assuming **`max(sensitivity)`** handles every purpose/tenant/region constraint?
- Do I recognize that **JOIN/derived inference** can raise risk even from low-labeled sources?
- Do I recognize that masking/hashing/tokenization/aggregation **are not automatically anonymous**?
- Where declassification is permitted, is there an **owner decision/evidence bound to transform and recipient**?
- Do I have defaults for **UNKNOWN/MISSING/STALE/CONFLICT** and registry outages?

### Technical and data-flow testing

- Do **projection** tests prove unneeded fields **are actually omitted**, not just hidden in UI?
- Do **SQL JOIN/UNION** tests cover source categories, tenant, and purpose compatibility?
- Do **ETL/ELT/materialized view** tests verify source lineage and output classification review?
- Do **CDC snapshot/before/after/tombstone** tests verify versioned labels and event controls?
- Do **Kafka topic ACL, consumer permission, and DLQ/replay** tests use synthetic data?
- Do **REST/GraphQL/gRPC** tests check actual fields, nested paths, client selectors, and negative permissions?
- Do **SSE/WebSocket** tests check revocation/revalidation on late-emitted events?
- Do tests cover **headers, errors, attachments, exports, mobile/browser caches**, not only JSON bodies?
- Do **logs/APM/metrics/ORM SQL bind** tests confirm no raw contact/identity/secrets leak outside scope?
- Do **PDF/image/OCR/unstructured content** tests cover metadata/text layers and scan coverage?
- Do **search index, embeddings, AI prompts, retrieval, and generated summary** tests enforce source/current ACLs?
- Do **backup/restore** tests verify current labels, deletions, corrections, holds, and tenant scope?
- Do **SaaS/subprocessor/AI feature** tests re-check when recipients/regions/purposes change?
- Do **QA/CI fixture** tests ensure raw production data never becomes T0 merely due to file path?
- Do **all known copies** carry labels/owners/retention/rights, including historical/versioned copies?
- Are **cross-tenant/unauthorized actors** blocked from reading even low-sensitivity fields?
- Are **READ vs EXPORT** and field-level policies tested rather than role names alone?

### Versioning, time, and failure testing

- Do **ADD/RENAME/DROP/NEST field** tests prevent accidental label loss or downgrades?
- Do **schema evolution/legacy event version** tests prevent emitting new unapproved fields or old raw payloads?
- Do **out-of-order, duplicate, delayed, and lost event** tests verify dedup/reconciliation?
- Do **upgraded source label** tests ensure downstream derived/cache/index restrictions update?
- Do **registry outage** tests prevent public egress fail-open?
- Do **stale cache or materialized result** tests verify no unauthorized serving?
- Do **correction/deletion/hold** tests reconcile at outputs and restores?
- Do **unknown file format/partial scan** tests report bounded states instead of CLEAN?
- Do **release gates** pin current versions of source, transform, policy, and output?
- Do **runtime vs governance** assertions report separate outcomes with sufficient negative cases?

### Evidence, operations, and response

- Do I have a **manifest per edge/version/test run** comparing expected vs observed metadata?
- Do I retain **policy YAML, source field mappings, SQL catalog/test results, code tests, and run evidence**?
- Do I measure **label/lineage coverage, drift, forbidden egress, lag, copy lifecycle, and remediation backlog**?
- Do I understand coverage is meaningful only against **discovered inventories and actual sinks**?
- Do I avoid creating new PII/secrets when logging findings or taking screenshots/debugging?
- Do I have a runbook: **contain → trace copies → reclassify → enforce → reconcile → verify**?
- Can I distinguish **OBSERVED, VENDOR_ATTESTED, PARTIAL_COVERAGE, UNKNOWN, and VERIFIED_IN_SCOPE**?
- Do I avoid claiming **all copies deleted** if vendors/backups/Git history lack evidence?
- Can I explain why **an accurate label does not by itself prove the recipient is authorized**?
- Can I articulate **which data flows were tested, which remain UNKNOWN, and who owns closing each gap**?

### Minimum required artifacts

1. **Data map and classification inventory:** stable field/asset refs, data categories, source labels, lineage/recipient/copy maps, and current schema/label versions.
2. **Propagation and decision contracts:** mappings for each COPY/PROJECT/JOIN/AGGREGATE/MASK/DERIVE, expected label rules, purpose/tenant/recipient policies, and declassification decisions.
3. **Executable verification:** synthetic fixtures, Java/JUnit unit tests, SQL/CDC/API/message/AI/copy integration checks, metamorphic properties, and serialized-output negative tests.
4. **Operational evidence:** CI gates, actual runtime observations, test manifests, monitoring, drift/incident handling, retention/deletion/restore reconciliation, and limitations.

Without **(1)**, tests cannot know which edges exist. Without **(2)**, pipelines can improperly downgrade labels. Without **(3)**, policy stays on paper while data leaks over real paths. Without **(4)**, stale PASS results fail to reflect current sources/versions/recipients or historical copies.

**Expected learning outcomes:** learners can **design and execute Test label propagation** within the data protection/classification/minimization module scope; build source-to-sink graphs and test oracles across **category, sensitivity, purpose, tenant, recipients, and lifecycle**; verify propagation across **SQL/ETL/CDC/Kafka/REST/GraphQL/gRPC/AI/search/logs/backups/vendors/QA**, detect **missing, stale, conflicting labels, unauthorized downgrades, and enforcement failures**, and author **policy YAML, evidence JSON, SQL catalogs, Java/JUnit tests, pseudocode, Mermaid workflows, metrics, E2E test matrices, incident runbooks, and case studies** to verify systems do not emit data outside scope.

**Conclusion:** Label propagation testing does not finish when a field receives a label or a tagging job succeeds. You may conclude **PASS within verified scope** only when labels match provenance and transforms, permissions/recipients/purposes are enforced at runtime, copy lifecycles are managed, and evidence is clear enough to trace. The goal is **verifiably right labels, right sources, right transformations, right recipients, right permissions, and right lifecycle**.
