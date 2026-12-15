# Argument Allowlisting: Permitting Only Valid Arguments When Invoking OS Commands

## Learning Objectives

After this lesson, learners can:

1. Distinguish **shell-based OS command injection** from **argument/option injection** when a child program is invoked via an argument list.
2. Explain why `shell: false`, `execFile`, `subprocess.run([...])`, or `ProcessBuilder` are important defense layers yet **do not by themselves prove all arguments are safe**.
3. Build **allowlists** for program names, subcommands, option flags, enum values, data paths, and operation scopes; never accept raw commands or raw flags from clients.
4. Handle arguments starting with `-`, the `--` delimiter, response files, wildcards, paths, and environment variables in ways **dependent on the target program's syntax**.
5. Write implementation patterns in Node.js, Python, and Java that validate input schemas, fix executables, and restrict execution privileges and resources.
6. Design tests proving clients cannot control argument counts, ordering, roles, or access resources outside authorized scope.

This lesson belongs to the **OS command injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection—along with parameterization, output encoding, testing, and context-aware defenses. The focus here is **Argument allowlisting**: translating a user's business request into **server-controlled arguments**, rather than granting input data authority to determine command syntax.

## 1. Why Are Arguments Also a Security Boundary?

An application may need to invoke external programs to process images, export reports, inspect files, convert documents, or look up records. Operating systems typically provide mechanisms to launch a child process with an **executable** and a list of **arguments**:

~~~text
executable:  /usr/bin/grep
argv[0]:    -F
argv[1]:    -n
argv[2]:    --
argv[3]:    O'Neil
argv[4]:    /srv/app/public-data/example.txt
~~~

Here `grep` is only an illustrative tool. When the system bypasses the shell, a value containing quotes, semicolons, or special characters **is not automatically parsed by a shell into operators**. However, **the target program itself still parses argv using its own syntax**: strings starting with `-` can be interpreted as flags, and certain arguments can select files, directories, URLs, expressions, operating modes, or dangerous actions.

A sound security decision therefore requires answering **two distinct questions**:

1. *Is data parsed by a shell as a command line?* If no shell is needed, pass the executable and argv separately with `shell: false`.
2. *Does the invoked program interpret data as options or its own control structures?* If so, enforce allowlists and validation according to **that program's contract**.

A command with separated argv can still cause business logic flaws, unauthorized file reads, or unintended feature activation if arguments are not restricted.

## 2. Three Interpretation Layers to Distinguish

~~~mermaid
flowchart TD
    A["Client: format, mode, fileId, searchTerm"] --> B["Parser and schema validation"]
    B --> C["Application allowlist mapping"]
    C --> D["Fixed executable + structured argv"]
    D --> E["OS process creation, no shell"]
    E --> F["Option parser and program semantics"]
    F --> G["Files, network, data, and actual impact"]
    H["OS privileges + sandbox + quota"] --> G
~~~

| Layer | Content Being Parsed | Risk When Client Controls It |
|---|---|---|
| Shells like `sh`, `bash`, `cmd.exe`, PowerShell | Command strings, redirects, pipes, variables, substitution | Data strings can become other commands |
| Process launcher / argv | Program to run and argument list | Choosing wrong executable, wrong order, or wrong argument count |
| Target program parser | Flags, subcommands, files, URLs, expressions, response files | Arguments can trigger unauthorized features even without a shell |

**Argument allowlisting** focuses on the third layer as well as how the application constructs argv. It does not replace eliminating the shell when possible, nor does it replace OS privileges or file access controls.

## 3. Wrong Example: Concatenating Strings to Run Through a Shell

Suppose an endpoint lets users search for a string in an authorized data file.

~~~javascript
import { exec } from "node:child_process";

const term = req.query.term;
const command =
  "grep -n " + term + " /srv/app/public-data/example.txt";

// WRONG: exec() typically hands the string to a shell to parse.
exec(command, (err, stdout) => {
  // ...
});
~~~

Here `term` is not merely a search string. If it contains characters meaningful to the shell, the program can execute commands different from intent or operate on out-of-scope data. Manually adding quotes or filtering a few characters is unreliable, because quoting/escaping rules vary across POSIX shells, `cmd.exe`, PowerShell, and wrapper layers.

### A Half-Fix Can Still Be Wrong

~~~javascript
import { execFile } from "node:child_process";

const term = req.query.term;

// No shell by default, yet term has not had its role checked.
execFile(
  "/usr/bin/grep",
  ["-n", term, "/srv/app/public-data/example.txt"],
  { shell: false },
  callback
);
~~~

If an argument is a string starting with `-`, the program may treat it as an **option** rather than a search pattern, depending on syntax. `execFile` is a solid foundation because it avoids shell parsing, yet you must still **validate and fix the meaning of every argument**.

## 4. What Is Argument Allowlisting?

An allowlist is a set of **valid choices** defined and maintained by the server. For process execution, distinguish the following roles:

| Role | Example | Control Method |
|---|---|---|
| Executable | `/usr/bin/grep` | Fixed executable path, trusted file |
| Subcommand | `inspect`, `export` | Enum mapped to program constants |
| Fixed-value flag | `-F`, `-n` | Chosen by code; never accept raw flags |
| Enum-valued flag | Mode `brief/full` | Map business key to fixed argv sequences |
| Scalar data value | Search keyword | Validate type/length; place in operand position |
| Resource identifier | `datasetId`, `fileId` | Check permissions; map to server-owned path |
| Output path | Generated report file | Created inside controlled directory; never accept arbitrary paths |
| Environment/cwd | `PATH`, working directory | Minimal, application-fixed context |

For example, a public API should request:

~~~json
{
  "dataset": "sample",
  "searchTerm": "O'Neil",
  "mode": "line-number"
}
~~~

instead of:

~~~json
{
  "binary": "grep",
  "flags": ["-n", "-r", "..."],
  "path": "/any/path",
  "extraArgs": ["..."]
}
~~~

In the first design, the client only selects an **approved business intent**. The backend decides the program, flags, operands, source file, and auxiliary parameters.

**Do not confuse an allowlist with a single regex.** An alphanumeric-only string can still be an unauthorized filename, a dangerous subcommand, or a config value that alters behavior. You must verify **authorization and semantics**, in addition to type/format.

## 5. Recipe for Building Safe argv

A design pattern can be expressed as:

~~~text
client input
    -> parse per protocol
    -> validate schema (type, length, range, enum)
    -> authorize against resource ID
    -> map business choices to fixed tokens
    -> construct argv in a code-determined fixed order
    -> run fixed executable, shell=false
    -> enforce timeouts, resources, output caps, and process privileges
~~~

Generally:

~~~javascript
const executable = TRUSTED_BINARY;
const argv = [
  FIXED_FLAG_1,
  FIXED_FLAG_2,
  MODE_FROM_SERVER_ALLOWLIST,
  VALIDATED_DATA_OPERAND,
  SERVER_RESOLVED_RESOURCE_PATH
];
~~~

**Argument position is part of the contract.** Never let clients reorder, add or remove tokens, craft flag strings, or insert delimiter tokens. For programs with unusual parsers, test against the actual version and platform.

## 6. Node.js: execFile with Controlled argv

The following example illustrates an endpoint searching for a string in a **published dataset**. It uses GNU `grep` in a hypothetical Linux environment, without invoking a shell.

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const DATASETS = Object.freeze({
  sample: "/srv/app/public-data/sample.txt",
  tutorial: "/srv/app/public-data/tutorial.txt"
});

function requireOwnKey(mapping, key) {
  if (
    typeof key !== "string" ||
    !Object.prototype.hasOwnProperty.call(mapping, key)
  ) {
    throw new Error("Unsupported dataset");
  }
  return mapping[key];
}

function buildSearchPlan(input, auth) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Invalid request body");
  }
  if (
    Object.keys(input).some(
      (k) => !["dataset", "searchTerm"].includes(k)
    )
  ) {
    throw new Error("Unknown request field");
  }

  const { dataset, searchTerm } = input;
  if (
    typeof searchTerm !== "string" ||
    searchTerm.length < 1 ||
    searchTerm.length > 80 ||
    /[\r\n\x00]/.test(searchTerm)
  ) {
    throw new Error("Invalid searchTerm");
  }

  const resource = requireOwnKey(DATASETS, dataset);

  // Example: authorizer must verify read permission for the selected dataset.
  if (!auth.canReadDataset(dataset)) {
    throw new Error("Forbidden dataset");
  }

  return {
    file: "/usr/bin/grep",
    args: ["-F", "-n", "--", searchTerm, resource]
  };
}

async function searchDataset(input, auth) {
  const plan = buildSearchPlan(input, auth);

  try {
    const { stdout } = await execFileAsync(plan.file, plan.args, {
      shell: false,
      timeout: 3000,
      maxBuffer: 256 * 1024,
      windowsHide: true
    });
    return stdout;
  } catch (error) {
    // GNU grep: 1 means no matching lines; >=2 usually indicates an error.
    if (error.code === 1) {
      return "";
    }
    throw error;
  }
}
~~~

Security highlights:

1. `file` is a fixed executable, not read from `input.binary`.
2. `args` is an **array**. Node does not build a command string for a shell to parse when `shell: false`.
3. `-F` tells GNU grep to search for a **fixed string**, not interpreting `searchTerm` as a regular expression.
4. `--` (when supported by the program version) marks the end of options, so a `searchTerm` starting with `-` is treated as an operand.
5. `resource` comes strictly from a static mapping; permissions are then checked via `auth.canReadDataset`. Paths in the mapping must be trusted application-managed files.
6. `timeout` and `maxBuffer` constrain time and buffered stdout/stderr in `execFile`; they do not replace all OS-level resource limits.
7. `error.code === 1` in the example is a **grep** result convention, not a universal convention across programs.

The illustrative code assumes `auth.canReadDataset` is implemented by the backend based on effective permissions. If `DATASETS` points to files users could swap with symlinks or modify unexpectedly, additionally protect file permissions and data-source lifecycle.

### Why Not Pass Arbitrary Filenames in args?

Even though `execFile` bypasses the shell, if a client can freely choose `/etc/...` or another tenant's file, the program can still read it **using the service's OS privileges**. This is a **file authorization/path traversal/privilege misuse** issue, not the same class as shell injection.

Let clients pick resource IDs, then have the backend verify permissions and map that ID to a managed file within a restricted area.

## 7. Python: subprocess.run with an Allowlist

Python's `subprocess.run` accepts an executable and arguments as a list, with no shell needed. Analogous example:

~~~python
from pathlib import Path
import subprocess

DATASETS = {
    "sample": Path("/srv/app/public-data/sample.txt"),
    "tutorial": Path("/srv/app/public-data/tutorial.txt"),
}


def search_dataset(dataset_id: str, term: str, auth) -> list[str]:
    if type(dataset_id) is not str or dataset_id not in DATASETS:
        raise ValueError("Unsupported dataset")
    if type(term) is not str or not 1 <= len(term) <= 80:
        raise ValueError("Invalid search term")
    if any(ch in term for ch in ("\x00", "\n", "\r")):
        raise ValueError("Invalid search term")
    if not auth.can_read_dataset(dataset_id):
        raise PermissionError("Forbidden dataset")

    resource = DATASETS[dataset_id]
    completed = subprocess.run(
        [
            "/usr/bin/grep",
            "-F",
            "-n",
            "--",
            term,
            str(resource),
        ],
        shell=False,
        text=True,
        capture_output=True,
        timeout=3,
        check=False,
    )

    if completed.returncode == 1:
        return []  # No matching lines.
    if completed.returncode != 0:
        raise RuntimeError("Search program failed")

    return completed.stdout.splitlines()
~~~

Here, `term` can be `O'Neil`, `x;echo`, or a string starting with `-`; because it is **an argv operand** after `--` and handled by `grep -F` as a fixed string, it does not become shell syntax or a regex pattern. This example applies to GNU grep and is not a guarantee that every executable shares the same syntax.

**Memory caveat:** `capture_output=True` can accumulate output in RAM before `run` returns. In production, use this only with **verified bounded datasets/outputs**; if output can be huge, use streaming with byte limits, terminate processes exceeding limits, and avoid deadlocks on stdout/stderr. `timeout` does not automatically control RAM usage or cap CPU across the entire process tree.

### Why Not Use shlex.quote Instead of argv?

`shlex.quote` can help quote a token for certain POSIX shells when a shell string must genuinely be built, yet it does not prove the argument is **permitted by business logic**, is not equivalent to Windows syntax, and does not prevent the target program from interpreting it as an option. Prefer **list argv + shell=False + allowlist**. When tasks need no external process, prefer doing them directly in Python libraries.

## 8. Java: ProcessBuilder with Separate Executable and Arguments

Java `ProcessBuilder` takes a list of command tokens. Program names and flags must be selected in code, not concatenated into a command string for `cmd.exe` or a shell to execute.

~~~java
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

public final class SearchProcessPlan {
    private static final Map<String, Path> DATASETS = Map.of(
        "sample", Path.of("/srv/app/public-data/sample.txt"),
        "tutorial", Path.of("/srv/app/public-data/tutorial.txt")
    );

    public static ProcessBuilder build(
            String datasetId,
            String searchTerm,
            DatasetPermission permission) {
        if (datasetId == null || !DATASETS.containsKey(datasetId)) {
            throw new IllegalArgumentException("Unsupported dataset");
        }
        if (searchTerm == null || searchTerm.isEmpty()
                || searchTerm.length() > 80
                || searchTerm.indexOf('\u0000') >= 0
                || searchTerm.indexOf('\n') >= 0
                || searchTerm.indexOf('\r') >= 0) {
            throw new IllegalArgumentException("Invalid search term");
        }
        if (!permission.canRead(datasetId)) {
            throw new SecurityException("Forbidden dataset");
        }

        Path file = DATASETS.get(datasetId);
        List<String> argv = List.of(
            "/usr/bin/grep",
            "-F", "-n", "--",
            searchTerm,
            file.toString()
        );
        ProcessBuilder builder = new ProcessBuilder(argv);
        builder.directory(Path.of("/srv/app").toFile());
        return builder;
    }
}
~~~

`DatasetPermission` is a hypothetical business interface implemented in the backend. The example **only creates a process plan** without calling `start()`: when executing, read bounded stdout/stderr, handle exit codes, timeouts, and process termination properly. Avoid reading unbounded output or calling `waitFor` without consuming pipes, as full buffers can cause hangs.

`ProcessBuilder` avoids manual shell string splitting, **but does not eliminate the program's option parsing**. On Windows, process creation syntax and how programs receive argv depend on native command-line parsing; never mechanically extrapolate `/usr/bin/grep` examples to `cmd.exe` or `.bat`.

## 9. What `--` Helps With and What It Does Not

Many Unix tools following POSIX/GNU conventions support the `--` token to mark **the end of the option list**. Example:

~~~text
grep -F -n -- -help /srv/app/public-data/sample.txt
~~~

When the program supports this convention, `-help` after `--` is interpreted as **the search pattern**, not an option. This is especially important when legitimate data values start with a hyphen.

However, understand the limits:

1. Not every program supports `--`, or supports it on every subcommand.
2. Some programs have custom syntax for **operands**, and operands can still control behavior (e.g., URIs, expressions, config paths, response files).
3. `--` does not control **permissions** on specified files or URLs.
4. `--` does not replace validation of types, ranges, enums, and resource limits.
5. `--` does not prevent shell injection if the application **still sends the whole string through a shell**.

A safe rule is to read the executable's documentation, test with values starting with `-`, and place `--` only in positions documented by the program.

## 10. Option Injection: Non-Shell Strings Can Still Carry Control Meaning

A program often has a structure like:

~~~text
tool [global options] <subcommand> [subcommand options] <operands...>
~~~

If the backend accepts:

~~~json
{
  "extraArgs": ["--some-option", "--another-option"]
}
~~~

and pushes the elements into argv, the client has been allowed to **directly pick the program's control syntax**. Making each element a separate argument only prevents some layers of shell parsing; it does not stop the program from processing tokens as flags.

Dangerous pattern example:

~~~javascript
// WRONG: pushing an entire client-decided flag list into argv.
const args = ["convert", ...req.body.extraArgs, inputPath, outputPath];
execFile("/usr/bin/some-tool", args, { shell: false }, callback);
~~~

A proper approach is mapping meaningfully named choices:

~~~javascript
const MODES = Object.freeze({
  fast: ["--quality", "low"],
  balanced: ["--quality", "medium"],
  high: ["--quality", "high"]
});

function chooseMode(mode) {
  if (
    typeof mode !== "string" ||
    !Object.prototype.hasOwnProperty.call(MODES, mode)
  ) {
    throw new Error("Unsupported mode");
  }
  return [...MODES[mode]];
}
~~~

`--quality` is solely an **illustrative hypothetical interface for a specific tool**, not a flag guaranteed to exist on any real executable. The idea is that options/values are defined by code as fixed tokens; if the target CLI has different flags, use its exact documentation and version.

### Avoiding Tool-Specific Traps

| Interpretation Pattern | Risk | Control |
|---|---|---|
| Token starting with `-` | Treated as an option | Operand position, `--` if supported, schema |
| `@response-file` | Tool may load extra arguments from a file | Disallow response-file syntax unless controlled by design |
| `--config path` | Loads user-selected configuration | Fixed/allowlisted config and file permissions |
| `--output path` | Writes to unintended location | Server-allocated output path in safe area |
| `--plugin`, `--script`, hook | Loads executable components | Never expose these options in APIs lacking corresponding privilege |
| URL/protocol operand | Can trigger network, local file, or special protocol access | Allowlist schemes, hosts, resources, and restrict network |
| Subcommand | Can change action from read to write/delete | Business enum; never accept raw subcommands |
| String starting with `-` after operand | Some parsers still accept options in trailing positions | Verify behavior with real executable |

There is no generic `sanitizeArgument` function solving every CLI. **Argument meaning depends on the program and position in argv.**

## 11. Allowlisting Subcommands and Valid Combinations

Suppose a reporting API supports `preview` and `export`, but users must not invoke other subcommands of an internal tool.

~~~javascript
const ACTIONS = Object.freeze({
  preview: ["preview", "--format", "json"],
  exportCsv: ["export", "--format", "csv"]
});

function buildReportArgs(action, reportId) {
  if (
    typeof action !== "string" ||
    !Object.prototype.hasOwnProperty.call(ACTIONS, action)
  ) {
    throw new Error("Unsupported action");
  }
  if (!/^[a-z0-9-]{1,40}$/.test(reportId)) {
    throw new Error("Invalid report ID");
  }
  return [...ACTIONS[action], "--id", reportId];
}
~~~

This represents a **hypothetical internal CLI**, so `--id` and `--format` should only be used if the real tool has that contract. The key point is that the API receives a **business** action, maps it to **an approved token sequence**, and binds the ID at the value position specified by the tool.

If a mode is only valid for a certain file type or permission level, validate **combinations** of inputs, not just individual fields. For example, `exportCsv` may require export permission, a dedicated rate limit, and a server-managed output path.

## 12. Paths and File IDs: Do Not Confuse Validation with Authorization

File-path arguments merit attention because they can carry many kinds of semantics:

- Absolute or relative paths.
- `..` segments to traverse to parent directories.
- Symlinks, hardlinks, or mount points.
- Filenames starting with `-`.
- Paths over network shares or special devices depending on the OS.
- URIs/protocols or target-program pseudo-file syntax.

A dangerous snippet:

~~~python
# WRONG: app lets clients pick any path.
path = request_json["path"]
subprocess.run(["/usr/bin/cat", path], shell=False)
~~~

No shell is used, yet the program can still read any file accessible to the process; this is **path traversal/authorization failure**.

### Preferred Design

~~~text
Client:  fileId = "public-guide"
Server:  verify token exists in valid file catalog
Server:  verify user has permission to read fileId
Server:  map to server-owned path
Server:  pass path as a single argv operand
~~~

If accepting relative paths from users is unavoidable, check:

1. Input type/length/encoding; reject out-of-contract representations.
2. Resolution rules confining within the permitted root directory, not just string-prefix checks.
3. Symlinks/TOCTOU: between check time and when the program opens the file, the filesystem can change if objects live in user-writable areas.
4. Policy on special files, directories, executables, and other data sources.
5. OS privileges of the process; avoid running services able to read or modify arbitrary files.

`realpath` or path normalization helps, **but does not automatically eliminate symlink races**. For high security requirements, prefer operating via file descriptors/handles and platform APIs opening files relative to a safe root directory, or run the tool inside a filesystem sandbox exposing only authorized files.

## 13. Environment, PATH, and Working Directory Can Also Control Behavior

A process does not only receive argv. It also inherits:

- Environment variables such as `PATH`, `HOME`, locale, and program config variables.
- Working directory.
- Standard input/output/error.
- Credentials, user ID, group ID, filesystem/network permissions, and resource limits.
- Config files that the executable automatically searches for in the current directory or HOME.

If clients can arbitrarily supply `env`, `cwd`, or executable names, "having allowlisted arguments" still fails to protect adequately.

Example:

~~~javascript
// DO NOT accept env or cwd from clients.
execFile("/usr/bin/safe-tool", approvedArgs, {
  shell: false,
  env: req.body.env,
  cwd: req.body.cwd
}, callback);
~~~

Safe direction: define a minimal environment and fixed cwd, never loading config variables or library paths from unverified sources. On Unix systems, dynamic-loader variables or tool-specific configuration can drastically affect the program; on Windows, separate executable search paths and command-line rules apply.

**Absolute executable paths** prevent `PATH` from being used to pick a different binary. However, ensure the executable file itself and its dependencies cannot be altered by lower-privilege users. Least privilege and supply-chain controls still apply.

## 14. Avoid Indirect Shells and Command-Executing Programs

Even when the parent process uses `shell: false`, it can still invoke an executable that is **a shell**:

~~~javascript
// WRONG in principle: data becomes source code for a child shell.
execFile(
  "/bin/sh",
  ["-c", req.body.command],
  { shell: false },
  callback
);
~~~

This does not prevent command injection; it merely relocates shell parsing. Similarly, `cmd.exe /c`, PowerShell `-Command`, SSH with a remote command string, certain build/script runtimes, or programs supporting `--execute` or `--eval` can still interpret an argument as a **command language**.

Therefore, code review must trace to the **final interpreter**:

~~~text
HTTP value
  -> argv token
  -> program option parser
  -> embedded interpreter / script / remote shell / config DSL?
~~~

If an argument is used by the target program as an expression, SQL, script, URL, or template, controls **tailored to that layer's grammar** are required. For example, an argv token passed into an internal shell must still be treated as command source; you cannot rely solely on Node/Python separating argv.

## 15. Windows: Do Not Copy POSIX Rules Mechanically

Windows does not share the same shell/argv model across all programs as Unix environments. Creating a process and turning an argument list into a command line can depend on the runtime and how the target program parses the command string.

Key points to remember:

- `cmd.exe` and PowerShell have their own syntax; `shlex.quote` is not a universal solution for them.
- Some `.bat`/`.cmd` files may be processed by the OS or libraries via a command interpreter. Do not assume `shell: false` gives every launched file type the same escaping behavior.
- Prefer trusted `.exe` executables with explicit argument-list APIs whenever possible; avoid accepting script paths or raw `-Command` from clients.
- Windows programs may use `/option` conventions or custom syntax instead of `--`.
- Windows paths, UNC paths, environment expansion, and process policies must be tested on the actual platform.

A cross-platform application needs a **test suite on each supported OS** with the real executable version, especially for arguments containing spaces, quotes, Unicode characters, and leading hyphens.

## 16. When Should OS Commands Be Replaced Entirely?

A strong risk-reduction approach is **not spawning a process** if the standard library or a dedicated library already satisfies the business requirement:

| Need | Preferred Alternative to Consider |
|---|---|
| Reading/searching an authorized text file | In-app file reading and substring search APIs |
| Compression/extraction | Archive library checking paths, sizes, and symlinks |
| Image conversion | Image-processing library with format policy/resource limits |
| HTTP requests | HTTP client with host/protocol allowlist, SSRF controls |
| Data querying | Driver/ORM with parameter binding and authorization |
| File management | Filesystem API with path and permission checks |

Replacing a process with a library does not automatically eliminate all bugs (e.g., zip slip, decompression bombs, SSRF, memory exhaustion), yet it avoids adding an **option/command language** at the trust boundary.

If running a tool is unavoidable, fix the executable, shrink the flag surface, control inputs/outputs, and run with least privilege.

## 17. Least Privilege and Sandboxing Reduce Impact

Argument allowlisting is a **logical preventive** measure at the application layer. Combine it with:

1. **Low-privilege service account:** do not run as root/administrator if the feature does not need it.
2. **Filesystem sandbox:** mount or grant read/write access only to relevant files.
3. **Network restrictions:** prohibit external connections if the tool needs none; restrict egress/ingress by policy.
4. **Resource limits:** timeouts, CPU, RAM, process counts, file descriptors, output volume, and quotas.
5. **Dedicated temporary directory:** avoid overwriting others' files; control cleanup and races.
6. **Fixed executables/dependencies:** trusted paths, permissions, and controlled update processes.
7. **Appropriate auditing:** log action, option key, resource ID, outcome, duration, and correlation ID; never log secrets.

Sandboxing does not make raw commands or raw argv from users safe. It helps **contain damage** if validation code has bugs or the tool has its own vulnerabilities.

## 18. Input Validation, Canonicalization, and Special Cases

### Check Type Before Checking Characters

A field defined as a string must not accept objects or arrays just because a framework might coerce them to strings.

~~~javascript
function validateSearchTerm(value) {
  if (
    typeof value !== "string" ||
    value.length < 1 ||
    value.length > 80
  ) {
    throw new Error("Invalid search term");
  }
  if (value.includes("\u0000") || /[\r\n]/.test(value)) {
    throw new Error("Control characters are not allowed");
  }
  return value;
}
~~~

NUL is invalid as a normal character in process arguments on many APIs; reject it per contract. Newlines may be valid in some data, but if the endpoint searches single lines or writes line-based logs, define a clear policy and reject when inappropriate.

### Do Not Decode After Adding Syntax

A query parameter like `%2Dhelp` can be turned into `-help` by a URL parser. If validation runs on the raw string while the program receives the decoded string, the two layers can interpret different things. Parse per protocol **once at the proper responsibility boundary**, then validate the exact value passed into argv.

### Unicode and Filenames

Unicode normalization, homoglyphs, separators, or differing encodings can make IDs/paths look identical in the UI yet differ on the filesystem. Do not rely on ambiguous string comparisons to make authorization decisions; instead, map server-issued IDs to verified resources.

### Is a Single `-` Dangerous?

There is no universal answer. In `grep` after `--`, `-` in a pattern can be a valid string. In another tool, `-` as an operand can mean reading **stdin**, or trigger special behavior. Know **the actual grammar of the target program** rather than applying a generic character blacklist.

## 19. Input via stdin: Reduces Pressure on argv but Still Needs Controls

For long or structured data such as JSON, XML, or text, passing data via **stdin** may be preferable to a command-line argument. This avoids command-line size limits and reduces exposure via process listings, but does not solve everything automatically.

Principle example:

~~~text
Server selects fixed binary
Server selects fixed mode
Server validates input and bounds bytes
Server runs tool without shell
Server writes data to stdin and closes stream
Server collects output with byte limit + timeout
~~~

If the target program reads stdin as **script, SQL, template, or a command language**, stdin data can still be code. Use this approach only when the tool has a verified contract treating stdin strictly as **data**.

## 20. Argument Allowlist Test Matrix

Tests must evaluate both **argv shape** and **real side effects**. Run in a test environment with least privilege, dummy executables, and dummy data.

| Case | Input/Configuration | Expected Result |
|---|---|---|
| Normal value | `searchTerm = "alice"` | One operand, authorized file only |
| Quotes and spaces | `O'Neil Smith` | Not split into multiple arguments |
| Shell-meaningful chars | String containing `;`, `|`, `&` | Does not become shell syntax; treated as data per CLI contract |
| Value starting with `-` | `-help` | Not treated as option when supported `--` is used |
| Client-supplied program name | Out-of-schema `binary` | Rejected; executable unchanged |
| Raw extraArgs | `extraArgs` or `flags` in body | Rejected by schema |
| Invalid mode | `mode = "arbitrary"` | Rejected; no unfamiliar tokens picked |
| Wrong type | Search term is object/array/null | Rejected before process creation |
| NUL/newline | Out-of-contract control characters | Rejected |
| URL decoding | `%2Dhelp` becomes `-help` | Final value validated then handled as operand |
| Out-of-catalog file | `dataset = "internal-secret"` | Rejected |
| Valid file name, unauthorized | Dataset exists, auth not permitted | Rejected before running command |
| Path traversal | Out-of-schema `path` field or contains `..` | Cannot select arbitrary files |
| Mutable symlink | Resource under user-writable area | Sandbox/policy prevents out-of-scope read |
| Response-file syntax | Argument starting with `@` on supporting tool | Not interpreted as extra args |
| Dangerous subcommand | Out-of-enum action | Rejected |
| Excessive output | Tool emits large stdout | Output/timeout/quota limits trigger |
| Hanging process | Tool exceeds time limit | Terminated/monitored per contract |
| Client-supplied environment | Body supplies `PATH`, `HOME` | Cannot control env/cwd |
| Windows quoting | String with quotes, backslashes | Proper behavior on supported platform |
| Job reading stored config | Previously stored mode/args | Re-validated and mapped against current allowlist |

### Set of Invariants to Assert

1. **Executable** is always the server-selected binary.
2. **Token count and order** in argv always match one of the approved templates.
3. Client values appear only in permitted **operand slots**.
4. **All option/subcommand tokens** come from static mappings, never raw requests.
5. Input/output resources fall within authorized scope, even when an ID is valid but belongs to another user.
6. No shell is used, and no **indirect shell** exists via arguments to another executable.
7. Errors, timeouts, and large outputs do not leak secrets or cause loss of resource control.

## 21. Unit Tests for argv Construction

`node:test` example testing **buildSearchPlan** from section 6. This suite only verifies the process-creation plan without executing external commands:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const allowedAuth = {
  canReadDataset: (id) => id === "sample"
};

test("builds fixed executable and approved argv", () => {
  const plan = buildSearchPlan(
    { dataset: "sample", searchTerm: "O'Neil" },
    allowedAuth
  );

  assert.deepEqual(plan, {
    file: "/usr/bin/grep",
    args: [
      "-F",
      "-n",
      "--",
      "O'Neil",
      "/srv/app/public-data/sample.txt"
    ]
  });
});

test("leading hyphen remains an operand after --", () => {
  const plan = buildSearchPlan(
    { dataset: "sample", searchTerm: "-help" },
    allowedAuth
  );
  assert.equal(plan.args[3], "-help");
  assert.equal(plan.args[2], "--");
});

test("rejects unapproved dataset", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "tutorial", searchTerm: "alice" },
      allowedAuth
    ),
    /Forbidden dataset/
  );
});

test("rejects raw extra arguments", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "sample", searchTerm: "alice", extraArgs: [] },
      allowedAuth
    ),
    /Unknown request field/
  );
});

test("rejects object instead of scalar search term", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "sample", searchTerm: { flag: "x" } },
      allowedAuth
    ),
    /Invalid searchTerm/
  );
});

test("rejects unknown dataset name", () => {
  assert.throws(
    () => buildSearchPlan(
      { dataset: "constructor", searchTerm: "alice" },
      allowedAuth
    ),
    /Unsupported dataset/
  );
});
~~~

To run tests standalone, place `buildSearchPlan` in the same module or import it from the corresponding source file. Another integration test going through the process runner can inspect a **mock call** receiving `shell: false`, `timeout`, `maxBuffer` and verify clients cannot alter those options.

### Integration Tests with the Real Executable

In an authorized environment:

1. Prepare a test file **containing dummy data only**, including lines with quotes, `-` characters, spaces, and shell-syntax-like characters.
2. Run on the exact platform and binary version supported in production.
3. Verify the search value is processed under fixed-string rules and does not change the argument count.
4. Verify out-of-allowlist files, cross-tenant files, and wrongly typed inputs are blocked before process creation.
5. Enforce resource limits and run monitored output/timeout tests; never run commands that can alter real data.
6. Verify stdout/stderr and error messages can be safely returned without exposing sensitive info.

Unit tests confirm **the code's intended structure**; integration tests confirm **the real program's semantics**. Both layers are needed.

## 22. Second-Order Injection and Long Task Chains

Suppose the application saves a report-export template with fields:

~~~json
{
  "format": "csv",
  "mode": "balanced",
  "dataset": "sample"
}
~~~

Saving may pass safely through SQL prepared statements or document schema validation. A week later, however, a job reads the configuration and appends `mode` into argv. If `mode` or `extraArgs` can be modified by the UI, partners, or legacy data, **sitting in the database does not make the configuration trustworthy to become flags**.

The job must:

1. Re-parse the configuration against the current schema and reject unknown fields.
2. Map `mode`/format through a code-decided allowlist.
3. Verify permission on the dataset at **execution time**, even if permissions were revoked after saving.
4. Run the approved executable and argv, never a stored command string.
5. Control output paths, deadlines, and job resource budgets.

This is a form of **second-order command/argument injection** or feature abuse where previously stored data is only interpreted as options or commands at a later stage.

## 23. Relationship to Other Defense Layers

| Defense Layer | What It Solves | What It Does Not Replace |
|---|---|---|
| `shell: false` + argv array | Prevents shell from interpreting a command string | Program's option parser and file permissions |
| Argument allowlist | Restricts valid flags, subcommands, operands | Filesystem/network permissions or binary bugs |
| Schema validation | Types, lengths, enums, ranges | Semantic authorization and process sandboxing |
| Path/resource authorization | Prevents unauthorized file/tenant access | SQL/XPath/HTML injection at other sinks |
| Least privilege/sandbox | Narrows damage if bugs occur | Proving query/command logic is correct |
| Output encoding | When placing stdout into HTML/logs | Preventing upstream command injection |
| Parameterized SQL | Prevents data from altering SQL syntax | Making CLI arguments safe |
| Prompt/tool authorization | Prevents LLM content from triggering unauthorized tool calls | Controlling argv when a valid tool is called |

**Module-wide principle:** every boundary where data meets a new interpreter requires a dedicated mechanism suited to that interpreter's grammar and privileges.

## 24. Checklist When Reviewing Process-Invocation Code

1. Can the process be replaced with an API/library needing no shell?
2. Is the executable fixed and an absolute path to a trusted file?
3. Is there any `exec`, `system`, `shell=True`, `sh -c`, `cmd /c`, or PowerShell command string from untrusted data?
4. Does the process launcher pass a token-separated **argv array** with `shell: false` where appropriate?
5. Are subcommands and all flags chosen from code-managed static enums/mappings?
6. Does every argument have a clear role (option, option value, positional operand, file, URL, expression) and role-specific validation?
7. Can arguments starting with `-` be re-interpreted by the option parser? Does the program support `--` in that position?
8. Does the tool support `@response-file`, config includes, plugins, scripts, command evaluation, or remote execution?
9. Can the client add/remove/reorder tokens, name executables, or modify env/cwd or output paths?
10. Have resource IDs been backend-authorized and mapped to paths within permitted scope?
11. Could symlinks/TOCTOU or user-writable file areas cause resource changes after validation?
12. Are user/process privileges and filesystem/network sandboxes restricted?
13. Are timeouts, stdout/stderr volume, input size, process count, and disk quotas controlled?
14. Does error handling distinguish business exit codes from true errors and avoid leaking secrets?
15. Are there tests on the supported OS/binary version and with option-like/shell-syntax-like values?
16. Do background jobs re-validate stored configurations and re-check permissions before using them as argv?

## 25. Case Study Exercise: Report Export Service

A report-export API uses a hypothetical internal CLI named `report-tool`. The application accepts:

~~~json
{
  "reportId": "sales-2026-q4",
  "format": "csv",
  "quality": "balanced"
}
~~~

Requirements:

- `reportId` may only be a valid ID of a report **the caller is authorized to export**.
- `format` accepts only `csv` or `pdf`.
- `quality` accepts only `fast` or `balanced`; quality options might not apply to CSV if the CLI contract states so.
- The executable is a fixed, system-installed and controlled file.
- Output path is generated inside a job-dedicated directory, never taken directly from the client.
- The API does not allow users to send `extraArgs`, `command`, `env`, `cwd`, or raw file paths.

Design:

1. Strict schema validation handling objects/arrays, unknown fields, ID lengths, enums, and invalid combinations.
2. Mapping `format` and `quality` to **server-defined tokens**, never letting clients decide flag names.
3. Report authorization logic and input/output path creation decoupled from payload.
4. A process plan specifying `executable`, `argv`, `cwd`, `env`, timeouts, and output policy.
5. Sandboxing granting read-only access to the required report source and write-only access to the job's output area.
6. Unit tests covering inputs starting with `-`, `extraArgs` fields, unauthorized paths, legacy configs, and revoked export permissions.
7. Integration tests confirming the real executable understands argv properly, handles special characters in their proper roles, and creates no files outside the output directory.

A satisfactory design must specify **which tokens are constants**, **which tokens are validated values**, **what source determines permissions**, and **what evidence demonstrates the target program cannot interpret arguments beyond intended functionality**.

## 26. Self-Check Questions

1. How do shell injection and argument/option injection differ?
2. Why are `execFile` or `subprocess.run([...], shell=False)` insufficient to allow arbitrary client-supplied arguments?
3. What is the role of allowlists for executables, subcommands, and options?
4. What issues can an argument starting with `-` cause? How does `--` help and what are its limits?
5. Why must a tool supporting response-file syntax or `--config` be checked even when the shell is disabled?
6. Why does `shlex.quote` not replace schema validation/authorization?
7. If clients can only pick `fileId`, what must the backend verify before mapping to a path?
8. Does `realpath` completely handle all symlink races?
9. Why is `/bin/sh -c` still dangerous when invoked via `execFile` with `shell: false`?
10. How do environment, working directory, and PATH affect how a program behaves?
11. When is passing data via stdin appropriate? Does it automatically turn scripts into harmless data?
12. Why must differences between Linux/macOS and Windows be tested for quoting/argv?
13. When a program emits long stdout, is setting a timeout enough to bound RAM?
14. Are arguments pulled from configurations stored in a database inherently more trusted than new requests?
15. How do you prove a request with multiple quotes, spaces, and shell-like characters remains a single operand?
16. Which tests prove a program cannot access cross-tenant files even when paths are passed via safe argv?

## Conclusion

**Argument allowlisting** is the measure that keeps authority over **the child program's syntax and operation scope** on the application side. Avoid shells when unnecessary, pass executables and argv separately, fix option/subcommand tokens, allow only schema- and semantically-validated values, and check resource ID authorization before selecting files/URLs/outputs. Remember that an argument can be **data to the operating system yet a command or option to the target program**. Therefore, security must span the full path from HTTP parsers, query builders, and process launchers to option parsers, file/network permissions, and every subsequent interpreter. Combine allowlisting with sandboxing, resource limits, platform-specific real-world testing, and controls on stored configurations for durable OS command injection prevention.
