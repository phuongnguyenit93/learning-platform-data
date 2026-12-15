# Forensic evidence preservation — Preserving digital evidence in account recovery incidents

## 1. Objective: preserving data and explaining its origin

When a user reports account takeover after a password reset, MFA reset, or replacement passkey registration, the question is not merely "are there logs?" Responders need to determine where data came from, when it was collected, what transformations it underwent, and whether it retains enough context to evaluate a security action.

**Forensic evidence preservation** is the process of identifying, collecting, and protecting relevant data so its integrity, provenance, and handling can be re-examined. In this lesson, the scope is incidents involving account recovery systems; it is not a guide to independently investigating every related device or external account.

Typical questions requiring supporting data:

- Who or which component initiated the recovery request?
- Which type of evidence did the system request and accept?
- How were tokens or recovery grants issued, used, cancelled, and expired?
- Were contact channels, MFA, or passkeys changed before or after that process?
- Which sessions still held privileges after credentials changed?
- Which policy version, configuration, and application code version governed the decision?
- What data did operational response actions modify?

A single successful export does not answer all those questions. Data may be missing pages, time-skewed, reflect only current state, or originate from a tampered component.

NIST SP 800-61 Rev. 3 emphasizes protecting the confidentiality, integrity, and provenance of response records, and acquiring incident data per organizational preservation and retention procedures. See [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final). The illustrative workflow below concretizes those objectives for the account recovery domain.

## 2. Distinguishing investigative evidence from recovery authorization evidence

In the account recovery module, the word "evidence" has two meanings easily confused.

**User verification evidence** is what policy can use to decide a recovery action: recovery codes, valid challenges, identity verification outcomes, or an accepted combination of factors.

**Investigative evidence** is data used to reconstruct and evaluate an incident: code issuance records, verifier outcomes, MFA change history, audit events, or provider exports.

An audit event reading `VERIFIED` does not turn whoever submits that record into the account owner. A seized file containing reset tokens must likewise never be used as a login tool to "double-check."

Preserving data is not synonymous with confirming its contents are truthful. Distinguish:

| Property | Question to answer |
|---|---|
| Integrity | Did the artifact's bytes change compared to the recorded baseline? |
| Provenance | Which system, service account, and object version did the artifact come from? |
| Source trustworthiness | Could the source have been altered, forged, or impacted by the incident? |
| Completeness within scope | Are all required pages, partitions, time ranges, and fields present? |
| Chain of custody | Who received, copied, transformed, or transferred the artifact? |
| Time semantics | Are timestamps in the data when the event occurred, was received, or was exported? |
| Confidentiality and privacy | Who is permitted to view the data and which derivatives may be shared? |

Checksums support byte integrity verification. They do not prove which account performed an action, that data was unaltered prior to collection, or that an export contains every event.

## 3. Defining scope and acquisition responsibilities

Before collecting, establish an incident reference and working scope per the organization's response procedure. Example:

```text
Case reference: IR-RECOVERY-DEMO-17
Tenant scope: tenant-blue
Account scope: account-ref-17 and identified linked objects
Initial time window: a clearly bounded time range
Sources: recovery service, authentication audit, provider, control plane
Collector: managed response identity
Custodian: person or team responsible for the evidence store
```

This is synthetic illustrative data, not information from an ongoing incident.

Roles can be divided as follows:

- Incident lead sets priorities, scope, and coordination decisions with containment.
- Collector performs acquisition and records methodology, outcomes, and limitations.
- Evidence custodian manages storage, access permissions, and transfers.
- Analyst works on copies and documents transformations and inferences.
- System/provider owning teams support snapshots or exports per agreement.
- Teams overseeing legal, privacy, and retention requirements define corresponding constraints when needed.

Not every incident requires the same level of formality. Yet having scope, handler identities, and action histories allows re-checking data quality. Never infer a universal legal policy or retention period across all organizations.

If an admin account or logging system may be compromised, record that risk in the source dossier. A collector holding valid credentials does not make data from an altered source unconditionally trustworthy.

## 4. Mapping data to preserve in account recovery

Select sources by investigative question rather than defaulting to copying all user data.

| Source | Useful data | Limitations to record |
|---|---|---|
| Recovery attempt | Tenant/account binding, purpose, generation, status, expiry | Current record may have overwritten state transition history |
| Token/grant metadata | Safe identifiers, issue/use/cancel times, scope, version | Raw tokens are not needed to evaluate every event |
| Policy and configuration | Policy version, feature flags, cooldowns, fallback rules | Current config may differ from incident time |
| Authentication audit | Evidence type, decision, actor, correlation reference | Self-reported fields or freeform messages do not equal an authenticated actor |
| Outbox/inbox/queue | Operation, delivery status, retries, callback deduplication | Reading a queue directly can alter visibility or acks |
| Provider | Request/event IDs, timestamps, provider account, outcome type | Accepted, delivered, and verified have different meanings |
| Credential lifecycle | Password changes, MFA/passkey additions/deletions, recovery channel edits | A change does not prove authorization by the account owner |
| Session | Session issuance, refresh, auth version, revocation requests and outcomes | Logging "revocation requested" does not prove all sessions lost access |
| Access and control-plane logs | Admin actions, deploys, permission edits, key/config changes | Proxies, NAT, or shared accounts can limit actor attribution |
| User support | Tickets, approval decisions, permitted verification data | May contain personal data and non-distributable info |
| Build and deployment | Deployed artifact/version, related config, migrations | Latest repository state is not necessarily what ran during the incident |

Critical evidence often lies in the **links** across sources: which attempt created which provider operation, which evidence produced which grant, which grant authorized credential changes, and which sessions persisted afterward.

### Do not overlook changes preceding the main event

An attacker may change the recovery email or add an authenticator before invoking the recovery flow. An investigation window starting only when the user received a notice can miss preparation steps.

Expand scope based on grounds and procedure, documenting the rationale. Do not assume every account in the same tenant is in scope just because they share a provider.

### Evidence of absent events also needs context

Not finding a session revocation event could mean it was never emitted, was deleted, sits on another shard, or fell outside the query used. State coverage and limitations clearly before concluding "no revocation occurred."

## 5. Prioritizing volatile or mutable data

Acquisition order depends on investigative value, risk of data loss, service impact, and available methods. There is no rigid order fitting every architecture.

| Data | Loss/mutation mechanism | Preservation preparation action |
|---|---|---|
| Cache/TTL records | Natural expiration or eviction | Determine TTLs; export/snapshot within scope if permitted |
| Ephemeral queues and in-flight state | Ack, redelivery, lease expiry | Use suitable observation/snapshot mechanisms; note side effects |
| Log rotation | Files rotated or deleted | Identify segments and central storage sources |
| Provider history | Short retention, async exports | Request early preservation/export via designated contacts |
| Runtime state | Restarts or deploys wipe state | Collect targetedly if needed and safe tooling exists |
| Config/feature flags | Modified during containment | Record before/after versions alongside control-plane audits |
| Session and token metadata | Revocations or cleanup alter state | Capture needed state when feasible, paired with containment actions |
| Database history | Compaction, cleanup, record overwrites | Select snapshots, changelogs, or appropriate archives |

Memory dumps can contain live tokens and credentials, multi-user data, and out-of-scope info. They are not a default step for every recovery incident. If needed, targeted purpose and handling procedures are required.

Do not prolong an attacker's access just to get a "pretty" capture. Preservation and isolation must coordinate: capture a fast minimal set while documenting the impact of credential or session revocations.

## 6. Auditable acquisition workflow

An acquisition is a distinct data capture with its own ID, scope, and outcome. Exporting the same source twice at two timestamps should yield two acquisition records, even if contents are nearly identical.

An illustrative flow:

```mermaid
flowchart LR
    S[Identified source and scope] --> A[Logged acquisition]
    A --> M[Protected capture]
    M --> H[Fingerprint and manifest]
    H --> V[Post-storage verification]
    V --> C[Chain of custody and transfer]
    M --> W[Working copy]
    W --> D[Analysis and derivatives]
```

### Step 1: record initial baseline

Record case ID, evidence ID, collector, purpose, start time, source, service account used, and known ongoing changes. If using tools, save tool names, versions, and run modes needed for reproducibility.

Never write collector access keys, passwords, or bearer tokens into command logs or manifests. Recording a reference to a managed identity suffices for most reconciliation needs.

### Step 2: pin source identification

Depending on the system, record source locators including cluster/region, tenant, dataset, object key, object version, snapshot ID, partition, or export job ID.

A filename like `recovery-log.json` does not uniquely identify a source if multiple copies share the name. A path may point to different content after overwrites; versions or snapshot references distinguish them.

### Step 3: record export conditions

Save queries, filters, time windows, timezones, sort orders, page sizes, schema/API versions, and consistency modes where applicable. If a query contains sensitive data, store it in a dossier section with matching access controls.

Use clearly bounded time intervals, such as inclusive start and exclusive end. Avoid vague descriptions like "morning logs" or "all recent events."

### Step 4: collect data and record all limitations

Record page/object/byte counts received, warnings, page tokens, network errors, and completion time. For async export jobs, preserve job references and final statuses.

If a page fails, mark the acquisition partial. Do not flip it to complete just because a non-empty file downloaded.

### Step 5: protect the capture, build manifest, and verify

Compute fingerprints per defined method, store artifacts in a controlled vault, read back, and compare. Manifests also need protection; a checksum sitting next to a file in a world-writable folder creates no trust anchor.

### Step 6: create working copies

Analyze on copies linked back to the original evidence ID. If parsing, reformatting, filtering, or redacting is needed, each derivative gets its own transformation description and fingerprint.

NIST SP 800-86 presents principles for documenting processing, verifying integrity, and working on copies in forensic workflows. Because it was published in 2006, apply its sound principles rather than copying outdated tool or algorithm choices into modern designs. See [NIST SP 800-86](https://nvlpubs.nist.gov/nistpubs/legacy/sp/nistspecialpublication800-86.pdf).

## 7. What is the "original" for cloud and application data?

For logs or SaaS data, direct physical media access rarely exists. Captures may be bytes of an object version, provider-supplied export responses, or logical database snapshots.

Name artifacts accurately:

```text
Acquired object version
Provider export response
Database snapshot export
HTTP callback bytes as received
Derived normalized event table
Analyst timeline
```

Do not call a filtered CSV a "raw full-system image." Do not treat dashboard screenshots as full substitutes for exports with metadata and queries; screenshots add visual context yet usually lack data needed for reconciliation.

### Preserve bytes of what was collected

Semantically identical JSON can differ in whitespace, key order, encoding, or line endings. If an acquisition is a JSON response, keep the received bytes as the artifact; parsers can produce a separate derivative.

If callbacks sign raw bodies, parsing and re-serializing can break contract signature verification. Preserve the body and required verification metadata within permitted scope. Do not put webhook signing secrets into widely shared manifests.

A "signature verified" result needs source attribution, timestamp, and key version/reference. If key rotation later removes independent verification capability, note the limitation; never infer an arbitrary payload is authentic merely from a `verified=true` field.

### Repeated exports are not guaranteed identical

Sources still ingesting events can change between two exports. Differing digests do not automatically prove tampering. Reconcile object versions, snapshots, watermarks, and query scopes first.

ETags or version names help identify objects per service contract, yet never assume ETags equal SHA-256 or content checksums across every platform.

## 8. Consistency, pagination, and changing data

A common mistake is collecting multiple tables or pages at different times and reasoning as if they represent a single instant.

Example:

```text
T1: Export recovery_attempt shows state=VERIFIED.
T2: A request consumes the grant and changes MFA.
T3: Export recovery_grant shows state=CONSUMED.
T4: Export session shows part of sessions revoked.
```

Each artifact may be accurate at its individual capture time, yet together they do not form an atomic snapshot of the entire flow. Reports must preserve this context.

### Select fitting consistency modes

If transaction snapshots, database snapshots, or watermarked exports exist, record references and semantics. For read replicas, record known lag or replication position info if provided.

When a shared snapshot is impossible, record each source's acquisition window and limitations when joining them. Never "fix" captures to make states look consistent.

### Pagination must be verifiable

For paginated APIs, save proof of reaching the end within query scope. Check for duplicates, missing pages, search engine limits, and source mutations between pages.

Do not assume `totalCount` from a live-updating backend equals the exact downloaded record count. Understand count, ordering, and cursor contracts.

An acquisition can be complete within a declared snapshot without covering all incident data. Distinguish **complete acquisition within scope** from **complete investigation**.

### Queues and callbacks need fitting collection methods

Ordinary message-receive calls can alter leases or visibility, or even ack/delete messages. Pick investigative mechanisms like snapshots/exports or event copies when available; if an action has side effects, document them and coordinate with system owners.

Similarly, never call token-consumption or recovery-completion endpoints just to inspect state. Use read-only sources or appropriate metadata; investigative actions must never mint new credentials or sessions.

## 9. Fingerprints: protecting bytes without replacing provenance

A cryptographic fingerprint enables comparing artifacts across handling stages. For instance, using SHA-256 per system policy to record algorithm, digest, and byte count.

Clarify what the fingerprint is computed over:

```text
Artifact A: acquired raw export bytes
Artifact B: compressed archive containing A and metadata
Artifact C: ciphertext of B
Artifact D: normalized data table derived from A
```

Each artifact has its own digest. B and C do not share A's digest; that does not prove A was altered. Manifests must document relationships between artifacts and corresponding transformation steps.

### Trust anchor for digests

Anyone able to edit a file could also edit an unprotected manifest and checksum alongside it. Depending on design, use role-separated vaults, protected versioning, signatures, or sealing mechanisms per organizational procedure.

Hash chains or signatures help detect certain tampering while verification anchors and keys remain trusted. They do not prove source content is truthful, collection was complete, or a logged actor corresponds to a specific human.

Do not embed a manifest's own digest inside the same manifest and treat it as a complete seal. Put the manifest's digest/signature in a separate seal record protected by design.

### Java example computing a byte stream's fingerprint

The following uses Java 17 and JUnit 5. It does not open production files, copy evidence, or perform a full forensic workflow. It only illustrates computing digests, counting bytes, and failing to report success on read errors.

```java
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class EvidenceFingerprintTest {
    record Fingerprint(
            String algorithm,
            long byteCount,
            String hexDigest) {}

    static Fingerprint fingerprint(InputStream input)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        long byteCount = 0;

        for (int count; (count = input.read(buffer)) != -1;) {
            digest.update(buffer, 0, count);
            byteCount = Math.addExact(byteCount, count);
        }

        return new Fingerprint(
                "SHA-256",
                byteCount,
                HexFormat.of().formatHex(digest.digest()));
    }

    @Test
    void emptyInputMatchesTheKnownSha256Value() throws Exception {
        try (var input = new ByteArrayInputStream(new byte[0])) {
            Fingerprint result = fingerprint(input);

            assertEquals(0L, result.byteCount());
            assertEquals(
                    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca"
                            + "495991b7852b855",
                    result.hexDigest());
        }
    }

    @Test
    void anExactCopyHasTheSameFingerprint() throws Exception {
        byte[] acquired = { 1, 2, 3, 4, 5 };
        byte[] workingCopy = Arrays.copyOf(
                acquired, acquired.length);

        try (var first = new ByteArrayInputStream(acquired);
             var second = new ByteArrayInputStream(workingCopy)) {
            assertEquals(
                    fingerprint(first),
                    fingerprint(second));
        }
    }

    @Test
    void aChangedByteIsDetectedByComparison() throws Exception {
        byte[] acquired = { 1, 2, 3, 4, 5 };
        byte[] changed = Arrays.copyOf(
                acquired, acquired.length);
        changed[2] = 9;

        try (var first = new ByteArrayInputStream(acquired);
             var second = new ByteArrayInputStream(changed)) {
            assertNotEquals(
                    fingerprint(first).hexDigest(),
                    fingerprint(second).hexDigest());
        }
    }

    @Test
    void aReadFailureDoesNotReturnACompletedFingerprint() {
        InputStream failingInput = new InputStream() {
            @Override
            public int read() throws IOException {
                throw new IOException("Synthetic acquisition failure");
            }
        };

        assertThrows(
                IOException.class,
                () -> fingerprint(failingInput));
    }
}
```

Callers are responsible for closing streams and choosing stable sources. If a source file mutates mid-read, returning a digest does not prove an atomic snapshot. Proper acquisition methods and source versioning belong at the layer above.

These tests verify the helper's behavior in the example. They do not verify manifest protection, collector authorization, or whether all export pages downloaded.

## 10. Manifest: describing an artifact enough to verify again

A manifest binds an artifact to its source, acquisition, and handling constraints. The example below illustrates schema only; the digest field is a placeholder, not a computed result.

```json
{
  "schemaVersion": 1,
  "caseId": "IR-RECOVERY-DEMO-17",
  "evidenceId": "EV-001",
  "artifactRole": "ACQUIRED_EXPORT",
  "source": {
    "systemRef": "recovery-audit-service",
    "tenantRef": "tenant-blue",
    "datasetRef": "recovery-events",
    "snapshotRef": "snapshot-demo-91",
    "exportJobRef": "export-demo-42"
  },
  "scope": {
    "queryRecordRef": "QUERY-001",
    "startInclusiveUtc": "2030-01-01T01:30:00Z",
    "endExclusiveUtc": "2030-01-01T03:00:00Z"
  },
  "acquisition": {
    "collectorRef": "responder-collector-3",
    "toolRef": "approved-export-tool",
    "toolVersion": "demo-version",
    "startedAtUtc": "2030-01-01T03:05:00Z",
    "completedAtUtc": "2030-01-01T03:06:00Z",
    "status": "COMPLETE_WITHIN_DECLARED_SCOPE",
    "pageCount": 4,
    "recordCount": 217
  },
  "integrity": {
    "algorithm": "SHA-256",
    "hexDigest": "<computed-64-hex-character-digest>",
    "byteCount": 58312
  },
  "storage": {
    "objectRef": "evidence-object-001",
    "versionRef": "object-version-demo-7",
    "classification": "RESTRICTED_INCIDENT"
  },
  "limitations": [
    "Completeness applies to the declared snapshot and query scope"
  ]
}
```

Counts and timestamps in the example are synthetic data. In real workflows, never mark `COMPLETE` unless `pageCount` or job status is verified.

A good manifest avoids two extremes: lacking reproducibility details and containing excessive secrets. Detailed queries, account identities, or identifying data can live in linked dossiers with fitting permissions instead of being copied into every shared manifest.

### Derivatives have their own manifests

For example, `EV-001-D1` is JSON normalized from `EV-001`. The derivative record needs additionally:

```text
parentEvidenceId
parentArtifactVersion
transformationMethod
toolVersion
transformationParametersRef
createdBy
createdAt
outputFingerprint
knownLossesOrRedactions
```

If events were sorted chronologically, timezones converted, or fields dropped, document it clearly. Another analyst needs to know why the derivative's digest differs from the acquisition's digest.

These links also verify which artifacts back report conclusions, rather than relying on manually edited tables with no lineage.

## 11. Chain of custody: recording management and transfers

**Chain of custody** is the record of who held responsibility and how/when evidence was accessed, handled, or transferred per applicable procedure.

In digital environments, this can cover artifact acquisition, vault ingestion, copying, analyst assignment, authorized external export, or archive transfer—not merely a "current owner" column.

| Milestone | Information to record |
|---|---|
| Acquisition | Evidence ID, source, collector, timestamp, method |
| Seal/store | Fingerprint, manifest reference, object version, verifier |
| Transfer | Sender/receiver, purpose, artifact scope, timestamp |
| Receipt verification | Received digest/version and comparison outcome |
| Analysis | Copy used, tools, operations, and related outputs |
| Correction | Added or corrected info, actor, justification |
| Retention/disposition | Retention/transfer/disposal decision per policy and accountable owner |

NIST describes evidence management as protecting evidence from compromise or degradation during handling and tracking custody. See [NIST Evidence Management](https://www.nist.gov/forensic-science/interdisciplinary-topics/evidence-management). Formality and recording specifics must suit incident type and organizational procedure.

### Never overwrite history to fix mistakes

If a timestamp or tool name was recorded wrongly, create a correction record specifying old info, right info, and basis. Never silently alter acquisition records to make timelines look tidy.

If a transfer fails or digests mismatch, record the failure state and retain data for root-cause analysis. Do not delete the discrepant copy and swap in a good one without leaving a trace.

### Access also needs controls

Analysts do not need permission to modify original captures. A broad shared path is inappropriate merely because files are encrypted at the primary store.

Govern read permissions, downloads, signed URL generation, exports, and retention admin actions. Unmanaged personal copies can defeat the purpose of a central evidence vault.

## 12. Reconstructing timelines without altering raw data

In recovery incidents, the same action can have multiple timestamps:

```text
eventTime: when the source reports the event occurred
receivedAt: when the system received the event
persistedAt: when data was durably written
exportedAt: when the source generated the export
acquiredAt: when responders collected that export
```

Never collapse all of them into one `timestamp` column and sort.

If sources have differing timezones or precision, keep raw values and add a normalized column in derivatives. Record conversion methods, timezones used, and known clock skew. Never fabricate millisecond precision when sources only offer second-level precision.

### Receipt time does not replace occurrence time

A verification callback may arrive after an attempt was cancelled. Timelines must show all of:

- When the provider claims verification happened.
- When the callback actually reached the system.
- When the attempt transitioned state per local source.
- Which information policy decisions used.

Do not use provider-reported timestamps to erase local evidence that an attempt was already terminal at processing time. Conversely, do not treat a late-received callback as proof the provider produced the result after cancellation without supporting data.

### Display order is not always causal order

Asynchronous logs, clock skew, and ingestion delays can invert positions. Use trustworthy links like operation IDs, transaction references, generations, and event sequences when source contracts provide them.

Close timestamps and a shared IP alone are insufficient to conclude the same actor or that one action caused another. Separate observations, inferences, and unknowns in reports.

An analytical timeline table can contain:

| Information | Meaning |
|---|---|
| Evidence reference | Artifact and supporting record location |
| Raw time | Original source value |
| Normalized time/range | Converted value or estimated interval |
| Event interpretation | Action interpretation |
| Correlation basis | Linking keys and sources |
| Confidence/limitations | Certainty level and concrete caveats |

Do not assign a blanket confidence level merely because all records have checksums. Acquisition quality and inferential strength are separate matters.

## 13. Keeping evidence confidential without damaging captures

Investigative data may hold live secrets or sensitive info already leaked in original logs. The goal is to preserve it within proper scope without creating additional leaks.

### Separating restricted copies from shareable copies

If raw artifacts contain secrets within collection scope, store them in a strictly permissioned storage tier per procedure. Produce redacted copies for analysts or reports when appropriate, documenting transformations.

Never edit raw artifacts while keeping the old digest/manifest. If a field-stripped version is needed, that is a new derivative artifact.

Keeping a sensitive original file does not mean every analyst needs to read every field. References or controlled views can answer many investigative questions.

### Do not actively create more secrets during collection

There is no need to ask users to supply passwords, passkey private keys, or still-valid recovery codes just to pad routine investigative dossiers.

To link tokens to attempts, metadata, token references, or comparisons inside a controlled environment may suffice. Never print tokens to terminals, tickets, or reports just for easier searching.

Hashing a short OTP does not guarantee anonymity because the value space is small. Pseudonymizing IDs or emails also requires assessing linkability; never treat hashing as automatic permission to share data out of scope.

### Collectors and analysis tools also produce logs

Check where tools store command history, stdout, debug output, crash reports, and automatic artifacts. An export tool might print credential-bearing URLs or response bodies on error branches.

If dossiers must retain queries or error messages containing sensitive data, place them in appropriately restricted artifacts. Operational summaries only need safe error codes and references.

Never upload raw evidence to external analysis services or send over regular chat channels for convenience. Transfer methods must stay within accepted organizational procedures and scope.

### Treat contents as untrusted data

Files, URLs, or commands appearing in logs might be attacker-supplied. Never execute scripts, open side-effecting links, or enable active content just to read evidence.

Analyze inside suitable environments with resource limits and vetted tooling. Record parser versions for reproducibility, especially on malformed or schema-variant inputs.

## 14. Coordinating containment and documenting responder actions

Evidence preservation and containment affect each other. Resetting credentials, revoking sessions, rotating keys, or disabling provider callbacks can alter the very data under investigation.

An action record should include:

```text
actionReference
authorizedResponderReference
reasonAndScope
startedAt / completedAt
targetReferences
preStateEvidenceReferences
requestedChange
observedResult
postStateEvidenceReferences
knownCollectionImpact
```

If pre-state cannot be captured because ongoing impact must be stopped immediately, document the reason and potential data loss window. Never fabricate a snapshot or record pre-capture when it was actually taken afterward.

### Account-recovery-specific changes

- Cancel or invalidate linked attempts, tokens, and recovery grants.
- Revoke sessions or increment auth version per system mechanism.
- Suspend authenticators suspected compromised.
- Inspect recovery channels and new enrollments.
- Rotate provider credentials or callback configs when impacted.
- Restrict risky recovery paths while preserving controlled support methods.

These are action categories that may appear in playbooks; not a checklist applied blindly to every incident.

Never automatically restore old emails, phone numbers, or authenticators just because they once existed. They may have been lost or changed for security reasons. Returning access to account owners still requires appropriate policy and verification.

### Record execution outcomes, not just intent

An audit event "session revocation requested" is evidence of a request. Evaluating effectiveness requires session-service processing data, auth version states, or permission-check outcomes performed per procedure.

If revocation is asynchronous, retain references to outboxes/queues and processing states. Never treat an admin API's HTTP 200 as proof all remote sessions stopped.

Likewise, a provider accepting an email send request does not prove the notice reached the user, and reaching an address does not prove the account owner controls it.

## 15. Evidence vaults, retention, and readability

An appropriate vault must protect content, manifests, and long-term verifiability.

Properties to consider:

- Encryption in transit and at rest, with corresponding key management.
- Role-separated read/write/delete permissions.
- Versioning or mechanisms restricting edits/deletions as appropriate.
- Independent auditing of access and administrative actions.
- Backups/recovery included inside the protection boundary.
- Retention policies and legal/case holds clearly linked.
- Format readability and future fingerprint verification capability.

An "immutable" or read-only flag does not solve everything alone. Understand admin permissions, retention editability, key states, version scope, and other copies.

Encryption also does not substitute for access control. If the same role can read ciphertext and fetch keys, evaluate separation against the organization's model.

### Keeping files while losing keys still means losing usability

Track key rotation/revocation and evidence retention periods. Maintain decryption/verification capability per policy; never pack private keys or admin secrets into shared bundles to "ensure it opens."

If artifacts are signed, preserve verification components and context per design. A currently valid signature does not automatically describe all historical trust states.

### Format conversion requires provenance

If changing formats or adding fingerprint algorithms later, keep old artifacts per policy and record a new transformation/verification record. Never silently overwrite and reuse an old evidence ID for different content.

Bytes of compressed containers or ciphertexts can vary across valid generations. Preserve digests of the exact stage and relationships to inner data rather than forcing every export or encryption run to yield identical digests.

End of retention also requires a documented decision and record per procedure. Never delete evidence just because an incident ticket closed, and never retain all personal data indefinitely just because an incident once occurred.

## 16. Testing preservation capability before an incident

Forensic readiness is the ability to generate and collect needed data during an incident. It can be tested using synthetic fixtures in isolated environments without waiting for a real account takeover.

An exercise might generate:

```text
1. Synthetic account with MFA.
2. Recovery attempt with fixed generation and policy version.
3. A provider operation and delayed callback.
4. A valid grant consumed.
5. Authenticator change and session revocation request.
6. A containment action by a test responder.
7. Export set, manifests, working copies, and derived timeline.
```

Oracles are not just counts of generated files. One must prove each decision links back to collected sources and explain limitations.

| Test scenario | Required outcome |
|---|---|
| Exact artifact copy | Digest and byte count match, with receipt verification |
| Flip one byte in copy | Mismatch detected, status logged, not silently replaced |
| Export fails mid-way | Acquisition accurately marked partial/failed; collected part still managed |
| Pagination misses one page | Acquisition not certified complete |
| Source version changes | Two acquisitions distinguished; tampering not concluded solely from differing digests |
| Timezone normalization | Original preserved; derivative documents transformation |
| Redaction for report | Raw artifact not overwritten; derivative has its own fingerprint |
| Unauthorized role downloads file | Access denied with appropriate audit entry |
| Transfer to another vault | Receiver reconciles version, digest, and scope |
| Manifest modified | Design's protection/sealing mechanism detects alteration |
| Restore from backup | Artifact readable and reconcilable against protected baseline |
| Tool parses malformed data | Does not execute content, lose artifacts, or leak secrets |

A passing hash utility does not prove the whole workflow passes. Test manifest storage, collector identity, completeness, and transfers too.

### Practicing with missing evidence

Deliberately drop a source or skew a clock in a fixture. Analysts must document "insufficient grounds" rather than fabricating a tidy complete timeline.

A good readiness exercise also measures time to locate data, sources nearing retention expiry, accountable owners, and collection costs. Data that exists yet cannot be located before deletion remains an operational gap.

## 17. Incident analysis example: new MFA appears after recovery

Suppose a synthetic account owner reports their old MFA stopped working and an unexpected recovery notice arrived.

Artifacts can be organized as:

| Evidence ID | Artifact | Question supported |
|---|---|---|
| EV-001 | Snapshot export of recovery events | Which states did the attempt traverse? |
| EV-002 | Grant metadata and consumption history | Which privilege was issued and for what purpose? |
| EV-003 | Provider operation/callback export | Which external outcomes bind to which operations? |
| EV-004 | Credential/enrollment audit | Which authenticators were added/removed and which actor logged? |
| EV-005 | Session/auth version evidence | How were session privileges modified? |
| EV-006 | Policy/config at relevant time | What conditions did the system intend to require? |
| EV-007 | Control-plane and responder actions | Which changes did responders or admins execute? |
| EV-008 | Tickets and permitted user info | User report and when they noticed the event |

This is an illustrative inventory. It does not imply every source is guaranteed to retain data or every organization uses the same schema.

### Separating observations from inferences

An appropriate record:

```text
Observations:
  EV-001 shows attempt A reached state VERIFIED under policy P.
  EV-002 records grant G consumed for purpose MFA_REBIND.
  EV-004 records a new enrollment linked to transaction T.

Inference under test:
  Chain A -> G -> T may explain the MFA replacement.

Undetermined:
  Whether the actor was the account owner.
  Whether the channel receiving evidence was compromised.
  Which attacker sessions stayed active during the lag window.
```

Never turn "system accepted evidence" into "account owner approved." Additional data is needed on evidence origin, contact channel changes, risk evaluation, and abuse indicators.

If EV-003 only reports `DELIVERED`, do not treat it as user verification. If EV-005 only shows a revocation command without outcome, note revocation effectiveness is unverified.

### Reconciling against policy and deployed version

If policy requires a cooldown yet the timeline shows early grant usage, check:

- Which policy version actually applied.
- Time interpretation and clocks.
- Designed exceptions/fallbacks.
- Config or feature flag changes.
- Data gaps and individual event semantics.

An anomaly justifies expanding analysis, not automatically concluding root cause. Keep links to artifacts and queries so others can re-verify.

## 18. Dossier handoff and preservation closure criteria

A useful handoff package typically includes inventory, shareable artifacts, manifests, seal/verification records, custody history, derivatives, and limitation lists. Never just send an unattributed ZIP file.

Example summary section:

```text
CASE_ID=IR-RECOVERY-DEMO-17
SCOPE_REFERENCE=SCOPE-001
EVIDENCE_INVENTORY_REFERENCE=INVENTORY-001
ACQUISITION_COMPLETENESS=<per-artifact-status>
INTEGRITY_VERIFICATION=<per-artifact-result>
CUSTODY_RECORD_REFERENCE=CUSTODY-001
RESTRICTED_ARTIFACTS=<references-only>
DERIVED_ARTIFACTS=<references-only>
KNOWN_GAPS=<references-to-limitations>
CONTAINMENT_ACTIONS_REFERENCE=ACTIONS-001
RETENTION_OWNER=<responsible-role-reference>
HANDOFF_RECEIPT=<verified/pending/failed>
```

This is an illustrative schema, not a report of a completed real investigation.

Before closing a preservation pass, verify artifacts are readable, digests match protected baselines, acquisition statuses accurately reflect errors/gaps, and recipients understand scope and limitations.

If a source no longer holds data, document the non-acquisition and its basis. Never fabricate speculative reconstructions and place them among raw evidence.

Successful preservation means relevant data has been managed so provenance, integrity, and handling can be re-examined within declared scope. It does not automatically mean the perpetrator, root cause, legitimate account owner, or every incident impact has been determined.
