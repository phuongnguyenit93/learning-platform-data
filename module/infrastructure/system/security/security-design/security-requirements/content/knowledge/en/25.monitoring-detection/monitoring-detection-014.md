# Incident evidence

## 1. What is incident evidence and what must security requirements guarantee?

**Incident evidence** consists of data, artifacts, and records with identified provenance used to test questions surrounding an incident: what happened, affected scope, what actions were taken, and which conclusions can be supported.

For instance, after an alert for anomalous login followed by data export, responders need to link auth logs, credential changes, data accesses, export states, and response activities. A dashboard screenshot or an "account compromised" label cannot substitute for those sources.

In the Monitoring and Detection chapter of the security requirements module, the goal is specifying **the capability to generate, collect, preserve, retrieve, and use evidence**. Requirements need scope, authority, accountability, failure behaviors, and verification criteria.

[NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) connects detection, response, and recovery to risk management. [NIST SP 800-86](https://csrc.nist.gov/pubs/sp/800/86/final) presents integrating forensic techniques from an IT perspective into incident handling. This lesson applies those objectives to build contracts for a system, without assuming every incident needs identical collection depth.

All IDs, time windows, deadlines, and metadata examples below belong to a hypothetical system. Conditions on authority, sharing, and retention limits must follow profiles governing the organization and case.

## 2. Evidence quality spans multiple axes

| Attribute | Question to answer | What must not be inferred |
|---|---|---|
| Relevance | Which hypothesis/question does the artifact test? | High data volume automatically means high investigative value |
| Provenance | From which system, asset, person, or collection method did it come? | Self-asserted filename proves origin |
| Integrity | Did bytes or metadata change since preservation? | Matching hash proves source contents were always truthful |
| Scope/completeness | Which parts were collected, which are missing, and why? | An export containing data means full history is present |
| Timing | Which timestamps, clocks, and skew levels apply? | UTC format guarantees all sources are synchronized |
| Traceability | Who collected, received, accessed, copied, or processed the item? | A shared account enables attributing exact humans |
| Reproducibility | Can results be read, verified, and repeated appropriately? | Keeping one summary chart suffices |
| Confidentiality and access | Who may collect, view, transform, or share? | An incident lets everyone read all data |

An artifact can remain intact post-collection even if its source was tampered with earlier. An export from an authenticated source can still span only part of a timeframe or drop pages. Represent these limits rather than stamping one "evidence verified" label across all axes.

### 2.1. Distinguishing observation, inference, and conclusion

- **Observation:** source A logged a successful request; source B logged an export package created.
- **Inference:** both events may belong to the same workflow based on links and timing.
- **Conclusion:** an assessment evaluated with appropriate evidence, bounds, and confidence.

An HTTP 200 does not prove recipients read all data. Export-creation events are not export-download events. Absence of access logs does not prove no access occurred if sources or retention windows are incomplete.

## 3. Illustrative scenario and threat model

A learning platform detects an account with anomalous logins, followed by MFA edits and record exports. Handlers want to establish sequences, potentially exposed data, and effectiveness of applied controls.

| Source | Illustrative investigative question |
|---|---|
| Identity provider and session systems | Which authentications were recorded, with what outcomes and confidence? |
| Credential/config audits | Which changes committed, by which user/flow, under what policy? |
| API/gateway and data services | Which requests entered scope, outcomes, and observed served volumes? |
| Export store/object storage | Which artifacts/versions formed, sharing rights, and download evidence? |
| Infrastructure/workloads | Which instances served traffic, active configs, and related lifecycles? |
| Response tools | Which revocation/isolation commands dispatched and confirmed effective? |
| Responder notes | Decisions, actions, accountable owners, and scene impacts? |

Risks to translate into requirements:

| ID | Scenario | Consequence |
|---|---|---|
| R1 | Logs expire, instances vanish, or volatile data disappears | Data needed to test hypotheses is gone |
| R2 | Wrong asset/version/tenant collected or missing time windows/pages | Conclusions rest on wrong scope |
| R3 | Artifacts or manifests modified undetected | Unknown which exact data was analyzed |
| R4 | Missing provenance/custody or untrusted sources | Cannot explain history or trust levels |
| R5 | Bad time normalization or mis-joined identities | Wrong timelines and causal links |
| R6 | Evidence carrying secrets, PII, or suspicious samples shared broadly | Data incident or new risks created during investigation |
| R7 | Collection/analysis alters sources or destroys volatile data | Loses ability to verify original sequence |
| R8 | Saved files unreadable, undecryptable, or unverifiable | Evidence unusable when needed |

## 4. Specifying scope before automating collection

### 4.1. Investigative questions drive collection plans

A collection plan should link incidents/cases to hypotheses, sources, assets, data types, time spans, priorities, accountable people, and permitted conditions.

Never start by demanding "collect all data from every host." In the example above, prioritize account data and export workflows within defined windows while documenting which sources expand if new assets or timestamps emerge.

Each source needs collection methods, required permissions, data survival lifetimes, API/format limits, and permitted destinations. Vendor-managed sources need coordinating owners and response SLAs; filing a ticket does not mean you hold the data.

### 4.2. Expressing status per source

| Illustrative status | Meaning |
|---|---|
| `PLANNED` | Identified for collection, not started yet |
| `COLLECTING` | Actively collecting within scope |
| `COLLECTED_WITHIN_SCOPE` | Collected per described scope and conditions |
| `PARTIAL` | Only partially retrieved, with explicit bounds |
| `UNAVAILABLE` | Data no longer exists or cannot be fetched under current conditions |
| `FAILED_RETRYABLE` | No outcome yet due to retryable error |
| `REVIEW_REQUIRED` | Conflicts, unclear scope, or decision needed |

`UNAVAILABLE`, timeouts, and queries returning zero records are distinct outcomes. Never turn collector failures into "no anomalous activity."

"Collected within scope" speaks only to declared scope, not that the whole incident or entire system was covered. Emerging sources may require expanding the collection plan.

### 4.3. Scopes and permissions must not be self-asserted by callers

A collector workload must receive exact case, source, and action scopes. Avoid organization-wide admin credentials for every collection when unnecessary.

Asset references must bind to meaningful instances/versions. Hostnames, PIDs, or workload names get recycled; caller-typed tenant or account IDs do not authorize collecting that target's data.

## 5. Collection order, volatile data, and system impact

### 5.1. Assessing volatility per source

Memory, processes, open connections, or buffered data vanish when processes/hosts change. Short-retention logs, queues, or ephemeral workloads can also disappear ahead of long-term stores.

[RFC 3227](https://www.rfc-editor.org/rfc/rfc3227.html) discusses prioritizing volatile data and documenting collection methods and times. When applying to specific architectures, determine ordering and sources from live reality rather than applying a rigid formula across all environments.

Proactively spot actions that destroy data: reboots, terminations/reimages, autoscaling, queue purges, file deletions, retention edits, or revoking an account holding source-retrieval rights. Collection plans must coordinate with responders rather than running only after all recovery actions finish.

### 5.2. Never let evidence preservation leave active harm unblocked

Stopping harm and preserving data must be decided together. Never impose rigid rules always waiting for full forensic capture before containment, nor automatically wipe or reboot immediately.

Requirements should state decision authority, prepared options, prioritized minimum evidence, and records of what occurred. If containment erased a data type, document that limit so analysts do not infer from its absence.

### 5.3. Collection can alter the scene

Reading or running tools on live systems spawns processes, updates metadata, adds logs, or shifts load. Requirements must minimize disruption appropriately and record method/tool/version, timestamps, scope, and known side effects.

Tools from potentially compromised sources require trust evaluation. When collecting via agents/providers, preserve origin, identity, and observation limits instead of assuming every output is an exact snapshot.

Receiving storage for collected data must be designated beforehand. Never write collection outputs back onto preserved artifacts/media outside approved designs, contaminating incident data with investigation artifacts.

## 6. Evidence manifests: identifying artifacts and collection scope

### 6.1. Metadata must travel with artifacts

| Group | Illustrative fields or information |
|---|---|
| Case | Evidence ID, incident/case reference, owner |
| Source | Service/provider, environment, tenant, asset instance, object/version |
| Scope | Data category, time span, search/collection criteria, missing parts |
| Acquisition | Collector identity, permission/approval reference, method/tool/version |
| Timing | Collection start/end, receipt time, timezone/clock quality |
| Artifact | Artifact reference, version, format, size, and part counts if applicable |
| Integrity | Algorithm, protected digest/reference, calculation point, verification outcome |
| Protection | Classification, access profile, retention/hold reference where applicable |
| Linkage | Source events/export jobs, custody records, and parent/child artifacts |

Queries or selectors must suffice for scoped re-verification without dumping tokens, connection strings, or sensitive SQL literals into less-protected manifests. Reference separately stored, access-controlled queries/methods where appropriate.

### 6.2. Example collected record

```json
{
  "evidenceId": "evidence-demo-731",
  "incidentRef": "incident-demo-42",
  "kind": "SOURCE_EVENT_EXPORT",
  "sourceRef": "identity-audit-demo",
  "tenantRef": "tenant-demo-a",
  "sourceScopeRef": "collection-scope-demo-8",
  "sourceTimeRange": {
    "startInclusive": "2026-01-12T08:00:00Z",
    "endExclusive": "2026-01-12T10:00:00Z"
  },
  "collectorRef": "collector-workload-demo",
  "collectionMethodRef": "audit-export-method-demo-v3",
  "collectionStartedAt": "2026-01-12T10:05:00Z",
  "collectionCompletedAt": "2026-01-12T10:06:30Z",
  "artifactRef": "evidence-object-demo-731",
  "artifactVersion": "version-demo-1",
  "format": "JSONL",
  "byteCount": 245760,
  "fixity": {
    "algorithm": "SHA-256",
    "recordRef": "fixity-record-demo-731",
    "verificationStatus": "VERIFIED"
  },
  "collectionOutcome": "COLLECTED_WITHIN_SCOPE",
  "limitationsRef": "collection-notes-demo-731",
  "classification": "RESTRICTED_INCIDENT_DATA"
}
```

All values are illustrative. `fixity.recordRef` points to real digests and appropriately protected metadata; it is not a fake string substituting for a hash. `VERIFIED` states only that the defined integrity check passed, not that every source entry is truthful.

`collectionOutcome` must follow the acquisition contract, including pages/parts and source bounds. Export job acceptance does not mean artifacts are ready or downloads finished.

### 6.3. Dynamic sources, preserved copies, and working copies

An export from a live changing system is an artifact captured via an acquisition with specific scope and timing. Do not call it a complete original of the entire system if the source provides no such guarantee.

Initially preserved copies need proper identities and controls. Copies used for analysis are separate artifacts with lineage. Normalized, redacted, extracted, or aggregated outputs are also derived artifacts—never silently replacing captured originals.

## 7. Integrity: hashes help but are insufficient

### 7.1. Binding digests to exact bytes and milestones

Profiles might use SHA-256 for fixity checks alongside size, artifact/version, and calculation point. Clarify whether digests cover collected contents, compressed archives, or encrypted containers.

Compressed or encrypted packages have different bytes from inner artifacts; never compare two digests from different representations and conclude tampering. When retaining both layers, manifests must specify relationships and each digest's scope.

Normalizing newlines, changing encodings, reformatting, or redacting changes bytes. Those outputs require new artifacts with separate digests and methods while originals remain retained per policy.

### 7.2. Protecting both artifacts and verification records

[NIST IR 8387](https://nvlpubs.nist.gov/nistpubs/ir/2022/NIST.IR.8387.pdf) analyzes digital preservation challenges, including protecting hashes/signatures so artifacts cannot be altered alongside reference values. Designs must specify permissions and independent verification sources rather than putting a hash file next to data files and calling it sufficient.

Storage versioning/immutability, restricted rights, protected manifests, signatures, or checkpoints can combine per profile. Each measure needs an owner, key/permission management, and published limits.

Matching hashes prove lack of alteration relative to a recorded milestone. They do not prove events escaped forgery pre-collection, do not prove completeness, and do not confirm human actor attribution.

### 7.3. When verification mismatches

Never recompute a new digest and overwrite the expected digest to silence alerts. Preserve conflict records, halt conclusions resting on unverified integrity, and escalate to owners.

Distinguish data corruption, representation mismatches, workflow bugs, logged intentional edits, and unauthorized tampering. If recovering from verified copies, maintain lineage and recovery proof without erasing incident history.

## 8. Chain of custody: who managed and handled artifacts?

### 8.1. Recording actions by exact identity and artifact

**Chain of custody** documents discovery, collection, custodians, handling, and transfers of items. [RFC 3227, Section 4.1](https://www.rfc-editor.org/rfc/rfc3227.html#section-4.1) outlines information categories this history must explain.

In digital systems, define actions like intake, copying, custody transfer, access, transformation, export, archival, and destruction. Not every read is a custody transfer, yet relevant accesses/processing still require audits per policy.

Illustrative handoff record:

```yaml
custodyEventId: custody-demo-301
evidenceId: evidence-demo-731
artifactVersion: version-demo-1
action: TRANSFER_CUSTODY
fromCustodianRef: collection-team-demo
toCustodianRef: investigation-team-demo
requestedByRef: operator-demo-4
authorizedByRef: approval-demo-19
transferMethodRef: protected-evidence-transfer-v2
sentAt: "2026-01-12T10:20:00Z"
receivedAt: "2026-01-12T10:21:30Z"
receiptRef: receipt-demo-731
integrityCheckRef: fixity-check-demo-9
outcome: CONFIRMED
```

These values are examples. `CONFIRMED` needs receipt and verification evidence rather than inferring solely from enqueuing or API send success. Receipts prove milestones per contract, not that recipients understood or analyzed contents.

### 8.2. Separating management, read, and edit permissions

An analyst authorized to read working copies is not implicitly authorized to edit/delete preserved items or expected digests. Storage admins also do not implicitly gain authority to alter investigation verdicts or widen recipients.

Custody/manifest updates must be authenticated, authorized, and versioned. Never overwrite past records to hide failed handoffs or undetermined intervals.

If a handoff lacks sufficient evidence, record the gap and handling decision. Never backfill gaps with post-incident guesses at names or times.

### 8.3. Copies and parent/child relationships

Bit-for-bit copies keep identical content digests yet carry separate artifact/storage references and handling histories. Redacted or analyzed outputs with changed bytes need lineage to inputs.

Never deduplicate away all provenance just because two items share a digest. They may have been collected from two locations or timestamps, and origin/location itself informs incident scope.

## 9. Timelines and source trustworthiness

### 9.1. Preserving multiple meaningful timestamps

| Timestamp | Meaning |
|---|---|
| Event time | Time the source asserts the event occurred |
| Observed/ingest time | Time an intake component saw the record |
| Acquisition interval | Time span over which artifact collection ran |
| Analysis time | Time transformations or analyses ran |
| Custody/action time | Time evidence was managed, shared, or handled |

Preserve timezones, clock offsets, and uncertainty bounds. Normalizing to UTC provides uniform representation without fixing source clocks.

For instance, two events one second apart from a source with unknown skew larger than one second lack sufficient basis for definitive timestamp-only ordering. Link workflows, revisions, scoped sequences, or other sources as needed.

Live acquisitions also span start/end intervals. Never depict memory captures or multi-source exports as atomic system-wide snapshots unless mechanisms guarantee atomicity.

### 9.2. Keeping raw source data when adding interpretations

Derived copies can store normalized timestamps, offset estimates, or annotations. Preserve source values and mapping methods—never silently alter original events to fit hypotheses.

Log both collector actions and response tools that leave traces on sources. That helps analysts separate investigative/containment footprints from activity under investigation.

### 9.3. Compromised sources or multiple copies of one source

Logs from suspected compromised hosts require evaluation alongside provenance and collection conditions. Post-collection hashes do not make internal claims automatically true.

Logs shipped by one agent to two stores remain the same initial observation. Never count them as two independent confirmations when lineage traces to one source.

Independent sources—like control-plane audits, identity providers, or gateway logs—can add context within scope and permissions. Record and analyze cross-source conflicts rather than discarding inconvenient evidence.

## 10. Ingestion pipelines must tolerate errors and incomplete data

### 10.1. Lifecycle of a collection job

```mermaid
flowchart LR
    P[Plan and collection rights] --> J[Collection job]
    J --> S[Protected intake staging]
    S --> V[Verify size, scope, and fixity]
    V --> R[Register artifact and manifest]
    R --> W[Working copies and analysis]
    W --> C[Conclusions with evidence and bounds]
```

Milestones need real states and resume/reconciliation capability. Never mark jobs complete merely for receiving an export filename or empty object.

Distinguish transfer completion, part completion, scoped export completion, and byte integrity. A valid hash on a truncated file does not turn it into a complete export.

### 10.2. Pagination, permissions, and dynamic sources

APIs may cap pages, timeframes, row counts, or per-resource permissions. Collectors must save query parameters, page/part progress, errors, and source limits. Never treat the first non-empty page as the entire result.

Without consistent source snapshots, collection plans and manifests must disclose that limit. Retries or pagination over mutating data can drop or duplicate records; require source-supported mechanisms or defined reconciliation methods.

Empty results can stem from zero matching data, wrong selectors, restricted permissions, or source errors. Contracts must distinguish these before concluding.

### 10.3. Retries and partial results

Every collection job needs operation references, scopes, and retry policies. Never merge parts from acquisitions having differing windows or snapshots without explicit documentation.

When partial data is retrieved, preserve it with status `PARTIAL` and explicit limits. Valuable data need not be discarded, yet never marked complete.

Single-source errors must alert and notify owners; intact authorized sources should not stall just because whole-plan results remain pending. Collection-plan closure criteria must list complete items, missing items, and decisions accepting bounds.

### 10.4. When evidence or manifest stores fail

Profiles need behaviors for disk exhaustion, lost write rights, key errors, disconnects, or manifest-registration failures. Fallback intake staging/journals still require identities, data protection, size caps, and reconciliation.

Never dump raw evidence into error logs, emails, or public buckets to work around storage outages. Never claim preservation if data sits solely in volatile memory or uncontracted temp folders.

## 11. Analysis, derived artifacts, and reporting

### 11.1. Analyzing working copies with lineage

Analyses should state input Evidence IDs/versions, tool/parser versions, query or method references, meaningful parameters, runtimes, and output artifacts. Authorized reviewers need capability to re-verify how results were derived under proper conditions.

Not all analyses reproduce bit-for-bit due to non-deterministic tools or sources. Document those conditions; never promise absolute reproducibility when designs do not supply it.

Normalization, extraction, redaction, and decompression yield derived artifacts. Keep input/output links and digests without overwriting initially preserved items.

### 11.2. Screenshots and summaries play separate roles

Screenshots help illustrate UI state, filters, or operator context. Yet they may omit timezones, pagination, hidden records, or source details. Save structured sources and context when goals require re-verifying those details.

Summary charts or verdict labels are analysis outputs, not replacements for inputs. Conclusions should point to Evidence IDs, relevant slices, and methods alongside bounds.

If parsers or mappings had bugs, produce versioned/lineaged corrections. Never alter numbers in reports without rationale and update histories.

### 11.3. Reports must separate observed facts from unknowns

A finding might state:

```yaml
findingId: finding-demo-18
statement: Export creation was confirmed for the scoped workflow
supportedBy:
  - evidenceId: evidence-demo-731
    locatorRef: event-locator-demo-81
  - evidenceId: evidence-demo-732
    locatorRef: object-version-locator-demo-22
limitations:
  - Complete recipient-side download was not established
  - One relevant source had a documented collection gap
analysisMethodRef: export-timeline-analysis-demo-v2
reviewState: REVIEWED
```

This example does not claim external parties read all data merely because an export was created. Locators must suffice to locate slices under authorization without embedding secrets or uncontrolled evidence URLs.

When finding no traces, state "not found within collected sources/windows" alongside coverage. That differs from universal claims of "never happened."

## 12. Access permissions, sharing, retention, and long-term readability

### 12.1. Evidence can be more sensitive than routine logs

Memory, forensic artifacts, or incident exports may carry credentials, personal data, and details beyond summaries. When genuinely required within scope and authority, protect them proportionally; never wipe needed originals just to fit low-privilege dashboards.

Working or shared copies can undergo purpose-built redaction/minimization while preserving lineage and separate permissions. Secrets must never repeat in pipeline logs, tickets, or routine reports.

Suspicious samples need appropriate isolation zones. Never automatically render, execute, extract, or submit to external analysis tools using production rights/tools merely because items carry the label "evidence."

### 12.2. Separating permissions by duty and case

Separate collectors, custodians, analysts, reviewers, and personnel authorized to share/destroy. Case access does not automatically permit reading every tenant or every data type inside huge artifacts.

UIs, APIs, object storage, archives, exports, and copies all need appropriate access enforcement. Knowing an Evidence ID or path grants no access; links functioning like bearer credentials require matching controls.

Storage and transit need appropriate protection alongside key management and decryption rights. Encryption does not substitute for scope checks and access audits.

### 12.3. Sharing requires controlled packages and receipts

Each share requires purpose, recipient, authority, item/version manifest, redaction level, transport method, and delivery receipts per contract. Never merely send a link and treat custody obligations as fulfilled.

If third-party data or external services are involved, profiles must define permitted conditions and minimized data. Sharing can limit deletion/recall of copies, so track scope rather than promising to erase every piece of knowledge recipients accessed.

### 12.4. Retention and archives must stay usable

Retain per case, purpose, and applicable obligations. Closing an incident to restore service does not permit immediate destruction of all evidence. Conversely, an incident label also does not permit indefinite retention of everything.

Legal/investigative holds require scope, decision makers, review dates, and release criteria. Upon expiration or hold release, process online copies, archives, exports, and backups across published scopes with proper records.

[NIST IR 8387](https://nvlpubs.nist.gov/nistpubs/ir/2022/NIST.IR.8387.pdf) notes long-term preservation issues such as formats, media, and key accessibility when encrypted. Profiles should test restores, old schemas/formats, key versions, and storage migrations rather than merely checking files still exist.

When migrating or re-encrypting containers, verify artifact layers against manifests and store history. Never conclude integrity loss solely because new container digests differ from old ones if transformations were defined and inner bytes verify.

## 13. Sample verifiable security requirements

| ID | Requirement | Risk and evidence |
|---|---|---|
| EVID-01 | Every incident profile has a collection plan tying questions, sources, assets, scopes, rights, and owners | R1, R2; threat/incident-to-source map and scope approvals |
| EVID-02 | Prioritize volatile sources and coordinate containment/restores; log collection footprints | R1, R7; workload lifecycle, outage, and operation-log drills |
| EVID-03 | Collectors use trusted identity/scope sources; never collect wrong tenants, instances, or versions | R2, R4; spoofed metadata, versioned objects, and recycled hostnames/PIDs |
| EVID-04 | Artifacts carry manifests detailing provenance, methods, intervals, formats, sizes, limitations, and per-source outcomes | R2, R4; schemas, pagination, partial exports, and reconciliation |
| EVID-05 | Fixity binds to exact representations/milestones; digests and manifests are protected; mismatches are never auto-overwritten | R3; tampering, wrong container layers, copies, and verification failures |
| EVID-06 | Custody and related operations preserve identities, timestamps, purposes, artifacts/versions, and receipts | R4; handoffs, reads/processing, retries, and missing acknowledgments |
| EVID-07 | Source/acquisition/ingest times and uncertainty are retained; timelines avoid assuming global ordering without evidence | R5; clock skew, delays, and conflicting events |
| EVID-08 | Analyses/redactions preserve lineage, tool/query versions, and output references without overwriting preserved originals | R3, R7; transformations, parser fixes, and result re-verification |
| EVID-09 | Evidence, samples, keys, and sensitive data enforce authorization/handling per case, tenant, and duty | R6; IAM, direct UI/API/storage checks, and copies |
| EVID-10 | Sharing/exports have scope, authority, manifests, transport methods, and receipts; reports contain only permitted data | R4, R6; redactions, recipient scopes, and package verification |
| EVID-11 | Retention/holds, archival, migrations, and destruction are governed; retained data stays readable, decryptable, and verifiable | R1, R8; restores, legacy keys/schemas, and retention expiry |
| EVID-12 | Ingestion/store/manifest failures emit explicit states and escalations without turning missing data into safe conclusions | R1, R2, R8; dependency outages, truncated files, and end-to-end drills |

Example specification for an evidence export:

```yaml
id: EVID-04
asset: incident-source-export
trigger: A scoped source export is collected
requiredBehavior:
  - Bind the artifact to the case, source, scope and collection method
  - Track every expected page or part under the source contract
  - Preserve collection interval, limitations and source outcome
  - Verify size and fixity against the defined representation
forbiddenBehavior:
  - Claim complete collection from job acceptance alone
  - Convert timeout or truncated output into no-activity evidence
measurement:
  registeredArtifactsMissingRequiredManifestFields: 0
  completeClaimsWithUnresolvedRequiredParts: 0
evidence:
  - Pagination and interrupted-transfer test
  - Manifest and artifact verification report
owner: incident-response-platform
```

Metrics mean something only when source contracts, expected parts, and verification points are defined. A matching digest does not replace completeness checks; populated fields do not prove methods or contexts were accurate.

## 14. Evidence testing and drill matrix

These are test design criteria, not QA results of a specific implementation. Use synthetic events, artifacts, and accounts in authorized environments.

| Scenario | Expected outcome |
|---|---|
| Incident needs multiple sources with distinct collection permissions | Collection plan sets accurate scopes, statuses, and per-source owners |
| Sources nearing retention expiry or workloads terminating | Prioritizes/coordinates preservation per profile; documents missing items if uncaptured |
| Client/operator asserts out-of-scope tenant/asset | Refuses collecting or reading beyond scope |
| Hostnames, PIDs, or object names get recycled | Binds to exact instances/versions without cross-wiring |
| Export job accepted yet artifact absent | Not marked collected/complete |
| Paginated, row-capped, or part-failing sources | No silent drops or false complete flags |
| Truncated transfer still produces valid hash | Completeness checks catch truncation rather than treating valid hashes as complete |
| Source errors, restricted permissions, or empty queries | Distinguishes states rather than inferring zero events from errors |
| Bytes altered or manifest/digest tampering attempted | Controls block/detect per permission model without updating expected values |
| Compression/encryption/transcoding creates new representation | Preserves layers/lineage and digests matching exact representations |
| Collection retries or lost handoff receipts | Avoids mixing arbitrary scopes/parts; custody keeps accurate state |
| Two items with identical bytes from different sources | Retains provenance per capture instead of deduplicating away scope |
| Clock skew, mixed timezones, or ingestion lag | Preserves source values and uncertainty; timelines avoid asserting wrong order |
| Suspected compromised source or conflicting sources | Notes limitations, reviews reconciliation, rather than dropping inconvenient evidence |
| Collectors or containment create new footprints on sources | Logs actions to separate them from incident data |
| Normalization, redaction, or parser updates | Emits derived copies with input/output/tool versions without altering preserved originals |
| Reviewer wants to re-verify a finding | Finds evidence locators, methods, and documented limits |
| Evidence contains canary secrets/PII or suspicious samples | Never leaks via logs/tickets/previews or unauthorized channels |
| Outsider to case/tenant calls UI, API, or object links | Blocked from bypassing authorization via IDs or direct paths |
| Shared export missing files, wrong version, or unreceipted | Not reported as complete handoff outside contract |
| Archive restores or legacy keys/schemas needed again | Readable, decryptable, and verifiable per profile |
| Retention expires, holds active, or incident closes | Processed per real decisions/scopes without mechanical deletion or infinite hoarding |
| Evidence store, manifest store, or collector fails | Explicit states, fallback staging/escalation per profile without dumping raw data to logs |

Acceptance evidence must cover artifacts, manifests, protected expected digests, custody/access records, analysis results, and source behaviors. Never verify solely by seeing a UI badge labeled `VERIFIED`.

Drills should pick realistic questions, generate ground-truth data, acquire across stages, and task someone else with re-verifying conclusions. That uncovers missing permissions, omitted metadata, parser bugs, or unusable archives ahead of real incidents.

When setting time targets, state start points, conditions, and source types. Retrieving a pre-built log export in minutes does not prove all volatile data can be captured in the same timeframe.

## 15. Governing evidence across development and incident lifecycles

Evidence readiness must be designed upfront: log/audit schemas, source inventories, collector permissions, retention, export APIs, stores, keys, and re-verification tools. A system failing to emit required records originally cannot restore them merely by opening an incident post-facto.

Changes to schemas, providers, timezones, query interfaces, or workload lifecycles must trigger impact reviews on collection profiles and analyses. Versioned methods and parsers explain why identical sources yield different outputs when tools evolve.

Closing investigations must summarize available sources, missing parts, findings, supporting evidence, confidence, response decisions, and remaining actions. Services coming back online do not establish root cause or evidence completeness.

Common specification mistakes:

- **"Lots of logs means complete evidence."** Does not prove scope, sources, metadata, or retrievability.
- **"Matching hash means contents are true."** Confuses post-collection integrity with source accuracy and completeness.
- **"Export job succeeded means collection finished."** Ignores parts, pagination, transfer, and artifact checks.
- **"Sorting by UTC reveals order."** Ignores clock skew, capture spans, and cross-source relationships.
- **"Just keep one screenshot or report."** Lacks inputs and methods to re-verify key claims.
- **"Same hash needs only one record."** Erases provenance across distinct locations and captures.
- **"During incidents everyone sees everything."** Expands data and secrets beyond investigative scope.
- **"Closing a case deletes evidence or keeps it forever."** Lacks retention/holds and proper lifecycle decisions.

A solid incident evidence requirement connects investigative questions to sources, collection methods, artifacts, handling histories, and explicitly bounded conclusions. Evidence must stay protected and reusable, while unknowns stay clearly marked so responders never mistake missing data for certainty.
