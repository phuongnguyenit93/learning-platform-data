# Static masking – Masking and transforming data statically before creating usable copies

**Static data masking (SDM)** is the process of **transforming data within a dataset or copy created for subsequent use** to reduce the recipient's ability to identify original sensitive values while preserving traits needed for an approved purpose. Unlike a UI presentation mask, **static masking outputs are written to a transformed dataset**; users or systems consuming that copy do not need direct read access to the source to see masked values.

For example, a development team needs to test an ordering flow with customer–order–support-ticket relationships. They do not need real addresses, active phone numbers, customer emails, auth tokens, or sensitive complaint text. A static masking workflow can produce a copy using **consistent fake identifiers**, fake addresses, example-domain emails, and policy-shifted timestamps, while **foreign keys and order-state logic** remain intact for testing.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this lesson belongs to the **Masking and redaction** chapter and connects static masking to **inventory, sensitivity classification, purpose definition, collection/processing/storage/sharing limits, retention, deletion, and protecting logs, copies, backups, and test data**. The question is not merely "did we replace customer names with XXX?", but **whether the new copy needs to exist, whether it still exposes anyone, whether it preserves required logic, and who governs its lifecycle**.

> **Core principle:** static masking must happen **before data leaves authorized processing boundaries**, following per-field and relational policies; simultaneously, both **utility** and **re-identification risk** must be verified. A masked copy **is not automatically anonymous data**, does not become `PUBLIC` by itself, and must not be kept indefinitely.

## 1. What is static masking?

Static masking produces a transformed representation, typically used for development/test environments, analytics snapshots, training, integration testing, or scoped data exchanges. Original values in the **System of Record (SoR)** are not necessarily modified. Results may be stored in another database, export file, data product, or fixture set.

| Component | Source | After static masking |
|---|---|---|
| Customers | `customerRef`, real name, email, phone, address | `customerRef` mapped consistently; fake name/email/phone suited to goal. |
| Orders | `orderRef` linking `customerRef` and status | Customer/order IDs transformed while parent–child links stay valid. |
| Tickets | Free text with identifying details, attachments | Text replaced/sanitized per rules; high-risk attachments dropped or handled separately. |
| Timestamps | Identifying business dates/times | Milestones generalized or shifted consistently if needed. |
| Credentials | Production API keys, session tokens, or password hashes | Never copied; replaced with independent test secrets or disabled. |
| Operational metadata | IP, user-agent, file paths, object keys | Keep only metadata needed for tests and treat linkable parts. |

**Static does not mean permanently anonymous.** Individuals can still be inferred from a static masked copy via indirect identifiers, rare attributes, distinctive relationship graphs, or leaked mapping tables.

### Desired properties

- **Source remains untouched unexpectedly:** jobs do not run `UPDATE` on the SoR just to produce test data.
- **Target excludes unneeded sensitive fields:** outputs are deliberately selected and transformed.
- **Data relationships remain usable:** foreign keys, constraints, and business states needed for tests stay valid.
- **No arbitrary reversal paths:** mappings/secrets, if any, stay in a separate trusted zone, never bundled with outputs.
- **Verification evidence exists:** checking content, schemas, relationships, re-identification risk, and retention.

## 2. Why use static masking instead of raw production clones?

Copying production verbatim into lower-privilege environments spreads personal data where it is unneeded. Backups, developer laptops, CI artifacts, test screenshots, exception logs, and vendor accounts can retain data long after a task finishes.

| Need | High-risk approach | Preferred design |
|---|---|---|
| Testing order flows | Clone entire production database | **Synthetic first**; if real data is unavoidable, extract within scope and static-mask inside a trusted zone. |
| Customer demos | Show real tickets/profiles and mask names in UI | Purpose-built demo dataset, masked and verified against out-of-policy leaks. |
| Performance testing | Extract all personal info just for row volume | Synthetic data with matching structure/distributions; large-scale synthetic when feasible. |
| Business reporting | Export raw CSV and ask recipients to anonymize | Aggregate at source, or transform prior to egress if row-level is genuinely required. |
| Partner testing | Send full customer profiles | Fake test payloads and verified schemas/contracts. |
| Bug analysis | Paste real data into issue trackers | Minimal reproductions, log metadata, and authorized cases only. |

**Synthetic data** is usually the first choice when sufficient to reproduce tests; static masking fits better when **correlation patterns, distributions, or business states** cannot yet be met by generated data. Choices must be justified by purpose, never convenience.

## 3. How static masking differs from dynamic masking, redaction, and anonymization

| Technique | Does source change? | Output and timing | Risks to watch |
|---|---|---|---|
| **Static masking** | Usually no SoR edit; writes a transformed copy | Persisted and reused | Indirect identifiers, mappings, free text, auxiliary data leaks. |
| **Dynamic masking** | Usually no; controls display at query time | Applied at response/query time | Other APIs, exports, caches, or admin roles may see plaintext. |
| **Redaction** | May strip/obscure content in a specific output | Removes sensitive parts from text, images, files | Overlay-based visual redaction leaves underlying data intact. |
| **Tokenization/pseudonymization** | Replaces values with tokens, possibly with mappings | Usable in static copies or runtime | Stable tokens remain linkable; vaults/mappings are secrets to protect. |
| **Encryption** | Stores ciphertext decryptable via keys | Protects confidentiality at rest/in transit per design | Parties with decrypt access still read originals; does not reduce collected fields. |
| **Aggregation** | Produces group-level outputs | Metrics/cohorts instead of row-level | Small groups/differencing can expose individuals. |
| **Anonymization** | Aims to prevent identification under applicable criteria | Requires risk and context assessment | Masking alone never proves anonymity. |

For instance, replacing emails with `user-123@example.test` in a saved dataset is static masking. Showing `a***@example.test` to staff on each request is dynamic masking. If originals sit in attached PDFs or traces, **both may still be insufficient**.

### Static masking is not source deletion

An enterprise required to preserve transaction records can validly retain the SoR while creating transformed test copies to restrict reads in dev environments. Having masked copies never excuses ignoring deletion, correction, or retention on the **source or other copies**.

## 4. Threat model for a masked dataset

Safety depends on what recipients can do with the dataset and what external information they hold.

| Threat scenario | What can leak | Controls to evaluate |
|---|---|---|
| Developer inspects test file | Real emails, phones, addresses, free-text tickets | Field allowlists, static transforms, output tests. |
| Recipient joins with public data | Timestamps, regions, occupations, or rare transactions | Coarsen precision, suppression, sampling, re-identification reviews. |
| Mapping table leaks | Fake codes link back to real `customerRef` | Keep mappings in trusted zone with separate permissions and TTL. |
| HMAC salt/secret leaks | Recomputes pseudonyms over small value domains | Separate key custody, entropy evaluation, token scoping. |
| Vendor downloads copy | Dataset replicates to other storage/logs/backups | Recipient scope, contracts, retention, export limits. |
| Dataset reused across projects | Same pseudonyms build cross-context profiles | Domain separation by purpose/dataset, linkage policies. |
| Tests send real emails/SMS | Synthetic IDs still point to live contact channels | Non-routable test domains/endpoints, safe-send sandboxes. |
| Copy holds production secrets | Credentials usable against real environments | Strip/rotate secrets, never mask just a few characters. |
| PDF image covered with rectangles | Underlying data extractable from text layer/metadata | True document redaction and verify text/OCR/layers. |

**Harm** goes beyond exposing names: individuals can be identified via rare transaction histories, old contacts can receive erroneous messages, or live tokens can enable unauthorized access.

Never declare "anonymized" just because `grep` for emails finds nothing; assess **linkability, sharing context, and indirect attributes**.

## 5. Deriving requirements from purpose and data inventory

Before writing masking scripts, answer: "What does this test or report genuinely need to simulate?"

### Example necessity matrix

| Data asset/field | Order-flow test | Delivery demo | Weekly SLA analytics |
|---|---|---|---|
| Order status | Needed | Needed | Needed as metrics. |
| Customer–order link | Needed | Possibly needed | Usually needs no raw `customerRef`. |
| Real recipient name | No | No | No. |
| Real email/phone | No | No | No. |
| Full address | May need **valid fake address** | Needs **fake address** | No. |
| Order value and product type | Needed if testing pricing/promos | Weight/region may suffice | Aggregated by approved groups. |
| Ticket free text | Unneeded for order test | None or synthetic | No; use category/count. |
| Credentials/payment secrets | No | No | No. |
| Detailed timestamps | Needs test event ordering, not real dates | Illustrative latencies | Reporting period only. |

Purpose dictates **which columns, how many rows, and which statistical traits** to keep; not every use case should share one broad masked dataset.

### Metadata to track per asset

- **`assetRef`, `recordClass`, `sourceOfRecordRef`:** trusted source and data category.
- **`fieldName`, `category`, `sensitivity label`, `labelVersion`:** content-based risk tier.
- **`businessPurposeRef` and `recipient`/`environment`:** who consumes it and why.
- **`transformRuleRef` and `policyVersion`:** approved handling method.
- **`relationship`/`dependency`:** foreign keys, joins, event ordering, derived fields.
- **`sourceVersion`/`snapshotRef`:** extraction point for correctness traceability.
- **`retention`/`dispositionRef` and `owner`:** when the copy expires and who is accountable.
- **`verificationEvidenceRef`:** checks completed prior to sharing.

**New fields lacking policies must never default to "keep verbatim."** Unknown fields must be classified or blocked/quarantined before creating target copies.

## 6. Key dimensions of a static masking policy

| Policy dimension | Question | Example |
|---|---|---|
| **Target scope** | Which datasets, tenants, periods, and records? | Only orders matching approved test scenarios. |
| **Recipient** | Who consumes the output? | QA team, vendor integration sandbox. |
| **Purpose** | Which test/analysis needs the data? | `ORDER_FLOW_REGRESSION`. |
| **Field action** | Keep, drop, substitute, coarsen, or aggregate? | `DROP paymentToken`; `REPLACE email`; `GENERALIZE location`. |
| **Relationship** | Which fields must stay consistent for JOINs? | `customerRef` across customers/orders/tickets. |
| **Format constraints** | Must values retain formats/types? | Valid test emails, region codes for shipping logic. |
| **Temporal behavior** | Which ordering, intervals, or timezones must hold? | Keep intervals while shifting dates per cohort. |
| **Risk controls** | Need k-anonymity/cohort/suppression reviews? | Suppress overly small groups in vendor outputs. |
| **Storage/control** | Where does masked data live, under what label and ACLs? | Isolated QA storage, no prod decrypt grants. |
| **Lifecycle** | What triggers expiry and copy disposal? | `TEST_CYCLE_FINISHED` + approved retention. |

**Masking policies must be enforced at the copy-creation gate**, not via instructions asking staff to edit CSVs manually after downloading raw to laptops.

## 7. Choosing transformations by field type

| Technique | How it works | When appropriate | Limitations |
|---|---|---|---|
| **Deletion/drop** | Excludes field/record from output | Unneeded data, secrets, out-of-scope attachments | Test apps may depend on schema; design alternate fixtures. |
| **Nulling** | Sets `NULL` or valid placeholder | Optional fields needing no content | If `NOT NULL` is enforced, supply valid fake values. |
| **Substitution** | Replaces with fake names/emails/addresses | UI, integration tests | Avoid fake values matching real people's contacts. |
| **Deterministic mapping** | Same source ID maps to same pseudonym within scope | Preserving customer/order links | Mapping can be linked or reversed if secret leaks. |
| **Randomization** | Generates fake values via CSPRNG per policy | Data needing no source correlation | Can break stats, logic, uniqueness, or consistency. |
| **Shuffling/permutation** | Swaps values across records | Preserves marginal distribution when suitable | Retains real values and leaks when combined; weak on outliers. |
| **Generalization** | Reduces precision (month vs. day, region vs. address) | Broad temporal/geographic distributions only | Rare groups remain inferable. |
| **Bucketing** | Converts age/revenue into ranges | Group analytics/testing | Narrow buckets or combinations can re-identify. |
| **Date shifting** | Shifts dates consistently per subject/cohort | Preserves inter-event intervals | Calendar boundaries and rare events can leak or break tests. |
| **Noise/synthesis** | Adds noise or generates data from models | Distribution testing without source rows | Arbitrary noise is not differential privacy; can distort business logic. |
| **True redaction** | Permanently strips sensitive regions/text from output | PDFs, images, text, attachments | Must inspect all content layers/metadata/OCR. |

**Replacing all values with `XXX` cuts exposure yet breaks tests** (unique constraints, regexes, customer counts, groupings). Conversely, masking only the last 3 digits of phone numbers leaves too much real data. Chosen techniques must fit **purpose and threat model**.

## 8. Referential integrity: keeping links without keeping real IDs

A masked dataset often needs relationships intact:

~~~text
PRODUCTION:
  customers(customerRef=42, ...)
  orders(orderRef=900, customerRef=42, ...)
  tickets(ticketRef=77, orderRef=900, customerRef=42, ...)

MASKED COPY:
  customers(customerRef=C-opaque-A, ...)
  orders(orderRef=O-opaque-B, customerRef=C-opaque-A, ...)
  tickets(ticketRef=T-opaque-C, orderRef=O-opaque-B,
          customerRef=C-opaque-A, ...)
~~~

Randomizing `customerRef` **independently per table** breaks JOINs. Keeping real `customerRef` lets recipients link back to production, logs, or other leaks. Therefore, use **dataset-scoped consistent mapping**.

### Designing the mapping

1. Identify primary keys, foreign keys, composite keys, and indirect links.
2. Build **sourceRef → syntheticRef** inside the masking job's trusted zone.
3. Apply the same mapping across all tables/events/files within the approved scope.
4. Enforce uniqueness and foreign-key validity.
5. Never export the **`sourceRef ↔ syntheticRef` mapping table** alongside the recipient dataset.
6. Govern mapping lifecycle separately; delete or isolate once purpose ends.
7. If multiple snapshots must join, explicitly evaluate whether **cross-snapshot linkage** is permitted.

**Consistency and privacy can conflict:** reusing identical pseudonyms across projects enables cross-project tracking. Never let JOIN convenience override approved purpose boundaries.

## 9. Deterministic pseudonymization: consistent, not automatically anonymous

Some systems use keyed mappings, such as HMAC, so a source value produces a stable pseudonym within a controlled domain.

### Illustrative pseudocode

~~~text
function scopedPseudonym(sourceRef, datasetPurpose, tenantRef):
    secret = trustedMaskingVault.getScopedSecret(datasetPurpose, tenantRef)
    context = canonicalize("mask-v2", datasetPurpose, tenantRef, sourceRef)
    digest = HMAC_SHA256(secret, context)
    return "C-" + encodeApprovedTruncatedDigest(digest)
~~~

This is a **conceptual model**, neither an anonymity guarantee nor a standard ID format. Truncation must be assessed for collisions, uniqueness, and safety at dataset scale; `sourceRef` may hold sensitive identifiers so raw arguments must never enter logs. Mapping/scope tables may still be needed to handle collisions and edge relationships.

### Notable limitations

- **Domain separation:** scoping by purpose/tenant/snapshot prevents unauthorized cross-dataset joins, though cross-dataset tests must be designed differently.
- **Low-entropy inputs:** unkeyed SHA-256 over phones/emails/IDs is easily brute-forced; keyed HMAC resists offline guessing while the key stays protected, yet does not eliminate all risk.
- **Reversibility via mapping:** while a mapping table or lookup-enabled key exists, data remains linkable backward.
- **Rare combinations:** stable pseudonyms can still be identified via rare transactions, timestamps, regions, and products.
- **Key custody:** never put mapping secrets into CI pipelines, test databases, or vendor notebooks.
- **Changes:** when source IDs undergo correction/merges or tenant splits, mappings and copies need policy-driven updates.

**Never call an HMAC of `customerRef` anonymization.** Output access controls and classification must reflect remaining linkability.

## 10. Field masking must preserve testable business constraints

Masking is not merely string `REPLACE`. A constraint-breaking dataset tempts engineering teams into abandoning masking for raw copies.

| Constraint | Example to preserve | Design approach |
|---|---|---|
| **Unique email** | Signup UI/tests reject duplicates | Generate unique fake emails on reserved example domains. |
| **Valid data types** | Timestamps, decimals, enums | Generate valid types, not `XXX` strings. |
| **Foreign keys** | `orders.customerRef` points to `customers` | Same `source→synthetic` mapping across all consumers. |
| **Cardinality** | One customer has multiple orders | Keep testable ratios while assessing re-identification. |
| **Ordering** | `CREATED` before `PAID` before `SHIPPED` | Controlled date shifting without inverting event order. |
| **Null distribution** | Some optional fields are null | Keep null logic if risk does not rise and tests need it. |
| **Status transitions** | `CANCELLED` never simultaneously `SHIPPED` | Run business validators post-masking. |
| **Referential business codes** | Valid fake product categories, shipping zones | Use test catalogs and approved mappings. |
| **Schema evolution** | New column at source | Drop or block until classified; never auto-copy plaintext. |

### Avoid fake values that are reachable in the real world

For emails, use documentation/example domains such as **example.test** or an organization-controlled sandbox domain paired with an outbound mail sink. For phone numbers, use only **channel-provider-approved test numbers** or non-routable `contactRef`s; never invent valid-looking numbers and send real SMS over public networks.

For payments, use provider **sandbox test tokens** or contract-approved dummy data; never bring production payment credentials into test datasets even with a few characters masked.

## 11. Semi-structured data: JSON, arrays, event payloads

PII does not live exclusively in columns named `phone`/`email`. It hides in nested JSON, arrays, custom attributes, webhook payloads, key/value stores, and user-defined fields.

### Before/after payload example

~~~json
{
  "orderRef": "ORD-204",
  "customer": {
    "customerRef": "CUS-88",
    "name": "Real Example",
    "email": "source-user@example.invalid",
    "contact": "+00-raw-example"
  },
  "shipping": {
    "address": "<production-address>",
    "zone": "ZONE-07"
  },
  "metadata": {
    "ticketText": "<free-text-with-identifiers>",
    "debug": "<raw-request-body>"
  }
}
~~~

Example output after **field selection then transformation**:

~~~json
{
  "orderRef": "O-opaque-B",
  "customer": {
    "customerRef": "C-opaque-A",
    "name": "Test Customer 17",
    "email": "case-17@example.test"
  },
  "shipping": {
    "zone": "TEST-ZONE-02"
  },
  "metadata": {
    "scenarioCode": "ORDER_FLOW_REGRESSION"
  }
}
~~~

This is a structural example, **not raw output from any specific masking tool**. Raw fields were removed and IDs consistently mapped. If testing requires addresses, replace with valid fake sandbox-schema addresses rather than keeping source addresses.

### Risk of unknown JSON keys

New keys like `deviceSerial`, `emergencyContact`, or `uploadedIdentityDocument` may appear without rules. Enforce a **versioned schema allowlist**, inspect field paths, and apply `BLOCK`/`REVIEW` for unknown keys instead of copying them verbatim.

## 12. Unstructured data: free text, PDFs, images, and audio

**Static masking structured columns does not sanitize unstructured data.** A support ticket may hold names/addresses in `customerMessage`, screenshots exposing account numbers, PDFs with text layers, file metadata, or audio recordings speaking user names.

| Asset | Areas holding sensitive data | Handling requirements |
|---|---|---|
| **Free text** | Emails/phones/addresses/IDs, health notes, pasted secrets | Context detection and redaction, or synthetic text replacement. |
| **PDFs** | Visible text, embedded text, annotations, XMP metadata, attachments, revisions | True redaction, strip metadata/embedded objects, emit new PDF and verify. |
| **Images/screenshots** | Pixels with identifying info, QR/barcodes, EXIF/GPS | Properly obscure/replace regions, strip metadata, visually verify. |
| **OCR outputs** | Text extracted separately from images/PDFs | Mask/delete per policy across both raw OCR and document. |
| **Audio/video** | Voices, names, faces, locations, captions/transcripts | Evaluate replacing with synthetic samples or omitting entirely. |
| **Logs/call traces** | Headers, URL queries, request bodies, stack traces | Never export raw; use fake structured events and scrub. |
| **ZIP/office docs** | Embedded files, slide notes, comments, hidden sheets | Inventory and sanitize all hidden content and metadata. |

**Regex helps catch patterns yet cannot prove zero remaining PII**: non-standard numbers, local names, free narratives, image text, and domain jargon slip past. For sensitive unstructured data, prefer **excluding from copies** or substituting synthetic samples when tests allow; if retention is necessary, enforce an appropriate processing and review pipeline.

### Redaction is more than "drawing black boxes"

In PDFs, drawing rectangles over text **may hide display only** while underlying text stays extractable. Use a redaction pipeline that genuinely removes relevant content/layers/annotations, then verify text extraction, rendering, attachments, and metadata on the output. For images, sanitize pixels and metadata; never trust small preview thumbnails.

**Never feed sensitive source documents into unapproved external OCR/redaction tools** just to mask them. Temporary processing is still a sharing flow requiring inventory, permissions, and separate retention.

## 13. Time, location, and rare data: re-identification risks

A dataset without names/emails can still link to individuals through combinations of **exact timestamps, addresses, regions, occupations, transaction counts, product types, or rare events**.

### Example

~~~text
Masked row:
  customerRef = C-opaque-A
  deliveryTime = 2026-11-27T23:58:41+07:00
  area = street-level location
  productCategory = very-rare-item
  orderCount = 1

No name or email, yet rare item + timestamp + location
can suffice to match external sources in some contexts.
~~~

### Granularity-reduction techniques

- **Time generalization:** month/week instead of exact timestamps when fine latency tests are unneeded.
- **Coherent date shifting:** shift an event sequence by a uniform offset to preserve intervals and ordering.
- **Location generalization:** regions/zones instead of coordinates or street addresses.
- **Bucketing:** convert ages/order totals into use-case-meaningful bands.
- **Rare-value suppression:** remove/merge groups with too few individuals per approved criteria.
- **Sampling/synthetic replacement:** sample or replace outliers with suitable fake scenarios where feasible.

**No single group threshold or shift-day count guarantees safety for every dataset.** Evaluate linkage against external sources and recipient context.

### Preserving test correctness

If testing "order delivered after payment," date shifts must preserve order. If testing taxes/business days, shifting dates can alter day-of-week, holidays, or month boundaries; craft dedicated **synthetic edge cases** rather than preserving real production timestamps.

## 14. Static masking architecture from source to approved dataset

~~~mermaid
flowchart TD
    A["Business purpose + data owner + recipient"] --> B["Approved extraction scope"]
    C["Inventory, labels, categories, relationships"] --> B
    B --> D["Authorized source-of-record access"]
    D --> E["Isolated trusted masking boundary"]
    F["Versioned masking rules + secret vault"] --> E
    E --> G["Select rows and fields, build mapping"]
    G --> H["Static transform: drop, replace, generalize, redact"]
    H --> I["Validate schema, FK, utility, privacy risks"]
    I --> J{"Checks PASS?"}
    J -->|No| K["Quarantine / destroy unsafe output + review"]
    J -->|Yes| L["Approve dataset manifest + classification"]
    L --> M["Publish masked copy to scoped environment"]
    M --> N["Access controls, egress restrictions, TTL/retention"]
    N --> O["Audit + reconciliation + disposition"]
    E --> P["Raw staging cleanup + evidence"]
    I --> Q["Metadata-only verification report"]
~~~

**The critical boundary sits before publication.** Never copy raw databases to test environments hoping a later job masks everything. If the job crashes or someone reads mid-run, raw data has already escaped into lower-trust zones.

### Three boundaries to protect

1. **Extract boundary:** read only approved source rows/fields; never dump whole tables to laptops for processing.
2. **Transform boundary:** wherever masking jobs see plaintext, enforce IAM, storage, audit, and retention matching the highest source sensitivity.
3. **Publish boundary:** only verified outputs with explicit labels, scope, recipient, and policy version enter consumption zones.

Processing jobs must **fail closed** if classifications are missing or a new field lacks a rule. Never make temp files downloadable before privacy/quality validation finishes.

## 15. Policy-as-data for static masking

The YAML below is an **illustrative policy sample**, not an auto-executing schema for a specific tool. All `APPROVED` statuses or source inputs must be verified against real governance systems—never treat a string in a file as authorization.

~~~yaml
staticMaskingPolicy:
  policyId: SUPPORT_ORDER_TEST_SNAPSHOT
  version: "3.0"
  ownerRole: qa_data_owner
  privacyReviewerRole: privacy_governance
  securityReviewerRole: data_security
  approvalState: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  allowedPurposeRef: ORDER_FLOW_REGRESSION

  source:
    sourceOfRecordRefs: [customer-service, order-service, support-service]
    authorizedExtractionRef: QA_SCOPED_EXTRACT
    snapshotConsistencyRef: APPROVED_SNAPSHOT_BOUNDARY
    maxInputSensitivityRef: RESTRICTED
    unknownColumnAction: BLOCK_AND_REVIEW

  destination:
    recipientRef: internal-qa-team
    environmentRef: isolated-qa-sandbox
    targetClassificationRef: REVIEW_AFTER_MASKING
    prohibitPublicSharing: true
    prohibitOutboundRealNotifications: true
    allowRawSourceMappingsInOutput: false

  transforms:
    - fieldPath: customers.customerRef
      action: MAP_OPAQUE_PER_DATASET
      mappingScopeRef: QA_CUSTOMER_RELATION_MAP
    - fieldPath: customers.displayName
      action: REPLACE_SYNTHETIC
      generatorRef: NON_REALISTIC_TEST_NAMES
    - fieldPath: customers.email
      action: REPLACE_SYNTHETIC
      generatorRef: UNIQUE_RESERVED_TEST_EMAILS
    - fieldPath: customers.phone
      action: DROP
    - fieldPath: orders.customerRef
      action: REFERENCE_MAPPING
      mappingScopeRef: QA_CUSTOMER_RELATION_MAP
    - fieldPath: orders.orderRef
      action: MAP_OPAQUE_PER_DATASET
      mappingScopeRef: QA_ORDER_RELATION_MAP
    - fieldPath: orders.createdAt
      action: COHERENT_DATE_SHIFT
      datePolicyRef: QA_TEMPORAL_CONSTRAINTS
    - fieldPath: support.customerMessage
      action: REPLACE_WITH_APPROVED_SYNTHETIC_TEXT
    - fieldPath: support.attachmentRefs
      action: OMIT_UNLESS_SEPARATELY_APPROVED
    - fieldPath: security.apiToken
      action: DROP

  controls:
    transformWithinTrustedBoundary: true
    ephemeralRawStagingPolicyRef: QA_TRANSFORM_STAGING
    secretVaultRef: MASKING_KEY_VAULT
    enforceFieldAllowlist: true
    preserveApprovedRelationships: true
    restrictEgressUntilVerified: true
    noRawPayloadLogging: true

  verification:
    structuralSchemaTestsRef: QA_SNAPSHOT_SCHEMA_TESTS
    referentialIntegrityTestsRef: QA_RELATIONSHIP_CHECKS
    sensitiveContentScanRef: QA_PII_AND_SECRET_SCANNER
    reidentificationReviewRef: QA_REIDENTIFICATION_ASSESSMENT
    utilityTestsRef: ORDER_FLOW_REGRESSION_TESTS
    manualReviewRequiredOnUnknownUnstructuredData: true

  lifecycle:
    retentionPolicyRef: QA_MASKED_SNAPSHOT_RETENTION
    expirationTriggerRef: QA_TEST_CYCLE_COMPLETED
    outputCopyLineageRef: QA_MASKED_SNAPSHOT_COPIES
    rawStagingDispositionRef: TRANSFORM_STAGING_DISPOSITION
    downstreamDeleteVerificationRef: QA_SNAPSHOT_CLEANUP

  reapprovalTriggers:
    - new_sensitive_field_or_nested_path
    - new_source_table_or_attachment
    - new_recipient_or_environment
    - change_in_purpose_or_join_scope
    - masking_rule_or_secret_scope_changed
    - reidentification_risk_increased
    - retention_or_copy_lifecycle_changed
~~~

A **`DROP`** rule must mean "omit the field completely" at the publish boundary, not merely inserting a UI placeholder. A **`REPLACE_SYNTHETIC_TEXT`** rule needs synthetic template sources, multilingual/Unicode testing, and must avoid using real user sentences as templates.

### Field and record scopes belong together

Do not export every ticket and mask text if tests only need a few edge cases. **Reduce rows first**, then **select columns**, then transform. The less data decrypted/read, the smaller the masking job's own risk surface.

## 16. Pseudocode for an approval-gated masking workflow

~~~text
function createMaskedSnapshot(request, caller):
    assertAuthorizedMaskingOperator(caller)
    policy = trustedPolicyRegistry.getApprovedActivePolicy(request.policyRef)
    if policy is null:
        return BLOCKED("UNKNOWN_POLICY")

    assertRecipientPurposeAndEnvironmentAllowed(
        caller, request.recipient, request.purpose, request.target, policy
    )
    assets = trustedCatalog.resolveAuthorizedSources(policy.source)
    if assets.haveUnknownColumnsOrLabels():
        return BLOCKED("SOURCE_SCHEMA_NEEDS_REVIEW")

    isolatedWorkspace = trustedMaskingWorkspace.create(
        highestSourceSensitivity = assets.highestSensitivity,
        strictlyScopedReader = caller,
        noUnapprovedEgress = true
    )

    try:
        scopedRows = trustedSoR.extractOnlyApprovedRowsAndFields(
            policy.source.authorizedExtractionRef
        )
        mapping = isolatedWorkspace.createEphemeralRelationshipMapping(
            policy.transforms, trustedSecretVault
        )

        output = staticMaskingEngine.transform(
            scopedRows,
            mapping,
            rules = policy.transforms,
            onUnknownField = "BLOCK"
        )
        report = verifiedMaskingChecks.run(
            output,
            checks = policy.verification,
            includeSensitiveSamplesInReport = false
        )
        if not report.allRequiredChecksPass():
            isolatedWorkspace.quarantineAndDestroyUnsafeOutput()
            auditMetadataOnly("MASKING_VALIDATION_FAILED", report.reasonCodes)
            return BLOCKED("VALIDATION_FAILED")

        publication = trustedPublisher.publishAtomically(
            output,
            destination = policy.destination,
            manifestRef = report.manifestRef,
            enforceDestinationControls = true
        )
        safeAudit("MASKED_SNAPSHOT_PUBLISHED", publication.reference)
        registerCopyLineageAndRetention(publication, policy.lifecycle)
        return publication.reference
    finally:
        isolatedWorkspace.disposeRawAndMappingMaterialAsApproved()
        verifyStagingCleanupOrRaiseIncident()
~~~

**This is architectural pseudocode**, not a runnable program. Production implementations must handle mid-job policy updates, transaction/snapshot consistency, crash recovery, partial publishes, rate limits, source read permissions, secret memory, cleanup deadlines, and non-rollbackable actions. **Never log raw `sourceRef`, emails, phones, or full mappings in validation reports.**

### Two failure modes to separate

- **Transform/validation failure:** do not publish output; quarantine in trusted zone and dispose of temp data per procedure.
- **Publication/lifecycle registration failure:** never leave an "orphan" dataset usable without an owner, retention, and access policy. Use atomic staging/publish or verifiable compensation.

## 17. SQL example: building a relationally consistent static copy via mapping

The PostgreSQL snippet below illustrates **replacing `customerRef`/`orderRef` with consistent fake IDs in a single export**, omitting real emails and leaving source tables untouched. Views `approved_extract.*` are assumed to be **already row/field-scoped by permission and purpose**; `isolated_masking_stage` is an isolated staging schema **not yet published to test environments** until verified.

~~~sql
-- Run under an approved workload, dedicated connection,
-- and database role inside the trusted masking zone.
-- gen_random_uuid() requires support in the target PostgreSQL version.
BEGIN;

-- Mapping lives only within the transaction/trusted zone.
CREATE TEMP TABLE customer_id_map ON COMMIT DROP AS
SELECT
    scoped.customer_ref AS source_customer_ref,
    gen_random_uuid()::text AS fake_customer_ref
FROM (
    SELECT DISTINCT customer_ref
    FROM approved_extract.customers
) AS scoped;

CREATE UNIQUE INDEX ON customer_id_map(source_customer_ref);
CREATE UNIQUE INDEX ON customer_id_map(fake_customer_ref);

CREATE TEMP TABLE order_id_map ON COMMIT DROP AS
SELECT
    scoped.order_ref AS source_order_ref,
    gen_random_uuid()::text AS fake_order_ref
FROM (
    SELECT DISTINCT order_ref
    FROM approved_extract.orders
) AS scoped;

CREATE UNIQUE INDEX ON order_id_map(source_order_ref);
CREATE UNIQUE INDEX ON order_id_map(fake_order_ref);

-- Approved columns only. Unique fake emails on
-- reserved example domain.
CREATE TABLE isolated_masking_stage.customers AS
SELECT
    cm.fake_customer_ref AS customer_ref,
    'Synthetic Customer' AS display_name,
    'case-' || replace(cm.fake_customer_ref, '-', '') ||
        '@example.test' AS email,
    c.account_state
FROM approved_extract.customers AS c
JOIN customer_id_map AS cm
  ON cm.source_customer_ref = c.customer_ref;

-- Same mapping for FK customer_ref in orders.
-- Dates/values still require linkage and purpose review.
CREATE TABLE isolated_masking_stage.orders AS
SELECT
    om.fake_order_ref AS order_ref,
    cm.fake_customer_ref AS customer_ref,
    o.delivery_status,
    date_trunc('month', o.created_at) AS created_month,
    o.order_total_band
FROM approved_extract.orders AS o
JOIN order_id_map AS om
  ON om.source_order_ref = o.order_ref
JOIN customer_id_map AS cm
  ON cm.source_customer_ref = o.customer_ref;

-- Apply constraints/verification before publishing data.
-- COMMIT only ends the transaction in isolated staging;
-- approval/publish steps still run separately.
COMMIT;
~~~

### What the example achieves and what it does NOT

**Achieves:** replaces IDs across two tables using a shared mapping, omits original phones/emails, coarsens time granularity, and preserves relationships for JOIN testing. `ON COMMIT DROP` terminates the temp mapping on transaction end if supported per DB behavior; **it does not guarantee all temp/WAL/backup copies are securely erased**.

**Not yet guaranteed:** the source subset is genuinely approved; combinations of `account_state`, `delivery_status`, or `order_total_band` are safe together; foreign keys, uniqueness, and schemas match; unstructured data is handled; target tables cannot be read prior to QA sign-off; all staging/backups are cleaned. Add validation, access control, error handling, and publish gating.

Never reuse a source–fake UUID pair across projects if that allows out-of-purpose correlation. Here the mapping holds **within one snapshot**; subsequent snapshots can generate new IDs so cross-snapshot JOINs are prevented unless separately governed.

### Post-masking relationship verification queries

~~~sql
-- Expected result: 0 orphan orders within approved test scope.
SELECT count(*) AS orphan_order_count
FROM isolated_masking_stage.orders AS o
LEFT JOIN isolated_masking_stage.customers AS c
  ON c.customer_ref = o.customer_ref
WHERE c.customer_ref IS NULL;

-- Verify no emails fall outside fake domain.
SELECT count(*) AS unexpected_email_count
FROM isolated_masking_stage.customers
WHERE email NOT LIKE '%@example.test';

-- Check for duplicate customer codes post-transform.
SELECT customer_ref, count(*) AS duplicate_count
FROM isolated_masking_stage.customers
GROUP BY customer_ref
HAVING count(*) > 1;
~~~

These queries check only certain **structural properties**. They do not prove data is anonymized, do not catch PII in other fields, and do not replace re-identification risk assessments.

## 18. Permissions across source, masking worker, and consumer

A common architectural flaw is granting **production read roles** to all QA users because "the final dataset will be masked." Source read permissions belong exclusively to the dedicated workload, never spilling to end consumers.

| Principal | Permissions to consider | Should NOT have by default |
|---|---|---|
| **Masking worker** | Read exact source rows/fields, call secret vault per policy, write isolated staging | Full SoR read, arbitrary outbound Internet export. |
| **Privacy/data owner** | Approve purpose, source scope, transform rules, recipient | Raw access to every field merely by being reviewer. |
| **QA engineer** | Read masked/approved copies, run tests | Production `SELECT` or mapping vault access. |
| **CI pipeline** | Receive scoped fixtures, run tests, clean artifacts | Production KMS grants, tokens, or source snapshot download. |
| **External vendor** | Masked subset per contract and purpose | Raw source, mappings, decryption capability, or free onward sharing. |
| **Security auditor** | Evidence: policy version, job status, checks, scope | Raw dataset logs or full source→masked tables. |
| **Operations** | Revoke/dispose copies per retention, handle incidents | Querying plaintext just to delete data. |

The **isolated masking workspace** must be protected at the highest input classification until verification passes. Never lower bucket permissions when a job is 50% done, while raw/temp/unverified files still sit inside.

### Separating service identities and environments

- Production SoR reader holds **read-only access on the approved extract view**, never write permission on the source.
- Secret mappings and key vaults hold purpose-scoped encrypt/derive permissions; test runtimes lack those permissions.
- Target staging/private outputs enforce **deny direct download until approved**.
- Only the trusted publisher promotes completed snapshots to approved consumer environments.
- Never allow build logs, screenshots, or test failure artifacts to capture pre-masking raw data.

## 19. Protecting raw staging and bounding lifespan

Static masking usually must see original data inside a controlled zone. **That zone is a high-risk hotspot**, even when final outputs are well masked.

### Safe staging workflow

1. **Minimize before extract:** use approved source queries/views selecting only needed rows/columns.
2. **Prefer streaming/transforming inside trusted zone:** avoid dumping raw files to laptops or shared folders.
3. **If temporary storage is required:** encrypt, restrict permissions, bound retention, track in inventory, and define explicit cleanup.
4. **Separate raw staging from masked candidates:** every pre-validation output stays unshared.
5. **Never log raw into logs, traces, error monitors, DLQ payloads, or crash dumps** outside approved processing scope.
6. **Clean up artifacts on both success and failure:** including temp files, object versions, queues/retries, and data previews.
7. **Verify actual cleanup:** record evidence, handle cleanup failures, and check snapshots/backups.

**Never trust a filename like `mask-output.csv` as proof of safety.** Pipelines fail on new columns or leak in intermediate files. Output status must come from verification results tied to the exact snapshot/schema/policy version.

### Crashes and retries

If a worker dies halfway through writing a copy, retries must not double-publish, expose partially masked files, or leak mapping tables. Use **`jobId`, isolated workspaces, staging manifests, atomic publishes, and idempotent cleanup**. If metadata/policies change mid-run, re-evaluate or abort per approved logic.

## 20. Utility verification: can the dataset still run tests?

A copy that lowers exposure yet breaks the application **fails its purpose**; however, keeping real data to pass tests is equally unacceptable. Build quality gates around **required test capabilities**.

| Verification area | Examples |
|---|---|
| **Schema/types** | Exact column count for contract, data types, enums, `NOT NULL`. |
| **Unique constraints** | Fake emails and PKs have zero duplicates; collisions handled properly. |
| **Referential integrity** | `orders.customerRef` resolves to `customers`; `ticketRef`/`orderRef` valid. |
| **Business invariants** | `PAYMENT_CONFIRMED` precedes `FULFILLED`, states follow workflow. |
| **Date semantics** | `createdAt` not after `completedAt`, valid SLA intervals, safe timezones. |
| **Distribution** | If load tests need order counts/sizes by region, transforms stay within distortion bounds. |
| **Null/missing patterns** | Required/optional form branches retain coverage. |
| **Edge cases** | Unicode, long names, international addresses, multi-item orders, returns/refunds, split orders. |
| **Search/filters** | Approved queries work against synthetic/masked indexes. |
| **Integration contracts** | APIs/webhooks/test emails/payment sandboxes never reach production recipients. |
| **Reproducibility** | Test manifests/seeds where needed, without using a global secret enabling cross-project JOINs. |

### Properties that should NOT be "preserved"

You do not need someone's **exact purchase history**, **real street address**, **rare clinic visit time**, or **private free-text message** to test a login UI. Keep only the **statistical traits or relationships needed for the task**, never identifying details for "realism."

### Example acceptance criteria

~~~text
QA snapshot acceptance:
  - 100% required schema checks PASS
  - orphan foreign-key rows = 0
  - production outbound credentials = 0
  - non-allowlisted fields in output = 0
  - required synthetic email domain invariant PASS
  - sensitive content scan + manual exceptions reviewed
  - reidentification risk review APPROVED_FOR_TARGET_SCOPE
  - lineage, owner, TTL/retention and access controls registered

Never interpret "100% scan PASS" as an absolute guarantee that all PII is gone.
~~~

Coverage targets and privacy thresholds must align with real policies and scanner capabilities. `UNKNOWN` results or scanner-unsupported file formats must never silently count as `PASS`.

## 21. Privacy verification: more than regexing emails and phones

**Privacy verification** should combine automated checks and contextual evaluation:

| Check | What it catches | Limitation |
|---|---|---|
| **Allowlist diff** | Fields/nested paths disallowed by policy | If initial field classification was wrong, name checks alone miss it. |
| **Pattern scanning** | Emails, phones, patterned IDs, recognizable keys/secrets | Unusual formats, free text, and images can slip through. |
| **Sampled/manual review** | Contextual data, text, edge-case files | Reviewers need authorization; never create extra copies of samples. |
| **Uniqueness analysis** | Rows with unique or rare attribute combinations | Does not prove a real individual was actually identified. |
| **Linkability evaluation** | Shared codes/variables joinable across datasets and external sources | Hard to know every auxiliary source a recipient holds. |
| **Join/relationship tests** | Preserving approved business links | Overly detailed graphs can still expose profiles. |
| **Out-of-band egress tests** | Real data escaping via email, SMS, HTTP, telemetry? | Requires runtime path tests, not merely file scans. |
| **Recipient risk review** | Who receives it, what auxiliary knowledge they hold, onward sharing? | Changing recipients can alter conclusions. |

### Why stripping direct identifiers alone is insufficient

Suppose a dataset keeps exact delivery date/time, a tiny postal code, and a rare product type. Even without names or phones, someone holding auxiliary data can link that transaction to a customer. Likewise, keeping a unique customer graph can suffice to link even after replacing IDs with UUIDs.

**No single metric like k-anonymity proves anonymization by itself**, especially when sensitive attributes are inferable within groups or multiple extracts can be compared. Depending on purpose, assess uniqueness, linkability, inference, recipient auxiliary access, and harm upon identification.

### When residual risk is high

You can **prune rows, coarsen regions/time, drop rare fields, replace outlier rows with synthetic scenarios, restrict cross-project JOINs, or withhold the dataset**. If the recipient needs only KPIs, emit **aggregates** instead of row-level masked data.

## 22. Static masking and data that cannot be reliably masked

Not every column or file can be "roughly masked" while preserving meaning:

| Scenario | Safe handling |
|---|---|
| PDF attachments with text layers/annotations | True redaction with full verification, or drop from dataset if unneeded. |
| Identity document images | Use synthetic document images; avoid copying real photos just to test uploads. |
| Tickets with health descriptions/multilingual free text | Prefer synthetic scenario text; never trust a single regex to declare clean. |
| Audio/video with voices/faces | Synthetic media or drop asset; require specialized review if kept. |
| Protobuf/binary/custom payloads lacking parsers | Block export, supply approved decoders, or substitute fake fixtures. |
| Credentials in config files | Remove, revoke/rotate if possibly exposed; never keep partially masked strings. |
| Unknown field added inside nested JSON | Fail closed until classified and rules added. |
| Small/rare dataset with a few distinct customers | Never supply raw row-level copies just by swapping IDs; aggregate or synthesize. |

**A scanner skipping an unreadable format** is **`INCOMPLETE`/`UNKNOWN`**, not `NOT_FOUND`. Track coverage per file type and act on unprocessed assets.

## 23. Versioning, schema drift, and masking drift

A masking pipeline safe today can leak data tomorrow after schemas, sources, rules, or target environments change.

| Change | Example | Governance response |
|---|---|---|
| **New field** | Orders adds `recipientIdentityNumber` | Block unknown field; classification & necessity review. |
| **Field meaning shifts** | `contactRef` changes from token to plaintext phone | Re-evaluate transform and API contracts. |
| **Source relationship changes** | Customer split/merge, order ownership changes | Update mapping logic, FK, and lineage tests. |
| **New nested JSON** | `support.extra.deviceId` | Path scanner/allowlist and review. |
| **New model/ETL** | AI summary saves original text | Reassess derived data and log copies. |
| **New purpose/recipient** | QA copy sent to external vendor | Review re-identification, third-party scope, and retention. |
| **Masking key/domain changes** | Using a different secret or cross-dataset joins | Versioned mapping, collision, and access review. |
| **Test framework update** | Enables snapshot-on-failure/debug dumps | Egress/retention tests preventing sensitive payload capture. |
| **Source label upgraded** | `INTERNAL` becomes `RESTRICTED` | Reassess source/target classification, grants, and existing copies. |
| **New compliance restriction** | Obligations tighten for a data type | Review existing copies and release gates for new ones. |

### Masking manifest to record

~~~json
{
  "snapshotRef": "qa-snapshot-2026-11",
  "purposeRef": "ORDER_FLOW_REGRESSION",
  "sourceManifestRef": "approved-extract-21",
  "sourceSchemaVersion": "7",
  "labelVocabularyRef": "DATA_LABELS@2.0",
  "maskingPolicyRef": "SUPPORT_ORDER_TEST_SNAPSHOT@3.0",
  "mappingDomainRef": "QA_RUN_DOMAIN_21",
  "validationEvidenceRef": "mask-validation-21",
  "privacyReviewRef": "qa-risk-review-21",
  "recipientRef": "internal-qa-team",
  "classificationState": "APPROVED_FOR_SCOPED_QA",
  "retentionPolicyRef": "QA_MASKED_SNAPSHOT_RETENTION",
  "copyLineageRef": "QA_SNAPSHOT_COPIES"
}
~~~

Manifests **must not contain source `customerRef`, raw field values, secrets, or mapping tables**. Reference IDs can still be sensitive if linkable, so manifests themselves require scoped permissions and retention.

### Rollbacks and reruns

If rolling back a pipeline to an older version unaware of a new field, **never allow unknown data to export**. Reruns under new policies must receive a new `snapshotRef` and reconcile old copies rather than letting multiple dataset versions leak at recipients.

## 24. Retention, deletion, and data subject rights

**Masked snapshots have their own lifecycle**, never kept forever just because "there's no PII left." Often copies remain linkable to individuals, still requiring explicit purpose, owner, access control, and retention.

| Data/copy | Triggers and disposition to consider |
|---|---|
| **Raw SoR** | Retention by record class and business purpose at source. |
| **Raw extraction workspace** | Masking job end, job failure/abort, or approved ephemeral rule. |
| **Mapping table/secrets** | End of JOIN/reproducibility purpose and verification needs; separate lifecycle from masked output. |
| **Masked QA snapshot** | End of test cycle/project or approved policy deadline. |
| **CI artifacts/logs** | End of job, time limits, and artifact cleanup. |
| **QA database backups** | Separate snapshot/rotation schedules, restore restrictions. |
| **Vendor copy** | Agreed recipient scope, purpose, termination date, and evidence. |
| **Analytics/feature dataset** | Purpose, version, and whether derived data remains linkable. |

A **valid correction/deletion request** can impact both the source and masked copies that remain linkable. Data lineage and technical/regulatory assessment are required—never claim masked copies sit outside all obligations automatically.

### When should mappings be kept?

Some tests need consistent pseudonyms across tables or minor refreshes. When retained, mappings are **highly linkable data**, requiring secret vaults/ACLs, TTLs, and narrow purpose. When reverse linkage is no longer needed, disposing of mappings per workflow lowers risk; however, deleting mappings **does not automatically make remaining data anonymous** if attribute combinations remain identifying.

### Retention is not based on labels alone

Sensitivity labels guide protection tiers; **retention triggers** and durations derive from purpose, record classes, obligations, and business events. Masking must never reset source retention clocks, nor endlessly extend retention every time a job refreshes QA data.

## 25. Sharing masked copies with third parties

If recipients are vendors, implementation partners, AI providers, or external testers, evaluate **third-party scope** on the masked dataset itself.

### Questions before transfer

1. Does the recipient genuinely need **row-level masked data**, or do aggregates/synthetic contracts suffice?
2. Which fields and relationships serve the approved task?
3. Are there **free text, images, PDFs, tokens, or metadata** unhandled by masking?
4. Can the recipient link the dataset with **public sources or other datasets** to re-identify individuals?
5. Are identical pseudonyms reused across deliveries, enabling out-of-purpose tracking?
6. Can the file/API sender prove the **exact masking policy version** ran?
7. Are terms set for onward sharing, subprocessors, storage regions, retention, and delete/return?
8. Are copies held in vendor email, portals, object storage, logs, downloads, or backups?
9. If a new field leaks or an incident occurs, are there paths to recall copies and notify of changes?

**NDAs or TLS do not replace masking and necessity tests.** Conversely, masked copies do not replace contracts, recipient authentication, or export permissions. Datasets carrying residual linkage risk must be governed as protected data.

### Egress gate example

~~~text
if not dataset.hasVerifiedMaskManifest:
    DENY_EXPORT
if dataset.policyVersion != approvedRecipientContract.policyVersion:
    REQUIRE_REVIEW
if dataset.includesUnapprovedColumnsOrUnstructuredFiles:
    DENY_EXPORT
if recipient.purpose != approvedDatasetPurpose:
    DENY_EXPORT
if not dataset.retentionAndCopyLineageRegistered:
    DENY_EXPORT

else:
    publishViaApprovedChannelWithRecipientBinding()
    recordDeliveryEvidenceWithoutRawPayload()
~~~

Never treat client-sent claims like `datasetMaskVerified=true` as proof; egress gates must rely on signed/verified manifests inside trusted systems or equivalent mechanisms.

## 26. Backups, restores, archives, and secondary copies

A masked QA snapshot can still replicate to backups, filesystem caches, artifact stores, dev laptops, screenshots, support tickets, and object versions. **Often the hardest part is not masking once, but tracking how many copies exist.**

| Copy | Residual risk | Control |
|---|---|---|
| **Masked database snapshot** | Linkable or rare data remains identifying | Target classification, ACLs, and retention. |
| **Backup/replica** | Old copy persists after test dataset deletion | Lifecycle, key policies, restore reviews, and reconciliation. |
| **CI build artifacts** | Failed jobs attach DB dumps or data screenshots | Artifact allowlists, masking, TTL, and no raw logs. |
| **Developer laptops** | CSVs sit outside inventory | Block arbitrary downloads; controlled test environments. |
| **Notebooks/BI extracts** | Analyst re-exports row-level data | Approval, output controls, share scope, retention. |
| **Support/issue trackers** | Screenshots capture unmasked text | Review attachments and bug-report data. |
| **Vendor storage** | Partner re-copies or reuses data | Recipient register, attestations, deletion evidence, exceptions. |
| **Old raw staging** | Unmasked data saved when job crashed | Workspace cleanup, object-versioning checks, incident escalation. |

### Restoring an old snapshot

Never treat a restore as "safe because it's a masked copy" if that copy:

- was generated under an old policy missing newly recognized sensitive fields;
- holds still-linkable pseudonyms past purpose/retention;
- restores dangerous permissions, credentials, or outbound endpoints;
- resurrects datasets disposed of under valid decisions;
- lacks a manifest identifying schema/labels/masking policy.

Therefore, **revalidate or quarantine after restore** before granting developer/vendor access, and reapply current data policies under authorized decisions.

## 27. Metrics and static masking operations

| Metric | Meaning | Situation requiring investigation |
|---|---|---|
| **Masking coverage** | % of columns/paths/assets in approved scope with mask/drop/keep rules | Unclassified unknown fields. |
| **Unmasked sensitive findings** | Sensitive fields/patterns detected in outputs | Open findings from PII scanners or manual reviews. |
| **Unstructured coverage** | % of files/formats/OCR layers actually inspected | Unsupported PDFs or binaries skipped. |
| **Referential integrity pass rate** | Testable relationships remain valid | Orphan FKs and mapping collisions. |
| **Business utility test pass rate** | Business tests run cleanly on dataset | Developers requesting raw due to poor fixtures. |
| **Re-identification risk findings** | Uniqueness/linkability/inference risks per review | Rare groups or cross-dataset joins. |
| **Raw staging age** | Time raw source resides in transform zone | Workspaces lingering post-job. |
| **Unauthorized egress attempts** | Unverified datasets exported | Publish-gate bypasses or excessive privileges. |
| **Schema/masking drift** | Columns/JSON paths/labels changed without rules | New releases leaking excess data. |
| **Cross-purpose linking** | Pseudonyms reused out of scope | Expanded tracking and re-identification exposure. |
| **Recipient copy coverage** | Masked copies inventoried by recipient | Unowned downloads/backups. |
| **Overdue masked snapshots** | Copies past retention awaiting disposal | QA data held too long. |
| **Masking job failures** | Transform, validation, staging-cleanup errors | Leftover raw files or half-built outputs. |
| **Sensitive outbound events in test** | Emails/SMS/webhooks escaping sandboxes | Fake test data still triggering real contacts. |

**Counting substituted columns is insufficient:** one free-text column full of personal details can be far riskier than ten renamed columns. Evaluate **sensitivity, information value, recipient, and linkability**.

### Audit metadata example

~~~json
{
  "event": "static_masking_validation",
  "jobRef": "mask-run-21",
  "sourceManifestRef": "approved-extract-21",
  "maskingPolicyRef": "SUPPORT_ORDER_TEST_SNAPSHOT@3.0",
  "recipientRef": "internal-qa-team",
  "schemaVersion": "7",
  "fieldCoverageDecision": "PASS",
  "privacyReviewState": "APPROVED_FOR_SCOPE",
  "referentialIntegrity": "PASS",
  "rawStagingCleanup": "VERIFIED",
  "publicationState": "PUBLISHED",
  "retentionPolicyRef": "QA_MASKED_SNAPSHOT_RETENTION"
}
~~~

Record statuses like `VERIFIED` only with **supporting evidence**; never emit a JSON object claiming `PASS` and treat testing as complete. Audit references can still link to projects/users, requiring permissions and retention.

## 28. Static masking test suite from unit to end-to-end

| Test scenario | Expected result |
|---|---|
| Source schema adds new PII column | Pipeline `BLOCK`/`REVIEW` instead of auto-keeping. |
| Nested JSON gains `contact` key | Field-path allowlist catches or blocks unknown. |
| One customer spans multiple tables | Consistent scoped pseudonym; FKs valid. |
| Two distinct customers hit mapping collision | Detector resolves per rules without conflating identities. |
| Fake email duplicates | Unique constraint check fails; job does not publish. |
| Placeholder email can receive real mail | Policy rejects; substitute safe domain/test sink. |
| Contact phone lingers in free-text field | Privacy scanner/review catches or blocks unclear source. |
| PDF retains text layer behind black box | Text extraction or review catches unremoved data. |
| Image contains EXIF GPS | Metadata review strips or rejects file. |
| Uploaded file fails OCR | Marked `UNKNOWN`, never released as clean. |
| Customer has rare timestamp/region transactions | Re-identification review evaluates and coarsens detail. |
| Same pseudonym appears across two projects | Requires domain separation or approved linking scope. |
| Mapping table copied to QA output | Publish gate rejects; incident handled if exposed. |
| Rows excluded by row scope | Zero out-of-scope rows remain for recipient/purpose. |
| Date shifting reverses event order | Utility test blocks or supplies synthetic edge cases. |
| Job fails between extract and mask | Raw staging stays restricted, unpublished, and verifiably cleaned. |
| Job succeeds while raw cleanup fails | Reports failure/incident, never marks full completion. |
| Policy changes mid-job | Snapshot binds to version and requires review before publish. |
| CI enables request/response logging | Zero raw payloads in logs/artifacts. |
| Test sends email/SMS/webhook | Reaches sandbox endpoints/sinks only, never real people. |
| Vendor receives dataset with extra field | Recipient contract/egress gate blocks out-of-scope fields. |
| Old masked backup restored | Revalidates version, labels, permissions, and retention before use. |
| Test cycle expires | Cleans masked copies, derived copies, and records factual status. |
| Source subject receives valid correction/deletion | Data governance assesses dependent linkable masked copies. |
| Dataset no longer needs row-level data | Switch to aggregates/synthetic rather than expanding static masking. |

### Special testing: negative cases

Do not test masking solely on tidy tables. Craft fake records with **emails inside notes, phones in nested JSON, secrets in URLs, PDFs with hidden text, images with EXIF, rare timestamps, and overlapping FK links**. The goal is proving the engine **blocks/flags for review** whenever rules cannot be assured, rather than just displaying rows that "look clean."

## 29. Scenario exercise: building a QA dataset from an e-commerce system

An e-commerce platform needs to test delivery-address changes and automated ticket routing. Current architecture:

~~~text
customer-service:
  customerRef, fullName, email, phone, postalAddress,
  accountCreatedAt, loyaltyTier, accountStatus

order-service:
  orderRef, customerRef, deliveryAddress, createdAt,
  orderTotal, orderItems, status

support-service:
  ticketRef, customerRef, orderRef, customerMessage,
  attachmentRefs, issueType, priorityScore

document-service:
  uploaded PDFs, OCR text, thumbnails, file metadata

analytics:
  weekly ticket report, raw CSV extracts

qa-sandbox:
  15 developers, two CI runners, a contracted test vendor
  snapshots are downloaded to laptops for debugging

current-plan:
  clone production database to QA
  set name = 'Test' and phone = '000'
  keep real customerRef, exact order timestamp and orderItems
  blur images in the browser
  keep QA database indefinitely to avoid repeated exports

constraints:
  QA needs order->customer->ticket relations
  tests need timeline and distinct delivery states
  vendor only tests a documented API contract
  no need to send email or SMS to real recipients
  raw ticket messages and document images are not required for most cases
~~~

The dev team argues replacing `name` and `phone` suffices because QA runs on an internal network. The data owner asks for a **verifiable static masking** design instead of broad-access production clones.

### Tasks

1. Build a **purpose/recipient/data matrix** for QA developers, CI, and the vendor.
2. Identify fields/rows that can be **omitted entirely**, replaced with synthetic, generalized, or kept post-review.
3. Design a scoped, consistent **mapping for `customerRef`/`orderRef`/`ticketRef`** without sharing mapping tables with QA/vendor.
4. Handle **emails, phones, addresses, timestamps, and rare order combinations** while keeping workflows testable.
5. Propose handling for **free text, PDFs, OCR text, thumbnails, EXIF**, and out-of-schema fields.
6. Diagram the **extract → transform → verify → publish → dispose** pipeline, specifying raw staging boundaries.
7. Design **SQL/pseudocode and validation** for FKs, uniqueness, schema drift, privacy, and utility.
8. Propose **test sandbox controls** preventing real emails/SMS or production privileges.
9. Attach **snapshot versions, owners, retention triggers, and copy lineage** across QA/vendor/laptops/CI.
10. State when **synthetic datasets or aggregates** beat row-level masked copies.

## 30. Reference solution guidance for the exercise

### Step 1 – Narrow scope before masking

Developers only need a case set covering all order/ticket states; CI can run on fully synthetic fixtures. The vendor mainly needs API contracts and simulated responses: **no need to clone full production or see `customerMessage`/attachments**.

### Step 2 – Select transforms

| Field | Suggested method | Why |
|---|---|---|
| `customerRef`/`orderRef`/`ticketRef` | Scoped consistent opaque mapping in snapshot | Keeps joins while avoiding real IDs. |
| `fullName` | Synthetic names | UI and workflows need no real names. |
| `email` | Unique `case-id@example.test` + mail sink | Keeps regex/uniqueness, avoids emailing real people. |
| `phone` | `DROP` or approved test-contact reference | Most cases need no real calling capability. |
| `postalAddress`/`deliveryAddress` | Synthetic addresses or region-level data | Tests address edits without real user addresses. |
| `accountCreatedAt`, order dates | Coherent date shifts/generation per scenario | Keeps intervals/transitions, avoids rare timestamps. |
| `orderTotal` | Buckets or rule-valid synthetic amounts | Keeps edge cases while cutting identifiability. |
| `orderItems` | Generic/synthetic catalog | Avoids rare item combinations linking individuals. |
| `customerMessage` | Synthetic cases by `issueType` | No need to keep real narratives. |
| `attachmentRefs`/PDF/OCR | Drop and use synthetic doc fixtures in dedicated tests | Avoids raw text, hidden layers, and EXIF. |
| `priorityScore` | Recompute from synthetic inputs or replace with purpose-fit distribution | Avoids retaining old inferences tied to real people. |

### Step 3 – Mapping and validation

Generate mappings inside the isolated workspace, apply across customers/orders/tickets, and verify `orphan FK = 0`, unique IDs, enums, and business timelines. Never transfer mappings or production `sourceRef` to QA; use per-run domains to prevent out-of-purpose cross-linking.

### Step 4 – Publication controls

Publish only after scanners and privacy/utility reviews pass per policy. QA holds read access to masked copies in the sandbox—zero access to SoR, production KMS, credentials, or raw staging. The vendor receives minimal data via mock/contract APIs rather than full DB dumps.

### Step 5 – Lifecycle

Assign test-cycle owners, retention rules, and authorized cleanup triggers; govern CI artifacts, backups, notebooks, and downloads. Disable arbitrary laptop downloads; approved exceptions require scope, expiry, access controls, and evidenced deletion. When policies change or residual leaks surface, isolate old copies and coordinate with recipients.

### Step 6 – Success evidence

Demonstrate: sufficient business test coverage; zero raw contacts/secrets/unsupported attachments in output; valid FKs; zero outbound SMS/emails to real people; every snapshot has policy/manifest/owner; source/mapping access isolated; expired copies disposed. **Never claim anonymized solely from swapping names and IDs.**

## 31. Common mistakes and anti-patterns

| Mistake | Why insufficient or dangerous | Improvement |
|---|---|---|
| Copy production to QA then mask | Raw data sits in broad-access zone pre-transform | Mask in trusted zone before publish. |
| Mask only `name`/`phone` columns | Leaves email, address, free text, metadata, attachments | Inventory fields/paths and unstructured assets. |
| Keep real `customerRef`/`orderRef` | Joinable with production/logs/other datasets | Scoped opaque mapping. |
| Randomize FKs independently per table | Breaks referential integrity | Shared job-level mapping. |
| Unkeyed `SHA256(phone)` | Low-entropy input domain easily guessed | Omit IDs if unneeded; approved keyed scheme if truly needed. |
| Reuse same pseudonyms across all partners | Enables cross-purpose tracking | Domain separation by recipient/purpose. |
| Treat HMAC/tokens as absolute anonymity | Mappings/secrets and combined data retain risk | Re-identification reviews and matching classification. |
| Random real-looking fake emails | Tests may email real strangers | Reserved domains/mail sinks. |
| Mask payment credentials with a few stars | Production tokens/configs may remain usable | Drop and use dedicated sandbox credentials. |
| Shift each date field independently | Inverts workflow timelines | Coherent shifts/synthetic edge cases. |
| Keep exact locations and rare events | Re-identification via quasi-identifier combos | Generalize/suppress or synthesize. |
| Assume shuffling values across rows suffices | Real values remain and correlations leak | Risk review and choose proper techniques. |
| Regex scan finding no emails means clean | Misses odd free text, images, nested files | Format-based coverage and review. |
| Black-box PDF equals redacted | Hidden text/metadata stays readable | True redaction + extract/render verification. |
| Auto-keeping unknown columns | New schemas leak PII straight out | Fail closed on schema drift. |
| Keeping encrypted staging files forever | Raw remains usable under decrypt rights | Purpose, TTL, cleanup, and audit. |
| Masked data is always `PUBLIC` | Remains linkable/re-identifiable | Classify separately by context/recipient. |
| Having TLS/NDA justifies sending full masked DB to vendor | Recipient receives excessive data | Third-party field/row/purpose scoping. |
| Leaving mapping table next to output | Recipients can reverse-link | Separate vault and permissions; never export mappings. |
| Testing only FKs/regex, skipping usability | Broken datasets push teams back to raw | Simultaneous privacy + utility gates. |
| CI failures dumping all rows | Creates copies in artifacts/logs | Structured metadata and simulated failure data. |
| QA snapshots living forever | Exceeds purpose/retention; hard-to-recall sprawl | Owner, triggers, TTL/retention, cleanup evidence. |
| Assuming masked backups are harmless | Old copies leak/miss policies or return on restore | Restore reviews and lifecycle controls. |
| Treating masking as a substitute for deletion | Sources/copies still hold real data | Retention/deletion per data map and obligations. |

## 32. Self-assessment checklist

- Can I explain **static masking as transforming and saving a copy**, distinct from query-time dynamic masking?
- Do I understand why masked copies **are not automatically anonymous/`PUBLIC`** and still need recipient-based review?
- Have I defined **purpose, target scope, data owner, recipient, and environment** before reading the source?
- Did I check whether **synthetic or aggregated data** meets the goal better than masked raw copies?
- Does the data inventory cover **structured fields, nested JSON, free text, PDFs, images, OCR, logs, exports, and backups**?
- Do unknown fields/file types trigger **`BLOCK`/`REVIEW`** instead of auto-keeping?
- Are **field/row allowlists** applied, minimizing data at the source before transformation?
- Did I pick appropriate **drop, null, substitution, pseudonymization, date shifting, generalization, or suppression** per need?
- Do primary and foreign keys have **consistent mappings** without retaining real IDs?
- Are mapping tables and secrets confined to the **trusted workspace/vault**, never shipped to target datasets?
- Did I evaluate **cross-dataset linkability**, collisions, low-entropy domains, and rare values?
- Do fake emails/phones/test credentials have **safeguards preventing contact with real people**?
- Are temporal/geographic fields accurate enough for tests without unneeded precision?
- For PDFs/images, are **true redaction, metadata cleanup, and hidden-text checks** enforced?
- Is text/attachment content unparseable by engines **quarantined or dropped from output**?
- Does raw staging enforce encryption, tight permissions, **cleanup even on job crashes**, and zero external egress?
- Are copies blocked from publishing to QA/vendors until **both privacy and utility validations PASS**?
- Did I test **schemas, uniqueness, FKs, business invariants, null patterns, and edge cases**?
- Are **uniqueness/linkability/inference** evaluated, not merely email/phone regexes?
- Do APIs, search, exports, CI, and logs avoid creating raw copies or leaking out-of-scope mappings?
- Are QA/vendors blocked from **production credentials, KMS grants, or source reads**?
- Do snapshots carry **policy version, source manifest, verification evidence, owner, classification, and retention**?
- Are secondary copies (**CI artifacts, laptops, notebooks, backups, vendor exports**) inventoried and bounded?
- At test-cycle end, is **disposition and reconciliation** executed rather than keeping snapshots forever?
- When source corrections/deletions or schema updates occur, is there a review for dependent masked copies?
- Do metrics track **residual sensitive exposures, valid relationships, raw staging age, and re-identification risk**?
- Can I demonstrate that **static masking + access control + minimization + retention** work together across the lifecycle?

**Expected learning outcome:** learners can choose static masking over raw production cloning when appropriate, design purpose- and recipient-driven policies, minimize data before extraction, apply controlled substitution/generalization/redaction/pseudonymization, preserve table links via consistent mappings, handle nested/unstructured data, verify privacy risks and business utility prior to publication, protect raw staging/mapping secrets, and govern versions, access, copies, retention, and deletion so **test, analytics, and integration environments do not become unnecessary stores of personal data**.
