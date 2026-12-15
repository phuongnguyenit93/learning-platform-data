# Argument-Separated Command APIs: Preventing OS Command Injection

## 1. Why Separate Executable, Arguments, and Shell?

When an application invokes an operating system program to search text, process images, convert documents, compress files, or interact with administrative tools, data from HTTP requests, cookies, uploaded files, or partner APIs may enter the program call. If the application **concatenates untrusted data into a shell command string**, user-supplied characters can be interpreted by the shell as execution syntax.

**Argument-separated command APIs** are APIs that let developers specify the program to run (*executable*) and its list of arguments (*argument vector*, commonly called `argv`). With APIs that invoke a program directly, data in each argument element is passed as a distinct argument through the OS/runtime mechanism rather than being parsed by a shell as one combined command string.

This is a core defense layer in the **Injection Prevention** module when addressing **OS command injection**. It mirrors the principle of separating **structure and values** in SQL prepared statements, though command-line libraries and rules have distinct nuances to understand.

After this lesson, readers can:

- Distinguish **shell command strings** from **executable + arguments** and spot APIs that invoke a shell implicitly.
- Safely apply Node.js `execFile`/`spawn`, Python `subprocess.run([...], shell=False)`, and equivalent APIs.
- Detect **argument/option injection** even after eliminating the shell.
- Constrain executables, paths, OS privileges, environment, runtime duration, and I/O volume.
- Design tests verifying that special input stays data and does not alter permitted operations.

## 2. Distinguishing a Shell String from an Argument Vector

The two calls below have fundamentally different architectures:

```text
Unsafe with untrusted input:

    application
        └─ shell -c "grep -n <input> /srv/app/catalog.txt"
                        ↑
               shell parses syntax

Preferred design:

    application
        └─ execFile("/usr/bin/grep",
                    ["-F", "-n", "-e", <input>, "--", "/srv/app/catalog.txt"])
                                  ↑
                      input is a single argv element
```

A shell can interpret operators such as `;`, `&&`, `||`, `|`, `>`, `<`, command substitution `$(...)`, or environment/quoting rules depending on the OS and shell. If an input string is concatenated into a command, those characters can alter the number of commands executed, pipelines, or target files.

When an API invokes an executable directly **without spawning a shell**, tokens like `;` or `|` inside an `argv` element remain plain data characters with respect to shell parsing. However, the invoked program itself can still interpret arguments as **options, search expressions, templates, URLs, paths, or scripts**. Thus, separating arguments solves an important syntax boundary, yet **does not prove every input is safe for the target program**.

| Characteristic | Concatenating a Shell String | Running a Program with argv |
| --- | --- | --- |
| First receiver | Shell / command interpreter | Selected program directly (via runtime/OS API) |
| Shell control characters | Can alter how commands execute | Not parsed by a shell if no shell is invoked |
| Whitespace splitting | Shell splits tokens by syntax | Each array element passes as one argument |
| Options like `-x` or `--output` | Can still be interpreted by target program | **Still** can be interpreted by target program |
| Domain-structured input | Can affect both shell and tool | Still requires validation per tool semantics |
| Recommended choice | Avoid with untrusted data | Prefer, paired with validation and privilege/resource limits |

### Example of Risk When Concatenating Strings

```ts
import { exec } from "node:child_process";

// UNSAFE: rawTerm comes from a request.
// This snippet only illustrates the vulnerable pattern.
function unsafeSearch(rawTerm: string) {
  exec("grep -n -F " + rawTerm + " /srv/app/catalog.txt", (error, stdout) => {
    // ...
  });
}
```

With this concatenation, a client-supplied string can contain spaces, shell control operators, or command substitution syntax. Even with `grep -F`, the `-F` flag only tells `grep` to match fixed strings; it **does not** disable the shell's prior parsing of the command string.

## 3. Common APIs and What to Check

| Platform | Preferred API for Command + Arguments | APIs / Patterns to Avoid or Audit Carefully |
| --- | --- | --- |
| Node.js | `child_process.execFile(file, args, options)` or `spawn(file, args, { shell: false })` | `exec(commandString)`; `spawn(..., { shell: true })`; invoking `sh -c`/`cmd /c` with input |
| Python | `subprocess.run([program, arg1, ...], shell=False)`; `Popen([...], shell=False)` | `os.system()`, `subprocess.run(commandString, shell=True)` |
| Java | `new ProcessBuilder(program, arg1, ...).start()` | Invoking `sh -c`/`cmd /c`; relying on ambiguous command-string handling |
| Go | `exec.Command(program, arg1, ...).Run()` | `exec.Command("sh", "-c", commandFromUser)` or invoking similar command interpreters |
| .NET | `ProcessStartInfo` with `UseShellExecute = false` and `ArgumentList` where supported | Manually concatenating an `Arguments` string, especially through shell/batch interpreters |

**Note:** API behavior depends on operating system, runtime version, and how the target program parses command lines. On Windows, a process typically receives a single command-line string built by the runtime from arguments, which the target program parses itself; some programs follow non-standard parsing rules. `.bat`/`.cmd` files executed via command interpreters introduce separate parsing risks. Prefer trusted native binaries/executables or dedicated library APIs rather than routing input through `cmd.exe` or PowerShell.

In particular, writing `spawn("sh", ["-c", userInput], { shell: false })` **is still unsafe**: the executable itself is the shell. Setting `shell: false` does not turn the content passed to `-c` into harmless data.

## 4. Process for Designing Safe Command APIs

### Step 1 — Consider Eliminating OS Command Calls

If the standard library already supports the capability—file I/O, compression, image processing, HTTP calls, or hashing—prefer direct API calls. Removing subprocesses reduces risks around privileges, portability, environment, and resource control. Use CLI tools only when necessary.

### Step 2 — Fix the Executable to Run

Never let clients choose the program name, binary path, or general commands. Use an application-designated executable, preferring a deployed/controlled absolute path (e.g., `/usr/bin/grep` on a known Linux environment). If the product supports multiple operations, map an allowlisted operation code to a predefined program and argument template.

Likewise, `cwd`, environment variables, input/output files, log paths, and temp directories need clear policies. If invoking by short name, control `PATH` to avoid executing a binary in an untrusted directory; absolute paths reduce program-lookup risks.

### Step 3 — Pass Each Value as a Separate Argument

Use an `argv` array. Never concatenate arguments with spaces or add manual quotes assuming the resulting string will be parsed by a shell as intended. Clearly separate server-defined fixed arguments from client-supplied data arguments.

If pipelines are needed, consider stream/pipe APIs between directly spawned subprocesses or purpose-built libraries; never revert to a shell string containing untrusted data just to use `|`, `>`, or `&&`.

### Step 4 — Constrain the Syntax of the *Target Program Itself*

Programs can interpret `-v`, `--recursive`, `--output=...`, or positional arguments as options. Use an **allowlist** for enum-style options, validate types/lengths/formats, and—when the tool supports it—place `--` before filenames or positional values starting with `-`.

With `grep`, `-e <pattern>` explicitly marks the next argument as the pattern; `-F` specifies literal matching; `--` ends option parsing per compatible tools' rules. **Not every CLI supports `--`**; consult the specific command's contract. Never allow clients to supply an entire argument array or append arbitrary options.

### Step 5 — Reduce Privileges and Limit Resources

Run the process under a least-privilege account; restrict filesystem and network access as needed, set controlled `cwd` and `env`, close or manage `stdin`, enforce timeouts, cap output/buffers, and rate-limit concurrency and parallel process counts. Long-running tasks need cancellation policies and proper child-process cleanup.

Timeouts or `maxBuffer` only mitigate resource abuse; they **do not** protect against an overly privileged program. For tools accepting scripts or macros, even a single isolated argument can lead to code execution inside the program.

### Step 6 — Handle Errors Safely

Distinguish validation errors, business exit codes, timeouts, and system failures. Never return raw `stderr`, internal paths, environment variables, secrets, or sensitive command lines to clients. Emit structured logs with error category and request ID; redact secrets, sensitive user data, and control characters in input to prevent log injection.

## 5. Node.js Example: Searching Data with `execFile` and Fixed Arguments

Suppose an API searches a literal string in a **server-managed** catalog file. Clients may only enter a keyword—not pick the program, filename, options, or directory. The deployment environment is assumed to be Linux with `/usr/bin/grep` available.

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { z } from "zod";

const execFileAsync = promisify(execFile);
const GREP_BINARY = "/usr/bin/grep";
const CATALOG_FILE = "/srv/app/data/catalog.txt";

const searchTermSchema = z.string()
  .trim()
  .min(1)
  .max(64)
  .refine(
    (text) => !/[\x00\r\n]/u.test(text),
    "Term must not contain NUL or line breaks",
  );

export async function searchCatalog(rawTerm: unknown): Promise<string> {
  const term = searchTermSchema.parse(rawTerm);

  try {
    const { stdout } = await execFileAsync(
      GREP_BINARY,
      [
        "-F",            // Match literal instead of regex
        "-n",            // Include line numbers
        "-e", term,      // Term is the value for -e, even if starting with '-'
        "--", CATALOG_FILE, // Fixed file; '--' ends the option list
      ],
      {
        cwd: "/srv/app",
        env: { PATH: "/usr/bin:/bin", LC_ALL: "C" },
        timeout: 2000,
        maxBuffer: 512 * 1024,
        windowsHide: true,
      },
    );
    return stdout;
  } catch (error) {
    // For grep: exit code 1 means no matching lines were found.
    if (typeof error === "object" &&
        error !== null &&
        "code" in error &&
        error.code === 1) {
      return "";
    }
    throw error; // Outer handler maps system errors safely.
  }
}
```

In the HTTP handler, validate the request schema, invoke `searchCatalog` with a parsed request field, and map validation errors to `400` or `422` per contract. Errors like `ENOENT`, permission denied, timeouts, or output buffer overflows should be logged appropriately and mapped to safe API errors rather than returning raw exceptions to the client.

**Why does this example reduce command injection risk?**

1. `GREP_BINARY` and `CATALOG_FILE` are server-controlled configuration. Callers can only vary `term`.
2. `execFile` invokes the binary directly without starting a shell by default. `;`, `|`, `&&`, or `$(...)` inside `term` are not interpreted by a shell.
3. `-e` explicitly marks the next element as the pattern, so `term="-r"` does not become the `-r` option. `-F` removes regex semantics from the pattern; regex injection and shell injection are separate problems.
4. `--` before the file path protects against filenames starting with a dash per tool convention. Here the file path is fixed, yet the placement still demonstrates the option boundary.
5. Validation bounds string length and rejects `NUL`/newlines per business rules. If multiline search is needed, a different contract and limits apply; these checks **do not replace** safe argv usage.
6. `timeout` and `maxBuffer` help constrain resource risks. For large datasets or unbounded outputs, consider streaming with byte limits and explicit process termination.

**Do not treat this example as a complete production search engine.** File read permissions, result line caps, concurrency limits, response formatting, Unicode handling, and system-specific authorization logic must be designed separately. If CLI invocation is unnecessary, library- or database-based search is worth considering.

## 6. Python Example: `subprocess` with an Argument List

Python provides an equivalent mechanism. The example below fixes the executable, options, and source file; `check=False` lets us distinguish exit code `0` (matches found), `1` (no matches), and other error codes.

```python
import os
import subprocess

GREP_BINARY = "/usr/bin/grep"
CATALOG_FILE = "/srv/app/data/catalog.txt"

def search_catalog(raw_term: object) -> str:
    if not isinstance(raw_term, str):
        raise ValueError("Invalid term type")
    term = raw_term.strip()
    if not (1 <= len(term) <= 64) or any(c in term for c in ("\0", "\r", "\n")):
        raise ValueError("Invalid term")

    result = subprocess.run(
        [GREP_BINARY, "-F", "-n", "-e", term, "--", CATALOG_FILE],
        shell=False,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=2,
        check=False,
    )
    if result.returncode == 1:
        return ""
    if result.returncode != 0:
        raise RuntimeError("Search tool failed")
    return result.stdout
```

This Python example **does not bound output buffered in memory**: `subprocess.run(..., stdout=PIPE)` collects the entire output before returning. For large datasets or result volumes, use streaming with explicit size limits and cancellation, or switch to a direct search API. Never equate `timeout` with memory or output-size limits.

Similarly, `subprocess.run(["sh", "-c", userInput], shell=False)` still invokes a shell via `sh -c`, so command injection remains possible.

## 7. Vulnerabilities That Persist Even with Separated `argv`

### 7.1. Option / Argument Injection

Some CLIs treat arguments starting with `-` as options. For example, a command meant to process a user-supplied filename placed in an option-parsing position could allow `--output=...` to alter the destination file, or `--recursive` to expand scope.

The fix is to **never accept raw options from clients**, allowlist each supported choice, fix positional placements, and use `--` where supported. For options taking values, use explicit syntax per the tool's documentation (such as `-e` before `grep`'s pattern). Never apply `--` blindly to programs lacking that convention.

### 7.2. Argument Content Interpreted as a Program by the Tool

An argument passed to `python -c`, `node -e`, `bash -c`, `powershell -Command`, or a template interpreter can be evaluated as source code by **the tool itself**. Avoiding an external shell does not turn that argument into safe data. Avoid passing untrusted input to script-executing flags; use data APIs, parsers, and appropriate sandboxing policies if truly required.

### 7.3. Untrusted Paths and Filenames

Passing a path as a separate argument prevents shell token splitting, but does not prevent `../`, absolute paths, symlinks, directory overlap, or unauthorized reads/writes. Restrict base directories, verify canonical/real paths and actual permissions, and account for race conditions between checking and using when other actors can modify the filesystem.

Whenever possible, keep file ownership server-side; accept only resource IDs and map them to authorized paths. Never rely on client-supplied filenames for authorization.

### 7.4. Untrusted Environment Variables, Working Directory, and Executables

Some programs load configs, plugins, helper executables, or scripts from `PATH`, `HOME`, `cwd`, and environment variables. Even safe `argv` can be compromised if the executable is replaced, the working directory is attacker-writable, or the tool loads unexpected plugins/configs.

Manage trusted binaries and dependencies, minimal environments, fixed working directories, and proper OS permissions. Inside containers, use read-only filesystems and restricted privilege profiles when appropriate.

### 7.5. Windows and Self-Shelling Wrappers

Some Windows workflows run `.bat`/`.cmd` files, invoke `cmd.exe /c`, or go through PowerShell. Once a command string hits a command interpreter, interpreter quoting and escaping rules return. Prefer calling trusted executables directly, purpose-built libraries, or task APIs; test on the actual target OS instead of extrapolating behavior from Linux.

## 8. Combining with Other Injection Defenses

| Context | Is Separating Arguments Enough? | Additional Defenses |
| --- | --- | --- |
| **OS command injection** via shell string | Removing the shell from the execution path is usually the core step. | Fix executable, validate arguments, restrict privileges, timeout/output/rate limits. |
| **Argument/option injection** into CLI | Not enough: target program still parses `argv`. | Allowlist options, fix positional slots, use `--` or value-taking flags per docs. |
| **SQL/NoSQL injection** | Not directly applicable. | Prepared statements for SQL values, NoSQL type/filter checks, structural allowlists. |
| **LDAP/XPath injection** | Not directly applicable. | Safe APIs or context-specific escaping, structural validation. |
| **Templates / XSS** | Not directly applicable. | Never render input as template code; context-aware output encoding for HTML/attribute/URL/JS. |
| **Prompt injection** | Argument-separated subprocesses do not address malicious directives in LLM text. | Separate data from authoritative instructions, constrain tools, verify actions. |

In real systems, a single request may cross multiple sinks. For instance, a filename goes into a converter, the result is saved to a database, and then displayed on an admin page. Re-verify safety at each boundary; using `execFile` safely does not make its output safe to concatenate into SQL or inject into HTML.

## 9. Security Test Matrix for Command APIs

Test in controlled environments using test data files and trusted executables. Suspicious strings in the table are **test inputs** meant to confirm no extra commands execute, no privileges expand, and execution structure stays intact.

| Test Case | Input / State | Expectation |
| --- | --- | --- |
| Normal keyword | `term="book"` | Tool searches only literal `book` in the chosen file. |
| With whitespace | `term="blue book"` | Value stays **one argument**, not split into two tokens. |
| Semicolon | `term="a; echo X"` | `;` is search data; no second `echo` command runs. |
| Shell operators | `term="x && y"` or `term="x | y"` | Forms no shell control chain or pipeline. |
| Command substitution | `term="$(echo X)"` | No nested command executes. |
| Dash-prefixed string | `term="-r"` | Passed as pattern via `-e`, does not alter options. |
| Regex characters | `term=".*"` | With `grep -F`, treated as literal string rather than regex. |
| Newline / NUL | String containing `\n`, `\r`, or `\0` | Rejected per the example schema contract. |
| Oversized input | Over 64 UTF-16 code units in Zod example | Rejected before spawning subprocess. |
| Client sends program name | Extra `command`/`binary` field | Does not affect executable selection; request schema should reject undeclared fields. |
| Client sends arbitrary options | `--output=...` in unsupported field | Rejected or treated strictly as positional data; grants no file write capability. |
| Out-of-scope file | ID pointing to another user's file | Blocked by server-side authorization / resource limits. |
| No matches | `grep` exits with code 1 | Returns empty result per contract without leaking `stderr`. |
| Timeout or large output | Process hangs or exceeds `maxBuffer` | Process terminated / error handled per policy without exposing stack traces or secrets. |
| Cross-OS differences | Linux vs. Windows spawn behavior | Verify binary and platform policy; never silently enable shell. |

Beyond HTTP status codes, verify the actual **executable name, `argv` list, `shell` flag, file permissions, exit code, resource consumption, and side effects**. You can substitute a *fake executable* in unit/integration tests to record received arguments without running attack payloads on shared machines.

## 10. Common Mistakes

- **"We quoted input, so it's safe."** Manual quoting depends on shell and platform and breaks easily under escaping/encoding differences or transformations in other layers.
- **"`spawn` is always safe."** `spawn` with `shell: true` or directly invoking `sh -c` still routes input through a shell.
- **"Separating `argv` stops all injection."** CLIs still have option injection, template expressions, script interpreters, and unsafe path handling.
- **"`--` works for every tool."** It is a convention supported by many CLIs, not a universal guarantee; check each program's documentation.
- **"Using an absolute path is enough."** Even with a fixed binary, `cwd`, env, configs, helpers, file permissions, or directories can remain untrusted.
- **"Input validation removes the need for sandboxing/privileges."** A library or tool bug can still have severe impact if the subprocess holds excessive privileges.
- **"`timeout` limits all resources."** Timeouts do not replace memory, output, file descriptor, process count, or concurrency limits.
- **"Running via `bash -c` with separate arguments is safe."** If a user-controlled string is inside the command string passed to `-c`, the shell still interprets it.
- **"All subprocess errors should return raw `stderr`."** `stderr` can leak paths, internal details, or sensitive data; map errors and log selectively.
- **"Protecting the command once protects the whole pipeline."** Output returned from tools must still be handled safely when passed to databases, HTML, templates, or LLMs.

## 11. Implementation Checklist

Before shipping a feature that invokes an OS program, verify:

1. Can a library or system API replace the subprocess? If a subprocess is still needed, is the executable fixed server-side?
2. Does the API accept **file + argv** without invoking a shell? Are there any wrappers, `.bat`/`.cmd` scripts, or `-c` flags inadvertently feeding input back into a command interpreter?
3. Can clients control options, directories, output files, binary paths, env, or `cwd`? If so, what allowlist/authorization enforces them?
4. Does each argument have an explicit schema, length limit, type rule, enum, and handling for `-`-prefixed values?
5. Does the target program interpret arguments as scripts, regexes, templates, URLs, or paths? Do those data types have dedicated policies?
6. Does the process run under a least-privilege identity with restricted filesystem/network access and trusted binaries?
7. Are timeouts, stdout/stderr limits, concurrency caps, input sizes, and process cancellation policies in place?
8. Does the handler distinguish invalid input, empty results, and system errors while preventing stack trace/secret leaks?
9. Do tests cover whitespace, shell operators, `-`-prefixed options, unauthorized paths, and actual behavior on the target deployment OS?
10. Is all data before and after the subprocess protected contextually when flowing into SQL, NoSQL, HTML, LDAP/XPath, templates, or LLMs?

**Core principle:** When an OS tool must be executed, **fix the executable and pass data as separate arguments via a shell-free API**. Continue constraining how the target program parses arguments, process privileges, and execution resources. That ensures untrusted data is treated as **data** rather than command-control syntax.
