# Archive entry path: controlling paths inside ZIP, TAR, and compressed packages

A compressed file contains more than data. ZIP, TAR, and many packaging formats also contain **entry names**, **object types**, **relative paths**, **permission metadata**, **symbolic links**, and sometimes links targeting other entries. During extraction, these names are typically converted into filesystem paths. If data from an archive is directly interpreted as a writable path, an entry can escape the destination directory or cause unintended file overwrites.

**Archive entry path** addresses controlling the translation of an archive entry name into an actual file or directory within proper trust boundaries, permission policies, and resource limits. The well-known **Zip Slip** vulnerability is an instance of **path traversal during extraction**: an entry carrying parent-directory components can cause the application to write files outside the intended directory. Yet path traversal is only part of the picture: symlinks, hardlinks, absolute names, Windows path rules, filename collisions, special file types, dangerous metadata, and archive bombs can also break an importer's assumptions.

Within the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, chapter **Files and paths**, this lesson treats archive entries as **untrusted data** that can turn into **filesystem navigation syntax**. The principle mirrors SQL parameterization, OS argument separation, template escaping, and other injection defenses: **never allow an externally supplied string to expand a program's control privileges**.

> **Core principle:** An archive entry name is not a trusted filesystem path. Define a naming policy, reject dangerous entries, extract into an isolated area, confine all file creation beneath a controlled root, never follow untrusted symlinks, and enforce data/resource limits. Checking path strings is necessary but **insufficient** if the filesystem can change between check and write.

Example entry names containing navigation syntax are strictly for analysis and unit tests inside learner-owned temporary directories; never extract unknown archives into production environments.

## 1. Learning objectives

After this lesson, you can:

- Explain archive entries, extraction roots, path components, lexical normalization, and containment.
- Describe **Zip Slip** mechanics and distinguish it from upload filename traversal or ordinary filesystem path traversal.
- Recognize suspicious entry names: **../**, absolute paths, Windows separators, drive letters, UNC, empty names, NUL, repeated separators, and platform-specific names.
- Understand why **normalizing before checking** can mask initial traversal if checks are ordered improperly.
- Distinguish **string-based path checks** from **real filesystem object checks** and TOCTOU risks.
- Prevent attack chains built on **symlinks, hardlinks, junctions/reparse points, special files**, and intentionally ordered entries.
- Design policies that **extract only regular files/directories** or a finite set of entry types.
- Limit **entry counts, entry sizes, total expanded bytes, compression ratios, depth, filename lengths, CPU/time, and concurrency**.
- Write a reference ZIP extractor in Python/POSIX enforcing name checks, entry types, and **directory file descriptor** operations.
- Understand limitations of convenience extraction APIs in Python, Java, Node.js, and TAR formats.
- Build test matrices and verify rollback/cleanup, collisions, file permissions, caching, and multi-OS behavior.
- Connect archive extraction to downstream injection, malware scanning, sandboxing, and authorization.

## 2. What is an archive entry?

A ZIP file may contain:

~~~text
report.zip
├── manifest.json
├── assets/
│   ├── cover.png
│   └── icon.svg
└── data/
    └── records.csv
~~~

Inside the archive, names such as **assets/cover.png** are **entry name strings**. They are not inherently safe paths on the system where the application extracts them.

Suppose the extraction root is:

~~~text
/srv/app/imports/job-123/
~~~

A valid entry:

~~~text
data/records.csv
~~~

maps to:

~~~text
/srv/app/imports/job-123/data/records.csv
~~~

This path lies inside the extraction root as intended.

However, if code performs simple concatenation:

~~~python
# DESIGN FLAW if entry.name has not been verified.
destination = root / entry.name
write_file(destination, entry.data)
~~~

it grants the archive creator influence over the path structure. An entry name containing parent-directory segments can escape root, or an existing symlink can redirect file opening elsewhere.

### 2.1. Compressed files contain both data and executable-meaning metadata

An archive entry can specify:

| Field | Meaning | Risk |
| --- | --- | --- |
| **Name/path** | Intended creation path in archive tree | Traversal, absolute path |
| **Type** | Regular file, directory, symlink, hardlink, special | Writing outside root or system impact |
| **Uncompressed size** | Size after decompression | Disk/memory exhaustion |
| **Compressed size** | Size inside archive | Compression-ratio abuse |
| **Mode/permissions** | POSIX permission bits | Executable/setuid, overly broad permissions |
| **Owner/group** | UID/GID or names | Privilege/ownership confusion |
| **Modification time** | Timestamp | Forensic/cache anomalies |
| **Link target** | Link destination in TAR or ZIP symlink metadata | Escaping extraction root |
| **Extended metadata** | PAX, xattr, ACL, alternate streams | Platform-dependent semantics |

Not every format carries all these fields. Having metadata present does not mean the application must apply it to the filesystem. **Restore only the attributes required and approved by business needs.**

### 2.2. Paths inside archives are a language with grammar

An entry path consists of **segments** separated by `/` (common in ZIP and TAR). Special segments may include:

- **.**: current directory;
- **..**: parent directory;
- Empty segments from consecutive `/` characters;
- Separator differences between POSIX and Windows;
- Absolute prefixes or drive/UNC;
- Unicode/case variations causing collisions;
- Platform-reserved names.

These strings need no SQL or JavaScript to cause injection: **the filesystem path parser itself is where data strings become navigation directives**.

## 3. Zip Slip mechanics: paths escaping root

Suppose an externally supplied archive contains entries:

~~~text
photos/avatar.png
notes/readme.txt
../../outside.txt
~~~

The third entry has **two parent components**. If the extraction root is:

~~~text
/home/service/work/jobs/job-123/
~~~

direct resolution can yield a path outside the job directory. Impact depends on the root, process privileges, and existing files:

- Overwriting an application-writable file;
- Replacing configuration files or static assets;
- Corrupting another job's results;
- Breaking tenant isolation;
- Under permissive privileges and downstream execution, leading to more severe risks;
- Causing denial of service by overwriting or deleting files.

**Not every path traversal automatically yields RCE.** Consequences depend on where writes land, process privileges, content type, and downstream steps. The defensive objective is preventing any archive entry name from escaping the extraction root regardless of what target files exist.

### 3.1. Flawed flow

~~~mermaid
flowchart TD
    A["Client/partner-supplied archive"] --> B["Read entry name from ZIP/TAR"]
    B --> C["Join root + entry name"]
    C --> D["OS path resolution"]
    D --> E{"Path truly inside root?"}
    E -->|"Yes"| F["File stays inside job directory"]
    E -->|"No"| G["May write outside permitted area"]
    X["Missing validation / symlink safety"] -.-> C
~~~

### 3.2. Flawed prefix-based checking

Do not use:

~~~python
# WRONG: commonprefix compares characters, not path components.
import os

if os.path.commonprefix([root, target]) == root:
    write_file(target, data)
~~~

Consider two paths:

~~~text
/srv/import/job
/srv/import/job-evil/file.txt
~~~

They share the character prefix **/srv/import/job** yet have no parent–child directory relationship.

For normalized paths on the same OS, **os.path.commonpath** or path-component-aware APIs are better suited than **commonprefix**. Still, lexical containment checks remain **insufficient** when symlinks or races are possible.

### 3.3. Normalization checks do not guarantee safety by themselves

A developer might normalize the entry name:

~~~text
reports/../../outside.txt
    -> ../outside.txt
~~~

Simply joining onto root after normalization and trusting the result without checking containment can still escape.

A strict design usually has **two layers**:

1. **Evaluate raw entry-name policy:** reject absolute paths, parent segments, out-of-contract separators/encodings, and invalid names;
2. **Compute destination paths inside root** using path-aware APIs and safe filesystem operations without following externally controlled symlinks.

If business logic does not need **.** or **..**, reject them outright instead of silently rewriting them.

### 3.4. Do not rewrite dangerous paths into harmless names and continue

For example, avoid simply turning:

~~~text
../../config/app.yml
    -> app.yml
~~~

by taking the basename. That can cause multiple entries to write into one file, obscure signs of a malformed archive, and cause contents to mismatch manifests or signatures.

**Rejecting with a clear reason** is usually better than silently stripping dangerous prefixes. If a migration format requires name sanitization, explicitly define collision handling, provenance, and no-unintended-overwrite rules.

## 4. Trust boundaries of an extraction pipeline

~~~mermaid
flowchart TD
    A["Upload / email / partner / queue<br/>untrusted archive"] --> B["Auth, media check,<br/>max input bytes"]
    B --> C["Archive parser reads entry manifest<br/>metadata, types, sizes"]
    C --> D["Path/name policy<br/>type + depth + collision"]
    D --> E["Resource budgets<br/>files, bytes, ratio, time"]
    E --> F["Private staging directory<br/>pinned root / safe handles"]
    F --> G["Create directories/files<br/>no-follow, no overwrite"]
    G --> H["Scan / validate contents<br/>do not execute files"]
    H --> I["Controlled publish of results<br/>authorization and atomic workflow"]
    J["Reject + cleanup<br/>on policy violation"] -.-> D
    J -.-> E
    J -.-> G
~~~

**A safe root is a capability**, not just a string **/tmp/job**. The system must know who can alter root, whether parent directories can be replaced by symlinks, and how file opens remain confined to root.

### 4.1. Typical data flow

~~~text
HTTP upload body
  -> temporary archive file
  -> ZIP/TAR library
  -> entry name + entry metadata
  -> extractor callback
  -> OS filesystem APIs
  -> uploaded content processing
~~~

At every stage:

- The input archive is just untrusted bytes;
- An archive library may **parse the format correctly** without enforcing business security policies;
- Entry filenames/paths must undergo validation;
- Actual file opens have side effects and depend on the OS;
- Extracted files may still carry HTML, XML, scripts, macros, or documents causing downstream bugs.

### 4.2. Responsibilities across layers

| Layer | Responsibility |
| --- | --- |
| **Ingress/API** | Authentication, upload size, rate limits |
| **Archive reader** | Decode format, return metadata, read data streams |
| **Entry policy** | Names, path segments, types, depth, count, collisions |
| **Filesystem writer** | Create files inside root, no link following/races, no-clobber |
| **Resource controller** | Total bytes, ratio, CPU, memory, disk, time |
| **Content validator** | Verify each file's format and valid contents |
| **Publisher** | Decide which files are usable and who may access them |
| **Audit** | Reason codes, job ID, entry/byte counts; never log full contents |
| **Cleanup** | Delete staging with proper privileges, handle errors/retries/idempotency |

Calling **ZipFile.extractall** or similar APIs alone does not replace this entire pipeline. Default protections vary across formats, versions, and APIs, and may not satisfy product link/collision/quota/publish policies.

## 5. Entry naming rules: POSIX, Windows, and portability

Archives are often created on a different OS from the extracting system. Checking rules solely for the current OS can miss dangerous names when files move to another environment.

### 5.1. POSIX paths

On POSIX:

- **/** is the path separator;
- A path starting with **/** is absolute;
- **..** traverses to the parent directory under lexical resolution;
- **.** refers to the current directory;
- **\\** is usually an ordinary filename character, not an OS separator.

Yet if the same archive is extracted on Windows or a library converts **\\** into a separator, its meaning changes.

### 5.2. Windows paths

On Windows, consider:

| Form | Issue |
| --- | --- |
| **C:\folder\file** | Drive-qualified absolute path |
| **C:/folder/file** | Windows path with forward slashes |
| **C:relative.txt** | Drive-relative; depends on drive's current working directory |
| **\Windows\file** | Root-relative path on current drive |
| **\\server\share\file** | UNC network path |
| **\\?\...** | Extended-length/device-like path prefix |
| **folder\..\outside** | Traversal via backslash |
| **file.txt:stream** | NTFS Alternate Data Stream semantics |
| **CON, NUL, PRN, AUX** | Special or reserved device names, depending on context |
| **name.**, **name ** | Trailing dots/spaces may be normalized |
| **Folder/File** and **folder/file** | Collision on case-insensitive filesystems |

These rules depend on Windows APIs, filesystems, and configurations. If a product accepts multi-platform archives, adopt a **strict portable subset** rather than trying to emulate every platform nuance.

### 5.3. Portable ZIP/TAR entry name policy

A straightforward policy for apps importing only files and folders:

- Accept only **/** as the separator in entry names.
- Reject backslashes **\\** completely unless compatibility demands otherwise.
- Reject empty, absolute, or **..**-containing paths.
- Reject **.** segments and empty segments, except a trailing `/` on directory entries.
- Reject **NUL**, control chars, and colons unless needed.
- Reject Windows drive/UNC/device syntax.
- Reject reserved basenames if Windows compatibility is required.
- Cap code points/UTF-8 bytes of paths and individual segments.
- Cap directory nesting depth.
- Enforce clear Unicode normalization and collision policies.
- Disallow entry types other than **regular file** and **directory**.
- Disallow overwriting existing paths, especially case-only variants.

No single regex guarantees safety on every filesystem. **Business contracts should define the allowed name subset**, and the filesystem writer must then enforce containment separately.

### 5.4. Percent encoding matters only if actually decoded

The string **%2e%2e%2f** resembles a URL-encoded parent segment, yet in an ordinary ZIP entry name it is just literal characters unless the pipeline URL-decodes it.

If the application explicitly URL-decodes before writing, the final representation can yield **../**. Therefore:

~~~text
Raw archive entry name
  -> character encoding decode (per archive format)
  -> optional app transform (if any)
  -> name policy
  -> filesystem API
~~~

Never run multi-round URL decoding just to "clean" filenames. If business logic does not require percent decoding, **do not add that step**.

### 5.5. Unicode, casefolding, and collisions

Two visually identical names can have different bytes due to Unicode normalization. On certain filesystems or applications, distinct names can be treated as identical when stored, looked up, or displayed.

Cases to consider:

- Vietnamese diacritics encoded via combining marks vs. precomposed code points;
- **Readme.txt** and **README.TXT**;
- Names ending with dots/spaces on Windows;
- Two entries with identical names inside the same ZIP;
- One entry is file **assets**, another needs directory **assets/**;
- Distinct paths becoming identical after normalization.

**Avoid silent overwrite by default.** An importer can reject duplicate or conflicting entries by policy rather than depending on extraction order. When supporting multiple platforms, collision policies can use normalized/casefolded logical keys to catch conflicts upfront while relying on safe filesystem creation to prevent races.

## 6. Lexical containment is not filesystem containment

### 6.1. Lexical containment

Suppose root is:

~~~text
/var/app/staging/job-123
~~~

and relative entry is:

~~~text
docs/report.pdf
~~~

Path normalization and component-aware checks can confirm the destination stays beneath root **in the string/path model**.

APIs like:

- Python **os.path.commonpath** on normalized paths;
- Java **Path.normalize / Path.startsWith**;
- Node.js **path.resolve / path.relative**;

all avoid character-prefix bugs. However, they generally cannot prove the filesystem actually stayed within bounds if symlinks or concurrent mutations exist.

### 6.2. Symlinks alter the real path

Suppose root contains:

~~~text
staging/job-123/
└── assets -> /outside/dir
~~~

An entry named:

~~~text
assets/cover.png
~~~

appears lexically inside root. Yet if the filesystem resolver traverses the **assets** symlink, the new file can be created at **/outside/dir/cover.png**.

**Rejecting `..` is not enough.** Traversal via filesystem links must be controlled.

### 6.3. TOCTOU: check and use are not atomic

A code path:

~~~text
Check: destination lies under root
     ↓
An actor with write access replaces directory with symlink
     ↓
Open/write destination using path string
~~~

is a **time-of-check to time-of-use (TOCTOU)** risk.

Even when using **Path.resolve** to verify real paths at T1, the filesystem can change before **open** at T2. Writes must use **no-follow, pinned directory handles, ownership isolation, or OS sandboxes** as appropriate, not merely prior string checks.

### 6.4. Containment has two independent conditions

1. **Entry name is permitted:** not absolute/traversal, valid grammar, no collisions.
2. **Actual file is created inside the permitted region:** follows no symlinks/hardlinks/reparse paths, race-free, no out-of-policy overwrite.

A secure system requires both.

## 7. Archive links: symbolic links and hard links

### 7.1. Symlinks

TAR supports symbolic link entries. Some ZIPs encode symlink information via Unix mode bits/metadata.

A mock archive contains:

~~~text
entry 1: cache (symlink to an area outside root)
entry 2: cache/output.txt (regular file)
~~~

If the extractor creates the symlink in entry 1 and then follows it when writing entry 2, data can escape the extraction root **even though no entry name contains `..`**.

A simple, verifiable policy for imports that do not need links is:

**Reject all symlink entries and never follow symlinks in parent directories when creating files.**

### 7.2. Hardlinks

TAR can also describe hardlinks. A hardlink is a directory entry pointing to the same inode as another file on supporting filesystems. If an extractor creates a hardlink to an out-of-scope file or writes through the link, unintended overwrites can occur.

When hardlinks are unnecessary:

- Reject hardlink entries;
- Never assume link targets represent permitted paths;
- Never copy/restore link metadata blindly;
- Never accept archive options to overwrite existing files.

### 7.3. Junctions and reparse points

On Windows, **junctions/reparse points** can redirect filesystem traversal differently from POSIX symbolic links. A Linux example using **O_NOFOLLOW** must **not** be treated as portable to Windows.

Windows requires appropriate APIs/flags and filesystem policies, typically via hardened extraction libraries or restricted isolated workers. String path checks do not solve all reparse-point races.

### 7.4. Special files and TAR metadata

TAR can include entry types such as:

- Character/block devices;
- FIFOs/pipes;
- Symbolic/hard links;
- Directories;
- Regular files;
- PAX/extended attribute metadata.

A generic extractor should never create device nodes or FIFOs from untrusted archives, especially when running with elevated privileges.

If the use case only needs document contents, define:

~~~text
Allowed:
  regular file
  directory

Rejected:
  symlink
  hardlink
  device
  fifo
  unknown/special type
~~~

Also discard or normalize permissions/owner/group/timestamps per policy; never apply mode/owner from archives arbitrarily.

## 8. Designing a fail-closed extractor

### Step 1: confirm purpose and source

Identify what the archive is used for:

- Uploading documents for preview;
- Importing CSV/XML data;
- Extracting asset packages;
- Updating themes/templates;
- Restoring authorized backups;
- Receiving partner bundles.

If an app only needs **data/records.csv**, it can **read just that entry in memory/stream and validate data** without creating an entire archive tree on disk.

### Step 2: prepare a dedicated staging root

Create a temporary directory:

- Under a service-owned area;
- Not sharing write access with untrusted actors;
- Separate from production targets or source code;
- With a server-generated name/ID;
- With disk/memory/time quotas;
- Free of unexpected symlinks;
- Never using a client-specified path.

If running inside containers, do not grant the extractor access to unneeded volumes/secrets.

### Step 3: metadata preflight

Iterate through entry metadata to check:

- Entry count;
- Entry name grammar/depth/length;
- Duplicates/collisions;
- Entry types;
- Declared uncompressed/compressed sizes;
- Total expected expanded bytes;
- Compression ratios;
- File/directory conflicts;
- Encryption/unsupported features.

**Metadata can be false or incomplete.** Never trust entry headers alone; while streaming data, keep counting actual bytes and stop if quotas are exceeded.

### Step 4: reject dangerous paths and links

Reject:

- Absolute, drive-relative, UNC/device paths;
- Parent segments **..**;
- Backslashes under a portable policy;
- Symlink/hardlink/special entries;
- Paths with empty names or invalid structures;
- Duplicate or conflicting entries.

Never silently strip prefixes or flatten directories by basename without an explicit contract.

### Step 5: use safe filesystem operations

Prefer the **directory handle** model:

- Open the trusted root directory;
- Create each directory component beneath the current handle;
- When opening the next directory, do not follow symlinks;
- When creating files, use **exclusive creation** and **no-follow** where OS supports it;
- Never treat a target path string as an independent authority;
- Never overwrite existing files;
- Close all handles properly;
- Handle errors fail-closed.

### Step 6: enforce quotas during extraction

Track **actual decompressed bytes**, not only declared sizes. Bound file count, total bytes, single-file bytes, time, and concurrency.

If transaction-like behavior is needed, extract to staging, validate everything, then publish via a controlled operation. Avoid publishing individual files before knowing the entire archive is valid.

### Step 7: validation and publishing

Once extraction finishes:

- Validate contents per file type/schema;
- Scan for malware when required by the threat model;
- Never execute untrusted scripts/macros/import hooks;
- Verify manifests/checksums/signatures if required by the use case;
- Map outputs to logical identifiers rather than raw paths;
- Publish only resources allowed by authorization.

### Step 8: cleanup and auditing

On error:

- Abort the task;
- Close file descriptors;
- Prevent partial files from appearing in production areas;
- Clean up service-owned staging safely;
- Log reason codes, job IDs, counts/sizes; never log raw archive payloads or arbitrary full filenames.

## 9. Python example: validating entry names with a portable policy

The following example is written to **reject**, not attempt to fix, names outside the permitted subset.

~~~python
import re
import unicodedata

MAX_PATH_CHARS = 240
MAX_SEGMENT_CHARS = 100
MAX_DEPTH = 12

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

def validate_archive_name(raw_name: str, is_dir: bool) -> tuple[str, ...]:
    if not isinstance(raw_name, str):
        raise ValueError("entry name must be text")

    if not raw_name or len(raw_name) > MAX_PATH_CHARS:
        raise ValueError("invalid entry path length")

    if unicodedata.normalize("NFC", raw_name) != raw_name:
        raise ValueError("non-canonical Unicode path")

    if "\\" in raw_name or ":" in raw_name:
        raise ValueError("unsupported path syntax")

    if raw_name.startswith("/") or raw_name.startswith("//"):
        raise ValueError("absolute archive path")

    if raw_name.endswith("/") != is_dir:
        raise ValueError("entry type and path suffix disagree")

    path_without_directory_slash = (
        raw_name[:-1] if is_dir else raw_name
    )
    parts = tuple(path_without_directory_slash.split("/"))

    if not parts or len(parts) > MAX_DEPTH:
        raise ValueError("invalid path depth")

    for part in parts:
        if part in ("", ".", ".."):
            raise ValueError("invalid path component")

        if len(part) > MAX_SEGMENT_CHARS:
            raise ValueError("path component too long")

        if part.endswith((" ", ".")):
            raise ValueError("unsafe trailing space or dot")

        if any(ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F
               for ch in part):
            raise ValueError("path contains control characters")

        # Windows reserved device names can still be risky
        # when an extension is added, e.g., CON.txt.
        stem = part.split(".", 1)[0].upper()
        if stem in WINDOWS_RESERVED:
            raise ValueError("reserved filename")

    return parts
~~~

### 9.1. What this function accomplishes

- Rejects **../** or **./** segments;
- Disallows drive/colon/backslash syntax;
- Rejects absolute POSIX names;
- Rejects control chars, unsafe Windows trailing dots/spaces, and reserved device basenames;
- Enforces path/segment/depth bounds;
- Enforces a consistent Unicode NFC policy;
- Returns path segments for separate handling by the writer.

### 9.2. What this function does not guarantee

- Does not create files or prove filesystem containment;
- Does not check duplicate/casefold collisions across entries;
- Does not resolve symlinks, hardlinks, or races;
- Does not limit decompressed bytes;
- Does not check file types/extensions/contents;
- Does not support all valid filenames on every OS;
- The policy is intentionally **a portable subset**;
- Does not preserve security if downstream code re-decodes or renames paths after validation.

For an app supporting only strict ASCII regex filenames, an even smaller subset can be chosen—for example **a-z, A-Z, 0-9, _, -, .**, while still blocking single/double dots, reserved names, and collisions. **Regex allowlists do not replace filesystem-safe creation.**

## 10. Attack chains without `..` and why policies must be broader

### 10.1. Symlink-first

~~~text
Archive:
  entry 1: docs -> (symlink outside root)
  entry 2: docs/report.txt
~~~

If the extractor follows symlinks, entry 2 escapes root even though the name lacks parent segments.

### 10.2. Absolute paths

~~~text
Archive entry:
  /srv/app/config/settings.json
~~~

Archive readers/writers may resolve absolute paths differently; a portable policy must reject them rather than relying on APIs stripping leading `/`.

### 10.3. Drive-relative or UNC paths

~~~text
C:notes.txt
\\server\share\report.csv
folder\..\outside.txt
~~~

These carry special meaning in Windows contexts. Even when POSIX treats backslashes as ordinary characters, a system transferring files to Windows later can interpret them differently.

### 10.4. Duplicate-name overwrites

~~~text
data/config.json
data/config.json
~~~

Two entries with the same name cause behavior to depend on ordering and overwrite modes. A sound policy rejects duplicates, or enforces deterministic approved rules with clear auditing.

### 10.5. File/directory collisions

~~~text
assets
assets/logo.png
~~~

If **assets** is a file and then also a parent folder, the extractor may error, overwrite, or behave inconsistently. Preflight checks archive-wide consistency before creating files.

### 10.6. Unicode/case collisions

~~~text
Reports/summary.csv
reports/summary.csv
~~~

On case-insensitive filesystems, they can map to the same object. Cross-platform policies should reject collisions using normalized logical keys while preventing overwrites at the filesystem layer.

### 10.7. Path after transformation differs from checked path

An app might rename, URL-decode, Unicode-normalize, or flatten directories **after** checking entry names. If the final used path differs from the validated path, validation is bypassed.

**Correct order:** fix the final contract/representation, validate on that representation, then write using safe filesystem APIs without passing through another interpreter that alters semantics.

## 11. Python/POSIX example: extracting ZIP into staging via directory handles

The illustration below goes beyond path-string validation. It uses **directory file descriptors** and POSIX flags **O_DIRECTORY**, **O_NOFOLLOW**, and **O_EXCL** to avoid following symlinks in created or opened components while forbidding file overwrites.

**Scope of example:**

- Runs only on POSIX systems supporting the used flags and **dir_fd** APIs.
- Accepts only ZIP entries that are **regular files** or **directories**.
- Intended solely for a **freshly created staging directory inside a private parent** where untrusted actors lack write permissions.
- Does not restore owner/group/mode from the archive.
- Includes illustrative quotas; production needs workload-tuned limits.
- Does not handle TAR, hardlinks, or ZIP encryption.
- Serves as a **defensive extractor pattern** needing integration with real tests and sandboxes, not a claim of universal platform compatibility.

### 11.1. Preflight step and resource budget

~~~python
import io
import os
import stat
import zipfile

MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_ENTRIES = 512
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_RATIO = 100
READ_CHUNK = 64 * 1024

def inspect_zip_entries(archive: zipfile.ZipFile):
    infos = archive.infolist()

    if len(infos) > MAX_ENTRIES:
        raise ValueError("too many ZIP entries")

    validated = []
    logical_keys = set()
    regular_file_keys = set()
    total_declared = 0

    for info in infos:
        if info.flag_bits & 0x01:
            raise ValueError("encrypted entries unsupported")

        is_dir = info.is_dir()
        parts = validate_archive_name(info.filename, is_dir)

        # Check object type encoded via Unix metadata.
        # ZIPs do not always carry Unix file-type bits.
        if info.create_system == 3:
            mode = (info.external_attr >> 16) & 0xFFFF
            file_type = stat.S_IFMT(mode)
            allowed_type = stat.S_IFDIR if is_dir else stat.S_IFREG

            if file_type not in (0, allowed_type):
                raise ValueError("ZIP link or special entry forbidden")

        # Casefold check prevents some collisions on case-insensitive
        # systems. Does not replace O_EXCL/no-follow.
        key = "/".join(part.casefold() for part in parts)
        if key in logical_keys:
            raise ValueError("duplicate ZIP entry path")
        logical_keys.add(key)

        if not is_dir:
            regular_file_keys.add(key)

            if info.file_size > MAX_FILE_BYTES:
                raise ValueError("single file exceeds budget")

            total_declared += info.file_size
            if total_declared > MAX_TOTAL_BYTES:
                raise ValueError("archive exceeds output budget")

            compressed = max(info.compress_size, 1)
            if info.file_size > MAX_RATIO * compressed:
                raise ValueError("compression ratio exceeds budget")

        validated.append((info, parts, is_dir))

    # A regular file cannot be the parent directory of another entry.
    for _, parts, _ in validated:
        for length in range(1, len(parts)):
            parent_key = "/".join(
                part.casefold() for part in parts[:length]
            )
            if parent_key in regular_file_keys:
                raise ValueError("file/directory path conflict")

    return validated
~~~

### 11.2. Why check both metadata and actual bytes?

- **info.file_size** and **info.compress_size** enable early rejection, yet must not be the sole limit.
- **total_declared** blocks excessive declared total output.
- **compression ratio** blocks overly compressed archives per policy; valid text files can compress well, so tune thresholds to workloads.
- **logical_keys** blocks duplicate/casefold collisions at policy level.
- **regular_file_keys** blocks file/directory conflicts.
- **Unix mode bits** help detect ZIP symlink/special entries encoded under that convention.
- Since ZIPs can have missing or inconsistent metadata, the subsequent writer must still verify **actual bytes** and types via safe operations.

**Metadata note:** For ZIPs from other platforms, external file-type bits might be absent. This code never tries to create symlinks from entries; it creates only regular files/directories via corresponding syscalls, so unrecognized metadata never becomes a link. If a format/producer uses proprietary extensions to create special files, build a dedicated policy/reader before deploying.

### 11.3. Helper to open each component without following symlinks

~~~python
def require_posix_open_features():
    for flag_name in ("O_DIRECTORY", "O_NOFOLLOW", "O_EXCL"):
        if not hasattr(os, flag_name):
            raise RuntimeError("required POSIX feature unavailable")

    # dir_fd support varies across platforms/runtimes.
    if os.mkdir not in os.supports_dir_fd:
        raise RuntimeError("mkdir(dir_fd=...) unavailable")
    if os.open not in os.supports_dir_fd:
        raise RuntimeError("open(dir_fd=...) unavailable")

def open_directory_below(parent_fd: int, component: str) -> int:
    try:
        os.mkdir(component, mode=0o700, dir_fd=parent_fd)
    except FileExistsError:
        # Accepted only if opening as directory below succeeds.
        # If object is a symlink/file, O_DIRECTORY+O_NOFOLLOW fails.
        pass

    return os.open(
        component,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        dir_fd=parent_fd
    )

def open_or_make_directory_path(root_fd: int, parts):
    current = os.dup(root_fd)

    try:
        for component in parts:
            child = open_directory_below(current, component)
            os.close(current)
            current = child
        return current
    except BaseException:
        os.close(current)
        raise
~~~

**Significance:**

- **dir_fd** anchors operations to an already-opened directory instead of repeatedly resolving full path strings from the current working directory.
- **O_DIRECTORY** requires the opened object to be a directory.
- **O_NOFOLLOW** prevents following symlinks at the final component of each open; because the code steps component by component checking each time, it does not rely on one open across multiple intermediate symlinks.
- Even if another actor alters directories concurrently, holding open file descriptors keeps path operations relative to the opened directory object rather than a mutable path string. **Private staging ownership** remains vital to prevent other races/cross-user interference.
- **FileExistsError** here does not prove a valid directory: the subsequent no-follow open verifies it is a directory at operation time.

### 11.4. Writing each file via directory handle without overwriting

~~~python
def safe_extract_zip_bytes(archive_bytes: bytes, staging_root: str):
    require_posix_open_features()

    if not isinstance(archive_bytes, bytes):
        raise TypeError("ZIP source must be bytes")
    if not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("invalid archive size")

    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
        entries = inspect_zip_entries(archive)

        # staging_root must be a private empty directory freshly created
        # by caller under a trusted parent. Never accept root from client.
        root_fd = os.open(
            staging_root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )

        total_written = 0

        try:
            for info, parts, is_dir in entries:
                if is_dir:
                    dir_fd = open_or_make_directory_path(
                        root_fd, parts
                    )
                    os.close(dir_fd)
                    continue

                parent_fd = open_or_make_directory_path(
                    root_fd, parts[:-1]
                )

                try:
                    file_fd = os.open(
                        parts[-1],
                        os.O_WRONLY | os.O_CREAT |
                        os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=parent_fd
                    )

                    # os.fdopen takes ownership of file_fd upon success.
                    with os.fdopen(file_fd, "wb") as output:
                        with archive.open(info, "r") as source:
                            file_written = 0

                            while True:
                                chunk = source.read(READ_CHUNK)
                                if not chunk:
                                    break

                                file_written += len(chunk)
                                total_written += len(chunk)

                                if file_written > MAX_FILE_BYTES:
                                    raise ValueError(
                                        "file budget exceeded"
                                    )
                                if total_written > MAX_TOTAL_BYTES:
                                    raise ValueError(
                                        "total budget exceeded"
                                    )
                                if file_written > info.file_size:
                                    raise ValueError(
                                        "declared size mismatch"
                                    )

                                output.write(chunk)

                            if file_written != info.file_size:
                                raise ValueError(
                                    "declared size mismatch"
                                )
                finally:
                    os.close(parent_fd)
        finally:
            os.close(root_fd)
~~~

**Do not deploy this snippet as a standalone production utility.** It only illustrates key principles for ZIP and POSIX: pre-validate, create only regular files/directories, open every parent directory via file descriptor, never follow symlinks, and never clobber existing files.

### 11.5. Callers must create dedicated staging and publish after validation

~~~python
import tempfile

def process_uploaded_zip(blob: bytes, trusted_stage_parent: str):
    # trusted_stage_parent is a service-owned directory with no
    # untrusted writers, prepared ahead of time.
    with tempfile.TemporaryDirectory(
        prefix="extract-",
        dir=trusted_stage_parent
    ) as staging:
        safe_extract_zip_bytes(blob, staging)

        # TODO: validate all contents per business contract:
        # MIME/schema/manifest, checksums, malware policy, quotas.
        # TODO: publish via dedicated authorization and atomic workflow.
        #
        # On exiting the block, TemporaryDirectory cleans up staging.
        # In production, rollback/cleanup and publishing must be
        # tested for process crashes or terminated tasks.
~~~

A private staging directory is a **design requirement**, not an implementation detail replaceable by a shared directory writable by others. If the root or parent directory can be swapped for a symlink by an untrusted actor before opening, a path-string API is insufficient. Root should be created under a trusted parent, have explicit owner/permissions, be opened via handle, and remain handle-pinned throughout operations.

### 11.6. Limitations of this example

- **Cross-platform:** Does not run verbatim on Windows; requires Windows-appropriate safe extraction APIs handling reparse points and share permissions.
- **Archive size:** Source is an in-memory byte array, fitting small examples; large uploads need bounded streams and storage policies.
- **CPU/time:** Lacks deadlines, process isolation, cancellation supervisors, or rate/concurrency limits.
- **Atomic publish:** Lacks transactions or verified rename/promote mechanics; staging is only the first phase.
- **Filesystem quota:** Lacks per-process disk quotas, inode quotas, or cgroup/volume quotas.
- **Metadata:** Does not restore permissions, owner, group, ACLs, xattrs, or timestamps.
- **Encrypted ZIP:** Rejected at preflight; does not attempt arbitrary password parsing.
- **Extra fields:** Lacks business-specific validation of archive extensions.
- **Mixed OS:** Casefold/NFC only helps curb collisions; does not cover every filesystem normalization quirk.
- **OS syscall details:** Flags and semantics depend on kernel/filesystem; test on target runtimes.
- **Exception hygiene:** Partial staging files must be cleaned up cleanly, never published on failure.
- **Archive integrity:** ZIP CRCs detect data corruption, not source authenticity or cryptographic security signatures.

**If the app does not need a file tree**, avoid writing to disk completely by reading only allowlisted entries directly from the archive into a bounded data parser. This usually provides a much smaller attack surface.

## 12. Java: component-wise path checks, without stopping at lexical checks

Java NIO offers **Path.resolve**, **normalize**, and **startsWith**. An illustrative snippet for lexical validation:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class ArchivePathPolicy {
    public static Path lexicalDestination(
        Path trustedRoot, String entryName
    ) {
        if (entryName == null || entryName.isEmpty()) {
            throw new IllegalArgumentException("empty entry");
        }

        // Portable subset: forbid backslashes, colons, absolute names,
        // and any dot/dot-dot components.
        if (entryName.startsWith("/") ||
            entryName.indexOf('\\') >= 0 ||
            entryName.indexOf(':') >= 0) {
            throw new IllegalArgumentException("unsafe path syntax");
        }

        String withoutTrailingSlash = entryName.endsWith("/")
            ? entryName.substring(0, entryName.length() - 1)
            : entryName;

        for (String segment : withoutTrailingSlash.split("/", -1)) {
            if (segment.isEmpty() ||
                segment.equals(".") ||
                segment.equals("..")) {
                throw new IllegalArgumentException("unsafe segment");
            }
        }

        Path root = trustedRoot.toAbsolutePath().normalize();
        Path relative = Paths.get(withoutTrailingSlash);
        if (relative.isAbsolute()) {
            throw new IllegalArgumentException("absolute entry");
        }

        Path destination = root.resolve(relative).normalize();
        if (!destination.startsWith(root)) {
            throw new IllegalArgumentException("entry escapes root");
        }
        return destination;
    }
}
~~~

### 12.1. startsWith is component-aware, yet does not block symlinks

**Path.startsWith(root)** on normalized Paths operates on path components, improving on string prefixes. However, if root already contains symlinks, junctions, or an actor can alter directories during writes, a lexically valid destination can still point outside upon real filesystem resolution.

Hence the code above is only a **lexical validator**, not a complete safe extractor.

When writing files from untrusted archives in Java:

- Prefer a **private empty staging directory**;
- Reject symlink/hardlink entries and special metadata;
- Open files with no-follow, no-clobber semantics;
- On supporting platforms/providers, consider **SecureDirectoryStream** or equivalents to operate relative to directory objects;
- Verify actual provider and filesystem behavior;
- Never copy all archive permissions;
- Enforce quotas, cleanup, and atomic publishing.

### 12.2. ZIP APIs

Java's **ZipInputStream**, **ZipFile**, or third-party compression libraries return entry names. Developers must never take that name and call **new File(root, entryName)** or **Files.copy** without applying policy.

Some modern extractors and libraries add traversal protections, yet protection scope varies by API/version and does not necessarily cover links, duplicates, quotas, or cross-platform semantics. **Verify the behavior of the exact library in use** rather than assuming it is "safe because it is a standard API."

## 13. Node.js and TypeScript: path validation does not replace a safe writer

A ZIP library in Node.js typically yields entry names and leaves file destination decisions to the application. If the business contract needs only a POSIX-style name subset, validate as follows:

~~~javascript
import path from "node:path";

const MAX_ENTRY_CHARS = 240;
const MAX_DEPTH = 12;

function validateEntryName(name, isDirectory) {
  if (typeof name !== "string" ||
      !name || name.length > MAX_ENTRY_CHARS) {
    throw new Error("invalid entry name");
  }

  if (name.startsWith("/") ||
      name.includes("\\") ||
      name.includes(":") ||
      name.includes("\0")) {
    throw new Error("unsupported path syntax");
  }

  if (name.endsWith("/") !== isDirectory) {
    throw new Error("directory suffix mismatch");
  }

  const normalizedName = isDirectory
    ? name.slice(0, -1)
    : name;

  const components = normalizedName.split("/");
  if (components.length > MAX_DEPTH) {
    throw new Error("entry depth exceeded");
  }

  for (const component of components) {
    if (!component || component === "." ||
        component === "..") {
      throw new Error("dot/empty segment forbidden");
    }
  }

  return components;
}

function lexicalDestination(root, components) {
  const base = path.resolve(root);
  const target = path.resolve(base, ...components);
  const rel = path.relative(base, target);

  if (rel === ".." ||
      rel.startsWith(".." + path.sep) ||
      path.isAbsolute(rel)) {
    throw new Error("entry escapes extraction root");
  }

  return target;
}
~~~

**This is likewise lexical validation**, not proof of filesystem-safe extraction. Specifically:

- Node.js **path.resolve** does not guarantee symlinks are not followed when later calling `fs.writeFile`.
- Safe file creation strategies and private staging are still required.
- Never silently convert backslashes to slashes and continue unless policy defines it.
- JS string length measures UTF-16 code units, not byte length.
- Control collisions, links, file-type metadata, and resource limits.
- Some libraries write files internally instead of letting the app perform writes; in that case, audit and test the library's exact policies.

### 13.1. Why not use `path.basename` to "sanitize"?

~~~javascript
// DO NOT: silently flatten every archive entry to its basename.
const sanitized = path.basename(untrustedEntryName);
~~~

An archive containing **a/config.json** and **b/config.json** will collide on basename. If overwrites are allowed, the result depends on entry ordering. Absolute/traversal names can be masked instead of rejected. If the feature genuinely imports a single file, **select the exact entry per contract** rather than extracting arbitrary basenames.

## 14. TAR extraction: links, metadata, and filters

TAR exposes a broader surface than ordinary ZIP because it encodes explicit file types, link targets, ownership, modes, timestamps, and extended headers.

A TAR can contain:

- Regular files;
- Directories;
- Symbolic links;
- Hard links;
- FIFOs or device nodes;
- PAX/extended metadata;
- Long names/extended path representations.

If only a few document files are needed, never run an extractor in a mode that restores full externally supplied archive metadata.

### 14.1. Python tarfile and extraction filters

Certain Python **tarfile** versions provide **extraction filters**, such as the **data** filter to restrict dangerous archive features during extraction. Semantics, availability, and defaults vary by version and invocation.

Configuration direction for environments verified to support the API:

~~~python
import tarfile

def extract_tar_with_supported_filter(tar_path, destination):
    # Verify exact Python runtime/library support before using.
    with tarfile.open(tar_path, "r:*") as archive:
        archive.extractall(
            path=destination,
            filter="data"
        )
~~~

**Warning:** This snippet illustrates **one path/link filter layer**, **not a complete safe extractor**. Do not apply it as-is to untrusted archives without input limits, entry counts, expanded byte caps, type policies, symlink/hardlink policies, staging isolation, resource limits, and runtime validation.

If the use case **does not need links**, explicitly reject links instead of hoping a filter handles every variant. If the runtime lacks extraction filters or cannot enforce required policies, **fail closed** or use a library/worker with verifiable controls.

### 14.2. Link targets are also untrusted data

Checking **entry names** while ignoring **linknames/targets** is incomplete. A TAR symlink/hardlink target can be relative traversal or an absolute path.

An easily verifiable policy for data imports:

~~~text
Entry type:
  regular: allowed, subject to quotas and path validation
  directory: allowed, subject to path validation
  symlink: rejected
  hardlink: rejected
  device/fifo/unknown: rejected
~~~

If trusted backup restoration requires link semantics, design explicit rules to resolve link targets within root, enforce permissions and race controls, and test against the real target filesystem.

### 14.3. Metadata is not an order to restore privileges

Do not blindly apply:

- Archive-declared UID/GID;
- setuid/setgid/sticky bits;
- executable bits;
- file ACLs/xattrs;
- file timestamps used for auth/retention decisions;
- ownership or path prefixes.

Use safe modes like **0600** for files and **0700** for directories during staging, then apply output permissions per policy once contents are approved.

## 15. Archive bombs and resource limits

Even without path traversal, an archive can generate massive output.

### 15.1. Limits to coordinate

| Quota | Protects against |
| --- | --- |
| **Input archive bytes** | Oversized request/input file |
| **Entry count** | Huge numbers of files/directories |
| **Max path length** | Overly long filenames |
| **Max path depth** | Overly deep directory trees |
| **Max single file bytes** | Oversized individual entry |
| **Total declared expanded bytes** | Metadata declaring excessive total |
| **Total actual expanded bytes** | Real streamed data exceeding quota |
| **Compression ratio** | Entry compressed beyond policy |
| **Max nested archives** | Recursively nested archives |
| **Disk/inode quota** | Exhausting space or file count |
| **CPU/memory/time** | Prolonged decompression/analysis |
| **Concurrency/queue limit** | Multiple uploads causing load |
| **Output/publish limit** | Excessive created artifacts |
| **Content parser budgets** | Downstream XML/PDF/image format bombs |

### 15.2. Never trust header sizes alone

A ZIP entry may declare a size, yet actual stream handling and format errors must be verified by the archive library and application. **Count actual bytes while writing** and abort immediately when quotas are reached.

A check like:

~~~text
sum(entry.uncompressed_size) <= allowed_total
~~~

helps reject early, yet does not replace:

~~~text
total_actual_bytes_written <= allowed_total
~~~

When a stream hits the threshold, do not continue reading to the end just for a prettier error message. Abort the job and clean up staging.

### 15.3. Compression ratio is not the sole metric

A valid text file can achieve a very high compression ratio. Ratio thresholds are a **policy trade-off**, not absolute proof of an attack.

To avoid false positives, products should:

- Define expected file types and sizes;
- Set tuned ratio thresholds;
- Enforce absolute expanded-size limits;
- Enforce CPU/memory/time budgets;
- Return safe rejection responses;
- Never loosen limits for a client without authorization review.

### 15.4. Nested archives and multi-stage imports

A file containing another ZIP, or a DOCX/EPUB containing many XML parts, creates multi-stage work.

~~~text
Uploaded archive
  -> extract entries
  -> detect nested archive
  -> extract again
  -> parse XML/image/PDF
  -> render/convert
~~~

**Every stage needs quotas**, and the overall pipeline needs a total budget. If business logic does not need nested archives, do not extract recursively automatically.

### 15.5. Staging cleanup must also be safe

Deleting archive-created files must avoid following symlinks, using raw entry names as arbitrary paths, or touching other jobs' files. When a task crashes mid-way, the service needs a restricted-privilege cleanup worker and a mechanism to recognize server-generated staging directories.

Never execute cleanup like **rm -rf** on a client-supplied path.

## 16. Practical scenarios and architectural decisions

### 16.1. Importing one CSV from a ZIP

A service accepts a ZIP solely to read **data/records.csv**. The simplest path can be:

1. Limit ZIP input bytes;
2. Read the entry list, allowing only permitted names/types;
3. Locate **data/records.csv**;
4. Read the entry via bounded stream without extracting the whole archive to disk;
5. Parse CSV safely with row/column/byte limits;
6. Validate schema and authorization;
7. Never use the archive filename as a DB/file output path.

**Avoid creating a filesystem tree if unnecessary.** Reducing filesystem operations shrinks the attack surface.

### 16.2. Uploading a theme containing HTML/CSS/assets

A theme ZIP may contain:

~~~text
theme.json
styles.css
assets/logo.png
templates/index.html
~~~

Even with non-traversing entry paths, **templates/index.html**, CSS, and SVG can carry syntax causing XSS or external resource loads.

Separate:

- Extraction path confinement;
- Real file extension/MIME inspection;
- HTML/template sanitization or sandboxing;
- CSS/URL policies;
- Asset sizes and malware scanning;
- Permission to publish themes;
- Content Security Policy when rendered.

**Never equate a Zip-Slip-free archive with an executable-safe theme.**

### 16.3. Deploying from a ZIP package

If a pipeline extracts ZIPs into an application runtime directory, risk increases beyond data import because files there may be loaded or executed.

Principles:

- Do not accept untrusted arbitrary packages for deployment;
- Verify signatures/provenance and manifests;
- Never extract directly into the live code tree;
- Use isolated build/staging and least privilege;
- Enforce release integrity checks and atomic promotion;
- Prevent symlinks, overwrites, and out-of-policy file modes.

Archive entry policies are only one piece of software supply-chain security.

### 16.4. Office documents and PDF previews

An importer may unpack an OOXML container and parse XML, images, media, and relationships.

Layered defense:

~~~text
Upload size quota
  -> Archive entry path/type/quota policy
  -> XML parser disabling unneeded DTD/entities
  -> Image/PDF/media parser budgets
  -> Rendering sandbox
  -> Authorized output
~~~

**Zip Slip, XXE, XML bombs, image decoder bugs, and macro execution are distinct risks.** Solving one does not make the rest safe by default.

### 16.5. Backup restoration with links and permissions

A backup may need to preserve symlinks/hardlinks/permissions. That is a **specialized use case**, not a reason to enable those features for every uploader.

Recommended:

- Restrict to principals with restore permissions;
- Isolate restore partitions;
- Sign/verify backup manifests if needed;
- Confine allowed link targets to root;
- Validate permissions and owners against policy rather than trusting raw metadata;
- Provide dry-run/preflight;
- Maintain snapshots/rollbacks and audits;
- Review platform-specific link semantics.

Never use a generic "extract untrusted archive" path to restore a production tree.

### 16.6. Multi-tenant extraction

Tenant A must never alter Tenant B's staging, cache, or outputs.

- Server-generated job IDs; never use archive names as folder names;
- Tenant isolation in storage paths;
- Dedicated private staging directory per job;
- Never use shared writable temp paths where tenants can plant symlinks;
- Never accept arbitrary destinations from requests;
- Check permissions when viewing/publishing extracted artifacts;
- Enforce per-tenant quotas;
- Cache keys must include tenant scope and validation version.

**Path confinement and authorization are independent controls.** A file inside the extraction root can still belong to another tenant if business mapping fails.

## 17. Designing controlled tests

### 17.1. Three-layer test oracle

**Layer 1 — entry name policy:**

~~~text
Input: entry name from fixture
Expected: accept/reject per grammar,
          never rewrite ../ into another name
~~~

**Layer 2 — filesystem behavior:**

~~~text
Input: small ZIP with valid and invalid entries
Expected:
  only permitted files appear under private staging root
  no new files appear in outside sentinel directory
  no existing files overwritten
  no symlinks followed
~~~

**Layer 3 — application workflow:**

~~~text
Input: archive upload fixture
Expected:
  appropriate HTTP/job outcome
  reject -> no partial artifacts published
  accept -> contents validated, authorization enforced
  quotas/retries/cleanup function properly
~~~

You do not need a destructive archive to verify policy. A ZIP with **a few tiny entries** suffices to test traversal, collisions, types, and link rejection.

### 17.2. Basic traversal test

A fixture using entry names:

~~~text
docs/readme.txt
../outside.txt
sub/../../outside.txt
/absolute.txt
folder\..\outside.txt
~~~

Expectations under portable policy:

- **docs/readme.txt**: accepted if type, quotas, and format match;
- Remaining names: rejected;
- No file created at the sentinel path outside root;
- No partial publishing.

In fixtures, use a name like **outside.txt** and a dedicated test directory, never targeting real system files.

### 17.3. Symlink-first test

Build a small TAR/ZIP fixture containing a symlink entry followed by a regular file declared under that symlink.

Expectations under **no links** policy:

- Symlink entry is rejected;
- Subsequent regular file is not written through the symlink;
- No file appears in the sentinel directory outside extraction root;
- Staging is cleaned up or marked rejected;
- Do not wait until the symlink gets used to detect it.

If a library does not expose link types clearly, test ZIP/TAR metadata on that exact library version.

### 17.4. Existing symlink in staging test

When the threat model includes co-privileged writers or leftover staging bugs, a symlink may pre-exist before the extractor runs.

Expectations:

- Writer uses no-follow/handle-based operations;
- Does not open the symlink path as a parent directory;
- Does not overwrite files outside root;
- If staging was not freshly created, policy rejects or recreates safely.

Never test by modifying production directories. Use a private temp directory, an outside sentinel, and assert the sentinel file remains untouched.

### 17.5. Collisions and cross-platform names test

Examples:

~~~text
a/./file.txt
a/../file.txt
A/report.csv
a/report.csv
data/
data
data/file.csv
CON.txt
name.
name 
folder//file.txt
~~~

Depending on the business contract, even POSIX-valid names may be rejected. What matters is a **deterministic** policy tested on the target filesystem.

### 17.6. Archive quota test with low thresholds

In test environments, configure:

~~~text
MAX_ENTRIES = 3
MAX_TOTAL_BYTES = 1 KiB
MAX_FILE_BYTES = 512 bytes
MAX_DEPTH = 2
~~~

Then build fixtures slightly exceeding thresholds, rather than inflating payloads until disk exhaustion or OOM.

Test cases:

- Entry count exceeds quota;
- Total declared sizes exceeded;
- Actual streamed bytes exceeded;
- Compression ratio exceeds test threshold;
- File count inside nested archives;
- Zero-byte files and directories;
- Excessive path segments;
- Malformed/corrupted archives;
- Simulated timeouts/cancellations.

### 17.7. Rollback and publish test

A ZIP containing a **valid entry first, invalid entry second** verifies the extractor does not publish prematurely.

Expectations:

- Job is rejected;
- Valid files temporarily written do not appear in production outputs;
- Staging is cleaned up or quarantined per policy;
- Retries do not overwrite older artifacts;
- Audit logs reflect actual state.

### 17.8. Content identification and downstream parser test

A ZIP containing **data/records.csv** with valid path yet malformed CSV data must be rejected by the CSV schema. An XML file may contain dangerous DTDs despite a valid path.

This confirms **path validation does not replace content validation**.

## 18. Archive entry path test matrix

| ID | Category | Scenario | Expectation |
| --- | --- | --- | --- |
| AP-01 | Baseline | Single valid file ZIP | Creates exact file under root |
| AP-02 | Baseline | Valid nested directory | Creates exact structure |
| AP-03 | Traversal | Entry starting with `../` | Reject |
| AP-04 | Traversal | Entry `a/../../outside` | Reject |
| AP-05 | Traversal | Mid-path `..` segment | Reject per strict policy |
| AP-06 | Traversal | Mid-path `.` segment | Reject |
| AP-07 | Absolute | POSIX absolute path | Reject |
| AP-08 | Windows | Drive absolute path | Reject |
| AP-09 | Windows | Drive-relative path | Reject |
| AP-10 | Windows | UNC path | Reject |
| AP-11 | Windows | Extended/device prefix | Reject |
| AP-12 | Separator | Backslash traversal | Reject per portable policy |
| AP-13 | Separator | Double slash in path | Reject |
| AP-14 | Separator | Empty path segment | Reject |
| AP-15 | Encoding | Un-decoded percent-encoded dots | Treated literally per contract |
| AP-16 | Encoding | Real decode step yielding `../` | Reject after canonicalization |
| AP-17 | Unicode | Non-NFC name | Reject per policy |
| AP-18 | Unicode | Equivalent normalized names | No unintended collision |
| AP-19 | Case | `Readme` and `README` | Reject collision per portable policy |
| AP-20 | Windows | `CON.txt`, `NUL`, `PRN` | Reject |
| AP-21 | Windows | Trailing dot/space | Reject |
| AP-22 | Windows | Colon/alternate stream syntax | Reject |
| AP-23 | Control | NUL, CR, LF, ESC in entry name | Reject |
| AP-24 | Limits | Overly long path | Reject |
| AP-25 | Limits | Overly long segment | Reject |
| AP-26 | Limits | Path depth exceeds quota | Reject |
| AP-27 | Duplicate | Two entries with identical names | Reject |
| AP-28 | Collision | File and directory sharing path | Reject |
| AP-29 | Collision | File used as parent folder | Reject |
| AP-30 | Symlink | ZIP Unix symlink entry | Reject under no-links policy |
| AP-31 | Symlink | TAR symlink entry | Reject |
| AP-32 | Hardlink | TAR hardlink entry | Reject |
| AP-33 | Special | TAR FIFO/device entry | Reject |
| AP-34 | Special | Unknown entry type | Reject |
| AP-35 | Link order | Symlink first, file under link next | No write outside root |
| AP-36 | Existing link | Parent folder is a symlink | No-follow or reject |
| AP-37 | TOCTOU | Directory swapped between check/use | Cannot escape root |
| AP-38 | Overwrite | Existing file with same name | No-clobber policy |
| AP-39 | Permissions | Archive requests executable/setuid | Do not restore dangerous modes |
| AP-40 | Ownership | Archive UID/GID metadata | Do not alter owner outside policy |
| AP-41 | Metadata | Unusual timestamp/xattr/ACL | Do not apply blindly |
| AP-42 | Size | Input archive exceeds quota | Reject before parsing |
| AP-43 | Entry count | More entries than quota | Reject |
| AP-44 | File size | Single file exceeds quota | Reject |
| AP-45 | Total size | Total declared bytes exceeded | Reject |
| AP-46 | Actual size | Output stream exceeds quota | Abort and clean up |
| AP-47 | Ratio | Compression ratio exceeds policy | Reject |
| AP-48 | Integrity | Corrupt ZIP CRC/data | Reject, do not publish |
| AP-49 | Encryption | Unsupported encrypted ZIP | Reject |
| AP-50 | Nested | Archive containing nested archive | Do not recurse outside policy |
| AP-51 | Disk | Disk/inode quota hit | Fail closed and clean up |
| AP-52 | Time | Parser/extractor timeout | Worker cleaned up properly |
| AP-53 | Concurrency | Many concurrent uploads | Bounded queue/workers |
| AP-54 | Rollback | Invalid entry after valid entry | No partial publish |
| AP-55 | Retry | Same archive retried | Idempotent, no overwrite |
| AP-56 | Tenant | Tenant A tries touching B's output | No cross-tenant write/read |
| AP-57 | Stage | Staging root has untrusted writers | Do not extract in that area |
| AP-58 | Stage | Dedicated staging created | Proper ownership/permissions |
| AP-59 | Java | Lexical check + safe writer | No symlink escape |
| AP-60 | Python | `dir_fd`/`O_NOFOLLOW`/`O_EXCL` | No follow/clobber |
| AP-61 | Windows | Reparse point/junction | Platform-specific policy enforced |
| AP-62 | TAR filter | Runtime lacks required filter | Fail closed |
| AP-63 | TAR link | Link target points outside | Reject |
| AP-64 | Content | CSV inside ZIP fails schema | Content validation rejects |
| AP-65 | Content | XML inside ZIP has forbidden DTD | XML parser rejects |
| AP-66 | Content | HTML/SVG active content | Not published as executable |
| AP-67 | Manifest | Archive path missing from manifest | Reject if contract requires |
| AP-68 | Signature | Invalid package signature | Reject if trust model requires |
| AP-69 | Observability | Rejected entry has control chars | Audit reason code, do not log raw |
| AP-70 | Upgrade | Archive library/OS version changes | Regression passes |
| AP-71 | Cross-platform | Windows ZIP extracted on POSIX | Portable policy enforced properly |
| AP-72 | Quota | Many zero-byte entries | File count/inode limit |
| AP-73 | Path | Root path prefix matches `root-other` | Component-aware containment |
| AP-74 | Cleanup | Job crashes mid-extraction | Staging handled safely |
| AP-75 | Publish | Job finishes before content validation | Do not publish prematurely |
| AP-76 | Downstream | Filename used in shell argument | No shell interpolation |
| AP-77 | Downstream | XML/HTML in entry | Separate parser/output policy |
| AP-78 | Audit | Disallowed entry path | Log reason/entry category, not long raw path |
| AP-79 | Permission | Extractor running as admin/root | Restricted per least privilege |
| AP-80 | Storage | Object key derived from raw entry | Map to validated logical ID |

### 18.1. Prioritizing security invariants

For a use case permitting only regular files/directories, core invariants:

~~~text
For every accepted archive entry:
  - entry path belongs to the documented safe grammar
  - no absolute/parent path components
  - no link or special entry types
  - no duplicate/collision in logical path set
  - actual output bytes remain under budget
  - filesystem writes stay within private staging root
  - no overwrite of unrelated or existing files
  - nothing is published before full validation
~~~

**Checking only for the absence of `..` in names is insufficient** to prove these invariants.

### 18.2. Testing across parser, writer, and workflow

| Layer | Test |
| --- | --- |
| **Path validator** | Individual entry names, Unicode/case/OS grammars |
| **Archive reader** | Entry metadata, links, sizes, corruption |
| **Filesystem writer** | No-follow, no-clobber, containment, cleanup |
| **Worker/resource controller** | Bytes, CPU, time, concurrency |
| **Application importer** | Schema, authorization, publishing |
| **Storage/cache** | Tenant isolation, keys, versioning |
| **CI regression** | OS/library upgrades and platform differences |

A unit test on **validate_archive_name** does not prove **extractall** or **fs.writeFile** actually enforces the same policy. Integration tests exercising the exact production code path in an isolated environment are necessary.

## 19. Auditing, errors, and monitoring

### 19.1. Rejection codes

Instead of logging raw untrusted filenames, use codes such as:

| Reason code | Meaning |
| --- | --- |
| **archive_path_absolute** | Entry uses an absolute path |
| **archive_path_traversal** | Contains parent segment |
| **archive_path_invalid_name** | Name violates grammar |
| **archive_path_collision** | Duplicate or file/directory conflict |
| **archive_link_forbidden** | Symlink/hardlink prohibited |
| **archive_special_entry_forbidden** | Special type prohibited |
| **archive_entry_count_exceeded** | Too many entries |
| **archive_file_size_exceeded** | File exceeds quota |
| **archive_total_size_exceeded** | Total output exceeds quota |
| **archive_ratio_exceeded** | Compression ratio exceeds policy |
| **archive_corrupt** | Invalid archive/data |
| **archive_unsupported_feature** | Unsupported encryption/extension |
| **archive_validation_failed** | Invalid business contents |
| **archive_publish_failed** | Unable to promote artifact |

These codes are **illustrative internal schema examples**, not mandatory standards.

### 19.2. Minimum audit event

~~~json
{
  "eventType": "archive.extraction.rejected",
  "jobRef": "server-generated-job-id",
  "tenantRef": "authorized-tenant-ref",
  "reasonCode": "archive_path_traversal",
  "declaredEntryCount": 12,
  "inputBytes": 8192,
  "policyVersion": "archive-entry-v2",
  "outcome": "deny",
  "published": false
}
~~~

Never write raw entry paths containing CRLF, HTML, or PII to security event roots; if name diagnostics are truly needed, use bounded escaped fields under privacy policies. Never use raw filenames as log file names or metric labels.

### 19.3. Metrics

| Metric | Purpose |
| --- | --- |
| **archive_rejected_total** | Rejection frequency by reason |
| **archive_input_bytes** | Archive size |
| **archive_entries_declared** | Entry count |
| **archive_output_bytes** | Total extracted bytes |
| **archive_extraction_duration_ms** | Duration |
| **archive_worker_peak_memory_bytes** | Peak memory |
| **archive_worker_cpu_ms** | CPU |
| **archive_worker_timeout_total** | Timeouts |
| **archive_staging_cleanup_error_total** | Cleanup errors |
| **archive_publish_error_total** | Publish failures |
| **archive_quota_exceeded_total** | Quota violations |
| **archive_queue_depth** | Backpressure |
| **archive_symlink_rejected_total** | Rejected link entries |

Metric labels should use **reason codes, routes, or tenant tiers** where suitable, never raw archive entry names that cause high cardinality or leak secrets.

## 20. Common mistakes

### "Just join root with the entry name"

No. Entry names are untrusted data; parent segments, absolute names, and links can escape root.

### "Blocking ../ is enough"

No. There are Windows backslashes, absolute/drive-relative paths, symlinks/hardlinks, collisions, NUL, reparse points, and filesystem races.

### "String startsWith(root) guarantees containment"

No. A path like **root-other** shares the same character prefix. Use path-component-aware APIs while also addressing symlinks/races.

### "Path.normalize cleans away the danger"

Normalize only transforms syntax; it can make a traversal string look simpler without enforcing rejection policies, verifying root, or blocking symlinks.

### "Path.resolve and startsWith suffice on every filesystem"

No. They verify lexical containment, not physical containment under symlinks or TOCTOU. Safe writers need directory-handle/no-follow operations or equivalent isolation.

### "I extract to /tmp so it won't affect the app"

Not guaranteed. Shared temp directories can be altered by untrusted actors; symlinks, permissions, and naming collisions remain concerns. Create private staging under a trusted parent.

### "ZIP only holds regular files, no need to check symlinks"

False. Some ZIPs encode Unix symlinks in metadata. TAR additionally has explicit link types and special files.

### "Extract links first and validate targets afterward"

That can be too late. A subsequent entry can traverse the link and write outside root before post-checks run. Reject link types upfront when unneeded.

### "Strip basename to prevent path traversal"

This can cause collisions or overwrites and mask malformed archives. Reject unsafe entries rather than silently flattening.

### "ZIP libraries protect against everything by default"

No universal guarantee exists. Features and defaults vary by API/version; library path sanitization does not inherently cover links, quotas, metadata, or publishing.

### "Small input archive means small output"

False. Compression ratios or nested archives can expand data hugely. Actual output byte budgets and worker quotas are needed.

### "Relying on ZipInfo.file_size is enough"

False. Declared size is a preflight hint; the writer must count actual streamed bytes and stop at quota.

### "Using streams prevents DoS"

False. Streaming caps peak RAM for some workloads, yet CPU/disk/inodes/time can still be exhausted.

### "Restoring all permissions and owners from TAR is convenient"

Dangerous. Permissions, owners, special types, and xattrs from an archive are not trusted authority.

### "Once extraction finishes, publish immediately"

False. File contents can carry CSV/SQL/HTML/XML/template injection or malware; business validation and authorization are required.

### "If the archive is signed, path safety isn't needed"

False. Signatures prove provenance/integrity per trust model, not that the package lacks path traversal or respects extraction permissions.

### "File fixes or error cleanup are trivial details"

False. Partial outputs, races, stale staging, and retries can cause data corruption or cross-tenant leakage. Transactions/rollback/idempotency are essential.

### "If an archive is handled safely on Linux, Windows is safe too"

Unlikely. Drives/UNC, casefolding, device names, trailing dots, reparse points, and path APIs have differing semantics. Test on the real platform or enforce a strict portable subset.

## 21. Pull request review checklist

- [ ] Determined whether the archive is for data import or restore/deploy.
- [ ] Never using archive entry names as unchecked destination paths.
- [ ] Preferring reading only needed entries instead of extracting everything when unnecessary.
- [ ] Staging root freshly created inside a trusted parent with no untrusted writers.
- [ ] Extraction root, job directory, or file destinations never taken directly from clients.
- [ ] Entry name policy defines a clear grammar and rejects rather than unsafely rewriting.
- [ ] Blocked absolute, drive-relative, UNC, device, parent/empty/dot components.
- [ ] Defined policies for backslashes, colons/ADS, and Windows reserved basenames.
- [ ] Defined Unicode normalization and casefold/collision policies if cross-platform.
- [ ] Bounded path chars/bytes, per-segment lengths, and depth.
- [ ] Implemented duplicate entry detection and file/directory conflict checks.
- [ ] Rejected symlink/hardlink/special entries unless required by the use case.
- [ ] If links are supported, enforced dedicated link-target policies and safe resolution.
- [ ] Never using string prefix containment or `commonprefix`.
- [ ] Lexical containment checked with path-component-aware APIs.
- [ ] Filesystem writer avoids following symlinks and prevents TOCTOU per OS/runtime.
- [ ] Files created with no-clobber/exclusive creation where appropriate.
- [ ] Never restoring UID/GID, setuid/setgid, executable bits, ACLs/xattrs from untrusted metadata.
- [ ] Enforced max input bytes and entry counts before/during parsing.
- [ ] Enforced per-file and total actual expanded byte limits.
- [ ] Enforced ratio/depth/disk/inode/CPU/memory/time/concurrency quotas.
- [ ] Nested archives never processed recursively out of policy.
- [ ] Encrypted/unsupported archive features rejected cleanly.
- [ ] Content type/schema/malware policies enforced on extracted files.
- [ ] Never executing scripts, macros, or post-install hooks from untrusted archives.
- [ ] No partial output published when an archive contains an invalid entry.
- [ ] Publishing enforces authorization using logical IDs instead of raw paths.
- [ ] Staging cleanup handles ownership, retry/idempotency, and crash recovery.
- [ ] Logs emit reason codes without raw paths/contents holding secrets or control chars.
- [ ] Unit tests cover POSIX/Windows paths, Unicode, collisions, and quotas.
- [ ] Integration tests cover symlink-first, existing symlinks, no-clobber, and publishing.
- [ ] Tested cross-tenant isolation and filesystem permissions.
- [ ] Regression passes after archive library/OS upgrades.
- [ ] Academic QA Step 6 performed at the right workflow phase, never falsely claimed in Step 4.

## 22. Self-assessment questions

**Q1.** How does an archive entry name differ from an absolute path the service may write to?

**Answer:** An entry name is metadata controlled by the archive producer; it becomes a filesystem path only after the application applies policy. It must never be granted authority to pick write locations by default.

**Q2.** What is Zip Slip?

**Answer:** A path traversal variant during extraction where an entry name navigates outside the destination directory, potentially writing files to unintended locations if the extractor fails to enforce containment.

**Q3.** Why is string prefix comparison against root error-prone?

**Answer:** Two distinct directories can share a character prefix, such as `root` and `root-other`. Comparisons must evaluate path components.

**Q4.** Why are even `Path.resolve`/`normalize`/`startsWith` insufficient?

**Answer:** They typically verify a lexical model. Symlinks/reparse points or TOCTOU can make the real resolution diverge; writers need no-follow/handle-based operations or equivalent isolation.

**Q5.** Can a valid entry name containing no `..` still escape root?

**Answer:** Yes, if it sits under a symlink or other link pointing outside root. Hence links must be blocked and symlinks never followed during traversal.

**Q6.** Why must TAR validate link targets and file types?

**Answer:** TAR can contain symlinks, hardlinks, devices, FIFOs, and other metadata beyond regular files/dirs. Checking entry names alone misses these surfaces.

**Q7.** Why not strip dangerous entries down to their basename?

**Answer:** Flattening can cause name collisions, overwrites, and mask malformed archives. Explicit rejection is normally preferable.

**Q8.** What is the difference between input archive bytes and actual expanded bytes?

**Answer:** A compressed archive can be far smaller than the decompressed data. Both input size and actual decompressed bytes must be bounded.

**Q9.** Why is relying solely on declared uncompressed size insufficient?

**Answer:** Metadata can be falsified, inconsistent, or parsed differently. Writers must count actual bytes during streaming and halt at quotas.

**Q10.** How do directory handles and `O_NOFOLLOW` help?

**Answer:** They support operations relative to an already-opened directory and block following symlinks per component under POSIX semantics, reducing escape/race risk compared to opening full path strings.

**Q11.** What role does `O_EXCL` play during file creation?

**Answer:** It enforces exclusive creation to avoid accidentally overwriting an existing object; it must be combined with proper flags and filesystem conditions.

**Q12.** When should extracting to disk be avoided entirely?

**Answer:** When the application only needs to read a few known entries to parse data. Reading those entries via bounded streams reduces the filesystem attack surface.

**Q13.** Which Windows path risks require dedicated handling?

**Answer:** Drive absolute/relative paths, UNC, backslash traversal, device names, trailing dots/spaces, alternate data streams, case-insensitive collisions, and reparse points.

**Q14.** Does a validly signed ZIP still require path safety?

**Answer:** Yes. Signatures verify origin/integrity per trust model, not whether entry names/types/permissions conform to extraction policies.

**Q15.** Why check duplicates and file/directory collisions?

**Answer:** Multiple entries can hit the same target or attempt to use a file as a parent directory, causing overwrites or order-dependent behavior.

**Q16.** How can traversal be tested without causing disruption?

**Answer:** Use small multi-entry ZIP/TAR fixtures, private staging, and an outside sentinel; assert unsafe paths are rejected, no files appear outside root, and no partial publishing happens.

**Q17.** Why does successful extraction not mean files are cleared for publishing?

**Answer:** File contents can carry XML/HTML/template/script or malicious payloads and must pass content validation, malware policies, and authorization separately.

**Q18.** What is the risk of cleaning up using a client-supplied path?

**Answer:** Cleanup can delete or affect files outside service-owned areas. Clean up only server-created staging roots with clear identity/ownership.

**Q19.** Why is cross-platform portability a security concern?

**Answer:** The same entry name can carry different meanings on POSIX and Windows, or collide after Unicode/case normalization. A portable grammar and target-OS testing are required.

**Q20.** What does a minimum safe extraction policy include?

**Answer:** Private staging, entry name grammar/containment, link/type rejection, no-follow/no-clobber writer, byte/count/time quotas, content validation, authorization/publish controls, cleanup, and regression tests.

## Conclusion

**Archive entry path is an injection boundary between metadata inside ZIP/TAR files and filesystem navigation privileges.** An entry name can contain parent segments, absolute paths, or Windows-specific syntax; even seemingly valid names can point outside root via symlinks, hardlinks, or filesystem races.

Defense does not stop at scanning for **..**. **Define the allowed name/entry-type subset, check collisions, reject links and special files unless needed, extract into private staging using safe filesystem operations, enforce actual expanded byte quotas, and publish only after content validation/authorization.** Whenever possible, read only required entries directly without materializing a file tree. A thorough test suite must prove **no entry can make the service write outside authorized areas, overwrite unrelated files, or exhaust resources**, even under POSIX/Windows differences and intentionally malformed archives.
