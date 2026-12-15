# What Is Argument Injection? The Boundary Between Data and Command-Line Options

## 1. Core Concept

**Argument injection** occurs when untrusted data is passed to a program as **command-line arguments**, but the target program **interprets that argument as an option, control flag, subcommand name, or parameter with unintended control semantics**. As a result, the program's behavior may differ from what the calling application intended to perform.

A very common form is **option injection**: a value the application treats as data starts with `-` or `--` and is parsed by the target program as an option. This can still happen when the application uses a process-execution API that **does not go through a shell**, such as Python `subprocess.run([...], shell=False)`, Node.js `spawn(..., {shell: false})`, or Java `ProcessBuilder`.

This lesson belongs to the **Argument injection** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. This module explores injection classes where untrusted data is interpreted as commands, queries, or execution syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—along with parameterization, output encoding, testing, and context-aware defense techniques. This lesson focuses on the **argument grammar of the target program**, where appropriate defense requires not only avoiding the shell, but also controlling **argv structure, option parsers, paths, permissions, and side effects**.

### Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **shell command injection**, **argument/option injection**, and related vulnerabilities such as path traversal or SSRF.
- Explain the meaning of `argv`, option parsers, positional operands, subcommands, and the `--` marker.
- Identify cases where `shell=False` or `execFile` is **not enough** to prevent a tool from receiving unwanted flags.
- Design APIs that accept only **typed data**, allowlisted choices, and build **server-controlled** argument lists.
- Use `--` or dedicated options such as `-e` **when the target program actually supports them**, without assuming a universal rule for all CLIs.
- Validate paths, environment, working directory, process privileges, timeouts, and output.
- Write regression tests proving that input values **do not alter the role of each argument**.

## 2. Execution Model: argv Is Not a Shell Command String

An application may want to invoke an external tool to search logs, convert images, compress files, or export reports. At an abstract level, the program receives:

~~~text
executable: /usr/bin/grep
argv:
  argv[0] = grep
  argv[1] = -F
  argv[2] = -n
  argv[3] = -e
  argv[4] = search term
  argv[5] = --
  argv[6] = /srv/app/logs/access.log
~~~

In many operating systems and runtimes, arguments are represented as separate elements of `argv`. For programs using an option parser, the meaning of each element **depends on its position and CLI rules**:

| Role | Example | Who should decide? |
| --- | --- | --- |
| **Executable** | `/usr/bin/grep` | Application/deployment; never accept arbitrary command paths from the client. |
| **Option / flag** | `-F`, `-n`, `--output` | Application, from allowlisted business choices. |
| **Option argument** | The argument following `-e` | May be user data, but must be in the right position and type. |
| **Positional operand** | Filename, search term, object ID | Contract-validated; protected from being interpreted as an option. |
| **Subcommand** | `convert`, `inspect`, `export` | Selected from fixed business branches; never accept a raw client token. |
| **Environment / working directory** | `PATH`, `HOME`, `cwd` | Trusted configuration with clear permissions and resource boundaries. |

There is no guarantee that **every argv element is purely data**. The target application itself determines which elements are options, operands, config paths, code expressions, or subcommands.

~~~mermaid
flowchart TD
    A["HTTP / queue / file: untrusted data"] --> B["Application code"]
    B --> C{"How is the process invoked?"}
    C -->|"Command string via shell"| D["Shell parser: quotes, pipeline, redirection"]
    C -->|"argv list, no shell"| E["Bypasses shell parser"]
    D --> F["Target tool's CLI option parser"]
    E --> F
    F --> G{"Which position is the input in?"}
    G -->|"Proper operand"| H["Tool processes intended data"]
    G -->|"Option / subcommand / config"| I["Behavior is altered"]
    H --> J["Needs permission checks and resource limits"]
    I --> K["Argument injection / option injection"]
~~~

The diagram illustrates an important boundary: **eliminating the shell parser does not mean eliminating the target program's own parser**.

## 3. Distinguishing Shell Command Injection from Argument Injection

### 3.1. Shell Command Injection

Shell injection occurs when data is concatenated into **shell command syntax** and then interpreted by the shell. An example of an unsafe design pattern:

~~~python
# UNSAFE: user_term becomes part of the shell command text.
import subprocess

command = "grep " + user_term + " /srv/app/logs/access.log"
subprocess.run(command, shell=True)
~~~

This is a data → shell syntax boundary, which can be affected by characters or expressions that have special meaning to the shell.

### 3.2. Argument Injection Even Without a Shell

An incomplete fix is:

~~~python
# Avoids shell parsing, but option parsing risk remains.
subprocess.run(
    ["grep", user_term, "/srv/app/logs/access.log"],
    shell=False,
    check=False,
)
~~~

Here `user_term` is passed as **a single argv element**. If it is an ordinary keyword, the tool may search properly. However, when the argument starts with a dash and `grep`'s parser treats it as an option, **the role of the input can change**.

Non-destructive illustrative example: when a program is passed an argument like `--help` in the search position, many versions of `grep` may treat it as a help request rather than as the pattern to search for. Specific behavior depends on the tool version and syntax.

The weakness is **not** because the user "broke out of quotes" or injected shell delimiters. The weakness is that **the user can supply a token matching the tool's option syntax**.

### 3.3. Comparison Table

| Attribute | Shell injection | Argument/option injection |
| --- | --- | --- |
| Controlled interpreter | Shell such as `sh`/`cmd.exe`/PowerShell | The target program's own option parser or command logic. |
| Common sink | `shell=True`, `exec("command " + input)` | `spawn`/`execFile`/`subprocess.run(argv)` with data in an option position. |
| Contextually dangerous input | Quotes, shell operators, redirection, command substitution... | Flags `-x`, `--option`, special positional operands, subcommands, config files... |
| Does passing an argv array help? | Yes, typically avoids shell interpretation. | Yes, but **not enough** if the tool interprets an operand as an option. |
| Primary remediation | Avoid shell, use APIs with separate executable and argv. | Constrain argv grammar, option allowlist, tool-supported end-of-options, validation, and least privilege. |
| Consequences | Depends on the shell/command executed. | Depends on the features the tool provides and process privileges. |

Both classes of vulnerabilities can coexist. Both the **shell boundary and the CLI boundary** must be fixed when designing tasks that invoke tools.

## 4. Practical Example with grep

Suppose an API lets users search logs by a **literal keyword**. This lookup itself requires restricting log read permissions; here we only illustrate the argv issue.

### 4.1. Passing the Keyword in a Position Easily Mistaken for an Option

~~~python
import subprocess

def search_log_unsafe(term: str):
    return subprocess.run(
        ["/usr/bin/grep", term, "/srv/app/logs/app.log"],
        shell=False,
        text=True,
        capture_output=True,
        check=False,
    )
~~~

Even with `shell=False` and no command string concatenation, the `term` parameter is still in a position the parser may treat as an option. A value starting with `--` can affect behavior rather than searching for a literal string as the API advertises.

### 4.2. Using a Dedicated Option to Specify the Pattern Role

With `grep` supporting `-e` and `-F`:

~~~python
import subprocess

def search_log_literal(term: str):
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not a valid argument byte")

    result = subprocess.run(
        [
            "/usr/bin/grep",
            "-F",       # Search fixed strings, not regex.
            "-n",       # Print line numbers (server-decided option).
            "-e", term, # Argument following -e is the pattern.
            "--",       # Marks end of options when supported.
            "/srv/app/logs/app.log",
        ],
        shell=False,
        text=True,
        capture_output=True,
        timeout=3,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError("Search tool failed")
    return result.stdout
~~~

Meaning of each layer:

1. The executable is a **fixed path** chosen by the server.
2. Options `-F` and `-n` are determined by the application; the client does not supply options.
3. `-e` specifies that the next element is the **pattern**, even if the pattern starts with `-`.
4. `--` is supported by the tool to prevent the subsequent filename from being parsed as an option.
5. `timeout` and input length limits reduce the chance of the process running uncontrolled.

**Implementation warning:** `capture_output=True` can still buffer large amounts of output in memory. Production needs **result size limits**, pagination/output streaming, and log viewing permissions. Even with safe argv, users must not automatically be allowed to read all log lines.

### 4.3. Why Do `-e` and `--` Serve Two Different Roles?

| Syntax | In the grep example | Meaning |
| --- | --- | --- |
| `-e pattern` | Explicitly specifies that the pattern is passed as the operand of `-e`. | Prevents a pattern starting with `-` from being interpreted as a new option. |
| `-F` | Selects literal matching, not regex. | Prevents wildcard/regex metacharacters from altering search semantics if not permitted. |
| `--` | Ends the option-accepting region for tools that support it. | Helps a filename `-something` be treated as an operand. |
| Host API `timeout` | Limits duration. | Reduces resource impact, does not fix option injection alone. |

Do not assume that simply putting quotes around a keyword or escaping shell characters will handle these positions: **shell quoting does not control `grep`'s option parser**.

## 5. `--` Is End-of-Options, but Not a Universal Shield

Many tools following POSIX/GNU conventions interpret the `--` token as the **end of the options list**. For example:

~~~text
tool --fixed-option -- <untrusted-file-name>
~~~

However, usage must satisfy **all of the following simultaneously**:

- The tool or subcommand actually supports `--`.
- `--` is placed **before untrusted operands** and **after required fixed options**.
- Arguments after `--` are not passed into **another interpreter** invoked by the program itself.
- No secondary parser or specialized API turns an operand into a **config path, URL, script, or custom syntax**.
- Path/authorization rules are not bypassed just because `-` no longer carries option meaning.

Some programs **do not support `--`**, use different syntax, or have separate option parsers per subcommand. Some programs read **special filenames** or values with special semantics even after option processing. Therefore, using `--` requires **verifying against the exact program and version deployed**.

### 5.1. Filenames Starting with a Dash

A user-chosen filename could be `-report.txt`. If a tool reads it in an option position, the task's behavior can be altered.

Solutions depending on the tool:

- Insert `--` before file operands **if the tool supports it**.
- When appropriate, turn a relative path like `-report.txt` into `./-report.txt` to avoid a leading `-` in the token; this is only a supplementary measure and does not replace path validation.
- Ensure the path is resolved within an **allowed directory/resource set**.
- Avoid letting users choose raw absolute paths, arbitrary symlinks, or directories containing secrets.

An **absolute path** may avoid a token starting with `-` in some tools, but **does not by itself solve path traversal, symlinks, file disclosure, or options with other path semantics**.

### 5.2. When a Tool Requires a Different Delimiter

Some CLIs use subcommands and have separate rules for `--`; some tools use options like `-e pattern`, `--pattern=value`, or pass arguments via standard input. Choose the **tool's official mechanism** rather than guessing.

For example, with `grep`, `-e` is a good choice because it forces a token to become a pattern. With another tool, `-e` or `--` may not exist, so the answer may be **not using that tool for untrusted data**, or using a library API instead.

## 6. Argument Injection Scenarios Beyond grep

Argument injection does not only appear in file searching. Any application invoking a multi-function CLI must evaluate whether untrusted arguments can change roles.

| Tool category | Input the application wants to pass | When is there risk? | Mitigation |
| --- | --- | --- | --- |
| Text searchers | Keywords, filenames | Pattern/file interpreted as an option or unintended regex. | `-e`/`--` per tool support; literal matching, file allowlist. |
| Archive/compression tools | File lists, output names | Filenames become flags, or output/input paths exceed scope. | Fix options, protect operands, restrict files/tree, validate archive paths. |
| Image/media processors | Input/output paths, presets | Paths or presets become options, protocols, or parameters with dangerous semantics. | Use library APIs if available; format allowlist, filesystem and resource limits. |
| CLI HTTP clients | Target URL, filename | URL/argument interpreted as option; URL can point to forbidden resources. | URL parsing, origin allowlist, lock flags, network controls; note SSRF is a separate bug. |
| Version control tools | Refs, paths, branch names | Ref/path/subcommand mistaken for an option or another reference. | Validate ref/path, use subcommand-appropriate delimiter, fix commands. |
| Backup/export tools | Filename, destination dir, export mode | Client influences format, write location, permissions, and extracted data. | Allow only preset choices, fixed directory, low process privileges. |
| Compiler/build/test CLIs | Filenames, build parameters | Parameters enable unauthorized features or select plugins/scripts. | Do not accept raw flags, run in sandbox, restrict plugins/network. |
| Query/DB CLIs | Table name, query file, or connection | Input becomes an option, connection target, or query source. | Use parameterized drivers/APIs; do not build command lines. |

**Non-uniform impact:** an option might merely display help, or it might change the output file, read a config, disable checks, or trigger notable features depending on the program. Do not assume that every argument injection leads to arbitrary command execution.

## 7. Option Injection, Command-Line Parsers, and Multiple Interpretation Layers

A data string can pass through multiple parsers:

~~~text
HTTP / JSON parser
    -> application schema
    -> host process-execution API
    -> OS process argument representation
    -> target CLI option parser
    -> tool-specific parser (URL / regex / config / script / file)
    -> OS / network / filesystem
~~~

For example, `shell=False` handles **one layer**, while `grep -F -e` controls the **pattern parser layer**. For a document conversion tool, even when input is identified as a filename, the **file contents** can be interpreted by another parser later. Each boundary needs its own mechanism.

### 7.1. Nested Commands or a Shell on the Other End

Case of invoking a program capable of constructing commands itself:

~~~python
# Illustration: local shell=False does not guarantee remote grammar.
subprocess.run(
    ["ssh", trusted_host, remote_text],
    shell=False,
    check=False,
)
~~~

In some remote execution tools, the final argument can become a **command interpreted by another environment**; therefore `shell=False` for the local process does not determine safety on the remote side.

A better design is to use a **structured protocol/API** allowing requests for specific actions rather than accepting raw remote commands. If invoking a CLI/remote tool is unavoidable, verify the actual semantics of each layer and completely separate untrusted data from shells/scripts/DSLs at the next layer.

### 7.2. Tools Accepting Paths to Configuration Files or Scripts

An argument that does not start with `-` can still be dangerous if the program treats it as a **path to a configuration file, script, plugin, or response file**. In some tools, a token with a special prefix causes the tool to load additional arguments from a file. Such syntax is product-specific; do not assume a universal rule set.

In that case, the question is not just "is there option injection?" but also:

- Who can choose the path?
- In what language will the program open and **interpret that content**?
- Who can write the file content?
- With what privileges does the process run?
- Can the CLI be replaced with a fixed library API or a lower-privilege format?

## 8. Why Are Shell Escaping and Character-Filtering Regex Insufficient?

One patching approach is adding quotes or escaping spaces, semicolons, double quotes, etc. However, if the program receives an argv token like `--help` or `-v` in an option position, **shell quotes have no meaning once argv has already been constructed**.

Similarly:

~~~python
# INSUFFICIENT: only blocks a few shell characters.
if ";" in user_term or "|" in user_term:
    raise ValueError("Unsupported characters")

subprocess.run(["grep", user_term, "app.log"], shell=False)
~~~

Input starting with `-` can still be interpreted by the tool as an option. If you fix it by forbidding every `-`, you may break valid keywords, filenames, or business values.

**Better principle:** determine accurately whether the input must be a *data operand* or an *option*, then use the **right API and position grammar**. Avoid character-based blacklists when tool-supported safe value representation exists.

## 9. Separating CLI Data from Regex, Path, and URL Syntax

### 9.1. Regex Injection Is a Different Boundary

A pattern passed to `grep` with `-e` may not be treated as an option, but if the tool interprets it as a **regular expression** by default, special characters can still alter search logic. Use `-F` if the contract only supports **literal search**; if active regex is required, a separate syntax contract and resource controls are needed.

### 9.2. Path Traversal and Symlinks Do Not Disappear Automatically

A file operand protected by `--` can still point to `../../private/file` or a symlink escaping the permitted directory. If the application only needs to read a single log file, it is best for the **server to choose the file itself**. If users select from multiple files, map business keys to approved paths rather than accepting raw paths.

When dynamic paths must be handled, canonicalization, root checks, symlinks, and race conditions must be designed using the language's filesystem APIs, especially for write operations. Checking paths solely via string prefix is usually insufficient. This is the **file access boundary** complementing the CLI argument boundary.

### 9.3. SSRF and URL Input Are a Different Boundary

A URL argument can be passed safely as **one token** yet still point to a disallowed address. An application invoking an HTTP client/CLI with a user-selected URL must enforce scheme, origin, DNS resolution, redirects, destination IP, and network connections per policy; do not use `--` as a substitute for SSRF defense.

### 9.4. Option Injection Differs from Malicious Data in Output

A tool may return strings containing HTML or terminal syntax. If the application displays raw output on an admin page, output encoding/terminal-safe rendering is needed to prevent **XSS** or terminal escape issues. This measure does not replace validating input before process execution.


## 10. Prefer Direct Libraries When Functionality Does Not Need a CLI

The strongest defense against both shell and argument injection is **not spawning an external process if the application can perform the task with an appropriate library API**. For example, instead of invoking `grep` just to find a literal string in a log file, you can read lines with controlled filesystem APIs and perform string matching.

~~~python
from pathlib import Path

APP_LOG = Path("/srv/app/logs/app.log")

def find_log_lines(term: str, max_matches: int = 100):
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")
    if type(max_matches) is not int or not (1 <= max_matches <= 100):
        raise ValueError("Invalid limit")

    matches = []
    with APP_LOG.open("r", encoding="utf-8", errors="replace") as log:
        for line_number, line in enumerate(log, start=1):
            if term in line:
                matches.append((line_number, line.rstrip("\n")))
                if len(matches) >= max_matches:
                    break
    return matches
~~~

Advantages:

- No shell parser or CLI option parser for input to manipulate.
- The log file is a **fixed path chosen by the application**.
- `term` is a string compared directly, not a regex or option.
- Result limits are enforced in code.

Still, this solution **continues to require** log authorization, line/file size limits, environment-appropriate timeouts, and policies for storing/displaying sensitive data. Avoid assuming "not using a CLI" means the task has zero risk.

## 11. Python subprocess: argv Structure and Execution Limits

When a CLI must still be used, construct argv from a **fixed template** with explicit data slots. Do not let users define `command`, `flags`, `subcommand`, or a raw argv list.

~~~python
from pathlib import Path
import subprocess

LOG_FILES = {
    "app": Path("/srv/app/logs/app.log"),
    "audit": Path("/srv/app/logs/audit.log"),
}

def search_selected_log(log_key: str, term: str):
    if type(log_key) is not str or log_key not in LOG_FILES:
        raise ValueError("Unsupported log")
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not a valid argument byte")

    log_path = LOG_FILES[log_key]

    args = [
        "/usr/bin/grep",
        "-F", "-n",
        "-e", term,
        "--", str(log_path),
    ]

    return subprocess.run(
        args,
        shell=False,
        cwd="/srv/app",
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
~~~

**Key points to understand correctly:**

- `args` is a **list**, not a string for a shell to split.
- The `/usr/bin/grep` executable is specified explicitly instead of searching via an uncontrolled `PATH`.
- `log_key` does not become an arbitrary path; it is mapped to two approved paths.
- `term` is the operand of `-e`; if it is `--help`, it remains merely the **string to search for**.
- `stdin=DEVNULL` avoids the tool unexpectedly waiting for data from standard input.
- `timeout` limits execution time, but **does not limit all resources** and **does not replace an output size limit**.
- If an argument contains NUL, most process-creation APIs cannot pass it intact; reject it explicitly per contract.

In production systems, set output limits, avoid returning raw sensitive log contents to all users, and handle the tool's exit codes. `grep` typically distinguishes no matches from execution errors; code must interpret exit-code semantics **according to the exact tool**, rather than treating every non-zero code as one error type.

### 11.1. Avoid Using `shlex.quote` as a Shortcut for Option Injection

`shlex.quote` can be used to quote tokens for **certain POSIX shell contexts**, but it is **not a general protector for argv/option parsers**. If `term` is `--help` and a CLI reads it as an option, quoting it into a valid shell string does not turn it into a literal pattern in the option parser.

Do not use `shlex.quote` to justify concatenating shell strings in a new application when argv arrays and library APIs can be used. On Windows, shell syntax and command-line splitting also differ from POSIX.

## 12. Node.js: spawn or execFile with Fixed argv

In Node.js, `child_process.spawn` or `execFile` can take an executable and **argument array**; they are generally preferable to `exec` with a command string when data must be separated from shell syntax.

~~~javascript
const { spawn } = require("node:child_process");

const LOG_PATHS = Object.freeze({
  app: "/srv/app/logs/app.log",
  audit: "/srv/app/logs/audit.log"
});

function startLiteralSearch(logKey, term) {
  if (!Object.hasOwn(LOG_PATHS, logKey)) {
    throw new Error("Unsupported log");
  }
  if (typeof term !== "string" ||
      term.length < 1 ||
      term.length > 128 ||
      term.includes("\u0000")) {
    throw new Error("Invalid search term");
  }

  return spawn(
    "/usr/bin/grep",
    ["-F", "-n", "-e", term, "--", LOG_PATHS[logKey]],
    {
      shell: false,
      cwd: "/srv/app",
      stdio: ["ignore", "pipe", "pipe"]
    }
  );
}
~~~

Additional things to manage:

- Collect stdout/stderr with a **byte limit**, handle backpressure, and close pipes properly.
- Set a timeout and terminate the process if exceeded; ensure child/grandchild processes are cleaned up properly.
- Handle `error` and `close` events and exit codes per the Node API.
- Do not assume `shell: false` alone makes input a data operand; **argv must still match the tool's grammar**.
- Do not let input control the executable name, `cwd`, or runtime environment.
- If running on Windows, verify the exact process-creation API, `.bat`/`.cmd` extensions, and quoting rules per runtime/OS.

`execFile` also uses an argument array when invoked properly, but buffered output limits such as `maxBuffer` and platform characteristics must be noted. Do not revert to a shell string just to handle "filenames with spaces": spaces inside **one argv element** are data of that element.

## 13. Java ProcessBuilder: Separating Options from Values

Java `ProcessBuilder` takes a list of strings as command and arguments. Example of creating a process for literal search in a predefined log file:

~~~java
import java.util.List;
import java.util.Map;

public class SafeSearchCommand {
    private static final Map<String, String> LOG_PATHS = Map.of(
        "app", "/srv/app/logs/app.log",
        "audit", "/srv/app/logs/audit.log"
    );

    public static ProcessBuilder build(
            String logKey,
            String term
    ) {
        String path = LOG_PATHS.get(logKey);
        if (path == null) {
            throw new IllegalArgumentException("Unsupported log");
        }
        if (term == null || term.isEmpty() ||
                term.length() > 128 ||
                term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        List<String> argv = List.of(
            "/usr/bin/grep",
            "-F", "-n",
            "-e", term,
            "--", path
        );

        ProcessBuilder builder = new ProcessBuilder(argv);
        builder.directory(new java.io.File("/srv/app"));
        builder.redirectInput(ProcessBuilder.Redirect.PIPE);
        return builder;
    }
}
~~~

This snippet **only constructs the ProcessBuilder**; the rest of the service must manage process lifecycle, streams, timeouts, and access permissions. If stdin is not needed, the child's stdin output stream can be closed immediately or an appropriate input source configured per the API.

The security lies not in naming the variable `argv`, but in:

- fixed executable;
- fixed flags;
- value operand in the proper slot;
- tool-supported operand protection mechanism;
- permission-mapped path;
- no secondary shell/script/DSL interpreting the value later.

## 14. Go os/exec: CommandContext Does Not Handle Option Grammar for You

In Go, `exec.CommandContext` allows passing the program name and separate arguments while binding the process to a context with a timeout:

~~~go
package search

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func BuildSearchCommand(
    parent context.Context,
    term string,
    logPath string,
) (*exec.Cmd, context.CancelFunc, error) {
    if len(term) == 0 || len(term) > 128 {
        return nil, nil, errors.New("invalid term")
    }

    // logPath must be selected beforehand from a trusted mapping; do not
    // use a path supplied directly by the request.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F", "-n", "-e", term, "--", logPath,
    )
    return cmd, cancel, nil
}
~~~

This is a **command-building** example to illustrate argv shape, not a complete service. In real Go code, check for NUL, limit output, and verify `logPath` was resolved from an allowlist; the caller must invoke `cancel`. `CommandContext` bypasses the shell parser when running a normal executable, yet still passes argv to **`grep`'s option parser**.

If you only need to process plain log files, a Go library reading lines and doing literal matching can eliminate the CLI boundary altogether.

## 15. Structuring argv from Schemas and Allowlists

An internal report export API might accept:

~~~json
{
  "format": "json",
  "sort": "created",
  "limit": 50
}
~~~

**Do not let clients send**:

~~~json
{
  "args": ["--format=json", "--some-unexpected-option", "..."]
}
~~~

Instead, translate each choice into **a set of application-controlled tokens**. Illustrative example for a hypothetical tool supporting specific options:

~~~python
FORMAT_FLAGS = {
    "json": "--format=json",
    "text": "--format=text",
}
SORT_FLAGS = {
    "created": "--sort=created",
    "name": "--sort=name",
}

def build_export_argv(format_key, sort_key, limit):
    format_flag = FORMAT_FLAGS.get(format_key)
    sort_flag = SORT_FLAGS.get(sort_key)

    if format_flag is None or sort_flag is None:
        raise ValueError("Unsupported export option")
    if type(limit) is not int or not (1 <= limit <= 1000):
        raise ValueError("Invalid export limit")

    return [
        "/usr/local/bin/report-tool",
        format_flag,
        sort_flag,
        "--limit", str(limit),
        "--",
        "/srv/app/reports/input.csv",
    ]
~~~

`report-tool` in the example **is a hypothetical tool**; actual syntax must be verified in the documentation/version of the CLI being used. The goal illustrated is that the user **chooses business values** while the code chooses the corresponding **option tokens**. If only two formats exist, there is no need to let the client enter an arbitrary format name.

### 15.1. Data Types and Value Domains Are Important Guardrails

- For booleans: the API accepts true/false; code decides **whether or not to add a defined flag**.
- For enums: the API accepts keys like `json`/`text`; code maps to CLI constants.
- For numbers: parse as integer, check range, then convert to string when building argv.
- For dates: parse date/time with an explicit format, never accept a SQL fragment or CLI expression.
- For paths: map resources by ID or resolve from a trusted base with symlink policy.
- For subcommands: allow selecting the exact business branch, never accept arbitrary command strings.

An **overly broad allowlist** can also be dangerous: do not expose every option a tool supports if the user only needs to export a format. **Allowlists must be per-endpoint and per-role**, not just based on valid CLI syntax.

### 15.2. Why Not Accept an Option String and Split It Yourself?

~~~python
# UNSAFE: options are freely chosen by the client.
requested_args = request_json["extra_args"]
argv = ["/usr/local/bin/report-tool"] + requested_args
~~~

Even when `requested_args` is an array and does not go through a shell, the client is still **directly controlling the option grammar**. Splitting a string with `split(" ")` also breaks semantics with spaces and quotes. Do not build a second parser for an option language the API does not need to expose.

## 16. Process Environment and Execution Privileges

Argument injection is an argument-syntax problem, but its consequences depend heavily on the **process environment and privileges**.

### 16.1. PATH and Executable Paths

When calling an executable solely by name like `grep` or `tool`, the system may locate the program using the `PATH` environment variable and platform rules. If the environment or directory used to search for the executable is uncontrolled, **executable hijacking** or unexpected behavior can arise.

Measures:

- When appropriate, specify a **fixed executable path** and verify binary provenance.
- Do not let requests modify `PATH`, the current directory, or directories containing binaries.
- Avoid inheriting a broad environment unnecessarily, especially when running privileged processes.
- Manage ownership/write permissions of binaries, working directories, config files, and plugins.

### 16.2. HOME, Config, and Tool-Specific Variables

A tool may read default configs or be affected by environment variables. Even with safe argv, user-controlled config can alter behavior. When running commands with multi-tenant data, consider a **minimal environment** and fixed config directories per use case.

Do not blindly wipe every environment variable because some programs need locale, certificate store, or runtime-specific settings. Identify **the trusted and required variables** from tool documentation.

### 16.3. Least Privilege, Sandboxing, and Resource Limits

- Run under a **low-privilege service account** appropriate to the task.
- Restrict read/write permissions for filesystem, network, and secrets.
- Limit CPU, memory, duration, process count, and output size where possible.
- Isolate complex conversion tools in a sandbox/container with explicit permission settings.
- Do not place tokens or secrets in argv if the tool/API has a safer alternative: command-line arguments may be logged or observed via OS mechanisms/monitoring tasks depending on the environment.

These layers mitigate impact, but **do not make option injection safe** if callers can still pick dangerous flags.

## 17. Cross-Platform Considerations: POSIX, Windows, and Wrappers

### 17.1. POSIX

On POSIX systems, APIs like `execve` accept an executable, argv array, and environment. However, CLIs still have their own parsers; many tools support `--`, though not all.

### 17.2. Windows

On Windows, process creation and command-line passing differ from POSIX. Host libraries may need to convert an argument array into a **Windows command-line string** according to quoting rules of the runtime or target program. Programs using different parsers may interpret quotes/backslashes differently; some executables like batch files may involve shell semantics.

Therefore:

- Test on the exact target OS/runtime/CLI.
- Do not apply POSIX `shlex.quote` for Windows.
- Avoid treating one program's quoting behavior as a guarantee for all programs.
- Do not use `.bat`/`.cmd` as shortcuts for option handling without understanding how the shell is invoked.
- Prefer libraries that do not require child processes when possible.

### 17.3. Wrappers and Launcher Scripts

An application may invoke `tool-wrapper` with safe argv, yet the wrapper may reassemble argv into a shell string or command internally. Code review must trace all the way to the **final executing parser**.

Example:

~~~text
Application -> argv to wrapper -> shell command string -> real tool
                safe?             unsafe if reconstructed from data
~~~

You cannot rely on `shell=False` at the **first call** to prove a wrapper has no vulnerabilities. If the tool is a shell script, inspect how that script itself builds subsequent commands and verify quoting/arrays for that specific shell.

## 18. Defense in Depth by Trust Boundary

| Layer | Control | What does it prevent? |
| --- | --- | --- |
| **Design** | Use libraries instead of CLI when practical | Eliminates a parser and attack surface. |
| **API contract** | Accept only typed values, enums, resource IDs | Prevents clients from sending raw argv/flags/subcommands. |
| **Process creation** | Pass separate executable and argv array, no shell | Reduces shell command injection. |
| **Option grammar** | Choose fixed flags, tool-supported end-of-options/operand-specific options | Reduces option/argument injection. |
| **Resource validation** | Path/URL/config/format allowlists and permissions | Prevents out-of-scope files/URLs/scripts. |
| **Runtime isolation** | Trusted executable, controlled env/cwd, low privileges | Limits impact if the tool is still manipulated. |
| **Resource limits** | Timeouts, output quotas, memory/process limits | Reduces resource exhaustion risk. |
| **Authorization** | Actor, tenant, action, file, or report must be verified | Prevents unauthorized actions despite well-structured argv. |
| **Audit/testing** | Observe argv shape, exit code, side effects; regression | Detects and prevents regressions. |

### 18.1. Sensible Priority Order

1. **Avoid invoking unnecessary tools.**
2. If needed, **avoid shell command strings**; pass separate argv.
3. Do not accept raw executable/argv; define a **small business schema**.
4. Ensure each untrusted token has a **fixed operand/value role**, based on the actual tool/version.
5. Block other effects via **authorization, sandboxing, least privilege, and resource limits**.
6. Test both argument syntax and data state.

Choosing only one layer, such as "already set `shell=False` so it is safe", misses the remaining boundaries.

## 19. Threat Modeling a Report Export Endpoint

Suppose an API `POST /reports/export` takes choices for format, date range, and report to export. The system calls a reporting CLI with flags and options, then saves the output file to storage.

Questions to ask:

1. **Source:** which fields are client-controlled? Do any come from queues, configs, or stored records?
2. **Executable:** which program is invoked? Is the binary/config path in a client-writable directory?
3. **Args:** is the client choosing **values** or also choosing **options/subcommands**?
4. **Parser:** does the CLI support `--`? Which options can read/write files, access the network, run plugins, or enable privileged modes?
5. **Path/URL:** can data point to files/hosts outside the allowed scope?
6. **Privileges:** what privileges does the service account have? Who can view the output?
7. **Side effects:** can it overwrite files, create logs leaking info, or corrupt data even if HTTP returns an error?
8. **Observability:** is there a way to inspect actual argv, process exit, and resource state after processing?

~~~mermaid
flowchart TD
    R["Request: format, reportId, limit"] --> V["Schema and authorization"]
    V --> M["Map enum/ID via allowlist"]
    M --> A["Build argv from fixed template"]
    A --> P["Non-shell Process API"]
    P --> T["Tool option parser"]
    T --> S["Sandbox + least privilege"]
    S --> O["Bounded output and audit"]
    V --> X["Reject raw args / path / command"]
~~~

Conclusion from the threat model: producing a report file output does not mean input should be allowed to pick an arbitrary file path. Selecting `reportId` should map to data the actor is authorized to view; format should map to approved flags; output filenames should be server-managed.

## 20. Evidence-Based Testing for Argument Injection

Testing should focus on **argv invariants** rather than collecting attack strings. Execute in an authorized environment with dummy data and low process privileges.

| Scenario | Test input | Desired invariant |
| --- | --- | --- |
| Normal keyword | `alice` | Passed as a literal pattern/value. |
| Long-option-like keyword | `--help` | Does not change tool mode; remains a data operand. |
| Short-option-like keyword | `-n` | Does not inject an extra flag; remains a data operand. |
| Shell characters | String with quotes, spaces, or shell separators | Remains **one argv element** and bypasses shell parser. |
| Regex pattern | `.*` | If API is literal search, does not become regex. |
| Filename starting with `-` | `-report.txt` | Not read as an option when tool supports operand protection. |
| Path traversal | `../private/file` | Cannot access outside allowed directory. |
| Arbitrary config | `--config=...` or unsupported key | Cannot be chosen from raw request. |
| Arbitrary args array | `["--extra-option"]` | Rejected if API does not offer raw argv functionality. |
| Disallowed URL | Out-of-allowlist origin/scheme | Does not access resources outside policy. |
| Oversized value | Exceeds limit | Rejected before running tool or per defined quota. |
| Large output | Tool returns lots of data | Enforces quota, streaming, and proper backpressure handling. |
| Cross-tenant access | User A selects B's report | Does not run/return B's data. |
| Tool error | Abnormal exit code, timeout | Error handled, process cleaned up, no out-of-contract side effects. |
| Wrapper/second layer | Tool script invokes shell or another tool | Verified data does not become command syntax at next layer. |

### 20.1. Unit Test Checking argv Without Executing the Tool

A pure function to build argv is easy to test:

~~~python
LOGS = {
    "app": "/srv/app/logs/app.log",
}

def build_grep_argv(log_key, term):
    if log_key not in LOGS:
        raise ValueError("Unsupported log")
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")

    return [
        "/usr/bin/grep", "-F", "-n", "-e", term,
        "--", LOGS[log_key]
    ]

def test_argument_shape():
    for term in ("alice", "--help", "-n", "a b", ".*"):
        argv = build_grep_argv("app", term)
        assert argv[0] == "/usr/bin/grep"
        assert argv[1:4] == ["-F", "-n", "-e"]
        assert argv[4] == term
        assert argv[5] == "--"
        assert argv[6] == "/srv/app/logs/app.log"

    try:
        build_grep_argv("secret", "alice")
        raise AssertionError("Unexpected path allowed")
    except ValueError:
        pass
~~~

This test checks **shape** and mapping, though it does not prove the actual binary supports the grammar. Add integration tests in a controlled environment with the exact tool version and inspect output/side effects. For tools capable of writing, use temporary directories, dummy data, and never run under production privileges.

### 20.2. Do Not Look Only at Exit Codes or HTTP Status

A process can return an error **after writing output**. An HTTP handler can return 400 **after creating a file**. Therefore tests must:

- Inspect the **actual argv** received by the tool/wrapper.
- Inspect the **path, content, and permissions** of files read/written.
- Verify results and audits per actor/tenant.
- Confirm timeouts do not leave stray processes or unwanted temp files.
- Confirm no out-of-allowlist network access occurs when the tool has network capability.

### 20.3. Testing for Second-Order Data

A filename or keyword may be stored in the database via a completely safe operation, then read back by a worker and passed to a CLI. Tests should cover the flow:

~~~text
User input -> database / queue / cache
               |
               v
        Background worker
               |
               v
       argv builder + tool
~~~

Stored data **does not automatically become a trusted option**. The worker must reapply schema/allowlist checks and construct argv from a controlled template at time of use.

## 21. When Argument Injection Is Discovered

Remediation workflow:

1. **Identify where input enters argv:** at which call site, which position, and which tool and version?
2. **Determine option semantics:** how can the input change mode, output file, config, plugin, connection, or child programs?
3. **Assess privileges:** under which account does the binary run, and what read/write or network access does it have?
4. **Contain impact:** inspect audits, created/modified files, child processes, logs, tenant data, and background jobs.
5. **Fix root cause:** remove raw argv, use fixed templates, option allowlists, and tool-appropriate operand mechanisms.
6. **Harden controls:** reduce privileges, enforce resource limits, fix executable/env/cwd, and consider replacing the tool with a library.
7. **Add regression tests:** include option-like inputs, paths, special files, second-order data, and side effects.

Avoid merely adding a blacklist of a few characters or changing `shell=True` to `shell=False` and concluding the risk is gone. That change is important, yet you must verify the **tool's CLI parser** cannot still be steered by input.

## 22. Common Misconceptions

**"shell=False guarantees no more injection."** It eliminates certain ways the shell interprets data, yet the target program still has an option parser and may contain another interpreter inside.

**"One argv element is always safe data."** A single argv element can still be `--help`, `--output`, a subcommand, a config path, or an operand with special semantics.

**"Simply escaping quotes is enough."** Shell quoting does not change how the target program classifies options.

**"Just inserting -- makes every CLI safe."** `--` is a conditional convention; not all tools/subcommands support it, and it does not block unauthorized paths/URLs or downstream interpreters.

**"Forbidding a leading - on input is the best solution."** That can break valid data; prefer tools/APIs that explicitly designate operand roles such as `-e` for grep.

**"Read-only tools cannot have impact."** Read-only tools can still disclose data, exhaust resources, or make out-of-policy network connections.

**"An absolute path solves everything."** It does not automatically prevent path traversal, symlinks, file permissions issues, dangerous file contents, or other parser bugs.

**"A CLI-syntactically valid allowlist is enough."** A flag accepted by the tool is not necessarily permitted by **business logic or role**; allowlists must be function-specific.

**"Since the app uses shell=False, the wrapper is safe too."** A wrapper may construct a shell command or invoke a second parser from input; the entire execution chain must be reviewed.

**"Testing HTTP 200/400 is enough."** Side effects can happen before a handler returns an error; inspect argv, resource access, and post-task state.

**"Data already stored in the database is trusted."** It may have originated from a user and cause second-order injection in a CLI-running worker.

**"Argument injection always means arbitrary code execution."** Impact depends on the program's features, permissions, and environment; many bugs merely alter behavior, while some lead to unauthorized read/write or greater risks. Do not extrapolate impact without evidence.

## 23. Pre-Merge Checklist

1. **Is a CLI needed?** Is there a stable, lower-privilege library API for this task?
2. **Executable:** Is it a fixed path with proper binary write permissions and trusted installation source?
3. **Shell boundary:** Are argv arrays/non-shell APIs used instead of concatenating command strings?
4. **Argv ownership:** Can the client control the executable name, subcommand, options, or entire args?
5. **Option grammar:** Does each data operand have a position and protection syntax supported by the tool/version?
6. **`--` / `-e`:** Was actual semantics verified rather than applied mechanically?
7. **Typed schema:** Are enums, numbers, booleans, dates, paths, and URLs validated against the contract?
8. **Allowlist:** Are flags/formats/sorts/presets chosen solely from sets approved per endpoint/role?
9. **Path/file:** Are selected resources constrained for root, symlinks, permissions, and race conditions?
10. **Network:** Do URLs/origins/redirects/network access have dedicated policies?
11. **Wrappers:** Is there a second execution layer interpreting data as shell/script/DSL?
12. **Environment:** Are `PATH`/`HOME`/`cwd`/config controlled without excess privileges?
13. **Secrets:** Are credentials kept out of argv/logs when safer mechanisms exist?
14. **Least privilege:** Does it run under an account/sandbox with minimal privileges and resources?
15. **Limits:** Are timeouts, memory/output quotas, and child process cleanup in place?
16. **Authorization:** Are actor/tenant/action/input and output resources checked properly?
17. **Second-order:** Do workers reading inputs from DB/queue/config rebuild argv safely?
18. **Tests:** Are `--help`, `-n`, spaces, unusual paths, invalid options, and side effects tested?
19. **Observability:** Is auditing sufficient for investigation, without logging tokens or rendering unencoded output?
20. **Portability:** Are there separate tests when running on POSIX/Windows or different tool versions?

## 24. Self-Assessment Questions

**Question 1.** Why can `subprocess.run(["grep", term, file], shell=False)` still suffer from argument injection?

**Answer:** `shell=False` avoids the shell parser, but `grep` has its own option parser. If `term` is treated as an option, behavior differs from the literal search the API intended. Use `-e` for the pattern and protect the file operand using a tool-supported mechanism.

**Question 2.** Does `shlex.quote(term)` ensure `term="--help"` is treated as a pattern by grep?

**Answer:** No. Quoting for a shell does not define a token's role in grep's parser. Argv must be structured per the tool's grammar, such as using `-e`.

**Question 3.** Is using `--` before a filename enough to prevent path traversal?

**Answer:** No. `--` can prevent the filename from being read as an option, yet path traversal and symlinks are a separate filesystem boundary. Path/resource controls and permissions are still required.

**Question 4.** Can users be allowed to send an arbitrary `args` array if the host API does not use a shell?

**Answer:** Not for business APIs. That grants the client control over selecting options/subcommands, causing argument injection or tool abuse. Instead, accept typed choices and build argv from templates/allowlists.

**Question 5.** Why can the keyword `.*` be dangerous even when `-e` is used?

**Answer:** `-e` clarifies that the token is a pattern, yet if the tool interprets patterns as regex, `.*` carries broad meaning. If functionality requires literal search, use `-F` or a string-matching API.

**Question 6.** A wrapper script receives safe argv and concatenates it into a shell command. Is the system protected?

**Answer:** No. Data can become shell syntax at the second layer. Inspect the full parser chain and change the wrapper so it does not re-interpolate data.

**Question 7.** Does argument injection automatically mean an attacker gains arbitrary code execution?

**Answer:** No. Consequences depend on each option and the tool's capabilities, environment, process privileges, resources, and business logic; impact must be assessed based on evidence.

## 25. Key Takeaways

**Argument injection occurs when application input data is interpreted by the target program as an unintended option or control directive.** Using `shell=False`, `spawn`, `execFile`, `ProcessBuilder`, or `exec.Command` is an important step to prevent shell command injection, yet it **does not automatically eliminate the tool's option parser and interpreter layers**.

A robust defense is to **avoid CLIs when possible; when needed, fix the executable, build argv from schemas/allowlists, use tool-appropriate operand protection mechanisms, enforce path/URL controls, authorization, process privileges, and resource limits**, while testing option-like values and side effects. Data from HTTP, queues, or databases must always retain the role of **data**, never deciding execution syntax or resource access permissions.
