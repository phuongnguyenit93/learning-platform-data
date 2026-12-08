# Input Validation, Path Canonicalization, and Command Injection Prevention

An application may accept filenames from users, unpack an archive, generate reports, or invoke a system tool to process data. If input is concatenated directly into a path or command string, a user can cause the program to read or write outside the intended directory or execute unintended commands. These bugs commonly occur at the boundary between untrusted data and privileged OS operations.

**Input validation** determines whether data conforms to expected format, type, bounds, and business rules. **Path canonicalization** brings a path into a consistent representation before checking access scope. **Command injection prevention** ensures user data is passed strictly as data, never interpreted as shell syntax or dangerous options of a child program.

This lesson belongs to the **System Protection** chapter in the computer system foundations track. Learners will identify trust boundaries, design allowlists, analyze path traversal and symlink/TOCTOU issues, open files relative to a trusted root directory, distinguish shell injection from argument injection, invoke programs safely using `argv`, and test adversarial inputs.

## 1. Trust Boundaries and Attack Surface

Untrusted input can arrive from:

- Forms, query parameters, headers, cookies, and HTTP request bodies.
- Uploaded filenames, entry names in ZIP/TAR archives, and document metadata.
- Queue messages, socket data, RPCs, or webhooks.
- Environment variables, configuration files, and command-line arguments.
- Data sent by another service, even an internal one.

Data that has already passed through a frontend or an authentication service still needs validation where the sensitive operation executes. Clients can be modified; requests can be sent directly; queued data may be stale or produced by a different service version.

~~~mermaid
flowchart LR
    U["User / external service"] --> RAW["Untrusted input"]
    RAW --> PARSE["Parse and type-check"]
    PARSE --> VALID["Validate with allowlist and limits"]
    VALID --> AUTH["Check access authorization"]
    AUTH --> ACTION["Open file / spawn process / update data"]
    ACTION --> AUDIT["Log outcome safely"]
~~~

Input validation does not replace authentication and authorization. A syntactically valid path can still point to a file the user is not allowed to read. A valid command name can still invoke an action the user lacks permission to run.

## 2. Validating Input by Type and Rules

Do not treat all data as arbitrary strings. Parse into explicit types and then validate:

- **Type:** integer, boolean, date/time, enum, relative path, identifier.
- **Syntax:** email format, UUID, timestamp, or order ID matching a defined grammar.
- **Value range:** count from 1 to 100; maximum name length; date within a valid window.
- **Semantics:** does current state allow this transition; is the file of an accepted type?
- **Resource limits:** item count, file size, JSON depth, iteration count, and processing time.

For instance, a `page_size` field should be parsed as an integer and bounded within a range:

~~~python
def parse_page_size(raw: str) -> int:
    try:
        value = int(raw, 10)
    except ValueError:
        raise ValueError("page_size must be an integer")

    if not 1 <= value <= 100:
        raise ValueError("page_size is outside the allowed range")
    return value
~~~

Do not merely check whether a string contains numeric digits and convert later. Empty strings, negative signs, oversized numbers, separators, or Unicode representations can create discrepancies between the parser and downstream handling.

## 3. Allowlists Are Usually Safer Than Denylists

An **allowlist** enumerates allowed values or structures. A **denylist** attempts to identify dangerous values to reject.

Examples:

| Requirement | Allowlist | Fragile Denylist |
|---|---|---|
| Report type | `pdf`, `csv`, `json` | Blocking a few extensions like `.exe` |
| Sort field | `created_at`, `name`, `size` | Stripping semicolons or parentheses |
| Region | `north`, `central`, `south` | Blocking a few strange strings |
| Action name | Enum of supported actions | Blocking `delete`, `admin` |

Denylists often miss alternative encodings, substitute characters, or new syntax. Allowlists narrow the input domain upfront. When the domain is open-ended, such as filenames, use a parser and path rules appropriate to the platform instead of trying to list every bad string.

## 4. Validate After Decoding and Normalization

A request may traverse multiple decoding layers. For example, `%2e%2e%2f` can become `../`; if one layer validates before decoding and a downstream layer decodes again, the two layers can interpret the input differently.

A safe workflow requires a unified interpretation:

1. Identify the encoding and grammar of the input protocol.
2. Decode the exact number of times specified by the protocol; never decode repeatedly.
3. Reject malformed encodings, NUL bytes, and unsupported control characters.
4. Normalize representation according to application and OS rules.
5. Check allowlists, limits, and scope.
6. Execute the operation using APIs that preserve security boundaries.

~~~mermaid
flowchart TD
    RAW["Raw request"] --> DECODE["Decode once per protocol"]
    DECODE --> UTF["Check encoding and characters"]
    UTF --> NORMAL["Normalize per grammar/path semantics"]
    NORMAL --> VALID["Validate structure and limits"]
    VALID --> CONTAIN["Check containment and permissions"]
    CONTAIN --> OPEN["Open via safe API"]
~~~

Do not use a single generic sanitization function for every context. Validity rules for URLs, filenames, SQL identifiers, and shell arguments differ. Validate after data has been interpreted under the exact grammar used by the final operation.

## 5. What Is Path Traversal?

Path traversal occurs when input causes a path to escape the directory to which the application intended to restrict access. The `..` segment represents the parent directory on many filesystems.

For example, an application intends to read files in `/srv/app/public`:

~~~text
public/report.txt
public/../../etc/passwd
~~~

If user-supplied names are concatenated onto the root directory without checks, the second path can point outside `/srv/app/public`.

Input forms to watch for:

- `../secret`, `../../config`.
- Backslashes `..\secret` on platforms treating backslash as a separator.
- Absolute paths such as `/etc/passwd`.
- Windows drive paths such as `C:\Windows\...`.
- UNC paths such as `\\server\share\...`.
- Percent-encoded separators or dot segments.
- NUL bytes or control characters if parsers/APIs handle them differently.

Do not merely block substrings of two consecutive dots. Valid names like `version..old.txt` are not traversal; what must be checked are the parsed path components.

## 6. Relative Paths and Absolute Paths

An absolute path specifies a location from the root or OS namespace. A relative path is interpreted from the current working directory or from a specific directory handle.

The current working directory can change within a process and is not a security boundary. If multiple libraries call `chdir()`, relative paths can resolve somewhere unintended.

For operations inside a data area, use a directory file descriptor/handle as the root and open relative paths from that handle. This reduces reliance on the working directory and lets the kernel enforce resolution rules beneath the opened directory.

## 7. Normalizing Path Components

A path should be split into components per platform rules before evaluation:

~~~text
reports/2026/january.csv
    -> ["reports", "2026", "january.csv"]

reports/../secrets.txt
    -> ["reports", "..", "secrets.txt"]
~~~

For user-supplied paths accessing inside a root:

- Normally accept only relative paths.
- Reject `..` components if business logic does not require ascending to parent directories.
- Strip `.` components or normalize under a consistent rule.
- Reject duplicate separators or empty components if the grammar does not support them.
- Enforce maximum length on the full path and individual components.
- Handle separators specific to the deployment platform.

Do not write a custom POSIX parser and reuse it verbatim on Windows. Windows has drive prefixes, UNC paths, distinct separators, and device-name rules; filesystems may also be case-insensitive unlike Linux.

## 8. Unicode, Encoding, and Filenames

Filenames can contain Unicode. Visually identical characters can have multiple code-point representations, such as precomposed accented characters versus base letters plus combining marks. Filesystems or runtimes may normalize or compare them differently.

Principles:

- Accept only encodings supported by the application, usually UTF-8 at protocol boundaries.
- Decide explicitly whether to normalize Unicode (e.g., NFC) for business identifiers.
- Do not assume Unicode normalization replaces path traversal checks.
- Avoid using display names as access-control identifiers; use stable internal IDs.
- Account for control characters, newlines, and confusable characters in logs or UIs.

No single Unicode normalization fits every filesystem. Policy must remain consistent across creation, validation, storage, retrieval, and logging.

## 9. Lexical Containment Checks Are Not Enough

A common approach joins the root with the path, normalizes `.` and `..`, and checks whether the result remains under the root. This checks only string/path structure at one instant.

Example:

~~~text
root: /srv/app/uploads
candidate: /srv/app/uploads/user/file.txt
~~~

If `uploads/user` is a symlink pointing to `/etc`, the path looks as if it lies under the root, yet when the kernel follows the symlink, the operation can access `/etc/file.txt`.

Therefore:

- Lexical normalization detects direct traversal.
- Filesystem canonicalization can detect symlinks at check time.
- Opening files via a directory handle with kernel-enforced resolution constraints avoids many check-vs-use races.

Do not treat `startsWith(root)` as a safe containment check. For example, `/srv/app/uploads-evil` also starts with the string `/srv/app/uploads`, yet is not inside that directory.

## 10. Symlinks and Symbolic Link Attacks

A symlink is a filesystem object holding a path reference to another item. When opening a path, the kernel normally follows symlinks unless APIs/flags request otherwise.

An attacker can replace a subdirectory with a symlink pointing outside the data area. If the application only checks the path string and opens it afterward, it can be redirected to a file outside the root.

~~~mermaid
flowchart TD
    APP["App believes it is opening uploads/user/a.txt"] --> PATH["uploads/user/a.txt"]
    PATH --> LINK["uploads/user is a symlink"]
    LINK --> OUT["/etc or directory outside root"]
    OUT --> FILE["File outside permitted area"]
~~~

For upload directories, consider disallowing user-created symlinks; use dedicated directories with strict filesystem permissions; and use directory-handle-relative open APIs with policies that forbid symlinks or escaping the root.

## 11. TOCTOU: Time of Check vs. Time of Use

**Time-of-check to time-of-use (TOCTOU)** occurs when an object changes between when the application checks it and when it uses it.

An unsafe example:

1. Application calls `realpath()` to confirm the file is under `/srv/uploads`.
2. Another process replaces a subdirectory with a symlink.
3. Application calls `open()` on the checked path.
4. Kernel resolves the new path and may open a file outside the root.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant FS as Filesystem
    participant X as Another process
    A->>FS: Check realpath(path)
    FS-->>A: Within root
    X->>FS: Replace subdirectory with symlink
    A->>FS: open(path)
    FS-->>A: May open different object
~~~

The solution is binding the open operation to a directory handle and letting the kernel perform bounded resolution. Once opened, operate on the returned file descriptor rather than re-checking the name and reopening. Also protect write permissions on the root directory so users cannot alter structure mid-operation.

## 12. Opening Files Safely on Linux with `openat2`

On Linux 5.6+, `openat2()` allows specifying path-resolution rules. The following example illustrates opening a file relative to an opened root directory while forbidding symlinks and magic links:

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_upload_file(int root_fd, const char *relative_path) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC,
        .resolve = RESOLVE_BENEATH |
                   RESOLVE_NO_SYMLINKS |
                   RESOLVE_NO_MAGICLINKS
    };

    return (int)syscall(SYS_openat2, root_fd, relative_path,
                        &how, sizeof(how));
}

int main(void) {
    int root_fd = open("/srv/uploads", O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (root_fd == -1) {
        perror("open upload root");
        return 1;
    }

    int fd = open_upload_file(root_fd, "customer-42/report.pdf");
    if (fd == -1) {
        perror("openat2");
        close(root_fd);
        return 1;
    }

    /* Use the opened fd; check file type with fstat if needed. */
    close(fd);
    close(root_fd);
    return 0;
}
~~~

`RESOLVE_BENEATH` requires resolution not to escape `directory fd` and rejects certain forms of absolute paths/absolute symlinks. `RESOLVE_NO_SYMLINKS` forbids traversing symlinks in any component and also implies forbidding magic links; `RESOLVE_NO_MAGICLINKS` is listed explicitly in the example to clarify policy. If internal symlinks must be allowed, a different policy and careful verification are needed; do not simply drop all flags.

This example requires appropriate Linux headers and kernel support for `openat2`; the syscall may fail on older kernels or sandboxed environments. `RESOLVE_NO_XDEV` may be considered if policy requires forbidding crossing mount points, though that can also block legitimate mounts. After opening, use `fstat()` to confirm the object type (regular file, directory...) and enforce business access permissions.

## 13. Fallback Using `openat` and `O_NOFOLLOW`

On POSIX systems lacking `openat2`, `openat()` allows opening relative to a directory descriptor. `O_NOFOLLOW` generally prevents following a symlink at the final component, yet does not automatically forbid symlinks in every parent directory.

A stricter implementation traverses component by component:

1. Open the root directory once and keep the file descriptor.
2. Parse the path into components; reject absolute paths, `..`, empty components, and invalid names.
3. For each intermediate directory, use `openat()` with `O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC`.
4. Open the final component relative to the last directory fd, using `O_NOFOLLOW` and appropriate flags.
5. Inspect the object with `fstat()` and use only the opened descriptor.

Pseudocode:

~~~text
dirfd = open(trusted_root, O_DIRECTORY)
for component in parent_components:
    nextfd = openat(dirfd, component,
                    O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
    close(dirfd)
    dirfd = nextfd
filefd = openat(dirfd, final_component,
                O_RDONLY | O_NOFOLLOW | O_CLOEXEC)
fstat(filefd)
~~~

This is a design pattern, not a complete portable function. Handle errors at each step, bound component counts, verify directory fds cannot be swapped, and evaluate mount points/hard links against the threat model. On Linux, `openat2()` generally expresses resolution policies more cleanly.

## 14. Archive Extraction and Zip Slip

ZIP/TAR archives contain entry names supplied by the archive creator. If a program joins an entry name onto the destination directory without validation, an entry like `../../startup/script` can write outside the extraction directory. This bug is commonly known as **Zip Slip**.

When extracting:

- Parse entry names using the target platform's path rules.
- Reject absolute paths, drive prefixes, UNC paths, and `..` components.
- Handle both `/` and `\` separators according to both archive format and OS.
- Disallow arbitrary symlinks/hard links in archives unless business logic requires them.
- Open files relative to a pinned directory handle using safe containment mechanisms.
- Cap total extracted size, entry count, directory depth, and per-file size to prevent archive bombs.
- Do not overwrite sensitive or existing files unless policy permits.

Do not merely validate entry names before extraction and then call a generic extract function without knowing how it handles symlinks. Understand how the archive library creates directories, links, and files.

## 15. Access Authorization Differs from Path Validity

Suppose `reports/2026/summary.pdf` is a valid path inside the root directory. That still does not prove the current user has permission to read the report.

Authorization checks must consider:

- User or service account identity.
- Tenant/owner of the document.
- Permitted actions: read, write, delete, execute, share.
- Resource state and business policies.
- Filesystem permissions of the process as a supplementary defense layer.

Do not let clients supply `user_id` or `tenant_id` and rely on those values for authorization. Derive the principal from a trusted authentication context and check permissions on the identified object.

## 16. What Is Command Injection?

Command injection occurs when untrusted data is placed into a command interpreted by a shell or command parser. An attacker can alter the command structure, chain new commands, or modify parameters.

Unsafe example:

~~~python
import os

filename = user_input
os.system("cat " + filename)
~~~

If input contains shell metacharacters like `;`, `&&`, `|`, `$()`, backticks, or newlines, the shell can interpret additional syntax beyond the intended filename.

Example input:

~~~text
report.txt; touch /tmp/marker
~~~

In a concatenated command string, the semicolon can terminate `cat` and start another command. Do not use a shell to handle user data when a direct API is suitable.

## 17. Shell Injection and Argument Injection Differ

Two bug classes must be distinguished:

- **Shell injection:** input is parsed by a shell into operators, redirects, substitutions, or new commands.
- **Argument/option injection:** no shell is needed; input becomes an argument, yet the target program interprets it as an option or control syntax.

Argument injection example: an application calls `grep` with a user-selected filename. If the name starts with `-`, the program may treat it as an option flag instead of a filename. Using separate `argv` eliminates shell parsing, yet does not eliminate how the target program parses options.

~~~mermaid
flowchart TD
    INPUT["User data"] --> SHELL{"Invoked through shell?"}
    SHELL -->|"Yes"| PARSE["Shell parses metacharacters"]
    PARSE --> INJECT["Can alter command structure"]
    SHELL -->|"No, pass argv"| ARGV["Each argument separated"]
    ARGV --> OPTION{"Target program parses arguments"}
    OPTION -->|"Input treated as option"| ARG_INJECT["Argument / option injection"]
    OPTION -->|"Treated as data"| SAFE["Processed per expected API"]
~~~

The solution requires both layers: avoid invoking a shell when unnecessary, and validate/delimit arguments according to the target program's syntax.

## 18. Invoking Programs via `argv` Instead of String Concatenation

On Unix, `execve()` takes:

- Executable path.
- `argv` array of separate individual arguments.
- `envp` array containing the environment.

The kernel does not automatically invoke a shell when calling `execve()`. If a program wants a shell, it must invoke the shell explicitly, such as `/bin/sh -c`.

Safe mental model:

~~~c
char *const argv[] = {
    "/usr/bin/grep",
    "--",
    "ERROR",
    user_supplied_filename,
    NULL
};
execve("/usr/bin/grep", argv, safe_environment);
~~~

Each element of `argv` is an independent argument; a semicolon in `filename` does not become a command separator. `--` is supported by many tools to end option parsing, though the specific executable's documentation must be checked. The executable path must be fixed from a trusted source, never taken arbitrarily from input.

The snippet illustrates argument layout; `user_supplied_filename` must be validated beforehand and `safe_environment` must be an application-controlled environment array. When `execve` succeeds, the current process image is replaced and the call does not return; only on error does `execve` return `-1`.

## 19. Safe Python `subprocess` Example

Use an argument list and disable the shell:

~~~python
import subprocess

def search_error(filename: str) -> str:
    # filename has already been validated under the app's file policy.
    result = subprocess.run(
        ["/usr/bin/grep", "-n", "--", "ERROR", filename],
        shell=False,
        check=True,
        text=True,
        capture_output=True,
        timeout=5,
    )
    return result.stdout
~~~

With `shell=False`, Python spawns the process and passes list elements as separate arguments. `;` or `$(...)` in `filename` is not executed by a shell. `--` instructs `grep` to stop parsing options afterward; the placement of `--` must match the target program's syntax.

This code still needs to verify `filename` is a file the user is allowed to access, lies within the permitted root, and is not an option. If an API can read the file directly, `grep` is unnecessary; eliminating subprocesses generally reduces the attack surface.

With `grep`, exit status `0` normally indicates matching lines were found, `1` indicates no lines matched, and higher values typically indicate errors. Because the example uses `check=True`, the no-match case raises `CalledProcessError`; applications must handle that outcome per contract rather than treating every non-zero code as a system error.

## 20. Blocking Option Injection

Even when passing `argv`, an argument starting with `-` can be interpreted as an option:

~~~text
filename = "--output=/tmp/overwrite"
~~~

Countermeasures:

- Use `--` if supported by the executable and placed properly.
- Convert paths into relative/validated forms, never letting users control options.
- Prefer library APIs over external executables when possible.
- Use fixed executable paths; never let input select the command.
- Validate argument counts and order.
- For tools with complex syntax, use dedicated APIs or allowlisted wrappers.

Not every program follows the `--` convention. Some tools have custom option parsers or special syntax; read the invoked command's contract.

## 21. When a Shell Must Be Used

Some tasks genuinely require shell features such as pipelines or wildcards. When a shell cannot be eliminated:

1. Keep the command/script template fixed and controlled by the application.
2. Pass user data via `stdin`, a file descriptor, or a secure temporary file instead of interpolating it into the script.
3. If interpolation is unavoidable, use quoting specific to the exact shell and syntactic position; no single escape function works for every shell.
4. Never concatenate filenames, URLs, or raw input into `sh -c`, PowerShell, or `cmd` strings.
5. Check exit status, timeouts, signals, and output limits.
6. Run under a least-privilege account in a restricted environment.

Proper quoting is hard across multiple interpretation layers (e.g., app -> shell -> child program). The safer option is usually removing the shell layer and invoking the executable with `argv`.

## 22. Environment, PATH, and Working Directory

A command depends on more than `argv`. Process environment can also alter which program runs and how it behaves:

- `PATH` determines how executables are located when using relative command names.
- `HOME`, `TMPDIR`, locale, and config variables can alter tool behavior.
- `LD_PRELOAD` and certain runtime variables can affect loaders in unprotected environments.
- Current working directory determines how relative paths resolve.
- Inherited file descriptors can expose unintended sockets, files, or pipes.

When spawning sensitive subprocesses:

- Use absolute executable paths.
- Construct a minimal allowlisted environment instead of inheriting everything when suitable.
- Choose a trusted working directory.
- Set `close-on-exec` on descriptors not meant to be inherited.
- Do not run as root unnecessarily.
- Control `umask` and output file permissions.

## 23. Least Privilege and Child Process Sandboxing

If a child tool is exploited, its privileges determine the blast radius. Restrict:

- User/group running the process.
- Permitted directories and files.
- Network access if unnecessary.
- CPU, memory, process count, file size, and execution time.
- System calls or capabilities per platform.
- Write and execute permissions.

On Linux, containers, namespaces, seccomp, cgroups, and filesystem permissions can add isolation layers. These layers do not replace input validation; they reduce impact if a bug still occurs.

## 24. Input Validation Is Not Output Encoding

Input validation decides whether data is accepted. Output encoding transforms data into a safe representation for the destination context:

- HTML requires HTML escaping.
- JavaScript requires JavaScript context-appropriate encoding.
- SQL uses parameterized queries for values.
- Shell should be avoided; if required, quote for the specific shell.
- Logs must handle newlines/control characters to prevent log forging.

A string valid as a display name may still need HTML escaping when rendered in a page. A valid filename is not automatically safe to concatenate into a shell command.

## 25. Error Handling and Responses

When input is invalid:

- Reject before performing operations with side effects.
- Return clear errors without disclosing internal paths, command lines, secrets, or stack traces to clients.
- Log error codes and sanitized context as needed.
- Never silently alter data in ways that change meaning without the user knowing.
- Never retry syntactically invalid input as if it were a transient network error.

Distinguish validation, authorization, filesystem, and process-execution errors. For example, `EACCES` may indicate filesystem permissions; `ENOENT` may indicate a missing file or bad path component; subprocess timeout is another category.

## 26. Safe Logging

Logs aid investigation yet can also become an attack surface:

- Do not log passwords, tokens, private keys, or sensitive contents.
- Escape newlines, tabs, and control characters so input cannot forge log lines.
- Record request ID, user/service identity, operation, and outcome code.
- For paths, consider logging resource IDs or normalized relative paths instead of sensitive absolute paths.
- For subprocesses, log chosen executable, exit code, and duration; avoid logging secrets in `argv`/environment.
- Limit log field sizes to prevent log flooding.

Do not log raw concatenated command strings built from untrusted data and treat that as safe evidence. It is better to log the executable and individual arguments as structured, redacted, and escaped fields.

## 27. Adversarial Test Cases

A test suite for paths and commands should include:

| Category | Examples to Test |
|---|---|
| Traversal | `../x`, `a/../../x`, `a/..` |
| Encoding | `%2e%2e%2f`, `%252e%252e%252f`, and invalid encodings |
| Separators | `/`, `\`, double separators, drive prefixes, UNC paths |
| Unicode | NFC/NFD, combining marks, confusable names, invalid UTF-8 bytes |
| Control | NUL, newline, carriage return, tab |
| Length | Very long strings, long components, deep paths |
| Symlinks | Symlink inside root pointing outside, symlink swapped at runtime |
| Archive | ZIP entry absolute path, `../`, symlink entry, archive bomb |
| Shell syntax | `;`, `&&`, `|`, `$()`, backticks, quotes, newlines |
| Arguments | Names starting with `-`, `--help`, options with `=` |
| Races | Swapping directory/file between check and open |

Tests must run in a temporary directory, with a low-privilege account and dummy data. For traversal tests, place a sentinel file outside the root and verify the application cannot read, modify, or delete it.

## 28. Hands-On Exercise: Path Traversal

Create a lab directory:

~~~bash
mkdir -p /tmp/path-lab/root/public
mkdir -p /tmp/path-lab/outside
printf 'public data\n' > /tmp/path-lab/root/public/readme.txt
printf 'secret sentinel\n' > /tmp/path-lab/outside/secret.txt
~~~

Test inputs:

~~~text
public/readme.txt
../outside/secret.txt
public/../../outside/secret.txt
/tmp/path-lab/outside/secret.txt
~~~

Requirements:

1. Parse paths into components.
2. Reject absolute paths and `..` components.
3. Verify containment beneath the root.
4. Create a symlink inside `root/public` pointing to `outside`.
5. Verify that pure string checks can be fooled by symlinks.
6. Use appropriate directory-handle APIs to reject symlinks or prevent resolution from escaping the root.
7. Check via the opened file descriptor rather than checking the path and reopening.

Do not run experiments against real data directories or system files. Clean up the lab directory when finished.

## 29. Hands-On Exercise: Command Injection

Write a small program that accepts a filename and searches for the string `ERROR`. Build two versions:

- An unsafe version concatenating `filename` into `system()` or `shell=True` to observe how the shell can interpret metacharacters.
- A safe version invoking a fixed executable with separate `argv`, `shell=False`, `--` if supported by the tool, and path validation prior to running.

Test filenames:

~~~text
normal.log
file with spaces.log
semi;colon.log
$(touch marker).log
-rf
--help
name
with
newlines.log
~~~

Verify that the safe version does not create a marker file, does not execute extra commands, and does not allow `filename` to be interpreted as an option. Do not use payloads that affect anything outside the lab directory.

## 30. Secure Design Process

When a feature accepts a path or invokes a system program:

1. Identify input sources and trust boundaries.
2. Parse data into explicit types/grammars.
3. Decode exactly once and normalize per context.
4. Apply allowlists, length limits, and resource limits.
5. Identify trusted root directories or executables.
6. Check authorization on the resource.
7. Open paths relative to a directory handle with kernel-bounded resolution.
8. Pass subprocess arguments via `argv`, never concatenated command strings.
9. Control option parsing, environment, working directory, and file descriptors.
10. Run with least privilege, timeouts, and resource limits.
11. Check results, exit status, and errors explicitly.
12. Emit structured, redacted, and escaped logs.
13. Test traversal, symlinks, TOCTOU, encodings, shell metacharacters, and option injection.

## 31. Common Misconceptions

1. **Blocking the substring `..` is enough:** traversal must be checked by path components and how the kernel resolves paths.
2. **`startsWith(root)` guarantees containment:** a string prefix can match sibling directories and does not handle symlinks.
3. **`realpath()` followed by `open()` is completely safe:** the object can change between check and use.
4. **Relative paths always stay inside the app directory:** the current working directory can change.
5. **Frontend validation means the backend needs no checks:** clients can be bypassed or modified.
6. **Unicode normalization solves path traversal:** normalization does not replace component and containment checks.
7. **`shell=False` solves all injection:** arguments can still be interpreted as options by the target program.
8. **Escaping quotes is a universal safe approach:** quoting depends on shell, encoding, and syntactic position.
9. **Passing `--` to every command is enough:** not every executable supports `--` or places the delimiter identically.
10. **A valid filename means access is permitted:** authorization is a separate check.
11. **Symlinks are just harmless shortcuts:** symlinks can make resolution escape the root.
12. **Non-root needs no validation:** least privilege reduces impact, not eliminate bugs.
13. **Logging verbatim commands aids debugging:** it can leak secrets or create log injection.
14. **Retrying every error is safe:** malformed input or partial side effects should not be blindly retried.

## 32. Key Takeaways

Input validation must start at trust boundaries, parse data into explicit types, use allowlists, enforce size limits, and verify business rules. For paths, decode and normalize consistently, inspect components, reject absolute paths or `..` when unneeded, and confine operations beneath a trusted root. String checks or standalone `realpath()` calls do not prevent symlinks and TOCTOU; directory handles with safe resolution APIs anchor open operations to the intended data area.

For system commands, avoid interpolating input into command strings and avoid shells whenever possible. Invoke fixed executables with separate `argv`; control option injection with allowlists and `--` delimiters where supported. Also control environment, `PATH`, working directory, file descriptors, process privileges, and timeouts. Validation, authorization, output encoding, and sandboxing are distinct defensive layers.

**Keep data as data from receipt to use: parse strictly, validate in the right context, open files beneath a root via safe handles, and pass separated arguments to child processes.**
