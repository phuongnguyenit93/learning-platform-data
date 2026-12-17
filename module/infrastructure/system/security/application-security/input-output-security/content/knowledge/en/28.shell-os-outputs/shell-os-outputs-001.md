# Do Not Pass Input Directly into Shell Commands

## Objectives

Applications sometimes need to invoke an operating system program to process images, compress files, generate reports, run converters, or perform administrative tasks. Risk arises when user-controlled data is concatenated into a command string and passed to a shell or command interpreter. The shell can parse delimiters, redirections, pipelines, environment variables, and control syntax as part of the program. Data intended to be a filename or parameter can be interpreted as a different command or operation.

The preferred measure is not to invoke a shell if a library API or operating system API can perform the work. If running a process is genuinely necessary, select a fixed executable, pass individual arguments via an API that does not launch a shell, validate values against a schema and allowlist, restrict process privileges, and treat output as untrusted data.

Removing the shell eliminates only one parsing layer. The target program can still interpret an argument starting with a hyphen as an option, resolve paths relative to the current directory, read environment variables, or interpret content according to its own language. Therefore, it is necessary to defend against shell injection as well as argument injection, path confusion, and child process privilege abuse.

After this lesson, learners can:

1. Explain how shell injection occurs when data is concatenated into a command string.
2. Distinguish shell injection from argument injection and path injection.
3. Prefer library APIs or operating system APIs over shell commands.
4. Invoke a fixed executable with a separated argument list and the shell disabled.
5. Control the executable path, options, file paths, working directory, and environment.
6. Restrict privileges, execution time, resources, and output of a child process.
7. Treat stdout, stderr, and exit codes as untrusted data.
8. Test cases involving whitespace, special characters, unusual paths, and unexpected options.

## 1. Why Is Concatenating Input into Shell Commands Dangerous?

### 1.1. The Shell Parses Syntax Before Running the Program

When an application runs a command through a shell, data typically passes through at least two interpretation steps:

1. The shell parses the command string into an executable, arguments, pipelines, redirections, expansions, and control structures.
2. The target program continues parsing arguments according to its own syntax.

A string that the application assumes is a filename can be interpreted by the shell as syntax. As a result, it can change the number of commands executed, the executable invoked, where output is written, or how data is routed through a pipeline.

Dangerous example:

~~~javascript
const command = "image-tool --input " + userFile;
exec(command);
~~~

If `userFile` contains whitespace or characters meaningful to the shell, argument boundaries can shift. Adding quotes around the string is also not a universal solution because escaping and quoting rules differ across POSIX shells, cmd.exe, PowerShell, and individual programs.

### 1.2. Shell Injection Can Trigger Unintended Operations

When input is interpreted as syntax, an attacker can attempt to make the process perform additional operations, change options, redirect output, or access other resources within the process's privileges.

Impact depends on:

- The privileges of the account running the application.
- The invoked executable and any further programs it can launch.
- The working directory and filesystem access permissions.
- Environment variables and `PATH`.
- Network access, secrets, and credentials.
- Data content and the parser used by the target program.
- How the application handles output and errors.

If a web process runs with elevated privileges, a command injection flaw can affect far more resources than the original feature. Do not consider a command safe merely because it invokes a familiar tool.

### 1.3. The Shell Is Not the Only Dangerous Boundary

A single input can pass through multiple parsers:

~~~text
HTTP request
    |
    v
Application validation
    |
    v
Process API
    |
    v
Operating system process creation
    |
    v
Optional shell or command interpreter
    |
    v
Target program argument parser
    |
    v
File format / template / expression parser
~~~

Each parser has its own rules. A value that is safe in one parser is not necessarily safe in the next parser. Do not rely on a single escaping mechanism to protect every layer.

## 2. Distinguishing Shell Injection and Argument Injection

### 2.1. Shell Injection

Shell injection occurs when an application places untrusted data into a command string parsed by a shell. The data can alter the command structure, append commands, or change redirection.

Common causes:

- Using an API that executes a command string with a shell.
- Concatenating request data into a command string.
- Using shell script templates with unvalidated variables.
- Invoking cmd.exe, PowerShell, sh, or bash with dynamic command text.
- Using `Invoke-Expression` or an equivalent mechanism to execute strings.

### 2.2. Argument Injection

Argument injection can occur even when the shell is disabled. The application passes a single argument properly, but the target program interprets that value as an option, subcommand, or custom syntax.

For example, a filename starting with a hyphen can be interpreted by a tool as an option. A value passed to an option can cause the program to enable another mode, read a different file, or write output to an unexpected location.

Therefore, a separated argument list is an important control, but it is not sufficient by itself. You must understand how the target program interprets each argument.

### 2.3. Path Injection and Option Confusion

User-supplied paths can contain parent directory components, separators, special device names, or symlinks pointing outside the intended area. Even without a shell, the target program can open or write a file different from the one the application intended.

Option confusion occurs when data is placed in a position where the target program interprets it as a flag or option. Using an end-of-options marker such as `--` can help with some programs, but not every program supports or handles it the same way.

| Vulnerability Type | Interpreting Parser or Component | Primary Control |
|---|---|---|
| Shell injection | Shell or command interpreter | Avoid shell; never concatenate command strings |
| Argument injection | Target program's argument parser | Separated arguments, allowlist, and option validation |
| Path injection | Filesystem API or target program | Resolve/canonicalize path, enforce root boundary, check symlinks |
| Environment injection | Runtime and child process | Minimal environment, disallow arbitrary env keys/values |
| Output injection | Logs, terminal, HTML, or downstream parser | Bound and encode output according to context |

## 3. Prefer APIs Over Command Execution

### 3.1. Use Libraries Directly Whenever Possible

Before invoking a process, check whether the functionality is available through a runtime API or a maintained library.

Examples:

- Use an image library to resize instead of invoking a command-line tool.
- Use a compression API to create archives instead of constructing a `zip` command.
- Use a filesystem library to read, write, rename, or delete files.
- Use a crypto API to hash or sign data.
- Use a maintained PDF or document library instead of running arbitrary commands.
- Use system APIs to retrieve process information or metadata.

Dedicated APIs generally allow passing data with explicit types and parameters, reducing the number of parsers traversed. Even so, libraries must still be kept updated, resource-bounded, and used properly.

### 3.2. When Is a Child Process Needed?

Invoking a separate executable may be necessary when:

- Only that tool supports a specific format or device.
- A specialized worker is operated independently.
- The task requires separate isolation or resource quotas.
- The organization has standardized an executable with a clear contract.
- A legacy program cannot yet be replaced with an API.

In these cases, process invocation must be a designed boundary, not an ad-hoc string-concatenation utility in arbitrary controllers.

### 3.3. Build a Wrapper with a Clear Contract

Instead of letting every module call the process API directly, create a dedicated wrapper or service. The wrapper accepts typed data, checks permissions and schema, maps to a fixed executable and fixed arguments, applies quotas, and normalizes results.

For example, an image conversion service can accept:

- A verified Asset ID.
- An output format belonging to a supported enum.
- Width and height within allowed bounds.
- A server-generated output location.

It does not accept raw commands, executable paths, option strings, or environment maps from the request.

## 4. Invoke Executables with Separated Arguments

### 4.1. Do Not Pass Command Strings Through a Shell

In Node.js, the `exec` API runs commands through a shell. The `execFile` or `spawn` APIs can invoke an executable directly when the shell is disabled. Use a fixed executable path and pass arguments as an array.

Illustrative pattern:

~~~javascript
import { execFile } from "node:child_process";

const executable = "/usr/local/bin/image-tool";

const args = [
  "--input",
  validatedInputPath,
  "--output",
  serverGeneratedOutputPath,
  "--format",
  allowedFormat
];

execFile(
  executable,
  args,
  {
    shell: false,
    cwd: controlledWorkingDirectory,
    env: minimalEnvironment,
    timeout: 15000,
    maxBuffer: 1024 * 1024
  },
  (error, stdout, stderr) => {
    if (error) {
      handleProcessFailure(error);
      return;
    }

    handleBoundedOutput(stdout, stderr);
  }
);
~~~

Examples must be adapted to the actual library and operating system. The key points are that the executable is chosen by the application, each argument is a separate array element, the shell is disabled, the working directory and environment are controlled, and timeouts and buffer limits are enforced.

Do not replace the executable with a user-supplied value. Do not join `args` into a single string and pass it to another API.

### 4.2. Python Example

In Python, use `subprocess` with an argument list and `shell=False`:

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/local/bin/image-tool",
        "--input",
        validated_input_path,
        "--output",
        server_generated_output_path,
        "--format",
        allowed_format,
    ],
    shell=False,
    cwd=controlled_working_directory,
    env=minimal_environment,
    timeout=15,
    check=True,
    capture_output=True,
    text=True,
)
~~~

Do not use a command string containing dynamic input with `shell=True`. If passing data via `stdin`, do so only when the program has a contract to read from `stdin`; still enforce size, timeout, and format limits.

### 4.3. .NET Example

In modern .NET, `ProcessStartInfo.ArgumentList` allows adding individual arguments and avoids manually concatenating the command line:

~~~csharp
var startInfo = new ProcessStartInfo
{
    FileName = "/usr/local/bin/image-tool",
    WorkingDirectory = controlledWorkingDirectory,
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

startInfo.ArgumentList.Add("--input");
startInfo.ArgumentList.Add(validatedInputPath);
startInfo.ArgumentList.Add("--output");
startInfo.ArgumentList.Add(serverGeneratedOutputPath);
startInfo.ArgumentList.Add("--format");
startInfo.ArgumentList.Add(allowedFormat);

using var process = Process.Start(startInfo);
~~~

You must still read stdout and stderr, apply timeouts, bound output, terminate the process on expiration, and check the exit code. Do not manually quote each argument and join them into `ProcessStartInfo.Arguments` when the `ArgumentList` API is available.

### 4.4. Understand the Limits of Argument Arrays

An argument array eliminates shell parsing when the API genuinely invokes the process directly. However, the target program still has its own parser. It can interpret an argument as an option, expression, file pattern, template, or script.

Therefore:

- Do not let input determine the executable name.
- Do not let input determine arbitrary options or subcommands.
- Validate values by type and allowlist.
- Use an option terminator such as `--` if the tool supports it and the position is appropriate.
- Do not assume `--` protects every tool or every argument.
- Read the executable's documentation and test the actual parser.

## 5. Control Executables, Options, and Subcommands

### 5.1. The Application Must Determine the Executable Path

Do not accept program names or executable paths from requests. If the application needs to choose among multiple tools, map a business enum to configured fixed paths.

Prefer absolute paths to installed executables with restricted write permissions. If referencing an executable name via `PATH`, resolution can change depending on the environment, working directory, or modified `PATH`. Do not allow users to write into the directory containing the executable or directories prioritized in `PATH`.

On Windows, also evaluate executable lookup mechanisms, file extensions, and DLL/dependency search directories. Do not rely on short names or the current directory when a verified path can be used.

### 5.2. Options and Subcommands Must Be in an Allowlist

Do not let users send raw option strings. Instead of accepting a field like `extraArgs`, design typed inputs:

| Business Input | Allowed Values | Application-Generated Argument |
|---|---|---|
| Output format | png, webp | `--format` and the corresponding value |
| Quality | Integer within a defined range | `--quality` and the validated number |
| Resize mode | fit, crop | `--mode` and the corresponding value |
| Metadata policy | strip, preserve-approved | Fixed option per policy |

Do not accept unfamiliar flags merely because they have valid syntax. Do not let users enable overwrite, execute, recursive, network, or plugin modes if the feature does not require them.

### 5.3. Values Starting with a Hyphen

Even when passed as a separate argument, a value can be interpreted by a tool as an option. If the program supports `--` to end the option list, place it before positional arguments according to the tool's documentation.

Conceptual example:

~~~text
file-tool --safe-mode -- input-file-name
~~~

The `--` marker is not universal across all executables. Some programs do not support it, some place delimiters differently, and some use custom parsers. If no end-of-options mechanism exists, accept only server-generated identifiers or filenames within a controlled directory rather than arbitrary strings.

### 5.4. Disallow Raw Extra Arguments

An API that accepts an `args` list from the client can still lead to argument injection. Clients can add options the endpoint did not anticipate. Accept separate business fields, validate each field, and let the server construct the argument array.

If advanced functionality is needed, define a specific schema and allowlist. Do not expose a generic `command`, `flags`, `args`, or `shellOptions` field to users.

## 6. Handle Paths and Files Safely

### 6.1. Do Not Concatenate Paths from Input

Do not construct paths by concatenating a root directory with an arbitrary string and assuming it stays inside the root directory. Path separators, parent directory components, drive prefixes, UNC paths, or device syntax can alter the target location.

Procedure:

1. Accept an asset ID or file ID instead of a raw path whenever possible.
2. Look up the file in database or storage metadata with authorization checks.
3. Determine the server-managed root directory.
4. Resolve the path using the appropriate filesystem API.
5. Verify that the resulting path lies within the permitted root according to platform rules.
6. Check symlinks/reparse points and access permissions according to the threat model.
7. Open the file via an appropriate API and avoid a time gap between check and use when possible.
8. Do not use a client-supplied path directly as an output path.

### 6.2. Canonicalization Must Follow the Filesystem

Path normalization differs between POSIX and Windows. Windows has drive letters, UNC paths, different separators, filesystem-dependent case behavior, and special device names. POSIX has symlinks and mount points. Do not use a single regex to validate path safety across all operating systems.

Use the platform's path/filesystem libraries, but remember that resolving a path does not eliminate race conditions by itself. If an attacker can swap a symlink between the check and opening the file, prior string checks may be insufficient. Prefer file handles, directory-relative APIs, or storage abstractions with explicit permissions when the threat model requires it.

### 6.3. Use Server-Generated Storage Names

For uploaded files or temporary files:

- Generate random object keys or internal IDs.
- Store the original name as separate metadata if needed.
- Do not use the original name as an executable argument if unnecessary.
- Do not allow files to be written into directories containing executables or scripts.
- Create isolated temporary directories with minimal permissions.
- Delete temporary files according to lifecycle rules and only within controlled directories.

A filename displayed to users and a storage object key are two distinct concepts.

## 7. Control Environment, Working Directory, and File Descriptors

### 7.1. Minimal Environment

Child processes typically inherit the environment from the application. The environment can contain `PATH`, `HOME`, `TEMP`, locale, proxy, tokens, credentials, or variables that alter tool behavior.

Do not pass the entire environment if the executable only requires a few variables. Build a minimal environment with server-controlled values. Do not accept arbitrary environment variable names or values from requests. Do not pass secrets on the command line because command lines can appear in process listings or diagnostics.

If the executable requires credentials, use a secret injection mechanism appropriate for the runtime and operating system, with restricted permissions and short lifetimes. Avoid logging secrets or putting them in error messages.

### 7.2. Fixed Working Directory

Do not use a user-selected working directory. A program may read relative files, write output, or search for configs/plugins from the current directory. Set `cwd` to a job-specific temporary directory or a managed directory with appropriate permissions.

Do not allow users to write files into `cwd` or directories where the executable searches for configs, plugins, or dependencies.

### 7.3. Standard Input, Output, and Error

Redirect stdin/stdout/stderr as needed so unintended terminals or handles are not inherited. Do not pass arbitrary data to `stdin` if the program can interpret it as a script, expression, or command language.

Limit the amount of data sent to `stdin` and the amount of output read back. If output exceeds the limit, stop or truncate according to policy and mark the job as failed; do not buffer unboundedly in memory.

## 8. Restrict Child Process Privileges and Resources

### 8.1. Least Privilege

Run the process under an identity with the minimum privileges required for the task. Do not run a web application or file-processing tool under an administrator/root account merely because it needs access to a directory.

Separate file-processing tasks from the web process when appropriate. Workers should only read specific inputs, write outputs to an isolated area, and have no access to secrets or other tenants' data. Use filesystem permissions, containers, sandboxes, or OS isolation appropriate for the platform.

### 8.2. Timeouts and Process Cancellation

Every task needs a deadline. On expiration:

- Terminate the child process.
- Terminate or kill the process tree/job object according to the platform if the program can spawn child processes.
- Clean up temporary files safely.
- Mark the job as timed out.
- Do not hold request threads indefinitely.
- Record the request ID and duration without logging sensitive data.

On POSIX, sending a signal only to the parent PID may not stop the entire process tree. A process group or job management mechanism may be required. On Windows, consider Job Objects to manage child processes as a group. Use runtime APIs and policies to ensure timeouts take real effect.

### 8.3. Resource Limits

Restrict CPU, memory, file size, open file descriptors, process count, network access, and duration depending on the task. File-processing tools can be driven by crafted inputs to exhaust resources even without shell injection.

If network access is unnecessary, block egress for workers. If writing outside the output directory is unnecessary, restrict filesystem access. If spawning additional processes is unnecessary, use sandboxes or policies to prevent it.

### 8.4. Do Not Use Privilege Escalation

Do not invoke `sudo`, `runas`, or elevation mechanisms based on request data. If a task requires special privileges, isolate it into a narrow service with an explicit API and authorization, without allowing callers to pass arbitrary commands to that service.

## 9. Different Operating Systems and Command Interpreters

### 9.1. POSIX Shells

`sh`, `bash`, and similar shells have distinct quoting, expansion, command substitution, globbing, pipeline, and redirection rules. Do not use manual shell escaping as a general measure. A quoting technique valid in one shell or context can fail in another shell.

Prefer calling the executable directly via an exec-style API. If running a script is unavoidable, the script must be fixed, reviewed, and never concatenate input into command text. Pass data via arguments or `stdin` according to an explicit schema and treat it purely as data inside the script.

### 9.2. Windows Command Interpreters

`cmd.exe` and PowerShell have different parsers. Quotes, carets, percent expansion, variable expansion, pipelines, and escaping differ from POSIX shells. Quoting correctly once at the application layer does not guarantee correct arguments when passing through multiple layers such as `cmd.exe`, PowerShell, batch files, and executables.

Avoid building dynamic strings for `cmd.exe /c`, `powershell -Command`, or `Invoke-Expression`. If PowerShell is required, prefer controlled fixed scripts, pass data via parameters or structured input per contract, and restrict execution policy and privileges. Do not let users supply script text.

### 9.3. Batch Files and Script Wrappers

Some Windows APIs process `.bat` or `.cmd` files through the command interpreter. Do not assume `shell: false` means every invoked file type bypasses the shell. Verify the runtime behavior and executable type.

Whenever possible, invoke native executables directly. If a wrapper script must be used, keep the script content fixed, verify its path, and pass parameters in a documented manner. Do not generate temporary scripts from user input and execute them.

### 9.4. Do Not Manually Quote Command Lines

On Windows, process creation may accept a command-line string that the runtime and target program interpret according to their own rules. `ArgumentList` helps the runtime build a proper command line and reduces manual quoting mistakes, though the target program may still have its own parser.

On POSIX, `execve`-style APIs pass the executable and `argv` separately, bypassing the shell when invoked directly. Use the appropriate OS abstraction and test against the actual target executable.

## 10. Do Not Let Data Dictate Command Languages

Some programs accept input content that is not just a filename, but an expression, template, filter, query, or script. Passing data via an argument array does not stop the target program from interpreting it as its own language.

Risky examples:

- Search tools accepting user-supplied regexes.
- Document converters accepting template expressions.
- Image tools accepting filter strings.
- SQL clients or database CLIs accepting query text.
- Shell scripts receiving an argument and passing it to `eval`.
- Archive tools accepting file pattern lists or extraction paths.

Controls:

- Use typed APIs instead of expression strings.
- If expressions must be accepted, use a restricted grammar and dedicated parser.
- Do not use `eval` or equivalent mechanisms.
- Allowlist operations and options.
- Limit length, depth, and complexity.
- Check paths and permissions on every resource.
- Do not forward unvalidated arguments to another shell or interpreter.

Do not stop your evaluation at the process API. Trace the data all the way to the final parser.

## 11. Handling stdout, stderr, and Exit Codes

### 11.1. Process Output Is Also Untrusted Data

Child processes can print data derived from inputs, filenames, parser errors, or external service responses. Do not display stdout/stderr directly in HTML, terminal logs, or dashboards without context-appropriate encoding.

If output goes into HTML, use text rendering or output encoding. If it goes into logs, strip or encode control characters and limit length to prevent log forging. If it goes into JSON, use a JSON serializer.

### 11.2. Do Not Return Raw Errors to Clients

`stderr` can contain:

- Internal paths.
- Usernames or hostnames.
- Command lines and arguments.
- Version details.
- File contents or sensitive data.
- Stack traces or configuration details.

Return a short business error with a request ID. Keep necessary diagnostics in access-controlled and redacted logs. Do not return command strings or raw `stderr` over the API.

### 11.3. Validate Exit Codes and the Output Contract

Do not check only whether the process finished. Verify:

- Whether the exit code is among documented success statuses.
- Whether the output file exists in the destination directory.
- Whether the output file conforms to expected format and limits.
- Whether the output size is reasonable.
- Whether the content can be re-parsed by an appropriate library.
- That no unexpected files were created.
- Whether the job completed within its deadline.

Do not consider output trustworthy simply because the executable returned exit code 0. Validate output content against the contract and scan or post-process it if needed.

## 12. Logging and Auditing for Process Invocations

Structured logs should record sufficient metadata for investigation:

- Request ID or job ID.
- Business task name, without necessarily recording the raw command.
- Configured executable ID.
- Tool version.
- Caller/service identity and tenant.
- Requested output type.
- Duration, exit code, timeout, or cancellation status.
- Input/output sizes and validation results.

Do not log:

- Raw command strings containing user data.
- Secrets, tokens, or sensitive environment variables.
- Full, unbounded stdout/stderr.
- Private file contents or payloads if unnecessary.
- Sensitive paths that could expose topology or user data.

If auditing arguments is required, map them to normalized, redacted, and length-bounded business fields. Do not concatenate arbitrary input into a log line because control characters can cause log injection.

## 13. End-to-End Example: Generating a Thumbnail from an Uploaded Image

An endpoint receives an image and requests thumbnail generation. Secure design:

1. Authenticate the user and verify upload permissions for the resource/tenant.
2. Limit request size and file count.
3. Store the upload in quarantine with a server-generated object key.
4. Verify file signature, decode with an image library, and enforce pixel/frame limits.
5. If the library offers a suitable resize API, prefer that API.
6. If an executable must be called, choose a configured absolute path; never take the executable from the request.
7. Generate input and output paths inside a server-managed isolated job directory.
8. Select the format from a supported enum.
9. Call the process API with an argument array, `shell=false`, and a minimal environment.
10. Apply timeouts, output buffer limits, CPU/memory quotas, and cancellation.
11. Verify the exit code, output file, format, and size.
12. Re-encode or parse the output per policy before publishing.
13. Move the output to object storage and attach owner/tenant metadata.
14. Delete temporary files within the proper root and record an audit event without payload data.

Do not pass the original filename, raw URL, option string, or command from the client. Do not grant the process read access to arbitrary files or network access if it only needs to convert an image.

## 14. Testing and Acceptance Criteria

### 14.1. Testing Shell and Argument Boundaries

| Test Case | Expected Result |
|---|---|
| Input with spaces | Remains a single argument or is rejected by schema |
| Input with quotes or shell metacharacters | Does not alter process invocation structure |
| Input with newlines or control characters | Rejected or handled per contract |
| Value starting with a hyphen | Not interpreted as an unintended option |
| Client-supplied executable path | Not accepted |
| Option/subcommand outside allowlist | Rejected |
| Raw `extraArgs` | Not supported |
| `shell` disabled | No unintended intermediate command interpreter |
| Windows batch/script path | Actual behavior verified; do not assume `shell: false` is sufficient |
| POSIX direct execution | `argv` passed separately without a shell |

### 14.2. Testing Paths and Environment

- Paths containing parent directory components.
- Absolute paths, UNC paths, drive paths, or cross-platform separators.
- Symlinks or reparse points pointing outside the root.
- Non-existent files or files swapped between validation and open.
- Working directory containing fake config files or executables.
- Modified `PATH` or environment variables.
- Output path colliding with input or pointing outside the job directory.
- Process attempting to read files or access the network outside its permissions.

Results must ensure the process operates only on verified resources within permitted boundaries.

### 14.3. Testing Resources and Output

- Process exceeds timeout.
- Process spawns child processes.
- Very large stdout/stderr.
- Output contains control characters or sensitive content.
- Error exit codes.
- Success exit code with missing or malformed output.
- Output file exceeding size or pixel limits.
- Worker cancelled or application restarted mid-job.
- Temporary files cleaned up within the proper root without deleting unrelated files.

### 14.4. Acceptance Criteria

Ready for release when:

- Library APIs are preferred and the rationale for process invocation is documented.
- No untrusted input is concatenated into command strings.
- Executables and working directories are server-controlled.
- Arguments are passed separately; shell is disabled when the API supports direct execution.
- Options, subcommands, formats, and dynamic values have allowlists/schemas.
- Paths are resolved and restricted within permitted boundaries.
- Environment is minimal and contains no unnecessary secrets.
- Processes run with least privilege, timeouts, and resource limits.
- Process trees are managed on timeout/cancellation.
- stdout/stderr are bounded, redacted, and context-encoded.
- Exit codes and output files are validated against the contract.
- Integration tests cover the actual runtime and operating system.

## 15. Common Pitfalls

- **Concatenating input into command strings:** the shell can interpret data as syntax.
- **Merely adding quotes around input:** quoting differs across shells and can be broken in downstream parsers.
- **Manual shell escaping:** error-prone by context and fails to protect the tool's argument parser.
- **Assuming argument arrays solve everything:** the target program can still interpret input as options or expressions.
- **Letting clients select the executable:** turns the endpoint into an arbitrary program launcher.
- **Letting clients pass raw args:** opens option injection and alters tool behavior.
- **Forgetting option terminators:** filenames starting with a hyphen may be parsed as options.
- **Assuming `--` always works:** not all programs support or handle it identically.
- **Uncontrolled `PATH`:** can invoke a different executable than intended.
- **Client-chosen `cwd`:** the tool can read configs or write files in unexpected locations.
- **Concatenating paths from requests:** can enable path traversal or escaping the root.
- **Checking paths only before opening:** symlinks or races can change the target.
- **Inheriting the full environment:** the process can receive unnecessary secrets or configuration.
- **Running as administrator/root:** amplifies impact when tools or inputs are flawed.
- **Not managing process trees:** child processes can continue running after timeout.
- **Unbounded output buffering:** stdout/stderr can exhaust memory.
- **Returning `stderr` to clients:** can expose paths, commands, secrets, or configuration.
- **Trusting exit code 0:** output must still be validated against the contract.
- **Ignoring internal tool parsers:** arguments may be templates, regexes, filters, or scripts.
- **Unit testing only:** must test across the real process runtime, proxies, OS, and tools.

## 16. Review Checklist

Before implementing OS process invocation functionality, confirm:

- [ ] Investigated using a library/API instead of an executable.
- [ ] Documented business justification and owner for process invocation.
- [ ] No untrusted data concatenated into shell command strings.
- [ ] No shell interpreter or `eval` used with dynamic command text.
- [ ] Executable path is a constant or server-managed allowlist.
- [ ] Arguments are passed as discrete elements, never joined into a string.
- [ ] No raw `extraArgs`, executable, option, or subcommand accepted from clients.
- [ ] Argument values are validated for type, length, and allowlist compliance.
- [ ] Option injection handled, including values starting with a hyphen.
- [ ] Verified whether the tool supports an option terminator if used.
- [ ] Input files referenced via asset IDs or verified paths.
- [ ] Paths canonicalized per platform and restricted within permitted roots.
- [ ] Symlinks/reparse points and race conditions evaluated.
- [ ] Working directory and temporary directory are server-managed.
- [ ] Minimal environment; `PATH` and dependency search are not client-controlled.
- [ ] Secrets are not placed on command lines or in logs.
- [ ] Process runs with least privilege and minimal filesystem/network access.
- [ ] Timeouts, resource limits, cancellation, and process-tree management in place.
- [ ] `stdin`, `stdout`, and `stderr` redirected/bounded per contract.
- [ ] Output validated, redacted, and context-encoded.
- [ ] Exit code, output file, and result format verified.
- [ ] Tested on target OS and runtime, including Windows/POSIX if both are supported.

Untrusted data must always remain data when an application invokes a process. Prefer dedicated APIs; if an executable must be run, select a fixed program, pass separated arguments, disable the shell, validate options and paths, restrict the environment and process privileges, and verify output. This approach addresses both command injection and argument injection and reduces the risk of a utility task becoming an arbitrary command execution path or out-of-scope resource access.
