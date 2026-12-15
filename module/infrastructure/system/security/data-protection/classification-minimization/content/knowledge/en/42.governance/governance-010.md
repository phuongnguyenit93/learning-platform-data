# Audit evidence

## Learning objectives

After this lesson, learners can:

- Explain **audit evidence** as a traceable set of proof supporting an **assertion/control objective** within a defined scope, point in time, and policy; distinguish evidence from raw logs, reports, attestations, test results, and compliance conclusions.
- Translate the requirements of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module into a **control–assertion–evidence matrix**, covering inventory, classification, purpose, minimization, masking, access, sharing, retention, deletion, logs, backups, test data, and processors.
- Design the **decision → approval → execution → verification → exception → remediation → closure** flow, with evidence, accountable owner, and version at every step.
- Describe the provenance, lineage, timing, policy, source revision, environment, tenant, actor, target scope, method, and confidence of evidence.
- Evaluate **relevance, sufficiency, completeness, accuracy, integrity, freshness, reproducibility, authorization, and independence**, without equating the presence of a record with an operating control.
- Design an audit trail with integrity controls, append-only history, and hashes/digital signatures where appropriate; understand the limits of hashes, signatures, and WORM.
- Manage evidence according to **privacy-by-design** principles: only necessary metadata, isolated restricted evidence vault, never pushing PII/secrets into SIEM/tickets/dashboards or into datasets used to prove deletion.
- Choose clear **population/denominator, sampling method, time window, and test of design/operating effectiveness**, recording unchecked sources instead of self-reporting 100% coverage.
- Distinguish **processor ACK, job success, deployment success, policy configured, control observed, target verification, and auditor conclusion**; keep UNKNOWN/PENDING states where proof is still missing.
- Build governance evidence for **legacy data, derived data, RAG/AI, cross-tenant access, public exposure, retention, hold, backup/restore, processor/subprocessor, and incidents**.
- Design **YAML evidence policy, JSON Schema, SQL/PostgreSQL, Python validator, and Java/Spring Boot boundary**, along with a test matrix, synthetic canary, monitoring, and a comprehensive hands-on exercise.
- Produce an audit package that can be handed over to an auditor without accidentally exposing original documents, subject IDs, credentials, signed URLs, or unrelated sensitive information.

This lesson belongs to the **Governance** chapter, topic **Audit evidence**. The module guides the design of data classification and minimization policies from inventory, sensitive labels, purpose, and sharing scope to masking, retention, data deletion, and protection of logs/copies/test data across the entire lifecycle. Therefore, audit evidence needs to answer not only *“is a security configuration present?”* but also *“is there proof that the right data is managed for the right purpose, with the right label, by the right actors, within the right timeframe, and verified when changes occur?”*

> **Principle:** Evidence supports a conclusion only within **the scope it actually proves**. A successful `DELETE` command does not prove every copy was deleted; a signed policy document does not prove runtime compliance; a valid digital signature does not prove the original data was recorded truthfully.

## 1. What is audit evidence?

**Audit evidence** is sufficiently relevant and reliable information to test an **audit criterion/control objective**. It may include:

- Approved policy decisions and effective dates.
- Data inventory or schema/lineage from a trusted source.
- Versioned rule/config/IAM policy snapshots.
- Logs with integrity controls and clear source/time semantics.
- Change requests, approvals, and deployment evidence.
- Test results run independently or from an access-controlled pipeline.
- Object version manifests and deletion verification results.
- Processor/subprocessor reports specifying terms and scope.
- Incident response/exception/hold decisions.
- Metrics snapshots with numerator, denominator, and coverage.
- An audit package index containing refs, access history, and limitations.

**Evidence ≠ conclusion.** An auditor or authorized assessor may use multiple pieces of evidence to provide assurance within scope; no single artifact automatically turns the entire system “compliant.”

### Quick example

```text
Control objective:
  Identity documents are accessible only for approved verification purpose.

Evidence bundle:
  policy_ref + approved version
  source classification and owner
  production IAM/PDP configuration revision
  synthetic cross-tenant negative test results
  access decision audit metrics
  exception register and review history
  test environment and observation time

Conclusion:
  Control tested in specified source/services, period and methods.
  Unknown: offline exports, vendor backup internal access.

Not supported:
  "No unauthorized person ever accessed any identity document."
```

## 2. Why does governance need evidence instead of just policy?

An organization may have a complete `Data Classification Policy` PDF while:

- A new source database has not been inventoried.
- Labels are attached in a catalog without being propagated to events/APIs.
- Masking works on the web UI, yet raw bodies still enter error logs.
- Policy forbids prod→dev copies, yet a CI pipeline still snapshots production.
- External SaaS defaults to “anyone-with-link” sharing.
- A retention job stopped running three months ago while the dashboard stays green.
- The delete API returns 202, yet search/RAG/backups/processors still hold copies.
- A secret is rotated, yet old live access tokens still work.
- An auditor is emailed a full PII dump to “prove” controls.
- An exception approver lacks authority and records no effective period.

**Governance evidence connects intent with actual operations.** Good evidence shows **who decided, where it was deployed, which asset set it affects, how it was tested, what exceptions remain, and what actions were taken on failure**.

## 3. Foundational terms and relationships

| Term | Meaning | Example |
| --- | --- | --- |
| **Control objective** | Security/privacy goal to be met | Collect no fields outside purpose |
| **Policy requirement** | Approved rule | Identity data must not enter generic logs |
| **Assertion/claim** | Statement requiring proof | Every outbound OCR event carries only allowed fields |
| **Evidence artifact** | Actual artifact | Producer schema + egress test report |
| **Evidence reference** | ID pointing to an artifact | `EVID-TEST-104` |
| **Test procedure** | Method of evaluation | Send synthetic event and inspect sink |
| **Population** | Set of subjects that should be examined | All production OCR producers in period |
| **Sample** | Elements selected for inspection | 12/12 producers or a rule-based sample |
| **Operating effectiveness** | Did the control work as intended during the period? | Audit releases and runtime decisions |
| **Design effectiveness** | Is the control design sufficient to meet the objective? | Policy allowlist + deny default |
| **Exception** | Evaluated out-of-policy case | Emergency access with expiry |
| **Finding** | Identified gap/alert | Raw token in APM traces |
| **Remediation** | Corrective action | Disable capture, rotate token, purge scoped copies |
| **Verification** | Re-check of specific outcome | Old token denied, no raw data in observed sinks |
| **Residual risk** | Remaining risk | Vendor backup cannot be directly inspected |
| **Assurance limitation** | Boundary of the conclusion | Audit does not cover mobile SDK/DR |

Do not use terms like `PROVEN` or `CERTIFIED` merely because an unreviewed `evidenceRef` exists. **Evidence provenance and acceptance criteria matter more than a self-assigned submitter status.**

## 4. Four categories of evidence to separate

A control typically produces distinct categories of evidence:

1. **Decision/authorization evidence:** By whom, when, and for what purpose was the rule/activity approved?
2. **Execution evidence:** On which system and with which version was the command/configuration/activity executed?
3. **Target verification evidence:** How and by what method was the outcome checked on the asset/sink/recipient?
4. **Governance follow-through evidence:** How were exceptions, findings, notifications, remedial tasks, risk acceptance, and periodic reviews handled?

### A concrete chain

```text
D1  Data owner approves 6-field OCR projection
E1  Producer schema v12 deployed
V1  Synthetic event test observes only 6 allowed fields
V2  Vendor payload verification covers tested account/region
G1  Uncovered legacy producer remains PENDING with owner

Supported:
  New producer tested within scope.
Not supported:
  All OCR requests in all historical accounts were compliant.
```

**Approval does not equal deployment**, deployment does not equal verification, and verification in a test environment does not by itself prove continuous production compliance across the entire period.

## 5. Control–assertion–evidence matrix for the module

| Control group | Assertion to test | Typically required evidence |
| --- | --- | --- |
| Data inventory | Critical assets/flows are discovered and have owners | Discovery source refs, inventory snapshot, coverage |
| Classification | Assets are labeled based on policy/version/context | Taxonomy, rule version, classification decision samples |
| Label integrity | Clients/consumers cannot arbitrarily downgrade labels | Authz negative tests, source revision |
| Purpose limitation | Processed only for approved purpose | Activity registry, decision logs, egress policy |
| Collection minimization | Collect only allowed fields | API schemas, forms, producer projection tests |
| Storage minimization | Temporary/intermediate data does not persist past TTL | TTL policy, storage manifests, purge verification |
| Processing minimization | Queries/joins/projections avoid excess fields | Approved queries, synthetic integration tests |
| Access minimization | Actors access strictly per need-to-know | IAM/PDP policy, access reviews, negative tests |
| External sharing | Correct processor/recipient/region/field set | DPA/contract refs, recipient inventory, egress evidence |
| Masking/redaction | Raw sensitive data does not enter forbidden sinks | Redaction policy, no-raw canary tests |
| Retention | Data is not retained arbitrarily | Retention register, scheduled jobs, exceptions |
| Deletion | Target obligations are executed and verified per scope | Request/target ledger, delete tombstones, receipts |
| Backup/copies | Copies are restricted and restores apply current policy | Snapshot inventory, restore-gate tests |
| Test data | No unauthorized production data copies | CI policies, synthetic provenance, scan results |
| Logs/telemetry | Audit is sufficient without creating new raw PII | Log schema allowlist, retention, sink checks |
| AI/analytics | Derived data carries lineage and purpose | Dataflow/model configs, source refs, output tests |
| Third-party | Processor/subprocessor obligations are tracked | Inventory, DPA version, attestations, exceptions |
| Incident response | Findings are contained, assessed, and remediated | Incident timeline, controls, verification states |
| Governance review | Policies/exceptions/risks have owners and reviews | Meeting/approval refs, change history, action closure |

A single matrix row is not completion. Every control must specify **population, period, method, passing criteria, owner, evidenceRef, and gaps**. You cannot simply attach a `policy.pdf` link to every row.

## 6. Distinguishing control design and operating effectiveness

### Test of design

Asks: **Can the control design prevent or detect incidents if implemented properly?**

Examples: API schema allowlist, server-side classification, allow-by-purpose, deny unknown fields, no-raw logging, signed approval for downgrade, audit versioning.

### Test of operating effectiveness

Asks: **During the audit period, was the control actually operating as intended?**

Examples: 30 days of producer deployments, event payload inspections from an approved test account, bypass counts, approvals, and negative tests after each change.

### Do not infer from “config exists”

An IAM policy that looks right in Git does not prove the environment applied it. A masking interceptor does not prove every code path invokes it. Operating evidence requires checking:

- Deployed version/revision.
- Effective runtime config.
- Calls/flows within the population.
- Bypass/alternate paths and legacy services.
- Method, observed_at, and runner authorization.
- Exceptions/coverage.
- Control failures and how they were handled.

## 7. Assertions must have a concrete measurable scope

Weak statement:

> The system adequately protects personal data.

Testable statement:

> During 01–30/11/2026, all production OCR integration producers in inventory v5 used schema allowlist v3 and have test evidence showing at most six approved fields sent. Two legacy producers not yet added to inventory are recorded as coverage gaps and excluded from the conclusion.

Note that **example periods and data are synthetic/simulated**, not a claim that any specific organization is compliant.

### Assertion template

```yaml
assertion:
  assertion_ref: ASSERT-OCR-MIN-104
  control_ref: CTL-EGRESS-MIN-104
  claim: "OCR outbound events contain only approved fields"
  scope:
    processing_activity_ref: CASE_VERIFICATION
    producer_group_ref: OCR-PRODUCERS
    tenant_scope_ref: APPROVED-TEST-POPULATION
    reporting_period: 2026-11
  policy_ref: DATA-FIELD-ALLOWLIST-V3
  accepted_evidence_methods:
    - producer_schema_revision
    - synthetic_sink_negative_test
    - versioned_egress_policy_snapshot
  required_coverage: ALL_IN_SCOPE_PRODUCERS
  assessor_role: DATA-GOVERNANCE-AUDITOR
  approval_state: DRAFT
```

## 8. Evidence inventory: knowing exactly where proof resides

An **evidence inventory** or registry does not need to store raw data. It should store:

- `evidenceRef`: non-reusable ID.
- `assertionRef` / `controlRef`.
- `evidenceType` and permission-separated `artifactLocationRef`.
- `sourceSystemRef`, `processorRef` if external.
- Opaque `assetRef`/`targetRef`/`subjectScopeRef`.
- `policyVersion`, `ruleVersion`/`schemaVersion`.
- `sourceRevision`/`deploymentRef`.
- `observationStart/End` and `capturedAt`.
- `actorRef`/`collectorVersion`/`verificationMethodRef`.
- Evidence `classificationLevel` and `purposeRef`.
- `integrityDigest`/`signatureRef` where supported.
- `retentionPolicyRef`/`holdRef`, expiry/review timestamps.
- `processingStatus`, `verificationState`, `confidence`.
- `independenceStatus` and `reviewerRef`.
- `limitationsRef`, `ownerRef`, and `nextReviewAt`.
- `linkedFindingRef`/`remediationRef`/`decisionRef`.
- `provenanceChainRef`, copy targets, and access grants.

### Data minimization for the registry

**Do not store full content in an open JSON `notes` field.** An audit registry is itself a sensitive secondary data store. Any URL containing presigned credentials or document IDs should be replaced with an opaque ref, while raw bytes (when preservation is needed) reside in a **restricted evidence vault** with separate controls.

## 9. Evidence for inventory and data mapping

### Assertion

“All production data stores within the scope of business processing have been discovered and have an owner, classification review, and processing activity.”

### Multiple sources are needed

- Cloud resource discovery and IAM/asset APIs.
- Database/catalog/schema inventory.
- Dataflow/ETL/job scheduler/CDC sources.
- Object buckets/versioning and backup repositories.
- APIs, brokers, logs, file shares, and SaaS connectors.
- Processor/subprocessor registry and activity contracts.
- CI/test clones and manual exports.
- Owner reconciliation/exception register.

### Limitations

An asset missing from the catalog **does not cease to exist**. The evidence package needs to show whether discovery sources ran completely and held sufficient permissions.

### Suggested audit checks

| Evidence | Check |
| --- | --- |
| Inventory snapshot | Asset counts, scope, time, owner coverage |
| Discovery scan result | Source permissions, errors/retries, scan completeness |
| Reconciliation report | Orphan resources, missing catalog rows |
| Classification review | Who approved source/category/version |
| Exceptions | Assets with unknown owner/purpose, remediation |
| Periodic attestation | Owner confirmation, though never a substitute for technical discovery |

**Attestation cannot detect shadow resources if the signer does not know they exist.**

## 10. Evidence for data classification and labeling

A metric like `classification_coverage=100%` must be substantiated by:

- Taxonomy with level/category semantics and version.
- Rule/model configuration and authoritative source mapping.
- Which assets/fields actually comprise the population.
- Golden synthetic tests covering positive/negative/unknown/conflict cases.
- Detection false negatives and manual review cases.
- Reclassification records when source/schema/policy changes.
- Label provenance, preventing client spoofing.
- Inherited label/derived transformation lineage.
- Approved downgrade decisions for exact outputs.
- Access/egress rules enforcing classification at runtime.

### Example of insufficient evidence

```text
Claim: "All customer exports are classified."

Evidence received:
  - SQL table with column label=CONFIDENTIAL for exports known to catalog.

Missing:
  - exported CSVs in temporary cloud storage
  - BI scheduled shares
  - RAG/AI training artifacts
  - processor file copies
  - API-generated downloads
  - schema/source revision and scan freshness

Assessment:
  INCOMPLETE_SCOPE, not 100% classification coverage.
```

**A label does not prove all internal data is classified accurately**; free text, nested fields, attachments, metadata, and source purpose must also be examined.

## 11. Evidence for collection and purpose minimization

### Assertion

“APIs/processes do not collect or transmit fields beyond the set required for the approved purpose.”

### Suitable evidence packet

1. Processing activity + purpose + data owner approval.
2. Field-to-purpose matrix/version.
3. API/producer schema and allowlist/deny-unknown handling.
4. Effective deployed route/application revision.
5. Synthetic input/output tests across consumer boundaries.
6. Negative tests when clients send extra sensitive fields.
7. Runtime audit metadata on projection rules and sinks.
8. Change history when schemas expand or processors change.
9. Time-bound exceptions with owners.
10. Sink-side tests or scoped processor attestations.
11. Coverage of legacy/mobile/async paths.
12. Evidence showing tests **do not duplicate raw production data**.

### Example of proper verification

An email notification service requires only `templateRef`, `recipientTokenRef`, and `statusCode`. Tests can verify that no raw document numbers or identity photos appear in the event or email provider sink. However, observing absence in one test sink does not prove legacy clients or all vendor logs are clean.

## 12. Evidence for masking and redaction

**Masking evidence** must show:

- Policy defining which fields are masked/hidden/dropped per audience.
- Where the transformer/version is deployed.
- Synthetic test inputs covering nested structures/URLs/headers/errors.
- Expected outputs and negative assertions.
- Representative sinks inspected: UI, API, logs, APM, support, CDC.
- Header/exception paths do not bypass transformation.
- Key/token mapping restrictions if pseudonymization is used.
- Backups/historical logs retaining older unmasked data are tracked.
- Reviewer/owner and observation period.

### Unsupported inferences

- “Log redactor installed” ≠ all raw logs are gone.
- “Email masked” ≠ entire dataset is anonymous.
- “SHA-256 of email” ≠ no longer personal/linkable data.
- “Collector scrubbed field” ≠ raw data never existed on an upstream agent.
- “A/B test passed” ≠ all data classes and free text have coverage.

### Better evidence than a screenshot

A screenshot showing one masked field is narrow evidence. Combining **policy version, deterministic synthetic transformation tests, E2E sink checks, release history, forbidden-field canaries**, and coverage reporting provides a much stronger basis.

## 13. Evidence for access control and external sharing

To prove need-to-know, capturing a role list is not enough:

- Trusted identities/services/tenant bindings.
- Versioned role/attribute/action/purpose policies.
- Access review/recertification decisions.
- Joiner/mover/leaver revocation workflows.
- Break-glass approvals, expiry, and audit.
- Negative tests for cross-tenant and wrong-purpose access.
- Service account scopes and secret rotation evidence.
- Egress destinations and processor relationships.
- Exact contract/DPA, product/account/region/recipient.
- Share link expiration and approved publication versions.
- Audit of access decision events, not raw requests.
- External subprocessors and exceptional exports.

### Example

```text
Actor: synthetic verifier for tenant A
Resource: synthetic identity asset for tenant B
Action: READ
Expected: DENY
Evidence: signed test run, policy ref, response/status and access decision ref
No raw document fields, only synthetic test marker.
```

**A `403` proves only that the attempted request was denied**; it is insufficient to conclude there are no alternate endpoints, caches, admin accounts, export/CDC paths, or prior historical reads.

## 14. Evidence for retention, deletion, and legal hold

Retention and deletion evidence must reflect **concrete obligations**, not just “daily delete job enabled.”

| Step | Suitable evidence |
| --- | --- |
| Purpose expires | Activity/retention rule, effective time |
| Deletion requested | Canonical requestRef, identity/eligibility decision |
| Hold review | Hold authority, scope, effective date, reviewer |
| Target discovery | Copy/lineage manifest by source revision |
| Command dispatched | Outbox/job refs, actor, target |
| Operation executed | Store/vendor execution receipt |
| Target verified | Negative read/version check/attestation, method, time |
| Backup pending | Retention/expiry, restricted use, restore gate |
| Processor notified | Contractual request, authenticated ACK |
| Processor verified | Exact scope/assurance method and limitations |
| Lifecycle closed | Approved decision, residual risk/owner |
| Future restore tested | Current deletion/classification/hold ledger applied |

### Three distinct meanings of “completed”

- **Request adjudication complete:** A valid decision was made.
- **Active-serving suppression verified:** Data is no longer served from in-scope serving paths.
- **All required deletion targets complete:** Each target met policy-approved completion criteria.

Do not confuse **`DISPATCHED`, `ACK_RECEIVED`, or `JOB_SUCCESS`** with a final state. If immutable backups remain, do not claim **all copies physically erased** even if active services have stopped serving the data.

## 15. Evidence for logs, telemetry, and audit trails

A paradoxical requirement: auditing requires enough information for traceability, yet logs and evidence **can themselves create new copies of PII**.

### What must be designed

- Event types, actorRef, action, policyRef, decision, targetRef, timestamp.
- Correlation/traceRefs containing no bearer tokens.
- No raw request bodies, cookies, authorization headers, or SQL bind values.
- PII category metadata and sink classification.
- Approved retention/rotation/sampling.
- Access permissions and auditing for log queriers.
- Tamper-evidence/integrity protection where required.
- Alerts when forbidden fields enter a sink.
- Event loss, clock skew, duplicate ingest, and ingestion latency tracking.
- Export-to-SIEM/vendor purpose/region and subprocessor review.

### What should not be used

```json
{
  "action": "DELETE",
  "userEmail": "real.person@company.example",
  "documentImageBase64": "<raw image>",
  "authToken": "<live secret>",
  "sqlBeforeImage": "<full production row>"
}
```

The example above illustrates an **anti-pattern**; raw content like this must not be recorded in real audit events.

### Illustrative metadata-only audit event

```json
{
  "eventRef": "AUD-TEST-104",
  "actorRef": "SVC-DATA-LIFECYCLE",
  "action": "DELETE_TARGET_VERIFICATION",
  "requestRef": "DEL-TEST-104",
  "targetRef": "SEARCH-TEST-104",
  "sourceRevision": 12,
  "policyRef": "DELETION-POLICY-V3",
  "decision": "VERIFIED_WITH_SCOPE",
  "verificationMethodRef": "SYNTHETIC_NEGATIVE_RETRIEVAL",
  "evidenceRef": "EVID-TEST-104",
  "observedAt": "2026-11-30T10:45:00+07:00"
}
```

## 16. Evidence for backups, disaster recovery, and replicas

A backup is a special target:

- It may retain multiple historical revisions.
- It may have immutable/WORM/retention lock constraints.
- It may have key rotation/crypto-erasure constraints.
- It may have replicas in other regions/accounts.
- A restore environment may use legacy permissions.
- Snapshots may contain previously deleted records.
- Test restores create new copies.
- Vendor support/debug logs may retain fragments.
- Delayed replay may occur from CDC/outbox.

### Key evidence

1. Snapshot inventory and immutability policy.
2. Owner, backup job/version/time/region.
3. Encryption/KMS/key lifecycle and grants.
4. Retention expiry + legal hold exceptions.
5. Backup access reviews/negative tests.
6. Restoration into isolation/quarantine.
7. Application of the current deletion/tombstone/classification/hold ledger.
8. No external serving/egress before the authorized gate.
9. Per-target post-restore verification.
10. Cleanup of test restore copies per policy.
11. Evidence covering snapshots that cannot yet be purged immediately.
12. Exception/risk owner and next review date.

**A successfully restored backup does not prove policy/privacy recovery succeeded.** Backup recovery metrics and deletion/retention evidence must be evaluated together.

## 17. Evidence for dev/test environments and synthetic data

A test/QA pipeline can violate minimization if it uses production data as fixtures.

### Assertion

“Non-production environments contain only synthetic or policy-compliant processed data, without raw production copies unless duly authorized.”

### Suitable evidence

- Approved test-data policy.
- Synthetic generator and provenance.
- CI job permissions and environment isolation.
- Prohibition/approval gates for prod→nonprod transfers.
- Asset/copy inventory of test buckets and artifacts.
- Test fixture scanners and forbidden-pattern findings.
- Cleanup/retention of CI logs, screenshots, and recordings.
- Negative tests against production clone/export.
- Exception reviews with scope/expiry if permitted by organizational policy.
- Processor AI test account/region restrictions.
- Backup/restore tests using synthetic canaries.
- Incidents logged when prod-derived data is found in QA.

### Do not trust filenames

`synthetic_customer.csv` is insufficient to prove a file holds fake data. Creation/copy provenance, reviewer/policy metadata, and proper inspectability are required. A masked file retaining stable identifiers, locations, or rare attributes can still be linkable.

## 18. Evidence for analytics, AI/RAG, and derived data

Derived data does not automatically lose sensitivity merely because it is no longer in raw source record form. Paths requiring mapping include: BI, materialized views, feature stores, public dashboards, OCR extracted text, prompts, tool calls, eval logs, model outputs, RAG chunks, vector indexes, annotations, human quality review, and processor/subprocessor copies.

| Assertion | Suitable evidence |
| --- | --- |
| Derived output has lineage | Source/revision and transformationRefs |
| Classification not silently downgraded | Rule/version and concrete test outputs |
| AI/analytics match purpose | Approved activity, dataflow/payload controls |
| AI training/evaluation use matches contract | Product, account, tier, current contract/settings |
| RAG respects access/tenant isolation | Synthetic cross-tenant negative retrieval tests |
| Deletion propagates | Target-specific index/retrieval/processor evidence |
| Raw data not copied into prompts/logs | Source-side minimization and synthetic sink checks |
| New child processors are approved | Change approval/subprocessor graph |
| Unknown model artifacts have owners | Finding/exception registry |

A `delete file` API call does not prove model weights were `unlearned` or that all provider backups disappeared. An embedding still retains lineage and can remain linkable. A vendor statement claiming “we do not train on your data” must be evaluated by **product/account/tier, contract effective date, and actual configuration**; never convert marketing language into system-wide technical assurance.

## 19. Third-party and subprocessor evidence

```mermaid
flowchart TD
  S["Source/data owner and purpose"] --> P["Processor account, service, region"]
  P --> C["Subprocessor and lower tiers"]
  P --> L["Logs, cache, support and backup copies"]
  C --> E["Scoped evidence and attestations"]
  L --> E
  S --> A["Policy, approval and contract version"]
  P --> A
  A --> R["Evidence reconciliation"]
  E --> R
  R --> G["Audit conclusion with limitations"]
```

Must verify:

1. Role per processing activity (controller/processor/recipient), never inferred solely from vendor name.
2. DPA/contract, legal entity, account/product/tier, region, and subprocessor notices.
3. Data categories, purpose, recipients, and approved field projections.
4. Runtime routing/feature flags and change history.
5. Active files/exports/logs/broker retries, AI evaluation/backup copies.
6. Processor support access and cross-border constraints.
7. Attestation signer, service scope, data classes, effective time, and method.
8. Deletion/restriction request, ACK, completion claim, and independent customer-side verification.
9. Child processor inheritance/flow-down terms and gaps.
10. Cases where the vendor provides no direct visibility marked `UNKNOWN` with owner/next action.

SOC/ISO reports, certifications, or a contract text can **support** an assessment, but do not on their own prove that a specific product, tenant, region, period, and processing path operated properly. Scope, exclusions, and complementary controls must be read whenever relying on third-party evidence.

## 20. Evidence for incidents, exceptions, and risk acceptance

```text
Detection source + observedAt
  -> triage, classification, scope, risk owner
  -> containment decision and execution
  -> target-specific verification
  -> privacy/legal notification assessment
  -> evidence preservation + per-copy reconciliation
  -> remediation and negative regression
  -> residual risk/hold/exception review
  -> approved closure with owner and follow-up
```

An incident must separate facts into **CONFIRMED / SUSPECTED / DISPROVEN / UNKNOWN**, never stating “no unauthorized access occurred” merely because logs are missing. An exception must specify authority, reason, target, duration, compensating controls, and expiry; never a bare boolean `skipAudit=true`.

Non-equivalent conclusions:

- `PATCH_DEPLOYED` ≠ `PATCH_VERIFIED`.
- `TOKEN_REVOKED` ≠ `NO_DATA_EXFILTRATION`.
- `BUCKET_PRIVATE` ≠ `ALL_CDN_COPIES_GONE`.
- `PROCESSOR_ACK` ≠ `SUBPROCESSOR_VERIFIED_DELETED`.
- `INCIDENT_TICKET_CLOSED` ≠ `NOTIFICATION_OBLIGATIONS_COMPLETED`.
- `HOLD_APPROVED` ≠ `ALL_DATA_MAY_BE_RETAINED_FOREVER`.

Forensic evidence can be highly sensitive; store it only in a restricted vault under proper authority, and never copy full incident chats into an out-of-purpose SaaS/AI summarizer.

## 21. Evidence chain: source → collection → evaluation

```mermaid
flowchart LR
  S["Source event/config/snapshot"] --> C["Trusted collector"]
  C --> V["Schema, source and provenance validation"]
  V --> E["Versioned evidence registry"]
  V --> Q["Quarantine invalid/unknown"]
  E --> R["Reviewer, method and scope checks"]
  R --> A["Assertion and control mapping"]
  A --> P["Audit package and limitation statement"]
  R --> F["Finding and remediation"]
  F --> E
  G["Access, classification and retention policy"] -.-> C
  G -.-> E
  G -.-> P
```

**Chain-of-custody** must record source/actor/collector, bytes/refs, timestamps, transformations, location, grants, integrity baselines, exports, and corrections. An ID in a SIEM does not by itself show the collector held authorization or that the source emitted complete data.

### Every stage must record

- `sourceSystemRef`, environment, region, and actor identity.
- `sourceEventRef`, record/revision, and deduplication sequence.
- `eventAt`, `observedAt`, and `ingestedAt`.
- Collector software/version, schema, and filtering transforms.
- `artifactRef`/vault scope and classification.
- `digestRef`/signatureRef when a trust anchor exists.
- `verificationMethodRef`, verifier, result, and limitations.
- Retention/hold/copy/export audit.
- Changes/corrections with `priorRef`, never overwriting the original record.

## 22. Integrity: hashes, signatures, append-only, WORM

**Hashes** help detect byte modifications when compared against a trusted baseline. They do not prove the source is truthful, the record is complete, the collector was uncompromised, the input reflects the right person, or that data was never exposed.

**Digital signatures** can bind bytes to a key holder. Using them as evidence also requires verifying signer identity/authorization, certificate/key lifecycle, signing time, canonicalization, signed fields, and key compromise/revocation.

**Append-only/WORM** limits accidental alteration or deletion, yet does not prove collector ingestion was complete; nor does it prevent unauthorized reads, indefinite raw PII retention, or admin privilege bypasses. Policies, retention start/expiry, holds, and access rights must still be verified.

### Thought example

```text
Artifact hash: valid
Registry record hash: valid
Source log had 25% dropped events
Result: integrity of captured bytes may pass
        population completeness fails
```

Integrity is **one necessary condition**, not the definition of accuracy, completeness, or compliance.

## 23. Time, event ordering, and policy effective periods

An evidence record may contain:

- `eventAt`: event time at the source.
- `capturedAt`: time received by the collector.
- `ingestedAt`: time persisted in the vault/warehouse.
- `verifiedAt`: time inspected by the assessor.
- `approvedAt`: time the decision was approved.
- `effectiveFrom/To`: validity window for policy, approval, hold, or ACL.
- `retentionExpiresAt`: evidence retention deadline.
- `reportedAt`: time delivered to the auditor.

```text
09:00  Source policy updated
09:08  Scanner observes new policy
10:15  Delayed source event arrives at evidence collector
10:20  Evidence normalized and versioned
```

Do not infer the source policy changed at 10:15. Timezones, clock skew bounds, stable event IDs, source revisions, out-of-order handling, effective-dated joins, and append-only corrections are essential. For legal or contractual deadlines, **never automatically use `ticket.created_at`** as the awareness or due-date trigger.

## 24. Criteria for evaluating evidence quality

| Attribute | Question |
| --- | --- |
| Relevance | Does the artifact actually support the claim? |
| Sufficiency | Is the quantity/quality of proof adequate for the objective? |
| Completeness | Does it cover the full population and exceptions? |
| Accuracy | Are the measurement source and method sound and verified? |
| Integrity | Can unauthorized tampering be detected? |
| Provenance | Which source/collector/actor produced the record? |
| Freshness | Is the evidence still valid for the current state? |
| Reproducibility | Can the method be repeated on the fixture/scope? |
| Independence | Does the reviewer have a conflict of interest? |
| Authorization | Who is authorized to create, approve, and export? |
| Confidentiality | Does the evidence itself carry PII/secrets? |
| Time consistency | Are snapshot and event timestamps accurate? |
| Scope binding | Correct tenant, system, region, and policy/version? |
| Corroboration | Is independent evidence present where risk demands? |
| Retention | Is storage, hold, and deletion of the audit artifact governed by policy? |

A screenshot saying “audit policy enabled” is narrow evidence. A signed effective IAM snapshot + synthetic negative tests + sampled operating events may be stronger, **yet still only within the tested scope and period**. Do not collapse everything into a single “trust score” without clear design and calibration.

## 25. Self-report, attestation, and independent verification

Evidence layers may include:

1. Self-reported claims from an operator or vendor.
2. Policy/config/source snapshots.
3. Execution receipts/job statuses.
4. Verified target behavior.
5. Cross-source/negative-test corroboration.
6. Independent reviewer/assessor conclusions.

Not every layer is mandatory for every control. In third-party settings, a **clearly scoped contractual attestation** can be acceptable evidence, but **must not be called physical erasure** if the document addresses only active storage.

```text
processor_assertion:
  target = active OCR documents
  stated_result = deleted
  evidence_method = contractual_attestation
  region_and_account = named scope
  signer = authorized processor officer
  backup_status = pending expiry
  lower_tier = not fully known
  customer_direct_visibility = limited
  overall_scope_state = RECONCILING
```

## 26. Population, denominator, and sampling

Suppose we need to test “all production data exports obey field-to-purpose”:

- Does the population include manual exports, scheduled BI, SaaS, mobile, and legacy endpoints?
- Are there duplicate records caused by retries?
- Does the audit period span all releases and config changes?
- Were only successful jobs sampled?
- Is the sampling method (random/risk-based/stratified) documented?
- Are multiple data classes, tenants, regions, or processor tiers involved?
- Were exception/unknown/error paths included?
- Is the sample size adequate for the required assurance level?
- Is the test executor appropriately independent?

### Anti-pattern

```text
Claim: deletion completion 100%
Denominator: only 100 requests marked SUCCESS
Excluded without explanation: 42 pending, 8 unknown vendor cases
Correct assessment: selected-success denominator, not valid DCR
```

| Sampling | Benefit | Limitation |
| --- | --- | --- |
| Full population | Counts all known events | May miss uninventoried sources/visibility |
| Random | Reduces selection bias | Rare sensitive cases may not appear |
| Stratified | Covers sources/regions/categories | Requires accurate stratum populations |
| Risk-based | Prioritizes high-impact controls | Cannot generalize to overall rate |
| Exception-focused | Finds root causes of failures | Not representative of entire population |
| Time-based | Tests across periods/releases | May still miss traffic spikes |
| Synthetic canary | Safe and reproducible | Does not prove production history |
| Independent resampling | Cross-checks self-reports | Demands privileges and process overhead |

**0 failures in 10 samples does not prove a defect rate of 0.** State sample size, selection method, limitations, and statistically sound conclusions.

## 27. Evidence coverage and freshness metrics

A report should include metrics such as:

- `controls_required_total` and `controls_with_accepted_evidence`.
- `assertion_population_coverage`.
- `evidence_freshness_by_control`.
- `policy_approval_current_rate`.
- `unowned_control_count`.
- `evidence_integrity_failures`.
- `missing_source_or_collector_events`.
- `unreviewed_exception_count`.
- `processor_attestation_pending_count`.
- `subprocessor_unknown_count`.
- `unsupported_verified_claim_count`.
- `raw_pii_in_evidence_findings`.
- `reopened_audit_findings`.
- `remediation_verification_pending`.
- `backup_restore_evidence_gaps`.
- `test_data_provenance_violations`.
- `evidence_snapshot_corrections`.

\[
\operatorname{AcceptedEvidenceCoverage}(T)=
\frac{\#\{\text{required controls with accepted current evidence}\}}
{\#\{\text{required controls in scoped population}\}}.
\]

**Having an artifact does not mean the control is effective.** If 25/30 controls have a record, of which 4 are pending review, 2 are stale, and 1 covers the wrong period, `25/30` is merely artifact presence, not pass rate. A control with **FAIL** evidence is still a control with evidence — just not a “control passed.”

## 28. Evidence access control and classification of audit packages

Separate the tiers:

- Approved governance summary: aggregated, containing no raw PII.
- Internal audit metadata: policy/control/assertion IDs and states.
- Restricted forensic/support evidence: authorized reviewers only, purpose-bound.
- Privileged legal/confidential material: stored under separate authority.
- Secrets/key material: never used as general audit attachments.

### Controls

1. Authenticated auditor identity, stated purpose, and signed/approved request.
2. Least-privilege scope by system/tenant/period.
3. Time-bound access, expiry, and revocation.
4. Vault storage, encryption/key separation, and integrity.
5. Pre-export review, redacting unnecessary fields.
6. No raw tokens or signed URLs in downloadable reports.
7. Access audit for view, copy, share, and download actions.
8. Secure transfer to recipients/processors under contract.
9. Package version/manifest and proof of delivery.
10. Retention/hold/deletion governance for packages and copies.
11. Break-glass workflow with approval and review.
12. Monitoring for exfiltration/public sharing of the evidence vault itself.

Never send a full production DB dump to prove masking; present metadata/fixtures and use a restricted read-only review path only when strictly necessary.

## 29. Retention, deletion, and legal hold of evidence

Evidence **is also a data asset**. A raw forensic dump containing PII may require a restricted hold; a metrics record requires only opaque refs and numerical aggregates.

### Lifecycle governance

1. Identify evidence type, classification, purpose, and legal/contractual basis.
2. Minimize fields; do not store full payloads by default.
3. Separate registry metadata from the restricted raw vault.
4. Record retention policy/version, start, expiry, and data location.
5. Record hold authority/scope/review; never use `hold=true` indefinitely.
6. Restrict ordinary processing/exports while evidence is under hold.
7. Upon release, perform deletion/crypto-erasure per policy and targets.
8. Reconcile backups, copies, auditor exports, and vendor systems.
9. Apply the current retention/deletion/hold ledger before restore serving.
10. Record disposal evidence **without keeping the expired raw data forever**.

Business records may be deleted while retaining **minimal audit metadata** proving execution of the decision when a lawful basis exists; no single retention period applies universally across all evidence types and laws.

## 30. Audit package: an index, not a database copy

A logical audit package:

```text
auditPackageRef
  - controlMatrixRef
  - reportingPeriodAndScopeRef
  - populationAndSamplingRef
  - policyAndApprovalRefs
  - sourceAndDeploymentRefs
  - testProcedureAndResultRefs
  - exceptionAndRemediationRefs
  - dataDeletionHoldRetentionRefs
  - processorAttestationRefs
  - integrityAndReviewerDecisionRefs
  - gapsAndLimitationsRef
  - deliveryAndAccessAuditRef

Restricted raw artifacts remain in evidence vault.
```

### Handoff checklist

- Package claims, period, scope, and version are transparent.
- Every `evidenceRef` resolves to the right artifact under proper permissions.
- Data classification/redaction performed prior to export.
- No real credentials, signed URLs, or customer dumps.
- Population/sampling method and exceptions are provided.
- Owner, reviewer, signer, and last verification are clear.
- Missing/unknown/fail items are not omitted from the package.
- Integrity/format checks and approved delivery channel used.
- Recipient, retention/expiry, and access revocation are recorded.
- Correction version issued if the package is updated.

## 31. Sample YAML governance evidence policy

The following example is an **unapproved specification**, not itself a ready SIEM or ISO audit tool configuration:

```yaml
audit_evidence_governance:
  policy_id: AUDIT-EVIDENCE-GOV-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-governance-control-owner

  scope:
    control_objective_inventory: required
    asset_population_and_period: required
    classification_and_purpose: required
    source_revision_and_policy_version: required
    processor_and_subprocessor_visibility: required_or_unknown
    external_and_backup_copy_scope: required_or_unknown

  evidence:
    control_assertion_mapping: required
    decision_execution_verification_separated: true
    source_identity_and_method: required
    source_and_capture_timestamps: required
    artifact_version_and_integrity_ref: required
    sampling_population_and_selection: required
    reviewer_and_acceptance_method: required
    limitations_ref: required_or_unknown
    no_auto_certified_state: true

  privacy:
    no_raw_pii_in_general_registry: true
    no_live_credentials_in_audit_packages: true
    restricted_evidence_vault: required
    purpose_role_and_time_bound_access: required
    evidence_classification_and_retention: required
    legal_hold_review: required
    third_party_export_approval: required

  lifecycle:
    append_only_corrections: required
    missing_or_stale_evidence: UNKNOWN
    unverified_target_result: NOT_COMPLETE
    accepted_evidence_method_policy_ref: EVIDENCE-METHODS-V1
    backup_restore_uses_current_policy: true
    data_disposal_verification_scoped: true
    periodic_freshness_rechecks: required

  quality:
    source_and_population_coverage: required
    report_unscanned_untested_targets: true
    distinguish_pass_fail_pending_unknown: true
    independent_review_for_high_risk: true
    retest_on_policy_or_processor_change: true
    synthetic_canary_and_negative_tests: required

  governance:
    approval_ref: null
    reviewers:
      - data-owner
      - privacy-and-legal
      - security-engineering
      - internal-audit
      - service-owner
```

`required_or_unknown` means `UNKNOWN`, owner, and next action must be recorded. `approval_ref: null` confirms this sample policy is not yet approved. Technical requirements must be mapped to real registries, CI, IAM, vaults, verification, and review workflows.

## 32. JSON Schema: evidence metadata without raw content

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "AuditEvidenceRecordV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "evidenceRef", "assertionRef",
    "controlRef", "sourceSystemRef", "evidenceType",
    "policyRef", "observedAt", "capturedAt",
    "verificationState", "classificationRef",
    "purposeRef", "artifactRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "evidenceRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "assertionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "controlRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceSystemRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceRevisionRef": {"type": "string", "maxLength": 100},
    "evidenceType": {
      "enum": [
        "POLICY_APPROVAL", "SOURCE_SNAPSHOT", "DEPLOYMENT",
        "EXECUTION", "TARGET_VERIFICATION",
        "PROCESSOR_ATTESTATION", "INDEPENDENT_TEST",
        "EXCEPTION_DECISION", "REMEDIATION"
      ]
    },
    "policyRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "verificationState": {
      "enum": [
        "UNREVIEWED", "VERIFIED_WITH_SCOPE",
        "ATTESTED_WITH_SCOPE", "FAILED", "PENDING", "UNKNOWN"
      ]
    },
    "classificationRef": {"type": "string", "maxLength": 100},
    "purposeRef": {"type": "string", "maxLength": 100},
    "artifactRef": {"type": "string", "maxLength": 120},
    "collectorRef": {"type": "string", "maxLength": 100},
    "verifierRef": {"type": "string", "maxLength": 100},
    "integrityDigestRef": {"type": "string", "maxLength": 120},
    "retentionPolicyRef": {"type": "string", "maxLength": 100},
    "holdRef": {"type": "string", "maxLength": 100},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "populationRef": {"type": "string", "maxLength": 100},
    "samplingMethodRef": {"type": "string", "maxLength": 100}
  }
}
```

A real validator must also check **source/actor/authentication**, matching policy/version/period/tenant, evidence method and verifier authority, digest baseline/signature, retention/hold, schema duplicate-key/Unicode/timezone handling, no untrusted mass assignment, and no raw signed URLs/tokens. `format: date-time` depends on the validator implementation. **Schema pass ≠ control effectiveness pass.**

## 33. SQL/PostgreSQL: evidence and audit assertions

Illustrative learning schema, not yet a production migration:

```sql
CREATE TABLE audit_controls (
    control_ref       TEXT PRIMARY KEY,
    owner_ref         TEXT NOT NULL,
    policy_ref        TEXT NOT NULL,
    category_ref      TEXT NOT NULL
);

CREATE TABLE audit_assertions (
    assertion_ref       TEXT PRIMARY KEY,
    control_ref         TEXT NOT NULL
        REFERENCES audit_controls(control_ref),
    period_start        TIMESTAMPTZ NOT NULL,
    period_end          TIMESTAMPTZ NOT NULL,
    population_ref      TEXT NOT NULL,
    sampling_method_ref TEXT NOT NULL,
    required_method_ref TEXT NOT NULL
);

CREATE TABLE audit_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    assertion_ref       TEXT NOT NULL
        REFERENCES audit_assertions(assertion_ref),
    evidence_type       TEXT NOT NULL,
    source_system_ref   TEXT NOT NULL,
    source_revision_ref TEXT,
    policy_version_ref  TEXT NOT NULL,
    artifact_ref        TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    captured_at         TIMESTAMPTZ NOT NULL,
    verification_state  TEXT NOT NULL,
    verifier_ref        TEXT,
    integrity_ref       TEXT,
    limitations_ref     TEXT,
    retention_policy_ref TEXT NOT NULL
);

CREATE TABLE audit_evidence_reviews (
    review_ref          TEXT PRIMARY KEY,
    evidence_ref        TEXT NOT NULL
        REFERENCES audit_evidence(evidence_ref),
    reviewer_ref        TEXT NOT NULL,
    review_decision     TEXT NOT NULL,
    method_ref          TEXT NOT NULL,
    reviewed_at         TIMESTAMPTZ NOT NULL,
    finding_ref         TEXT
);

CREATE TABLE audit_findings (
    finding_ref         TEXT PRIMARY KEY,
    control_ref         TEXT NOT NULL
        REFERENCES audit_controls(control_ref),
    finding_state       TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    remediation_ref     TEXT,
    last_reviewed_at    TIMESTAMPTZ
);
```

Production requires versioned/append-only history, tenant RLS, vault grants, valid state constraints, indexes/partitioning, source event provenance, sampling populations, independent review, evidence retention, and current policy joins. **Passing FK checks does not prove the source inventory is complete.**

## 34. SQL: detecting assertions lacking accepted evidence

```sql
-- Illustrative logic only; production needs temporal effective reviews,
-- method, sampling, policy version, and period joins.
WITH accepted AS (
    SELECT DISTINCT e.assertion_ref
    FROM audit_evidence e
    JOIN audit_evidence_reviews r
      ON r.evidence_ref = e.evidence_ref
    WHERE e.verification_state = 'VERIFIED_WITH_SCOPE'
      AND r.review_decision = 'ACCEPTED_WITH_SCOPE'
),
gaps AS (
    SELECT a.assertion_ref, a.control_ref,
           a.population_ref, a.period_start, a.period_end
    FROM audit_assertions a
    LEFT JOIN accepted e
      ON e.assertion_ref = a.assertion_ref
    WHERE e.assertion_ref IS NULL
)
SELECT * FROM gaps
ORDER BY control_ref, assertion_ref;
```

This query finds only assertions lacking an accepted evidence row under the illustrative columns. It is insufficient to determine coverage, currency of evidence within the period, reviewer authority, source completeness, or scope. **Never use `COUNT(evidence rows)` as a compliance success rate.**

## 35. Python: minimal invariants check for record metadata

Pure Python on synthetic data; touches no production systems and does not certify evidence.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class VerificationState(str, Enum):
    UNREVIEWED = "UNREVIEWED"
    VERIFIED_WITH_SCOPE = "VERIFIED_WITH_SCOPE"
    ATTESTED_WITH_SCOPE = "ATTESTED_WITH_SCOPE"
    FAILED = "FAILED"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"

@dataclass(frozen=True)
class EvidenceRecord:
    evidence_ref: str
    assertion_ref: str
    control_ref: str
    source_system_ref: str
    artifact_ref: str
    policy_ref: str
    observed_at: datetime
    captured_at: datetime
    state: VerificationState
    verifier_ref: str | None
    method_ref: str | None
    limitations_ref: str | None

def validate_metadata(e: EvidenceRecord) -> tuple[str, ...]:
    errors: list[str] = []
    refs = (
        e.evidence_ref, e.assertion_ref, e.control_ref,
        e.source_system_ref, e.artifact_ref, e.policy_ref
    )
    if any(not x or not x.strip() for x in refs):
        errors.append("REQUIRED_REF_MISSING")
    for dt in (e.observed_at, e.captured_at):
        if dt.tzinfo is None or dt.utcoffset() is None:
            errors.append("TIMEZONE_REQUIRED")
    if e.state is VerificationState.VERIFIED_WITH_SCOPE:
        if not e.verifier_ref or not e.method_ref:
            errors.append("VERIFIER_OR_METHOD_MISSING")
    if e.state is VerificationState.ATTESTED_WITH_SCOPE:
        if not e.method_ref or not e.limitations_ref:
            errors.append("ATTESTATION_SCOPE_UNKNOWN")
    if e.artifact_ref.startswith(("http://", "https://")):
        errors.append("RAW_URL_FORBIDDEN_IN_GENERAL_REGISTRY")
    return tuple(errors)

now = datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
example = EvidenceRecord(
    "EVID-TEST-104", "ASSERT-TEST-104", "CTL-TEST-104",
    "SYNTHETIC-TEST-RUNNER", "VAULT-OPAQUE-104",
    "AUDIT-EVIDENCE-GOV-V1", now, now,
    VerificationState.VERIFIED_WITH_SCOPE,
    "REVIEWER-TEST-104", "SYNTHETIC_NEGATIVE_TEST",
    "TEST-SCOPE-LIMITATIONS"
)
assert validate_metadata(example) == ()
```

### Do not overclaim

`validate_metadata(example) == ()` only shows that a few **metadata invariants** hold in the sample code. It does not check artifact byte digests, real reviewers, compliance, population, signing authority, active vendor copies, or applicable laws. In operations, add authentication, risk-owned method policies, schema versions, source-to-assertion mappings, time-valid populations, and independent reviews.

## 36. Python: unit tests for evidence metadata and counterexamples

The tests below use `validate_metadata` from the previous section. They illustrate that **syntactic validity does not equal substantive validity**.

```python
def evidence(**changes) -> EvidenceRecord:
    defaults = dict(
        evidence_ref="EVID-TEST-A",
        assertion_ref="ASSERT-A",
        control_ref="CTL-A",
        source_system_ref="SYNTHETIC",
        artifact_ref="VAULT-REF-A",
        policy_ref="AUDIT-EVIDENCE-GOV-V1",
        observed_at=now,
        captured_at=now,
        state=VerificationState.VERIFIED_WITH_SCOPE,
        verifier_ref="TEST-REVIEWER",
        method_ref="NEGATIVE_TEST",
        limitations_ref="SCOPE-A"
    )
    defaults.update(changes)
    return EvidenceRecord(**defaults)

def test_complete_metadata():
    assert validate_metadata(evidence()) == ()

def test_missing_verifier():
    item = evidence(verifier_ref=None)
    assert "VERIFIER_OR_METHOD_MISSING" in validate_metadata(item)

def test_unknown_source_not_accepted():
    item = evidence(source_system_ref="")
    assert "REQUIRED_REF_MISSING" in validate_metadata(item)

def test_untrusted_web_url_not_in_general_registry():
    item = evidence(
        artifact_ref="https://example.test/report?token=fake"
    )
    assert "RAW_URL_FORBIDDEN_IN_GENERAL_REGISTRY" in validate_metadata(item)

def test_attestation_with_unknown_limitations():
    item = evidence(
        state=VerificationState.ATTESTED_WITH_SCOPE,
        limitations_ref=None
    )
    assert "ATTESTATION_SCOPE_UNKNOWN" in validate_metadata(item)

def test_missing_timezone():
    naive = datetime(2026, 11, 30, 10)
    item = evidence(observed_at=naive)
    assert "TIMEZONE_REQUIRED" in validate_metadata(item)

for run in (
    test_complete_metadata,
    test_missing_verifier,
    test_unknown_source_not_accepted,
    test_untrusted_web_url_not_in_general_registry,
    test_attestation_with_unknown_limitations,
    test_missing_timezone
):
    run()
```

### Tests cannot replace policy

These assertions check several fields, not **who signed, whether source records are authentic, whether the method ran, whether the sample is biased, or whether sensitive data leaked**. Production requires verified actor identity, signed attestation policies, event/source versions, append-only mutation guards, tenant/purpose authorization, and independent assessor procedures.

## 37. Java/Spring Boot: authorized evidence ingestion boundary

Sample records:

```java
package example.auditgov;

import java.time.OffsetDateTime;

public record EvidenceIntakeRequest(
    String controlRef,
    String assertionRef,
    String sourceRef,
    String artifactRef,
    String methodRef,
    OffsetDateTime observedAt
) {}

public record VerifiedCollector(
    String serviceIdentityRef,
    String tenantScopeRef,
    String environmentRef
) {}

public record EvidenceIntakeResult(
    String evidenceRef,
    String state
) {}
```

Service separating ingestion and authorization review:

```java
package example.auditgov;

public final class EvidenceIntakeService {
    private final ControlRegistry controlRegistry;
    private final CollectorPolicy collectorPolicy;
    private final EvidenceRegistry evidenceRegistry;
    private final AuditEventWriter audit;

    public EvidenceIntakeService(
        ControlRegistry controlRegistry,
        CollectorPolicy collectorPolicy,
        EvidenceRegistry evidenceRegistry,
        AuditEventWriter audit
    ) {
        this.controlRegistry = controlRegistry;
        this.collectorPolicy = collectorPolicy;
        this.evidenceRegistry = evidenceRegistry;
        this.audit = audit;
    }

    public EvidenceIntakeResult ingest(
        VerifiedCollector caller,
        EvidenceIntakeRequest request
    ) {
        var control = controlRegistry.requireApprovedControl(
            request.controlRef(),
            request.assertionRef()
        );

        collectorPolicy.requireAuthorizedSourceAndMethod(
            caller, control, request.sourceRef(), request.methodRef()
        );

        var item = evidenceRegistry.recordAsUnreviewed(
            control,
            request.sourceRef(),
            request.artifactRef(),
            request.methodRef(),
            request.observedAt(),
            caller.serviceIdentityRef()
        );

        audit.recordMetadataOnly(
            item.evidenceRef(),
            item.controlRef(),
            "EVIDENCE_RECEIVED_UNREVIEWED"
        );

        return new EvidenceIntakeResult(
            item.evidenceRef(),
            "REVIEW_REQUIRED"
        );
    }
}
```

Interfaces/classes outside the three records are **illustrative and not independently compilable**. A real model requires:

1. Authenticated collector identity, mTLS/signatures where appropriate.
2. Source/account/tenant/region binding against the control registry.
3. Assertion/period/policy version validation.
4. `artifactRef` as an opaque vault locator, never a raw URL with credentials.
5. Schema, size, content type, malformed JSON/duplicate field validation.
6. Idempotency/`eventRef` and out-of-order handling.
7. Virus/malware/unsafe attachment controls on ingest.
8. No-raw exception logging and secret redaction.
9. Durable transactional outbox when ingestion involves async workflows.
10. Untrusted clients must not set `VERIFIED_WITH_SCOPE` or `APPROVED`.
11. Independent review endpoint with separate actor/quorum/authority.
12. Retention/hold/default deny for the evidence vault.
13. Audit events for readers, exporters, reviewers, and corrections.
14. Fault handling when the vault or registry is unavailable without silently accepting.

**Intake returning success only proves the record was received**, not that the assertion is accepted or the control is compliant.

## 38. Evidence report: having evidence can still mean FAIL

A common mistake is **counting “evidence present” as “audit passed.”**

Suppose there are 12 required control objectives with states:

| Control | Evidence condition | Control outcome |
| --- | --- | --- |
| C01 Inventory | Accepted/current | PASS |
| C02 Classification | Accepted/current | PASS |
| C03 Collection minimization | Accepted/current | PASS |
| C04 Tenant/access | Accepted/current | PASS |
| C05 Log redaction | Accepted/current | **FAIL**: raw fake token in synthetic trace |
| C06 External sharing | Accepted/current | PASS |
| C07 Retention | Accepted/current | PASS |
| C08 Deletion | Accepted/current | **FAIL**: test RAG returns deleted canary |
| C09 Backup/restore | PENDING verification | PENDING |
| C10 Nonproduction copies | Evidence stale | STALE |
| C11 AI provider artifacts | Source visibility unknown | UNKNOWN |
| C12 Subprocessor scope | Evidence missing | MISSING |

**Illustrative calculation:**

- Artifact presence if any record exists including pending/stale/unknown in C01–C11: \(11/12 \approx 91.7\%\), yet **presence alone is very weak**.
- Controls with **accepted evidence sufficient to determine an outcome**: C01–C08 = \(8/12 \approx 66.7\%\).
- Controls proven PASS within the period: C01–C04, C06–C07 = \(6/12=50\%\).
- Controls with verified failure: C05 and C08 = 2.
- Inconclusive: C09, C10, C11, C12 = 4.

**Do not call 91.7% or 66.7% a “compliance score” when the question is how many controls PASS.** Metrics for evidence adequacy, control operating effectiveness, and remediation closure must be separated.

### Why can FAIL be good evidence?

A properly executed test on the right fixture in the right environment proving a raw token still enters APM is **valid evidence of failure**. Never hide it to inflate “evidence quality.” Auditors must distinguish **evidence sufficient to prove non-compliance** from **missing or unreliable evidence**.

## 39. End-to-end test of design and operating effectiveness

A test plan should include:

### Test of design

- Clear policy objective, right owner, and approved purpose.
- Rules/configs are genuinely capable of preventing or detecting violations.
- Safe handling for unknown/error states.
- Access/egress never depends on client-supplied labels.
- Data minimization runs before outbound/log/backup clones.
- Exception workflow has authority and time bounds.
- Evidence method matches the assertion.
- Design checks derived/legacy/processor/restore paths.

### Test of operating effectiveness

- Review deployment and effective config/version.
- Select production population and target period.
- Run approved synthetic E2E / read-only operational checks.
- Inspect actual failed/denied/bypassed paths.
- Confirm sample selection and methodology.
- Cross-check source/collector/warehouse counts.
- Verify remediation targets and closure.
- Report exceptions/unknowns alongside coverage.
- Re-test after policy/SDK/vendor changes.
- Revalidate when sources are restored or retired.

**A test in a test environment proves the control path within test scope**, not that every production copy or historical change was covered.

## 40. Negative test matrix for the audit evidence system

| ID | Scenario | Expected |
| --- | --- | --- |
| AE-001 | Policy PDF exists without effective approval | Do not claim approved |
| AE-002 | Rule approval valid but not yet deployed | Design evidence only |
| AE-003 | Deploy succeeded but negative test fails | Operating effectiveness FAIL |
| AE-004 | Screenshot shows masked field in UI, API still raw | Insufficient evidence for claim |
| AE-005 | APM contains fake token canary | Redaction FAIL |
| AE-006 | Client sends classification=PUBLIC | Trust boundary reject |
| AE-007 | Source asset uninventoried yet export exists | Completeness gap |
| AE-008 | Scanner loses IAM permissions mid-period | UNKNOWN, not full coverage |
| AE-009 | Evidence source changed after collection | Review binding/source revision |
| AE-010 | Evidence missing policy version | Not accepted |
| AE-011 | Report period differs from audit period | Period mismatch |
| AE-012 | Timestamp lacks timezone | Reject/review |
| AE-013 | Late event shares same eventRef | Idempotent ingest |
| AE-014 | Delayed event overwrites newer decision | Temporal failure |
| AE-015 | Reviewer approves own evidence against policy | Independence review |
| AE-016 | Unauthorized user sets VERIFIED_WITH_SCOPE | Deny |
| AE-017 | Client sends arbitrary artifact URL with token | Reject/sanitize |
| AE-018 | SHA-256 valid yet source log dropped 25% events | Completeness FAIL |
| AE-019 | Signer key revoked/compromised | Signature assurance review |
| AE-020 | WORM enabled yet public-read accessible | Confidentiality FAIL |
| AE-021 | Evidence digest mismatch | Integrity FAIL and incident |
| AE-022 | Artifact overwritten with no version history | Auditability FAIL |
| AE-023 | Evidence store holds raw prod PII in general log | Privacy finding |
| AE-024 | Test suite uses production identity image | Reject/protect source |
| AE-025 | Synthetic fixture named fake has prod copy lineage | Provenance FAIL |
| AE-026 | Hashed subject ID remains linkable | Data classification review |
| AE-027 | Source audit log records full SQL before-image | Minimize/restrict |
| AE-028 | Export audit package contains live credentials | Block export |
| AE-029 | Auditor granted full DB admin access | Least privilege FAIL |
| AE-030 | Evidence export link has no expiry | Access/revocation finding |
| AE-031 | Vendor attests active deletion, backups unknown | Scoped attestation only |
| AE-032 | Vendor acknowledgment only confirms receipt | Not target verification |
| AE-033 | Subprocessor outside approved chain | Governance gap |
| AE-034 | DPA differs from active account/region/product | Contract scope mismatch |
| AE-035 | AI vendor model training config unverified | UNKNOWN |
| AE-036 | RAG returns deleted synthetic record | Deletion evidence FAIL |
| AE-037 | Kafka replay resurrects deleted source | Restore/replay FAIL |
| AE-038 | Object delete marker exists, old versions remain | Physical/all-copy claim invalid |
| AE-039 | Backup restore opens serving before deletion ledger | Restore gate FAIL |
| AE-040 | Legal hold auto-created due to overdue deletion | Reject unauthorized hold |
| AE-041 | Valid hold has forensic evidence purged by cleanup job | Preservation/control FAIL |
| AE-042 | Retention expired yet raw evidence remains | Evidence lifecycle FAIL |
| AE-043 | FAIL control marked PASS because artifact exists | Outcome computation FAIL |
| AE-044 | Stale evidence treated as current | Freshness FAIL |
| AE-045 | Assertion sampled 5/500 yet claims all 500 | Scope overclaim |
| AE-046 | Only SUCCESS jobs selected as denominator | Sampling bias |
| AE-047 | Duplicate event inflates “controls verified” | Dedup/counting FAIL |
| AE-048 | Population includes unscanned legacy producer | Gap reported |
| AE-049 | Missing evidence auto-marked NOT_APPLICABLE | Exception authority FAIL |
| AE-050 | One verified test reused for 2 policy versions | Version-binding review |
| AE-051 | Processor callback binds target to wrong tenant | Authentication/authorization FAIL |
| AE-052 | Contractual attestation called disk overwrite | Method overclaim |
| AE-053 | Export omits failed exceptions from report | Integrity/completeness FAIL |
| AE-054 | Finding lacks an owner | Remediation governance gap |
| AE-055 | Incident ticket closed, target still public | Closure evidence FAIL |
| AE-056 | Public canary test outside isolated approved scope | Test design security finding |
| AE-057 | Scanner finds no match in one sink, claims none anywhere | Scope overclaim |
| AE-058 | Metrics dashboard publicly exposes vulnerable resource refs | Secondary disclosure |
| AE-059 | New policy version changes category without retest | Change trigger FAIL |
| AE-060 | Artifact hash checked without trusted baseline | Integrity assurance limited |
| AE-061 | Correction silently overwrites historical review | Audit history FAIL |
| AE-062 | Clock skew reverses event order | Source sequence review |
| AE-063 | Duplicated SaaS paths to one asset | Asset/path unit distinction |
| AE-064 | Manual review queue fails and defaults to PUBLIC | Fail-safe policy FAIL |
| AE-065 | Auditor certificate expired yet broad old token valid | Access revocation FAIL |
| AE-066 | External audit package retained past approved expiry | Retention FAIL |
| AE-067 | Team marks dashboard 100% despite unknown processors | Coverage overclaim |
| AE-068 | Evidence record imported via untrusted webhook | Source authority validation |
| AE-069 | Synthetic cross-tenant test passes, real cache key unscoped | E2E coverage gap |
| AE-070 | Audit evidence package archived after closure, no access log | Access monitoring gap |

### Test grouping

- **Positive tests:** valid signed/authorized source evidence, verified policy configuration, approved synthetic negative tests, scoped attestations.
- **Negative tests:** forged claims, cross-tenant access, raw PII, client-controlled status, stale evidence, incomplete populations, false closure.
- **Fault injection:** collector outage, vault unavailable, duplicate/reordered events, signature failures, missing IAM permissions.
- **Integration:** source → collector → evidence vault → review → audit package → retention/deletion.
- **Governance:** reviewer separation of duties, exceptions/holds, third-party audits, and incident response.

Never test by intentionally placing real personal data in a public bucket or leaking live tokens just to “have proof.” Use **synthetic assets, approved test tenants, and methods that create no new disclosure**.

## 41. Synthetic canary: proving within scope instead of using production data

A fixture:

```json
{
  "fixtureRef": "FIX-AUDIT-TEST-104",
  "sourceEnvironment": "ISOLATED_SYNTHETIC_TEST",
  "tenantRef": "TENANT-TEST-A",
  "sourceAssetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "marker": "SYNTHETIC_AUDIT_EVIDENCE_CANARY_7P4",
  "fakeContact": "audit-canary@example.test",
  "fakeSecret": "FAKE_AUDIT_SECRET_7P4",
  "purposeRef": "CASE_VERIFICATION"
}
```

### Assertions

```text
GIVEN a synthetic identity field in a verified source schema
WHEN classification engine evaluates it
THEN an authoritative RESTRICTED_TEST label is recorded
 AND untrusted client PUBLIC claim cannot downgrade it

GIVEN a test outbound notification for status only
WHEN event is produced and observed at approved test sink
THEN only purpose-approved fields are sent
 AND raw identity fields are absent in observed scope

GIVEN synthetic identity data is processed by log agent
WHEN traces, headers and error paths are inspected
THEN no fake secret, document ID or raw body appears
 AND test report states source and sink coverage

GIVEN deletion tombstone revision 12 supersedes revision 11
WHEN stale CDC or backup is replayed in isolated test
THEN old data cannot be served
 AND verification is bound to current policy and source revision

GIVEN processor returns ACK_RECEIVED for a test delete
WHEN evidence is ingested into registry
THEN target state remains unverified
 AND auditor cannot claim all copies erased

GIVEN reviewer lacks approval authority
WHEN reviewer requests status VERIFIED_WITH_SCOPE
THEN access is denied with metadata-only audit event

GIVEN collector access is lost for one required source
WHEN audit package is prepared
THEN coverage gap and UNKNOWN remain visible
 AND the report does not claim 100% operating effectiveness
```

### Limitations

- Canary absence in one log sink supports the claim **only for the tested sink/version/time**, never proving backups or vendors lack copies.
- Test markers may be encoded/hashed/truncated; exact string matching can have false negatives.
- Fixture fake credentials cannot access production.
- Never transmit real personal raw data, and never use production copies as benchmarks.
- Test accounts/regions/processors must belong to an approved scope.
- Retain synthetic artifacts under retention/testing policy.
- Test outcomes are **evidence**, not automatically a compliance certificate.

## 42. Protecting the evidence system itself against attack

An evidence registry/vault can become a high-value target because it holds topology and findings.

### Threats

- Attackers deleting/modifying records to hide public exposures.
- Privileged admins altering both payload and digest.
- Vendors sending forged `VERIFIED_DELETED` callbacks.
- Replay of stale callbacks overwriting newer corrections.
- Log poisoning: user-controlled strings containing fake instructions or JSON.
- Stored XSS/CSV injection in exported reports.
- Raw signed URLs/credentials stored inside `artifactRef`.
- Leaked export links or non-expiring auditor access.
- Retention/hold bypasses.
- Backup restores resurrecting stale evidence or policies.
- Test tools capturing raw screenshots of real records.
- Malware embedded in PDF/attachment evidence.
- Clock tampering or backdating decisions.
- Role conflict: collector self-approving its own PASS.

### Controls

- Source signatures/authentication and explicit trust anchors.
- Service-to-service authz and tenant/source/version binding.
- Append-only versioned decisions and independent integrity checks.
- Restricted vault, encryption/KMS, least privilege.
- Malicious attachment isolation/sanitization.
- UI escaping/encoding and CSV formula injection guards.
- Explicit reviewer workflows and separation of duties.
- Network egress/recipient allowlists.
- Event replay, deduplication, and source revision checks.
- Time/provenance and source completeness monitoring.
- Tamper alerts, incident escalation, and recovery tests.
- Safe audit package exports with expiry.

**Never treat the evidence platform as “out of scope” for data classification/minimization.** Audit metadata and source refs themselves carry classification, purpose, retention, and sharing restrictions.

## 43. Governance evidence dashboard: measuring the right things

A dashboard should separate at least **artifact status, control outcome, inventory coverage, and audit process health**.

| Panel | Suggested metric | Interpretation condition |
| --- | --- | --- |
| Required controls | Total in audit scope | Approved registry/version |
| Evidence presence | Artifacts present / required | Availability only, not yet PASS |
| Evidence adequacy | Assertions with accepted current evidence | Method/scope/reviewer checked |
| Control effectiveness | Controls PASS / controls required | FAIL and untested do not auto-PASS |
| Findings | FAIL by severity/owner/age | Never hide to boost pass rate |
| Unknown/untested | PENDING, STALE, UNKNOWN, MISSING | Requires action/freshness |
| Population coverage | Sampled/tested vs total population | Grounded denominator source |
| Processor coverage | Current providers/children evaluated | Contract/region/backup gaps |
| Evidence freshness | Too old for policy period | Scanner changes/late events |
| Sensitive artifact findings | Raw PII/secrets in evidence/reports | Remediation + incident review |
| Remediation effectiveness | Verified fixes / approved tasks | Ticket closure is insufficient |
| Evidence retention | Artifacts nearing expiry/hold review | Privacy and preservation |
| Access rights | Auditor grants, suspicious exports | Vault access audit |
| Provenance integrity | Signature/digest/chain errors | Do not hide conflicts |
| Change impact | Controls needing retest | Policy/model/vendor changes |

**The PASS rate must never rise simply because the denominator shrank by excluding hard-to-test controls.** When scope changes, record the policy/version/reason and compare against the same population or explain the difference.

### Alerting conditions

- Restricted-data control FAIL or overdue high-impact UNKNOWN.
- Evidence submitted by an unauthorized actor.
- Auditor export contains raw tokens/PII.
- Evidence digest mismatch or missing source events.
- Hold/retention expiry lacking review.
- Increase in unknown processor/subprocessor copies.
- New rule/policy version deployed without regression tests.
- Evidence coverage drops due to IAM scanner permission loss.
- Issue marked `CLOSED` while target verification remains PENDING.
- Snapshot report altered post-period without a correction event.

SLOs/thresholds must be evaluated by owners based on risk and required cadence; never invent a single fixed timeframe across all data and laws.

## 44. Periodic review, control changes, and evidence refresh

A control that is sound today can break after:

- Adding a field/schema column containing PII.
- Adding an AI/OCR provider or model version.
- Changing SaaS sharing defaults or subprocessors.
- Upgrading a log agent/SDK and enabling raw traces.
- Adjusting IAM/tenant/role scopes.
- Changing retention/hold rules or legal obligations.
- Adding object versioning or a backup region.
- Modifying RAG chunking/retrieval policies.
- Restoring an older snapshot or running a migration.
- Reusing a test table containing production-derived data.
- Adjusting masking/tokenization and output declassification.
- Changing the evidence system's collector or event schema.

### Trigger table

| Change | Evidence to refresh |
| --- | --- |
| New classification taxonomy | Label tests, source mapping, runtime enforcement |
| Purpose/field projection change | Approved field matrix, E2E outbound tests |
| New external processor/subprocessor | Contract scope, dataflow, retention, egress |
| Access policy change | Authz negative tests, effective config |
| Log agent version change | No-raw sink tests, sampling coverage |
| Deletion process change | Tombstone/replay/target verification |
| Backup retention/snapshot change | Restore gate, immutable expiry evidence |
| AI/RAG provider/model change | Source lineage, data usage, retrieval tests |
| Evidence collector/schema change | Completeness/integrity/normalization tests |
| Incident finding | Root-cause remediation and follow-up evidence |

### Reviewing evidence without repeating the raw deletion workflow

After proving source deletion, **do not restore real data** into an open environment just to inspect it. Use metadata and synthetic restore-gate tests. Auditors need sufficient assurance, yet data minimization principles still apply.

## 45. Tabletop: inconsistent evidence across teams

### Simulated scenario

On 30/11/2026, Governance receives updates from three teams:

- Security reports the CRM vendor token was revoked.
- Data lifecycle reports 20 deletion requests have `SUCCESS` jobs.
- QA reports 12/12 test fixtures passed, though CI logs contained a few raw fake identity markers.
- Privacy must determine which conclusions can enter the audit report.

### Analysis

1. **Token revocation:** requires identity/grant/access negative tests; historical downloads/recipient copies remain unknown.
2. **20 deletion jobs:** must map `canonical request → mandatory targets → verification`, rather than reporting 20/20 deleted.
3. **QA test 12/12:** verify whether fixtures represent production populations, controls, and runtime versions. Raw fake markers in logs represent a **finding** on the no-raw path, not automatically a confirmed breach of real personal data.
4. **Vendor attestation:** are product/account/region/period/backups/subprocessors explicitly stated?
5. **Evidence registry:** are source/time/actor/version/integrity/`evidenceRef` recorded?
6. **Changes/incidents:** did any recent scope change invalidate older conclusions?
7. **Privacy/legal:** obligations must be reviewed against facts and applicable contracts, not inferred purely from technical severity.
8. **Audit package:** include FAIL/PENDING items and limitations, not just green screenshots.
9. **Postmortem:** what changes improve collection, projection, and risk?
10. **Repeatability:** can checks be repeated with synthetic negative tests and metadata-only evidence?

### Correct tabletop outcome

```text
Audit assertion: Production deletion completed end-to-end
Status: NOT_ESTABLISHED
Why: job success does not verify all mandatory targets

Audit assertion: Old token revoked for tested service identity
Status: VERIFIED_WITH_SCOPE
Limitations: historical access/exfil unknown

Audit assertion: Log redaction effective for all paths
Status: FAILED_IN_TESTED_SCOPE
Why: synthetic forbidden marker reached observed CI log

Audit conclusion:
  Include precise evidence, scope, owner, follow-up deadlines.
  Do not claim global compliance.
```

## 46. Capstone exercise: assembling an audit package for the data lifecycle

### Assumed architecture

A records management platform:

- **A — Source inventory:** records, assets, classification/category, and owner.
- **B — API/forms:** collects data per purpose/field allowlist.
- **C — IAM/PDP:** tenant/role/need-to-know enforcement.
- **D — Object storage:** document images, versions, metadata.
- **E — OCR processor and subprocessor:** temporary files, extraction outputs.
- **F — Kafka/CDC/DLQ:** copies and delayed replay.
- **G — Logs/APM:** traces, headers, diagnostics.
- **H — Analytics/BI:** aggregates, scheduled exports.
- **I — AI/RAG:** chunks, embeddings, retrieval.
- **J — Retention/deletion service:** tombstones, jobs, receipts.
- **K — Backup/DR:** snapshots, restore gate.
- **L — Nonproduction/CI:** synthetic test catalog, artifacts.
- **M — Governance evidence registry/vault:** artifact refs, reviews, retention.
- **N — Privacy/security/audit:** approvals, findings, exceptions.
- **O — Contract/processor inventory:** account, region, product, subprocessors.

This is a **simulated model**, not a description of real infrastructure.

### Available evidence sources

Assume 12 required controls (C01–C12), all within the November 2026 review period. Assumptions:

- C01–C08 have **adequate accepted evidence** to decide PASS/FAIL.
- C01–C04, C06–C07 PASS (6 controls).
- C05 has valid evidence of FAIL due to a raw synthetic marker in CI/APM logs.
- C08 has valid evidence of FAIL because RAG still returns a deleted synthetic document.
- C09 has PENDING evidence for the backup restore gate.
- C10 has an artifact, but it is expired or mismatches effective config (STALE).
- C11 has a collector record stating “insufficient privilege to inspect AI provider internals” (UNKNOWN).
- C12 lacks subprocessor evidence (MISSING).
- Artifact/index entries exist for C01–C11; C12 has none.

| Control | Summary assertion | Evidence status | Outcome | Action |
| --- | --- | --- | --- | --- |
| C01 Inventory | Known assets have owner/source | ACCEPTED | PASS | Periodic discovery |
| C02 Classification | Source labels follow taxonomy | ACCEPTED | PASS | Monitor schema change |
| C03 Collection | Only approved fields collected | ACCEPTED | PASS | Retest after API revision |
| C04 Access | Tenant isolation verified | ACCEPTED | PASS | Monitor role changes |
| C05 Redaction | No raw secret/PII in logs | ACCEPTED | FAIL | Disable capture and retest |
| C06 Sharing | Approved OCR purpose/fields | ACCEPTED | PASS | Check subprocessor changes |
| C07 Retention | Retention policies run and sampled | ACCEPTED | PASS | Monitor TTL/hold |
| C08 Deletion | Deleted records absent in RAG | ACCEPTED | FAIL | Fix replay/reindex and retest |
| C09 Backup | Restore applies current ledger | PENDING | UNKNOWN | Controlled restore-gate test |
| C10 Nonprod | No production data in test | STALE | UNKNOWN | Refresh provenance scan |
| C11 AI | Provider derived copies bounded | UNKNOWN | UNKNOWN | Contract/request vendor facts |
| C12 Subprocessor | Approved chain verified | MISSING | UNKNOWN | Resolve relationship and evidence |

### Problem 1 — Compute the metrics

Based on the assumed figures:

\[
\text{Artifact presence}=\frac{11}{12}\approx 91.7\%.
\]

\[
\text{Adequate evidence coverage}=\frac{8}{12}\approx 66.7\%.
\]

\[
\text{Verified control PASS coverage}=\frac{6}{12}=50\%.
\]

These numbers do not contradict one another; they measure **artifact presence**, **evidence sufficient to decide**, and **controls actually passing**. C05/C08 have sound evidence, yet their outcome is FAIL.

### Problem 2 — Create an evidence manifest for C05

```yaml
evidence_packet:
  package_ref: PACK-C05-DEMO-104
  control_ref: C05
  assertion_ref: ASSERT-NO-RAW-LOGS-DEMO
  policy_ref: LOG-REDACTION-V3
  reporting_period_ref: "2026-11"
  source_system_ref: CI-APM-SYNTHETIC
  observed_artifact_ref: VAULT-LOG-TEST-104
  fixture_ref: FIX-AUDIT-TEST-104
  forbidden_marker_ref: SYNTHETIC_AUDIT_EVIDENCE_CANARY_7P4
  evidence_method_ref: SYNTHETIC_SINK_INSPECTION
  verification_state: VERIFIED_WITH_SCOPE
  control_outcome: FAIL
  result_reason: FORBIDDEN_MARKER_IN_OBSERVED_SINK
  collector_ref: AUDIT-COLLECTOR-TEST-104
  verifier_ref: AUDIT-REVIEWER-TEST-104
  finding_ref: FIND-LOG-REDACTION-104
  remediation_owner_ref: OBSERVABILITY-OWNER
  limitations_ref: ONLY_APPROVED_TEST_PATHS_CHECKED
  raw_production_data_in_packet: false
```

**Critical distinction:** `verification_state=VERIFIED_WITH_SCOPE` here confirms the evidence properly verified **a FAILing control**. Never switch `control_outcome=PASS` merely because the evidence is verified.

### Problem 3 — Create an evidence manifest for C08

```yaml
evidence_packet:
  package_ref: PACK-C08-DEMO-104
  control_ref: C08
  assertion_ref: ASSERT-RAG-DELETION-DEMO
  source_asset_ref: DOC-SYNTH-104
  source_revision: 12
  tombstone_ref: TOMBSTONE-TEST-104
  policy_ref: DELETION-CASE-V3
  test_method_ref: SYNTHETIC_NEGATIVE_RETRIEVAL
  observed_result: DOCUMENT_STILL_RETRIEVABLE
  verification_state: VERIFIED_WITH_SCOPE
  control_outcome: FAIL
  finding_ref: FIND-RAG-DELETE-104
  affected_target_ref: RAG-INDEX-TEST-104
  required_followup:
    - REINDEX_OR_DELETE_TARGET
    - CHECK_CDC_REPLAY_GUARD
    - REVERIFY_WITH_CURRENT_SOURCE_REVISION
    - REVIEW_PROCESSOR_COPIES
  limitations_ref: TEST_INDEX_ONLY
  evidence_ref: VAULT-RAG-TEST-104
```

A retrieval test on the **test index** proves the defect only within test scope, not automatically that production RAG exposed real documents.

### Problem 4 — Write the auditor conclusion

```text
Audit package: AUDIT-CASE-DEMO-2026-11
Scope: 12 required controls for synthetic platform model
Period: November 2026
Policy: AUDIT-EVIDENCE-GOV-V1 (draft example)

Artifact references present: 11/12 (91.7%)
Adequate accepted evidence:   8/12 (66.7%)
Controls verified PASS:        6/12 (50.0%)
Controls verified FAIL:        2
Evidence pending:             1
Evidence stale:               1
Evidence unknown visibility:  1
Evidence missing:             1

Findings:
  C05: Forbidden synthetic marker in observed CI/APM sink
  C08: Deleted synthetic document still retrievable in test RAG

Limitations:
  - Processor subprocessor coverage incomplete
  - AI provider internal copies not directly visible
  - Backup restore-gate verification pending
  - Nonproduction evidence needs refresh

Claim supported:
  Specified controls passed or failed within declared methods/period.

Claims NOT supported:
  "All controls are compliant"
  "No personal data ever leaked"
  "All backup and vendor copies were erased"
  "No unknown sources or subprocessors exist"
```

This is an **illustrative report based on simulated figures**, not a real audit result.

## 47. Practice assignments for learners

From the model in section 46:

1. Build a control–assertion–evidence matrix for C01–C12.
2. Define population, period, tenant/environment, and sampling frame.
3. Distinguish adequate evidence from a PASS outcome in C05/C08.
4. Compute the three rates and explain the arithmetic.
5. Write a YAML policy and evidence manifest using opaque refs.
6. Check JSON Schema and business validation for evidence events.
7. Design a SQL query finding required assertions lacking accepted evidence.
8. Write positive/negative tests for untrusted status and wrong source version.
9. Build chain-of-custody for C05: collector/transform/digest/vault/reviewer.
10. Create a negative test preventing raw PII/secrets in audit package exports.
11. Record actions for C08: reindex, CDC tombstone, and processor follow-up.
12. Test the C09 restore gate using synthetic data in quarantine.
13. Refresh C10 provenance when dev/test environments change.
14. Request a C11 attestation matching exact product/contract/region/model config.
15. Add the C12 subprocessor graph with owner/escalation.
16. Create a reviewer independence policy for high-risk controls.
17. Build a retention/hold schedule for metadata and restricted evidence.
18. Design audit package recipient access/expiry and delivery evidence.
19. Write monitoring/KPIs displaying pending/stale/unknown clearly.
20. Propose rollout and change triggers so evidence does not go stale.
21. Run a tabletop for missing evidence when a scanner loses IAM permissions.
22. Draft a finding notification without exposing PII in a general ticket.
23. Handle an auditor requesting a full production dataset using safer alternatives.
24. List what a vendor `ACK_RECEIVED` fails to prove.
25. Write an audit conclusion without overclaiming.

### Grading rubric

| Criterion | Passing standard |
| --- | --- |
| Accurate units/rates | Presence, adequacy, effectiveness separated |
| Population | Denominator has grounded source/coverage |
| Provenance | Source/time/actor/version/method transparent |
| Data protection | No raw PII/credentials in general registry |
| Target scope | Unchecked systems/copies marked UNKNOWN |
| Governance | Approvals, holds, reviewers, remediation have owners |
| Integrity | Hash/signature limits properly understood |
| Reproducibility | Synthetic tests and referenced fixtures |
| Audit conclusion | PASS/FAIL/PENDING/UNKNOWN separated |
| Remediation | Target verification, not ticket-only closure |

## 48. Common mistakes and how to avoid them

1. **Signed policy means the whole system is compliant** → verify deployment and operating effectiveness.
2. **Having logs means having sufficient evidence** → map assertion, source, method, and scope.
3. **One screenshot covers the entire system** → state path/time and coverage.
4. **Treating test fixture PASS as production review** → separate test and runtime evidence.
5. **Using raw customer exports as evidence** → metadata, synthetic fixtures, restricted review.
6. **Putting full tokens in tickets** → opaque refs, rotate/revoke if exposed.
7. **Hashing an artifact and assuming every source is trustworthy** → trusted baseline and source provenance.
8. **Valid signature means the signer had authority** → check role/key lifecycle.
9. **WORM means data cannot be exposed** → check read access and retention.
10. **Keeping audit logs indefinitely** → evidence-purpose retention/hold.
11. **Missing source timestamp** → record event/capture/ingest/verified timestamps.
12. **Late events overwriting reviews** → versioned append-only corrections.
13. **Missing evidence treated as PASS** → PENDING/UNKNOWN.
14. **Stale evidence treated as current** → freshness/retest.
15. **Reviewer approving own changes** → separation of duties.
16. **Client self-assigning `VERIFIED`** → server-authoritative review.
17. **Counting accepted evidence as controls PASS** → separate adequacy from outcome.
18. **Sampling only successful jobs** → unbiased population/due cohort.
19. **Reporting raw counts without denominators** → source/sampling coverage.
20. **Excluding exception cases from audits** → audit exceptions and bias.
21. **Relying solely on vendor marketing statements** → product/period/contract scope.
22. **Treating processor ACK as target verification** → scoped method/attestation.
23. **Assuming no listed subprocessor means no data shared** → dependency graph/unknowns.
24. **Catalog class label proves data matches** → field/content/lineage tests.
25. **Server 403 proves no other access path exists** → negative tests and alternate routes.
26. **Masking in UI means logs are clean** → test agents/APM/collectors.
27. **Hashed user ID assumed anonymous** → re-identification review.
28. **Partial export called full minimization** → verify field-to-purpose.
29. **DELETE 202 means all erased** → target ledger/verification.
30. **Object delete marker means old versions purged** → version-aware review.
31. **CDN invalidation requested means no longer served** → scoped edge tests.
32. **Backup restore success means policy safe** → current deletion/hold/classification gate.
33. **AI file deletion means weights unlearned** → provider method/limitations.
34. **RAG chunks lacking raw ID assumed public** → source lineage/access testing.
35. **Incident ticket closed means no remaining risk** → verification/recipient/backup scope.
36. **Skipping contract revision review** → exact service/account/region.
37. **Granting auditors system-wide admin** → least-privilege/time-bound review.
38. **Audit package links without expiry** → secure delivery, revocation/retention.
39. **Copying evidence to another vendor without review** → processor/purpose checks.
40. **Recording raw verification payloads in error trackers** → no-raw auditing.
41. **Failing to monitor collector permission loss** → coverage/health alerts.
42. **Dropping raw findings to raise PASS rate** → finding integrity, accountable remediation.
43. **Reporting only a single compliance percentage** → present evidence/Pass/Fail/unknown separately.
44. **Assuming one registry digest suffices alone** → independent hash/source/permissions trust.
45. **Generalizing across the organization from one QA cohort** → scope-limited assertions.
46. **Ignoring approval effective dates** → time-valid policy/version joins.
47. **Ignoring older audit package versions** → history/correction handling.
48. **Retaining evidence past expiry “just in case”** → retention review/disposal.
49. **Failing to track who accessed exported audit packages** → access auditing.
50. **Control matrix without remediation owners** → action ledger.
51. **No tests for failure paths** → fault injection/negative coverage.
52. **No retesting after schema/vendor/AI changes** → change-triggered refresh.
53. **Failing to distinguish failure evidence from missing evidence** → outcome vs adequacy.
54. **No authoritative source for population** → ungrounded denominator.
55. **Valid log hash treated as complete source** → completeness controls.
56. **Evidence vault exposed via public link** → secondary data exposure.
57. **Production data copies used as canaries** → synthetic-only fixtures.
58. **Not versioning reviewer decisions** → immutable audit history.
59. **Claiming certified merely because a Markdown doc exists** → confusing authoring with real audits.
60. **Omitting unknowns from executive summaries** → lack of transparency on limitations.

## 49. Self-check questions

1. Does having a signed policy PDF by itself prove runtime compliance?
2. Can audit evidence prove that a control FAILED?
3. Does an `evidenceRef` by itself prove evidence is reliable and complete?
4. Should decision, execution, and target verification evidence be separated?
5. Does a SHA-256 hash prove source logs were collected completely?
6. Does a digital signature by itself prove the signer had authority?
7. Does WORM by itself guarantee nobody read raw data improperly?
8. Should source event time and collector capture time be recorded separately?
9. Is an on-call engineer approving their own evidence always sufficiently independent?
10. When auditing a sample of 10/1000, can you assert every record is compliant?
11. Must population/denominator come from the actually tested set and a reliable source?
12. May raw production PII be kept indefinitely in a general SIEM “for audit”?
13. Does masking an email automatically render a dataset anonymous?
14. Do retention and legal holds apply to evidence itself?
15. Does a processor ACK callback mean all backups were deleted?
16. Can a scoped vendor attestation be accepted as long as limitations are recorded?
17. Does a negative tenant test verify one path per method without proving the entire system?
18. Does restoring an old backup require the current deletion/classification/hold ledger?
19. Can AI/RAG chunks require source lineage and classification?
20. Can auditors use opaque `evidenceRefs` instead of exporting full customer datasets?
21. Should a FAIL control with adequate evidence be counted as PASS?
22. Can 8/12 accepted evidence coexist with 6/12 controls PASS?
23. Should PENDING/STALE/UNKNOWN/MISSING evidence be reported separately?
24. If only SUCCESS jobs are selected as the denominator, is the rate unbiased?
25. Is a client-submitted `verificationState=VERIFIED_WITH_SCOPE` trustworthy without authorization?
26. Does absence of a canary in APM prove vendor backups are clean?
27. Should CI regression run when schemas/SDKs/processors change?
28. Does an audit package also require access/retention/deletion governance?
29. Should a data source missing from inventory be assumed nonexistent?
30. Does passing a Markdown readback equal academic Content QA or compliance certification?

**Answers:** Questions **2, 4, 8, 11, 14, 16–20, 22, 23, 27, and 28** are **yes**. Questions **1, 3, 5–7, 9, 10, 12, 13, 15, 21, 24–26, 29, and 30** are **no**.

For question 11, the source providing the denominator must be reliable and may require reconciliation with other systems. For question 22, **sufficient evidence** supporting a FAIL conclusion is still accepted evidence, yet not a PASS. For question 26, a canary is bounded to the sinks inspected by the test.

## 50. Glossary, handoff checklist, and key takeaways

### Glossary

| Term | Meaning |
| --- | --- |
| **Audit evidence** | Proof supporting testing an assertion within scope |
| **Control objective** | Approved objective of a control |
| **Assertion** | Specific claim requiring verification |
| **Evidence artifact** | File/event/snapshot/record with provenance |
| **Evidence registry** | Index of metadata refs, states, and provenance |
| **Restricted evidence vault** | Access-controlled store holding sensitive artifacts |
| **Evidence adequacy** | Suitability/sufficiency of proof to reach a decision |
| **Control effectiveness** | Whether the control operates as expected |
| **Population** | Set of items expected to be examined |
| **Sampling** | Method for selecting a subset of the population |
| **Provenance** | Source, actor, revision, collection, and history |
| **Chain-of-custody** | Record of custody, access, and handoff of evidence |
| **Digest/signature** | Tools supporting integrity and signer verification |
| **WORM** | Mechanism restricting rewrite/deletion under configured conditions |
| **Scoped verification** | Conclusion valid only for tested targets/time/method |
| **Attestation** | Third-party confirmation with stated scope/assurance |
| **UNKNOWN** | Lacking visibility/evidence; never defaults to PASS |
| **Residual risk** | Remaining risk with an assigned owner and next action |
| **Append-only correction** | Adding a new decision without erasing history |
| **Evidence retention** | Storage/hold/deletion lifecycle of the evidence itself |
| **Audit package** | Bundle of refs, matrix, results, findings, and limitations for auditors |

### Final checklist

- [ ] Control objectives/assertions, period, and population are approved.
- [ ] Evidence binds source/asset/version/actor/method/timestamps.
- [ ] Decision, execution, and verification are separated.
- [ ] Retention/hold/deletion and processor scopes are reconciled.
- [ ] Test data is genuinely synthetic, with no raw production PII.
- [ ] Evidence registry stores only minimal metadata.
- [ ] Restricted artifacts enforce access, expiry, and auditing.
- [ ] Reviewers/assessors hold appropriate authority and independence.
- [ ] Hashes/signatures rely on trusted baselines and key lifecycle checks.
- [ ] Sampling frame, denominator, and source coverage are documented.
- [ ] PASS, FAIL, PENDING, STALE, UNKNOWN, and MISSING are clearly separated.
- [ ] Findings/remediation have owners and target verification.
- [ ] Audit package includes a limitation statement, integrity, and delivery proof.
- [ ] Policy/processor/schema changes trigger retesting.
- [ ] Completion claims never exceed the evidence actually tested.

### Key takeaways

**Audit evidence is the basis for verifying governance, not a dumping ground for logs or PDFs.** To demonstrate that data classification and minimization policies are effective, start with a **concrete control objective and assertion**, declare **population, period, policy version, and source/tenant/recipient/target scope**, and collect **decision, execution, verification, and reviewer evidence** with provenance, integrity, and freshness. Keep **PASS, FAIL, PENDING, STALE, and UNKNOWN** outcomes distinct; sound evidence proving **FAIL** remains valuable evidence, whereas mere artifact presence never equals control PASS. Use minimal source refs/metadata and a restricted evidence vault when sensitive material is truly needed, never pushing raw PII or credentials through SIEMs, tickets, or audit packages. Inspect **APIs/DBs, logs, masks, third-party processors, AI/RAG, test data, retention/deletion, backup/restore, and derived copies**, distinguishing ACKs and job success from scoped target verification. Hashes, signatures, and WORM support integrity but do not prove accuracy or completeness. When auditors need to draw conclusions, supply the **control matrix, evidence lineage, sample/denominator/coverage, exceptions, method limitations, and remediation ownership**. Above all, **state strictly what was proven and honestly surface what remains unknown**, so governance genuinely improves data protection rather than just assembling tidy audit paperwork.
