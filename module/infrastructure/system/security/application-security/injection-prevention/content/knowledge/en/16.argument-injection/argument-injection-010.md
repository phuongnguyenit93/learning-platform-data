# Testing Argument Edge Cases: Testing Boundary Cases of Argument Injection

> **Chapter:** Argument injection  
> **Lesson:** Test argument edge case  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection when untrusted data is interpreted as commands, queries, or execution syntax. Scope covers SQL/NoSQL, OS command, LDAP, XPath, templates, XSS, prompt injection, and defenses via parameterization, output encoding, testing, and context-aware privilege limits.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **shell command injection** from **argument/option injection** and explain why `shell=False` is insufficient for every CLI.
2. Identify **invariants to test** covering executables, argv boundaries, options, subcommands, paths, permissions, and side effects.
3. Build edge-case tables for `-`, `--`, `@` prefixes, equals signs, spaces, Unicode, newlines, NUL, empty parameters, and oversized data.
4. Write safe unit tests and integration tests using **pure command builders**, fake executables, or process spies—without running destructive command strings.
5. Apply examples in Python `subprocess`, Node.js `spawn/execFile`, Java `ProcessBuilder`, Bash, and account for Windows differences.
6. Verify **output, exit status, timeouts, resource limits, authorization, and side effects**, rather than merely confirming the process did not crash.
7. Integrate fuzz/property-based and regression testing to catch new call paths that break the data–syntax boundary.

## 1. What Is Argument Injection?

An application sometimes invokes an external program:

```text
my-tool --mode safe --input VALUE
```

If `VALUE` comes from a request, file, queue, or database, developers usually expect it to be solely **one parameter's data**. Yet the invoked program has its own **argument/option parser**. A value starting with a dash, carrying a special prefix, looking like a path, or containing control sequences can be interpreted by the parser as an **option, subcommand, filename, plugin name, or configuration**.

**Argument injection** occurs when untrusted data steers parameter meaning beyond what the application intended. It differs from, yet can accompany, **OS command injection**:

- **Shell injection:** data is interpreted by a shell as `;`, pipelines, redirects, command substitution, or other shell syntax.
- **Argument/option injection:** even without a shell, the executable itself interprets an argv element with stronger option, pattern, file-path, or configuration semantics than intended.

Example Python call without a shell:

```python
subprocess.run(
    ["/usr/bin/grep", user_input, "/srv/app/catalog.txt"],
    shell=False
)
```

The good part is `user_input` is passed as **one argv element**, not turning into a shell pipeline. However, if it starts with `-`, `grep` may interpret it as an **option** rather than a pattern. This is a **bug at the CLI parser layer**, requiring no shell.

**Testing goal:** prove data retains its intended role **across every parser it traverses**, and values that cannot be represented safely are rejected in a controlled manner.

## 2. Testing Argument Edge Cases Is More Than "Trying a Few Weird Characters"

A useful test suite requires the executable's **exact contract** and an **oracle** (pass/fail criteria). Simply seeing a request return HTTP 400 or a tool not crash is insufficient.

A case like `--help` can be:

- **Valid data** if the user needs to search for the literal string "--help" in a file.
- **Control option** if placed where the parser accepts options.
- **Data to reject** if the business contract allows only alphanumeric product codes.
- **Literal string inside a shell** if properly quoted yet still carrying option meaning to the executable.

Thus every test must know the **use case, CLI grammar, argv position, and data policy**.

The goal is not banning all special characters; a username, URL, filename, or search pattern may validly include spaces, quotes, or dashes. The goal is **not granting control authority outside the contract**.

## 3. Interpreter Chain: Which Layers Does Data Pass Through?

```text
External data source
  request / database / queue / file / LLM tool result
                        |
                        v
                API validation
                        |
                        v
                  Command builder
                  executable + argv
                        |
              +---------+---------+
              |                   |
              v                   v
           Shell?             No shell?
          sh -c/cmd/etc.      spawn/execFile/execve
              |                   |
              +---------+---------+
                        |
                        v
             Executable's argv parser
                        |
             +----------+-----------+
             |          |           |
             v          v           v
          Options     Paths/URLs   Subcommands/
                                   response files
             |          |           |
             +----------+-----------+
                        |
                        v
               Real side effects
                        |
                        v
             Exit status + output
                        |
                        v
                API response/log
```

A bug can sit at any step:

1. Controller accepts wrong type, e.g., object instead of string.
2. Command builder concatenates strings and hands them to a shell.
3. Code builds an argv list yet accidentally **splits** one value into multiple tokens.
4. Executable interprets the value as an option or subcommand.
5. Executable opens paths outside the workspace via traversal/symlinks.
6. Executable returns exit 0 yet acts on unauthorized resources.
7. Wrapper/pipe masks an earlier step's error.
8. Logs/responses leak secrets or render unsafe output.

Test suites must verify both **the argv-building mechanism** and **real executable behavior**, not just one of the two.

## 4. Invariant Model (Security Invariants)

For a fixed feature `F` calling tool `T` to process value `v`, specify invariants upfront:

| Invariant | Must hold for every accepted input |
|---|---|
| **Executable** | Always the server-approved program; independent of `v` |
| **No unintended shell** | Never pass `v` into `sh -c`, `cmd /c`, PowerShell `-Command`, or other command strings |
| **argv boundary** | `v` stays a single value or is converted by a defined data parser, never splitting into new options |
| **Fixed options** | Control options come solely from server constants/enums |
| **Option termination** | If CLI supports it, explicit `--` position or operand-receiving syntax |
| **No unintended response-file** | Values starting with `@` are not opened as directive files unless allowed by feature |
| **Path scope** | Acts only on files/resources authorized by the server |
| **Results** | Exit code, output, and side effects match contract |
| **Limits** | Input/output/process/timeout/CPU/memory stay within permitted budgets |
| **Authorization** | Caller performs only permitted actions on permitted resources |

A key mental model:

```text
For every accepted v:
  program(v) == expected_executable
  options(v) == fixed_server_options
  operands(v) == intended_data_operands
  effects(v) within authorized_resources
```

This is a **test specification**, not runnable code. For invalid inputs, the expectation is **rejection before spawning**.

## 5. Start from the Tool's Contract, Not from Payloads

Before writing tests, answer:

1. Which executable is called, which version, running on Linux/macOS/Windows?
2. Does it have POSIX, GNU, custom, or subcommand-based option parsing?
3. Does it support `--`, `-e`, `--option=value`, response files `@file`?
4. How are negative values, empty strings, dashes, and Unicode interpreted by the tool?
5. Does the tool itself invoke a shell, load plugins/configs, or access the network?
6. Which working directory are relative paths resolved against?
7. Under which OS account does the tool run, and what write/delete rights does it have?
8. What do exit codes `0`/non-`0` mean per operation?
9. Can the tool spawn child processes and hold resources after a timeout?
10. Could output/diagnostics contain sensitive data or control characters?

There is no **universal bad-character list** applicable to every CLI. An argument safe for `grep -F -e` is not automatically safe for an archiver, compiler, or package manager.

Tables in the following sections represent **input classes to test**; expected outcomes always depend on the feature's contract.

## 6. Edge Case Group A: Arguments Starting with a Dash

This is the classic **option injection** group. Sample strings to test in benign environments:

| Data value | Risk to verify |
|---|---|
| `-` | Many CLIs treat it as stdin/stdout instead of a filename |
| `--` | May act as an option-termination marker |
| `-v` | May act as a single-character option |
| `--help` | May trigger the help branch and exit early |
| `--version` | May alter behavior to print version |
| `--output=report.txt` | May specify an unintended output file |
| `-n` | May be parsed as a line-number option or number |
| `-1` | May be parsed as a negative number or an option |
| `--unknown` | May trigger a parser error; needs controlled handling |

**Pass/fail criterion:** for features permitting literal strings, each value must **retain data meaning**; for features accepting only restricted identifiers, it must be **rejected at the API boundary** before calling the tool.

Asserting merely that the process "returned an error" is insufficient: if `--help` makes the program skip its task or print unexpected info, that still signals **data altered CLI semantics**.

### 6.1. Intentional `grep` Pattern

With GNU/BSD `grep`, use `-e` to designate the pattern as an operand even when starting with `-`:

```python
argv = [
    "/usr/bin/grep",
    "-F", "-q",
    "-e", search_term,
    "--",
    "/srv/app/catalog.txt"
]
```

`-F` picks fixed-string mode, `-q` returns only match/no-match status, `-e` forces the following argument to be the pattern, and `--` ends options before the file. This is a **grep-specific pattern**, not a rule to copy blindly to every executable.

## 7. Edge Case Group B: `--` Is Not an All-Powerful Talisman

Many command-line parsers support `--` to mark the **end of options**, yet check:

- Does the specific executable actually support `--`?
- Does `--` appear **before untrusted operands**?
- Does the tool have subcommands with a different parser after `--`?
- Do arguments have special syntax **even after options end**? For instance, `-` may still mean stdin.
- Does a wrapper or library re-parse strings into options at a later layer?

Example:

```text
tool --fixed-mode -- USER_VALUE
```

In a parser supporting this marker, `USER_VALUE` normally will not become an option. Yet if the tool **further interprets the operand** as a URL, pattern, mini-language, path, or plugin name, `--` does not make it safe data in every sense.

**Tests must observe behavior** of the target tool version. Asserting solely that the builder inserted `"--"` is a useful unit test, yet insufficient as an integration test.

## 8. Edge Case Group C: Response Files and Special Prefixes

Some tools—especially compilers/build tools—use `@filename` prefixes to read extra arguments from a **response file**. Then an argv element looking like a single value can trigger a **second parser** reading file contents.

Sample test data:

```text
@fixture.txt
@@fixture.txt
@../fixture.txt
--config=fixture.ini
--input=@fixture.txt
```

Do not assume every CLI has `@file` syntax; apply only if the target tool supports it. When the tool has this capability, claiming "it's an argv list so it's safe" is insufficient.

Testing questions:

1. Are values with special prefixes rejected per contract?
2. Does the tool open directive files chosen by input?
3. Are working directory and file read permissions restricted?
4. If using server-generated response files, are files created with proper permissions and deleted safely?
5. Are length, encoding, quoting, and syntax inside response files controlled?
6. Do similar branches exist in launchers, package managers, compilers, or scripts?

**Defense:** never accept raw argv/response-file paths from clients; if the tool strictly requires response files, the application must **generate contents itself** from validated fields and store them in controlled locations, or use a library API instead.

## 9. Edge Case Group D: Equals Signs and Subcommands

Many CLIs support both forms:

```text
--output result.txt
--output=result.txt
```

Some tools parse `key=value` or `name:value` with custom grammars. If the application concatenates:

```python
arg = "--output=" + user_value
```

then the **option name** is server-chosen, yet you must check whether the output value is allowed to pick paths, can be interpreted as extra options by downstream wrappers/parsers, or affects unauthorized files.

Similarly, for a tool with subcommands:

```text
tool inspect ITEM
tool publish ITEM
```

If `inspect`/`publish` is user-controlled through an unchecked string, callers can choose **another action** even though each token sits inside an argv list.

Safe design pattern:

- API accepts `operation` from an enum such as `inspect` or `status`.
- Server maps the enum to an **approved subcommand** with corresponding permissions.
- Operand values are validated specifically for that operation.
- Subcommands with side effects require dedicated authorization.
- Tests confirm out-of-enum values **do not spawn**.

**Argument injection does not come only from options starting with `-`; it can also come from choosing the wrong mode or subcommand.**

## 10. Edge Case Group E: Spaces, Quotes, and Shell Metacharacters

An input may contain:

```text
alpha beta
alpha<TAB>beta
"quoted value"
'quoted value'
semi;colon
pipe|text
amp&text
back\slash
dollar$sign
line1<NEWLINE>line2
```

In the listing above, `<TAB>` and `<NEWLINE>` denote tab/newline characters, not required literal strings.

When running **without a shell** and using proper argv APIs, these characters normally remain inside **one argument element**. Still, distinct risks exist:

- The application itself calls `split(" ")`, splitting one value into multiple arguments.
- A wrapper builds `sh -c` or `cmd /c` in the next step.
- The tool treats an argument as an **expression** or script and parses it under another grammar.
- Newlines/control characters split logs across lines, making events hard to distinguish.
- Certain characters are invalid under the business contract even without causing injection.

Tests must verify **values preserve argv boundaries**, while schema-invalid strings are rejected cleanly. Never forbid quotes in personal names simply because code misused a shell command string.

## 11. Edge Case Group F: NUL Characters and Empty Strings

### 11.1. NUL

In many process APIs, argv elements **cannot contain NUL bytes**, because OS argument passing uses NUL-terminated strings or enforces similar constraints. Python `subprocess`, for example, can raise an exception on embedded NUL.

Therefore:

- **Never try to escape NUL to put it in argv** and expect the tool to receive intact data.
- If the contract allows binary/NUL content, pass it via **files/pipes/stdin** per an appropriate protocol, not text argv.
- For string inputs not needing NUL, reject at the validation layer **before spawn**.

### 11.2. Empty String

`""` is an argument with distinct meaning in many APIs, yet tools may:

- Treat it as an empty pattern, causing broad matches.
- Treat it as an empty path and fail.
- Fall back to dangerous defaults.
- Handle it differently from a completely omitted argument.

Tests must distinguish:

| Input | Test meaning |
|---|---|
| Missing | Field was not sent |
| `null` | JSON null value |
| `""` | Actual empty string |
| `" "` | Single space |
| `"\t"` | Tab |
| `"\n"` | Newline |
| `"\u0000"` | Embedded NUL in string |

Do not let `value || default` fallbacks accidentally conflate empty strings with missing values if they have different business meanings. Keep contracts explicit and test each case separately.

## 12. Edge Case Group G: Unicode and Normalization

Arguments may contain Vietnamese text, emoji, combining marks, and characters visually resembling ASCII:

```text
café
café
Đà Nẵng
ＡＢＣ
−1
–flag
--flag
😊
```

Several strings above **look identical** yet use different Unicode code points; for example, precomposed `é` vs. `e` + combining acute accent. Unicode minus `−` differs from ASCII `-`; en dash `–` differs as well.

Risks to test:

- Validator and executable **differ in normalization**.
- APIs count bytes, code points, or UTF-16 code units differently.
- Arguments pass through OS encoding and get replaced/corrupted.
- File paths differ in normalization between filesystem and application.
- Case sensitivity or locale causes wrong resource selection.
- Log display misleads readers when glyphs look nearly identical.

Never normalize passwords, tokens, or sensitive IDs arbitrarily. If the product defines normalization, **normalize once at the boundary**, revalidate after conversion, and use the consistent representation from validation through sink.

**Important oracle:** if data is permitted, the tool must receive the **exact string per contract**, not merely "a string that looks similar".

## 13. Edge Case Group H: Paths and File Operands

Arguments can be file paths, directories, artifact names, or URLs. Risks then go beyond option injection:

- Path traversal `../` or `..\`.
- Absolute paths outside the workspace.
- Symlinks pointing outside permitted regions.
- Windows drive-relative paths or UNC paths.
- Paths starting with `-` causing the tool to treat them as options.
- Special characters, reserved filenames, or overly long paths.
- Race conditions between path validation and when the tool opens the file.
- Input specifying output paths causing **unauthorized file overwrites**.
- Multiple tenants sharing a single filesystem path.

For example, an API accepts `filename` and passes it to `tool --input filename`. Even with `--` and an argv list, the application must check **the file object the caller is authorized to access**, especially when symlinks or working directories can change.

Preferred solutions:

1. Never accept arbitrary paths when only a **resource ID** is needed.
2. From an authorized ID, the server maps to a managed internal path.
3. Use sandbox directories/dedicated OS privileges for the process.
4. Check file type, symlinks, existence, and state per threat model; avoid TOCTOU with handle/file-descriptor APIs where possible.
5. For output, write to server-created temp files then commit/rename per policy.
6. Test cross-tenant access and scenarios where file paths change mid-processing.

Never treat `path.resolve(...).startsWith(root)` alone as sufficient; check path-segment boundaries, symlinks/realpath, platform case sensitivity, and race conditions.

## 14. Edge Case Group I: URLs, Hostnames, and Network Operands

Some CLIs such as HTTP clients, media converters, sync tools, or package downloaders accept URLs. An argument not interpreted by a shell can still cause the program to make unintended network requests.

Test scenarios:

- Schemes outside allowlist such as `file:`, `ftp:`, or custom protocols.
- Internal hosts, localhost, metadata endpoints, or out-of-policy private addresses.
- Redirects to disallowed domains/IPs.
- DNS rebinding or IP changes between validation and connection.
- Userinfo, percent encoding, Unicode hostnames, and URL parser ambiguities.
- URLs with query strings containing secrets getting logged.
- Executable automatically reading proxy configs or environment variables.

This is usually an **SSRF/network capability** issue rather than pure argument injection. Still, if input chooses URLs or protocols via a powerful tool's argv, tests must confirm **all network side effects remain within permitted scope**.

**No single URL validator fits every CLI.** If the application must make network calls, using a client library with proper egress, redirect, DNS, and credential policies is usually easier to control.

## 15. Edge Case Group J: Length, Count, and Resource Limits

An abnormally long argument can:

- Exceed argv/environment size limits on launch.
- Make CLI parsers run very slowly.
- Produce CPU-expensive patterns/regexes.
- Generate massive output or child processes.
- Cause logs/metrics to exhaust memory.
- Trigger encoding or truncation errors.
- Cause timeouts and infinite retries.

Tests can cover length classes **0, 1, max valid, max+1** and controlled large payloads. There is no need to generate gigabyte payloads or stress production.

Limits are needed at multiple layers:

- API body/query length.
- Per argument: characters/bytes per contract.
- Total argument count and total command-line/environment size.
- Subprocess timeout and concurrency.
- Output byte limit; temp file quotas.
- CPU/memory/process count/network egress if sandboxed.
- Logging/tracing sampling and field length limits.

A process returning exit code `0` does not prove safe resource usage. **Resource exhaustion** is an independent test objective.

## 16. POSIX and Windows: Same "Args Array" Does Not Mean Same Parser

On POSIX/Linux, APIs like `execve` pass argv as a list of strings with explicit boundaries. Without a shell, spaces normally do not split an argv element.

On Windows, `CreateProcess` passes a **command-line string**, and the target program may use custom rules to turn that string into argv. Runtimes like Python, Node.js, or Java try to quote/escape to preserve arguments, yet discrepancies can occur with executables implementing custom parsers.

Cases to include in **Windows CI** when the app supports that platform:

- Arguments ending with a backslash right before a quote.
- Multiple consecutive quotes, empty strings, tabs/spaces.
- Unicode/non-ASCII.
- `.cmd`/`.bat` wrappers and `cmd.exe` semantics.
- PowerShell `-Command` syntax vs. direct argument-taking APIs.
- Paths with spaces or special characters.
- Reserved device names, UNC, and file path normalization.
- Executables parsing command lines differently from standard CRT.

**Do not port Bash quoting habits straight to Windows.** Test on the exact production OS/runtime/executable.

In particular, `.bat`/`.cmd` can be executed by Windows through a command interpreter in some situations, even when callers think they are using a non-shell API; check runtime docs and avoid feeding untrusted inputs to batch wrappers without controlling quoting/grammar.

## 17. Python: Pure Command Builder for Unit Testing

The first goal is separating the **decision to construct argv** from running the process. Example of literal search in a fixed file:

```python
from pathlib import Path

CATALOG = Path("/srv/app/catalog.txt")
GREP = "/usr/bin/grep"

def build_search_argv(term: str) -> list[str]:
    if not isinstance(term, str):
        raise TypeError("term must be a string")
    if not (1 <= len(term) <= 100):
        raise ValueError("invalid term length")
    if any(ch in term for ch in ("\x00", "\r", "\n")):
        raise ValueError("NUL/CR/LF are not allowed")

    return [
        GREP,
        "-F",
        "-q",
        "-e",
        term,
        "--",
        str(CATALOG)
    ]
```

Real call, if an external tool is still needed:

```python
import subprocess

def contains_term(term: str) -> bool:
    argv = build_search_argv(term)

    completed = subprocess.run(
        argv,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
        check=False
    )

    if completed.returncode == 0:
        return True
    if completed.returncode == 1:
        return False
    raise RuntimeError("Search tool failed")
```

**Note:** `/usr/bin/grep` is a Linux assumption; `grep -q` may return success once a match is seen even if read errors occur elsewhere, depending on implementation. The example illustrates **match/no-match checking**, not whole-file integrity verification. Production needs separate `TimeoutExpired`/`OSError` handling and logging policies; the builder only handles argv.

**Important edge case:** In common `grep` implementations, even with `-F`, a pattern containing a newline can be interpreted as **multiple patterns**. Hence the builder proactively rejects `\r`/`\n`: a single argv element does not automatically mean a single literal string in the **executable's own parser**. If business logic requires searching strings with newlines, use a direct data-processing API rather than forcing it into `grep -e`.

### 17.1. argv Invariant Unit Tests

```python
import pytest

@pytest.mark.parametrize("term", [
    "normal",
    "-n",
    "--help",
    "--",
    "-",
    "a b",
    "a'b",
    'a"b',
    "a;b",
    "a|b",
    "a&b",
    "Đà Nẵng",
    "cafe\u0301",
])
def test_user_term_remains_single_operand(term):
    argv = build_search_argv(term)

    assert argv[0] == GREP
    assert argv[1:4] == ["-F", "-q", "-e"]
    assert argv[4] == term
    assert argv[5:] == ["--", str(CATALOG)]
    assert len(argv) == 7

@pytest.mark.parametrize("bad", [
    "",
    "\x00",
    123,
    None,
    [],
    "\r",
    "\n",
    "a\nb",
    "x" * 101
])
def test_bad_input_is_rejected_before_spawn(bad):
    with pytest.raises((ValueError, TypeError)):
        build_search_argv(bad)
```

These tests ensure the builder **does not split `term` into multiple arguments** or change the executable/options. They do **not yet** prove `grep`'s parser accepts every value with the right semantics; integration tests against the real CLI version are needed.

## 18. Mocking `subprocess`: Verifying No Wrong Spawn

A test should not run a real shell merely to prove a function calls `subprocess.run` with the right parameters. You can mock `run` and verify the contract:

```python
from unittest.mock import patch
from types import SimpleNamespace

def test_subprocess_receives_exact_argv():
    with patch(
        "your_module.subprocess.run",
        return_value=SimpleNamespace(returncode=1)
    ) as mocked:
        result = contains_term("--help")

    assert result is False

    args, kwargs = mocked.call_args
    assert args[0] == build_search_argv("--help")
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 3
    assert kwargs["stdin"] == subprocess.DEVNULL
```

`your_module` is a placeholder for the actual module name to replace when writing tests. In projects, also assert that **invalid input does not invoke `subprocess`**, and that spawn/timeout exceptions are not turned into success.

### Avoid Off-Target Tests

Do not test like this:

```python
# Anti-pattern: merely asserting the CLI returns nonzero is 'safe'.
assert subprocess.run(unsafe_shell_string, shell=True).returncode != 0
```

A shell command that already caused unintended side effects can still exit nonzero. Correctness must be decided by **argv structural invariants and actual effects**, not a single exit code.

## 19. Safe Integration Tests with a Fake Executable Receiving argv

Builder unit tests can miss differences between the runtime and the target executable. A **fake executable** in a dedicated test directory can record the arguments it receives and exit without touching sensitive resources.

Example dummy Python script used **only in tests**, reading no arbitrary files and invoking no shell:

```python
# argv_probe.py -- benign test executable.
import json
import sys

# Only serialize runtime-provided argv, without parsing options.
payload = {
    "argc": len(sys.argv) - 1,
    "argv": sys.argv[1:]
}
sys.stdout.write(json.dumps(
    payload,
    ensure_ascii=True,
    separators=(",", ":")
))
```

Test harness launches the script with input arguments:

```python
import json
import subprocess
import sys

def observe_argv(probe_path, values):
    completed = subprocess.run(
        [sys.executable, str(probe_path), *values],
        shell=False,
        capture_output=True,
        text=True,
        timeout=2,
        check=True
    )
    return json.loads(completed.stdout)

def test_probe_keeps_boundaries(probe_path):
    values = ["a b", "--help", "a'b", "Đà Nẵng"]
    observed = observe_argv(probe_path, values)

    assert observed["argc"] == len(values)
    assert observed["argv"] == values
```

`probe_path` in the example is a fixture created by the test suite in a **controlled temporary directory**. In practice, ensure user-supplied files cannot overwrite the probe script; use strictly for dev testing.

**Limitation of the probe:** it verifies argv boundaries up to the probe's interpreter. It **does not verify the production program's own parser logic**. Thus add an integration test layer using the real executable in a **sandbox** with only fixtures and minimal privileges.

Never use a test program capable of executing arbitrary command strings; that creates an unnecessary new sink.

## 20. Integration Tests on the Real Executable: Observing Semantics, Not Just argv

A minimal end-to-end test for `grep` can use a sandboxed fixture file:

```text
fixtures/catalog.txt:
alpha
--help
a b
Đà Nẵng
```

After building argv with the safe function, test cases:

- `"alpha"` → matches.
- `"--help"` → matches **content**, does not print help.
- `"a b"` → matches exact string including space.
- `"not-present"` → no match, exit `1` per contract.
- `"-"` → handled as literal pattern only when placed after `-e`; does not switch input source to stdin.
- Invalid inputs like NUL → rejected before invoking process.
- Missing fixture file → technical error, **not** no-match if the contract requires distinguishing them.

**Separate assertions:**

1. Unit: command builder generates right argv.
2. Integration: executable treats values as data and returns right results.
3. Security: no file/network/side effects outside sandbox.
4. API: response, exit classification, and logging match contract.

Never run dangerous arguments capable of writing/deleting data on real production executables. Use fixtures, restricted privileges, and benign commands.

## 21. Node.js: Testing `spawn` Arguments

Node.js provides `spawn(file, args, options)` and `execFile(file, args, ...)`. Without requesting a shell, they separate the executable from the argument list. Yet calling `exec(commandString)` or enabling `shell: true` removes that boundary guarantee in the same way.

Command builder example:

```javascript
const GREP = "/usr/bin/grep";
const CATALOG = "/srv/app/catalog.txt";

function buildGrepArgs(term) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 100 ||
      term.includes("\0") ||
      term.includes("\r") ||
      term.includes("\n")) {
    throw new TypeError("Invalid term");
  }
  return ["-F", "-q", "-e", term, "--", CATALOG];
}

function buildGrepSpec(term) {
  return {
    file: GREP,
    args: buildGrepArgs(term),
    options: {
      shell: false,
      stdio: "ignore"
    }
  };
}
```

Node tests with `node:assert/strict`:

```javascript
const assert = require("node:assert/strict");

for (const term of [
  "alpha",
  "--help",
  "-n",
  "a b",
  'a"b',
  "a;b",
  "Đà Nẵng"
]) {
  const spec = buildGrepSpec(term);
  assert.equal(spec.file, GREP);
  assert.deepEqual(spec.args, [
    "-F", "-q", "-e", term, "--", CATALOG
  ]);
  assert.equal(spec.options.shell, false);
}

for (const bad of ["", "\0", "\r", "\n", null, {}, 123]) {
  assert.throws(() => buildGrepSpec(bad));
}
```

Production needs timeouts, signal/process-tree management, exit statuses, resources, and permissions; `stdio: "ignore"` fits here because `grep -q` needs no output. For other commands, handle stdout/stderr to avoid deadlocks or losing needed data.

### 21.1. Windows Needs Separate Tests

Node converts args into a platform-appropriate command line, yet Windows executables may parse differently from common rules. `.cmd`/`.bat`, `windowsVerbatimArguments`, and how script launchers handle quotes must be tested specifically on Windows. Never enable `windowsVerbatimArguments` just to "avoid escaping" without understanding the target parser.

## 22. Java: Testing `ProcessBuilder` Command Lists

`ProcessBuilder` builds commands from a list of elements. You can test the **application's builder** before starting:

```java
import java.util.List;

public final class SearchCommand {
    private static final String GREP = "/usr/bin/grep";
    private static final String CATALOG = "/srv/app/catalog.txt";

    public static List<String> build(String term) {
        if (term == null || term.isEmpty() ||
            term.length() > 100 || term.indexOf('\0') >= 0 ||
            term.indexOf('\r') >= 0 || term.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        return List.of(
            GREP,
            "-F", "-q", "-e", term,
            "--", CATALOG
        );
    }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class SearchCommandTest {
    @Test
    void keepsOptionLikeValueAsPattern() {
        List<String> command = SearchCommand.build("--help");

        assertEquals("/usr/bin/grep", command.get(0));
        assertEquals("-e", command.get(3));
        assertEquals("--help", command.get(4));
        assertEquals("--", command.get(5));
        assertEquals(7, command.size());
    }

    @Test
    void rejectsEmbeddedNull() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchCommand.build("a\0b")
        );
    }

    @Test
    void rejectsNewlinePattern() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchCommand.build("a\nb")
        );
    }
}
```

The real invocation may be `new ProcessBuilder(SearchCommand.build(term)).start()`, yet tests here only verify **command structure**. With real processes, handle `waitFor`, timeouts, streams, exit codes, permissions, and side effects. Avoid testing Java logic on a single JVM/OS and assuming every environment matches.

## 23. Shell Scripts: Testing Boundaries Between Positional Arguments and Commands

When forced to use a fixed Bash script, a safer approach is passing input via **positional parameters**, never building script source from data:

```bash
#!/usr/bin/env bash

# Fixed script controlled by the development team.
term=$1
file=/srv/app/catalog.txt

if grep -F -q -e "$term" -- "$file"; then
    printf 'found\n'
else
    rc=$?
    if [ "$rc" -eq 1 ]; then
        printf 'not-found\n'
    else
        printf 'search-error\n' >&2
        exit 2
    fi
fi
```

Invariants to test:

- `"$term"` passes the value as **one argument**, without word splitting or glob expansion.
- `-e` keeps a dash-prefixed pattern from becoming a `grep` option.
- `"$file"` is a server-chosen path; if paths come from input, separate policy is required.
- Exit status is captured **immediately after** the checked command.
- `not-found` is distinguished from `search-error`.
- The script never runs `eval`, never uses `sh -c "$term"`, and never builds commands from raw strings.

Using `set -e` alone or `|| true` does not replace exit-code contract checks. For pipelines, account for `pipefail` and per-stage status; Bash differs from `/bin/sh` in extended features.

**Never generate test scripts from user text and run them.** Shell-quoting tests should rely on a fixed script, data arguments, and a fake tool in a sandbox if needed.

## 24. Adding Property-Based Testing and Constrained Fuzzing

Manual test cases are vital, yet struggle to cover all character combinations. Property-based testing can generate values with spaces, quotes, Unicode, control characters, `-` prefixes, and boundary lengths.

A property for the command builder:

```text
For every valid term:
  argv = build_search_argv(term)
  assert argv[0] is the approved executable
  assert argv[1:4] equals fixed options
  assert argv[4] equals term exactly
  assert argv[5:] equals fixed sentinel/path
  assert len(argv) is constant
```

Python + Hypothesis example, for pure builder testing:

```python
from hypothesis import given, strategies as st

valid_terms = st.text(
    alphabet=st.characters(blacklist_characters="\x00\r\n"),
    min_size=1,
    max_size=100
)

@given(valid_terms)
def test_argv_invariant_for_any_valid_term(term):
    argv = build_search_argv(term)

    assert argv[0] == GREP
    assert argv[1:4] == ["-F", "-q", "-e"]
    assert argv[4] == term
    assert argv[5:] == ["--", str(CATALOG)]
    assert len(argv) == 7
```

This is a **property test of argv structure**, not invoking the real executable on every random string. Keep in mind:

- Randomized tests need seeds/reproducibility and save **minimized failing inputs**.
- Cap case count/time in CI.
- For integration fuzzing, use fake executables or sandboxes so no dangerous side effects execute.
- If a language/runtime cannot represent certain characters on the OS, explicitly classify which inputs **are rejected** rather than forcing execution.
- Inputs valid for the builder are not necessarily business-valid; maintain a schema validation layer before fuzzing argument construction.

Some bugs only appear across **two consecutive parsers** (e.g., wrapper + executable). Fuzz each layer and test end-to-end boundaries, not only the code-constructed argv array.

## 25. Test Oracles: What to Verify to Avoid False Positives?

A test suite labeled "injection payloads" can lead to false conclusions if **expected behavior is undefined**.

| Observed signal | Enough to conclude safe? | Reason |
|---|---|---|
| HTTP `400` | No | Might be rejected after the command already ran |
| Non-zero process exit code | No | Unintended side effects may have occurred already |
| No unusual output printed | No | Tool could still read/write files or network |
| `shell=False` | Insufficient | Arguments/options, response files, and paths have their own grammars |
| Uses `--` | Insufficient | Not every tool supports it; other parsers remain |
| Regex allowlist present | Insufficient | Regex checks characters yet not permissions/features |
| Builder preserves argv | One layer PASS | Still need real parser, permissions, and side effects |
| Sandboxed integration test | Stronger evidence | Must cover edge cases and verify touched resources |
| Least OS privilege | Reduces impact | Does not fix input being parsed as an option |
| Valid output schema + valid exit | Necessary condition | Still requires authorization and path scoping |

Tests should contain both **negative assertions** (what must never happen) and **positive assertions** (valid functionality still works). Blocking every unusual input is poor design if business logic requires Unicode or names with quotes.

## 26. Comprehensive Boundary Test Matrix

| Group | Example input | Tested at which layer? | Expectation |
|---|---|---|---|
| Option prefix | `-n`, `--help` | Builder + sandboxed executable | Treated as data or rejected before spawn |
| End marker | `--` | Builder + parser | Does not switch modes outside contract |
| Response file | `@fixture.txt` | Supported CLI version | Cannot open unauthorized response file |
| Whitespace | `a b`, tab, newline | Runtime argv probe | Single value or rejected per schema |
| Quotes | `a'b`, `a"b` | Runtime argv probe | Creates no new commands/sources |
| Metacharacters | `;`, `\|`, `&`, `$` | Builder + process spy | No shell interpretation |
| Empty/null | `""`, null, missing | Input validation | Explicit policy, no dangerous fallback |
| NUL | `"\u0000"` | Validation before spawn | Rejected |
| Unicode | Vietnamese, emoji, combining | Encoding/OS matrix | Value preserved per contract |
| Path traversal | `../outside` | Path policy + sandbox | No out-of-scope access |
| Absolute/UNC path | File outside workspace | Authorization/path layer | Denied if unauthorized |
| URL/protocol | Unusual schemes, redirects | Network policy/integration | No out-of-scope network access |
| Length | `max-1`, `max`, `max+1` | Validation + quotas | Consistent boundary |
| Exit status | `0`, no-match, error | Adapter/integration | Classified properly |
| Timeout | Simulated hanging tool | Process lifecycle | Canceled/cleaned up, no infinite retries |
| Stdout/stderr | Huge output or control chars | Output/log layer | No memory overflow/leaks |
| Multi-tenant | Another tenant's resource ID | Authorization | Blocked before running tool |
| Stored value | Data from DB/queue | Job/consumer | Never rebuilds unsafe command string |
| Wrapper | Fixed script calling tool | Integration | Does not mask exits/errors or re-parse input |

When recording test results, record **OS, runtime, executable version, parser config, and call path**. A pass on Linux does not prove behavior for Windows batch scripts.

## 27. Testing Errors, Timeouts, and Postconditions

Even a right command builder can trigger operational failures or out-of-scope side effects. Tests should simulate:

1. **Missing executable:** spawn error, never disguised as "no data found".
2. **Permission denied:** permission error, never auto-retry under an admin account.
3. **Invalid exit code:** fail closed, do not proceed to dependent steps.
4. **Signal/kill:** interrupted process, never treated as success.
5. **Timeout:** cancel/clean up process per contract; if child processes exist, verify lifecycle.
6. **Schema-invalid output:** even on exit `0`, discard unusable result.
7. **Incomplete output file:** do not mark job successful merely because the process exited.
8. **Retry after timeout:** no duplicate side effects when operations are non-idempotent.
9. **Concurrent requests:** never overwrite another request's artifacts.
10. **Logs with unusual data:** escape/bound so JSON logs or HTML views are not corrupted.

For critical operations like export, backup, or deploy, add **postconditions**: artifact exists at an authorized path, size/format/checksum are right, commit/rename succeeded, and metadata is recorded consistently.

An exit code is a **process signal**, not a substitute for verifying final outcomes.

## 28. Authorization and Least Privilege in Tests

A process can receive completely valid arguments and exit `0`, yet operate on **a resource the caller is not permitted to access**. That is an authorization flaw, which may accompany argument injection.

Example API accepting `reportId`:

```text
User sends reportId
       |
       v
Service looks up metadata + checks owner/tenant
       |
       v
Server determines authorized path
       |
       v
Command builder builds argv
       |
       v
Low-privilege process reads/writes proper resource
```

Tests must confirm:

- Clients cannot specify the executable or working directory.
- Unauthorized resource IDs are **blocked before spawn**.
- Subprocess OS account has only necessary privileges.
- Executable has no write/delete rights outside task scope.
- Paths/URLs are server-selected, unalterable via input.
- Output files cannot overwrite another tenant's files.
- Audit records tie to actor/request without leaking secrets.

**Never treat exit `0` as proof of authorization.** Nor treat a path's existence as proof the user is allowed to access that path.

## 29. Second-Order Argument Injection and Background Jobs

Input stored validly today can become a dangerous argument when another job reuses it:

```text
Request saves label or filename
               |
               v
       Database / queue
               |
               v
         Scheduled job
               |
               v
  Converts label into command argument
               |
               v
        CLI parser processes
```

Common bugs:

- Job reads a previously stored filename and uses it as a path without checking ownership.
- Job concatenates a label into a shell command.
- Job uses stored data to pick subcommands/options.
- After an upgrade, a tool begins recognizing `@` prefixes or new options.
- Legacy records contain fields no longer matching the current schema.

Defense and testing:

1. Store **schema-validated data** and permitted operation enums, never raw command text.
2. Validate on write and **revalidate at time of use**, especially for old records.
3. Builders are server-controlled, never reading option/subcommand names from raw strings.
4. Pin versions/re-test when upgrading executables, as grammars can change.
5. Test jobs/queues with the same edge-case fixtures as HTTP endpoints.
6. Never keep a raw-shell fallback branch to "support legacy records".

Residing in a database **does not make data more trustworthy to a CLI parser**.

## 30. Case Study: Exporting a Report via a CLI Tool

### Context

A service provides report exporting. The API receives `reportId`, `format`, and `downloadName`; an internal tool builds the artifact.

The old version had code like:

```python
command = (
    "report-cli export " +
    report_id + " --format " +
    format_from_request + " --output " +
    download_name
)
subprocess.run(command, shell=True)
```

### Independent Flaws

1. Command concatenated through a shell.
2. `report_id` can be treated by the CLI as an option/subcommand if misplaced.
3. `format` can pick features outside the enum.
4. `download_name` is used as an output path, risking resource overwrites.
5. No report-owner authorization checks.
6. No output size limits, timeouts, or process privilege limits.
7. Exit `0` does not prove a properly formatted artifact.

### Improved Design

- API accepts only **typed `reportId`** and `format` from enum `pdf/csv`.
- Service checks report view/export permissions per tenant.
- Server generates an **artifact ID and output path** in a managed temp directory; never uses `downloadName` as a write path.
- Server maps `format` to fixed options in the CLI contract.
- If the tool has `--report-id`, the value is passed as one argument and the parser is tested with edge cases.
- Process runs under a low-privilege account, fixed working directory/environment, timeout, and quotas.
- Exit code, output format, and artifact are verified; result file is published via a controlled mechanism.
- `downloadName`, if used, becomes solely **display/Content-Disposition metadata** after context-appropriate filename/header handling, not a filesystem-control parameter.
- Logs record only command template ID, status, and request ID—never raw command strings holding secrets.

### Dedicated Test Matrix

| Request | Expectation |
|---|---|
| `format="pdf"` | Maps to defined PDF export |
| `format="unknown"` | Rejected before spawn |
| `reportId` of another tenant | Rejected per permissions |
| `downloadName="--help"` | Download name metadata does not steer CLI |
| `downloadName="../outside"` | Cannot alter output path |
| `downloadName` with Unicode/spaces | Header/download name handled per contract |
| CLI times out after creating temp file | Temp file is not published as complete |
| CLI returns `0` yet artifact is malformed | API reports processing error, does not return corrupt file |

**Key lesson:** a good argument-injection test layer reaches **command effects**, not merely checking argv strings.

## 31. Common Misconceptions

### "Already using `shell=False` means no more injection"

`shell=False` avoids many shell-interpretation risks, yet the executable can still parse options, response files, patterns, scripts, or paths. CLI grammar must be controlled.

### "Just insert `--` before input"

`--` helps when the executable supports it and it sits in the right position. It does not block response files, path traversal, URL schemes, or parsers outside the option layer.

### "Escaping quotes is enough"

No. Shell quoting does not address the executable's option parser. Conversely, to preserve a valid value containing quotes, pass separate argv rather than manually editing text.

### "Every string starting with `-` must be banned"

Not always right. If a literal search feature allows `--help` as content, pass it as a pattern via an appropriate API option. Validation should follow business rules, not unconditional blacklists.

### "Payload test returned nonzero means it was blocked"

No. The command may have already performed side effects before returning nonzero. Assert no out-of-scope actions occurred.

### "Exit 0 proves there is no argument injection"

No. An unintended option can execute and return 0. Tests must inspect executables/options and side effects.

### "One test on Linux suffices for Windows"

No. Quoting, batch wrappers, command-line parsing, paths, and filesystems differ; maintain matrices per supported OS.

### "Input already saved in DB is trusted"

No. Second-order argument injection occurs when jobs pull old data and pass it into a CLI parser at another time.

### "Regex allowing only letters and digits is always the answer"

Sometimes identifier policies match that, yet many use cases need spaces, Unicode, or other characters. Moreover, regexes do not solve file permissions, option parsers, or executable selection.

### "Unit testing the command builder is enough"

Builder tests are a good layer, yet you must test the real executable and permissions/side effects in a sandbox, especially when tools have custom grammars or change across versions.

## 32. Workflow for Integrating Argument Edge-Case Tests into CI

A practical workflow:

1. **Inventory** calls to `subprocess`, `spawn/execFile`, `ProcessBuilder`, shell scripts, worker jobs, and other wrappers.
2. **Document contracts** for each executable: version, fixed options, operand types, exit statuses, side effects, and permissions.
3. **Extract command builders** into pure functions and verify argv invariants with unit tests.
4. **Use fake executables** to check argv boundaries across supported OSes/runtimes.
5. **Run sandboxed integration tests** with real tools and fixtures free of sensitive data.
6. **Test malformed/unauthorized inputs** to confirm rejection before spawn.
7. **Fuzz/property-test** with special characters, Unicode, boundary lengths, and missing/null inputs.
8. **Test operational errors:** spawn failures, timeouts, signals, bad outputs, wrappers/pipelines, permissions.
9. **Test side effects:** out-of-scope files/network/tenants remain untouched.
10. **Review changes** when upgrading tools/runtimes or adding options; update test fixtures and policies.
11. **Monitor production** with status metrics and request IDs, without exposing public debug command strings.
12. **Save regression cases** from every fixed bug in the test suite to prevent recurrence.

Separate fast tests in pull requests from scheduled sandboxed integration tests if needed; **never** run stress fuzzing or commands capable of altering real data in production.

## 33. End-of-Lesson Review Checklist

- [ ] Does the feature truly need a CLI, or can a direct library API replace it?
- [ ] Are executables and subcommands picked from server-controlled constants/allowlists?
- [ ] Are `sh -c`, `cmd /c`, PowerShell command strings, or script texts never built from raw input?
- [ ] Is every input passed as a properly typed argument, never misaligned by `split`/interpolation?
- [ ] Was the executable's option grammar read; were `-` and `--`-prefixed inputs tested?
- [ ] Was the tool checked for `@` response files, configs/plugins/subcommands, or secondary parsers?
- [ ] If using `--`, were support and exact position verified for this specific tool?
- [ ] Are patterns/regexes/URLs/file paths handled per the **data semantics** required by the use case?
- [ ] Were whitespace, quotes, shell metacharacters, newlines, Unicode, empty strings, NUL, and boundary lengths tested?
- [ ] Were both POSIX and Windows tested if the product supports both?
- [ ] Are paths and resources authorized per tenant, symlinks, traversal, working directory, and output location?
- [ ] Is invalid input rejected **before spawning**, not merely after the executable errors?
- [ ] Are there builder unit tests, argv-probe tests, and sandboxed real-tool integration tests?
- [ ] Are there property-based tests and regression cases for parser ambiguity/new tool versions?
- [ ] Are timeouts, output size limits, quotas, and process-tree cleanup in place?
- [ ] Are exit statuses, output schemas, and postconditions verified independently of argv?
- [ ] Are raw stderr, command strings, secrets, or internal paths kept out of public HTTP responses/logs?
- [ ] Does the process run under a low-privilege OS account with minimal network/filesystem scope?
- [ ] Were permission errors, timeouts, signals, malformed outputs, and partial side effects tested?
- [ ] Do jobs/queues/stored configs also pass through builders and validation when used?
- [ ] Do tests confirm **no unauthorized side effects**, not just expected response statuses?

## 34. Connections to Other Injection Classes

**Testing argument edge cases** exemplifies thinking in terms of the **final parser** in the injection prevention module.

| Class | Interpreter or sink | Invariant to test |
|---|---|---|
| **Argument injection** | CLI option parser, subcommand, response file, path/URL handler | Data never turns into control choices or unauthorized side effects |
| **OS command injection** | Shell interpreter | Data never becomes shell syntax; separate executable/argv |
| **SQL injection** | SQL parser | Values are bound; dynamic identifiers from allowlist |
| **NoSQL injection** | Filter/update/aggregation DSL | No out-of-schema operators/trees accepted |
| **LDAP injection** | LDAP filter or DN parser | Values properly escaped/bound; fields/bases controlled |
| **XPath/XQuery injection** | XPath/XQuery expression evaluator | Variable binding or fixed expression structure |
| **Template injection** | Template engine | Trusted template source; data never becomes template code |
| **XSS** | HTML/DOM/JavaScript interpreter | Context-aware output encoding; no markup built from external text |
| **Prompt injection** | Agent/LLM and tool invocation | External content never becomes instructions; actions/schemas/authorization server-checked |

No single `sanitize(input)` function removes every risk. For CLIs, inspect the **option parser and target executable capabilities**; for SQL use parameterization; for HTML use output encoding; for agents restrict tool privileges and verify actions.

## 35. Key Takeaways

**Testing argument edge cases** is more than trying a few strings like `--help` or `;` and checking whether the program crashes. It is the process of verifying **fixed executables, intact argv boundaries, server-decided options/subcommands, properly authorized data/paths, and verified real postconditions**.

A strong test suite covers **option-leading characters, response files, empty/NUL strings, whitespace, Unicode, paths, URLs, process errors, timeouts, outputs, and multiple OSes**, combining builder unit tests, argv probes, property-based tests, and sandboxed integration tests. Most importantly, **`shell=False` and exit code `0` are only two local signals**: they do not replace understanding CLI grammar, enforcing permissions, and confirming no unintended side effects occurred.
