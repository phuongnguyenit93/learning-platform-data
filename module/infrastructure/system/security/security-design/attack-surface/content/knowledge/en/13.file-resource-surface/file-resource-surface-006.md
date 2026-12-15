# Archive extraction: safe decompression and resource control

Applications often receive or process compressed files so users can upload multiple files at once, import data, exchange backups, deploy software, or transfer documents between systems. Formats like ZIP, TAR, GZIP, 7z, and RAR reduce size and bundle many files into one package. However, an archive does not only hold file contents: it also contains path names, metadata, entry types, attributes, nested structures, and compression details. If an application trusts this information or extracts directly into sensitive directories, a malicious archive can write files outside the destination directory, overwrite data, create dangerous links, or exhaust resources.

**Archive extraction** is the process of reading entries in an archive package and recreating files/directories on a system. It is part of the file and resource attack surface because it turns external data into filesystem resources. Common risks include path traversal (Zip Slip), symbolic link/hard link abuse, archive bombs, excessive entry counts, colliding filenames, outdated parsers, and overly broad permissions.

Within the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, inventory all places that receive, store, extract, scan, and distribute archives. Know where archives come from, which components process them, where destination directories reside, what permissions the process holds, what resource limits apply, and which downstream systems can consume extracted files. The goal is to confine all operations within permitted zones, bound processing costs, and prevent untrusted data from becoming a write or execution path in sensitive environments.

## 1. Archives and the extraction process

An archive is a container storing one or more entries. Each entry can carry a name, relative path, metadata, size, data type, attributes, and compressed or uncompressed content. Some formats support directories, symbolic links, hard links, Unix permissions, owners, extended attributes, or multi-volume spans.

| Format | Typical Characteristics | Extraction Attention Points |
|---|---|---|
| ZIP | Stores multiple entries, supports per-entry compression and metadata | Path traversal, duplicate entries, symlink metadata, compression bombs, and unsupported compression methods |
| TAR | Bundles multiple entries; often paired with GZIP, BZIP2, or XZ | Symlinks, hard links, device nodes, owner/mode, long paths, and extended headers |
| GZIP | Typically compresses a single data stream or file | Large decompressed sizes, unbounded streams, and concatenated members depending on format |
| 7z | Can support strong compression, directories, and multiple methods | High compression ratios, CPU/RAM cost, and third-party parsers |
| RAR | Archive format with distinct features and versions | Requires compatible libraries, volume handling, passwords, and extraction limits |

Do not assume every archive contains only regular files. In TAR, an entry can be a symlink, hard link, FIFO, or device node. ZIP can also store metadata indicating symlinks or other entry types depending on how it was built. One library may ignore, interpret, or restore such metadata differently from another.

Extraction generally involves receiving the file, identifying the format, reading directory/metadata, selecting entries, creating directories, writing data, and restoring attributes. Every step can introduce risk. For instance, validating paths yet still following an existing symlink in the destination directory can still write outside the intended zone.

## 2. Identifying the archive extraction surface

Archives can be extracted across many components:

- Upload APIs accepting ZIP/TAR files from users.
- Workers processing documents, images, videos, or bulk imports.
- CI/CD pipelines unpacking artifacts or packages.
- Backup/restore systems and migration tools.
- Email or collaboration services extracting attachments.
- Content management platforms generating previews or thumbnails from archives.
- Customer support tools downloading and analyzing diagnostic bundles.
- Agents installing software, plugins, or extensions.

Do not inventory only upload endpoints. An uploaded archive may be saved in object storage, routed through a queue, extracted by a worker, and then have its child files passed to antivirus, parsers, indexing services, or web servers. Every component must appear in the data flow.

### 2.1. Required inventory fields

| Field | Content to Record |
|---|---|
| Surface ID | Identifier of the upload/import/extraction function |
| Application/owner | Application and accountable team |
| Source | Users, partners, pipelines, backups, or internal systems |
| Archive formats | Supported formats and versions |
| Parser/library | Library, version, and extraction configuration |
| Extraction destination | Staging directory, volume, bucket, or target storage zone |
| Execution identity | User/service account and worker filesystem permissions |
| Path policy | Rules for absolute paths, `..`, separators, links, and collisions |
| Resource limits | Entry count, compressed/decompressed size, ratio, depth, CPU, RAM, and time |
| Nested archive policy | Whether nested archives are allowed and recursion limits |
| File handling | File type checks, scanning, conversion, preview, and delivery |
| Network access | Egress and services accessible to the worker |
| Retention/cleanup | Retention of archives, staging, and results |
| Evidence | Configuration, test results, redacted logs, and verification date |

The inventory does not need to store archive contents or sensitive data. Use object IDs, hashes, anonymized metadata, and secret manager references where needed.

## 3. Path traversal and Zip Slip

An archive can contain an entry name like `reports/summary.txt`, or it can contain an absolute path or relative path traversing upward through directories. If an application concatenates entry names directly onto the destination, entries can write outside the extraction directory.

Example of a structurally dangerous entry name:

```text
../../../../app/config/settings.yml
```

If the target directory is `/srv/app/uploads/extracted`, simple string concatenation can yield a final path outside that zone once the OS normalizes `..`. This exploitation pattern is commonly called **Zip Slip**, though the issue is not limited to ZIP; every archive format with entry paths requires equivalent handling.

Path variants to examine:

- Paths containing `..` in any segment.
- Paths starting with `/` or `\`.
- Windows paths with drive prefixes like `C:\...` or `C:/...`.
- UNC paths like `\\server\share\...`.
- Mixed separators `/` and `\` causing layers to interpret differently.
- NUL bytes or control characters in names.
- Names with colons, alternate data streams, or special characters on the target filesystem.
- Unicode normalization and homoglyphs creating ambiguous names.
- Names with trailing dots/spaces or Windows reserved names.

### 3.1. Validating paths after normalization

Do not search only for the substring `../`. Parse paths according to archive format rules, normalize separators, reject absolute paths, and verify that the resolved destination path remains inside the chosen root directory.

A conceptual rule set:

1. Read the entry name per archive specification.
2. Reject NUL bytes, absolute paths, drive prefixes, UNC paths, and unsupported separators.
3. Split into path segments; reject `..` segments and policy-invalid names.
4. Join segments onto a freshly created dedicated staging directory.
5. Normalize/resolve the target path and confirm it is a descendant of the staging root.
6. Check links and existing files before writing.
7. Write files using non-overwriting operations in a staging area free of other untrusted writers.

Validation must evaluate the real resolved filesystem path, not simple string matching. On Windows, comparisons must account for case-insensitive paths, drives, UNC, and separators. On Unix, account for symlinks and filesystem mounts.

### 3.2. Never extract directly into application directories

Do not extract untrusted archives into webroots, configuration directories, executable directories, service account home directories, or production data locations. Use an isolated staging directory with restricted permissions on a controlled filesystem or volume. Only after all checks complete should accepted files be moved to their final location via controlled operations.

## 4. Symbolic links, hard links, and special files

Some archive formats store links rather than regular file contents. If an extractor creates a link and then writes subsequent entries through that link, data can escape the staging root even if individual entry names appear valid.

### 4.1. Symbolic links

A symlink is a filesystem entry pointing to another path. An archive can contain a symlink pointing outside the extraction directory or pointing to another entry. Danger arises when an extractor creates the symlink first and then writes a child entry through the redirected path.

For archives from untrusted sources, reject symlinks by default. Support them only when business needs clearly require it, a dedicated policy exists, and the extractor guarantees links cannot resolve outside the permitted zone. Never trust targets supplied by an archive.

### 4.2. Hard links

A hard link is another name referencing the same inode on the filesystem. TAR can contain hard link entries. Creating a hard link can cause data to be written to a different object than the displayed path name. For untrusted archives, reject hard links unless explicitly required and covered by a verified safe workflow.

### 4.3. Special files

TAR can contain FIFOs, sockets, character devices, or block devices. Typical web applications have no reason to create these entry types. Permit only directories and regular files; reject device nodes, FIFOs, sockets, and unrecognized types.

### 4.4. Do not restore permissions and ownership from archives

Do not restore verbatim user/group owners, `setuid`/`setgid`, sticky bits, ACLs, or extended attributes from untrusted archives. Extracted files should receive application-assigned owners and permissions—for instance, directories accessible only to the worker and files read/write only as needed. Especially never let an archive decide whether a file is executable.

## 5. Archive bombs and resource limits

An archive bomb is a package with a small compressed size that creates vast data or workload upon extraction. Some rely on extreme compression ratios; others pack thousands/millions of entries, deeply nested archives, or data causing parsers to consume abnormal CPU/RAM.

Patterns to watch for:

- **Decompression bomb:** one or a few entries decompress into massive data.
- **Entry-count bomb:** an archive holds an excessive number of entries, spiking metadata, inodes, and scan overhead.
- **Nested archive bomb:** archives containing inner archives, nested across many layers.
- **CPU-intensive archive:** compression methods or crafted payloads requiring high CPU to decompress.
- **Disk exhaustion:** total decompressed volume exceeds staging space or quotas.
- **Memory exhaustion:** parsers loading entire entries or metadata into RAM instead of streaming.

Do not trust sizes declared inside archive metadata. Metadata can be forged or crafted to deceive. Bound actual byte counts while reading the stream and abort immediately upon exceeding thresholds.

### 5.1. Limits to enforce

| Limit | Purpose |
|---|---|
| Maximum compressed archive size | Bounds upload and input storage volume |
| Total actual decompressed bytes | Prevents disk exhaustion |
| Maximum size per entry | Prevents an oversized single file |
| Maximum entry count | Bounds metadata, inodes, and filesystem operations |
| Maximum compression ratio | Flags abnormally high ratios for review/rejection |
| Nested archive depth | Prevents unbounded recursion |
| CPU/time budget | Prevents parsers or decompressors from running too long |
| Memory limit | Protects workers and nodes |
| Worker/concurrency count | Avoids running too many heavy archives concurrently |
| Disk quota | Isolates storage cost per job/tenant |

Compression ratio is only a signal, not conclusive proof. Legitimate files can compress very well; conversely, dangerous archives can have modest ratios yet exceed total size or entry limits. Always combine actual byte caps, entry counts, timeouts, and quotas.

### 5.2. Stream reading instead of loading everything into memory

Where possible, read entry contents in chunks and count actual bytes. Never call APIs that read the entire archive or entire entries into RAM when sizes are untrusted. Set timeouts, cap workers, and kill jobs exceeding budgets. Count temporary data, copies, scanned files, and converted outputs against the total quota.

## 6. Entry names, collisions, and filesystem consistency

Two entries may have distinct names in an archive yet point to the same location after normalization on the target filesystem. For example, a case-sensitive system treats `Report.txt` and `report.txt` as distinct, whereas Windows or certain default filesystems treat them as identical. Unicode normalization can also produce colliding names upon saving.

Cases to control:

- Duplicate entries with identical names.
- Case-sensitivity differences.
- Unicode NFC/NFD or equivalent characters.
- Windows reserved names like `CON`, `NUL`, `AUX`, `COM1`, or `LPT1`.
- Names ending with trailing dots or spaces on Windows.
- Colons and alternate data streams on NTFS.
- Different path separators between archive and OS.
- Overly long names or segments exceeding filesystem limits.

Choose an explicit policy: reject archives with post-canonicalization collisions, do not overwrite earlier entries with later ones, and never rely on entry order to decide final content. You may generate server-assigned storage names and keep original names as controlled metadata if display is required.

## 7. Format and parser verification

Do not identify archives solely by `.zip`, `.tar.gz`, or `.7z` extensions. Extensions can be renamed. Upload `Content-Type` headers are also client-sent and do not prove real format.

Combine:

- Format allowlists tailored to business requirements.
- Format signature detection and parsing via an appropriate library.
- Limiting versions, compression methods, and unneeded features.
- Updating parsers/decompressors per vendor security advisories.
- Rejecting corrupted formats, unsupported entries, conflicting headers, or over-limit structures.
- Avoiding arbitrary fallback across multiple parsers until one accepts the data.
- Running parsers in isolated workers without broad system privileges.

A file can hold multiple formats or polyglot data. Magic bytes are an initial identification step, not full verification. Parsers can also have vulnerabilities; keep libraries updated, sandboxed, and resource-bounded even for valid archives.

### 7.1. Encrypted or split-volume archives

Password-protected or multi-volume archives introduce hard-to-control edge cases: workers cannot read content to scan, missing volumes, incomplete retries, or insecure password handling. Decide explicitly whether to support them. If supported, pass passwords via dedicated channels, never log passwords, cap attempts, and require all volumes before processing. Never auto-accept encrypted archives if mandatory malware or content checks cannot run.

## 8. Safe extraction workflow

A defensive workflow should split into clear stages:

1. **Receive archive:** authenticate caller, check upload permissions, bound bytes, and write input to a private zone.
2. **Identify format:** verify signatures, format, and supported compression methods.
3. **Read bounded metadata:** cap entry count, name length, depth, and total metadata.
4. **Validate every entry:** reject absolute paths, traversal, symlinks, hard links, special files, invalid names, and collisions.
5. **Prepare staging:** create a fresh, per-job directory with least-privilege permissions and no content controlled by other callers.
6. **Extract with quotas:** stream in chunks, count actual bytes, cap per-file/total/time/CPU/RAM, and abort on breach.
7. **Inspect contents:** scan for malware, validate child formats, and parse or convert inside a sandbox if needed.
8. **Publish results:** move only accepted files to the final zone via controlled operations; retain server-assigned owner/permissions.
9. **Clean up:** delete staging, temporary archives, and rejected files per policy; record job status.
10. **Monitor:** log entry counts, bytes, duration, scan verdicts, errors, and rejection reasons safely.

```mermaid
flowchart TD
    Upload["Archive upload / import"] --> Auth["Authentication + authorization"]
    Auth --> Limit["Compressed size + format limits"]
    Limit --> Inspect["Inspect metadata and entries"]
    Inspect --> Safe{ "Paths, types and quotas valid?" }
    Safe -->|No| Reject["Reject and record reason"]
    Safe -->|Yes| Stage["Private staging directory"]
    Stage --> Extract["Streaming extraction with quotas"]
    Extract --> Scan["Content scan / format validation"]
    Scan --> Accept{ "All policy checks pass?" }
    Accept -->|No| Cleanup["Quarantine or delete staging"]
    Accept -->|Yes| Publish["Publish approved files"]
    Publish --> Audit["Inventory, audit and monitoring"]
    Cleanup --> Audit
    Reject --> Audit
```

## 9. Staging, atomic publishing, and filesystem permissions

Staging directories should be created fresh per job using secure directory-creation APIs, readable/writable only by the owning worker. Never use archive directory names as the root. Never reuse staging directories holding leftovers from prior jobs.

Principles:

- Create staging under a dedicated root with quotas and not served directly over the web.
- Use a service account lacking write permissions to application, configuration, or system directories.
- Do not run extractors as `root`/Administrator unless required.
- Never follow symlinks while creating files; reject links from archives.
- Create new files in exclusive/non-overwriting mode; collisions must fail the job or reject the entry per policy.
- Do not restore archive-specified owners, executable bits, ACLs, or extended attributes.
- Publish only after the entire archive passes policy; use atomic rename/move where filesystem and architecture support it.
- Prevent other consumers from reading staging while extraction is incomplete.
- Clean up staging by job ID and state; never delete arbitrary paths taken from archive metadata.

### 9.1. TOCTOU and symlink races

TOCTOU (time-of-check to time-of-use) occurs when a path is checked at one moment but altered before writing. For example, an application verifies a subdirectory is not a symlink, and another process swaps it with a symlink before the file is created. If an extractor runs in a directory with other writers or follows existing links, initial containment checks can fail.

Mitigate by using fresh staging not shared with untrusted processes, rejecting links, not following symlinks, and using filesystem APIs capable of opening files relative to directory handles with no-follow flags where supported. On sensitive systems, base extraction on platform-safe filesystem primitives rather than path-string checks alone.

### 9.2. Never extract into directly served directories

Extracted files can be HTML, SVG, scripts, configs, or binaries. Never place them in webroots or executable directories before classification and validation. When distributing, use dedicated storage, a separate origin, accurate `Content-Type`, and appropriate access controls. Never let an archive upload create a file executable by the web server.

## 10. Example of safe ZIP validation

The snippet below illustrates baseline checks when handling ZIP files in Python. It serves as a reference for a worker running in a fresh, private staging area with no other untrusted writers writing into the same directory. It rejects abnormal paths and link/special entries, caps entry count, per-file size, actual total bytes, and compression ratio, and copies content in chunks.

```python
from pathlib import Path, PurePosixPath
import os
import stat
import unicodedata
import zipfile

MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ENTRIES = 1000
MAX_FILE_BYTES = 100 * 1024 * 1024
MAX_TOTAL_BYTES = 500 * 1024 * 1024
MAX_RATIO = 100
CHUNK_SIZE = 1024 * 1024
WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def safe_zip_name(name: str) -> tuple[str, ...]:
    if not name or "\x00" in name or "\\" in name:
        raise ValueError("Invalid entry name")

    raw_parts = name.rstrip("/").split("/")
    if any(part in ("", ".", "..") for part in raw_parts):
        raise ValueError("Invalid path segment")

    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts:
        raise ValueError("Absolute paths are not accepted")

    normalized_parts = tuple(unicodedata.normalize("NFC", part) for part in path.parts)
    for part in normalized_parts:
        if ":" in part or part.endswith((" ", ".")):
            raise ValueError("Unsafe name for target filesystem")
        if part.split(".", 1)[0].upper() in WINDOWS_RESERVED:
            raise ValueError("Windows reserved device name")
    return normalized_parts


def extract_zip_safely(archive_path: Path, staging_root: Path) -> None:
    if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive exceeds permitted compressed size")

    root = staging_root.resolve(strict=True)
    if any(root.iterdir()):
        raise ValueError("Staging directory must be fresh and empty")

    seen = set()
    total_written = 0

    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Archive contains too many entries")

        for info in entries:
            parts = safe_zip_name(info.filename)
            mode = info.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError("Links and special files are not accepted")
            if info.flag_bits & 0x1:
                raise ValueError("Encrypted entries are not supported")
            if info.file_size > MAX_FILE_BYTES:
                raise ValueError("Entry exceeds permitted size")
            ratio = info.file_size / max(info.compress_size, 1)
            if ratio > MAX_RATIO:
                raise ValueError("Compression ratio exceeds threshold")

            target = root.joinpath(*parts).resolve(strict=False)
            if target != root and root not in target.parents:
                raise ValueError("Entry escapes staging directory")

            # Case-fold to reject collisions on both case-sensitive and
            # case-insensitive filesystems, keeping archives portable.
            key = unicodedata.normalize("NFC", os.path.normcase(str(target))).casefold()
            if key in seen:
                raise ValueError("Duplicate entry name after normalization")
            seen.add(key)

            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with archive.open(info, "r") as source, target.open("xb") as output:
                while True:
                    chunk = source.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    written += len(chunk)
                    total_written += len(chunk)
                    if written > MAX_FILE_BYTES or total_written > MAX_TOTAL_BYTES:
                        raise ValueError("Decompression quota exceeded")
                    output.write(chunk)

            if written != info.file_size:
                raise ValueError("Actual size does not match metadata")
```

The limits in this example are illustrative and must be tuned to business requirements, worker capacity, and real quotas. This code does not replace sandboxing, CPU/RAM timeouts, filesystem quotas, or malware scanning. It assumes a fresh, empty staging root with no competing writers and restricted filesystem permissions. For strict race resistance, use OS directory-handle/no-follow open APIs.

This pattern also proactively rejects names containing backslashes and encrypted archives. If the product must support those cases, define explicit rules, test cross-platform, and never weaken checks merely to accept all archives.

### 10.1. TAR and safe extraction filters

TAR needs special controls because it supports symlinks, hard links, devices, and Unix metadata. Some Python versions provide the `data` extraction filter to restrict dangerous entry types during TAR extraction. Use this filter API when the runtime supports it and behavior is verified:

```python
import tarfile

with tarfile.open("input.tar.gz", "r:gz") as archive:
    archive.extractall(path="/srv/extract-staging/job-123", filter="data")
```

Never use the `fully_trusted` filter for untrusted archives. Extraction filters are a useful protective layer, but do not replace size quotas, entry counts, CPU/RAM caps, timeouts, dedicated staging, least privilege, and content inspection. If your runtime lacks safe filter support, upgrade or manually process entries per verified policy; never invoke default `extractall` on untrusted archives.

## 11. Nested archives and recursion

An archive may contain other ZIP/TAR files. If an application recursively extracts all nested archives automatically, an actor can craft multi-layer chains causing entry counts and sizes to grow exponentially or exhaust budgets.

Policy must specify:

- Whether nested archive extraction is needed; disable automatic recursion by default unless business logic requires it.
- Maximum depth, total sub-archives, and total entries across all layers.
- Cumulative decompressed bytes across the entire archive tree, without resetting quotas per layer.
- Total time/CPU/RAM and workers for the entire job.
- Permitted formats at each level and handling of encrypted archives.
- How to detect loops or repeated nesting/inclusion of the same archive.
- How to record state, quarantine, and clean up when a layer fails.

Do not check depth alone. A shallow archive can still hold thousands of sub-archives at one level. Combine depth, count, byte, and total duration limits.

## 12. Malware scanning and post-extraction content checks

Successful extraction only means the parser created the entries; it does not prove files are safe. Extracted files can hold macros, scripts, executables, active HTML/SVG, parser-exploiting documents, or payloads breaking indexing/preview systems.

Depending on purpose, you may need:

- Antivirus or malware scanning with up-to-date signatures.
- Content Disarm and Reconstruction (CDR) for supported document formats.
- Re-parsing formats with dedicated libraries inside a sandbox.
- Verifying file type, magic bytes, size, and internal structure.
- Rejecting executables or scripts unless required by business logic.
- Converting images to standard formats and stripping unnecessary metadata.
- Scanning each entry after extraction, not only scanning the outer archive.
- Keeping unverified files in quarantine without distributing them to other users.

Antivirus does not guarantee catching all malware and does not replace parser limits or filesystem permissions. A file may contain no known malware yet still trigger SSRF, XSS, parser crashes, or business logic abuse when opened/processed.

## 13. Isolating extraction workers

Because parsers process complex external data, run extraction in environments with least privilege and resource limits.

Controls:

- Run under a dedicated user/service account without admin/`root` privileges.
- Restrict filesystem access strictly to read-only inputs, staging, and necessary output zones.
- Do not mount configuration directories, secrets, management sockets, or unnecessary host filesystems.
- Disable network egress or allow only essential endpoints; parsers rarely need Internet access.
- Limit CPU, memory, process count, file descriptors, disk, and runtime.
- Use securely configured containers/VMs/sandboxes with updated runtimes and parser libraries.
- Cap concurrency and queue depth to avoid running many heavy jobs simultaneously.
- Recycle workers or destroy containers after each job under an appropriate model.
- Never execute extracted files; installing or running packages requires a separate controlled pipeline.

Containers do not automatically form a security boundary if run privileged, broadly host-mounted, or using high-privilege credentials. Review runtime, network, volume, capability, and service identity configurations.

## 14. Monitoring, logging, and alerting

Extraction logs should answer which archive was processed, by whom, on which worker, how many entries/bytes, and why it was rejected. Never log file contents or archive passwords by default.

Metadata to log:

- Job ID, archive ID/hash, and authenticated submission source.
- Detected format, parser/library version, and timestamp.
- Entry count, total compressed bytes, decompressed bytes, compression ratio, and processing time.
- Count of skipped/rejected entries grouped by reason.
- Count of detected symlinks/special entries and policy applied.
- Scan/validation verdict and quarantine/publish status.
- Worker identity, resource usage, and normalized parser errors.
- Cleanup status and retention period.

Never log secrets, archive passwords, personal data, or full document contents. When evidence must be retained, use hashes, redacted entry names, or minimal metadata with access control and retention.

Useful alerts:

- Compression ratios or total decompressed bytes exceeding baseline.
- Abnormal increases in entry count, depth, or processing duration.
- Frequent rejections for path traversal, absolute paths, symlinks, or special entries.
- Workers approaching CPU/RAM/disk thresholds or killed due to quotas.
- Repeated parser errors from the same source or tenant.
- Files with disallowed content types or malware scan detections.
- Workers attempting out-of-scope network or filesystem access.
- Staging directories left uncleaned after job completion.

A rejected archive is not necessarily an attack; it may be corrupted or produced by a different tool. Correlate source, frequency, metadata, and worker behavior to triage.

## 15. Controlled archive extraction review process

A review should follow the path from source to where files are consumed:

1. **Lock scope:** identify APIs, workers, pipelines, storage, formats, and environments permitted for testing.
2. **Map flows:** diagram upload, archive storage, queues, parsers, staging, scanning, and publication.
3. **Inspect libraries:** identify parser/versions, security advisories, and handling of paths, symlinks, special files, and metadata.
4. **Test path policy:** test absolute paths, `..`, mixed separators, drive/UNC, Unicode, reserved names, and collisions using test archives.
5. **Test link/file types:** verify symlinks, hard links, FIFOs, devices, and executable bits are rejected or handled per policy.
6. **Test quotas:** verify limits on compressed bytes, actual extracted bytes, entry count, file size, ratio, nested depth, CPU/RAM, and timeouts.
7. **Test filesystem:** verify fresh staging, least privilege, no symlink following, no overwrites, and cleanup.
8. **Test content:** verify scanning, quarantine, file type validation, and post-publish delivery.
9. **Test isolation:** verify workers lack host/admin privileges, secrets, or unneeded network access.
10. **Test telemetry:** verify logs/alerts capture required metadata without storing sensitive content.
11. **Remediate and verify:** fix policies/parsers, re-run valid and invalid tests, and update inventory.

Only test archive extraction on authorized assets. Use harmless test archives and temporary directories. Never test real archive bombs, create massive files, or exhaust disk space on production. Quotas can be verified using small simulated payloads and lowered limit configs in test environments.

## 16. Example: document import service

A platform allows customers to upload ZIPs containing invoices and CSV files. A worker pulls jobs from a queue, extracts into `uploads/{customerId}/`, then parses CSVs and creates records.

A review finds three weaknesses: `customerId` comes directly from the payload, entry names are concatenated onto the target path, and the worker runs under an account with write permissions to shared application directories. Furthermore, there is no cap on total decompressed bytes.

Improved design:

- Derive tenant/customer identity from the authenticated job and verify permissions before processing.
- Store archives in read-only input storage with server-generated job IDs.
- Create fresh per-job staging readable/writable only by the worker.
- Allow only ZIPs containing regular files and directories; reject link/special entries.
- Validate canonical paths, collisions, and reserved names prior to creating files.
- Bound archive bytes, entry count, per-file size, total actual bytes, duration, and concurrency.
- Parse CSVs using updated parsers in a sandbox, capping row/column counts and validating schemas.
- Scan and validate files before publishing to tenant-isolated storage.
- Prevent uploaded files from executing or being served from the application origin.
- Clean up staging by job status and store redacted audit metadata.

If an entry contains a path escaping root, the worker rejects the entire archive or entry per published policy, logs the reason, and publishes no partial data. Failed jobs must clean up staging without leaving half-imported state that corrupts business data.

## 17. Testing checklist

Execute using sample archives in a test environment:

| Case | Expected Result |
|---|---|
| Valid archive on allowlist | Extracted in staging and passes scan/validation steps |
| Entry with `../` or absolute path | Rejected; no files created outside staging |
| Entry with drive prefix or UNC path | Rejected per cross-platform policy |
| Name with mixed separators or NUL | Rejected or handled per defined normalization rules |
| Symlink/hard link in archive | Rejected unless explicitly required and supported |
| FIFO/device/socket entry | Rejected |
| Duplicate or colliding names after canonicalization | No overwrite; job rejected or entry dropped per policy |
| Entry exceeding file size limit | Stopped before breaching quota |
| Total decompressed bytes exceeding limit | Stream halted, staging cleaned up, reason logged |
| Entry count or nested depth exceeding threshold | Rejected before unbounded resource consumption |
| Encrypted archive / unsupported format | Rejected or routed to approved workflow |
| Parser encounters corrupted data | Error isolated; no partial results published |
| Worker lacks write rights outside staging | Tests confirm permissions are bounded |
| Job completes or fails | Staging and temporary files cleaned up per policy |
| Logs/telemetry | Contain no archive passwords or sensitive contents |

Record archive ID/hash, job ID, quota configuration, timestamp, and outcome; avoid retaining archives holding real data unnecessarily. Also test happy paths to ensure limits do not break legitimate business files.

## 18. Common mistakes

- **String-concatenating entry names to destination:** creates Zip Slip/path traversal risk.
- **Searching only for `../`:** misses absolute paths, drive/UNC, alternative separators, and cross-platform normalization.
- **Resolving paths while still allowing symlinks:** entries can escape staging via links.
- **Extracting into webroots or application directories:** active files can be served or executed in privileged contexts.
- **Trusting sizes declared in metadata:** decompressors can produce more bytes than declared or metadata may be untrusted.
- **Limiting only compression ratio:** misses archives with huge entry counts, high CPU cost, or large total volume.
- **Limiting bytes without limiting entry count:** masses of empty files still exhaust inodes and metadata.
- **Allowing unbounded nested archives:** creates uncontrolled recursion and total cost.
- **Restoring symlinks, owners, or executable bits:** lets archives dictate filesystem metadata.
- **Running extractors as admin/`root`:** magnifies impact when parsers or path policies fail.
- **Using default `extractall` on untrusted data:** skips essential entry/path/quota controls.
- **Scanning only outer archives:** child files after extraction can hold dangerous content.
- **Relying on antivirus as the sole defense:** does not stop path traversal, archive bombs, or parser exploits.
- **Failing to clean up staging:** leaves data behind, consumes disk, and risks subsequent jobs misreading files.
- **Skipping cache/origin checks after publish:** accepted files may be distributed with wrong permissions or `Content-Type`.

## 19. Self-check

1. Why can Zip Slip still occur even when an archive is extracted into a specific directory?
2. Why is searching for `..` via string matching insufficient to protect paths across multiple operating systems?
3. How can symlinks and hard links alter file write outcomes?
4. What forms do archive bombs take besides high compression ratios?
5. Why must actual decompressed bytes, entry count, CPU/time, and nested depth all be bounded?
6. Why should owners, permissions, or special files not be restored from untrusted archives?
7. What risks do dedicated staging, atomic publishing, and least privilege reduce?
8. Why does scanning the outer archive not replace validating every file after extraction?
9. What must an inventory record to connect archive source, parser, staging, worker identity, and output resources?

Once you can answer these questions, you can inventory extraction paths, evaluate archive paths and metadata, prevent writes outside permitted zones, bound resources, isolate parsers, and validate content prior to publishing. Safe archive extraction requires combining path policies, link handling, real quotas, updated parsers, least-privilege filesystem rights, and end-to-end monitoring across the file/resource lifecycle.
