# Third-party evidence: Privileged access evidence for third parties

## 1. What must evidence answer?

A vendor engineer accesses a server to resolve an incident. The ticket was approved, the session ran through PAM, and operations sees the service recover. Those facts alone are insufficient to answer: which exact person accessed, which privileges they received, what operations they performed on which resources, whether privileges terminated, and which data proves those conclusions.

**Third-party evidence** in PAM is the collection of clearly sourced and correlated proof spanning the entire third-party privileged access lifecycle. Evidence includes vendor records, individual identities, approval bases, granted privileges, credentials or leases used, access sessions, target-system activities, and revocation results. The objective is reconstructing an access event without relying solely on participants' recollections.

Third parties may include maintenance vendors, implementation partners, consultants, or subcontractors. An enterprise-owned account does not automatically become an internal account in terms of accountability: it must still tie to the external provider and an internal sponsor.

Two evidence categories must be distinguished:

| Category | Examples | What it answers | What it does NOT prove by itself |
|---|---|---|---|
| Vendor assurance | Assessment records, control commitments, independent audit reports | How the vendor was vetted and accepted under process | What a specific engineer did in a specific session |
| Access transaction evidence | Auth events, JIT approvals, PAM sessions, target audits, revocation results | Sequence and scope of the access event | That all vendor controls are perpetually effective |

A strong assessment report does not replace session logs. Conversely, having video of a session does not prove the enterprise vetted the vendor, scoped privileges properly, or revoked all residual rights.

After this lesson, learners should be able to design an evidence package for vendor access, spot missing links, evaluate source limitations, and verify access termination without exposing secrets inside records.

## 2. The unit of management is an accountable access event

Grouping logs solely by vendor name makes it hard to distinguish engineers, contracts, and environments. Grouping solely by target account loses human identity whenever PAM brokers a shared service account on the target system.

An evidence record must correlate at least the following identifiers:

- **Vendor ID:** stable identifier for the providing entity; subcontractors must be distinctly identified where relevant.
- **External subject ID:** immutable identifier for an individual or workload; email is a display attribute and should not be the sole linkage key.
- **Sponsor and resource owner:** the party sponsoring third-party use and the owner accountable for the resource.
- **Request ID and approval ID:** the work request, approval decision, and exact approved scope version.
- **Grant ID or lease ID:** the specific privilege or credential issuance, including start and end timestamps.
- **Session ID:** the PAM/broker-managed session; a single request may spawn multiple sessions.
- **Target identity:** the target resource and effective account or privilege on the target side.
- **Event ID and artifact ID:** events and evidence files used to reconstruct sequence.

Never use IP addresses as sole proof of identity. IPs may belong to NATs, proxies, or intermediary hosts. Account names may also be recycled after staff leave a vendor. Immutable keys and time-bounded mapping histories prevent misattributing activity.

Typical relationships:

~~~mermaid
flowchart LR
    V[Vendor and individual] --> R[Scoped request]
    R --> A[Approval]
    A --> G[Grant or credential lease]
    G --> S[PAM session]
    S --> T[Target system audit]
    G --> C[Revocation and verification]
    S --> E[Evidence package with manifest]
    T --> E
    C --> E
~~~

The diagram does not imply every system shares a single ID natively. When joining data across products, document join rules, confidence levels, and unlinked cases. Correlation built on account name, target, and time proximity is an inference; never present it as a direct Session ID link.

## 3. Build an evidence matrix before opening access

Effective evidence must be designed alongside the provisioning workflow. Once a session ends, missing video recordings or uncollected logs cannot be regenerated retroactively.

The matrix below is an implementation template, not a rigid requirement for every product:

| Phase | Required evidence | Preferred source | Accountable owner |
|---|---|---|---|
| Vendor onboarding | Entity, work scope, sponsor, permitted access conditions | Vendor management records & request system | Contract owner / sponsor |
| Identity registration | Individual, vendor, external ID, participation expiration | Identity source & onboarding records | IAM team |
| Work request | Purpose, target, privileges, timeframe, access method | Ticketing or request portal | Requester |
| Approval | Approver, decision, approved scope, timestamp | Audited workflow | Resource owner |
| Privilege issuance | Grant/lease, effective rights, TTL, policy version | PAM/vault & provisioning system | PAM team |
| Session setup | Identity, auth outcome, policy-compliant device, access path | IdP and broker | IAM/PAM team |
| Work execution | Session, commands if captured, file transfers, target changes | Broker and target audits | Operations / SOC |
| Closure | Session close, grant revocation, credential/token invalidation, verification | PAM and independent check mechanisms | PAM team / target owner |
| Case closure | Manifest, gaps, reviewer, conclusion boundaries | Evidence repository | Evidence owner |

For each evidence type, specify whether it is mandatory, required pre- or post-access, acceptable lag, storage location, allowed viewers, retention duration per policy, and handling if missing.

For example, test environments might accept command audits instead of screen recording if policy allows. Sensitive environments might require both broker and target audits. Decisions must reflect impact and real observability rather than a desire to collect everything blindly.

Before opening an access path, run a sample flow to confirm the broker logs the right target, events carry correlation IDs, and recordings play back properly. A "recording enabled" indicator is configuration; being able to read an actual session file is operational evidence.

## 4. Approved scope must be reconcilable data

A ticket stating "system support" is too broad to evaluate a privileged session. Scope should specify environment, target or target group, permitted operations, timeframe, account/privileges, and data-transfer constraints.

Scope changes need history. If a server is added mid-session, evidence must show who approved the addition, when, and to which grant it applies. Never edit current ticket text and use the updated text to retroactively justify an action taken before approval.

Simulated request example:

~~~yaml
accessRequest:
  id: REQ-VND-204
  vendorId: VND-017
  externalSubjectId: ext-subject-083
  sponsorId: employee-214
  purpose: Analyze payment service connection fault in lab
  environment: lab
  targets:
    - assetId: app-lab-02
      allowedRole: support-diagnostics
  permittedActions:
    - Read service status and masked logs
    - Collect diagnostics bundle into designated internal store
  prohibitedActions:
    - Create persistent accounts or access keys
    - Copy customer data externally
  validFrom: "2026-11-27T02:00:00Z"
  validUntil: "2026-11-27T03:00:00Z"
  approvalId: APR-601
  scopeVersion: 3
~~~

This is an illustrative representation, not a PAM product schema. Never insert passwords, private keys, OTPs, or live tokens into requests. When credential linkage is needed, reference the vault object ID or lease ID, never the credential value itself.

Approval decisions must bind to `scopeVersion`. Storing an approval ID without knowing what scope version it authorized destroys the ability to reconcile actual privileges against approved privileges.

## 5. In-session evidence: coordinating broker and target

The PAM broker observes traffic passing through it. The target system observes actions within its audit capabilities. These two views complement each other.

| Source | Strength | Limitation to document |
|---|---|---|
| IdP / authentication | Identifies auth attempt, subject, and evaluated conditions | Auth success does not prove target granted proper privileges |
| PAM broker | Links request identity to session, access path, control events | May miss bypass paths or actions outside supported protocols |
| Vault / credential service | Logs secret issuance, leases, rotations, revocations | Extracted secrets might be used outside the broker if architecture permits |
| Target audits | Logs actions, effective rights, resource modifications | May lack human identity if logging only shared accounts |
| File transfers | Logs direction, destination, size, or digest where present | Does not prove no data exited via every possible channel |
| Recording | Reconstructs part of operator interaction | Does not guarantee coverage of APIs, background jobs, or full action details |
| Network telemetry | Shows connections, paths, and contacted targets | Does not substitute for action audits or identity mapping |

### 5.1. Shared accounts on the target

If a target supports only a shared administrative account, PAM can still attribute individuals by preserving links across external subject, grant, and session. However, attribution strength depends on blocking bypass paths, controlling credentials, and tying target actions to sessions.

Two concurrent sessions sharing one account create ambiguity if the target lacks session IDs or separating markers. Flag that ambiguity explicitly, or improve design via ephemeral individual accounts, supported session tags, or concurrency limits. Never randomly pick an engineer to blame for all shared-account events.

### 5.2. Commands versus actual changes

A command appearing in broker logs may prove only that it was typed or sent. Concluding a change succeeded requires execution results or target-side audits/state.

For instance, "issued service restart command" differs from "service restarted and healthy". Records should separate:

1. Requested or issued action.
2. Result reported by the executing component.
3. Observed state at the target.
4. Reviewer's conclusion based on those inputs.

Not every session requires full screen video. Yet when policy requires recording, a "session started" log entry cannot substitute for a readable recording file.

### 5.3. Workloads and automated support

Vendors may call APIs using workloads rather than interactive logins. Evidence must then link workload identity, owning entity, integration version if relevant, safely storable grant/token identifier, request ID, and API audit logs.

Do not force every automated operation into "session video". Choose protocol-appropriate traces while proving the workload neither received broad rights nor outlived approved work.

## 6. Normalizing events for correlation without losing origin

A normalized record should preserve the original event ID, source, event time, ingestion time, and correlation fields—not merely a human-readable string like "vendor accessed system".

Simulated event after the broker accepts opening a session:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt-broker-00821",
  "eventType": "pam.session.started",
  "eventTime": "2026-11-27T02:12:41Z",
  "observedTime": "2026-11-27T02:12:43Z",
  "source": {
    "systemId": "pam-broker-lab-01",
    "nativeEventId": "native-58210"
  },
  "actor": {
    "vendorId": "VND-017",
    "externalSubjectId": "ext-subject-083",
    "identityProviderId": "external-idp-lab"
  },
  "authorization": {
    "requestId": "REQ-VND-204",
    "approvalId": "APR-601",
    "scopeVersion": 3,
    "grantId": "grant-098",
    "policyVersion": "vendor-support-v7"
  },
  "session": {
    "sessionId": "session-782",
    "protocol": "SSH",
    "targetAssetId": "app-lab-02",
    "targetAccountId": "support-diagnostics"
  },
  "result": {
    "outcome": "success",
    "meaning": "Broker accepted and established session"
  },
  "rawEvidenceRef": "evidence://CASE-VND-204/broker/events-02"
}
~~~

The `meaning` field clarifies which step succeeded; session-open success does not mean the task completed.

Key normalization rules:

- Distinguish external subject from target account; never overwrite one with the other.
- Preserve native event IDs to reconcile back to source systems.
- Record processing version when logs are regenerated, transformed, or redacted.
- Separate success, failure, in-progress, and unknown outcomes.
- Retain raw originals per policy, using normalized copies for search and correlation.
- Capture late-arriving events; do not drop them simply because a file already passed one review.

Field names in the example are illustrative. Do not assume every product emits all of them. Uncollected fields must appear as missing/not-applicable with justification rather than fabricating guessed values to satisfy a schema.

## 7. Time, event ordering, and gap detection

A timeline has value only when you know where timestamps originate and how accurate they are. Use explicit time zones, keep original timestamps, normalize for querying, and track clock skew across sources.

Distinguish three timestamps:

| Timestamp | Meaning | Example issue |
|---|---|---|
| Event time | When the source claims the action happened | Target clock drifts behind |
| Ingestion / observed time | When collection received or saw the record | Log-forwarding queue backed up |
| Review time | When a human or workflow evaluated the data | Case reviewed before all logs arrived |

Never sort blindly across sources by a single column and assert absolute ordering. Where skew may exceed the gap between two events, conclude only that they occurred within an uncertainty window or rely additionally on causal links like grant IDs.

Expected timeline example for the request above:

| Milestone | Trace | What to reconcile |
|---|---|---|
| 02:05 | Approval APR-601 approves scope version 3 | Approver had authority, scope unchanged |
| 02:11 | Grant grant-098 activated | Target/rights and TTL match request |
| 02:12 | Session session-782 starts | User and access path match grant |
| 02:20 | Diagnostics collected on app-lab-02 | Operations stayed in scope |
| 02:36 | Session ends | Closure outcome recorded |
| 02:37 | Related grant and lease revoked | Outcome present, not merely revoke request |
| 02:39 | Check for no lingering monitored sessions/rights | Scope and check method known |
| After defined collection lag | Close evidence case | No mandatory sources still pending |

Timestamps above are design illustrations. Do not assume every system must hit a specific minute threshold.

Detecting missing logs relies additionally on heartbeats, collector health, sequence numbers where supported, and reconciling session counts. "No anomalous activity found" holds meaning only across active sources and timeframes with data.

## 8. Session closure does not equal privilege closure

This is where records easily look complete while drawing wrong conclusions. A vendor can close a broker session while:

- Group privileges persist on the target.
- API tokens have not yet expired.
- Extracted credentials remain unrotated/undisabled.
- Target sessions or background processes survive.
- The engineer created out-of-scope keys, accounts, or secondary access paths.
- Access via integrations or other targets of the same engagement remains open.

Closure evidence must cover all privilege paths within the work scope, not just one Session ID.

~~~text
Session ended
    ↓
Request revocation of related grants/leases
    ↓
Record outcomes from each enforcement component
    ↓
Check lingering privileges and sessions across defined target scope
    ↓
Record conclusions, exceptions, and unverified items
~~~

A "revoke requested" event proves the system received a request; it does not prove privileges were revoked. When the broker loses connectivity to the target, mark status pending or unverified rather than flipping to success just because the ticket closed.

Verification evidence may include membership/effective-privilege query outputs, active session lists, lease statuses, credential rotation confirmations, and an authorized denied-access test inside permitted environments, accounts, and methods.

Do not replay live credentials in tests or print them into logs. Do not run tests that lock out accounts, disrupt services, or exceed approved scope. When testing only a subset of access paths, qualify the conclusion explicitly; never generalize to "all access capability removed".

If out-of-scope accounts or keys surface, transition to the enterprise's incident/exception workflow. Log the discovery and remediation ownership rather than altering files to hide gaps.

## 9. Protecting evidence integrity and provenance

Integrity and truthfulness are distinct properties. A matching digest detects whether a file changed relative to a reference value. It does not prove original content was accurate, the exporter was honest, or the source logged all events.

Evidence design must combine:

1. **Controlled collection:** collector identity, read rights, connectivity, source config, and retrieval time.
2. **Original preservation:** policy-compliant storage separating modification/deletion rights from routine admin privileges where appropriate.
3. **Manifests and digests:** linking artifact ID, path, size, algorithm/digest, source, and export time.
4. **Repository access audits:** who viewed, exported, derived copies, or altered storage config.
5. **Processing provenance:** format conversions, masking, or extractions track parent sources and methods.
6. **Readability checks:** artifacts openable with managed tools and permissions, even when encrypted.

If someone modifying a file can also alter the manifest and digest tracelessly, digests alone offer weak assurance. Manifests can be protected via signing or immutable storage controls, depending on design. Signatures confirm linkage to a key and signed payload; key management, signer identity, and source trustworthiness still require assessment.

Encryption protects confidentiality, yet does not substitute for access policies and audit trails. Encrypted recordings missing decryption keys or reader tools can also fail during investigations.

### 9.1. Chain of custody

Chain of custody tracks who collected, transferred, accessed, and processed an artifact. Each handoff should record:

- Artifact ID and reference digest.
- Handing-over person/system and recipient person/system.
- Transfer time and purpose.
- Controlled source location and destination location.
- Verification results and derived copies if any.

Heavy ceremony is unnecessary for every routine operational log. Yet for packages supporting investigations or critical reviews, missing custody history undermines explaining why the reviewed copy matches source captures.

### 9.2. Example digest verification in PowerShell

The snippet below illustrates matching an exported file against a trusted digest from a manifest. Paths and filenames are lab data.

~~~powershell
$evidenceFile = 'C:\PamLab\Evidence\CASE-VND-204\broker-events.jsonl'
$expectedDigest = '<SHA256_FROM_VERIFIED_MANIFEST>'

if ($expectedDigest -notmatch '^[0-9A-Fa-f]{64}$') {
    throw 'Invalid reference digest.'
}

$actualDigest = (Get-FileHash -LiteralPath $evidenceFile -Algorithm SHA256).Hash

if ($actualDigest -ine $expectedDigest) {
    throw 'Digest mismatch; investigate before using artifact.'
}

'Artifact matches reference digest.'
~~~

A match holds validity only within stated bounds. Never use this output to claim the file "cannot be forged" or "proves every operation completely".

## 10. Accepting vendor-supplied evidence

In some models, the enterprise does not control every log source. Vendors may send work reports, support tool logs, or exports from their systems.

Distinguish clearly:

| Type | How to record in case | How to use |
|---|---|---|
| Directly collected from enterprise-controlled sources | Source, collector, raw artifact | Primary reconciliation source for enterprise-side activity |
| Exported by vendor from their systems | Exporter, self-declared source, export method, time, digest | Evaluate provenance and cross-check against independent traces |
| Vendor-written narrative report | Author, scope, time, references | Explains work intent; never replaces machine logs |
| Screenshots | Creator, time, known context | Supplementary evidence; weak guarantee of full sequence |
| Masked / transformed files | Parent source, processing method, omitted sections | Use strictly within derivative limitations |

For instance, a vendor states "only downloaded application logs". The broker has a file download event, the target shows the diagnostic bundle path, and the internal store received the matching digest. These three sources substantiate the conclusion better than an email confirmation.

Conversely, if a vendor sends a log lacking event IDs, time zones, or export filter details, document those deficiencies. Never inject timestamps or annotations as if they originated in the raw file.

Artifact intake channels should enforce access controls, perform appropriate file scanning/inspection, and limit active content execution on analyst workstations. Vendor-supplied files may unexpectedly contain secrets or sensitive data. If found, isolate per current procedures, restrict distribution, and retain a masked derivative; never copy raw secrets into widely visible tickets.

Operational agreements should establish upfront which events the vendor must deliver, delivery SLAs, points of accountability, raw access rights, and exit procedures when the vendor ceases providing data. These terms must be established by the enterprise per policy and stakeholders; technical templates do not replace those decisions.

## 11. Designing an auditable evidence package

An evidence package needs a stable layout rather than a ZIP full of hard-to-navigate logs.

Logical layout example:

~~~text
CASE-VND-204/
├── manifest.yml
├── request/
│   └── approved-scope-v3.json
├── identity/
│   └── external-subject-mapping.json
├── grants/
│   └── grant-098-events.jsonl
├── broker/
│   ├── session-782-events.jsonl
│   └── recording-reference.json
├── target/
│   └── app-lab-02-audit.jsonl
├── closure/
│   └── revocation-verification.json
└── review/
    └── findings.yml
~~~

This is a logical model, not a requirement to duplicate every recording into one folder. Large recordings may remain in separate stores with stable references, appropriate access permissions, and readability proof. An expiring temporary URL is not a durable storage reference.

Illustrative manifest:

~~~yaml
evidencePackage:
  id: CASE-VND-204
  requestId: REQ-VND-204
  vendorId: VND-017
  scopeVersion: 3
  ownerId: pam-evidence-owner
  collectionWindow:
    from: "2026-11-27T02:00:00Z"
    to: "2026-11-27T03:15:00Z"
  completeness: PARTIAL
  artifacts:
    - id: ART-001
      sourceSystem: ticketing-lab
      sourceNativeId: REQ-VND-204-v3
      path: request/approved-scope-v3.json
      digestAlgorithm: SHA-256
      digest: "<ACTUAL_DIGEST_COMPUTED_ON_EXPORT>"
      classification: internal-restricted
    - id: ART-002
      sourceSystem: pam-broker-lab-01
      sourceNativeId: session-782
      path: broker/session-782-events.jsonl
      digestAlgorithm: SHA-256
      digest: "<ACTUAL_DIGEST_COMPUTED_ON_EXPORT>"
      classification: internal-restricted
  knownGaps:
    - id: GAP-01
      description: Target audits not yet received for 02:18 to 02:24 UTC
      ownerId: target-operations
      impact: Unable to fully verify target-side activity during this interval
      state: OPEN
  review:
    outcome: NEEDS_FOLLOW_UP
    reviewedBy: reviewer-031
~~~

Digests in this example are placeholders, not valid verification values. During deployment, use only hashes computed from real files and verified source-reference workflows.

A PARTIAL case must not be labeled complete simply because every path listed in the manifest exists. Know which mandatory evidence items are missing and how that impacts conclusions.

If artifacts are added post-review, create version history or an explicitly linked addendum. Never silently overwrite published conclusions. Old and new revisions must remain explainable under organizational retention policy.

## 12. Completeness: start from the access set requiring evidence

A common mistake is starting from the recording store, observing every recording has a ticket, and concluding all vendor access is documented. That misses every session lacking a recording.

To test completeness, start from a clearly scoped reference population—such as every vendor grant activated within a period. Then check expected evidence for each grant. Add target-side and network reconciliation to surface access paths outside the managed grant population.

Conceptual query template:

~~~sql
-- Pseudocode: table and column names must map to live systems.
-- Base set comprises all vendor grants activated inside the review window.
SELECT
    g.grant_id,
    g.request_id,
    g.external_subject_id,
    CASE WHEN a.approval_id IS NULL
         THEN 'MISSING' ELSE 'PRESENT' END AS approval_evidence,
    CASE WHEN s.session_id IS NULL
         THEN 'NO_SESSION_EVIDENCE' ELSE 'PRESENT' END AS session_evidence,
    CASE WHEN r.verification_id IS NULL
         THEN 'UNVERIFIED' ELSE r.verification_outcome END AS revocation_evidence
FROM vendor_grants g
LEFT JOIN approvals a
    ON a.approval_id = g.approval_id
   AND a.scope_version = g.approved_scope_version
LEFT JOIN pam_sessions s
    ON s.grant_id = g.grant_id
LEFT JOIN revocation_verifications r
    ON r.grant_id = g.grant_id
WHERE g.activated_at >= :window_start
  AND g.activated_at < :window_end;
~~~

This query is a starting point, not a complete conclusion rule:

- A grant may go unused; record the reason and grant-closure evidence instead of inventing a session.
- API/workload grants may require request audits rather than `pam_sessions`.
- A grant spawning multiple sessions produces multiple rows; aggregate accurately per one-to-many relationships.
- Unexpired grants must not be flagged as revocation failures; still track that they remain active.
- `PRESENT` does not mean data is in-scope, readable, or complete.
- A revocation record showing failure is still present evidence, yet control verification failed.
- Grant tables do not cover bypass accounts or paths not yet onboarded into PAM.

After identifying gaps, reconcile effective privileges, targets, timestamps, and subjects. Joins relying on time windows or account names must carry explicit labels for method and confidence level.

## 13. Minimizing sensitive data while preserving accountability

PAM evidence can hold identifiers, internal paths, configs, application data, and sensitive values inadvertently shown on screen. Collecting everything does not mean everyone may view everything.

An authorization model can separate:

| Role | Appropriate task-aligned permissions |
|---|---|
| Sponsor / resource owner | View status and conclusions for requests within their domain |
| Evidence reviewer | Read artifacts necessary for reconciliation |
| Authorized investigator | Read sensitive originals with valid justification and approved scope |
| Store administrator | Operate storage; content read rights require separate review |
| Vendor | View or receive their portion of evidence per agreement, after data vetting |

Mask or strip secrets at the source where feasible, while assessing whether doing so erases necessary action trails. Masked copies should link to protected originals and list omitted data classes where permitted by policy.

Never put full recordings or secret-bearing logs into emails, public tickets, or summary reports. Reports typically need only artifact IDs, conclusions, and vetted excerpts. Exports must be audited since exporting outside the store creates an additional managed copy.

Retention durations must follow organizational policy, purpose, commitments, and applicable requirements. Never adopt a product default as a universal answer. When a case requires an evidence hold, workflows must block scheduled deletion within exact scope and log the hold.

Vendor contract termination does not automatically mandate erasing all evidence immediately, nor permit keeping it indefinitely. Offboarding must separate access revocation from policy-driven record retention/deletion decisions.

## 14. Practice scenario: a "file-complete" case lacking conclusive proof

Suppose a vendor troubleshoots an error on `app-lab-02`. The file contains a ticket, approval, recording, and completion email. On reconciliation, the PAM team finds:

1. The recording carries `session-782` and the right target.
2. The current ticket shows scope version 4, whereas approval `APR-601` approved version 3.
3. Target audits show one login under the support account after the broker session ended.
4. Vault logs show `revoke requested`, with no credential rotation result.
5. Target logs arrived late; the collector experienced an outage gap.

### 14.1. What can be concluded immediately

There is evidence of a specific broker session and its target scope. A revocation request was issued. Target-side traces exist needing further correlation.

You cannot conclude all operations were approved under version 4, privileges terminated, or the post-session login definitively came from the vendor engineer.

### 14.2. How to process the case

Retain the original approval and pull scope version 3 from history. Determine when version 4 was edited and whether new approval was required. Cross-check the post-session login against network, account, session, and credential issuance logs; explicitly note if attribution remains inconclusive.

Verify actual revocation status, whether credentials remain usable, and any lingering sessions/privileges within defined scope. Flag the collector outage and await data per collection workflows, never treating missing delayed data as "no activity".

If out-of-scope behavior or open privileges are found, transition to operational/incident workflows. Evidence files record the finding and accountable owner rather than merely setting the ticket to Done.

### 14.3. Bounded conclusion

An appropriate conclusion reads:

> Verified broker session `session-782` accessed `app-lab-02` under `grant-098`. Approved scope was version 3. Credential revocation remains unverified and the post-session target login could not be conclusively attributed. Case remains open pending `GAP-01` and `GAP-02`.

This wording separates verified facts, observation limits, and follow-up items. It is far more useful than an unsubstantiated "vendor compliant" label.

## 15. Common design flaws

| Flaw | Consequence | Improvement |
|---|---|---|
| Using email as sole key | Misattribution when emails change or recycle | Use stable subject IDs and vendor history |
| Storing only current ticket state | Loses what scope was actually approved | Preserve scope versions and change audits |
| Recording only target account | Fails to identify which external person used a shared account | Link subject, grant, broker session, and target events |
| Keeping only screenshots / recordings | Misses APIs, background processes, and target changes | Add protocol-appropriate audit sources |
| Treating `revoke requested` as complete | Privileges or credentials may stay active | Record execution outcomes and verification |
| Equating digests with truth | Ignores flawed or incomplete source logs upfront | Protect collectors, manifests, and processing history |
| Joining logs by absolute timestamp | Misassigns events due to clock skew | Track skew and use correlation IDs |
| Counting artifacts to measure completeness | Misses uncollected sessions | Reconcile against expected grants/sessions/targets |
| Letting vendors edit primary evidence | Hard to tell originals from altered copies | Control intake, storage rights, and versioning |
| Putting raw logs into wide-audience reports | Broadens data or secret leakage | Use references and controlled excerpts |
| Observing only the broker path | Misses bypass access paths | Reconcile target, network, and access path configs |

These flaws can coexist. A recording with a valid digest can still belong to the wrong session; a properly time-bound grant can still leave behind tokens; a file-complete package can still lack audits across the most critical interval.

## 16. Self-check on evidence design

For one concrete access event, try answering using referenceable artifacts rather than memory:

1. Which vendor identity did the enterprise authorize, and which entity did that person belong to at access time?
2. Who served as sponsor and who approved privileges for the resource?
3. Which scope and version did the approval cover?
4. Which grant/lease activated those privileges, and for what timeframe?
5. Which sessions, API requests, or actions actually used the privileges?
6. Are target-side actions directly linked or merely inferred?
7. Which sources suffered outages, delays, or lacked visibility?
8. To what extent were remaining privileges, credentials, and sessions verified terminated?
9. Do artifacts have clear provenance, reference digests, read permissions, and processing history?
10. Does the conclusion distinguish present data, passing controls, and unknowns?

A strong design enables someone uninvolved in the session to reconstruct these links. Where answers are unavailable, record the gaps, accountable owners, and conclusion limits explicitly. Third-party evidence delivers value when it clarifies accountability and the trajectory of special privileges—even when findings reveal controls were incomplete.
