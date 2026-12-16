# Protecting Sensitive Data in Incident Evidence

## Lesson goal

When a file-based storage system encounters an incident, operations teams typically need to collect logs, manifests, segments, WALs, temporary files, crash dumps, configurations, and backup copies to pinpoint the cause. These artifacts can contain tokens, keys, personal information, transaction contents, internal paths, and multi-tenant customer data. A technically thorough evidence bundle shared too broadly can trigger a secondary data leak.

Protecting incident evidence requires balancing two goals simultaneously: preserving the data needed for investigation and restricting access to sensitive information. Never modify original evidence in place to mask data, as doing so can destroy traces or alter content needing verification. Instead, preserve the original in a controlled area, create separate working copies for redaction, and share only the minimal subset appropriate for each recipient.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, evidence can include data files, indexes, manifests, `CURRENT`, append-only logs, backup catalogs, lock artifacts, audit logs, and crash dumps. This lesson connects those artifacts with collection workflows, integrity verification, chain of custody, access controls, safe sharing, retention, and cleanup.

This lesson covers:

- Scope and classification of incident evidence.
- Distinguishing originals, preservation copies, and redacted working copies.
- Minimal yet sufficient collection to reconstruct incidents.
- Hashes, manifests, timestamps, and chain of custody.
- Protecting logs, dumps, configs, backups, and data files.
- Redaction, pseudonymization, and need-to-know sharing.
- Encryption, access control, auditing, and secure transfer.
- Retention, legal holds, and post-investigation disposition.
- Java examples for hashing, copying, and building evidence manifests.

The Java examples in this lesson require Java 11 or newer. Evidence procedures must follow organizational incident response policies, data protection rules, and applicable legal requirements.

## 1. What is incident evidence?

Incident evidence is the set of artifacts collected to determine what happened, blast radius, which data was affected, and how the system responded.

In file persistence, evidence may include:

- Application logs and storage audit logs.
- Manifests, `CURRENT` pointers, and generation metadata.
- Data segments, record files, and indexes.
- WALs, append-only logs, and checkpoints.
- Temporary, staging, and quarantine files.
- Backup catalogs, snapshot metadata, and restore reports.
- Permission/ACL snapshots and ownership info.
- Crash dumps, heap dumps, and thread dumps.
- Runtime configurations, application versions, and format versions.
- Metrics, traces, event timelines, and deployment records.

Not every file on disk needs to be collected as evidence. Collect only artifacts relevant to the investigation hypothesis, data scope, and incident timeframe.

## 2. Defining investigation goals before collecting

A collection plan should start with concrete questions:

- Was data lost or corrupted?
- Was a generation published improperly?
- Did a process read or modify files unexpectedly?
- Does the WAL hold committed transactions not yet replayed?
- Was the backup taken from a consistent snapshot?
- Were credentials or PII written to logs?
- When did the incident begin and end?
- Do we need integrity verification or data restoration?

These questions dictate artifact types, time ranges, and sensitivity levels to collect. Collecting an entire disk when only one manifest and one log group are needed increases exposure risk and slows down investigation.

## 3. Classifying data within evidence

Evidence can contain multiple sensitivity tiers:

| Classification | Examples in evidence | Handling |
|---|---|---|
| Public | Public versions, non-sensitive error codes | Share per purpose |
| Internal | Service names, topology, internal paths | Relevant teams only |
| Confidential | Customer IDs, transactions, record payloads | Encrypt, restrict access |
| Secret/restricted | Passwords, tokens, private keys, DEKs | Exclude from general bundles; handle separately |

A single log file can contain all four tiers. Classifying by filename alone is insufficient; evaluate contents, metadata, and inferences derivable from combined fields.

Filenames, paths, hostnames, tenant IDs, and timestamps can also be sensitive. Not only payloads need protection.

## 4. Distinguishing original evidence from working copies

Use three clear terms:

- **Original evidence:** data collected at the source or initial capture, keeping original bytes and required metadata intact.
- **Preservation copy:** a hashed copy with provenance, stored for retention or controlled analysis.
- **Working copy:** a copy designated for analysis, filtering, decompression, or redaction.

Never redact original evidence directly. If tokens or PII must be masked for sharing, create a working copy, document applied transformations, and maintain a link to the original's hash.

If the source is mutating, a standard file copy cannot be labeled a consistent snapshot. Document the capture method, timeframe, and limitations of the collection.

## 5. Collecting minimal yet sufficient data

Apply data minimization to evidence:

- Select the exact service, store, generation, and time window.
- Collect manifests along with files referenced by those manifests.
- Capture WAL segments covering the required sequence range.
- Filter logs by correlation ID and time window.
- Capture memory dumps only when investigation questions require in-memory state.
- Strip irrelevant files before building shared bundles.
- Record skipped artifacts and reasons.

Do not omit data needed for verification. For example, grabbing a WAL without checkpoints or format metadata may prevent investigators from reconstructing state. Collection plans must account for dependencies among artifacts.

## 6. Establishing time ranges and clock sources

Timelines can break if machines have skewed clocks or logs record timestamps in different timezones.

Record:

- Original timestamps exactly as stored in artifacts.
- Timezone or offset if known.
- Clock source and time-sync status.
- Estimated clock skew across hosts.
- Monotonic sequences, LSNs, or event IDs if present.
- Collector start and finish capture timestamps.

Never alter timestamps in original evidence to make timelines look cleaner. Working copies may add normalized timestamps in separate fields alongside conversion rules and uncertainty margins.

## 7. Using sequences to supplement timestamps

Timestamps do not always establish exact ordering. Two events can share a timestamp, clocks can step backward, or processes may flush logs asynchronously.

Prefer adding system ordering identifiers:

- WAL LSNs.
- Append sequences.
- Generation IDs/versions.
- Transaction IDs.
- Operation IDs.
- Monotonic event counters.
- Request/correlation IDs.

Sequences reconstruct ordering within a single data domain. Never compare sequences directly across two different stores unless they share a namespace.

## 8. Chain of custody

Chain of custody records who collected, transferred, accessed, and processed evidence.

A record should include:

- Evidence ID.
- Incident ID.
- Artifact type.
- Source host/store/root ID.
- Logical source path.
- Person or service performing collection.
- Capture start/end timestamps.
- Hash and size.
- Capture tool/version.
- Destination and storage location.
- All transfer/access events.
- Applied transformations or redactions.
- Recipients and intended purpose.

Chain of custody must be recorded continuously. Never amend information by editing old entries without preserving an audit trail.

## 9. Hashes verify integrity, not authenticity alone

SHA-256 can detect artifact modification if the expected digest is stored in a trustworthy location.

However, if an attacker can modify both the evidence file and an adjacent checksum file, both can be altered together. A hash alone does not prove who created an artifact or which host it came from.

To strengthen trustworthiness:

- Compute hashes immediately upon capture.
- Store digests in a protected evidence manifest.
- Sign manifests using separately managed signing keys.
- Record actors and timestamps in audit logs.
- Protect signing keys with KMS/HSM or equivalent controls.
- Verify signatures upon receiving evidence.

Never store signing keys alongside the evidence bundle.

## 10. Hashing before and after transfer

A transfer workflow can look like:

1. Collector creates evidence copy.
2. Computes SHA-256 and byte count.
3. Writes evidence manifest.
4. Uploads over an approved channel.
5. Receiver downloads into a quarantine area.
6. Receiver recomputes digest.
7. Compares against authenticated manifest.
8. Moves to the analysis area only after a match.

If a hash mismatches, keep the received copy in quarantine per policy, mark the transfer failed, and investigate. Never automatically overwrite with another copy without creating a new transfer record.

## 11. Evidence manifest

Manifests should include a schema version and unique identifiers:

~~~json
{
  "manifestVersion": 1,
  "incidentId": "INC-2026-0042",
  "evidenceId": "EV-00017",
  "collector": "storage-response-agent",
  "capturedAt": "2026-12-09T05:10:00Z",
  "source": {
    "service": "DATA_PERSISTENCE_FILE_PERSISTENCE",
    "storeId": "store-primary",
    "generation": "gen-000042"
  },
  "artifacts": [
    {
      "artifactId": "ART-001",
      "relativeName": "logs/storage-audit.log",
      "sizeBytes": 182734,
      "sha256": "..."
    }
  ],
  "signature": {
    "keyId": "evidence-signing-2026-01",
    "algorithm": "..."
  }
}
~~~

This structure is illustrative. Production manifests need canonical serialization before signing, bounded fields, duplicate-ID validation, and strict path representation rules. Never put secrets or plaintext payloads inside manifests.

## 12. Preserving source metadata

Beyond file contents, you may need to capture:

- File size.
- Creation/modification timestamps if provided.
- File key or file ID if available.
- Owner and permissions/ACLs.
- Link type and link target if policy permits.
- Filesystem and mount information.
- Application/format versions.
- Generation/sequence references.

Metadata can change between reading and capturing. Record metadata capture time and provider limitations. Never treat `fileKey` as a portable stable identifier across copies or restores.

## 13. Capturing a consistent store

If a store spans multiple interrelated files, copying files one by one while writers mutate them can yield inconsistent evidence.

Capture methods:

- Stop writers, force data, and write a snapshot marker.
- Use filesystem snapshots with verified consistency semantics.
- Pin an immutable generation and all artifacts referenced by its manifest.
- Record a high-water mark, then capture base files plus required WALs.
- Create backups/copies using storage APIs with a consistency protocol.

Document the capture mode explicitly. A live directory copied while running must never be labeled a consistent snapshot unless guaranteed by mechanism.

## 14. Collecting logs without leaking secrets

Logs frequently contain:

- `Authorization` headers or cookies.
- Tokens and session IDs.
- Emails, phone numbers, or account identifiers.
- Request/response bodies.
- Paths containing customer IDs.
- Exception messages echoing inputs.
- SQL-like queries or payload fragments.

Do not alter original logs at the source if evidence must be preserved. Collect originals into a protected store, then create redacted copies for analysis or sharing. If secrets are found in logs, treat that as a separate finding and evaluate rotation/revocation.

## 15. Crash dumps and heap dumps are highly sensitive

Heap dumps can contain virtually all live JVM data: plaintext records, credentials, encryption keys, request bodies, and object caches.

Before collecting dumps:

- Verify whether investigation questions require a dump.
- Follow approval workflows and strict access controls.
- Record process, PID, host, and timestamp.
- Encrypt immediately upon capture if stored.
- Never attach dumps to general tickets or chat channels.
- Enforce short retention and audit every access.
- Analyze inside isolated environments.

Thread dumps are generally less sensitive than heap dumps, yet can still expose paths, queries, user IDs, and data inside thread names or stack contexts.

## 16. Configurations and environment dumps

Configs, command lines, environment variables, and startup scripts can contain credentials or secret paths.

Collect only what is necessary. To prove configuration, prefer:

- Config version or deployment ID.
- Hash of configuration files.
- Non-sensitive fields.
- Secret references/key IDs instead of secret values.
- A redacted copy clearly linked to original evidence.

Never include full environment dumps in default evidence bundles. If original configs must be preserved, store them separately under strict access policies.

## 17. Backups and snapshots are also evidence

Backups may hold older data, broader records, and secrets already deleted from active stores. Snapshots may also retain unlinked files or unreferenced generations.

Before placing backups into evidence:

- Identify backup ID, snapshot time, and chain.
- Verify catalogs and checksums.
- Record encryption key IDs, never key material.
- Leave source backups untouched.
- Create a separate working copy for restore/analysis.
- Document whether the restore replayed WALs.
- Never let restore tests write into original backups.

Backup evidence requires equal or stricter protection than active data.

## 18. Redaction must not destroy originals

Redaction produces safer shareable copies by removing or masking unnecessary fields.

Workflow:

1. Select hash-verified original evidence.
2. Create a working copy.
3. Apply redaction rules per policy.
4. Record tool/version and rule set.
5. Compute hash for the redacted copy.
6. Store mappings or transformation reports in a restricted zone if needed.
7. Link the redacted artifact to the original Evidence ID.
8. Share only approved copies.

Never overwrite originals with redacted copies. Never label a redacted copy as byte-identical evidence.

## 19. Choosing redaction, masking, or pseudonymization

| Method | Result | When appropriate |
|---|---|---|
| Redaction | Removes value | Recipient does not need the value |
| Masking | Shows partial value | Limited identification needed |
| Pseudonymization | Replaces with stable ID | Correlating multiple events needed |
| Aggregation | Summarizes instead of per-record | Only trends/statistics needed |
| Tokenization | Replaces with token backed by separate mapping | Controlled reversal needed |

Plain hashes of emails/phones are not safe pseudonymization when input spaces are small. If stable IDs are needed, use HMAC with separately managed keys or an access-controlled mapping service.

## 20. Preserving correlation after redaction

If the same customer appears across multiple logs, replacing each occurrence with a different random string breaks event correlation. Use stable pseudonymous IDs scoped to the incident or tenant when policy allows.

Never reuse a single permanent global HMAC key across all systems if that permits unintended cross-service user tracking. Derive keys per incident or domain via KMS/HKDF with explicit context, or use a protected mapping table.

Clearly document pseudonym scope so analysts do not mistakenly assume IDs are comparable across unrelated incidents.

## 21. Do not redact fields needed for integrity

Certain fields must be preserved for verification:

- Record sequence or LSN.
- Generation ID.
- File size and byte offset.
- Checksum/digest.
- Transaction outcome.
- Pseudonymized correlation IDs.
- Original timestamps and clock metadata.

If redaction modifies binary file bytes, original checksums will no longer match. Keep original checksums in the manifest and compute fresh digests for redacted outputs. Record transformation reports if provenance must be proven.

## 22. Java: streaming SHA-256 calculation

Example computing digests without loading the entire file into heap:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in runtime", e);
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);

        while (true) {
            buffer.clear();
            int read = channel.read(buffer);

            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("No progress reading evidence");
            }

            buffer.flip();
            digest.update(buffer);
        }
    }

    return digest.digest();
}
~~~

This hash reflects only the bytes read by the channel. If the source mutates during hashing, the result may not correspond to a consistent snapshot. Collect from immutable files, pinned generations, or snapshots; record source state and capture time.

## 23. Java: copying evidence with CREATE_NEW and digest

Example copying a file to an evidence root, hashing while copying, and refusing to overwrite existing targets:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] copyAndHash(Path source, Path destination)
        throws IOException {

    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in runtime", e);
    }

    try (FileChannel input = FileChannel.open(
                source,
                StandardOpenOption.READ,
                LinkOption.NOFOLLOW_LINKS);
         FileChannel output = FileChannel.open(
                destination,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {

        ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
        while (true) {
            buffer.clear();
            int read = input.read(buffer);
            if (read < 0) {
                break;
            }
            if (read == 0) {
                throw new IOException("No progress reading source");
            }

            buffer.flip();
            digest.update(buffer.asReadOnlyBuffer());

            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written <= 0) {
                    throw new IOException("No progress writing evidence");
                }
            }
        }

        output.force(true);
    }

    return digest.digest();
}
~~~

Callers must verify that `source` resides inside an authorized root, parent directories cannot be altered by untrusted processes, and `destination` lies inside a restricted-ACL evidence root. If copying fails, partial destinations must remain marked capture-failed or be cleaned up via tracked identity; never add partial outputs to manifests as complete artifacts.

## 24. Do not follow symbolic links outside policy

Paths in an evidence source can be symbolic links. If a collector follows links unchecked, it could read files outside the store or incident scope.

- Pass `NOFOLLOW_LINKS` when opening files if policy requires.
- Inspect attributes before collecting.
- Record whether links are skipped or captured as link artifacts.
- Do not follow links in default recursive walks.
- Protect parent directories.
- Use `SecureDirectoryStream` where supported by the provider and required by the threat model.
- Check root containment and avoid check-then-open races in untrusted directories.

`FileChannel.open` with `NOFOLLOW_LINKS` behavior depends on the provider; test on the target environment. Never assume lexical checks alone eliminate TOCTOU races.

## 25. Encrypting evidence at rest

Evidence concentrates sensitive information in one place. Encryption at rest mitigates risk if devices, volumes, or archives are accessed without authorization.

- Use verified authenticated encryption or storage encryption.
- Manage keys outside the evidence directory.
- Store key IDs/versions, never key material.
- Restrict decrypt permissions by incident role.
- Encrypt backups and transfers.
- Test restoration/decryption before an incident strikes.
- Audit every key unwrap or evidence store access.

Encryption does not protect against analysts/processes holding decrypt privileges. Combine with least privilege, endpoint controls, and auditing.

## 26. Role-based access separation

Not everyone involved in an incident needs to inspect every artifact.

| Role | Appropriate permissions |
|---|---|
| Collector | Write new evidence, read authorized sources |
| Evidence custodian | Manage manifests, transfers, and retention |
| Storage engineer | Read technical artifacts required for diagnosis |
| Privacy/security reviewer | Approve redactions and external sharing |
| Incident lead | View timelines, findings, and reports |
| External recipient | Receive approved bundles only |

Separate permissions to read original evidence from permissions to read redacted working copies. Anyone authorized to edit reports should not automatically be able to modify original evidence.

## 27. Auditing evidence access

Record:

- Which person or service identity accessed it.
- Evidence ID and artifact ID.
- Operation: read, copy, export, decrypt, redact, or delete.
- Timestamp and outcome.
- Ticket/incident purpose.
- Destination for exports.
- Tool/version for transformations.
- Approval reference if required by policy.

Audit logs must not contain secrets or payloads. Protect audit logs from modification/deletion within the same evidence zone; if an attacker can alter both evidence and audit logs, traceability suffers.

## 28. Sharing evidence securely

Before sending to another team or vendor:

1. Identify recipient and purpose.
2. Select minimal artifacts.
3. Produce redacted working copies if needed.
4. Verify digests and manifest.
5. Encrypt the bundle using approved mechanisms.
6. Transfer over an authenticated and encrypted channel.
7. Grant time-limited access.
8. Send decryption secrets/credentials over a separate channel.
9. Verify recipient received the bundle and hashes match.
10. Revoke access when no longer needed.

Never attach dumps, raw logs, or backups to ordinary tickets/chats/emails. Sharing links must not be public URLs or lack expiration when artifacts are sensitive.

## 29. Evidence bundles must not contain keys to unlock themselves

Never package private keys, decryption passwords, access tokens, or KMS credentials inside the evidence bundle. If the bundle leaks, an attacker gains both ciphertext and keys.

Use key exchange or recipient-specific encryption per policy. Recipients receive individual decrypt permissions that can be revoked and audited.

Avoid passing archive passwords on command lines or in shell histories whenever possible. Use a secret manager or approved tool secure prompts.

## 30. Logs and timelines can leak information via inference

Even after scrubbing emails/tokens, remaining fields can still reveal behavior:

- Access timestamps.
- Tenant or service IDs.
- Record sizes.
- Transaction frequencies.
- IP addresses or hostnames.
- Correlation IDs linkable to other systems.

Redaction reviews must evaluate field combinations, not just isolated values. Sharing exact timestamps, IPs, and tenant IDs may require coarsening precision or pseudonymizing depending on purpose.

## 31. Protecting investigation reports

Reports are typically distributed more widely than raw evidence. Include only:

- Incident ID and scope.
- Impact summary.
- Normalized timeline.
- Findings and confidence levels.
- Evidence IDs and digest references.
- Investigation limitations.
- Remediation and action owners.

Never embed raw payloads, secrets, sensitive full paths, or unnecessary personal data. Reference Evidence IDs so authorized responders can inspect originals if needed.

## 32. Retention and legal holds

Evidence may need longer retention than standard operational logs for investigations, audits, or legal obligations. However, avoid retaining indefinitely by default.

Every incident should track:

- Retention class.
- Retention start event.
- Expiration date or review date.
- Legal hold flag and owner.
- Backup/replica locations.
- Approved deletion process.
- Audit records on extension or deletion.

Legal holds must block automated cleanup. When a hold lifts, retention resumes from recorded status rather than deleting immediately without review.

## 33. Deleting expired evidence

Evidence deletion must cover all copies:

- Original evidence store.
- Preservation copies.
- Working copies.
- Transfer staging.
- Backups and snapshots.
- Analyst workstations.
- Temporary extraction directories.
- Report attachments or tickets.
- Replicas and archives.

`Files.delete` removes only directory entries per filesystem semantics; it does not prove data was overwritten on media or vanished from snapshots. For evidence encrypted with per-incident keys, cryptographic erasure can form part of deletion if all key copies are properly managed and destroyed.

Retain a deletion record noting Evidence ID, scope, timestamp, policy, and actor/automation; do not retain deleted payloads.

## 34. When secrets are discovered inside evidence

If tokens, keys, or passwords appear in logs/dumps:

1. Restrict access to the artifact immediately.
2. Document the finding by Evidence ID; never copy the secret into tickets.
3. Identify secret type, owner, and usage scope.
4. Revoke or rotate credentials per incident plan.
5. Inspect log collectors, backups, and copies.
6. Create redacted working copies for regular analysis.
7. Retain originals under evidence policy.
8. Set retention and legal holds.
9. Audit for anomalous credential usage if audit data exists.

Do not delete originals immediately solely because they contain secrets; doing so can destroy evidence. Isolate and restrict access first, then handle per incident response.

## 35. End-to-end evidence handling workflow

A workflow can follow:

~~~text
Incident declared
       |
       v
Define scope + data classification
       |
       v
Acquire source snapshot / artifacts
       |
       v
Hash + metadata + custody record
       |
       v
Restricted original evidence store
       |
       +----> Verified preservation copy
       |
       +----> Redacted working copy
                    |
                    v
             Controlled analysis
                    |
                    v
             Reviewed findings
                    |
                    v
             Retention / legal hold
                    |
                    v
             Approved disposition
~~~

Each step has an owner, status, and audit event. Never let a single collection script mutate sources, redact in place, and upload without preserving originals and an independent manifest.

## 36. Java: comparing digests

When receiving evidence, compare computed digests against values from an authenticated manifest:

~~~java
import java.security.MessageDigest;

static boolean digestMatches(byte[] expected, byte[] actual) {
    return expected != null
        && actual != null
        && MessageDigest.isEqual(expected, actual);
}
~~~

`MessageDigest.isEqual` reduces timing side-channels compared to naive custom loops. This does not replace verifying the manifest or its signature. `expected` digests must come from a trusted source.

## 37. Java: naming artifacts without leaking data

Never include emails, phone numbers, or customer names in evidence filenames. Use Evidence IDs and Artifact IDs assigned by the collector:

~~~text
evidence/
  INC-2026-0042/
    EV-00017/
      ART-0001.bin
      ART-0002.bin
      manifest.json
      custody.jsonl
~~~

Mappings from Artifact IDs to sensitive source paths remain inside access-controlled manifests. Never place raw source paths in sharing URLs or unprotected logs.

## 38. Pre-release checks for evidence bundles

Pre-sharing checklist:

- Correct incident and scope.
- Original evidence kept intact.
- Hashes verified.
- Manifest carries schema/version and appropriate signature or integrity controls.
- Chain of custody has no gaps.
- No out-of-scope artifacts included.
- Secrets and PII assessed.
- Redaction performed on working copies.
- Bundle contains no keys or credentials.
- Recipient and purpose confirmed.
- Transfer channel encrypted and authenticated.
- Access permissions have expirations.
- Receiver verifies hashes.
- Retention and deletion owners assigned.

If any step fails, keep the bundle in quarantine and do not share it as verified evidence.

## 39. Testing evidence workflows

Test periodically:

| Scenario | Expected outcome |
|---|---|
| Source mutates during capture | Unstable snapshot detected or snapshot/pin used |
| Copy truncated | Byte count/hash mismatch |
| Artifact altered post-capture | Hash verification fails |
| Manifest altered | Signature/integrity validation fails |
| Secret found in raw log | Original access restricted; redacted copy clean |
| Symlink points outside root | Collector rejects or records per policy |
| Transfer interrupted | Safe resume or transfer failed |
| Receiver receives wrong bytes | Quarantined, excluded from analysis |
| Unauthorized user reads original | Access denied and audit event emitted |
| Legal hold enabled | Cleanup blocked |
| Retention expires | Deleted only after approval/policy check |
| Backups still retain copy | Deletion workflow identifies all replicas |
| Redaction alters bytes | New digest recorded; original digest preserved |

Test OS/ACL permissions, KMS, and transfer providers in real environments; in-memory unit tests do not prove production volume permissions.

## 40. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Redacting originals directly | Loss of verifiability | Keep originals, redact working copies |
| Collecting entire directories | Widens exposure scope | Scope to investigation questions |
| Hashing without protecting manifest | Attacker modifies both file and digest | Sign/protect manifests |
| Pasting raw tokens into tickets | Creates new secret copies | Reference Evidence IDs and error codes |
| Sharing heap dumps in chat | Leaks plaintext/keys from memory | Restricted evidence store |
| Using source paths as artifact names | Leaks PII and topology | Opaque Artifact IDs |
| Copying files while writer runs | Inconsistent evidence | Snapshots, pins, or freeze |
| Omitting clock metadata | Broken timelines | Record timezone, skew, and sequences |
| Sharing bundles without expiration | Prolonged exposure | Least privilege and time-bound access |
| Sending key alongside ciphertext | Nullifies encryption | Separate key channel |
| Ignoring backups/replicas during deletion | Data lingers | Inventory all copies |
| Treating delete as secure erase | False assurances | Clarify media/snapshot semantics |
| Missing chain of custody | Unknown handling history | Custody logs and auditing |
| Using plain hashes for low-entropy PII | Reversible lookups | HMAC/tokenization |

## 41. Implementation workflow

When establishing an incident evidence protection workflow:

1. Define investigation questions, scope, and timeframe.
2. Classify data and determine minimal artifacts.
3. Choose snapshot/pin/freeze mechanisms to preserve consistency.
4. Capture originals into a restricted-access store.
5. Compute hashes, byte counts, and metadata immediately on capture.
6. Create protected manifests and custody records.
7. Verify integrity/authenticity before analysis.
8. Create preservation copies and working copies linked to originals.
9. Redact or pseudonymize on working copies.
10. Enforce role-based access and audit all access.
11. Share over encrypted/authenticated channels with recipient verification.
12. Apply retention/legal holds across all copies.
13. Upon closure, clean up per approved disposition and retain deletion audits.

## Design checklist

Before operationalizing an evidence workflow, verify:

- Are investigation goals and scope explicitly documented?
- Have artifacts been assessed for secrets, PII, or sensitive inferences?
- Are originals kept intact and separated from working copies?
- Are snapshot capture consistency semantics clear?
- Are hashes computed at capture and upon receipt?
- Do manifests have integrity/authenticity protection?
- Does chain of custody log actors, times, transfers, and transforms?
- Do timestamps include timezone, clock source, and skew?
- Are sequences/LSNs/correlation IDs preserved to reconstruct order?
- Do dumps/configs/backups have dedicated access policies?
- Does redaction leave originals untouched?
- Does pseudonymization use managed keys/scopes?
- Does the evidence store enforce encryption, least privilege, and auditing?
- Do transfers enforce recipient limits, expiration, and receiver verification?
- Do legal holds block automated cleanup?
- Does retention cover working copies, staging, backups, and replicas?
- Is there a revoke/rotate procedure if secrets leak in evidence?
- Have restoration and evidence verification been rehearsed?

## Conclusion

Incident evidence commonly contains sensitive data because it captures real behavior of applications, file stores, users, and processes. Under-collecting impairs investigations; over-collecting or uncontrolled sharing triggers secondary leaks.

Keep original evidence immutable in a protected store, compute hashes immediately at capture, maintain manifests and chain of custody, and work on separate working copies for analysis and redaction. Anchor hashes to trusted manifests or signatures; pair timestamps with timezones, clock skew, and sequences; enforce dedicated access policies for backups, dumps, and logs.

A workflow is complete only when you know who collected and accessed artifacts, which copies were redacted, who received them, which copies still exist, and when deletion is authorized. When evidence is preserved, minimized, encrypted, access-controlled, and retention-managed across its lifecycle, teams can investigate reliably without expanding data exposure.
