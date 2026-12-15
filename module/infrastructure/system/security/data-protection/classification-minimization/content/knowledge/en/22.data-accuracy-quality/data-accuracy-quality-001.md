# Data accuracy

## 1. What is data accuracy and why does it relate to data protection?

**Data accuracy** is the degree to which data **correctly reflects the fact, event, or state it is used to represent**, within a **defined context and point in time**. Accuracy does not merely mean a string is entered in a valid format. An address with a complete street number, street name, and postal code can still be an **old address**; a syntactically valid phone number can still belong to **someone else**; a "verified" label can still come from matching against the wrong subject.

The **"Data accuracy"** lesson belongs to the **Accuracy and quality** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing data classification and minimization policies from inventory and sensitivity tagging to purpose and sharing scope; practicing masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the lifecycle. Within that scope, data accuracy is a requirement for **both business quality and privacy/integrity**: inaccurate data can lead to misdelivered orders, disclosing records to the wrong person, denial of service, misclassifying sensitivity levels, over-retention, or creating adverse inferences about individuals.

**Opening scenario:** a customer updates their contact number before delivery. The database records the new number, but old events in the queue, the courier's cache, and the partner export file still hold the previous number. If the courier calls the old number and reads out order details, this is not merely a "data bug" but can be **disclosing information to someone no longer appropriate**. Data accuracy design must answer: which source is trustworthy, how to correct it, where updates must be propagated, what permissions each party has, and what evidence shows the correction has taken effect.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **accuracy** from validity, completeness, consistency, timeliness, uniqueness, precision, and authenticity.
2. Define **fit-for-purpose accuracy** for each group of fields and decisions, without applying a single criterion to all data.
3. Design mechanisms to record **source, timestamp, confidence, verification status, and version** without over-collecting personal evidence.
4. Design role-authorized workflows for **discrepancy detection, verification, correction, dispute, and change propagation**.
5. Handle the accuracy of personal data, classification labels, inferred data, OCR, RAG/AI, logs, and copies.
6. Design data quality rules, metrics, negative tests, retention controls, and backup recovery.
7. Apply a practical scenario involving delivery and customer support.

## 2. Which data quality dimensions differ from accuracy?

Saying "good data quality" is too vague without specifying **along which dimension the data is good**. A value can be valid in format yet factually wrong, or true at an earlier time yet outdated.

| Quality dimension | Check question | Example |
| --- | --- | --- |
| **Accuracy** | Does the value describe the real object/state at the appropriate time? | The contact number actually belongs to the recipient of the current order |
| **Validity** | Does the value conform to schema/format/constraints? | A phone number string with valid structure is accepted |
| **Completeness** | Is enough information present for the purpose? | A home-delivery order has sufficient required address details |
| **Consistency** | Do records/sources contradict one another? | CRM and the delivery system hold the same current address state |
| **Timeliness/Freshness** | Is the value fresh enough for use? | Delivery status is updated before making a support call |
| **Uniqueness** | Are there multiple records for the same entity? | Not creating two customers due to differences in name spelling |
| **Precision** | Does the value have the appropriate resolution? | Birth month instead of exact birth date and time when only age in months is needed |
| **Integrity** | Are values/relationships protected from unauthorized modification, loss, or structural corruption? | Transaction amount is not altered after settlement |
| **Authenticity** | Does the data/source come from the recognized person or system? | Event emitted by an authenticated service |
| **Lineage/Provenance** | Where did the data originate, how was it transformed, and how was it checked? | Delivery status taken from which carrier's event and which version |

**Accuracy cannot be proven solely by regex, NOT NULL, checksums, or digital signatures.** Regex checks structure, NOT NULL checks presence, and checksums/signatures help detect tampering or authenticate source/transit under their respective mechanisms; however, a value **supplied authentically can still be factually wrong**.

### 2.1. Distinguish "true in the record" from "true in the real world"

An event that already occurred may need an **immutable historical record** even when current data has changed. For example, the address on an issued invoice may be the **address recorded at the time of invoicing**, which must not be silently overwritten across all historical records. Meanwhile, tomorrow's delivery function needs the **verified current delivery address**. Two differing values are not necessarily contradictory if their **context and point in time** differ.

### 2.2. Accuracy does not mean "collecting at maximum precision"

If a feature only needs to determine whether a user **meets an age threshold**, collecting and retaining the full day/month/year of birth may be unnecessary if an appropriate method exists to verify the result. **Data minimization limits granularity**, whereas **accuracy requires the right result at the required granularity**. Do not turn accuracy needs into a justification for storing extra GPS coordinates, identity document photos, or indefinite contact history.

## 3. Accuracy depends on purpose and the consequences of error

There is no single standard "accuracy score" that fits every case. Accuracy must be specified according to **processing purpose and the impact of an erroneous result**.

| Use case | Critical fields/assertions | What harm does an error cause? | Example control requirements |
| --- | --- | --- | --- |
| **Delivery** | Address, contact, assignment status | Misdelivery, calling wrong person, order disclosure | Per-order confirmation, versioning, stale-cache prevention |
| **Payment/reconciliation** | Amount, currency, settlement status | Financial loss, ledger errors, disputes | Authoritative transaction source, idempotency, reconciliation |
| **Customer support** | Ticket–customer link, event history | Replying to wrong record, cross-tenant data leak | Object authorization, actor/record binding |
| **Access permissions** | Tenant, role, assignment, account state | Wrongful access grant or wrongful denial | IAM source, check at time of use |
| **Data classification** | Label, category, source content | Under-/over-protection, sharing violations | Review, provenance, effective protection |
| **Retention/deletion** | Retention start date, purpose, legal hold | Premature deletion or over-retention | Policy versioning, exception checks, audit |
| **BI/measurement** | Metric, period, denominator definition | Wrong business decisions | Metric definition, reconciliation, caveats |
| **AI/RAG** | Cited source, answer, inferred label | Hallucination, attributing false facts about individuals | Grounding, authorization, output verification |
| **Contact information** | Channel owner, update timestamp | Sending data to someone else | Risk-based reverification, expiration, and permissions |

### 3.1. Set verifiable accuracy objectives

Instead of "addresses must be 100% accurate", a better requirement is: "The delivery address must be confirmed by the placer or recipient for the **active order**, with confirmation timestamp; when changed before delivery, all consumers must use a valid version; old versions must not be used for contact." This objective specifies the **verification event, scope, state, enforcement point, and how to test it**, rather than making unfounded absolute promises.

### 3.2. Classify data by the risk of inaccuracy

A field without high secrecy can still have **high integrity impact**: payment amount, evaluation result, or "deleted" status are examples. Therefore, consider **confidentiality, integrity, availability, purpose, and consequences for affected individuals**, rather than relying solely on a secrecy label. When data supports significant decisions, even small discrepancies may require strong verification and a mechanism for dispute/correction.

## 4. Sources of inaccuracy across the data lifecycle

Accuracy errors can arise at any point, not only during data entry.

| Origin point | Common error scenario | Prevention/detection measures |
| --- | --- | --- |
| **Direct collection** | User enters typo or copies from another record | Clear subject UX, validation, and confirming required fields |
| **Indirect collection** | Partner sends outdated version or unclear source | Source contract, provenance, freshness, and permission checks |
| **Normalization** | Wrong diacritics, name, unit, or timezone conversion | Canonical representation, locale/timezone tests |
| **Mapping/ETL** | Wrong key join, wrong tenant, swapped columns | Schema contract, referential integrity, row-count reconciliation |
| **Dedup/merge** | Merging two people with the same name into one | Authoritative ID, thresholds, review when ambiguous |
| **Event/message** | Late, duplicate, or out-of-order events | Versioning, idempotency, event time vs. processing time |
| **Cache/search** | Old version still served after update | TTL, invalidation, authorization, and propagation tests |
| **OCR/ASR** | Misread characters, currency units, or person names | Confidence with content verification, human review |
| **AI inference** | Generating facts not in sources, mixing tenants | Grounding, scope checks, structured output verification |
| **Manual operations** | User edits wrong record or exceeds role scope | Role/record checks, approval, change history |
| **Export/partner** | Recipient continues using old file | Version/expiry, correction notice, and sharing limits |
| **Backup/restore** | Restoring old snapshot overwrites corrected value | Reapply corrections, deletion/ACL, reconciliation |
| **Test data** | Fixtures carry real numbers, simulated bugs copied from production | Synthetic data and dedicated test policy |

### 4.1. "Wrong" can lie in the link rather than the value

The name "Nguyen A", number "012...", or address may each be individually valid, yet **linking them to the wrong customer ID** makes the entire record wrong about the subject. This is one reason to check **identity resolution, tenant, foreign keys, joins, and inter-record relationships**, rather than only running validation on individual fields.

## 5. Forming a data accuracy policy from inventory

The first step is cataloging data by **purpose, source, impact level, volatility, and verification method**, rather than checking every field with the same rule.

| Field attribute | Question |
| --- | --- |
| Asset ID, field ID, and data owner | Who decides semantics, purpose, and accuracy rules? |
| Data category and label | Does it contain PII, secrets, special data, or sensitive labels? |
| Business purpose | Which decisions depend on this field? |
| Source of record | Which system is responsible for providing the value used for that purpose? |
| Verification source | What evidence can verify the value without over-collection? |
| Valid time / observed time | For what point in time is the value valid? When was it observed? |
| Freshness requirement | After how long or which event must it be rechecked before use? |
| Correction authority | Who can propose, verify, and approve corrections? |
| Propagation scope | Which APIs, events, caches, indexes, AI, reports, or partners use this copy? |
| Retention and deletion | Under what basis are current copy, history, evidence, and backups retained? |

**Do not create copies of sensitive documents inside the data catalog** just to prove a field was verified. Store **verification method, timestamp, reviewer/processor reference, and minimal outcome** where appropriate; if original evidence is truly needed, it must reside in a store with separate permissions and retention.

## 6. Source of truth, source of record, and verification sources

A system may be called a "source of truth" for one domain yet **not be an authoritative source for every assertion**. CRM may manage customer-declared addresses, the carrier generates delivery statuses, and the payment gateway is the source for transaction reconciliation. What matters is **defining authority by attribute, purpose, point in time, and state**.

### 6.1. Source authority matrix

| Attribute | Illustrative primary managing source | Reference source | Must not do unilaterally |
| --- | --- | --- | --- |
| User display name | Profile service | User-declared | Treat as verified legal name |
| Delivery address of an order | Confirmed order/shipment record | Recipient or partner per workflow | Overwrite with general profile address |
| Shipping status | Authenticated carrier event | Order projection | Trust forged webhooks or stale events |
| Settled amount | Ledger/settlement record | Checked payment gateway | Use an unversioned UI display as evidence |
| Support permissions | IAM + assignment system | Ticket service | Trust roles sent by frontend |
| Document label | Catalog/policy + authoritative decision | Content scanner, data owner | Use client self-declared label to make file public |

### 6.2. Do not turn verification sources into over-collection points

For instance, verifying a phone number can use a mechanism proving **someone currently controls the contact channel** without collecting identity documents if the feature does not require them. However, channel verification **does not prove every other identity claim**. State the assurance level accurately: "confirmed ability to receive a code at time T" differs from "this number belongs to that person permanently."

### 6.3. Select sources using governance criteria

A trustworthy source must have **ownership, update rules, authentication mechanisms, access controls, time semantics, provenance, correction procedures, and conflict handling**. Do not prioritize a source merely because "this table was updated last" or "AI confidence is high."

## 7. Provenance: knowing right from wrong requires knowing where data came from

**Data provenance** records origin and transformation lineage. It aids investigation when current data is suspected wrong, though provenance itself **does not guarantee the value is correct**.

~~~mermaid
flowchart TD
    ENTRY[Declared source or authorized event] --> VALIDATE[Validate schema and context]
    VALIDATE --> VERIFY[Verify by purpose and risk]
    VERIFY --> DECISION{Sufficient basis to use?}
    DECISION -->|No| REVIEW[Pending review / restrict processing]
    DECISION -->|Yes| CANON[(Record with value, valid time, version, provenance)]
    CANON --> API[Authorized API projection]
    CANON --> EVENT[Minimal versioned event]
    CANON --> DERIVED[Index, search, report, AI context]
    API --> MONITOR[Detect drift and disputes]
    EVENT --> MONITOR
    DERIVED --> MONITOR
    MONITOR --> CORRECT[Verify correction or reject request]
    CORRECT --> CANON
    CORRECT --> PROPAGATE[Sync/notify derived copies and recipients]
    PROPAGATE --> EVENT
    PROPAGATE --> DERIVED
~~~

### 7.1. Field-level metadata, not just table-wide

A record may contain a self-declared email, an order-confirmed address, and a reconciled payment status. A customer-level `verified: true` flag **does not indicate which field was verified for which assertion**. Consider **field-level verification state**, or grouping fields by verification method/source, while avoiding excessive metadata that could enable re-identification.

### 7.2. Event time differs from processing time

- **Event/valid time:** when the event occurred or the interval during which the value is considered valid.
- **Observed/received time:** when a service received or observed the data.
- **Recorded/transaction time:** when the system persisted the change.
- **Effective time:** when a decision or policy takes effect.

A carrier might emit a delivery event that occurred at 10:00, yet the broker receives it at 10:15—arriving after a "Cancelled" record written at 10:05. Selecting solely by the latest **received_at** can corrupt the final state. **Domain business rules, versioning/ordering, and conflict resolution** are required, not just timestamp comparison.

## 8. Accurate yet minimal collection

**Privacy by design** requires reducing superfluous data at collection time. Accuracy can also be improved through good UX without adding sensitive fields.

| Form issue | Appropriate improvement |
| --- | --- |
| Address copied from old order without knowing if still valid | Show summary, request confirmation for current order when needed |
| Single "full name" field conflates display name and legal name | Label/describe purpose clearly; collect legal name only when truly needed |
| Free-form date entry causes 01/02 confusion | Clear locale formatting and consistent canonical storage |
| Field marked required even when feature is unused | Require only by functional context |
| User enters third-party info in free-text notes | Guide against entering unrelated sensitive content, limit length |
| Auto-filling exact GPS location when only province is needed | Offer manual input, use only needed precision |
| Unverified contact number | Apply risk-appropriate confirmation and display status clearly |
| OCR from document photo misreads characters | Display extracted values for review, verify critical fields |
| Data pulled from old partner | Display source and timestamp, refresh per policy |

### 8.1. Validation is not verification

**Validation** typically confirms data satisfies format, range, value, and internal rules. **Verification** confirms an assertion against an appropriate source or evidence. A field can PASS validation yet remain **UNVERIFIED**. Good workflows do not collapse both into a single "valid" boolean, as consumers may misinterpret the assurance level.

### 8.2. Detecting inaccurate data is not license for unlimited document collection

When an apparent inconsistency in name or address is detected, the system may need to ask the user or consult relevant business sources. Do not automatically demand identity document photos, GPS coordinates, relatives' phone numbers, and historical data merely to confirm a delivery address. **Verification methods must be proportionate to consequences and necessity**, while protecting supporting evidence.

## 9. Checking accuracy: rules need levels and rationale

A check suite can be divided into:

1. **Syntactic validation:** data type, length, format, Unicode normalization, units.
2. **Semantic validation:** business-plausible values, e.g., non-negative amount where prescribed.
3. **Referential validation:** foreign keys link to the right record/tenant, IDs belong to valid assets.
4. **Cross-source reconciliation:** comparing approved sources with timestamps and discrepancy resolution rules.
5. **Temporal checks:** timestamp, version, expiry, valid_from/valid_to, freshness.
6. **Plausibility/anomaly:** unusual signals requiring review, **without automatically concluding inaccuracy**.
7. **Human attestation/review:** authorized reviewer verifies when automation cannot, using proportionate evidence.
8. **Outcome verification:** checking real-world workflow outcomes, e.g., delivery to the confirmed address.

### 9.1. Do not turn an "anomaly" into fact

A detector finding two people sharing a phone number can raise **POSSIBLE_DUPLICATE**, not automatically merge records. A model predicting an address is wrong can route to **REVIEW_REQUIRED**, not automatically replace the address from another source. Mechanisms for **false positives, false negatives, disputes, and rollback of erroneous edits** are needed.

### 9.2. Define calculation tolerance

For monetary amounts, currency units, exchange rates, rounding, and point in time are part of the accuracy definition. For measurement metrics, define **tolerance or acceptance bounds** per application requirements. Do not apply exact equality comparisons to measurements with natural error; likewise, do not apply arbitrary tolerances to financial amounts requiring exact unit-level accounting rules.

## 10. Traceable data correction workflow

A good correction workflow is not "every user can edit every field." Distinguish **requester, subject, reviewer, correction source, system of record, and downstream consumers**.

~~~mermaid
flowchart TD
    A[Error detected or correction requested] --> B[Authenticate requester, asset, and scope]
    B --> C[Check source, timestamp, and category]
    C --> D{Sufficient evidence and authority?}
    D -->|Not yet| E[Restrict use if needed, request minimal supplement]
    E --> C
    D -->|Not appropriate| F[Decision with reason and review channel]
    D -->|Yes| G[Choose update, append correction, or new version]
    G --> H[Check constraints, correctness, and minimal audit]
    H --> I[Commit via source of record]
    I --> J[Emit versioned and scoped correction event]
    J --> K[API cache search message report AI and recipients]
    K --> L[Reconcile, verify no stale copy used]
    L --> M[Notify outcome per policy, store appropriate evidence]
~~~

### 10.1. Illustrative statuses

| Status | Meaning | What must not be assumed |
| --- | --- | --- |
| **REPORTED** | Someone or a tool reported an error | Inaccuracy is already proven |
| **UNDER_REVIEW** | Checking evidence and authority | All automated decisions may continue unrestricted |
| **DISPUTED** | Contested/no conclusion yet | Deleting a source or asserting one side is right |
| **VERIFIED_CORRECT** | Basis exists that current value fits purpose | Correct forever for all other purposes |
| **CORRECTION_APPROVED** | Correction decided within granted scope | All downstream copies are already updated |
| **PROPAGATING** | Updating downstream | System may serve stale copy within controlled window |
| **COMPLETED_VERIFIED** | Required points have processing evidence | Every externally downloaded copy is revocable |
| **REJECTED_WITH_REASON** | Request lacks basis or authority | Individual loses feedback/appeal rights under applicable rules |

### 10.2. Distinguish correcting current values from rewriting historical facts

If a payment was recorded incorrectly, business rules may require an **adjusting entry** rather than an untraceable edit to historical ledger entries. If a user changes their address for future orders, a new **current value** is needed while retaining a record of the address used at the time of an old delivery where retention basis exists. Do not conflate **preserving valid history** with using old data for current decisions.

### 10.3. Correction audits do not need to store all PII

Retain only **field ID, asset/version, change type, actor/approver ref, verification source, timestamp, reason code, and necessary evidence**. If policy requires retaining old/new values, that data needs separate access controls and retention; do not push raw PII into general logs or support tickets to illustrate discrepancies.

## 11. Accuracy and the right to rectify personal data

In many data protection frameworks, **accuracy and the ability to request rectification** are core concerns. However, the scope of rights, response deadlines, exceptions, verification requirements, and obligations to notify recipients **depend on applicable law and organizational role**. Do not assume every dispute follows the same workflow, nor substitute a UI disclaimer for assessment by authorized functions.

A sound workflow needs:

- **Requester authentication** proportionate to risk without collecting excessive identification.
- **Assertion classification**: factual inaccuracy, wrong context, incomplete information, outdated, or disagreement of opinion.
- **Identifying authoritative sources** and the data needed to evaluate the request.
- **Deciding to rectify/annotate/restrict processing/escalate to review** based on actual conditions.
- **Propagating corrections** to recipients needing adjustment and recording limitations where revocation is impossible.
- **Communicating reasoned status** via a secure channel and handling appeals where appropriate.
- **Ensuring request records and evidence** carry separate labels, permissions, and retention.

### 11.1. Accuracy does not permit replacing one opinion with another unsubstantiated opinion

Data can be an **objective assertion**, a **time-bound observation**, or a **professional assessment/opinion**. A record stating "staff X assessed high risk at time T" can be accurate in the sense that the assessment occurred, yet **not prove the subject actually carries high risk**. When disputed, separate **fact, opinion, confidence, and provenance**, while providing mechanisms to append a statement or revise the assessment via authorized procedures.

### 11.2. Corrections must avoid creating leaky copies

Do not ask users to re-submit **full identity document packets** over a single character typo in an address if lower-data verification exists. Do not send old/new addresses in internal group emails or full correction payloads over broad event topics. Correction itself is a **data processing activity** and must apply minimization, label-based access, and retention.

## 12. After correcting at the source, what happens to copies?

A new accurate value at the source does not automatically make consumers use the right version. **Correction propagation** is part of accuracy governance.

| Target | Post-correction risk | Handling approach |
| --- | --- | --- |
| **API/cache** | Long TTL serves old version after correction | Invalidate by asset/version, read-back verification |
| **Mobile/offline client** | App still stores old address | Versioned sync, conflict notification, protect local copy |
| **Message broker** | Old events retried or replayed after correction | Version/idempotency, consumers apply proper temporal rules |
| **Search/preview/OCR** | Index/snippet shows old content | Reindex/invalidate, preserve ACL and lifecycle |
| **BI/warehouse** | Reports keep computing on wrong data | Recompute when purpose requires, version and note period |
| **AI/RAG** | Chunks, embeddings, prompt caches from old source | Update/delete derivatives, re-verify outputs |
| **Generated exports** | Old files remain shared | Expiry, replacement version, notify appropriate recipients |
| **Partners/SaaS** | External copies not updated | Correction notice/contract, scope and evidence |
| **Logs/audit** | Historical logs contain old state | Do not rewrite audit events against purpose; restrict access, annotate correction |
| **Backups** | Restore loses corrections | Replay correction log and reconcile before reopening system |
| **Test/staging** | Fixtures based on old production copies | Appropriate synthetic/migration, avoid reusing real PII |

### 12.1. Do not emit correction events broader than the source data

A correction event should contain **asset ref, field/category to correct, version, action type, and minimal data appropriate for the recipient**. Consumers that only need to know "refresh" can receive an **invalidation event** instead of new/old values. If an authorized consumer needs the new value, it can call the source API with runtime authorization checks. Broker events may be copied to DLQs, replays, and backups; avoid placing unnecessary sensitive details in payloads.

### 12.2. "Sync complete" must be defined

A distributed system may exhibit **eventual consistency**. Do not promise all copies update instantaneously; define **propagation SLOs, mandatory recipients, pending states, and how to prevent stale copies from serving sensitive tasks**. For high-risk decisions, it may be necessary to read directly from the source or block the decision until the required version threshold is reached.

## 13. Temporal accuracy, versioning, and reconciliation

For fields that change over time, a good dataset should state **when this value was valid**.

### 13.1. Three-version example

| Version | Effective time | Address value | Meaning |
| --- | --- | --- | --- |
| v12 | Before 09:00 | Address A | Initially recorded order address |
| v13 | From 09:00 | Address B | Recipient changed before delivery |
| v14 | From 09:30 | Address B + gate instructions | Added instructions, not a move |

If a v12 event reaches a consumer **after** v14 due to retry, the current address must not be overwritten back to A. Yet when reconciling "which version was sent to the courier at 08:45?", version v12 **still holds historical meaning**. Do not conflate **latest recorded, latest observed, and valid-at-time**.

### 13.2. Application strategies

- **Optimistic concurrency/version check:** prevent stale updates from overwriting newer changes.
- **Idempotency:** processing duplicate events does not create multiple changes.
- **Business ordering:** apply valid domain state ordering, not timestamps alone.
- **Reconciliation job:** compare projections against authoritative sources on an appropriate schedule.
- **Read-your-writes or strong read when needed:** editors see their result; sensitive decisions do not read overly stale copies.
- **Conflict queue:** conflicts exceeding automated rules are routed for review.
- **Compensating event:** record traceable adjustments instead of deleting history when evidence is required.

### 13.3. Do not base AI accuracy on stale event streams without checking

An AI assistant replying "order in transit" from yesterday's cache when the shipment was already cancelled is **temporally inaccurate**. Prompts need sources carrying timestamp, freshness, and version; answers should state **"last updated at..."** where appropriate, and must not fabricate current status when the source is unreachable.

## 14. Metadata YAML for an accuracy record

The template below describes the **delivery address of a shipment**. Table, policy, and ID names are **learning examples**, not real system configurations.

~~~yaml
asset_id: shipment.SHP-204.delivery_contact
asset_version: 14
data_owner: logistics-data-owner
data_steward: shipment-domain-steward
technical_owner: delivery-platform-team
purpose_id: deliver_assigned_shipment
classification:
  label: CONFIDENTIAL
  category_tags:
    - personal_contact
    - delivery_address
  source_label_ref: approved-shipment-data-catalog
fields:
  delivery_address:
    value_ref: encrypted-shipment-contact-record
    validation_status: PASSED
    verification_status: VERIFIED_FOR_CURRENT_SHIPMENT
    verification_method_ref: recipient-confirmation-channel
    verification_event_ref: verify-event-204
    source_system: shipment-service
    valid_from: "2026-11-30T09:00:00Z"
    observed_at: "2026-11-30T09:01:00Z"
    last_verified_at: "2026-11-30T09:02:00Z"
    source_version: 14
    uncertainty_flags: []
  contact_method:
    validation_status: PASSED
    verification_status: CHANNEL_CONTROL_VERIFIED
    last_verified_at: "2026-11-30T08:30:00Z"
    scope: current_shipment_contact_only
quality_policy:
  policy_id: shipment-contact-accuracy-v2
  freshness_rule_ref: approved-delivery-contact-freshness
  update_authorities:
    - authorized-shipment-contact-updater
  correction_workflow_ref: shipment-contact-correction-v2
  conflict_resolution: REVIEW_REQUIRED
access:
  tenant_scope: assigned_delivery_tenant
  record_scope: active_assigned_shipment_only
  allowed_purposes:
    - deliver_assigned_shipment
downstream:
  - authorized-delivery-api
  - shipment-status-cache
  - approved-carrier-notification
  - delivery-support-view
retention_rule_ref: approved-shipment-retention
deletion_workflow_ref: shipment-data-deletion
evidence_refs:
  - confirmation-status-record
  - version-propagation-check
review_triggers:
  - new_address_submitted
  - conflicting_carrier_update
  - delivery_assignment_changed
  - incorrect-recipient-report
  - restoration_from_backup
~~~

**Explanation:** `value_ref` points to the actual authorized data store; the governance record does not store raw addresses or contact numbers. `CHANNEL_CONTROL_VERIFIED` does not prove legal identity, and `VERIFIED_FOR_CURRENT_SHIPMENT` does not prove the address is right for all future orders. `source_version`, `valid_from`, and `verification_method_ref` let consumers understand the **scope of the assertion**. Names prefixed with `approved-` are **hypothetical references** and do not themselves prove real approval.

## 15. Pseudocode: version checking and safe correction

Python-like pseudocode illustrating **correction authorization, version checking, provenance recording, and minimal propagation**. It does not replace concrete identity verification, data protection, or transaction controls in production.

~~~python
def request_address_correction(
    actor, shipment_ref, proposed_address, expected_version, services
):
    identity = services.identity.require_authenticated(actor)
    policy = services.policy.active_for("delivery_address_correction")
    if policy is None or not policy.processing_conditions_valid:
        return {"status": "REVIEW_REQUIRED", "reason": "policy_not_ready"}

    asset = services.catalog.resolve_shipment(shipment_ref)
    if asset is None or not services.authz.can_propose_correction(
        identity, asset, purpose=policy.purpose_id
    ):
        raise PermissionError("Correction not authorized")

    if not services.validation.address_format_valid(proposed_address):
        return {"status": "INVALID_INPUT"}

    # Valid format does not prove the address is actually accurate.
    evidence = services.verification.verify_for_current_shipment(
        identity, asset, proposed_address,
        method=policy.approved_verification_method,
    )
    if not evidence.sufficient:
        return {
            "status": "UNDER_REVIEW",
            "reason": "verification_not_sufficient",
        }

    with services.store.transaction():
        current = services.store.get_for_update(asset.id)
        if current.version != expected_version:
            return {"status": "CONFLICT", "current_version": current.version}

        new_version = current.version + 1
        services.store.update_address(
            asset_id=asset.id,
            new_value=proposed_address,
            new_version=new_version,
            verification_ref=evidence.safe_reference,
            valid_from=services.clock.now(),
        )
        # Outbox event does not place raw address on broad topic.
        services.outbox.add({
            "event_type": "ShipmentContactCorrected",
            "asset_ref": asset.safe_reference,
            "source_version": new_version,
            "changed_fields": ["delivery_address"],
            "action": "INVALIDATE_OR_REFRESH",
            "policy_ref": policy.id,
        })

    services.audit.metadata_only(
        action="address_correction_committed",
        asset_ref=asset.safe_reference,
        actor_ref=identity.safe_reference,
        source_version=new_version,
    )
    return {"status": "PROPAGATING", "source_version": new_version}


def apply_correction_event(event, consumer, services):
    if not services.messaging.authenticated_producer(event):
        return "DENY_SOURCE"
    if not services.policy.consumer_allowed(consumer, event):
        return "DENY_SCOPE"
    if services.version.current_for(event["asset_ref"]) > event["source_version"]:
        return "STALE_EVENT_IGNORED"

    services.cache.invalidate(event["asset_ref"])
    return services.refresh_authorized_projection(
        consumer, event["asset_ref"], event["source_version"]
    )
~~~

### 15.1. What the pseudocode does not guarantee

- Does not fully cover **atomicity between database and outbox**, retries, idempotency, permission changes mid-correction, deadlocks, or failed job handling.
- Does not prove `verify_for_current_shipment` provides sufficient reliability for all addresses; verification methods need risk-based review.
- Versioning rules must handle **equal versions, out-of-order, backdated corrections, snapshot/replay, and deletion state**.
- Consumers must verify **tenant, record, purpose, and category** from trusted sources; never trust client-supplied `policy_ref`.
- Once data has left the system via downloads or recipients, invalidation cannot recall all copies; separate workflows and obligations are required.

**Specifically:** do not put old/new addresses into multi-subscriber broker events merely to aid debugging. Consumers needing the new value can call an authorized source endpoint; for consumers only needing a refresh, the event need not contain raw PII.

## 16. Accuracy in classification labels and access restrictions

A misassigned data label impacts both security and business availability:

| Classification accuracy error | Consequence | Mitigation |
| --- | --- | --- |
| File contains secrets but labeled INTERNAL | Shared/logged too broadly | Stricter interim effective protection, review, incident response if needed |
| Published document still tagged RESTRICTED | Blocks legitimate access | Dedicated release approval, relabel with evidence |
| Source label lost during copy/ETL | Consumer applies lower default | Lineage and label propagation, boundary checks |
| Detector false positive | Review backlog and users finding workarounds | Confidence, risk-based human review, feedback |
| Detector false negative | Sensitive assets could be released | Sample audits, negative tests, interim label when unclear |
| AI infers "approved" from text | Authority bypass | Signed/authorized approval registry, never trust model output |

**Label accuracy does not equal accuracy of all data inside.** For example, a document can have the right CONFIDENTIAL label while the invoice amount inside is wrong. Distinguish two types of review: **protection-level classification** and **business-fact verification**.

### 16.1. Restricted permissions do not void "data correction"

A user may **request correction** of their personal data without having direct write access to business stores. Design an authentication and review workflow rather than opening broad update permissions. Conversely, a RESTRICTED label does not automatically justify rejecting all well-founded requests; handle them according to applicable authority and obligations.

## 17. Accuracy of unstructured data and OCR

PDFs, images, emails, contracts, audio recordings, and chats contain **facts, opinions, embedded data, and textual variants**; they are hard to evaluate with a single "is_accurate" field.

### 17.1. Separate original, extraction, and interpretation

| Layer | Example | Accuracy to verify |
| --- | --- | --- |
| **Original** | Invoice photo or call audio | Source, timestamp, integrity—is it the right file? |
| **Extraction** | OCR reads monetary amount | Do characters/digits/units match the file and page? |
| **Normalization** | Converting "1.250.000 đ" to number | Separators, currency, decimal/locale |
| **Interpretation** | "Customer paid in full" | Grounded in transactions, or model inference? |
| **Decision** | Mark order as paid | Based on business source and policy, not OCR alone |
| **Derived summary** | Ticket summary | Did it omit or invent facts? |

### 17.2. Confidence is not calibrated probability of correctness

An OCR model returning `confidence=0.97` **does not automatically mean 97% of values are accurate**. Confidence must be evaluated on representative data and error modes. For monetary amounts, identities, or critical data, consider **cross-checking against transaction sources, schema constraints, and human review**. When evidence is lacking, returning **UNKNOWN/NEEDS_REVIEW** is better than guessing fixes.

### 17.3. Store originals only when truly needed as proof

Retaining original files for reconciliation may be necessary in a valid workflow, but do not keep every document photo forever by default. If only OCR results are needed, consider deleting raw files on an appropriate schedule; if evidential copies are required, enforce **separate purpose, labels, permissions, retention, and deletion workflows**. Never put raw files or transcripts into logs or staging for ad-hoc QA.

## 18. Accuracy of AI/RAG, embeddings, and inferred data

AI raises three distinct questions: **(1) are inputs accurate and authorized? (2) are outputs grounded in sources? (3) are outputs used with proper authority and consequence?**

| Issue | How it can go wrong | Control |
| --- | --- | --- |
| Stale RAG retrieval | Old chunks in index after source correction | Invalidation, versioning, freshness, ACL |
| Cross-tenant RAG | Retrieving similar but unauthorized documents | Authorization before chunks reach model |
| Hallucination | Model fabricates facts absent from sources | Output schemas, citations, and source record checks |
| Incorrect entity linking | Mixing two customers with the same name | Authoritative record IDs, object-level authz |
| Biased or inaccurate inference | Assigning personal attributes without sufficient basis | Evals, human review, dispute and correction paths |
| Tool overreach | Tool returns full profile when only status is needed | Purpose-scoped tool DTOs, field/record scope |
| Outdated training data | Model learned from old or corrected data | Dataset provenance, versioning, review/retrain as needed |
| Stale derived summary | Old summary still used after ticket edit | Version dependency, invalidation or regeneration |
| Model output quoted as fact | Users treat AI answers as verified evidence | Distinguish generated claims from verified sources |

### 18.1. Source references matter more than confident phrasing

When AI says "customer received the package", verify **which event confirms it**, for which order, at what time, and whether the actor is authorized to view it. If sources conflict, the response should indicate **unverified status** or escalate to review when appropriate, rather than fabricating certainty.

### 18.2. Review derived copies after correcting source data

An edited ticket may have generated **embeddings, chunks, summaries, training/evaluation samples, cached responses, and feedback**. Not every case requires rebuilding a model; however, you must know **which copies still hold false claims and which purposes consume those claims**. Do not claim "the AI forgot" just because text was deleted from one page. With fine-tuning, effects in model weights behave differently from source records; assess technical realities and practical obligations.

### 18.3. Avoid over-collection to "fix hallucinations"

Expanding a prompt from one ticket to all customer data is not a default solution. The proper approach is **supplying the right verified sources and missing context**, checking tool results and outputs. Measure answer accuracy alongside **sensitive fields sent** and access permissions, rather than merely increasing top-k or prompt size.

## 19. How is accuracy measured?

An accuracy metric must define the **denominator**, **ground-truth criteria**, **sampling method**, and **unverifiable cases**. Counting only records that were easy to review can produce overly optimistic results.

### 19.1. Illustrative metrics

| Metric | Suggested measurement | Caveats |
| --- | --- | --- |
| **Verified accuracy rate** | Verified accurate values / sampled checked values | Sample bias, verification method, and scope |
| **Disputed-record rate** | Disputed records / records in domain per period | Few complaints does not mean all data is accurate |
| **Correction rate** | Substantiated corrected records / records in scope | High rate may reflect better UX or detection |
| **Time-to-correct** | Valid request receipt to decision/correction | Separate high-risk fields from complex verifications |
| **Propagation latency** | Source commit to consumer adopting new version | One slow consumer can cause data exposure |
| **Stale-read rate** | Uses of out-of-policy stale version / reads requiring freshness | Must define "stale" per purpose |
| **Reconciliation mismatch** | Records differing from valid reference / total reconciled | Timing differences are not always errors |
| **False merge rate** | Erroneously merged entities / verified merges | Measure impact on affected individuals too |
| **False correction rate** | Erroneous edits rolled back / approved corrections | Do not raise barriers so high that valid edits stall |
| **Unverified-critical-field rate** | Critical fields lacking sufficient verification / fields needing checks | Do not assume all fields need strong verification |
| **AI factuality on allowed set** | AI claims matching authorized sources / checked claims | Distinct from syntactic schema validity |
| **Data minimization adherence** | Fields with necessity / fields actually collected, used, transmitted | Do not expand collection to measure accuracy |

### 19.2. Rate calculation example without denominator confusion

Suppose **200** delivery addresses are checked via an approved method: **176** are accurate, **14** are inaccurate, and **10** lack sufficient info to verify. Computed over **conclusive cases**, observed accuracy is **176 / 190 ≈ 92.6%**; reported over the **full sample**, the result is **176 / 200 = 88%**. Disclose the **10 unverifiable cases** explicitly rather than silently dropping them and claiming the system is "92.6% accurate" overall.

These numbers are **examples**, not standard KPIs or quality targets for every organization. For high-impact decisions, examine **error types, severity, sample bias, and remediability**, not just a single aggregate percentage.

### 19.3. Set alert thresholds with rationale

Thresholds for freshness, tolerance, mismatch, or SLA should reflect **business needs, risk, system load, obligations, and evidence**. Delivery status during an active trip may need more frequent updates than a contact address used for periodic notices. Do not copy an arbitrary "5 minutes" across all systems without evaluating its meaning.

## 20. End-to-end testing of accuracy and data minimization

| Test scenario | Expected outcome |
| --- | --- |
| Enter valid-format phone number not belonging to current recipient | Do not set identity-verified state from regex alone |
| User changes address for an active order | Authorization, valid time, version, and propagation |
| Client spoofs `verification_status=VERIFIED` | Backend uses verification state from trusted source |
| Tenant A user edits Tenant B record | DENY without leaking sensitive metadata |
| Two customers with identical names | Dedup does not auto-merge without basis |
| Stale address event arrives after newer event | Consumer does not overwrite current version improperly |
| Correction event delivered twice | Idempotent, no duplicate actions or wrong notifications |
| Monetary amount converted across units/locales | No decimal, currency, or timezone errors |
| Carrier reports conflicting statuses | Deterministic handling or REVIEW_REQUIRED, no arbitrary choice |
| Cache not invalidated after correction | Critical read paths do not serve out-of-policy stale copies |
| Search still returns old snippet with PII | Reindex/ACL and correction propagation checks |
| RAG uses chunk from edited document | Context excludes stale claims and enforces permissions |
| AI outputs event absent from sources | Output is not promoted to verified record |
| OCR misreads amount with high confidence | Cross-check/human review when policy requires |
| Support staff demands unnecessary documents to fix address | Workflow prefers lower-data verification methods |
| Misclassification fix lowers or restricts document permissions | Block unapproved sharing paths, scoped audit |
| DLQ holds old/new PII in correction event | Contract violation caught, no gratuitous raw storage |
| CSV export after user edits data | New export uses valid version and proper field scope |
| Partner still uses old phone number | Correction notice or block/refetch per contract |
| Backup restored from before correction | Reapply corrections, ACLs, labels, and deletions before opening access |
| Test data uses production snapshot | Prevent or enforce valid exception; synthetic by default |
| Correction request logs contain raw values | Negative test fails, fix logging |
| Correction request rejected | Reason provided plus review channel per applicable obligations |
| Extending accuracy checks with new AI provider | Review purpose, data exposure, and recipient before enabling |

### 20.1. Operational testing

Beyond correctness, measure **latency, event backlog, retries, conflict rate, verification-source load, recovery time, overdue review tickets, and business completion rate**. Overly complex verification can drive users to abandon flows or use uncontrolled channels; balance risk against legitimate needs without sacrificing accuracy.

## 21. Governance: who is accountable when data is wrong?

| Role | Responsibility |
| --- | --- |
| **Business/Product owner** | Define fit-for-purpose accuracy and impact of errors |
| **Data owner** | Approve accuracy rules, sources, and correction authority in scope |
| **Data steward** | Field definitions, inventory, provenance, DQ rules, reconciliation |
| **Data producer** | Emit accurate values per contract and authenticate sources |
| **Data consumer** | Check version, purpose, scope; avoid unauthorized stale copies |
| **Security** | Prevent unauthorized edits, protect integrity and prevent leaks during corrections |
| **Privacy/Legal/Compliance** | Accuracy obligations, rectification rights, and recipient notifications where applicable |
| **Engineering/Data platform** | Schemas, validation, concurrency, correction events, lineage |
| **AI/ML team** | Evals, grounding citations, inference controls, index/dataset versioning |
| **SRE/Operations** | Metrics, DLQs, caches, backup restores, incidents, propagation SLOs |
| **Authorized reviewer** | Adjudicate ambiguous cases with rationale and proportionate evidence |
| **Partner/recipient** | Use right version/attributes and act on corrections per agreement |

### 21.1. Reassessment triggers

- Changes to data sources, input forms, field definitions, locales, or units.
- Adding new partners/providers, consumers, SDKs, APIs, CDC streams, or topics.
- Adding AI inference, RAG, OCR, training, or derived scores.
- Changing purpose, labels/categories, verification rules, retention periods, or permission scopes.
- Spikes in same-type correction requests, false merges, mismatches, complaints, or incidents.
- Schema updates, version/ordering rule changes, caching changes, or restores.
- Changes in applicable obligations, individual support channels, or dispute procedures.

### 21.2. How should insufficiently trusted data be handled?

Not all unverified data must be deleted or banned outright. You can record **status, source, and usage limits**: use as UX hints while **insufficient for high-risk decisions**, or require confirmation before sending to partners. Document policies per purpose; never default to "UNVERIFIED = PUBLIC" or "UNVERIFIED = FALSE."

## 22. Case study: contact inaccuracy in a delivery workflow

**Context:** a platform has CustomerProfile, OrderService, ShipmentService, Broker, carrier API, and Support AI. The recipient updates their phone number on **order SHP-204** at 09:00. The UI saves the new number in CustomerProfile, but **ShipmentService keeps the old number** because the system only updated the general profile. The `ShipmentAssigned` event carries the entire customer object to the carrier, DLQ, and BI. Support's cache retains entries for 24 hours. An AI agent queries a RAG index of old tickets to answer. The old number now belongs to someone else; the carrier sent an SMS disclosing order details. The partner lacks a correction mechanism; staging replays production events.

### 22.1. Identifying errors at each layer

| Layer | Error | Required change |
| --- | --- | --- |
| **Data concepts** | Conflating profile contact with order contact | Field definitions and source of record by use case |
| **Collection** | UI allows editing without clarifying which order applies | UI shows scope, confirms target order |
| **Write update** | Only updates CustomerProfile, not Shipment | Domain-scoped correction transaction/workflow |
| **Event** | Emits full object instead of minimal DTO | Send invalidation/version and fields per authorized recipient |
| **Consumer/Carrier** | Does not check version or assignment authorization | Revalidate at contact time, handle corrections and revocations |
| **Cache/Search** | Old data not invalidated | Version-aware TTL/reindex |
| **Support AI** | Uses old tickets as current truth | Ground in authorized current shipment status/contact |
| **BI** | Receives phone numbers unneeded for reporting | Strip PII from events and warehouse |
| **DLQ/backup** | Keeps old payloads indefinitely | Retention, ACL, replay/restore controls |
| **Staging** | Uses production PII | Synthetic test data and remove default copy paths |

### 22.2. Proposed design

1. Separate **profile contact** from **shipment-specific contact**, defining edit authority and effective time.
2. When the recipient submits a correction, verify shipment authority and appropriate evidence; do not demand identity docs when channel confirmation suffices.
3. Commit changes at the authoritative business source with **incremented version**; record verification method and time without logging raw numbers.
4. Emit `ShipmentContactCorrected` **without the full profile** to consumers needing invalidation; carriers query valid contacts per permissions or receive minimal DTOs via an authorized channel.
5. Prevent consumers from applying v12 events when the source is at v14; ensure idempotency and reconciliation.
6. Reduce cache TTL, invalidate search/indexes, and check whether old AI summaries must be regenerated or marked invalid.
7. Coordinate remediation with recipients, assess the data leak incident, and evaluate notification obligations where applicable.
8. Audit retention/deletion across DLQs, BI, exports, logs, test environments, and backups; do not assume source deletion clears all copies.
9. Run negative tests for wrong tenant, client-spoofed verified status, late events, full profiles in logs, stale replays, and backup restores.
10. Track **time-to-correct, propagation lag, stale-use, leakage incidents, and delivery success rate** so security controls do not break legitimate operations.

### 22.3. Takeaways from the scenario

Contact inaccuracy is not an isolated form-field bug. It can cascade into **recipient misidentification, sharing policy breaches, out-of-purpose use, and hard-to-recall copies**. Data accuracy must be tied to **authoritative sources, versioning, identity/tenant checks, correction workflows, and data minimization** across the entire pipeline.

## 23. Practice exercise

**Prompt.** An HR management platform uses personal emails and addresses to send notifications. Data is user-entered, edited by HR via CSV imports, sent in weekly exports to a payroll SaaS, indexed for search every 24 hours, and summarized by an AI dashboard. Two employees share the same name; a CSV import mismatched IDs and linked the two records. The system has a record-level `verified=true` flag even though the current email has not been verified, and lacks `valid_at`, provenance, correction history, or recipient handling. One person requests an address correction and an explanation for why the two records were merged.

### 23.1. Questions

1. Distinguish **accuracy, validity, uniqueness, timeliness, and integrity** errors in this context.
2. Identify appropriate sources for **current contact email, historical payroll data, and account status**.
3. Why can this not be fixed by setting a single `verified=true` across the entire record?
4. Design a correction workflow for the erroneously merged records, including authorization and minimal evidence.
5. List copies/consumers that must be updated or reviewed.
6. Design a minimal DTO/export for the payroll SaaS aligned with actual purpose.
7. Propose versioning rules and handling for malformed CSV imports or late-arriving old events.
8. List at least eight negative tests and a metric suite covering both accuracy and privacy.
9. Identify cases requiring authorized humans or privacy/legal review rather than AI auto-merging/editing.

### 23.2. Guided answers

**Quality dimensions:** valid email format does not guarantee the right person (validity ≠ accuracy); two employees sharing a name are not duplicates (uniqueness); 24-hour search indexing can go stale (timeliness); a CSV joining the wrong ID corrupts relationships (integrity and accuracy). A `verified=true` flag does not show which field, source, or timestamp was verified.

**Sources and time:** current contact email needs purpose-aligned update/confirmation; payroll data may require approved historical snapshots; account status lives in authoritative IAM/HR sources. Do not treat the latest CSV file as truth for all fields.

**Correction:** identify the two distinct assets and impact scope, protect the requester's rights, verify against appropriate sources, restore broken links with versioning/provenance, and avoid unreviewed bulk edits. Store only necessary evidence and provide a review channel.

**Downstream:** payroll SaaS, HR API, notification service, search index, caches, AI reports, event queues/DLQs, exports, logs, staging, and backups. Not every target needs raw new values; some only need invalidation or authorized refetching.

**Minimization:** the payroll SaaS receives only fields required by contract and approved obligations, scoped to eligible employees and periods; do not include health records, support content, or personal addresses if irrelevant. Apply separate versioning and retention to export files.

**Tests:** identical names do not auto-merge; wrong tenant/ID CSV blocked; client-set verified ignored; editing stale version triggers conflict; stale events do not overwrite; AI summary does not assert erroneous profile facts; stale cache blocked for sensitive tasks; exports outside field allowlist blocked; logs contain no full PII; restores do not resurrect bad links. Metrics include mismatch, time-to-correct, propagation latency, false merges, stale-use, sample accuracy, and sensitive copy counts.

**Review:** HR/data owners hold business semantics responsibility; stewards manage schemas and sources; Security reviews permissions/integrity; Privacy/Legal checks obligations and individual rights; authorized reviewers verify ambiguous cases rather than letting models auto-edit critical records.

## 24. Common misconceptions

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| "Passes regex means accurate data" | Syntax does not prove right person or fact | Separate validation from verification |
| "Digital signature means every value is true" | Signatures authenticate source/integrity under their mechanism; the source may enter errors | Provenance + business verification |
| "Latest by received_at is accurate" | Events can arrive late or be backdated | Valid time, versioning, and domain ordering |
| "Collecting more documents increases accuracy" | Increases sensitive data without guaranteed need | Minimal verification proportionate to consequences |
| "High AI confidence needs no review" | Confidence is not automatically calibrated across cases | Evals, justified thresholds, human review |
| "One verified flag covers all fields" | Fields differ in source, time, and assurance | Verification scope and provenance |
| "Deleting old wrong records is always right" | Valid historical records may need retention for purpose/obligations | Versioning/correction records and retention |
| "Updating the database means everyone uses the new version" | Caches, events, exports, partners, AI/BI stay stale | Propagation/reconciliation and evidence |
| "Someone allowed to edit their profile can edit any record" | Authority is scoped by subject/tenant/field/action | Authenticated and reviewed workflow |
| "Compressed/encrypted data is safe to send in corrections" | Consumers may still receive raw PII and extra copies | Minimal event DTOs, authorized recipients |
| "Good accuracy means always collecting maximum precision" | Excess precision increases risk | Fit-for-purpose precision |
| "No complaints means 100% accuracy" | Users may be unaware of errors or unable to report | Sampling, reconciliation, clear correction channels |
| "Deleting chatbot history means the model forgot" | Embeddings, caches, train/eval sets, providers, and backups may remain | Data maps, deletion workflows, verification |
| "Auto-fix every detected anomaly" | False positives can cause severe harm | Review, rollback, and audit as needed |

## 25. Data accuracy implementation checklist

- [ ] Defined **accuracy by use case and impact**; no single generic score across all fields.
- [ ] Distinguished accuracy, validity, completeness, consistency, timeliness, uniqueness, and integrity.
- [ ] Maintained a **field-purpose matrix** specifying values and granularity actually needed.
- [ ] Each critical field has an owner, definition, source of record, and appropriate verification source.
- [ ] Source versions, valid/event times, and observed/recorded times tracked where business requires.
- [ ] Do not treat a single generic verified flag as sufficient across all fields or purposes.
- [ ] Validation, verification, dispute, and correction have distinct states.
- [ ] Do not treat detector/AI confidence as truth without calibration and verification.
- [ ] Identity resolution, joins, and dedup tested on identical names, cross-tenant data, and ambiguous records.
- [ ] Correction workflow enforces authority, purpose, minimal evidence, rationale, and review mechanisms.
- [ ] Significant edits are versioned/transactional/append-corrected consistently with retention obligations.
- [ ] Correction events **do not broadcast raw PII beyond what recipients need**.
- [ ] Consumers handle idempotency, late events, races, and stale versions per domain rules.
- [ ] APIs, caches, search, indexes, messages, BI, AI/RAG, partners, and exports handle corrections.
- [ ] Propagation SLOs/checks exist; stale data is not used for high-risk tasks against policy.
- [ ] Classification label accuracy reviewed separately from business content accuracy.
- [ ] OCR/ASR/AI pipelines distinguish original source, extraction, inference, and verified fact.
- [ ] Privacy notices, processing conditions, rectification rights, sharing, and retention reviewed where applicable.
- [ ] Do not collect extra document photos/biometrics/GPS just to fix form errors when lower-data options exist.
- [ ] Logs, traces, DLQs, and review tickets do not store superfluous old/new PII.
- [ ] Retention/deletion applied to current data, history, evidence, derived copies, and recipients per policy.
- [ ] Backup/restore includes steps to reapply corrections, permissions, labels, and deletions before opening access.
- [ ] Staging/test uses synthetic data; tested for input errors, races, late events, wrong tenants, and disputes.
- [ ] Metrics specify denominators, verification sources, unverifiable cases, and limitations.
- [ ] Clear owners, review triggers, and incident handling when inaccuracy causes harm or data leaks.

**Takeaway:** Data accuracy is not merely **a validly formatted column or a verified flag**. It is the ability to demonstrate that a value, relationship, or assertion is **right for the subject, right for the purpose, and right for the point in time**, backed by appropriate provenance, verification level, and discrepancy handling. In systems designed around classification and minimization, maintaining accurate data must go hand in hand with **not collecting unneeded info, not editing beyond authority, not propagating bad copies, not retaining old copies indefinitely, and not treating unverified AI outputs as fact**. Success is measured by business correctness, remediability, exposure footprint, and lifecycle enforcement evidence.
