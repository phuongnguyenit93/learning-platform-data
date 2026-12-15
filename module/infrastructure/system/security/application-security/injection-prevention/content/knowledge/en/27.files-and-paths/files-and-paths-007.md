# Commands from filenames: preventing filenames from becoming commands, options, or unauthorized paths

## Learning objectives

After this lesson, learners can:

1. Explain why a **filename** is untrusted data when sourced from uploads, archives, databases, APIs, webhooks, or other users, even with extensions like `.jpg` or `.pdf`.
2. Distinguish three bug classes often conflated: **shell command injection**, **command argument/option injection**, and **path traversal/file access**.
3. Trace data flow from filenames into `sh -c`, `cmd /c`, `exec`, `subprocess`, `ProcessBuilder`, and external option parsers.
4. Know why `shell: false` and **argv arrays** remove one layer of shell interpretation yet **do not automatically protect** against CLI flags/options, special URIs/protocols, unauthorized file access, or resource exhaustion.
5. Design storage using **server-issued opaque file IDs**, separating display names from real paths; check user/tenant permissions before opening files.
6. Prefer file APIs/libraries over external commands whenever possible; if an external program is required, use an approved executable, fixed arguments, `--` where supported, timeouts, and minimal OS privileges.
7. Understand how Unicode, separators, Windows/POSIX differences, symlinks, race conditions (TOCTOU), archive extraction, and stored filenames affect safety.
8. Write unit/integration tests proving data never enters shell syntax or turns into options, never escapes the storage root, and never exceeds resource authorization.

This lesson belongs to the **Files and paths** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection when untrusted data is interpreted as commands, queries, or execution syntax; it covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. The focus of this lesson is **Commands from filenames**: when a field meant solely to identify a file is inadvertently used to construct commands, arguments, options, or paths with access exceeding the sender's privileges.

## 1. A filename is data, not a command

A feature may need to invoke a tool to detect format, transform images, or export documents:

~~~text
User uploads file
   -> API receives filename and bytes
   -> backend saves object
   -> worker receives conversion task
   -> worker invokes external program
   -> returns result to user
~~~

In a sound design, a name like `report-final.pdf` is purely **metadata** or part of a server-controlled storage structure. It must never decide **which command runs, which flags are added, which other files are read, or where output is written**.

Boundary failure:

~~~javascript
// WRONG: request filename is interpolated into a command string.
exec("file " + uploadedFile.originalname, callback);
~~~

`exec` in this example is a Node.js API that executes command strings through a shell. If `originalname` contains characters with special meaning to the shell, data becomes part of command grammar. Even legitimate OS filenames can contain spaces, quotes, or semicolons—so a filename string must never be treated as a command fragment.

**Principle:** permission to pick a file does not grant permission to choose command syntax.

## 2. Trust boundary diagram

~~~mermaid
flowchart TD
    A["Upload/archive/API/database/webhook"] --> B["Untrusted display name and bytes"]
    B --> C["Caller authentication + schema"]
    C --> D["Issue opaque file ID; store in private storage"]
    D --> E["Check permissions on file ID and tenant"]
    E --> F["Resolve server-owned storage object"]
    F --> G{"External program needed?"}
    G -->|No| H["File/library API"]
    G -->|Yes| I["Fixed executable + structured argv"]
    I --> J["CLI option parser / nested interpreters"]
    H --> K["Authorized output + size limits"]
    J --> K
~~~

Key boundaries:

| Boundary | Who controls it? | What happens if crossed? |
|---|---|---|
| Upload name → metadata | Client picks initial name | Metadata interpreted as path/command |
| Metadata → storage path | Server must choose object location | Path traversal, overwrite |
| Path → shell string | **Never let client control syntax** | Shell command injection |
| Path → CLI argv | Code decides program and flags | Argument/option injection |
| CLI argv → nested parser | Tool may interpret URIs, response files, plugins | Scope exceeds reading a single local file |
| Storage lookup → file bytes | Check resource ID/tenant/OS permissions | Reading other users' or internal files |
| Tool output → response | Publish only permitted data | Leaking stdout/stderr/paths/secrets |

No single "sanitize filename" function protects all boundaries at once. Apply **policies where data is actually consumed**.

## 3. Three risk classes: shell, argv, and path

| Class | Data flow | Sign | Core defense |
|---|---|---|---|
| **Shell command injection** | Filename concatenated into `sh -c`, `exec`, `bash -c`, `cmd /c`, PowerShell expression | String interpreted as shell grammar | Never build command strings from input; use shell-less APIs |
| **Argument/option injection** | Filename is an `argv` element yet CLI treats it as a flag/option | Filename starts with `-` or CLI supports special syntax | Fix flags; `--` where supported; absolute paths; constrain CLI semantics |
| **Path traversal/unauthorized file** | Filename used as path to open/copy/delete | Relative path, `..`, symlinks, UNC, other roots | Opaque ID, resolved resource within root and tenant, sandbox |

All three bugs can appear together. For example:

~~~text
req.file.originalname
  -> path.join(storageRoot, originalname)    [path boundary]
  -> "convert " + path + " out.png"          [shell boundary]
  -> Image tool parses arguments             [CLI boundary]
~~~

Fixing **only** the shell path while still letting users pick paths outside root leaves unauthorized file access open. Conversely, checking paths properly yet concatenating them into a shell string reopens shell injection via syntax-significant characters.

## 4. The shell is a syntax interpreter, not a file-opening API

An application-concatenated command string:

~~~javascript
// WRONG: illustrates dangerous boundary, never use in production.
const command = "file " + rawFilename;
exec(command, callback);
~~~

When `rawFilename` contains spaces, quotes, `;`, `&`, `|`, substitution syntax, or newlines, the shell can interpret the string under its grammar. Not every strange character executes extra commands; behavior depends on the shell, platform, and quoting. Still, **letting data enter command grammar** is fundamentally flawed design.

### Harmless illustration

~~~text
Visible filename:
  "report; echo DEMO.txt"

Application intent:
  read a file with that name

Risk when concatenated into shell:
  ";" is treated as a command separator
~~~

This illustrates syntax only. You do not need to run commands on a real host to demonstrate risk; unit tests can verify **no shell call occurs**, and integration tests run with fixtures in a sandbox.

### Why adding quotes is not a universal solution

~~~javascript
// STILL UNSAFE for untrusted filenames.
exec('file "' + rawFilename + '"', callback);
~~~

Filenames can contain quotes, escapes, or shell expansions, and behavior differs across POSIX sh, Bash, CMD, and PowerShell. An escaping helper tailored to one shell and grammar position also fails to protect **CLI option parsers** and path access rights. If shell features are unnecessary, **do not invoke a shell**.

## 5. Shell injection is not identical to argument injection

When executing a program directly via `argv`, one data element **usually cannot split into multiple shell commands**:

~~~javascript
// Structured argv: arguments are an array of distinct elements.
execFile("/usr/bin/file", ["--brief", "--", filePath], options);
~~~

However, passing a raw filename directly as an argument:

~~~javascript
execFile("/usr/bin/example-tool", [rawFilename], options);
~~~

allows the CLI to interpret a string starting with `-` as an **option**, not a filename. Other tools accept `@response-file`, `-I`, `--config`, file-list syntax, or resource URIs under their own rules.

**Separating argv avoids shell parsing; it does not define CLI semantics.**

### Option-like filename examples

~~~text
--help
-v
--output=/tmp/report
@manifest.txt
~~~

These strings are not malicious filenames in every setting; the issue is that **tools can interpret them as syntax**, depending on option parsers and argument positions. Do not write a rule saying "every filename starting with a hyphen is dangerous" and consider everything solved. Prefer preventing attackers from supplying arbitrary arguments, using server-generated real paths, and placing `--` where supported by the CLI.

## 6. The `--` separator: helpful, not magic

Many POSIX/GNU commands accept `--` to mark the **end of options**:

~~~text
tool [flags...] -- /absolute/storage/path
~~~

When supported by the tool, a filename after `--` is no longer parsed as an option by the primary flag parser.

However:

- Not **every program** supports `--`.
- A CLI may have **subcommands or nested parsers** that still interpret input.
- An argument can carry **URI/protocol syntax** regardless of `--`.
- `--` does not prevent **path traversal**, symlinks, resource IDOR, or unauthorized file reads.
- `--` does not prevent a **tool parser** from interpreting file contents as scripts/configs.
- If a `sh -c` wrapper is present, a child CLI's `--` offers no protection against shell parsing occurring **earlier**.

Therefore, check the **documentation/version** of the actual program: where option terminators work and what semantics file arguments have.

## 7. Where do filenames come from in a system?

| Source | Why untrusted? | Secondary risk |
|---|---|---|
| Multipart upload `filename` | Client-supplied, easily forged with HTTP clients | Path, shell, log injection |
| Web rename form | User-entered directly | CLI flags, encoding, overwrites |
| Object storage metadata | Original value may be user-supplied | Second-order when processed by workers |
| Files inside ZIP/TAR | Archive entry names can hold path/option-like tokens | Zip Slip, extract then command |
| Database document title | Stored earlier by a user | Export/download job uses name in CLI |
| Webhook `attachment.name` | Sent by external system, not server-owned | Automated worker processing |
| Git/repository filenames | Contributors can commit/rename files | Build/test pipeline shell injection |
| CSV/JSON imports | Filenames stored as fields | Batch jobs interpolated into CLI |
| Log/event records | Data previously logged from requests | Log parser/tool invocation |
| AI-generated suggested filename | Generated text lacks execution authority | Tool-use/agent command boundary |

**A filename does not become trustworthy merely by passing through a database or internal service.** Trust and semantics are clear only when checked by the consumer.

## 8. Separate three concepts: display name, file ID, and storage path

A safe design distinguishes:

~~~json
{
  "fileId": "file_3f8a20",
  "displayName": "Báo cáo quý 4; bản cuối.pdf",
  "storageKey": "tenant-42/objects/3f8a20.bin"
}
~~~

Where:

- `fileId`: an application-issued *opaque identifier*; contains no paths and proves no permissions by itself.
- `displayName`: value for **displaying** to users; may contain spaces, diacritics, Unicode, or shell-unfriendly characters.
- `storageKey`: backend-managed storage key; never derived verbatim from `displayName`.

The frontend renders `displayName` using `textContent` or appropriate template escaping, **never** using it to build shell commands. File-processing services use the **authorized storageKey** or an opened file descriptor issued by the storage service.

### Benefits

1. Eliminates trying to "make every display name a shell-safe filename."
2. Prevents filename collisions from overwriting across users/tenants.
3. Simplifies separating `view`, `download`, `process`, and `delete` permissions.
4. Preserves original names for display without confusing them with physical paths.
5. Allows swapping storage backends without altering public APIs.

## 9. Never use raw upload filenames as storage paths

Pattern to avoid:

~~~javascript
// WRONG: originalname may carry separators/traversal/collisions.
const target = path.join(uploadRoot, req.file.originalname);
await fs.promises.writeFile(target, req.file.buffer);
~~~

Even if the application checks only `.jpg` or `.pdf`, the part before the extension can influence the path. Upload middleware may apply custom path handling; never assume it normalizes safely for every client/platform.

Better design:

~~~text
Client: originalname + file bytes
Backend:
  -> check user/session and quota
  -> issue random file ID
  -> derive storage path from server-side ID
  -> write file into controlled directory/volume
  -> verify content and file-type policy
  -> save displayName as metadata
  -> worker processes using authorized storage path
~~~

**File extensions do not prove contents.** A file named `image.png` can hold non-PNG bytes. If processing tools are sensitive to formats/polyglots, identify MIME/file signatures with libraries and constrain decoders separately.

## 10. Naive "sanitize filename" strings do not cover every context

Some code only does:

~~~javascript
// Insufficient; never substitute for path/command checks.
const safeName = rawName.replace(/[\\/]/g, "_");
~~~

This reduces some path separators yet does not prove:

- That the file belongs to the rightful tenant/resource.
- Absence of symlinks or race conditions.
- Absence of collisions/overwrites.
- Absence of Unicode normalization issues.
- Absence of Windows reserved names/device paths.
- Absence of shell syntax if concatenated into command strings.
- Absence of option-like names or CLI URI schemes.
- Safe handling of file contents.

If business logic needs a readable **download filename**, enforce a display/download name policy and a `Content-Disposition` serializer. If it needs a **storage object**, use server-issued IDs. If it needs a **command**, never use display names as command source.

## 11. Prefer libraries/file APIs over external programs

If the goal is computing SHA-256, reading file size, renaming, checking image formats, or storing objects, a direct API/library is almost always preferable to `sh -c` or a CLI.

Node.js example computing a digest via API instead of invoking `sha256sum` through a shell:

~~~javascript
import { createReadStream } from "node:fs";
import { createHash } from "node:crypto";

async function sha256File(authorizedPath) {
  // authorizedPath must come from an authorized storage mapping.
  const hash = createHash("sha256");

  for await (const chunk of createReadStream(authorizedPath)) {
    hash.update(chunk);
  }

  return hash.digest("hex");
}
~~~

Advantages: no shell, no CLI parser, no flags derived from filenames. Still, **path permissions, symlinks, and file-open timing** remain critical. This snippet alone does not prove `authorizedPath` belongs to the storage root or that the user is authorized.

When only reading metadata, `fs.stat`, `fs.open`, or trusted libraries shrink the surface. Never pick a CLI merely out of habit.

## 12. Node.js: which APIs invoke a shell?

Different APIs behave differently:

| Node.js API | Usage | Security implication |
|---|---|---|
| `child_process.exec(command)` | Runs command string via shell | Never concatenate untrusted filenames |
| `execFile(file, args)` | Runs executable directly with argv by default | Safer, still must check CLI arguments |
| `spawn(file, args, {shell:false})` | Spawns process directly, streams I/O | Control executable, flags, paths, and resource caps |
| `spawn(file, args, {shell:true})` | Runs through shell | Reopens shell interpretation |
| `execFile(..., {shell:true})` | Runs through shell via option | Never use for untrusted filenames |
| `fork(modulePath)` | Spawns Node child/module | Never accept arbitrary user `modulePath` |

### Unsafe pattern

~~~javascript
import { exec } from "node:child_process";

function inspectUploadUnsafe(rawFilename, callback) {
  exec("file " + rawFilename, callback);
}
~~~

### Separating executable and arguments

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function inspectStoredFile(storagePath) {
  // storagePath is already resolved from an authorized storage object.
  const { stdout } = await execFileAsync(
    "/usr/bin/file",
    ["--brief", "--mime-type", "--", storagePath],
    {
      shell: false,
      timeout: 3000,
      maxBuffer: 64 * 1024,
      windowsHide: true
    }
  );
  return stdout.trim();
}
~~~

This example assumes a Linux system with the `file` utility supporting those options; verify actual binary paths and `--` behavior for your target tool/version. On Windows or different container images, do not copy `/usr/bin/file` verbatim. Trustworthiness of **read file bytes** and content type still requires separate inspection.

`execFile` avoids a shell by default, and `timeout`/`maxBuffer` bound certain resources. Yet **`maxBuffer` does not limit the child process's internal memory**; if a malicious file triggers heavy CPU/RAM usage in the tool, process isolation and OS-level budgets are required.

## 13. Node.js: creating server-owned filenames at upload time

Example storage service writing bytes into a server-owned directory:

~~~javascript
import { randomUUID } from "node:crypto";
import { open } from "node:fs/promises";
import path from "node:path";

const STORAGE_ROOT = "/srv/app/uploads-private";
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

async function storeUploadedBytes(fileBytes, originalName) {
  if (!Buffer.isBuffer(fileBytes) ||
      fileBytes.length === 0 ||
      fileBytes.length > MAX_UPLOAD_BYTES) {
    throw new TypeError("Invalid upload bytes");
  }

  if (typeof originalName !== "string" ||
      originalName.length === 0 ||
      originalName.length > 255) {
    throw new TypeError("Invalid display name");
  }

  // Server-issued ID; originalName never becomes a storage path.
  const fileId = randomUUID();
  const storagePath = path.join(STORAGE_ROOT, fileId + ".bin");

  // Exclusive create, owner-only permissions on Unix platforms.
  const handle = await open(storagePath, "wx", 0o600);
  try {
    await handle.writeFile(fileBytes);
  } finally {
    await handle.close();
  }

  // Next step must persist metadata in DB with owner/tenant
  // and clean up if the transaction fails.
  return {
    fileId,
    displayName: originalName,
    storagePath
  };
}
~~~

**This is a narrow filename-to-path boundary example**, not a complete upload service:

- `STORAGE_ROOT` must exist outside the web root with filesystem permissions restricted to needed services/workers.
- Never buffer entire large files in RAM if streaming uploads are supported.
- Authentication, per-tenant quotas, rate limits, content scanning, file type validation, and auditing are still needed.
- `wx` reduces risk of overwriting existing files; attackers must not be able to plant symlinks/files in the storage directory.
- `fileId` is only an identifier; DB records must bind owner/tenant/visibility, and **every read/process API** must check permissions.
- Never return internal `storagePath` to clients; returning it here is purely for internal service use.

### Why using extensions from originalname is insufficient

If `extname(originalName)` determines which decoder or command runs, a benignly named file with malformed bytes can still trigger vulnerabilities in native decoders. Inspect **actual contents** and constrain parsers rather than treating extensions as safety certificates.

## 14. Node.js: flow from file ID to external program

Example service obtaining a file path from an authorized repository:

~~~javascript
async function inspectAuthorizedUpload(principal, rawFileId, repo) {
  if (
    typeof rawFileId !== "string" ||
    !/^[0-9a-f-]{36}$/i.test(rawFileId)
  ) {
    throw new TypeError("Invalid file ID");
  }

  const fileRecord = await repo.getVisibleFile({
    principal,
    fileId: rawFileId
  });
  if (!fileRecord) {
    throw new Error("File not found or not authorized");
  }

  // Repo/server storage layer constructs absolute storagePath.
  // NEVER derive storagePath from displayName.
  return inspectStoredFile(fileRecord.storagePath);
}
~~~

`repo.getVisibleFile` is an **assumed** interface: it must genuinely enforce tenant, owner, and scope in its query/authorization logic. The UUID regex is only **format validation**, not proof of caller authorization. In production, swap it for the project's strict UUID parser to block unwanted variants.

An even stronger design has the storage service return an already-opened **file descriptor/handle** under appropriate access policies, if the processing tool supports fd/stdin, instead of passing a path that could change before the child opens it.

## 15. Python: subprocess with argv, no shell concatenation

Unsafe:

~~~python
import subprocess

def inspect_unsafe(raw_filename: str):
    # WRONG: raw filename becomes shell syntax.
    return subprocess.run(
        "file " + raw_filename,
        shell=True,
        capture_output=True,
        text=True,
    )
~~~

Safer pattern when the path **is already authorized**:

~~~python
import subprocess
from pathlib import Path


def inspect_authorized_file(authorized_path: Path) -> str:
    if not isinstance(authorized_path, Path):
        raise TypeError("Expected server-resolved Path")

    completed = subprocess.run(
        [
            "/usr/bin/file",
            "--brief",
            "--mime-type",
            "--",
            str(authorized_path),
        ],
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=True,
    )
    return completed.stdout.strip()
~~~

In Python, **list argv + `shell=False`** avoids shell parsing. Ensure `authorized_path` comes from a trusted resource mapping; checking `isinstance(..., Path)` alone is not security because user code could construct `Path(rawInput)`.

`subprocess.run(timeout=...)` sets a communication deadline after spawning the child; process creation and OS-level termination have their own specifics. `capture_output=True` accumulates output in memory; for untrusted output, stream/bound output or run in a sandbox. Avoid casually leaking `stderr` in error responses.

### Python: use standard APIs if only hashing is needed

~~~python
import hashlib


def sha256_authorized_file(authorized_path: Path) -> str:
    digest = hashlib.sha256()

    with authorized_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()
~~~

This spawns no processes, though **path authorization and symlink controls** still apply before/at file open.

## 16. Java: ProcessBuilder and structured arguments

Java's `ProcessBuilder` takes a list of command arguments. Minimal example:

~~~java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public final class FileInspector {
    public static boolean inspect(Path authorizedStoragePath)
            throws Exception {
        if (authorizedStoragePath == null) {
            throw new IllegalArgumentException("Missing path");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/file",
            "--brief",
            "--mime-type",
            "--",
            authorizedStoragePath.toString()
        );

        // Example cares only about exit code, discarding stdout.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Inspection deadline exceeded");
        }
        return process.exitValue() == 0;
    }
}
~~~

This targets **Java 17 on an environment with `/usr/bin/file`**. `ProcessBuilder` does not use a shell by default, yet if the child executable is `sh`, `bash`, `cmd.exe`, or PowerShell, that child itself is a command interpreter.

Rules to remember:

- **Executable paths** and flags are server-controlled constants.
- Paths must originate from authorized storage records.
- `--` matters only if the child tool supports it.
- `redirectOutput(DISCARD)` and `redirectError(DISCARD)` prevent pipe deadlocks when output isn't needed; when stdout is needed, read and bound streams carefully.
- Timeouts and `destroyForcibly()` bound the primary child's lifetime, **without guaranteeing termination of the entire process tree** if the tool spawns descendants. High-risk tasks need process-group/job/container isolation.
- Never return child stderr containing sensitive paths or data to callers.

## 17. Go: `os/exec.CommandContext` with filename as an argv element

In Go, `exec.CommandContext` runs an executable with separated arguments:

~~~go
package fileinspect

import (
    "context"
    "io"
    "os/exec"
    "time"
)

func InspectAuthorizedFile(parent context.Context, storagePath string) error {
    // storagePath must be provided by storage/authorization layer.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/file",
        "--brief",
        "--mime-type",
        "--",
        storagePath,
    )

    // Example checks exit status only, discarding stdout/stderr.
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    return cmd.Run()
}
~~~

This demonstrates argument boundaries. **In production**, if output is needed, use bounded sinks, redaction, or bounded readers; never forward raw user-controlled stderr/filenames into shared logs. `CommandContext` mainly kills the primary child on cancellation; descendants/process groups require separate handling in certain use cases.

Do not use:

~~~go
// WRONG: filename concatenated into shell command string.
exec.Command("sh", "-c", "file "+rawFilename)
~~~

Here `exec.Command` does not invoke a shell implicitly, yet we **explicitly invoked `sh -c`**; the shell is still handed data to interpret.

## 18. Windows: CreateProcess, cmd.exe, and PowerShell differ from POSIX shells

On Windows, distinguish:

1. **Process creation APIs:** many programs consume a single command-line string with custom argument-splitting rules; runtimes handle quoting.
2. **`cmd.exe /c`:** a command interpreter with metacharacters like `&`, `|`, `%`, and its own expansion/escaping rules.
3. **PowerShell `-Command`:** a distinct command language where Bash/CMD escaping rules fail.
4. **Batch files `.bat/.cmd`:** may route through the command interpreter or exhibit runtime/tool-specific quoting edge cases.
5. **Target applications:** may parse raw command lines differently from standard C runtime conventions.

Therefore **argv APIs remain preferred**, yet never assume every Windows executable handles arguments uniformly. For cross-platform software, test on the real OS and child tool version.

### The "using a list yet still opening a shell" mistake

~~~python
# STILL invokes shell interpretation because executable is cmd.exe.
subprocess.run(
    ["cmd.exe", "/c", "tool " + raw_filename],
    shell=False
)
~~~

Never treat `shell=False` as a mechanical checkbox. Always ask **whether the first program launched is an interpreter**, and where data sits inside that interpreter's syntax.

## 19. CLIs can interpret file arguments as URIs/protocols

Not every argument resembling a file path is treated by a tool as a **local filesystem file**. Some programs accept:

~~~text
https://...
file:...
concat:...
pipe:...
@response-file
-  (stdin in some CLIs)
~~~

These syntaxes are **illustrative**; not every tool supports them. In multimedia tools, compilers, archive tools, or package managers, an argument can trigger HTTP fetches, pipelines, file lists, plugins, or nested interpreters.

**`--` does not control these semantics.** It only stops or constrains option parsing in supporting programs.

### Principles

- If the tool needs **an uploaded local file**, the backend must supply the server-managed storage object.
- Never accept raw URIs or raw CLI input specs from clients and pass them straight to tools.
- When URLs must be processed, enforce an independent URL/SSRF policy covering scheme, host, DNS/IP, redirects, and egress.
- If tools support special protocols or "demuxers," restrict them via tool docs/config, not extensions alone.
- For text configs/response files, treat their contents as **a separate language** with its own parser and trust boundary.

## 20. Choosing executable, environment, and working directory

An argv-array command can still be unsafe if:

~~~text
program = userSelectedExecutable
PATH = userControlledDirectory
cwd = directory writable by attacker
HOME/TMPDIR/plugin config = untrusted source
~~~

Risks:

- **Executable substitution:** swapping the real tool when resolved via an untrusted `PATH`.
- **Environment influence:** tools reading environment variables, plugin paths, proxy settings, or config files.
- **Working directory:** relative paths resolving elsewhere, or tools autoloading config from `cwd`.
- **Output destination:** tools overwriting out-of-scope resources when output paths are not server-managed.
- **Privilege:** child running under a service account with excess file/network privileges.

Design direction:

1. Specify executables using **explicit, admin-controlled paths**.
2. Pass arguments in an **array** with fixed flags.
3. Set minimal, trusted environment variables and `cwd` as required by the tool.
4. Never let users pick arbitrary output folders or config files.
5. Run child processes under least-privilege identities with containers/sandboxes/egress policies for risky tasks.
6. Enforce limits on time, RAM, CPU, file sizes, and process counts.

**Never treat an absolute executable path as a substitute for file input checks.** It protects only one boundary: which binary runs.

## 21. Path traversal: filenames can escape the storage area

If an API takes a relative filename and joins it onto a storage root, values can reference paths outside the intended scope:

~~~text
root: /srv/app/uploads-private
input: ../config/settings.yml
intended output: files inside uploads-private only
~~~

Actual resolution depends on path normalization, base directory, and OS. Windows adds drive letters, UNC paths, separators, and extra rules; never rely on a POSIX regex to validate paths across platforms.

### Lexical path boundary check

~~~javascript
import path from "node:path";

function isLexicallyWithin(root, candidate) {
  const relative = path.relative(
    path.resolve(root),
    path.resolve(candidate)
  );
  return relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}
~~~

This function compares **normalized paths at the component level**; it does not prove the real filesystem object is safe. It **does not stop symlinks, mount points, race conditions**, or arguments interpreted by a tool as another URI scheme.

~~~text
/srv/app/uploads-private
/srv/app/uploads-private-old
~~~

Both share a string prefix, yet not the same root. `rawPath.startsWith(root)` is insufficient. Prefer opaque IDs and storage directories writable only by the server.

## 22. Symlinks, hardlinks, and race conditions (TOCTOU)

A path inside root can be a symbolic link pointing elsewhere:

~~~text
uploads-private/
  document.bin -> /some/other/location
~~~

Even if the backend checks `realpath` before invoking the tool with the filename, the filesystem object can change between **time-of-check** and **time-of-use**:

~~~text
check realpath(file)
    [time window]
execFile(tool, [file])
~~~

Layered defenses:

1. Place uploads in a directory where other users/tenants **cannot modify filenames/symlinks**.
2. Use server-generated IDs and ownership metadata.
3. For complex path handling, consider directory-handle-bound APIs such as `openat`/`openat2` with appropriate flags on Linux, or OS-specific equivalents.
4. Understand `O_NOFOLLOW` limits: alone, it does not verify ancestor components.
5. When tools support it, pass an **already-opened file descriptor/handle or stdin** instead of a path the child must re-resolve.
6. Run children inside a least-privilege filesystem sandbox/namespace lacking read access to sensitive files outside root.

`Path.resolve()`, `fs.realpath()`, and post-normalization comparisons **are not absolute TOCTOU guarantees** if attackers can still mutate filesystem entries.

## 23. Unicode, NUL, and Windows/POSIX differences

Filenames can contain Vietnamese diacritics, emoji, spaces, or multiple Unicode representations. Policies must distinguish:

| Value type | Recommended contract |
|---|---|
| Display name | Length-bounded Unicode text, rendered via text APIs |
| Storage key | Server-issued ASCII opaque ID |
| Download filename | Via `Content-Disposition` builder |
| CLI argument | Authorized server-managed path, never display name |
| Output basename | Server-generated ID and allowlisted extension |

Issues to consider:

- **NUL (`U+0000`)** is normally invalid in filesystem/process APIs.
- **CR/LF/control characters** can cause log/header injection when names are reused.
- **Normalization/casing** can vary across filesystems, causing collisions between visually similar names.
- **Windows device names** like `CON`, `NUL`, `PRN`, trailing dots/spaces, drive letters, and UNC paths have special rules.
- **Forward slashes and backslashes** do not share identical semantics across all OSes.
- **UTF-8 byte length** can exceed visible character count.

These issues shrink dramatically when storage paths use only **server-generated ASCII IDs**; there is no need to force display names into shell-safe paths.

## 24. Archive filenames: from ZIP/TAR entry to command

An archive can contain entries:

~~~text
photos/holiday.jpg
documents/report.pdf
../outside/fixture.txt
--unexpected-option
folder/../../escape.txt
~~~

These remain untrusted inputs even if the archive is named `backup.zip`.

**Two distinct bugs**:

1. **Zip Slip/path traversal:** extraction writes entries outside the destination directory.
2. **Command from filename:** a worker scans extracted files and concatenates each name into a shell/CLI command.

Fixing extraction does not automatically protect the command step, and removing the shell does not prevent Zip Slip.

~~~text
Upload archive
 -> bound bytes/file type
 -> archive reader bounds entries/decompressed size/depth
 -> reject absolute/traversal paths, out-of-policy symlinks
 -> extract into server-owned sandbox
 -> issue server file IDs for entries
 -> process with file APIs or fixed argv
 -> verify output/cleanup within tenant scope
~~~

Also evaluate zip bombs, hardlinks, permissions, device entries, overwrites, and nested archives. A valid entry name does not prove contents are safe for decoders.

## 25. Filenames from Git or CI/CD

In a repository, contributors can create filenames containing special characters. A CI shell script like:

~~~sh
# Unsafe if output filenames are interpolated into a command string.
tool $(some-command-that-prints-file-names)
~~~

can word-split/glob names containing whitespace or newlines, or create unintended argument semantics.

Principles:

- Use APIs returning file paths as **distinct elements**.
- Where a shell interface is unavoidable, use **NUL-delimited paths** with supporting tools rather than parsing `ls` output line-by-line.
- Construct argv in code with fixed executables/subcommands/flags.
- For CI running untrusted pull requests, restrict runner credentials and privileges.

NUL-delimited streams preserve filenames in supporting workflows, yet **are not authorization** and do not prevent option injection in child CLIs.

## 26. File contents can drive downstream parsers

Even when the child receives safe argv, **file contents** can still be an interpreted/executed language:

~~~text
authorized fileId
 -> storagePath
 -> execFile("processor", ["--", storagePath])
 -> tool reads file and evaluates scripts/configs/templates
~~~

Examples: compilers, template engines, multimedia parsers, archive tools, response files, manifests, plugin loaders, or script interpreters. A user uploading `script.txt` **does not entitle the server to execute its contents as a script**.

If business needs require processing files as code/config, enforce **parser-specific policies, sandboxes, resource limits, and separate capabilities**. Never stop reviewing at "`shell: false` is set."

## 27. Stdin and file descriptors: reducing pathname reliance

When a tool supports stdin:

~~~text
1. Backend authorizes file ID.
2. Storage service opens file inside root/sandbox with proper permissions.
3. Streams bytes from opened handle to child stdin.
4. Child receives fixed flags; never receives user filenames.
~~~

Benefits: avoids option-like filenames, reduces risks of the child resolving a path swapped after validation, and enforces streaming byte budgets.

However, not every tool supports stdin/non-seekable input. Stdin does not stop parser bugs, decompression bombs, custom protocols, or the child opening additional files/network connections, and backpressure/cancellation must be managed. It **narrows the filename boundary**, rather than acting as a sanitizer.

## 28. Output filenames and destinations are also trust boundaries

A converter taking input and output paths:

~~~text
converter --input INPUT_FILE --output OUTPUT_FILE
~~~

Input may be authorized while a user-chosen output path creates/overwrites files out of scope.

~~~javascript
// WRONG: rawOutput from client controls where tool writes.
execFile("/usr/bin/converter", [
  "--input", authorizedInput,
  "--output", rawOutput
]);
~~~

Safe design:

1. Server issues output IDs and a dedicated job workspace.
2. Output extension/type is chosen from an enum.
3. Use exclusive creation/atomic rename where suitable.
4. Restrict child filesystem write permissions.
5. Verify output size/count/content and symbolic links.
6. Save results to authorized storage records rather than trusting raw paths reported by tools.

This is **unauthorized file write**, possible even without shell injection.

## 29. Workers, queues, and second-order command injection

An API safe at upload time can still feed an unsafe worker:

~~~text
POST /upload
 -> save {fileId, originalName, bytes}
 -> enqueue {fileId}
 -> worker reads metadata from DB
 -> exec("tool " + fileRecord.originalName)
~~~

This is **second-order command injection**: the filename is not executed at ingestion, becoming command grammar only when the background job runs later.

Defenses:

- Queues carry only opaque file IDs/job IDs, never command strings.
- Workers verify owner, tenant, allowed operation, and file status **at execution time**.
- Workers resolve storage paths from the backend; never use `originalName` in CLI/paths.
- Workers enforce policies for executables, flags, env, workspaces, and resource budgets.
- Revalidate legacy data; never fall back to shells when jobs fail.

Never check filenames only on the frontend or at upload time and blindly trust every downstream consumer.

## 30. Tool output, error handling, and logging

A CLI can emit stderr containing filenames or paths:

~~~text
Cannot open: report; echo DEMO.txt
~~~

If output is reflected raw, it can cause:

- **Log forging** when containing CR/LF or control characters.
- Disclosure of absolute internal paths/arguments.
- **DOM XSS** if injected into `innerHTML` on a dashboard.
- Another command-injection cycle if a retry script reuses stderr as a command fragment.

Handling guidelines:

1. Return stable error categories: `PROCESS_TIMEOUT`, `UNSUPPORTED_FILE`, `NOT_AUTHORIZED`.
2. Log via structured fields with encoding, length bounds, and no secrets.
3. Never return raw stderr/env/commands in HTTP responses.
4. Render filenames in UIs with text renderers after checking permissions.
5. Never forward tool outputs to shell/URL/HTML parsers without sink-specific policies.

**Preventing command injection does not end once the process spawns**; every output entering another parser needs its own boundary.

## 31. Designing a structured command plan for testability

Rather than assembling command strings, separate the **command plan** from execution:

~~~javascript
import path from "node:path";

const SERVER_STORAGE_ROOT = "/srv/app/uploads-private";
const FILE_ID_FORMAT =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function buildInspectionPlan(fileId) {
  if (
    typeof fileId !== "string" ||
    !FILE_ID_FORMAT.test(fileId)
  ) {
    throw new TypeError("Invalid server-issued file ID");
  }

  // Path built strictly from trusted root and opaque file ID.
  const storagePath = path.join(
    SERVER_STORAGE_ROOT,
    fileId + ".bin"
  );

  return {
    file: "/usr/bin/file",
    args: ["--brief", "--mime-type", "--", storagePath],
    options: {
      shell: false,
      timeout: 3000,
      maxBuffer: 64 * 1024
    }
  };
}
~~~

This function validates **file ID format** and constructs an argv plan. It does not prove file existence or caller authorization. Executing services must:

1. Authenticate the caller.
2. Verify `fileId` belongs to the owner/tenant and is in an allowed state.
3. Ensure the workspace/storage root is service-owned, preventing attacker swaps/symlinks.
4. Call `buildInspectionPlan` with the **server-issued file ID**, never the display name.
5. Run `execFile` with the approved plan; never reassemble it into a command string.

### Why separate the plan?

Unit tests can verify `file`, `args`, `shell`, and paths **without spawning external processes**. This catches regressions if a developer switches from `execFile` to `exec("..."+rawName)`.

However, **never store arbitrary client-supplied command plans in queues**. Queues should hold `fileId` and an operation enum, letting workers build plans from current code and policy.

## 32. Privileges and resource budgets for child processes

Command injection and file-processing abuse can both cause excessive cost or privilege escalation. A child tool invoked with clean argv can still process malicious files.

| Cost vector | Recommended policy |
|---|---|
| Upload/job count | Per-account/tenant quotas |
| Concurrent processes | Per-worker concurrency limits |
| CPU | OS/container CPU quotas, per-job budgets |
| Memory | cgroup/job object/container memory limits |
| Time | Deadlines for jobs and child processes |
| Stdout/stderr output | Bounded streams or discard if unused |
| Input file bytes | Upload size and decoded size limits |
| Output files | Max count/size; dedicated workspaces |
| Network | Deny egress if unneeded, or allowlist |
| Filesystem | Read/write strictly within granted scope |
| Temporary files | Private tmp directory, quotas, and cleanup |
| Retries | Bounded retries; never broaden privileges on failure |

Node/Python `timeout` or Go `CommandContext` helps, yet may **fail to kill entire process trees**, limit RSS/memory, or restrict network/file access. Run converters/plugins handling untrusted inputs inside environments capable of isolating and terminating entire jobs.

### Idempotency and retries

If a job cancels mid-way, outputs may be incomplete. Write outputs inside an isolated workspace under server-generated temporary names, then **publish/atomic move** after verification succeeds. Never retry by switching to a shell or dropping failed validation checks.

## 33. Test matrix: commands from filenames

| ID | Case | Expectation |
|---|---|---|
| FC-01 | Normal ASCII filename | Stored as display name, server assigns storage key |
| FC-02 | Filename with spaces | Not split by shell |
| FC-03 | Filename with `;` | Never becomes shell command separator |
| FC-04 | Filename with `&` or `|` | Never becomes shell operator |
| FC-05 | Filename with quotes/backticks | Never enters command string; remains text |
| FC-06 | Filename with literal `$(...)` | Never triggers shell substitution |
| FC-07 | Filename with CR/LF | Never forges logs/headers on display/export |
| FC-08 | Filename with Unicode/emoji | Metadata preserved, never becomes storage path |
| FC-09 | Filename with NUL | Rejected if schema/path APIs forbid it |
| FC-10 | Filename starting with `-` | Never becomes CLI option |
| FC-11 | Filename is `--help` | Does not alter tool behavior |
| FC-12 | Filename has `@` response-file syntax | Not parsed by CLI as file arguments |
| FC-13 | Filename looks like URL/protocol | Does not trigger unauthorized network access |
| FC-14 | Path-like filename `../...` | Does not affect storage lookup |
| FC-15 | Absolute path from request | Never used as storage path |
| FC-16 | Windows drive/UNC path | Never alters storage root |
| FC-17 | File ID wrong type/null/array | Rejected |
| FC-18 | Valid-format file ID, missing | Returns not found |
| FC-19 | Valid-format file ID, wrong tenant | Denied before I/O |
| FC-20 | Caller owns file ID, lacks process permission | Operation denied |
| FC-21 | Symlink inside storage root pointing out | Never accessed outside sandbox |
| FC-22 | Symlink swap between check and exec | Process cannot escape root due to OS isolation/handle policy |
| FC-23 | Attacker-writable directory | Never used as trusted storage root |
| FC-24 | Two uploads sharing `displayName` | Distinct server file IDs; no overwrite |
| FC-25 | Spoofed extension | Decoder/content policy chosen by bytes, not name |
| FC-26 | Oversized input file | Rejected/quota-capped before processing |
| FC-27 | Archive entry `../` | Not extracted outside root |
| FC-28 | Archive symlink/hardlink entry | Handled per archive policy |
| FC-29 | Archive decompression bomb | Halted at decoded bytes/count/depth budgets |
| FC-30 | CLI lacks `--` support | Never assume separator works |
| FC-31 | CLI has nested parser or URI schemes | Dedicated semantics/allowlist restrictions |
| FC-32 | `shell:false` yet invokes `sh -c` | Rejected by policy/code review |
| FC-33 | User-supplied child output path | Rejected; output is server-generated |
| FC-34 | Huge child stdout/stderr | Output capped, no OOM |
| FC-35 | Child timeout | Job terminated and cleaned up properly |
| FC-36 | Child spawns descendants | Sandbox/process-group limits hold |
| FC-37 | Worker reads legacy `originalName` from DB | Never builds commands from metadata |
| FC-38 | Service re-invoked after permission revocation | Permissions re-checked at runtime |
| FC-39 | Tool output contains HTML-like filename | UI renders as text |
| FC-40 | Tool output contains newlines | Logs cannot be forged |
| FC-41 | Alternate binary planted via PATH | Admin-controlled executable path/config |
| FC-42 | User alters env/cwd | Tool loads no unintended configs/plugins |
| FC-43 | CI filename with whitespace/newlines | Structured path lists, never line-parsed |
| FC-44 | File chosen from another tenant's object storage | Storage lookup denied |
| FC-45 | Retry after tool error | No fallback to shell or skipping checks |

Key assertions must verify **which executable and exact argv the child is asked to run**, **whether a shell is truly bypassed**, **whether file and output permissions are checked**, and **whether any I/O leaves the sandbox**. A test checking only HTTP `400` is insufficient if the backend spawned a process before rejecting.

## 34. Node.js unit tests: command plan rejects filenames

Example using `node:test`, assuming `buildInspectionPlan` is exported from the application module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";

// import { buildInspectionPlan } from "./file-inspection-policy.js";

const FILE_ID = "7cf410ce-61af-4f6b-b404-c5521b6b93f7";

test("plan uses a fixed executable and separate argv", () => {
  const plan = buildInspectionPlan(FILE_ID);

  assert.equal(plan.file, "/usr/bin/file");
  assert.deepEqual(
    plan.args.slice(0, 3),
    ["--brief", "--mime-type", "--"]
  );
  assert.equal(plan.options.shell, false);
  assert.equal(plan.options.timeout, 3000);
  assert.equal(
    plan.args[3],
    path.join("/srv/app/uploads-private", FILE_ID + ".bin")
  );
});

test("rejects filename-looking strings instead of executing them", () => {
  for (const raw of [
    "../other/file.txt",
    "a.jpg; echo DEMO",
    "--help",
    "https://example.invalid/resource",
    "-I",
    "a b.txt",
    "a\nb",
    "CON",
    "",
    null,
    [],
    {}
  ]) {
    assert.throws(() => buildInspectionPlan(raw));
  }
});

test("path derives from server ID, never from displayName", () => {
  const metadata = {
    fileId: FILE_ID,
    displayName: "invoice; echo DEMO.txt"
  };

  const plan = buildInspectionPlan(metadata.fileId);
  assert.equal(plan.args[3].includes("DEMO"), false);
  assert.equal(plan.args.length, 4);
  assert.equal(plan.options.shell, false);
});
~~~

This test verifies part of the **command plan contract**, not permission checks or `realpath`/TOCTOU. Repository/worker layers and OS sandboxes need separate tests.

## 35. Python unit tests: subprocess never receives raw filenames

Use mocks to inspect `subprocess.run` calls **without executing external programs**:

~~~python
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# from app.file_inspect import inspect_authorized_file


class FileInspectTests(unittest.TestCase):
    def test_argv_is_separate_from_shell(self):
        approved = Path("/srv/app/uploads-private/file-1.bin")

        with patch(
            "subprocess.run",
            return_value=SimpleNamespace(stdout="application/pdf\n"),
        ) as runner:
            result = inspect_authorized_file(approved)

        self.assertEqual(result, "application/pdf")
        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                "/usr/bin/file",
                "--brief",
                "--mime-type",
                "--",
                str(approved),
            ],
        )
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(kwargs["timeout"], 3)
        self.assertTrue(kwargs["check"])

    def test_rejects_non_path_type(self):
        with self.assertRaises(TypeError):
            inspect_authorized_file("../outside.txt")


if __name__ == "__main__":
    unittest.main()
~~~

Mock tests verify only **argument structure**, not whether a given `Path` actually passed authorization. In production, `inspect_authorized_file` must sit behind a storage service issuing paths strictly from authorized file IDs.

## 36. Testing authorization and workers on stored filenames

A processing service test should seed records:

~~~json
{
  "fileId": "7cf410ce-61af-4f6b-b404-c5521b6b93f7",
  "tenantId": "tenant-A",
  "ownerId": "user-A",
  "displayName": "quarterly; echo DEMO.pdf",
  "storageKey": "tenant-A/objects/7cf410ce.bin"
}
~~~

### Cases to assert

1. **User A** has process permission: repository returns server-owned path; worker invokes only the fixed executable with fixed argv.
2. **User B in the same tenant** has view-only permission: worker denies before spawning any process.
3. **User C in another tenant** guesses the file ID: worker neither reads the record/storage object nor leaks paths.
4. `displayName` contains shell operators: none appear in the command plan.
5. Worker encounters a legacy record with an out-of-policy `storageKey`: fail closed, never substitute `displayName`.
6. File permissions are revoked before a queued job runs: worker re-checks authorization and never spawns the child.
7. Request-supplied output paths are ignored/rejected; backend assigns output ID.
8. Child exits nonzero or times out: controlled error returned, never exposing stderr/secrets.

### Spy replacing process runner

In worker tests, inject a fake `runner` with `execFile(file, args, options)` to record calls. When testing unauthorized inputs, assert **the runner was never called**, not just that the API returned an error. This proves authorization runs **before** the external command boundary.

## 37. Integration tests: testing real I/O paths with safe fixtures

Unit tests cannot prove the target binary actually parses argv as intended or that OS isolation blocks out-of-scope symlinks/paths. Use an **authorized staging/lab environment** with harmless fixture files:

~~~text
test-workspace/
  allowed/
    upload-1.bin          -> content "SAFE_FIXTURE"
  forbidden/
    private-fixture.txt   -> content "NOT_FOR_THIS_USER"
  output/
~~~

### Valid processing path tests

1. Create fixture files through the storage layer and obtain server-issued IDs.
2. Call the processing API with an authorized account.
3. Observe executable path and argv via process spy/instrumentation.
4. Verify the child reads only the ID-mapped file (or stdin from its handle).
5. Verify output type, owner, and byte counts remain within limits.

### Unauthorized and symlink tests

1. Another account sends the same file ID: authorization rejects **before the child starts**.
2. Place a fixture symlink in an area the threat model allows attackers to write (if applicable); the sandbox must prevent the child from reading out-of-scope files.
3. If policy forbids symlinks altogether, verify tools never read content even if the filename passed lexical checks.
4. Verify the process cannot reach out-of-root paths via OS policy rather than relying solely on response codes.
5. Never use real secret files or production paths; fixtures must be team-owned.

### Environment and CLI semantics tests

- Verify the tool/version honors `--` in the exact position used.
- Test a file with display name `--help`, `a b`, `a; echo DEMO` while confirming the **server storage name stays an opaque ID**.
- Verify executables cannot be resolved from user-writable directories.
- Verify env/cwd cannot cause tools to autoload out-of-policy plugins/configs.
- Test timeouts, output caps, process termination, and cleanup using harmless test tasks.
- Test on **both Windows and Unix** if both are supported; never extrapolate POSIX results to Windows.

### Do not test by running command injection on a live machine

To prove shell paths were eliminated, assert **no `sh -c`/`cmd /c` calls occur** and arguments are separated, rather than running filenames that attempt to execute extra programs. Run integration tests only in isolated, authorized environments without creating side effects outside the fixture zone.

## 38. Misconceptions and anti-patterns

| Misconception | Why inaccurate | Fix |
|---|---|---|
| "Multipart filenames are browser-generated so they're trusted" | Clients can craft arbitrary HTTP requests/metadata | Treat filenames as untrusted text |
| "Just block `;`" | Shells have many operators; Windows differs from POSIX | Avoid shells, use argv |
| "Wrapping filenames in quotes is enough" | Quoting/expansion depends on shell and context | Never build command strings |
| "`shell:false` is enough" | Child could be `sh -c` or CLI may have its own parser | Check executable + every layer's grammar |
| "Using argv array eliminates option injection" | CLIs still treat `-`-prefixed argv elements as flags | Fix flags, `--` if supported, server-owned paths |
| "`--` blocks all exploitation" | Does not stop URI syntax, file contents, paths, or permissions | Per-CLI and resource-parser policies |
| "`.png` extension proves PNG image" | Bytes can be a completely different format | Content sniffing and decoder limits |
| "`basename` makes every path safe" | Checks neither permissions/collisions/TOCTOU nor semantics | Opaque file IDs + storage root |
| "Filename regex allowlist is enough" | Does not address symlinks/file ownership/authorization | OS sandbox + resource policies |
| "One `realpath` solves symlinks" | Tree can mutate between check and open | Secure open/handles/sandboxes |
| "UUID-format file ID proves access rights" | IDs only identify resources | Verify owner/tenant/capabilities |
| "Filename stored in DB is safe" | Workers can still feed it to shell commands | Revalidate and never use displayName as path |
| "`execFile` prevents child from reading URLs" | Child may parse URI/protocol syntax | Fix input types and CLI semantics |
| "Read-only children need no resource limits" | Decoders/parsers can still exhaust CPU/RAM | Time/CPU/memory/quota isolation |
| "Timeout kills entire process tree" | Descendants can survive | Process-group/container-level termination |
| "Output paths are safe because input paths were checked" | Tools can write/overwrite out-of-scope files | Server-owned output workspaces |
| "All special chars in filenames must be stripped" | Can alter meaning, collide; paths shouldn't use it anyway | Separate `displayName` and `storageKey` |
| "NUL-delimited names stop all injection" | Preserves filename lists only | Still need argv/CLI/authorization |
| "Tool stderr is system-generated so it's trusted" | Can reflect attacker filenames/contents | Structured logging, safe UI output |
| "CI filenames aren't user input" | Contributors/PRs control filenames | Treat repo filenames as untrusted |
| "Upload byte limits stop archive bombs" | Decoded sizes and entry counts can explode | Archive expansion budgets |
| "One sanitizer protects shell, URL, SQL, and HTML" | Each parser has its own grammar | Keep data in its proper role at each sink |

## 39. Code review checklist: Commands from filenames

1. **Source:** does the filename come from upload, archive, repo, database, webhook, or AI output?
2. Is the filename **display metadata**, a storage key, a CLI argument, or a command fragment?
3. Does anything pass filenames to `exec`, `sh -c`, `bash -c`, `cmd /c`, `powershell -Command`, `os.system`, or equivalents?
4. Is `spawn(..., {shell:true})` or `execFile(..., {shell:true})` used anywhere?
5. Is any child executable an interpreter even when `shell:false` is set?
6. Can the external command be replaced by a file/library API?
7. If a CLI is required, is the executable path fixed and admin-controlled?
8. Are arguments passed as an array/argv structured by code?
9. Do any flags/subcommands originate from users or filenames?
10. Is `--` placed in the right position when truly supported by the tool?
11. Does the CLI support response-file syntax, URIs/protocols, nested interpreters, or default config loading?
12. Do input paths derive from authorized file IDs rather than `originalName`?
13. Is `displayName` kept separate from `storageKey`/paths?
14. Do uploads use server-generated IDs and prevent overwrites?
15. Are storage roots/workspaces outside the web root and writable only by the service?
16. Are paths checked by components, with symlinks/TOCTOU evaluated per threat model?
17. Can handles/stdin be passed instead of paths where tools support it?
18. Are Windows/Unix differences tested on actual OSes?
19. Are Windows device names, NUL, Unicode, separators, or collisions handled where used?
20. Are file owner/tenant/operation checked before I/O?
21. Are raw filenames prevented from picking output paths or overwriting other files?
22. Are archive entries, links, decompressed bytes, entry counts, and depth checked for ZIP/TAR?
23. Are actual content types verified rather than trusting extensions alone?
24. Do child processes run with minimal appropriate filesystem/network privileges?
25. Are timeouts, CPU, memory, stdout/stderr, process counts, and concurrency bounded?
26. Is there a mechanism to terminate entire jobs/process trees and clean up outputs?
27. Do queues/workers pass only IDs/operation enums, never command strings?
28. Do workers re-check authorization when scheduled tasks run?
29. Is legacy DB/cache/queue data treated as untrusted at sinks?
30. On errors, do retries avoid falling back to shells, dropping flags, or broadening resource rights?
31. Do logs structure/escape filenames without leaking secrets/paths?
32. Does the UI render tool outputs via text APIs instead of raw HTML?
33. Do tests assert executable/argv/shell mode without executing malicious commands?
34. Do tests cover `--help`, `-v`, spaces, quotes, CRLF, Unicode, path traversal, and URI-like names?
35. Are valid-format file IDs tested for wrong tenants or missing process permissions?
36. Do integration tests prove no reads/writes occur outside the filesystem sandbox?
37. Are timeouts, child descendants, output sizes, and cleanup tested?
38. Is every step *source → filename metadata → file ID → path → argv → CLI parser → output* audited?

**An adequate checklist pinpoints exactly which parser can read filenames as syntax and who holds authority to grant resources.** Merely grepping for `exec` or checking extensions is not enough.

## 40. Scenario exercise: multi-tenant document conversion service

A SaaS platform lets users upload PDFs/images, generate thumbnails, extract content, and download results. It serves multiple tenants with background workers.

### Flawed legacy design

~~~javascript
// WRONG: originalName and outputName come from untrusted input.
app.post("/api/convert", async (req, res) => {
  const originalName = req.file.originalname;
  const outputName = originalName + ".png";

  const command =
    "convert " + originalName + " " + outputName;

  exec(command, (error, stdout, stderr) => {
    if (error) return res.status(500).send(stderr);
    return res.json({ outputName });
  });
});
~~~

This mixes multiple trust boundaries: upload name as pathname, shell command string, output path, and raw error responses. It also omits user authentication, file ownership, quotas, content inspection, isolation, and cleanup.

### Business properties to protect

- Tenant A can view/process only Tenant A's files.
- Each upload has a user-entered Unicode display name rendered on the UI.
- Storage keys must be server-generated IDs, never derived from `originalName`.
- Conversion types are enums like `thumbnail` or `pdf-preview`; users cannot pick arbitrary CLI flags.
- Workers run asynchronously with deadlines and isolated workspaces.
- Converters read only authorized input objects and write outputs into workspaces.
- Page/image counts, pixel dimensions, output bytes, and CPU time are bounded.
- Queued jobs re-verify resource permissions before running.

### Recommended API

~~~json
{
  "fileId": "7cf410ce-61af-4f6b-b404-c5521b6b93f7",
  "operation": "thumbnail"
}
~~~

Post-processing response:

~~~json
{
  "jobId": "job-2048",
  "status": "completed",
  "outputFileId": "out-5892"
}
~~~

Never return raw output paths or child command lines to users. `outputFileId` is an ID whose download API independently checks permissions.

### Recommended flow design

~~~mermaid
flowchart TD
    A["POST upload: name + bytes"] --> B["Auth + size/type/quota"]
    B --> C["Server file ID + private storage"]
    C --> D["DB metadata: tenant/owner/displayName"]
    D --> E["POST convert: fileId + enum operation"]
    E --> F["Authorize file + operation"]
    F --> G["Queue job ID only"]
    G --> H["Worker rechecks authorization"]
    H --> I["Resolve server storage input"]
    I --> J["Fixed tool/library + argv + sandbox"]
    J --> K["Validate output + publish output ID"]
    K --> L["Authorized download + safe filename builder"]
~~~

### Testing requirements

1. Filenames `report; echo DEMO.pdf`, `--help`, `invoice 2026.pdf`, `../private.pdf`, and Unicode names **never appear in executable/argv paths**.
2. Uploading identical display names from two tenants produces **distinct storage IDs**.
3. User A cannot process/download Tenant B's file even by guessing the file ID.
4. Operations like `thumbnail; ...` or `--output` outside the enum are rejected.
5. Each job accesses only paths inside its workspace; no external files overwritten.
6. ZIP uploads enforce entry path and expanded-size constraints if archives are supported.
7. Files claiming to be images with non-image bytes are rejected by content policy.
8. Timed-out children are terminated/cleaned up; raw stderr never enters responses.
9. Legacy DB records with dangerous `originalName` values do not affect worker execution.
10. Tests run on supported OS/tool versions without assuming `--` works everywhere.

### Solution guidance

Design `UploadStorageRepository` and `ConversionWorker` to pass only **file IDs, authorized storage keys, operation enums, and output IDs** across APIs. When using an external converter, specify exact executable paths, constant-derived argv, filesystem/network sandboxes, resource caps, and CLI semantics tests. Whenever a library meets the need, eliminate external commands altogether.

Most importantly, **never let filenames decide commands or resources**, even when a filename looks clean alphabetically or by extension.

## 41. Self-check questions

1. Why must filenames from multipart uploads be treated as untrusted?
2. At which parsing step do shell command injection and argument injection differ?
3. Does path traversal require shell injection in order to happen?
4. In which context does `exec("tool " + filename)` place data?
5. Why is wrapping filenames in quotes still an incomplete defense?
6. Which risk do `execFile` and `spawn(..., {shell:false})` eliminate?
7. Why can `shell:false` still be dangerous if the executable is `sh -c`?
8. What is `--` for, and when does it fail to help?
9. Why can `--output=...` or `@file` mean something other than a filename?
10. Is a CLI with URL/response-file semantics protected by an argv array alone?
11. Why separate `displayName`, `fileId`, and `storageKey`?
12. Does a format-valid file ID prove the user has permission to process it?
13. Why should `uploadRoot` not be joined with raw `originalName` when saving files?
14. Which risk does `wx` mitigate when creating server storage files?
15. Why do extensions like `.jpg` fail to prove valid format contents?
16. Why compute SHA-256 via API instead of invoking a CLI?
17. Do `fs.realpath` or `Path.resolve` completely eliminate TOCTOU?
18. How can symlinks and hardlinks affect resource authorization?
19. Why can lexical path prefix checks confuse two directories?
20. What differences does Windows have regarding separators, device names, and argument quoting?
21. In Python, how does a list argv differ from `shell=True`?
22. In Go, is `exec.Command("sh", "-c", ...)` safe simply because `shell=True` wasn't used?
23. In Java, why doesn't `ProcessBuilder` inherently protect if the child tool parses URIs/scripts?
24. When handling ZIP/TAR, which entry paths and decompressed budgets must be checked?
25. Why does streaming via stdin shrink pathname boundaries without blocking content parser injection?
26. What bug can a user-chosen output path cause even if the input path is safe?
27. Why must workers re-check permissions at job execution rather than only at enqueue time?
28. Can a database-stored `originalName` cause second-order command injection?
29. How do `PATH`, `cwd`, and environment relate to execution privileges?
30. Why might child timeouts fail to kill all descendants or bound memory?
31. How do you test that commands are constructed properly without running shell-injection payloads?
32. Does a test asserting an API returns `400` prove no unauthorized file was read?
33. If tool stderr contains a filename and is rendered via `innerHTML`, what bug can occur?
34. When a product only converts image formats, what are the minimum worker permissions and limits?
35. What is the safest way to handle filenames with Unicode/quotes when used strictly for display?

## Conclusion

**Commands from filenames** is a classic example of injection caused by **placing untrusted data into syntactic positions**. A filename meant solely as metadata can turn into a shell script when concatenated into a command string; even with `argv`, it can still be parsed by a tool as an option, URI, response file, or unauthorized path. Therefore, the core control is **never using original filenames to construct commands or storage paths**: issue opaque file IDs, keep display names separate from server-owned storage keys, enforce user/tenant authorization in both APIs and workers, prefer file/library APIs, and when external processes are necessary, use fixed executables/flags, structured arguments, `--` only where supported, sandboxes, and resource limits. Account for traversal, symlinks/TOCTOU, archive contents, output paths, child parsers, and consumers reading stored metadata. Verify with **command-plan unit tests, filesystem-fixture integration tests, and authorization tests**, rather than relying on names looking "clean" or escaping tricks. Only when filenames can no longer dictate command structure or file scope is the boundary of a file-processing system truly held.
