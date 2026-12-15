# Executable Allowlist

## Learning Objectives

After this lesson, you can:

- Explain **executable allowlisting**: allowing the application to launch only an approved set of programs based on **business intent**, rather than accepting arbitrary commands or binary names from users.
- Distinguish three boundaries: **selecting the executable**, **passing arguments**, and **execution environment/privileges**; understand why protecting one boundary does not automatically protect the other two.
- Recognize OS command injection from concatenating data into shell commands, **argument/option injection** risks even without a shell, and risks from **PATH hijacking**, spoofed executables, symlinks, or wrapper scripts.
- Design a server-side registry allowing `action → absolute executable path + fixed arguments + argument schema`; verify input files, tenant permissions, timeouts, and quotas.
- Apply safer patterns with Node.js `execFile`/`spawn`, Python `subprocess.run`, and Java `ProcessBuilder`.
- Build tests verifying executable selection cannot be altered by input, shells are not invoked implicitly, options cannot be injected, and all tasks always run with least privilege.

This lesson belongs to the **OS command injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines when untrusted data is interpreted as SQL/NoSQL queries, operating system commands, LDAP/XPath, templates, HTML/XSS, or instructions to an AI. The focus here is **the path from a user's request to an operating system process** and how to keep the executable under application control.

## 1. What Is an Executable Allowlist?

An **executable** is a program file, runtime, or script that the operating system can launch in a specific manner. For example, a service may need to compute checksums for uploaded files, read image metadata, or process documents.

An **executable allowlist** is the list of executables **permitted** to launch, together with policies governing who may request them, which parameters may be passed, and what execution environment applies.

For example, a business API should not accept:

~~~json
{
  "command": "any-program",
  "arguments": ["any", "arguments"]
}
~~~

Instead, the API might only accept:

~~~json
{
  "action": "checksum_uploaded_file",
  "uploadId": "u_7yXn92"
}
~~~

The backend itself selects the specific executable based on a registry managed via trusted code/configuration:

~~~text
action = checksum_uploaded_file
    → fixed executable: /usr/bin/sha256sum
    → mandatory arguments: --, server-resolved upload path
    → auth: only tenant/caller's own files
    → process: no shell, low privilege, timeout, quota
~~~

The caller must **not** pass a binary path, shell name, script snippet, raw option list, or arguments interpreted as program-control syntax.

**Core point:** Executable allowlisting is not simply checking whether a filename appears in a list. It is an **execution contract** defining the exact program and capabilities the application is permitted to expose to a caller.

## 2. Three Layers That Must Be Distinguished

| Layer | Question | Primary Measure |
| --- | --- | --- |
| **Executable selection** | **Which program** is the application allowed to run? | Action enum → approved absolute path; protect binary files |
| **Argument construction** | **Which parameters** does the program receive and how does it interpret them? | Argument array; fixed options; validate values; `--` if tool supports it |
| **Execution environment** | **Where, with what privileges, and inheriting which env vars** does it run? | Least privilege, controlled cwd/env, filesystem isolation, timeout/quota |

For example, an application that only allows `/usr/bin/sha256sum` can still have vulnerabilities if it:

- Runs the program through `sh -c` with a concatenated input path.
- Lets users supply raw arguments starting with `-`, causing the tool to treat them as options.
- Reads files outside the tenant's scope because the backend accepts arbitrary paths.
- Allows an untrusted actor to replace the executable file itself or a wrapper.
- Runs under an account with permissions to read all data on the server.

Therefore, a check like `allowedExecutables.includes(command)` is a **starting step**, not the whole solution.

~~~mermaid
flowchart TD
    U["Client: action, resource ID"] --> V["Validate schema and authorization"]
    V --> R["Registry action → fixed executable"]
    R --> A["Build argument array from server template"]
    A --> E["Fixed cwd/env + least privilege + timeout"]
    E --> P["Process creation API without shell"]
    P --> O["Approved executable"]
    U -. "Cannot pick binary/path/raw shell" .-> X["Arbitrary command"]
    X -. "Eliminated by contract" .-> P
~~~

## 3. Why Is Concatenating Strings into a Shell Dangerous?

On POSIX systems, shells like `sh` or `bash` read a **command language**: variables, word splitting, pipelines, redirection, substitution, and control operators. Special characters can change how a shell interprets a string.

**Intentionally unsafe** illustrative example:

~~~js
const { exec } = require("node:child_process");

// Do not use in production.
function checksumUnsafe(fileName) {
  exec("sha256sum /srv/uploads/" + fileName, (err, stdout) => {
    // ...
  });
}
~~~

`exec` in Node.js runs the string through a shell. When `fileName` is concatenated into the command, the input is no longer constrained to being part of a filename; it can affect shell syntax. This is **OS command injection**.

Another risky concatenation pattern:

~~~python
# UNSAFE: untrusted variable is placed into a shell command.
subprocess.run(
    "sha256sum /srv/uploads/" + filename,
    shell=True
)
~~~

Manually adding quotes around `filename` or stripping a few characters like `;` and `&` does not replace a safe mechanism. Shells have diverse quoting/expansion rules depending on the OS, shell, and invocation method.

**Preferred defense:** Whenever possible, **do not invoke an OS program** and use a library directly instead. If the business requirement forces running a process, select the executable and pass arguments via a **non-shell** API.

## 4. Even Without a Shell, an Executable Allowlist Is Needed

Node.js can run a specific executable without parsing a string as a shell language:

~~~js
const { execFile } = require("node:child_process");

execFile(
  "/usr/bin/sha256sum",
  ["--", "/srv/app/uploads/u_7yXn92"],
  { shell: false },
  callback
);
~~~

In this Linux example with GNU `sha256sum`:

- The executable path is a **server-configured absolute constant**.
- `execFile` does not use a shell by default; setting `shell: false` makes the intent explicit.
- Arguments are an **array**, not a shell string needing a parser to split.
- `--` is the end-of-options marker supported by this utility; everything following is treated as a filename, not an option.

However, this is only the process-invocation design. It **does not prove** the file path belongs to the caller or that the filesystem is safe. In real production systems, the path must be looked up from a server-issued ID and have separate permission/integrity checks.

**Note:** `--` is not a convention supported by every tool or in every position. You must check the help/documentation of **the exact executable and version** being used.

## 5. Choosing a Business Action Instead of Accepting an Executable Name

Good design maps a public key from the request to a **narrow function**:

| Public Action | Trusted Executable | Server-Built Arguments | Required Permission |
| --- | --- | --- | --- |
| `checksum_uploaded_file` | `/usr/bin/sha256sum` | `["--", storedFilePath]` | Read tenant's uploaded file |
| `inspect_media` | Fixed path to approved media-inspection program | Metadata-read options only and one server-resolved file | Read policy-checked file |
| `render_thumbnail` | Vetted image-processing tool/library approach | Fixed options, output into controlled directory | Read input, write sandboxed output |
| `export_report` | Dedicated worker or internal library | Query/format parameters per contract | Corresponding export permission |

Clients do not need to know executable paths. A REST endpoint like `POST /uploads/{id}/checksum` can be even narrower than a `POST /run-tool` API with an `action` field.

### Server-Side Registry

~~~js
const ACTIONS = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function selectAction(rawAction) {
  if (typeof rawAction !== "string" ||
      !Object.hasOwn(ACTIONS, rawAction)) {
    throw new Error("Unsupported action");
  }

  return ACTIONS[rawAction];
}
~~~

Never accept requests like:

~~~js
// INAPPROPRIATE: command is still chosen by the client.
const executable = req.body.executable;
execFile(executable, req.body.args);
~~~

Even when the command is invoked via `execFile` with `shell: false`, the client is granted power to select the executable. If the client selects an interpreter, system management tool, or command runner, the impact can be broad without needing any `;` shell character.

**Rule:** Users select a **permitted business capability**, never an arbitrary command language or runtime.

## 6. Why Must Absolute Paths to Executables Be Used?

When calling an executable solely by name such as `"convert"` or `"tool"`, the operating system/runtime may search via `PATH` or another file-lookup mechanism. If directories along the search path are controlled by untrusted parties, a spoofed binary may be selected.

Anti-pattern:

~~~js
// Can depend on the environment's PATH.
execFile("sha256sum", ["--", storedPath], callback);
~~~

Better:

~~~js
execFile(
  "/usr/bin/sha256sum",
  ["--", storedPath],
  { shell: false },
  callback
);
~~~

An absolute path avoids relying on binary name lookup, **but does not by itself prove the file is trustworthy**. If `/usr/bin/sha256sum` or one of its parent directories can be replaced by an unintended actor, risk remains.

Checks at build/deploy/operational time:

1. Binaries come from trusted packages/images/artifacts.
2. The binary directory and the binary itself **are not modifiable by the service principal or unintended users**.
3. The file is the expected executable, not a symlink to a modifiable path if the architecture cannot control it.
4. The actual path matches the deployed server/container/OS.
5. If using hash/signature/integrity verification, verification occurs in a trusted place and must account for file changes after the check.
6. Never automatically fall back to a same-named binary on `PATH` when the primary path does not exist.

In cross-platform products, the registry can be declared **per controlled deployment environment**. Never accept registry paths from requests and never guess binaries by scanning the whole filesystem and picking something "close."

## 7. Do Not Use Prefixes or Substrings to Validate Executables

An allowlist must match the **selected identity**, not fuzzily match a path string.

Incorrect example:

~~~js
// DO NOT DO THIS: a path starting with a prefix is not guaranteed to be an allowed executable.
if (command.startsWith("/usr/bin/safe")) {
  execFile(command, args);
}
~~~

Similarly:

~~~js
// DO NOT treat a substring check as a safe execution list.
if (command.includes("ffmpeg")) {
  execFile(command, args);
}
~~~

Reasons:

- Prefixes can match additional unintended filenames.
- Relative paths, segments, symlinks, mounts, and case-insensitive rules can alter meaning.
- Two binaries sharing a basename can come from different sources or versions.
- A valid-named executable whose contents change between check time and run time is a **filesystem integrity** issue.

Instead of accepting `command` and asking "does this path look like the allowlist?", **do not accept a command from input**. Use an action enum to retrieve an **application-owned** executable path.

## 8. Script Interpreters and Shells Are Also Executables

A path to `/bin/bash`, `/usr/bin/python3`, `node`, `powershell.exe`, or `cmd.exe` is an executable. If the allowlist includes an interpreter and lets clients pass raw scripts, code, `-c`, or `-e`, the client can be given arbitrary command execution.

Unsafe example:

~~~js
const interpreter = "/usr/bin/python3";

// Even though the binary is fixed, the executed code comes from the client.
execFile(interpreter, ["-c", req.body.pythonCode], {
  shell: false
});
~~~

The issue is not shell metacharacters, but **executable semantics**: an interpreter is designed to execute received code. `execFile` does not turn the code in `python -c` into harmless data.

Design direction:

- If a script must be run, keep the script at an **application-managed, versioned, immutable** path that is reviewed and unmodifiable by clients.
- Clients only provide **business parameters** that the script validates and uses strictly as data.
- Never accept script paths or raw code text from input.
- Evaluate privileges, cwd, env, filesystem, and side effects of the script as a separately trusted component.
- If the product genuinely requires running user-supplied code, that is an **untrusted code-execution sandboxing problem** with its own isolation, quotas, ultra-low privileges, and threat model—not a case of "we allowlisted the executable so it is safe."

Likewise, allowlisting a tool capable of running plugins, hooks, subcommands, or loading modules requires controlling **the internal features** that arguments can trigger.

## 9. Argument Injection: Separating argv Is Not the End

Even without passing through a shell, **the target program parses its own arguments**. An element starting with `-` can be interpreted as an **option** instead of data.

Conceptual example:

~~~js
// Binary is fixed, shell does not run.
// Yet userProvidedPath could be interpreted by the tool as an option
// if it starts with a hyphen and the tool supports that parsing style.
execFile(
  "/usr/bin/example-tool",
  [userProvidedPath],
  { shell: false },
  callback
);
~~~

This is **argument/option injection**, distinct from **shell command injection**. An executable can still accept many options that alter behavior: changing output files, choosing configs, enabling plugins, adjusting networking, or running extra tasks.

### How to Handle It

1. **Fix options** per business task; never accept raw argv from clients.
2. **Validate arguments semantically**: a file ID, format enum, count, size, or timeout, not "any string."
3. Use `--` before filenames if **the target program and argument position actually support it**.
4. Use **absolute paths** to server-owned files; never use raw filenames from clients.
5. For tools supporting `stdin` for data, consider passing data via standard input instead of letting an option parser treat it as an argument.
6. Check for options or value strings with special semantics like `@response-file`, `-` denoting stdin/stdout, URIs, globs, or config files — depending on the tool.
7. Never treat `--` as a universal guarantee: some tools do not support it, or subcommand parsers have separate rules.

**Tool-semantics defenses** are just as important as executable allowlisting. You must read the documentation of each approved executable, at minimum how it accepts input and interacts with the system.

## 10. Distinguishing Shell Syntax, argv, and Program Semantics

| Case | What Does the Parser Treat Input As? | Risk | Protective Direction |
| --- | --- | --- | --- |
| `exec("tool " + input)` | Shell parser | Shell command injection | Do not pass through shell; argv array |
| `execFile(fixedExe, [input])` | Tool argument parser | Option/argument injection | Fixed options, validation, `--` if supported |
| `execFile(userExe, args)` | OS process loader | Running out-of-allowlist executable | Action → fixed executable |
| `execFile(python, ["-c", code])` | Python parser | Executing client-supplied code | Never accept raw code |
| `execFile(tool, ["--config", configPath])` | Tool config/parser | Loading unintended configuration | Fixed config path, trusted file |
| `execFile(tool, [storedPath])` | Filesystem + tool parser | Unauthorized file read/write | Manage files by server ID, check permissions/paths |
| `execFile(tool, args, { env })` | Environment / loader / tool | Environment alters behavior | Construct env from allowlist |

Do not call every flaw "shell injection." Identifying the exact parser helps choose the right prevention measure.

## 11. Building a Command Plan Only from Trusted Data

A **command plan** describes the controlled program and arguments, separated from actual execution. This makes review and unit testing possible without launching processes.

~~~js
const EXEC_REGISTRY = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function buildChecksumPlan(storedFilePath) {
  if (typeof storedFilePath !== "string" ||
      !storedFilePath.startsWith("/srv/app/uploads/")) {
    // Sanity check only; actual filesystem checks occur at the file layer.
    throw new Error("Unexpected stored path");
  }

  const spec = EXEC_REGISTRY.checksum_uploaded_file;

  return {
    executable: spec.executable,
    args: [...spec.fixedArgs, storedFilePath],
    shell: false
  };
}
~~~

**Limitation of the example:** `startsWith` here **is insufficient to control path traversal/symlinks**. It merely illustrates that the plan does not choose the executable from input. In real code, the path must come from an authorization-checked record, be canonicalized/scoped, and be protected against changes after validation. Never use this function as a standalone "safe path validator."

### Why Separate the Plan from the Runner?

- Unit tests can inspect `executable` and `args` without running binaries.
- A single location is responsible for deciding binaries and options.
- Endpoints do not build scattered command strings on their own.
- Time, output, cwd, env, and privilege limits can be enforced consistently in the runner.
- Code paths that intentionally use a shell are easy to spot and eliminate.

## 12. Complete Node.js Example: Checksumming a Stored File

This is an illustrative Linux model using **GNU sha256sum**. Production systems must adjust directories, permissions, upload stores, and timeouts for their environment.

### 12.1. Input Flow

~~~text
POST /uploads/:uploadId/checksum
        ↓
Verify authentication + uploads:read permission
        ↓
Query file metadata by server-managed ID
        ↓
Verify ownership/tenant, file status, size
        ↓
Resolve real path inside controlled upload directory
        ↓
execFile("/usr/bin/sha256sum", ["--", trustedPath], fixed options)
        ↓
Parse bounded output and return checksum
~~~

### 12.2. Illustrative Code

~~~js
const { execFile } = require("node:child_process");
const { promisify } = require("node:util");
const fs = require("node:fs/promises");
const path = require("node:path");

const execFileAsync = promisify(execFile);
const UPLOAD_ROOT = "/srv/app/uploads";

const COMMANDS = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"]),
    permission: "uploads:read"
  })
});

function withinDirectory(parent, candidate) {
  const relative = path.relative(parent, candidate);
  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

async function checksumUploadedFile(principal, uploadId, uploadsRepo) {
  if (typeof uploadId !== "string" ||
      !/^u_[A-Za-z0-9_-]{1,64}$/.test(uploadId)) {
    throw new Error("Invalid uploadId");
  }

  if (!principal.permissions.includes("uploads:read")) {
    throw new Error("Forbidden");
  }

  const upload = await uploadsRepo.findById(uploadId);
  if (!upload || upload.tenantId !== principal.tenantId ||
      upload.status !== "READY") {
    // Do not leak cross-tenant file existence to the client.
    throw new Error("Not found");
  }

  // upload.storagePath must be generated by the server upon upload;
  // never write raw request.filePath directly into the database.
  const root = await fs.realpath(UPLOAD_ROOT);
  const storedPath = await fs.realpath(upload.storagePath);

  if (!withinDirectory(root, storedPath)) {
    throw new Error("Stored file path outside upload root");
  }

  const command = COMMANDS.checksum_uploaded_file;

  const { stdout } = await execFileAsync(
    command.executable,
    [...command.fixedArgs, storedPath],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LC_ALL: "C"
      },
      timeout: 5000,
      maxBuffer: 8192
    }
  );

  // GNU sha256sum prints hex SHA-256 followed by two delimiter characters.
  const match = /^([a-fA-F0-9]{64})[ \t]/.exec(stdout);
  if (!match) {
    throw new Error("Unexpected checksum output");
  }

  return match[1].toLowerCase();
}
~~~

In the example:

1. The client sends only a narrowly formatted **upload ID**, never a command, binary path, or file path.
2. The upload record is retrieved from the repository and checked for **tenant + permission + status**.
3. The real path must reside inside the server-controlled root.
4. The registry contains a **fixed** executable and fixed arguments.
5. `execFile` runs without a shell and with fixed `timeout`, `maxBuffer`, `cwd`, and `env`.
6. Output is parsed against a strict contract rather than returning arbitrary stdout/stderr.
7. It does not fall back to another tool if the executable is missing.

### Limitations Still Requiring Production Controls

- **TOCTOU/race:** `realpath` and containment checks occur before the tool opens the file. If an untrusted actor can modify/swap symlinks in the directory in between, risk remains. Protect storage directories, use immutable files, or adopt an appropriate file-descriptor/worker model when the threat model demands it.
- **Hardlinks/mounts and read permissions:** String/path checks alone do not guarantee file contents are authorized for reading. Storage layout and Unix/container permissions must protect the underlying source.
- **File size:** Computing checksums can be I/O intensive; enforce upload size limits, rate limits, and concurrency caps.
- **Timeout:** When a tool spawns children/grandchildren, a single API's timeout does not necessarily terminate the entire process tree; enforce process-group killing or worker isolation policies if the tool can spawn child processes.
- **Executable integrity:** `/usr/bin/sha256sum` and its parent directories must not be writable by the service principal or untrusted users.
- **Response privacy:** Do not return internal paths, environment variables, or stderr unnecessarily; handle error codes and audit logging appropriately.

The purpose of this code is to illustrate **a combination of defense layers**. It has not been run in a project environment and is not a standalone security library to copy verbatim for every filesystem.

## 13. Python subprocess: Passing an Argument List and Fixed Executable

In Python, avoid `shell=True` for tasks involving external data. Use an argument list and an absolute executable path:

~~~python
import os
import re
import subprocess
from pathlib import Path

EXECUTABLE = "/usr/bin/sha256sum"
UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)

def checksum_file(storage_path: str) -> str:
    # storage_path comes from an authorization-verified lookup, not raw HTTP.
    candidate = Path(storage_path).resolve(strict=True)

    if candidate == UPLOAD_ROOT or UPLOAD_ROOT not in candidate.parents:
        raise ValueError("File outside allowed root")

    completed = subprocess.run(
        [EXECUTABLE, "--", str(candidate)],
        shell=False,
        cwd="/srv/app/work",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        capture_output=True,
        text=True,
        timeout=5,
        check=True
    )

    token = completed.stdout.split(maxsplit=1)[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise ValueError("Unexpected checksum output")
    return token.lower()
~~~

Similarities to Node.js:

- The command is a **list**, not a string for a shell parser.
- The absolute executable is determined from server code/registry.
- The file path is **queried and permission-checked data**, not a command.
- Env/cwd and timeout are restricted.
- Stdout is format-checked.

**Note:** `subprocess.run(..., shell=False)` does not prevent a tool from interpreting arguments as code or options. `resolve` and parent checks also do not eliminate all race risks on filesystems with untrusted actors. Add size limits, permissions, and file ownership controls.

### When Should stdin Be Used?

If a utility has an API taking bytes over standard input and does not need a file path, it can reduce filename-handling surface. However, you must:

- Confirm the tool reads stdin according to a **fixed syntax**.
- Cap transmitted bytes and wait time.
- Never turn raw data into scripts/commands for an interpreter.
- Avoid deadlocks when simultaneously reading stdout/stderr.
- Treat output as untrusted data.

Passing via stdin **does not automatically make a script-accepting interpreter safe**. The semantics of the executable still dictate what gets executed.

## 14. Java ProcessBuilder: Selecting Binary and Args Separately

Java provides `ProcessBuilder` allowing the executable and each argument to be passed as a list.

~~~java
import java.io.File;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public final class FileChecksumRunner {
    private static final String EXEC = "/usr/bin/sha256sum";

    public static void run(Path trustedPath) throws Exception {
        // trustedPath must come from completed lookup and authorization.
        ProcessBuilder pb = new ProcessBuilder(
            EXEC,
            "--",
            trustedPath.toString()
        );

        pb.directory(new File("/srv/app/work"));
        pb.environment().clear();
        pb.environment().put("PATH", "/usr/bin:/bin");
        pb.environment().put("LC_ALL", "C");

        // Example discards output to avoid full pipes when results aren't read.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = pb.start();
        boolean finished = process.waitFor(5, TimeUnit.SECONDS);

        if (!finished) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Tool timeout");
        }

        if (process.exitValue() != 0) {
            throw new IllegalStateException("Tool failed");
        }
    }
}
~~~

This example **does not return a checksum** because it intentionally discards stdout/stderr; it only illustrates launching with an argv array and enforcing a timeout. If the application needs to read output, it must consume streams properly with size limits and avoid hanging on full pipe buffers.

For specific Java versions or environments, verify support for `ProcessBuilder.Redirect.DISCARD` and child-process management mechanisms. On Windows, executable paths, extensions, and process-creation rules differ from Linux; do not copy POSIX paths verbatim.

## 15. Windows: Avoid Confusing Process APIs with Shell/Batch

OS command injection differs significantly between POSIX and Windows.

On Windows:

- `cmd.exe /c` and PowerShell `-Command` accept a **command language**; unsafe if fed raw text from clients.
- `.bat`, `.cmd` batch files and certain wrappers can be executed via shell/cmd mechanisms; never assume "not setting `shell: true`" guarantees data never passes through an interpreter.
- Windows command-line quoting and splitting rules differ from POSIX, and individual programs can parse `argv` with custom rules.
- Program paths and working directories must be controlled; never invoke bare program names allowing the environment to search writable locations.
- Environment variables and how loaders resolve libraries/plugins can also change which executable runs or how the program behaves.

Protective direction:

1. Prefer **approved native executables** with absolute paths and platform-supported process-creation APIs on Windows.
2. Never use raw `cmd /c` or PowerShell command strings from user input.
3. If a program must go through a wrapper/batch file, review **the entire wrapper and quoting**, and consider replacing it with a native binary or library API.
4. Test on the exact deployed OS version, runtime, and real tool; do not use Linux test results as evidence for Windows.

Across all platforms, the design problem remains: **select executables via server-side actions, pass data through defined channels, and never grant control over arbitrary code/syntax**.

## 16. PATH, cwd, and Environment: Indirect Sources of Control

Allowlisting only the executable path is insufficient if the environment lets software run with unintended behavior.

### 16.1. PATH and Current Working Directory

Tools can invoke child programs by basename. When they do, even if the first process was invoked via an absolute path, **child processes** may still use `PATH`. A writable cwd can cause a program to read unintended configs/relative files.

Mitigations:

- Pick a **fixed, appropriately permissioned** cwd, avoiding client-writable upload directories.
- Construct environment from an **allowlist** instead of accepting `env` from the client.
- If the executable must invoke child tools, review how it locates dependent binaries and fix child-tool paths where possible.
- Never trust `PATH` passed from requests, shell profiles, or unmanaged container images.

### 16.2. Environment Variables That Can Influence Behavior

Depending on the program and platform, variables like `PATH`, `HOME`, `TMPDIR`, `LD_PRELOAD`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `NODE_OPTIONS`, or tool-specific config variables can affect module lookup, library loading, config reading, or file storage paths.

Not every variable takes effect for every executable, yet the review rule is:

- **Do not pass raw `process.env` plus client-supplied env fields** to a process needing isolation.
- Build the minimal set of environment variables the executable actually needs, per its documentation.
- Never let unrelated service secrets inherit into child processes.
- Control temporary directories, HOME/configs, and executable write permissions.
- Verify the tool does not automatically read additional configs from unintended writable locations.

### 16.3. Symlinks and Executable Replacement

Even an absolute path can traverse a symlink. If an untrusted actor can change the target or binary file after check time, string-based allowlisting does not guarantee the right code runs.

Protect via filesystem permissions, immutable images, package/version management, and appropriate launch mechanisms. Never treat a single `realpath` call as absolute proof against races if the directory tree can change concurrently.

## 17. File Paths and Input Data: Executable Allowlisting Does Not Solve Everything

A legitimate executable can read/write any file accessible to the account running it. If users are permitted to choose raw paths, the application can suffer **path traversal**, reading unintended data or overwriting files.

Anti-pattern:

~~~json
{
  "action": "checksum_uploaded_file",
  "path": "../../config/secrets.txt"
}
~~~

Even though the executable is `/usr/bin/sha256sum` and argv are passed separately, this path **violates the contract of the upload checksum feature**.

Better approach:

1. Client sends only a **resource ID**.
2. Application looks up file metadata from server-managed storage/database.
3. Verify owner/tenant, permissions, and resource status.
4. Retrieve the server-generated storage path; never use client filenames as internal paths.
5. Verify the file is inside permitted storage bounds; protect against symlinks/hardlinks, races, and mounts per threat model.
6. Run the tool under an account that can only read required data; grant no access to credentials, keys, or unrelated system files.

Do not treat `path.normalize`, `basename`, `startsWith(uploadDir)`, or filename regexes as **authorization mechanisms**. They can be supporting steps, but access control must rely on the subject, resource, and actual storage layout.

## 18. Filename Allowlisting and Executable Allowlisting Are Two Different Things

Easily confused concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Executable allowlist** | Which program is launched? | Only `/usr/bin/sha256sum` |
| **Action allowlist** | Which feature is invoked? | `checksum_uploaded_file` |
| **Argument allowlist** | Which modes/options are permitted? | Only `--` and a server path |
| **Filename policy** | Which filenames are accepted for saving/display? | Server-issued storage ID |
| **Path authorization** | Which files is the caller permitted to read? | Uploads belonging to current tenant |
| **Filesystem integrity** | Does the path truly point to the controlled file? | Symlink, directory, and permission protections |

Missing even one layer can introduce unintended risks. For instance, a user might be blocked from picking an unknown binary yet still exploit a dangerous option on a valid binary; or be unable to inject options yet read another user's files via path.

## 19. Never Let Clients Pass Intact argv

An API accepting an `args` array may look safer than a `command` string, yet still hands over control of how the program behaves.

~~~js
// INAPPROPRIATE FOR A NARROW BUSINESS API.
execFile("/usr/bin/some-tool", req.body.args, { shell: false });
~~~

The client can pick:

- Options enabling unauthorized features.
- Out-of-scope output paths.
- Configs or plugins to load.
- Huge worker counts, memory sizes, or retry counts.
- Network addresses, endpoints, or read/write modes outside the task.
- Special arguments interpreted by the tool as stdin, response files, or subcommands.

Alternative design:

~~~json
{
  "action": "render_thumbnail",
  "uploadId": "u_7yXn92",
  "preset": "small"
}
~~~

The server maps `small` to a fixed option list:

~~~js
const PRESETS = Object.freeze({
  small: Object.freeze(["--width", "320", "--height", "320"]),
  medium: Object.freeze(["--width", "640", "--height", "640"])
});
~~~

This is **conceptual code** for option allowlisting, not a claim that a particular tool supports those flags. For real tools, use the exact options supported by documentation and check both input bounds and side effects.

## 20. Least Privilege: Reducing Consequences When a Layer Fails

Even if the executable allowlist is configured properly, assume bugs may still exist in:

- Input file parsers.
- Libraries used by the executable.
- A flag with unexpected side effects.
- Plugin or config managers.
- File-selection and authorization logic.

To minimize blast radius, deploy child processes with:

- A **least-privilege OS account**, isolated from admin accounts or services holding unrelated secrets.
- Read/write access restricted strictly to input/output directories; deny access to all unnecessary paths.
- Containers/sandboxes where appropriate, with read-only mounts, restricted capabilities, and no privileged sockets mounted.
- Limits on CPU, RAM, execution time, process count, file descriptors, output volume, and network per threat model.
- Request concurrency and rate quotas per user/tenant.
- Comprehensive logging/auditing while avoiding logging credentials, secrets, or unnecessary personal file contents.
- Termination and cleanup mechanisms for processes on timeouts, cancellations, or abnormal errors.

**Do not use sandboxing as an excuse** to continue accepting raw executables/raw arguments. Defense in depth: **shrink the control surface first**, then isolate execution.

## 21. Testing Executable Allowlists

Split tests across **contract**, **command plan**, **runner**, **permissions**, and **operations**. You do not need to invoke real OS processes for every unit test.

### 21.1. Test Matrix

| Group | Input/Condition | Expected |
| --- | --- | --- |
| Valid action | `checksum_uploaded_file` | Selects exact fixed executable |
| Unknown action | `run_shell`, `unknown_action` | Rejected |
| Wrong action type | `null`, array, object, number | Rejected |
| Raw executable | Request includes extra `command`/`executable` | Rejected by schema |
| Raw argument | Request includes extra `args`, `options` | Never passed into runner |
| Spoofed binary name | String matching part of an allowlisted basename | Not accepted |
| Relative path | Client sends `../tool` or out-of-scope path | Does not affect executable; resource rejected |
| Abnormal PATH | System env or request attempts to alter PATH | Still calls controlled absolute executable |
| Option injection | Resource/input shaped like `--some-option` | Never becomes an argv option |
| Shell syntax | Input contains spaces, shell special characters | Does not change command structure; handled per contract |
| Interpreter | Client tries requesting raw script/code | No matching action exists |
| Symlink | File/symlink pointing outside root | Cannot read out-of-scope files |
| Race/file swap | File modified during processing if threat model allows | Policy must prevent/detect; `realpath` alone is insufficient |
| Cross-tenant | User A sends B's upload ID | Cannot access file |
| Missing permission | Principal lacks `uploads:read` | Rejected before spawning |
| Missing tool | Executable absent at fixed path | Fail closed; no PATH fallback |
| Tool error | Non-zero exit code | Returns controlled error, leaks no sensitive stderr |
| Timeout | Tool exceeds time budget | Terminated/cleaned up per policy |
| Large output | Stdout/stderr exceeds limit | Does not consume unbounded memory |
| Concurrency | Multiple simultaneous valid requests | Quotas and process counts remain bounded |
| Child process | Tool spawns extra processes | Check privileges/timeouts/process tree |
| Windows wrapper | Actual binary is `.bat/.cmd` | Do not assume shell-free execution |
| Stored source | File/tool config from database/queue | Never elevated into raw command |
| AI-generated action | Model proposes out-of-list command | Rejected per contract |

### 21.2. Command Plan Unit Tests Without Launching OS Processes

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const REGISTRY = Object.freeze({
  checksum_uploaded_file: Object.freeze({
    executable: "/usr/bin/sha256sum",
    fixedArgs: Object.freeze(["--"])
  })
});

function createCommandPlan(action, trustedStoredPath) {
  if (typeof action !== "string" ||
      !Object.hasOwn(REGISTRY, action)) {
    throw new Error("Unsupported action");
  }

  // trustedStoredPath is determined and verified by storage/auth layers.
  return {
    executable: REGISTRY[action].executable,
    args: [...REGISTRY[action].fixedArgs, trustedStoredPath],
    shell: false
  };
}

test("action only selects fixed executable", () => {
  const plan = createCommandPlan(
    "checksum_uploaded_file",
    "/srv/app/uploads/u_123"
  );
  assert.equal(plan.executable, "/usr/bin/sha256sum");
  assert.deepEqual(plan.args, ["--", "/srv/app/uploads/u_123"]);
  assert.equal(plan.shell, false);
});

test("no action exists to run shell or arbitrary binary", () => {
  assert.throws(
    () => createCommandPlan("run_shell", "/srv/app/uploads/u_123"),
    /Unsupported action/
  );
  assert.throws(
    () => createCommandPlan("/bin/sh", "/srv/app/uploads/u_123"),
    /Unsupported action/
  );
});

test("data does not alter executable or fixed option pieces", () => {
  const input = "value with spaces; and symbols";
  const plan = createCommandPlan("checksum_uploaded_file", input);

  assert.equal(plan.executable, "/usr/bin/sha256sum");
  assert.equal(plan.args[0], "--");
  assert.equal(plan.args[1], input);
});
~~~

The third test verifies **separation between command structure and a single argument**. It **does not authorize** an actual file path with such content; validation/path authorization must be tested at another layer.

### 21.3. Sandboxed Runner Integration Tests

In an authorized environment, run the real approved binary to verify:

1. The runner does not use a shell and never swaps the executable.
2. Arguments are passed with the exact element count, order, and semantics.
3. Option injection is prevented per the tool's capabilities.
4. The tool does not use out-of-design `PATH`/cwd/env.
5. Exit codes, timeouts, stdout/stderr, and task cancellation are handled properly.
6. Cannot read/write other tenants' files, sensitive files, or out-of-scope paths.
7. On failure, workers do not leave orphan processes or hold resources indefinitely.

For tools processing untrusted files, use controlled **dummy fixtures**; never test directly on live operational systems or real user data.

## 22. Static Review: Finding Signs of Allowlist Bypass

Checklist for source review:

| Indicator | Why Notable? |
| --- | --- |
| `exec(req.body.command)` | Raw shell command from client |
| `spawn(req.body.command, ...)` | Executable chosen outside allowlist |
| `execFile(commandFromDb, args)` | Stored data can still be untrusted |
| `spawn("sh", ["-c", dynamicText])` | Feeds string into shell parser |
| `execFile("/bin/bash", ["-c", input])` | Allowlists shell yet still executes arbitrary code |
| `execFile(fixedExe, req.body.args)` | Raw argv can trigger dangerous options |
| `command.startsWith("/usr/bin")` | Prefix check does not identify a trusted binary |
| `PATH = req.body.path` | Controls executable/dependency lookup via environment |
| `cwd = uploadDirectory` writable | Tool could read client-controlled configs or relative files |
| `filePath = req.body.file` | Path traversal/unauthorized file read |
| `shell: true` | Opens shell parser; must be thoroughly reviewed |
| Using `.bat/.cmd` as native executables | May route through shell/wrapper on Windows |
| Letting client pick plugin/script/config | Can indirectly execute other code |
| Returning raw stdout/stderr | Can expose paths, secrets, or internal info |
| No timeout/output limits | Resource exhaustion risk |
| Tool running as root/admin | Greatly amplifies vulnerability impact |

The goal of review is not **banning all child processes**. The goal is proving execution capability is **clearly bounded**, testable, and aligned with business needs.

## 23. Common Design Mistakes

1. **Only blacklisting shell names:** Does not prevent clients from running interpreters or other dangerous binaries.
2. **Using directory prefixes instead of an exact registry:** Unintended files or symlinks can bypass checks.
3. **Accepting client commands and normalizing paths:** Normalization does not authorize a command.
4. **Allowing raw arguments because execFile is used:** Data can still be parsed by the tool as options or scripts.
5. **Treating `shell: false` as absolute across all OS/wrappers:** Runtime behavior and actual executables must be inspected.
6. **Manually quoting data to keep using a shell:** Any quoting/encoding flaw alters syntax; remove the shell instead.
7. **Allowlisting an interpreter while accepting raw code:** Arbitrary code execution remains.
8. **Believing `--` works for every tool:** Some programs do not support it or have complex option parsers.
9. **Using PATH to locate tools in uncontrolled environments:** Risks picking the wrong executable.
10. **Skipping file authorization:** Can leak data even without command injection.
11. **Believing a single realpath suffices:** Race risk remains if files/symlinks can be altered by another actor.
12. **Inheriting all environment variables:** Secrets, loader configs, or module paths can leak into child processes.
13. **Omitting resource limits:** Legitimate tools can be abused to exhaust CPU, I/O, or spawn too many processes.
14. **Falling back to a shell on command error:** Opens a new, hard-to-control execution path.
15. **Trusting data from DB/AI/admin:** Data origin does not change the nature of the data-vs.-code boundary.

## 24. Self-Check Scenarios

**Scenario A — Fixed binary but using exec.** An API always runs `sha256sum`, yet builds `"sha256sum " + input` and calls `exec`. Does this satisfy executable allowlisting?

**Analysis:** The binary name looks fixed, yet the shell parser still processes the concatenated input. Use an absolute executable path with `execFile/spawn`, pass the file as a separate argument, and verify file permissions.

**Scenario B — No shell, but accepting binary name.** Backend calls `spawn(req.body.tool, args, {shell:false})`. Does this prevent OS command injection?

**Analysis:** Insufficient. The client chooses the executable and can pick script interpreters or system utilities. Use an action enum → server-managed absolute path.

**Scenario C — Registry includes Python.** The registry permits only `/usr/bin/python3`, yet users can send `-c code`. Is this safe?

**Analysis:** No. The interpreter executes code from input. The registry must restrict tasks to server-owned scripts, and arguments must never form arbitrary code.

**Scenario D — Using the `--` marker.** The application puts `--` before filenames. Can we conclude all argument injection is prevented?

**Analysis:** No. Only some programs support `--` at that position; tools can have subcommands, response files, URIs, or other syntax. Control based on the exact executable's documentation.

**Scenario E — Path already under uploads via startsWith.** The API receives `/srv/app/uploads/../config/secret`, passes the prefix check, and runs checksum.

**Analysis:** String prefix checks are insufficient. Use resource IDs, storage mappings, authorization, canonical path/realpath, and filesystem integrity; prevent symlink swaps/races between check and use.

**Scenario F — Program path is absolute, yet binary is writable.** The app invokes `/opt/tools/media-tool`, but `/opt/tools` is writable by the upload account. Is this valid allowlisting?

**Analysis:** Not yet. An absolute path does not protect executable integrity. Protect files and directories, release sources, write permissions, and version management.

**Scenario G — Valid request, yet cross-tenant file.** User A sends B's upload ID; the app runs the allowlisted binary and hashes B's file. Is this command injection?

**Analysis:** Not necessarily. This is an **authorization failure** or resource data exposure. Enforce upload/tenant permissions separately from command safety.

**Scenario H — Tool is a valid helper, yet CPU-heavy.** A user repeatedly requests processing huge files, stalling the server. Is this command injection?

**Analysis:** Injection is not required. This is resource abuse; enforce size limits, timeouts, concurrency caps, quotas, and appropriate sandboxing.

**Scenario I — AI proposes an unknown command.** An AI assistant returns `{"tool":"/bin/sh","args":["-c","..."]}`. Should the backend execute it because the output is valid JSON?

**Analysis:** No. Model-generated JSON is untrusted data. The backend must enforce action allowlists, schemas, resource permissions, and side-effect limits before running any task.

**Scenario J — Windows batch wrapper.** A service calls `deploy.cmd` via an API the team considers "shell-free." Is further review needed?

**Analysis:** Yes. Batch files can execute through cmd/command interpreters depending on invocation and platform. Check actual runtime behavior, avoid raw input, and prefer native executables or narrow APIs.

## 25. End-of-Lesson Checklist

- [ ] Every process-launch request maps strictly to a **named business action**, never raw commands.
- [ ] Actions are looked up in a **server-side allowlist registry**; unknown values are rejected.
- [ ] Each action maps to a fixed **absolute executable path**, never resolved from PATH or client paths.
- [ ] Binaries, parent directories, wrappers, plugins, and script files have proper **ownership/permissions/integrity**.
- [ ] No shell string concatenation; prefer `execFile/spawn`, `subprocess.run(shell=False)`, or `ProcessBuilder` with argument lists.
- [ ] No `sh -c`, `bash -c`, `python -c`, `cmd /c`, PowerShell command text, or similar interpreters accepting raw input.
- [ ] Fixed arguments and modes/presets are server-selected; clients do not pass raw `argv`.
- [ ] Input arguments have validated **types, lengths, enums, ranges, and semantics**.
- [ ] Reviewed **argument/option injection**, including `--` only when supported by the program.
- [ ] Never trust raw filenames, file paths, URIs, config paths, or response files from clients.
- [ ] Input files are looked up by **resource ID** and checked for tenant/owner/permissions before launch.
- [ ] Paths are canonicalized/bounded appropriately with anti-symlink/race plans per threat model.
- [ ] Minimal cwd, env, and PATH are server-controlled; excess secrets are not passed to processes.
- [ ] Processes run under least-privilege accounts, with filesystem/network/quotas restricted where appropriate.
- [ ] Enforced timeouts, stdout/stderr limits, concurrency caps, and child/process-tree cleanup.
- [ ] Errors never fall back to shells or unknown tools; logs do not leak secrets or sensitive paths.
- [ ] Unit tests check fixed executables and argv; integration tests verify real tool behavior.
- [ ] Edge tests cover cross-tenant access, tool errors, abnormal paths, option injection, modified env, and timeouts.
- [ ] Data from DBs, files, admins, partners, queues, and AI still passes registry/schema/authorization when triggering processes.

## 26. Takeaways

- **Executable allowlisting** means the application itself selects **approved programs**, ideally via business action → fixed absolute path, never letting users supply arbitrary commands/paths.
- **No shell** prevents a class of shell command injection flaws, yet **argument/option injection** and executable-specific behavior must still be addressed.
- **Absolute paths** reduce the risk of resolving wrong binaries via PATH, yet file permissions, symlinks, environment, and executable replacement must still be protected.
- **An allowlisted executable does not mean arguments are safe**: interpreters, plugins/configs, output paths, and subcommands can expose extra execution privileges.
- **Input validation, file authorization, least privilege, resource limits, and sandboxing** are independent defense layers that must work alongside executable allowlisting.
- Proper testing must prove **the binary cannot change, argv/structure are server-decided, resources are authorized, environment is controlled, and side effects are bounded**.
