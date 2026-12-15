# Path Argument Validation: Safely Validating Paths Passed to Command-Line Tools

## Learning Objectives

After this lesson, learners can:

1. Explain why a **file path passed as an argument** can still cause security vulnerabilities even when the application uses `shell=False` or passes a separate argv list.
2. Distinguish **argument/option injection**, **path traversal**, resource confusion, **symlink races**, output-path risks, and tools interpreting paths as URLs, response files, or configs.
3. Design input contracts based on **server-managed resource IDs**, tenant/owner scopes, and trusted storage directories; never grant clients arbitrary filesystem path selection.
4. Apply type checks, length limits, consistent canonicalization, containment by **path components**, file-type checks, and authorization before invoking CLIs.
5. Properly use **absolute executables**, **argv**, the `--` end-of-options marker when supported, minimal environments, trusted working directories, and least OS privilege.
6. Analyze limitations of `realpath`/`resolve` against **TOCTOU**, POSIX/Windows differences, and using file descriptors, directory descriptors, or safe staging directories.
7. Write and test Python/Java invocations keeping data, resource selection, and execution privileges at separate boundaries.

## 1. Why Can a Path Argument Be Dangerous?

When an application runs an external tool, developers often pass a file path in a parameter:

```python
import subprocess

# Shell avoided, yet filename is unvalidated.
subprocess.run(
    ["/usr/bin/sha256sum", user_supplied_filename],
    shell=False,
    check=True,
)
```

In this case no shell parses `;` or `&&` to create extra commands. However, **the invoked tool still parses argv elements itself**. A string starting with `-` can be treated as an option; a path with `../` can point outside permitted directories; a symlink can lead to a different file; names with tool-specific syntax can make the program open URLs, read from stdin, or load response files.

**Path argument validation** is the set of controls ensuring a string representing a file, directory, or output:

- Points to the **exact resource type** permitted by the feature;
- Resides within the **controlled filesystem scope**;
- Has been **authorized for access by the caller**;
- Is interpreted by the target tool as a **data operand**, not an option or control syntax;
- Cannot be swapped for another object between check time and use time, within the chosen threat model.

This is a topic within **argument injection**, related to **OS command injection** though not identical to shell injection.

## 2. Three Boundaries to Keep Separate: Shell, argv Parser, and Filesystem

Consider a user-submitted image processing request:

```mermaid
flowchart TD
    A["HTTP body: fileId / format"] --> B["Parse + validation"]
    B --> C["Authentication + authorization"]
    C --> D["Storage lookup: fileId → server-owned path"]
    D --> E["Pack argv per CLI contract"]
    E --> F["Process launcher, shell=False"]
    F --> G["CLI parses options and operands"]
    G --> H["OS opens file / creates output"]
    H --> I["Authorized file and safe response"]
```

Three easily missed boundaries:

| Boundary | Who interprets? | Typical bug | Primary defense |
| --- | --- | --- | --- |
| **Command text → shell** | `sh`, `bash`, `cmd.exe`, PowerShell | Data becomes shell operators | Avoid shell; direct APIs/argv |
| **argv → CLI option parser** | Target executable itself | Filename parsed as `--help`, `-o`, or special syntax | Tool-specific argument contract; `--` when supported; allowlists |
| **Path → filesystem object** | OS and filesystem | `../`, symlinks, cross-tenant paths, file overwrites | Storage ID, canonical path containment, permissions, race safety |

Even when the first two steps are safe, reading another tenant's file remains **Broken Object Level Authorization (BOLA/IDOR)**. Conversely, a file inside an allowed directory can still be treated by the CLI as an **option** if passed in the wrong position.

**Key code review question:** Is this value the name of a resource or a piece of **control language** the tool will parse? Checks must reflect the **specific tool's semantics**, not merely the `String` type.

## 3. Option Injection: A Filename Becomes a Control Flag

Many command-line tools support options starting with `-` or `--`. For instance, a user supplies the filename:

```text
--help
```

If the program runs:

```python
subprocess.run(
    ["/usr/bin/example-tool", user_filename],
    shell=False,
)
```

the tool may interpret `--help` as a request to print help **instead of a filename**. That is an example of **argument/option injection**: input neither creates extra argv nor needs a shell, yet changed **an argument's role** in the CLI's grammar.

In many tools following GNU/POSIX conventions, `--` signals the **end of options**, and subsequent tokens are treated as operands:

```text
example-tool -- /srv/app/uploads/--help
             ^^
             prevents path from being treated as an option if supported
```

Illustrative example with GNU `sha256sum`:

```python
subprocess.run(
    ["/usr/bin/sha256sum", "--", str(trusted_input_path)],
    shell=False,
    check=True,
)
```

However, **`--` is not a universal protection**:

- Some tools **do not support** `--` or have nested subcommand syntax.
- Some options take the path itself as an **option value**; in that slot `--` may not carry the same meaning.
- A tool may treat operand `-` as **stdin/stdout**, `@file` as a response file, or a string as a URL/protocol.
- Some tools still load configs, plugins, hooks, or options from data files, environment, or working directory.
- On Windows, some CLIs take switches starting with `/` and handle filenames differently from POSIX.

Therefore, **reading the command-line specification of the exact executable and version being run** is part of security verification. If the tool lacks a safe operand representation, consider changing the API or using a library instead.

## 4. Path Traversal: A Syntactically Valid Path Is Not Necessarily Authorized

Suppose an application stores files under:

```text
/srv/app/uploads/tenant-a/
    photo-001.jpg
    photo-002.jpg
```

Unsafe code:

```python
# UNSAFE: filename directly chosen by client.
path = "/srv/app/uploads/tenant-a/" + request_json["filename"]
subprocess.run(["/usr/bin/file", path], shell=False)
```

Users can send names containing `..` or an absolute path, depending on how the application joins and normalizes. The OS can resolve the path to a file **outside the tenant directory**.

Another risk is **path prefix confusion**:

```text
Permitted directory:
  /srv/app/uploads/tenant-a

Disallowed path sharing a character prefix:
  /srv/app/uploads/tenant-a-backup/private.txt
```

`str(candidate).startswith(str(root))` is a **string comparison**, not path-structure containment; it can return true for an out-of-scope path.

Check **path components** after canonicalization, such as Python `Path.relative_to(...)` or `os.path.commonpath(...)`, Java `Path.startsWith(Path)`. Yet path checks **do not replace object-ownership authorization**, and do not by themselves fix **TOCTOU** when the filesystem can be modified concurrently.

### Paths Can Be Interpreted Multiple Times

For example, a request URL has `%2e%2e%2f`, which an HTTP layer decodes to `../`. If the service URL-decodes it again, the data reaching the filesystem differs from what an earlier layer validated.

Set a clear rule: **parse and decode per contract exactly once**, validate the post-parse value, and do not toggle between raw and decoded forms across layers. Unicode normalization, slash/backslash, and case sensitivity must also be evaluated against the real filesystem; never treat a simple regex as representative of every platform.

## 5. Designing the Input Contract: Resource IDs Instead of Raw Filesystem Paths

The easiest approach to control is **not letting clients send filesystem paths**. Clients send an **opaque file ID** issued by the service:

```json
{
  "fileId": "up_9dbf1ed76d9d42c7",
  "operation": "hash"
}
```

The server performs:

1. Extract principal from verified session/token.
2. Look up `fileId` metadata in the storage registry/database.
3. Verify owner, tenant, upload status, resource type, and permission for the action (`files.read`, `files.convert`...).
4. Retrieve the internal **storage bucket/key** generated by the system and recorded in protected metadata.
5. Build the path under the configured storage root, checking containment, file type, and symlink policy.
6. Pass the approved path as an operand to a **fixed CLI template**.
7. Run under an appropriate OS identity, environment, and resource limits; return only permitted results.

```text
Client input          Server-owned metadata            Filesystem
------------          ---------------------            ----------
fileId         -->    owner / tenant / storage_key -->  trusted root + key
                         |
                    authorization
                         |
                    approved path
                         |
                CLI argv operand
```

Never let clients choose `/etc/...`, `C:\Windows\...`, or arbitrary relative paths just because the frontend hid that field.

### Each Path Type Needs Its Own Contract

| Resource type | Reasonable input | What to control |
| --- | --- | --- |
| Uploaded file to read | `fileId` | Owner/tenant, existence, file type, size, symlinks |
| Image for thumbnailing | `imageId` and format enum | Permissions, safe decoder, server-generated output |
| Report export | `reportId` or validated request filters | Data export permissions, target dir, no overwrites |
| Project directory | `workspaceId` | Workspace mapping, permissions, and internal file policy |
| Selected config file | Config ID from allowlist | Never let clients specify config/plugin paths |
| Archive file | Archive ID | Format, contents, symlinks, extracted size limits |

A regex-valid `fileId` still does not prove access permission. Lookup logic must **enforce scope checks per principal and action**.

## 6. Validation Workflow for Path Arguments

For a path used as an **input file**, follow this sequence:

**Step A — Define intent before parsing:** Accept only IDs or filenames? Are subdirectories allowed? Are spaces, dots, Unicode, or leading dashes allowed? Is Windows required?

**Step B — Type and bounds check:** Require a string, sensible length limits; reject arrays/objects instead of strings; eliminate NUL, control characters, or unsupported formats. Do not strip characters in a way that mutates resource names after checking.

**Step C — Restrict vocabulary or grammar:** For server-generated storage keys, use fixed-format ID/hex tokens. If accepting filenames is unavoidable, define an explicit filename contract; never use that regex as the sole security control.

**Step D — Map to a trusted root:** Root comes from deployment or authorized metadata. Never concatenate client-sent absolute paths or allow arbitrary `cwd`.

**Step E — Canonicalize and contain:** Verify the path lies within the root by **components**, not string prefix. Explicitly decide symlink and hardlink policies.

**Step F — Check filesystem object:** Does the file exist or will it be created? Is it a regular file or directory/device/socket? Does it exceed size limits? Can it be modified concurrently?

**Step G — Check authorization:** Ensure the principal is permitted for the **actual object** selected and requested operation. Never merely compare client-claimed tenant strings.

**Step H — Prepare CLI protocol:** Absolute executable, non-shell argv, proper option/operand order; `--` if supported by tool; check all tool-specific special path syntax.

**Step I — Runtime defense:** Trusted working directory, environment allowlist, omit unnecessary secrets, timeouts, bounded stdout/stderr, least-privilege OS user, filesystem/network sandbox as needed.

**Step J — Post-execution verification:** Exit code, output type, generated file location, access permissions, no info leaks in logs; clean up temp files and confirm the action still belongs to the right tenant.

Not every feature needs an equally heavy workflow. Yet steps establishing **right resource, right permissions, and right argument role** belong in every design.

## 7. Python: Containment Using `Path`, Not String Prefixes

Example of a service with 32-char hex internal storage keys stored directly under a tenant's directory:

```python
import re
from pathlib import Path

UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)

def approved_upload_path(tenant_bucket: str, storage_key: str) -> Path:
    # Both values must come from server-issued, authorized metadata.
    if not re.fullmatch(r"[0-9a-f]{32}", tenant_bucket):
        raise ValueError("Invalid bucket metadata")
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise ValueError("Invalid storage key metadata")

    tenant_root = (UPLOAD_ROOT / tenant_bucket).resolve(strict=True)
    if tenant_root.parent != UPLOAD_ROOT:
        raise PermissionError("Tenant root out of scope")

    candidate = tenant_root / storage_key
    real_file = candidate.resolve(strict=True)

    # Resource must be a direct child of the tenant root.
    if real_file.parent != tenant_root:
        raise PermissionError("File outside tenant scope")
    if not real_file.is_file():
        raise ValueError("Not a regular file")
    return real_file
```

Advantages:

- Clients cannot pick `tenant_bucket` or `storage_key`: they come from trusted metadata records after authorization.
- Names are constrained to single components; cannot contain `../`, slashes, or leading dashes.
- `resolve(strict=True)` resolves the real path and detects missing paths at check time.
- `parent` comparison is a **Path object** comparison, not a string prefix check.

**Security limitation:** This code is a standard path-checking layer and **does not eliminate TOCTOU**. If an attacker has permission to swap symlinks, rename files, or edit storage between `resolve` and when the tool opens the file, the object can change. You must control storage write permissions, use handle/file-descriptor strategies, or safely copy to an isolated area when the threat model demands it. Also, hard links to sensitive content may go undetected by `resolve` alone; hard-link creation rights, ownership, and storage layout must be protected.

The sample omits a principal parameter because **authorization must happen earlier**, at the metadata lookup step; when reusing such a helper in code, never skip that check.

## 8. Python: Prefer Direct File-Reading APIs When Possible

If the requirement is simply computing SHA-256, no process needs to be created. On POSIX environments supporting `dir_fd`, filename components can be opened relative to a controlled **directory descriptor**. This reduces races compared to validating a path string and re-opening by name:

```python
import hashlib
import os
import re
import stat

UPLOAD_ROOT = "/srv/app/uploads"  # Deployment-protected root.

def hash_owned_upload(tenant_bucket: str, storage_key: str) -> str:
    # Caller must look up metadata and verify user permissions beforehand.
    for item in (tenant_bucket, storage_key):
        if not re.fullmatch(r"[0-9a-f]{32}", item):
            raise ValueError("Invalid storage metadata")

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(UPLOAD_ROOT, directory_flags)
    try:
        tenant_fd = os.open(
            tenant_bucket, directory_flags, dir_fd=root_fd
        )
        try:
            file_fd = os.open(
                storage_key,
                os.O_RDONLY | os.O_NOFOLLOW,
                dir_fd=tenant_fd
            )
            with os.fdopen(file_fd, "rb") as source:
                info = os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("Not a regular file")
                if info.st_size > 50 * 1024 * 1024:
                    raise ValueError("File exceeds limit")

                digest = hashlib.sha256()
                total = 0
                while chunk := source.read(64 * 1024):
                    total += len(chunk)
                    if total > 50 * 1024 * 1024:
                        raise ValueError("File changed/exceeded limit")
                    digest.update(chunk)
                return digest.hexdigest()
        finally:
            os.close(tenant_fd)
    finally:
        os.close(root_fd)
```

This sample assumes Python supports the walrus operator (3.8+) and the OS has `O_DIRECTORY`, `O_NOFOLLOW`, and `dir_fd`; it does not port directly to Windows. Each component is opened **individually** under an already-held directory descriptor, reducing traversal and mid-path symlink swaps. `O_NOFOLLOW` applies to the final component of each `open`, which is why opening one directory at a time is intentional.

**Do not treat this sample as a full sandbox:**

- Parent directories of `UPLOAD_ROOT` must be admin-protected; an absolute root could resolve through other parent components.
- Regular file contents can **be modified while being read** if someone else has write permissions; immutable storage, locks, or snapshots may be needed.
- Mount points, bind mounts, hard links, inode permissions, and filesystem policies can affect scope; do not rely on path names alone.
- Verify caller permissions on the **record holding storage metadata** before opening the file; a format-valid ID is not authorization.
- If a file must be passed to a CLI, design further to avoid turning a **verified handle** back into a swappable path. Many tools do not accept file descriptors directly.

Using an appropriate library API **completely eliminates** the CLI option-parsing surface when business logic permits.

## 9. Python: When Calling a CLI with a File Path Is Unavoidable

Suppose a Linux deployment requires calling GNU `sha256sum`, and the service has a helper returning only **the real path to an immutable file in service-writable-only storage** after authorization. A launcher could look like:

```python
import re
import subprocess
from pathlib import Path

SHA256SUM_BIN = "/usr/bin/sha256sum"
WORK_DIR = "/srv/app/work"

def digest_with_cli(approved_file: Path) -> str:
    # approved_file is looked up and authorized by the service from the storage registry.
    # Storage must prevent other users from swapping the file between lookup and CLI open.
    if not approved_file.is_absolute() or not approved_file.is_file():
        raise ValueError("Invalid file")

    child_env = {
        "LANG": "C",
        "LC_ALL": "C",
        "HOME": "/nonexistent",
    }

    result = subprocess.run(
        [SHA256SUM_BIN, "--", str(approved_file)],
        shell=False,
        env=child_env,
        cwd=WORK_DIR,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    token = result.stdout.split(maxsplit=1)[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise RuntimeError("CLI returned invalid digest")
    return token.lower()
```

Here:

- `SHA256SUM_BIN` is an absolute executable **verified at deployment**.
- `["/usr/bin/sha256sum", "--", path]` separates each argv; GNU `sha256sum` supports `--` to end options.
- `approved_file` **never comes verbatim from the request**. It results from metadata lookup, authorization, and verifying the path on storage cannot be arbitrarily altered.
- `env` does not inherit web-process secrets; `cwd` is not client-chosen.
- `stdin` is closed and execution has a timeout; output is validated against the digest contract.

This is an **illustrative launcher pattern**, not a standalone function solving TOCTOU on its own. Checking `is_file()` inside the function does not make the path immutable. When an attacker can modify the filesystem concurrently, use file handles or a **controlled staging copy** in a dedicated directory non-writable by attackers before giving the path to the CLI. For unbounded output, `capture_output=True` can exhaust RAM and must be replaced with streaming/output caps.

## 10. Java: `Paths`, `toRealPath`, and `ProcessBuilder`

In Java, `Path` distinguishes **path components**, while `ProcessBuilder` constructs argv without implicitly invoking a shell:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Map;

public final class CheckedPathRunner {
    public static void inspectFile(
            String authorizedBucket, String storageKey) throws Exception {
        // authorizedBucket/storageKey must come from an authorized registry.
        if (!authorizedBucket.matches("[0-9a-f]{32}")
                || !storageKey.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid metadata");
        }

        Path root = Paths.get("/srv/app/uploads").toRealPath();
        Path tenantRoot = root.resolve(authorizedBucket).toRealPath();
        if (!tenantRoot.getParent().equals(root)) {
            throw new SecurityException("Invalid tenant root");
        }

        Path candidate = tenantRoot.resolve(storageKey);
        Path realFile = candidate.toRealPath();
        if (!realFile.getParent().equals(tenantRoot)
                || !Files.isRegularFile(realFile, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException("File out of scope");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/sha256sum", "--", realFile.toString()
        );
        builder.directory(Paths.get("/srv/app/work").toFile());
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("LANG", "C");
        env.put("LC_ALL", "C");
        env.put("HOME", "/nonexistent");

        // Illustrates building ProcessBuilder only; I/O, timeout management,
        // and exit-code checks must be implemented in the executor layer.
        Process process = builder.start();
        process.getOutputStream().close();
        // Sample does not drain stdout/stderr: do not use verbatim in production.
        process.waitFor();
    }
}
```

**Important note:** `toRealPath()` canonicalizes against the filesystem at call time and follows symbolic links by default; it **does not** pin the inode after returning. Java `Path.startsWith(Path)` operates on **path components**, unlike `String.startsWith(...)`. The example compares `parent` because storage keys are designed as **a single component**, containing no subdirectories.

In production code, you must handle stdout/stderr with caps, timeouts, exit status, cleanup, thread interruption, and OS privileges. In Java NIO, `SecureDirectoryStream` can support operations relative to a directory handle on compatible providers/filesystems; do not assume every OS or filesystem supports it.

If the same code runs on Windows, executable paths, home, temp, path interpretation, and batch-file invocation must be redesigned for the platform; never port `/usr/bin/sha256sum` verbatim to a Windows host.

## 11. Windows: Drives, UNC, Reparse Points, and Special Characters

On Windows, path patterns have different meanings from POSIX:

```text
C:\data\reports\file.txt             Absolute path with drive
\\server\share\folder\file.txt       UNC path
..\..\secret.txt                     Relative traversal
C:relative\file.txt                  Drive-relative path
file.txt:alternate_stream            NTFS alternate data stream (where supported)
\\?\C:\path\file.txt                 Extended-length path syntax
```

Applications must never assume any string containing `\` is "escaped" or convert all backslashes to slashes and conclude it is safe. On Windows:

- **Drive-relative paths** like `C:foo` differ from absolute paths `C:\foo`; resolution can depend on the per-drive current directory.
- **UNC paths** can point to network shares and cause unexpected external access.
- **Reparse points/junctions/symlinks** can redirect access across directories; checking path strings alone is insufficient.
- NTFS may support **alternate data streams**, changing the meaning of names containing `:`.
- Different filesystems and APIs handle **case**, trailing dots/spaces, reserved device names, and specially prefixed paths differently.
- Windows native processes receive a command line under splitting/quoting rules differing from POSIX argv; launchers/runtimes convert argument lists into command lines in their own ways.
- `.bat` or `.cmd` can be parsed through the command processor; `shell=False` in a library does not guarantee every script is treated like a safe native executable.
- Some CLIs use `/option` instead of `-option`; `--` is not a universal rule.

Therefore, when supporting Windows, **prefer opaque storage IDs**, use `Path`/Windows APIs to validate paths per policy, check reparse points, and pick controlled `.exe` executables. Write dedicated tests for drive-relative, UNC, ADS, long paths, and each tool's option syntax.

Never use a POSIX-targeted regex as the **sole security standard** on Windows.

## 12. TOCTOU, Symlinks, and Hard Links: A Path Valid at Check Time May Be Wrong at Use Time

`TOCTOU` (*time-of-check to time-of-use*) is the window between **checking a path** and **actually opening the file**:

```mermaid
sequenceDiagram
    participant App as Web service
    participant FS as Filesystem
    participant A as Actor with write access
    participant Tool as CLI process
    App->>FS: resolve(path), is_file(), check root
    FS-->>App: Currently valid
    A->>FS: Swap symlink/rename file in writable area
    App->>Tool: argv containing checked path
    Tool->>FS: open(path)
    FS-->>Tool: Can be a different object
```

Scenarios to distinguish:

- **Symlink traversal:** a symlink points outside the allowed root. `resolve` can detect it at one moment, yet if changed immediately afterward the prior check no longer holds.
- **Symlink race:** attacker swaps a link between validation and open.
- **Hard link:** the same inode can appear under another name; `realpath` does not prove the file belongs to the right owner.
- **Directory replacement:** an intermediate directory component is renamed or mount-swapped.
- **Concurrent write:** process reads the right inode while contents are modified concurrently.
- **Output race:** output file does not exist at check time yet is created by an attacker before the tool writes.

Mitigations by level:

1. Design storage directories and metadata so **clients cannot arbitrarily create symlinks, hard links, or rename files**; use an upload service with server-generated file keys.
2. If processing directly in the same process, prefer **file descriptors** opened relative to a directory descriptor with appropriate symlink-blocking flags; check via `fstat` after opening.
3. On Linux, some solutions use `openat2` with flags such as `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, or `RESOLVE_NO_SYMLINKS` per policy and kernel support. Use the right API and test on the platform rather than assuming availability on every OS.
4. If the CLI only accepts paths, consider **copying data into an isolated staging directory** via controlled reads, then letting the CLI read the immutable staging copy writable only by a trusted helper/service.
5. For highly sensitive data, use a **sandbox or isolated service** with a restricted filesystem view. Never rely on "already called `realpath`" as the sole isolation layer.
6. Check authorization both when issuing metadata and when executing the action per policy; never let owner/tenant changes make permission caches stale.

OS permissions are foundational: if a service runs with system-wide read access, a path bug can still disclose unintended data. Running helpers under low-privilege identities and mounting only necessary directories reduces blast radius.

## 13. Inputs and Outputs Must Be Validated Differently

An **input path** typically must point to an existing file. An **output path** typically refers to a file about to be created. Applying the exact same check to both situations can fail.

### 13.1. Input Files

- Verify metadata and the principal's read permission.
- Accept only file types matching the contract (regular file/allowed MIME/format; inspect actual contents when needed).
- Cap file size, page/frame count, duration, and parser resource usage.
- If symlinks are allowed, enforce an explicit target policy; if not, block both symlink paths and races appropriately.
- Never let filenames be interpreted as options, URLs, stdin, or command configs.

### 13.2. Output Files

Never let clients choose destinations like `../../other-tenant/report.pdf`. Have the server generate unique output keys:

```python
import os
import secrets

# OUTPUT_DIR must be an authorized, isolated directory non-writable by clients.
output_name = secrets.token_hex(16) + ".pdf"
fd = os.open(
    output_name,
    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
    0o600,
    dir_fd=output_dir_fd,
)
# fd is opened exclusively. Write via fd or structure CLI/staging so
# the tool does not re-open a path that someone else can swap.
```

Example based on POSIX with `dir_fd` and `O_NOFOLLOW`. If closing `fd` and handing the filename back to a higher-privilege CLI to open, verify **who can replace the file between the two opens**. For tools supporting only output paths, run in a dedicated `0700` directory with server-generated output names, then verify the output file before publishing/downloading.

Some CLIs overwrite output automatically if the file already exists; many tools also let options specify output paths. Applications must then enforce **no-overwrite/atomic creation** and may need to run the CLI inside a sandbox unable to write outside staging.

### 13.3. Archives Are Collections of Many Paths

With ZIP/TAR, risk does not lie only in the archive file path passed to the CLI. **Filenames inside the archive** can also contain `../`, absolute paths, symlinks, or hard links. When extracting, validate every entry against the archive's namespace, not only the outer filename; cap file count, total extracted size, entry types, and write permissions.

A `--` before the archive path **does not prevent Zip Slip** in archive entries. That is a separate filesystem control layer that must run in parallel.

## 14. Tool-Specific Syntax: Not Every Operand Is an Ordinary File

Some tools have custom conventions:

| Input form | How it can be interpreted | How to handle |
| --- | --- | --- |
| `-` | stdin/stdout instead of filename | Disallow if contract permits files only; check tool docs |
| `--help`, `-o` | CLI option | Use `--` when supported; accept only valid operands |
| `@file` | Response file or argument list in some tools | Never let clients pick; control tool grammar |
| `http://...`, `file:...` | URL/protocol input in some media/tools | Restrict protocols, network, and file access |
| `../name` | Relative traversal | Server-owned mapping + containment |
| `/absolute/path` | File outside root if caller chooses | Never accept raw absolute paths from clients |
| `*.png` | Glob pattern if via shell or tool auto-glob | Avoid shell expansion; understand tool-specific globs |
| `.toolconfig` or config path | Configuration, plugin, or hook | Fix server-managed configs, disable unneeded features |
| Path with newlines/controls | Can break logs/parsers or UI | Constrain input and encode properly when logging |
| Archive entry `../../x` | Escapes target directory during extraction | Validate every entry and handle symlinks/hard links |

Two common wrong assumptions:

**First:** "As long as `shell=False`, every argv value is safe." False: the CLI parses options itself, and protocols or file paths can point outside permissions.

**Second:** "Just adding `--` solves all path bugs." False: `--` only affects the option parser of supporting tools; it does not stop traversal, symlinks, file ownership issues, response-file semantics elsewhere, or tools processing dangerous data.

## 15. Authentication, Authorization, and Least Privilege

Suppose a filename is properly canonicalized and passed in argv as a valid operand:

```text
/srv/app/uploads/tenant-b/statement.pdf
```

If the user belongs to tenant A while the backend still processes B's file, the system has an **authorization** flaw, not necessarily shell or argument injection. Neither `realpath` nor `--` proves user A has permission to view B's file.

Check:

- **Principal:** user or service identity from a verified token/session.
- **Resource:** does `fileId` belong to the principal, organization, or permitted sharing scope?
- **Action:** allowed to view, edit, convert, export, delete, or replace the file?
- **State:** has upload finished/been scanned? Is the file still valid? Were user permissions revoked?
- **Output:** could the result file be published to someone else or stored in a shared directory?

With a helper holding broad OS privileges, an authorization bug has larger consequences. Separating runtime identity, restricting mounted directories, write access, and networking reduces blast radius. For highly sensitive multi-tenant data, evaluate process isolation or separate storage per business requirements.

**Never take authorization from client-supplied paths.** An `X-Tenant-Id` header or a user-specified `tenant-admin` directory is not proof of permission.

## 16. Testing Path Argument Validation

Test in an authorized environment with a mock filesystem, two tenants with separate files, and a small test executable. Never run harmful payloads on real systems. Verify **argv**, **the actual filesystem object opened**, **permissions**, and **post-execution output**.

| Test case | Input / condition | Expectation |
| --- | --- | --- |
| Valid file | Caller's `fileId` | Processes right file in tenant |
| Another user's file | User A sends B's `fileId` | Rejected before spawn |
| Wrong ID type | Object/array/null instead of string | Runtime validation rejects |
| Overlong ID | Extremely long ID | Rejected per limit |
| Leading dash | Filename `--help` | Not interpreted as an option |
| `-` operand | Filename solely `-` | Not accidentally turned into stdin |
| Spaces and quotes | Filename with whitespace, quotes | Single argument; no shell interpretation |
| Semicolons or shell chars | `;`, `&`, `\|` in name | Creates no new commands; handled per filename policy |
| Traversal | `../` or `..\` | Cannot escape root |
| Absolute path | User sends `/etc/...` or `C:\...` | Cannot pick paths outside registry |
| Prefix confusion | `tenant-a-backup` | Not treated as inside `tenant-a` |
| URL-encoded path | `%2e%2e%2f` via request | Decoded/validated consistently, no traversal |
| Symlink outside root | File is link pointing outside | Rejected or not accessed out of scope |
| Symlink race | Link swapped between check and open | fd/staging/OS isolation preserves right object |
| Hard link | Link to unauthorized inode | Storage permissions/model block wrong access |
| Directory instead of file | Object is a directory | Rejected if contract requires regular file |
| Device/FIFO/socket | Object is not a regular file | Rejected, does not hang or read devices |
| File modified while reading | Concurrent writer | Behaves per immutability/lock/snapshot policy |
| Colliding output | Output file already exists | No out-of-policy overwrite |
| Cross-tenant output path | Sends B's destination | Cannot write outside permitted region |
| Archive entry traversal | Filename inside ZIP/TAR has `../` | Does not extract beyond root |
| Response-file syntax | Operand starting with `@` on supporting tool | Not loaded as an argument list |
| Network/protocol input | Tool supports `http:` yet task allows local files only | Blocked by contract/sandbox |
| Swapped binary | Executable path in writable directory | Deployment enforces permissions and versions |
| Timeout/large output | Helper hangs or prints heavily | Bounded, cleaned up properly |
| Windows | UNC, drive-relative, ADS, junctions | Does not escape storage or change operand role |

### Test Verifying argv and Executable

A safe test helper can record **argument count, selected command type, and operation code**, without printing passwords or sensitive file contents:

```text
Expected:
  executable = /usr/bin/sha256sum
  argc       = 2
  argv[0]    = --
  argv[1]    = /srv/app/uploads/<tenant-bucket>/<file-key>

Must not be:
  executable = request-supplied value
  argv       = shell-split command string
  argv[1]    = another tenant's path
```

Beyond launcher tests, run integration tests with real files and A/B metadata. If a test merely gets `404` because the ID does not exist, authorization is not proven; create a real file for B and verify A cannot read/write it.

TOCTOU tests require an environment permitted to alter the filesystem and simulated synchronization; the aim is catching **unsafe patterns**, not creating dangerous races in production.

## 17. Code Review Checklist for Path Arguments

When seeing `subprocess`, `ProcessBuilder`, `exec`, or equivalents, ask:

1. Can the feature use a library API instead of a CLI?
2. Is the executable a **trusted absolute path** from a controlled package/version?
3. Does the launcher eliminate the shell completely? If a shell is present, why, and how is input isolated from command text?
4. Is input an **opaque resource ID** or a raw path? If a raw path, why does business logic need that authority?
5. Were the principal and object-action permissions verified **before spawning**?
6. Do storage keys/paths come from a trusted registry with type/length/format checks?
7. Is string `startswith` used instead of containment by Path components?
8. Are symlinks, hard links, directory renames, and TOCTOU addressed per the threat model?
9. Are operands prevented from becoming options, stdin, response files, or URLs/protocols per tool?
10. Is `--` actually supported by the tool/version and placed in the right position?
11. Are `cwd`, `HOME`, `PATH`, `TMPDIR`, and plugins/configs server-controlled?
12. Does the child environment use an allowlist and strip unneeded secrets?
13. Are input/output files bounded by type, size, and permission scope?
14. If extracting archives, is every entry checked against Zip Slip and decompression bombs?
15. Are timeouts, resource limits, bounded output, exit-code handling, safe logs, and cleanup in place?
16. Do tests run on the actual OS, filesystem, and CLI version, including Windows if supported?

A narrow internal API like `hashUpload(authorizedFileId)` or `renderThumbnail(authorizedImageId)` is far easier to audit than `executeTool(program, arguments, paths)` letting callers dictate arbitrary command structures and resources.

## 18. Practice Scenario: Generating Image Thumbnails by `fileId`

An API receives the request:

```json
{
  "tenantId": "tenant-b",
  "fileName": "../tenant-b/private.png",
  "output": "../../public/result.png",
  "format": "png"
}
```

The backend has code:

```python
# UNSAFE — illustrates path, option, permission, and output bugs.
input_path = "/srv/app/uploads/" + body["tenantId"] + "/" + body["fileName"]
output_path = "/srv/app/output/" + body["output"]
subprocess.run([
    "image-tool", input_path, "-o", output_path
], shell=False, check=True)
```

The developer claims the code is safe because `shell=True` is not used.

**Task:** identify the flaws, design the corrected flow, and propose tests confirming proper authorization.

**Suggested answer:**

1. **No direct shell injection** in the argv pattern, yet that does not prove the entire command is safe. `image-tool` is resolved by name and can depend on `PATH`/configs; file paths can be parsed as options or protocols depending on the tool.
2. Client `tenantId` and `fileName` dictate filesystem paths. Users could attempt traversal or pick another tenant; require a **server-issued `fileId`**, look up metadata, and check the principal holds `files.convert` permission for that file.
3. `output` must not let callers pick raw paths. The server generates a random output ID/filename under an isolated staging directory, preventing overwrites or publishing another tenant's files.
4. Pick a reliably deployed **absolute executable**; use structured argv and `--` if supported by the tool in the right slot. Never assume the element after `-o` is always safe when the tool has special syntax.
5. Inspect actual file content/size and extension/MIME per policy rather than trusting `format="png"`; pick output format via a server-managed enum.
6. Verify symlinks, hard links, races, and data immutability. If storage can be modified concurrently by users, feed input via file handle/controlled staging or a sandbox.
7. Run the child with minimal OS privileges, environment, working directory, CPU/memory/time, and network access; do not inherit backend credentials unnecessarily.
8. After processing, verify output belongs to the right workspace/tenant and return download links solely per permissions; never log raw stderr or secrets.
9. Test tenant B's file when principal belongs only to A; filenames with `..`, leading `-`, URLs, symlinks, colliding outputs, huge files, tool timeouts, and Windows paths if supported.

Architectural design:

```text
POST /thumbnails { fileId, format }
  -> parse format enum
  -> authenticate principal
  -> authorize files.convert on fileId
  -> metadata lookup to server-owned immutable storage
  -> open/verify file per policy
  -> select absolute trusted executable or image library
  -> create isolated input/output staging, server-generated file keys
  -> argv consists of defined components; tool-specific option contract
  -> environment allowlist + least-privilege runtime + timeout
  -> verify output, store metadata/owner, audit
  -> return response with permission-controlled ID or URL only
```

If the application uses a trusted image-processing library, **not spawning a CLI** can eliminate several argument-injection surfaces altogether; however, the library's parser still requires data and resource limits.

## Key Takeaways

**Path argument validation protects the boundary between path values, CLI option parsers, and real filesystem objects.** Using `shell=False` and an argv list is necessary yet **insufficient**: ensure inputs cannot be interpreted as options/response files/protocols, paths cannot escape roots or follow unintended symlinks, and the principal is authorized for the actual file selected. Prefer **opaque file IDs + authorized metadata**, absolute executables, tool-specific option contracts, minimal environments, trusted working directories, and low-privilege helpers. Canonicalization, component-based containment, file descriptors, or controlled staging help reduce traversal and TOCTOU. Validate outputs and archive entries separately; test on the real OS and tools to prove data never turns into control authority or unauthorized resource access.
