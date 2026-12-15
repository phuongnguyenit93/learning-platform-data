# Message-level labeling

## 1. Why is message-level labeling needed?

An organization may classify its customer database as **Confidential**, yet when a record turns into a message sent across an API, queue, event system, or chat tool, the database label **does not automatically travel along**. Consumers might log the payload, copy it to an analytics warehouse, forward it to a partner, or retain failed messages in a dead-letter queue (DLQ). Without knowing what kind of data a message holds and which purpose it is allowed to serve, receivers easily over-process it.

**Message-level labeling** is classification metadata attached to a transmitted/exchanged unit of data, enabling systems and humans to **recognize protection levels and apply appropriate policies throughout the message's journey**. A message can be a support chat message, email, webhook, business event, asynchronous command, stream record, or inter-microservice exchange packet.

This lesson belongs to the **Label** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is designing data classification and minimization policies from inventory and sensitivity labeling to defining purposes and sharing scopes; applying masking, collection limitation, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle. Message labeling is the link connecting **labels on data assets** with **processing permissions at every transmission, storage, and consumption step**.

After this lesson, learners can:

1. Distinguish message labels, field labels, category tags, transport metadata, and access policies.
2. Design message envelopes carrying sufficient classification metadata without **exposing additional sensitive data via headers**.
3. Define how labels are attached at producers, verified at consumers, and inherited/adjusted across transformations, splits, or aggregations.
4. Minimize data across chats, API/event payloads, logs, queues, DLQs, analytics copies, and test data.
5. Link labels with purpose, owner, recipients, retention, deletion, and access control, while avoiding treating labels as "processing licenses."
6. Test scenarios involving missing labels, spoofed labels, new schemas, retries, replays, partner transfers, and incident handling.

## 2. Distinguishing labels from other message attributes

A message typically has a **payload**, **technical metadata**, and **governance metadata**. A label is a form of governance metadata, yet not all metadata is a label.

| Component | Question answered | Example |
| --- | --- | --- |
| **Payload** | What information or event does the message carry? | Delivery order status, support content, recipient address |
| **Envelope/header** | Who sent it, event type, schema version, timestamp, correlation ID? | `event_type`, `schema_version`, `request_ref` |
| **Classification label** | If leaked/altered/lost or misused, what protection is needed? | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED |
| **Category tag** | Which notable data categories are inside? | `personal_contact`, `payment_reference`, `health_context` |
| **Purpose tag** | For which purpose is the message processed? | `fulfill_delivery`, `resolve_support_ticket` |
| **Data/recipient scope** | Which records, roles, and systems may receive it? | `assigned_shipments_only`, `delivery-service` |
| **Retention profile** | Under what conditions are messages and copies retained? | `delivery-event-retention-v1` |
| **Policy decision** | Is specific access allowed after evaluating all conditions? | allow/deny/quarantine decided by control systems |

Labels are **not** authentication tokens, do not verify trusted senders, and **do not replace** permission checks. An unauthorized user cannot read data merely because a message carries INTERNAL. Conversely, a CONFIDENTIAL message can be validly processed when the recipient is authenticated, has a valid purpose, and holds appropriate access scope.

### 2.1. Label by actual information, not channel name

A topic named `public-events` can still contain phone numbers if a producer accidentally includes the wrong field in the payload. Conversely, an internal topic does not always carry confidential data. **Queue, broker, endpoint, or folder names are only environment signals**, not proof of message content.

A message may carry multiple data assets. For example, a delivery command has **order ID, address, phone number, and delivery instructions**; an operational notice may hold only a reference ID and status. Evaluate based on **the fields actually inside the message** and linkability with other sources.

### 2.2. Internal labels differ from legal data categories

CONFIDENTIAL or RESTRICTED are organization-defined labels. Tags like `personal_data`, `sensitive_personal_data`, or `health_context` describe data categories/signals needing review under applicable policies and regulations. Never use internal labels to infer automatically that legal processing conditions are met. Likewise, never assume a message outside special legal categories may be made public.

## 3. Types of messages to consider

| Message type | Example | Easily missed risk |
| --- | --- | --- |
| **Support chat/message** | Bug descriptions, screenshots, conversation text | Customers paste secrets, ID numbers, or third-party info |
| **Email/notification** | Subject, body, sender, recipient list, attachments | Headers and subjects can also leak sensitive content |
| **API request/response** | Order creation, profile retrieval, webhook | Returning full entities instead of fields consumers need |
| **Business event** | OrderCreated, ShipmentAssigned, PaymentSettled | Personal data copies spreading across many subscribers |
| **Asynchronous command** | ProcessRefund, SendDeliveryNotification | Task data lingering long inside queues/DLQs |
| **Stream/change event** | Database CDC, continuous update streams | Source labels lost when converting fields into payloads |
| **Internal tool notice** | Alerts, tickets, audit events | Sensitive data injected into error descriptions or tracing |
| **AI system input/output** | Prompts, extracted results, summaries | Models/chains producing new sensitive derived data |

Not every message must carry full policy metadata inside its payload. **Policy references in a registry** can be used and enforced at gateways/consumers, provided links are reliable, versioned, and verifiable. Granularity must fit risk levels and infrastructure traits.

## 4. Reference label model

A sample policy might use:

| Label | Interpretation | Typical handling direction |
| --- | --- | --- |
| **PUBLIC** | Content approved for release, low disclosure impact | Still verify integrity and publishing permissions |
| **INTERNAL** | Internal operations only, not public | Authenticate recipients, restrict sharing channels |
| **CONFIDENTIAL** | Contains sensitive personal, commercial, or business info | Task-based access, export limits, protect at rest/in transit |
| **RESTRICTED** | Disclosure or tampering could cause very severe consequences | Tightly restrict recipients, special controls and review |
| **REVIEW_REQUIRED** | Insufficient evidence to decide label or conflict exists | Block forwarding outside safe scope, require review |

This is an **illustrative organizational scale**, not tiers mandated by any regulation. Some systems separate security labels, personal data labels, and processing-zone labels. Clearly define comparison scales so services handle them consistently.

### 4.1. Whole-message labels vs. per-field labels

| Option | Advantages | Limitations |
| --- | --- | --- |
| **Whole-message label** | Easy to enforce at brokers/gateways, easy to monitor | May over-protect or lack field-reduction capability |
| **Per-field label** | Supports tailored consumer versions and precise masking | Requires schemas, lineage, and strict testing; hard for free text |
| **Hybrid of both** | Envelope holds overarching label, schema holds field tags | Must align inheritance rules and updates on schema changes |

For a message containing multiple data types, the whole-message label **must not be weaker than the protection required for the most sensitive portion** unless the payload is separated by trusted permissions. Consumers must not auto-downgrade simply because they ignore a few fields; **create a derived message with fields stripped**, verify remaining content, and approve that version's label when needed.

### 4.2. Labels must not leak secrets through headers

An envelope may be written into tracing, broker logs, or operational tools. Therefore:

- Never put **phone numbers, emails, diagnoses, tokens, or addresses** in topic names, routing keys, tags, or correlation IDs.
- Category tags can be sensitive in context: a `health_context` label tied to a personal ID can reveal information.
- Use asset codes, policy codes, and random/content-free IDs where appropriate; protect metadata read access.
- Check whether brokers and observability layers encrypt/protect **headers** and copies like payloads; never assume so merely because the body is encrypted.

## 5. Illustrative message envelope structure

Example delivery event. The schema below is **lesson-defined**, not a mandatory Kafka, AMQP, or CloudEvents standard:

~~~json
{
  "message_id": "evt-8e4d",
  "event_type": "DeliveryContactRequested",
  "schema_version": "2",
  "producer": "order-service",
  "occurred_at": "2026-11-30T08:00:00Z",
  "classification": {
    "label": "CONFIDENTIAL",
    "policy_id": "message-data-policy-v3",
    "decision_source": "trusted-order-policy",
    "asset_ids": ["order.delivery_contact"],
    "category_tags": ["personal_contact"],
    "purpose_id": "fulfill_delivery",
    "retention_profile_ref": "delivery-message-retention"
  },
  "routing": {
    "consumer_scope": ["approved-delivery-service"],
    "record_scope": "assigned_active_shipments_only"
  },
  "payload": {
    "order_ref": "ORD-204",
    "delivery_contact_ref": "CONTACT-opaque-ref",
    "requested_action": "contact_recipient"
  }
}
~~~

In this example, the producer transmits a **contact reference** instead of a real phone number or address. Authorized consumers look up the original data in a service checking permissions and purpose. This design can reduce broker copies, yet requires assessing **availability, latency, reference TTL, and lookup service permissions**. When business needs require a snapshot for asynchronous handling, a minimal field set may need to be transferred instead of a reference; explain why.

Some classification info may be stored separately as **broker headers**, or only as an ID pointing to internal policy. If using headers, verify trusted producers and handle cases where headers are stripped, altered, or unforwarded by intermediaries.

### 5.1. Policy registry record

Information inside a message should stay compact, while the registry can hold:

~~~yaml
policy_id: message-data-policy-v3
owner: order-data-owner
classification_taxonomy_version: 3
purpose_id: fulfill_delivery
asset_id: order.delivery_contact
default_label: CONFIDENTIAL
allowed_producers:
  - order-service
allowed_consumers:
  - approved-delivery-service
allowed_operations:
  - transmit_reference
  - resolve_contact_for_assigned_order
prohibited_fields_in_transport:
  - customer_payment_details
  - order_history
  - authentication_token
record_scope: assigned_active_shipments_only
required_controls:
  - authenticated_service_identity
  - server_side_record_authorization
  - no_raw_contact_in_logs
  - approved_transport_protection
retention_rule_ref: delivery-message-retention
owner_approval_ref: approved-purpose-record
review_triggers:
  - new_field
  - new_consumer
  - new_purpose
  - changed_retention
~~~

Reference codes and states in YAML are **illustrative assumptions**. In implementation, policies must have change-control sources, versions, approvers, and validity evidence; the string `owner_approval_ref` does not itself prove an activity is authorized.

## 6. Where are labels attached along the path?

Treat labels as part of the **data contract and enforcement policy** between components, not decorative UI text.

~~~mermaid
flowchart TD
    SRC[Data asset with owner and classification] --> PROD[Producer selects fields by purpose]
    REG[Approved policy registry] --> PROD
    PROD --> LABEL[Attach label and policy reference]
    LABEL --> CHECK[Check schema, label, and origin]
    CHECK -->|Valid| BROKER[(Broker / queue / stream)]
    CHECK -->|Missing or conflicting| QUAR[Block or controlled quarantine]
    BROKER --> CONS[Consumer authenticates and checks permissions]
    CONS -->|Valid purpose/scope| PROCESS[Process or create derived message]
    CONS -->|Out of scope| DENY[Deny, log minimal event]
    PROCESS --> DST[(Approved storage)]
    PROCESS --> OUT[New message: assess and inherit label]
    BROKER --> DLQ[(DLQ: matching label and retention)]
    BROKER --> AUDIT[(Minimal audit, no sensitive payload)]
~~~

### Step 1 – Data owner defines scope

From the data inventory, identify data sources, labels, purposes, allowed fields, retention rules, recipients, and related handling conditions. **Producers must not arbitrarily change purpose** when noticing a field could be reused for another service. For partner-integrated messages, evaluate sharing boundaries and applicable terms before sending.

### Step 2 – Producer minimizes and labels

The producer is well placed to construct a DTO with only needed fields. Before publishing, it resolves classification from **trusted source schemas and policies**, inspects actual data per system capabilities, and attaches `schema_version` and `policy_id` so consumers interpret correctly.

### Step 3 – Transport layer validates structure and routing

Brokers/gateways can check producer identity, allowed topics, schemas, and certain headers, yet must not be assumed to understand every business purpose or decrypt every payload. **Record/tenant-level** permission checks usually belong in applications or dedicated policy services.

### Step 4 – Consumer decides processing

Consumers authenticate their own identity, verify purpose, asset rights, event type, record scope, and labels/metadata. Systems must not treat a producer-sent label as sole proof the consumer is allowed to receive data. If a policy expired or a new consumer lacks approval, **block or apply predefined safe handling**.

### Step 5 – Track copies and change events

When a message flows into databases, caches, indexes, BI, logs, DLQs, backups, or SaaS, the receiver must know **source, label, and retention**. If a label is escalated or a flow revoked, the system needs a way to locate which downstream stores may still hold copies.

## 7. Inheriting labels when messages are transformed

The hard problem is not only initial labeling, but **maintaining label semantics after every transformation**.

| Transformation | Risk | Reference rule |
| --- | --- | --- |
| **Forward raw payload** | Label header dropped or altered | Keep label and policy ref; verify transport path |
| **Format conversion JSON → Avro/Protobuf** | New schema drops tags or maps fields wrong | Map labels per schema version; contract tests |
| **Split one message into many** | Child messages have fewer fields yet labels get arbitrarily downgraded | Label by actual remaining fields, with transformation evidence |
| **Merge multiple sources** | Combined info creates new sensitive inferences | Assess worst impact while checking emerging risks |
| **Aggregate/statistics** | Small groups or overlapping filters can re-identify | Check group thresholds, joinability before assigning new label |
| **Masking/pseudonymization** | Original remains at source or mapping keys persist | Do not auto-treat as anonymous or downgrade |
| **AI summarization** | Output may disclose or infer sensitive content | Classify output separately; control access and retention |
| **Retry/replay** | Old copy has changed policies or permissions | Re-evaluate expiration, policies, and valid processing ability |

### 7.1. Downgrade rules require evidence

When a CONFIDENTIAL event yields an event holding only monthly order counts, a lower label **may** be considered, yet not merely because name and phone fields were dropped. If a group has only one customer, or recipients can join with external sources, the result can still disclose individuals.

A sound workflow includes: describe the transformation, identify recipients and purpose, inspect derived content, check re-identification, approve by authorized role where policy requires, attach new label, and keep source lineage.

### 7.2. Client-supplied labels are untrusted data

A user might send a message with header `label=PUBLIC` even though the body contains ID numbers. **Never let users self-select PUBLIC to bypass DLP**, never use headers as access credentials, and never treat an automated scan finding nothing as conclusive proof a message is safe.

When sources or labels conflict, attach `REVIEW_REQUIRED`, block external sending, or route to an isolated queue accessible only to authorized reviewers. If displaying an error to the sender, return a **safe reason code** without putting sensitive content into error messages or logs.

## 8. Labels on chats, emails, and human-written messages

In chat systems, users can enter free text and attach images/files. Therefore **you cannot rely on schemas alone** to know what a message holds. An account-support conversation can unexpectedly include passwords, identity documents, health data, or third-party information.

### 8.1. Recommended multi-layer labeling

- **Conversation/channel label:** default rules for the communication space, e.g., internal room or support ticket.
- **Per-message label:** based on actual content and purpose; may be stricter than channel label.
- **Per-attachment label:** PDFs, images, audio recordings, or export files can be more sensitive than the body.
- **Derived artifact label:** transcripts, translations, summaries, OCR extractions, and search results.
- **Permissions and recipients:** room members, assigned groups, email recipients, and bot integrations.

A channel marked INTERNAL **does not automatically allow** sharing a RESTRICTED attachment with all members. Rules must protect messages and attachments at appropriate levels, while denying downloads or requiring approved channels for unauthorized recipients.

### 8.2. Labeling free-form content does not justify collecting more content

Category detection (e.g., detecting secrets, personal contacts, health data) can **suggest** labels. However:

1. Avoid storing raw sensitive snippets into DLP dashboards or review tickets when a rule code suffices.
2. If content inspection is mandatory, restrict accessing people and systems, retention time, and inspection purpose.
3. For high sensitivity or uncertain predictions, apply policy-driven review; never default to public sharing.
4. Be careful with labels shown on screens, email subjects, or notifications: labels/tags paired with identifiers can themselves disclose context.

### 8.3. Support message example

A customer writes: "Order ORD-204 not delivered; new phone is ...". Support needs the data to handle that exact order. Yet monitoring systems might need only:

~~~json
{
  "event_type": "SupportMessageReceived",
  "message_ref": "msg-8f21",
  "ticket_ref": "ticket-204",
  "content_classification": "CONFIDENTIAL",
  "content_categories": ["personal_contact"],
  "logging_policy": "metadata_only"
}
~~~

No need to copy message verbatim into application logs or operational analytics. Events reference content stored in controlled sources, and authorized consumers look it up per task.

## 9. Designing technical controls tied to labels

Labels only help when mapped to **enforced behavior**. The controls below must be designed per policy and system capability, never assuming measures exist just by adding a label field.

| Control point | Rule to express | Evidence |
| --- | --- | --- |
| **Producer/API** | Do not publish fields outside purpose/schema; label from trusted source | Contract tests, field mappings, policy version |
| **Gateway/broker** | Authenticate producers, restrict topics, protect messages/headers | IAM/ACL, transit/storage configs, route checks |
| **Consumer** | Valid service identity, purpose, tenant, role, record scope | Allow/deny tests, minimal audit |
| **Transform/ETL** | Inherit or re-evaluate labels post-transformation | Lineage, field maps, output label tests |
| **DLP and export** | Block outbound flows or strip fields when policy forbids | Export policies, negative test results |
| **Log/tracing** | Do not log payloads, secrets, and unneeded sensitive metadata | Success/error path log inspection |
| **Cache/queue/DLQ** | Matching TTL/retention, permissions, and labels | Runtime config, expiration and redrive tests |
| **BI/search/AI** | Do not reuse messages for unreviewed purposes | Input/output contracts, query and derived-data controls |
| **Backup/DR** | Copies follow labels, permissions, and retention policies | Restore tests, lifecycle, recovery rights |
| **Test/staging** | Synthetic payloads by default, no real secrets | Test fixtures and environment content audits |

### 9.1. Pre-processing check pseudocode

~~~python
def authorize_message(message, actor, policy_registry, trusted_identity):
    policy_id = message["classification"]["policy_id"]
    policy = policy_registry.lookup(policy_id)

    if policy is None or not policy.is_active:
        return False, "policy_not_active"
    if not trusted_identity.is_verified_producer(message["producer"]):
        return False, "untrusted_producer"
    if message["event_type"] not in policy.allowed_event_types:
        return False, "event_type_denied"
    if actor.service_id not in policy.allowed_consumers:
        return False, "consumer_denied"
    if message["classification"]["purpose_id"] != policy.purpose_id:
        return False, "purpose_mismatch"
    if not policy.validate_schema_and_field_scope(message):
        return False, "field_scope_denied"
    return True, "allowed_to_evaluate_record_scope"

def consume_message(message, actor, policy_registry, trusted_identity):
    allowed, reason = authorize_message(
        message, actor, policy_registry, trusted_identity
    )
    if not allowed:
        audit_event("message_denied", message["message_id"], reason)
        raise PermissionError("Message not authorized")

    # Verify record/tenant scope at trusted source before acting.
    if not authorize_record_scope(actor, message):
        audit_event("message_denied", message["message_id"], "record_scope")
        raise PermissionError("Message not authorized")

    return process_minimal_payload(message["payload"])
~~~

This is **illustrative pseudocode**: producer identity cannot be verified solely by a string inside the payload; match it against authenticated channels, broker identities, or suitably reliable evidence. `authorize_record_scope` must check trusted authorization sources, never trusting arbitrary client-sent tenant IDs. Missing fields, parser errors, or policy unavailability must have **predefined safe rules**, never failing open to allow.

### 9.2. Preventing labels from being "dropped" in transit

Do not assume every framework, gateway, or broker forwards all custom headers. Build tests:

- Producer → broker → consumer preserves `policy_id`, `schema_version`, and classification label.
- Messages passing retries, DLQs, redrives, or protocol bridges are still evaluated by appropriate policies.
- Consumers reject unlabeled or invalidly labeled messages on label-required paths.
- When new versions or policy revocations occur, replays do not automatically use old permissions.
- A processor creating new outputs assigns matching **output IDs and labels**, preserving lineage instead of blindly copying labels.

## 10. Retention, deletion, and copies of messages

A message sent "only once" can still live in many places: producer logs, broker segments, replicas, consumer offsets, DLQs, caches, result tables, search indexes, snapshots, backups, export files, or recipient systems. Therefore labeling must pair with **data maps and lifecycles**.

### 10.1. Cases requiring dedicated design

| Storage location | Retention question | Control action |
| --- | --- | --- |
| **Broker/stream** | How long are messages kept for valid consume/replay? | Cap retention, topic permissions, and needed replicas |
| **Active queue** | Do messages expire upon completion or timeout? | TTL, retry limits, and stale-task handling |
| **DLQ** | Who views failed payloads, how long kept, is redrive safe? | Tight rights, cleanup schedule, masking/no secrets, policy check on redrive |
| **Log/trace/APM** | Need event ID, error code, or full payload? | Avoid raw content logging when unneeded, scheduled log purge |
| **Consumer database** | Did data become a new record? | Inherit labels/owner/purpose and deletion rules |
| **Search/BI/AI** | Do derived copies still link to persons? | Check re-identifiability, permissions, expiration, and deletion |
| **Backup/snapshot** | Do old copies persist after source expires? | Expiration schedules, restore rights, and post-restore deletion handling |
| **Partner/SaaS** | How are payloads stored and further shared? | Contract scope, processing region, duration, and termination mechanisms |

**Message retention is not synonymous with business-record retention.** A delivery event in a queue may need hours or days for retries, whereas primary transaction records follow business and retention-obligation schedules. Do not use short TTLs that break valid processing; nor keep DLQs forever "for easy debugging."

### 10.2. Deletion limits in immutable/append-only systems

Some streams or audit logs store records append-only without supporting instant per-message deletion. On valid deletion requests, distinguish:

1. **Halt processing and access** to data no longer permitted for use.
2. **Delete, de-identify, or break references** at sources and deletion-capable stores per policy.
3. **Manage retention periods of streams, replicas, and backups** alongside access controls while awaiting expiration.
4. **Record deletion requests and govern replays** so deleted data is not recreated against policy during recovery or old event replay.
5. **Track recipients** and valid time-bound retention exceptions; never claim "deleted everywhere" while valid copies remain.

For example, systems can put **opaque reference IDs** in messages instead of raw delivery addresses. When original data is no longer permitted, lookup services deny resolving that reference. This reduces long-lived personal data on streams, yet metadata, consumer-created copies, recovery needs, and other obligations must still be evaluated.

## 11. Classifying and managing message incidents

Failures in messaging systems can create **new exposure points**:

- Producer accidentally emits a CONFIDENTIAL event to a public topic.
- Headers stripped at a bridge; consumer defaults to treating the message as PUBLIC.
- Broker logs or tracing tools log full headers containing personal data.
- DLQs hold payloads with live tokens for long periods.
- Labels downgraded when ETL loads messages into BI tables.
- Event gains a new field while consumer uses an old schema, missing sensitive data.
- Backup replay re-emits deleted records or sends messages to revoked consumers.

Upon detection, first **stop further propagation** within appropriate scope, preserve minimal evidence, and locate where messages traveled. If live secrets are involved, evaluate and revoke/rotate credentials per procedure. Then inspect copies, labels, permissions, retention, and restore valid operations. **Do not needlessly put sensitive payloads into incident tickets or reports.**

### 11.1. Alerts must be both useful and safe

An alert like `message_policy_violation; event_ref=evt-8e4d; consumer=unknown-consumer; reason=purpose_mismatch` is generally more useful than attaching full payloads containing customer info. Audit IDs and metadata still need contextual protection because they can link back to data or processing histories.

## 12. End-to-end testing of message labeling

Systems displaying UI labels without checking consumers or copies can still leak data. Test both **happy paths and failure paths**.

| Test scenario | Expectation |
| --- | --- |
| Valid event, matching purpose and consumer | Only approved fields processed; audits hold no raw payloads |
| Message missing label or `policy_id` | Never defaults to PUBLIC; blocked/quarantined per policy |
| Spoofed client label header | Checked against trusted policy source; does not self-grant access |
| Producer publishes new sensitive field | Contract/schema test flags violation or requires reclassification |
| Cross-tenant/unapproved consumer | Does not receive or resolve source data |
| Message crosses bridge/transformer | Labels, policy references, and lineage preserved |
| Split/join/aggregate multiple messages | Outputs classified by content and inference risk |
| Retry → DLQ → redrive | Active-version permissions, retention, and policies checked |
| Logs on deserialization or processing error | No unneeded tokens, addresses, or raw bodies stored |
| Consumer permissions revoked | Old messages cannot replay to bypass updated permissions |
| Source record deleted | Consumers/derived copies process request; replay does not resurrect data |
| Backup restore | Permissions, policies, deletion states, and derived data verified post-recovery |
| Test datasets | No real production info or live secrets outside approved exceptions |

### 12.1. Monitoring metrics

| Metric | Reference calculation | What to watch out for |
| --- | --- | --- |
| **Label coverage** | In-scope validly labeled messages / detected messages | Denominator must include shadow flows and out-of-process integrations |
| **Policy match rate** | Messages matching schema, producer, purpose, consumer / checked messages | Does not guarantee all content was accurately scanned |
| **Count of missing/mismatched labels** | Events missing labels, conflicting labels, or expired policies | Distinguish buggy producers, header-dropping bridges, and schema drift |
| **Label propagation rate** | Output messages keeping or updating labels accurately / checked transforms | Confirm only after inspecting both payloads and sources |
| **Count of overdue DLQs holding sensitive data** | Failed records past approved retention | Must fix root causes and redrive paths |
| **Negative access test PASS rate** | Correctly denied tests / total negative-access tests | Must cover tenant, consumer, and record scope cases |
| **Policy change sync lag** | From new label approval to full-pipeline enforcement | Exposure windows may exist during rollouts |

Counting labeled messages alone is insufficient to prove system safety. **Label quality, trusted sources, real permissions, copy locations, and deletion effectiveness** must be reconciled against real data and tests.

## 13. Assigning responsibilities

| Role | Main responsibilities |
| --- | --- |
| **Data owner** | Define labels, purposes, recipient scopes, and approve changes within authority |
| **Data steward** | Maintain data inventory, field/category mappings, lineage, inheritance rules, and metadata quality |
| **Business/Product owner** | Clarify which operation the message serves and which data is truly needed |
| **Security/Privacy/Legal** | Assess risks, protection requirements, processing conditions, and special cases under authority |
| **Producer team** | Build minimal DTOs, apply labels from trusted policies, test schemas and publish flows |
| **Broker/Platform team** | Configure IAM, ACLs, transit/storage protection, retention, DLQs, operational logs, and monitoring |
| **Consumer team** | Verify purpose, permissions, and record scope; control copies/derived data |
| **Data receiver/partner** | Receive, use, and retain data strictly within approved scope, duration, and onward sharing |

**Data owner approval is not automatically a legal basis**, and labels do not replace authorization decisions. Processing conditions under applicable regulations must be confirmed by authorized teams before opening sensitive flows to new purposes or recipients.

### 13.1. What changes trigger a review?

- Message adds fields, alters schema, changes source, or redefines event.
- Adding consumers/subscribers, recipients, bridges, SaaS, or AI tools.
- New purposes such as advertising, behavioral analytics, or model training.
- Switching from sending references to sending raw personal info.
- Changing retention on topics, DLQs, logs, backups, or consumer stores.
- Changing labels/categories of source assets, or discovering unexpected sensitive data.
- Adding replay, snapshot, export, search, or reprocessing of historical data.
- Incidents of dropped headers, log content leaks, cross-tenant access, or deletion failures.

## 14. Common design mistakes

| Mistake | Why dangerous | Adjustment |
| --- | --- | --- |
| Labeling PUBLIC by topic name | Payloads may still contain sensitive fields | Check schema, source, and actual content |
| Trusting client-sent headers | Senders can spoof labels to bypass policies | Verify via producer identity and policy registry |
| Treating labels as access rights | Consumers may read across tenants or out of purpose | Combine auth, record scope, and purpose |
| Labeling only the database | Events, queues, and copies lose context | Propagate policy references, maintain lineage |
| Consumers receiving full records | Creates unnecessary sensitive copies | Send only needed fields, or controlled references |
| Derived messages keeping lowest label | Joins/inference may raise impact | Assess content and source-combination risks |
| Auto-downgrading after UI masking | Originals may remain in payloads/brokers | Produce genuinely minimized outputs and review |
| DLQs lacking retention | Failed payloads live forever with broad debug access | Cap duration, restrict rights, safe redrive |
| Logging full requests and headers | Exposes secrets and personal data | Log minimal IDs, statuses, error codes |
| Deleting only at source DB | Old messages, replays, indexes, backups keep copies | Track lineage, control replays and lifecycles |
| Treating reference IDs as anonymous | Can link back or infer persons | Assess pseudonymization, permissions, and metadata |
| Trusting DLQ messages after retry | Policies or permissions may change over time | Re-verify before redrive/consume |

## 15. Practical scenario: delivery messages over a broker

**Context.** An e-commerce platform emits a `DeliveryAssigned` event to a broker. The payload currently contains order ID, recipient name, address, phone number, total amount, payment method, order notes, and full purchase history. The Delivery Service needs the name, address, and contact method for **only the assigned order**. The Marketing Service also subscribes to the topic for conversion analysis; consumer logs write raw payloads on errors; failed messages sit in the DLQ indefinitely; staging replays copies of production events for flow testing. The producer sets `label=INTERNAL` based on the topic.

### 15.1. Tasks

1. Identify which payload fields are **genuinely needed** for delivery. Which fields should not be published on this event?
2. Propose appropriate message labels and category tags; explain why topic names alone are insufficient.
3. Design an approach sending **references or minimal DTOs**, accounting for consumer availability.
4. Define policy toward Marketing Service and conditions for processing a separate analytics purpose.
5. Describe required controls across producer, broker, consumer, logs, DLQ, staging, and backups.
6. When a user completes a valid deletion request, explain how to manage data at sources and copies/replays.
7. Propose negative tests proving an unauthorized consumer cannot use the data.

### 15.2. Directional solution guide

**Field reduction:** delivery events do not need purchase history, payment method, or total amount if they do not support the stated function. Keep order ID and contact reference; if snapshot data is strictly required, send only name, address, and necessary contact method for the active delivery to the approved consumer.

**Labels:** contact data is personal, so apply commensurate protection labels under illustrative internal policy—for instance CONFIDENTIAL, with `personal_contact` tag and `fulfill_delivery` purpose. `label=INTERNAL` derived from topic name is insufficient when messages hold real contact info.

**Sharing:** Marketing Service gains no inherited rights just by subscribing to the same broker. If conversion reporting is needed, consider **source-side aggregation** and evaluate the distinct purpose/processing basis; do not grant full delivery payloads for analytical convenience.

**Controls:** producer builds minimal DTOs and trusted labels; broker permits only authorized producers/consumers via ACLs; consumers verify assignment/tenant; logs exclude raw payloads; DLQ enforces retention and tight access; staging uses synthetic events; backups have appropriate schedules and restore rights. Schema changes must undergo label propagation tests.

**Deletion and replay:** identify assets and copy flows; process at source, caches/indexes/consumer stores, DLQs, and recipients per policy; for immutable brokers/backups, control lifetimes and permissions, preventing old messages from resurrecting deleted records during replay or restore. Keep appropriate evidence; never claim deletion completed everywhere if valid un-expired copies remain.

**Testing:** test Marketing Service reading the topic, cross-tenant consumer resolving contact refs, payloads containing `payment_details`, unlabeled messages, spoofed label headers, DLQ redrive post-policy revocation, error-deserialization logging, and old backup restores. Non-compliant paths must be denied or handled under predefined safe rules.

## 16. Message-level labeling implementation checklist

- [ ] Inventory exists for **message types, producers, consumers, schemas, and data owners**.
- [ ] Labels reflect content/inference risk, not merely topic or channel names.
- [ ] Separated **protection labels, category tags, purposes, and policies/authorization**.
- [ ] Rules exist for whole-message labels, per-field labels, and mixed-content handling.
- [ ] Producers transmit only needed fields/records; consider references instead of raw payloads.
- [ ] Label sources are trusted and versioned; client-declared values are distrusted.
- [ ] Consumers check service identity, purpose, tenant, and record scope.
- [ ] Labels and lineage are preserved/re-evaluated on transforms, splits, merges, aggregates, retries, and replays.
- [ ] Metadata/headers contain no unnecessary sensitive info or secrets.
- [ ] Logs, traces, and alerts do not store raw payloads unnecessary for operations.
- [ ] Topics, caches, queues, DLQs, indexes, consumer stores, backups, and partners have separate retention.
- [ ] Deletion or de-identification workflows handle copies and block replays of deleted data.
- [ ] Staging/tests use synthetic data without real production credentials.
- [ ] Changes in labels, purposes, consumers, schemas, or retention trigger reviews.
- [ ] Tests cover missing/spoofed labels, mismatched permissions, added fields, and DLQ redrives.
- [ ] Approval evidence, policy configs, tests, owners, and verification timestamps exist.

**Key takeaway:** message-level labeling only truly protects data when it **travels with content, comes from trusted sources, is checked at every processing boundary, and links to purpose, permissions, and retention**. Putting a `CONFIDENTIAL` string in a header is not enough: systems must drop unneeded fields, restrict consumers, protect messages and metadata across queues/logs/backups, and manage copies and deletion requests once messages are processed or replayed.
