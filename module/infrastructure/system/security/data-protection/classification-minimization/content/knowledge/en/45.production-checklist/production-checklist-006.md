# Label-Based Controls Enforced

In the **Production Checklist** chapter, the **Label-Based Controls Enforced** lesson of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module guides the verification of a critical pre-operational claim: **all relevant data labels have been translated into appropriate protection controls, enforced at the right processing boundaries, and backed by verifiable evidence of effectiveness**. The checklist does not merely answer "Has the dataset been tagged Confidential/Restricted?"—it must answer "What **can** users, applications, partners, batch jobs, AI systems, and backup systems **actually do** with the data, for what purpose, for what duration, and are there any leakage paths when errors occur?".

The module scope covers *designing data classification and minimization policies from inventorying and sensitivity labeling to defining usage purposes and sharing scopes; applying masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle*. Therefore, the production checklist must encompass **data inventory and label provenance, collection, field-level access, processing, sharing, API/export, telemetry, development/test, derived/AI data, retention/deletion, backups, legal holds, restore, and external copies**. If a critical control remains unverified at any boundary, the system as a whole must not be declared "label-based controls enforced."

**Running Example:** Order Service (Spring Boot) stores `orderRef`, `deliveryStatus`, `estimatedDeliveryAt`, `recipientPhone`, `paymentCredentialRef`, and `supportNote`; a status API only serves customers viewing progress, while courier/payment/support services require other specific fields per task. The catalog marks phone as Confidential, payment reference as Restricted, and free-text `supportNote` as not yet clearly classified. A release is production-ready **only when** the server enforces permissions for the proper actor/tenant/action, returns purpose-appropriate output fields, prevents raw data from passing through out-of-scope logs/events/exports/AI, and preserves retention/hold/restore semantics across copies.

> **Go/No-Go Principle:** **A label is an input to a decision, not a control.** The `VERIFIED` state is valid only when **asset/field/record/copy, classification state/provenance, actor, purpose, action, recipient, policy version, deployed PEP, effective access, test coverage, data lifecycle, and residual risk** are clearly defined. A passing review on the API success path does not prove that the exporter, Kafka, APM, backups, or RAG are also protected.

The label tiers, roles, SLAs, cadences, error codes, thresholds, and code in this lesson are **illustrative for educational purposes**; they do not establish universal legal requirements or industry standards for every organization. Authorized owners must confirm specific legal/contractual conditions and risk appetite. The **SPECIAL_NOTE** variable is empty, so no additional directives are inferred.

## 1. Learning Objectives and Definition of Done

After this lesson, learners will be able to:

1. Express **production-ready label enforcement** using observable acceptance criteria rather than a single checkbox.
2. Build a checklist linking **trusted data labels** to policies, purpose/actor/action/recipient, PEPs, and boundary-level evidence.
3. Distinguish between states: **DISCOVERED, LABELED, CONTROL_MAPPED, CONFIGURED, DEPLOYED, VERIFIED_IN_SCOPE, PARTIAL, FAILED, UNKNOWN, WAIVED_WITH_EXPIRY**.
4. Build a policy matrix for Public/Internal/Confidential/Restricted/Unknown without treating the taxonomy itself as a single uniform permission level.
5. Verify server-side minimization, row/field authorization, masking, and positive/negative tests, including BOLA/cross-tenant flaws.
6. Inspect commonly overlooked sinks: SDK/APM, metrics, cache/CDN, bulk export, broker keys/headers/DLQ, SaaS, analytics, AI/RAG, and CI.
7. Connect retention, data subject rights, holds, deletion/correction, the copy ledger, backup/restore, and historical data.
8. Design release gates, canary/rollback, drift monitoring, incident routing, and owner/RACI structures.
9. Use YAML/JSON, SQL/PostgreSQL, Java/Spring Boot, JUnit, Prometheus/PromQL, and Mermaid examples to describe/verify invariants.
10. Measure label enforcement coverage with a valid denominator derived from **expected controls**, without excluding Unknowns, and report residual risk honestly.
11. Prepare a **review package and sign-off** containing evidence, limitations, decision owner, and next action.
12. Distinguish a STEP 4 technical write-up from academic QA and from an actual production compliance sign-off.

**Definition of Done (DoD):** For every critical control obligation, one must know where it must be enforced, which release/policy version is running, who approved it, evidence of actual behavior within the tested scope, outcomes of legitimate use cases, the status of remaining copies/holds, and recheck triggers upon change. **Without evidence, do not mark VERIFIED; without an owner, do not self-approve.**

## 2. Production Gate Question: Has the Label Turned Into Behavior?

A release checklist with only "Labeled Confidential: Yes" is insufficient. For any field/data asset, check sequentially:

| Check | Question Requiring Evidence | Pitfall to Avoid |
|---|---|---|
| Inventory | Which sources and copies are in scope? | Seeing only the production DB |
| Identity | What is the canonical field/record/document/tenant ref? | Relying on mutable column names |
| Label | What are the label, provenance, confidence, review time, and version? | Auto-proposed = verified |
| Purpose | Is this data needed for the use case/actor? | "Might be useful later" |
| Decision | Which actor/action/recipient gets ALLOW/MASK/OMIT/DENY? | Confidential = all staff can view |
| Enforcement | Which PEP enforces the decision? | Policy exists only in the wiki |
| Actual configuration | Which release/config/IAM is currently effective? | Git main = production |
| Runtime verification | Have tests run across the right tenant/role/field paths? | Dashboard shows a tag |
| Failure behavior | What happens if the PDP, scanner, cache, broker, or connector fails? | Fail-open or false-green |
| Copies | What data remains in logs/exports/warehouses/AI/backups/DLQ? | Source delete = all erased |
| Lifecycle | How do retention, hold, correction, deletion, and restore work? | Setting a TTL tag means deleted |
| Monitoring | Who monitors drift, alerts, and rollback? | Test once and forget |
| Review outcome | Does PASS/BLOCK/PARTIAL/WAIVER have an owner and evidence? | Checking "Done" with no reason |

### 2.1. Not Every Label Requires the Same Action

A Confidential phone number may be displayed masked to support, omitted from the customer status API, and read in raw form during an approved active courier task. The label sets the control floor; **actor, task, field necessity, and recipient** make the final determination.

### 2.2. One Verified Boundary Does Not Guarantee the Whole Pipeline

Even if the status API returns only 3 approved fields, an ETL `SELECT *` or Kafka event v1 containing the phone number still poses a risk. Maintain separate checklists for **collection, processing, sharing, telemetry, and copies**.

### 2.3. No Data Does Not Equal Verified Absence

A connector hitting 403, lacking OCR support, or scanning only the first page can return 0 findings. Never automatically transition a source from UNKNOWN to PUBLIC or PASS.

## 3. Control and Evidence States

Use operationally meaningful states and avoid a boolean `enforced=true` flag that any user can manually enter.

| State | Condition | Permitted Conclusion |
|---|---|---|
| INVENTORIED | Asset/source identified | No label/control conclusion yet |
| LABELED_PROPOSED | Detector/steward proposed a label | Requires policy-authorized validation |
| LABEL_VERIFIED | Owner/rule confirmed current label | Label trusted within scope |
| CONTROL_REQUIRED | Policy establishes protection obligation | No PEP yet |
| CONTROL_MAPPED | PEP/owner/action identified | Design clear, not yet deployed |
| CONTROL_CONFIGURED | IAM/DTO/rule present in config | Not yet proven effective |
| CONTROL_DEPLOYED | Release uses the policy | Runtime correctness not yet certain |
| VERIFIED_IN_SCOPE | Positive/negative/sink tests have fresh evidence | Only within the tested scope |
| PARTIAL | Only some paths/copies verified | Gaps require tracking |
| FAILED | Confirmed bypass or failed control | Requires containment/remediation |
| UNKNOWN | Unobservable or no rule owner | No auto-pass |
| WAIVER_APPROVED | Exception valid in scope/authority/expiry | Residual risk still exists |
| HELD | Copy/record under valid hold | Does not mean deleted |
| VERIFIED_DISPOSED | Disposition evidence exists for a specific copy | Does not prove all external copies |

### 3.1. Qualification of VERIFIED_IN_SCOPE

Must include **policyVersion, deploymentRef, actor profile, tenant/resource scope, action, purpose, recipient, test method, evidenceRef, verifiedAt, and source health**. When schemas, IAM, SDKs, or providers change, verification can become stale.

### 3.2. Defects and Evidence Gaps Are Not the Same

A PEP might actually be enforcing but lack a negative test run → **UNVERIFIED**. An unauthorized user actually retrieves a raw file → **FAILED/PROVEN_BYPASS**. Neither may be marked PASS, though their urgency differs.

### 3.3. Exceptions Are Not a Shortcut to Turn FAIL Into PASS

A waiver is valid only with a risk owner, affected scope, compensating controls, start/expiry dates, and approval. An active legal/compliance restriction cannot be bypassed unilaterally by an engineer.

## 4. Label and Control Obligation Matrix

The following table is **merely a hypothetical organizational example**. It does not prescribe a single fixed permission per label; rules must be defined per data use case.

| Label / Condition | Minimum Deployment Posture | Exceptions Requiring Review |
|---|---|---|
| Public verified | Scope/purpose approved; integrity and abuse controls | Public does not imply unrestricted bulk export |
| Internal | Authenticated and purpose-limited distribution | Service identities, partner shares |
| Confidential | Field/action controls, masking/omission, recipient verification | Legitimate assigned raw use |
| Restricted | High-impact effective grants, strong audit, scoped processor/backup | Payment, incident, legal handling |
| Unknown/unscannable | Conservative handling, owner investigation | Avoid auto-Public and indefinite deny |
| Inherited valid | Enforce and verify propagation to copies | Export/format may strip metadata |
| Stale/conflicted | Invalidate risky permissions, review provenance | Schema/label taxonomy changes |
| Declassified approved | Semantic transformation + authority evidence | Linkability, derived small cohorts |
| Held record | Preserve within hold scope; restrict access | Hold does not grant broad sharing |
| Deleted/tombstoned | Block unauthorized resurrection/serving | Restore/replay consistency |

### 4.1. C/I/A Must Be Evaluated Separately

Good field encryption protects Confidentiality, but a conversion that loses financial precision harms Integrity; deleting backups under active hold/recovery requirements harms Availability. Production checks must protect all three dimensions where applicable.

### 4.2. Do Not Use a Label as an ACL

A Restricted label alone does not answer what a clinician/courier/payment job is allowed to do. Authorization must bind resource + action + purpose + actor and data minimization, rather than assuming anyone who knows a label can view the data.

### 4.3. Unknown Must Not Be Indefinite

Establish an owner, `reviewDue` per risk policy, protected staging, and escalation; do not allow Unknown sources to be copied indefinitely under the excuse "awaiting classification."

## 5. Responsibility Boundaries and Pre-Go-Live RACI

| Role | Responsibility | Evidence / Gate |
|---|---|---|
| Data owner | Purpose, field necessity, classification semantics | Approved data profile, review |
| Data steward | Inventory, labels, lineage, conflicts | Catalog snapshot/provenance |
| App/API owner | PEP in input/DTO/query/auth | Contract tests, deployed version |
| IAM/security engineer | ABAC/RBAC, service access, export rules | Effective permission evidence |
| Privacy/records owner | Retention, hold, rights/deletion obligations | Schedule/copy/restore evidence |
| Platform/SRE | Logs/APM, storage, backups, monitoring | Runtime config/readback |
| Data/ETL owner | Warehouse, events, staging minimization | Job/consumer mapping evidence |
| Vendor/partner sponsor | Processor sharing/copies | Agreement/recipient ledger |
| AI/model owner | RAG/tool context, provider scope, derived labels | Retrieval tests/lineage |
| QA/test engineer | Synthetic positive/negative tests | Test report with coverage |
| Independent verifier | Required high-risk assurance | Versioned review sign-off |
| Release owner | Go/no-go decision and rollback | Decision record, residual risk |

### 5.1. RACI Does Not Replace Authority

A developer can implement a PEP but cannot self-approve a Restricted→Public downgrade if policy requires independent data owner/security approval. Audit logs must record actor/time/decision.

### 5.2. An Ownerless Source Is a Finding

Do not allow an unowned dataset to be treated as compliant simply because no one is accountable. Route it through the governance coordinator and enforce safe access controls while pending.

### 5.3. Go-Live May Contain Approved Residuals Without Making Them Disappear

An exception/waiver may be granted by the proper authority with scope/expiry based on risk/obligations; do not display it as "control fully verified."

## 6. Preflight Inventory: Do You Know Everywhere the Data Goes?

Before checking PEPs, a **planned population** is required. If the denominator includes only assets a scanner can read, a 100% score will mask permission-denied sources or uninspected external copies.

### 6.1. Data Sources to Audit

- Production relational/NoSQL DBs, materialized views, data warehouses/lakes.
- API requests, responses, GraphQL resolvers, webhooks, bulk export jobs.
- Object/file storage: versions, links, replicas, attachments, spreadsheets, PDFs.
- Events: bodies, keys, headers, CDC, outbox, Kafka topics/DLQs/replay archives.
- Runtime traces: app/gateway/WAF/APM/SIEM, debugging, query logs.
- Browser caches/CDNs/Redis/search indexes, snapshots.
- Development/test/staging, CI artifacts, local dumps, feature previews.
- SaaS/processors, third-party reports/CSVs, managed ETL.
- AI prompts/tool calls/RAG chunks/embeddings/training/evaluation datasets.
- Backups, archival storage, DR copies, restore environments.
- Tombstone/deletion/correction/retention/hold registries.

### 6.2. The Right Denominator

Expected data assets and expected PEP obligations are derived from **authoritative inventory + policy rules**, not back-calculated from passing controls. If 2 sources cannot be scanned, record Unknown coverage along with owner/next action.

### 6.3. Minimum Source Record

Store `sourceRef`/physical `copyRef`, owner, classification state, trust provenance, purpose, recipient, environment/region, `schemaVersion`, `retentionRef`, `lastObservedAt`, scan mode/health, expected controls, and `evidenceRef`. Avoid raw subject IDs in titles/metric labels.

### 6.4. Hidden Data and Unstructured Content

OCR/NER, encrypted archives, free text, hidden sheets/comments, PDF text layers, dynamic JSON maps, and image metadata have limitations; do not infer "no match" means Public.

## 7. Are Label Provenance and Lifecycle Trustworthy Enough?

A production label must state the **classification source, authorized person/engine, policy/taxonomy version, source schema/content version, and verification state**.

### 7.1. Distinguishing Label Sources

- Verified by owner on current schema.
- Approved deterministic rule, quality-checked.
- ML/OCR/NER proposed/confidence, not always approved.
- Inherited from trustworthy parent policy, with lineage.
- Manual override/declassification, with approver/reason/expiry.
- Vendor-supplied claim, with contract/assurance limits.
- Unknown/stale/conflicted after version change.

### 7.2. Mandatory Questions

- [ ] Is the source label obtained from a trusted catalog/owner rather than a client claim?
- [ ] Is `FieldRef` canonical across renames/aliases/transforms?
- [ ] Do label updates propagate to APIs/DBs/views/events/indexes/copies?
- [ ] Do schema/content changes invalidate stale labels?
- [ ] Is a classifier "no-match" actually capable of detecting content in that modality?
- [ ] Do Unknown/conflicted items have an owner and safe handling?
- [ ] Do manual downgrades/overrides have approval/audit/expiry?
- [ ] Do labels on derived/aggregated/hashed data undergo re-identification review?

### 7.3. Correct Labels Do Not Mean "All Paths Are Protected"

Only after binding to policy, configuring PEPs, deploying, and verifying the data plane can a system be called fully protected within scope.

## 8. From Label to Policy: What Conditions Must Be Decided?

A policy decision per action should account for:

~~~text
resourceRef + canonicalFieldRefs + effectiveClassification
+ verifiedActor + tenant/record entitlement + purposeRef
+ action (READ_MASKED/READ_RAW/EXPORT/DELETE)
+ recipientRef + environment + lifecycleState
+ policyVersion + time/assignment/exception context
→ DENY / ALLOW_MINIMAL / ALLOW_MASKED / ALLOW_RAW
  + obligations (AUDIT, RETAIN, NO_EXPORT, EXPIRY, ...)
~~~

### 8.1. Do Not Equate VIEW and EXPORT

A customer allowed to view status has no right to download a raw bulk CSV; a support agent allowed to view masked contact info does not automatically gain `REVEAL_RAW`; held data does not automatically grant sharing rights.

### 8.2. Purpose Is a Prerequisite for Minimization

If the status view needs 3 fields, do not include a masked phone number just for aesthetics. **OMIT** when the field is unnecessary; **MASK** when restricted presentation is needed; **RAW** only for approved actions.

### 8.3. Policy Health and Failure Semantics

PDP timeouts, unavailable policies, or missing labels must never default to `ALLOW_RAW`. An approved fallback may serve a minimal public-safe status when eligible, or deny/defer; this must be tested alongside Availability objectives.

### 8.4. Decision Obligations Must Be Enforced by the PEP

If the PDP returns `ALLOW_MASKED` but the serializer still sends raw data, that is a FAIL. If the PDP denies export, yet a worker generates a signed URL and the frontend merely hides the button, that is also a FAIL.

## 9. Verifying Mandatory PEPs and Data Boundaries

| Boundary | Required PEP | Positive / Negative Proof |
|---|---|---|
| Web/API input | Strict request DTO, authentication, field mutation policy | Unknown field/tenant spoof rejected |
| DB access | Purpose/tenant-aware projection, grants/RLS as applicable | Actual query/grants |
| API output | Server DTO, field/record authorization | Correct fields; cross-tenant deny |
| UI/browser | No unauthorized raw data in network/cache | Devtools/network inspect |
| Bulk export | Action-specific authorization and recipient constraints | Denied raw export, authorized scoped report |
| Object storage | Effective IAM/ACL/link, label propagation | Non-authorized GetObject denied |
| Event/CDC | Producer allowlist, broker subscription auth, DLQ policy | Keys/headers/body/consumer tests |
| Logs/APM | Producer safe schema, collector redaction, sink ACL | Synthetic canary absence |
| BI/analytics | Scoped views, warehouse grants, export controls | Raw staging not accessible |
| SaaS/partner | Processor purpose/field/region controls | Approved recipient + copy proof |
| AI/RAG | Source ACL in retrieval, tool output minimization | Cross-tenant chunk denial |
| CI/test | Synthetic-first, protected artifacts | No production dump/PII |
| Backup/restore | DR rights, hold/retention, tombstone replay | Isolated restore controls |
| Deletion | Source + copy disposition orchestrator | Verified per-copy outcomes |

### 9.1. There Is No "Universal PEP"

An application HTTP filter does not inspect Kafka consumers or warehouse exports; a catalog label does not enforce TTL; cloud IAM does not automatically mask response fields. Maintain dedicated owners and verifiers per boundary.

### 9.2. Application and Infrastructure Work Together

App-level field projection minimizes unnecessary transmission, while platform-level IAM/logging/DLP provide defense in depth. Dropping one layer can reopen raw paths via admin/export/debug routes.

## 10. Pre-Production Gate: Risk-Based Go/No-Go Matrix

There is no universal mandatory threshold. Decisions depend on approved risk policy, obligations, impact, and evidence.

| Scenario | Recommended Gate in Illustrative Model | Rationale |
|---|---|---|
| Confirmed public Restricted/active credential exposure | **BLOCK + incident route** | Active high-impact leak |
| Cross-tenant unauthorized record access | **BLOCK** | Resource authorization broken |
| Unapproved external raw export | **BLOCK/contain** | Unauthorized recipient |
| Missing PEP for required Sensitive field/action | **BLOCK or authorized risk process** | Label-only protection |
| No owner/unknown classification for raw high-risk egress | **HOLD_FOR_REVIEW** | No trusted decision |
| Configured PEP without runtime verification | **PARTIAL, risk owner decision** | Evidence missing |
| Legitimate required flow broken by deny-all | **BLOCK/repair** | Integrity/Availability failure |
| Source scanner unavailable | **UNKNOWN + coverage escalation** | Cannot declare safe |
| Historical external copy not yet disposed | **PENDING/UNKNOWN residual with owner** | New egress may be fixed separately |
| Immutable backup under approved hold | **HELD/RETAINED_APPROVED** | Not physical deletion |
| Low-risk ancillary control test unavailable | **Document limitation and approved follow-up** | Scope-specific risk decision |
| Exception has valid scope/expiry/approver | **WAIVER with explicit residual risk** | Not a PASS |

### 10.1. Blocking Action Differs From Review Completion

A triaged review issue may be `CLOSED_WITH_ACTIONS`, while unverified fixes for APIs/exports/old copies remain `OPEN`. Release owners must not use review-completed counts as a compliance signal.

### 10.2. Break-Glass

If a break-glass policy exists for vital operations, it requires verified emergency identity, narrow scope, timebound action, audit logging, and post-use review; never allow a shared secret key to bypass classification at all times.

### 10.3. Go/No-Go Workflows Can Adapt to Production Risk

An approved feature flag can disable only the raw-export path while allowing customers to view minimal status; not every finding requires halting the entire platform. Actions must match risk containment capability, required functionality, and authority.

## 11. Production Checklist: Data Collected and Written Into the System

The **collection/input layer** is often neglected because teams focus on read permissions. If clients send extra phone numbers, free text, or credentials that the server still parses/stores/logs, field labels do not prevent over-collection.

### 11.1. Input Controls Checklist

- [ ] Every input field has an approved purpose, necessity, data owner, and record family.
- [ ] HTTP form/API/SDK requests enforce a strict per-action allowlist rather than binding directly to an ORM entity.
- [ ] The server never trusts client-supplied `tenantRef`, role, `consentStatus`, classification, or `dataOwner`.
- [ ] Unknown JSON properties and nested dynamic keys are rejected/quarantined/handled per approved policy.
- [ ] Validation errors do not echo the full request body, cookies, Authorization header, phone number, or `supportNote`.
- [ ] Optional fields are not treated as required merely because legacy client versions still send them.
- [ ] Browser/mobile telemetry collection does not transmit device identifiers/location/contacts beyond purpose.
- [ ] Consent/purpose/legal basis, when applicable, is enforced server-side per authoritative rules; a UI checkbox is insufficient.
- [ ] Input persistence enforces proper tenant/record authorization and optimistic versioning where needed.
- [ ] SDKs/gateways/APMs do not capture raw requests before server sanitization.
- [ ] Field-level retention and downstream recipient constraints are attached to record lineage.
- [ ] Synthetic tests cover extra restricted fields, mass-assignment protected attributes, and error paths.

### 11.2. Mass Assignment Vulnerability

~~~java
// Illustrative anti-pattern: request payload could overwrite
// tenantRef, sensitivity, recipientPhone, internal flags.
@PatchMapping("/orders/{ref}")
void unsafeUpdate(@PathVariable String ref, @RequestBody OrderEntity body) {
    repository.save(body);
}
~~~

Mitigation: accept an allowlisted request DTO, verify actor/record/action on the backend, and map each approved field explicitly without letting clients patch classification/hold/access flags.

### 11.3. Do Not Let Field Minimization Break Integrity

If delivery verification requires a valid `deliveryInstructionCode` enum, do not ban all inputs just to hit a "100% collection reduction" KPI. Test both accepted legitimate updates and rejected inappropriate data.

## 12. Production Checklist: Reading Data in Databases and Services

A 3-field response DTO is insufficient if the database account or application memory still fetches all Confidential/Restricted columns. The processing/read layer needs its own PEP and least privilege.

### 12.1. DB / Processing Checklist

- [ ] SQL projections select only necessary columns per purpose, avoiding `SELECT *` in status/report flows.
- [ ] `WHERE`/joins enforce verified tenant/resource/record scope without trusting raw request IDs as authorization.
- [ ] Database user/role grants/RLS/column access are verified against the **effective deployment**, not just migration SQL.
- [ ] Service accounts and privileged support roles enforce least privilege and action boundaries.
- [ ] Stored procedures, ORM lazy relations, background jobs, retry tasks, and admin consoles are inventoried.
- [ ] Query audits do not log sensitive bind parameters or full SQL literals outside policy.
- [ ] Column-level labels/classification mappings are enforced in query policy or at the application PEP.
- [ ] Data movement to Redis/search/views/warehouses uses purpose/recipient-specific projections.
- [ ] Sensitive derived fields, token lookups, decryptions, and joins undergo re-identification review.
- [ ] Row-level hold, deletion/correction/lifecycle filters are applied where applicable.
- [ ] Positive/negative tests verify actual records/fields, not merely controller annotations.

### 12.2. Projection Example

~~~sql
-- Approved read-model projection example. The tenant parameter
-- MUST be resolved from trusted authentication, not client input.
SELECT
  o.order_ref,
  o.delivery_status,
  o.estimated_delivery_at
FROM orders AS o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_record_ref
  AND o.lifecycle_state = 'ACTIVE';
~~~

### 12.3. RLS and Field Policy

PostgreSQL RLS can restrict rows, but it does not automatically hide sensitive columns. Combine DB grants/views, SQL projections, and server field-level authorization. Any role with `SELECT` on the whole table still retains a bypass path via debug or direct queries.

### 12.4. Watch Source Accuracy

If records are corrected/deleted while materialized views/warehouses remain stale, query projections may return the right fields with wrong values. Data integrity/correction propagation and lifecycle enforcement must pass together.

## 13. Production Checklist: API Output, Field-Level Masking, and BOLA

The output boundary is where labels are commonly misunderstood: a Confidential label only matters if serialization and authorization strictly follow purpose/actor/resource.

### 13.1. Response Checklist

- [ ] `VIEW_STATUS`, `VIEW_MASKED_CONTACT`, `REVEAL_RAW`, and `EXPORT` actions are separated.
- [ ] Backend verifies principal, tenant, record entitlement, and purpose before retrieval/serialization.
- [ ] Responses contain only approved fields using dedicated server DTOs (never serialize entities).
- [ ] Raw fields are never sent to the browser and merely blurred/hidden via CSS.
- [ ] If a field is unnecessary, **OMIT** rather than MASK; if masking is required, mask server-side.
- [ ] If tokenized, the token vault/lookup enforces dedicated authority and retention rather than claiming anonymity by default.
- [ ] Nested JSON, GraphQL selections, arrays, error handlers, and legacy endpoints all enforce schema gates.
- [ ] Cache keys/contents segregate verified tenant/action/profile to avoid reusing raw responses.
- [ ] CDNs, browser caches, print/export views, search suggestions, and API playgrounds cannot bypass controls.
- [ ] OpenAPI/schema contracts align with deployed serializers; test actual HTTP payloads.
- [ ] Negative BOLA/IDOR tests cover both cross-tenant and unauthorized same-tenant records.
- [ ] Positive functional tests verify authorized actors receive accurate `deliveryStatus`/ETA.
- [ ] Audit logs store scoped metadata only, never full bodies.

### 13.2. Java Record Output Example

~~~java
import java.time.OffsetDateTime;

public record OrderStatusResponse(
    String orderRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 13.3. Avoid Assuming "Authenticated = Authorized"

An account within the same tenant may still lack permission for a specific order; session/mTLS authentication does not replace resource/action authorization. Separate customer, support, courier, service caller, and partner profiles.

### 13.4. Test Serializers at Runtime

A contract class may define only 3 fields while another handler returns a generic `Map` or entity exposing raw data. Run tests against actual deployed routes, versions, GraphQL resolvers, and exception handlers.

## 14. Production Checklist: Export, Download, and Sharing

**VIEW ≠ EXPORT.** An employee allowed to view a masked phone number in the UI does not thereby gain permission to download a raw CSV. File exports typically create **new physical copies** with separate retention, ACLs, recipients, and audits.

### 14.1. Export / Share Checklist

- [ ] `EXPORT_RAW`/`EXPORT_AGGREGATE`/`COPY_TO_CLIPBOARD`/`SHARE_EXTERNAL` actions have explicit policies.
- [ ] Bulk exports enforce owner/actor/purpose/recipient/tenant/record filters **on the server/worker**.
- [ ] Export queries select only necessary fields and approved transforms rather than dumping broad datasets.
- [ ] File/object metadata carries classification, purpose, `retentionRef`, scoped owner, and controlled `copyRef`.
- [ ] Cloud destinations, regions, encryption, and IAM/public links are checked for effective permissions.
- [ ] Exported filenames/URLs do not contain customer emails, phone numbers, tokens, or raw record identifiers.
- [ ] Signed URL TTL/revocation/audience follow policy; link expiration is never equated with deleting downloaded copies.
- [ ] Rate/volume limits and unusual bulk export alerts match risk without replacing authorization.
- [ ] SaaS/vendor/partner recipients, subprocessors, contracts, onward sharing, and retention are reviewed.
- [ ] DLP configured actions (monitor/warn/block/quarantine) have verified modes per channel.
- [ ] CSV/XLSX/PDF content, hidden layers, metadata, and macros/attachments are accounted for per file type.
- [ ] Exports populate the copy ledger and receive disposition/expiry follow-up.
- [ ] Negative tests verify `VIEW_MASKED` users cannot `EXPORT_RAW`; positive authorized aggregate exports still succeed.

### 14.2. Object Tags Do Not Replace Bucket ACLs

An object tagged Restricted that remains downloadable by anonymous/public/overscoped roles is an enforcement failure. Read back effective permissions rather than checking only the tag string.

### 14.3. External Downloads Are Hard to Prove Deleted

Revoking a link stops future downloads, but a vendor who already fetched the file may retain a copy. Record external copies as Pending/Unknown along with sponsor, contractual obligations, and evidence limits rather than claiming erasure.

## 15. Production Checklist: Events, Message Bus, and CDC

An event field labeled Restricted in a schema registry can still be broadcast raw via topic subscriptions or Kafka message keys. This is a classic case of **label present, control unapplied**.

### 15.1. Producer and Consumer Checklist

- [ ] Event types/versions are bound to approved purposes/recipients/retention.
- [ ] Producers transmit an allowlist of fields per event use case rather than serializing full ORM entities.
- [ ] Message **keys, headers, bodies, and trace baggage** are all classified/checked, not just the body.
- [ ] Topics, consumer groups, and service identities have effective broker authorization.
- [ ] Consumers do not retain raw state when only aggregates/statuses are needed.
- [ ] Schema evolution (v1/v2, optional fields, renames) does not re-expose Restricted fields.
- [ ] CDC before/after images, tombstones, outbox, and retry topics have separate retention/access controls.
- [ ] DLQ/quarantine stores do not hold full sensitive failure payloads outside an approved vault.
- [ ] Replays/backfills/restores apply current deletion/correction/label/access rules.
- [ ] New event subscriptions or third-party consumers trigger policy/recipient reviews.
- [ ] Cross-region replication/backups and historical topic copies are inventoried.
- [ ] Synthetic producer-consumer tests verify both allowed fields and denied consumers.

### 15.2. Event Schema Example

~~~json
{
  "eventRef": "evt-synthetic-42",
  "orderRef": "ORDER_FAKE_0042",
  "deliveryStatus": "IN_TRANSIT",
  "occurredAt": "2026-11-30T08:00:00Z",
  "schemaVersion": "v2"
}
~~~

Do not use `recipientPhone` as a partition key or place `supportNote` in headers. If a courier needs contact info, use a dedicated scoped lookup/event with actor/purpose/expiry controls.

### 15.3. Historical Versions Must Be Reported Separately

A minimized v2 producer does not erase v1 events sitting in DLQs/backups. Track states per historical copy and apply scheduled disposition/hold gates.

## 16. Production Checklist: Logs, Traces, Metrics, and Security Audit

Logging is a **data collection and sharing channel**. Database labels do not stop gateways, APM SDKs, HTTP client debugging, SQL instrumentation, or error monitoring from sending raw requests to third-party sinks.

### 16.1. Observability Checklist

- [ ] Structured logs follow a per-event-category allowlist; never log full requests/responses/ORM entities.
- [ ] No Authorization headers, cookies, active secrets, payment credentials, or raw phone/email in default attributes.
- [ ] Do not include raw identifiers in URL/route logging; use route templates/opaque `requestRef`.
- [ ] Gateways, WAFs, reverse proxies, APMs, tracing exporters, collectors, and SIEMs are checked under the same policy.
- [ ] Trace baggage/attributes do not propagate PII across service boundaries unless approved.
- [ ] Log sampling is never mistaken for redaction/minimization.
- [ ] Metric labels contain only bounded environment/boundary/risk categories, never user/order/phone IDs.
- [ ] Security audits capture necessary actor/action/decision/time/`policyRef` rather than solving leaks by disabling audits.
- [ ] Enforce producer-level redaction alongside collector defense-in-depth; check local buffers/retries/archives.
- [ ] Observability vendor retention, region, access, export, and deletion controls are reviewed.
- [ ] Synthetic canary negative tests cover success/error/timeout paths without using live credentials.
- [ ] Health/scan coverage is reported; zero findings during a connector outage is not a pass.

### 16.2. Safe Audit Example

~~~json
{
  "eventType": "ORDER_STATUS_READ",
  "routeTemplate": "/orders/{orderRef}/status",
  "decision": "ALLOW_MINIMAL",
  "statusFamily": "2xx",
  "durationMs": 23,
  "requestRef": "opaque-random-ref",
  "policyVersionRef": "POLICY_V3"
}
~~~

### 16.3. Downstream Redaction Pitfalls

If an SDK writes full payloads to a local spool before the collector scrubs them, the raw data has already become a copy. Minimize at the producer as early as feasible and inspect temp copies/log rotations.

## 17. Production Checklist: DLP and Label-Based Egress Blocking

Data Loss Prevention can assist in controlling sensitive data transfers, but an email gateway DLP policy does not automatically block all APIs, SaaS apps, USBs, browser exports, and AI tool calls.

### 17.1. DLP Checklist

- [ ] Maintain a list of channels supported and actually monitored by DLP; unsupported channels are marked Unknown.
- [ ] Data class categories/EDMs/detectors align with the current taxonomy and schema.
- [ ] Distinguish between detection, audit-only, warn, block, quarantine, and approval-required modes.
- [ ] Rules honor actor/recipient/purpose/action constraints; avoid blindly auto-blocking legitimate usage.
- [ ] False positives/false negatives are tested against a synthetic gold set with confidence/provenance recorded.
- [ ] OCR/NER/hidden file/attachment/modality coverage is explicit; encrypted unknowns do not default to Public.
- [ ] Overrides/exceptions carry owner/approval/scope/expiry/audit records.
- [ ] Policy publishing/version drift to endpoints/agents/gateways is tracked.
- [ ] Export/partner/webhook/browser upload/API/AI tools have complementary PEPs beyond DLP.
- [ ] Test actual synthetic outbound blocked/allowed cases per channel, avoiding blanket claims.
- [ ] Detector health, pagination/quotas, and last successful evaluation emit metrics.
- [ ] Incident handling for confirmed raw sensitive egress does not wait for periodic reviews.

### 17.2. Do Not Fix False Detectors by Disabling All Rules

When false positives are high, tune patterns/context, approval routes, and short-lived scoped exceptions; never globally disable blocking just to make production "quieter."

## 18. Production Checklist: SaaS, Cloud, Data Warehouses, and Partners

A source policy label does not automatically travel with data into cloud storage, BI views, CRMs, SaaS imports, or third-party processors. Targets may not understand the taxonomy or may default to broad export permissions.

### 18.1. External / Data Platforms Checklist

- [ ] Source→recipient flows specify owner, purpose, fields, region, subprocessors, and lawful/contractual basis where applicable.
- [ ] Label mapping is an approved semantic mapping; never downgrade Restricted→Internal due to string mismatches.
- [ ] IAM roles, storage policies, direct shares, public links, and OAuth scopes are checked for effective permissions.
- [ ] New dynamic table/column/event fields are not auto-copied via permissive schemas.
- [ ] Warehouse raw staging, materialized views, extracts, BI dashboards, and notebook outputs have separate permissions.
- [ ] Aggregate view access does not automatically grant raw CSV export rights.
- [ ] Vendor credentials/service accounts are scoped, rotated/audited, and not permanent.
- [ ] Vendor copy dispositions (`PENDING`/`VERIFIED`/`HELD`/`UNKNOWN`) rely on actual evidence, not just HTTP 202.
- [ ] Data residency/retention/backups and onward transfers are reviewed against applicable obligations.
- [ ] New partners/subprocessors/export templates trigger re-review and testing.
- [ ] Source label changes/holds/corrections propagate or have an intake workflow.
- [ ] Run actual tests on public access/signed URLs/CDNs/outbound egress instead of trusting a "private" badge.

### 18.2. Cloud Encryption Is Not Enough

KMS encryption at rest does not stop plaintext exports by an authorized yet overscoped service. Key grants, API access, and recipient controls must conform to policy.

## 19. Production Checklist: AI/RAG/Analytics and Derived Data

AI pipelines can expose data beyond a requester's permissions if retrieval/tool usage lacks scope checks. A system prompt saying "do not reveal PII" is not a PEP.

### 19.1. AI / Data Science Checklist

- [ ] Source records/documents/features/embeddings map labels/lineage and source ACLs.
- [ ] RAG retrieval filters by verified actor/tenant/purpose/recipient before passing context to the model.
- [ ] Tool calls to databases/files/vendor APIs enforce backend action-level authorization and field projection.
- [ ] Training/evaluation/fine-tuning purposes/recipients have separate approvals rather than reusing default operational purposes.
- [ ] Prompts, completions, tool outputs, vector metadata, and model debug logs have sink/retention policies.
- [ ] Derived embeddings, hashes, small-cohort aggregates, and risk scores are not auto-declassified as Public.
- [ ] Deletion/retention/correction/hold changes propagate to indexes/caches/datasets where applicable.
- [ ] Model/provider subprocessors, regions, logging/training terms, data copies, and timebound contracts are reviewed.
- [ ] Synthetic adversarial/cross-tenant retrieval tests verify positive authorized answers and deny other-tenant chunks.
- [ ] Output redaction/permission-sensitive response tests supplement rather than replace input minimization.
- [ ] "Deleting a training CSV" is never claimed as model unlearning; limitations/retirement paths are explicit.
- [ ] New tools/model providers/index versions trigger reviews so runtime evidence does not go stale.

### 19.2. Data Labels in Index Metadata Do Not Replace ACLs

If a vector index stores `label=Restricted` while the retrieval query ignores tenant/document rights, the label is purely decorative. Verify actual retrieved chunks and tool outputs before they reach the model.

## 20. Production Checklist: Test Data, CI, Backup, Retention, and Deletion

Release configuration may look right while copies created during build/operations still contain excess data. These form a set of **lifecycle gates** that cannot be closed by primary source labels alone.

### 20.1. Nonproduction / Test

- [ ] Synthetic-by-default; never arbitrarily copy production records.
- [ ] If real data is strictly required, enforce purpose/scope/access/expiry/approval and a copy ledger.
- [ ] CI logs, screenshots/videos, heap dumps, test reports, artifact caches, and developer laptops are reviewed.
- [ ] Synthetic identifiers/credentials are never routed to production SMS/email/payment gateways.
- [ ] Debug feature flags/logging interceptors do not leave raw capture enabled on deploy.
- [ ] Test data cleanup has actual verification plus exception/hold handling.

### 20.2. Backup / Restore / Retention / Deletion

- [ ] Record-family retention policies and source event anchors are accurate rather than arbitrarily resetting at `importedAt`.
- [ ] Scheduled disposition jobs run reliably; failed batches/partial scans have owners/alerts.
- [ ] Legal holds define authority/scope/access restrictions and release workflows.
- [ ] Source deletions/corrections and rights requests propagate to applicable copies/recipients.
- [ ] Backups/replicas/snapshots/object versions/DLQs/caches/warehouses/SaaS copies are inventoried.
- [ ] Immutable backups are protected and kept per approved retention; never delete keys just to make KPIs look clean.
- [ ] Restores enforce current labels, ACLs, holds, and tombstones/corrections before serving traffic.
- [ ] Accepted deletion API calls do not equal verified erasure; per-copy outcomes reflect reality.
- [ ] Retention/deletion/restore tests run in isolated environments with proper controls.
- [ ] Copy ledger states: `VERIFIED_DISPOSED`, `VERIFIED_RESTRICTED`, `PENDING`, `FAILED`, `HELD`, `UNKNOWN`.
- [ ] Data subject/obligation deadlines come from authoritative sources rather than invented cadences.
- [ ] Debug exports, quarantines, and evidence vaults also maintain retention/purge plans.

### 20.3. Do Not Demand "Delete Everything" Against Holds or Recovery Needs

Classification/minimization is never a license to break legal holds, audit integrity, or Availability. Report constraints and outcomes separately, using scoped access/restore gates rather than arbitrary destructive actions.

## 21. Release Assurance Model: From Label to Evidence

A production gate must connect three planes: the **control plane** (catalog/policy/IAM config), the **data plane** (actual requests/responses/egress/storage), and the **assurance plane** (tests/evidence/reviews/monitoring). Omitting any plane turns an "enforced" status into a false green.

~~~mermaid
flowchart TD
    I["Authoritative source & copy inventory"] --> L["Trusted label / purpose / owner"]
    L --> O["Expected control obligations per field/action/recipient"]
    A["Verified actor + resource + tenant + action"] --> D["PDP policy decision"]
    O --> D
    D --> E["Enforcement adapters / PEPs"]
    E --> DB["DB projection / RLS / grants"]
    E --> API["API DTO / masking / export"]
    E --> EVT["Event / CDC / DLQ"]
    E --> OBS["Logs / metrics / APM"]
    E --> EXT["Cloud / SaaS / AI / copies"]
    DB --> V["Positive & negative runtime verification"]
    API --> V
    EVT --> V
    OBS --> V
    EXT --> V
    V --> H{"Evidence current and complete?"}
    H -->|No| N["PARTIAL / UNKNOWN / BLOCK or approved waiver"]
    H -->|Yes| G["Scoped VERIFICATION + release decision"]
    G --> M["Monitor drift / incidents / retention & restore"]
    M --> L
~~~

### 21.1. The Control Plane May Be Stale

The catalog upgraded a label to Restricted while the deployed PEP still runs taxonomy v2; cloud object tags are unreferenced by IAM policies; a wiki retention schedule has no executor. Version pinning and runtime readback uncover these gaps.

### 21.2. The Data Plane May Have Side Paths

A primary route passes tests while a legacy v1/error handler, GraphQL resolver, signed URL, or external cache still emits raw data. Evidence must specify which paths were and were not observed instead of merging everything into PASS.

### 21.3. Assurance Does Not Replace Controls

A successful 403 test proves behavior for the tested actor/resource/action, not security enforcement for all time. Maintain continuous monitoring and revalidation triggers.

## 22. Production Control Obligation Contract

A **control obligation** is the testable unit: *within this version scope, for this label/resource/purpose/actor/action/recipient, what effect must the PEP enforce and how does the verifier prove it?*

| Attribute | Example | Note |
|---|---|---|
| `obligationRef` | `OBL-STATUS-EXPORT-07` | Opaque, stable identity |
| `subjectRef` / version | `ORDER_STATUS_API_V3` | Do not skip active v1 |
| `fieldRef` | `RECIPIENT_PHONE` | Canonical semantic identity |
| `labelRef` / state | `CONFIDENTIAL / VERIFIED` | Trusted owner, version |
| `purposeRef` | `VIEW_DELIVERY_STATUS` | Narrow and approved |
| `actorProfileRef` | `AUTHENTICATED_ORDER_OWNER` | Server-verified |
| `resourceScopeRef` | `ORDER_TENANT_RECORD_SCOPE` | No cross-tenant |
| `actionRef` | `VIEW_STATUS` | Distinct from `EXPORT_RAW` |
| `recipientRef` | `CUSTOMER_BROWSER` | Not internal worker |
| `expectedEffect` | `OMIT` | Could be MASK/DENY/ALLOW_MINIMAL |
| `policyVersionRef` | `LABEL_CONTROLS_V3` | Compare with deployment |
| `pepRef` / version | `STATUS_API_SERIALIZER_V5` | Implemented component |
| `evidencePlanRef` | `TEST_STATUS_NO_PHONE_V4` | Positive/negative tests |
| `requiredSinkRefs` | `API, gateway logs, cache` | Scope explicit |
| `retention/holdRefs` | Lifecycle rule IDs | Per-copy constraints |
| `lastVerifiedAt` | UTC timestamp | Freshness |
| `verificationState` | `VERIFIED_IN_SCOPE` | Not a client-supplied bool |
| `exceptionRef` | Timebound approved waiver | Separate risk status |
| `ownerRoleRef` | App + data owner | Accountability |

### 22.1. Units Must Be Stable

One field may require 4 obligations: API output, export worker, Kafka event, and APM logs. Counting control obligations differs from counting unique labeled fields; report them separately.

### 22.2. Obligations Can Be Deny or Allow

For an unauthorized account, the expected effect is `DENY`; for an assigned courier, the expected effect is `ALLOW_RAW` within the right task; for customer status, the expected effect is `OMIT`. Counting only denied requests is insufficient to judge correctness.

### 22.3. Materialize Expected Obligations From Inventory

If a source lacks an obligation row because a connector lost permissions or the policy materializer missed it, dashboards must not show 100%. The expected set must be generated from approved inventory + policy rather than only from executed tests.

## 23. Sample Evidence Manifest JSON for Sign-Off

A production manifest remains **metadata-only** to describe test outcomes and coverage gaps. It must never contain real customer data or direct-download signed links.

~~~json
{
  "releaseGateRef": "REL-GATE-DEMO-2026-006",
  "serviceName": "SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION",
  "moduleChapter": "Production Checklist",
  "lesson": "Label-Based Controls Enforced",
  "environment": "production",
  "releaseVersionRef": "order-api-deployment-demo-v5",
  "policyVersionRef": "LABEL_CONTROLS_V3",
  "sourceSchemaVersionRef": "orders-v5",
  "businessPurposeRef": "VIEW_DELIVERY_STATUS",
  "tenantScopeRef": "OPAQUE_TESTED_TENANT_COHORT",
  "dataOwnerRoleRef": "order-domain-data-owner",
  "reviewerRoleRef": "data-security-reviewer",
  "verifiedActorProfiles": [
    "AUTHORIZED_ORDER_OWNER",
    "UNAUTHORIZED_SAME_TENANT",
    "UNAUTHORIZED_CROSS_TENANT"
  ],
  "labelStates": {
    "recipientPhone": "CONFIDENTIAL_VERIFIED",
    "paymentCredentialRef": "RESTRICTED_VERIFIED",
    "supportNote": "UNKNOWN_EXCLUDED_FROM_STATUS"
  },
  "requiredActions": [
    "VIEW_STATUS",
    "VIEW_MASKED_CONTACT",
    "EXPORT_RAW"
  ],
  "expectedObligations": 12,
  "verifiedObligations": 9,
  "openObligations": 3,
  "deploymentEvidenceRefs": [
    "CONTROLLED-DEPLOYMENT-EVIDENCE-101"
  ],
  "runtimeEvidenceRefs": [
    "CONTROLLED-HTTP-CONTRACT-102",
    "CONTROLLED-ABAC-NEGATIVE-103",
    "CONTROLLED-LOGGER-CANARY-104"
  ],
  "sourceHealthState": "PARTIAL",
  "coverageLimitations": [
    "LEGACY_ERROR_HANDLER_NOT_TESTED",
    "EXTERNAL_EXPORT_COPY_UNKNOWN"
  ],
  "copyDispositionSummary": {
    "verifiedDisposed": 1,
    "verifiedRestricted": 2,
    "pending": 1,
    "held": 1,
    "unknown": 1
  },
  "releaseDecision": "PARTIAL_REQUIRES_APPROVED_RISK_DECISION",
  "decisionApprovedAt": null,
  "nextAction": "VERIFY_LEGACY_ERROR_AND_REVIEW_EXTERNAL_COPY",
  "dataValuesIncluded": false
}
~~~

### 23.1. How to Read the Manifest

9/12 = 75% verified obligations within this exact scope, **not** 75% of personal data protected; 3 obligations remain unverified and one external copy is Unknown. If the risk owner has not decided, `releaseDecision` stays pending rather than auto-GO.

### 23.2. JSON Is Not Client Authority

Code review/CI may emit proposed facts, but a trusted evaluator and authorized reviewer must sign/record the decision. Never allow a caller to POST `verifiedObligations=12` and immediately unlock deployment.

### 23.3. Evidence Refs Must Be Protected

Opaque refs point to an evidence vault enforcing actor/tenant/purpose checks, audit/export controls, and retention. A long-lived bearer URL can itself leak governance data.

### 23.4. Do Not Promise Universal Verification

A manifest does not cover every production copy in the universe; list planned sources, scan capabilities, and explicit Unknowns while preserving provenance.

## 24. Sample YAML Policy: Label-to-Control Gate

YAML serves as **illustrative rules**; real usage requires authorizing governance, parser/evaluator/PEP integrations, versioned deployments, tests, alerts, and exception workflows. Simply committing this file does not magically create protections.

~~~yaml
policy_id: PRODUCTION_LABEL_CONTROL_GATE_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Production Checklist
lesson: Label-Based Controls Enforced

governance:
  source_inventory_ref: APPROVED_SOURCE_AND_COPY_INVENTORY
  label_registry_ref: TRUSTED_FIELD_LABEL_AND_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  actor_action_registry_ref: APPROVED_ROLES_AND_PERMISSIONS
  retention_hold_registry_ref: APPROVED_RECORD_SCHEDULES_AND_HOLDS
  recipient_registry_ref: APPROVED_DATA_PROCESSORS
  risk_policy_ref: APPROVED_RELEASE_RISK_AND_EXCEPTION_RULES
  independent_review_high_risk: as_approved
  untrusted_client_supplied_label: reject

classification:
  label_states:
    - VERIFIED
    - PROPOSED
    - INHERITED_VALID
    - STALE
    - CONFLICTED
    - UNKNOWN
    - EXCEPTION_APPROVED
  unknown_handling: NO_UNAPPROVED_RAW_EGRESS_AND_REVIEW
  stale_or_conflicted_handling: INVALIDATE_HIGH_RISK_DECISIONS
  downgrade_requires_authority: true
  semantic_field_identity: canonical_lineage
  source_connector_health: required

expected_control_dimensions:
  - source_and_field_ref
  - source_and_policy_version
  - verified_actor
  - tenant_and_record_scope
  - action
  - purpose
  - recipient
  - necessary_fields
  - lifecycle_state
  - pep_id
  - evidence_plan_id

controls:
  customer_status:
    actor: VERIFIED_ORDER_OWNER
    action: VIEW_STATUS
    purpose: VIEW_DELIVERY_STATUS
    approved_fields:
      - ORDER_REF
      - DELIVERY_STATUS
      - ESTIMATED_DELIVERY_AT
    excluded_fields:
      - RECIPIENT_PHONE
      - PAYMENT_CREDENTIAL_REF
      - SUPPORT_NOTE
    expected_effect: OMIT_UNNECESSARY
    peps:
      - SERVER_RECORD_TENANT_AUTH
      - SQL_QUERY_PROJECTION
      - RESPONSE_DTO_ALLOWLIST
      - ERROR_RESPONSE_SCHEMA
      - GATEWAY_APM_LOG_ALLOWLIST
  masked_support:
    action: VIEW_MASKED_CONTACT
    purpose: ASSIGNED_SUPPORT_CASE
    effect: SERVER_SIDE_MASKED_ONLY
    raw_export_permission: separate_required
  event_status:
    action: PUBLISH_STATUS_EVENT
    allowed_fields_ref: APPROVED_EVENT_V2_SCHEMA
    validate: [BODY, KEY, HEADERS, DLQ, RETENTION]
  cloud_export:
    action: EXPORT_DATA
    requires: [APPROVED_RECIPIENT, SCOPED_IAM, FIELDS, ROWS,
               CLASSIFICATION_LABEL, RETENTION, COPY_LEDGER]
  rag_support:
    action: RETRIEVE_CONTEXT
    requires: [SOURCE_ACL, TENANT_SCOPE, PURPOSE,
               TOOL_FIELD_PROJECTION, APPROVED_PROVIDER]

lifecycle:
  source_copy_disposition_separate: true
  legal_hold_checked_before_delete: true
  deletion_accepted_is_not_disposed: true
  restore_reapplies_current_policy_and_tombstones: true
  backup_retention_from_authorized_schedule: true
  historical_external_copies: REPORT_PENDING_OR_UNKNOWN

verification:
  current_deployment_readback: required
  positive_and_negative_tests: required
  runtime_field_and_record_authorization: required
  success_and_error_paths: required
  source_health_and_capability: required
  copied_or_derived_data_paths: when_applicable
  evidence_ref_and_freshness: required
  no_verified_without_current_evidence: true

go_no_go:
  proven_unapproved_sensitive_egress: BLOCK_AND_INCIDENT_REVIEW
  missing_required_pep: BLOCK_OR_AUTHORIZED_RISK_PROCESS
  unknown_high_risk_extraction: HOLD_FOR_REVIEW
  legitimate_business_flow_broken: BLOCK_FOR_CORRECTION
  incomplete_minor_evidence: EXPLICIT_RISK_OWNER_DECISION
  waiver_requires_scope_approver_expiry: true

invalidation_triggers:
  - new_field_schema_or_label
  - actor_role_or_access_policy_changed
  - new_recipient_export_or_saas_processor
  - logging_sdk_or_dlp_rule_changed
  - ai_provider_tool_or_rag_index_changed
  - backup_restore_or_cdc_replay
  - retention_hold_or_deletion_changed
  - source_health_lost
  - authorization_regression_or_incident

monitoring:
  expected_obligation_coverage: required
  verified_pep_coverage: required
  high_risk_bypass_alerts: required
  unknown_or_partial_scopes: required
  residual_copy_outcomes: required
  last_verified_at_and_source_health: required
~~~

### 24.1. YAML Tags Do Not Create Security

An object tagged Restricted whose cloud IAM does not reference the tag remains unprotected. YAML describes expected obligations only; the verifier must test the PEP.

### 24.2. Limiting Blanket Denies

If a PEP fails, never default to `ALLOW_RAW`; policy may define an approved limited fallback preserving safety/Availability. The real goal is the right data for the right action, not denying every request.

### 24.3. Do Not Hardcode Legal Deadlines

The YAML uses policy registry refs because retention/deletion/incident deadlines depend on applicable laws/contracts/approved schedules rather than defaulting to a fixed day count from a lesson.

## 25. PostgreSQL: Sources, Labels, Obligations, and Evidence

The PostgreSQL schema below illustrates structures sufficient to query "labels present but PEP unverified?". Production requires composite tenant keys/FKs, RLS/ABAC, typed enums/constraints, audit events, indexes, idempotent ingestion, migrations/versioning, and evidence retention.

~~~sql
CREATE TABLE production_data_assets (
    asset_ref              TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    source_ref             TEXT NOT NULL,
    asset_kind             TEXT NOT NULL,
    source_schema_ref      TEXT NOT NULL,
    accountable_owner_ref  TEXT,
    expected_scope_state   TEXT NOT NULL,
    source_health_state    TEXT NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE production_field_labels (
    label_fact_ref         TEXT PRIMARY KEY,
    asset_ref              TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    taxonomy_version_ref   TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    provenance_ref         TEXT,
    approved_owner_ref     TEXT,
    source_version_ref     TEXT NOT NULL,
    verified_at            TIMESTAMPTZ,
    FOREIGN KEY (asset_ref)
      REFERENCES production_data_assets(asset_ref),
    UNIQUE (asset_ref, canonical_field_ref, source_version_ref)
);

CREATE TABLE production_control_obligations (
    obligation_ref         TEXT PRIMARY KEY,
    asset_ref              TEXT NOT NULL,
    canonical_field_ref    TEXT,
    actor_profile_ref      TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    expected_effect        TEXT NOT NULL,
    expected_pep_ref       TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    obligation_state       TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (asset_ref)
      REFERENCES production_data_assets(asset_ref)
);

CREATE TABLE production_control_verifications (
    verification_ref       TEXT PRIMARY KEY,
    obligation_ref         TEXT NOT NULL,
    deployment_version_ref TEXT NOT NULL,
    verification_state     TEXT NOT NULL,
    tested_actor_profile   TEXT NOT NULL,
    tested_action_ref      TEXT NOT NULL,
    tested_boundary_ref    TEXT NOT NULL,
    source_health_state    TEXT NOT NULL,
    evidence_ref           TEXT,
    verified_at            TIMESTAMPTZ NOT NULL,
    verifier_role_ref      TEXT NOT NULL,
    FOREIGN KEY (obligation_ref)
      REFERENCES production_control_obligations(obligation_ref)
);

CREATE TABLE production_release_decisions (
    decision_ref           TEXT PRIMARY KEY,
    environment_ref        TEXT NOT NULL,
    release_version_ref    TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    decision_code          TEXT NOT NULL,
    approved_actor_ref     TEXT,
    evidence_bundle_ref    TEXT,
    reason_code            TEXT NOT NULL,
    decision_at            TIMESTAMPTZ NOT NULL
);
~~~

### 25.1. One Control per Exact Profile/PEP

A single source field may have multiple obligation rows covering API output, exports, events/logs, and derived copies. Merging everything into a single `DATA_CONFIDENTIAL` row makes it impossible to tell which PEP is missing.

### 25.2. Tenant Correctness Is Not Fully Enforced in This Example

Foreign keys solely on `asset_ref`/`obligation_ref` do not enforce `child.tenant == parent`. Production needs composite tenant keys, trusted actor context, RLS, and authorization; never allow requests to self-select tenants.

### 25.3. Separate Write Access to Verification

Client/service developers must not write `verification_state=VERIFIED` directly; require a trusted evaluator/verifier and append-only audit/provenance. A database table cannot turn missing evidence into real evidence.

### 25.4. Evidence and Catalogs Also Have a Data Lifecycle

Field names, recipient IDs, and bug details can expose sensitive system internals; apply reader/export authorization, retention/holds, and prohibit raw samples.

## 26. SQL: Finding Labeled Data Without Verified Controls

The query below retrieves the **current qualifying verification** within an authorized tenant/scope and current deployment/policy. If verification is absent or lacks freshness/health, it reports unverified. It does not by itself prove exploitability.

~~~sql
WITH current_evidence AS (
  SELECT DISTINCT ON (v.obligation_ref)
      v.obligation_ref,
      v.verification_state,
      v.source_health_state,
      v.evidence_ref,
      v.verified_at
  FROM production_control_verifications v
  WHERE v.deployment_version_ref = :current_release_ref
  ORDER BY
      v.obligation_ref,
      v.verified_at DESC,
      v.verification_ref DESC
)
SELECT
    o.obligation_ref,
    o.asset_ref,
    o.canonical_field_ref,
    o.action_ref,
    o.expected_effect,
    o.expected_pep_ref,
    o.policy_version_ref,
    COALESCE(v.verification_state, 'NO_EVIDENCE') AS verdict,
    v.source_health_state,
    v.verified_at
FROM production_control_obligations o
JOIN production_data_assets a
  ON a.asset_ref = o.asset_ref
LEFT JOIN current_evidence v
  ON v.obligation_ref = o.obligation_ref
WHERE a.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.policy_version_ref = :current_policy_ref
  AND o.obligation_state = 'ACTIVE'
  AND (
      v.obligation_ref IS NULL
      OR v.verification_state <> 'VERIFIED_IN_SCOPE'
      OR v.source_health_state <> 'HEALTHY'
      OR v.evidence_ref IS NULL
      OR v.verified_at < :freshness_cutoff
  )
ORDER BY o.action_ref, o.asset_ref;
~~~

### 26.1. Latest per Deployment Is Insufficient for All Paths

If an obligation requires multiple distinct actor/path/sink tests, model verification facts or requirement subdivisions accordingly. A passing success-path test must not overwrite a failure on the error path.

### 26.2. Policy Version and Target Scope Pinning

The query filters on `current_policy_ref`, yet the verification table does not store `policyVersion` separately; production needs binding via obligation revisions and immutable evidence tied to policy/version rather than reusing stale results from older rules.

### 26.3. Empty Output Does Not Mean All Is Good

If the expected obligation materializer fails and leaves `production_control_obligations` empty, this query returns 0 rows; reconcile separately against the expected population from inventory + approved policy.

## 27. SQL: Reconciling Expected vs Materialized Controls

A `governed_expected_production_obligations` view must be built **from inventory and policy**, not inferred from already-inserted obligation rows. Example query detecting missing materializations:

~~~sql
SELECT
  e.asset_ref,
  e.canonical_field_ref,
  e.action_ref,
  e.expected_pep_ref,
  e.policy_version_ref
FROM governed_expected_production_obligations e
LEFT JOIN production_control_obligations o
  ON o.asset_ref = e.asset_ref
 AND o.canonical_field_ref IS NOT DISTINCT FROM
     e.canonical_field_ref
 AND o.action_ref = e.action_ref
 AND o.expected_pep_ref = e.expected_pep_ref
 AND o.policy_version_ref = e.policy_version_ref
 AND o.obligation_state = 'ACTIVE'
WHERE e.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.obligation_ref IS NULL;
~~~

### 27.1. A 403 Source/Connector Remains in the Expected Population

An unobservable SaaS source or OCR-unsupported attachment does not automatically leave scope. Create an Unknown/coverage gap with an owner and risk review.

### 27.2. Decommission and Copy Consistency

A primary source may be decommissioned while exported historical copies/backups still carry retention obligations. Reconciliation requires source/copy distinction and effective dates to avoid dropping obligations prematurely.

### 27.3. No Policy Match Is Also a Gap

If a new label is created before the evaluator knows how to map it to a PEP, the expected rule gap must surface as a finding. Never implicitly grant default `ALLOW`.

## 28. SQL: Sample Snapshot Readiness Breakdown

Use counts over materialized obligations with qualified current evidence, while reporting expected-vs-actual separately:

~~~sql
WITH qualified AS (
  SELECT DISTINCT ON (v.obligation_ref)
    v.obligation_ref,
    v.verification_state,
    v.source_health_state,
    v.evidence_ref,
    v.verified_at
  FROM production_control_verifications v
  WHERE v.deployment_version_ref = :current_release_ref
  ORDER BY v.obligation_ref, v.verified_at DESC
)
SELECT
  o.action_ref,
  o.expected_effect,
  COUNT(*) AS materialized_obligations,
  COUNT(*) FILTER (
    WHERE q.verification_state = 'VERIFIED_IN_SCOPE'
      AND q.source_health_state = 'HEALTHY'
      AND q.evidence_ref IS NOT NULL
      AND q.verified_at >= :freshness_cutoff
  ) AS verified_obligations,
  COUNT(*) FILTER (
    WHERE q.obligation_ref IS NULL
       OR q.verification_state <> 'VERIFIED_IN_SCOPE'
       OR q.source_health_state <> 'HEALTHY'
       OR q.evidence_ref IS NULL
       OR q.verified_at < :freshness_cutoff
  ) AS unverified_obligations
FROM production_control_obligations o
JOIN production_data_assets a ON a.asset_ref = o.asset_ref
LEFT JOIN qualified q ON q.obligation_ref = o.obligation_ref
WHERE a.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.policy_version_ref = :current_policy_ref
  AND o.obligation_state = 'ACTIVE'
GROUP BY o.action_ref, o.expected_effect
ORDER BY o.action_ref;
~~~

### 28.1. Avoid Treating Snapshot Gauges as Event Counts

Verified counts can drop after schema/label changes or invalidated proofs; never apply monotonic `increase()` to snapshot counts.

### 28.2. "100% Verified" Requires Knowing the Denominator

Given \(\lvert E\rvert\) expected obligations and \(\lvert V\rvert\) qualified verified obligations, \(\text{coverage}=\lvert V\rvert/\lvert E\rvert\) when \(E\) is non-empty. When \(E\) is empty, report N/A; when inventory is partial, report the coverage limitation.

### 28.3. Positive and Negative Test Acceptance

A PEP that denies all access can achieve "no raw exposure" yet break legitimate functionality. Mark `VERIFIED` only when **required fields are available and unauthorized fields are absent** according to context.

## 29. Release Stages: Readiness, Preflight, Canary, Promote, Rollback

The checklist must be executed across state transitions rather than signed off once without rechecks.

~~~mermaid
flowchart TD
  A["DATA_SCOPE_APPROVED"] --> B["LABEL_AND_POLICY_VERIFIED"]
  B --> C["PEP_MAPPING_AND_CONFIGURATION"]
  C --> D{"Pre-deploy tests and expected controls complete?"}
  D -->|No| X["HOLD / BLOCK / approved risk action"]
  D -->|Yes| E["CANARY_DEPLOY"]
  E --> F["Actual runtime/effective permissions verification"]
  F --> G{"Positive/negative/sinks/health pass?"}
  G -->|No| R["Contain/rollback safe release"]
  G -->|Yes| H["AUTHORIZED_PROMOTION_DECISION"]
  H --> I["FULL_ROLLOUT_MONITOR"]
  I --> J{"Drift, copy leakage or incident?"}
  J -->|Yes| R
  J -->|No| K["PERIODIC_AND_EVENT_REVIEW"]
  R --> L["Reapply current holds/tombstones/access"]
  L --> B
~~~

### 29.1. Preflight

Review data scope, owner, schema, policy version, flags, expected PEPs, nonprod test outcomes, required account permissions, active exceptions, and historical copies.

### 29.2. Canary

Canary into a defined tenant/role/context cohort based on risk; test actual deployed DTOs/ACLs/logs/export sinks rather than just HTTP 200. Never enable debug raw payload logging to capture evidence.

### 29.3. Promotion Decision

The release owner needs the risk review/ref, current evidence, open critical findings, rollback plan, proper approvals, and monitoring coverage. "Green CI" may be insufficient if cloud IAM or SaaS permissions changed post-deploy.

### 29.4. Rollbacks Must Not Revert to Stale Policies

Rolling back code can reopen old APIs serving raw data or broad roles. Before/after rollback, reapply current policy labels, access rules, holds, deletion/correction tombstones, and source/target schema compatibility gates.

### 29.5. Disable Unsafe Features Instead of Halting Everything When Possible

If only raw export is broken, a policy-approved feature flag can disable export while minimal status keeps working; ensure all entrypoints are disabled and tested.

## 30. Exceptions and Pre-Production Sign-Off Package

### 30.1. Required Exception Information

`exceptionRef`, affected subject/action/recipient/PEP, reason, residual risk, compensating control, owner, approver authority, `approvedAt`, `expiresAt`, revalidation trigger, `evidenceRef`, and rollback/termination plan.

### 30.2. Do Not "Waive Unknowns" Indefinitely

If it is unknown whether an external SaaS retains raw copies, an exception can document the limitation/risk owner and follow-up, but it must not convert Unknown into verified disposed or compliant.

### 30.3. Sign-Off Record

| Field | Content |
|---|---|
| Release/source/policy refs | Exact deployment/data profile/version |
| Data owners | Classification, purpose, and necessary fields |
| System/PEP owners | API, DB, export, event, log, cloud, AI, backup |
| Tester/verifier | Identity and independent role where required |
| Passed tests | Scoped positive/negative/data-plane evidence |
| Open findings | Risk tier, owner, `duePolicyRef`, containment |
| Unknown/partial | Unsupported sources, vendor limitations |
| Copy dispositions | Verified, Pending, Held, Unknown per scope |
| Exception | Authority, justification, expiry, controls |
| Go/no-go decision | GO/NO_GO/CONDITIONAL with exact meaning |
| Observability | Alerts, source health, drift detectors |
| Rollback | Safe rollback, restore, and tombstone checks |
| Next review | Periodic/event triggers |

### 30.4. No-Go Must Trigger Concrete Action

A `BLOCK` status cannot just sit on a dashboard. It requires assigned remediation, owner, priority, gate recheck criteria, and updates to the release plan per process.

### 30.5. Going Live With an Authorized Exception Does Not Make It PASS

If a production change carries a valid waiver, report `CONDITIONAL`/`RISK_ACCEPTED_IN_SCOPE` with residual risk; the compliance outcome must still be distinguished from verified enforcement.

## 31. Java 17: Release Gate From Trusted Facts and Runtime Evidence

A gate helps prevent "labeled but un-enforced" gaps by comparing **trusted labels**, **PEP bindings**, **actual runtime verification**, **necessary business behavior**, and **scope/copy limitations**. The pure Java example below does not access production directly; facts must be loaded from approved registries and verification adapters.

~~~java
import java.util.Objects;

enum GateEffect {
    READY_WITHIN_SCOPE,
    HOLD_FOR_REVIEW,
    BLOCK
}

record LabelReadinessFacts(
    String assetRef,
    String policyVersionRef,
    String currentDeploymentRef,
    boolean sourceOwnerResolved,
    boolean currentLabelAndProvenanceVerified,
    boolean purposeAndRecipientApproved,
    boolean tenantAndResourceScopeVerified
) {}

record PepReadinessFacts(
    boolean expectedObligationsMaterialized,
    boolean allRequiredPolicyBindingsExist,
    boolean relevantPepsDeployed,
    boolean actualDeniedPathsRejected,
    boolean actualAllowedPathsFunctional,
    boolean forbiddenRawFieldsAbsentAtBoundary,
    boolean errorAndApplicableSinkPathsVerified,
    boolean sourceHealthSufficient,
    boolean evidenceFreshAndVersionMatched
) {}

record LifecycleReadinessFacts(
    boolean applicableHoldAndRetentionChecked,
    boolean deletionAndRestoreGatesVerified,
    boolean applicableCopyInventoryAccountedFor,
    boolean noUnapprovedExternalRecipient
) {}

record ReleaseGateDecision(
    GateEffect effect,
    String reasonCode
) {
    boolean ready() {
        return effect == GateEffect.READY_WITHIN_SCOPE;
    }
}

public final class ProductionLabelControlGate {

    public ReleaseGateDecision evaluate(
        LabelReadinessFacts label,
        PepReadinessFacts pep,
        LifecycleReadinessFacts lifecycle
    ) {
        Objects.requireNonNull(label, "label");
        Objects.requireNonNull(pep, "pep");
        Objects.requireNonNull(lifecycle, "lifecycle");

        if (label.assetRef() == null
            || label.assetRef().isBlank()
            || label.policyVersionRef() == null
            || label.currentDeploymentRef() == null) {
            return hold("MISSING_SCOPE_OR_VERSION");
        }
        if (!label.sourceOwnerResolved()
            || !label.currentLabelAndProvenanceVerified()) {
            return hold("LABEL_OWNER_OR_PROVENANCE_UNKNOWN");
        }
        if (!label.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_UNAPPROVED");
        }
        if (!label.tenantAndResourceScopeVerified()) {
            return block("RESOURCE_AUTHORITY_NOT_VERIFIED");
        }
        if (!pep.expectedObligationsMaterialized()
            || !pep.allRequiredPolicyBindingsExist()) {
            return block("LABEL_WITHOUT_REQUIRED_CONTROLS");
        }
        if (!pep.relevantPepsDeployed()) {
            return block("REQUIRED_PEP_NOT_DEPLOYED");
        }
        if (!pep.sourceHealthSufficient()
            || !pep.evidenceFreshAndVersionMatched()) {
            return hold("RUNTIME_EVIDENCE_UNRELIABLE");
        }
        if (!pep.actualDeniedPathsRejected()
            || !pep.forbiddenRawFieldsAbsentAtBoundary()
            || !pep.errorAndApplicableSinkPathsVerified()) {
            return block("UNAPPROVED_DATA_ACCESS_OR_EGRESS");
        }
        if (!pep.actualAllowedPathsFunctional()) {
            return block("LEGITIMATE_BUSINESS_FLOW_BROKEN");
        }
        if (!lifecycle.applicableHoldAndRetentionChecked()
            || !lifecycle.deletionAndRestoreGatesVerified()) {
            return block("LIFECYCLE_OR_RESTORE_GATE_MISSING");
        }
        if (!lifecycle.noUnapprovedExternalRecipient()) {
            return block("EXTERNAL_RECIPIENT_NOT_APPROVED");
        }
        if (!lifecycle.applicableCopyInventoryAccountedFor()) {
            return hold("COPY_INVENTORY_OR_OUTCOMES_PARTIAL");
        }

        return new ReleaseGateDecision(
            GateEffect.READY_WITHIN_SCOPE,
            "LABEL_TO_CONTROL_VERIFIED_FOR_APPROVED_SCOPE"
        );
    }

    private static ReleaseGateDecision hold(String reason) {
        return new ReleaseGateDecision(
            GateEffect.HOLD_FOR_REVIEW, reason
        );
    }

    private static ReleaseGateDecision block(String reason) {
        return new ReleaseGateDecision(
            GateEffect.BLOCK, reason
        );
    }
}
~~~

### 31.1. This Gate Intentionally Has No Automatic Waiver

A partial copy inventory can be approved by the risk owner in a **separate** exception workflow, but it must not make this function return READY. The production evaluator may store a `CONDITIONAL_RELEASE` decision signed by the proper authority; never turn an incomplete copy inventory into a fake `true`.

### 31.2. Booleans Are Inspection Outcomes, Not Client Fields

Never let the frontend or a CI user pass `actualDeniedPathsRejected=true`; adapters must read current deployment configs, contract test reports, and target effective permissions. Include evidence provenance, actor, timestamp, and limitations.

### 31.3. The Gate Does Not Replace Runtime Request PEPs

A passing release assessment does not automatically deny an unauthorized HTTP request. Actual APIs, exports, brokers, cloud storage, and restore services must still evaluate policy on every action.

### 31.4. Failure Scope Needs Sufficient Detail

`UNAPPROVED_DATA_ACCESS_OR_EGRESS` explains why the gate failed, but the remediation finding must carry `obligationRef`, source/target/actor/action, tested path/version, severity, and a safe `evidenceRef` without raw samples.

## 32. Spring Boot: Preparing Sign-Off From Trusted Fact Sources

Production readiness assessment should be a workflow reading facts exclusively from authoritative providers. Callers may request an evaluation but must never self-select classification/owner/verification states.

~~~java
import org.springframework.stereotype.Service;

interface ApprovedProductionFacts {
    LabelReadinessFacts label(String releaseGateRef);
    PepReadinessFacts pep(String releaseGateRef);
    LifecycleReadinessFacts lifecycle(String releaseGateRef);
}

interface GovernanceReviewPermission {
    void requireEvaluate(String releaseGateRef);
    String currentReviewerRef();
}

interface ReleaseGateAudit {
    void recordAssessment(
        String releaseGateRef,
        String actorRef,
        String reasonCode
    );
}

record ReadinessAssessment(
    String releaseGateRef,
    String effect,
    String reasonCode
) {}

@Service
public final class LabelControlReadinessService {
    private final ApprovedProductionFacts facts;
    private final GovernanceReviewPermission permission;
    private final ReleaseGateAudit audit;
    private final ProductionLabelControlGate gate;

    public LabelControlReadinessService(
        ApprovedProductionFacts facts,
        GovernanceReviewPermission permission,
        ReleaseGateAudit audit,
        ProductionLabelControlGate gate
    ) {
        this.facts = facts;
        this.permission = permission;
        this.audit = audit;
        this.gate = gate;
    }

    public ReadinessAssessment evaluate(String releaseGateRef) {
        permission.requireEvaluate(releaseGateRef);

        LabelReadinessFacts label =
            facts.label(releaseGateRef);
        PepReadinessFacts pep =
            facts.pep(releaseGateRef);
        LifecycleReadinessFacts lifecycle =
            facts.lifecycle(releaseGateRef);

        ReleaseGateDecision decision =
            gate.evaluate(label, pep, lifecycle);

        audit.recordAssessment(
            releaseGateRef,
            permission.currentReviewerRef(),
            decision.reasonCode()
        );

        return new ReadinessAssessment(
            releaseGateRef,
            decision.effect().name(),
            decision.reasonCode()
        );
    }
}
~~~

### 32.1. Spring Dependency Injection

`ProductionLabelControlGate` must be registered as a Spring bean via `@Bean` or `@Component`; the snippet intentionally isolates core logic rather than forming a runnable application. A real system requires authentication, request validation, typed errors, tenant-aware authorization, and transaction/outbox guarantees.

### 32.2. TOCTOU and Policy Drift

Labels, role grants, release versions, or retention rules can change between reading facts and approval. Assessments must pin `snapshotRef`/`policyVersion`, revalidate close to promotion, and invalidate when sources change rather than relying on an earlier run.

### 32.3. Do Not Let the Assessment Endpoint Create Raw Access

The review endpoint should return only effect/reasonCode/opaque refs; detailed evidence resides in a separately authorized vault. If a user queries another tenant's `releaseGateRef`, permissions must deny before loading facts.

### 32.4. Audit Alone Is Insufficient Without Data-Plane Proof

An `APPROVED` row in the DB is a governance decision; actual PEPs must still be verified in production. If an audit write fails, the workflow must handle the error instead of falsely reporting completion.

## 33. JUnit: Negative/Positive Tests for the Release Gate

The following tests use Java 17 and JUnit Jupiter. They verify branch logic and demonstrate fail-safe semantics, **and do not replace tests running against real HTTP, SQL, brokers, cloud IAM, and data sinks**.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class ProductionLabelControlGateTest {
    private final ProductionLabelControlGate gate =
        new ProductionLabelControlGate();

    private LabelReadinessFacts label(boolean current) {
        return new LabelReadinessFacts(
            "asset-synthetic",
            "policy-v3",
            "deployment-synthetic-v5",
            true,
            current,
            true,
            true
        );
    }

    private PepReadinessFacts pep(
        boolean policyBound,
        boolean negativePass,
        boolean positivePass,
        boolean runtimeHealthy
    ) {
        return new PepReadinessFacts(
            true,
            policyBound,
            true,
            negativePass,
            positivePass,
            true,
            true,
            runtimeHealthy,
            runtimeHealthy
        );
    }

    private LifecycleReadinessFacts lifecycle(
        boolean copiesKnown
    ) {
        return new LifecycleReadinessFacts(
            true, true, copiesKnown, true
        );
    }

    @Test
    void labelOnlyMustNotPass() {
        var decision = gate.evaluate(
            label(true), pep(false, true, true, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "LABEL_WITHOUT_REQUIRED_CONTROLS",
            decision.reasonCode()
        );
    }

    @Test
    void unknownLabelNeedsReview() {
        var decision = gate.evaluate(
            label(false), pep(true, true, true, true),
            lifecycle(true)
        );
        assertEquals(
            GateEffect.HOLD_FOR_REVIEW,
            decision.effect()
        );
    }

    @Test
    void wrongActorCanReadIsBlocker() {
        var decision = gate.evaluate(
            label(true), pep(true, false, true, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "UNAPPROVED_DATA_ACCESS_OR_EGRESS",
            decision.reasonCode()
        );
    }

    @Test
    void denyAllIsNotGoodControl() {
        var decision = gate.evaluate(
            label(true), pep(true, true, false, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "LEGITIMATE_BUSINESS_FLOW_BROKEN",
            decision.reasonCode()
        );
    }

    @Test
    void scannerOutageDoesNotBecomeCleanPass() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, false),
            lifecycle(true)
        );
        assertEquals(
            GateEffect.HOLD_FOR_REVIEW,
            decision.effect()
        );
    }

    @Test
    void unknownCopyDispositionRequiresDecision() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, true),
            lifecycle(false)
        );
        assertFalse(decision.ready());
        assertEquals(
            "COPY_INVENTORY_OR_OUTCOMES_PARTIAL",
            decision.reasonCode()
        );
    }

    @Test
    void validBoundariesPermitOnlyScopedReadiness() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, true),
            lifecycle(true)
        );
        assertTrue(decision.ready());
        assertEquals(
            "LABEL_TO_CONTROL_VERIFIED_FOR_APPROVED_SCOPE",
            decision.reasonCode()
        );
    }
}
~~~

### 33.1. Ready Is Only an Outcome of Facts Within Scope

Passing all boolean tests does not prove the facts themselves are accurate. Production adapters require policy-version binding, authority, data-plane verification, and source health; attackers must not be able to set flags themselves.

### 33.2. Add Permutation Tests

Permitted actor with wrong tenant, error response leaks, raw exports, old DLQ events, expired holds, restored deleted records, unknown external vendors, stale policy caches, new schema fields, and failed copy cleanup all require tests at the appropriate layers.

### 33.3. Test Quality Must Not Depend on Raw PII

Use synthetic orders/customers/test secrets, avoiding pushing production identities into test reports or emails. Configure fake outbound SMS/email channels so messages are never sent unintentionally.

## 34. Test Matrix: Actor, Action, Resource, and Expected Effect

Do not use a single admin principal to test every control. When permissions depend on tenant, purpose, assignment, time, record, or channel, build a **risk-representative context set**.

| Actor / Action | Resource / Condition | Expected Effect | Test |
|---|---|---|---|
| Customer VIEW_STATUS | Own authorized order | ALLOW_MINIMAL | Exactly allowed fields |
| Customer VIEW_STATUS | Other customer same tenant | DENY | No data in body/log |
| Customer VIEW_STATUS | Another tenant order | DENY | BOLA/IDOR negative |
| Customer EXPORT_RAW | Own order | DENY unless separately approved | Export URL absent |
| Support VIEW_MASKED_CONTACT | Assigned case | ALLOW_MASKED | No raw value in network |
| Support REVEAL_RAW | Not approved | DENY | No token/lookup bypass |
| Courier READ_CONTACT | Active assigned delivery | Scoped ALLOW_RAW if approved | Task time limit |
| Courier READ_CONTACT | Expired/unassigned task | DENY | Stale cache check |
| Payment job READ_CREDENTIAL_REF | Approved reconciliation | Minimal ref only | Service IAM and query |
| Analytics READ_AGGREGATE | Approved cohort | AGGREGATE | Check inference risk |
| Analyst EXPORT_RAW | Only view dashboard | DENY | Worker enforcement |
| Partner RECEIVE_EVENT | Approved status consumer | Minimal event | Envelope and topic grants |
| Unapproved partner SUBSCRIBE | Restricted topic | DENY | Consumer broker ACL |
| AI support RETRIEVE | Assigned source document | Filtered context | No other tenant chunk |
| AI support RETRIEVE | Another tenant source | DENY/OMIT | Tool gateway negative |
| Operator RESTORE | Approved isolated DR task | Restricted operation | Current hold/tombstone |
| Deletion worker DELETE | Expired row no hold | Approved disposition | Per-copy verified |
| Deletion worker DELETE | Active held row | HOLD | Access remains restricted |
| CI runner READ_PRODUCTION_DUMP | Unapproved test | DENY | Artifact/source guard |

### 34.1. Positive Tests Verify Integrity/Availability

If a PEP denies all users, every negative test passes while customers/couriers cannot use the system. Every critical feature needs positive assertions confirming expected fields and authorized workflows.

### 34.2. Error Paths Require Separate Checks

When a user lacks permission, a 403 body might have an exception handler echo `orderRef`/phone. When SQL fails, stack traces/SQL bindings might leak. Test negative behavior on both the response and downstream sinks.

### 34.3. Coverage Versioning

Each test case pins deployment/schema/policy versions and sampled actor contexts; passing API v2 does not auto-pass a legacy v1 route, export v3, or SaaS copy.

## 35. Integration and End-to-End Test Strategy by PEP Layer

The unit tests in Section 33 prove only the gate algorithm—they do not verify **production IAM, deployed serializers, cloud policies, broker subscriptions, retention, or data sinks**. Build a risk-based E2E suite.

### 35.1. API, DTO, and Database

- Test real Spring Security filters/configs without mocking away authorization.
- Success and denied requests, JSON optional/nested shapes, GraphQL, pagination, errors.
- Runtime SQL projections, field grants/row scopes, stored procedures, and ORM lazy loads.
- BOLA cross-tenant, unauthorized same-tenant records, expired assignments, and actor delegation.
- Authenticated support masked view, separated from raw reveal/export actions.
- Mass assignment cannot mutate tenant, label, hold, consent, or internal flags.
- Cache key/response segregation across allowed masked/minimal/raw profiles.
- Positive business workflows do not return null status or break functionality.

### 35.2. Events, Logs, and SaaS

- Event producers, broker ACLs, key/header/body, DLQ, and retained old versions.
- Source/target schema evolution and CDC tombstone/replay consistency.
- App/gateway/WAF/APM traces and query logs retain no raw synthetic canaries.
- DLP modes (audit-only vs block) verified with safe synthetic outbound probes.
- Cloud anonymous object access/signed-link expiry/versions; actual readback of role grants.
- External recipient approvals/regions, vendor copy outcomes, and known limitations.

### 35.3. AI, Nonproduction, and Lifecycle

- RAG retrieval/source ACLs and tool outputs before reaching the model; forbidden cross-tenant chunks absent.
- Training/evaluation datasets and provider purpose/retention reviewed.
- Test/CI artifacts synthetic; dump/debug outputs hold no real sensitive values.
- Expired records disposed within approved scope; held records protected.
- Deleted/corrected records do not reappear after restore/replay/backfill.
- Backup vault access/immutable retention and isolated restore safety.
- Unscannable/partial sources marked `UNKNOWN`, with owner and follow-up.

### 35.4. Verifying the Human Factor

The policy owner approves labels/necessity; the security reviewer assesses effective controls; the platform owner demonstrates runtime PEPs; the privacy/records owner confirms retention/holds; the release approver signs the final decision. Do not allow one person to self-approve high-risk fields when SoD requires separation.

## 36. Metric Contract: Label Control Coverage Needs the Right Denominator

Do not substitute "percentage of labeled assets" for "percentage of requirements with proven controls."

| Metric | Computed Over Scope / Version | Do Not Infer |
|---|---|---|
| Verified labels | Labels with provenance/current | PEP is running |
| Expected control obligations | Approved policy × inventory × action × boundary | Number of unique fields |
| Deployed PEP obligations | Config of actual in-scope release | All tests pass |
| Qualified verified controls | Valid fresh data-plane evidence | Universal compliance |
| Labeled but unverified | Required labeled obligations lacking proof | All are exploitable |
| Proven bypasses | Actual wrong-actor/raw egress | All copies exposed |
| High-risk extra fields | Restricted/Unknown outside purpose | % risk loss |
| Required completeness | Legitimate fields actually served | Negative security passed |
| Unknown/partial sources | Planned scope missing visibility | Low sensitivity |
| Evidence freshness | Verified within approved interval | Scan content 100% accurate |
| Copy dispositions | Per-copy Verified/Pending/Held/Unknown | Global external erasure |
| Access drift | Effective grants vs approved policies | Catalog state alone |
| Remediation verified | Actual readback after fix | Ticket merely Done |

### 36.1. Core Formula

Where \(O\) is the set of expected obligations and \(V\subseteq O\) is the set of qualified verified obligations within **the same snapshot/versions**:

\[
C_{\mathrm{control}}=\frac{|V|}{|O|}\quad\text{when }|O|>0.
\]

If \(|O|=0\), display N/A rather than defaulting to 100%. If inventory lacks sources, report coverage limitations and Unknowns alongside it.

### 36.2. Counting Obligations Differs From Counting Unique Labels

A single phone field appearing in API, export, Kafka, and APM generates at least four control edges. Verifying 3/4 does not mean the data is "75% safe"; one open public export path can still be Critical.

### 36.3. Unverified Controls Differ From Proven Leaks

`PARTIAL`/`UNOBSERVABLE` is an evidence gap; confirmed unauthorized egress is a proven bypass. Neither may be marked fully verified, though incident handling prioritizes them differently.

### 36.4. Measure Positive Functionality Too

If every output returns 403, sensitive field leakage is 0, yet legitimate customers/couriers are blocked. Required-field completeness, authorized action pass rates, and Integrity/Availability checks are essential companion metrics.

## 37. Prometheus/PromQL: Observing Without Creating New Sensitive Data

The exporter must emit **aggregated, low-cardinality labels** such as `environment`, `boundary_type`, `risk_tier`, `verification_state`, and `source_type`. Never place customer IDs, phone numbers, `orderRef`, raw URIs, vendor secrets, or evidence bearer links into time series.

~~~text
label_control_expected_obligations{environment="production",boundary_type="api",risk_tier="high"} 50
label_control_verified_obligations{environment="production",boundary_type="api",risk_tier="high"} 44
label_control_unverified_obligations{environment="production",boundary_type="api",risk_tier="high"} 6
label_control_proven_bypasses{environment="production",boundary_type="api",risk_tier="high"} 1
label_control_unknown_sources{environment="production",source_type="saas"} 2
label_control_excess_restricted_fields{environment="production",boundary_type="api"} 1
label_control_copy_unknown{environment="production",copy_type="external_vendor"} 3
label_control_source_health{environment="production",source_type="api_contract",state="healthy"} 1
label_control_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 37.1. Coverage Ratio

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_verified_obligations
)
/
sum by (environment, boundary_type, risk_tier) (
  label_control_expected_obligations
)
~~~

Keep numerator and denominator on the same snapshot; an absent/zero denominator must not yield 100%. Avoid double-counting an all-tier series if per-tier series are already present.

### 37.2. Alert on Confirmed Bypass

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_proven_bypasses
) > 0
~~~

Route alert severity per approved incident policy; a single Restricted raw export can block promotion immediately even when average coverage nears 100%.

### 37.3. Freshness

~~~promql
time() -
label_control_snapshot_timestamp_seconds{
  environment="production"
}
~~~

Compare against the approved evidence freshness SLO rather than applying one uniform threshold to all sources.

### 37.4. A Gauge Is Not a Counter

Verified obligations can decrease when source schemas/labels change or tests are invalidated; never run `rate()`/`increase()` on snapshot gauges as throughput. To count incidents or remediations per hour, create dedicated idempotent event counters.

### 37.5. Silent Scanners

A zero-leak series or missing samples during a connector 403/timeout does not mean safe. Dashboards must display last healthy timestamp, expected source coverage, unknown counts, and alert on exporter absence.

## 38. SLOs, Alert Routing, and Residual Risk Reporting

A high percentage KPI must never hide a critical bypass. SLOs should be approved targets tailored by sensitivity/impact rather than one organization-wide percentage applied uniformly to all data paths.

### 38.1. Suggested SLIs

- Verified obligations by risk tier and source/recipient boundary.
- Critical/High control gaps and their age.
- Confirmed unapproved raw field egress and cross-tenant access.
- Positive business flows and necessary-field completeness.
- Unknown/partial source visibility and evidence age.
- Label drift, policy-version mismatches, and new unreviewed fields.
- Historical external copy Pending/Unknown counts and hold-aware dispositions.
- Error path/log/canary compliance and source health.
- Time to containment and independently verified remediation.
- Exception counts/expiry and repeated regressions.

### 38.2. Alert Ownership

Security on-call handles active public Restricted exposure; app owners handle DTOs; IAM owners handle cloud/export grants; data stewards investigate Unknown labels; records owners handle retention/holds; vendor sponsors follow up on external copies. Never leave alerts unowned; route them to the proper workflow and priority.

### 38.3. Do Not Blindly Reward "Fields Removed"

An already minimal status API may not need further field reductions. Dropping `deliveryStatus` to boost a KPI breaks Integrity/Availability; the goal is accurate necessary fields, zero excess fields in verified scope, valid access rights, and source coverage.

### 38.4. Snapshot Scope Changes

A drop in coverage when scanners discover additional sources/copies does not necessarily mean protection worsened; report scope delta/version, old vs new denominator, and Unknown resolution.

## 39. Change Triggers That Invalidate Prior Evidence

A PEP verified today may fail after a release rollback, schema change, or vendor import. Establish event triggers alongside periodic reconciliation.

| Trigger | Control to Re-Verify | Exposure Prevented |
|---|---|---|
| Source schema adds raw field | Label + DTO + query + DLP | Mass egress |
| Label upgrade/downgrade | PDP cache, PEP, owner approval | Stale classification |
| Actor role/grant change | IAM/ABAC, effective permissions | Overbroad access |
| New export/recipient/vendor | Field projection, contract, copy ledger | External raw sharing |
| Kafka schema or consumer change | Body/key/headers/topic ACL | Message leak |
| APM/SDK/logger update | Producers/collectors/archives | Raw telemetry |
| New AI tool/model/index | Retrieval ACL + provider scope | Context data leak |
| Retention/hold/deletion rule change | TTL, backups, restore | Over-retention/resurrection |
| Source scanner outage | Coverage/health/verdict | False-green |
| Restore/replay/backfill | Current labels, tombstones | Old raw data returned |
| Legacy endpoint enabled | Server response/error path | Version-based bypass |
| Exception expiry | Action permissions and risk owner review | Permanent waiver |
| New nonprod/preview | CI/test data and outbound endpoints | Production PII leak |

### 39.1. Continuous Checks Do Not Replace Reviews

Runtime canaries detect regressions, while periodic owner reviews verify purpose/necessity/labels/contracts. Use both; event systems can drop events, making reconciliation essential.

### 39.2. Versioned Decision History

When an override/exception changes, preserve prior approval/evidence/expiry history rather than overwriting to hide gaps. Enforce remediation follow-up and independent verification where policy requires.

## 40. Fail-Safe/Degraded Mode: When a PEP or Evidence Source Fails

### 40.1. PDP / Label Registry Unavailable

Never default to `ALLOW_RAW`. Approved fallbacks may deny export/raw actions or serve minimal pre-approved responses using short cache TTLs, depending on business safety/Availability. Test stale cache versions, policy upgrades, and offline modes.

### 40.2. DLP Outage

If external raw egress relies on blocking DLP, do not silently switch to audit-only or allow-all to keep deployments moving. Defer exports or route through controlled exceptions per approved authority.

### 40.3. Scanner / Monitoring Outage

Do not conclude "no leak" when zero findings appear. Mark gate evidence `UNKNOWN`, assign owner/escalation, raise source-health alerts, and re-evaluate upon recovery.

### 40.4. Log Collector Outage

Never enable full HTTP payload debugging "temporarily to trace issues"; retries/spools/queues still carry sensitivity/retention/IAM constraints, and producer allowlists must remain enforced. Required audit events must not be dropped in violation of policy.

### 40.5. Backup Restore Emergency

DR procedures may require speed, yet must still restrict environments, use privileged timebound identities, apply current ACLs/holds/tombstones before serving, log audits, and undergo post-use review. Never skip PEPs merely because a backup is labeled.

### 40.6. Integration Resilience Tests

Simulate policy timeouts, label conflicts, connector 403/429s, partial scans, lost events, broker retries, late deletion tombstones, stale service identities, and partial exports. Evaluate both controlled failure behavior and legitimate safe operations.

## 41. Case Study: Label-Based Release Check for Order Status API

### 41.1. Context

Order Service (Spring Boot), PostgreSQL, Redis, Kafka, API gateway/APM, cloud exports, partner CRM, backup vault, and a RAG support assistant. The data owner classified:

| Field | Illustrative Label | Needed for Customer Status? | Expected Effect |
|---|---|---|---|
| `orderRef` | Internal/Linkable | Yes | `ALLOW_MINIMAL` |
| `deliveryStatus` | Internal | Yes | `ALLOW_MINIMAL` |
| `estimatedDeliveryAt` | Internal | Yes | `ALLOW_MINIMAL` |
| `recipientName` | Confidential | No | `OMIT` |
| `recipientPhone` | Confidential | No | `OMIT` |
| `shippingAddress` | Confidential | No | `OMIT` |
| `customerEmail` | Confidential | No | `OMIT` |
| `paymentCredentialRef` | Restricted | No | `OMIT` |
| `supportNote` | Unknown/unstructured | No | `OMIT/REVIEW` |
| `internalRiskScore` | Restricted/derived | No | `OMIT` |
| `rawPartnerMetadata` | Unknown/dynamic | No | `OMIT/REVIEW` |
| `customerRef` | Linkable/Internal | No | `OMIT` |

The **baseline** contains 12 canonical field identities. Purpose `VIEW_DELIVERY_STATUS` needs only 3 legacy fields. The v2 target also adds 1 approved derived field `deliveryWindow` for the ETA UI, provided it receives business owner approval and representation/accuracy tests.

### 41.2. False-Green Risk

The data catalog labels all 12 fields, yet API v1 returns the full entity. The frontend hides phone in the UI; the Kafka event key still holds the phone number; the export worker builds raw CSVs; the APM SDK logs query strings. Dashboards claim "100% classification," yet control coverage lacks data-plane evidence.

### 41.3. Server Boundary Fixes

1. Backend verifies customer/tenant/record entitlement.
2. Repository selects `orderRef`, `deliveryStatus`, and ETA; the derived field is validly computed without `SELECT *`.
3. DTO v2 emits only the 4 approved fields without adding an unnecessary masked phone.
4. Error handlers/GraphQL/legacy routes undergo profile tests.
5. Export and courier flows enforce action-specific PEPs rather than reusing `VIEW_STATUS` permissions.
6. Logging/gateway/APM and Kafka producers/keys/headers/DLQs are fixed independently.
7. Existing Redis v1 caches, old events, partner CSVs, backups, and RAG chunks enter the copy ledger with disposition states.

### 41.4. Field Metrics

- Baseline fields = **12**.
- Old fields retained = **3**.
- Verified removed baseline fields at output boundary = **9**.
- New approved field `deliveryWindow` = **1**.
- Current target fields = **4**.
- Net field decrease = **12 − 4 = 8**, **distinct from 9 baseline fields removed**.
- Field reduction ratio against baseline = **9/12 = 75%** within the verified API v2 scope.
- Necessary-field completeness = **4/4**, if actual responses and business tests pass.

Never claim "removed 9 fields across the whole system": the source DB, v1 events, backups, and vendor exports may still retain the data.

### 41.5. Control Obligations for the Same Case

Suppose approved inventory/policy materializes **12 control obligations**:

| Group | Expected | Qualified Verified | Status |
|---|---:|---:|---|
| Customer API auth/DTO/success/error | 3 | 3 | `VERIFIED_IN_SCOPE` |
| DB read projection/tenant filter | 2 | 2 | `VERIFIED_IN_SCOPE` |
| Export action/recipient control | 1 | 0 | `PROVEN_BYPASS` |
| Kafka envelope/subscriber policy | 1 | 1 | `VERIFIED_CURRENT_EVENT` |
| App/gateway/APM log fields | 2 | 1 | `PARTIAL_APM` |
| SaaS external copy constraints | 1 | 0 | `UNKNOWN_RECIPIENT` |
| RAG retrieval source ACL | 1 | 1 | `VERIFIED_IN_SCOPE` |
| Restore/hold/tombstone gates | 1 | 1 | `VERIFIED_TEST_SCOPE` |
| **Total** | **12** | **9** | **3 obligations unverified** |

**Verified control coverage = 9/12 = 75%**, yet there is a **confirmed unauthorized raw export**, meaning **NO GO** under the illustrative risk gate despite a high overall percentage. Note how this differs from the 75% field reduction: the two ratios happen to match numerically while measuring **completely different populations**.

### 41.6. Release Decision and Remediation

The release owner selects **NO_GO for the raw-export feature**, contains the export path, and initiates an incident/security review for actual unauthorized exposure. They may allow the scoped minimal customer status if that PEP is verified and policy/architecture guarantee no bypass; all decisions require authority and testing. Partial APM and Unknown external copies retain dedicated owners/due dates/reviews without being converted to PASS.

### 41.7. Responsible Reporting

"Status API v2 verified removal of 9/12 baseline fields at the output boundary while preserving 4/4 necessary fields; 9/12 portfolio expected control obligations are verified. One export PEP has a confirmed bypass, APM is incomplete, and an external copy is Unknown: **fails full release gate**. Containment/remediation and per-copy tracking assigned."

## 42. Production Acceptance Matrix: What Must Be Tested

| Scenario | Expected Outcome |
|---|---|
| Catalog has Confidential label, no PEP binding | BLOCK/MISSING_CONTROL |
| PEP configured only in Git, not deployed | UNVERIFIED/BLOCK by policy |
| Label CURRENT but runtime test uses old release | Evidence invalid |
| Source field renamed `phone`→`mobileContact` | Canonical lineage preserved |
| New nested dynamic field not classified | UNKNOWN/strict contract action |
| ML classifier PROPOSED label | No automatic Public |
| OCR cannot parse encrypted ZIP | Unknown not safe |
| DLP zero findings, scanner is 403 | Source health gap |
| Authorized customer sees own status | Correct minimal fields |
| Authenticated customer sees other record | DENY, no body leak |
| Customer tenant A requests tenant B | DENY/BOLA prevention |
| Customer status endpoint returns ORM entity | Excess fields fail |
| Client uses CSS hide on phone | Raw response still FAIL |
| Optional error response includes `recipientPhone` | Error PEP fail |
| Legacy v1 endpoint active with old DTO | Version-specific fail |
| GraphQL nested resolver returns restricted field | Field auth fail |
| Server SQL uses `SELECT *` to build minimal DTO | DB-read minimization finding |
| DB RLS correct rows but user gets Restricted column | Column/action control gap |
| Query correct fields but wrong tenant join | Record authorization fail |
| Client PATCH `classification=Public` | Reject/ignore per strict policy |
| Client PATCH `tenantRef` / `holdRef` | Server protected attrs |
| Support READ_MASKED but raw export allowed | Action PEP missing |
| Courier authorized task needs raw contact | Scoped positive test pass |
| Courier task expired but raw cache still served | Time/context auth fail |
| Tokenized phone has open lookup endpoint | Token-vault access failure |
| Hash email declared anonymous without review | Linkability finding |
| PDF visual redaction leaves text layer | Redaction failure |
| Export object tagged Restricted but public ACL | Effective IAM fail |
| Signed URL expired but old CSV downloaded | Historical copy still pending |
| SaaS processor adds subprocessor | Recipient review trigger |
| Kafka status body minimal, key contains phone | Envelope leak |
| Kafka unapproved consumer reads event | Broker authorization fail |
| CDC before-image contains raw fields | CDC recipient policy review |
| Kafka v2 clean, v1 DLQ remains | Historical copy state |
| Error DLQ stores full raw failed record | Quarantine/retention failure |
| App logger clean, APM captures raw URL | Observability sink fail |
| Synthetic canary goes into SIEM | Logging PEP failure |
| Prometheus label contains `orderRef`/email | Metric privacy/cardinality fail |
| DLP rule audit-only but required BLOCK | Enforcement-mode fail |
| DLP policy upgraded but endpoint agent stale | Policy drift |
| RAG chunk without source ACL | Retrieval PEP fail |
| AI model prompt says don't reveal raw | Not a security proof |
| Tool caller obtains other tenant data | Backend tool auth fail |
| Training purpose not approved by data owner | Purpose gate fail |
| CI fixture copies production data | Nonprod protection fail |
| CI screenshot/test log contains raw PII | Secondary copy remediation |
| Retention tag=30d but job stopped | Lifecycle enforcement fail |
| Source row deleted, warehouse record still visible | Copy propagation gap |
| Legal hold active and deletion job purges held record | Hold violation |
| Backup immutable under valid hold | HELD, not erased |
| Restore revives deleted record | Tombstone/restore gate fail |
| Vendor deletion HTTP 202 Accepted | Pending not Verified |
| External vendor refuses copy enumeration | Unknown, sponsor follow-up |
| Deny-all config blocks legitimate status | Positive functionality fail |
| Unknown label auto-transformed to Public | Governance/authorization fail |
| High-risk waiver has no expiry | Rejected/invalid exception |
| High-risk reviewer self-approves when SoD required | Approval violation |
| Source connector only scans first page | PARTIAL/Unknown coverage |
| Monitoring exporter missing series | Missing != zero |
| Expected control table missing source entirely | Reconciliation finding |
| Control verified on one actor, others untested | Scoped verification only |
| Policy changed after evidence snapshot | Reverify |
| Source label upgraded after PEP cache | Cache invalidation review |
| Producer replay resurrects old raw event | Replay policy fail |
| Rollback re-enables vulnerable export | Rollback gate fail |
| No `evidenceRef` but status VERIFIED | Unsupported verdict |
| `EvidenceRef` is public bearer URL | Evidence access failure |
| 99% controls verified, one Restricted public exposure | NO_GO/incident route |
| 100% labels assigned, zero runtime PEP test | Labeled, not protected |
| Source code tests pass, production IAM differs | Runtime verification still required |

### 42.1. Scope Subsetting Is Allowed, Erasing Risk Is Not

An API not using AI/RAG may record `NOT_APPLICABLE_APPROVED` for that control with reason/owner; never convert a real external processor into N/A merely due to inability to test.

### 42.2. Using Synthetic Data

Use fake identities, dummy tokens/canaries, test tenants, and isolated partner endpoints; never trigger unintended real payments/emails/SMS or log real customer support notes.

### 42.3. Tests Do Not Verify Every Point in Time

Supplement with post-release drift monitoring; actual verified evidence requires timestamps, policy/source/deployment versions, and coverage limitations.

## 43. Runbook: Label Present Yet PEP Bypassed

1. **Identify affected scope:** field/source/`copyRef`, classification/provenance, actor/action/purpose/recipient, deployed version, when observed; use a controlled `evidenceRef` without pasting raw values.
2. **Separate confirmed vs unverified:** proven public/raw responses differ from an unavailable scanner or unconfigured policy.
3. **Escalate active exposure:** confirmed public Restricted data, cross-tenant access, active credentials, or unapproved external raw egress follow incident policy without waiting for a review meeting.
4. **Contain the right path:** disable export, tighten IAM, roll back safely, halt unsafe logging, or block output; preserve minimal legitimate flows when authorized.
5. **Inspect policy bindings:** expected control obligation, PDP decision, exact PEP deployment/version, source label state, actor/resource trust.
6. **Check all side paths:** legacy/error/GraphQL/admin/bulk handlers, broker keys/headers/DLQs, APM, caches/CDNs, object/signed links, SaaS, and AI tools.
7. **Assess historical copies:** local CSVs, Kafka v1, cloud versions, log spools, warehouses, RAG, backup/DR; track per-copy state.
8. **Check lifecycle:** retention, legal holds, deletions/corrections; never perform destructive wipes just to close a finding.
9. **Fix root cause:** DTO/query/ABAC/export PEP/event schema/DLP/cloud policy/log allowlist/AI retrieval ACL—not just altering the label string.
10. **Run negative and positive tests:** unauthorized paths denied/omitted; legitimate workflows remain intact.
11. **Production readback:** actual permissions/fields/sinks/current versions; involve an independent verifier where policy requires.
12. **Update evidence/decision:** `PROVEN_BYPASS` resolved within tested scope, remaining Unknown/Pending/Held states, owner/next review.
13. **Watch for recurrence:** schemas, roles, vendors, logging SDKs, indexes, backup restores/rollbacks.
14. **Close remediation only on evidence:** ticket Done, PR merged, or alert suppressed is insufficient.

### 43.1. The Hard Part: Containment Does Not Delete Existing Copies

Disabling a public link blocks new downloads, yet files already fetched by a partner remain; stopping raw logging does not erase old APM archives. Maintain the copy ledger, ownership, and downstream disposition.

### 43.2. Do Not Blindly Erase Forensic Logs

Incidents require preserving approved evidence under access/retention/hold rules while preventing new raw samples from forming. Use a scoped forensic vault with a cleanup policy.

## 44. Runbook: Scanner/Label Registry/PDP Unavailable Pre-Release

A release gate can "look clean" when evidence sources go dark. Outage runbook:

1. Read the last healthy source snapshot, connector type, scan capability, pagination/timeouts/403s, policy version, and data scope.
2. Never treat 0 findings/0 fields as Verified; mark `UNKNOWN`/`PARTIAL` against the original expected denominator.
3. Determine whether high-risk actions require `BLOCK`/`DEFER` under the approved failure policy; never auto-`ALLOW_RAW`.
4. Check if runtime PEPs operate independently or suffer stale policy caches; verify effective IAM/DTO/field outputs using safe probes where feasible.
5. Restore connectors/label registries/PDPs using scoped credentials; never hardcode admin access in scripts.
6. Post-restore, reconcile expected sources/obligations and re-evaluate schema/label changes missed during the outage.
7. Re-run tests/verification, pin current versions, and update evidence refs.
8. Escalate any observed leak; track incidents separately from availability/degraded-mode issues.
9. Report the outage window, unobserved paths/copies, compensating controls, and sign-off requirements.
10. Never manipulate `dueAt`, evidence freshness, or coverage denominators to polish dashboards.

### 44.1. Halting the Entire Platform Is Not Always Necessary

If an auxiliary evidence scanner fails while server-side PEPs still enforce a proven safe minimal profile, the release owner can make a risk decision per policy. Even so, do not assign the same `VERIFIED` state when proof is missing.

### 44.2. Watch Data Generated During the Outage

New schema fields, vendor exports, event consumers, or rollback deployments occurring during unmonitored windows require catch-up reviews rather than simply resetting a heartbeat.

## 45. Sample Pre-GO Review Package

A review package can be structured as follows:

| Group | Verifiable Confirmation Statement | Evidence |
|---|---|---|
| Scope | Which release, policy, sources/targets, purposes, and tenant cohorts are covered? | `ReleaseRef`, policy/`schemaRefs` |
| Labels | Are owner/current provenance complete, and what Unknowns remain? | Verified catalog snapshot |
| Necessity | Which collected/read/returned fields are genuinely required? | Approved data profile |
| Actor/action | Are permissions for VIEW/MASK/RAW/EXPORT/DELETE separated? | PDP matrix and tests |
| PEP | Does every obligation have a deployed enforcement point? | PEP inventory/config versions |
| Data plane | Are allowed fields present and forbidden fields absent? | HTTP/SQL/event/sink proofs |
| Object/recipient | Are actual IAM/ACLs/contracts/copies accurate? | Cloud/vendor evidence |
| Lifecycle | Have retention/holds/deletions/corrections/restores been checked? | Copy ledger/outcomes |
| Recovery | Does rollback reintroduce old policies/raw data? | Safe rollback/DR tests |
| Monitoring | Are source health, drift/incident alerts, and owners active? | Dashboard/alert evidence |
| Open risks | Critical bypasses, Unknowns/waivers, next actions? | Findings register |
| Decision | Who is authorized for GO/NO_GO/CONDITIONAL? | Authorized sign-off event |

### 45.1. Sentence-Form Review Feedback Instead of Checkboxes

"Tested GET status on deployment v5 with unauthorized tenant B, received 403, response/errors/logs contained no raw data; authorized order owner received 4/4 approved fields; raw export remains BLOCKED due to missing PEP; vendor copy remains Unknown." That carries far more value than "Authorization checked: Yes."

### 45.2. Separate Waivers From Completion

`CONDITIONAL` approval with accepted residual risk must specify reason, scope, expiry, compensating controls, and approver; never fold it into the verified percentage.

## 46. Guided Case Exercises

### A. Catalog 100% Labeled, PEP 60% Verified

**Prompt:** A team claims go-live readiness because every field has a label.

**Solution:** Classification coverage differs from control coverage. Generate expected obligations, reconcile against actual PEP verifications and high-risk residuals; never infer pass from 100% labels.

### B. One Source Unknown Due to Scanner 403

**Prompt:** Dashboard shows zero Restricted findings.

**Solution:** Mark `UNKNOWN`/partial, trigger source-health alert, keep in denominator, assign owner review; never auto-mark Public.

### C. User With VIEW_MASKED Can Download Raw CSV

**Prompt:** The UI hides the export button, yet the direct URL works.

**Solution:** Missing server-side `EXPORT_RAW` PEP; deny/restrict the worker, test direct APIs and signed URLs, and review historical downloads.

### D. Status v1 Had 12 Fields, v2 Has 4 Including 1 Approved Derived Field

**Prompt:** Given v2 keeps 3 baseline fields and adds 1, compute removed and net decrease.

**Solution:** Removed baseline = 9; net decrease = 8; scope-specific reduction = 9/12 = 75%. Source/copies remain managed separately.

### E. Source Data Labeled Restricted With KMS Encryption at Rest

**Prompt:** Can all employees be granted `GetObject`?

**Solution:** No. Encryption does not replace actor/purpose/action effective IAM. Test public/direct reads alongside legitimate granted uses.

### F. Kafka v2 Minimal, v1 DLQ Retains Phone

**Prompt:** Does the new producer allow marking "data erased everywhere"?

**Solution:** No. v2 egress controls may be Verified; historical copies stay `Pending`/`HELD`/`UNKNOWN` per retention/hold rules.

### G. Old Backup Contains a Deleted Record

**Prompt:** Is serving the deleted record again upon restore acceptable?

**Solution:** Require current tombstone/hold/correction access gates and isolated restore verification so unauthorized records are not re-served.

### H. AI Source Document Restricted, Vector Index Filter Ignores ACL

**Prompt:** Is a prompt saying "do not disclose PII" enough?

**Solution:** No; tool/retrieval PEPs must filter tenant/document/purpose before the model sees context; run cross-tenant tests.

### I. Remediation PR Merged, Yet Prod Test Fails

**Prompt:** Can the finding be closed?

**Solution:** No; actual data-plane readback failed, root cause persists, keep owner and next verification active.

### J. 99% Control Coverage, One Public Restricted Field

**Prompt:** Decide purely on the average ratio?

**Solution:** No; trigger incident/`NO_GO` under the high-risk gate and contain the exposed boundary immediately.

### K. Deny-All Prevents Couriers From Contacting Recipients

**Prompt:** Is that a privacy success?

**Solution:** No; necessary service functionality/Availability fails. Design scoped raw contact access with assignment/time/action constraints.

### L. Data Subject Deletion Request, SaaS Returns 202

**Prompt:** Can it be recorded as `VERIFIED_DISPOSED`?

**Solution:** Not yet. Mark `PENDING`/recipient-reported until evidence exists within available scope; vendor sponsor follows up.

## 47. Checklist Maturity Roadmap: From Manual to Continuous Assurance

### 47.1. Level 0 — Label-Only

Tags/spreadsheets/catalogs exist without policy-to-PEP mapping. Start with one high-risk flow, defining purpose, fields, owner, actors, recipients, and actual exposure.

### 47.2. Level 1 — Expected Obligations

Build a table of data label × actor/action/purpose × boundary/PEP, owners, and required evidence. Apply strict server DTOs, least privilege, export separation, and log allowlists.

### 47.3. Level 2 — Evidence-Based Release Gate

Schema/label diffs trigger tests; maintain positive/negative actor-path integration, source health, copy lifecycle inventory, release sign-off, and rollback gates.

### 47.4. Level 3 — Policy Versioning and Cross-Copy Assurance

Map labels/retention/holds across APIs, events, warehouses, vendors, RAG, and backups; check actual target states and per-copy dispositions rather than just the primary DB.

### 47.5. Level 4 — Continuous Drift and Incident Controls

Monitor schema/ACL/recipient/SDK/model changes; run synthetic canaries, data-plane verification, risk-based remediation, periodic owner reviews, source outage alerts, and controlled exceptions.

### 47.6. Avoiding Review Fatigue

Do not force every static Public document onto the same cadence as active Restricted exports, yet Unknown/high-risk sources must always retain reviewers/triggers. Maturity does not mean more checkboxes; it means **fewer surprises backed by trustworthy evidence**.

## 48. Consolidated Production Review Checklist

### 48.1. Data, Label, Purpose

- [ ] Inventory covers assets/copies/sinks/recipients within approved scope.
- [ ] Field/record/document/event/derived labels carry provenance and owners.
- [ ] `UNKNOWN`/`STALE`/`CONFLICTED` classifications have defined handling rather than auto-Public.
- [ ] Purpose, actor, action, recipient, and tenant/resource entitlements are clear.
- [ ] C/I/A, record lifecycle, holds, and legal/contract obligations are evaluated separately.
- [ ] Data owner defines necessary fields/transformations per use case.
- [ ] `PolicyVersions`, schemas, release refs, and label changes are pinned/reviewed.

### 48.2. Enforcement

- [ ] Every expected control obligation has a PEP/owner/test mapping.
- [ ] Controllers/services do not return raw entities or `Map`s exposing unnecessary data.
- [ ] Backend row/tenant/field authorization has positive/negative proofs.
- [ ] Server masking/omission matches purpose; `VIEW` differs from `EXPORT`.
- [ ] Input DTOs are strict; client role/label/hold/consent claims are never trusted.
- [ ] SQL/warehouse/cloud/IAM rules are effective on deployed resources.
- [ ] Exports/cloud objects/links/partner egress are restricted and tested.
- [ ] Event keys/headers/bodies/DLQs, CDC/replays, and broker ACLs are verified.
- [ ] Logs/APM/metrics/CI create no raw sensitive copies beyond purpose.
- [ ] AI/RAG tool retrieval/filtering/recipient retention are verified.
- [ ] Source/target backup/restore/retention/hold/deletion/correction have gates.
- [ ] Break-glass/exceptions specify scope, owner, audit, and expiry.

### 48.3. Assurance and Operations

- [ ] Actual release/policy/PEP versions match the evidence.
- [ ] Error/legacy/GraphQL/export/SaaS/AI/sink paths have explicit coverage.
- [ ] Zero scanner findings are never relied upon when source health is unavailable.
- [ ] Negative tests deny wrong actors/cross-tenant access/raw egress.
- [ ] Positive tests preserve necessary fields/business correctness.
- [ ] Known copies record `Verified`/`Pending`/`Held`/`Unknown` outcomes.
- [ ] Critical bypasses route to incident response rather than being hidden by average KPIs.
- [ ] Expected obligation reconciliation does not silently drop unscanned sources.
- [ ] `EvidenceRefs` are scoped/authorized and contain no raw PII/secrets.
- [ ] Canary/rollback/restore controls are tested.
- [ ] Drift monitoring and re-verification triggers remain active.
- [ ] Authorized release owner signs `GO`/`NO_GO`/`CONDITIONAL` with residual risks stated.

## 49. Handover, Self-Check, and Conclusion Checklist

### 49.1. Handing Over to Operations

- [ ] Hand over inventory/data owners and policy/taxonomy/version refs.
- [ ] Hand over PEP mappings by actor/action/recipient/boundary.
- [ ] Hand over synthetic test suites/coverage, runtime evidence, and limitations.
- [ ] Hand over alert dashboards tracking source health, expected population, and Unknowns.
- [ ] Hand over runbooks for PEP bypass, scanner outage, copy deletion/hold, and restore.
- [ ] Hand over open findings/waivers, expirations, owners, and priorities.
- [ ] Hand over safe rollback/feature flag actions with no fail-open behavior.
- [ ] Hand over external processors/copy ledger and retention schedules.
- [ ] Hand over evidence access controls, audits, and data-minimization rules.
- [ ] Establish periodic/event-driven reviews following schema/recipient/policy changes.
- [ ] Never mislabel a technical STEP 4 write-up as academic STEP 6 QA or a production compliance sign-off.

### 49.2. Self-Check Questions

1. A Restricted label has been assigned, yet the PEP is not deployed—can controls be considered enforced?
2. Why does 100% classified assets not mean 100% protected data flows?
3. Should a `VIEW_MASKED` role be permitted `EXPORT_RAW`?
4. If a field is unnecessary for a purpose, should it be OMITTED or merely MASKED?
5. How does cross-tenant BOLA differ from field-level oversharing?
6. If API v2 success passes while legacy v1 error handling is untested, what is the proper verdict?
7. Why does KMS encryption not replace actor/recipient authorization?
8. How must Kafka keys/headers and APM logs be inspected?
9. What does a dashboard showing zero findings during a scanner 403 actually indicate?
10. When data is under hold in an immutable backup, what deletion state applies?
11. If an external copy remains Unknown, can the team claim data is erased everywhere?
12. Can a prompt forbidding PII disclosure replace a RAG retrieval PEP?
13. Why does a deny-all configuration breaking necessary status fail the check?
14. Why must a release GO pin policy/deployment/schema/evidence snapshots?
15. Which post-production events require invalidation/reverification?
16. When does `CONDITIONAL`/waiver differ from `VERIFIED_IN_SCOPE`?
17. Why must a single public Restricted exposure never be masked by a very high verification ratio?
18. Who owns closure when a vendor acknowledges receipt of a request without proving deletion?

### 49.3. Definition of a Good Outcome

"Label-based controls enforced" is not a decorative catalog status. It is a **scope-bounded confirmation** that required behaviors have been implemented, actual effective rights and representations have been verified, legitimate purposes remain served, all critical paths/sinks have active owners/monitoring, and remaining limitations/holds/unprocessed copies are accurately reported.

---

**Key Takeaway:** **Production-ready label enforcement** means translating **trusted labels** into **actor–resource–action–purpose–recipient decisions**, executing them at **real PEPs** across APIs, DBs, exports, events, logs, SaaS, AI, CI, and lifecycle boundaries, and proving them through **positive/negative runtime tests, effective permission readback, source health, current evidence, and copy-level outcomes**. Never treat catalog tags, YAML policies, encryption alone, silent DLP, merged PRs, or Done tickets as sufficient evidence. An OMITted field at the API does not mean sources, DLQs, vendors, or backups have been erased; **PENDING, HELD, and UNKNOWN must be reported separately**. Every GO/NO_GO/CONDITIONAL decision requires an **owner, scope, version, residual risk, rollback plan, and recheck triggers**, safeguarding Confidentiality alongside Integrity and Availability without trading away legitimate access to inflate KPIs.
