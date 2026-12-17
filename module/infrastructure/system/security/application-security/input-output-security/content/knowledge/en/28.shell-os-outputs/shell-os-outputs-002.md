# Prefer APIs Without a Shell

When an application needs to read files, create directories, compress data, make HTTP calls, query databases, process images, or execute a system task, the first choice should be a language API or a dedicated library. Invoking a shell to assemble and execute a command string increases the attack surface: input data can be interpreted by the shell as operators, redirects, pipes, command substitutions, or other commands. Even without a shell, an external program can still interpret an argument starting with a hyphen as an unexpected option.

The design principle is **perform work via direct APIs whenever possible**. If an external program is genuinely needed, invoke a fixed executable through a process creation API with a separated argument list and no shell; restrict process privileges, environment, execution time, output, and resources. Every data flow must still undergo validation according to business semantics.

This lesson explains why direct APIs are safer and easier to control, distinguishes command injection from argument injection, covers how to invoke processes safely when unavoidable, how to handle paths and environments, and how to test and log operating system tasks.

## 1. Why Does a Shell Increase Risk?

A shell is a command language with its own syntax. A command string can contain program names, arguments, quotes, environment variables, wildcards, pipes, redirects, command substitutions, command chaining operators, and various expansion rules. When an application inserts untrusted data into that string, the shell can interpret part of the data as syntax rather than a plain value.

Anti-pattern example:

~~~javascript
const command = "report-tool --name " + userName;
exec(command);
~~~

This code mixes two types of content:

- Application-intended syntax: the program name and option.
- User-controlled data: `userName`.

If the value contains characters meaningful to the shell or alters quote boundaries, the shell can parse it into multiple tokens or expressions. The consequences can include unintended command execution, file reads/writes, network access, or data modification with the privileges of the application process.

Even if the application attempts to escape certain characters, building custom shell escaping is error-prone because syntax differs across POSIX shells, PowerShell, `cmd.exe`, and other shells. A string properly quoted in one shell may be unsafe in another shell or when traversing an additional parser layer.

### Mechanisms a Shell Can Interpret

| Mechanism | Meaning in the Shell | Risk When Mixed with Data |
|---|---|---|
| Command separator | Ends one command and starts another | Injects additional commands |
| Pipe | Transfers output of one process to another | Runs additional programs |
| Redirect | Redirects stdin/stdout/stderr to files or handles | Unintended reads/writes |
| Variable expansion | Replaces variables with environment values | Alters arguments or paths |
| Command substitution | Executes an expression and inserts output into the command | Nested command execution |
| Wildcard/globbing | Expands patterns into multiple paths | Broader set of affected files |
| Quoting and escaping | Defines token boundaries and character interpretation | Breaks out of data context if quoted incorrectly |
| Subshell/process syntax | Creates child processes or sub-environments | Expands behavior and execution scope |

There is no need to memorize every shell character to defend against this. A more effective approach is never passing data to a shell parser.

## 2. Prefer APIs Matched to the Task Type

Many tasks are handed off to a shell merely because the command line is convenient during manual operations. In applications, libraries usually provide strongly typed APIs, structured errors, and finer-grained control.

| Need | Preferred API | Avoid by Default |
|---|---|---|
| Read/write/copy/rename files | Filesystem API | `cat`, `cp`, `mv`, `type` |
| Create/delete directories | Filesystem API | `mkdir`, `rmdir`, `rm` |
| Traverse directories | Directory traversal API | `find`, `dir` via shell |
| Search/parse text | String APIs, parsers, or libraries | `grep`, `sed`, `awk` |
| Make HTTP calls | Runtime HTTP client | `curl`/`wget` via shell |
| Query databases | Drivers and prepared statements | String-concatenated `mysql`/`psql` commands |
| Compress/extract | Archive/compression libraries | `tar`/`unzip` via shell |
| Hashing and signatures | Crypto APIs | `openssl` CLI with string-concatenated commands |
| Image/PDF processing | Dedicated libraries | ImageMagick or converters via shell when unnecessary |
| Send emails | Mail clients/libraries or service APIs | `mail` command |
| Process management | Process APIs with fixed executables | Shell command strings |
| Report generation | Format-generation libraries | Dynamic command construction from data |

For example, to read a file:

~~~javascript
import { readFile } from "node:fs/promises";

const contents = await readFile(validatedPath, "utf8");
~~~

To make an HTTP call:

~~~javascript
const response = await fetch(approvedUrl, {
  method: "GET",
  signal: abortSignal
});
~~~

To query a database, use parameter binding:

~~~javascript
const result = await db.query(
  "SELECT id, display_name FROM users WHERE id = ?",
  [userId]
);
~~~

These examples still require validation, authorization, size limits, and appropriate timeouts. Direct APIs eliminate an intermediate parser; they do not automatically make all data or operations safe.

### Benefits of Direct APIs

- Eliminates building command strings and quoting data for a shell.
- Parameters have explicit types or positions.
- Errors are typically returned as structured exceptions or error codes.
- Timeouts, cancellation, buffers, and resource limits can be set through the API.
- Easy to mock in unit tests and observe in telemetry.
- Easy to review data flow from request to specific operation.
- Less dependent on shells, quoting rules, and OS differences.

Direct APIs also reduce the risk that a small change in input alters the command structure. For this reason, invoking a shell should be treated as an architectural exception requiring justification, not the default way to perform tasks.

## 3. Distinguishing Command Injection and Argument Injection

These two vulnerabilities are related yet distinct:

- **Command injection:** data alters the syntax or structure of the command executed by a shell or command interpreter.
- **Argument injection:** data is passed as a discrete argument, yet the target program interprets it as an option, subcommand, or unintended operating mode.

Using an argument array without invoking a shell removes the shell parsing layer for argument data. However, the target program still has its own command-line parser.

Safe illustrative example:

~~~javascript
spawn("/usr/bin/report-tool", ["--name", userSuppliedName], {
  shell: false
});
~~~

Here `userSuppliedName` is a separate argument. It cannot create shell pipes or redirects. However, if the value begins with a hyphen, `report-tool` might interpret it as an option rather than a display name, depending on how the tool parses arguments.

Therefore, combine the following practices:

1. Use a fixed executable.
2. Use an argument array instead of a command string.
3. Place application-controlled options in fixed positions.
4. Use an option/operand delimiter such as double hyphens (`--`) if the program supports it.
5. Validate values against the semantics expected by the target program.
6. Do not allow users to choose executables, arbitrary options, or arbitrary subcommands.

A double-hyphen separator typically tells a CLI that subsequent values are operands rather than options. However, not all programs support it or handle it identically. Verify the documentation and behavior of the specific program; do not treat this delimiter as a substitute for validation.

## 4. When Process Invocation Is Unavoidable, Avoid the Shell

Some tasks lack suitable libraries or require compatibility with approved system tools. In such cases, use a process API that provides the executable and arguments separately.

Safe pattern:

~~~text
Executable: fixed path configured by the application
Arguments: list of discrete values
Shell: disabled
Working directory: fixed directory with restricted permissions
Environment: allowlist of necessary variables
Stdin: dedicated data channel if supported by the tool
Stdout/stderr: bounded reads
Timeout: finite
Cancellation: terminate process when request is cancelled
Privileges: least-privileged account
~~~

Do not do:

~~~javascript
exec("tool " + userInput);
exec("tool --file " + filePath);
exec("sh -c " + commandText);
~~~

These snippets illustrate anti-patterns. Even if a command string appears to contain only one program, data still passes through the shell parser if the API invokes a shell.

### Node.js Example

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const result = await execFileAsync(
  "/usr/local/bin/report-tool",
  ["--format", "plain", "--", validatedInputPath],
  {
    shell: false,
    cwd: "/srv/app/work",
    env: {
      PATH: "/usr/local/bin:/usr/bin",
      LANG: "C"
    },
    timeout: 5000,
    maxBuffer: 64 * 1024,
    windowsHide: true
  }
);
~~~

The executable and options are fixed by the application. `validatedInputPath` must be validated according to the application's path rules. The double-hyphen separator is effective only if `report-tool` supports it. `maxBuffer` limits output collected in memory; `timeout` limits execution time. Check the API behavior for your Node.js version and handle timeout errors, output limit errors, and exit codes.

Do not enable the shell to run batch files or command scripts merely for convenience. On Windows, certain formats such as `.bat`/`.cmd` are processed through the command interpreter; prefer approved native executables or alternative library APIs.

### Python Example

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/local/bin/report-tool",
        "--format",
        "plain",
        "--",
        validated_input_path,
    ],
    shell=False,
    cwd="/srv/app/work",
    env={
        "PATH": "/usr/local/bin:/usr/bin",
        "LANG": "C",
    },
    timeout=5,
    check=True,
    capture_output=True,
    text=True,
)
~~~

`subprocess.run` does not use a shell by default, but stating `shell=False` explicitly makes intent clear to reviewers. Use an argument list, never joining it into a single string. `check=True` turns non-zero exit codes into errors; timeouts and output still need to be bounded as needed. If output can be large, read via streaming or redirect to a quota-controlled temporary file instead of holding everything in RAM.

### Differences in Passing Arguments on Unix and Windows

On Unix-like systems, process APIs typically pass the executable and an `argv` array directly to the operating system; no shell is involved unless the application explicitly invokes one. On Windows, `CreateProcess` takes a command-line string. The runtime generally serializes the argument list into a string using quoting rules compatible with common runtimes or libraries, and the target program parses that string itself. Not every Windows executable uses the same parser.

Therefore, an argument array remains the right choice to avoid the shell, but you must verify how the target executable receives arguments on the deployment platform. For native tools with custom parsers, test using a stub executable or integration tests on real Windows. Do not manually concatenate command-line strings to try controlling quoting. Avoid invoking `.bat` or `.cmd` files through the command interpreter just for convenience; look for native executables or alternative APIs.

## 5. Executables Must Be Fixed and Trusted

Do not let requests determine the program name or executable path:

~~~javascript
spawn(userProvidedProgram, userProvidedArgs);
~~~

This pattern lets clients pick any program the application process has permission to run. Even with separated arguments, allowing arbitrary executables can turn the endpoint into a process launcher.

Instead:

- Select executables from deployment configuration controlled by administrators.
- Use absolute paths to installed and approved binaries.
- Do not resolve executables via a `PATH` that could be modified by requests or runtime environments.
- Do not run binaries from upload directories, user-writable temporary directories, or request working directories.
- Restrict write permissions on binaries and parent directories.
- Verify the version, installation source, and integrity of the tool.
- Do not allow users to pass arbitrary options, executable paths, or subcommands.

If multiple operations must be supported, map an application-defined business enum to a fixed set of executables and argument templates. Do not turn a request parameter into a generic command line.

## 6. Argument Arrays Do Not Replace Validation

Argument arrays preserve boundaries between arguments; they do not guarantee values are semantically valid for the target program.

For example, a tool may have options accepting filenames, export modes, or output paths. If user data is placed in an improper option position, the CLI may interpret that value as a flag. Even with an end-of-options delimiter, a path can still point outside permitted areas or to an unintended symbolic link.

Validation should be driven by the business contract:

- Check type, length, and character set if required by the format.
- Validate enums against an allowlist.
- Verify paths reside within permitted storage regions.
- Check file existence, file type, and access permissions as required.
- Bound counts, sizes, and total processing duration.
- Do not trust client-sent extensions or filenames as proof of content.
- Separate display values from values used as paths or options.

Do not arbitrarily strip all special characters from a user's name just to pass it to a CLI. Preserve valid business data, pass it through the proper API, and validate it for its specific purpose.

## 7. Control Paths and Symbolic Links

Path traversal and command injection can occur together in a single workflow. A path without shell metacharacters can still point outside the upload directory via `..`, absolute paths, drive prefixes, or symbolic links.

Control workflow:

1. Define an application-managed root directory.
2. Accept only identifiers or filenames per contract; avoid accepting arbitrary absolute paths.
3. Normalize and resolve paths according to operating system semantics.
4. Verify the final path lies beneath the permitted root, checking separator boundaries.
5. Handle symbolic links/reparse points per policy; do not rely solely on path string comparison.
6. Reduce race conditions between the check and opening the file.
7. Create temporary files in an isolated directory with restricted permissions and random names.
8. Clean up temporary files when the process succeeds, fails, times out, or is cancelled.

A naive prefix check can confuse a directory whose name starts similarly to the root with an actual subdirectory. Use path APIs and directory-boundary-aware comparisons. In sensitive scenarios, prefer APIs operating on already-opened file handles/descriptors and no-follow symlink options if supported by the OS, rather than checking a path and reopening it later.

Do not use a working directory taken directly from a request. The working directory can affect how a program locates configuration files, plugins, libraries, or relative paths.

## 8. Control Options and CLI Semantics

Every program has its own command-line rules. You must know how it interprets options and operands:

- Options may use a single hyphen, double hyphen, or application-specific formats.
- Some programs support a double-hyphen separator to end option parsing.
- Some programs have subcommands and subcommand-specific options.
- Some programs accept files from `stdin` or automatically read default configs.
- Some programs search for plugins or configs from the current directory.
- Some programs have options to overwrite files, read config files, or open network connections.

Do not let user data become an option name. Use a fixed argument template and place data in the proper operand slot. If a CLI lacks a safe way to distinguish options from operands, choose a different library or write a small controlled wrapper.

The `grep` example illustrates separating patterns from filenames:

~~~javascript
spawn("/usr/bin/grep", ["-F", "-e", searchText, "--", validatedPath], {
  shell: false
});
~~~

`-F` requests fixed-string search rather than regex; `-e` specifies the pattern; the double-hyphen delimiter ends options before operands if the `grep` version supports it. Path validation and time/output limits are still required. This example shows that argument arrays and CLI semantics must be evaluated together.

## 9. Control Environment and Working Directory

Child processes typically inherit the application's environment. Environment variables can affect executable lookup, dynamic libraries, proxies, locale, runtime configuration, temporary directories, and program behavior.

Do not pass the full environment if the process needs only a few variables. Build an allowlist:

- Fixed `PATH`, or eliminate `PATH` dependency using absolute executable paths.
- Explicit locale and encoding.
- Isolated temporary directory with restricted permissions.
- Necessary and controlled configuration variables.
- Mandatory platform system variables if required by the process.

Avoid letting request data write to `PATH`, loader variables, shell variables, proxy variables, or arbitrary config variables. On Windows, some processes require system variables such as `SystemRoot`; do not blindly wipe the environment without understanding runtime requirements. Keep only necessary variables with deployment-controlled values.

The working directory should be a fixed directory where users cannot write configuration files that the program might load automatically. Avoid running from upload directories or an indeterminate current directory.

## 10. Use stdin Instead of Packing Large Data into Arguments

If a tool supports `stdin`, passing content through an input stream may be preferable to command-line arguments:

- Avoids command-line length limits.
- Keeps content out of process listings where arguments could be exposed.
- Eliminates quoting long strings.
- Allows streaming data and applying backpressure.

However, `stdin` is only a data transport channel; it does not automatically validate or sanitize content. If the target program treats `stdin` as a script, query, or config file, the content can still control program behavior. Use it only when the tool's `stdin` protocol is well understood and data is validated against the corresponding schema.

Do not pass secrets via command-line arguments if avoidable, because process arguments can appear in process inspections, diagnostic dumps, or system logs. Prefer secret stores, file descriptors/handles, or credential mechanisms supported by the tool.

## 11. Timeouts, Output, and Resource Limits

A process running without a shell can still hang, consume CPU, allocate excessive memory, spawn many child processes, or write unbounded output. Set independent limits:

| Limit | Purpose |
|---|---|
| Timeout/deadline | Terminate processes that do not finish on time |
| Cancellation | Stop when the client request is cancelled |
| Output cap | Prevent unbounded reading of stdout/stderr into RAM |
| Input size cap | Prevent sending oversized data outside the contract |
| Concurrency cap | Limit simultaneous processes |
| CPU/memory limit | Constrain process resources via OS/container |
| File/storage quota | Prevent unbounded creation of temp or output files |
| Process tree control | Terminate child processes as well on timeout when appropriate |
| Network policy | Prevent tools from accessing the network if unnecessary |

On timeout, determine whether the process has child processes and whether the API terminates the entire process tree or only the parent process. On supporting operating systems, use process groups, job objects, containers, or equivalent mechanisms to stop the process tree. Do not assume killing the parent process automatically terminates all child processes.

Read stdout and stderr in a way that does not fill the pipe. If a process writes too much data while the application is not reading, the process can block on a full pipe. Read concurrently, cap byte counts, or redirect to quota-limited temporary files with cleanup. Do not log unbounded raw output.

## 12. Execution Privileges and Process Isolation

Child processes run with the privileges of the application account unless configured otherwise. If that account can read secrets, write production data, or access internal networks, a flaw in the invoked tool can expand the impact.

Apply least privilege:

- Use a dedicated service account for the task.
- Grant read/write permissions only on necessary directories.
- Do not mount secrets or sensitive directories unless required.
- Restrict network egress.
- Use containers, sandboxes, or appropriate OS security boundaries.
- Enable CPU, memory, process count, and file descriptor/handle limits.
- Do not run as administrator/root without an explicit requirement.
- Separate untrusted file-processing tools from request-serving processes when risk is high.

For tools handling untrusted files, consider an isolated worker pool, bounded queues, and task deadlines. Do not allow synchronous requests to spawn unbounded new processes.

## 13. Treat Exit Codes, stdout, and stderr as Untrusted Data

Exit codes indicate status per the program's contract, but do not assume only `0` and `1` exist or that all errors mean the same thing. Read the tool's documentation, map exit codes to application errors, and do not expose raw `stderr` directly to users.

`stdout` and `stderr` can also contain content from files, usernames, or external systems. When logging:

- Limit length.
- Redact tokens, sensitive paths, and personal data.
- Escape CR/LF and control characters to prevent log injection.
- Attach request ID and process task ID.
- Do not log full input files or payloads.
- Do not use output as a subsequent command without parsing and validating it.

When displaying to users, encode according to HTML or JSON context as appropriate. Do not render `stderr` as trusted HTML.

## 14. Scenarios Where Shells Should Be Replaced with APIs

### File System

Instead of invoking copy or remove commands, use filesystem APIs with verified paths. APIs offer clearer control over file handles, permissions, errors, and symlinks. Do not use shell globs to select user-controlled files.

### HTTP and Downloads

Use an HTTP client with timeouts, redirect policies, TLS validation, response size limits, and cancellation. Invoking `curl` via a shell adds a quoting layer and makes controlling redirects or output harder.

### Databases

Use drivers with prepared statements and transactions. Do not call database CLIs with concatenated query strings. Parameter binding separates data from SQL syntax; authorization and query limits are still needed.

### Archives and Extraction

Use archive libraries to check entry paths, decompressed sizes, entry counts, and symlinks. Do not extract untrusted archives into arbitrary directories using shell commands. Defend against zip slip, decompression bombs, and file overwrites.

### Crypto and Hashing

Use runtime crypto APIs for hashing, signature verification, and encryption. Do not concatenate secrets or input data onto a crypto CLI command line when standard APIs meet requirements.

### Image/PDF Conversion

Prefer maintained libraries. If a native converter is required, run a fixed executable in a sandbox without a shell, enforcing file size, time, memory, and output limits. Do not treat MIME types or file extensions as proof that a file matches the declared format.

## 15. When a Shell Is Truly Unavoidable

Some legacy systems or specialized workflows may offer only a shell interface. This requires architectural approval and risk mitigation:

1. Use only one explicitly identified shell and platform.
2. Never concatenate untrusted input directly into command text.
3. Use an official quoting/escaping library for that exact shell if an argument array cannot be used.
4. Better yet, create a fixed reviewed script in source code and pass data via `stdin` or a schema-validated input file.
5. Do not let users control commands, options, redirects, output paths, or shell flags.
6. Run with minimal privileges and a fixed environment.
7. Enforce timeouts, output limits, concurrency limits, and process-tree controls.
8. Include dedicated tests for quoting, Unicode, whitespace, quotes, and control characters on that exact shell.
9. Document why an API cannot replace it and identify the maintenance owner.
10. Re-review when changing the OS, shell version, or process invocation method.

There is no universal escape function for all shells. If exact parser and quoting rules cannot be determined, do not build a custom quoting layer using string replacement. Change the design to eliminate the shell or pass data through a non-command-syntax channel.

## 16. Security Testing

Testing should cover both the process invocation structure and the target program's behavior.

| Test Category | Data/Scenario | Expected Outcome |
|---|---|---|
| Shell metacharacters | Input with shell special characters | Passed as data or rejected by validation; no new command created |
| Quotes/whitespace | Spaces, quotes, and Unicode | Argument boundaries remain unchanged |
| Argument beginning with dash | Operand starting with a hyphen | Not interpreted as an unintended option |
| Executable selection | Request attempts to supply program name | Rejected; executable remains fixed configuration |
| Path traversal | Path escaping storage root | Rejected after canonicalization and boundary check |
| Symlink | Path pointing through a symbolic link | Cannot escape permitted area |
| Environment | Request attempts to alter env vars | Does not affect child process environment |
| Working directory | Request attempts to choose `cwd` | `cwd` remains fixed directory |
| Timeout | Tool hangs or runs too long | Process and child processes terminated per policy |
| Output flood | Tool writes massive stdout/stderr | Output capped, memory not exhausted |
| Cancellation | Client disconnects | Process cancelled and resources cleaned up |
| Exit code | Tool returns error code | Mapped to appropriate application error |
| Logging | `stderr` contains CR/LF or sensitive data | Logs escaped, bounded, and redacted |
| Concurrency | Multiple requests invoke tool simultaneously | Semaphore/queue enforces process limit |

Use mock executables or controlled test helpers to verify argument boundaries and environment. There is no need to run destructive payloads or arbitrary commands. In integration tests, use fixture files and isolated temporary directories; never run against production data.

### Checking Argument Boundaries

A test helper can record each received argument in JSON or another structured format. Send inputs containing spaces, quotes, Unicode, and hyphens to confirm each value remains a single argument in the expected position. Verify the executable path, `cwd`, and environment against the allowlist.

Do not assert only on a final command string, as non-shell APIs may not construct such a string. Inspect the actual argument list received by the process or use a stub process for observation.

## 17. Implementation Checklist

- [ ] Searched for direct APIs or libraries for the task before considering a shell.
- [ ] No untrusted data concatenated into command strings.
- [ ] When a process is needed, the executable is an application-controlled fixed path.
- [ ] Argument array used and shell disabled.
- [ ] Data validated against tool semantics, not solely shell syntax.
- [ ] End-of-option parsing delimiter used when supported by the tool; not treated as validation.
- [ ] Requests cannot choose executables, arbitrary options, `cwd`, or environment.
- [ ] Paths canonicalized, boundary-checked, and symlinks/races handled.
- [ ] Environment and working directory restricted.
- [ ] Large/sensitive data passed via `stdin` or file handles if supported by the tool.
- [ ] Timeouts, cancellation, output caps, and concurrency caps configured.
- [ ] Process trees, CPU, memory, files, and network appropriately constrained.
- [ ] `stdout`/`stderr` treated as untrusted data and never logged verbatim without bounds.
- [ ] Process runs under a least-privileged service account.
- [ ] Tests cover argument boundaries, paths, options, timeouts, cancellation, and output floods.
- [ ] If a shell is unavoidable, rationale, specific shell, appropriate quoting library, and separate review are documented.

Preferring APIs without a shell keeps data separate from command syntax, reduces reliance on quoting rules, and clarifies access control per operation. When calling an external program is necessary, use a fixed executable with an argument array, without a shell, and restrict paths, environment, privileges, execution time, output, and resources. This reduces command injection and argument injection while preserving the ability to integrate system tools when truly needed.
