# End-of-Options Marker

## Learning Objectives

After this lesson, you will be able to:

- Explain why **argument injection** can still occur when an application launches a program with separate `argv` without going through a shell.
- State the role of the **end-of-options marker** `--` in programs supporting this convention: ending flag/option parsing so subsequent operands are not interpreted as new options.
- Place `--` in the right position in an argument list; distinguish the marker's function from shell escaping, file path protection, and permission checks.
- Recognize cases where the marker is **insufficient or unsupported**, such as the `-` operand meaning stdin, `@...` response files, subcommand parsers, regexes, interpreters, and cross-platform differences.
- Write Node.js, Python, and Java code samples with **fixed executables**, structured arguments, verified markers, timeouts, and resource limits.
- Build a test matrix confirming that dash-prefixed data is handled as data and does not trigger unintended behavior.

This lesson belongs to the **Argument injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. This module examines injection vulnerabilities where untrusted data is treated as commands, queries, or execution syntax—from SQL/NoSQL, OS command, LDAP, XPath, template, and XSS to prompt injection. This lesson focuses on the **boundary between data and the command-line argument grammar** of an executable.

## 1. Why Understand the End-of-Options Marker?

A service may use a command-line tool to search for literal strings in log files, verify checksums, or read metadata. Process-creation code typically consists of:

1. **Executable**: the program to launch.
2. **Arguments**: the sequence of arguments the executable itself will parse.
3. **Environment, cwd, and privileges**: the context in which the program runs.

Suppose an API wants to search for the literal string `-n` in a file. With GNU `grep`:

~~~text
# Intended:
grep -F -- -n /srv/app/logs/example.txt

# Easy to get wrong if the end-of-options marker is missing:
grep -F -n /srv/app/logs/example.txt
~~~

In the second command, `-n` can be treated as the **option to display line numbers**, not the search pattern. Users should only be allowed to choose the **content to search for**, yet part of their data entered the syntax controlling tool behavior.

**Argument/option injection** is when an application places untrusted data in a position or form that the target program can interpret as an **option, subcommand, or directive** rather than a plain operand.

For many CLIs following POSIX/GNU conventions, a standalone argument with exact content `--` signals: **stop parsing options from here on**. Subsequent arguments may start with `-` without being treated as flags, according to that parser's behavior.

## 2. How Do Shell Injection and Argument Injection Differ?

A command can pass through multiple parsers:

~~~mermaid
flowchart TD
  U["Input: query, form, DB, file, AI"] --> A["Application builds command"]
  A --> D{"Invoke via shell?"}
  D -->|"Yes: sh -c / cmd /c"| S["Shell parser"]
  D -->|"No: executable + argv"| P["Process launcher"]
  S --> P
  P --> O["Tool's option/argument parser"]
  O --> X["Behavior: read/write file, run subcommand, network connect"]
  A -. "Remove shell; fixed executable" .-> P
  A -. "Fixed flags, context-proper --" .-> O
  A -. "Authorization + sandbox" .-> X
~~~

| Boundary | Problem | Preferred control |
| --- | --- | --- |
| **Shell parser** | Input is concatenated into a shell command string and can alter shell meaning | Do not use a shell for client data; use an argv array |
| **Process selection** | User can choose which program runs | Action allowlist → fixed executable path |
| **Option parser** | Operand `-n` is interpreted as a flag | Fixed flags, `--` marker if tool supports it |
| **Tool's own language** | Operand is still a regex, script, expression, pathspec | Separate API/contract, semantic validation |
| **Resources and privileges** | Tool reads/writes unauthorized files or causes overload | Authorization, filesystem isolation, timeout/quota |

**Not using a shell** removes one interpreter, **not the executable's option parser**. Using `--` properly addresses only part of the second boundary, not every form of injection.

## 3. Mechanism of `--`

In tools supporting the marker:

~~~text
grep     -F    -n    --    userPattern    trustedFile
│        │     │     │         │             │
binary   fixed options │    operand      operand
                       marker
~~~

The application must pass the marker as **a separate argv element**:

~~~js
const executable = "/usr/bin/grep";
const args = ["-F", "-n", "--", userPattern, trustedFile];
~~~

This is not equivalent to concatenating a string for a shell to read:

~~~js
// UNSAFE: the shell interprets input before grep receives argv.
exec("grep -F -n -- " + userPattern + " " + trustedFile);
~~~

In the second example, the marker is syntax **for grep**, not an instruction telling the shell to ignore data contents. If the shell has already misparsed the string beforehand, the marker cannot help.

### Placement of the Marker

The marker should appear **after the fixed options the program needs** and **before operands that might look like options**. Do not put it inside a large option string, and do not wait until after input has been appended.

~~~text
Structurally right: grep -F -n -- -v /srv/app/logs/a.txt
Wrong for searching "-v": grep -F -v -- /srv/app/logs/a.txt
Wrong for using -F -n: grep -- -F -n /srv/app/logs/a.txt
~~~

In the second command, `-v` is still in the flags region. In the third command, `-F` and `-n` have become operands rather than fixed options.

## 4. Strings to Distinguish

| String | Possible interpretation | What to check |
| --- | --- | --- |
| `-n` | Short option | If data, must come after marker when supported |
| `--help` | Long option | Must not unintentionally trigger help output |
| `--` | End-of-options marker | If this exact string is data, place it **after a server-added marker** |
| `-` | Many tools treat as stdin/stdout | Marker does not cancel special operand semantics |
| `-abc` | May become multiple short options | Do not test only a single flag |
| `--output=file` | May control write destination | Do not let users supply raw options |
| `@config.txt` | May trigger response-file in supporting tools | Marker does not guarantee disabling secondary parsers |
| `./-file` | Relative path to a file starting with `-` | Depending on tool, may avoid interpreting basename as a flag |
| `-42` | Could be a negative number or option | Depends on operand type and parser |
| `/option` | Could be a flag on Windows | `--` is not a convention for every CLI |

For example, if a user wants to search for the literal string `--`, argv could be:

~~~js
["-F", "--", "--", "/srv/app/logs/a.txt"]
~~~

The first `--` is proactively added by the server; the second `--` is the pattern to search for. This outcome depends on a specific tool verified to support the marker.

## 5. Not Every CLI Supports `--`

The marker is common across many POSIX/GNU utilities, yet it is not a mandatory feature of all command-line applications. Some programs:

- Have their own option grammar and do not accept `--`.
- Have global flags and subcommands, each level using a different parser.
- Use multiple chained parsers and re-parse operands.
- Accept options via `/flag`, other characters, or a specialized structure.
- Interpret an operand as a script/expression/config/response-file.
- Change behavior across versions, OSes, or wrapper scripts.

Before using the marker, find clear answers to each question:

| Review question | Evidence |
| --- | --- |
| Does the executable/version support `--`? | Tool documentation or integration test |
| Where is the marker placed? | Exact syntax of command/subcommand |
| Do fixed flags still take effect? | Functional test with normal input |
| Does dash-prefixed input stop changing flags? | Behavior test, not just unit test |
| Does another parser re-read operands? | Wrapper/subcommand review and related tests |
| Do operands `-`, `@file`, or URI have special semantics? | Tool's argument-handling documentation |

If reliable `--` support is absent, use a tool-supported invocation form such as an option taking an explicit parameter, replace with a library API, or **design a narrower feature**. Never blindly insert a marker and conclude the issue is fixed.

## 6. Subcommands, Git, and Multi-Layer Parsers

A CLI may use a grammar like:

~~~text
tool [global options] subcommand [subcommand options] operands
~~~

A marker in the global parser does **not automatically** apply inside a subcommand's own parser. A wrapper may also pass operands to another process where they are treated as options again.

With Git, distinguish **revision**, **ref**, **pathspec**, and **options**. On supporting Git commands, `--end-of-options` has a dedicated role to bound option parsing before untrusted revision values; in many commands, `--` separates the revision portion from pathspecs. Never casually use a single `--` to protect every position.

Principles:

1. Restrict the set of commands/subcommands to business functions.
2. Identify the parser corresponding to the data-receiving position.
3. Use markers/argument forms documented as supported by **that exact command**.
4. For pathspecs, revisions, or complex parsers, use helpers/APIs and constrain the contract instead of accepting raw text.
5. Re-test when upgrading executable versions.

## 7. `-` Can Still Mean stdin/stdout After the Marker

Many tools use a single `-` operand to represent standard input or standard output. For example, in common versions of `grep`:

~~~text
grep -F -- keyword -
~~~

The `-` argument appears **after** the marker and is not an option, yet it can still mean "read stdin" rather than a file named solely with a dash.

This can cause:

- Waiting indefinitely or until timeout because stdin is not as expected.
- Reading/writing the wrong data source.
- A need for separate policies covering file operands and stdio.

If the feature requires stored files, the API should accept a **resource ID**, not a raw pathname. After checking permissions, the backend resolves the server-managed path. If a real file with basename `-` is needed, some tools may use `./-`; tool and storage semantics must be verified rather than treating this as a universal fix.

## 8. Response Files, Configs, Plugins, and Operand-Level Syntax

Some tools specially process `@filename` arguments to read parameter lists from a file, or use options to load configs/plugins.

~~~text
tool -- @/path/to/options.txt
~~~

You cannot conclude `@/path/to/options.txt` is safe merely because it follows `--`: some programs handle response files **at the operand level**. Depending on the tool, other arguments might also be URIs, script sources, regexes, templates, or path expressions.

During review:

- Check whether the executable has a response-file mechanism.
- Check whether it auto-opens files via special URIs/prefixes.
- Do not let clients arbitrarily choose plugins, configs, script paths, or interpreter modes.
- Constrain operands by type and task semantics.
- If safe restriction is impossible, switch to a library or a more specialized, lower-functionality tool.

**No single marker character disables every sub-language.**

## 9. `--` Does Not Prevent Regex Injection or Pattern Abuse

Suppose a feature searches for a **literal string**, yet the tool treats patterns as regex by default:

~~~text
grep -- .* /srv/app/logs/a.txt
~~~

The marker solved `.*` not being a flag, yet `.*` still carries **regex semantics**. If the user wants to find the two literal characters `.` and `*`, select **fixed-string mode**:

~~~text
grep -F -- .* /srv/app/logs/a.txt
~~~

Additional points:

- With GNU grep, a string containing newlines can represent multiple patterns; if the contract only accepts one literal pattern, reject newlines or use an appropriate API.
- Regexes can consume excessive resources or change search meaning even without shell injection.
- Large input files, encodings, and binary data must be managed.
- If business logic allows regex, it is a **separately permitted language** requiring complexity limits and timeouts.

Similarly, `--` does not protect if an operand is a SQL query, XPath expression, template, source code, or prompt instruction interpreted by another program.

## 10. APIs Should Accept Business Actions, Not Raw argv

Do not design:

~~~json
{
  "command": "/usr/bin/grep",
  "args": ["-F", "some pattern", "some path"]
}
~~~

Instead:

~~~json
{
  "action": "search_uploaded_text",
  "uploadId": "u_7qY92",
  "literalTerm": "--help"
}
~~~

The backend builds the execution plan itself:

| Component | Allowed source |
| --- | --- |
| Executable | Server-managed constant `/usr/bin/grep` |
| Fixed flags | `-F`, `-n` per product need |
| Marker | `--` placed by server after fixed flags |
| Search term | User input after schema/range validation |
| File path | Storage lookup by upload ID + tenant/owner check |
| Cwd, env, PATH | Server-controlled configuration |
| Timeout, output cap | Server limits |
| Output format | Server-defined parser/response DTO |

If no external tool is needed, using a **library** directly can be simpler.

## 11. Node.js: Building a Safer Command Plan

Linux example with GNU `grep` verified to support `-F`, `-n`, and `--`:

~~~js
const path = require("node:path");

const TOOL = Object.freeze({
  executable: "/usr/bin/grep",
  fixedArgs: Object.freeze(["-F", "-n"])
});

function buildSearchPlan(term, trustedStoredPath) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 128 ||
      /[\r\n\u0000]/.test(term)) {
    throw new Error("Invalid literal search term");
  }

  if (typeof trustedStoredPath !== "string" ||
      !path.isAbsolute(trustedStoredPath) ||
      trustedStoredPath === "-") {
    throw new Error("Invalid stored file path");
  }

  // path.isAbsolute is only a path-type check;
  // permissions, symlinks, and TOCTOU must be handled in a separate storage layer.
  return {
    executable: TOOL.executable,
    args: [
      ...TOOL.fixedArgs,
      "--",
      term,
      trustedStoredPath
    ],
    shell: false
  };
}
~~~

When `term` is `-v`, `--help`, `-n`, or `--`, the argv structure **does not change**. All of these values are **a single operand element after the marker**.

### Runner with Basic Limits

~~~js
const { execFile } = require("node:child_process");

function searchFile(term, trustedStoredPath, callback) {
  const plan = buildSearchPlan(term, trustedStoredPath);

  execFile(
    plan.executable,
    plan.args,
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LC_ALL: "C"
      },
      timeout: 3000,
      maxBuffer: 65536
    },
    (err, stdout) => {
      if (err && err.code !== 1) {
        return callback(new Error("Search failed"));
      }

      return callback(null, {
        matched: !err,
        text: stdout
      });
    }
  );
}
~~~

With GNU grep, exit code 0 means matches found, 1 means no match, and other errors must be handled. In production code, distinguish spawn/timeout/signal errors, further cap output, and avoid placing raw `stdout` into HTML without output encoding.

**Do not treat this code as a complete solution**: `trustedStoredPath` must come from the server's file store **after permission checks**. File size, process concurrency, environment secrets, symlinks/races, and process execution privileges also require controls.

## 12. Python: subprocess.run with a Separate Marker

~~~python
import subprocess
from pathlib import Path

GREP = "/usr/bin/grep"

def find_literal(term: str, trusted_path: Path):
    if not isinstance(term, str) or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")

    if any(ch in term for ch in ("\n", "\r", "\x00")):
        raise ValueError("Control character not allowed")

    # File was already looked up by resource ID and authorized outside the function.
    candidate = trusted_path.resolve(strict=True)
    if not candidate.is_file():
        raise ValueError("Not a stored file")

    result = subprocess.run(
        [GREP, "-F", "-n", "--", term, str(candidate)],
        shell=False,
        cwd="/srv/app/work",
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        capture_output=True,
        text=True,
        timeout=3,
        check=False
    )

    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise RuntimeError("Search failed")
    return result.stdout.splitlines()
~~~

This is an educational example; `resolve` and `is_file` **do not automatically protect permissions or prevent all filesystem races**. Also `capture_output=True` can retain large stdout in memory; production systems must cap file size, output, concurrency, or use capped streaming.

### Why List Arguments Matter

~~~python
# Do not use: builds a string for the shell.
subprocess.run("grep -F -- " + term + " " + path, shell=True)

# Proper direction: separate executable and arguments.
subprocess.run(
    ["/usr/bin/grep", "-F", "--", term, trusted_path],
    shell=False
)
~~~

The `--` in the first variant does not prevent the shell from interpreting `term` or `path`; only the second variant preserves boundaries between argv elements.

## 13. Java: ProcessBuilder

~~~java
import java.io.File;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class LiteralSearch {
    private static final String GREP = "/usr/bin/grep";

    public static int run(String term, String trustedPath)
            throws Exception {
        if (term == null || term.isEmpty() ||
            term.length() > 128 ||
            term.contains("\n") ||
            term.contains("\r") ||
            term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of(GREP, "-F", "-n", "--", term, trustedPath)
        );
        builder.directory(new File("/srv/app/work"));
        builder.environment().clear();
        builder.environment().put("PATH", "/usr/bin:/bin");
        builder.environment().put("LC_ALL", "C");

        // Example only demonstrates status, does not return search results.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        boolean finished = process.waitFor(3, TimeUnit.SECONDS);

        if (!finished) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Timeout");
        }

        int exit = process.exitValue();
        if (exit != 0 && exit != 1) {
            throw new IllegalStateException("Search failed");
        }
        return exit;
    }
}
~~~

If stdout is needed, the application must read pipes properly with memory bounds and deadlock avoidance. `ProcessBuilder` and an argument list **do not exempt** checking file permissions, tool parser behavior, or child process cleanup.

## 14. Unit Tests: The Marker Is an Argument, Not a Decorative String

You can test the execution plan **without running any binary**:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("patterns starting with - stay after the marker", () => {
  const terms = ["-n", "-v", "--help", "--", "-F"];

  for (const term of terms) {
    const plan = buildSearchPlan(
      term,
      "/srv/app/uploads/allowed-file.txt"
    );

    assert.equal(plan.executable, "/usr/bin/grep");
    assert.equal(plan.shell, false);
    assert.deepEqual(plan.args, [
      "-F", "-n", "--", term,
      "/srv/app/uploads/allowed-file.txt"
    ]);
  }
});

test("empty strings and control characters are rejected", () => {
  for (const term of ["", "a\nb", "a\rb", "\u0000", null]) {
    assert.throws(() => buildSearchPlan(
      term,
      "/srv/app/uploads/allowed-file.txt"
    ));
  }
});

test("marker and data content are two distinct elements", () => {
  const plan = buildSearchPlan(
    "--",
    "/srv/app/uploads/allowed-file.txt"
  );

  assert.equal(plan.args[2], "--"); // server marker
  assert.equal(plan.args[3], "--"); // client data
});
~~~

These are **unit tests of command structure**, not proof that the real binary follows the expected parser or that the user has file permissions.

## 15. Integration Testing: Verifying Tool Behavior

In an authorized environment, create a fixture file with lines:

~~~text
Line 1 has -n
Line 2 has --help
Line 3 contains .* as two characters
Line 4 contains none of those strings
~~~

Then test:

| Input | Expectation with GNU grep in fixed-string mode |
| --- | --- |
| `-n` | Searches literal `-n`; does not alter fixed flags |
| `--help` | Searches literal `--help`; does not print help |
| `--` | Treated as literal pattern; not a second marker inside the data section |
| `-v` | Does not enable invert-match option |
| `.*` | Searches exact literal string, not regex wildcard |
| `(abc)` | Treated as literal text |
| Vietnamese Unicode | Preserved or rejected per encoding/contract |
| Newline | Rejected per schema in the example |
| Over 128 chars | Rejected before spawning |

Observe **actual argv, stdout/stderr, exit code, and program behavior**. A command returning success while running with an unintended flag is still a failing result.

## 16. File Paths Still Require Authorization and Integrity

Having a marker does not mean a user is allowed to read an arbitrary path:

~~~text
grep -F -- keyword /etc/example/private.conf
~~~

If the executable runs with permission to read private files and the path comes from the client, the API can leak data **without option injection**.

Proper workflow:

1. Client sends an **upload ID**, not a raw filesystem path.
2. Backend looks up server-created metadata.
3. Verify **owner/tenant, read permission, and file status**.
4. Verify the file resides in controlled storage; consider symlinks, hardlinks, mounts, and TOCTOU.
5. Run the tool under a least-privilege OS account.
6. Return only results belonging to data the caller is permitted to view.

`path.normalize`, `realpath`, or prefix checks can help partially, yet they **are not themselves permission checks**. In filesystems where an actor can concurrently swap symlinks, appropriate isolation/immutability policies are needed.

## 17. Environment, PATH, and Executable Integrity

Even when argv has `--` in the right place, risks can remain if:

- Calling the tool only by basename while `PATH` points to a directory writable by another actor.
- The executable file or wrapper is replaced.
- A writable `cwd` lets the tool read untrusted configs/relative files.
- Environment variables such as `PATH`, `HOME`, `TMPDIR`, or loader/module paths alter tool behavior.
- The tool itself spawns child processes using a different parser or `PATH`.

Defensive direction:

- **Fixed absolute executable** from a server-side registry.
- Binary and parent directories are non-writable to unintended actors; use managed images/packages.
- Fixed `cwd`, minimal `env`; do not pass unnecessary secrets.
- Control scripts, plugins, configs, and child processes used by the tool.
- Never fall back to a shell or another tool when the approved binary is missing.

## 18. Windows and Parser Differences

The `grep -F --` examples in this lesson use semantics of POSIX/GNU utilities supporting the marker. On Windows:

- Programs may use `/flag` and not support `--`.
- `cmd.exe /c` and PowerShell `-Command` are separate command languages; an executable's marker does not replace shell quoting rules.
- `.bat`/`.cmd` wrappers may go through a command interpreter depending on runtime and invocation method.
- Command-line passing and argv parsing can differ from POSIX.
- Cross-platform tools may support the marker with variations across subcommands/versions.

Do not copy POSIX code to Windows and declare it safe. Have **adapters and tests per OS/tool version**. If identical functionality is needed across multiple OSes, consider using a data-processing library instead of depending on an external CLI.

## 19. Comparison of Common Solutions

| Solution | What does it protect? | Limitations |
| --- | --- | --- |
| `shell: false` / argv array | Avoids shell parser in proper invocation flows | Tool still parses flags and operands |
| `--` | Ends option parsing **if the tool supports it** | Does not protect secondary syntax, stdin, paths, or permissions |
| `-F` with grep | Uses fixed-string matching | Does not automatically cap input file, output volume, or resources |
| Action allowlist | Limits invoked executables and features | Must still control arguments, scripts, and tool behavior |
| Validation | Type, format, length, range per business rules | Does not replace marker if valid values start with `-` |
| Path authorization | Processes only authorized files | Does not prevent option injection in another argument |
| Least privilege/sandbox | Reduces impact if a flaw exists | Not an excuse to accept commands/raw args |
| Timeout/quota | Controls resources | Does not ensure command meaning is right |

The goal is not relying on *a single measure*, but maintaining each boundary properly.

## 20. Stored Data and AI Outputs Still Need Contracts Enforced

Untrusted sources are not limited to HTTP forms:

~~~text
Client enters searchTerm
  → API stores term in database via SQL parameter
  → Worker reads term back
  → Worker passes term to tool as an argument
  → Without a marker, term "-v" can still alter the option parser
~~~

This can be **second-order argument injection**: data initially stored safely is misinterpreted at a new sink.

Similarly, an AI assistant might propose:

~~~json
{
  "tool": "search",
  "arguments": ["--some-flag", "secret-path"]
}
~~~

Even if the JSON is syntactically valid, the backend must not grant the model authority to pick executables and raw argv. Tools must accept **narrow business actions/schemas**, enforce markers and bounds per actual parser, verify resource permissions, and limit side effects.

## 21. Security Testing Matrix

| Category | Test data/configuration | Expectation |
| --- | --- | --- |
| Executable | Request proposes `/bin/sh` | Cannot be selected |
| Flag injection | Term `-n`, `-v` | Treated as operand, does not enable extra options |
| Long option | Term `--help` | Does not trigger help |
| Literal marker | Term `--` | Treated as data after server marker |
| Marker placement | Fixed flags precede marker | Functionality remains intact |
| Marker support | Real binary/subcommand/version | Proven supported in the position used |
| Shell syntax | Input with shell-like chars | Does not create new shell commands |
| Regex semantics | Pattern `.*` | Searched literally if contract requires |
| Stdin operand | Filename `-` | Does not accidentally read stdin |
| Response-file | String `@config` | Does not load extra args outside policy |
| URI/config/plugin | Operand with special syntax | Does not access unintended sources/features |
| Length/control | Overlong term, newlines, NUL | Rejected per contract |
| Tenant | User A chooses B's file | Denied before spawn |
| Env/cwd | Request or env attempts to alter PATH | Does not change approved executable |
| Binary missing | Absolute path does not exist | Fail closed, no fallback |
| Timeout/output | Tool runs long or prints heavily | Bounded, no memory exhaustion |
| Cross-platform | Windows and Linux | Tested separately per parser |
| Stored input | Term comes from DB, queue, file | Still goes through builder and validation |
| AI output | JSON contains raw arguments | Cannot bypass allowlist |

## 22. Practice Scenarios

**A — Uses argv array but missing marker.** Backend calls `execFile("/usr/bin/grep", ["-F", userTerm, file])`. What happens with input `-n`?

*Analysis:* `grep` may treat `-n` as an option. With a binary supporting the marker, place `--` after fixed flags and before the term.

**B — Marker present but uses shell string.** Backend calls `exec("grep -F -- " + term + " " + path)`. Is it safe?

*Analysis:* No. The shell processes the text before the executable receives argv. Use a non-shell API with an argument array.

**C — Marker placed after data.** Args are `["-F", userTerm, "--", file]`. What is wrong?

*Analysis:* If `term` starts with `-`, it still sits before the marker and can be parsed as an option.

**D — Marker protects grep, yet term is regex.** Args are `["--", ".*", file]`. Why are results overly broad?

*Analysis:* Regex is still a separate tool language. If literal search is needed, select `-F` from the server.

**E — Operand is `-`.** The program unexpectedly reads stdin even though the argument is after the marker.

*Analysis:* Many tools treat `-` as a special source **at the operand level**. Do not accept raw file paths from clients; use verified storage IDs/paths.

**F — Tool has response-file support.** Input `@config.txt` sits after the marker. Can it be assumed literal by default?

*Analysis:* No. Verify whether the tool interprets `@...` as an option-containing file at the operand level.

**G — Git revision/pathspec.** Backend uses `--` as if it always resolves all refs and paths. What is the issue?

*Analysis:* Git has distinct parser grammars for revisions, paths, and subcommands. Use the exact marker/contract of the specific command.

**H — Out-of-tenant file.** Marker is placed properly, yet a user can pick another tenant's path.

*Analysis:* This is an **authorization/path access** flaw; the marker does not grant resource permissions.

**I — Cross-platform tool.** Argv test passes on Linux, yet the Windows wrapper runs through a command interpreter.

*Analysis:* Structural unit tests do not prove Windows runtime behavior. Test on the actual OS/tool and avoid wrappers invoking shells.

**J — AI sends raw argv.** The model proposes JSON containing an executable/script and non-business flags.

*Analysis:* AI output is untrusted; the backend must enforce action allowlists, field schemas, permissions, and process policies before execution.

## 23. Code Review Checklist

- [ ] Identified the exact **binary, version, and parser** of the executable/subcommand.
- [ ] No raw executable accepted from clients; selected via action allowlist and absolute path.
- [ ] Data is not concatenated into shell command strings; prefer `execFile/spawn`, `subprocess.run(shell=False)`, or `ProcessBuilder`.
- [ ] Fixed flags are server-defined and in the proper positions.
- [ ] Proven that the tool **supports the `--` marker** in the context used.
- [ ] Marker is **a separate argument**, preceding any operand that could be interpreted as a flag.
- [ ] Tested `-n`, `-v`, `--help`, and `--` as literal data.
- [ ] Checked special operands `-`, response-files, URIs, pathspecs, and subcommand parsers if supported by the tool.
- [ ] Evaluated regex/expressions/scripts as secondary languages with separate validation/allowlists.
- [ ] Input has clear type/schema, length, control-character limits, and encoding.
- [ ] Files are looked up by ID and **authorized** by tenant/owner, never raw user paths.
- [ ] Symlink/traversal/TOCTOU mitigations match the threat model.
- [ ] Binary/scripts/configs/cwd/env/PATH are managed, write-restricted, and do not expose secrets.
- [ ] Process runs with least privilege, timeouts, stdout/stderr caps, quotas, and concurrency limits.
- [ ] Error paths never fall back to shells/unapproved binaries.
- [ ] Unit tests cover argv structure and integration tests verify actual tool behavior.
- [ ] Tests cover multi-tenant permissions, resource abuse, and inputs from DB/workers/AI.
- [ ] Output is handled contextually before returning to HTML/templates or other systems.

## 24. Key Takeaways

- **The end-of-options marker `--`** ends option parsing **in supporting programs**; it ensures dash-prefixed data is not interpreted as a flag at the proper parser position.
- **Position is mandatory:** fixed flags before the marker, data operands after the marker, and all as separate argv elements.
- **Avoiding the shell** and **using `--`** protect two different layers; neither measure replaces the other.
- The marker **does not stop** secondary parsers, regexes/scripts, `-` operands meaning stdin, response-files, unauthorized paths, or resource exhaustion.
- Solid design requires **executable allowlists, fixed arguments, tool-specific validation, authorization, least privilege, quotas, and integration tests**.
- When a tool does not support the marker or has overly complex semantics, choose a library or narrower interface instead of assuming `--` is a "silver bullet" against injection.
