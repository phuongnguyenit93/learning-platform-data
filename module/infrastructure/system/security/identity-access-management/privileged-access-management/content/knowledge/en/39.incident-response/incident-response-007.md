# Preserve Session Evidence

## 1. Objective of Preserving PAM Session Evidence

In a Privileged Access Management (PAM) system, an administrative session can leave behind screen recordings, terminal streams, connection events, privilege grant details, and operation logs. During an incident, these artifacts help answer who accessed which resource, under what authorization mechanism, and what activities were observed during that timeframe.

However, having a recording does not equal having preserved evidence. Recordings in temporary storage can be overwritten; exported videos may miss the ending; downloaded files may lack original session context; and a logged command does not prove that command executed successfully on the target host. Preserving session evidence means safeguarding the data, provenance, relationships across artifacts, and chain of handling so subsequent investigation can verify findings.

Within PAM scope, practical objectives include:

- Capturing relevant artifacts before they expire, rotate out, or are altered by response activities.
- Demonstrating that copies used during investigation trace unambiguously to collected data.
- Linking sessions to identities, access requests, approvals, JIT/JEA privileges, and target resources.
- Protecting sensitive information inside recordings while retaining original data for verification.
- Explicitly documenting what was observed, what could not be collected, and trust limits of each source.

After this lesson, learners can assemble a session evidence package, verify integrity during handoffs, organize chain of custody, and recognize conclusions that exceed available data.

## 2. What Does Session Evidence Include?

### 2.1. A Session Is an Interconnected Dataset

Video playback is often the most visible starting point, yet it is not the whole body of evidence. For SSH, RDP, web console, or PAM-brokered connections, examine at least these categories:

| Data Category | Examples to Preserve | Questions Supported |
|---|---|---|
| Session identifiers | Session ID, gateway, recorder, target ID, protocol, start/end times | Which connection does the artifact belong to? |
| Observed content | Terminal transcripts, video, keyboard/mouse events if captured, segment metadata | What was observed inside the session? |
| Identity and authentication | Stable User ID, IdP event ID, MFA method, accessing workstation or device | Which identity authenticated to open the session? |
| Authorization and approval | Request ID, approver, resource scope, JIT duration, applied policy/version | Why was the session permitted? |
| Credential usage | Checkout/lease ID, credential version, inject/rotate/revoke events | Which credential relates to the session without storing raw secrets? |
| PAM infrastructure logs | Broker/gateway audits, recorder errors, policy changes, delete or export actions | Did recording mechanisms operate normally? |
| Target resource logs | OS logins, privilege escalation, processes, application audits, database transactions | What activity and outcomes did the target resource record? |
| Independent corroboration | EDR, SIEM, network flows, IdP, cloud platforms | Are there traces outside the PAM platform itself? |

Not every deployment collects every category in this table. Evidence records must reflect logging capabilities actually enabled at event time rather than assuming product features were always active.

For instance, clipboard transfers or file transfers may travel over channels that video does not fully capture. An API token issued earlier may be used outside the interactive session. Keeping only RDP video may cause investigators to miss both activities.

### 2.2. Distinguishing Source Data, Acquired Copies, and Working Copies

This lesson uses three terms:

1. **Source data:** objects still residing in the generating system, such as recording segments and metadata on a PAM recorder or storage store.
2. **Acquired copy:** the export or copy received for preservation, accompanied by collection method and integrity checksums. This serves as the reference baseline for subsequent handoffs.
3. **Working copy:** copies used for playback, extraction, redaction, or analysis. These must remain traceable back to the acquired copy.

If an export tool repackages, re-encrypts, or transcodes files, exported files may differ byte-for-byte from source data. Do not compare two mismatched hashes and conclude the transfer corrupted data. Document transformations, retain original tool-generated exports, and preserve native source formats where feasible.

Screenshots, trimmed video clips, and sanitized transcripts are derived artifacts. They are useful for communication, not substitutes for the original acquired dataset.

## 3. Properties to Preserve

### 3.1. Integrity

File-level integrity means data has not changed outside documented transformations. SHA-256 can generate checksums for each artifact upon acquisition and verify them when moving storage or handing off.

Hashes have clear limitations:

- Matching hashes verify byte consistency between two points in time or two compared copies.
- A hash does not prove who created the file, whether content is truthful, or whether the file was complete before hashing.
- Hashing previously tampered data still yields a mathematically valid checksum.
- If the same person can alter both an artifact and its hash manifest, that manifest provides no independent assurance.

Therefore, hashes must accompany provenance, handling history, access controls, and protected manifest storage. Digital signatures or trusted timestamps can add assurance where supported by organizational infrastructure; they likewise depend on key and service trustworthiness.

### 3.2. Provenance and Authenticity

Each artifact must indicate which system, which object, who collected it, when, and by what method. For session recordings, a filename like `recording.mp4` alone is insufficient. Include at minimum Session ID, recorder/gateway ID, storage object or export job reference, and collection timestamp.

If PAM or a PAM admin account is suspected of compromise, provenance from PAM ceases to be an absolute point of trust. Preserve PAM administrative audits alongside independent corroborating sources. Never rely on a signature generated by the very component under suspicion to certify the entire session as authentic.

### 3.3. Completeness and Interpretability

An unplayable recording or one missing user-mapping metadata may stay byte-intact yet remain useless. Preserve formats, viewer/player version info where needed, recording segments, assembly order, and decryption details needed for authorized access.

Do not bundle decryption keys into the same evidence package merely for convenience. Record key references and controlled retrieval procedures, ensuring key retention aligns with data retention. Immutable encrypted files whose keys are lost still fail evidentiary usability goals.

### 3.4. Confidentiality and Controlled Usage

Session evidence may hold customer data, internal configurations, tokens displayed on terminals, or clipboard contents. Preservation does not mean duplicating and opening broad access to everyone involved in the incident.

Separate collection rights, repository custody rights, analysis rights, and external export approval rights. Access to evidence must follow least privilege, time bounds, and auditing—even for the incident response team.

## 4. Triggering Preservation Immediately Upon Incident Intake

### 4.1. Establish Initial Scope

From alerts or incident reports, record known identifiers: incident ID, suspected identities, resources, Session IDs, access requests, detection timestamps, and alert sources. Stable identifiers are more reliable than mutable or colliding display names.

Choose a time window wide enough to cover pre-session and post-session activity. Do not restrict the window to video duration alone if credentials could have been checked out earlier, tokens remained valid after session closure, or the suspect opened parallel sessions.

When scope is uncertain, document it as initial scope and note the selection rationale. Expand under control as new links emerge; avoid indiscriminately sweeping every session in the organization simply because a hypothesis is not yet finalized.

### 4.2. Prevent Data Loss from Storage Lifecycles

Early risks to counter include automatic retention expiration, log rotation, gateway spool cleanup, export expiration, object version deletion, and encryption key expiration. Retention holds must cover all relevant sources, not only the video directory.

A preservation request should specify:

- Incident ID and scope of resources, sessions, and timeframes.
- Storage objects or data types to retain.
- Owner accountable for applying and verifying the hold mechanism.
- Review deadline and who has authority to release the hold.
- Handling of copies, backups, keys, and related metadata.

When applying legal holds or investigative holds, follow organizational procedures and authorized roles. Never assume a "hold" label in a UI blocks every deletion path; verify actual enforcement across storage tiers in use.

### 4.3. Coordinate with Containment

Evidence preservation and isolating dangerous activity often run in parallel. If a session is actively causing harm, never delay blocking the session just to wait for a video to finalize. The incident coordinator decides based on impact and records the action, timestamp, and potential data loss resulting from that decision.

When safe and supported, capture running session metadata, completed recording segments, and recorder status before ending the session. Never abruptly power off a gateway merely to "freeze evidence": unflushed buffers may be lost and abrupt shutdown can disrupt other systems.

If emergency blocking is required, check the final segment, termination events, and reasons for missing data afterward. Never fabricate end timestamps or claim a recording is complete when only a partial capture exists.

## 5. Workflow for Acquiring a Session Evidence Package

```mermaid
flowchart TD
    A[Incident intake and session identification] --> B[Apply hold and establish scope]
    B --> C[Acquire source data or native export]
    C --> D[Record provenance and compute hashes]
    D --> E[Verify transfer and artifact manifest]
    E --> F[Store acquired copy in protected repository]
    F --> G[Create working copies linked to source]
    G --> H[Analyze and record handoffs]
    A --> I[Contain per urgency]
    I --> C
```

This diagram illustrates core tasks without forcing containment to wait for preservation completion. When a step cannot be executed, document the limitation and pass remaining acquirable data forward.

### 5.1. Prepare a Trusted Collection Path

Use an investigative account with read/export rights scoped appropriately, provisioned via proper workflow and accessed from a trusted administrative device. Avoid using the suspected compromised account itself to export evidence if an independent option exists.

Record tools, versions, export modes, time filters, and time zones used. These parameters directly affect reproducibility. For example, exporting in local time while querying SIEM in UTC can omit part of the collection window.

If exporting generates new audit events, log those events and the executing account to distinguish investigative activity from suspect activity.

### 5.2. Collect Recordings and Supporting Data

Prefer supported mechanisms to acquire native recordings and metadata rather than screen-recording a playback window. For segmented data, retain each segment, assembly index, and linkage to Session ID.

If a recording is still open, identify what point-in-time snapshot the export represents, whether live export is supported, and what remains unclosed. Volume snapshots do not inherently guarantee application-consistent state; keeping a snapshot without describing creation conditions can mislead on completeness.

Continue collecting related audits for authentication, approvals, JIT/JEA grants, credential checkouts/injections, policy changes, and target resource actions. Record only credential IDs or versions needed for correlation; avoid proactively exporting passwords or private keys into the investigative package.

If a recording already contains secrets, keep the acquired copy in a restricted area, note where secrets appear, and coordinate revoking or rotating them per the response plan. Redact secrets on sharing copies without altering the original acquired copy.

### 5.3. Create the Manifest

A manifest is an inventory of artifacts, not a root-cause analysis report. Each item should include:

- Unique Evidence ID and incident ID.
- Session ID or linked identifiers.
- Source system, object/version reference, or export job.
- Artifact type, format, byte size, and relative path in the package.
- Collector, collection time in UTC, and collection method.
- SHA-256 of the received file; source-side hash if available and applicable to the identical byte stream.
- Data time coverage and completeness status (complete/partial/unknown).
- Limitations, export errors, player dependencies, or key references as needed.

The metadata example below is illustrative data. The hash field must be populated with actual computed output; never use descriptive placeholder text as a real hash.

```yaml
caseId: IR-PAM-027
evidenceId: EV-027-001
sessionId: PAM-S-4821
artifact:
  relativePath: acquisition/session-4821.native
  mediaType: vendor-native-session-recording
  byteLength: 18432000
  sha256: "<64-char hex SHA-256 computed from acquired file>"
source:
  systemId: pam-recorder-02
  objectReference: recording/session-4821/version-3
  exportJobId: export-775
  exportMode: native
acquisition:
  collectorId: ir-collector-04
  collectedAtUtc: "2026-10-20T02:24:00Z"
  method: supported-native-export
coverage:
  startTimeRaw: "2026-10-20T09:02:00+07:00"
  endTimeRaw: "2026-10-20T09:17:00+07:00"
  completeness: partial
limitations:
  - "Recorder reported connection drop for 12 seconds; no backfill data available."
handling:
  classification: restricted-incident-evidence
  preservationRequestId: HOLD-027
  decryptionKeyReference: evidence-key-reference-only
```

Manifests must also be protected and versioned. When adding artifacts, create a new version with change history or append records per storage mechanism; never silently overwrite information from a prior acquisition.

### 5.4. Intake Verification

Once data transfers into the investigation repository, verify the inventory and sizes, compute hashes of received files, and compare against pre-transfer hashes of those exact files. A transfer reporting success does not prove the evidence package arrived intact.

If the source provides checksums, confirm which file they apply to: native object, compressed archive, or transcoded export. If no source-side hash exists, establish the first baseline hash immediately post-acquisition and document this limitation.

For compressed archives, retain the hash of the received archive itself. When extracting for analysis, manage extracted files as working copies or manifest internal files per package design. Never discard the acquired archive after extraction.

## 6. Hash Verification: Lab PowerShell Example on a Copy

The snippet below illustrates verifying an already acquired file. It only reads the file and checks a hash supplied through a trusted manifest channel; it does not collect PAM sessions, validate provenance, or confirm recording completeness.

Assume the manifest was read and checked separately, and the operator inputs the exact 64-character hex SHA-256 hash. Paths below are lab example paths only.

```powershell
$artifactPath = 'D:\IR-Lab\IR-PAM-027\acquisition\session-4821.native'
$expectedSha256 = Read-Host 'SHA-256 from verified manifest'
$expectedSha256 = $expectedSha256.Trim()

if ($expectedSha256 -notmatch '\A[0-9a-fA-F]{64}\z') {
    throw 'SHA-256 value must consist of exactly 64 hex characters.'
}

$artifact = Get-Item -LiteralPath $artifactPath -ErrorAction Stop
if ($artifact.PSIsContainer) {
    throw 'Path must point to a file.'
}

$actualSha256 = (Get-FileHash -LiteralPath $artifact.FullName `
    -Algorithm SHA256 -ErrorAction Stop).Hash

if (-not [string]::Equals(
    $actualSha256,
    $expectedSha256,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    throw 'Hash mismatch. Halt usage of this copy and file a discrepancy report.'
}

[pscustomobject]@{
    FileName = $artifact.Name
    ByteLength = $artifact.Length
    Algorithm = 'SHA-256'
    IntegrityCheck = 'MATCH'
}
```

Files must be in a stable state during verification; never hash an actively written recorder file and reuse that hash for the finished session later. For versioned objects, pin the exact acquired version so later reads do not fetch different content under the same name.

When hashes mismatch, quarantine the mismatched copy for review, re-check versions, export methods, transfer steps, and the manifest. Never edit the expected hash to match a newly computed hash just to force a PASS report. Re-acquisition requires a new Evidence ID or acquisition record explicitly linked to the failed attempt.

Hashing answers only one question about integrity. Evaluating session content still requires metadata, independent audits, and authorization context.

## 7. Chain of Custody and Evidence Handoff

### 7.1. Log Actions, Not Just Current Owner

Chain of custody is the history of who received, accessed, copied, moved, or processed an artifact. Simply noting "held by IR team" does not explain where a file went after leaving the recorder.

Each handoff or copy creation should log:

- Evidence ID and exact ID/object/version handed off.
- Delivering party, receiving party, and executing person or service.
- UTC timestamp, purpose, and transfer method.
- Source location, destination location, or controlled repository reference.
- Hash comparison result and receiving verifier.
- Any transformations, errors, or exceptions encountered.

Abbreviated handoff log example:

| Time UTC | Action | Person/Service | Artifact | Confirmation Evidence |
|---|---|---|---|---|
| 02:24 | Acquire native copy from recorder | ir-collector-04 | EV-027-001 | Export job, size, and acquisition hash |
| 02:27 | Transfer to restricted store | evidence-ingest | EV-027-001 | Destination version and matching hash |
| 02:34 | Issue working copy to investigator | evidence-custodian | WORK-027-001 | Source EV-027-001, matching copy hash |
| 03:10 | Generate transcript for analysis | analyst-02 | DER-027-001 | Tool/version, output hash, and source |

A read-access log entry is not necessarily a custody transfer, yet must still be traceable. Automating repository logs reduces manual effort; protect those logs themselves and check for access outside standard paths.

### 7.2. Derived Artifacts Must Retain Source Links

When creating a clip from 04:20 to 05:10, record player timebase, selected range, and extraction method. Video elapsed time does not automatically equal event UTC wall-clock time.

For transcripts, record the tool, control-character handling configuration, normalization steps, and stripped content. Terminals can use backspaces or screen-positioning escape codes; plain text transcripts do not always faithfully reproduce what a terminal viewer saw.

When redacting sensitive data, keep the redacted derivative separate, documenting rules and executor. Redactions may be described via restricted references without copying secrets into handoff logs.

## 8. Preserving Time and Session Correlation

### 8.1. Keep Original Timestamps Before Normalization

Sources may use UTC, local time, relative recording offsets, or skewed clocks. When building timelines, retain raw timestamps, timezone/offset if known, time source, and collection timestamp. A normalized UTC column is derived data, not a replacement for raw values.

Distinguish at least three timestamps:

- **Event time:** when the source claims the activity occurred.
- **Ingest time:** when the centralized logging system or SIEM received the event.
- **Acquisition time:** when investigators collected the artifact.

Ingest delay does not equal target clock skew. Do not treat SIEM ingest time as execution time without basis.

If clock skew is detected, document evidence and confidence of adjustment. When exact conversion lacks data, represent time ranges or uncertainty. Never sort events milliseconds apart into a definitive order when clocks skew by tens of seconds.

### 8.2. Use Multiple Correlation Keys

A typical linkage may look like:

```text
IdP event
  -> Stable User ID
  -> Access request / approval / JIT grant
  -> PAM Session ID
  -> Gateway connection / target login ID
  -> Activities and outcomes on target resource
```

Not every source carries the same Session ID. When correlating by target account, IP, port, and time window, explicitly mark this as an inferred link. For shared admin accounts, target account name alone is insufficient to attribute actions to an individual.

Keys should retain exact values as recorded at the time, even if usernames or resources are later renamed. Also preserve mappings with sources and effective timestamps to avoid misinterpreting historical records using current directory state.

## 9. Repository Organization and Evidence Lifecycle

### 9.1. Separate Acquired Copies from Analysis Areas

A logical structure may look like:

```text
IR-PAM-027/
  acquisition/       # Acquired copies, protected from normal modification
  manifests/         # Artifact inventories and manifest versions
  custody/           # Handling, intake, and handoff records
  working/           # Copies used for analysis
  derived/           # Clips, transcripts, redacted artifacts
  findings/          # Investigation notes, always citing Evidence IDs
```

Directory layout organizes data, but does not by itself enforce immutability. Enforce mechanisms such as storage permissions, versioning, retention locks/WORM where appropriate, auditing, and separation of duties. Single-file read-only attributes are insufficient against repository administrators.

When using object storage, record specific object IDs/versions in the manifest. When replicating across regions or backup stores, re-verify integrity and retention policies. Unprotected replicas can become leak or evidence-loss paths.

### 9.2. Key Management and Retrievability

Keys must reside in dedicated key management, scoped per case and audited. Avoid relying on a single account or device whose loss would render all evidence undecryptable.

If rotating keys or changing encryption systems, record versions and transformations, verify readability on working copies, and maintain links to original artifacts. Never treat copying an encrypted file as proof that readability is preserved over years.

### 9.3. Closing an Incident Does Not Auto-Release Holds

When closing a technical ticket, separately evaluate retention durations, investigative requirements, internal obligations, and hold-release approvals. Deletion must follow workflows covering all related copies without overriding active holds.

Document lifecycle termination decisions and remaining exceptions such as unexpired backups. Never declare complete deletion without verifying copy scope.

## 10. Practice Scenario: Suspicious Database Admin Session

### 10.1. Initial Facts

SOC detects a database admin account accessing sensitive data around 09:12. PAM logs an RDP session to a jump host from 09:02 to 09:17. The session was granted under a time-bound maintenance request, while the gateway is scheduled to purge recordings under routine retention.

The response team does not yet know whether the user actually ran the queries, whether the session was hijacked, or whether database activity stemmed from a background process. These are investigative hypotheses, not conclusions.

### 10.2. Preservation and Collection

The coordinator opens an incident ID, requests holds on corresponding recordings and audits, and checks whether access is still active. If ongoing harm exists, the team contains per authorized privileges while documenting impact on evidence collection.

Collectors acquire the native session recording, segment metadata, export job details, requests/approvals, JIT grants, and credential references. The database team preserves query audits, connection IDs, client/app names, and timestamps; the endpoint team captures process traces on the jump host. The IdP provides authentication events for correlation.

Each source receives a separate Evidence ID rather than merging into a single file that obscures provenance. Acquired copies are hashed upon intake, re-verified on transfer, and logged in custody records.

### 10.3. Discovered Limitation

The recorder exhibits a 12-second connection drop. Database audits record a successful query nearby, yet cannot yet be definitively linked to a specific process on the jump host.

An accurate record states: "Database audit recorded query Q during interval T. PAM recording has a gap in the relevant timeframe. Linkage between the database connection and PAM session is under verification."

Do not conclude "the user did not run the query because video didn't show it," nor conclude "the user ran the query" simply because the PAM account bears their name. Distinguish observations, correlations, and supported conclusions.

### 10.4. Handoff to Analysis Team

The analysis team receives working copies, the manifest, and data limitations. A clip with customer data redacted is created separately for meetings; acquired copies remain untouched in the restricted store. Every finding cites Evidence IDs, raw timestamps, and relevant sources.

The preservation step outputs a verifiable body of evidence—not an assertion that incident root cause has been fully determined.

## 11. Common Mistakes and Fixes

| Mistake | Why It Causes Problems | Fix |
|---|---|---|
| Taking only screenshots of suspicious moments | Loses before/after context, interactions, and source metadata | Keep native recordings and related sources; screenshots are derived |
| Keeping only transcoded video | Can lose metadata, segment order, or player details | Keep pre-conversion acquired copy and log derivative creation |
| Waiting for full recording before stopping harmful session | Dangerous activity can continue | Contain per urgency, log impact on evidence |
| Running investigative commands inside the suspect session | Mixes investigator actions into traces under review | Use a separate investigative admin path when feasible, mark all actions |
| Concluding file is "100% authentic" because hashes match | Hashes do not prove provenance or pre-acquisition completeness | Combine provenance, custody, independent audits, and trust limits |
| Hashing a file still actively written by the recorder | Hash changes as new content arrives | Acquire stable snapshots/exports and record coverage time |
| Redacting directly on the acquired copy | Destroys original content needed for re-verification | Redact on derived copies, keep source links and separate hashes |
| Using display names for attribution | Names can change, collide, or be shared | Keep stable IDs, historical mappings, and multiple correlation keys |
| Keeping encrypted files while forgetting keys | Unreadable when needed for investigation | Align key lifecycles, store references, and verify retrievability |
| Applying holds only to video files | Metadata, audits, object versions, or keys can still disappear | Scope holds across the entire required evidence package |
| Editing the manifest to match an altered copy | Erases discrepancy traces and undermines custody history | Quarantine altered copy, version manifests, and create new records |

## 12. Self-Practice Exercise

### 12.1. Prepare Synthetic Data

Use synthetic lab data: a sample recording containing no real secrets, a session metadata file, several authentication/approval audit lines, and target resource logs. Introduce a noted recording gap to practice documenting limitations.

Frame a narrow investigative question: "Which identity received the session, under what scope, and how does it relate to activity on the target resource?" Do not pre-judge user fault.

### 12.2. Tasks to Perform

1. Assign a case ID and Evidence IDs for each artifact.
2. Record sources, timeframes, collection methods, sizes, and SHA-256 hashes into a manifest.
3. Copy the acquired set to a working area; verify hashes for every file between both areas.
4. Create a short transcript or clip as a derived artifact, retaining source references.
5. Build a timeline with raw timestamps, normalized UTC, and explicit clock assumptions.
6. Draft a working-copy handoff record for a simulated analyst role.
7. Alter one byte in a separate test copy and observe hash verification failing; leave the acquired set untouched.
8. Write two commentary paragraphs: what evidence supports, and what remains unknown due to data gaps.

### 12.3. Self-Evaluation Criteria

The exercise succeeds when another person can use the manifest to identify every artifact, verify integrity of handed-off copies, trace derived artifacts back to sources, and understand limitations. The recipient should not depend on the collector's memory to explain which session a file belongs to.

If there is only a folder of files and a note saying "here is the recording," preservation is incomplete even if every file plays back cleanly.

## 13. Key Takeaways

Preserving session evidence means retaining session content, metadata, corroborating sources, and handling history. Hashes check bytes; provenance and chain of custody explain where artifacts came from and how they were handled. No single property replaces the others.

In PAM, link sessions to stable identities, granted privileges, credential references, and target resources. API flows, direct access, or activity outside recorded zones require other sources for investigation; absence on video does not prove absence of activity.

A sound evidence package keeps acquired copies intact, analyzes copies, controls access and lifecycles, and honestly describes missing data. That forms the foundation for subsequent investigation and auditing to verify results.
