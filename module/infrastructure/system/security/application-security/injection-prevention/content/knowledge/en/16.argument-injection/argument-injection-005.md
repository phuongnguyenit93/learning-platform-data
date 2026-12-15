# Argument Boundary: Protecting Argument Boundaries When Invoking External Programs

## Learning Objectives

After this lesson, learners can:

1. Explain **argument boundary**: an input value must preserve its role as **one argument** rather than becoming multiple tokens, multiple commands, or control syntax.
2. Distinguish **shell injection**, **argument splitting**, and **option/argument injection** in the target program's argument parser.
3. Use Python `subprocess.run([...], shell=False)`, Node.js `execFile`/`spawn`, and Java `ProcessBuilder` with structured argument lists.
4. Understand the limits of preserving one argv element: the executable can still interpret the argument as a flag, subcommand, file, URL, response file, or command language.
5. Design schemas, allowlists, option terminators, file authorization, execution environments, and resource limits suited to each CLI.
6. Write tests verifying **executable, element count, order, values, and argv semantics** along with resource access permissions.

This lesson belongs to the **Argument injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. This module covers injection when untrusted data is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, plus parameterization, output encoding, testing, and context-aware defense. The direct topic is **Argument boundary**: keeping data in its proper place during process creation, without letting input dictate program syntax or behavior.

## 1. What Is an Argument Boundary?

Many operating systems and runtimes provide a way to run an executable with a list of **arguments**. In the common POSIX model, a program can access the elements via `argv`:

~~~c
int main(int argc, char *argv[]) {
    // argc is the number of argv elements.
    // argv[0] is normally the program name/invocation.
    // argv[1] onward are the call's arguments.
}
~~~

Example:

~~~text
executable: /usr/bin/grep
arguments:
  [0] "-F"
  [1] "-n"
  [2] "--"
  [3] "O'Neil Smith"
  [4] "/srv/data/public/people.txt"
~~~

Here `"O'Neil Smith"` is **one element**: spaces, single quotes, or special characters in the value do not cause the process launcher to split it into multiple elements when the process-creation API truly accepts an argument list and does not invoke a shell.

If the application joins the parts into a single string:

~~~text
grep -F -n O'Neil Smith /srv/data/public/people.txt
~~~

and hands it to a shell, the shell must **re-parse** it: quotes, spaces, substitution, redirection, pipes, and operators can alter the boundaries the developer intended.

**There are two kinds of boundaries to protect:**

- **Physical boundary:** one value is one argv element, not split or merged into other arguments or commands.
- **Semantic boundary:** the target program must interpret that element as **data in an allowed position**, not an option/subcommand/configuration altering behavior.

The physical boundary is normally protected by argv APIs. The semantic boundary requires understanding CLI documentation and business permissions.

## 2. Dataflow Across Multiple Interpreters

~~~mermaid
flowchart TD
    A["HTTP / JSON / job / database"] --> B["Parser and schema validation"]
    B --> C["Server builds fixed executable + argv"]
    C --> D{"Pass command string through shell?"}
    D -->|Yes| E["Shell parses quotes, operators, expansion"]
    D -->|No| F["OS process creation"]
    E --> F
    F --> G["CLI parses options, subcommands, operands"]
    G --> H{"Is operand code/DSL/URL/config?"}
    H -->|Yes| I["Next parser or interpreter"]
    H -->|No| J["Process data"]
    I --> J
    J --> K["Filesystem / network / output"]
~~~

| Boundary | Meaning | Appropriate defense |
|---|---|---|
| Request → application | JSON/query becomes typed values | Schema, enums, bounds, permissions |
| Application → shell | Command string becomes shell syntax | Avoid shell; never interpolate input |
| Application → argv | List of elements passed to process | Argument list API, never re-join/re-split |
| argv → option parser | A token becomes option/operand | Allowlist and option terminator if supported |
| Operand → secondary parser | Value may be regex, script, or query | Literal mode or context-appropriate defense |
| Program → resources | Read/write files, connect network, run other commands | Authorization, sandbox, quotas |

**Safety at one boundary does not mean downstream boundaries are automatically safe.**

## 3. Three Bug Classes That Look Similar on the Surface

### 3.1 Shell Command Injection

~~~python
import subprocess

def search_unsafe(term):
    # WRONG: the shell reads the entire string, including user content.
    command = "grep -n " + term + " /srv/data/public/people.txt"
    return subprocess.run(command, shell=True, capture_output=True)
~~~

Here `term` is placed into the shell's language. Special characters can be interpreted as syntax instead of data. Removing a few punctuation marks or manually adding quotes should not be treated as a general fix: POSIX shells, `cmd.exe`, and PowerShell have different grammars.

### 3.2 Unintended Argument Splitting

~~~python
def make_args_unsafe(term):
    # WRONG: a term with spaces gets split into multiple arguments.
    return ("grep -F -- " + term + " /srv/data/public/people.txt").split()
~~~

`str.split()` does not understand full shell syntax and breaks data boundaries. `shlex.split` likewise does not make an arbitrary command string trustworthy or resolve flag selection authority.

### 3.3 Option Injection When argv Is Still Intact

~~~python
def search_incomplete(term):
    # No shell used, yet term is not guaranteed to be treated as an operand.
    return subprocess.run(
        ["/usr/bin/grep", "-F", term, "/srv/data/public/people.txt"],
        shell=False,
        capture_output=True,
    )
~~~

If `term` starts with `-`, GNU grep's parser may treat it as an option. Even though the string remains **a single argv**, program behavior can change. This is a **target-program syntax** issue, not the shell splitting elements.

| Bug | Solved by non-shell argv array? | What else is needed? |
|---|---|---|
| Shell interprets `;`, `\|`, substitution | Yes, if no shell is invoked at another layer | Check wrappers and nested interpreters |
| Spaces split a single value | Yes, if never re-joined/re-split | Unit tests for argv shape |
| `-x` argument becomes an option | No | `--` or tool-appropriate CLI mechanism |
| Data becomes regex/script expression | No | Literal mode, different parser/allowlist |
| File outside user's permissions | No | Resource authorization and sandboxing |

## 4. API Design: Accept Business Intent Instead of Raw Arguments

Do not expose an API like:

~~~json
{
  "binary": "grep",
  "command": "grep ...",
  "flags": ["-n"],
  "extraArgs": ["..."],
  "path": "/any/path"
}
~~~

Accept information with business meaning:

~~~json
{
  "fileId": "public-people",
  "term": "O'Neil Smith",
  "showLineNumber": true
}
~~~

Then the backend decides the executable, flags, and file itself. For example:

~~~text
program = /usr/bin/grep
args = ["-F", "-n", "--", "O'Neil Smith", SERVER_APPROVED_PATH]
~~~

Principles:

1. The executable is a constant or chosen from a trusted catalog; never take raw commands from the client.
2. All options/subcommands are generated by source code via allowlist mappings.
3. Client values appear only in defined **data** slots with explicit schemas.
4. Paths/URLs/resources are authorized by the backend before running.
5. Shells are not used unless genuinely needed and covered by a separately reviewed solution.
6. The tool runs with least privilege, time limits, and output limits.

## 5. Node.js: execFile Keeps Each Argument as One Element

Illustrative GNU grep example on Linux; file set and permissions are server-decided:

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const FILES = Object.freeze({
  "public-people": "/srv/data/public/people.txt",
  "public-towns": "/srv/data/public/towns.txt"
});

function resolveFile(fileId, auth) {
  if (
    typeof fileId !== "string" ||
    !Object.prototype.hasOwnProperty.call(FILES, fileId)
  ) {
    throw new Error("Unknown file");
  }
  if (!auth.canReadFile(fileId)) {
    throw new Error("Forbidden file");
  }
  return FILES[fileId];
}

function buildGrepPlan(input, auth) {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new Error("Invalid input");
  }
  const allowedKeys = ["fileId", "term", "showLineNumber"];
  if (Object.keys(input).some((key) => !allowedKeys.includes(key))) {
    throw new Error("Unknown input field");
  }

  if (
    typeof input.term !== "string" ||
    input.term.length < 1 ||
    input.term.length > 100 ||
    input.term.includes("\u0000") ||
    /[\r\n]/.test(input.term)
  ) {
    throw new Error("Invalid term");
  }
  if (typeof input.showLineNumber !== "boolean") {
    throw new Error("Invalid showLineNumber");
  }

  const resource = resolveFile(input.fileId, auth);
  const args = ["-F"];
  if (input.showLineNumber) args.push("-n");
  args.push("--", input.term, resource);

  return { executable: "/usr/bin/grep", args };
}

async function searchFile(input, auth) {
  const plan = buildGrepPlan(input, auth);
  try {
    const { stdout } = await execFileAsync(
      plan.executable,
      plan.args,
      {
        shell: false,
        timeout: 3000,
        maxBuffer: 128 * 1024,
        windowsHide: true
      }
    );
    return stdout;
  } catch (error) {
    if (error.code === 1) return ""; // GNU grep: no matches.
    throw error;
  }
}
~~~

**Why does this example preserve the boundary?**

- `execFile` receives a separate **program path** and **argument array**. Node does not concatenate `term` into a shell command because `shell: false`.
- `-F` is the literal-string search mode chosen by code; `term` does not become a regex.
- `--` is the option terminator supported by GNU grep: a `term` starting with `-` remains an operand.
- `showLineNumber` is a boolean, not an arbitrary flag from the client.
- The file path is selected by resource ID after authorization checks. `auth.canReadFile` is a hypothetical project authorizer.
- Timeout and `maxBuffer` bound API duration and buffer size, though they do not cover all OS-level resource quotas.

Files in the mapping must be reliably managed by the backend; if another actor can swap symlinks or overwrite files while running, separate filesystem permissions/sandbox constraints are required.

## 6. Python: Building argv Directly with subprocess

~~~python
from pathlib import Path
import subprocess

FILES = {
    "public-people": Path("/srv/data/public/people.txt"),
    "public-towns": Path("/srv/data/public/towns.txt"),
}


def build_argv(file_id, term, show_line_number, auth):
    if type(file_id) is not str or file_id not in FILES:
        raise ValueError("Unknown file")
    if type(term) is not str or not 1 <= len(term) <= 100:
        raise ValueError("Invalid term")
    if any(c in term for c in ("\x00", "\r", "\n")):
        raise ValueError("Invalid term")
    if type(show_line_number) is not bool:
        raise ValueError("Invalid showLineNumber")
    if not auth.can_read_file(file_id):
        raise PermissionError("Forbidden file")

    argv = ["/usr/bin/grep", "-F"]
    if show_line_number:
        argv.append("-n")
    argv.extend(["--", term, str(FILES[file_id])])
    return argv


def search_file(file_id, term, show_line_number, auth):
    argv = build_argv(file_id, term, show_line_number, auth)
    process = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if process.returncode == 1:  # No matches per GNU grep.
        return []
    if process.returncode != 0:
        raise RuntimeError("Search program failed")
    return process.stdout.splitlines()
~~~

Do not call `" ".join(argv)` and pass the string to `shell=True`, and do not take a raw `command` and call `.split()` to create args. Those operations destroy the structure the application just established.

**Limitation:** `capture_output=True` holds stdout/stderr in memory; for unbounded output, streaming with a byte budget, process termination, and quotas are needed. Timeout alone does not prevent excessive memory consumption while waiting for the process.

## 7. Java: ProcessBuilder and Separate Tokens

~~~java
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class SearchPlan {
    private static final Map<String, Path> FILES = Map.of(
        "public-people", Path.of("/srv/data/public/people.txt"),
        "public-towns", Path.of("/srv/data/public/towns.txt")
    );

    public static ProcessBuilder build(
            String fileId,
            String term,
            boolean showLineNumber,
            FileAuthorizer auth) {
        if (fileId == null || !FILES.containsKey(fileId)) {
            throw new IllegalArgumentException("Unknown file");
        }
        if (term == null || term.isEmpty() || term.length() > 100
                || term.indexOf('\u0000') >= 0
                || term.indexOf('\r') >= 0
                || term.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }
        if (!auth.canRead(fileId)) {
            throw new SecurityException("Forbidden file");
        }
        List<String> tokens = new ArrayList<>();
        tokens.add("/usr/bin/grep");
        tokens.add("-F");
        if (showLineNumber) tokens.add("-n");
        tokens.add("--");
        tokens.add(term);
        tokens.add(FILES.get(fileId).toString());

        ProcessBuilder builder = new ProcessBuilder(tokens);
        builder.directory(Path.of("/srv/data").toFile());
        return builder;
    }
}
~~~

`FileAuthorizer` is a hypothetical interface to be implemented in the application. The sample only creates the plan and does not call `start()`: during execution you must read stdout/stderr safely, enforce timeouts, check exit codes, and release resources. Calling `waitFor()` alone without draining pipes can hang the process if buffers fill up.

Avoid:

~~~java
// WRONG: Java explicitly asks a child shell to parse the string.
String command = "grep -F -- " + term + " " + filePath;
new ProcessBuilder("/bin/sh", "-c", command).start();
~~~

The example targets GNU grep on Unix systems; do not copy these paths, flags, or quoting assumptions to Windows programs without verification.

## 8. One Intact argv Is Not Necessarily Harmless Data

Consider the string:

~~~text
argv[3] = "--config=/tmp/tool.conf"
~~~

At the process launcher level, it is **one argument**. At the CLI parser level, it can be an **option instructing the tool to load configuration**. Likewise, `@some-file` can be response-file syntax, and `-e` or `-c` can trigger code evaluation mode in some programs.

Therefore distinguish:

| Slot role | What to control |
|---|---|
| Executable | Trusted, fixed program path |
| Option | Only tokens permitted by the server |
| Option value | Value with type/range/enum matching the option |
| Subcommand | Selected from an authorized action list |
| Operand string | Single argv; literal mode when needed |
| Operand file | Authorized resource ID mapped to a path |
| Operand URL | Scheme/host/redirect/SSRF policy |
| Operand expression | Parser/AST or binding of the downstream language |

There is no single `sanitizeArgument` function valid for all CLIs. **The meaning of each string depends on the executable and argument position**.

## 9. The -- Marker Closes the Options List in Supporting Programs

Many Unix utilities support `--` to end option parsing:

~~~text
grep -F -n -- -help /srv/data/public/people.txt
~~~

With GNU grep, `-help` after `--` is treated as the **search pattern**. Without the terminator, a dash-prefixed string could be interpreted as an option.

However:

1. Not every program/subcommand supports `--`.
2. Some programs have special syntax for operands even after `--`.
3. A lone `-` can mean stdin/stdout in many CLIs and requires separate handling.
4. `--` does not enforce file permissions, URLs, or environment controls.
5. `--` does not prevent injection if the application still sends a **command string through a shell**.

Check documentation and test on the specific executable/version. Do not add `--` indiscriminately to every program and treat it as complete defense.

## 10. Argument Semantics Depend on Position

A CLI may look like:

~~~text
tool [global-options] <subcommand> [subcommand-options] <operands>
~~~

If code lets the client pick `extraArgs`:

~~~javascript
// WRONG: argv array is safe from shell, yet flags are still client-chosen.
const args = ["export", ...req.body.extraArgs, inputFile];
execFile("/opt/app/bin/report-tool", args, { shell: false }, callback);
~~~

then the client can directly influence the executable's grammar. Accept business actions and map them instead:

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
  if (
    typeof reportId !== "string" ||
    !/^[a-z][a-z0-9-]{0,39}$/.test(reportId)
  ) {
    throw new Error("Invalid report ID");
  }
  return [...ACTIONS[action], "--report-id", reportId];
}
~~~

`report-tool` and the flags are a **hypothetical** CLI for illustration; a real implementation must follow the executable's documentation. Beyond validation, `reportId` still needs authorization; permissions for `preview` and `exportCsv` may differ.

## 11. Indirect Shell: When the Invoked Program Is Itself an Interpreter

A common mistake is calling the right argv API while **the executable itself is a shell**:

~~~javascript
// WRONG: Node does not add a shell, yet the app intentionally launches one.
execFile(
  "/bin/sh",
  ["-c", req.body.command],
  { shell: false },
  callback
);
~~~

Here `req.body.command` is still a single argv. However, `sh -c` has an explicit contract: evaluate that string **as shell code**. The boundary has been crossed at the inner parser.

Similar cases requiring review:

- Invoking `cmd.exe /c` or PowerShell `-Command` via an argument list.
- Passing a string to `--eval`, `--execute`, `-e`, or `-c` options of an interpreter or execution-capable tool.
- Using compilers/build tools capable of loading scripts, plugins, or macros.
- Using wrappers that run commands on remote hosts; SSH may forward the remote command portion to a shell on the other side.
- Sending an operand to a tool where that operand is treated as a query expression, regex, template, or command.

Trace the flow to the final parser:

~~~text
HTTP input
  -> single argv token
  -> program's option parser
  -> internal interpreter
  -> file/network/database
~~~

If an operand would act as a **command language**, remove the capability if unnecessary. If truly required, use templates/ASTs/parameter binding appropriate to **that language**, rather than relying solely on argv arrays.

## 12. Response Files and Config Files Create New Boundaries

Some tools support `@path` to load extra arguments from a file. Others read config includes, plugin definitions, or script paths.

~~~text
argv = ["compiler", "@options.txt"]
                         |
                         v
              compiler reads options.txt
                         |
                         v
              parses extra flags/modes
~~~

If the file is created or modified from an untrusted source, a user can control **additional options** even though the initial argv had only one token. This is a second parser boundary, not shell token splitting.

Solutions:

1. Do not expose response-file/config operands when the feature does not need them.
2. If needed, have the server generate the file from templates and allowlisted choices.
3. Config files must be owned by a trusted account; prevent other users from editing/swapping symlinks.
4. Never let clients pick arbitrary config paths, especially for high-privilege processes.
5. Test `@` syntax, includes, plugins, and config lookup against the exact executable/version.

For tools with code-execution options, an uncontrolled config file can lead to greater impact than altering a search result. Restrict process privileges and the environment the tool can access.

## 13. File Paths: Keeping One argv Can Still Read the Wrong Resource

Example:

~~~python
# No shell, yet can read unauthorized files.
path = request_json["path"]
subprocess.run(["/usr/bin/cat", path], shell=False)
~~~

The path here is **one operand**, yet the program uses the **process's filesystem permissions**, unaware of the API caller's permissions. If the service has permission to read secret files the client is forbidden from viewing, separating argv does not fix this issue.

Preferred design:

~~~text
Client sends only: fileId = "public-guide"
Backend: validate ID and check tenant/owner/ACL
Backend: map ID to a server-owned file
Backend: run tool with exact path and restricted privileges
~~~

If business logic must accept relative paths:

- Reject absolute paths and out-of-contract traversal forms.
- Resolve paths under a trusted root directory, checking **path component** boundaries, not just string prefixes.
- Handle symlinks/hardlinks, special files, mounts/UNC paths per OS.
- Reduce TOCTOU risk: the file could be swapped between check time and when the program opens it.
- Prefer file descriptors/handles or filesystem sandboxes when strong guarantees are required.

`realpath` helps, yet does not eliminate all race conditions if an attacker can still swap directories or symlinks after validation. OS permissions and file lifecycle remain important.

### A Standalone Dash Is a Special Case

In many tools, `-` means stdin or stdout. Even when `--` is present, an operand with value `-` can still carry special meaning. If the slot only accepts files from a server catalog, never let clients supply `-` directly or swap paths arbitrarily.

## 14. URLs Are argv Data Yet Can Trigger Unauthorized Network Access

A resource-fetching CLI may accept a URL as an operand. The URL remains a single argv, yet can make the backend send HTTP requests, reach internal networks, metadata services, or out-of-scope resources.

This is an **SSRF and authorization** issue, not simply argument splitting. When a feature requires URLs, control:

1. Allowed schemes and protocols.
2. Host, port, and destination IP after DNS resolution, including redirects.
3. Internal/loopback/link-local ranges and metadata endpoints if outside the feature.
4. Proxies, credentials, certificates, and file-based protocols.
5. Download size, timeouts, speed, redirect counts, and content types.
6. Network access rights of the sandboxed process.

If the feature only needs to send HTTP requests, an **HTTP client with explicit SSRF policies** is usually easier to control than a multi-purpose CLI with many options.

## 15. Windows: Argument Boundaries Differ from POSIX

On many POSIX systems, low-level APIs like `execve` take a list of arguments. On Windows, `CreateProcess` takes a command line as a string, and the runtime or target program splits it by its own rules. High-level libraries try to render an argument list into a suitable string, yet you cannot assume every native executable follows the exact same quoting/parsing rules.

Therefore:

- `cmd.exe` and PowerShell are two distinct languages; POSIX shell escaping does not apply automatically.
- `.bat`/`.cmd` files may be processed via an interpreter depending on the library and environment.
- Double quotes, backslashes, spaces, and Unicode must be tested on the exact runtime/CLI.
- Some utilities use `/option` instead of `--option`; some tools do not support `--`.
- UNC paths, drive letters, executable search paths, and environments all affect behavior.
- Shell quoting rules like `shlex.quote` are **not a universal solution for Windows**.

In cross-platform applications, maintain separate test suites for Windows and Unix platforms using the **actual executable** rather than inferring from API names.

## 16. Environment, PATH, and Current Working Directory

A process receives more than argv. It also receives a working directory, environment variables, standard streams, identity/privileges, and configuration files that the tool may search for automatically per its rules.

Do not do this:

~~~javascript
// WRONG: env/cwd chosen by client.
execFile("/opt/app/bin/report-tool", approvedArgs, {
  shell: false,
  env: req.body.env,
  cwd: req.body.cwd
}, callback);
~~~

A fixed argv sequence can behave differently if `PATH`, `HOME`, config variables, current directory, or plugin paths change. On Unix systems, certain loader or runtime variables affect how libraries are loaded; on Windows, executable/library search rules differ.

Design requirements:

- Choose an **absolute executable path** in a location with trusted file permissions.
- Fix `cwd` inside a server-managed directory.
- Pass only needed environment variables; avoid inheriting secrets the child does not need.
- Never take `env` or `cwd` directly from requests or user-editable configs.
- Protect config, plugin, temp, and output directories from low-privilege users.
- Run the process under a least-privilege account.

An absolute path does not replace protecting the binary itself or its dependencies.

## 17. Data via stdin: A Different Boundary, Not Automatic Elimination of Injection

For large text, JSON, or XML, instead of placing data on the command line, **stdin** can reduce argv length limits and exposure via process listings.

~~~text
Server:
  - pick fixed binary
  - pick fixed mode/flags
  - launch process without shell
  - send validated data over stdin
  - cap bytes, time, and results
~~~

However, the target program might treat stdin as **script/code**. For instance, an interpreter instructed to execute source code from stdin will interpret data as commands without any shell command string. Verify the program's exact input contract.

When typed libraries exist for images, files, compression, JSON, or HTTP, consider using libraries instead of processes. Switching to a library does not eliminate all bugs, yet removes an option parser layer and process privileges.

## 18. Per-Slot Validation: Do Not Use One Generic Regex

A request may contain:

~~~json
{
  "action": "preview",
  "reportId": "sales-q4",
  "format": "csv",
  "limit": 25
}
~~~

Each field serves a distinct purpose:

| Field | Type/constraint | Who decides CLI syntax? |
|---|---|---|
| `action` | Business enum | Server maps to subcommand |
| `reportId` | String ID, format, and resource permission | Server places in data slot |
| `format` | Enum, compatible with action | Server picks fixed option and value |
| `limit` | Integer within allowed range | Server picks option; inserts validated number |

Check **combinations** of fields: for example, a format might be disallowed for an action, or a resource might allow viewing without export rights.

### Canonicalization and Re-Interpreted Values

A query parameter `%2Dhelp` is normally decoded by a URL parser into `-help`. Validating the raw URL before parsing does not ensure the actual value placed into argv was validated.

Workflow:

1. Parse per HTTP/JSON/form protocol at the proper layer.
2. Validate the final type: scalar string, boolean, integer, enum, or resource ID.
3. Check length/range and out-of-contract characters, especially NUL for process arguments.
4. Do not re-decode multiple times or re-join/re-split data after validation.
5. Do not coerce objects/arrays/null into strings unless the schema permits.
6. Map resource IDs to authorized objects rather than trusting raw filesystem paths.

Punctuation can be valid data. There is no need to ban quotes or `;` in a text operand if it truly stays as data and the program does not interpret them as alternate syntax.

## 19. Least Privilege and Resource Limits

A tool invoked with proper argv can still have major impact if the process holds excessive privileges or unlimited resources.

Combine these defensive layers:

1. **Least privilege:** never run as root/administrator without a specific requirement.
2. **Filesystem sandbox:** mount or grant read/write access only to necessary files.
3. **Network isolation:** block egress and irrelevant protocols if the tool needs no network access.
4. **Process resource quotas:** CPU, memory, duration, child process count, file descriptors, and output size.
5. **Isolated temp directories:** avoid symlink swaps, output overwrites, or job collisions.
6. **Executable integrity:** binaries and dependencies in areas non-writable by untrusted users.
7. **Error handling:** distinguish business exit codes from errors; never leak stack traces or paths/secrets in responses.
8. **Auditing:** log action, resource ID, plan type, duration, exit code, and correlation ID; never log raw secrets.

**Sandboxing reduces impact when bugs happen, not an excuse to omit schemas/allowlists.**

## 20. Second-Order Bugs: Stored Configurations Become Arguments Later

Suppose a job pulls configuration from the database:

~~~json
{
  "action": "exportCsv",
  "reportId": "sales-q4",
  "mode": "normal"
}
~~~

Saving the configuration may have been safely parameterized in SQL. Yet a week later, the job reads `action` and `mode`, turning them into CLI subcommands or flags. If the configuration is stale, edited outside the UI, or originally came from a user, residing in the database **does not make it trusted code**.

The job must:

- Re-parse/re-validate against the current schema.
- Map action/mode through a **code-defined allowlist**.
- Check report permissions at **execution time**, accounting for revoked rights.
- Generate output paths and environment on the server.
- Never execute command strings or `extraArgs` stored as raw text.
- Bound deadlines, output, and process privileges.

This is a form of *second-order argument injection* or feature abuse: data only becomes a dangerous option/command upon **later use**, not necessarily at input time.

## 21. Comparison with Other Injection Classes

| Scenario | Parser | Primary defense |
|---|---|---|
| Shell command injection | POSIX shell, cmd, PowerShell | Never build command strings from input; structured argv |
| Argument/option injection | Tool's flags/subcommands parser | Allowlists, slot validation, `--` when supported |
| Script via CLI option | Interpreter inside executable | No raw code; templates/ASTs or appropriate sandboxes |
| SQL injection | SQL parser | Prepared statements, bind values |
| XPath injection | XPath evaluator | XPath variable binding |
| NoSQL operator injection | Query object parser | Schemas and operator allowlists |
| XSS in HTML-displayed stdout | Browser HTML/JS parser | Context-aware output encoding |
| Prompt injection steering tools | Agent/LLM choosing actions | Backend authorization and tool execution policies |

An argument containing log content or AI data can flow onward into HTML, SQL, or another interpreter. Each boundary needs its own defense matching the actual grammar.

## 22. Multi-Layer Testing of Argument Boundaries

Do not merely verify that an endpoint returns HTTP 200 or `execFile` throws no error. Verify **argv shape** before process creation and **executable semantics** during test runs.

### Test Matrix

| Scenario | Input/condition | Expectation |
|---|---|---|
| Name with spaces | `"O'Neil Smith"` | Stays in **one** data argument |
| Shell-syntax-like string | `"a;b"`, `"x\|y"` | Does not split commands or create pipes |
| String with double quotes | Name containing `"` | Content preserved per API/runtime support |
| Leading minus sign | `"-help"` | Does not become an option in grep after `--` |
| Regex metacharacters | `".*"` in search term | `-F` searches literally instead of as pattern |
| Client-sent command | `command` or `binary` field | Rejected by schema |
| Raw extra flags | `extraArgs`, `flags` | No new tokens added |
| File absent from catalog | Non-existent ID | Rejected before spawn |
| Real file ID without permission | Different tenant/owner | Does not run process |
| Object/array instead of string | `term` is object/array | Validation rejects |
| Boolean as string | `showLineNumber = "false"` | Not coerced to false; rejected by schema |
| NUL | String containing NUL | Rejected before process |
| Newlines | Input with out-of-contract CR/LF | Rejected or handled per defined policy |
| URL encoding | `%2Dhelp` decoded | Validate value after parsing |
| Prototype key | `fileId = "constructor"` | Does not resolve values from prototype mapping |
| Config/response file | Token like `@file` on supporting tool | Cannot load arbitrary flags |
| Tool with second parser | Operand is expression/script | Does not evaluate unauthorized raw source |
| Path traversal/symlink | Resource swapped after check | Sandbox/policy blocks out-of-scope access |
| Large stdout | File with many matching lines | Output budget and timeout take effect |
| Hanging program | Process exceeds deadline | Cancellation and cleanup enforced |
| Windows quoting | Quotes, backslashes, Unicode | Correct arguments when run on target OS |
| Job using old config | Action outside current allowlist | Revalidated, no unauthorized command generated |

### Invariants to Assert Directly

1. **Executable** is always a constant or the result of a controlled mapping.
2. **Args array length and token order** match one of the allowed variants.
3. User values appear only in declared operand positions.
4. Flags and subcommands are all selected in source code, never copied from requests.
5. No `shell: true`, `sh -c`, `cmd /c`, or indirect interpreter receiving untrusted sources.
6. Resource paths derive solely from authorized IDs.
7. All downstream parsers and resources are controlled per context.

## 23. Node.js Unit Tests: Checking argv Shape

Example using `node:test` and `assert`; assumes `buildGrepPlan` from section 5 is imported or declared in the same test module. These are **unit tests of the process execution plan**, without running commands:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const auth = {
  canReadFile: (id) => id === "public-people"
};

test("one value with spaces stays one argv item", () => {
  const plan = buildGrepPlan(
    {
      fileId: "public-people",
      term: "O'Neil Smith",
      showLineNumber: true
    },
    auth
  );

  assert.equal(plan.executable, "/usr/bin/grep");
  assert.deepEqual(plan.args, [
    "-F",
    "-n",
    "--",
    "O'Neil Smith",
    "/srv/data/public/people.txt"
  ]);
  assert.equal(plan.args.length, 5);
});

test("leading dash is one data operand after --", () => {
  const plan = buildGrepPlan(
    {
      fileId: "public-people",
      term: "-help",
      showLineNumber: false
    },
    auth
  );
  assert.deepEqual(plan.args, [
    "-F",
    "--",
    "-help",
    "/srv/data/public/people.txt"
  ]);
});

test("rejects extra args from caller", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: "alice",
        showLineNumber: false,
        extraArgs: ["--unexpected"]
      },
      auth
    ),
    /Unknown input field/
  );
});

test("rejects a file without caller permission", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-towns",
        term: "alice",
        showLineNumber: false
      },
      auth
    ),
    /Forbidden file/
  );
});

test("rejects a non-scalar search term", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: { value: "alice" },
        showLineNumber: false
      },
      auth
    ),
    /Invalid term/
  );
});

test("does not accept inherited mapping properties", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "constructor",
        term: "alice",
        showLineNumber: false
      },
      auth
    ),
    /Unknown file/
  );
});

test("string false does not become a boolean", () => {
  assert.throws(
    () => buildGrepPlan(
      {
        fileId: "public-people",
        term: "alice",
        showLineNumber: "false"
      },
      auth
    ),
    /Invalid showLineNumber/
  );
});
~~~

Note: these tests only confirm the **code-generated argv blueprint**. Integration tests must run the actual program in an isolated environment to confirm it interprets `--`, `-F`, and corresponding values as documented.

### Testing the Process Launcher via Mock

At the `execFile` call layer, a fake runner can be injected in tests to capture the arguments passed by the application. Assert that:

- The process-running method receives an **array**, not a client-constructed command string.
- The `shell` option is false and the executable is unaltered.
- Timeout and output limits match server configuration, not client decisions.
- No process is spawned when validation or authorization fails.
- Stdout/stderr containing confidential information are not accidentally written to API responses or logs.

Do not mock merely to prove the call has `shell: false`; real tests are still needed to catch option-parser or response-file boundaries that mocks do not simulate.

## 24. Integration Tests with the Real Executable

In an authorized, least-privilege test environment:

1. Prepare a fixture file **containing dummy data only** with lines having quotes, spaces, Unicode, strings starting with `-`, and shell-like punctuation.
2. Run the exact executable/version and runtime the product supports.
3. Verify fixed-string search results, no extra arguments generated, and no change in file scope.
4. Send an existing file ID without read permission: the service must reject **before** spawning a process.
5. Use an appropriately sized file to verify timeouts and output caps; ensure terminating the process leaves no stray child jobs.
6. Check errors/exit codes: GNU grep typically returns `0` on match, `1` on no match, and higher values for errors; do not apply this convention to every tool.
7. Test on each actually supported OS. Windows requires separate quoting and executable-type tests.

Never use sensitive paths or administrator privileges to simulate injection. Tests here aim to **prove privilege and interpretation boundaries**, not to execute harmful behavior.

## 25. Code Review Checklist

1. Does the task truly need an external process, or does a typed library already suffice?
2. Is the executable fixed in code with trusted file permissions?
3. Are `exec`, `system`, `shell=True`, `sh -c`, PowerShell command strings, or `cmd /c` used anywhere with untrusted input?
4. Is each value kept in a **separate argv** rather than joined/split or interpolated into a command string?
5. Are options/subcommands generated from an allowlist or taken from the client?
6. Does every argument have a clear role (flag, flag value, operand, file, URL, expression)?
7. Could input starting with `-` become an option? Does the CLI support `--` at that position?
8. Are there response-files, config includes, plugins, scripts, remote shells, or nested parsers?
9. Are files/paths/URLs authorized, tenant/owner-scoped, and protected against traversal/symlinks?
10. Can clients adjust the executable, cwd, env, output path, or raw flags?
11. Is input validated **after parsing** for type, length, enum, null bytes, and arrays/objects?
12. Are there additional decoders, templates, or parsers after validation?
13. Does the process have least privilege, network/filesystem restrictions, timeouts, CPU/RAM, and output limits?
14. Are exit codes and errors handled properly per target program without leaking data in logs?
15. Do unit tests assert exact executable and argv elements?
16. Do integration tests use the executable on an actually supported environment?
17. Do jobs reading stored configurations revalidate schemas and resource permissions before running?

## 26. Case Study Exercise: Report Preview and Export Service

A system has a hypothetical internal CLI `report-tool` with two allowed features: JSON preview and CSV export. The API receives:

~~~json
{
  "action": "exportCsv",
  "reportId": "sales-q4",
  "limit": 50
}
~~~

Requirements:

- `action` is an enum `preview` or `exportCsv`.
- `reportId` is a resource ID; the backend must verify the caller holds **permissions matching the action**.
- `limit` is an integer within 1–100.
- The executable is a server-installed absolute path.
- Input/output paths are backend-determined; output resides in an isolated job directory.
- Do not let users input raw `command`, `flags`, `extraArgs`, `env`, `cwd`, or arbitrary paths.

### Practical Requirements

1. Write schema validation checking type, enum, length, range, and unknown fields.
2. Map each action to a **fixed argv template** and explain the position of every option/value.
3. If `limit` is passed as an argument, state how the validated integer is represented as a token in the **data slot**.
4. Build a process plan (`executable`, `args`, `cwd`, `env`, timeout, and output cap) whose structure the client cannot alter.
5. Design report authorization and job sandboxing; prevent writing output outside permitted areas.
6. Create tests with IDs containing spaces/invalid values, out-of-allowlist actions, oversized numbers, extraArgs, and cross-tenant reports.
7. Run integration tests with the real CLI to prove argv is interpreted properly and produces no out-of-contract effects.
8. Describe permission re-checking if a job is queued hours after the request and the user's export permission was revoked.

### Extension Question

Suppose `report-tool` is replaced with an executable having a `--expression` option using a custom query language. Is placing the client's expression in **one** argv enough protection? Identify the **new parser** and approaches to build expressions from an AST/allowlist or use the tool's API bindings.

A good answer must identify the **physical boundary**, **semantic boundary**, **authorization source**, and **test evidence** for each layer.

## 27. Self-Check Questions

1. What is an `argv`? Why must `"O'Neil Smith"` remain a single element?
2. What is the difference between a command string and an args list?
3. Why can `command.split()` alter value boundaries?
4. Does `shell=False` stop a program from treating `-help` as an option?
5. What does `--` do in GNU grep, and why is the same not guaranteed across all CLIs?
6. How can a response-file token `@file` introduce new arguments?
7. Why is `execFile("/bin/sh", ["-c", userInput])` still dangerous?
8. Does passing a URL in a single argv automatically prevent SSRF?
9. Does a format-valid resource ID prove permission to read that resource?
10. When a request has `action=exportCsv`, who gets to decide the subcommand and flags?
11. Why can environment and working directory cause the same argv to produce different effects?
12. Why shouldn't POSIX shell quoting be used verbatim for all Windows programs?
13. Does moving a script from argv to stdin turn it into ordinary data?
14. Why must configurations fetched from a database still be allowlisted before building argv?
15. Which different aspects must unit tests and integration tests verify?
16. What constitutes evidence that a user cannot add options, pick unauthorized files, or open a new interpreter?

## Conclusion

**Argument boundary** is the boundary between **data values**, **argv elements**, and **control syntax** of downstream programs/software. Whenever possible, avoid shells, pass explicit executables and args lists, and keep every value in its proper slot; never re-join/re-split into a command string. Remember, however, that **an intact argv is not necessarily harmless data**: the CLI may treat it as an option, response file, URL, config, or source code for another parser. Complete defense requires schema validation, semantic allowlisting, tool-accurate option terminators, file/URL authorization, least privilege, sandboxing, and testing against the real executable. Security is not only keeping boundaries intact at process creation, but also keeping **authority over syntax and actions in backend hands throughout the entire processing flow**.
