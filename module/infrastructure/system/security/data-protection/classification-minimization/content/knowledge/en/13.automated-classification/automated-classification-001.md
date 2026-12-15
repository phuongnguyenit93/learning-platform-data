# Rule-based classification: Automated data classification based on rules

In systems with hundreds of APIs, data tables, documents, and event streams, requiring staff to manually label every data field can hardly keep pace with the rate of change. One approach is to define **explicit conditional rules** so the system automatically detects sensitivity signals, proposes or assigns labels, and then translates those labels into appropriate protection policies. This approach is called **rule-based classification**.

For example, a field declared as `password_hash`, a `customer_email` column, an export from a customer warehouse, and a configuration containing a private key do not share the same sensitivity level. A rule engine can recognize them based on **data type, schema, source, content pattern, metadata, and context**. However, a string that looks like an email is not necessarily real personal data, while a record matching no pattern may still contain a secret. Therefore, rules are **explainable and testable** decision-support tools, not proof that all data has been classified accurately.

This lesson belongs to the **Automated Classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing classification and data minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scopes; learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle.

After this lesson, learners can:

- Distinguish **rule-based classification** from manual classification, ML-based classification, sensitive data detection, and DLP enforcement.
- Build rules from schemas, field names, content types, patterns, dictionaries, sources, and trusted metadata.
- Design precedence, multi-rule match handling, multi-dimensional labels, exceptions, and indeterminate outcomes.
- Organize a pipeline with versioning, evidence, ownership, auditing, and manual review mechanisms.
- Feed labels into access control, masking, export, retention, logging, backup, and test data.
- Test false positives/false negatives, performance, schema drift, and safe behavior when information is missing.

## 1. What is rule-based classification?

**Rule-based classification** is a method that uses a predefined set of rules to assign one or more classification attributes to data. Each rule specifies conditions, an applicable scope, and expected outcomes.

General form:

```text
IF (conditions on field, content, source, metadata, or context)
THEN (propose/assign category, classification level, or handling requirement)
WITH (rule_id, version, rationale, scope, and verification state)
```

Examples:

- If the schema confirms the `credential_private_key` field contains key material, assign the `CRYPTOGRAPHIC_SECRET` category and propose a high protection level.
- If a file from the `customer_support_attachment` stream contains signs of contact information, propose the `PERSONAL_CONTACT` category and route for review when confidence is insufficient.
- If a dataset is an exact export from an asset approved with a `RESTRICTED` label, inherit the appropriate protection level along with lineage; **do not downgrade the label merely because the format changed**.
- If a reporting purpose only requires `order_count`, a rule can detect that `customer_email` is a field **not permitted to enter that pipeline**; this conclusion must rely on an approved purpose mapping, not just the field name.

Here, **data classification** determines the nature and protection level. Blocking exports, masking, or deletion is a **separate policy enforcement step** that takes the classification result as input.

### 1.1. Comparing classification approaches

| Approach | Relies on | Strengths | Key limitations |
|---|---|---|---|
| **Manual** | Assessment by responsible personnel | Understands business context and impact | Hard to scale, prone to inconsistency |
| **Rule-based** | Explicit conditions, metadata, and deterministic patterns | Explainable, testable, auditable, and runs consistently | Easily misses unfamiliar patterns, struggles with complex semantics |
| **ML-assisted** | Models trained on data and features | Detects contextual signals more flexibly | Errors, drift, harder to explain, requires model governance |
| **Hybrid** | Rules + model signals + human reviewers | Increases coverage, applies risk-based controls | Requires orchestration of precedence, review, and quality evaluation |

Rule-based approaches are generally well-suited as a **predictable foundation** for clear fields and sources. For free-form notes, scanned images, or specialized contexts, supplementary checks should be combined rather than treating a single regular expression as sufficient.

## 2. Rule outputs: category, level, and state are not the same

A common design mistake is storing only `sensitive: true`. That fails to indicate **in what way the data is sensitive, how it must be protected, and why**.

The following dimensions should be distinguished:

| Dimension | Meaning | Examples |
|---|---|---|
| **Data category** | What group does the data belong to? | `PERSONAL_CONTACT`, `FINANCIAL`, `AUTH_SECRET` |
| **Classification level** | Protection level based on impact and policy | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `SECRET` |
| **Handling restriction** | Actions that need to be restricted | `NO_RAW_LOG`, `REVIEW_EXTERNAL_SHARE` |
| **Purpose mapping** | Defined processing purpose | `ORDER_NOTIFICATION`, `FRAUD_INVESTIGATION` |
| **Label state** | Is the label effective or only proposed? | `PROPOSED`, `VERIFIED`, `PENDING_REVIEW` |
| **Evidence/provenance** | Why does the label exist, and which source is trusted? | `rule_id`, `asset_id`, `schema_version` |

Level names such as `SECRET` and others are **examples of an internal taxonomy**, not a mandatory scale for every organization. The ordering of levels and control rules must be defined in policy.

A rule detecting `EMAIL_PATTERN` can propose the `PERSONAL_CONTACT` category. However, it **must not independently determine the legal basis for processing, consent, or lawfulness of sharing**. Those conditions belong to purpose approval and the relevant accountability processes.

## 3. Signal sources for writing rules

Good rules typically draw on multiple signal groups. Each group has its own strengths and risks.

### 3.1. Field names and schema

Examples of field names include `email`, `phone_number`, `access_token`, `date_of_birth`, and `account_number`. These can be combined with data types, annotations, a schema registry, and source documentation.

The advantage is low cost and the ability to apply rules before reading actual data. The limitation is that field names can be inaccurate or generic: `value`, `payload`, and `description` do not reflect content; `email_sent` might simply be a boolean flag.

**Rules based on field names should only serve as signals**, not a substitute for verifying type, source, and content. Do not classify a guide document as `SECRET` merely because the string "secret" appears in its filename.

### 3.2. Data types and formats

Detectors can identify:

- A data type or schema defined for an information category.
- String structures resembling email addresses, phone numbers, account numbers, or tokens.
- PEM header indicators in key files, provided context is evaluated to avoid mistaking documentation examples.
- Document, scanned, or binary formats requiring a dedicated extraction pipeline.

**A regex detecting an indicator** is not equivalent to verifying real data. A phone-number-like string may be test data; a real secret may not match any common pattern.

### 3.3. Source and provenance

Trusted sources can provide strong signals: a table verified by a data owner to contain financial information, a webhook from a partner, a bucket storing HR documents, or a data stream copied from a `RESTRICTED` asset.

Rules can inherit classifications **if lineage is trusted and the content has not been transformed in a way that alters the assessment**. External sources or self-declared client metadata must not be permitted to downgrade a label.

### 3.4. Purpose and consumer

A field may be permitted for order delivery functionality but **unnecessary** for a monthly order count report. Purpose signals should come from an approved purpose registry, not from a client-supplied `purpose=analytics` header.

Purpose-based rules help decide **whether a field may enter a pipeline**. This is a supplementary minimization control and does not independently infer a field's sensitivity solely from purpose.

### 3.5. Dictionaries and reference lists

Project term lists, internal scope codes, registered identifiers, or exact-data-match lists can help reduce false positives.

However, reference lists themselves may contain sensitive data. Plaintext full customer records should not be loaded into the rule registry or logged in match results. Access, purpose, retention, and secure matching mechanisms must be strictly constrained.

### 3.6. Document and asset context

For example, a document from the finance department, located in a folder accessible only to authorized staff, carrying a source `CONFIDENTIAL` label, and containing transaction summary tables. Combining context improves decision quality.

Conversely, a `public` folder on a shared drive does not automatically prove every file inside has been approved for public release. Only **verified metadata from trusted sources** may be used as a basis to lower protection levels.

## 4. Structure of a governable rule

A rule should consist of more than `if email then confidential`.

| Attribute | Role |
|---|---|
| `rule_id`, `version` | Identifier and change history |
| `owner`, `approver` | Parties accountable for conditions and outcomes |
| `scope` | Applicable system, asset/field type, or environment |
| `predicates` | Conditions on schema, content, provenance, and context |
| `match_semantics` | Whether all conditions or any condition must match |
| `action` | Add category, propose level, set review flag, or deny |
| `priority` / `precedence` | How to resolve when multiple rules match |
| `evidence_policy` | Record signal type and ID without copying raw data |
| `review_policy` | When human review or adjustment is required |
| `tests` | Positive, negative, and edge-case samples |
| `effective_from`, `status` | Currently active version and whether execution is enabled |

Rules should reside in a registry with version control, change review, and rollback capability. Separate **decision-making policy** from execution code so consistency can be verified across APIs, data lakes, DLP, and document stores.

## 5. YAML rule registry example

This template illustrates **an internal design schema**, not the syntax of a specific classification product. The patterns are intended solely for preliminary detection and must be tested in a real system.

```yaml
rule_set_id: DATA_CLASSIFICATION_RULES_V1
owner: data-security-governance
classification_policy_ref: CLASSIFICATION_LEVELS_V2
default_when_unknown: PENDING_REVIEW
schema_version: 1

rules:
  - rule_id: AUTH_SECRET_BY_VERIFIED_SCHEMA
    version: 1
    scope:
      asset_types: [database_field, application_config]
    all_of:
      - field_annotation_equals: CRYPTOGRAPHIC_SECRET
      - source_schema_verified: true
    result:
      categories: [AUTH_SECRET]
      minimum_level: SECRET
      restrictions: [NO_RAW_LOG, NO_EXTERNAL_EXPORT]
      review_required: false
    priority: 100

  - rule_id: PERSONAL_EMAIL_DETECTION
    version: 2
    scope:
      asset_types: [text_field, document_text]
    all_of:
      - signal_type: EMAIL_PATTERN
      - match_count_at_least: 1
    result:
      categories: [PERSONAL_CONTACT_CANDIDATE]
      proposed_level: CONFIDENTIAL
      review_required: true
    priority: 50

  - rule_id: INHERIT_VERIFIED_SOURCE_LABEL
    version: 1
    scope:
      asset_types: [file_copy, dataset_copy]
    all_of:
      - lineage_verified: true
      - transformation_type: EXACT_COPY
    result:
      inherit_classification: true
      inherit_restrictions: true
    priority: 80

  - rule_id: ANALYTICS_FIELD_SCOPE
    version: 1
    scope:
      pipelines: [monthly_order_count_report]
    all_of:
      - approved_purpose_equals: MONTHLY_ORDER_COUNTS
      - requested_field_not_in:
          - report_month
          - completed_order_count
    result:
      action: DENY_FIELD_EXPORT
      reason_code: FIELD_NOT_NEEDED_FOR_PURPOSE
    priority: 110

governance:
  require_approval_for_level_downgrade: true
  reject_unverified_client_labels: true
  audit_match_metadata_only: true
  recheck_on_schema_change: true
```

In the `AUTH_SECRET_BY_VERIFIED_SCHEMA` rule, the organization has already verified annotations through a separate process, so the label can be assigned directly. In the `PERSONAL_EMAIL_DETECTION` rule, a pattern match **lacks sufficient context** to automatically conclude every asset contains personal data; the system proposes a label and routes it for review.

The `ANALYTICS_FIELD_SCOPE` rule is a **data minimization gate**, not a sensitivity rule. It is included to illustrate how existing categories/levels combine with processing purposes; in practice, the classification rule engine may be separated from the authorization/sharing policy engine.

### 5.1. Do not store sensitive values in the rule registry

The rule registry should contain patterns, signal types, reference IDs, and policies rather than plaintext lists of real passwords or personal emails. Test suites should use synthetic strings clearly identifiable as test data.

Any real reference matching list, if strictly necessary, must also be governed as a sensitive asset: access control, usage restrictions, encryption, retention, and re-identification assessment.

## 6. Pattern matching and regex limitations

Regex is useful when an indicator follows a specific structure. However, scanning with an overly broad regex causes **false positives**, while an overly narrow regex causes **false negatives**. Furthermore, expressions with uncontrolled complexity can exhaust CPU when scanning long texts.

### 6.1. Illustrative email detection pattern

```text
# Regex to detect email indicators for feeding into a classifier;
# not a full email address validator.
[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}
```

This pattern can recognize `test.person@example.invalid` in a fixture. However, it does not handle all valid addresses, special domains, Unicode, line-wrapped text, or obfuscated emails. Likewise, a dummy email appearing in a user guide is insufficient to conclude the document contains real customer data.

### 6.2. Improving accuracy with contextual checks

Instead of evaluating only the matched string, you can combine:

1. Verified schema field name is `contact_email`.
2. Source is a customer contact intake form.
3. Approved purpose is support communication or notifications.
4. Pattern matches within that field or text span.
5. Document is not part of a verified fixture/test set.

Under these conditions, the signal is stronger, though **scale, risk, and consequences of mislabeling** must still be assessed.

### 6.3. Scanner engine safety

- Enforce appropriate limits on input length, file size, iteration count, and scan duration.
- Avoid regexes with catastrophic backtracking; prefer bounded-resource engines or structures.
- Do not execute macros or embedded code when reading documents for classification.
- For compressed archives, limit recursion depth, file count, and decompressed size, and guard against zip bombs.
- When a parser fails or cannot read a file, record `UNSCANNED` instead of `CLEAN`.
- Do not write full matched strings to logs or tickets, as doing so can inadvertently create copies of secrets.

**Counting pattern matches is not equivalent to assessing risk.** A single real private key appearing once can be far more severe than thousands of dummy emails in sample documentation.

## 7. Multiple matching rules: precedence, merging, and conflicts

A single document may match multiple rules: containing a phone number, being copied from a sensitive internal store, and entering a report export stream.

Using only "last matching rule overwrites earlier ones" makes outcomes depend on execution order and risks **unintended downgrades**.

An explicit merge policy must be defined:

| Situation | Appropriate handling principle |
|---|---|
| Multiple distinct categories | Retain the **set of categories** rather than picking just one |
| Multiple sensitivity levels | Select a protection level no lower than the mandatory level from trusted sources; review conflicts |
| One rule requires blocking export | Do not allow a less strict rule to automatically override it |
| Verified source label vs. heuristic signal | Do not allow weak signals to downgrade an approved label |
| User requests a downgrade | Requires authorized review and supporting evidence |
| Missing provenance / unreadable asset | `UNKNOWN`/`PENDING_REVIEW` and protect according to policy |
| Contradictory rules | Flag conflict, record rule IDs, route for review |
| Label after transformation | Inherit or re-evaluate based on transformation type and traceability |

For example, a file carries a source `SECRET` label, while extracted content only shows ordinary strings. **Do not automatically downgrade to `INTERNAL`** simply because the scanner found no indicators. You must verify whether the copy actually removed secret information, how complete the analysis was, and who holds authority to downgrade.

### 7.1. An illustrative precedence order

A policy might specify:

1. **Mandatory obligations/controls** and non-waivable sharing blocks.
2. **Verified labels from trusted sources** with lineage.
3. **Rules based on approved schemas/annotations**.
4. **Content and dictionary signals** to add categories or propose review.
5. **Default level when information is missing** (never automatically public).

This is one way to structure decisions, not a universal formula for every company. "Higher priority" does not mean a content rule may override mandatory security restrictions; a clear policy model distinguishing **minimum level, proposed level, and deny action** is required.

## 8. Auditable automated classification pipeline

```mermaid
flowchart TD
    A["Sources: database, API, file, event, log"] --> B["Asset ID + owner + purpose + lineage"]
    B --> C["Read trusted metadata/schema"]
    C --> D["Extract only necessary content, bounded"]
    D --> E["Run versioned rule set"]
    E --> F["Merge category, level, restriction"]
    F --> G{"Clear and eligible for auto-label?"}
    G -- "No" --> H["PENDING_REVIEW / appropriate quarantine"]
    G -- "Yes" --> I["Write label + evidence metadata"]
    H --> J["Reviewer decides with audit trail"]
    J --> I
    I --> K["Policy enforcement: access, masking, DLP"]
    K --> L["Lineage, retention, deletion, and monitoring"]
    L --> M["Re-review when schema/purpose/source changes"]
```

**The extraction step** should read only the content genuinely needed and within approved scope. Do not centralize all sensitive data into an unprotected scanner store solely for classification purposes.

### 8.1. Metadata first, content scan when needed

If the data catalog and schema already verify that a field holds a private key, the protection level can be determined from metadata **without printing or transmitting the key value** to a classification service. For unstructured documents, content scanning may be necessary, but regions, purpose, and scanner permissions should be constrained, avoiding unnecessary storage of extracted content.

### 8.2. Evidence metadata instead of payload

A decision record might store:

```yaml
asset_id: support/ticket-204/attachment-1
content_version: sha256-reference-version-7
classification_result:
  categories:
    - PERSONAL_CONTACT_CANDIDATE
  proposed_level: CONFIDENTIAL
  effective_level: CONFIDENTIAL
  decision_state: PENDING_REVIEW
  matched_rules:
    - rule_id: PERSONAL_EMAIL_DETECTION
      version: 2
      signal: EMAIL_PATTERN
      match_count: 2
  source_lineage_verified: true
  classifier_version: DATA_CLASSIFICATION_RULES_V1
  decided_at: "2026-11-30T08:00:00Z"
  evidence_storage_ref: restricted-evidence-reference
```

The `content_version` value here is merely an **illustrative reference identifier**, not a digest computed from a real document. Detected email addresses do not need to be stored in audit logs to prove the rule executed. If a snippet must be kept for review, place it in a protected store with narrow permissions and separate retention.

### 8.3. Classifier pseudocode

```text
classify(assetId, trustedContext):
    asset = catalog.getVerified(assetId)
    if asset is missing:
        return protectedPendingReview("UNKNOWN_ASSET")

    metadata = loadApprovedSchemaAndLineage(asset)
    if metadata is insufficient:
        return protectedPendingReview("MISSING_PROVENANCE")

    signals = collectAllowedSignals(asset, metadata)
    if signals.scanFailed or signals.isPartial:
        return protectedPendingReview("SCAN_INCOMPLETE")

    matches = []
    for rule in ruleRegistry.getActiveRulesFor(asset.type):
        if rule.scopeMatches(asset, trustedContext)
           and rule.predicatesMatch(metadata, signals):
            matches.add({
                ruleId: rule.id,
                version: rule.version,
                action: rule.action
            })

    decision = policyResolver.combine(
        trustedLabels = asset.verifiedLabels,
        ruleMatches = matches,
        classificationOrder = approvedClassificationOrder()
    )

    if decision.hasConflict or decision.needsManualReview:
        persistEvidenceMetadata(asset.id, matches, "PENDING_REVIEW")
        return protectedPendingReview("REVIEW_REQUIRED")

    persistLabelWithVersion(asset.id, decision, matches)
    publishPolicyMetadataToConsumers(asset.id, decision)
    return decision
```

This is **illustrative pseudocode**, not sufficient for production use. A real system also needs scanner identity authentication, source-scoped authorization, handling of content changes during scanning, distributed processing, version consistency, resource limits, and retries. In particular, `trustedContext` must never be taken solely from self-asserted values sent by the requester.

## 9. Labeling at field, record, asset, and derived-data levels

Classification can occur at multiple levels:

| Level | Example | Consequence |
|---|---|---|
| **Field** | `account.contact_email` → `PERSONAL_CONTACT` | Column-level masking or access restriction |
| **Record** | A ticket with free text containing health details | May require per-record restrictions |
| **Dataset/table** | Large-scale customer profile collection | Asset-level access, sharing, and retention controls |
| **Document/attachment** | PDF containing identifiers | DLP and protecting the entire file if sensitive parts are not separated |
| **Chunk/region** | OCR segment or sensitive image region | Redaction and controlled partial retrieval |
| **Derived output** | Copies, reports, transcripts, embeddings | Classify based on content, lineage, and inference risk |

If a file contains a `SECRET` section and storage does not support section-level permissions, the **entire file** typically needs protection at the corresponding level, or a verified redacted version must be created for sharing.

Inheritance rules should track:

- Source asset and **content version**.
- Transformation type: exact copy, field filtering, aggregation, OCR, translation, summarization, masking.
- Approved categories and classification from the source.
- Whether sensitive data can still persist or be inferred.
- Who approved any downgrade, if applicable.
- Resulting copies, indexes, export files, and recipients.

An export from a `CONFIDENTIAL` database to CSV does not become `INTERNAL` merely because it is no longer inside the database. Similarly, AI summaries or embeddings are not automatically considered anonymous.

## 10. Example: column control and report export

Suppose a sales system has the following fields:

```text
orders(
    order_id,
    customer_email,
    shipping_address,
    total_amount,
    created_at,
    payment_token_reference
)
```

Business need: generate a **monthly completed order count** report.

A rule engine can:

1. Detect `customer_email` belongs to the contact information category and require an appropriate label.
2. Recognize `shipping_address` contains address data requiring protection.
3. Flag `payment_token_reference` for review based on usability and context; do not assume a reference token is harmless or that it is a private key.
4. Read the approved `MONTHLY_ORDER_COUNTS` purpose.
5. Check the field mapping: the purpose requires only month and order count.
6. Block sending `customer_email`, address, and token to the report.
7. Record output dataset lineage and assess classification based on **aggregation level and inference risk**, rather than mechanically copying source labels in every case.

An appropriate output dataset might be:

```text
monthly_orders(
    report_month,
    completed_order_count
)
```

**Note:** Even when outputs omit emails, monthly or overly granular group reports can still reveal information when combined with other sources. Downgrading requires an appropriate risk assessment step.

## 11. Example: protecting logs and telemetry

Suppose a Spring Boot application emits event logs:

```json
{
  "event": "checkout_failed",
  "route": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "customer_email": "demo@example.invalid",
  "authorization": "Bearer DEMO_ONLY"
}
```

The `customer_email` and `authorization` fields are unnecessary for tracking payment failure rates. A structured-log rule can recognize `customer_email` as a contact-information candidate and `authorization` as a field **prohibited from telemetry collection**. However, the system should not wait until logs reach the observability store to detect this.

A better design is:

```json
{
  "event": "checkout_failed",
  "route_template": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "duration_ms": 190,
  "request_id": "req-demo-001"
}
```

Protection points:

- **Instrumentation at the source** using a field allowlist; never log request bodies, cookies, tokens, or sensitive queries.
- Collector schema validation as a **supplementary defense layer**, not the sole protection point.
- Rule engine monitoring **schema drift**: newly introduced unapproved fields must be rejected or quarantined.
- Dashboards exposing only signals serving the purpose, with access control and retention.
- When a real credential is found in logs or traces, handle it as a risk event: stop further logging, identify copies/recipients, evaluate credential revocation or rotation per procedure, and record evidence without copying the secret.

**Do not resolve the incident merely by labeling the log `SECRET`.** Sensitive values may already have been transmitted to providers, buffers, DLQs, or backups.

## 12. Evaluation workflow and handling mislabeling

### 12.1. False positives and false negatives

- **False positive:** a rule flags data as sensitive when it does not actually belong to that class. For example, a programming tutorial containing dummy emails.
- **False negative:** a rule fails to detect actual sensitive data. For example, a contact number inside a scanned image or a credential whose format lacks a rule.

The impacts are asymmetric. False positives impede sharing and increase review costs; false negatives can lead to data exposure if the system relies on "no rule matched" to grant broad access.

Therefore, explicit **indeterminate** states are needed: `UNKNOWN`, `UNSCANNED`, `PENDING_REVIEW`. These states **must never be treated as `PUBLIC` or "safe to export"**.

### 12.2. Precision and recall

Given a sample dataset classified through a verified process, you can measure:

```text
Precision = TruePositive / (TruePositive + FalsePositive)
Recall    = TruePositive / (TruePositive + FalseNegative)
```

These metrics are computed **on a specific test set and defined labeling criteria**, not as a universal claim that the system finds all secrets.

A multi-category model must be measured **per category, source, and file type**—for example, emails in SQL tables, contact details in scanned PDFs, and credentials in configs. Pattern detection rates on plain text strings do not reflect the ability to detect information inside images or audio.

### 12.3. Test fixtures and gold-labeling workflow

To evaluate quality:

1. Construct **controlled** positive and negative samples, preferring synthetic data.
2. Define expected categories, levels, or review actions from the approved taxonomy.
3. Cover casing, Unicode, newlines, malformed formats, field aliases, and misnamed fields.
4. Add near-match non-sensitive cases to measure false positives.
5. Add unscannable files or missing-provenance sources to verify safe fallback behavior.
6. Run regression tests whenever rules, parsers, OCR, schemas, or policies change.
7. Store metrics and change rationale in version history; do not put real sensitive payloads into test reports.

Do not use production data to build test suites without appropriate purpose and authorization. Simply hiding person names in a copy does not guarantee re-identification risks are eliminated.

## 13. Operating a rule engine at scale

### 13.1. Classify from metadata before reading payloads

Prioritize data from verified catalogs, schemas, and metadata: fields, annotations, sources, and current classifications. Scan content only when necessary and within permitted scope.

Benefits: reduces duplication of sensitive data, lowers processing time, and reduces the risk of feeding content into scanner systems.

### 13.2. Change-driven and versioned scanning

Classification can run when assets are created, when schemas change, during scheduled inventories, or after policy updates. Results must be bound to the **content/schema, rule set, and policy versions**.

If a file changes after scanning, the old label may no longer reflect its content. To avoid *time-of-check/time-of-use* bugs, export systems must verify that the shared copy is the **exact version that was classified and approved**.

### 13.3. Performance, scanner protection, and distribution

- Set CPU, memory, retry, recursion depth, and file size limits for scanners.
- Scan in batches with checkpoints; prioritize new or high-risk assets.
- Do not log raw payloads on parser errors; log only error codes, asset IDs, and rule versions under access control.
- Avoid uncontrolled caches holding extracted text or sensitive data samples.
- Separate read permission on source content from write permission on labels; never allow scanners to modify business data.
- Monitor failure rates, backlogs, completion times, and unevaluated assets.
- When classification is unavailable, follow policy-approved behavior: block sensitive flows, quarantine, or restrict access; never default to "allow through."

### 13.4. Classifying derived data and copies

A rule may assign labels at ingestion, but subsequent copies such as CSVs, PDF exports, BI datasets, logs, caches, backups, or test data must retain labels or be re-evaluated with evidence.

In particular, **a copy from an asset classified as `SECRET` must not be automatically downgraded** merely because the destination tool lacks a metadata field. If label propagation is unsupported, equivalent controls must be applied at the destination or the flow must be blocked.

## 14. Connecting automated labels to policy enforcement

Classification typically precedes or coordinates with authorization and data protection systems:

```mermaid
flowchart LR
    A["Asset + metadata + content"] --> B["Rule-based classifier"]
    B --> C["Category / level / confidence / status"]
    C --> D["Data catalog and lineage"]
    C --> E["Access / purpose policy engine"]
    E --> F["API / BI / DLP / export"]
    D --> G["Retention and deletion workflow"]
    F --> H["Decision audit and runtime verification"]
    G --> H
```

For example, a document with `classification=CONFIDENTIAL` and category `PERSONAL_CONTACT`:

- **Access:** only accounts/workloads with the appropriate role and permissions.
- **Masking:** produce a redacted version when recipients only need non-identifying content.
- **Sharing:** verify purpose, recipient, and applicable conditions before exporting data.
- **Retention:** apply policies based on purpose and obligations; do not infer retention solely from the word `CONFIDENTIAL`.
- **Deletion:** track source files, derived copies, indexes, caches, backups, and exports within scope.
- **Audit:** record actor, asset ID, policy version, and decision while avoiding raw sensitive data.

### 14.1. Data export gate pseudocode

```text
authorizeExport(actor, assetId, purposeId, fields, destination):
    asset = catalog.getVerified(assetId)
    label = classifier.getEffectiveLabel(assetId, asset.version)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or label is missing:
        deny("Unknown asset or classification")

    if label.state in ["UNKNOWN", "UNSCANNED", "PENDING_REVIEW"]:
        deny("Classification not verified for this export")

    if purpose is missing:
        deny("Unapproved purpose")

    if not accessPolicy.allows(actor, asset, purpose, destination):
        deny("Actor, purpose or recipient not permitted")

    if not processingConditionsSatisfied(asset, purpose, destination):
        deny("Required processing conditions missing")

    if not approvedFieldScopeAllows(fields, asset, purpose):
        deny("Requested fields exceed approved scope")

    output = readMinimumData(asset, fields, purpose)
    output = enforceHandlingRestrictions(output, label, destination)

    if not destinationEnforcesRequiredControls(destination, label):
        deny("Destination cannot protect output")

    registerOutputLineageAndRetention(output, asset, purpose, destination)
    auditMetadataOnly(actor.id, asset.id, purpose.id, "allow")
    deliver(output, destination)
```

This pseudocode illustrates design thinking only. A real implementation must handle version checks prior to reading, transactions, record-level permissions, retries, temporary file protection, and cases where data reached the destination but lineage recording failed.

**Warning:** Client-supplied `purposeId` and `label` values are not valid evidence. They must be bound to trusted metadata, identity, policy, and approval state.

## 15. Governance: who modifies rules and who downgrades labels?

A long-lived rule set evolves with schemas, regulations, products, and new data. Responsibilities must be clearly separated:

| Role | Responsibilities |
|---|---|
| **Data owner** | Defines data groups, purposes, impact levels, and usage boundaries |
| **Security owner** | Reviews classification risks, protection levels, DLP, access, and security exceptions |
| **Privacy/legal** | Determines processing conditions and applicable contextual obligations |
| **Data steward / taxonomy owner** | Maintains category/level catalogs, rule registry, and metadata quality |
| **Engineering/platform** | Builds classifiers, deploys rules, secures pipelines, tests, and operates |
| **Authorized reviewer** | Inspects conflicting results, high-risk cases, and downgrade requests |
| **Delegated risk owner** | Accepts residual risk within permissible scope and duration |

Every rule change can impact thousands of assets. Therefore, you need:

1. **Change proposal** describing rationale, scope, and expected impact.
2. **Unit/regression tests** with standardized test fixtures.
3. **Dry run/shadow mode** comparing new labels against current labels before broad rollout.
4. **Review and approval** for changes that lower protection levels or expand access.
5. **Bounded rollout**, monitoring label change rates and errors.
6. **Rollback** of the rule set, along with remediating any assets erroneously downgraded.
7. **Audit** capturing rule version, approver, timestamp, and affected data at the metadata level.

Do not allow an export requester to add a rule saying "all CSVs from this group are `PUBLIC`" and use it to downgrade sensitive sources.

## 16. Scenario: classifying files, test data, and exports

**Context:** A customer support platform stores tickets, emails, scanned PDFs, and technical logs. The operations team wants to use a rule engine to classify data and sync selected documents to a search service. Other data is copied to staging for feature testing.

Illustrative assets:

| Asset | Signal | Initial decision |
|---|---|---|
| Ticket containing a real email in body | Pattern + verified support source | Propose `PERSONAL_CONTACT` category; requires context-appropriate protection |
| Scanned PDF with ID document image | Standard text parser cannot read it | Route to secure OCR/review; do not treat "no match" as clean |
| Coding guide containing `demo@example.invalid` | Regex matches dummy email | Potential false positive; check context/fixture |
| Log containing `Authorization` header | Structured field in prohibited collection group | Prevent logging at source; remediate any exposed data if present |
| Aggregated monthly ticket count dataset | Derived from sensitive source | Re-evaluate after aggregation, check small-group inference risk |
| Ticket copy placed in staging | Exact copy from classified asset | Do not auto-downgrade; prefer synthetic data and copy controls |

### 16.1. Implementation approach

1. Register sources, owners, purposes, asset IDs, and data flows for tickets, PDFs, logs, and the search store.
2. Use verified schemas/metadata for initial labeling; inspect free-form content only within necessary bounds.
3. When a PDF cannot be scanned, return `UNSCANNED` and restrict sharing until further processing.
4. When a regex matches a dummy email, do not rely solely on that match to claim the document holds customer records; record evidence and review mechanisms.
5. At the log producer, strip sensitive headers before emitting events; do not rely solely on dashboard redaction.
6. When indexing documents, preserve source ID, classification, and purpose restrictions per chunk or retrieval point.
7. For staging, generate synthetic data or approved transformed datasets; avoid copying raw production data unnecessarily.
8. For exports, the policy engine verifies label, purpose, recipient, field subset, and retention.

The goal is not simply "detecting more," but **detecting reliably enough to govern consequential actions**.

## 17. Testing rule-based classification

| Test group | Action | Expected result |
|---|---|---|
| **Field name** | Add `customer_email` to verified schema | Category proposed/applied per rule version |
| **Similar name** | Add boolean `email_sent` | Not treated as an email value merely due to word overlap |
| **Positive pattern** | Test text contains `demo@example.invalid` | Detector returns accurate evidence without writing the value to audit logs |
| **Negative pattern** | Email-like string failing criteria | No false conclusion; detector quality tracked |
| **Contextual content** | Guide document with dummy data | No automatic high-sensitivity assignment without supporting evidence |
| **Technical secret** | Field annotated `CRYPTOGRAPHIC_SECRET` | Appropriate protection level and handling requirements |
| **Rule conflict** | Two rules propose different levels | Never downgrade contrary to policy; log conflict/review |
| **Source label** | Copy asset verified as `SECRET` | Retain label and lineage |
| **Downgrade** | Client sends `classification=PUBLIC` | Does not alter approved label |
| **Unscanned file** | Encrypted PDF or parser failure | `UNSCANNED`, sharing restricted |
| **OCR/scan** | Image file containing test info | Scanned or flagged for review; never assumed safe |
| **Small group** | Summary report covering a single individual | Not automatically downgraded to `PUBLIC` |
| **Wrong purpose** | Request email for report needing only order counts | Unnecessary field blocked per policy |
| **Log/trace** | Log test request with dummy token | Token omitted at source, collector, error handler, and export |
| **Schema drift** | Add new column to API/event | Detected and requires policy review/update |
| **Rule version** | Enable V2 rule set on an asset group | Results traceable by version, rollback available |
| **Scanner permissions** | Scanner accesses out-of-scope source | Denied, metadata audited |
| **DLP/export** | Export file with sensitive data to unapproved destination | Blocked by policy, not merely labeled |
| **Backup/restore** | Restore asset after label change or deletion | Reapply appropriate labels, permissions, and retention |
| **Performance** | Scan large files, catastrophic regex patterns | Resource limits hold without stalling pipeline |
| **Deletion** | Delete expired source and derived copies | In-scope indexes, caches, and exports processed with evidence |

Tests should verify **system output at the receiving boundary**, not just whether the classification function returns a label name. If the classifier works but the exporter ignores the label, policy is not enforced.

### 17.1. Metrics to monitor

- Percentage of data assets with verified classification, category, owner, and purpose.
- Percentage of assets in `UNKNOWN`, `UNSCANNED`, or `PENDING_REVIEW`.
- Precision/recall by rule, data type, source, and format.
- Number of critical false negatives discovered via audits or incidents.
- Percentage of rules with unit/regression tests and assigned owners.
- Count of unapproved downgrades, rule changes, or exceptions.
- Time elapsed from asset modification to re-classification completion.
- Percentage of downstream data retaining labels and lineage.
- Rate of exports blocked due to invalid purpose or destination.
- Percentage of expired copies processed under retention and deletion.
- Number of real credentials detected in logs/repositories and remediation time.

Do not optimize solely for "detection volume." A scanner generating thousands of false alerts desensitizes operations teams to real risks, whereas a low-alert system may simply lack source coverage.

## 18. Common pitfalls

1. **Equating a pattern match with a final classification decision.** Lacks context, provenance, and impact level.
2. **Treating a label as processing authorization.** Classification does not create a legal basis or permit repurposing data.
3. **Trusting field names unconditionally.** `email_sent` differs from `customer_email`; `payload` may hold secrets.
4. **Last matching rule wins.** Can accidentally downgrade labels and produce non-deterministic results.
5. **No unknown state.** "No match" gets treated as "public data."
6. **Ignoring parser/OCR failures.** Scanned PDFs or encrypted documents slip through as clean.
7. **Writing matched values into audit logs.** Creates a secondary sensitive data store inside classification logs.
8. **Unbounded regexes.** Prone to resource exhaustion or exploitation on large inputs.
9. **Scanning only business tables.** Overlooks files, logs, caches, backups, events, test data, and derived outputs.
10. **Labeling only at the source.** After conversion, export, OCR, or RAG, labels are lost downstream.
11. **Allowing clients to self-assert labels or purposes.** Creates a policy bypass path.
12. **Relying on stale labels after content changes.** Decisions no longer match the current data version.
13. **Lacking rule versioning and review.** Makes it hard to explain why an asset was downgraded or blocked.
14. **Auto-downgrading after unverified masking.** Data may still be linkable or re-identifiable.
15. **Failing to connect labels to enforcement.** `SECRET` sits in the catalog while exporters and dashboards remain open.
16. **Lacking retention/deletion criteria.** Assets are classified, yet copies persist indefinitely.

## 19. Practical exercise

**Context:** A scheduling application has an `appointments` table, a Spring Boot API, support emails, PDF files, scanned images, logs, a data warehouse, and a staging environment. The organization wants to set up a rule-based classifier to protect data while enabling a daily completed-appointments dashboard.

The system includes these synthetic assets:

- Table `appointments` with `appointment_id`, `contact_email`, `contact_phone`, `appointment_date`, `notes`, and `status`.
- Support tickets containing synthetic email snippets and potentially free-form notes.
- Scanned PDFs with contact numbers inside images and no text layer.
- Test configuration files containing synthetic token strings.
- Logs currently recording full URLs and certain HTTP headers.
- A reporting dataset currently receiving the entire `appointments` table even though only daily completed counts are needed.

Complete the following tasks:

1. Identify **data categories**, preliminary classification levels, and purposes for each asset/field. Explain cases requiring contextual verification.
2. Write at least five **rule definitions** with `rule_id`, `scope`, predicates, proposed category/level, priority, and review action.
3. Distinguish rules detecting sensitive information from rules **blocking fields unnecessary for reporting**.
4. Design precedence when a source field is labeled `CONFIDENTIAL` but a scanner detects only "ordinary text."
5. Define states and workflows for un-OCRable scanned PDFs, encrypted files, or data lacking provenance.
6. Propose a YAML structure for a classification result record including rule version, evidence metadata, source, and review status.
7. Design a data map ensuring labels travel with copies to logs, exports, BI, staging, and derived files.
8. Fix the logging design to avoid recording raw URL queries or HTTP headers containing credentials; provide two tests for error paths.
9. Design a minimal reporting dataset containing date and completed count; evaluate small-group inference risk before downgrading.
10. Build at least ten tests covering positives/negatives, conflicts, schema drift, exports, backup/restore, and deletion.
11. Describe the roles of data owner, security owner, data steward, and engineering in rule changes/downgrades.

**Solution hints:** `contact_email` and `contact_phone` field names are strong signals but require source/schema verification to determine formal levels. `notes` is free-form: it cannot be deemed safe simply because no common pattern matched. Scanned PDFs require OCR or review; OCR failure never triggers a downgrade. Dummy tokens in fixtures test detection rules without introducing real secrets into the lesson. Daily reports do not need contact addresses or notes; reporting streams require separate field limits, permissions, and retention. When changing rules, run regression tests and record versions before deployment.

**Key takeaway:** *Rule-based classification* uses transparent, versioned rules to detect and label data based on schema, content, metadata, provenance, and context. Quality outputs capture **category, level, state, evidence, and source**—not merely a `sensitive` flag. Conflicts, errors, and unknowns must be handled safely, and labels must connect to access control, purpose limitation, masking, DLP, retention, deletion, and copies. Only when policies are enforced and tested across real flows does automated classification meaningfully reduce data risk.
