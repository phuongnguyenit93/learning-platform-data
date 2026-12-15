# Command Option Injection: When Data Becomes an OS Command Option

## 1. What Is Command Option Injection?

**Command option injection** is a form of **argument injection** that occurs when untrusted data—intended to be used as an ordinary argument (filename, search pattern, branch name, URL, etc.)—is interpreted by the **target program's command-line argument parser** as an *option*, *flag*, or behavior-controlling component. In this case, the data may still be passed intact as **a single argv element**: the bug does not necessarily lie in the shell, but in **the meaning of the argument to the invoked program**.

For example, an application uses a text search program to look inside a file. Users are allowed to enter a *search pattern*, not to choose search modes, output paths, or other options. If the target program receives a string starting with a dash like `-n` or `--help` in a position it parses as an option, execution behavior can deviate from intent.

The overarching principle of the *Injection Prevention* module is: **never let untrusted data become syntax or control authority**. For SQL, we use parameterized queries; for LDAP, we separate filter values from filter syntax; for shells, we avoid building command strings; and for **command option injection**, we must handle the boundary between **data arguments** and **each tool's option language**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **shell command injection** from **option injection** in the target program.
2. Explain why using separate `argv` or `shell=false` is necessary yet may **not be sufficient**.
3. Recognize leading `-`, `--option`, options taking values, pseudo-arguments, and multi-layer parsers in CLIs.
4. Use `--` properly when the tool supports it; prefer library APIs, flag allowlists, and validated data values.
5. Control file paths, executables, working directories, environment, privileges, and resource limits.
6. Design tests proving that data cannot alter command semantics or trigger unauthorized side effects.

## 2. Three Interpretation Layers That Are Easily Confused

A backend program spawning a process typically goes through these layers:

```mermaid
flowchart TD
    A["Input HTTP / queue / file / database"] --> B["Application selects executable, args, env"]
    B --> C{"Invoke shell?"}
    C -->|"Yes: sh -c, cmd /c..."| D["Shell parses operators, quotes, expansion"]
    C -->|"No: separate argv"| E["OS creates process with argv"]
    D --> E
    E --> F["CLI parses -x, --long-option, positional args"]
    F --> G["CLI processes file / network / data / subcommand"]
    G --> H["Actual effects under process privileges"]
```

**Layer 1 — Application:** decides the executable and where arguments originate. If the client can arbitrarily choose the executable, the application has already granted unintended authority even without a shell.

**Layer 2 — Shell (if present):** interprets characters such as `;`, `&&`, `|`, `$(...)`, redirection, or newlines according to the specific shell. Prevent shell injection by not placing untrusted input into a shell command string.

**Layer 3 — CLI option parser:** after the process is created, tools like `grep`, `git`, `tar`, or `curl` decide for themselves which argv elements are options, operands, filenames, patterns, or scripts. **A `;` may become mere data when passed as separate argv, yet the string `-n` can still be a valid option of the tool.**

Therefore:

> **Not using a shell ≠ every argument is pure data.**

An API can completely prevent shell tokenization while still letting input directly influence the option parser or another *sub-language* of the target program.

## 3. Easy-to-Follow Example: Searching in a File with grep

Suppose an endpoint only lets users search for a **literal** text string in a backend-approved file.

Python code using an argv array without a shell, yet still lacking control:

```python
import subprocess

def search_unsafe(pattern: str, approved_file: str):
    # No shell invoked, yet pattern can start with '-'.
    return subprocess.run(
        ["/usr/bin/grep", "-F", pattern, approved_file],
        shell=False,
        check=False,
        capture_output=True,
        text=True,
    )
```

Here `-F` is a flag chosen by the application, requesting a literal string search rather than interpreting the pattern as a regular expression. If `pattern` equals `hello`, the tool searches for `hello`. But when `pattern` equals `-n`, some option parsers may treat it as the **print line numbers** flag rather than the `-n` string to search for. Depending on the tool, version, and option parser, arguments starting with a dash may be processed as options even when appearing after an operand.

That is an example of altering semantics without running an extra shell command. For tools with options controlling output files, configurations, hook execution, or network access, the impact can be greater than merely adding line numbers.

### Fixing with an End-of-Options Boundary (When the CLI Supports It)

```python
import subprocess

def search_literal(pattern: str, approved_file: str) -> bool:
    # Preconditions: pattern is length-bounded and file is authorized.
    result = subprocess.run(
        ["/usr/bin/grep", "-F", "--", pattern, approved_file],
        shell=False,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
    if result.returncode == 0:
        return True         # At least one match found.
    if result.returncode == 1:
        return False        # grep: no matches.
    raise RuntimeError("SEARCH_TOOL_FAILED")
```

In `grep` supporting this convention, `--` signals the **end of options**. Subsequent arguments are interpreted as operands, so the string `-n` is not turned into an option. `-F` ensures `pattern` content does not become a regex; these two layers address **two separate contexts**. `approved_file` must be a valid, authorized, backend-determined file; a value of `-` in some CLIs still means "stdin" even after `--`.

**Do not copy `--` mechanically.** Every tool must be checked against its documentation/version: not every CLI supports an end-of-options marker, and the placement of `--` can be affected by subcommands or tool-specific syntax. Some tools use `-` for stdin/stdout or strings starting with `@` for response/config files; `--` does not necessarily disable those semantics.

## 4. How Do Shell Injection and Command Option Injection Differ?

| Attribute | Shell command injection | Command option injection |
| --- | --- | --- |
| Point where data becomes syntax | Shell interpreter | Executable's options/arguments parser |
| Input example | `example.org; echo TEST` | `-n`, `--help` in a position meant to be data |
| Is an intermediate shell required? | Usually yes | **No** |
| Does `shell=false` + separate argv solve it? | Usually prevents the shell injection layer | **Insufficient** if argv still carries option meaning |
| Primary defense mechanism | Do not concatenate input into shell source | Choose fixed flags, end options if supported, validate operand meaning |
| Remaining risks | CLI parser, paths, network, privileges | Paths, file pseudo-operands, internal tool scripts/DSLs, privileges |

Node.js example:

```js
import { exec, execFile } from "node:child_process";

// BUG 1: shell command injection from concatenating input into shell source.
exec("grep " + untrustedPattern + " /srv/data/report.txt", callback);

// BUG 2: no shell, yet a pattern starting with '-' can still
// be interpreted by the CLI as an option without proper separation.
execFile(
  "/usr/bin/grep",
  ["-F", untrustedPattern, "/srv/data/report.txt"],
  callback
);

// PROPER DESIGN: fixed command/flags, '--' present, authorized file.
execFile(
  "/usr/bin/grep",
  ["-F", "--", validatedLiteralPattern, authorizedFile],
  { shell: false, timeout: 3000, maxBuffer: 64 * 1024 },
  callback
);
```

`callback`, `validatedLiteralPattern`, and `authorizedFile` are assumed to be provided by the calling code; the example focuses on mechanism differences rather than a complete endpoint. When capturing `grep` results, distinguish exit code 1 (no match) from error exit codes; avoid returning the full command, internal paths, or stderr to the client.

## 5. How CLIs Parse Options

Command-line tools commonly distinguish:

| argv type | Conceptual example | What to check |
| --- | --- | --- |
| Short option | `-n` | Could it be interpreted as a flag unintentionally supplied by the user? |
| Bundled short options | `-abc` | Each character may be a flag depending on the tool |
| Long option | `--output` | Could it alter the output target or behavior |
| Long option with value | `--output=report.txt` | Both the option and value reside in one argv element |
| Option taking next argument as value | `--output` then `report.txt` | An uncontrolled argument can become the option value |
| End-of-options | `--` | Only carries this meaning if the tool/subcommand supports it |
| Pseudo-operand | `-` | Many tools treat it as stdin/stdout, not a filename |
| Response/config file | `@file` or similar syntax | An argument can tell the tool to read configuration |
| Subcommand | `tool export` / `tool delete` | Subcommands are usually part of program structure |
| Expression/DSL | Regex, template, query, option expression | Arguments can still be parsed by another language |

**There is no single standard across all CLIs.** Many tools follow POSIX or GNU `getopt` conventions, yet others have custom parsers, reorder options, accept options after operands, or have multiple parser levels. When using `git`, for instance, `git` itself and the selected subcommand may have different option sets; the end-of-options boundary must be placed at the right parser and target object.

### Option Parsing Example and Defensive Reasoning

Suppose a program has syntax `tool [FLAGS] INPUT`. The application wants users to pick only `INPUT`, yet invokes:

```text
tool --mode=read <untrusted-input>
```

If `<untrusted-input>` equals `--mode=write` and the program still accepts options in that position, the task can switch from reading to writing. Even though `--mode=write` is sent intact as a single argv element, **it no longer plays the role of data**.

Prevention is not checking whether the string contains a semicolon. You must control the **invocation structure**, allow only application-defined flags, and place operands in a region the parser does not interpret as options. If the tool lacks a safe way to distinguish them, consider another library/API or strictly constrain the valid value domain.

## 6. Defense Priority Order: Don't Turn Business Logic into an "Arbitrary CLI"

Suppose an application lets users choose operations to compress files, read metadata, search, or export reports. A good API should accept **business intent** and typed parameters, not a `commandLine` or arbitrary argv array passed straight to the OS:

```json
{
  "task": "find_text",
  "fileId": "af0c5e59-9244-40ea-9b9a-e7fb420a631d",
  "pattern": "-n",
  "caseSensitive": false
}
```

The backend validates `task`, permissions on `fileId`, `pattern` length, and search type. It **selects on its own** the tool, options, and file path; `caseSensitive=false` simply maps to an approved flag. The user has no ability to set `--output` or another flag unless included in the contract.

Priority order:

1. **Task-specific library APIs:** manipulating files, literal string search, hashing, HTTP calls, image processing, and file compression with structured APIs typically bypass command-line parsers altogether.
2. **Fixed executable and subcommand:** the application chooses the exact program/action and never lets clients send executables or command fragments.
3. **Enum-based option allowlist:** each business choice maps to developer-owned flags.
4. **Options/operands boundary:** use `--` or equivalent separation syntax **verified** for the specific program and subcommand.
5. **Validated data arguments:** types, sizes, content, paths, ownership, and tool-specific semantics.
6. **Least privilege and resource limits:** do not grant broad privileges to workers; restrict filesystem, network, secrets, time, output, and process count.

Be clear: **input allowlisting does not replace the argv/options boundary**; conversely, `--` does not replace authorization or data validation. Good defense combines the layers the feature actually needs.

## 7. Allowlisting: Translating Business Requests into Code-Controlled Flags

Consider a text search task letting users choose **case sensitivity** and **maximum returned lines**. Do not accept raw flags `-i`, `--regexp`, or `--file` from users. The backend uses booleans and bounded integers:

```ts
import { z } from "zod";

const SearchRequest = z.object({
  fileId: z.string().uuid(),
  pattern: z.string().min(1).max(200),
  ignoreCase: z.boolean(),
}).strict();

function buildGrepArgs(
  req: z.infer<typeof SearchRequest>,
  authorizedAbsolutePath: string
): string[] {
  const flags = ["-F"]; // Literal search: do not parse pattern as regex.
  if (req.ignoreCase) {
    flags.push("-i"); // Can only select a code-defined option.
  }
  return [...flags, "--", req.pattern, authorizedAbsolutePath];
}
```

**Analysis of each data source:**

- `ignoreCase` is a boolean; it does not become an arbitrary string in argv and only toggles `-i`.
- `pattern` is data that may contain `-n`, spaces, shell characters, or regex characters. Combining `-F` and `--` preserves the intent of **literal string search** in an operand.
- `authorizedAbsolutePath` must be looked up by the backend from `fileId` after authorization checks, not taken from a `path` field in the request.
- `SearchRequest.strict()` rejects unknown fields so the contract does not silently open up client-declared `flags` or `outputPath`.
- `-F`/`-i`/`--` and element order are a **fixed structure from source code**. If switching to another tool, all assumptions must be re-reviewed.

Note that search data, even when passed literally, can still cause **high processing cost** if the file is huge; file size, timeout, request rate, and output limits are required. `grep` generally scans input linearly for literal matching, yet workload, encoding, and filesystem still affect performance.

### When Different Enum Actions Have Different Privileges

Suppose the product lets users select `preview`, `export`, or `delete`. Do not lump everything into a generic CLI-calling function, check that each action is a "valid enum", and conclude it is safe. `delete` has different effects than `preview`; authorization must be checked **per action and per resource**. Separate executors and credentials by function when privilege levels differ.

```ts
type JobAction = "preview" | "export";

function optionsForAction(action: JobAction): string[] {
  switch (action) {
    case "preview":
      return ["--mode", "preview"];
    case "export":
      return ["--mode", "export"];
  }
}
```

This snippet merely illustrates mapping an enum to literal flags, and does not imply every tool supports `--mode`. For real tools, syntax must be checked against documentation/version and tested per enabled branch.

## 8. Passing Separate Arguments in Node.js, Python, and Java

### 8.1. Node.js: Do Not Accept Raw Commands or Raw Args from Requests

```ts
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function containsLiteral(
  validatedPattern: string,
  authorizedAbsolutePath: string
): Promise<boolean> {
  try {
    await execFileAsync(
      "/usr/bin/grep",
      ["-F", "-q", "--", validatedPattern, authorizedAbsolutePath],
      {
        shell: false,
        timeout: 3000,
        maxBuffer: 64 * 1024,
        encoding: "utf8",
      }
    );
    return true;
  } catch (error) {
    // grep: 0 = match found, 1 = no match, other values = error.
    // Do not expose full error.command/stdout/stderr in public responses/logs.
    const code = (error as { code?: number }).code;
    if (code === 1) return false;
    throw new Error("SEARCH_TOOL_FAILED");
  }
}
```

Here `-q` is chosen by code to care only whether there is a match and not print matching lines; this helps reduce output buffer risk. On abort/timeout, verify whether the process and its subprocesses are actually terminated; this API illustrates invoking a simple executable, not complex job management. `maxBuffer` is not a sandbox and does not control child process memory.

`execFile` normally avoids a shell on Unix-like systems when `shell: false`, yet platforms/executable types such as Windows scripts have differences; do not enable `shell: true` to "fix running a script". If the tool does not support `--`, design specifically for it rather than assuming the pattern above applies.

### 8.2. Python: Use an argv List and Check Exit Codes

```python
import subprocess
from pathlib import Path

def contains_literal(pattern: str, authorized_file: Path) -> bool:
    # Pre-call: pattern is size-bounded; file is authorized.
    # Example applies to GNU/BSD grep supporting '--'.
    completed = subprocess.run(
        ["/usr/bin/grep", "-F", "-q", "--", pattern, str(authorized_file)],
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
        timeout=3,
    )
    if completed.returncode == 0:
        return True
    if completed.returncode == 1:
        return False
    raise RuntimeError("SEARCH_TOOL_FAILED")
```

Input starting with a dash is no longer an option to `grep` when `--` is supported and placed properly. However, the string `-` in a file position can still mean "read stdin", so **never use raw filenames from users**, obtain absolute paths managed by the backend, and disable stdin when unneeded.

### 8.3. Java: ProcessBuilder Does Not Automatically Verify Option Safety

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

boolean containsLiteral(
    String validatedPattern,
    String authorizedAbsolutePath
) throws IOException, InterruptedException {
    ProcessBuilder builder = new ProcessBuilder(List.of(
        "/usr/bin/grep", "-F", "-q", "--",
        validatedPattern, authorizedAbsolutePath
    ));
    builder.redirectInput(ProcessBuilder.Redirect.PIPE);
    builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
    builder.redirectError(ProcessBuilder.Redirect.DISCARD);

    Process process = builder.start();
    try {
        process.getOutputStream().close(); // Close stdin, avoid waiting for input.
        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IOException("PROCESS_TIMEOUT");
        }
        int exit = process.exitValue();
        if (exit == 0) return true;
        if (exit == 1) return false;
        throw new IOException("SEARCH_TOOL_FAILED");
    } finally {
        if (process.isAlive()) process.destroyForcibly();
    }
}
```

The Java example uses an explicit argv list and discards stdout/stderr so pipes do not block. When output must be read, you must **consume streams concurrently with the process**, bound bytes, and handle timeouts. For complex processes, also consider the process tree, resource release, exception branches, and platform-specific semantics.

### Quick Comparison of Three Languages

| Review question | Node.js | Python | Java |
| --- | --- | --- | --- |
| Direct process API | `execFile` / `spawn` | `subprocess.run` with argv list | `ProcessBuilder` |
| Avoid shell invocation | `shell: false` | `shell=False` | Do not wrap with `sh -c` / `cmd /c` |
| Choose executable | Backend-owned literal path | Backend-owned literal path | Backend-owned literal path |
| Prevent option injection | `--` when tool supports it, flag allowlist | Same | Same |
| Time/output limits | Timeout, maxBuffer, or stream handling | Timeout, capped output streaming | `waitFor(timeout)`, stream bounds |
| Permission/file checks | Service/backend + OS | Service/backend + OS | Service/backend + OS |

**Warning:** Using the right process API does not by itself prove an endpoint is safe if the child tool still interprets argv as code/queries, holds overly broad privileges, or requests are permitted to specify out-of-scope keys, files, or URLs.

## 9. What Does `--` Help With, and When Is It Insufficient?

A common convention in many Unix CLIs is using `--` to tell the **option parser** that subsequent argv elements are **operands**. However, this is not a globally enforced OS symbol; each program or subcommand must support it itself.

### Cases Where `--` Fits

If `grep` receives `grep -F -- PATTERN FILE`, `--` prevents a `PATTERN` starting with `-` from being treated as a flag. `PATTERN` still carries tool-specific meaning to `grep`, yet `-F` makes it a literal pattern instead of a regular expression.

If `git` has a command supporting `... -- PATHS` syntax, `--` can separate revision/option references from **pathspecs**. Still, repository access permissions and user-selected revision names must be checked separately. Never let a client supply `gitArgs` to invoke arbitrary subcommands.

### Important Limitations

1. **Not every CLI supports `--`.** A tool with a custom parser may treat that token as a filename or an invalid option.
2. **A single CLI can have multiple parsers.** Main program options, subcommands, and internal expression strings may have different rules; placing `--` in the wrong parser has no effect.
3. **Does not disable every pseudo-operand.** A single `-` argument can still mean stdin/stdout; a filename `@something` can trigger response-file reading in some tools.
4. **Does not protect data inside DSLs.** An argument that is already an operand can still be parsed as regex, search syntax, Lua script, template, JSONPath, or URL.
5. **Does not check permissions.** A properly passed path or URL may still lie outside permitted directories, tenants, or hosts.
6. **Does not undo effects of fixed yet dangerous options.** If the developer enables an overly broad flag like running hooks, executing configs, or overwriting files, `--` does not revoke that capability.

When a tool lacks reliable option/operand separation syntax, alternatives may include **library APIs**, passing data via **stdin or controlled internal files** (if supported by the tool), applying **narrow value domains** for data, or switching execution tools. Never invent a "flag quoting" mechanism not supported by the parser.

### `./` Prefix and Filenames Starting with a Dash

With some Unix CLIs, when the **file resides in a controlled working directory**, the string `./-report.txt` can be interpreted as a relative path not starting with `-`, unlike `-report.txt`. Yet this is merely a technique to alter **path representation**, not an authorization check or a general solution for all filenames. `../...` paths, symlinks, pseudo-files, special option parsers, or files outside the workspace must still be handled under filesystem policy.

Prefer **backend-determined absolute paths** or file handles/library APIs rather than taking raw filename strings from requests. Then verify the executable supports `--` and that its placement actually takes effect.

## 10. Risk Patterns by Tool Category

### 10.1. Search Tools: grep, ripgrep, and Regular Expressions

With `grep`, a pattern `-n` can be mistaken for an option without separation. Even when option injection is blocked, if the application uses regex mode, `*`, `[]`, or other regex operators can change search meaning. This is **regex/DSL interpretation**, distinct from option injection.

If the product only supports literal string search, select literal mode such as `grep -F` and separate options with `--`. If the product offers regex as a feature, evaluate expression complexity, input/file size, deadlines, and engine-appropriate ReDoS mitigation techniques.

### 10.2. Source Control Tools: Git

A backend may use Git to view file history, fetch metadata, or process branches. If users are only allowed to choose a **filename**, yet code puts that string into an argument set Git can interpret as an **option, revision, subcommand, or configuration**, queries may behave unexpectedly.

Design must:

- Select **fixed subcommands and flags**; never let clients pass arbitrary `git subcommand` or `git -c ...`.
- For pathnames, use option/revision/path separation matching the subcommand's syntax, such as `--` where supported.
- If revisions are needed, explicitly define allowed revision/commit forms and repository permissions; `--` for pathnames does not validate revisions automatically.
- Use service-owned repository paths and restrict hooks, credential helpers, network, and filesystem access.
- Do not run untrusted pull request code or scripts with production credentials merely because a Git API succeeded.

### 10.3. Archive Creation/Extraction Tools: tar and Similar Utilities

An application passing filenames into an archive tool's argv can inadvertently turn **filenames starting with `-`** into flags. Data may come from uploads, file lists, or shell wildcard expansion; in the latter case, the developer does not directly concatenate user strings into commands, yet **glob results can contain filenames created by others**.

Defenses include: avoiding arbitrary shell globs, building controlled file lists, separating options/operands per tool syntax, restricting directories, processed file types, and size. When **extracting**, you must also prevent path traversal, symlinks, and archive bombs in **archive contents**: `--` on the command line does not fix those vulnerabilities.

### 10.4. CLI HTTP Clients: curl

A product letting users only pick a URL does not mean they are permitted to choose `curl` flags, config files, proxies, or outputs. If a URL is placed where the CLI can interpret it as an option, an input string can alter how requests are constructed.

Even when `curl` receives the URL as **a valid operand**, there is **SSRF** risk: URLs pointing to internal hosts, metadata IPs, uncontrolled redirects, or non-business protocols. Therefore, use a library HTTP client with policies for scheme, host, port, DNS/IP, redirects, timeouts, response size, and egress. Never let clients pass a raw `curl` options array to the backend.

### 10.5. Media Converters and Build Tools

Image, video, document, or build tools often have **options accepting expressions** (e.g., filter graphs, output templates, input formats, script paths). Even if argv is safe from the shell, passing user-submitted expressions can cause the tool to perform out-of-scope operations, use files/network, or consume excessive resources.

Select **processing templates and flags from an allowlist**, validate format, resolution, duration, read/write locations, output count, and resource limits; do not turn parameters like `filter` or `postProcessCommand` into "free text" executed inside the tool if the feature does not require code execution.

## 11. Multi-Layer Parsers: A Valid Option Can Still Open Another Language

Suppose an application invokes a tool with a code-fixed **`--expression`** flag and allows the user to input the flag's value. The CLI parser's structure is unchanged, yet the target program may treat that value as **an expression language** and execute it with unintended semantics.

```text
Backend picks fixed option: --expression
  + external input goes into the option's VALUE
    → CLI parser preserves option/value boundary
    → expression parser reads value as DSL syntax
    → Injection can arise at the expression parser layer
```

This is why you cannot say "passing proper argv makes it safe". Each **subsequent interpreter** needs its own policy:

| Argument passed to tool | May be interpreted as | Context-appropriate defense |
| --- | --- | --- |
| Text search | Regex | Literal mode or regex policy/timeout |
| Filter expression | Query DSL | Parameter API / query builder / structural allowlist |
| Template | Template source | Fixed template, data escaping, sandbox if required |
| Source/script | Shell/Lua/Python code | Prevent input from becoming code; structured API |
| URL | Scheme/host/path/redirect | URL parser, SSRF policy, egress |
| Filename | Path, glob, pseudo-file | Resolve and authorize filesystem, check option parser |
| Output format | Tool-understood template/extension | Format enum, server-controlled output path |

Even a filename once written safely to a database can become **second-order option injection** when a worker later reads back the filename/branch and puts it into argv without validation. Being "already stored in the DB" does not change data trustworthiness when reaching a new parser.

## 12. CWD, PATH, Environment, and Filesystem Are Also Part of the Decision

**Command option injection often intersects with path traversal, executable hijacking, and privilege abuse**, though these bugs are not synonymous. When an application launches a CLI, evaluate the full process context:

| Surface | Risk | Control |
| --- | --- | --- |
| Executable path | Process picks wrong program via `PATH` | Specify absolute executable and protect binary |
| Working directory | Relative paths point elsewhere | Fixed `cwd`, isolated workspace, and authorize paths |
| Environment | Tool automatically reads proxy, plugin, config, credentials, or behavior-controlling vars | Minimal environment from trusted config |
| File path | `../`, symlinks, hardlinks, or cross-tenant files | Use internal file IDs only, verify root/ownership; consider race-safe file opening |
| Special filenames | `-`, `@file`, stdin, response files | Check specific parser, not just `-` prefix |
| Output path | Overwriting files or writing data to arbitrary destinations | Dedicated output directory, server-chosen names, least privilege |
| Network | Out-of-policy URLs/proxies/remote destinations | Egress, allowlists, SSRF validation |
| Process privileges | Overly broad credentials/mounts/capabilities | Low-privilege account, sandbox, and resource limits |

Do not merely call `Path.resolve()` and assume every path is completely safe. If an attacker can swap a symlink between check time and when the tool opens the file, a **TOCTOU race** can occur. For sensitive tasks, design to restrict write permissions on the directory tree, use file descriptors/safe file-opening APIs when supported, and/or run the tool in a sandbox that can only see permitted files.

For files created from uploads, assign a **server-issued ID**, keep the original name only as metadata, place files in a staging area, and restrict the CLI to access only that area. Users should not supply arbitrary server paths or flags selecting write locations.

## 13. Least Privilege: Limiting Damage If Option Injection Still Occurs

A process without a shell still has file access, network connections, environment reads, and child process creation within its granted scope. If an unintended option alters tool behavior, **practical privilege limits** can prevent or reduce impact.

### Per-Task Privilege Separation

| Component | Reasonable privileges | Broad privileges to avoid |
| --- | --- | --- |
| File content search worker | Read only selected files in staging area | Reading entire filesystem, secrets, other tenants' directories |
| Report export worker | Read approved report data, write one output area | Overwriting configs, secrets, system files |
| Image processing worker | Read input file and write sandbox output only | Root, host mount rights, all cloud buckets |
| Git-running service | Read authorized repositories and needed refs only | Credentials allowing arbitrary push/repo deletion |
| HTTP downloader | Network to permitted hosts/protocols | Connections to whole internal network, metadata endpoints |
| External content pipeline | Run on restricted runtime/credentials | Production tokens, publish rights, unneeded secret access |

**Defense layers to combine:**

- Run CLIs under dedicated non-root/non-administrator accounts; never auto-retry with `sudo` or admin credentials on permission denied.
- Mount filesystems read-only where possible; write only to dedicated workspaces/outputs; do not mount secrets or the Docker socket if the task does not need them.
- Restrict network egress, execution duration, CPU, memory, disk, process count, and input/output sizes.
- Limit the worker's cloud/DB/storage permissions. If the program can read a token injected into the process, treat that token as at risk of exposure if the process is compromised.
- Separate runtimes for external file processing from high-privilege admin/deploy tasks.

Least privilege does not prove *the absence of option injection*. An account with read-only access to report files can still be abused to read another tenant's data if the backend fails to enforce per-resource authorization. **Process privileges and caller business permissions are two distinct layers.**

## 14. Testing: Must Observe Behavior, Not Just Check Input Strings

A test showing `; echo TEST` fails to execute under `shell=false` only proves **one shell parser path** was avoided. It does not test data starting with `-`, options taking values, special pathnames, or DSLs inside arguments. The test suite should have three layers:

1. **argv construction unit tests:** executable and flags come from source code; input goes only into data positions; no extra splitting/joining of arguments.
2. **Integration tests with the real CLI in an isolated environment:** verify `--`, tool version, exit codes, and special behaviors like `-` or response files.
3. **Authorization and sandbox tests:** verify files outside scope cannot be read/written, network access is blocked, or unauthorized actions cannot be enabled even with well-formed data.

### Minimum Test Matrix

| Input / scenario | What to verify | Expected result |
| --- | --- | --- |
| Pattern `hello` | Normal path | Literal search succeeds, no stray options |
| Pattern `-n` | Short option injection | Treated as pattern, does not enable line numbering |
| Pattern `--help` | Long option injection | Does not switch to help mode |
| Pattern `--output=result.txt` | Option with value | Does not create unintended output file |
| Pattern with spaces/quotes | argv separation | Remains **one** data argument |
| Pattern with `;`, `\|`, or `$(...)` | Shell injection | Does not execute extra commands |
| Pattern with `*`, `[]` | DSL/regex semantics | Searches literally if contract requires literal |
| Empty pattern | Validation | Rejected if contract does not support empty strings |
| Oversized pattern | Quota | Rejected before starting process |
| Filename `-file.txt` | Filename as flag | Not interpreted as an option |
| Filename `-` | Stdin pseudo-operand | Not accepted as an arbitrary user file |
| Filename with `../` | Path traversal | Cannot escape permitted area |
| Filename swapped to symlink | Race/authorization | Does not read files outside sandbox |
| Out-of-enum action/flag | Business contract | Rejected, no free-form argv added |
| User A requests B's file | Object authorization | Denied before process creation |
| Tool timeout, huge output | Resource exhaustion | Terminates safely, does not hang job indefinitely |
| Tool error/non-zero exit | Error handling | Not treated as success, does not return raw stderr |
| Data loaded from queue/DB | Second-order option injection | Still validated where argv is built |
| Tool does not support `--` | Wrong tool assumption | Test detects it, change design instead of dropping delimiter |
| Tool has another DSL | Downstream parser | Expression processed strictly per contract |

### Unit Test for argv Structure

The following illustrates testing **invocation structure** without executing any tool:

```ts
import assert from "node:assert/strict";

type Invocation = {
  executable: string;
  args: string[];
};

function buildLiteralSearchInvocation(
  untrustedPattern: string,
  authorizedFile: string
): Invocation {
  if (untrustedPattern.length < 1 || untrustedPattern.length > 200) {
    throw new Error("INVALID_PATTERN");
  }
  return {
    executable: "/usr/bin/grep",
    args: ["-F", "-q", "--", untrustedPattern, authorizedFile],
  };
}

const pattern = "--help";
const invocation = buildLiteralSearchInvocation(
  pattern,
  "/srv/app/tenant-a/sample.txt"
);

assert.equal(invocation.executable, "/usr/bin/grep");
assert.deepEqual(invocation.args, [
  "-F",
  "-q",
  "--",
  "--help",
  "/srv/app/tenant-a/sample.txt",
]);
assert.equal(invocation.args.length, 5);
```

The test above proves the code **does not inject another raw option** into argv and **does not split `--help` into multiple pieces**. It does not yet prove `authorizedFile` truly belongs to the caller, that the process runner uses the exact invocation, that the tool interprets `--` as expected, or that a sandbox exists. Corresponding tests are needed at the service and OS levels.

### Negative Test Suite Must Catch Before Side Effects

When a request contains an out-of-contract flag or unauthorized file, merely checking that HTTP returns `400`/`403` **is not enough** if the handler already called the CLI before reporting an error. Tests should confirm the process runner **was not invoked**, produced no output, created/deleted no files, and sent no out-of-scope requests. For async workflows, test both the queue job and downstream worker.

Filenames or labels written from requests in a previous run must be re-tested in **subsequent usage paths**. Storing a string via prepared SQL does not ensure a worker handles it safely when building argv: that is a form of *second-order argument injection*.

## 15. Error Handling, Logging, and Monitoring Without Creating New Leaks

Command-line tools use exit codes/stderr with tool-specific meanings; know the executable's contract before classifying errors. With `grep`, exit code 0 indicates matches found, 1 typically indicates no match, and other values indicate errors. Another tool may define exit codes completely differently; do not map every non-zero code to "no data".

| Scenario | Appropriate behavior |
| --- | --- |
| Wrong data type, over limit, or out-of-allowlist option | Reject before spawning |
| Missing object or file permissions | Deny per policy; do not expose sensitive paths |
| Missing CLI / wrong version | Configuration/dependency error, never fall back to running arbitrary shell |
| CLI rejects `--` or fails to recognize defined option | Integration/config error; fix invocation per tool documentation |
| CLI timeout or killed | Controlled failure, clean up processes/resources |
| Output/stderr exceeds limit | Stop/cap per policy, avoid memory exhaustion |
| Permission denied | Do not retry with higher privileges |
| Network egress blocked | Do not bypass via unapproved proxies or URLs |

**Do not put raw commands, args with tokens, environment, sensitive file paths, stdout, or stderr into public responses.** Some CLIs echo input in error messages; if a value contains newlines, it can also cause **log injection** when logged verbatim. Depending on the system, logs should include operation ID, normalized task name, correlation ID, exit status, runtime, validation rejection reason, and configured tool version **without secrets**.

Useful monitoring includes: rejected input rates, tool timeouts, permission denied events, oversized outputs, unsupported option errors, unauthorized actions, and abnormal resource consumption. These are investigative signals; do not assume every CLI error is an attack attempt.

## 16. Code Review Checklist for Command Option Injection

1. Are there places accepting values from HTTP, webhooks, queues, databases, files, branch names, or AI and passing them to an executable?
2. Have structured libraries/APIs been preferred over CLIs where appropriate?
3. Are the executable, subcommand, and flags selected by the **application** from fixed sets/allowlists?
4. Are any `command`, `argv`, `flags`, or `options` strings sent verbatim by clients and passed straight to a process?
5. Is the CLI invoked via separate argv, avoiding `shell=true`/`sh -c`/`cmd /c` and shell injection sources?
6. Can data arguments start with `-` or `--`? Does the parser of the **exact tool and subcommand** interpret them as options?
7. Is `--` actually supported by the tool, placed in the right position, and verified by integration tests?
8. Are there pseudo-operands like `-`, response files `@file`, or options taking values in the next argument that need special handling?
9. Do regexes, templates, expressions, URLs, or sublanguages fed to the tool have boundaries and context-appropriate controls?
10. Are filenames/paths derived from backend-authorized resources, avoiding `../`, symlinks, and checking ownership at the right time?
11. Are `cwd`, `PATH`, executable path, env, plugins/configs, and secrets controlled to prevent hijacking?
12. Are process privileges restricted for filesystem/network/cloud, avoiding root or admin credentials when unneeded?
13. Are deadlines, CPU/memory/process quotas, output byte caps, input limits, and cleanup mechanisms in place?
14. Do error paths avoid falling back to shells/elevated privileges and avoid exposing sensitive logs/stderr?
15. Do tests prove inputs `-n`, `--help`, `--output=...` **do not alter operation structure**, and unauthorized requests produce no side effects?

## 17. Self-Assessment Scenarios

### Scenario A — Is `shell=false` Enough?

An application calls `subprocess.run(["grep", userPattern, filePath], shell=False)`. Users can choose an arbitrary search string.

**Analysis:** This passes separate arguments, generally avoiding shell command injection. However, a `userPattern` starting with `-` can be interpreted by `grep` as an option. Literal mode is needed if business logic requires it, a `--` boundary per tool version, and an authorized file path.

### Scenario B — With `--` Present, Can Any File Path Be Accepted?

A worker runs `grep -F -- PATTERN FILE`, where `FILE` is a path supplied by the request.

**Analysis:** `--` does not make a path authorized. Users could pick sensitive files outside the workspace, or the program could have special rules for the filename `-`. Files must be looked up from authorization-checked IDs, and the process must run with minimal filesystem permissions.

### Scenario C — An Option's Value Can Be a Script

The backend fixes the executable and `--expression` flag, yet passes a free-form expression entered by the user to a program with an expression language.

**Analysis:** There is no option injection at the parser level if the option and value position are fixed, yet there can be **expression injection** at the next parser. A structured expression API, syntax/parameter allowlist, or sandbox and quota are needed depending on business requirements.

### Scenario D — Uploaded Filename Stored via SQL Parameter

An original user-submitted filename is stored safely in the database. A worker later uses this string as an argv element for an archive tool.

**Analysis:** Safe SQL storage does not protect argv semantics later. If the filename starts with `-` and the tool treats it as a flag, **second-order option injection** occurs. Server-generated internal filenames/paths should be used instead of letting metadata enter control syntax.

### Scenario E — An AI Agent Proposes Running a Command

An agent reads an email and outputs JSON `{"command":"...", "args":[...]}`; the backend plans to execute that exact command and args.

**Analysis:** The email may contain **prompt injection** causing the agent to propose an unintended command. The backend must not grant an arbitrary command-execution tool to the agent; expose business operations with schemas, enums, authorization, and fixed-argv templates. Sensitive actions require independent confirmation/approval where appropriate.

## 18. Summary

Command option injection occurs when **an argument meant to be data is interpreted by a CLI as an option controlling behavior**. It can exist **even when the application does not invoke a shell** and passes separate argv to the OS.

A durable defensive design has these characteristics:

- Features accept **schema-validated business input**, not raw commands/flags.
- Executables, subcommands, and options are selected from **trusted application-owned structures**.
- Data is placed in **safe operand positions**; `--` is used when supported by the tool, with separate handling for pseudo-operands/DSLs.
- File paths, URLs, resources, and tenants are **authorized** per principal rather than relying on well-formed strings.
- Runtime is constrained via least privilege, sandboxing, network policies, quotas, and timeouts.
- Tests verify **actual CLI behavior** and absence of unauthorized side effects, including for previously stored data.

**Remember:** `shell=false` helps avoid a layer of shell injection, yet **does not turn every argv element into harmless data**. Distinguish the boundaries of the shell, option parser, and tool sub-languages; defenses must be placed right where data could be interpreted as control authority.
