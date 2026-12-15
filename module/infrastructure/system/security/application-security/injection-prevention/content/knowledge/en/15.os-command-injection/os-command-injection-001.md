# What Is OS Command Injection? Mechanisms, Impact, and Context-Aware Defenses

## 1. Concept and Root Cause

**OS command injection** is a vulnerability that occurs when **untrusted data** is concatenated or interpreted as **syntax of an operating system command**. Instead of serving solely as a filename, address, search parameter, or text snippet, the data can influence which program is executed, the number of commands, control flow, paths, or actions performed by the process.

For example, consider a service that receives a hostname to check connectivity status. If the application concatenates this value into a command string and passes it to a shell, special characters in the value may be interpreted by the shell as **command separators, operators, or command substitution syntax**. Allowing users to enter a hostname is a legitimate feature; allowing input to determine command structure is a design flaw.

In injection prevention systems, the principle is similar to SQL injection, LDAP injection, template injection, and prompt injection: **the boundary between data and instructions is broken**. However, each type uses a different interpreter. With OS command injection, the execution point is typically a shell such as `/bin/sh`, `bash`, `cmd.exe`, `PowerShell`, or an operating system API that launches a process.

### Three Points to Distinguish

1. **Dangerous input is not automatically a vulnerability.** A filename containing a semicolon may be completely valid; it only becomes an injection risk when placed in a context that interprets that character as a command.
2. **A shell is not required for all types of risks when running a program.** Passing separate arguments to a process usually prevents *shell command injection*, but a target program may still interpret a value as an *option*, *subcommand*, sensitive filename, or its own domain-specific language.
3. **Least privilege limits the consequences; it does not fix injection at the root.** A low-privilege process can still read/modify data within its scope, consume CPU resources, or send requests to network destinations it is permitted to reach.

### Learning Objectives

After this lesson, learners should be able to:

- Explain how OS command injection differs from invoking a legitimate program with data arguments.
- Identify boundaries from HTTP/queue/file/database to the shell, process launcher, and child program.
- Understand risks from shell separators, quoting, command substitution, option injection, and environment configuration.
- Prefer library APIs; when launching a process is unavoidable, use a fixed executable and separate arguments.
- Design validation, authorization, sandboxing, resource limits, and corresponding tests.

## 2. Trust Boundary: How Does Data Become a Command?

A request passing through multiple layers may look like this:

```mermaid
flowchart TD
    A["User / webhook / queue / file"] --> B["Parse + validate input"]
    B --> C["Business handler"]
    C --> D{"Interact with the OS?"}
    D -->|"Use library API"| E["Structured operation"]
    D -->|"Concatenate string then invoke shell"| F["Shell interprets both command and input"]
    D -->|"Fixed executable + argv"| G["OS creates process with separate arguments"]
    F --> H["Risk of data becoming shell syntax"]
    G --> I["Still must check options, paths, and permissions"]
```

Input does not only arrive directly from a query parameter. It can travel a long path:

- An image filename uploaded by a user, stored in a database, and later processed by a batch worker.
- A URL, email address, directory name, or export parameter read from a message queue.
- A repository name, Git branch name, commit message, or CI/CD label.
- Configuration files, metadata from a partner API, or text fragments proposed by an LLM.
- Object names in cloud storage, attachment filenames, or paths extracted from an archive.

Even though input has passed through a database or queue, **its original source may still be untrusted**. The fact that a string "came from an internal system" does not make it safe to become shell syntax.

### Common Sink Locations

| Language / Environment | Calls to Watch | What to Check |
| --- | --- | --- |
| Node.js | `child_process.exec`, `spawn` with `shell: true` | Is an untrusted string passed into a shell? |
| Python | `os.system`, `subprocess.run(..., shell=True)` | Is input concatenated into a command string? |
| Java | `Runtime.exec`, `ProcessBuilder` | Is a shell invoked explicitly? Are arguments separated properly? |
| PHP | `system`, `exec`, `shell_exec`, backticks | Is input interpreted as a command? |
| Ruby | `system`, `exec`, `Open3` | Which overload uses a shell, and which argv elements are user-controlled? |
| Go | `os/exec`, calls to `sh -c` | Is an intermediate shell or dynamic option used? |
| Bash / CI scripts | `eval`, `sh -c`, variable interpolation into source | Are variables turned into a shell program? |
| Container / job runner | `command`, `args`, entrypoint | Can the client decide the executable, image, flags, or mounts? |

An API name alone is not enough to draw a conclusion. Some APIs launch a process directly, some invoke a shell, and behavior can depend on platform/overload/configuration. **You must inspect the actual arguments and data flow**.

## 3. Classic Example: Concatenating Input into a ping Command

An API uses a hostname from a query parameter to check connectivity:

```js
import { exec } from "node:child_process";

// UNSAFE: hostname from the request becomes part of the shell source.
function checkHost(untrustedHostname) {
  exec("ping -c 1 " + untrustedHostname, (error, stdout) => {
    // ...
  });
}
```

In a Unix-like environment, a shell string contains characters with control meaning. For example, an illustrative input representation:

```text
example.org; echo INJECTED
```

The constructed command string will be equivalent to:

```sh
ping -c 1 example.org; echo INJECTED
```

Here, `;` is a command separator in many POSIX shells. The shell may run `ping` and then run `echo`: the input is no longer processed purely as a hostname. `echo INJECTED` is a harmless illustrative action; the same mechanism can lead to more severe actions if the process has suitable privileges and environment.

**The problem does not lie in the `ping` command itself**, but in how the command is constructed and how the shell is allowed to process untrusted input. Replacing `ping` with `convert`, `tar`, `git`, or another program does not fix the weakness if strings are still concatenated and passed to a shell.

### Design-Oriented Fix Example

When the actual requirement is to check a host, it is best to use a dedicated DNS/network API with controls over purpose, destination address, and execution time. If using an external program is **mandatory**, pass the executable and arguments separately:

```js
import { execFile } from "node:child_process";

function pingHost(hostname, callback) {
  // Assumes hostname has already been validated against the business contract.
  execFile(
    "/usr/bin/ping",
    ["-c", "1", "--", hostname],
    { timeout: 3000, maxBuffer: 64 * 1024 },
    callback
  );
}
```

The example assumes a `ping` build that supports `--` to end options; **not every `ping` version on every operating system supports it**, so the target program must be verified. If not supported, a corresponding API or option-control technique is required. Hostname validation must also account for **SSRF-like network abuse**: a syntactically valid hostname can still point to internal network resources or destinations outside the permitted scope.

`execFile` does not use a shell by default on appropriate platforms, preventing characters like `;`, `|`, or spaces within a single argument from automatically becoming shell tokens. However, the executable can still interpret the value according to its own logic. Thus, this API **reduces one specific class of risk**, rather than guaranteeing comprehensive safety.

## 4. The Shell Understands Syntax Differently from the Target Program

A shell is a *command interpreter*: it receives **source text**, splits it into tokens, and applies rules such as expansion, redirection, pipelines, and conditional execution before invoking a program.

Certain characters/syntax have special roles in specific shells:

| Illustrative Syntax | Common Meaning in POSIX Shells | Why It Relates to Injection |
| --- | --- | --- |
| `;` | Terminates one command to start another | Can add unintended actions |
| `&&` / `||` | Executes the next command conditionally on success/failure | Can alter control flow |
| `|` | Pipes output from one command to another | Can cause data to be processed by another program |
| `>` / `<` | Redirects output/input | Can read/write unintended files |
| `$(...)` | Command substitution | Can run a command when the shell expands the expression |
| Backticks | A form of command substitution in many POSIX shells | Input can create a command that runs implicitly |
| Quotes, backslash, whitespace | Quoting/escaping and token-splitting rules | Manual string concatenation easily gets context wrong |
| Newline | Can terminate a command | Multi-line input can alter the script |

**Syntax depends on the shell.** Windows `cmd.exe`, PowerShell, and POSIX shells do not share the exact same escaping, expansion, and quoting rules; for example, percent signs, carets, environment variable sequences, or pipelines have different meanings. Do not take a filter built for Linux and apply it directly to Windows and declare it safe.

The interpretation flow can consist of multiple layers:

```text
HTTP query is URL-decoded
   → Application concatenates command string
   → Shell parses quotes, expansion, separators
   → Operating system creates process
   → Target program parses argv/flags itself
   → Program may open files, make network calls, or run subprograms
```

Therefore, **validating at one layer while using the data at another layer** is the source of many injection vulnerabilities. Do not use "encode shell characters" tricks as a general-purpose defense, because decoding layers, quoting, and shell dialects can change the meaning of the data.

## 5. How Do Command Injection, Argument Injection, and Path Traversal Differ?

These flaws can be related, but they are not identical:

| Risk Type | Where Does Data Take Effect? | Conceptual Example | Core Defense |
| --- | --- | --- | --- |
| **Shell command injection** | Syntax processed by the shell | Data contains `;`, pipelines, or substitution in a shell string | Avoid the shell; use structured APIs and separate argv |
| **Argument/option injection** | How the **target program** parses arguments | Filename starting with `-` is interpreted as an option | Use an option allowlist, `--` if supported, validate names and program API |
| **Path traversal** | File path of the program or filesystem | `../` escapes the storage directory | Internal IDs, path resolution, root/symlink checks |
| **Executable selection abuse** | Which program is executed | User decides the executable or subcommand | Fixed/allowlisted executable; never trust commands from requests |
| **Environment/PATH hijack** | How the OS/tool selects libraries/programs or behavior | Process inherits a controlled `PATH` or environment variables | Absolute executable path, minimal fixed env, controlled cwd |
| **SSRF via external tool** | Network address the subprocess connects to | Valid URL that points to an internal service | Egress policy, URL/IP validation, and network permissions |

In particular, **not using a shell** only removes the **shell's** interpretation of data. A command like `tar`, `git`, or an image conversion program still has its own set of options; if a user-supplied parameter is interpreted as a flag, it can alter the functionality intended by the application. Some programs accept `--` to mark the end of options; some do not. You must inspect the exact command being invoked and restrict the set of valid parameters.

## 6. Possible Impacts

Depending on the privileges of the process, shell, and invoked tool, injection can lead to:

- **Data leakage:** reading configuration files, secrets, user information, or exfiltrating data over network connections within the process's access scope.
- **Loss of integrity:** modifying/deleting files, writing corrupted data, tampering with processes, or altering batch job results.
- **Service disruption:** consuming CPU/memory, spawning many processes, holding locks, reading huge files, or running non-terminating commands.
- **Lateral movement to other resources:** using the service's credentials/network permissions to access DBs, object storage, or internal services.
- **Business logic distortion:** executing backup/export/import operations with unintended filenames, flags, or destinations.

**Not every case leads to full server takeover.** Consequences depend on the actual privileges of the process, filesystem/network restrictions, ability to invoke subprograms, and other protective layers. However, a process that only has permissions over **the application's own critical data** can already cause significant damage.

## 7. Defense Priority Order: Avoiding the Shell Is the First Choice

A system has multiple options when it needs to interact with the operating system. Recommended priority order:

1. **Do not spawn a process if an appropriate library API already exists.** Use libraries to read/write files, compute hashes, process images, compress data, or parse URLs whenever possible. This eliminates an unnecessary command parser layer.
2. **If a process is required, choose an application-controlled executable and pass separate arguments.** Do not turn input into a command string for a shell.
3. **Restrict the meaning of each argument.** Validate types, enums, sizes, paths, and options; use `--` when the program supports it, and do not let users choose dangerous flags.
4. **Restrict the capabilities of the child process.** Low-privilege service account, isolated filesystem/mounts, controlled network egress, minimal secrets, and CPU/memory/time limits.
5. **Test the behavior of the child program as well.** Passing separate argv does not prove the executable's internal parser is safe against arbitrary input.

### Example: Computing a File Hash Without Invoking a Shell

Instead of the shell command `sha256sum <file>`, Python can use the standard library:

```python
import hashlib
from pathlib import Path

def sha256_file(file_path: Path) -> str:
    """file_path must be validated and managed by the backend."""
    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for block in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

This snippet **has no shell command injection**, because no command source is sent to a shell. However, `file_path` must still be authorized for access and must not lead outside the storage area (path traversal, symlinks, race conditions). Switching to a library API **shifts remaining risks into the proper context** rather than eliminating all protection requirements.

Similar examples:

| Need | Approach Typically Requiring No Shell |
| --- | --- |
| Copying or renaming files | Language's filesystem API |
| Computing hashes | Crypto/hashing library |
| Creating archives | Trusted archive library; control extraction paths and quotas |
| DNS lookup | DNS resolver API combined with target allowlist |
| Sending HTTP requests | HTTP client library with URL/redirect/egress policy |
| Processing JSON/XML | Standard parser with safe configuration |
| Image processing | Dedicated library or sandboxed service; validate content |

Do not switch from calling a shell to using a library that automatically "runs commands on your behalf" if that library still executes external programs with unchecked input. When evaluating dependencies, you must understand whether they spawn subprocesses or compile commands from data.

## 8. When Running a Process Is Mandatory: Organizing argv Across Languages

### 8.1. Node.js: exec Is Not the Same as execFile/spawn

```js
import { exec, execFile, spawn } from "node:child_process";

// UNSAFE when untrusted input becomes shell source.
exec("file --mime-type " + untrustedFilePath, () => {});

// Assumes authorizedPath is determined by the backend, not taken raw from the client.
// With a 'file' build that supports '--', options and pathname are clearly separated.
execFile(
  "/usr/bin/file",
  ["--mime-type", "--", authorizedPath],
  {
    shell: false,
    timeout: 3000,
    maxBuffer: 64 * 1024
  },
  (error, stdout, stderr) => {
    if (error) {
      // Log a normalized error type; do not expose raw stderr to the client.
      return;
    }
    // stdout must still be checked for type/size before use.
  }
);

// spawn also takes an executable and an argument array.
const child = spawn(
  "/usr/bin/file",
  ["--mime-type", "--", authorizedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);
```

In the `spawn` example, a real application must **read/limit both stdout and stderr**, handle `error`, `close`, timeouts, and process termination. If pipes are not consumed, the child process can block when the buffer fills up. You must set deadlines and output limits; do not treat `maxBuffer` as a universal quota for all processes or for `spawn`.

**Windows note:** Executable paths, invoking `.bat`/`.cmd`, passing command lines to Win32, and shell behavior differ from Unix. Do not assume a command crafted on Linux will work or be quoted identically on Windows; use platform-appropriate APIs and executable choices, and avoid running shell scripts via requests.

### 8.2. Python: Use List Args with subprocess, Do Not Use shell=True

```python
import subprocess
from pathlib import Path

def inspect_file(authorized_path: Path) -> None:
    # authorized_path is server-generated or has had permissions/path checked.
    subprocess.run(
        ["/usr/bin/file", "--mime-type", "--", str(authorized_path)],
        shell=False,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
```

`subprocess.run` with a **list argument** and `shell=False` prevents a POSIX shell from interpreting `;`, `|`, or `$(...)` inside a list element. That is the defense against shell command injection at the process launcher layer. The example above assumes the `file` program exists at a fixed path and supports `--`; you must verify the actual installation.

`check=True` causes a non-zero exit code to raise an exception; the calling layer must translate it into an appropriate error rather than returning raw command-line details or internal file paths to the user. The example discards MIME output and only illustrates running a process with separate arguments. When business logic needs to **collect stdout/stderr**, it must implement collection with **limits during reading**; checking length *after* `capture_output=True` has already buffered the entire output does not truly bound memory. Timeouts must be accounted for alongside request deadlines/quotas, and paths/permissions must be verified **before** execution.

### 8.3. Java: Structured ProcessBuilder

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

// authorizedPath is controlled by the backend; target program supports '--'.
ProcessBuilder builder = new ProcessBuilder(
    List.of("/usr/bin/file", "--mime-type", "--", authorizedPath)
);
// Example only checks exit status and does not collect output.
builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
builder.redirectError(ProcessBuilder.Redirect.DISCARD);
Process process = builder.start();

try {
    boolean finished = process.waitFor(3, TimeUnit.SECONDS);
    if (!finished) {
        process.destroyForcibly();
        throw new IOException("PROCESS_TIMEOUT");
    }
    if (process.exitValue() != 0) {
        throw new IOException("PROCESS_FAILED");
    }
} finally {
    process.destroy();
}
```

This snippet **illustrates the argv concept** and is not a complete process-handling utility. The example discards stdout/stderr to avoid pipe buffering issues. If the application needs output, it must read streams **while the process is running**, with byte limits, rather than waiting for `waitFor` before reading; otherwise, full pipe buffers can cause deadlocks and spurious timeouts. A trusted process-management library can help organize timeouts, output capture, and process-tree termination.

In Java, `Runtime.exec(String)` does not automatically mean "execute a POSIX shell script," yet the single-string form can be tokenized in hard-to-control ways. If you use `ProcessBuilder("sh", "-c", commandString)` or `cmd.exe /c`, you have **deliberately reopened the shell parser**. Prefer an argument array and a fixed executable.

### Lessons Learned from the Three Languages

A rule you can verify during code review:

> Never pass a command **constructed from external input** to a command interpreter; pass values as arguments to a **fixed operation** chosen by the application.

The "fixed operation" condition is crucial. Passing `["/usr/bin/...", arg]` is structured, but if the executable or an argument contains a **subcommand name** that the user can control, the application must still verify validity and permissions.

## 9. Argument Injection: Even Without a Shell, You Must Understand the Tool's Language

Consider a CLI that accepts options via the `-` character. If an API expects a filename but allows filenames starting with `-`, the tool may interpret it as an option. For instance, imagine the target program accepts `--output` to specify where to write; an untrusted value read as an option could alter where results are created.

In this case, **no shell needs to be present**. The target program is the second parser, and data is being placed into a region where it carries control meaning for that parser.

Mitigations:

1. **Prefer library APIs** to express operations with explicit data types, eliminating the need for an option parser.
2. **Executables and flags must be fixed** or chosen from an intentional allowlist.
3. **Use `--` when the program supports it** to terminate the option list before pathnames; verify the exact CLI version.
4. **Use absolute paths or server-generated paths** when a tool needs a filename; validate root containment, symlinks, and access permissions.
5. **Do not pass input as a subcommand, expression, or script** when only a data value is needed.
6. **Limit the count and size of arguments**, runtime, and output; even a valid flag can trigger excessive work.

Some programs embed a **mini-language** right inside an argument: for example, search regexes, image-tool expressions, version-control commands, or file-format interpreters. An argv array prevents shell splitting, **but does not turn regexes, query expressions, or templates into literal text**. If the feature requires literal search, use the tool's literal mode or a data search API; if expressions are allowed, enforce corresponding contracts/allowlists/quotas.

### Do Not Treat String Sanitization as the Sole Answer

For example, a regex that strips semicolons may miss how a shell interprets newlines, substitution, quotes, escapes, environment variables, or other syntax. If you continue calling `sh -c` with the "filtered" input, the application still retains **a boundary-violating interpretation mechanism**.

Allowlist validation is useful for hostnames, file IDs, action enums, or options, but must be **combined with** changing how the process is invoked. For free-form text, blocking all shell-like characters often breaks business functionality without guaranteeing safety when the data is later used in another context.

## 10. File Paths, Working Directory, Environment, and Executable Lookup

Even with a fixed executable and argv, a process's behavior can be governed by **paths, working directory, and environment variables**:

| Surface | Example Risk | Proper Design |
| --- | --- | --- |
| Executable lookup | Modified `PATH` causes the app to run a spoofed binary | Use an absolute path to a controlled binary; protect file permissions |
| Working directory | Relative path points to an unintended location | Choose a trusted fixed `cwd`; restrict relative paths |
| Environment variables | Tool configs, variables affecting loaders/plugins or HTTP proxies | Construct env from a minimal allowlist; do not inherit unnecessary secrets |
| Input file | Path traversal, symlinks, files outside workspace | Server-generated IDs, root restrictions, and real file checks |
| Output file | Overwriting sensitive files or creating artifacts in wrong locations | Dedicated output directory, random names, proper permissions/atomic creation |
| Temporary directory | Race conditions, symlinks, predictable filenames | Safe temp-file creation APIs and appropriate permissions |
| Network | CLI fetches internal or out-of-policy URLs | URL/host/IP policies, DNS/redirect checks, and egress network controls |

For example, an archive-processing worker receives a filename from outside. The filename may contain no semicolons and thus **cause no shell injection**, yet the archive can still contain `../`, symlinks, or oversized files and compromise the storage area. These are separate risks that must be handled at the **file/archive parser and filesystem** layers; do not lump everything under "OS command injection" and try to block it with a single regex.

When complex commands must be run via an external tool, a lower-risk design is typically: upload the file to an isolated area, assign an internal ID, normalize metadata, choose fixed executable/flags, mount only required read/write areas, restrict network, time, and output, and verify the returned artifact before bringing it into the application.

## 11. Defense in Depth: Least Privilege and Blast-Radius Limits

Injection prevention prioritizes **preventing data from becoming commands**. Yet a file-processing program, a dependency, or a process-invocation branch can still have bugs. You must design damage-reduction layers:

| Layer | Measure | Meaning When a Command Is Abused |
| --- | --- | --- |
| Process identity | Run a dedicated service account, not root/administrator, no `sudo` | Does not automatically hold full-host privileges |
| Filesystem | Read-only code/config, write only to required output areas, avoid sensitive mounts | Limits ability to overwrite or read other files |
| Container/sandbox | Non-privileged, minimal capabilities, namespaces, seccomp/AppArmor/SELinux per platform | Reduces scope of host/kernel interaction |
| Secrets | Grant only required credentials, narrow scope, appropriate lifetime | Reduces secrets that can be read |
| Network | Egress allowlist, block internal networks/metadata service when unnecessary | Limits connections outside intended function |
| Resource quotas | Timeouts, CPU/memory, process count, output bytes, disk quota | Limits DoS and runaway tasks |
| Application authorization | Permitted principal, tenant, action, file ID | Does not use worker privileges on behalf of unauthorized callers |
| Observability | Controlled logs/audits, stable error codes, anomaly alerts | Early detection and incident investigation |

**Do not equate a container with a complete sandbox.** Containers still share a kernel, mounts, network, and credentials; if run privileged or with Docker socket/host filesystem mounts, the privilege scope can be very broad. Effective privileges must be verified at runtime.

### Controlling User Privileges vs. Worker Privileges

A worker having permission to read files in `/srv/app/jobs` does not mean every user is allowed to ask it to read every file in that directory. If an API accepts `jobId`, it must verify that the job belongs to the tenant, the caller is authorized to operate on it, and business state permits it. The worker then builds the path from the **authorized ID**. If users are allowed to pass arbitrary `path` values, the application is prone to path traversal or confused deputy flaws even without shell command injection.

Similarly, if a child program makes network calls, the user-chosen destination must be checked. A valid URL can resolve to an internal address after DNS lookup or redirects; this is the risk of **SSRF via subprocess**, and egress policy provides an additional protective layer.

### Never Fall Back to Higher Privileges on Error

A dangerous error-handling pattern is: if a process running under a normal role returns permission denied, the application automatically retries using `sudo` or admin credentials. This turns every input/permission error into a privilege-escalation path. Treat permission errors as a sign to review **business authorization** or deployment configuration; never automatically grant more privileges to a request.

## 12. Validation and Escaping: Useful Roles, but They Do Not Change the Execution Boundary

### Validating by Data Type

| Input Data | Contract to Enforce | Execution Point to Protect |
| --- | --- | --- |
| Hostname | Valid FQDN/IP, length, and permitted destination | DNS/network client, egress; do not concatenate into shell |
| Job ID | Server-issued UUID or ID, object ownership | Server-side metadata and file lookup |
| Filename | Type, length, prefix/root, path resolution | Filesystem API/argv; avoid options and symlinks |
| Action | Enum of permitted functions | Select fixed branch/CLI flags |
| Image encoding params | Width/height/format within range/enum | Image processing library or executable with fixed flags |
| Free-form text | String, encoding, length; may contain shell characters | Pass as data, do not turn into shell source |
| URL to fetch | Scheme, host, IP, redirects, port, quota | HTTP library, network policy, and permissions |

Some fields should not allow values starting with `-` if placed in a CLI filename position and the tool does not support `--`. However, merely blocking `-` may still be insufficient if the tool has multiple syntaxes, prefixes, or special file formats. You must check **the tool's actual parser**.

### Escaping Is Only a Narrow Measure When a Shell Cannot Be Avoided

A legacy system sometimes must invoke a shell because the task is to execute a fixed script. In that case:

1. Keep the **shell script/source owned by the application** and do not let requests supply shell fragments.
2. Pass data via argv, stdin, or controlled files rather than interpolating directly into the script.
3. If quoting is required due to technical constraints, use a **quoting library specific to the exact shell and platform**, testing Unicode, newlines, empty strings, and metacharacters; do not invent a homemade "escape every shell" function.
4. Do not use `eval` or open another `sh -c` round inside the script.
5. Keep privileges low, isolate the process, and plan to retire the legacy design when appropriate.

**Lower-risk design example:** Instead of constructing a string `sh -c "tool --file <input>"`, invoke a **fixed script** with an argv array and let the script handle `"$1"` according to its own semantics. Even though a shell runs inside the script, the script itself is application-owned; data is not used to generate new shell source. The script must quote variables appropriately for the context and avoid commands like `eval`.

There is no single "sanitize once" solution for all cases. Shell quoting, SQL parameterization, HTML output encoding, LDAP filter escaping, XPath expression handling, and prompt-injection defenses address **different contexts**. An HTML-escaped value is not automatically safe when concatenated into a shell.

## 13. Second-Order OS Command Injection and Interfaces with Other Systems

### Second-Order Command Injection

Dangerous data can be stored safely before execution:

```text
User submits filename/job label
  → API stores it in database via parameterized query
  → Worker reads it back minutes later
  → Worker concatenates value into shell command
  → Shell interprets it as part of the command
```

A prepared statement at the database-write step only protects **SQL at write time**; it does not protect the shell when the worker uses it. This is called **second-order injection** because the payload only causes harm at a later stage. Sources like uploaded filenames, job labels, commit messages, or configurations previously written from requests must still be treated as untrusted data at process-creation time.

### Boundary with AI Agents and Automation

A system using an LLM might ask the model to propose commands to handle a task. If the backend takes model-generated text and passes it straight into a shell, the system has granted **command-control capability** to content that could be influenced by prompt injection in emails, web pages, or logs.

A safer design is:

- The AI only returns a **typed business intent**, e.g., `{"task":"convert_image","format":"png","fileId":"..."}`.
- The backend validates schema/enums, principal, file permissions, and quotas.
- The backend selects fixed executable/flags or a library; it never takes a raw `command` from the AI.
- Sensitive actions require additional authentication/approval as needed.
- Tools/backends do not open a broad shell simply because the model claims the command is permitted.

This separates two concerns: prompt injection might cause the AI to **propose** the wrong action, while backend least privilege and structured APIs keep **execution** within policy.

### Contexts Easily Misunderstood

A webhook containing a `script` field might be text to store, or a script executed as a product feature. If the feature allows customers to run code, that is an **untrusted code execution platform** requiring a purpose-built sandbox, quotas, isolation, and permission policies; it should not be solved by "stripping a few characters" and executing it inside the application environment.

In CI/CD, branch names and filenames in pull requests are also contributor-controlled. If a pipeline interpolates them into a shell line, command injection can occur even without an HTTP endpoint. Never pass production secrets to jobs running untrusted content or pull requests from unapproved sources.

## 14. Identifying and Testing for OS Command Injection

### Read Code to Find Sinks, Not Just Payloads

An effective review process:

1. Identify every place that can spawn a subprocess: process launchers, CLI helper wrappers, shell scripts, image converters, archive tools, job runners, and libraries with shell options.
2. Trace each argument, executable, `cwd`, env, and file path back to its data source; clearly mark where untrusted data enters.
3. Check whether an explicit or implicit shell interpreter is used; look for `sh -c`, `cmd /c`, `powershell -Command`, `shell=True`, `shell: true`, `eval`.
4. Check whether parts of a command are concatenated from requests/DB/queues; examine quoting per dialect.
5. If no shell is used, inspect the program's **option parser** and the source selecting executables, subcommands, flags, and paths.
6. Check privileges, network, secrets, quotas, timeouts, output handling, and fallback/retry paths.
7. Run integration tests in an isolated environment and verify actual side effects, not just HTTP status codes.

### Sample Test Matrix

| Case | Purpose | Expected Behavior When Properly Designed |
| --- | --- | --- |
| Normal hostname | Valid business path | Invokes only the permitted operation within timeout |
| Value containing `;` or newline | Detect shell tokenization | Remains a single value; does not create a second command |
| Value containing `&&`, `|`, `$(...)` | Detect command control/substitution | Not interpreted by a shell; input rejected if outside contract |
| Filename with spaces and quotes | Detect concatenation/quoting bugs | Passed intact as a single argument if valid |
| Filename starting with `-` | Detect option injection | Does not become an option; uses `--` if supported or rejected |
| Filename `../...` | Path traversal | Does not escape authorized storage area |
| Exe/subcommand from request | Unauthorized program selection | No generic command endpoint; only permitted enums |
| Long, Unicode, NUL input | Check type/size and framing | Validated and handled consistently; does not crash/hang process |
| URL pointing to internal network | SSRF via external tool | Blocked by egress/network policy and URL checks |
| Process exceeds time limit | DoS | Terminated on timeout and resources reclaimed |
| Oversized output | Memory/log exhaustion | Bounded or stopped safely |
| Insufficient filesystem permissions | Verify least privilege | Does not retry with admin role; reports appropriate error |
| Non-zero exit code or stderr | Verify error handling | Does not return raw stderr/paths/secrets to client |
| DB/queue data with shell syntax | Second-order injection | Never interpolated into a command string |
| AI generates out-of-enum command | Tool restriction | Backend rejects; does not open an arbitrary shell |

### Example Behavioral Test with a Mock Process

To test an API without executing an external program, you can inject a mock **process runner** and assert the argument list passed:

```ts
type Runner = (
  executable: string,
  args: string[]
) => Promise<void>;

async function inspectAuthorizedFile(
  filePathFromServer: string,
  runner: Runner
) {
  // Assumes filePathFromServer has already been authorized and resolved.
  await runner("/usr/bin/file", [
    "--mime-type",
    "--",
    filePathFromServer
  ]);
}

const calls: Array<{exe: string; args: string[]}> = [];
const fakeRunner: Runner = async (exe, args) => {
  calls.push({ exe, args });
};

await inspectAuthorizedFile(
  "/srv/app/uploads/file with ; spaces.txt",
  fakeRunner
);

if (calls.length !== 1 ||
    calls[0].exe !== "/usr/bin/file" ||
    calls[0].args.length !== 3 ||
    calls[0].args[2] !== "/srv/app/uploads/file with ; spaces.txt") {
  throw new Error("UNEXPECTED_COMMAND_SHAPE");
}
```

This test verifies that input is not automatically split into multiple arguments **at the application layer**. It **does not prove** that the real executable will not interpret dangerous options, that the sandbox works, or that the production process runner does not use a shell. It must be combined with integration tests on the deployed operating system and tool version.

### Safe Testing and Scope Boundaries

Use an **authorized test environment**, dummy data, low-privilege accounts, and harmless tools to verify whether a string can alter command structure. Do not run destructive payloads, delete data, or read real secrets. In multi-tenant environments, tests must confirm that no out-of-scope files are read/written and no out-of-policy network connections are made.

Do not declare safety just because a string like `; echo TEST` did not execute: the program might be running on Windows, using a different shell, or routing input into another option/parser. Conclusions must be based on **execution structure**, actual privileges, and integration tests in the target environment.

## 15. Errors and Safe Operational Observability

A process can fail due to invalid input, missing resources, permission denied, timeout, non-zero exit code, or OS termination. Responses should distinguish cases:

| Situation | Recommended Behavior |
| --- | --- |
| Input violates contract | Return validation error; do not start process |
| Caller lacks permission on file/job | Deny authorization before process launch |
| Missing executable or config error | Report system error; do not attempt shell fallback |
| Non-zero exit code | Log error type and operation; do not return raw command/stdout/stderr |
| Timeout, oversized output | Terminate process and related resources; return controlled error |
| Process denied permission | Fail closed; do not silently elevate privileges |
| Network blocked by policy | Do not retry through a less-restricted proxy or endpoint |

Logs can record **operation ID, allowlisted executable, exit code outcome, duration, timeout, and correlation ID**. Do not log raw commands containing tokens, passwords, sensitive paths, or full stdout/stderr from untrusted programs in general logs. If a portion of user data must be logged, bound its length and handle newline characters to prevent log forging.

Monitoring process timeout counts, rejected input counts, denied filesystem/network accesses, and CPU/memory usage can help detect abuse. However, a spike in errors does not by itself prove command injection; combine telemetry with code review and per-step tracing.

## 16. Checklist and Self-Assessment Scenarios

### Code Review Checklist

1. Is a shell/process invoked anywhere, directly or via helpers/dependencies, using data from HTTP, queues, DBs, files, or AI?
2. Can the CLI be replaced with an appropriate library API?
3. If running a process is mandatory, is the executable fixed and are arguments passed separately instead of concatenated into shell source?
4. Is there any `shell: true`, `shell=True`, `sh -c`, `cmd /c`, `eval`, or shell script variable built from input?
5. Could arguments become dangerous flags, subcommands, expressions, or paths for the tool?
6. Are hostnames, URLs, filenames, job IDs, actions, ranges, and enums validated against a contract?
7. Are resource/tenant ownership and **business authorization** checked before creating the process?
8. Do `cwd`, `PATH`, executable, environment, temporary files, and secrets come from trusted, low-privilege sources?
9. Are network egress, filesystem, capabilities, CPU/memory, process counts, timeouts, and output bytes bounded?
10. Do process errors fall back to a shell or retry with higher privileges?
11. Is data previously stored in a DB/queue still treated as untrusted at time of use?
12. Do tests prove that input cannot alter command structure, access unauthorized files/networks, or cause side effects?
13. When process output is fed into HTML, databases, templates, or LLMs, are context-specific defenses still applied?

### Scenario 1 — Is Escaping a Few Characters Enough?

An API strips `;` and `&` from a hostname but still calls `exec("ping " + hostname)`.

**Analysis:** Still unsafe. Shells have many interpretation mechanisms beyond those two characters, and the hostname could target internal networks or unwanted options. Switch to a DNS/network API or a fixed executable/argv; validate the hostname and permitted destinations, and bound runtime.

### Scenario 2 — execFile Is Used; Why Still Review?

A worker calls `execFile("tool", [userProvidedOption, filename])` with `shell: false`.

**Analysis:** Shell injection is reduced, but `userProvidedOption` can change how the tool operates. The executable is also resolved via the environment if a relative name is used. You must use a fixed executable path and map options from business enums.

### Scenario 3 — A Prepared Statement Was Used to Store the Filename

The filename was safely written to the DB using a parameterized query, but a batch worker reads it back and concatenates it into `sh -c`.

**Analysis:** This is **second-order command injection**. Prepared statements prevent SQL injection at write time, not the filename becoming shell syntax later. The worker must derive the path from controlled metadata and pass it as a separate argument, preferably without a shell.

### Scenario 4 — Is Running as Non-Root Enough?

A service does not run as root, but holds an object-storage access token and network reachability to many internal services. It concatenates a URL into a downloader's shell command.

**Analysis:** The process can still abuse the token, network, and data within its current scope. Avoid the shell and control URLs/redirects/IPs, narrow credential scope, and enforce egress controls and quotas. Least privilege reduces blast radius; it does not fix the injection source.

### Scenario 5 — AI Proposes a Shell Command

An agent reads an external document and produces a `command` text; the backend takes this text and runs it on the server.

**Analysis:** External content can contain prompt injection causing the agent to change goals. The backend should not expose a "run any command" tool for routine tasks; it needs business-scoped tools with schemas/enums, authorization, and fixed executable/argv, plus approval for sensitive actions when needed.

**Key Takeaway:** **OS command injection is the confusion between data and operating system command syntax.** The primary defense is eliminating the need to invoke a shell, using structured APIs or fixed executables with separate argv, and then controlling options, paths, privileges, environment, and process resources. Untrusted data must never be elevated to execution authority merely because it was validated, stored in a DB, read from a queue, or proposed by an AI.
