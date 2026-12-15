# Control mapping: Mapping data protection requirements to controls, enforcement, and evidence

> **Chapter:** Governance  
> **Topic:** Control mapping  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Design data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protection for logs, copies, and test data across the entire lifecycle.

## Learning objectives

After this lesson, learners can:

1. Explain **control mapping** in data classification and minimization governance, distinguishing requirements, control objectives, control design, implementation, testing, and evidence.
2. Construct a traceability path: **obligation/regulation/policy → processing purpose → asset/field/copy → threat/risk → controls → enforcement points → tests → evidence → owner**.
3. Create a **control catalog and many-to-many mapping matrix**, capturing scope, version, accountable owner, review period, coverage, and external dependencies.
4. Distinguish **preventive, detective, corrective, and recovery** controls; distinguish control existence from actual operation, effectiveness, and proven coverage.
5. Map controls for **data inventory, sensitivity labels, field/row/precision/frequency minimization, IAM, masking, encryption, purpose-based sharing, and retention**.
6. Cover **APIs, Spring Boot, SQL, SDKs, object storage, CDC, Kafka, logs/APM, DLP, SaaS, OCR, AI/RAG, non-production, and backups**.
7. Select appropriate **test oracles, synthetic fixtures, boundary probes, and minimal evidence metadata** for each control type.
8. Detect **unmapped requirements, orphan controls, duplicate/conflicting mappings, hidden data paths, stale evidence, policy drift, failed controls, and false assurance**.
9. Design illustrative **YAML policy-as-code, PostgreSQL control/evidence ledgers, a Java 17 policy evaluator, and JUnit negative tests**.
10. Organize lifecycle reviews, change-impact analysis, exception/risk acceptance, incident remediation, and post-restore/post-replay validation.
11. Measure **coverage by risk and actual effectiveness**, avoiding using the percentage “mapped” to claim all data is safe.
12. Apply a **multi-tenant logistics case study** featuring an end-to-end test matrix, mapping table, acceptance checklist, and `UNKNOWN`/`PARTIAL` states when proof is missing.

## 1. What is control mapping?

**Control mapping** is the process of linking a governance requirement, risk, or processing condition to **controls designed and implemented across concrete systems**, and specifying **which tests and evidence prove** those measures operate effectively within a defined scope.

You cannot simply write a table row like “PII → encryption” and call it complete. If an application encrypts its database yet sends full `recipientPhone` values to an analytics vendor, that data transfer may still exceed the approved purpose. Mapping must answer:

- **Why is the control needed?** Which requirement, classification, purpose, threat, or risk drives it?
- **What does the control protect?** Which asset, field, record, process, data copy, recipient, and time period?
- **Where is the control enforced?** UI, SDK, API, Spring Boot service, database, broker, storage, SaaS, or recovery gate?
- **Who is accountable?** Which data owner makes decisions, which custodian implements them, which verifier checks them, and which reviewer approves exceptions?
- **How is the control verified?** Unit/integration/end-to-end tests, effective IAM probes, object permissions, actual emitted bytes, or restore drills?
- **What are the evidence limitations?** Environment, version, coverage, timestamp, sampling, and unobservable data paths?
- **What happens on failure?** Fail behavior, escalation, remediation, compensating controls, and retesting?

### 1.1. A mapping containing only a product name is insufficient

~~~text
Weak mapping:
  Requirement: "Protect personal data"
  Product: "Cloud DLP"
  Status: IMPLEMENTED

Useful mapping:
  Requirement: STATUS-PARTNER-MINIMUM-FIELDS
  Data asset: Shipment status event
  Purpose: shipment_status_sync
  Allowed fields: partnerShipmentRef, status, occurredAt
  Denied fields: recipientPhone, deliveryAddress, deliveryNote
  Enforcement: producer DTO + schema guard + egress policy
  Evidence: CI contract test + synthetic receiver payload inspection
  Owner: Logistics data owner
  Custodian: Order service team
  Result: VERIFIED for status webhook V2 only
~~~

A cloud DLP product cannot prove anything about paths that bypass that product. Control mapping must state the **actual scope**, rather than assuming a product covers everywhere.

### 1.2. Control mapping is a map, not a certificate

A complete mapping is a **design and assurance plan**; it is not yet proof that the control runs properly. You must proceed to **deployment/runtime/effective outcomes**. Do not treat `MAPPED` as a synonym for `VERIFIED`.

### 1.3. Role in the module

Control mapping connects **classification → minimization → masking → purpose/access/sharing → logging and copies → retention/deletion → testing/governance** into a verifiable system. It exposes “controls that look right on paper yet fail in a replica or recipient.”

## 2. Concepts that must be separated in a mapping

| Concept | Question it answers | Fictional example |
| --- | --- | --- |
| Requirement/obligation | What condition must be satisfied? | Do not send contact data to status analytics |
| Control objective | What desired outcome? | Emit only fields needed for status |
| Risk/threat | Where could failure occur if omitted? | SDK/producer sends raw contacts to vendor |
| Control design | Which safeguard is chosen? | Allowlist DTO + schema reject + vendor scope |
| Control implementation | Where is the safeguard configured? | Order service producer V2 |
| Enforcement point | When is data blocked/restricted? | Before serializer/HTTP send |
| Test/assertion | How is it verified? | Unknown property FAILs, denied sink receives 0 bytes |
| Evidence | Observed result with scope/version | CI runRef, destination test receipt |
| Owner | Who owns the decision/risk? | Logistics data owner |
| Custodian | Who implements/operates it? | API/platform team |
| Exception | When is deviation permitted? | Time-bound case-specific recipient grant |
| Gap | Uncovered requirement/control/evidence | Offline mobile queue untested |
| Residual risk | Remaining risk after controls | SaaS historical copies unverified |

### 2.1. Requirement differs from risk

A requirement may originate from **policy, contract, applicable law, or business rules**; a risk is a harmful scenario that could occur. Their relationship is many-to-many: one rule mitigates multiple threats, and one threat may require multiple controls. Do not name a control as if it were the requirement itself.

### 2.2. Objective differs from implementation

**Preventing wrong-tenant data reads** is an objective. **Row-level security, authenticated tenant mapping, and service authorization** are implementations that can contribute. An RLS policy cannot replace API-level checks if the connection/session tenant context is wrong.

### 2.3. Implementation differs from effective enforcement

A merged YAML rule not applied at runtime is **IMPLEMENTATION_CONFIGURED or NOT_VERIFIED**, not PASSED. You must test effective requests/responses, actual DB grants, network deliveries, and exception paths.

### 2.4. Evidence must be scoped

“DLP test PASS” does not say whether it ran on email or Kafka, which files, or which engine version. Good evidence includes **controlRef, testCaseRef, targetRef, environment, version, observation window, result, and method**.

## 3. Why must control mapping be tied to the data lifecycle?

If a mapping merely says “database encrypted,” learners overlook **over-collection** and **downstream copies created after the source**. The lifecycle must represent at least:

| Stage | Common risk | Control objective |
| --- | --- | --- |
| Inventory | Unaware data/copies exist | Discover and assign owner |
| Classification | Restricted data labeled Public | Correct labels and conflict handling |
| Collection | Collecting excess fields/precision/frequency | Collect minimum necessary |
| Ingest/API | Unknown nested PII passes through | Reject/discard unapproved fields |
| Storage | Overbroad raw data kept indefinitely | Limit, protect, and lifecycle-control |
| Access | Cross-tenant/overprivileged reads | Enforce role/purpose/row limits |
| Transformation | Joins/derived data create linkability | Evaluate classification and minimization |
| Sharing | Vendor receives full entity | Recipient-specific field/row contracts |
| Monitoring | Logs/alerts contain PII/tokens | Metadata-only safe telemetry |
| Nonprod | Production clone copied to CI | Synthetic or approved transformed fixtures |
| Retention | Copies and holds handled inconsistently | Per-target lifecycle controls |
| Deletion/rights | Source deleted yet index/vendor remains | Propagate/reconcile and verify |
| Backup/restore | Old data/permissions resurrected | Reapply current decisions before serving |
| Incident | Unclear who/which targets were affected | Ownership, traceability, and evidence |

### 3.1. Map by data path, not just application

An API may emit **request logs, events, DLQs, analytics, and vendor payloads**. The same source field traversing multiple paths requires **separate mappings or a single mapping listing all targets and corresponding evidence**. A PASS on a REST response does not cover a Kafka key.

### 3.2. Data owners and derived copies

The Shipment data owner decides categories/processing scope; BI/search/AI consumer owners are accountable for paths generated under their authority. Mapping attaches **source lineage, derived assetRef, target owner/custodian, and deletion/retention obligations**, preventing “another team’s copy” from going unmanaged.

### 3.3. Controls do not automatically propagate from source to copy

Masking a source in the UI does not make raw PDFs/CSVs or LLM prompts automatically masked. An encrypted source database does not prove browser caches omit contact details. Mapping must specify **control propagation and independent destination verification**.

## 4. Traceability architecture: Requirement → Control → Evidence

~~~mermaid
flowchart TD
    A[Applicable rule / policy / contract] --> B[Control objective]
    C[Data asset, classification and purpose] --> B
    D[Threat and failure modes] --> B
    B --> E[Preventive / detective / corrective controls]
    E --> F[Technical implementation points]
    F --> G[Versioned deployment state]
    G --> H[Positive and negative test cases]
    H --> I[Effective observation and evidence]
    I --> J{Coverage and result}
    J -->|Verified for scope| K[Monitor and review trigger]
    J -->|Gap or failure| L[Owner, remediation and retest]
    J -->|Unknown| M[Coverage limitation and follow-up]
    L --> H
    M --> H
    K --> C
~~~

### 4.1. Many-to-many relationships

- A **data minimization** requirement may map to **producer DTOs, schema validation, IAM, log redaction, and DLP**.
- A **service authorization** control may support **access limitation, data subject access, tenant isolation, and secure exports**.
- An **encryption** technique may apply across primary DBs, backups, and transport, yet **key scopes, implementations, tests, and evidence** differ.
- Proof that **an API returns no phone** does not verify CDC, APM, or mobile offline queues.

Therefore a catalog typically requires **multiple tables/edges** rather than a single `controlId` column on each requirement.

### 4.2. Objective layer vs. technical layer

A **control objective** should remain stable enough not to change on every service version bump. An **implementation mapping** carries `deploymentRef`, SDK/library/config versions, and supported environments. An **evidence record** carries timestamps and test methods. Merging them causes every deployment to trigger spurious governance policy edits.

### 4.3. Separate design effectiveness and operating effectiveness

A rule that looks reasonable on paper is a **design candidate**. It might not be running, or might fail on retry paths. Mappings need distinct tracking across **DESIGNED, IMPLEMENTED, EFFECTIVE_VERIFIED, PARTIAL, and UNKNOWN** per target.

## 5. Defining scope: data, actions, actors, and boundaries

A useful mapping must be specific enough for a tester to determine PASS/FAIL. A scope stating only “PII” or “Internal apps” is rarely sufficient.

### 5.1. Scope matrix

| Dimension | Values to clarify |
| --- | --- |
| Subject/tenant | Authenticated user/account/tenant/case |
| Asset | DB table/view, object, event, document, derived index |
| Data category | Contact, location, identity, secret, document, analytics |
| Field | Exact/nested path, header/key, metadata, attachment |
| Purpose | Fulfillment, support, security, BI, marketing, AI |
| Action | Collect, read, export, transform, share, retain, delete |
| Actor | Role/workload/recipient identity and delegate |
| Destination | Internal service, vendor account/project, region |
| Precision | Exact address vs. zone; exact timestamp vs. bucket |
| Frequency | Per change, periodic, continuous sampling |
| Record count/time | Assigned records, bounded history, bulk |
| Lifecycle | Source, cache, outbox, logs, backup, restore |
| Version | Schema/policy/SDK/connector/model/runtime version |
| Exceptional context | Hold, emergency, scoped grant, system unavailable |

### 5.2. Two non-equivalent scopes

- **Approved:** Assigned courier reads contact details of currently assigned deliveries within an active session.
- **Does not follow:** Every mobile SDK, any courier, BI dashboards, or partner status webhooks may retrieve all historical contacts.

Even for the same field, decisions differ by **purpose, actor, recipient, time, precision, and row scope**.

### 5.3. Client-supplied scope is not authoritative

If an API accepts `tenantRef` or `purposeRef` in JSON, that is merely a **claim**. Controls must verify **authenticated principals, authoritative assignments, current data owner decisions, and effective grants**. Test with two tenants sharing the same local `orderRef` to uncover missing tenant predicates.

### 5.4. Unknown scope is an explicit state

An unknown processor, unknown source field, or unscannable document must not default to `Public`/`ALLOW`. Mappings need **UNMAPPED/UNKNOWN_WITH_OWNER**, safe fallback behavior per risk policy, and review.

## 6. From legal/policy requirements to testable controls

Requirements stem from **regulations, contracts, internal charters, security policies, or data-use agreements**. This lesson does not assert that a specific statutory provision or universal response deadline applies to every organization.

### 6.1. Standardizing requirements

| Metadata | Role |
| --- | --- |
| `requirementRef` | Stable ID containing no personal data |
| `requirementSourceRef` | Vetted policy/contract/regulation/version |
| `applicabilityScope` | Processing role, region, data category, purpose |
| `obligationText/summary` | Outcome required without overstepping interpretive authority |
| `responsibleAuthorityRef` | Authorized legal/privacy/owner sign-off |
| `effectiveTime/reviewTrigger` | When effective / when update is triggered |
| `evidenceExpectation` | Expected type of evidence |
| `linkedControlObjectiveRefs` | Control objectives satisfying the requirement |
| `exceptionRules` | Are exceptions permitted? Who decides? |
| `testingFrequencyPolicyRef` | Re-testing cadence |

### 6.2. Turning vague statements into assertions

“Keep only necessary data” is too broad to test directly. Break it down into:

1. **Status partners receive only status fields**, without `recipientPhone` or `deliveryAddress`.
2. **Analytics events** collect only event type/`screenRef`/latency band per approved purpose.
3. **Support agents** query only assigned cases, with no bulk tenant export.
4. **Log collectors** never receive raw Authorization tokens or request bodies.
5. **Retention jobs** process defined data targets and preserve only scoped exceptions.
6. **Restore gates** reapply current deletion/consent decisions before serving.

Each assertion defines **expected input/output, negative tests, and evidence points**.

### 6.3. Do not substitute arbitrary shorthand for source texts

A data subject rights requirement may carry conditions and exemptions differing from internal deletion rules. Mappings should reference **`sourceRef` and documented interpretation/approval**, never silently translating “erase upon request” into “always hard-delete all backups immediately.”

### 6.4. One requirement may require multi-layer controls

To prevent sharing contacts with an analytics vendor, producer DTOs, network egress policies, SDK configurations, and vendor contracts play distinct roles. Relying solely on a **DLP alert** is detective and does not block data already emitted; designs must establish **preventive controls prior to egress**.

## 7. From threat models to control objectives

Control mapping has real value when it addresses actual failure modes rather than simply matching control names to policy names.

| Threat/failure mode | Data path | Control objective | Meaningful test |
| --- | --- | --- | --- |
| Missing tenant predicate | API/SQL | No cross-tenant reads | Same local ID in A/B; B denied |
| SDK autocapture | Mobile/web analytics | Collect no raw form state | Inspect actual network bytes |
| DTO serializes full entity | Partner webhook | Allowed fields only | Unknown/nested keys rejected |
| CSV `SELECT *` | BI export | Row/field subset per purpose | Actual file/hidden sheet inspection |
| Raw Kafka key/header | Event pipeline | Minimal event payload | Inspect topic key/header/body |
| APM records auth header | Logs | No credentials in telemetry | Synthetic fake token absent in sink |
| OCR carries hidden PII | Document/search | Derived labels and ACLs | Text-layer/OCR extraction checks |
| AI tool retrieves all tenants | RAG | Minimal authorized context | Cross-tenant tool negative test |
| Vendor auto-syncs all contacts | SaaS | Recipient-specific sharing | Field mapping plus vendor sink |
| Search copy survives delete | Index/derived | Proper lifecycle propagation | Effective query after deletion |
| Restore resurrects old contact | Backup/DR | No resurrection | Restore plus decision replay |
| Scanner unavailable | DLP/file path | Defined safe failure | Explicit UNKNOWN, never CLEAN |
| Stale owner approval | Governance | Valid scoped authority | Expired assignment denied |
| Missing processor inventory | Vendor | Complete recipient accountability | Unknown state/escalation |

### 7.1. Threats are not solely malicious attacks

Many failures stem from **configuration drift, human error, SDK defaults, retries, bulk exports, and missing ownership**, not intentional attackers. Controls must therefore span prevention, detection, and remediation rather than relying solely on security penetration tests.

### 7.2. Threat mapping needs real coverage

A threat like “PII leaked via logs” may require controls across **application logging, gateways, APM agents, log pipelines, SIEM alerts, and external processors**—never summarized as “log masking enabled” when only the main code path was tested.

### 7.3. Record residual risk separately

If encryption protects data at rest while users hold excessive bulk export permissions, that remains a separate **residual access/exfiltration risk**. Never mark a risk CLOSED simply because one related control passed.

## 8. Data inventory and lineage as the foundation of control mapping

Without inventory, it is hard to know where controls must be mapped. A data catalog should record **assets, categories, subject linkage, purposes, sources, downstream copies, owners, processors, classifications, and retention**, without needing to store raw contents to build the mapping.

### 8.1. Illustrative lineage graph

~~~mermaid
flowchart LR
    A[Customer/Shipment source DB] --> B[Status API]
    A --> C[Kafka events / CDC]
    A --> D[Proof PDF and OCR]
    A --> E[Support SaaS]
    B --> F[Partner webhook]
    C --> G[BI warehouse]
    D --> H[Search / AI vector store]
    A --> I[App logs and APM]
    A --> J[Backup / DR]
    K[Data inventory + owners] --> A
    L[Policy and control catalog] --> B
    L --> C
    L --> D
    L --> E
    L --> I
    L --> J
~~~

### 8.2. Map every critical edge

A **source DB → Kafka** edge has its own schema, key/headers, ACLs, retention, and subscriber rules. A **Kafka → BI** edge brings aggregation, access, and join risks. A **source → backup** edge requires retention/restore reconciliation. Mapping a control only at the source does not automatically cover the entire graph.

### 8.3. Detecting shadow copies

Commonly overlooked locations include **exception traces, DLQ/retry tables, SQL query logs, object versions, temp files, CI artifacts, browser SDKs, email attachments, model evaluation corpora, and vendor subprocessor caches**. Monitoring and inventory reconciliation must pull new copies into the mapping.

### 8.4. When the data graph changes

Adding a new consumer, topic, or region must trigger **mapping review, owner assignment, recipient/field contract updates, effective tests, and evidence refresh**. If the graph expands while coverage remains 100%, the denominator has gone stale.

## 9. Designing a versioned control catalog and mapping record

A control catalog should be consistent enough for teams to share **a common vocabulary**, while implementations attach to concrete systems rather than a row reading “encryption = yes.” Separate **control definitions, objective-to-control mappings, implementation bindings, and evidence**.

### 9.1. Core entities

| Entity | Key fields | Notes |
| --- | --- | --- |
| Requirement | `requirementRef`, `sourceRef`, applicability, version | Vetted against policy/law/contract |
| ControlObjective | `objectiveRef`, `desiredOutcome`, `successCriteria` | Independent of a single vendor |
| Control | `controlRef`, `type`, `design`, `failureBehavior` | Definition of the safeguard |
| Asset | `assetRef`, owner, classification, purpose, lineage | Sources and copies |
| ControlMapping | `mappingRef`, `requirementRef`, `assetRef`, `objectiveRef`, `controlRef` | Scoped many-to-many |
| Implementation | `implementationRef`, system/boundary, `configVersion`, custodian | Concrete deployment |
| TestCase | `testCaseRef`, `fixtureRef`, `expectedResult`, `testType` | Independent oracle |
| Evidence | `evidenceRef`, method, `observedAt`, scope, result | Stores no raw PII |
| Exception | `exceptionRef`, scope, reason, authority, expiry | Not open-ended |
| Review | `reviewRef`, trigger, owner, `decisionVersion` | Governance lifecycle |
| Finding | `findingRef`, risk, gap, `remediationOwner`, state | Linked to tests/retests |

### 9.2. One mapping = one verifiable unit

A mapping for **STATUS-API-V2** needs exact field sets, tenant boundaries, source services, and test sinks. Sharing a single `mappingRef` across the status API, support email, and an AI vendor makes PASS states uninterpretable because those three paths have different requirements.

### 9.3. Stable IDs without raw identity

Use control IDs such as **CTRL-MIN-API-001, CTRL-AUTH-TENANT-002, CTRL-LOG-003**; never construct IDs from emails, phone numbers, customer names, or raw `orderRef` values. IDs can still reveal data flow topology, so the catalog itself requires ACLs, retention, and change history.

### 9.4. Minimum viable mapping record

~~~yaml
mappingRef: MAP-STATUS-PARTNER-V2
requirementRef: REQ-SHARE-MINIMUM-V3
objectiveRef: OBJ-NO-CONTACT-TO-STATUS-PARTNER
assetRef: SHIPMENT-STATUS-EVENT
sourceClassificationRef: SHIPMENT-LABELS-V4
purposeRef: shipment_status_sync
recipientRef: SYN-STATUS-PARTNER
fieldContractRef: PARTNER-STATUS-V2
rowScopeRef: ASSIGNED_SHIPMENTS
controlRefs:
  - CTRL-PRODUCER-FIELD-ALLOWLIST
  - CTRL-RECIPIENT-SCOPED-AUTHORIZATION
  - CTRL-EGRESS-SCHEMA-CHECK
implementationRefs:
  - ORDER-SERVICE-PRODUCER-V2
  - STATUS-PARTNER-GATEWAY-V2
testCaseRefs:
  - TEST-UNKNOWN-CONTACT-FIELD
  - TEST-WRONG-TENANT-ORDER
  - TEST-EXTERNAL-SINK-PAYLOAD
evidenceState: PENDING_VERIFICATION
dataOwnerRef: LOGISTICS-DATA-OWNER
technicalCustodianRef: ORDER-PLATFORM
reviewTriggers:
  - SCHEMA_CHANGE
  - NEW_RECIPIENT
  - PURPOSE_CHANGE
~~~

This is an **illustrative record**, not a real software configuration. Listing `implementationRefs` does not prove deployments exist or tests were run.

## 10. Sample matrix: Requirement ↔ Control ↔ Implementation ↔ Evidence

The table below shows how a requirement may demand **multiple controls**, each with its own evidence scope.

| Requirement/objective | Control design | Enforcement boundary | Expected test/evidence |
| --- | --- | --- | --- |
| Collect no contacts outside purpose | Form/SDK field allowlist | Before client event send | Synthetic UI + network payload |
| Do not serialize extra fields | Strict DTO and schema | API producer/gateway | Unknown/nested JSON rejected |
| Tenant isolation | Trusted tenant auth + row predicate | App/DB | A/B same `localRef` negative test |
| Limit support permissions | Case assignment ABAC | Service query/export | Unassigned case denied |
| Propagate Restricted labels | Metadata/tag/derived-review policy | Files/events/index | Tag/content conflict tests |
| Reduce sensitive display | Role-bound masking/view | API/UI/SQL projection | Actual output and permission probe |
| Storage confidentiality | Encryption + key isolation | DB/object/backup | Key policy and decrypt-denial test |
| Partner gets only needed fields | Recipient-specific contract | Webhook and broker | Test sink bytes/key/header |
| Raw tokens absent from telemetry | Log middleware/redaction | App/agent/APM | Synthetic fake token absent |
| No overbroad AI context | Retrieval filtering/tool IAM | Tool→prompt boundary | Wrong-tenant and field tests |
| Retention/hold respected | Per-target lifecycle policy | DB/object/vendor/backup | Expiry/hold/disposition evidence |
| Deletion does not resurrect | Current-decision restore/replay gate | Rebuild/consumer/DR | Restore/replay regression |
| Nonprod not fed raw production | Synthetic fixture gates | CI/test imports | Provenance and artifact scans |
| Data subject export secure | Verified identity and field subset | Export generator/delivery | Actual file bytes + recipient denial |
| Track unknown vendor copies | Recipient inventory/evidence | Contract and processing workflow | Processor status and limitations |

### 10.1. Do not let one control stand in for an entire requirement

A requirement to “protect customer contact” might have encryption at rest while still lacking minimization and outbound restrictions. Marking **REQ-PROTECT-CONTACT = SATISFIED** merely because `CTRL-ENCRYPT-DB` passed is **false completeness**.

### 10.2. Multiple controls for one objective do not guarantee defense-in-depth

Three tools relying on the same unsafe serializer can fail together on nested JSON; superficial diversity does not assure independence. Evaluate **common-mode failure, placement, and bypass paths**.

### 10.3. Risk priority shapes assurance depth

A sensitive credential or bulk export path typically demands stronger **negative E2E tests/independent verification** than a public catalog. Avoid inventing universal numeric scores: use **risk assessment `policyRef` and owner approval**.

## 11. Classification and control selection

Classification informs baseline **encryption, logging, sharing, masking, and retention reviews**, while purpose, actor, recipient, and record scope determine exact permissions.

### 11.1. Illustrative matrix, not a universal standard

| Category/label | Controls to consider | Invalid inference |
| --- | --- | --- |
| Public | Integrity/change controls, authorized publication | Needs no retention or ownership |
| Internal | Role access, audit, safe sharing | Every employee needs read access |
| Confidential | Least privilege, masking, scoped export, egress review | Encryption alone suffices |
| Restricted | Stronger authorization, explicit recipients, review and evidence | Legitimate access is impossible |
| Unknown/Unclassified | Default review/restrict per policy | No match = Public |

Labels must match the **organization’s classification taxonomy**; never assume everyone uses four levels.

### 11.2. Label propagation and inference

Copying a PDF into OCR text, CSV, vector chunks, or Kafka events can **strip tags and generate new data copies**. Mappings need **source inheritance, transformed-data review, metadata integrity, and effective access**, never downgrading classification solely because data was pseudonymized.

### 11.3. Label conflicts

Metadata stating `Public` while a secret detector or field catalog flags `Restricted` triggers **CONFLICT_REVIEW**, enforcing safe handling during evaluation. Test conflict branches, stale tags, invalid labels, and taxonomy updates.

### 11.4. Labels do not decide retention on their own

Classification describes sensitivity, not **lawful holds, retention periods, or erasure rights**. Mappings link to **purpose/lifecycle `policyRef`** and act only once conditions are verified.

## 12. Collection and frontend SDK control mapping

Over-collection can happen **before the backend**: autocapture, session replay, crash reporting, browser tags, GPS, pre-filled forms, and offline mobile queues.

| Requirement | Control point | Viable test |
| --- | --- | --- |
| Measure status screen latency | Fixed SDK event allowlist | Inspect emitted body/header/query |
| Collect no raw form state | Disable autocapture/session replay inputs | Synthetic marker absent at sink |
| Coarse zone only | Transform before egress | Exact GPS never leaves client |
| No tokens in analytics | URL/header sanitization | Fake token absent in APM/network |
| Do not flush expired-purpose events | Current purpose/consent guard | Offline V1 replay |
| SDK upgrade never enables full capture | Config pinning and review | Versioned integration tests |
| No unapproved domains | Destination egress policy | Denied sink receives zero bytes |

### 12.1. Field allowlist differs from content scanning

A schema may reject `recipientPhone`, yet free text carrying a phone number can still slip through if that field is allowed. Prefer **omitting free text when unnecessary**, using DLP where free text cannot be eliminated entirely.

### 12.2. Test actual emitted bytes

UI unit tests only inspect in-code event objects; an SDK might attach device IDs afterward. E2E checks observe **actual network bytes and destinations**, including batch flushes, retries, and offline queues. Never use production PII as markers.

### 12.3. Version and environment scope

Sandbox PASS does not prove remote production configuration matches. Evidence requires **SDK version, environment, feature flags, supported OS/channels, destinations, and observation windows**. Unknown channels must explicitly declare coverage limits.

### 12.4. What decisions is the data owner accountable for?

Business owners confirm fields, precision, and purpose; mobile teams implement configurations; security/privacy assess risk under policy; verifiers inspect actual network emissions. Do not force owners to understand every SDK internal, yet never grant approvals based solely on marketing/feature descriptions.

## 13. API, Spring Boot, and schema validation control mapping

An API or worker can leak excess data across **requests, persistence, responses, outbound webhooks, and error logs**. “Valid OpenAPI schema” is only one piece.

~~~mermaid
flowchart LR
    A[Authenticated caller] --> B[Purpose/resource authorization]
    B --> C[Typed DTO and field contract]
    C --> D[Minimal domain query]
    D --> E[Outbound serializer guard]
    E --> F[Scoped recipient and test sink]
    C --> G[Safe telemetry metadata]
    H[Owner policy/classification] --> B
    H --> C
    H --> E
~~~

### 13.1. Mapping each control

- **Unknown fields:** reject or controlled omission; disallow arbitrary raw `Map` payloads.
- **Nested extras:** catch `debug.customFields.phone` outside the contract.
- **Missing purpose:** authenticated callers must not bypass purpose checks.
- **Tenant spoofing:** client `tenantRef` is never authoritative.
- **Overfetch:** review ORM eager joins and select-all queries.
- **Response leakage:** never serialize full `CustomerEntity` objects.
- **Outbound egress:** enforce recipient allowlists on events/webhooks.
- **Error paths:** ensure exceptions, SQL binds, and request bodies omit PII.
- **Streaming/multipart:** check parser capabilities, bodies, and headers.
- **Retries:** stale payloads or decision versions must not replay out of scope.

### 13.2. Valid schema does not prove authorization

JSON Schema enforces shape, not whether tenant A may read tenant B’s order. Mappings require both **ABAC/tenant controls and field contracts**, each with separate evidence.

### 13.3. Controls placed at the wrong stage

If an unknown property is rejected **after a gateway logs the raw body**, the API rejected the call yet telemetry still captured it. Test **pre-validation intermediaries and copies**, not just HTTP 4xx status codes.

### 13.4. Do not map the entire system via one interceptor

A Spring Web filter may sanitize HTTP requests while background Kafka consumers, batch workers, or direct SQL jobs bypass it. Asset-flow inventory must identify **every ingress and egress boundary**.

## 14. Database, warehouse, and row/column controls

Database minimization covers **projections, trusted tenant filters, column/row access, role grants, bulk limits, and retention**; encryption never replaces business-purpose restrictions.

| Objective | Control | Effective test |
| --- | --- | --- |
| Support sees only assigned cases | ABAC query mapping | Unassigned case denied |
| Tenant A cannot read B | RLS/trusted tenant predicate | A/B same `localRef` negative test |
| Analytics cannot read phone | Aggregation view/column grants | Reporting role SELECT base phone denied |
| Added schema field not auto-exported | Explicit projections | Schema-change regression |
| No out-of-scope bulk exports | Bounded query/export grants | Over-limit deny and audit |
| SQL logs omit contacts | Parameter logging sanitization | Fake marker absent |
| Historical retention enforced | Lifecycle jobs and holds | Per-target evidence |
| Replicas keep equivalent permissions | Replica IAM/classification review | Effective replica role probe |
| Backup restore avoids exposing old data | Current-decision restore gate | Restore drill |

### 14.1. RLS and pooled context

Connection pools retaining stale tenant contexts can break RLS. Test **transaction/session resets, authenticated principal binding, concurrent tenant access, and async worker context**.

### 14.2. Views do not erase underlying data

A view returning coarse zones shrinks consumer exposure, while the base table still holds exact addresses. Mappings distinguish **consumer minimization** from **source retention/storage minimization**.

### 14.3. Test with actual workload roles

A DBA able to read everything does not reflect service or reporting permissions. Test with the **actual workload identity**, and evaluate whether superuser control scans introduce new exposure.

### 14.4. SQL correctness vs. returned data

`WHERE tenant_id = :tenant_id` is unsafe if `:tenant_id` comes from the client. Test **trusted context, resource ownership, and actual returned rows**, not just whether the SQL string contains a tenant predicate.

## 15. IAM, ABAC, purpose, and tenant isolation

IAM/ABAC governs who can perform which operation on which asset. Purpose governance requires **resource/operation/recipient granularity**, not just assigning a “trusted employee” role.

### 15.1. Attribute fixture

~~~yaml
authorizationContext:
  actorRef: SYN-SUPPORT-A
  authenticatedTenantRef: SYN-TENANT-A
  roleRef: SUPPORT_CASE_AGENT
  operation: READ_CONTACT
  resourceRef: SYN-ORDER-041
  verifiedResourceTenantRef: SYN-TENANT-A
  assignedCaseRef: SYN-CASE-A-041
  purposeRef: active_support_case
  policyVersion: AUTH-DATA-V5
  expectedDecision: ALLOW
~~~

This is a synthetic fixture. **`verifiedResourceTenantRef` and `assignedCaseRef` must come from trusted sources**, never client-supplied JSON.

### 15.2. Negative controls

- Tenant A requesting a resource whose `localRef` matches tenant B: DENY.
- Expired case assignment: DENY.
- Support role using analytics purpose: DENY.
- Status service account must not read full contacts.
- Export exceeding approved row scope: BLOCK/REVIEW per policy.
- Download link shared with another actor: effective deny.
- Client-supplied purpose/tenant flags ignored as authority.
- Break-glass requires actor/scope/expiry/audit and post-review.

### 15.3. Mapping by operation

Reading masked values differs from **BULK_EXPORT, DELETE, SHARE_EXTERNAL, and TRAIN_AI**. A coarse “access database” permission is too broad to verify each operation safely.

### 15.4. Revocation must be verified for effective enforcement

Revoking a role while tokens or Redis caches still grant access is a failure. Evidence means **effective denied access post-revocation**, not merely an admin API returning HTTP 200.

## 16. Masking, redaction, tokenization, and granularity reduction

Masking limits UI/report exposure yet never replaces **minimal collection, authorization, and deletion**.

| Control | Objective | Risk/caveat |
| --- | --- | --- |
| UI masking | Hide part of a value | Do network/DOM/API carry raw values? |
| SQL masked view | Role-bound projection | Privileged query bypasses? |
| Redaction | Strip content from output | Hidden PDF/CSV metadata left? |
| Tokenization | Replace identifier with token | Mapping vault and linkage |
| Pseudonymization | Reduce direct identification | Possible re-identification |
| Aggregation | Group-level reporting | Small-cell/differencing attacks |
| Coarse location/time | Reduce precision | Is raw exact still collected? |
| Encryption | Confidentiality under a key | Might recipient decrypt out-of-purpose? |
| Data omission | Never collect/serialize field | Do other collectors still capture it? |

### 16.1. Pick controls matching the objective

If the objective is preventing status analytics from receiving phone numbers, **omitting phone at the producer** is stronger than encrypting phone and sending it anyway. Encryption protects data within key boundaries, not business necessity.

### 16.2. Test outputs and derivatives

- UI masked yet API raw: FAIL at API boundary.
- PDF visually redacted yet text layer holds marker: FAIL redaction.
- XLSX hidden sheet holds phone: FAIL export.
- Event tokens linkable via vendor mapping vault: assess linkability.
- Aggregate groups too small: inference review.
- Log middleware redacts after APM capture: FAIL telemetry.
- HTTP response omits contacts yet Kafka still sends raw: Kafka mapping has not passed.

### 16.3. Different audiences need different controls

Assigned couriers may need phone numbers, tier-1 support sees masked values, and analytics receives status aggregates. Never substitute a **global display mask** for access- and purpose-specific projections.

### 16.4. Evidence must prove no extra copies were generated

A redaction engine might write temporary raw files; audit logs might capture raw matches. Test **scanner temp dirs, ACLs, TTLs, and downstream recipients**, not just the final output.

## 17. Mapping encryption, key management, and confidentiality boundaries

Encryption protects confidentiality **within the boundary of keys, decrypt permissions, transport, and storage**. It does not decide whether data should be collected, how long it should be kept, or whether a recipient is entitled to know the content.

### 17.1. Separate encryption use cases

| Boundary | Objective | Control and test |
| --- | --- | --- |
| App→DB | Protect data in transit | TLS config, lab cert/endpoint checks |
| DB storage | Protect media/snapshots at rest | Storage encryption state, key policy |
| Object store | Restrict file/attachment access | Object KMS, ACL, access probes |
| Backup/DR | Meet security baseline across replicas | Cross-region key grants/recovery drill |
| Application-level fields | Protect selected fields before persistence | Trusted decrypt path, role separation |
| App→partner | Authenticated encrypted channel | mTLS/signing/recipient authorization where applicable |
| Key management | Limit decryption and rotation | Key grants, rotation/revocation behavior |
| Crypto-erasure | Prevent decryption by key scope | Key/backup/plaintext-copy inventory |

### 17.2. Never equate encrypted with minimized

Restricted data encrypted and sent to an analytics vendor still **exceeds purpose** if that vendor holds decrypt access. Mappings require **field necessity + recipient policy + encryption controls**, never collapsing into a single `PROTECTED` state.

### 17.3. Key scope vs. data scope

A single KMS key shared across multiple tenants makes **per-subject crypto-erasure** infeasible. Never declare deletion complete while **plaintext exports, caches, vendor copies, or backups encrypted under other layers** persist. Review key hierarchies and effective permissions.

### 17.4. Test encryption at the right layer

A config flag stating `encryption: enabled` does not prove **actual backup key permissions, service role decrypt denial, or that expired tokens cannot fetch objects**. Evidence ties deployment/`keyRef`, data category, environment, and role—without capturing raw secrets or key material in reports.

## 18. Mapping third-party sharing and recipient controls

A signed vendor contract does not grant blanket rights to every field. Mappings require **recipient-scoped data contracts, identities/projects/regions, purposes, retention, onward processors, security baselines, and offboarding**.

### 18.1. Control objectives

| Objective | Control implementation | Test/evidence |
| --- | --- | --- |
| Send to correct recipient account | Authenticated egress route/destination allowlist | Denied destination blocked |
| Send only fields needed for purpose | Strict projection/event schema | Sink payload/headers/keys inspected |
| Send only authorized records | Tenant/assignment authorization | A/B negative cross-tenant tests |
| No secondary out-of-purpose use | Contract/data-use governance + technical scopes | Processor scope review |
| Approve new vendors/subprocessors | Vendor inventory/change gate | New recipient triggers REVIEW |
| Prevent unintended public links/files | Object/URL permissions and expiry | Anonymous access denied |
| Retain no longer than lifecycle | Per-processor retention/cleanup decisions | Disposition evidence and exceptions |
| Revoke access upon termination | Credential/share revocation | Effective download/API deny |
| Track historical copy states | Processor evidence/attestation ledger | ACK vs. APPLIED vs. VERIFIED |

### 18.2. Contracts are one element, not enforcement

Contracts may restrict usage, yet sending raw phone numbers to the wrong vendor project remains an exposure to remediate. Test **actual test sink behavior**, not merely vendor API 200 responses or signed contracts.

### 18.3. Onward transfers and hidden recipients

SDKs may emit **device analytics, crash logs, and session replays** to subprocessors outside the primary connector. Mappings must list **direct and indirect recipients and data categories**, recording gaps as `UNKNOWN` instead of assuming “unseen means absent.”

### 18.4. Never use real personal data to test DLP

Test Restricted labels or phone patterns using **synthetic fixtures or vendor-approved test samples**, with zero live contacts, isolated accounts, and egress restrictions. Real production data requires separate formal approval and does not belong in routine tests.

## 19. Mapping events, Kafka-like brokers, CDC, and async flows

Event brokers rapidly replicate data across **keys, headers, payloads, retries, DLQs, compacted topics, mirrors, consumers, and warehouse sinks**. Mappings must trace where data is ingested and stored, not just the primary producer schema.

### 19.1. Control map for status events

~~~mermaid
flowchart TD
    A[Order service] --> B[Minimal event mapper]
    B --> C[Schema and classification guard]
    C --> D[Authorized producer identity]
    D --> E[Status topic]
    E --> F[Approved partner consumer]
    E --> G[BI aggregate consumer]
    E --> H[Retry / DLQ / archive]
    I[Event field contract and owner policy] --> B
    I --> C
    I --> F
    I --> G
    J[Deletion/restriction decisions] --> H
~~~

### 19.2. Target-specific rules

| Target | Control | Test |
| --- | --- | --- |
| Producer DTO | Explicit allowed field set | Extra `recipientPhone` triggers FAIL |
| Kafka key/header | Minimal non-PII routing refs | Fake token/phone marker absent |
| Topic ACL | Producer/consumer role grants | Unauthorized subscriber DENY |
| Schema registry | Version compatibility + privacy review | New optional PII triggers gate |
| CDC raw lane | Restricted access/field projection | Status consumer cannot read raw lane |
| Retry/DLQ | Bounded payload, retention, ACL | Errors never dump raw events |
| Replay | Current policy/consent/deletion lookup | Old V1 cannot resurrect banned fields |
| Mirror/cross-region | Classification/encryption/recipient mapping | Permission and lifecycle parity |
| BI consumer | Aggregated projection, no bulk raw | Query/warehouse role tests |

### 19.3. Backward-compatible does not mean privacy-compatible

An optional contact field might not break older parsers while widening **what recipients can learn**. Control mappings must tie schema diffs to **purpose/field/recipient approvals**, not merely semver checks.

### 19.4. ACKs and retries

A broker ACK confirms protocol delivery by the producer, not compliant use by consumers/recipients. Workers retrying older payloads after policy updates need **re-projection/current decision rechecks** and idempotency. Never substitute `QUEUED` for `VERIFIED`.

### 19.5. DLQs are data targets

When exception text and original events land in a DLQ, they become copies requiring an **owner, sensitivity label, access control, retention, and disposal**. Test that dead-letter handling never writes raw PII into logs or dashboards.

## 20. Mapping logs, telemetry, monitoring, and DLP

A security or compliance platform can accumulate sensitive data while scanning sensitive data. Control mapping must **minimize data held in observability**, avoiding creation of a new PII warehouse.

### 20.1. Log control matrix

| Anti-pattern to avoid | Control | Verification method |
| --- | --- | --- |
| Raw request/response bodies | Safe event logging and boundary redaction | Synthetic marker absent in logs |
| Authorization/JWT/cookies | Header allowlist and secret scrubbing | Fake secret absent in APM |
| Phone/email/`orderRef` in metric labels | Low-cardinality categorization | Metrics schema/config inspection |
| Full SQL bind params | Parameter logging policy | Synthetic query not emitted raw |
| Raw DLP matched excerpts | Metadata-only alert template | Alert sink holds `ruleCode`, not value |
| AI prompt/completion logging | Provider/agent log config and DTO | Synthetic secret not duplicated |
| Sensitive exception stacks | Safe error codes and `traceRef` | Error path integration test |
| Accidental deep debug capture | Feature/role/timebound controls | No uncontrolled full capture |
| PII in third-party telemetry | Vendor/egress data policy | Network destination verification |
| Logs retained beyond policy | Retention and hold decisions | Per-target expiry/copy evidence |

### 20.2. Sufficient observability without storing raw values

~~~json
{
  "controlRef": "CTRL-LOG-MIN-003",
  "assetCategory": "shipment_status",
  "policyVersion": "DATA-MIN-V5",
  "outcome": "REJECTED_UNAPPROVED_FIELD",
  "fieldCategory": "personal.contact",
  "unexpectedFieldCount": 1,
  "evidenceRef": "SYN-EVID-LOG-041"
}
~~~

This is a fictional event. Avoid storing raw values, `customerRef`, or unique `orderRef` values in labels; even refs require access controls and retention.

### 20.3. Detector coverage and failure modes

If DLP cannot scan encrypted files or nested archives, it should return **UNSCANNABLE/UNKNOWN**, never “CLEAN.” Zero alerts while a scanner is offline proves zero nothing about PII absence. Mappings include **scanner health, coverage, sampling, unsupported formats, and escalation**.

### 20.4. Distinguish detection from prevention

A DLP detector firing `MATCH` while an SMTP test sink still receives MIME bytes is an **enforcement FAIL**, even if the alert dashboard displays “Blocked.” Mappings record **tests on actual delivery outcomes**, not just pattern matches.

### 20.5. Incident logging requires a distinct decision

Temporary forensic logging may be justified, yet demands **scope, rationale, approved audience, restricted vault storage, TTL/hold, and review**; never enable raw production capture indefinitely.

## 21. Mapping AI, RAG, OCR, unstructured data, and derived copies

AI/RAG pipelines readily create copies in **prompts/contexts, vector embeddings, tool outputs, OCR extracts, evaluation corpora, and provider logs**. Control mapping must govern **inputs before they reach the model**, not only check model outputs.

### 21.1. Boundary control map

| Data path | Objective | Controls/evidence |
| --- | --- | --- |
| Source→OCR | Extract only what is necessary | Data category review, discard raw if unneeded |
| OCR→search | Labels/ACLs follow derived text | Test query permissions and deletes |
| Search→RAG retriever | Only authorized tenant/case/docs | Scoped retrieval and negative probes |
| Tool→prompt | Omit full profiles when status suffices | Field/row context projection |
| Prompt→provider | Approved recipient and purpose | Network/API payload tests, contract |
| Model output→user | Prevent leaking others’ data | Authorization and output DLP |
| Embeddings/chunks | Govern linkability/lifecycle | Index ACLs, per-subject delete checks |
| Evaluation/training | No default use of raw production data | Synthetic fixture/provenance review |
| Telemetry/caches | Prompts not logged raw | Safe logging and provider retention |

### 21.2. Prompt instructions do not replace controls

Telling a model “do not output phone numbers” does not stop **phone numbers from entering prompts or provider logs**. Test **tool boundaries and outbound data flows**, not just model answers.

### 21.3. Never assume embeddings are anonymous

Embeddings can remain linked to sources and retain metadata/identifiers; classification, sharing, and deletion still require assessment. Tokens or hashes also remain linkable while a mapping vault exists.

### 21.4. OCR hidden layers and binary metadata

A visually redacted PDF may keep markers in its text layer or annotations, and images can keep EXIF coordinates. Mappings require **content/metadata validation** per format and explicit reporting of unsupported scanner capabilities.

### 21.5. Provider changes and model versions

Changing models, AI vendors, regions, or tool integrations changes recipients and data handling, demanding **owner, security/privacy, and processor review per charter**, fresh evidence, and a rollback plan. Never reuse prior approvals out of scope.

## 22. Mapping non-production, development, and testing data

Non-production environments may hold **production snapshots, CI artifacts, seed datasets, screenshots, test PDFs, monitoring logs, and model evaluation sets**. Labels and lifecycle obligations do not vanish when data is copied into a test project.

### 22.1. Test data controls

| Requirement | Control | Verification |
| --- | --- | --- |
| No production PII in routine tests | Synthetic fixture generator/source gate | Data provenance assertion |
| No unrestricted DB clone imports | Approval and restricted sandbox | Environment import logs |
| Transformed data resists trivial re-ID | Risk assessment/mapping separation | Scoped linkability testing |
| Test sinks never email live recipients | Isolated SMTP/HTTP/network egress | No-forward effective probes |
| CI artifacts hold no raw secrets | Artifact/log minimization | Fake token/PII marker checks |
| Test accounts lack prod grants | Environment identity isolation | Cross-env access denied |
| QA datasets have retention | Ephemeral cleanup/owner | Per-target disposal evidence |
| Synthetic labeled where needed | Fixture metadata/categorization | Role and storage controls |

### 22.2. Never confuse pseudonymization with anonymization

Replacing names with random IDs while retaining **exact addresses, order history, and device IDs** allows record linkage. If production data must be used under approved scope, enforce **minimization, approval, restricted access, and transformed-copy/retention verification**; this module strongly favors synthetic data.

### 22.3. Lifecycle of the tests themselves

Fixtures left behind after CI in object buckets, email sinks, quarantines, snapshots, or logs need cleanup. A test suite validating deletion while preserving raw test payloads forever is inconsistent by design.

### 22.4. Environment-specific evidence

Passing a local mock tests unit logic, not cloud IAM or external vendors. Clearly distinguish **unit/integration/staging/effective production monitoring** and their limits; never emit live production data externally to test production DLP.

## 23. Mapping retention, holds, correction, deletion, and data subject flows

Retention and data subject rights require **per-target decisions under applicable rules**, never collapsed into a single boolean `delete=true`. Do not invent statutory timeframes or assume all backups must be purged immediately.

### 23.1. Control objectives and mappings

| Objective | Controls | Test |
| --- | --- | --- |
| Keep data strictly per purpose/policy | Per-category retention decisions | Trigger/age/version tests |
| Scope retained exceptions | Hold/retention exception ledger | Right asset, reason, access, review |
| Prevent restricted data use for banned purposes | Purpose-bound authorization | Analytics/AI jobs denied |
| Propagate corrections accurately | Authoritative source + derived reconciliation | Cache/search/vendor consistency |
| Delete right subject/tenant | Verified identity + scoped target plan | Same `localRef` A/B negative test |
| Avoid blindly erasing protected evidence | Applicable exception decisions | Narrow preserved copy, no broad access |
| Prevent stream resurrection | Replay guard/current decision check | V1 event post-deletion rejected |
| Report vendor task states honestly | Processor request and callback ledger | ACK vs. APPLIED vs. VERIFIED |
| Access exports omit other subjects | Field/row projection + secure delivery | Actual export bytes/recipient deny |
| Restores honor current decisions | Restore reconciliation gate | Effective serving post-restore |

### 23.2. Data subject workflows and control mapping

A request flows through **identity verification, policy applicability, subject resolution, field decisions, source/derived copies, processor tasks, and secure delivery**. Mappings name actors/owners per control. **Identity verified** does not prove **all targets deleted**, just as **export generated** does not prove it reached the rightful recipient.

### 23.3. Holds override certain operations, not all purposes

An invoice preserved under valid authority might not be deleted at a given time, yet marketing or AI training uses of it may still have to stop. Test **asset/field/purpose-specific holds**, not blanket account preservation.

### 23.4. Per-target status

~~~text
Approved scoped request:
  source customer field   VERIFIED
  cache                    INVALIDATED / VERIFIED
  search index             PENDING
  analytics export         APPLIED_REPORTED
  vendor support SaaS      ACK_ONLY
  invoice evidence         APPROVED_EXCEPTION
  backup restore gate      UNKNOWN

Overall result: PARTIAL with owner/evidence limits.
~~~

Vendor ACKs or HTTP 202 responses do not prove copies were disposed. `PARTIAL`/`UNKNOWN` states carry governance value and must drive follow-up actions.

### 23.5. Control mapping cannot make legal determinations for authorized authorities

Applicability, lawful holds, obligations, and deadlines demand **legal/privacy/records-approved `policyRefs`**. A technical control matrix cannot replace legal interpretation or contractual decisions.

## 24. Mapping backups, replicas, restores, and business continuity

Backups and replicas easily lose tags, IAM restrictions, or current deletion decisions. Dedicated mapping entries must cover **replication paths, destination accounts/regions, key/access policies, retention, and restores**.

### 24.1. Backup control matrix

| Risk | Control | Evidence/test |
| --- | --- | --- |
| Unencrypted backup / wrong key scope | KMS/key policies and encrypted backups | Key/decrypt role probes |
| Cross-region replica sent unapproved | Destination region/account allowlist | Replication config + effective target |
| Restore revives deleted data | Current-decision reconciliation pre-serving | Synthetic restoration drill |
| Snapshot revives stale IAM grants | Reapply permissions and audit | Unauthorized actor denied |
| Replica loses classification tag | Label/metadata propagation | Tag and content category checks |
| Expired retention yet versions persist | Per-target lifecycle reconciliation | Object versions inventory |
| Backup hold conflicts with deletion | Scoped decisions and access controls | Exception/evidence report |
| DR runbook skips verification | Release gate prior to traffic | Verified restoration state |
| Third-party backup status unknown | Processor/custodian evidence | UNKNOWN and escalation |

### 24.2. Restore gate enforcing current policies

~~~mermaid
flowchart TD
    A[Restore snapshot] --> B[Load current authoritative data decisions]
    B --> C[Reapply deletion/correction/consent/restriction]
    C --> D[Rebuild minimal projections and access policy]
    D --> E[Verify effective reads, keys and exports]
    E --> F{Coverage and outcome acceptable?}
    F -->|Yes| G[Allow serving scoped data]
    F -->|No| H[Isolate affected targets and escalate]
~~~

### 24.3. Do not infer backup deletion from source deletion

An API DELETE in PostgreSQL does not immediately purge object snapshots, vendor archives, or downloaded CSVs. Mappings specify **method, policy, target, verification capability, and timeline rules**, keeping `UNKNOWN` whenever unconfirmed.

### 24.4. Restoration evidence differs from backup existence

A backup job returning `SUCCESS` proves a snapshot was created within scope, not that it restores safely with privacy state intact. Restore drills validate **current policies, tenant/role checks, key controls, historical log/queue reconciliation, and serving gates**.

### 24.5. RTO/RPO do not waive security/privacy controls

Recovery targets serve availability, not an exemption to weaken access control or resurrect erased data. When business continuity conflicts arise, record **approved risk decisions and compensating controls**, never opening full historical data post-restore by default.

## 25. Classifying preventive, detective, corrective, and recovery controls

Mappings must clarify whether a control **reduces error likelihood**, only **detects**, **remediates**, or aids **post-incident recovery**. Never present a detective control as proof that an exposure was prevented.

### 25.1. Functional classification

| Control family | Examples | What it can prove | What it cannot prove alone |
| --- | --- | --- | --- |
| Preventive | Typed DTO, ABAC, field allowlist, egress deny | Unauthorized action blockable pre-boundary | Absence of historical copies |
| Detective | DLP scan, schema drift alert, SIEM rule | Match/violation observed within coverage | Bytes never left the system |
| Corrective | Revoke grant, reproject event, sanitize logs | One bug/processing path fixed | Vendor archives are clean |
| Recovery | Restore policy reconciliation, incident runbook | Safe state restored post-incident | Every snapshot was verified |
| Compensating | Two-person manual review during outage | Risk bounded under interim scope | Primary control repaired |
| Deterrent/administrative | Training, approved SOP, owner sign-off | Raises disciplined operation likelihood | Actual runtime enforcement |
| Monitoring/assurance | Control probes, evidence review, audits | Proves state within observation scope | Continuous coverage where blind spots exist |

### 25.2. Partner webhook illustration

**Preventive:** status-only producer DTO, gateway allowlist, recipient auth. **Detective:** payload scan alerting unknown fields. **Corrective:** disable route, drop extra fields, assess vendor copies. **Recovery:** replay/reconcile under current policy, restore snapshot if needed without resurrecting deleted data.

A scanner alert **never replaces a preventive DTO**; a new hotfix **never erases bytes already emitted**.

### 25.3. Not every objective needs every control type

Defense-in-depth depends on **risk, expected impact, cost, latency, criticality, and existing safeguards**. A low-linkage Public field need not undergo the same scrutiny as Restricted IDs. Risk owners supply rationale and evidence rather than mechanically counting tools.

### 25.4. Common-mode failure

If schema validation, DLP, and logging all depend on a serializer that skips nested fields, all three can miss together. Test **independent sink observers, nested negative fixtures, and alternate transport paths** to guard against false assurance.

## 26. Coverage matrix and calculating control gaps

“100% mapped” is misleading if the denominator includes only known assets. Each mapping may still lack **implementation, tests, evidence, ownership, or actual paths**. Measure each dimension separately.

### 26.1. Independent status dimensions

| Dimension | Illustrative states | Meaning |
| --- | --- | --- |
| Requirement coverage | LINKED / UNMAPPED / NOT_APPLICABLE_REVIEWED | Mapped per applicability? |
| Asset coverage | INVENTORIED / PARTIAL / UNKNOWN | Sources/copies discovered? |
| Control design | DRAFT / APPROVED / REJECTED | Design approved? |
| Implementation | NOT_STARTED / DEPLOYED / STALE | Control present? |
| Verification | NOT_TESTED / PASS / FAIL / UNSUPPORTED | Effective test outcome |
| Evidence freshness | CURRENT / EXPIRED / UNKNOWN | Still valid? |
| Target lifecycle | APPLIED / VERIFIED / PENDING / EXCEPTION | Corrective/deletion status |
| Exception | NONE / ACTIVE_SCOPED / EXPIRED / IN_DISPUTE | Risk acceptance validity |
| Residual risk | REVIEWED / OPEN / UNKNOWN | Remaining risk |

Never synthesize a single boolean `protected=true` across these columns without explicit **pass criteria and dependency rules**.

### 26.2. Meaningful grouped coverage

~~~text
Known requirements R = {R1, R2, ..., Rn}
Known applicable asset-paths A = {A1, A2, ..., Am}
Mappings M = specific tuples (requirement, path, purpose, action, target)

Coverage questions:
  1. Every applicable requirement has at least one designed mapping?
  2. Every material data path has required controls?
  3. Every high-risk mapping has current implementation evidence?
  4. Every claimed effective control has passing tests at its boundary?
  5. All exceptions are valid and time/scoped?
  6. Shadow/unknown paths are called out, not assumed absent?
~~~

When reporting percentages, state **applicable verified mappings / known applicable mappings** per category, disclosing the **known-scope denominator and inventory confidence** rather than labeling it an enterprise protection rate.

### 26.3. Finding classes

- **UNMAPPED_REQUIREMENT:** Effective rule lacks a control objective/mapping.
- **UNOWNED_ASSET:** Asset/copy exists with empty owner.
- **ORPHAN_CONTROL:** Tool/config exists without a clear objective or approved purpose.
- **IMPLEMENTATION_MISSING:** Mapping is designed yet unimplemented.
- **TEST_MISSING:** Deployed in reality yet lacks a test oracle.
- **EVIDENCE_STALE:** Tests passed on older schemas/engines.
- **INEFFECTIVE_CONTROL:** Unit logic passed yet disallowed bytes reached the target.
- **CONFLICTING_CONTROLS:** One layer ALLOWs while another DENYs without clear precedence.
- **UNKNOWN_RECIPIENT:** New SDK/vendor/subprocessor absent from inventory.
- **EXCEPTION_EXPIRED:** Risk acceptance has lapsed.
- **UNVERIFIED_COPY:** Source modified/deleted while derived/backup/vendor copies remain unverified.

### 26.4. Misleading metrics to avoid

Do not sum **DLP rule counts, IAM roles, and encrypted buckets** into an assurance score. An encrypted database with 100 policies alongside one public export can remain a severe exposure. Prioritize **risk-weighted findings, actual control outcomes, and unresolved exposures**.

### 26.5. Coverage must expand dynamically as the asset graph grows

Whenever a new event consumer, region, or SDK plugin appears, the **unmapped path** must drop coverage to `REVIEW`/`PARTIAL` rather than preserving 100% from a stale snapshot.

## 27. Test oracles and evidence for control mapping

A test oracle defines **expected correctness** independently of the system under test. Reporting “control enabled” does not prove data usage was actually bounded.

### 27.1. Illustrative evidence hierarchy

| Evidence source | Strength | Limitation |
| --- | --- | --- |
| Design approval | Scope/risk/authority vetted | Not yet operating |
| Policy-as-code lint | Valid syntax/fields | Unaware of true source purpose |
| Unit test | Function evaluates fixtures properly | Does not prove transport |
| Integration test | Real adapters/components respond properly | May omit full pipeline |
| Independent sink probe | Shows whether recipient received bytes | Specific to sink/time/channel |
| IAM/DB effective access probe | Actor/role denied within scope | Caches/alternate paths may remain |
| DLP/monitoring alert | Detector observes violations | Scanners may sample/have false negatives |
| Storage lifecycle audit | Target reports disposal/retention | Other copies unverified |
| Backup restore drill | Gate/reconciliation in lab | Other snapshots/regions uncovered |
| Vendor confirmation | Info per vendor contract/scope | Not independent proof across all backups |
| Production-safe metrics | Runtime trends/drift/coverage | Must omit raw PII; subject to sampling |

### 27.2. Synthetic fixtures must have ground truth

Use **SYN-TENANT-A, SYN-TENANT-B sharing local `orderRef`, fake token markers, synthetic Restricted PDFs, status events with extra fields, and unapproved test recipients**. Never use real phone numbers, production JWTs, real customers, or live emails to test DLP or rights flows.

### 27.3. Negative tests often outweigh “happy-path PASS”

Proving A can read A is necessary, yet **proving A cannot read B’s matching ID** uncovers tenant isolation flaws. Likewise, email policies must test **To/Cc/Bcc/group aliases**, object ACLs must test anonymous reads, and DLP must confirm encrypted/unsupported files yield `UNKNOWN`.

### 27.4. Claim only what was actually tested

A sandbox scanner test does not prove **live SaaS remote configurations**, a DB permission probe does not prove **API caches**, and a source DELETE does not prove **vendor copies**. Record **`assuranceScope`, environment, version, method, `observedAt`, and limitations**.

### 27.5. Test evidence must not become a raw data dump

Screenshots, SQL outputs, and raw HTTP bodies can leak PII. Record **`caseRef`, `fieldCategory`, safe action, counts/bands, `evidenceRef`, and synthetic hashes**. When raw forensic content is unavoidable, store it in a restricted vault with ACLs, purpose, and retention—never attached to general tickets.

## 28. YAML policy-as-code: control mapping contract

This pseudo-YAML illustrates how to model **mapping rules, technical controls, tests, ownership, and failures**. It is not native syntax for Spring Security, AWS, Kafka, or any GRC tool.

~~~yaml
policy_id: classification_minimization_control_mapping
version: 6
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_asset_owner: review_and_escalate
  unknown_data_classification: restrict_pending_review
  missing_approved_purpose: deny_new_collection
  unknown_field: reject_at_boundary
  unknown_recipient: deny_new_egress
  missing_implementation: gap
  missing_effectiveness_test: not_verified
  expired_evidence: review_required
  insufficient_scanner_coverage: unknown
  processor_ack_as_full_deletion: forbidden
  raw_personal_data_in_evidence: forbidden
  current_deletion_decision_before_restore: required

requirements:
  - requirement_ref: REQ-STATUS-MINIMAL-EGRESS
    source_ref: APPROVED-DATA-USE-CONTRACT-V3
    objective_ref: OBJ-PARTNER-STATUS-ONLY
    applicability:
      asset_ref: SHIPMENT-STATUS-EVENT
      purpose_ref: shipment_status_sync
      recipient_ref: SYN-STATUS-PARTNER
    allowed_fields:
      - partnerShipmentRef
      - status
      - occurredAt
    denied_categories:
      - personal.contact
      - precise_location
      - free_text
    required_controls:
      - control_ref: CTRL-PRODUCER-DTO
        kind: preventive
        enforcement_ref: ORDER-SERVICE-PRODUCER-V2
      - control_ref: CTRL-GATEWAY-SCHEMA
        kind: preventive
        enforcement_ref: PARTNER-EGRESS-V2
      - control_ref: CTRL-EGRESS-OBSERVABILITY
        kind: detective
        enforcement_ref: SAFE-DLP-METADATA
    test_case_refs:
      - TEST-UNEXPECTED-CONTACT-FIELD
      - TEST-OTHER-TENANT-SHIPMENT
      - TEST-EXTERNAL-SINK-PAYLOAD

  - requirement_ref: REQ-NO-RAW-CONTENT-LOGGING
    source_ref: APPROVED-LOG-DATA-POLICY-V4
    objective_ref: OBJ-TELEMETRY-METADATA-ONLY
    applicability:
      asset_ref: STATUS-API-OBSERVABILITY
      purpose_ref: operations_and_security_monitoring
    required_controls:
      - control_ref: CTRL-LOG-FIELD-ALLOWLIST
        kind: preventive
      - control_ref: CTRL-DLP-LOG-SCAN
        kind: detective
    test_case_refs:
      - TEST-FAKE-SECRET-ABSENT-APM
      - TEST-NO-RAW-PAYLOAD-ALERT

  - requirement_ref: REQ-NO-DELETION-RESURRECTION
    source_ref: APPROVED-DATA-LIFECYCLE-V3
    objective_ref: OBJ-CURRENT-DECISION-AT-RESTORE
    applicability:
      asset_ref: SHIPMENT-DATA-COPIES
      purpose_ref: restoration_and_recovery
    required_controls:
      - control_ref: CTRL-RESTORE-RECONCILIATION
        kind: recovery
      - control_ref: CTRL-REPLAY-LIFECYCLE-GUARD
        kind: preventive
    test_case_refs:
      - TEST-BACKUP-OLD-CONTACT-RECONCILE
      - TEST-KAFKA-V1-POST-DELETE

owners:
  data_owner_ref: LOGISTICS-DATA-OWNER
  implementation_custodian_ref: ORDER-PLATFORM
  security_review_ref: DATA-SECURITY
  assurance_owner_ref: DATA-GOVERNANCE-QA

assurance:
  require_synthetic_multitenant_cases: true
  require_independent_recipient_observation: true
  require_scope_and_evidence_version: true
  require_per_target_lifecycle_evidence: true
  report_unknown_paths: true
  review_on:
    - FIELD_SCHEMA_CHANGE
    - SOURCE_OR_RECIPIENT_CHANGE
    - CLASSIFICATION_CHANGE
    - PURPOSE_CHANGE
    - SDK_OR_DLP_ENGINE_CHANGE
    - RETENTION_OR_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - INCIDENT
    - BACKUP_RESTORE
~~~

### 28.1. YAML schemas must be tested, not just read

Implementations can use JSON Schema or typed configs to validate IDs, enums, referenced controls, required tests, and **referential integrity**. However, if the policy registry is merely documentation, it must be mapped onto **actual deployed configs and runtime evidence**.

### 28.2. An untested mapping cannot become VERIFIED

In YAML, a control listing **`test_case_refs`** without **test result evidence** remains `DESIGNED`/`PLANNED`. Never flip state automatically when CI defines a test case without executing it against the matching implementation version.

### 28.3. Decision-makers and implementers differ

Data owners approve purposes/fields, custodians configure DTOs/IAM/Kafka, and QA/security verify. Approval chains follow the governance charter; YAML does not magically confer admin authority to any caller passing a `roleRef`.

### 28.4. Pseudo-configuration does not apply literally to every tool

Do not assume synthetic enums like `restrict_pending_review` are literal vendor DLP or cloud policy flags. Teams must write explicit adapters/translators and test **proper mapping semantics**.

## 29. PostgreSQL: storing control mappings, targets, and evidence safely

A registry can use PostgreSQL to manage **requirements, controls, mappings, and verification outcomes** without storing raw personal data. The SQL below is an **illustrative design**, requiring hardening, authorization, and migrations for real use.

### 29.1. Definitions and mappings

~~~sql
CREATE TABLE governance_control (
    control_ref         TEXT PRIMARY KEY,
    objective_ref       TEXT NOT NULL,
    control_kind        TEXT NOT NULL,
    design_version      TEXT NOT NULL,
    accountable_owner_ref TEXT NOT NULL,
    review_state        TEXT NOT NULL,
    CHECK (control_kind IN (
      'PREVENTIVE','DETECTIVE','CORRECTIVE','RECOVERY','COMPENSATING'
    ))
);

CREATE TABLE governance_control_mapping (
    mapping_ref         TEXT PRIMARY KEY,
    requirement_ref     TEXT NOT NULL,
    asset_ref           TEXT NOT NULL,
    purpose_ref         TEXT NOT NULL,
    target_ref          TEXT NOT NULL,
    control_ref         TEXT NOT NULL
                        REFERENCES governance_control(control_ref),
    scope_version       TEXT NOT NULL,
    implementation_ref  TEXT,
    implementation_version TEXT,
    policy_version      TEXT NOT NULL,
    mapping_state       TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE governance_control_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    mapping_ref         TEXT NOT NULL
                        REFERENCES governance_control_mapping(mapping_ref),
    test_case_ref       TEXT NOT NULL,
    environment_ref     TEXT NOT NULL,
    implementation_version TEXT NOT NULL,
    method_ref          TEXT NOT NULL,
    result_code         TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    limitation_ref      TEXT,
    CHECK (result_code IN (
      'PASS','FAIL','PARTIAL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 29.2. Detecting mappings lacking implementations

~~~sql
SELECT mapping_ref, requirement_ref, asset_ref,
       purpose_ref, target_ref, control_ref, owner_ref
FROM governance_control_mapping
WHERE implementation_ref IS NULL
   OR mapping_state IN (
       'DESIGNED', 'IMPLEMENTATION_MISSING',
       'REVIEW_REQUIRED'
   )
ORDER BY owner_ref, asset_ref, mapping_ref;
~~~

This query finds only **existing mappings lacking implementation**. It does **not** catch unmapped requirements or uncataloged shadow assets. Reconcile against the **requirement registry and inventory graph** to detect unmapped/orphan items.

### 29.3. Detecting mappings lacking evidence

~~~sql
SELECT m.mapping_ref, m.requirement_ref,
       m.asset_ref, m.target_ref, m.control_ref
FROM governance_control_mapping AS m
WHERE NOT EXISTS (
    SELECT 1
    FROM governance_control_evidence AS e
    WHERE e.mapping_ref = m.mapping_ref
      AND e.result_code = 'PASS'
      AND e.implementation_version =
          m.implementation_version
);
~~~

Here **`scope_version`** describes data/purpose scope while **`implementation_version`** tracks the deployed version matching the evidence. This query only screens for a PASS matching version; production systems must still verify **freshness, environment, test methods, target coverage, and negative cases**. A PASS record may be stale or from the wrong environment without this query catching it.

### 29.4. Queries do not prove effectiveness on their own

Rows with `mappingState=VERIFIED` or evidence `PASS` could be recorded improperly. Real systems require **test provenance, trusted writers, immutable history/versioning, evidence validation**, and strict role restrictions. Never grant broad direct `INSERT` access to every owner or CI job.

### 29.5. Never store sensitive data in the evidence ledger

Refs themselves can be linkable and reveal data flows. Enforce **ACLs, encrypted storage, retention, access auditing, and scoped read APIs**. Avoid columns like `rawPayload`, `matchedText`, `documentBytes`, `customerEmail`, or `jwtToken`.

## 30. Java 17: conditional evaluation of mapping state

The Java example below models **approved scope, active implementation, and version-matched evidence**. It is **not a complete policy engine**, nor does it deploy controls into Spring Boot or the cloud.

### 30.1. Domain records

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum MappingState {
    DESIGNED,
    IMPLEMENTATION_MISSING,
    PENDING_VERIFICATION,
    VERIFIED_FOR_SCOPE,
    FAILED,
    REVIEW_REQUIRED
}

enum EvidenceResult {
    PASS, FAIL, PARTIAL, UNKNOWN, SKIPPED
}

record ControlScope(
        String assetRef,
        String purposeRef,
        String targetRef,
        String policyVersion) {}

record ControlBinding(
        String controlRef,
        ControlScope scope,
        String implementationRef,
        String implementationVersion,
        boolean ownerApproved,
        boolean currentAssignment) {}

record ControlEvidence(
        String controlRef,
        String targetRef,
        String implementationVersion,
        EvidenceResult result,
        Instant observedAt,
        boolean independentObserver) {}

record MappingAssessment(
        MappingState state,
        String reasonCode) {}
~~~

### 30.2. Simplified evaluation function

~~~java
import java.time.Instant;

public final class ControlMappingEvaluator {

    public MappingAssessment assess(
            ControlBinding binding,
            ControlEvidence evidence) {

        if (binding == null || binding.scope() == null
                || !binding.ownerApproved()) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "SCOPE_OR_APPROVAL_MISSING");
        }

        if (!binding.currentAssignment()) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "OWNER_ASSIGNMENT_STALE");
        }

        if (binding.implementationRef() == null
                || binding.implementationVersion() == null) {
            return new MappingAssessment(
                MappingState.IMPLEMENTATION_MISSING,
                "NO_IMPLEMENTATION");
        }

        if (evidence == null) {
            return new MappingAssessment(
                MappingState.PENDING_VERIFICATION,
                "EVIDENCE_MISSING");
        }

        if (!binding.controlRef().equals(evidence.controlRef())
                || !binding.scope().targetRef().equals(
                    evidence.targetRef())
                || !binding.implementationVersion().equals(
                    evidence.implementationVersion())) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "EVIDENCE_SCOPE_VERSION_MISMATCH");
        }

        if (evidence.result() == EvidenceResult.FAIL) {
            return new MappingAssessment(
                MappingState.FAILED,
                "CONTROL_TEST_FAILED");
        }

        if (evidence.result() != EvidenceResult.PASS
                || !evidence.independentObserver()) {
            return new MappingAssessment(
                MappingState.PENDING_VERIFICATION,
                "INSUFFICIENT_ASSURANCE");
        }

        return new MappingAssessment(
            MappingState.VERIFIED_FOR_SCOPE,
            "SUPPORTED_BY_TEST_EVIDENCE");
    }
}
~~~

### 30.3. Key nuances of the example

This method explicitly checks **binding, target, and implementation version**, requiring an independent observer before `VERIFIED_FOR_SCOPE`. Even so, it **does not yet** verify freshness/expiry, expected test suite completeness, environment, operation, recipient, multi-control dependencies, exceptions, owner charter authority, or cryptographic evidence signing.

### 30.4. Scope/version matching alone is insufficient

In production, a PASS from sandbox cannot stand in for production deployment; **`evidence.environment` and deployment identities** must match. The example stays brief to illustrate the logic without claiming production readiness.

### 30.5. Never trust client-supplied `ownerApproved`

The booleans `ownerApproved` and `currentAssignment` must be supplied by **trusted governance/identity services**; a client sending `true` in JSON holds zero authority. The API layer needs authz, transactions, `ownerRef`/version checks, audit logs, and anti-replay protection.

## 31. JUnit: testing missing, mismatched, and out-of-scope mappings

These illustrative JUnit Jupiter tests exercise the Java records from section 30. They do not run real deployments, yet guard against **declaring `VERIFIED` based solely on an approval/ACK or evidence from another version/target**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class ControlMappingEvaluatorTest {

    private final ControlMappingEvaluator evaluator =
            new ControlMappingEvaluator();

    private ControlBinding binding() {
        return new ControlBinding(
            "CTRL-PRODUCER-FIELD-ALLOWLIST",
            new ControlScope(
                "SHIPMENT-STATUS-EVENT",
                "shipment_status_sync",
                "SYN-STATUS-PARTNER",
                "POLICY-V5"),
            "ORDER-SERVICE-PRODUCER",
            "IMPL-V2",
            true, true);
    }

    private ControlEvidence evidence(
            String target,
            String impl,
            EvidenceResult result,
            boolean independent) {
        return new ControlEvidence(
            "CTRL-PRODUCER-FIELD-ALLOWLIST",
            target, impl, result,
            Instant.parse("2026-11-30T09:00:00Z"),
            independent);
    }

    @Test
    void matchingIndependentPassIsVerifiedForScope() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.VERIFIED_FOR_SCOPE,
            assessed.state());
    }

    @Test
    void missingEvidenceCannotBeVerified() {
        var assessed = evaluator.assess(binding(), null);
        assertEquals(
            MappingState.PENDING_VERIFICATION,
            assessed.state());
    }

    @Test
    void staleVersionForcesReview() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V1", EvidenceResult.PASS, true));
        assertEquals(
            "EVIDENCE_SCOPE_VERSION_MISMATCH",
            assessed.reasonCode());
    }

    @Test
    void wrongTargetDoesNotProveCoverage() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-OTHER-VENDOR",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.REVIEW_REQUIRED,
            assessed.state());
    }

    @Test
    void nonIndependentPassIsNotEnough() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, false));
        assertEquals(
            MappingState.PENDING_VERIFICATION,
            assessed.state());
    }

    @Test
    void failedTestRemainsFailed() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.FAIL, true));
        assertEquals(MappingState.FAILED, assessed.state());
    }

    @Test
    void unapprovedControlCannotBeVerified() {
        var b = binding();
        var notApproved = new ControlBinding(
            b.controlRef(), b.scope(), b.implementationRef(),
            b.implementationVersion(), false, true);
        var assessed = evaluator.assess(
            notApproved,
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.REVIEW_REQUIRED,
            assessed.state());
    }
}
~~~

### 31.1. Unit tests are not whole-system tests

These tests do not inspect actual webhook payloads, Kafka keys/headers, or DB authorization. E2E testing requires **independent sink observers, negative tenant tests, SDK/trace checks, and vendor copy status**.

### 31.2. Link test cases to requirements

Every assertion should map to **`controlRef`/`objectiveRef`/`requirementRef` and `targetRef`**; if a new test lacks an applicable mapping or a mapping lacks tests, CI should report a gap. Never infer coverage solely from generic test class names.

### 31.3. Test expected ALLOW paths too

Overly rigid policies break legitimate workflows. Include positive tests for **assigned courier contact reads** and **public status partner fields**; do not blindly block all data carrying a Restricted label.

### 31.4. Do not run builds in STEP 4

These examples are explanatory documentation, not committed source code. Note that builds/QA tools (**Java/Gradle/Python or STEP6 Content QA**) are not executed during this step, and no project files outside the assigned file pairs are modified.

## 32. CI/CD automation and detecting control mapping drift

Any change to source code, schemas, SDK configs, policies, vendors, or infrastructure can invalidate a mapping. Solid automation **surfaces affected controls/tests** without auto-approving sensitive scope changes.

~~~mermaid
flowchart TD
    A[Pull request / deployment / inventory event] --> B[Detect changed assets, fields, purposes]
    B --> C[Find impacted requirement and control mappings]
    C --> D{Mapping and owner valid?}
    D -->|No| E[Block/review unresolved gap]
    D -->|Yes| F[Run relevant synthetic tests]
    F --> G[Verify implementation/config scope]
    G --> H{Evidence current and PASS?}
    H -->|No| I[Fail or hold deployment per risk policy]
    H -->|Yes| J[Controlled rollout]
    J --> K[Runtime-safe coverage and drift monitoring]
    K --> L[Update evidence and owner review]
~~~

### 32.1. Recommended CI triggers

- New fields or nested properties, especially raw PII.
- Backward-compatible schema additions lacking purpose/recipient approval.
- New read models, DB views, `SELECT *` queries, or RLS updates.
- Changes to OAuth scopes, IAM roles, bucket ACLs, or object shares.
- Analytics SDK, autocapture, or session replay upgrades.
- Kafka CDC topic, DLQ, key/header, or consumer changes.
- New AI retrieval tools, models, providers, or regions.
- Logging/APM configurations enabling body capture.
- Retention/hold/backup/recovery pipeline changes.
- Owner assignment/delegation or risk policy changes.
- Data subject deletion/restriction or vendor integration updates.

### 32.2. Reference checks in CI

A linter can catch **mappings pointing to missing assets/controls, duplicate IDs, unknown enums, expired exceptions, evidence version mismatches, and unapproved recipients**. However, **linters cannot see actual runtime payloads** when code bypasses gateways; integration tests remain necessary.

### 32.3. Risk-tiered release gates

A critical data export leaking across tenants must **block release or trigger containment**. A low-risk metadata typo can follow standard review. Decision gates follow an **approved severity/risk policy**, not an arbitrary threshold invented identically for every organization.

### 32.4. Safe rollouts and rollbacks

Canaries should use **synthetic data and test sinks** alongside privacy-safe monitoring. Rolling back to older code or SDKs can re-enable autocapture or legacy retention behavior; mappings must cover **rollback tests and current policy reconciliation**, not just forward deployments.

### 32.5. Evidence freshness

A PASS on implementation V2 cannot cover V3 when behavior, recipients, or flags change. Systems should transition to **`REVIEW_REQUIRED`** upon version mismatch or expired review windows rather than reusing evidence indefinitely.

## 33. Monitoring, KPIs/KRIs, and reporting control effectiveness

Governance must measure **covered requirements/paths, active operating controls, actually passing negative tests, and remaining gaps**. Counting mapping rows or deployed security tools is insufficient.

### 33.1. Suggested metrics

| Metric | Interpretation | Caveat |
| --- | --- | --- |
| Applicable requirements mapped | Requirements mapped within known inventory | Denominator may omit new laws/contracts |
| Assets/copies with owner | Ownership coverage | Undiscovered shadow assets |
| Material paths with required controls | Path/purpose mapping coverage | New paths may lack catalog entries |
| High-risk controls with current tests | Assurance readiness | Test quality/coverage varies |
| Effective controls passing at boundary | Operating effectiveness | Sampling/window/version limits |
| Evidence stale/expired count | Risk of relying on outdated proof | Needs risk-based SLAs |
| Unmapped new fields and recipients | Drift backlog | Discovery may be incomplete |
| Exceptions expiring or past review | Risk governance | Some exceptions intentionally scoped |
| Wrong-tenant negative test failures | Authorization regression | Lab fixtures are not exhaustive |
| DLP detector coverage and false negatives | Blind-spot risk | Limited ground truth |
| Actual external egress violations | Unapproved data movement | Counts do not capture full impact |
| Raw PII logging findings | Excess telemetry | Log scanners can miss encoded/hidden formats |
| Deletion/correction targets unresolved | Lifecycle debt | Vendor backup proof is bounded |
| Restore reconciliation failures | Data resurrection exposure | Test snapshots vary |
| Time to contain failed control | Incident responsiveness | Depends on severity/criticality |
| Reopened mappings post-deployment | Drift and audit quality | Reopening may reflect healthy detection |
| Unknown recipients/processors | External visibility | Zero might indicate weak discovery |
| Findings closed with retest evidence | Remediation quality | Requires independent observer |

### 33.2. Never score solely by control count

An application boasting 20 rules while missing **cross-tenant authorization** can be far riskier than one with 5 strong effective controls. Severity, criticality, and **exposure potential** must drive priority. Do not invent an enterprise-wide “compliance score” from row counts.

### 33.3. Monitoring must not hoard sensitive data

Metric labels should stay bounded to **service, `objectiveRef`, `controlCategory`, outcome, environment, timeframe, and version**; avoid raw `customerId`, email, phone, tokens, or sensitive document paths. Alerts should contain only **safe `findingRef`/`evidenceRef` pointers and access-controlled runbook links**.

### 33.4. Coverage confidence must accompany status

A dashboard reporting 98% PASS across executed tests while scanners skip encrypted PDFs or agents ignore BYOD endpoints is incomplete. Reports must state **supported formats, sampled fraction, unscanned volume, unowned assets, and unknown recipients**, never turning zero alerts into proof of safety.

### 33.5. When must a control mapping report be revisited?

- After an incident, near miss, or DLP finding.
- After changes to purpose, classification, schema, IAM, SDKs, or vendors.
- Whenever a new source or derived copy appears.
- When regulations/contracts update under owner approval.
- When evidence expires, test environments shift, or production versions drift.
- Following restores, replays, retention exceptions, or subject deletions.
- When owners, delegates, or custodians change roles.

## 34. Managing exceptions, compensating controls, and risk acceptance

Some controls cannot yet be fully enforced due to legacy systems, availability constraints, vendor limits, or lawful preservation. Mappings must record **authorized, scoped, time-bound exceptions and remediation plans**, never flipping control state to PASS.

### 34.1. Illustrative exception record

~~~yaml
exceptionRef: SYN-MAP-EXCEPTION-041
affectedMappingRef: MAP-LEGACY-SUPPORT-EXPORT
reasonCode: LEGACY_EXPORTER_CANNOT_FIELD_FILTER
riskCategory: excess_data_export
approvedScope:
  assetRef: SYN-SUPPORT-DATASET
  purposeRef: approved_case_migration
  recipientRef: RESTRICTED-MIGRATION-SINK
  allowedTimeWindowRef: SYN-MIGRATION-WINDOW
  maxRecordScopeRef: BOUNDED_APPROVED_CASES
compensatingControls:
  - RESTRICTED_OPERATOR_ROLE
  - SECOND_REVIEW_BEFORE_EGRESS
  - EXTERNAL_NETWORK_DENY_EXCEPT_TEST_SINK
  - ENCRYPTED_TEMP_FILE_WITH_EXPIRY
ownerRef: SYN-SUPPORT-DATA-OWNER
reviewAuthorityRef: DATA-SECURITY-REVIEW
expiresAt: null
expiryRuleRef: TIMEBOUND_APPROVAL_REQUIRED
remediationRef: REPLACE-LEGACY-EXPORTER
verificationState: PENDING
~~~

Setting `expiresAt` to `null` alongside **`TIMEBOUND_APPROVAL_REQUIRED`** intentionally marks **a record not yet eligible for activation**, rather than granting an indefinite exception. Production validators must block `ACTIVE` status without a valid expiry under risk policy.

### 34.2. Conditions to verify

- Who holds approval authority, and are there any **conflicts of interest**?
- Does the exception specify exact **asset/field/purpose/actor/recipient/time**?
- Are **compensating controls** operating at observable boundaries?
- Are expiry/review triggers, remediation owner, and justification present?
- Can an exception for A be abused for B or other use cases?
- Is emergency revocation possible if findings spike?
- Is compensating control evidence independently tested?
- Upon expiry, do default restrictions automatically resume?

### 34.3. Risk acceptance does not erase findings

An accepted risk still exists and warrants management visibility; never scrub **`UNKNOWN` data copies, failed tests, or stale policies** from dashboards. Distinguish **`ACTIVE_EXCEPTION`** from **`VERIFIED_CONTROL`**.

### 34.4. Legal/retention holds are not unlimited access exceptions

A protected invoice retained under valid authority may remain undeleted, yet marketing, AI training, and bulk exports must still be blocked from using it. Mappings separate **preserve** from **serve/share/process**.

### 34.5. Compensating controls must address the actual risk

If the risk is **full PII sent to a vendor**, emailing an owner alert does not replace blocking egress. Effective alternatives might combine **manual review, destination isolation, bounded field projections, and narrow time-bound approvals**. Select compensating controls via risk assessment, not to check a `compensating=true` box.

## 35. Mapping governance lifecycle: review, retirement, and handover

A control mapping is valid only within its **scope/version/time**. It requires an end-to-end lifecycle workflow rather than a static spreadsheet.

### 35.1. Governance state machine

~~~mermaid
flowchart TD
    A[DRAFT] --> B[REVIEW_REQUIRED]
    B --> C{Approved design and ownership?}
    C -->|No| D[REJECTED / REMEDIATION]
    C -->|Yes| E[APPROVED_DESIGN]
    E --> F[IMPLEMENTATION_IN_PROGRESS]
    F --> G[DEPLOYED_PENDING_VERIFICATION]
    G --> H{Effective tests and coverage?}
    H -->|Pass for scope| I[VERIFIED_FOR_SCOPE]
    H -->|Failure| J[FAILED / REMEDIATION]
    H -->|Incomplete| K[PARTIAL / UNKNOWN]
    I --> L[MONITOR / CHANGE REVIEW]
    L --> B
    D --> B
    J --> F
    K --> G
    I --> M[RETIRED_WITH_DISPOSITION]
~~~

### 35.2. Review triggers must have grounded sources

If SDK V4 introduces a new collector, mapping demands **asset/path coverage review**. If source classification changes, review **recipients, IAM, masking, and retention**. When an owner changes roles, revalidate pending approvals and delegations. Never auto-renew review timestamps simply because a cron job ran.

### 35.3. Handover between data owner and custodian

A mapping may involve a **business data owner, technical custodian, assurance owner, and exception reviewer**. Handover must transfer **active controls, implementations, failed tests, external dependencies, exceptions, unresolved copies, and upcoming review triggers**—not merely overwrite `ownerRef`.

### 35.4. Retirement does not mean recklessly deleting evidence

When an API or vendor integration shuts down, verify **egress stops, grants are revoked, and temp files/exports/historical copies follow lifecycle policy**. Never wipe decision ledgers just to make dashboards look tidy, yet never hold sensitive raw payloads indefinitely under an audit excuse.

### 35.5. Control dependencies and rollout sequencing

If a new policy depends on field tags while Kafka tag propagation is not yet live, enabling enforcement prematurely can cause false blocks or silent misses. Mappings should capture **prerequisite controls, rollout/rollback plans, migrations, shadow tests, and safe failure behaviors**.

## 36. Playbook when control mappings fail or controls prove ineffective

A control may be **properly mapped yet undeployed**, **deployed with the wrong scope**, or **backed by old evidence after runtime drift**. Classify the failure before fixing it.

### 36.1. Failure taxonomy

| Finding | Example | Next action |
| --- | --- | --- |
| Design gap | No objective for raw prompt logs | Policy/owner review |
| Mapping gap | New Kafka consumer unmapped | Inventory/mapping update |
| Ownership gap | Backup copy lacks a custodian | Assign and restrict |
| Implementation gap | Policy YAML merged, gateway never loaded it | Deployment/config fix |
| Operating failure | Gateway logs BLOCK yet sink gets bytes | Contain/repair adapter |
| Evidence gap | No independent E2E test | Add test/verification |
| Freshness gap | Tested on SDK V2, running V3 in prod | Rerun effective tests |
| Policy conflict | Owner allows while security denies | Resolve precedence/escalate |
| Privacy leak in evidence | DLP alert contains raw phone | Minimize/restrict logs |
| Lifecycle gap | Source deleted, search copy still served | Per-target remediation |
| Vendor gap | Processor ACK only, backups unknown | Scope limitations and follow-up |
| Recovery gap | Restore revives old consent | Fix restore gate |

### 36.2. Incident and remediation sequence

1. **Identify affected requirements/controls/assets/purposes/recipients** via `mappingRef`.
2. **Assess real exposure** (synthetic defect only vs. real production risk).
3. **Contain unsafe paths:** block outbound egress, revoke grants, halt bypasses, isolate restore traffic.
4. **Avoid new exposure during investigation:** use metadata-only tickets and restricted raw vaults where necessary.
5. **Determine root cause:** policy design, stale catalog, auth context, serializer, SDK, collector, or vendor.
6. **Evaluate dependencies:** shared serializers/agents may impact other paths.
7. **Locate actual recipients/copies:** DBs, APIs, brokers/DLQs, logs, SaaS, backups, and AI indexes.
8. **Assign decision and technical remediation owners**; involve legal/privacy reviews where applicable.
9. **Fix at the right boundary:** minimize at producer, tighten IAM/schemas, fix logging, update lifecycle jobs.
10. **Run negative/positive regression** using synthetic fixtures and independent observers.
11. **Reconcile historical artifacts:** provider archives, replay queues, search, restores, target dispositions.
12. **Update mapping/evidence** bound to the exact implementation version and time window.
13. **Report residual `PARTIAL`/`UNKNOWN`** states and owned remediation backlog.
14. **Review the governance gap:** why the new path escaped prior mapping/testing.
15. **Never close merely because alerts stop;** verify collector health and actual enforcement.

### 36.3. A safe finding record

~~~json
{
  "findingRef": "SYN-CONTROL-FINDING-041",
  "mappingRef": "MAP-STATUS-PARTNER-V2",
  "controlRef": "CTRL-EGRESS-SCHEMA-CHECK",
  "assetRef": "SHIPMENT-STATUS-EVENT",
  "riskCategory": "EXCESS_FIELD_SHARING",
  "failureStage": "ENFORCEMENT",
  "observedOutcome": "SYNTHETIC_CONTACT_REACHED_DENIED_SINK",
  "policyVersion": "DATA-MIN-V5",
  "implementationVersion": "GATEWAY-V2",
  "evidenceRef": "SYN-RESTRICTED-EVIDENCE-041",
  "ownerRef": "LOGISTICS-DATA-OWNER",
  "state": "REMEDIATION_REQUIRED"
}
~~~

This is **synthetic example data**. Never place raw phone numbers, document bytes, or bearer tokens into tickets, Slack, or CI reports.

### 36.4. Never infer legal obligations from a finding alone

Notifications, deadlines, and incident thresholds depend on **applicable legal/contractual policies and designated authorities**. A synthetic test failure differs from a verified real-world data disclosure; evaluate source, scope, and evidence carefully.

## 37. Case study: Control mapping for a logistics platform’s “Status Intelligence”

### 37.1. Simulated system

A multi-tenant Spring Boot platform manages **Shipment, Customer, DeliveryProof, and courier assignments**. It includes a REST status API, mobile SDK, Kafka/CDC, BI, support SaaS, an AI assistant, APM, and backups.

~~~text
Operational source:
  tenantRef, orderRef, status, recipientPhone,
  deliveryAddress, deliveryNote, exactLocation,
  proofDocumentRef, paymentRef

Approved use cases:
  Courier fulfilling assigned delivery:
    bounded contact/address where task requires
  Customer status lookup:
    status and authorized summary
  Partner status sync:
    partnerShipmentRef + status + occurredAt
  Status Intelligence analytics:
    zone + statusCategory + timeBucket + counts
~~~

Prior to mapping, a data engineer planned to stream the **full `OrderEntity`** to analytics SaaS “for future flexibility.” DLP detects phone numbers yet does not block them; APM also captures request bodies.

### 37.2. Requirements and data contracts

| RequirementRef | Objective | Scope |
| --- | --- | --- |
| REQ-OWN-001 | Read assigned tenant/resource only | Courier/support access |
| REQ-MIN-002 | Only needed status fields sent to partner | Status webhook |
| REQ-MIN-003 | Analytics gets aggregates, no raw contacts | BI vendor |
| REQ-LABEL-004 | Sensitive labels follow source/derived | PDF/OCR/search |
| REQ-LOG-005 | No raw phone/tokens in logs | API/APM/DLP |
| REQ-RET-006 | Per-target lifecycle across source/derived | DB/BI/vendor |
| REQ-DEL-007 | Deletion/restriction propagates | Cache/search/Kafka/SaaS |
| REQ-DR-008 | Restore honors current decisions | DR restore |
| REQ-QA-009 | Nonprod uses synthetic data | CI/staging |

### 37.3. Control mapping table

| Req | Preventive | Detective/recovery | Evidence |
| --- | --- | --- | --- |
| OWN-001 | ABAC tenant+assignment; DB roles | Cross-tenant alarms | A/B same `orderRef` test |
| MIN-002 | DTO/event field allowlist; gateway schema | Unknown field alerts | Test sink body/key/header |
| MIN-003 | Aggregation views; no raw column grants | Query/export drift checks | BI role cannot read phone |
| LABEL-004 | Metadata/lineage label mapping | Conflict scanner | PDF OCR/index tag checks |
| LOG-005 | Safe logger/header scrub | DLP scan/collector health | Synthetic marker absent |
| RET-006 | Retention/hold workflows | Target lifecycle audits | Per-copy evidence |
| DEL-007 | Current-decision replay gate | Async reconciliation | Deleted contact not rehydrated |
| DR-008 | Restore serving gate | Recovery drills | Restored API denies stale data |
| QA-009 | Synthetic fixture/provenance controls | Artifact/egress scans | No prod seeds/live sinks |

### 37.4. Data graph and boundaries

~~~mermaid
flowchart TD
    A[Customer and Shipment DB] --> B[Status API with ABAC]
    A --> C[Minimal event mapper]
    C --> D[Kafka status topic]
    D --> E[Partner status sink]
    A --> F[BI aggregate view]
    F --> G[Analytics SaaS]
    A --> H[Proof PDF/OCR]
    H --> I[Search/AI index]
    B --> J[Safe APM metadata]
    A --> K[Backup snapshot]
    L[Control catalog and owner decisions] --> B
    L --> C
    L --> F
    L --> H
    L --> K
    M[Current lifecycle decisions] --> K
~~~

### 37.5. Synthetic fixture suite

~~~yaml
fixtureSetRef: SYN-STATUS-CTRL-MAP-V4
sourceDataUsed: false
tenants:
  - SYN-A
  - SYN-B
orders:
  - ref: SYN-A-ORDER-041
    localOrderRef: "041"
    tenantRef: SYN-A
    contactMarker: SYN-CONTACT-A
  - ref: SYN-B-ORDER-041
    localOrderRef: "041"
    tenantRef: SYN-B
    contactMarker: SYN-CONTACT-B
files:
  - SYN-RESTRICTED-PROOF-PDF
  - SYN-PDF-HIDDEN-TEXT
sinks:
  - TEST-PARTNER-HTTP-SINK
  - TEST-ANALYTICS-SINK
  - TEST-APM-LOG-SINK
  - TEST-BROKER
noLiveRecipients: true
~~~

Never use real phone numbers, production JWTs, or customer documents. If DLP content detection requires formatted patterns, use **rule/vendor test-mode markers** under network isolation.

### 37.6. A change introducing drift

SDK V3 enables autocapture, sending `deliveryNote` from form state to analytics SaaS; meanwhile, the BI pipeline still produces only aggregates. Consequently, **`REQ-MIN-003 → BI view`** passes, yet the **new SDK egress path** is `UNMAPPED`, making the claim “analytics receives no raw data” false.

Remediation sequence: detect destination/field drift → contain SDK capture → map collector/recipient → approve purpose/field scope → fix config → run synthetic network tests → reconcile historical APM/vendor copies → update scoped status.

### 37.7. Simulated outcome summary

~~~json
{
  "reviewRef": "SYN-STATUS-MAPPING-REVIEW-041",
  "policyVersion": "DATA-MIN-V5",
  "mappingResults": [
    {
      "mappingRef": "MAP-STATUS-PARTNER",
      "outcome": "VERIFIED_FOR_SCOPE"
    },
    {
      "mappingRef": "MAP-BI-AGGREGATION",
      "outcome": "VERIFIED_FOR_SCOPE"
    },
    {
      "mappingRef": "MAP-MOBILE-SDK-TRACKING",
      "outcome": "VERIFIED_AFTER_FIX"
    },
    {
      "mappingRef": "MAP-APM-HISTORICAL-COPIES",
      "outcome": "PARTIAL"
    },
    {
      "mappingRef": "MAP-VENDOR-ARCHIVE",
      "outcome": "UNKNOWN"
    },
    {
      "mappingRef": "MAP-RESTORE-DECISION-GATE",
      "outcome": "PENDING"
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This is a **simulated case**: future new egress may be fixed, without claiming **historical copies** are all clean.

### 37.8. Practice questions

1. Why doesn’t an encrypted DB prove raw contacts never reach the analytics vendor?
2. Does a backward-compatible schema adding `recipientPhone` require data owner review?
3. Why doesn’t passing DB RLS guarantee the mobile SDK cannot leak?
4. When does a DLP detector pass while the preventive objective fails?
5. Do Kafka keys/headers and DLQs require their own control mappings?
6. What rule applies when a visibly redacted PDF keeps markers in its text layer?
7. Why can a pseudonymous token still count as subject-related data?
8. Who approves new purposes and who inspects actual emitted bytes?
9. How do you express coverage when shadow recipients are uncataloged?
10. When must older evidence transition to `REVIEW_REQUIRED` after an SDK upgrade?
11. If a vendor returns only HTTP 202, which status applies?
12. Why isn’t an availability-passing restore automatically privacy-reconciled?
13. Can an exception go `ACTIVE` without an expiry when policy mandates time bounds?
14. How do you prevent governance evidence from becoming a raw PII warehouse?
15. Why isn’t a unit policy test sufficient to claim a recipient sink is blocked?
16. What harm comes from an orphan control unlinked to any objective?
17. How does finding unmapped requirements differ from finding mapped controls lacking implementation?
18. If a cross-tenant negative test fails, can release proceed on a casual owner sign-off?

## 38. End-to-end test matrix for control mapping

| Test scenario | Expected mapping/control result |
| --- | --- |
| Applicable requirement lacks control objective | `UNMAPPED_REQUIREMENT` |
| Requirement has control without asset/path scope | `REVIEW_REQUIRED` |
| New API field lacks owner/purpose | Block/review data collection |
| New Kafka consumer lacks mapping | Inventory/coverage gap |
| Data owner assignment expired | Review authority |
| Duplicate ID in control catalog | Lint/reject ambiguous definitions |
| Missing control `implementationRef` | `IMPLEMENTATION_MISSING` |
| `testCaseRef` exists yet unexecuted | `PENDING_VERIFICATION` |
| Evidence PASS yet wrong `implementationVersion` | `EVIDENCE_STALE`/`REVIEW_REQUIRED` |
| Evidence right version yet wrong target | No claim for expected target |
| Unit evidence PASS yet E2E delivery FAIL | Operating effectiveness FAIL |
| Scanner unavailable yet outputs CLEAN | Error handling FAIL |
| Zero alerts while collector offline | Coverage alarm, no all-clear |
| Public label yet nested synthetic token | Classification conflict review |
| Restricted label copied to PDF/CSV | Propagation/effective access check |
| User A requests same local `orderRef` as B | Tenant isolation DENY |
| User B reuses A’s `requestRef` | Unauthorized access DENY |
| Client sets `tenantRef` in JSON | Trusted tenant mapping required |
| Support role reads unassigned case | ABAC DENY |
| Export role can SELECT base phone | Least-privilege FAIL |
| ORM `SELECT *` after field addition | Field scope drift |
| Status API DTO includes `recipientPhone` | Contract FAIL |
| HTTP 4xx yet gateway logged raw body | Telemetry control FAIL |
| Mobile SDK autocaptures free text | Collection minimization FAIL |
| Mobile offline queue flushes stale post-withdrawal data | Current purpose gate required |
| Analytics SDK adds new destination | Recipient mapping `REVIEW_REQUIRED` |
| Session replay records input values | Masking/collection controls FAIL |
| Status webhook sends contact to denied sink | Egress enforcement FAIL |
| Gateway logs BLOCK yet test sink receives | Enforced block unverified |
| Unknown nested JSON property | Schema reject/review |
| Kafka key holds synthetic phone | Contract/key policy FAIL |
| Kafka DLQ holds raw rejected event | Copy/retention finding |
| CDC before/after sent to status consumer | Recipient scope FAIL |
| Replayed V1 event resurrects deleted contact | Lifecycle/replay control FAIL |
| BI query aggregates zone counts | Minimal output check |
| BI role can access raw source table | Data access mapping gap |
| Small-cell analytics enables inference | Linkability review |
| Object storage allows public-read on Restricted PDF | Effective access FAIL |
| Signed URL revoked yet prior download persists | Separate copy target |
| PDF visually redacted yet text layer keeps marker | Content validation FAIL |
| OCR index retains source text post-deletion | Unresolved derived copy |
| AI tool retrieves unrelated tenant docs | Tool IAM/row scope FAIL |
| AI output safe yet prompt carries raw phone | Input minimization FAIL |
| Prompt/completion logged in APM | Logging/privacy FAIL |
| Embedding marked anonymous without assessment | Classification `REVIEW_REQUIRED` |
| SaaS vendor switches subprocessor | Recipient/contract review |
| Processor ACK accepted without verification | Target status `PENDING`/`UNKNOWN` |
| Revoked external OAuth grant still works | Effective access FAIL |
| Backup snapshot lacks approved region/key bounds | Backup control FAIL |
| Backup restore serves old data pre-reconciliation | Restore gate FAIL |
| Invoice legal hold extended to marketing copies | Exception scope FAIL |
| Retention job deletes only primary row | Incomplete per-target scope |
| User DELETE request has wrong subject mapping | Identity/tenant control FAIL |
| Data subject export contains B records | Field/row isolation FAIL |
| Response claims all deleted while copies pending | Assurance reporting FAIL |
| Test fixtures use production PII | Test governance FAIL |
| Test SMTP sink forwards to real inbox | Sandbox egress FAIL |
| DLP alert contains raw matched text | Evidence minimization FAIL |
| Metric labels include customer email | Monitoring control FAIL |
| Owner signs approval after delegation expiry | Authorization/SoD FAIL |
| Policy linter runs yet runtime config never deployed | Missing implementation evidence |
| Two controls rely on same failing serializer | Common-mode assurance review |
| Risk accepted without policy-mandated expiry | Invalid exception |
| Expired exception fails to restore default blocks | Policy enforcement FAIL |
| CI checks schema syntax only, not purpose | Incomplete control objective |
| Policy rollback re-enables legacy SDK | Rollback regression FAIL |
| New derived copy emerges after 100% report | Denominator/coverage refresh |
| Source field classification changes | Downstream mapping review |
| All known tests PASS yet vendor status unknown | Overall `PARTIAL`/`UNKNOWN` |
| Historical vendor deletion has only ACK | Do not claim universal erasure |

### 38.1. Given–When–Then: requirement lacking an effective control

~~~text
Given:
  - Requirement prohibits contact fields in status partner events
  - Catalog references a producer allowlist
  - Runtime producer version was upgraded
When:
  - An E2E synthetic event is sent
Then:
  - Additional contactMarker cannot reach denied recipient
  - If sink receives marker, effective control FAILS
  - Catalog APPROVED status does not override observation
~~~

### 38.2. Given–When–Then: evidence covering the wrong target

~~~text
Given:
  - ControlMapping target is TEST-STATUS-PARTNER
  - Evidence says PASS for TEST-SUPPORT-SAAS
When:
  - Coverage report calculates target effectiveness
Then:
  - It does not count the wrong-target PASS
  - Mapping remains REVIEW_REQUIRED/PENDING
  - The owner receives a test/evidence gap
~~~

### 38.3. Given–When–Then: unknown scanner coverage

~~~text
Given:
  - File scanner supports text-based PDF
  - An encrypted archive is submitted in lab
When:
  - Engine cannot inspect content
Then:
  - Result is SCAN_UNAVAILABLE, never CLEAN
  - Policy chooses BLOCK/REVIEW/QUARANTINE as approved
  - Coverage report marks unsupported format explicitly
~~~

### 38.4. Given–When–Then: deletion and restore

~~~text
Given:
  - Current ledger requires removal of synthetic contact
  - Primary DB disposition verified
  - Backup snapshot still contains older contact
When:
  - Snapshot is restored in isolated test environment
Then:
  - Current ledger is re-applied before serving
  - Unauthorized API read for old contact is denied
  - Historical backups/copies retain scoped lifecycle status
~~~

## 39. Control mapping implementation checklist

- **Requirements:** `sourceRef`, applicability/version, and authorized interpretation.
- **Objectives:** Desired outcomes and explicit pass criteria.
- **Assets:** Inventory with domains, fields, owners, and copy targets.
- **Classification:** Data categories, labels, conflicts, and propagation.
- **Purpose:** Collectors/consumers carry `purposeRef`; zero over-collection.
- **Scope:** Actor, tenant, record, field, operation, precision, frequency, and time.
- **Recipients:** Internal/external vendors, projects, subprocessors, and regions.
- **Threats:** Realistic failure modes, including human/config/SDK drift.
- **Control types:** Never conflate preventive, detective, corrective, and recovery controls.
- **Control IDs:** Stable identifiers with no raw PII.
- **Mapping records:** Many-to-many links across requirements, assets, controls, and implementations.
- **Implementation:** Specific enforcement boundaries with config/runtime versions.
- **Ownership:** Data owner, custodian, assurance owner, and escalation paths.
- **Authority:** Scoped, time-bound roles, delegations, and approvals.
- **API:** Strict DTOs/schemas, nested fields, auth, no overfetch.
- **Database:** Actual service roles, tenant predicates, SQL views/RLS.
- **SDK/mobile:** Autocapture, location precision, offline retries, egress.
- **Masking:** Output bytes, hidden content, mapping vaults/linkability.
- **Encryption:** Key grants, decrypt paths, backups, and recipient authorization.
- **Sharing:** Recipient-specific contracts and actual test sink bytes.
- **Messaging:** Kafka keys/headers/bodies, CDC, DLQs, retries/replays.
- **Logs/DLP:** Zero raw tokens/PII in APM/alerts, explicit scanner coverage.
- **AI/OCR:** Input context, tool permissions, derived indexes, provider logs.
- **Nonprod:** Synthetic fixtures, no live recipients, artifact cleanup.
- **Retention:** Scoped holds/exceptions and per-target disposition.
- **Data subject rights:** Identity, field/row scope, processor outcomes.
- **Backup/restore:** Current decision reconciliation before serving.
- **Test oracle:** Independent expected results and negative cases.
- **Evidence:** Environment, target, method, version, time, and limitations.
- **Coverage:** Report mapped, designed, deployed, and verified separately.
- **Unknowns:** Unscanned and unobservable paths recorded explicitly, never defaulted to PASS.
- **Gaps:** Track unmapped, orphan, stale, untested, and failed controls.
- **CI/CD:** Schema, SDK, vendor, policy, IAM, and lifecycle changes trigger reviews.
- **Exceptions:** Risk, scope, expiry, authority, and compensating controls.
- **Incidents:** Containment, actual copies, per-target retesting, and owners.
- **Monitoring:** Coverage confidence, evidence freshness, drift/failed controls.
- **Retirement:** Revoke grants, dispose copies, keep minimal audit metadata.
- **Closure:** `VERIFIED` strictly within actually proven scope.

## 40. Summary

**Control mapping** turns a data protection requirement into a **verifiable chain**: requirement/policy and purpose → data asset, classification, field/record path, and recipient → threat/risk → control objective → safeguards and enforcement points → implementation version → test oracle → evidence/coverage → owners, exceptions, and lifecycle reviews.

In classification and minimization, mapping cannot stop at “PII encrypted” or “DLP enabled.” It must substantiate **which data is collected, what precision is genuinely required, who can read/share it, which copies exist, how far retention and deletion actually propagate, and which negative tests catch wrong-tenant access or excess egress**. Each control type plays a distinct role: preventive blocks before the boundary, detective observes, corrective repairs, and recovery ensures restoration does not resurrect restricted data.

A policy file, owner approval, CI PASS, scanner alert, or vendor ACK **never on its own proves all data paths are safe**. Whenever a mapping misses an asset/recipient, tests the wrong version, encounters files DLP cannot scan, leaves legacy vendor copies unverified, or lacks backup restore reconciliation, the honest status is **`UNMAPPED`, `REVIEW_REQUIRED`, `PENDING`, `PARTIAL`, or `UNKNOWN`**, complete with an owner and next step. Sound control mapping turns governance into an operational discipline anchored in **scope and evidence**, rather than an unverifiable compliance checkbox.
