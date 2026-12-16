# Reporting Recovered Data and Unconfirmed Portions

After a crash, the mere fact that an application restarts successfully does not prove all data was recovered. Recovery may have replayed committed transactions, discarded an incomplete journal tail, restored certain files from backup, and discovered records lacking sufficient proof of integrity. If it reports only "recovery succeeded," operators cannot tell which data was verified, which was reconstructed, and which remains inconclusive.

A proper recovery report must document **verified data**, **replayed or reconstructed data**, **transactions excluded per protocol**, and **unconfirmed portions**. The report must specify the last safe boundary, processed generations/LSNs, evidence sources, checked counts, remaining errors, and application impact.

In durable file persistence, this report is an essential part of operational recovery. It helps teams decide whether to open the service, rerun recovery, rebuild indexes, restore from backup, or keep part of the data read-only for investigation. The objective is stating accurately what the system knows and does not know, without assuming unconfirmed data is necessarily lost.

## 1. Why Report Unconfirmed Portions Too?

Suppose an application stores data in segments and uses a journal to record transactions:

~~~text
store/
  generations/
    generation-000120/
  journal/
    journal-000081.log
    journal-000082.log
  backups/
  recovery/
~~~

After a power outage, recovery may:

- Read checkpoint generation 120 and verify its manifest.
- Replay transactions with valid `COMMIT` after the checkpoint.
- Discard a final journal record truncated mid-write.
- Stop scanning upon hitting a bad checksum mid-journal.
- Find a segment holding records without commit proof.
- Fail to open a backup file due to a device error.

If the report simply outputs `SUCCESS`, these vastly different scenarios are hidden. Active state may have been rebuilt while a sequence gap remains unverified. Conversely, a record absent from an index is not necessarily lost; it may simply not have been replayed yet or the index may need rebuilding.

Recovery must answer at least four questions:

1. Which data did the system verify, and on what evidence?
2. Which transactions were replayed, skipped, or undone?
3. Where lies the last boundary the system can prove consistent?
4. Which portions remain unconfirmed, why, and what next actions are required?

## 2. Distinguishing Transaction State from Data State

Do not collapse these distinct concepts into a single "recovered records" counter:

| Concept | Meaning |
|---|---|
| Committed | Journal holds a valid `COMMIT` decision for the transaction |
| Replayed | Recovery applied redo operations from journal/checkpoint |
| Undone | Recovery reverted operations of an uncommitted transaction per protocol |
| Published | The generation holding new state was published via the active pointer |
| Verified | Data passed defined integrity and consistency checks |
| Reconstructed | Data was rebuilt from backup, replica, or authoritative source |
| Unconfirmed | Insufficient evidence to confirm final content or state |

A transaction may be `COMMIT`ted yet unpublished when the process died. Recovery can replay/publish it afterward. Conversely, a new file may exist while its transaction lacks `COMMIT`; never count it as committed merely because the file sits on disk.

Report separately:

- Number of committed transactions identified.
- Number of redo transactions applied.
- Number of undo transactions completed.
- Number of duplicate transactions skipped via idempotency.
- Published generation.
- Number of records/files checked and verified.

These metrics measure different actions and need not equal one another.

## 3. Classifying Data Outcomes

A clear taxonomy helps callers and operators gauge trustworthiness:

| Label | Meaning | Usable as Confirmed Data? |
|---|---|---|
| `VERIFIED` | Readable, valid format, valid checksum, valid references, passes required invariants | Yes, within the scope of stated checks |
| `REPLAYED_VERIFIED` | Replayed from transactions with valid commit proof, and post-replay state verified | Yes |
| `RECONSTRUCTED_VERIFIED` | Rebuilt from backup/authoritative source and passed validation | Yes, provided source and differences from original are noted |
| `UNCONFIRMED` | Artifacts or traces exist, yet proof of commit, completeness, or consistency is lacking | Must not be asserted as canonical state |
| `UNAVAILABLE` | Required data is missing/corrupted without a trustworthy recovery source | No |
| `EXCLUDED` | Excluded from final state per protocol, e.g., uncommitted or duplicate transactions | Not counted as active data |

`UNCONFIRMED` is not synonymous with `UNAVAILABLE`. Data may still reside on disk while its owning transaction or commit status remains undetermined. Never label data "lost" when evidence shows only "unconfirmed."

## 4. Evidence Levels

Reports should state clearly why data is trusted. Evidence levels can be defined as:

| Level | Evidence | Permitted Conclusion |
|---|---|---|
| A — Full | Valid commit record, artifacts present, checksums match, records/indexes and invariants pass | Confirmable within check scope |
| B — Verified reconstruction | Backup/replica source verified, restore completed, data passes validation | Confirmable as reconstruction from stated source |
| C — Structurally valid, missing provenance | Record parses and passes checksum, yet lacks commit marker or transaction origin | Report only as unconfirmed |
| D — Traces only | Filename, operational log, PID, or timestamp lacking verification data | Never use as proof of correctness |
| X — Contradictory | Journal, manifest, checksums, or generations disagree | Halt confirmation and investigate |

A valid checksum proves only that bytes match the digest compared against. It does not by itself prove the transaction committed, business correctness, or that the digest came from a trusted source.

Similarly, an application log stating "write complete" does not replace a forced commit record. If the system lacks required proof, the report must document that limitation instead of inferring from timestamps or filenames.

## 5. Identifying the Last Safe Boundary

Recovery reports must specify the last point the system can verify. Depending on architecture, this includes:

- Checkpoint ID and generation.
- Last journal sequence or LSN fully scanned.
- Last LSN with valid record framing and checksum.
- Last LSN of a committed and applied transaction.
- Last transaction ID successfully replayed.
- Last generation published and read back.
- Last verified segment ID, offset, or file range.

Example:

~~~text
checkpointGeneration: 120
checkpointManifestSha256: 8b2...
scanStartLsn: 880000
lastCompleteRecordLsn: 884120
lastCommittedLsn: 884096
lastAppliedLsn: 884096
firstUncertainLsn: 884121
publishedGeneration: 121
~~~

These fields are illustrative; not every system tracks all LSNs. `lastCompleteRecordLsn` may exceed `lastCommittedLsn` because the journal holds `PREPARE` or other records lacking a commit decision. `publishedGeneration` is reported only after reading back and verifying the active pointer.

If the journal contains sequence gaps or mid-file corruption, never assume records past the gap were processed. Record exact scanned ranges, stopping position, stopping reason, and unread journal segments.

## 6. Distinguishing Incomplete Tails from Mid-Journal Corruption

These two scenarios must be reported differently:

**Incomplete tail:** the final record was cut off by process/power failure. If protocol allows, recovery stops at the last valid record and discards the incomplete trailing bytes. The report must record tail start offset, trailing byte count, and last valid LSN.

**Mid-journal corruption:** a record prior to EOF has a bad checksum, invalid length, or conflicting sequence. Subsequent records must not be automatically considered scanned. Halt or switch to backup/replica recovery; never skip corrupted records and apply later records without a protocol proving independence.

Example outcome table:

| Issue | Report | Action |
|---|---|---|
| Final tail missing a few bytes | `TRUNCATED_TAIL` at specific offset/LSN | Discard tail per protocol, record boundary |
| Bad CRC mid-journal | `MID_LOG_CORRUPTION` | Stop scanning and isolate unconfirmed suffix |
| Missing journal segment | `MISSING_LOG_SEGMENT` | Locate backup/replica; never guess missing sequences |
| Duplicate sequence with different payload | `SEQUENCE_CONFLICT` | Halt recovery and investigate |
| Sequence gap disallowed by protocol | `SEQUENCE_GAP` | Flag unconfirmed range |

## 7. Verifying Data Layers After Recovery

A report should break down checks by layer rather than reporting a single blanket flag:

1. **File integrity:** files exist, sizes make sense, and checksums match.
2. **Record integrity:** framing, magic, version, length, and record checksums are valid.
3. **Journal integrity:** sequences, transaction IDs, `PREPARE`/`COMMIT`, and CRCs are valid.
4. **Index integrity:** entries point to valid segments/offsets; keys in records match index keys.
5. **Referential integrity:** relationships across records, indexes, manifests, and segments have no dangling links.
6. **Semantic integrity:** uniqueness, sequences, balances, state transitions, and business invariants hold.
7. **Publication integrity:** active pointer points to the verified generation.

A file with a matching SHA-256 can still contain bad indexes. A record with a valid CRC can still belong to an uncommitted transaction. A generation with a valid manifest can still violate business rules. Reports must show which layers ran and which did not.

## 8. Reporting Counts Without Creating False Certainty

Every counter needs an explicit scope and denominator:

| Counter | Interpretation |
|---|---|
| `recordsScanned` | Records actually read within scan scope |
| `recordsVerified` | Records passing defined checks |
| `recordsReplayed` | Records/operations applied via redo |
| `recordsReconstructed` | Records rebuilt from recovery sources |
| `recordsUnconfirmed` | Records discovered yet lacking sufficient proof |
| `recordsUnavailable` | Records known necessary yet unreadable/unrecoverable |
| `transactionsCommitted` | Transactions with valid `COMMIT` |
| `transactionsUndone` | Uncommitted transactions undone |
| `transactionsSkipped` | Transactions not applied, e.g., duplicate or aborted |

Never report `recordsVerified / recordsExpected` if `recordsExpected` is only an estimate or unknown. When denominators are uncertain, record `expectedCount: null` or `countBasis: "unknown"` instead of fabricating false percentages.

If a record is replayed and then verified, do not double-count it in unique record totals. Report action-based counters separately alongside a mutually exclusive final disposition per record.

## 9. Overall Recovery Outcome

A useful top-level status:

| Outcome | Condition |
|---|---|
| `COMPLETE` | All mandatory scopes processed and verified; no unconfirmed mandatory regions remain |
| `PARTIAL` | A consistent usable generation exists, yet one or more regions remain unconfirmed/unavailable |
| `BLOCKED` | Recovery halted due to missing sources, corruption, or conflicts needing operator action |
| `FAILED` | Could not produce a valid recovered state per protocol |

`PARTIAL` does not necessarily force taking the entire application offline. Read-only access on the verified generation may be permitted if business rules and policy allow, provided APIs without guarantees are clearly restricted. `BLOCKED` must never be turned into `COMPLETE` merely because the service process booted.

Include a separate `serviceReadiness`:

- `READY`: able to serve within confirmed scope.
- `READ_ONLY`: queries permitted only on verified data.
- `RESTRICTED`: certain tenants/shards/features locked.
- `NOT_READY`: do not open traffic until resolved.

Recovery outcome describes result quality; readiness describes permitted service behavior.

## 10. Sample Recovery Report

Example report after checkpoint 120 is verified, several transactions are replayed, and the journal exhibits an incomplete tail:

~~~json
{
  "reportVersion": 1,
  "recoveryRunId": "recovery-2026-12-09-001",
  "startedAt": "2026-12-09T02:10:00Z",
  "completedAt": "2026-12-09T02:12:18Z",
  "outcome": "PARTIAL",
  "serviceReadiness": "READ_ONLY",
  "source": {
    "checkpointGeneration": 120,
    "checkpointManifestSha256": "8b2...",
    "journalSegments": [
      "journal-000081.log",
      "journal-000082.log"
    ]
  },
  "boundary": {
    "scanStartLsn": 880000,
    "lastCompleteRecordLsn": 884120,
    "lastCommittedLsn": 884096,
    "lastAppliedLsn": 884096,
    "firstUncertainLsn": 884121,
    "publishedGeneration": 121
  },
  "counts": {
    "transactionsCommitted": 96,
    "transactionsReplayed": 94,
    "transactionsAlreadyApplied": 2,
    "transactionsUndone": 3,
    "recordsScanned": 25000,
    "recordsVerified": 24980,
    "recordsReconstructed": 0,
    "recordsUnconfirmed": 20,
    "recordsUnavailable": 0,
    "expectedCount": null
  },
  "uncertainties": [
    {
      "code": "TRUNCATED_TAIL",
      "fromLsn": 884121,
      "file": "journal-000082.log",
      "byteOffset": 99102,
      "evidence": "Header partially readable; payload and CRC incomplete",
      "description": "Final record lacks sufficient bytes for verification",
      "impact": "Cannot confirm operations residing in the incomplete tail",
      "nextAction": "Preserve original journal and reconcile against backup/replica"
    }
  ],
  "checks": {
    "manifest": "PASS",
    "fileChecksums": "PASS",
    "recordFraming": "PASS_WITH_TAIL",
    "journal": "PASS_WITH_TAIL",
    "indexReferences": "PASS",
    "businessInvariants": "NOT_RUN",
    "activePointerReadback": "PASS"
  }
}
~~~

Numbers are illustrative. In real systems, `transactionsCommitted` need not equal `transactionsReplayed` because some transactions may already reside in the checkpoint or be recognized as already applied. `recordsUnconfirmed` must tie to a concrete scope; never extrapolate that they represent total lost records.

## 11. Explicitly Documenting Unconfirmed Portions

Every uncertainty item should carry:

- Stable error code.
- Scope: transaction ID, LSN range, segment, file path, or masked record key.
- Observed evidence.
- Which checks could not complete.
- Reason: missing file, bad checksum, no `COMMIT`, unsupported schema, unreachable source, or conflict.
- Impact on data and APIs.
- Next action.
- Disposition status: open, investigating, mitigated, resolved.

Examples:

| Finding | What You May Say | What You Must Not Say |
|---|---|---|
| `PREPARE` without `COMMIT` | Transaction lacks commit proof; not applied to final state | Transaction is definitely lost |
| Segment exists with bad checksum | Segment contents cannot be verified | Every record in the store is corrupted |
| Index points to offset past EOF | Entry is invalid; requires rebuild/investigation | Record definitely exists in no source |
| Backup unreachable | That backup copy could not be verified | No other backups exist |
| Truncated journal tail | Tail lacks proof for parsing/commit | Every transaction after checkpoint is lost |
| Semantic checks not run | Business validity has not been confirmed | Data passed full validation |

Report wording should state evidence and limits. Avoid absolutes like "100% intact," "zero data loss," or "all recovered" without corresponding verification proof.

## 12. Separating Resolved Issues from Open Uncertainties

A recovery report may contain both resolved warnings and remaining uncertainties. Distinguish:

- `RESOLVED`: new evidence acquired and re-verification succeeded.
- `MITIGATED`: impact contained—e.g., disabling a shard or going read-only—while root cause remains unresolved.
- `OPEN`: not yet verified or remediated.
- `ACCEPTED_RISK`: authorized owner formally accepted documented risk; does not mean data was verified.

Never delete resolved uncertainties from history. Link to the new report/run, fresh evidence, and resolution timestamp for auditability.

## 13. Example Java Report Data Model

Using explicit types for outcome, boundary, and uncertainty avoids confusing `0` with unknown values:

~~~java
import java.time.Instant;
import java.util.List;

enum RecoveryOutcome {
    COMPLETE,
    PARTIAL,
    BLOCKED,
    FAILED
}

enum Readiness {
    READY,
    READ_ONLY,
    RESTRICTED,
    NOT_READY
}

enum DataDisposition {
    VERIFIED,
    REPLAYED_VERIFIED,
    RECONSTRUCTED_VERIFIED,
    UNCONFIRMED,
    UNAVAILABLE,
    EXCLUDED
}

record RecoveryBoundary(
        Long scanStartLsn,
        Long lastCompleteRecordLsn,
        Long lastCommittedLsn,
        Long lastAppliedLsn,
        Long firstUncertainLsn,
        Long publishedGeneration) {}

record RecoveryCounts(
        long transactionsCommitted,
        long transactionsReplayed,
        long transactionsAlreadyApplied,
        long transactionsUndone,
        long transactionsSkipped,
        long recordsScanned,
        long recordsVerified,
        long recordsReconstructed,
        long recordsUnconfirmed,
        long recordsUnavailable,
        Long expectedRecords) {}

record Uncertainty(
        String code,
        String scope,
        String evidence,
        String impact,
        String nextAction) {}

record RecoveryReport(
        int reportVersion,
        String runId,
        Instant startedAt,
        Instant completedAt,
        RecoveryOutcome outcome,
        Readiness readiness,
        RecoveryBoundary boundary,
        RecoveryCounts counts,
        List<Uncertainty> uncertainties) {}
~~~

LSN/generation fields may be `null` when unknown or indeterminate. Never substitute `0` for unknown because `0` can be a valid LSN/generation.

In real implementations, use `List.copyOf()` when constructing immutable reports, validate non-negative counters, ensure `completedAt` is not before `startedAt`, and check consistency across outcome, readiness, and uncertainties.

## 14. Checking Report Consistency

Before persisting the report, run logical checks:

- `recordsVerified` does not exceed `recordsScanned`.
- `recordsReconstructed` is tracked separately, not double-counted into `recordsVerified` unless explicitly defined.
- Counters are non-negative and do not overflow.
- `lastAppliedLsn` does not exceed scanned/committed LSN per protocol.
- `publishedGeneration` is populated only after active pointer readback and verification.
- `COMPLETE` never contains open mandatory uncertainties.
- `BLOCKED`/`FAILED` never report `READY` without explicit policy authorization.
- `expectedRecords` is populated only when expectation comes from a trustworthy source.
- Every uncertainty includes scope and next action or reason why remediation is impossible.

Never set `outcome = COMPLETE` merely because `uncertainties` is empty. Validators may not have run or sources may not have been inventoried. Reports must enumerate checks executed, skipped, and not applicable.

## 15. Example Outcome Aggregation

A simple classification function:

~~~java
static RecoveryOutcome classify(
        boolean requiredChecksCompleted,
        boolean hasOpenRequiredUncertainty,
        boolean usableGenerationPublished,
        boolean recoveryStoppedByFatalError) {
    if (recoveryStoppedByFatalError) {
        return usableGenerationPublished
            ? RecoveryOutcome.PARTIAL
            : RecoveryOutcome.FAILED;
    }
    if (!usableGenerationPublished) {
        return RecoveryOutcome.BLOCKED;
    }
    if (!requiredChecksCompleted || hasOpenRequiredUncertainty) {
        return RecoveryOutcome.PARTIAL;
    }
    return RecoveryOutcome.COMPLETE;
}
~~~

This illustrates one policy. Applications must define `requiredChecksCompleted` and `usableGenerationPublished` according to data class, RPO/RTO, and business rules. A generation may be usable for read-only yet ineligible for write traffic.

## 16. Distinguishing Unconfirmed Data from Uncommitted Transactions

A transaction with `PREPARE` and no `COMMIT` is normally treated as uncommitted per protocol. Recovery excludes it from final state. That does not mean every byte the writer wrote vanished; staging artifacts or appended records may still sit on disk.

Reports should distinguish:

- `UNCOMMITTED_EXCLUDED`: transaction excluded from canonical state because it lacked a commit decision.
- `UNCONFIRMED`: unable to establish transaction boundaries or commit proof due to corrupted/missing journals.
- `UNAVAILABLE`: data needed for canonical state is unreadable/unrecoverable.

If an uncommitted transaction nonetheless received a success response due to a bug or bad force ordering, that is a severe protocol violation. The report should flag it as a system-semantics uncertainty rather than an ordinary tail record.

## 17. Distinguishing Replayed from Published

Recovery may apply redo into a staging generation without yet swapping the active pointer. In that case:

- Transactions may be marked `REPLAYED`.
- Candidate generation may have passed validation.
- Readers still observe the old generation.
- The service must not report new data as active yet.

Record `publishedGeneration` only once the active pointer is published and read back successfully. If atomic move succeeded while directory sync failed, the report should distinguish `VISIBLE_BUT_DURABILITY_UNCONFIRMED` or an equivalent state.

Never report "recovery complete" to callers when commits are forced yet active pointers remain unverified, unless the system API explicitly defines commit acknowledgment to mean only that the commit decision is durable and readers will see it post-recovery. Document those semantics clearly.

## 18. Reporting When Using Backups or Alternate Sources

If recovery draws data from backups, replicas, or exports, record:

- Backup ID and creation timestamp from source.
- Snapshot generation or checkpoint LSN of the backup.
- Verified checksums/manifests.
- Journal range needing replay after backup.
- Which transactions came from backup vs journal.
- Whether any portions were omitted due to missing follow-on logs.
- Which data was reconstructed rather than restored byte-for-byte.
- Checks executed post-restore.

A backup with a valid checksum can still be stale. Checksums prove backup bytes match the digest, not that the backup holds the latest transactions. Establish the recovery point and the post-backup change window.

When combining multiple sources, record provenance per scope. For instance, one shard may restore from backup A and another from backup B; never stamp a single timestamp across the entire dataset if they do not share a snapshot.

## 19. Reporting Index Rebuilds

Indexes can be rebuilt from valid segments. When doing so, the report should record:

- Whether the old index generation was discarded.
- List of scanned segments.
- Any segments unreadable or quarantined.
- Count of valid records used to build entries.
- Counts of duplicate keys, tombstones, and older record versions.
- Rules used to pick active versions.
- Checksum of the new index.
- Lookup sampling or full verification outcomes.

If a segment could not be scanned, index rebuild covers only the remaining segments. Never report "index rebuilt successfully" while omitting the missing scope. Explicitly state the scope within which the new index is complete and which keyspaces remain unconfirmed.

## 20. Persisting Reports Safely

Recovery reports are operational artifacts valuable for investigation. Never overwrite previous runs' reports. Use a unique run ID and store reports in a separate audit/recovery directory isolated from source segments/indexes:

~~~text
store/
  recovery/
    recovery-2026-12-09-001/
      progress.log
      report.json
      report.sha256
~~~

Recommendations:

- Append progress events incrementally so you know how far recovery got if the process crashes again.
- Write final report to a temp file, force it, read back, and parse-verify.
- Atomically move the temp file to `report.json`.
- Sync directory metadata per durability requirements.
- Compute report checksum and store digest separately or in a trusted audit catalog.
- Restrict write/delete permissions and enforce retention on the report directory.
- Omit sensitive payloads, credentials, or unnecessary personal data.

If persisting the final report fails, never roll back recovered data just to make reporting succeed. Emit `RECOVERY_RESULT_REPORT_PENDING` over another monitoring channel and retry saving the report. Data recovery outcome and report persistence are separate states.

## 21. Example: Writing Reports via Safe Replacement

The example below assumes `reportBytes` is serialized, validated, and assigned a unique run ID. The temp file must share the target report's directory:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeReportAtomically(
        Path reportTemp,
        Path reportFinal,
        byte[] reportBytes) throws IOException {
    Path temp = reportTemp.toAbsolutePath().normalize();
    Path target = reportFinal.toAbsolutePath().normalize();
    if (!temp.getParent().equals(target.getParent())) {
        throw new IOException("Report temp must share the target directory");
    }

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(reportBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Report write made no progress");
            }
        }
        channel.force(true);
    }

    // Verify temp bytes before publishing the report.
    byte[] persisted = Files.readAllBytes(temp);
    if (!java.util.Arrays.equals(reportBytes, persisted)) {
        throw new IOException("Recovery report readback mismatch");
    }

    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

This snippet uses `CREATE_NEW` to avoid overwriting a leftover temp file from a prior attempt. Production code also needs a directory-sync adapter and policy-driven handling if target already exists. If atomic move or readback fails, preserve evidence and report the report unpublished; never claim the report is durable.

Create the per-`runId` directory via an exclusive directory-creation operation prior to writing so only one recovery worker owns that destination. Bound report size before `readAllBytes`; for large reports, stream-verify via digest instead of allocating full contents in memory.

## 22. Timestamps and Event Ordering

Timestamps help investigation yet must never serve as the sole basis for transaction ordering:

- System clocks can be wrong or adjusted.
- Multiple hosts can exhibit clock skew.
- File modification times vary in resolution.
- Copy/restore can preserve or alter timestamps.

Prefer journal sequences, LSNs, generations, and transaction IDs for logical ordering. Record timestamps in ISO-8601 UTC alongside clock/host source when comparison is needed. When exact time is indeterminate, record a range or `unknown`; never infer commit order from file `mtime`.

## 23. Protecting Report Privacy and Security

Recovery reports often flow to centralized logs or incident tickets. Include only necessary details:

- Mask business keys or use salted hashes per policy.
- Never place record payloads in uncertainty descriptions.
- Never log secrets, tokens, paths containing PII, or credentials.
- Enforce role-based access control on reports.
- Audit report downloads or metadata edits.
- Never allow reports to carry arbitrary paths that automated cleanup tools act upon directly.

To investigate a specific record, log segment ID, offset, LSN, and correlation ID. Authorized engineers can resolve back to raw data separately.

## 24. Testing Recovery Reports

Tests must verify report contents alongside post-recovery data state:

| Scenario | Expected Report Output |
|---|---|
| Clean journal, all transactions committed and verified | `COMPLETE`, full boundaries and counts |
| Trailing record truncated | `PARTIAL` or policy-defined outcome; includes `TRUNCATED_TAIL` and first uncertain position |
| Mid-journal corruption | `BLOCKED` or `PARTIAL`; suffix past corruption never marked scanned |
| `PREPARE` without `COMMIT` | Transaction recorded as excluded/uncommitted |
| `COMMIT` forced yet `CURRENT` unchanged | Logs replay/redo and post-recovery published generation |
| Index dangling pointer | Records faulty entry count, rebuild scope, and re-verification results |
| Stale backup with valid checksum | Records recovery point and missing log gap |
| Semantic check skipped | Check status `NOT_RUN`, never reports complete |
| One shard unreachable | Shard scope recorded `UNAVAILABLE` or `UNCONFIRMED`, readiness restricted |
| Report file write fails | Recovery outcome decoupled from incomplete `reportPersistence` |
| Recovery crashes mid-run | Progress log identifies recovery run checkpoint |
| Retry with same recovery run ID | Never duplicates transaction application or report identity |

Add property tests for non-negative counters, LSN ordering, outcome/readiness consistency, and uncertainty scopes. Round-trip test report serialization so `null` never turns into `0` or vice versa.

## 25. Checklist Before Publishing Recovery Results

- Are checkpoint/generation and journal scan range specified?
- Are last complete record, last committed, and last applied boundaries reported separately?
- Are committed, replayed, undone, published, and verified distinguished?
- Does every counter have an explicit definition and scope?
- Are `UNCONFIRMED`, `UNAVAILABLE`, and `EXCLUDED` distinguished?
- Are reasons and evidence documented for every unconfirmed region?
- Is tail truncation distinguished from mid-journal corruption?
- Were file, record, journal, index, referential, and semantic invariants checked?
- Are backup/replica sources and recovery points recorded if used?
- Does it state whether the active generation passed readback?
- Is recovery outcome separated from service readiness?
- Does wording avoid claiming "data loss" when only evidence is lacking?
- Is the report safely written, read back, and isolated per recovery run?
- Are sensitive payloads protected and report permissions restricted?
- Are partial recovery, corruption, retries, and report write failures tested?

## Conclusion

Recovery reports must document evidence, boundaries, and unconfirmed portions. Separate commit, replay, undo, publish, and verify states; specify checkpoint/generation, last valid LSN, last committed/applied LSN, and first uncertain position. Classify data as verified, reconstructed, unconfirmed, unavailable, or excluded; every uncertainty needs scope, cause, impact, and next steps. Never turn "unconfirmed" into "lost," and never report "fully recovered" when mandatory checks were skipped. Persist reports as dedicated artifacts with run IDs, checksums, and readback verification so recovery outcomes remain auditable and comparable across runs.
