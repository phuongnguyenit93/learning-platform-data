# Separating Arguments Instead of Concatenating Command Strings

Applications frequently need to invoke operating system programs to process images, create archives, export reports, scan files, or perform operational tasks. When commands are constructed by concatenating strings containing user data and passing that string to a shell, characters in the input can be interpreted by the shell as operators, redirections, command substitutions, or another command. This is command injection.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Outputs for Shell and Operating System** chapter and focuses on passing commands and parameters as separated arguments. Instead of building a complete command string, the application selects a fixed executable and passes an argument array through a process API with the shell disabled. This keeps data in the role of an argument, though executable/option allowlisting, semantic validation of each argument, privilege restriction, and resource controls remain necessary.

## 1. Why Is Command String Concatenation Dangerous?

A shell does more than split commands on spaces. It also interprets syntax such as:

- Command separators and pipelines.
- Input/output redirections.
- Command substitution and variable expansion.
- Wildcards/globbing and word splitting.
- Quotes, escapes, and expression grouping.
- Conditional operators, backgrounding, and subshells.

When input is concatenated into a shell string, data can become syntax. The following is an unsafe pattern:

~~~js
import { exec } from "node:child_process";

// UNSAFE: userFile is concatenated into the command string.
exec("image-tool --resize 640 " + userFile);
~~~

If `userFile` contains characters meaningful to the shell, the shell can split it into multiple tokens or interpret it as another construct. Stripping a few characters such as semicolons is insufficient because shells support many syntax mechanisms and escaping rules.

Command injection can occur even when input looks like a filename, URL, archive name, or filter value. Data does not need to contain a complete command; it only needs to alter how the shell parses the command constructed by the application.

## 2. Distinguishing Executables, Arguments, and Shell Syntax

When spawning a process, distinguish three concepts:

| Component | Meaning | Who Should Control It? |
|---|---|---|
| Executable | The program launched by the OS, such as an installed binary. | The application or trusted deployment configuration. |
| Argument | Values passed to the program as discrete elements. | Application defines the structure; dynamic data is semantically validated. |
| Shell syntax | Syntax like pipes, redirects, substitutions, or command chaining. | Never generated from untrusted input; typically no shell is needed for application tasks. |

Safe process APIs take the executable and a separate argument list. The operating system creates the process with an argument vector or equivalent mechanism; no shell is invoked to parse a command string. Use the right runtime API and verify whether shell execution is enabled.

Do not confuse "arguments are separated" with "every argument is safe." The target program may have dangerous options, options can receive filenames starting with a hyphen, or an argument can carry program-specific syntax. Separating arguments prevents the shell from interpreting metacharacters; validation against the executable's semantics is still required.

## 3. Node.js: Use `spawn` or `execFile` with an Argument Array

In Node.js, `child_process.exec` executes commands through a shell. For dynamic data, prefer `spawn` or `execFile` and pass arguments as an array; keep the shell disabled.

~~~js
import { spawn } from "node:child_process";

function resizeImage(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/image-tool",
    [
      "--resize",
      "640",
      "--input",
      inputPath,
      "--output",
      outputPath
    ],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  return child;
}
~~~

In this example, the executable is a deployment-managed fixed path; each option and value is a separate array element; the shell is disabled; and the working directory and environment are controlled. `inputPath` and `outputPath` must still be server-resolved paths within permitted boundaries, never raw client paths.

If streaming output is unnecessary, `execFile` may be more suitable because it runs an executable with an argument array without a shell by default:

~~~js
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function inspectDocument(storagePath) {
  const result = await execFileAsync(
    "/usr/local/bin/document-inspector",
    ["--format", "json", "--", storagePath],
    {
      shell: false,
      cwd: "/srv/app/work",
      timeout: 10_000,
      maxBuffer: 1_000_000,
      windowsHide: true,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      }
    }
  );

  return result.stdout;
}
~~~

The `--` option is meaningful only if the executable supports that convention; it usually tells the program that subsequent arguments are operands rather than options. Not every program supports `--`. Check the documentation and behavior of the specific executable. If unsupported, use verified resolved absolute paths, server-generated filenames, or another API to avoid option injection.

### 3.1. Why Does `exec` Still Need Review?

`exec` takes a command string and generally runs through a shell. Never pass untrusted input into that string, even if manually quoted. If a task requires pipes or redirects, prefer connecting streams between processes via runtime APIs, or use temporary files with appropriate permissions. Only use a shell when genuinely requiring a fixed reviewed script with no untrusted data interpolated into its source.

## 4. Python: `subprocess` with an Argument List

In Python, `subprocess.run` with an argument list and `shell=False` keeps each value as a separate argument:

~~~python
import subprocess

def inspect_file(storage_path):
    result = subprocess.run(
        [
            "/usr/local/bin/document-inspector",
            "--format",
            "json",
            "--",
            storage_path,
        ],
        shell=False,
        cwd="/srv/app/work",
        env={
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
        },
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout
~~~

The example uses a fixed executable, argument list, working directory, restricted environment, disabled arbitrary stdin, timeout, and `check=True`. If the program requires `stdin`, pass bounded content via `input` or a pipe; never construct a command string from that content.

Do not convert an argument list into a single string and call `shell=True`. Using `shlex.quote` or similar escape functions fits only a specific shell and context; it does not replace argument arrays and does not address option injection in the target program.

## 5. Java: `ProcessBuilder` with `List<String>`

In Java, `ProcessBuilder` accepts the executable and individual arguments as a list:

~~~java
import java.io.IOException;
import java.util.List;
import java.util.Map;

public final class DocumentInspector {
    public static Process start(String storagePath) throws IOException {
        List<String> command = List.of(
            "/usr/local/bin/document-inspector",
            "--format",
            "json",
            "--",
            storagePath
        );

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new java.io.File("/srv/app/work"));
        Map<String, String> environment = builder.environment();
        environment.clear();
        environment.put("PATH", "/usr/bin:/bin");
        environment.put("LANG", "C.UTF-8");
        builder.redirectInput(ProcessBuilder.Redirect.DISCARD);

        return builder.start();
    }
}
~~~

Never construct a single string and pass it through `cmd.exe`, PowerShell, or `sh`. When running on Windows, select executables and arguments appropriate for the deployment environment; do not assume Unix shell quoting/escaping applies to Windows command interpreters. `ProcessBuilder` separates arguments at the API level, but child programs and platform runtimes still have their own command-line handling rules; test on the real target OS.

## 6. Separating Arguments Does Not Prevent Option Injection

Suppose an application invokes a tool with a user-selected file. Even without a shell, a filename starting with a hyphen can be parsed by the target program as an option. A discrete argument can still carry option semantics according to the executable's parser.

Controls:

- Use server-generated storage keys instead of client filenames.
- Resolve files into an isolated working directory and pass verified paths.
- Use `--` if supported by the program to end the option section.
- Prefer APIs or libraries over external processes whenever possible.
- Do not let clients select option names, executables, or subcommands.
- For enum values, map logical keys to fixed literals.
- For numbers, parse into numeric types, validate ranges, and serialize in the expected format.
- For paths, verify containment and symlinks per the path-input lesson.

Do not check solely for unusual characters. A string such as `--config` or `--output` contains no dangerous shell metacharacters yet still alters program behavior. Policy must be driven by argument roles.

## 7. Allowlisting Executables, Subcommands, and Options

Executables must be chosen from trusted configuration, never from requests:

~~~js
const TOOLS = Object.freeze({
  imageResize: "/usr/local/bin/image-tool",
  documentScan: "/usr/local/bin/document-inspector"
});

const FORMAT_OPTIONS = Object.freeze({
  png: "--format=png",
  jpeg: "--format=jpeg",
  webp: "--format=webp"
});

function resolveImageFormat(formatKey) {
  const option = FORMAT_OPTIONS[formatKey];
  if (!option) {
    throw new TypeError("Unsupported image format");
  }
  return option;
}
~~~

Here `formatKey` is a logical API key; the option is mapped to an application-managed literal. Do not let clients send arbitrary option strings or executable names. If a tool has multiple subcommands, map each use case to a fixed subcommand instead of concatenating command names from input.

Use absolute paths for executables whenever possible. If using `PATH`, ensure `PATH` contains no directories writable by users or untrusted processes. Avoid ambiguous current working directories; an executable named like a system command can be shadowed if lookup paths are uncontrolled.

## 8. Paths, Working Directories, and File Descriptors

Separating arguments does not solve path traversal. If an argument is a path, the application must:

1. Accept an object ID or server-managed storage key instead of a raw client path.
2. Retrieve the path from trusted metadata.
3. Resolve it beneath a configured root.
4. Check containment and symlinks/reparse points per OS.
5. Grant the process read/write access only to necessary files.

The working directory also affects how a program resolves relative files, configs, plugins, and outputs. Set a fixed, job-specific `cwd` and never let clients choose it. Use file descriptors/handles or stream-accepting library APIs where appropriate, avoiding temporary paths that another process could replace.

Never run tools inside a shared writable upload directory if the program might automatically read configs, plugins, or executables from that directory. Separate inputs, workspaces, and outputs; set minimal permissions and clean up temporary files by server-generated storage keys.

## 9. Environment, stdin, and Process Inheritance

A child process can inherit environment variables, working directory, file descriptors, handles, and privileges from the parent process. This data can alter behavior or leak secrets:

- `PATH` determines where auxiliary executables or subcommands are found.
- `HOME`, `TMPDIR`, and config variables can cause tools to read configs or write files in unexpected locations.
- Proxy variables can route traffic through out-of-policy proxies.
- Tokens, cloud credentials, and database secrets in the environment can be read by child processes.
- `stdin` can contain sensitive or oversized data.
- `stdout`/`stderr` can contain file contents, tokens, or internal details.

Pass only necessary environment variables; never inherit the full environment if the tool does not need it. Use isolated temporary directories, restrict permissions, and keep secrets out of arguments because arguments can appear in process listings or telemetry. If a tool requires credentials, use appropriate least-privileged, short-lived mechanisms.

Do not pipe input into a shell interpreter's `stdin` as a way to bypass shell injection. Data passed to `stdin` can still act as a script or query language interpreted by the target program. Determine whether `stdin` is data or a command language; if data, use structured formats, strict parsers, and size limits.

## 10. Timeouts, Output Limits, and Resource Controls

A command free of injection can still exhaust resources or hang workers. Enforce budgets:

- Overall timeout and cancellation when requests/jobs are aborted.
- Concurrency limits per tenant or task type.
- CPU, memory, file size, disk usage, and created-file count limits.
- `stdout`/`stderr` caps and byte limits read from pipes.
- Child process and process-tree limits; on timeout, terminate the entire associated process group if supported by the runtime.
- Quotas and queues for heavy tasks; never spawn unbounded processes per item in a request.
- Rate limits and auditing for expensive tasks.

In Node.js `execFile`, `maxBuffer` limits output buffered before raising an error; with streaming `spawn`, the application must count bytes itself and stop reading/terminate per policy. In Python, `capture_output` can hold all output in memory; for large outputs, read streams in chunks and cap total bytes. Never assume a timeout automatically terminates all child processes spawned by an executable.

## 11. Privilege Controls and Process Isolation

Invoked programs typically run with the application's privileges. If the application has permission to read many directories or access secrets, a bug in a tool can expose all of those privileges. Reduce blast radius:

- Run workers/tools under a dedicated, least-privileged service account.
- Do not run with administrator/root privileges unnecessarily.
- Restrict filesystem access to the job's input/output directories.
- Use containers, sandboxes, or appropriate OS isolation for parsers processing untrusted files.
- Disable network egress if the tool does not require networking.
- Do not mount secrets or sensitive sockets into sandboxes.
- Restrict syscalls/capabilities per platform if supported by infrastructure.
- Isolate jobs across tenants and avoid shared writable workspaces.

Argument arrays protect shell parsing boundaries; they do not make an exploitable executable safe. A malicious file can still exploit an image/document tool's parser; keep tools updated, sandboxed, resource-bounded, and scan content per threat model.

## 12. When a Shell or Pipeline Is Truly Necessary

Some tasks require pipelines or shell features. First check whether you can connect `stdout` of process A to `stdin` of process B via stream APIs, write to secure temporary files, or use a library directly. If a shell is unavoidable:

- Scripts or command templates must be fixed, reviewed, and version-controlled.
- Never concatenate untrusted data into script source.
- Pass data via `stdin` or well-formatted data files; never treat data as script.
- Use fixed executables and interpreters, absolute paths, and a minimal environment.
- Validate all parameters against allowlists and semantics.
- Isolate privileges and bound resources, timeouts, and output.
- Test on the exact production shell and operating system.

Do not use manual shell quoting as a general defense. POSIX `sh` escaping differs from PowerShell and `cmd.exe`; even within one shell, quoting depends on context such as commands, arguments, redirections, or nested scripts. If a feature requires generating dynamic scripts, revisit the architecture to replace it with a structured API.

## 13. Do Not Treat Process Output as Trusted Data

`stdout` and `stderr` can contain filenames, document contents, paths, parser errors, or input-influenced data. When displaying or logging:

- Treat output as untrusted data.
- Limit bytes and line counts.
- Redact tokens, internal paths, and personal data.
- Use structured logging, escaping CR/LF and control characters.
- When rendering in HTML, use `textContent` or template auto-escaping.
- When returning JSON, use a JSON serializer.
- Never concatenate output into SQL, shell commands, or response headers.
- Never echo verbatim `stderr` to clients; map to stable error codes.

Exit codes are only one signal; verify them per the tool's contract. Some programs use non-zero codes for warnings or partial results; some may return `0` even with invalid output. Verify exit status, output schema, file artifacts, and job state together.

## 14. Example Safe Pipeline Without a Shell

If you need one tool to read a file and pass output to another tool, connect streams between two processes instead of constructing a piped command string:

~~~js
import { spawn } from "node:child_process";

function convertDocument(inputPath, outputPath) {
  const reader = spawn(
    "/usr/local/bin/document-export",
    ["--format", "text", "--input", inputPath],
    { shell: false, stdio: ["ignore", "pipe", "pipe"] }
  );

  const writer = spawn(
    "/usr/local/bin/text-normalizer",
    ["--output", outputPath],
    { shell: false, stdio: ["pipe", "ignore", "pipe"] }
  );

  reader.stdout.pipe(writer.stdin);

  return { reader, writer };
}
~~~

This is a conceptual diagram; full implementations must handle `error` events, exit codes of both processes, pipe closing, backpressure, timeouts, output path containment, and cleanup when either process fails. Cap total bytes transferred through the pipe. Do not let `writer` continue running if `reader` fails or vice versa; the job succeeds only when both processes complete per contract.

## 15. Testing Command Construction and Process Boundaries

Tests must prove that data is passed as a single argument, cannot alter executables or options, and that processes run within defined limits:

| Category | Test Case | Expected Result |
|---|---|---|
| Argument separation | Values with spaces, quotes, semicolons, pipes, redirects, or dollar signs | Each value remains a single argument; no shell interpretation. |
| Executable selection | Input attempts to pick another executable or subcommand | Rejected; executable comes from fixed configuration. |
| Option injection | Filename starts with a hyphen or resembles an option | Treated as an operand per tool API or rejected. |
| Allowlist | Enum/format/operation outside list | Rejected prior to process creation. |
| Path handling | Absolute paths, traversal, symlinks, and paths outside workspace | No read/write outside permitted bounds. |
| Shell flag | Inspect child process configuration | `shell=false` or non-shell API confirmed. |
| Environment | Unnecessary environment variables and secrets | Not inherited outside allowlist. |
| Working directory | Incorrect `cwd` or user-writable directory | Job runs in isolated server-managed workspace. |
| Timeout | Tool hangs or spawns child processes | Expires and process tree terminated per policy. |
| Output flood | `stdout`/`stderr` exceeds limit | Output bounded; worker memory does not grow unboundedly. |
| Exit behavior | Error exit code, partial output, or missing artifact | Job is not falsely marked successful. |
| OS differences | Windows and Unix-like runtimes | Argument semantics and path policies tested in deployment environment. |
| Logging | Output contains CR/LF, tokens, or internal paths | Logs stay structured, redact secrets, and avoid leaking data. |

In unit tests, replace the process runner with a fake to verify the executable, argument array, `cwd`, `env`, and timeout. Integration tests should run a harmless helper in a sandbox to verify argument boundaries and output handling. Never run destructive payloads or attempt command injection on production machines.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating input into command strings | Shell can interpret input as syntax. | Use fixed executables and argument arrays. |
| Calling `exec` with dynamic input | Command goes through a shell. | Use `spawn`/`execFile` or equivalent APIs with shell disabled. |
| Manually quoting then invoking shell | Escaping is shell/context-dependent and error-prone. | Avoid shells; if unavoidable, use fixed scripts and data channels. |
| Assuming argument arrays eliminate all risks | Programs can still interpret arguments as options or expressions. | Allowlist and validate against executable semantics. |
| Letting clients choose executables or options | Can run other tools or enable dangerous features. | Map logical keys to fixed literals. |
| Omitting `--` when supported by the tool | Operands starting with hyphens may be parsed as options. | Use delimiter per docs; if unsupported, generate server-side names. |
| Uncontrolled `PATH`/`cwd` | May invoke wrong binary or load unintended configs/plugins. | Fixed executable paths and `cwd` with strict directory permissions. |
| Inheriting the full environment | Child process can receive secrets or unwanted configuration. | Minimal environment allowlist. |
| Missing timeouts/output limits | Tools can hang or exhaust memory/disk. | Enforce quotas, timeouts, concurrency, and stream caps. |
| Exposing verbatim `stderr` | Leaks paths, secrets, or internal data. | Map errors and encode output per sink. |

## 17. Design and Review Checklist

1. Can a library/API be used instead of an external process?
2. Is the executable fixed or selected from a server-managed allowlist?
3. Is each argument passed separately via an array/`List` instead of concatenating a command string?
4. Is the shell explicitly disabled, and is no input interpreted as script?
5. Are options, subcommands, formats, and operations mapped from enums/allowlists?
6. Do path arguments use storage keys or resolved/containment-checked paths?
7. Are option injection and `--` delimiters handled according to the executable's real behavior?
8. Are `cwd`, `PATH`, and environment minimal, fixed, and free of unnecessary secrets?
9. Do `stdin`, `stdout`, and `stderr` have bounds, timeouts, cancellation, and cleanup?
10. Does the process run with least privilege, an isolated workspace, and appropriate network/filesystem access?
11. Are exit codes, output schemas, and artifacts verified before marking a job successful?
12. Do logging and UI treat process output as untrusted data?
13. Do unit/integration tests verify argument boundaries on the deployment OS?

Separating arguments is the core control preventing shells from interpreting data as syntax. Select fixed executables, pass individual arguments via non-shell process APIs, map options via allowlists, and validate paths/values against program semantics. Then restrict the process environment, privileges, execution time, and output. If a task genuinely requires a shell, keep the script fixed and pass data through a separate data channel; never interpolate input into command source.
