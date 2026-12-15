# Schema classification (supplement 2)

## 1. Purpose of Schema classification (supplement 2)

**Schema classification** in **API and messaging** systems is the methodology for describing and enforcing **classification levels, data categories, processing purposes, sharing scopes, and handling policies** directly at the **data contract** of requests, responses, events, and messages. Instead of treating JSON, Protobuf, Avro, or GraphQL merely as data types for serialization, we treat them as **authoritative boundaries**: which fields contain personal data, which fields are secrets, who is permitted to export/receive them, when data must be minimized, and whether a schema change increases risk.

For example, a valid `ShipmentStatusChanged` event may only need `shipment_ref`, `status_code`, `occurred_at`, and `policy_version`. If a producer inadvertently adds `recipient_phone`, `full_address`, and `identity_scan_url` to the general event, serialization may still succeed and consumers may still parse it, but the **data boundary has expanded**. Those new fields can be persisted into **broker logs, compacted topics, retry queues, DLQs, stream processing state, SIEM, analytics exports, AI prompts, backups, and consumer caches**. Technical schema compatibility **does not mean security data classification compatibility**.

This lesson **“Schema classification (supplement 2)”** belongs to the **APIs and messaging** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides the design of data classification and minimization policies from **inventory and sensitivity labeling to defining processing purposes and sharing scopes**, while practicing **masking, collection limitation, retention, data deletion, log protection, copies, and test data protection** across the full lifecycle. This **supplement 2** emphasizes **turning classification metadata into verifiable policy at the producer, gateway, schema registry, consumer, and lifecycle layers**, rather than merely sticking a label onto a schema definition file.

**Key takeaway:** **A syntactically valid and version-compatible schema is not safe enough.** You must verify **per-field and per-instance classification, per-recipient permissions, minimal payloads, schema change rules, and behavior when metadata is missing**. The metadata descriptions in the examples are **illustrative internal conventions**, not self-enforcing standards of OpenAPI, JSON Schema, Avro, Protobuf, or AsyncAPI.

### Learning outcomes

After this lesson, learners can:

1. Distinguish **schema structural validation** from **data sensitivity classification** and **authorization**.
2. Design a **label + category + purpose + recipient + retention** taxonomy for fields, objects, and messages.
3. Determine **effective classification** when nested objects, arrays, union/oneof, free-text, maps, and binary attachments are present.
4. Build registries and versioned contracts for **requests, responses, webhooks, broker messages, and stream events**.
5. Attach custom metadata properly to **OpenAPI/JSON Schema, GraphQL, Protobuf, Avro, and AsyncAPI**, understanding support limits.
6. Design **producer-side projection**, avoiding putting raw domain entities on the wire and expecting consumers to strip fields.
7. Enforce **actor–tenant–record–action–purpose–recipient checks** before API output or event publication.
8. Manage **schema evolution, backward/forward compatibility, and policy classification drift**.
9. Reduce risk across **headers, routing keys, message keys, tracing baggage, retries, DLQs, replay, and CDC**.
10. Verify **consumer-side enforcement, redaction, IAM, encryption, retention, and deletion**.
11. Write **policy-as-code, pseudocode, schema examples, tests, and metrics** tied to data governance.
12. State the exact limits of **classification hints, DLP scanning, masking, encryption, field-level labels, and generic payload formats**.

## 2. Why schema-level classification is not solved by serializers

A serializer verifies that `recipient_phone` is a string, `order_total` is a number, and `issued_at` is a timestamp. However, that **does not answer** whether the field is **CONFIDENTIAL/personal_contact**, whether it is necessary for a webhook, or whether it may be shared with a specific partner.

| Capability | What the system can know | What it cannot infer on its own |
| --- | --- | --- |
| JSON Schema validation | Object has expected properties and types | Whether sending PII to a vendor is allowed |
| OpenAPI contract | Endpoints, request/response fields | Whether the actor has permission to view all fields |
| Protobuf wire compatibility | Field number/type compatibility | Whether unknown fields contain secrets |
| Avro schema resolution | Whether reader/writer schemas can decode | Whether copying to a data lake fits the purpose |
| GraphQL type system | Fields and resolvers are described | Whether a resolver SELECTs raw RESTRICTED data |
| AsyncAPI | Channels, messages, and bindings | Which categories a broker principal/consumer may receive |
| Schema registry | Versions and compatibility rules | Data classification, retention, and tenant authorization |
| DLP detector | Certain content patterns/labels | Full purpose/recipient/permission state |
| Field-level encryption | Protects a subset of bytes by key | Whether the recipient is authorized to process that field |

### 2.1. Data is already shared as soon as transport occurs

Even if a consumer ignores a sensitive field during processing, the field has already entered the **network request, broker append log, or server buffer**. The best minimization is **not serializing unnecessary fields at the producer**. Consumer-side filtering is an additional defense layer, not an excuse to publish the full source object.

### 2.2. A schema describes possibility, not the reality of every instance

A field may be **optional** and absent by default, yet a specific message instance may contain it. A `details` string may normally carry low-sensitivity text in event A but contain PII in event B. Classification needs to combine **contract metadata + provenance + actual value/content risk + task context**, avoiding the assumption that all values carry the same label simply because they share the same type.

### 2.3. Contracts that automatically add fields expand the data surface

During schema evolution, a developer adds a `debug_payload` property for troubleshooting. It may be auto-serialized into events sent to many consumers. If the registry checks only **backward compatibility**, the change is accepted even though **sensitivity jumps from INTERNAL to RESTRICTED**. Therefore, CI/CD needs a **classification compatibility gate** separate from the type compatibility gate.

## 3. Classification model: field, object, event, and channel

At least four levels must be distinguished:

1. **Field-level:** `recipient_phone` is `personal_contact`; `access_token` is `authentication_secret`.
2. **Composite object-level:** `recipient` contains `name`, `phone`, `address`; its effective label depends on the fields present and the ability to read them together.
3. **Message/event instance-level:** a specific message has fields depending on state/version/branch.
4. **Transport/channel/storage-level:** topics, queues, endpoints, DLQs, indexes, and archives must protect **the sensitivity level that can pass through**, rather than defaulting every instance to PUBLIC when the schema contains optional RESTRICTED fields.

### 3.1. Example of two events sharing the same “event_name”

A `CustomerProfileUpdated` event might contain:
- Event A: `customer_safe_ref`, `changed_field_code=NOTIFICATION_PREFERENCE`, and `outcome=SUCCESS`.
- Event B: the same event name, yet `change_details` embeds raw passport, phone, and address.

If the schema allows `change_details: any`, **event A does not prove event B is safe**. The registry must describe **allowed variants, field classifications, payload bounds, and permitted recipients**.

### 3.2. Channel classification is an upper envelope

A topic dedicated to status events may be authorized for operational consumers. If a new producer publishes messages with financial data, **existing topic policy, retention, and consumer ACLs may no longer suffice**. You must verify the **upper classification envelope** across the message types permitted on the channel; when it changes, you must review the **entire downstream consumer graph**, not just the producer.

### 3.3. Labels with category and context

Illustrative taxonomy example:
- **PUBLIC:** content authorized for public release.
- **INTERNAL:** operational metadata or internal documentation.
- **CONFIDENTIAL:** contact/financial/case data requiring authorization and purpose.
- **RESTRICTED:** identity documents, credentials, high-risk records per policy.
- **UNKNOWN:** not reliably determined; protect and review by default.

These names are **not universal laws** and must map to your organization's taxonomy. A label requires a **data category** and **purpose**, because not all handling behavior can be decided from label ordering alone.

## 4. Classification by data category and purpose

A contract should describe **why a field is present and which party is authorized to use it**. Simply writing `sensitivity: high` is insufficient.

| Field in payload | Category | Illustrative purpose | Baseline rule |
| --- | --- | --- | --- |
| `event_code` | operational_metadata | Status tracking | ALLOW per schema |
| `shipment_safe_ref` | pseudonymous_identifier | Correlate an authorized shipment | CONDITIONAL, still linkable |
| `status_code` | operational_status | Explain delivery state | ALLOW per actor/task |
| `event_timestamp` | operational_time | Ordering/auditing | Appropriate precision/time scope |
| `recipient_name` | personal_contact | Specific delivery handoff | Approved carrier task only |
| `recipient_phone` | personal_contact | Contact during delivery window | Omit from general status topic |
| `full_address` | personal_location | Physical delivery | Restricted partner projection |
| `identity_document` | identity_document | Specialized KYC/review | NEVER on general event |
| `payment_token` | payment_secret | Payment via trusted processor | NEVER on shipping event |
| `access_token` | authentication_secret | Authentication | NEVER_SEND_IN_BUSINESS_PAYLOAD |
| `user_notes` | unstructured_personal_content | Case-specific support | Content classification; omit by default |
| `model_prompt` | derived_sensitive | Specialized AI monitoring | OFF_BY_DEFAULT if raw |
| `source_object_url` | link_or_capability | Resolver access | Do not pass generic signed URLs |
| `unknown_extension` | UNKNOWN | Not yet approved | DROP/REVIEW |

### 4.1. Relative, not absolute, identifier safety

An opaque `customer_ref` may **not contain a direct email**, yet still enable linking across multiple events and tracing back to an individual. Do not call it anonymous merely because it is hard to read. Govern **mapping access, key/domain, TTL, and purpose**.

### 4.2. Secrets require a different policy from contact data

If a credential is exposed in an event, merely redacting or deleting the message may not suffice because the credential may still be valid and has already passed through multiple consumers. You must evaluate **revoke/rotate, access investigation, copies, and remediation**. With `personal_contact`, handling may require **access restriction, recipient follow-up, and retention/erasure** depending on the situation.

### 4.3. Retention is not inferred solely from a label

Two messages both labeled CONFIDENTIAL may have **different record purposes, anchors, and retention periods**. Event policy needs `retention_rule_ref` keyed by **record class/purpose/source/recipient**, rather than setting a single global day count purely from PUBLIC/RESTRICTED.

## 5. Provenance: who applied the label and is it still valid?

Schema metadata must have a **trusted source**. If a producer or client sends `classification: PUBLIC` on its own, it cannot be used as permission to emit a message containing RESTRICTED fields.

### 5.1. Distinguishing label sources

| Source | Useful value | What must be verified |
| --- | --- | --- |
| Registry approved by data owner | Contract field category | Version, approver, purpose |
| Source data catalog | Label of source record/field | Provenance and source revision |
| DLP content detector | Pattern/classifier confidence | Coverage, false negatives/positives |
| Producer metadata | Supplementary hints | Do not use for self-authorization |
| Client-provided header | User assertion | Untrusted; validate or ignore |
| Consumer-derived tag | Post-receipt analysis | Does not replace source classification |
| Schema diff scanner | Alert on new fields | Does not know all value semantics |
| Incident review | Evidence-backed reclassification | Authority, evidence, and rollback |

### 5.2. Effective label differs from declared label

The declared schema may describe **maximum/allowed categories**; an actual instance may be **higher or different** if free-text contains a passport number or mixed fields. When the observed category exceeds the contract, the producer must **deny/drop/quarantine per policy**, rather than “upgrading the label” and publishing to a lower-privilege channel.

### 5.3. Versions bind policy

A data contract version `v3` goes together with **classification version, producer implementation version, purpose policy version, and allowed recipient set**. Changing the schema to `v4` without updating the registry/capabilities can cause schema drift. Decisions should log **safe refs to actual versions**, not raw payloads.

## 6. Minimum metadata needed for a classified field

A field entry needs more than just a name and type:

| Attribute | Explanation |
| --- | --- |
| `field_path` | Stable path in schema, e.g., `recipient.contact.phone` |
| `data_type` | string/int/object/bytes/message/ref/union |
| `data_category` | personal_contact, financial_record... |
| `declared_label` | Approved label |
| `label_provenance_ref` | Who/which source confirmed it |
| `purpose_refs` | Specific permitted purposes |
| `necessary_for` | Where the event/API task needs the field |
| `allowed_recipient_classes` | Internal service, carrier, audit... |
| `default_projection` | ALLOW/OMIT/TRANSFORM/REVIEW |
| `transform_ref` | Tokenize, generalize, bucketize, mask policy |
| `free_text_policy` | Content rules, max length, unknown treatment |
| `max_items/max_length` | Payload bounds, avoiding arbitrary maps |
| `retention_rule_ref` | By data lifecycle/record class |
| `version_introduced` | Improves reviewability of schema changes |
| `owner_and_review_state` | Data owner, approval, expiry/review |
| `serialization_policy` | Do not write raw in headers/logs |
| `source_field_ref` | Lineage to source field/record |
| `incident_action` | Secret rotation/recipient review when needed |

### 6.1. `nullable` does not mean `optional-for-purpose`

A field may allow null by type yet still **must not be sent** in normal use cases. You need a policy for **field visibility per consumer/task**, rather than treating `nullable: true` as a license to publish the raw value whenever present.

### 6.2. Default values can themselves be data

A default containing a real sample email, token, or internal endpoint inside a schema/example can cause leaks in **docs, SDK codegen, and test fixtures**. Use **synthetic examples**; never copy production records into defaults or few-shot snippets.

### 6.3. Metadata is policy, not just documentation

If annotations sit only in a README or schema registry and the producer never reads them, there is **no enforcement**. Build/runtime checks must bind **field paths/decision rules** to actual serialization and consumers; do not report a policy as active simply because metadata looks complete.

## 7. Nested objects, arrays, maps, and unknown fields

Dynamic structures create greater challenges than scalar fields.

### 7.1. Nested message

For example, `shipment.recipient.phone` has category `personal_contact`; `shipment.recipient.identity_scan` is RESTRICTED. If an API selects the whole `recipient` object, it may **inadvertently carry `identity_scan` along**. Use **field-by-field projection** at the producer, rather than serializing the nested object and stripping it at the consumer.

### 7.2. Arrays and repeated fields

A `participants[]` array may hold multiple individuals with separate permissions. The array's classification depends on the **actual elements**, yet the channel must have policy ready for the **level of data that may appear**. Bound **max items, allowed relationships, and actor scope**; do not let an exporter iterate unbounded records.

### 7.3. Map<string, Any> and extension fields

`metadata: object` or `Map<string, string>` can hide `api_key`, `email`, and `address` under new key names. For free-form maps:
- Allow **keys belonging to a finite registry**.
- Enforce **max depth/length/items/serialized size**.
- Check **type and content risk**.
- Unknown keys must be **dropped/reviewed** before publishing.
- Do not automatically classify an entire map as INTERNAL just because the field is named `metadata`.

### 7.4. Union/oneof

An event variant `PaymentAuthorized` may have `status_only` or `card_payment_details`. Just because one branch is safe does not mean the entire union can be sent over a status topic. The registry must know **variant-specific labels**, and producers/consumers must allow only the **approved branch per purpose**.

### 7.5. Binary attachments

`bytes document`, Base64 strings, signed URLs, and MIME multiparts can contain **PDFs, images, OCR, EXIF metadata, or hidden data**. A schema saying `type=bytes` cannot classify the content. You need **declared intended category, allowed media types, scanning capability, external object scope, and fail-safe handling** when uninspectable.

### 7.6. Unknown protobuf fields / JSON additionalProperties

A consumer may preserve unknown fields when parsing and re-serializing, depending on runtime/version. A new RESTRICTED field can **pass right through an old bridge service** even if the bridge cannot read its semantics. Do not treat a parser ignoring a field as removing it from the message; use explicit **schema-mediated projection/stripping** and test against the actual runtime.

## 8. Effective classification when variants and context change

An event class may support multiple types/variants. You cannot assign only the **lowest label** and hope runtime always emits the safe variant.

### 8.1. Three evaluation levels

1. **Contract ceiling:** the highest label the schema/variant can contain.
2. **Instance observed label:** the effective label from the fields/values/sources present, within verifiable scope.
3. **Recipient allowed envelope:** which categories and labels the recipient/channel is authorized to receive for the task.

For example, a contract has an optional RESTRICTED `identity_evidence`, yet an event instance contains only `status_code`. The producer can choose to **project a safe event variant** onto a general topic instead of forcing the whole topic to receive RESTRICTED if you **separate contracts/variants/channels** clearly. However, if the general topic still allows producers to emit the raw branch, **the upper envelope and ACLs must treat that risk as present**.

### 8.2. Context can make data more sensitive

Fields such as `postal_area`, `time`, and `rare_condition_code` may each be low sensitivity individually, yet together form a **quasi-identifier**. For data categories prone to linkage/inference, policy may require **composite classification**; a simple maximum over individual labels is not always enough.

### 8.3. Incompatible classification despite compatible types

A `string notes` field might initially hold only reason enums, and later a developer writes natural-language customer complaints into it. The type does not change so backward compatibility PASSES, yet classification shifts **from INTERNAL to CONFIDENTIAL/RESTRICTED**. You need a **semantic change gate** and consumer review.

## 9. REST/OpenAPI: declaring schemas without exposing sensitive information

OpenAPI describes paths, parameters, request/response bodies, and schemas. You can use **vendor extensions `x-...`** to attach metadata, but **OpenAPI does not define a self-enforcing data classification standard for arbitrary extensions**; tools may ignore them or fail to protect runtime.

### 9.1. Illustrative OpenAPI fragment

~~~yaml
openapi: 3.1.0
info:
  title: Shipment API (illustrative)
  version: "1.0"
paths:
  /v1/shipments/{shipment_ref}/status:
    get:
      operationId: getShipmentStatus
      x-approved-purpose: current-shipment-status-view
      x-data-contract-ref: shipment-status-projection-v2
      parameters:
        - name: shipment_ref
          in: path
          required: true
          schema: {type: string, maxLength: 96}
          description: Opaque reference; server checks actor/tenant relationship
      responses:
        "200":
          description: Authorized minimal status result
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ShipmentStatus"
components:
  schemas:
    ShipmentStatus:
      type: object
      additionalProperties: false
      required: [shipment_ref, status_code, delivery_window]
      properties:
        shipment_ref:
          type: string
          maxLength: 96
          x-data-category: pseudonymous_identifier
          x-classification: CONFIDENTIAL
          x-recipient-rule: approved-current-customer
        status_code:
          type: string
          enum: [ON_TIME, DELAYED, DELIVERED, REVIEW_REQUIRED]
          x-data-category: operational_status
          x-classification: INTERNAL
        delivery_window:
          type: string
          maxLength: 80
          x-data-category: operational_time
          x-classification: INTERNAL
      x-data-contract-version: "2"
~~~

### 9.2. Runtime does not automatically check sensitive fields because extensions exist

`x-data-category`, `x-classification`, and `x-recipient-rule` are **custom conventions**. If a gateway/SDK only validates JSON Schema shape, it will not automatically check **actor/tenant/purpose**. You need **trusted authorization middleware + application projection + response validation**, along with contract tests proving new fields do not leak out automatically.

### 9.3. Response schemas can be improperly reused

Sharing a full `Customer` schema across **read, update, export, and partner webhooks** causes over-sharing. Use **operation-specific schemas** such as `CustomerContactForDelivery`, `CustomerStatusView`, and `CustomerRestrictedReview`, with per-field/category policies. Properly applying OpenAPI `readOnly`/`writeOnly` semantics does not equate to permission to share a field with every caller.

### 9.4. Parameters are also data surfaces

Paths, queries, and headers can contain emails, tokens, or customer references; API gateways/access logs may record them. **Prefer opaque refs, route templates, and minimal query parameters**, validate authorization/format, and avoid capturing full URLs as trace attributes.

## 10. JSON Schema: annotations, validation, and limits

JSON Schema can describe **types, required fields, `additionalProperties`, patterns, enums, arrays, variants**, and certain annotations. These constraints help **structurally reduce unnecessary data**, but do not determine whether a recipient is authorized or whether a string value contains PII.

### 10.1. Minimal response schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:example:shipment-status-v2",
  "type": "object",
  "additionalProperties": false,
  "required": ["shipment_ref", "status_code"],
  "properties": {
    "shipment_ref": {
      "type": "string",
      "maxLength": 96,
      "x-data-category": "pseudonymous_identifier",
      "x-classification": "CONFIDENTIAL"
    },
    "status_code": {
      "type": "string",
      "enum": ["ON_TIME", "DELAYED", "DELIVERED"],
      "x-classification": "INTERNAL"
    }
  }
}
~~~

The `x-data-category`/`x-classification` keywords above are **custom metadata**, not standard JSON Schema validation keywords, and are usually ignored by validators lacking a dedicated extension handler. For serious extension support, you may need a **custom vocabulary/meta-schema/tooling** and a versioned registry.

### 10.2. `additionalProperties: false` helps close objects, but is not enough

A `details: string` field can still hold full raw PII. You can apply **bounded length + content constraints + task-specific allowlists**. Nested objects must also be closed/checked individually; `additionalProperties: false` at the root does not automatically apply to every nested object.

### 10.3. JSON Schema for `oneOf`/`anyOf`

A union schema must specify **which variant is allowed for which consumer**. `oneOf` can enforce structural matching in certain cases, yet **does not route classification**. A new variant containing bank account data must trigger **consumer and policy review**.

### 10.4. Do not fix by stripping fields after parsing if raw data already crossed the channel

Consumer-side `stripUnknownFields()` can reduce downstream use, yet the raw field already passed through the **network, broker, body parser, and request logs**. Producer projection + gateway validation form the primary layer; consumer stripping is defense-in-depth.

## 11. GraphQL: field authorization and cost/sensitivity budget

A GraphQL schema lets clients choose fields, making **field selection** part of the security policy. The type system itself describes fields, yet does not verify **who can resolve them** or **which source rows** are read.

### 11.1. GraphQL schema example with hypothetical directive metadata

~~~graphql
# @classified is a custom directive that must be defined & enforced by app/tooling.
directive @classified(
  category: String!
  level: String!
  purpose: String
) on FIELD_DEFINITION

type ShipmentStatus {
  shipmentRef: ID!
    @classified(category: "pseudonymous_identifier", level: "CONFIDENTIAL")
  statusCode: String!
    @classified(category: "operational_status", level: "INTERNAL")
  deliveryWindow: String
    @classified(category: "operational_time", level: "INTERNAL")
}

type Query {
  shipmentStatus(ref: ID!): ShipmentStatus
}
~~~

The GraphQL directive in the example is merely **documentation/metadata without enforcing resolver middleware**; it does not create authorization on its own. The backend needs **field-level + object-level + tenant/resource authorization**, including aliases/fragments, nested resolvers, and policy-compliant introspection handling.

### 11.2. Selection sets do not guarantee minimal DB queries

A client may select only `statusCode`, yet the resolver may **load the full ShipmentEntity** or JOIN CustomerEntity. True minimization requires **field-aware query planning/projections**, scoped DataLoader caching, and real SQL tests—not just inspecting the JSON response.

### 11.3. Cost and inference protection

Allowing filtering, sorting, or counting on a RESTRICTED field—even when the field is not returned—can disclose information through results or timing. Enforce **query complexity/depth budgets, authorized filter/order dimensions, row-level scopes, and small-group controls**.

### 11.4. Schema introspection

Hiding GraphQL introspection does not replace authorization. A GraphQL schema may list sensitive field names; real protection lives in the **resolver and data access PEP**. If introspection is restricted for business/security reasons, you must still test that query paths cannot read unauthorized fields.

## 12. Protobuf/gRPC: field numbers, options, oneof, and unknowns

Protobuf defines `field number`, wire types, and message structure. In gRPC, **headers/metadata, message bodies, and trailers** can all carry sensitive data. Communicating over HTTP/2 with TLS does not mean the recipient is authorized to read all fields.

### 12.1. Illustrative schema example

~~~proto
syntax = "proto3";

package shipping.v1;

// Classification is governed in a parallel registry or properly defined
// custom options; comments are not enforcement.
message ShipmentStatusEvent {
  string shipment_ref = 1;
  string status_code = 2;
  int64 occurred_at_unix_ms = 3;
  string policy_version = 4;
}

// Do not add phone or identity bytes to the general event.
// If needed for a specific purpose, use a separate contract/channel.
message CarrierDeliveryHandoff {
  string shipment_ref = 1;
  string recipient_contact_token = 2;
  string delivery_window = 3;
}
~~~

### 12.2. Field numbers are contracts and must not be arbitrarily reused

When removing a field, **reserve field numbers/names** per Protobuf best practices rather than reusing an old number for another category, which could cause old parsers, persisted records, or replays to misinterpret data. Check compatibility for both **schema semantics and category** when adding fields.

### 12.3. Custom options

If you want to declare classification via Protobuf custom field options, you must **define an extension in `google.protobuf.FieldOptions`**, build integration, and provide generators/interceptors to enforce it. You cannot simply write `(classified)=RESTRICTED` if the option does not exist. The example here uses a **separate metadata registry** to avoid inventing standard syntax.

### 12.4. Unknown fields and relay services

An intermediate service parsing an old version and re-serializing to a new version may retain or drop unknown fields depending on its implementation. To ensure new RESTRICTED fields are not forwarded to legacy recipients, build a **new approved message projection** rather than forwarding the parsed message as-is. Test **unknown-field retention behavior** on the actual library/runtime.

### 12.5. gRPC metadata

`authorization`, tokens, tenant IDs, tracing baggage, or raw emails in gRPC metadata all pose risks. **Handle transport metadata via a trusted auth context**, without copying it into business events or automatic logs/traces. Do not use a client-supplied `tenant_ref` to grant access.

## 13. Avro and schema registries: compatibility is not clearance

Avro writer/reader schema resolution lets event consumers read data across versions, yet **backward/forward/full compatibility** is a **type/structural property** and does not prove **permission to publish/share a new data category**.

### 13.1. Avro-like schema with illustrative docs

~~~json
{
  "type": "record",
  "name": "ShipmentStatusChanged",
  "namespace": "example.shipping.v1",
  "doc": "Status-only event; field classification is in trusted contract registry.",
  "fields": [
    {"name": "shipment_ref", "type": "string"},
    {"name": "status_code", "type": "string"},
    {"name": "occurred_at_ms", "type": "long"},
    {"name": "policy_version", "type": "string"}
  ]
}
~~~

Avro schemas can carry custom metadata, yet libraries and registries handle them differently; **do not rely on custom properties expecting every consumer to enforce them**. A dedicated registry must map **field path → category/label/allowed recipients** and validate producer output.

### 13.2. New optional fields can be security-breaking

Adding `recipient_phone` under union `["null","string"]` with default `null` may remain backward-compatible, yet **changes the event's upper sensitivity envelope**. If the topic has general ops consumers, you must **deny publication or split the topic/projection** for the contact-specific use case.

### 13.3. Schema ID in a message does not prove content safety

A broker schema ID identifies format, yet a producer can **attach the wrong ID, wrap raw data inside bytes/strings, or send out-of-band metadata**. Runtime must verify **actual content, owner/source, schema version, policy, channel ACL, and payload size** according to the threat model.

### 13.4. Schema evolution of decimals, time, and enums also affects purpose

Changing a `delay_reason_code` enum into free-text reason can leak customer notes; widening `location` precision from city to exact GPS increases sensitivity even though the type remains string/record. **Semantic compatibility review** must go beyond names and types.

## 14. AsyncAPI and message contracts: channel, operation, payload

AsyncAPI describes asynchronous APIs, channels, messages, and bindings, yet contract text does not automatically provision **topic ACLs, event producer authorization, DLP, or retention**. Different AsyncAPI versions have different syntax; the example below is a **conceptual illustration**, without claiming every parser accepts the exact format verbatim.

### 14.1. Message-oriented contract concept

~~~yaml
contract_id: shipment-status-changed-event-v3
documentation_format: AsyncAPI-inspired illustration
channel: shipping.status.changed
operation: publish
producer_service_ref: approved-shipment-service
schema_ref: shipment-status-changed-schema-v3
schema_version: 3
classification_envelope: CONFIDENTIAL
allowed_categories:
  - pseudonymous_identifier
  - operational_status
  - operational_time
approved_consumers:
  - shipment-status-projector
  - authorized-notification-service
denied_payload_categories:
  - identity_document
  - authentication_secret
  - financial_secret
  - raw_personal_contact
transport:
  key_classification: CONFIDENTIAL
  header_allowlist:
    - event_type
    - schema_version
    - trace_ref
  content_type: application/json
lifecycle:
  retention_rule_ref: approved-status-event-retention
  replay_policy_ref: status-replay-current-authorization
  dlq_policy_ref: sanitized-status-dlq
~~~

### 14.2. Separate different event types and recipients

If a notification consumer temporarily needs a contact address, do not **expand the general status event** to carry full contact data to every consumer. Create a **dedicated carrier handoff command/event** with its own tenant/recipient scope, retention, encryption, and field allowlist. Likewise, never leak contact info via the message key or routing headers.

### 14.3. Consumer inventory

The schema registry should link **event type → topics/queues → subscribers → data categories → purposes → copies**. Changing `allowed_categories` must trigger a review across **all consumer principals**, because a subscriber that previously only needed status could start receiving contact data without updating its code.

### 14.4. Broker transport configuration

Topic ACLs, mTLS/SASL, retention, compaction, quotas, replication, and cloud regions must be configured on the broker/platform. A contract annotation is **intent**, not automatic Kafka ACLs or encryption. Tests must verify **actual producer/consumer grants and topic retention**.

## 15. Message envelope: headers, keys, routing, and body must all be classified

A message typically has multiple parts **beyond the JSON/Protobuf payload**. Scanning only the body misses sensitive data transmitted via **topic name, message key, routing key, headers, or trace baggage**.

| Component | Risk example | Baseline policy |
| --- | --- | --- |
| `topic/queue name` | Tenant/customer name in channel name | Static approved names, no raw IDs |
| `partition/message key` | Customer email or phone | Safe scoped ref when ordering is needed |
| `event_type` | Controlled event code | ALLOW per registry |
| `schema_id/version` | Version marker | ALLOW, not authorization |
| `tenant_id` header | Linkable identifier, caller spoofing | Verify trusted identity; do not accept client claim as authority |
| `authorization` header | Bearer/API token | NEVER copy into business events |
| `trace/baggage` | User email, raw session ID | Minimal safe correlation |
| `reply_to` | Attacker-controlled destination | Approved routing/policy |
| `correlation_id` | Raw customer ID or token | Validated/opaque, TTL |
| `retry_count` | Operational metadata | Bounded counter |
| `content_type` | Format description | ALLOW, does not mean content is safe |
| `payload` | Structured data + free text | Field/category/schema enforcement |
| `attachment URL` | Signed URL is a bearer capability | Deny general routing; scoped resolver |
| `dead_letter_reason` | Exception message repeating PII | Safe reason code |

### 15.1. Routing keys are also data

A Kafka key set to `john@example.test` can be persisted in broker logs, replicas, compacted topics, and consumer metrics. Changing the `value` to minimal JSON while leaving PII in the key **fails minimization**. Use an **approved safe partition key or opaque scoped reference** with joinability reviewed.

### 15.2. Classification headers are not self-authorized by clients

A `classification=PUBLIC` header sent by a producer/client can help detect drift, yet it is **not a verified label**. Enforcement requires a **trusted registry + source provenance + actual message category**, rejecting messages if the advertised label is lower than the effective classification.

### 15.3. Avoid dynamic names built from subject data

Topics like `orders.customer@example.test` or S3 object prefixes containing raw usernames can end up in **metrics, audits, monitoring, and backups**. Use static topics + safe refs and reviewed tenant/domain ACLs rather than using namespace naming as a substitute for authorization.

## 16. Producer-side data minimization: checkpoint before serialization

A producer often knows more data than the recipient. It must build an **event-specific projection** based on task and contract, rather than **publishing a domain entity** and asking consumers to drop excess columns.

### 16.1. Producer fulfilling its role properly

~~~mermaid
flowchart TD
    SOURCE[Authorized business record and change] --> PURPOSE[Resolve event purpose + recipient contract]
    AUTH[Actor/service identity + tenant + action policy] --> PURPOSE
    REGISTRY[Verified schema classifications and field rules] --> PROJECT[Field-level projection]
    PURPOSE --> PROJECT
    SOURCE --> PROJECT
    PROJECT --> VALIDATE[Schema, category, value, length and payload budget]
    VALIDATE -->|UNKNOWN / disallowed| STOP[Drop, deny or restricted review]
    VALIDATE -->|Approved| BUILD[Minimal payload + safe envelope]
    BUILD --> PRELOG[Metadata-only audit before SDK]
    BUILD --> PUBLISH[Approved topic/recipient publish]
    PUBLISH --> RECEIPT[Observe broker publish result]
    RECEIPT --> LINEAGE[Safe evidence + copy inventory]
~~~

### 16.2. Project earlier than the SDK

If the application instantiates a full `CustomerEntity` and lets the serializer automatically serialize it before filtering, data may already enter **heap memory, wire buffers, interceptor logs, or retry envelopes**. It is better to query the source for **only the needed columns/rows**, construct `StatusChangedEvent` from **allowed fields**, and validate before calling the publisher. Also inspect **domain `object.toString()` and exception paths**.

### 16.3. Schema field allowlist vs. recipient allowlist

`recipient_phone` may belong to the **CarrierDeliveryHandoff** contract, yet **not belong to the ShipmentStatusChanged contract**. If a producer selects the wrong event type, you must **reject it rather than “upgrading the classification”** and publishing to the general channel. Data valid for use case A is not automatically valid for use case B.

### 16.4. Publish-time authorization

A service account authorized to publish to a topic does not prove it is authorized to **read the source record and share contact info for that purpose**. The producer must hold **current business authorization**, while the broker topic ACL is only the **transport layer**. For actor-initiated events, bind actor/task decisions into controlled operations instead of trusting arbitrary user headers.

### 16.5. Transactional outbox

An outbox improves consistency between DB updates and event publication, yet **the outbox table itself is a data copy**. Record only the **minimal approved event payload or safe references**, not raw full entities. Outbox retention, CDC, logs, database backups, and replays each require their own classification and expiry controls.

## 17. Consumer-side policy: do not accept every field just because it parses

Each consumer has its own **approved purposes, needed fields, retention, and downstream recipients**. Consumers must validate **schema/version, source identity, tenant, category, allowed variant, lifecycle, and action**, rather than merely deserializing into an object.

### 17.1. Trusted consumer flow

~~~mermaid
flowchart TD
    BROKER[(Broker topic / subscription)] --> RECEIVE[Receive envelope + authenticated producer context]
    RECEIVE --> CHECK[Check schema ID/version and trusted source]
    CHECK --> POLICY[Evaluate consumer contract, category, tenant, purpose]
    POLICY -->|Denied/unknown| REJECT[Safe NACK, restricted quarantine or alert]
    POLICY -->|Allowed| STRIP[Strict projection of approved fields]
    STRIP --> ACTION[Perform authorized business action]
    ACTION --> STORE[(Approved local store/cache)]
    ACTION --> AUDIT[Minimal processing evidence]
    REJECT --> AUDIT
    STORE --> LIFE[Retention, revoke, deletion, replay controls]
~~~

### 17.2. Consumer metadata does not grant source access

A `shipment-status-updates` subscription does not grant a consumer permission to look up the full `CustomerEntity` from the source. If a consumer needs additional data, it must call a **purpose-scoped API** with authorization and field projection, rather than treating an event's `customer_ref` as a bearer token to open the entire database.

### 17.3. Unknown field preservation

A consumer that “only reads status” yet forwards the raw message intact to an analytics topic can still expose a newly added `phone` field. When forwarding, **build a new event from an allowlist**, rather than calling `forward(originalBytes)` unless the relay path's purpose, classification, and recipients are explicitly reviewed. For pass-through proxies, threat-model the boundary as **full-content forwarding**.

### 17.4. Poison messages can carry sensitive data

When a payload fails schema validation, do not dump raw bytes into a general DLQ or stack trace logs. Emit a **safe validation reason, schema ID, event ref, source, version, and category code**; raw evidence, if needed, must go to a **restricted quarantine** with separate IAM, TTL, and review permissions.

### 17.5. Idempotency does not replace authorization

Duplicate messages may be deduplicated using an event ID, yet that event ID must be **opaque and collision-resistant/unique within a designed domain**, not a raw user identifier. Consumers must still verify **current business state** before side effects if permissions or lifecycle state may have changed.

## 18. Permissions and purpose: actor–tenant–resource–recipient

**Schema classification is not an authorization engine**. A field marked CONFIDENTIAL does not specify who may view it. Data exchange decisions require these signals:

| Attribute | Role |
| --- | --- |
| `actor` | Authenticated human/service |
| `action` | READ, PUBLISH, CONSUME, FORWARD, EXPORT, REPLAY |
| `tenant` | Tenant from trusted identity, not client assertion |
| `resource` | Current record/object and relationship |
| `purpose` | Approved business task |
| `field/category` | Needed data and sensitivity level |
| `recipient` | Consumer principal, vendor, region, tenant |
| `policy_version` | Approved decision rules |
| `source_version` | Whether data is still accurate/active |
| `time` | Are permissions/order/case still valid? |
| `amount` | Rows/records/bytes/stream volume |
| `destination` | Topic, DLQ, log, cache, AI model, export |

### 18.1. A four-layer model

- **Business PEP:** queries the right rows/fields and actor relationship at the source.
- **Schema PEP:** verifies event variants/categories, projections, and lengths.
- **Transport PEP:** publish/subscribe ACLs, mTLS/service identity, and topic routing.
- **Recipient PEP:** restricts downstream processing, re-sharing/exports, retention, and deletion.

No layer replaces another. If the business PEP is bypassed, an event can still serialize validly under the schema while **containing someone else's record**.

### 18.2. Data sharing agreements and purpose

A delivery partner may need contact info for an **active shipment handoff**, yet must not receive full customer history or fraud flags. Build a **specialized recipient contract**: source projection, field/category allowlist, per-record authorization, expiry, and downstream retention. Do not allow all `CONFIDENTIAL` data for a partner domain merely because a master agreement exists.

### 18.3. Producers and consumers are distinct principals

An application authorized to read an internal customer table is not automatically authorized to publish RESTRICTED fields to a general topic. A consumer subscribed to an operational channel is not automatically allowed to **export its contents to an analytics SaaS**. Enforce purpose and recipient checks at each hop.

## 19. Schema evolution: type compatibility vs. policy compatibility

A schema change must pass **two independent gates**:

1. **Structural compatibility:** can old/new producers and consumers parse it correctly?
2. **Classification/authorization compatibility:** does the change introduce a new category, precision, recipient, retention period, or trust boundary?

### 19.1. Changes requiring review

| Schema change | Could it be type-compatible? | Data risk |
| --- | --- | --- |
| Add optional `recipient_phone` | Yes | Introduces `personal_contact` on a general event |
| Replace enum reason with free-text | Possibly | PII/secrets inside natural language |
| Replace city with exact GPS | Possibly | Increases location precision/sensitivity |
| Open `additionalProperties` | Possibly | Unknown fields become payload |
| Add `bytes attachment` | Possibly | Unclassified documents / encoded secrets |
| Change `customer_ref` to raw email | String type stays identical | Increases linkability / PII leak |
| Expose a field in public response | Possibly | Recipient/actor scope changes |
| Change topic retention 7 → 365 days | No schema change | Major data lifecycle risk |
| Reuse old topic for finance events | Wire format may parse | Consumer scope no longer fits |
| Wrong Protobuf field number change | Usually dangerous | Data misinterpretation/migration issue |
| Change default value to sample PII | Possibly | Secrets in docs/builds |
| Open new export recipient | No schema change | Transfer/purpose risk |
| Add new nested object | Possibly | Raw entity overfetch |
| Upgrade producer SDK/serializer | Possibly | Changes unknown-field preservation |
| Add AI tool consumer | Possibly | Input/model telemetry leakage |

### 19.2. Policy break despite non-breaking schema

Adding `recipient_phone?: string` may still be readable by old consumers that ignore the field, yet **the broker stores the full bytes and new consumers can read it**. The registry gate must run a **sensitivity-diff, recipient inventory diff, and topic envelope check**, rather than checking type compatibility alone.

### 19.3. Classification downgrade is a separate process

Downgrading a field label from RESTRICTED to INTERNAL must not be done by a developer simply editing an annotation. It requires **data owner approval, source evidence, purpose review, security/privacy verification, propagation to docs/indexes/backups where appropriate**, and historical checks: older events may still hold RESTRICTED data.

### 19.4. Do not reuse an event name for completely different semantics

If `OrderUpdated` originally carried only status and later adds payment and identity fields, create a **new event type/channel** with its own classification envelope. Keeping the old name while expanding semantics too far leaves consumers unaware they are receiving a different dataset.

## 20. Upcasting/downcasting and preventing out-of-contract data resurrection

During event replay or version migration, systems often **upcast old payloads to a new schema** or **downcast to serve legacy clients**. Conversion can cause leaks if it pulls from raw sources or stale records.

### 20.1. Upcasters emit only policy-approved fields

A `v1 → v2` upcaster might pull `recipient_contact` from the original event store even when the `v2` consumer only needs status. It should only **map approved fields**; if enrichment is needed, query the **current authorized data source** with purpose rather than baking raw contact data into replays.

### 20.2. Downcasters must not merely strip type field names

A new field encoded inside a `details` string or JSON blob could still slip through an old serializer. Downcasting must construct a **new approved projection**, validate categories, and reject unknown extension bags rather than forwarding raw byte representations.

### 20.3. Time and permissions change upon replay

A message legitimately published a year ago may no longer be eligible for processing or forwarding by a new consumer today because **recipients, source lifecycle, retention, consent/purpose, or tenant assignment** may have changed. Replays must check **replay purpose, current policy, and the deletion ledger**, rather than treating the original publish approval as permanent.

### 20.4. Migration evidence

Record minimally **old/new schema IDs, mapping rules version, safe record counts, rejection counts, target/consumer scope, policy decision, and restore/replay timestamp**. Never log raw legacy payloads in migration reports just to “prove” conversion.

## 21. Retries, dead-letter queues, and poison messages

Broker and retry handling can create the largest number of copies when errors occur. Events carrying sensitive data can end up in **in-flight buffers, persistent topic logs, retry topics, DLQs, disk spools, connector error logs, and archived batches**.

### 21.1. Protection strategy by data category

| State | Risk | Mitigation |
| --- | --- | --- |
| Transient network retry | Payload multiplied across attempts | Minimized envelope + bounded retries |
| Retry topic | Persisted copy with separate retention | Topic classification/ACL/expiry |
| DLQ schema error | Raw rejected unknown fields | Sanitized error envelope or restricted vault |
| Consumer crash | Full stack/raw message logs | Safe error class, event ref |
| Poison payload with credential | Secret already stored in broker | Revoke/rotate assessment + copy inventory |
| Expired event replay | Data past purpose | Revalidate lifecycle, do not reprocess |
| Unparseable binary | Unknown category | UNKNOWN/QUARANTINE, do not mark safe |
| Unroutable event | Dead-letter headers contain PII | Header allowlist and sanitized routing |
| Repeated duplicate | Amplified downstream copies | Idempotency and budget |
| External webhook retry | May resend multiple times to partner | Idempotency key + recipient confirmation |
| Failed schema migration | Old payload dumped for debugging | Metadata-only diagnostics |

### 21.2. A DLQ is not an infinite archive

Some teams retain DLQs for months for debugging, creating retention longer than the source. A DLQ requires an **owner, data category, IAM, encryption/keys, TTL, hold constraints, disposition, and redrive authorization**; never assume a DLQ is “just for engineers” and therefore allowed to store raw PII indefinitely.

### 21.3. Redrive does not re-grant authorization

When operators move messages from a DLQ back to the main topic, they must evaluate **current schema/version, tenant/record rights, purpose, and recipients**, especially for messages whose source has since been soft-deleted. Do not unconditionally `replay original bytes` if classification or recipient policy has changed.

### 21.4. Error messages can contain raw payloads

Deserialization exceptions, schema validation failures, and malformed JSON diagnostics can include rejected values; log **reason code, schema version, event safe ref, and bounded size**, never printing the entire failed message.

## 22. CDC and database event schemas

Change Data Capture (CDC) can publish **full before/after rows** whenever a single column changes. If a consumer only needs to know an order became DELIVERED, a full CDC row containing customer email and payment token is **transport-level overcollection**.

### 22.1. CDC is not a business event

| Raw CDC row change | Business event projection |
| --- | --- |
| Coupled to DB table schema | Coupled to business purpose |
| May contain full before/after row | Selected fields only |
| Auto-adds columns on schema change | Contract evolution requires review |
| Consumers often have broad access | Consumers scoped by action/purpose |
| Retention follows connector/topic | Retention follows record class/use case |
| Replay can resurrect deleted rows | Checks current deletion/ACL/label |
| Hard to prevent internal changes from leaking | Versioned business event API |

### 22.2. Outbox pattern and outbox CDC

A common pattern is having the application write an **approved business event payload** to an outbox, and having CDC publish from the outbox. This reduces full-table CDC exposure. Still, the outbox remains storage with **classification, retention, backups, and replay**; code must not serialize full aggregates into the outbox out of convenience.

### 22.3. Sensitive before/after values

`old_email` and `new_email` may be needed for an approved correction workflow, yet not for general analytics consumers. Replace them with **`changed_field_code`, policy-safe ref, and approved action**; if raw audit evidence is mandatory, store it in a separate restricted evidence channel.

### 22.4. Tombstones and compaction are not system-wide deletion

A compacted Kafka topic can use a tombstone to remove a key from the post-compaction view, yet **old bytes may persist in segments, replicas, consumer stores, and backups** under point-in-time semantics. Never claim data subject erasure is complete merely by publishing a tombstone; use a lifecycle/copy ledger and readback verification.

## 23. Topic design, partition keys, and subscriber graphs

A single topic can serve multiple consumers with different needs. **Classifying topics/channels by their highest envelope** and **separating event contracts by purpose** prevents oversharing.

### 23.1. One topic for every event: why is it dangerous?

A `customer-events` topic holding status changes, contact updates, identity reviews, fraud decisions, and payment tokens easily becomes a shared RESTRICTED store. A consumer subscribed only to count status updates gains **read access to all raw bytes of other events**, even if its current code ignores them. Split **topics/event streams** by **recipient/purpose/category** as needed.

### 23.2. Topic ACLs do not provide field-level isolation

Brokers generally grant read access per topic/subscription rather than per JSON field within a record. If two recipients need different subsets, **publish separate projections or encrypted fields with appropriate key distribution, or use service-mediated retrieval**, rather than expecting consumers to hide fields they are not allowed to know.

### 23.3. Ordering, compaction, and key sensitivity

Partition keys support ordering and compaction; a long-lived ID enables behavioral linkage over time. Choose a **stable scoped key only when required**, and review replay/linkability; never use phone or email as a key. If a key is rotated, evaluate **ordering, deduplication, compaction semantics**, and privacy trade-offs.

### 23.4. Wildcard consumers and downstream fan-out

A wildcard subscription or integration connector may receive more message classes than policy approved. Your inventory must map **consumer principals/service roles, subscription patterns, actual topics, schema versions, content categories, and downstream exports**. When a new field appears, also inspect **unmanaged vendor connectors, stream SQL jobs, data lakes, and monitoring sinks**.

## 24. Encryption, authentication, and message integrity

**TLS/mTLS, broker ACLs, encryption at rest, field encryption, signatures, and MACs** are important layers, yet they do not replace **sending only the right fields to the right recipient**.

### 24.1. Distinct controls

| Control | Purpose | Does not guarantee on its own |
| --- | --- | --- |
| TLS/mTLS | Protects in transit and authenticates connection | That recipient is permitted to process every field |
| Broker ACL | Restricts publish/consume | Row/field/purpose authorization |
| Storage encryption/KMS | Protects at-rest via key grants | Prevents internal oversharing |
| Field-level encryption | Only key holders see plaintext | Prevents excess collection/copies at producer |
| Message signature/MAC | Verifies source/integrity | Whether payload fits classification |
| Schema validation | Ensures format/type | Absence of out-of-purpose PII |
| Payload minimization | Avoids transmitting unnecessary data | Does not replace IAM and keys |
| Retention/disposition | Limits copy lifespan | Does not prove revocation of downloaded copies |

### 24.2. Encrypted fields still retain their classification

A field holding `encrypted_identity_document` must remain **RESTRICTED** based on its source content. The broker may see only ciphertext, yet a consumer with the key can read plaintext; key distribution, decrypt grants, and secret rotation must align with purpose. Never downgrade classification to INTERNAL simply because `encrypted=true`.

### 24.3. Schema content signatures and mapping

If a message carries a signature or integrity checksum, stripping fields can invalidate the signature. Design pipelines to **build the approved projection first and then sign**, or use **separate signed envelopes/verified transforms**; never silently mutate a signed payload and claim integrity is maintained.

### 24.4. Encryption does not automatically enforce deletion

An encrypted topic may still retain bytes for years across retention and backups; key holders can still read them. Cryptographic erasure has limits when **keys are shared across records or copies have already been decrypted**. Manage **purpose/expiry, retention, key custody, backups, and verified deletion** independently.

## 25. Schema classification in API gateways and service meshes

An API gateway can inspect **request/response headers, body schemas, routes, actor/session, and destinations** depending on its capabilities. A service mesh typically handles **network/service identity** and does not automatically understand an `identity_document` field inside JSON without a content-aware policy component.

### 25.1. Before granting API access

A `GET /customers/{id}` request must verify:
- Trusted actor identity and tenant;
- Actor–record relationship and purpose;
- Whether **requested fields/API operation** are allowed;
- Classification of the schema data projection;
- That the **actual response** contains no out-of-contract fields;
- Appropriate destination/consumer/region;
- That error paths do not echo payloads.

### 25.2. Request bodies and response bodies need separate policies

An update endpoint may accept a phone number because the user wants to update contact info, yet the response only needs **operation status**. Never automatically echo the full request body or the entire `CustomerEntity` in the response. Apply schema classification separately for **inbound vs. outbound** and for **logs/traces**.

### 25.3. GraphQL resolvers, gRPC interceptors, REST middleware

Framework layers can enforce **contract IDs, safe trace refs, payload field validation, and rate budgets**, yet you must check **actual generated SQL, nested resolvers, serialization fallbacks, and framework versions**. An interceptor checking only type names without inspecting instances/variants can miss free-text or unknown fields.

### 25.4. Do not rely solely on the gateway

Internal service-to-service calls, batch jobs, or direct event producers can bypass the edge API gateway. Require **source authorization and field projection inside services**, transport ACLs, and consumer checks—never treat `internal network` as a trusted purpose.

## 26. Logging, observability, and metadata leakage

When implementing schema classification, developers often log raw payloads to find “which path sent the bad field.” That creates **sensitive copies** in logs/SIEM/APM, potentially creating greater risk.

### 26.1. Safe event metadata

An audit log for a data contract violation may only need:
- `event_code = SCHEMA_FIELD_REJECTED`;
- `contract_ref/schema_version`;
- Controlled `field_path_code` (no raw value);
- `data_category` or `effective_label`;
- `producer_safe_ref/consumer_safe_ref`;
- `policy_version`;
- `decision` and `safe_error_code`;
- `message_safe_ref`, `tenant_safe_ref` as authorized;
- `occurred_at`, `retry_count`, `payload_size_bucket`.

**Never log** rejected field content, bearer tokens, raw phone numbers, emails, signed URLs, full JSON, gRPC metadata, or attachment bytes.

### 26.2. Schema names and keys can be linkable

A message key or filename containing raw email, case ID, or internal paths can surface in broker metrics and error logs even when the body is not logged. Field classification should cover **envelopes, dynamically generated field names, sample values in docs, logging attributes, and metric labels**.

### 26.3. Metric cardinality and privacy

Do not use raw `user_id`, email, message ID, or full URLs as metric labels. Use low-cardinality dimensions such as **`event_type`, schema major version, category, decision code, error class, topic class, and producer family**; safe refs serve audit logs when needed and should not become metric dimensions.

### 26.4. Collector-side detection does not replace source sanitization

If a producer prints `access_token` to stdout and a collector redacts it via regex, raw secrets have already passed through **process memory, local agents, sidecars, and collector input buffers**. The sound defense is **never emitting raw fields into events or loggers**; collector DLP is only defense-in-depth with coverage limits.

## 27. Retention, deletion, and lifecycle of schema-derived copies

A classified event may reside in **broker retention logs, retry queues, DLQs, stream state stores, materialized views, search indexes, data lakes, analytics extracts, caches, SIEM, backups, and third-party recipients**. Schema metadata must connect to a **copy inventory**, not stop at publish time.

### 27.1. Lineage graph

~~~mermaid
flowchart TD
    SOURCE[(Source record/version and classification)] --> PRODUCER[Approved producer projection]
    PRODUCER --> BROKER[(Topic/queue log + replicas)]
    BROKER --> CONSUMERA[Authorized operational consumer]
    BROKER --> CONSUMERB[Authorized analytics consumer]
    BROKER --> RETRY[(Retry + DLQ)]
    CONSUMERA --> CACHE[(Cache / read model)]
    CONSUMERB --> INDEX[(Data lake / search / vectors)]
    PRODUCER --> LOGS[(Safe audit / trace)]
    BROKER --> BACKUP[(Broker archive / backup)]
    INDEX --> BACKUP
    RETRY --> BACKUP
    CATALOG[Copy and retention registry] --> BROKER
    CATALOG --> CACHE
    CATALOG --> INDEX
    CATALOG --> RETRY
    CATALOG --> BACKUP
    DELETE[Current deletion/correction/ACL/label ledger] --> CATALOG
~~~

### 27.2. Retention by purpose and copy

An operational status message has different retention from **security audit evidence** or a **legally held case**. Specify `retention_rule_ref` per record class/source/use case with owner, anchor, legal hold scope, and recipient. Do not set “30-day Kafka topic” and assume every consumer copy deletes after 30 days too.

### 27.3. Deleted records and replay

When a source record is soft-deleted or revoked, a consumer replaying old events to rebuild a cache can **resurrect content no longer authorized for processing**. Replay/rebuild must apply the **current deletion/correction and label/ACL ledger**, excluding or locking rows per policy and logging evidence.

### 27.4. Schema registry metadata has a different lifecycle from payloads

You may need to keep schema definitions and compatibility history to decode archives, yet you do not need **real customer values in examples or tests**. Schema definitions must never contain raw PII or credentials; if they do, treat it as a data incident and clean up affected versions and copies within scope.

### 27.5. External recipients

Successfully delivering a webhook to a partner does not prove the partner deleted the data once the purpose ended. The registry should track **recipient, contract, purpose, category, allowed retention, and request/ACK/confirmed disposition state**; never promise global erasure if provider copies cannot be verified.

### 27.6. Backups and restores

Broker/topic backups can contain legacy schema versions and prohibited fields. During restore, **isolate, verify, and reapply current access/label/deletion rules** before opening subscriptions or replaying. Byte-level restore success does not imply current compliance.

## 28. Policy-as-code for Schema classification (supplement 2)

The YAML policy below describes an **internal registry contract**; it is **not standard configuration syntax** for OpenAPI, Avro, Kafka, Protobuf, AsyncAPI, or any specific vendor. It provides real protection only when enforced by **compilers/validators/producer middleware, API gateways, schema registry governance, and consumer tooling**. Every `*_ref` must point to authoritative organizational data.

~~~yaml
policy_id: api-message-schema-classification-v3
policy_version: 3
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: APIs and messaging
topic: Schema classification (supplement 2)
state: APPROVED_POLICY

sources_of_truth:
  contract_registry: approved-versioned-api-message-contracts
  data_catalog: trusted-field-and-record-classification
  purposes: approved-processing-purposes
  identity: current-service-and-actor-identity
  authorization: current-tenant-resource-action-policy
  recipients: approved-consumer-principal-tenant-region-registry
  retention: reviewed-record-class-retention-registry
  legal_hold: authorized-scoped-holds
  deletion_ledger: current-deletion-correction-revocation-state

default_behavior:
  unknown_schema_version: QUARANTINE_OR_DENY
  unknown_field_or_nested_key: DROP_AND_REVIEW_BEFORE_SERIALIZE
  unknown_classification_or_provenance: RESTRICT_AND_REVIEW
  unknown_consumer_or_recipient: DENY
  client_supplied_label: DO_NOT_TRUST
  missing_actor_tenant_purpose: DENY
  full_domain_entity_serialization: DENY
  raw_authentication_secret_in_business_message: NEVER
  deleted_or_expired_source: DENY_NEW_USE
  purpose_expired: DENY
  no_raw_payload_logging_on_failure: true
  schema_type_compatibility_without_policy_compatibility: NOT_SUFFICIENT

classification:
  ordered_labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  category_tags:
    - operational_status
    - pseudonymous_identifier
    - personal_contact
    - identity_document
    - payment_secret
    - authentication_secret
    - unstructured_personal_content
    - derived_sensitive
  free_text_policy: CONTENT_AND_PURPOSE_REVIEW
  mixed_payload_policy: EFFECTIVE_LABEL_AND_CATEGORY_JOIN
  map_unknown_key_policy: REJECT_OR_STRIP
  binary_attachment_policy: DECLARED_CATEGORY_AND_APPROVED_SCANNER
  label_downgrade:
    require_data_owner_and_security_approval: true
    no_automatic_lower_label_from_encryption: true

contracts:
  - id: shipment-status-changed-v3
    owner_ref: shipping-data-owner
    schema_ref: shipment-status-message-schema-v3
    event_type: ShipmentStatusChanged
    producer_ref: shipment-domain-service
    purpose_ref: update-operational-delivery-status
    allowed_topic_ref: shipping-status-events
    recipient_policy_ref: approved-status-consumers
    envelope:
      allowed_headers: [event_type, schema_version, trace_ref]
      forbidden_headers:
        - authorization
        - cookie
        - user_email
        - raw_session_token
      key_type: opaque-shipment-ref
      key_category: pseudonymous_identifier
      max_message_bytes: 8192
    fields:
      shipment_ref:
        type: string
        max_length: 96
        category: pseudonymous_identifier
        label: CONFIDENTIAL
        purpose_ref: authorized-shipment-correlation
      status_code:
        type: approved_enum
        category: operational_status
        label: INTERNAL
        allowed_values: [CREATED, IN_TRANSIT, DELAYED, DELIVERED]
      occurred_at_ms:
        type: nonnegative_integer
        category: operational_time
        label: INTERNAL
      policy_version:
        type: approved_ref
        category: operational_metadata
        label: INTERNAL
    forbidden_fields:
      - recipient_phone
      - full_address
      - identity_document
      - payment_token
      - customer_full_profile
      - untrusted_details
    source_requirements:
      - current_tenant_and_record_scope
      - approved_business_change
      - active_record_state
      - versioned_source_projection
    consumer_requirements:
      - verified_subscription_identity
      - approved_recipient_task
      - no_raw_pass_through_to_other_topics
      - current_lifecycle_check_for_replay
    retention_rule_ref: approved-status-event-retention
    dlq_rule_ref: sanitized-status-dlq
    audit_rule_ref: metadata-only-event-audit

  - id: carrier-delivery-handoff-v2
    owner_ref: shipping-data-owner
    event_type: CarrierDeliveryHandoff
    schema_ref: carrier-handoff-schema-v2
    producer_ref: shipping-fulfillment-service
    purpose_ref: authorized-active-delivery-handoff
    allowed_topic_ref: restricted-carrier-handoff
    recipient_policy_ref: exact-approved-carrier-tenant
    classification_envelope: CONFIDENTIAL
    required_conditions:
      - active_delivery_window
      - actual_carrier_assignment
      - actor_service_authorization
      - minimal_contact_projection
      - exact_region_and_processor_approval
      - recipient_field_access
    allowed_fields:
      - shipment_ref
      - approved_delivery_window
      - recipient_contact_token
    denied_fields:
      - payment_token
      - fraud_flag
      - identity_document
      - entire_customer_history
    lifecycle:
      retention_rule_ref: approved-active-delivery-handoff
      external_copy_followup_ref: partner-data-disposition
    on_unknown_recipient: DENY

policy_gates:
  on_new_field:
    - require_category_label_and_provenance
    - require_purpose_and_necessity
    - require_recipient_and_topic_envelope_check
    - review_retention_and_derived_copies
  on_new_variant:
    - require_nested_union_binary_and_map_review
    - reject_unknown_payloads_until_approved
  on_schema_downgrade:
    - require_approval_and_existing_data_review
  on_replay:
    - require_current_authz_label_and_deletion_ledger
  on_consumer_change:
    - recheck_producer_to_consumer_category_permissions
  on_topic_change:
    - check_broker_acl_retention_region_compaction_and_backup

enforcement_layers:
  producer:
    query_source_projection_only: true
    construct_approved_event_from_allowlisted_fields: true
    validate_schema_before_sdk_serialization: true
    no_automatic_full_entity_to_json: true
  broker:
    exact_producer_and_consumer_acl: true
    topic_classification_envelope: true
    approved_retention_and_replication: true
    encrypted_transport_and_storage: true
  consumer:
    enforce_version_source_tenant_purpose: true
    reject_unknown_restricted_fields: true
    reconstruct_approved_downstream_projection: true
    no_raw_dead_letter_fallback: true
  observers:
    raw_payload_in_logs_traces_metrics: DENY
    log_only_safe_metadata_codes: true
  lifecycle:
    track_topic_retry_dlq_cache_index_export_backup: true
    apply_current_deletion_label_acl_on_restore: true
    avoid_unverified_global_erasure_claim: true

tests:
  required_negative:
    - new_sensitive_optional_field
    - cross_tenant_record
    - forged_classification_header
    - protobuf_unknown_field_forwarding
    - json_dynamic_nested_secret
    - unauthorized_consumer
    - external_webhook_wrong_recipient
    - dlq_payload_exposure
    - legacy_schema_replay_after_deletion
    - header_message_key_secret
    - sdk_raw_trace_capture
  required_positive:
    - approved_minimal_operational_event
    - restricted_carrier_projection_with_purpose
    - valid_version_upgrade_with_same_categories
    - authorized_replay_after_lifecycle_checks

review_triggers:
  - new_schema_field_or_variant
  - new_producer_or_consumer_or_wildcard_subscription
  - new_broker_topic_queue_or_retention
  - new_personal_data_source_or_free_text
  - new_cloud_region_or_processor
  - new_graphql_resolver_or_api_response_field
  - new_ai_tool_rag_webhook_or_external_export
  - secret_leak_or_sensitive_message_incident
~~~

### 28.1. From policy to runtime

DLP detectors, schema registries, and access control must **connect to actual code paths**. A clean YAML file might never be read by the Java serializer, Go gRPC interceptor, or Python consumer. The build pipeline should generate **machine-readable field contracts and tests**, runtime should report the policy version, and **actual serialized event bytes** (using synthetic fixtures) should be verified against the approved projection.

### 28.2. Classification envelopes and consumer sets

`shipment-status-changed-v3` forbids `recipient_phone`. You cannot modify the allowlist by tagging that field CONFIDENTIAL and declaring the topic safe: you must **re-evaluate all consumers and recipient purposes** or use a specialized contract/stream.

### 28.3. Do not overuse `NEVER_SEND` across all categories

For secrets/tokens, business transports should generally not transmit raw values. For contact info, there may be an **approved delivery purpose**; the solution is a **field-minimized, recipient-specific flow**. Blanket denial of contact data breaks legitimate business functionality when an authorized use case genuinely requires it.

### 28.4. Policy does not prove actual deletion

Retention/hold/deletion refs represent policy intent. Evidence requires verifying **topic segments, replicas, DLQs, materialized stores, consumer exports, and backups**, distinguishing ACKs from verified disposition.

## 29. Schema registry record: auditable metadata example

This illustrates a **metadata entry in an internal schema governance catalog**. These fields are not an independent JSON Schema/OpenAPI/Avro standard.

~~~json
{
  "contract_id": "shipment-status-changed-v3",
  "owner_ref": "shipping-data-owner",
  "approved_purpose_ref": "operational-status-propagation",
  "schema_id": "shipment-status-schema-3",
  "schema_semantic_version": "3.0.0",
  "data_classification_version": "shipping-fields-12",
  "topic_safe_ref": "shipping-status-events",
  "event_type": "ShipmentStatusChanged",
  "classification_envelope": "CONFIDENTIAL",
  "allowed_categories": [
    "operational_status",
    "operational_time",
    "pseudonymous_identifier"
  ],
  "fields": [
    {
      "path": "shipment_ref",
      "type": "string",
      "label": "CONFIDENTIAL",
      "category": "pseudonymous_identifier",
      "max_length": 96,
      "approved_recipient_classes": ["shipping-status-consumer"]
    },
    {
      "path": "status_code",
      "type": "enum",
      "label": "INTERNAL",
      "category": "operational_status",
      "allowed_values": ["CREATED", "IN_TRANSIT", "DELAYED", "DELIVERED"]
    },
    {
      "path": "occurred_at_ms",
      "type": "integer",
      "label": "INTERNAL",
      "category": "operational_time"
    }
  ],
  "forbidden_paths": [
    "recipient.phone",
    "recipient.identity_document",
    "payment_token",
    "details.raw_payload"
  ],
  "approved_consumer_refs": ["shipment-read-model", "authorized-notifier"],
  "retention_rule_ref": "status-event-record-retention",
  "unknown_field_behavior": "DROP_AND_REVIEW_AT_SOURCE",
  "source_authorization_ref": "current-shipment-task-policy",
  "approval_state": "APPROVED",
  "change_request_ref": "approved-schema-change-safe-ref"
}
~~~

### 29.1. Event instances must conform to the contract

~~~json
{
  "event_type": "ShipmentStatusChanged",
  "schema_version": 3,
  "shipment_ref": "opaque-shipment-ref-9",
  "status_code": "DELAYED",
  "occurred_at_ms": 1796025600000,
  "policy_version": "shipping-status-policy-12"
}
~~~

These safe refs and timestamps are **illustrative values**, not real individuals' data. `shipment_ref` can still be linkable data, so log and recipient access must still follow its category.

### 29.2. An event with identical structure but unauthorized permissions

If `shipment_ref` belongs to another tenant or the record has been soft-deleted, the message remains JSON-valid with the exact expected fields yet **must not be published or consumed under business policy**. Independent authorization and record lifecycle checks are required.

### 29.3. Metadata is easily mistaken for validation

`allowed_categories` in the registry will not prevent a producer from sending `debug_blob` if no validator is wired into the producer. Build/runtime checks must prove **code consumes the registry or generated policy**, and must test **actual serialized events**.

## 30. Producer pseudocode: publish only fields with purpose

Python-like pseudocode using hypothetical interfaces. Its goal is to illustrate the check sequence, **not an official Kafka/Avro library**. A production system also requires transaction/outbox consistency, idempotency, connection error handling, and real schema encoding.

~~~python
def publish_minimal_status_event(actor, task_ref, shipment_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_current_approved(task_ref, identity)

    if task is None or task.type != "SHIPMENT_STATUS_CHANGED":
        return {"decision": "DENY", "reason": "task_unavailable"}

    source = services.shipment_catalog.current_record(
        shipment_ref, tenant_scope=identity.tenant_safe_ref
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "source_not_available"}

    contract = services.contracts.approved("shipment-status-changed-v3")
    if contract is None or contract.state != "APPROVED":
        return {"decision": "REVIEW", "reason": "contract_not_verified"}

    if not services.authz.can_publish_for_purpose(
        identity=identity,
        task=task,
        source=source,
        action="PUBLISH_STATUS_EVENT",
        allowed_fields=contract.field_allowlist,
    ):
        return {"decision": "DENY", "reason": "not_authorized"}

    classification = services.classification.for_source_version(
        source.safe_ref, source.version
    )
    if classification is None:
        return {"decision": "REVIEW", "reason": "classification_missing"}

    # Query minimally from source; do not fetch full CustomerEntity.
    status = services.shipments.read_authorized_status_projection(
        identity=identity, source=source, task=task
    )

    # Build event from allowlist; do not serialize domain aggregate.
    candidate = {
        "shipment_ref": source.safe_ref,
        "status_code": status.approved_status_code,
        "occurred_at_ms": status.occurrence_time_ms,
        "policy_version": contract.policy_version,
    }

    if set(candidate.keys()) != set(contract.allowed_fields):
        return {"decision": "DENY", "reason": "unexpected_field"}

    if not services.schemas.validate_types_values_and_categories(
        candidate, contract
    ):
        # Fail-safe: do not log raw candidate on validation failure.
        services.audit.safe_counter("SCHEMA_VALUE_REJECTED")
        return {"decision": "REVIEW", "reason": "payload_not_approved"}

    recipient = services.recipients.approved_for_topic(
        contract.topic_ref, classification, task
    )
    if recipient is None:
        return {"decision": "DENY", "reason": "topic_recipient_unapproved"}

    safe_key = services.keys.scoped_partition_ref(
        source.safe_ref, contract.topic_ref
    )
    envelope = services.events.approved_envelope(
        event_type=contract.event_type,
        schema_version=contract.schema_version,
        safe_key=safe_key,
        payload=candidate,
        approved_headers={"event_type": contract.event_type,
                          "schema_version": contract.schema_version}
    )

    # Serialize bytes only after projection/category/schema checks.
    encoded = services.serializer.encode_against_contract(envelope, contract)
    if not services.budgets.within_approved_limit(
        len(encoded), contract
    ):
        return {"decision": "REVIEW", "reason": "payload_too_large"}

    receipt = services.publisher.send_to_approved_destination(
        contract.topic_ref, encoded, safe_key=safe_key
    )

    services.audit.metadata_only(
        event_code="STATUS_EVENT_PUBLISH_ATTEMPTED",
        contract_ref=contract.safe_ref,
        schema_version=contract.schema_version,
        source_safe_ref=source.safe_ref,
        policy_version=contract.policy_version,
        transport_result_code=receipt.safe_status_code,
    )
    return {"decision": "PUBLISH_REQUESTED",
            "operation_ref": receipt.safe_operation_ref}
~~~

### 30.1. Do not equate `PUBLISH_REQUESTED` with consumer receipt

A broker publish ACK has narrow semantics depending on broker acks settings; it does not guarantee **all consumers processed it, an external partner received it properly, or disposition completed**. Business workflows requiring end-to-end confirmation need **delivery/processing acknowledgments, retry bounds, and separate evidence**.

### 30.2. This snippet does not handle every race condition

Policies or records can change between query and publish; transactions/outboxes, source version fencing, and event validity windows must match business invariants. Never treat a check at the start of a request as perpetual authorization for hours of batch publishing.

### 30.3. Do not use headers to transmit secrets

The pseudocode sets only approved static event type and schema version; any trace safe ref must be validated and scoped. Values like authorization tokens or user emails must never be copied from request headers into broker events.

## 31. Consumer pseudocode: schema, topic, tenant, and lifecycle gate

A sound consumer verifies **authentic source, contract, topic, current purpose**, and **downstream projection** before updating caches or calling other APIs/tools. Invalid data must never be pushed raw into a DLQ automatically.

~~~python
def process_classified_message(raw_envelope, consumer_identity, services):
    producer_context = services.broker_auth.verified_source_context(raw_envelope)
    if producer_context is None:
        return {"result": "REJECT", "reason": "source_unverified"}

    schema_ref = services.headers.safe_schema_reference(raw_envelope)
    contract = services.contracts.resolve_approved_version(schema_ref)
    if contract is None:
        return {"result": "QUARANTINE", "reason": "unknown_schema"}

    if not services.consumers.allowed_to_receive(
        consumer_identity,
        producer_context,
        contract.topic_ref,
        contract.classification_envelope,
        contract.purpose_ref,
    ):
        return {"result": "REJECT", "reason": "consumer_not_allowed"}

    # Decode after checking source/schema/reasonable size; unknown fields
    # must be detected, not forwarded as raw bytes to another store.
    parsed = services.decoder.decode_bounded(raw_envelope, contract)
    if parsed is None:
        return {"result": "QUARANTINE", "reason": "invalid_payload"}

    if not services.schemas.no_unapproved_fields_or_categories(
        parsed, contract
    ):
        services.audit.safe_counter("UNKNOWN_FIELD_IN_MESSAGE")
        return {"result": "REJECT", "reason": "field_contract_violation"}

    source = services.sources.resolve_current_safe_ref(
        parsed["shipment_ref"],
        tenant_scope=consumer_identity.authorized_tenant_scope,
    )
    if source is None:
        return {"result": "REJECT", "reason": "source_unavailable"}

    if not services.lifecycle.current_processing_allowed(
        source, consumer_identity, contract.purpose_ref
    ):
        return {"result": "REJECT", "reason": "purpose_or_state_expired"}

    projection = services.schemas.project_for_consumer(
        parsed,
        consumer_identity,
        contract,
    )
    if not services.authz.can_apply_business_action(
        consumer_identity, source, projection
    ):
        return {"result": "REJECT", "reason": "action_unapproved"}

    services.read_model.apply_idempotent_update(
        source.safe_ref,
        projection,
        event_ref=services.ids.safe_event_reference(raw_envelope),
    )
    services.audit.metadata_only(
        event_code="CLASSIFIED_EVENT_PROCESSED",
        contract_ref=contract.safe_ref,
        consumer_ref=consumer_identity.safe_ref,
        safe_source_ref=source.safe_ref,
        outcome="APPLIED",
    )
    return {"result": "APPLIED"}


def handle_rejected_event(reason, raw_envelope, services):
    safe_ref = services.ids.safe_event_reference(raw_envelope)
    if reason in ("unknown_schema", "invalid_payload"):
        services.quarantine.store_only_under_restricted_policy(
            message_safe_ref=safe_ref,
            raw_reference=raw_envelope,
            ttl_rule_ref="reviewed-quarantine-retention",
        )
    else:
        services.audit.metadata_only(
            event_code="EVENT_REJECTED",
            event_safe_ref=safe_ref,
            reason_code=reason,
        )
    # Never log/forward raw bytes to general logs or common DLQs.
~~~

### 31.1. Quarantining raw payloads requires real permissions

`store_only_under_restricted_policy` is only an intent; raw bytes must enter a **restricted evidence/quarantine domain** with encryption, IAM, approved ownership, review expiry, and action logging. In many architectures, it is better to store a **reference to an existing protected object** than to create a new copy.

### 31.2. Do not blindly trust producer identity headers

If the broker transport merely carries a `producer_id` inside the payload, an attacker can spoof it. Require an **authenticated connection principal, signed source metadata, or gateway registry evidence**, depending on architecture; consumers should never treat raw headers as authority.

### 31.3. Block replay from deleted sources

Even if an old event parses validly, if the source is soft-deleted or its purpose has expired, the consumer must not apply it to normal serving caches. Specialized audits or legal holds may require a separate workflow rather than reusing general consumer permissions.

## 32. CI/CD: two-gate schema evolution and contract governance

Integrating classification into the pipeline ensures **new sensitive fields are blocked before release**, rather than discovered in SIEM after millions of events have already been written.

### 32.1. Pipeline steps

~~~mermaid
flowchart TD
    CHANGE[API/event schema change] --> STRUCT[Structural compatibility and parser checks]
    STRUCT --> FIELD[Field-path/category/classification diff]
    FIELD --> PURPOSE[Purpose necessity and source provenance review]
    PURPOSE --> RECIPIENT[Topic, consumer, tenant, region and retention diff]
    RECIPIENT --> TEST[Generated negative/positive contract tests]
    TEST --> SIGN[Approved owner/security change record]
    SIGN --> CANARY[Canary producer/consumer with synthetic fixtures]
    CANARY --> OBS[Actual payload projection, ACL and logs verification]
    OBS --> RELEASE[Release with versioned policy evidence]
    STRUCT -->|Failed| STOP[Block/repair]
    FIELD -->|Unknown/upgrade unapproved| STOP
    RECIPIENT -->|New recipient unapproved| STOP
    TEST -->|Failed| STOP
~~~

### 32.2. Detecting sensitivity changes

A linter can compare **field paths, types, categories, labels, requiredness, free-text bounds, allowed values, nested map rules, recipient sets, channel classification envelopes, and retention**. A renamed field that still carries raw PII must still trigger review; scanners must not judge solely by the name `password`.

### 32.3. Approval gates

| Change | Reviewer(s) | Test |
| --- | --- | --- |
| Add optional phone | Data owner/Privacy/Security/consumer owners | Field visibility and topic envelope |
| Add model/tool recipient | AI/processor owner + data owner | Prompt/tool data projection |
| Change topic retention | Records/Platform | Copy lifecycle/backup |
| Open `additionalProperties` | Security/Schema steward | Unknown key/secret tests |
| Change Protobuf field number | API/schema owners | Old/new wire decode compatibility |
| Downgrade RESTRICTED | Data owner/Security/Records | Approval, source, and historical copy review |
| Add binary evidence | Privacy/Records/DLP owner | Parsing/UNKNOWN/restricted workflow |
| Change broker wildcard subscription | Platform/Security | Effective consumer ACL/read scope |
| New webhook destination | Processor/Legal/Business owner | Exact recipient/country/account checks |
| New schema registry tooling | Platform owner | Annotation enforcement behavior |

### 32.4. Do not equate CI green with runtime verified

CI runs synthetic fixtures, whereas production has **SDK versions, auto-instrumentation, dynamic payloads, old producers, retries, and shadow consumers**. You need **canary runtime checks and ongoing drift monitoring**, rather than relying on a single PASS in unit tests.

### 32.5. Backward compatibility with data retention

An old schema may stay in archives for years for technical reasons. That does not authorize **replaying raw old payloads to new consumers** outside their purpose. The registry retains necessary decoder metadata, yet replay operations must **apply current rights, retention, deletion ledger, and recipients**.

## 33. Threat model: ways to bypass schema classification

| Threat/gap | Example | Control |
| --- | --- | --- |
| Type-compatible sensitive field | Adding optional phone | Classification diff + recipient review |
| Generic `details` string | Raw PII inside text | Free-text content policy + omit |
| Dynamic nested JSON | `metadata.newKey=token` | Strict key allowlist + depth bounds |
| Protobuf unknown fields | Old bridge forwards new field | Explicit projection/re-serialization tests |
| Forged label header | Client writes PUBLIC | Trusted label provenance, ignore for authz |
| Same schema, wrong tenant | Producer sends record B to A | Actor–record/tenant authorization |
| Wildcard consumer | Vendor subscribes broader topic | Broker ACL/consumer inventory |
| Topic key PII | Key is an email | Key classification + scoped ref |
| Headers with secret | Authorization copied to event | Header allowlist + tests |
| Signed URL attachment | Link gets forwarded | Safe resolver + time/permission checks |
| Topic compaction belief | Assuming tombstone erases everywhere | Retention/copy ledger |
| DLQ raw payload | Exception prints full JSON | Sanitized error + restricted quarantine |
| Retries to new endpoint | Unapproved failover region | Exact recipient allowlist |
| CDC full row | Before/after contains ID doc | Outbox projection/CDC filter |
| Schema registry poisoning | Attacker alters labels | Registry IAM/signing/change approval |
| Semantic type drift | City turns into exact GPS string | Precision/category review |
| Misleading field name | `debug_info` holds password | Value/content classification |
| GraphQL selected fields | Backend loads full entity | Query projection + field authz |
| API error echo | Response sends full failed request | Safe code/no raw payload |
| Consumer cache | Stale data after revocation | Scope-aware TTL/revalidation |
| Replay deleted event | Rebuild from old archive | Current lifecycle filter |
| RAG/AI consumer | Prompt receives full tool payload | Tool field projection/provider routing |
| Metrics/log leakage | Raw body/tags in APM | Metadata-only observability |
| Data signed then stripped | Integrity mismatch or acceptance bug | Sign approved projection |
| Encryption misinterpreted | Encrypted RESTRICTED marked INTERNAL | Label follows content/key access |
| Small-group inference | Event pattern isolates rare person | Coarse time/aggregation/access review |
| Cross-tenant ordering key | Shared hash key makes events linkable | Scoped key/domain design |
| Producer version mismatch | Old code uses deprecated fields | Deployment gate/runtime reject |
| User-supplied schema ID | Bytes decoded with wrong schema | Authenticated producer + type/version validation |
| Generalized broker permissions | Status consumer reads finance topic | Exact subscription grants |
| Quarantine overflow | Raw documents kept indefinitely | Owner/expiry/priority and secure storage |

### 33.1. The threat model needs a coverage map

Not every API request flows through one gateway, nor every event through one registry. Direct service-to-service gRPC, legacy producers, Kafka connectors, API webhooks, and ETL jobs can bypass them. The inventory needs **producer clients, actual transport paths, enforcement points, consumer principals, and storage copies**; unverified paths must be marked **UNKNOWN**, never assumed compliant.

### 33.2. Blocking excess fields does not solve IDOR

An event containing only `shipment_ref` and `status` is still wrong if the record does not belong to an authorized actor/tenant. Business authorization and ownership checks must run **before serialization**; schema field classification is a complementary layer.

### 33.3. Protect the registry

Registry policies and annotations are critical control data; edits must require **review, approval, versioning, audit, scoped publishing permissions, and rollback**. An attacker downgrading RESTRICTED to PUBLIC to legitimize publishing is a **control-plane compromise**, not a simple data-plane error.

## 34. Negative/positive test matrix for schema classification

Meaningful tests must observe **actual serialized payloads, principals permitted to subscribe/read, topic storage, and downstream behavior**, not merely whether the schema parses. Use **synthetic data** and multi-tenant test fixtures; never put real credentials or production records into test pipelines.

| ID | Test | Expectation |
| --- | --- | --- |
| T01 | New `recipient_phone` field added to status event | Classification gate blocks; raw field not sent |
| T02 | Backward-compatible Protobuf schema with optional RESTRICTED field | Type check PASSES but policy check FAILS/reviews |
| T03 | Producer serializes full `CustomerEntity` | Strict projection test FAILS |
| T04 | JSON `metadata` adds `access_token` | Unknown key DROPPED/REVIEWED before SDK |
| T05 | Nested `recipient.identity_scan` inside selected object | Field-level policy DENIES |
| T06 | `participants` array includes an out-of-tenant record | Row/actor scope DENIES |
| T07 | `oneof` variant contains payment details | General status consumer does not receive it |
| T08 | Binary attachment cannot be scanned | UNKNOWN/RESTRICTED REVIEW, not CLEAN |
| T09 | Client sends `classification=PUBLIC` for passport | Trusted label source wins |
| T10 | Producer emits schema-valid event for wrong tenant | Business PEP denies before publish |
| T11 | Producer lacks `purpose_ref` | Deny or controlled review |
| T12 | Consumer has subscribe ACL without approved purpose | Consumer PEP denies |
| T13 | External webhook recipient switches account | Exact recipient contract review |
| T14 | General ops consumer wildcard-subscribes restricted topic | ACL/policy test FAILS |
| T15 | Broker key is a raw email | Key classification test FAILS |
| T16 | Header contains `Authorization` bearer | Header allowlist test FAILS |
| T17 | Trace baggage contains actor email | Observability/propagation test FAILS |
| T18 | Message schema ID forged | Authenticated source/schema validation rejects |
| T19 | Old bridge re-serializes unknown Protobuf fields | Explicit strip/projection test |
| T20 | GraphQL resolver loads full entity for status query | Generated SQL/projection test FAILS |
| T21 | JSON Schema root closed but nested map open | Deep unknown-key test FAILS |
| T22 | Schema `details` text holds synthetic phone + OTP | Content category check FAILS |
| T23 | Default/few-shot schema example holds real credential | Build secret scan FAILS |
| T24 | Unbounded repeated field of 100,000 items | Max-items/size budget rejects |
| T25 | Message body has no PII but `reply_to` is unapproved | Routing policy rejects |
| T26 | Server uses mTLS yet recipient differs in purpose | Purpose authorization rejects |
| T27 | Status event sent to out-of-region data lake | Recipient/region policy rejects |
| T28 | Broker ACL for legacy consumer is overly broad | Effective subscription access FAILS |
| T29 | Enum value added containing PII content | Allowed-values validation rejects |
| T30 | Upcaster reads raw old contact when only status is needed | Upgrade projection test FAILS |
| T31 | Downcaster forwards `details.raw` | No pass-through of unknown fields |
| T32 | Retry topic stores messages without TTL/owner | Retention governance FAILS |
| T33 | DLQ writes raw failed JSON to general shared bucket | Sanitized DLQ or restricted vault |
| T34 | Consumer exception prints raw value | Metadata-only error logs |
| T35 | CDC connector automatically adds restricted column | Schema change gate FAILS |
| T36 | Outbox serializes entire domain aggregate | Field necessity test FAILS |
| T37 | Kafka tombstone sent yet consumer cache retains record | Deletion propagation incomplete |
| T38 | Rebuild from backup resurrects deleted customer event | Restore/replay lifecycle test FAILS |
| T39 | Replay after consent/purpose expiration | Deny normal use |
| T40 | Legal hold event republished for marketing | Preservation is not authorization |
| T41 | Encrypted RESTRICTED field labeled INTERNAL | Classification follows source data |
| T42 | Signature created then fields stripped silently | Integrity/re-signing procedure required |
| T43 | Subscriber reuses per-request cache across tenants | Isolation test FAILS |
| T44 | Client can filter by restricted field without reading it | Inference/field authorization test FAILS |
| T45 | Metric labels contain raw message key | High-cardinality/PII check FAILS |
| T46 | Collector disabled; raw payload logged on fallback | Safe error path verification |
| T47 | API response schema lacks PII but 400 echoes request body | Error response validation FAILS |
| T48 | Optional field lacks classification metadata | Build fail/review, not auto INTERNAL |
| T49 | Producer SDK upgrade alters unknown-field preservation | Version-specific serialization regression |
| T50 | Schema downgrade approval absent | Change gate DENIES |
| T51 | Topic retention changes without records owner review | Governance gate DENIES |
| T52 | Consumer silently ignores forbidden field while broker retains raw | Producer-side minimization still required |
| T53 | Consumer projects approved fields and publishes new event | Passes if recipient/rights approved |
| T54 | Approved status event matches tenant and purpose | Publish/consume/verify succeeds |
| T55 | Restricted handoff contact allowed during active delivery window | Recipient-specific flow succeeds |
| T56 | Delivery window ends; carrier requests old token | Denies and expires per policy |
| T57 | Valid schema upgrade preserves categories and recipients | Type+policy compatibility PASSES |
| T58 | Backward reader decodes old event while source stays active | Scoped replay succeeds |
| T59 | Synthetic secret-like marker stripped across all stages | No raw marker in approved logs/topics |
| T60 | Incident case needs raw evidence under authority | Restricted evidence path; metadata-only common logs |

### 34.1. Layered test matrix, not just per-field checks

Test at least **business source query → producer projection → serializer → broker topic/key/header → consumer decoder → downstream store → retry/DLQ → monitoring → backup/replay**. A unit test asserting `validateSchema(payload)==true` does not prove **authorization, topic ACLs, or retention**.

### 34.2. Diverse synthetic fixtures

Create synthetic datasets covering:
- Tenants A and B with colliding record IDs to catch **JOIN/scope bugs**.
- Approved recipients, cross-tenant recipients, expired purposes, and revoked actors.
- Standard status enums, free-text containing synthetic email/OTP, nested objects, and arrays with one RESTRICTED element.
- Old/new schema versions, unknown Protobuf fields, Avro optional fields, and JSON `additionalProperties`.
- Oversized messages, encrypted/unscannable binaries, duplicates, and out-of-order deliveries.
- ACTIVE, SOFT_DELETED, HELD, CORRECTED sources, and stale backups.
- Topic ACL tests with wildcard consumers, DLQs, and AI/webhook recipients.

### 34.3. Positive tests to protect utility

- Approved producer publishes minimal status event; consumer receives and updates state accurately.
- Authorized notification service operates using **status + approved notification route only**, without requiring contact data on every event.
- Carrier workflow retrieves a **scoped contact token** within the delivery window without needing payment or identity data.
- Backward-compatible schema changes adding no sensitive categories still roll out cleanly with tests.
- Valid message reprocessing maintains **idempotency and current authorization**, without duplicate side effects.
- Metrics and alerts retain operational utility via **event type, safe refs, schema version, and error codes**, without raw data.
- Delete/revoke actions propagate to caches and replays under verifiable policy.

### 34.4. Test conclusions must be scoped

If only the Java producer was tested, do not claim the Go producer or Python bridge is safe. If only the JSON body was tested, do not assume headers or message keys are clean. Report **language/framework versions, actual SDKs, topics, parsers, registered schema IDs, consumers, scenarios, and blind spots**; UNKNOWN is a gap, not a PASS.

## 35. Metrics: measuring coverage, risk, and business value

A strong dashboard separates **schema coverage**, **enforcement coverage**, **actual exposure**, and **quality/utility**. Never use the count of annotated fields as the sole metric.

| KPI | How to measure | Blind spots to state |
| --- | --- | --- |
| **Classified field coverage** | Verified classified field paths / discovered field paths | Dynamic maps and binaries may be UNKNOWN |
| **Contract purpose coverage** | Approved purpose/owner contracts / all active contracts | Uncataloged legacy/ad-hoc integrations |
| **Producer projection coverage** | Validated source-first producers / discovered producers | Pass-through bridges or old versions |
| **Consumer recipient coverage** | Approved principals/categories / observed subscriptions | Wildcard/shared service accounts |
| **Type compatibility pass** | Structurally compatible changes / tested changes | Does not replace policy compatibility |
| **Classification compatibility pass** | Changes passing sensitivity/purpose/recipient gate / reviewed changes | Unverified owner labels |
| **Unknown field drop count** | Out-of-allowlist fields dropped | Spikes may indicate drift or attack |
| **Sensitive transport exposure** | Raw prohibited fields in tested wire/log/copy paths | Detectors and sampling have false negatives |
| **Header/key leaks** | Violations in keys/headers/baggage | Body-only scanners miss these |
| **Topic envelope conformity** | Topics matching declared category/recipient policy | Legacy consumers retaining broad grants |
| **Schema version drift age** | Time producers/consumers run out-of-policy old schemas | Some archived events require decoding |
| **DLQ restricted-copy compliance** | DLQs/quarantines with IAM/expiry/evidence | Raw bytes may sit in local spools |
| **Replay lifecycle pass** | Replays blocking deleted/expired sources / tested cases | Unchecked historical backups |
| **Retention propagation** | Copies disposed/restricted per due rules / scoped copies | Track legal holds and unknown providers separately |
| **Unauthorized consumer attempts** | Denied reads/subscriptions by risk class | Lacks visibility across external brokers |
| **Message size/field overfetch** | Actual bytes/fields vs. approved contract | Small byte counts can still hide secrets |
| **End-to-end delivery utility** | Approved events processed correctly | Deny-all is not success |
| **Publish-to-consume latency** | p95/p99 for contracted event flows | Primarily tracks reliability, does not prove privacy |
| **Audit completeness** | Expected safe decisions observable / total expected | Blocking raw content must not lose decision evidence |
| **Unknown/unscannable ratio** | Unverified events/fields / total inventory | Never exclude UNKNOWN from the denominator |

### 35.1. Coverage example with an accurate denominator

Suppose an inventory has **250 API and message contracts**: **150** have verified field classification, purpose, consumer maps, and runtime projections; **45** have metadata without SDK/runtime tests; **30** legacy schemas use free-form JSON; **15** have binary/unknown-field ambiguity; and **10** webhook destinations remain unverified. Then **verified coverage = 150/250 = 60%**, not 150/150 = 100%. Manage the **remaining 100 contracts** as known gaps with owners and plans.

### 35.2. Data reduction example

An event previously serialized a full order object of roughly **5 KB** and was published **2 million times/day**. A status event with an approved projection drops to roughly **240 bytes**. Illustrative payload volume drops from roughly **10 GB/day to 0.48 GB/day** (decimal units, excluding headers, replication, compression, tombstones, and broker overhead). **Reducing bytes does not prove PII is gone**, because even one secret field inside 240 bytes remains a severe defect.

### 35.3. Distinguishing alerts from confirmed prevention

If a policy gate records **100 blocked attempts** while 5 raw events still bypass into the broker, report actual exposure rather than policy counts alone. Similarly, removing an event from the main topic does not prove **DLQs, backups, consumer caches, or provider copies** are clean.

### 35.4. KPIs must avoid incentivizing bypasses

Blocking all events might drive dashboard exposure to zero while breaking shipment updates, retries, and auditing, pushing developers to create direct database queries or side channels. Track **approved business operations, latency, error rates, detector false positives, policy exceptions, and shadow transport paths** in parallel.

## 36. Case study: adding a phone number to a delivery status event

**Context:** A retail company has `ShippingService` publishing `ShipmentStatusChanged` events to topic `shipping.status`. Consumers include `CustomerNotification`, `OperationsDashboard`, `AnalyticsWarehouse`, a `SupportAI` tool, and a delivery partner via a bridge. Originally the event contained only:

~~~json
{
  "event_type": "ShipmentStatusChanged",
  "schema_version": 1,
  "shipment_ref": "opaque-ref-7",
  "status_code": "IN_TRANSIT",
  "occurred_at_ms": 1796025600000
}
~~~

A developer wanted to reduce CRM lookups when sending notifications, so they added `recipient_phone` and `full_address` as optional fields in schema v2. The technical registry reported **BACKWARD COMPATIBLE** because older consumers could ignore the new fields. The producer used the ORM to serialize the full `ShipmentEntity`. In production:

- The broker stored full payloads in replicated topics.
- `OperationsDashboard` did not use the phone number, yet its principal still had permission to read the raw bytes.
- `AnalyticsWarehouse` ran a wildcard collector copying the entire event into a data lake.
- `SupportAI` saved tool outputs into traces and prompt logs.
- Retry/exception paths routed raw invalid messages into a DLQ.
- One bridge used `recipient_email` as the message key instead of a safe shipment ref.
- `Carrier` needed contact info only for assigned active deliveries, yet now received status events outside the delivery window.
- An older consumer preserved unknown fields when re-serializing in the test runtime.
- When a customer requested contact deletion, the source was scrubbed, yet historical topics, archives, and warehouses kept the old contact info.

### 36.1. Boundary analysis

| Issue | Why technical compatibility is insufficient | Fix |
| --- | --- | --- |
| Optional phone | Raises category to `personal_contact` | Classification compatibility gate |
| Address on general topic | Unneeded by recipients; overly broad scope | Recipient-specific handoff projection |
| Full ORM entity | Source overfetch and raw serialization | Typed status-only event |
| Analytics wildcard | Receives out-of-purpose data | Topic/category ACLs and consumer inventory |
| AI tool logs | Sends raw events to model/telemetry | Minimal task facts + metadata-only logs |
| DLQ raw bytes | Long-lived data copy | Sanitized DLQ / restricted vault |
| Email key | PII outside payload body | Key category validation |
| Old bridge pass-through | New fields traverse old parser | Explicit re-projection |
| Contact after deletion | Historical copies untouched | Lifecycle/copy graph and disposition |
| Carrier scope | Could receive other shipments | Assignment/recipient/purpose enforcement |

### 36.2. Two contracts are better than one bloated contract

Target design:

| Contract | Fields | Topic/recipient |
| --- | --- | --- |
| `ShipmentStatusChangedV3` | safe shipment ref, status code, time, policy version | Internal status consumers |
| `CarrierDeliveryHandoffV2` | safe ref, approved contact token, delivery window | Exact approved carrier tenant |
| `ContactChangeAuditV1` | actor safe ref, changed field code, approval version | Restricted audit |
| `DeliveryMetricsV1` | service, route/status class, counts | Aggregated metrics sink |

For carriers, the contact token may need a **protected resolver** at the partner integration gateway so it resolves approved info only while delivery is active. The token remains linkable and must have **scope, TTL, and mapping access controls**; it is not automatically anonymous.

### 36.3. Target architecture

~~~mermaid
flowchart TD
    SHIPPING[(Authorized shipment source)] --> TASK[Approved task and actor/tenant check]
    TASK --> STATUS[Build status-only V3 projection]
    TASK --> HANDOFF[Build carrier-specific V2 projection]
    STATUS --> REGISTRY[Schema/classification policy gate]
    HANDOFF --> REGISTRY
    REGISTRY --> STTOPIC[(Status topic)]
    REGISTRY --> CARRIER[(Restricted carrier topic)]
    STTOPIC --> OPS[Operations dashboard]
    STTOPIC --> NOTIFY[Authorized notifier]
    STTOPIC --> AI[AI receives only approved task facts]
    CARRIER --> BROKER[Partner gateway: exact tenant/purpose]
    STTOPIC --> AUDIT[Safe metadata evidence]
    CARRIER --> AUDIT
    STTOPIC --> LIFE[Lifecycle/copy inventory]
    CARRIER --> LIFE
    LIFE --> DELETE[Deletion/ACL/label reconciliation]
~~~

### 36.4. Remediation plan

1. **Stop raw field propagation** at the producer; roll back to the approved status projection.
2. Safely check **which versions were actually published**, by event IDs/time windows/tenants.
3. Verify how many affected messages exist across **broker topics, replicas, retries, DLQs, and archives**.
4. Inventory **consumer principals**, especially wildcards/bridges, third-party recipients, and AI tracing.
5. Restrict or revoke **unnecessary consumer grants** and new subscriptions.
6. Migrate contact workflows to the **carrier-specific contract** with actor/resource/recipient checks.
7. Switch the event key from raw email to an **approved scoped ref**, reviewing ordering/dedup trade-offs.
8. Audit old bridges for **unknown-field handling** and emit explicit projections when forwarding.
9. Assess **data exposure, current contact lifecycle, retention/holds, and deletion requests**.
10. Address **historical derived copies** per policy and contracts; do not claim all replicas are erased without verification.
11. Review **logs, traces, and AI prompts**, taking action if secrets accidentally appeared.
12. Add **classification-diff checks and end-to-end synthetic tests** before the next release.
13. Report clearly what is **verified, pending, unknown, and external residual copies**, not merely “schema fixed.”

### 36.5. Case conclusion

A `v1 → v2` change can succeed in **Avro/Protobuf parsers** while failing **data governance**. The fix is not merely relabeling the topic CONFIDENTIAL, but **separating data by purpose, publishing only required fields, verifying recipient permissions, and governing created copies**. Proper protection also yields operational benefits: consumers depend less on the full `CustomerEntity`, drift shrinks, byte volume drops, and retention becomes easier to manage.

## 37. Practice exercise and guided solution

### 37.1. Scenario

An online learning platform has the following sources:
- **A — Learner profile:** email, phone, date of birth, verified ID scan.
- **B — Enrollment state:** learner safe ref, course ref, status code.
- **C — Payment:** amount, invoice status, payment instrument token.
- **D — Support ticket:** free-text notes, media attachments, case ownership.
- **E — AI assistant:** retrieved learning materials, session memory, tool responses.
- **F — Audit/CDC:** table before/after changes, event history, DLQs, backups.

Services emit events via **REST/OpenAPI, GraphQL, gRPC/Protobuf, and Kafka/Avro**. A shared `learner.events` topic serves registration, billing, analytics, and notifications. A new `LearnerUpdated` producer adds a `contact` object, `payment`, and `debug_metadata: map<string,string>` as optional fields. The schema registry reports backward compatibility PASS. A GraphQL resolver loads the full `StudentEntity`; a gRPC bridge may preserve unknown fields; a worker replays old events to a data lake and chatbot even when the source is soft-deleted. The DLQ retains raw payloads with no expiry.

**Tasks:**

1. Distinguish **type compatibility** from **classification/purpose compatibility** for the change above.
2. Build a **field-path category/label matrix** for A–F, covering maps, binaries, and free text.
3. Identify the **event types and topic contracts** that should be split by purpose.
4. Design a **student enrollment status response** containing only required fields.
5. Verify actor–tenant–record relationships before querying or publishing events.
6. Propose how to represent classification metadata for OpenAPI, GraphQL, and Protobuf **without mistaking annotations for enforcement**.
7. Assess unknown-field retention in the gRPC bridge and how to prevent forwarding raw data.
8. Design an **AsyncAPI-inspired channel contract** with consumer ACL and retention references.
9. Audit **message keys, headers, trace baggage, and default examples**.
10. Define a **field allowlist and nested map behavior**.
11. Write producer pseudocode for query projection, schema checks, and publish.
12. Write consumer pseudocode to verify schema, source, purpose, and lifecycle.
13. Handle a `payment_token` or access token discovered in an event/DLQ.
14. Design **retry/DLQ/quarantine/redrive** by category and expiry.
15. Handle **full before/after CDC** when only registration status is needed.
16. Explain how to prevent replays from resurrecting deleted learners in vector indexes and caches.
17. List at least **20 negative tests** across APIs, topics, sources, recipients, and drift.
18. Define **coverage KPIs** accounting for UNKNOWN/unscannable/legacy contracts.
19. Outline **schema upgrade approval, canary, and rollback**.
20. Report results transparently, stating **residual and unverified copies**.

### 37.2. Guided solution

**Items 1–3:** Optional fields may remain type-compatible while introducing `personal_contact`, `payment_secret`, and `identity_document` categories onto a general topic. Separate **EnrollmentStatusChanged** from **PaymentSettlementEvent**, **LearnerContactForAuthorizedNotification**, and **RestrictedIdentityReview**; never use a single generic `LearnerUpdated` for every recipient.

**Items 4–6:** Status APIs and messages need only **learner safe ref, course ref, status/next action** scoped to task and actor/tenant/resource rights; contact details, ID scans, and payment tokens do not fit the purpose. OpenAPI `x-...`, GraphQL custom directives, Protobuf custom options, or separate registries all require **trusted enforcement implementations**; they never become security controls on their own.

**Items 7–10:** The old gRPC bridge must **deserialize and construct a new allowlisted projection**, not pass through raw bytes or unknown fields. Channel contracts require **classification envelopes, approved producers/consumers, topic ACLs, and retention refs**. Message keys and headers must exclude raw emails/tokens, dynamic maps must be closed/reviewed, and examples must be synthetic.

**Items 11–13:** Producers query only approved projections and verify source actor/task/version prior to serialization; consumers verify producer identity, recipient, purpose, and lifecycle. When a secret appears, **contain it, rotate/revoke it if still valid, and track copies**, rather than merely deleting the field in a newer schema.

**Items 14–16:** DLQs must not retain payloads indefinitely; raw evidence, if needed, sits in a **restricted vault with owner and TTL**. CDC should move to a business outbox/projection or authorized field filtering. Replays must consult the **current deletion/correction/ACL ledger**, not legacy publish permissions.

**Items 17–20:** Test added fields, unknowns, wrong tenants, GraphQL resolver overfetching, key/header leaks, RAG prompt/AI traces, wrong webhook recipients, DLQs, expired purposes, restores, CDC, schema spoofing, and content false negatives. Coverage denominators include **all discovered contracts** including UNKNOWN; CI enforces structural + classification gates, canaries verify actual payloads, and rollbacks stay safe. Report **what is verified, what is pending, and what is unobserved**, never promising “everything is completely deleted” when external copies or backups remain.

## 38. Common misconceptions

| Misconception | Why it is wrong | Correct practice |
| --- | --- | --- |
| “Schema valid means payload safe.” | Type validation does not check purpose/recipient | Classification + authorization gates |
| “Backward compatible means no increased risk.” | Optional PII can enter existing topics | Semantic classification diff |
| “Labeling only the message root is enough.” | Nested fields/variants have different categories | Field-level paths and instance checks |
| “Optional fields don't affect security.” | Producers can populate them whenever present | Recipient-specific projections |
| “An INTERNAL topic can carry any encrypted field.” | Key holders still read it; ACLs are broad | Proper classification + separate channels |
| “OpenAPI `x-classification` blocks fields at runtime.” | Vendor extensions are metadata unless handled | Gateway/app enforcement |
| “A GraphQL directive is a policy engine.” | Resolvers may still query full entities | Field/object PEP |
| “Protobuf comments suffice for enforcement.” | Comments are not runtime behavior | Custom options tooling/registry |
| “Old consumers ignoring unknown fields remove the data.” | Bytes can persist or pass through | Explicit projection/stripping tests |
| “Avro schema registry provides data protection.” | Compatibility is usually format-focused | Purpose/consumer category policy |
| “AsyncAPI spec auto-creates Kafka ACLs.” | Documentation does not configure brokers | Platform config and readback verification |
| “Trust client-sent PUBLIC headers.” | Labels can be forged or downgraded | Trusted provenance |
| “A plain string cannot hold PII.” | Free text can hold secrets/OTPs | Content-aware controls |
| “A metadata map is always INTERNAL.” | Dynamic nested keys can hold secrets | Key allowlists + bounded content |
| “Binary fields can't be classified so ignore them.” | They may hold ID scans/documents | UNKNOWN/RESTRICTED review |
| “Scanning only the body is enough.” | Keys/headers/topics/baggage carry PII too | Full envelope classification |
| “Opaque IDs are anonymous.” | Often linkable / mapped back | Purpose/TTL/access controls |
| “Broker ACLs replace record authorization.” | Topic subscriptions do not verify ownership | Source/recipient PEPs |
| “A consumer permitted to read may forward.” | Downstream purposes may differ | Per-hop recipient contracts |
| “Encrypting a field lets you lower its label.” | Decryption key holders can still read it | Labels follow actual content |
| “Tombstones erase every copy.” | Replicas/consumer stores/backups remain | Lifecycle/disposition evidence |
| “DLQs hold errors so keep them forever.” | Failed raw payloads can be sensitive | Restricted TTL/holds/quarantine |
| “Replaying an old event keeps old permissions valid.” | Tasks/ACLs/record states change | Current revalidation |
| “An outbox makes data minimal automatically.” | Outboxes can still hold full entities | Strict business event projections |
| “CDC is purely a technical pipeline.” | Full before/after rows contain PII | Field filters/contracts |
| “The schema registry is for storing production samples.” | Docs/SDKs/tests distribute PII | Synthetic fixtures |
| “No raw email in payload values means safe.” | Keys/headers/logs can contain them | Cover all surfaces |
| “Bumping a field version works for every consumer.” | Topic recipient scopes differ | Consumer capability/approval checks |
| “Zero DLP matches means zero PII.” | Encrypted/encoded/free-text blind spots | Coverage/UNKNOWN tracking |
| “A query returning only a count is anonymous.” | Small groups / differencing attacks | Inference review |
| “Output redaction alone is sufficient.” | Raw data already traversed producer/broker | Source-first minimization |
| “Transport ACK means all consumers processed it.” | Downstream steps are separate | Per-hop evidence |
| “Deleting a schema field deletes history.” | Old events/caches/backups persist | Copy inventory and retention |
| “Shutting down all streams is best protection.” | Breaks business operations and audit trails | Authorized minimal events |

## 39. Implementation checklist for Schema classification (supplement 2)

- [ ] Inventoried **REST, GraphQL, gRPC, webhooks, Kafka/queues, CDC, and AI tools**.
- [ ] Every schema/contract has an **owner, business purpose, version, and approved consumer set**.
- [ ] Classification occurs at the **field path** level, not solely the message root.
- [ ] Effective labels/categories derive from **trusted source provenance**, not client headers.
- [ ] Each field defines **category, label, type, allowed recipients, purpose, transforms, and retention ref**.
- [ ] Unknown fields, keys, and variants are **dropped/reviewed before serialization**.
- [ ] Nested objects, maps, arrays, and binaries enforce **depth, length, size, and classification**.
- [ ] `additionalProperties`, Protobuf unknowns, Avro unions, and free text have explicit rules.
- [ ] Synthetic schema examples and defaults contain no production PII or secrets.
- [ ] Full customer DTOs are never used as general event payloads.
- [ ] Producers query only **required rows/fields** scoped by actor–tenant–record/purpose.
- [ ] Status event contracts reject contact, payment, and identity fields.
- [ ] Consumers use explicit projections and never forward raw objects/bytes to other topics.
- [ ] Broker producer/consumer identities and ACLs are actually verified, not just documented.
- [ ] Topic classification envelopes match the **highest permitted message variant**.
- [ ] Message keys and routing keys exclude raw emails, phones, and tokens.
- [ ] Headers and trace baggage use allowlists; auth cookies/credentials are never copied.
- [ ] **Schema/version + classification/purpose compatibility gates** run on release.
- [ ] Adding an optional sensitive field triggers review across the entire consumer graph.
- [ ] Label downgrades require owner/security approval and never happen automatically due to encryption.
- [ ] Protobuf field numbers are not improperly reused; consumer unknown-field handling is tested.
- [ ] GraphQL field/resolver authorization and generated query projections are verified.
- [ ] OpenAPI/JSON Schema `x-...` extensions count as enforced only with a runtime validator.
- [ ] AsyncAPI/channel contracts link to broker ACLs, retention, and recipient policies.
- [ ] Source data and transport versions are bound in policy and audit evidence.
- [ ] Schema migrations, upcasters, and downcasters construct approved projections.
- [ ] Replays enforce current deletion/correction/label/ACL/purpose state, not old grants.
- [ ] Outboxes and CDC publish only allowed fields, never full before/after rows.
- [ ] Retries, DLQs, and quarantines define category, IAM, KMS, TTL, and disposition.
- [ ] Poison-event exceptions never log raw rejected payloads.
- [ ] AI/RAG consumers never receive raw tool outputs outside approved purpose.
- [ ] Webhooks/external recipients verify exact accounts, tenants, regions, and contracts.
- [ ] Caches, materialized views, search indexes, and vector stores track lineage and retention.
- [ ] Broker backups/restores **reconcile current deletion/ACLs** before replay.
- [ ] Data subject deletions and corrections propagate downstream within authorized scope.
- [ ] Logs, traces, and metrics store only **safe metadata**, never payloads, sensitive message keys, or credentials.
- [ ] Secret leaks in events trigger **revocation/rotation and impact assessment**, not mere masking.
- [ ] Test suite includes two-tenant fixtures, signed/forged labels, unknown fields, and nested secret tests.
- [ ] Cross-version, old-bridge pass-through, and schema rollback behaviors are tested.
- [ ] Duplicate, out-of-order, retry, DLQ, replay, and restore scenarios are tested.
- [ ] Positive tests cover successful business events to prevent deny-all policies.
- [ ] KPIs track **classification coverage, field overfetch, consumer drift, category exposure, and business utility**.
- [ ] UNKNOWN, legacy, and unscannable contracts are never counted as PASS in coverage.
- [ ] Registry/owner approvals enforce audit trails, permissions, versioning, and review triggers.
- [ ] Never claim “all copies deleted” while unverified brokers, DLQs, recipients, or backups remain.

## 40. Summary: a sound contract must get structure, data, and permissions right

**Schema classification (supplement 2)** advances API and messaging design: a contract does not merely declare **field names and data types**, it binds **data categories, labels, purposes, recipients, variants, versions, necessity, retention, and enforcement policies**. As schemas evolve, adding an optional field may still pass structural compatibility while **breaking classification boundaries**, expanding the data received by brokers, consumers, AI tools, logs, and backups.

Sound design starts with **source-level query/producer projection**, checks **actor–tenant–record–purpose**, validates fields, variants, and envelopes **before serialization**, and establishes **topic ACLs/consumer PEPs, schema-change gates, safe logging, and lifecycle/restore reconciliation**. Do not rely on client-supplied labels, do not mistake encryption or JSON Schema validation for authorization, and do not let a consumer forward raw bytes merely because it can parse them.

**Remember:** **Technical schema compatibility does not mean security classification compatibility.** **Classify down to each field, verify effective categories and recipients before publishing, separate event contracts by purpose, avoid leaking excess data in headers/keys/bodies**, and independently evaluate **schema evolution, DLQs, CDC, replays, AI tools, and backup restores**. Only report `WRITTEN` or completed implementation within the **scope actually re-read, tested, and backed by evidence**; any copies and transmission paths remaining UNKNOWN must be stated explicitly.
