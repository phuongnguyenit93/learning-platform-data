# Audit record integrity

## 1. Goal: verifiable evidence, not merely logs

Audit record integrity is the property protecting and verifying audit records against unauthorized modification, insertion, replacement, or deletion within a defined scope. The goal is enabling reliance on traces to reconstruct and evaluate activity while knowing when evidence is no longer sufficiently trustworthy.

A table named `audit_log`, a checksum, or a dashboard does not create this property on its own. You must specify who may write, who may alter, what is protected, how discrepancies are detected, and what residual limits remain.

In the **Logging and Auditing** chapter, requirements must connect risks to concrete behaviors:

- Which source emits records and how are they accepted?
- What content is protected, in what byte or structural form?
- Can missing mid-sequence records, tail truncation, or replays be detected?
- Who manages stores, keys, and verification tools?
- When writing or verification fails, what must business operations do?
- Is exported evidence sufficient for authorized independent verification?

This lesson uses a multi-tenant online learning platform as an example, auditing privilege changes, data exports, grade edits, and privileged operations. Codes, thresholds, and durations are illustrative choices, not mandatory standards for every organization.

## 2. Distinguishing properties that are often conflated

| Property | Question to answer | Limit to remember |
|---|---|---|
| Content integrity | Was the record altered compared to the protected object? | Unaltered content can still be false info emitted by the source |
| Provenance | Is there sufficient basis binding the record to an accepted source? | A compromised source can generate forged records valid under auth checks |
| In-scope completeness | Were mandatory events recorded and retained completely? | A set of validly signed records does not prove uncreated events are not missing |
| Ordering | Can before/after relationships be determined within the defined domain? | Timestamps do not create global ordering across multiple machines |
| Availability | Can records be retrieved and verified during investigations? | Valid signatures still hinder verification if public keys, manifests, or tools are lost |
| Accountability | Can actions be linked to trusted subjects and contexts? | Shared accounts or keys weaken attribution |
| Non-repudiation for specific goals | Is evidence strong enough for the action and parties involved? | Service signatures do not prove an individual understood and accepted the action |

NIST SP 800-53 Rev. 5, control AU-9, focuses on protecting audit information and audit tools from unauthorized access, modification, and deletion, plus alerting when such actions are detected. This forms a basis for writing requirements covering both data and management mechanisms, not solely a hash column. [NIST SP 800-53 Rev. 5: AU-9](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf)

Do not use "tamper-proof" as an absolute guarantee. Clearly state which privilege groups are resisted and which discrepancies can be detected while trust assumptions hold.

## 3. Threat model and trust boundaries

### 3.1. Actions to evaluate

| Risk ID | Scenario | Requirement direction |
|---|---|---|
| R-AI-01 | App account alters or deletes audits to conceal privilege changes | Restricted append permissions; separate edit, delete, and store admin rights |
| R-AI-02 | Store admin alters content and recomputes adjacent checksums | Trust anchor or independently protected evidence |
| R-AI-03 | Records lost, skipped, or tail-truncated | Sequences, checkpoints, source monitoring, and mandatory event reconciliation |
| R-AI-04 | Queue replays or source sends same ID with differing content | Idempotency, conflict detection, and zero silent overwrites |
| R-AI-05 | Input data forges fake records via newlines or parser differences | Controlled schemas, framing, encoding, and representation rules |
| R-AI-06 | Collector alters content before sealing | Define exact start of guarantee; protect sources or disclose limits |
| R-AI-07 | Signing keys used without authorization or verifier configs altered | Controlled key management, signing rights, and verification policies |
| R-AI-08 | Auditing halts while business ops report full evidence | Operation-type failure behavior, durable queues, and coverage-loss alerts |
| R-AI-09 | Exports, redactions, or restores break verifiability | Preserve links to originals, manifests, and trusted metadata |
| R-AI-10 | Sensitive data held immutable too long or leaked during verification | Minimize before sealing; read rights and purpose-bound lifecycles |

### 3.2. Where do guarantees start?

If the collector signs content after receipt, that signature proves what content the collector accepted under defined conditions. It does not prove content was unaltered inside the application before reaching the collector.

If the source signs before sending, protect keys and write paths at the source. A compromised application can still use valid signing privileges to emit false events or omit events. Integrity mechanisms do not prove truthfulness of all business activities.

Specifications must document start points, end points, and privilege domains that could be compromised together. A checkpoint sitting under the same account able to edit all data may not be independent against that account.

### 3.3. Layered protection

```mermaid
flowchart LR
    B[Business operation] --> S[Build minimal audit at source]
    S --> Q[Protected durable outbox or buffer]
    Q --> C[Verify source, schema, and anti-replay]
    C --> A[(Write-controlled original store)]
    A --> P[Seal and checkpoint per profile]
    P --> T[(Independent trust anchor)]
    A --> I[Derived query index]
    A --> V[Verification tool]
    T --> V
    V --> E[Evidence and discrepancy alerts]
```

This diagram does not force every system onto one technology. For each arrow, define the protected object, identity, permissions, failure behavior, and evidence level.

Search indexes can be rebuilt from originals if design supports it. A line missing from a dashboard does not determine whether it was deleted from originals, failed indexing, or got filtered out; verification procedures must distinguish these.

## 4. Specifying records and protected representations

### 4.1. Required fields must bind to meaning

An audit profile may require:

- Event ID, source, and sequence domain or epoch.
- Event time and receipt time, with time quality.
- Verified subject or identity state, action, and resource scope.
- Tenant, outcome, and finite privacy-appropriate reason codes.
- Schema version, policy version, and needed correlation references.
- Linking info, integrity verification, or sealing per profile.

Never extract identities from bodies or unverified claims and record them as certain actors. Never let a free-form message holding untrusted data serve as the entire audit record.

### 4.2. Business payload example

```json
{
  "schema_version": "audit-event-v3",
  "event_id": "event-test-801",
  "source_id": "permission-service-test",
  "source_epoch": "epoch-test-04",
  "source_sequence": 185,
  "occurred_at": "2026-11-27T03:00:00Z",
  "actor_ref": "admin-test-17",
  "principal_state": "AUTHENTICATED",
  "tenant_ref": "tenant-test-a",
  "action": "role.assignment.changed",
  "resource_ref": "membership-test-42",
  "outcome": "COMMITTED",
  "policy_version": "role-policy-v4",
  "correlation_id": "corr-test-012"
}
```

This is a synthetic fixture, not a complete cryptographic envelope. `COMMITTED` is logged only with matching transactional basis; a received request does not prove the change succeeded.

`source_sequence` needs a clear ordering domain. Never compare sequences across two independent producers as a global order. After restarts or source changes, epochs and links to prior state must be managed rather than resetting to a fresh chain and hiding gaps.

### 4.3. Specifying exactly what content is verified

Two common design directions exist: protecting exact framed bytes or protecting a canonical representation per profile. Whichever is chosen, document encoding, data types, covered fields, and invalid-data handling.

For canonical JSON, resolve key ordering, whitespace, Unicode, number formatting, nulls, and duplicate keys via an accepted mechanism. Never let the signer read one `actor` while the reader sees another because parsers handle duplicate keys differently.

Collectors may add `received_at` or ingestion-source metadata, yet must separate source-authenticated portions from appended portions. Never present the entire envelope as source-signed if fields were added afterward.

If retaining sealed originals alongside normalized copies for search, keep verifiable links between them. Never sign one representation, silently re-serialize into differing content, and still claim the signature covers the displayed version.

### 4.4. Preventing injection and structural spoofing

Schemas must bound types, lengths, optional fields, and nesting structures. Strings with newlines must be handled as data by serializers and framing without forging extra audit events.

Never use string-concatenated text logs to represent critical multi-field events. Even when backends use JSON, display UIs and exports must treat content as data without executing unintended HTML or formulas.

## 5. Storage controls and limits of cryptographic mechanisms

### 5.1. Append-only and WORM must name resisted privilege groups

Append permissions let app accounts add records without modifying history. Yet database admins, cloud accounts, or retention tools may hold stronger rights unless design separates them.

For immutable or WORM mechanisms, specify protection duration, configuration mode, privileges able to override it, and effects of lifecycle changes, account deletion, key destruction, or restores. A product's "immutable" label does not prove no admin can touch it.

OWASP recommends tamper detection, appropriate read-only and restricted storage, and monitoring log access. This supports designs combining modification prevention with tamper detection rather than relying on one layer. [OWASP: Logging Cheat Sheet, Protection](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#protection)

### 5.2. Checksums, MACs, and signatures answer different questions

| Mechanism | Can help with | What must not be inferred |
|---|---|---|
| Record hash | Compare against reference digest to detect differing content | If both data and digest are altered, no independent trust source exists |
| Secret-key MAC | Verify integrity and origin among key-holding parties | Any key holder can forge MACs, so cannot attribute uniquely |
| Digital signature | Verify via public key under chosen trust model | Does not prove completeness, accurate time, or human action actually occurred |
| Hash chain | Exposes altered or dropped records within anchored bounds | Does not prevent tail truncation or full chain recomputation without independent anchors |
| Immutable store | Restricts modifications within protected bounds | Does not ensure input data was truthful or complete prior to writing |

Standard encryption protects confidentiality, not automatically every integrity property audits need. If using authenticated encryption, specify covered objects, key management, and practical verification. Never invent custom cryptographic algorithms for log formats.

RFC 5848 exemplifies a standard for signed syslog, separating goals like source authentication, integrity, replay resistance, sequencing, and missing-message detection. This property breakdown helps when writing requirements even if projects do not deploy syslog-sign. [RFC 5848: Signed Syslog Messages](https://www.rfc-editor.org/pdfrfc/rfc5848.txt.pdf)

### 5.3. Hash chains require anchors and liveness checks

An illustrative model may link records within the same stream:

```text
h_i = H(domain || stream_id || epoch || sequence_i || payload_i || h_previous)
```

This is a conceptual sketch, not a complete implementation formula. Use unambiguous framing or canonicalization, approved algorithm profiles, and authenticated anchors.

If an admin modifies payloads and recomputes the entire chain, an unanchored hash chain still self-validates. If they delete the tail, the remaining prefix also validates internally.

Therefore, checkpoints containing scope, counts, final sequence, and corresponding commitments must be protected outside data-editable domains. Simultaneously monitor silent sources, missing checkpoints, or missing events in business reconciliation.

Checkpoints prove only the scope they cover under stated assumptions. They cannot prove an action skipped by the emitter ever appeared in the chain.

## 6. Durable recording, anti-replay, and missing-data detection

### 6.1. Audits must reflect accurate business outcomes

An action may have receipt, execution-attempt, commit, or failure events. Never reuse the same "permissions changed" event for both clicking a button and actual transaction completion.

If business data and outboxes share a suitable transaction boundary, committing them together reduces the risk of business success lacking durable audit intent. However, external calls or multiple independent systems need separate state models and reconciliation; an outbox does not make every side effect atomic.

If denied attempts or rolled-back transactions must also be logged, design suitable evidence storage. An event inside the rolled-back transaction itself will not survive merely because code called a log function beforehand.

### 6.2. Behavior when auditing is unavailable

| Scenario type | Behavior that may be specified |
|---|---|
| Privileged action requiring durable audit | Complete only when audit or outbox writes properly; otherwise deny per contract |
| Central destination briefly down while source retains valid buffer | Write durably into protected, bounded buffer and track latency |
| Buffer full or protection guarantees lost | Never spill temporarily to broad-permission locations; apply defined business behavior and alerts |
| Signature or checkpoint unverified | Hold unverified status in appropriate area; never present as valid |
| Schema-invalid or failed verification data | Exclude from verified evidence set; emit minimal error-handling signals |

Do not halt every request by default merely because routine diagnostic logs drop. Nor continue privileged actions lacking mandatory evidence by default. Classify requirements by impact and audit type.

### 6.3. ACKs must carry unambiguous meaning

Distinguish "received over network," "durably written," "source verified," "sealed," and "indexed." An in-memory ACK does not prove crash survival.

Sources clear buffers only under contract-permitted conditions. If ACKs drop, sources may retransmit; collectors must handle safely rather than demanding unproven exactly-once network semantics.

Recoverability must encompass ACKed data, keys, manifests, and ordering metadata. If those components cannot recover together, never report audits intact simply because payload files survived.

### 6.4. Idempotency and content conflicts

Use keys like `source_id + source_epoch + event_id` within a defined domain. Receiving the same key with identical protected content handles as a retry per contract without creating duplicate business actions.

If the same key arrives with differing content, detect it as a conflict. Never upsert to overwrite the old record and keep a falsely clean history.

Duplicate checks and state persistence must withstand concurrent consumers. Retain needed receipt evidence without losing originals or misleading readers into thinking one action happened multiple times.

### 6.5. Sequences and mandatory event reconciliation

Sequence gaps may stem from lost data, delayed events, or sequence-issuance rules. Define wait windows, semantics for numbers issued to rolled-back transactions, and when missing-data alerts trigger.

Sorting by timestamp cannot replace this check. Two events from two machines may have indeterminate ordering within clock skew; audits must keep provenance, receipt times, and correlation links rather than constructing a false certain timeline.

Reconciling against outboxes, transaction sets, or trusted control sources detects uncreated or undelivered audits. Reconciliation value still depends on the trust model: if one privilege edits both sides, agreement yields no independent proof against that privilege.

Regular heartbeats or checkpoints detect silent sources, yet a live source can still omit one action type. Combine pipeline health with coverage checks for mandatory events.

## 7. Key management and verification workflows

### 7.1. Separation of duties and permissions

| Example role | Needed permissions | Core limits |
|---|---|---|
| Business source | Build audits per schema, send under granted identity | Cannot alter or delete central history |
| Collector | Ingest, verify, and write to granted regions | Cannot single-handedly manage all keys, checkpoints, and retention |
| Store admin | Operate storage within approved scope | No silent path to recompute all independent evidence |
| Key custodian | Manage usage rights, rotations, and trust status | Cannot modify payloads or read all audits by default |
| Verifier | Read evidence and trusted metadata per permission | Needs no private signing keys to verify public signatures |
| Investigator or auditor | Query and export granted scope | Cannot edit originals or suppress failed verification statuses |

Role separation must be enforced across infrastructure, IAM, APIs, and tooling. An org chart is insufficient if one account controls store, keys, verifier, and checkpoints.

### 7.2. Key lifecycle impacts history

Specify accepted algorithms and profiles, signing or MAC identities, key storage locations, key-service call rights, and version metadata. Never trust arbitrary algorithms or key-fetch URLs declared by records themselves.

Signing keys must not enter logs, manifests, or exports. Hardware/service-bound non-exportable keys help, yet anyone permitted to invoke signing can still sign false data if unconstrained.

Rotations must not break verifying older records. Retain needed trust metadata and public keys, alongside policies for retired or suspected-compromised keys. With MACs, verifiers need shared secrets, so account for forgery risks by key holders.

During key incidents, never use record-supplied timestamps to prove records predated the compromise. Consult checkpoints, time sources, or independent evidence in the trust model. Distinguish mathematically matching signatures from keys remaining trusted for that scope.

### 7.3. Verification states must reflect limitations

| Example status | Meaning |
|---|---|
| `VERIFIED` | Required checks passed within stated scope, profile, and trust anchors |
| `INVALID` | Mismatching evidence found, such as altered content, bad signature, or broken links |
| `INCOMPLETE` | Expected components or data intervals missing per scope evidence |
| `UNVERIFIABLE` | Insufficient keys, checkpoints, profiles, or trust conditions to conclude |

`VERIFIED` does not mean the source always told the truth or every business event was logged. Results must include source domain, epoch, sequence range, checkpoints, verifier version, and checks performed.

Never treat missing keys as invalid signatures, nor missing evidence as valid by default. Users must see unverified scopes rather than one green badge for the entire store.

### 7.4. Pseudocode for verifying an audit segment

```text
function verifyAuditSegment(segment, trustedPolicy):
    requireSupportedFormatAndLimits(segment)
    profile = trustedPolicy.resolveApprovedProfile(segment.profileRef)
    trust = trustedPolicy.resolveSourceAndKey(segment.sourceRef, segment.keyRef)

    if profile is unavailable or trust is insufficient:
        return UNVERIFIABLE with explicit scope

    original = readProtectedOriginalBytes(segment)
    if not verifyIntegrityAndOrigin(original, segment.proof, profile, trust):
        return INVALID with safe reason

    if not verifyLinksEpochAndSequence(segment, profile):
        return INVALID or INCOMPLETE under defined rule

    checkpoint = loadAuthenticatedIndependentCheckpoint(segment.scope)
    if checkpoint is unavailable when required:
        return UNVERIFIABLE with explicit scope

    if not verifyExpectedRangeAndCommitment(segment, checkpoint):
        return INVALID or INCOMPLETE under defined rule

    return VERIFIED with scope, checkpoint and verifier version
```

This is a requirement sketch, not a complete cryptographic algorithm. Statuses must stem from concrete causes rather than picking a value to keep dashboards error-free.

A verifier must run off evidence and permitted metadata rather than trusting an `is_valid` column stored by the same data store. Verifier tools and policies also require change management, testing, and tamper protection.

## 8. Requirements set with acceptance criteria

| ID | Sample requirement statement | Acceptance criteria and evidence |
|---|---|---|
| REQ-AI-01 | Each action group must have mandatory events, outcome semantics, sources, and defined integrity bounds. | Reconcile business actions with audits; never use receipt events as commit proof. |
| REQ-AI-02 | Records must obey schemas and accepted encoding/canonicalization profiles, including untrusted data. | Test Unicode, newlines, numbers, duplicate keys, and nesting; source, verifier, and viewer agree on meaning. |
| REQ-AI-03 | App identities must not alter, delete, or change protection policies on history; stronger rights need explicit scope. | Test append, update, delete, lifecycle edits, admin rights, and key states across identity matrix. |
| REQ-AI-04 | Integrity evidence must link to trust anchors not co-editable within the chosen threat model. | Alter data plus local digests, recompute chains, or edit manifests; verifier detects mismatch against protected anchor. |
| REQ-AI-05 | Identical idempotency keys with differing content must trigger conflict rather than overwriting prior receipts. | Replay same and altered payloads, including concurrent consumers; outcomes accurate per case. |
| REQ-AI-06 | Pipelines must detect gaps, tail truncation, and halted sources within defined scopes and windows. | Drop mid-chain records, delete tails, and block sources; never report complete simply because remainder self-validates. |
| REQ-AI-07 | Selected privileged actions must have durable audits or outboxes per contract before completion. | Inject commit errors, crashes, lost ACKs, and central outages; never report audited success when unmet. |
| REQ-AI-08 | Keys, profiles, and verifiers must have version, permission, and trust-history management; self-declared parameters never skip checks. | Test unknown keys, disallowed algorithms, rotated keys, and missing metadata; verification statuses accurate. |
| REQ-AI-09 | Verification outcomes must separate VERIFIED, INVALID, INCOMPLETE, and UNVERIFIABLE with explicit scope. | Matching fixtures per state; UIs, exports, and alerts never flip missing evidence to valid. |
| REQ-AI-10 | Originals must retain links to indexes, redactions, or exports; derived copies never pose as signed originals. | Alter display copies; verify exact objects and transformation metadata without falsely validating signatures. |
| REQ-AI-11 | Retention, valid corrections, holds, and restores must carry rules preserving evidence meaning. | Expiration, correction appends, and restores; never hide unauthorized gaps or revive stale privileges/configs. |
| REQ-AI-12 | Access and changes to audit mechanisms must be controlled, logged, and alerted via paths with appropriate independence. | Test store, key, verifier, and export admins; cannot alter both data and monitoring trails outside accepted scope. |
| REQ-AI-13 | Sealed data must be purpose-minimized, excluding credentials or unnecessary payloads. | Fixtures with tokens, passwords, and personal data never enter originals or copies outside profile. |

Statements like "append-only," "signed," or "backed up" must become test cases based on real permissions and boundaries. Feature names do not replace evidence.

## 9. Measuring detection and verifiability

### 9.1. Separating observation milestones

```text
t_event    = event timestamp per defined source
 t_durable = timestamp when audit or outbox meets durability conditions
 t_sealed  = timestamp when scope is sealed per profile
 t_anchor  = timestamp when checkpoint is protected at trust anchor
 t_verify  = timestamp when verification completes or discrepancy is detected
```

Milestones need provenance and time quality. Never infer absolute ordering across independent sources from timestamps alone, and never hide queue wait times when measuring verification latency.

### 9.2. Illustrative thresholds must bind to threat models

Under documented reference load and environment, a profile might require:

- Checkpoints for active streams anchored at most every 60 seconds.
- Gap alerts after a 30-second late-event wait window per source rules.
- Online verification of newly received segments at p95 ≤ 5 seconds once required evidence is ready.
- Periodic audits detecting discrepancies across scanned scopes within 15 minutes per schedule.

Numbers are examples. If modification risk in unanchored intervals is unacceptable, anchor or protect sooner; never treat illustrative thresholds as universal guarantees.

Measure the mutable window prior to sealing or anchoring. Events indexed yet lacking required protection milestones must not share the same trust badge as fully verified segments.

### 9.3. Coverage and liveness

Reports should state active sources, mandatory events, verified sequence ranges, latest checkpoints, overdue sources, and evidence-deficient intervals. Total audit line counts do not prove business coverage.

When sources stop, distinguish controlled shutdowns from abnormal losses. Arriving heartbeats do not prove all event types emit accurately; reconcile within required scope.

Never report "no tampering detected" as "confirmed untampered" when verifiers are stopped, keys missing, or only partial data was checked.

## 10. Testing integrity with deliberate alterations

### 10.1. Using test copies and controlled trust anchors

Fixtures must cover multiple sources, epochs, sequences, Unicode records, untrusted content, sealed segments, independent checkpoints, and test key versions.

All tampering, deletions, or corruption tests must run on test data or authorized copies. Never destroy the sole real audit copy serving as actual evidence to test a requirement.

Expected values must be determined independently of the verifier output under test. If fixtures, digests, and `is_valid` columns regenerate together from altered data, tests easily self-validate wrong outcomes.

### 10.2. Test case matrix

| Test case | Setup or action | Expected outcome |
|---|---|---|
| TC-AI-01 | Flip one byte in protected payload | Verification detects integrity failure; rejects as valid original |
| TC-AI-02 | Alter meaningful actor, tenant, action, or outcome | Protected fields cannot change undetected |
| TC-AI-03 | Alter data alongside local checksum or recompute hash chain | Independent anchor detects discrepancy within anchored scope |
| TC-AI-04 | Delete one record mid-expected segment | Detects gap or broken link; reports affected scope |
| TC-AI-05 | Delete tail already covered by trusted checkpoint | Detects shortfall against anchored scope and final sequence |
| TC-AI-06 | Block source or prevent new checkpoints arriving | Reports liveness loss or missing evidence; never treats silence as complete |
| TC-AI-07 | Resend same event ID and identical content | Handles retry per contract; creates no duplicate business action |
| TC-AI-08 | Same event ID with differing content, including concurrent sends | Detects conflict; never upserts over history |
| TC-AI-09 | Late, out-of-order events, or restart with new epoch | Handles ordering domains, wait windows, and cross-epoch links accurately |
| TC-AI-10 | JSON with duplicate keys, newlines, numbers, or boundary Unicode | Source, verifier, and viewer never diverge; invalid profiles handled explicitly |
| TC-AI-11 | Crashes pre-/post-commit, lost ACKs, or central disconnect | Confirmed-durable records survive per assumptions; retries and business audits accurate |
| TC-AI-12 | Use app or admin accounts to attempt editing, deleting, or shortening retention | Blocked per defined role groups; escalated privileges detected and mitigated |
| TC-AI-13 | Rotate keys then verify historical data | Uses accurate trust metadata; verification preserved across retired signing keys |
| TC-AI-14 | Missing keys, unknown algorithms, unknown profiles, or suspected-compromised keys | Never defaults to valid; status and scope follow verification policy |
| TC-AI-15 | Partial export or redacted copy creation | Derived copy never poses as signed original; manifest and evidence match granted scope |
| TC-AI-16 | Restore old snapshot, corrupted index, or missing metadata | Separates index errors, missing evidence, and original errors; never silently re-seals as valid |
| TC-AI-17 | Purge data per retention or append correction record | Retained scope and processing history clear; unauthorized edits never disguised as corrections |
| TC-AI-18 | Verifier or alert path fails | Never reports verification passed; degradation status and detection exist |
| TC-AI-19 | Fixtures with credentials, personal content, and free-form messages | Excluded from originals or out-of-profile exports; immutability never retains excess data |
| TC-AI-20 | Valid source emits signed event contradicting fixture action | Reports do not equate valid signature with business truth; reconciliation surfaces source limits |

### 10.3. Given–When–Then criteria

```gherkin
Scenario: Recomputing local chain cannot hide anchored modifications
  Given stream-test-a has sequences 1 to 100 sealed
    And the trusted checkpoint for the segment resides outside the test store's edit domain
  When the test copy's payload at sequence 42 is modified
    And local hashes are recomputed to self-match
  Then the verifier detects commitment mismatch against the checkpoint
    And the outcome is not VERIFIED for the requested segment
    And evidence states stream, epoch, and checked scope
    And alerts contain no unnecessary sensitive payloads
```

Add cases deleting checkpoints or removing access to trust anchors. Outcomes may be `UNVERIFIABLE`, never falling back to trusting digests inside the altered store itself.

### 10.4. Testing unrecorded events too

Beyond corrupting existing records, deliberately omit generating or sending a mandatory event in fixtures. Reconciliation must detect it within design scope, or report limits if lacking trusted reference sources.

This tests completeness and cannot be replaced by checking that all remaining signatures are valid. A record that never existed leaves no invalid signature behind.

### 10.5. Reporting accurate conclusion levels

Reports must specify source versions, formats, profiles, keys, verifiers, checkpoints, privilege domains, and data windows. If inspecting only a sample, state it is a sample rather than marking the entire store verified.

Passing tests assuming uncompromised sources does not prove security when sources and signing rights are compromised together. Out-of-threat-model areas must be listed as limits rather than hidden behind the word "integrity."

## 11. Evidence lifecycle, exports, and recovery

### 11.1. Corrections via traceable history

An audit record may hold inaccurate details due to application bugs or business corrections. When preserving history, designs typically append a correction event referencing the original, reason, authorized subject, and adjustment outcome rather than silently updating old records.

Display views may show latest status while letting authorized users distinguish original history from corrections. Never let audit editors create corrections altering action meaning without authority and evidence.

Cases requiring deletion or restriction under applicable contexts need dedicated workflows. Never cite "append-only" to justify holding all payloads forever; minimize before sealing and design lifecycles from the start.

### 11.2. Retention and valid disposal

Define retention by event type, purpose, applicable obligations, and approved holds. WORM or retention configs must match those decisions; longer durations do not automatically mean better security.

When disposing expired segments, keep minimal permitted management info distinguishing legitimately disposed intervals from unauthorized loss. Never turn arbitrary gaps into valid ones via unauthorized retention labels.

Manifests, checkpoints, and reports must accurately describe what remains verifiable. Once payloads are purged, never keep claiming full content re-verification from digests unable to reconstruct content.

Destroying encryption keys can affect multiple segments or tenants if shared. Assess scope and dependencies before using it as disposal; deleting a key reference does not prove all data copies and backup keys vanished.

### 11.3. Evidence packages for authorized parties

A verifiable export package may include records in granted scope, manifests, proofs or seals, representation profiles, source metadata, needed public keys, checkpoints, and verification instructions.

Never include private signing keys, secret MAC keys, or other tenants' data merely for convenience. If proving only part of a chain, design scope-appropriate proofs and verification contexts to avoid handing over sensitive out-of-scope history.

Redacted copies or readable CSVs are derived artifacts. They may carry dedicated manifests linking to originals, never presented as unchanged originals holding valid signatures. State applied transformations and which properties remain verifiable.

Export permissions, actors, scopes, timestamps, and package digests require policy-compliant logging. Upon handoff, custodians and handling steps may be tracked for chain of custody; tracking custody does not make up for an unprotected original.

### 11.4. Restores must not erase historical meaning

Restores must preserve originals, source IDs, epochs, sequences, proofs, and needed checkpoint links. Never replace original timestamps with restore times or renumber old events as if just emitted.

Recovery metadata is logged separately per authoritative source and rights. Post-restore, re-verify scope, reconcile external checkpoints, and identify newer intervals absent from the restored snapshot.

Never re-sign all unverified data and call it proven history. A new seal carries meaning only for the new action and new trust start point; it cannot heal earlier evidence gaps.

If indexes break while originals stay healthy, rebuild query views under controlled processes. Search results must retain links and verification status rather than letting a rebuilt index become authoritative over originals.

### 11.5. Protecting the audit tooling itself

Altering source configs, stopping collectors, shortening retention, editing signing keys, altering trust stores, or disabling verifiers can blind auditing without editing a single payload.

Those actions require permissions, risk-based approvals, audits, and alerts via appropriately independent paths. Avoid infinite logging loops trying to "audit every audit write"; define critical admin actions and responsible monitoring sources.

When verification tools halt, statuses must reflect unchecked schedules. Never keep a stale passing badge as if confirming fresh data.

## 12. Requirement traceability from risks to evidence

| Risk | Related requirements | Architectural decisions | Key evidence | Example owners |
|---|---|---|---|---|
| R-AI-01, R-AI-02 | REQ-AI-03, REQ-AI-04, REQ-AI-12 | Restricted append rights, separated admins, independent anchors | TC-AI-03, TC-AI-12 | Platform, infosec teams |
| R-AI-03 | REQ-AI-01, REQ-AI-06, REQ-AI-07 | Outbox, sequences, checkpoints, liveness, reconciliation | TC-AI-04 to TC-AI-06, TC-AI-11 | Application, logging teams |
| R-AI-04 | REQ-AI-05 | Idempotency and non-overwriting conflict handling | TC-AI-07, TC-AI-08 | Pipeline team |
| R-AI-05 | REQ-AI-02 | Common schemas, framing, and representation profiles | TC-AI-02, TC-AI-10 | Application, verifier teams |
| R-AI-06 | REQ-AI-01, REQ-AI-04, REQ-AI-09 | Explicit guarantee bounds and scoped outcomes | TC-AI-01, TC-AI-20 | Audit owner |
| R-AI-07 | REQ-AI-08, REQ-AI-12 | Key management, trust policies, verification tooling | TC-AI-13, TC-AI-14, TC-AI-18 | Key management, infosec teams |
| R-AI-08 | REQ-AI-06, REQ-AI-07 | Durability conditions, degradation states, business responses | TC-AI-06, TC-AI-11, TC-AI-18 | Operations, business teams |
| R-AI-09 | REQ-AI-09 to REQ-AI-11 | Originals, derived copies, manifests, verified restores | TC-AI-15 to TC-AI-17 | Data, investigation teams |
| R-AI-10 | REQ-AI-11, REQ-AI-13 | Minimization, read rights, lifecycle before sealing | TC-AI-17, TC-AI-19 | Data owners, privacy |

Changing schemas, serialization libraries, collectors, algorithms, key sources, trust stores, storage, or retention rules can alter verification assumptions. Update design decisions and test cases throughout the development lifecycle.

A requirement has value only with assigned accountability and scoped verification results. "Valid signature" must bind to specific objects, sources, and trust anchors; "complete audit" must bind to defined action sets and reconciliation sources.

## 13. Applied exercise

A learning platform logs privilege changes into an `audit_log` table using the same account permitted to modify business data. Each row has a hash right next to the payload. Admins can update and delete rows. There are no sequences or checkpoints; dashboards merely count rows. Collectors ACK before writing to disk. During restores, the system overwrites all row timestamps with current time and recomputes hashes. Auditor exports are redacted CSVs still labeled "signed originals."

Create a replacement specification covering:

1. Distinguish integrity, provenance, completeness, ordering, and availability risks.
2. Define guarantee boundaries and privilege groups able to alter sources, stores, keys, and verifiers.
3. Design schemas, epochs, sequences, representation profiles, and anti-replay mechanisms.
4. Select protection mechanisms, anchors, and liveness; explain detecting mid-chain edits, chain recomputation, and tail truncation.
5. Write at least six requirements with IDs, failure behaviors, owners, and acceptance criteria.
6. Design durable recording, ACKs, retries, and reconciliation when business commits during central audit outages.
7. Propose key lifecycles, retention, corrections, exports, and history-preserving restores.
8. Build a test matrix covering altered data, missing components, compromised sources, and never-created records.

A trustworthy design clearly states which data is protected, against which privilege groups, how it is verified, and which limits remain. Connecting those constraints to pipelines, admin rights, lifecycles, and evidence turns audit record integrity into an implementable, measurable, and verifiable security requirement.
