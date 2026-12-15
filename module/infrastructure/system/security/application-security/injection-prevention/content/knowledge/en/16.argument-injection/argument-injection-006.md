# Allowlist Argument Type — Constraining Allowed Argument Types Passed to Child Programs

> **Chapter:** Argument injection  
> **Lesson:** Allowlist argument type  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **shell command injection** from **argument/option injection**: avoiding the shell is insufficient if the target program itself interprets data as flags, subcommands, or scripts.
2. Define an **argument-type contract**: enums, booleans, integers, literal strings, resource IDs, approved paths, URLs, and complex structures.
3. Use **server-side allowlists and mappings** instead of accepting raw commands, raw argv, options, or command expressions from clients.
4. Understand the meaning and limits of `--`, `-e`, arguments starting with `-`, response files, and embedded languages within a single argument.
5. Write safe CLI builders in Python, Node.js, Java, and Go, combining absolute executables, separated argv, working directories, and least privilege.
6. Build unit tests, integration tests, and checklists protecting against type confusion, privilege bypass, unintended effects, and resource abuse.

## 1. What Is Argument Injection?

When an application needs to invoke another program, it provides an **executable path** and a list of **command-line arguments** (often represented as `argv`). In UNIX-style programs, for example:

```text
Executable: /usr/bin/grep
argv:
  -F
  -m
  20
  -e
  timeout
  --
  /srv/reports/daily.log
```

Different elements carry different meanings:

- `-F`: selects fixed-string matching per GNU grep semantics.
- `-m` and `20`: sets the limit on matching lines.
- `-e` and `timeout`: specifies a search pattern.
- `--`: terminates the option section per tool-supported rules.
- `/srv/reports/daily.log`: file to be read.

**Argument injection** occurs when untrusted data is placed into argv in a way that causes the child program's parser to interpret it as an **unintended directive**: an option, mode, filename, config, output path, subcommand, script, or other control expression.

Key point: the problem can still exist when the application **does not use a shell**. For example:

```python
# shell=False yet option is chosen by the client.
subprocess.run(
    ["/usr/bin/some-tool", request_json["option"]],
    shell=False,
)
```

`shell=False` avoids how a shell parses a command string along one syntax layer; it does not disable **`some-tool`'s argument parser**.

### Comparing Three Types of Interpreters

| Interpreter | What input can become | Primary control |
| --- | --- | --- |
| Shell | Programs, pipelines, redirects, substitutions | Avoid shell when unneeded; use structured argv |
| CLI parser | Options, flags, subcommands, config paths, argument modes | Map values by **allowed argument type** |
| Parser inside an option | Regex, script, template, expression, URL, config | Dedicated API or validation/binding matching tool semantics |

To protect the entire flow, you must know **how the child program actually interprets each argument**.

## 2. Core Rule: Users Choose Business Intent, Server Chooses Syntax

Instead of letting requests contain raw argv:

```json
{
  "command": "/usr/bin/tool",
  "args": ["--input", "x", "--output", "y"],
  "cwd": "/tmp/custom"
}
```

User-facing APIs should normally accept typed intent:

```json
{
  "report": "daily",
  "needle": "timeout",
  "caseSensitive": false,
  "maxLines": 20
}
```

The server itself decides the executable, subcommands, options, and input/output paths.

```mermaid
flowchart TD
    A[Request: enum / bool / integer / text] --> B[Schema validation]
    B --> C[Authorization]
    C --> D[Map each type to data or constants]
    D --> E[argv: fixed executable + fixed flags + values]
    E --> F[Child process with privileges and limits]
    G[Request: raw command / flags / cwd] --> H[Reject out of contract]
```

A key `report=daily` is only allowed to select the daily report; it must never become an arbitrary filename or CLI flag. A value `needle=--help` **can still be valid text** if placed in the right data slot and the target program allows distinguishing data from options.

**Allowlist argument type** means constraining both the **data type** and **its role in the exact argv position**, not just restricting characters in a string.

## 3. Design the Argument Contract Before Writing Code

| Type | Allowed input | How to build argv | Risks to avoid |
| --- | --- | --- | --- |
| Enum | `mode=literal` | Map to fixed flag `-F` | Input becoming raw `--eval` or `--config` |
| Boolean | `caseSensitive=false` | Decide whether to add flag `-i` | String `"false"` coerced to true |
| Integer | `maxLines=20` | Check 1–20, serialize `"20"` | Negative/huge values, strings containing options |
| Resource ID | `report=daily` | Map to authorized file | Path traversal, cross-tenant file |
| Literal text | `needle=error` | Pass as a value, per CLI parser | Regex/script/option if in wrong position |
| URL/target | `destination=partnerA` | Map to approved endpoint | SSRF, redirects, credential leaks |
| Sort/field | `sort=created` | Map to server-managed constant | Accepting raw expressions/fields |
| Output format | `format=pdf` | Map to fixed option | Client choosing raw output path |
| Config/script | `profile=standard` | Select deployed config or script | Arbitrary `@file`, `--plugin`, `--script` |

If an argument can be a **script or DSL**, never treat it as a "harmless string" merely because it has JSON type string. Examine the **grammar the target tool applies to that string content**.

## 4. Anti-Pattern: Handing the Argument Array Straight to the Client

```python
# UNSAFE for an endpoint intended solely to export reports.
def execute_request(payload):
    args = payload["args"]
    return subprocess.run(
        ["/usr/local/bin/report-tool", *args],
        shell=False,
    )
```

In this design, the client gets to decide which options `report-tool` receives. Even without `;` or `&&`, a valid program flag can still:

- Change the operation type from read to modify/delete.
- Select a different config, template, plugin, or script.
- Read files from an unauthorized location.
- Overwrite output onto an unexpected path.
- Send data to another host.
- Alter CPU, memory, or process consumption.
- Choose subcommands the API is not permitted to expose.

This is not fixed by stripping a few characters from `args`; you must **narrow the API's selection authority** down to the exact business features required.

## 5. Enums and Flags: Generate Only Approved Constants

Enums clearly express discrete choices:

```python
MODE_FLAGS = {
    "literal": ["-F"],
    "lineNumber": ["-F", "-n"],
}

mode = payload.get("mode", "literal")
if not isinstance(mode, str) or mode not in MODE_FLAGS:
    raise ValueError("Unsupported mode")

flags = MODE_FLAGS[mode]
argv = ["/usr/bin/grep", *flags]
```

The client sends `lineNumber`; the backend itself appends `-n`. A string like `--color=always` cannot become a new option because it is not a mapped key.

### Do Not Accept Client-Defined Maps

```python
# Still unsafe if the client supplies values in the map.
mapping = payload["allowedFlags"]
flags = mapping[payload["mode"]]
```

An allowlist is meaningful only when **values that can become syntax** are managed by reviewed code/config with trusted write permissions. A map taken straight from a request creates no security boundary.

### Actions with Different Privileges Should Have Separate Builders

If a tool has `export` and `delete` subcommands, do not expose a free-form `operation` parameter on the same user endpoint. Create separate actions with their own authorization, builders, and tests when business logic truly requires them.

## 6. Booleans: Enforce Exact Type Before Toggling Flags

An API accepts a true boolean:

```json
{"caseSensitive": false}
```

Never allow strings `"false"`, `"0"`, or objects to coerce into booleans via truthiness.

```python
case_sensitive = payload.get("caseSensitive", True)
if type(case_sensitive) is not bool:
    raise ValueError("caseSensitive must be a boolean")

argv = ["/usr/bin/grep", "-F"]
if not case_sensitive:
    argv.append("-i")  # Fixed flag.
```

In Python, `bool` is a subclass of `int`, so if a field truly needs an integer, checking `type(value) is int` avoids accidentally treating `True` as 1.

Only add or omit **predefined flags**. Never take a "boolean value" and use it as an option name or command-string fragment.

## 7. Integers: Parse, Bound, and Re-Serialize

Tools commonly accept line counts, batch sizes, thread counts, timeouts, quality, or priority. When accepting a number from JSON:

```python
def parse_max_lines(value: object) -> int:
    if type(value) is not int or not (1 <= value <= 20):
        raise ValueError("maxLines must be an integer from 1 to 20")
    return value

max_lines = parse_max_lines(payload.get("maxLines", 20))
argv.extend(["-m", str(max_lines)])
```

This ensures the numeric value is produced from a **validated integer**, not a raw string like `"20 --config=other"`.

### Negative Numbers and Leading Dashes

A negative value may be valid in some programs, yet an argument starting with `-` risks being parsed as an option. If business logic requires negative numbers:

1. Parse into a properly typed number.
2. Check range and units.
3. Use the option/value representation **permitted by tool documentation**.
4. Test against the real tool version.

Do not mechanically block leading dashes for every data type; a username or literal search string may be valid even when starting with `-`. The **option vs. value** role must be determined by the builder.

### Make Units Explicit

`timeoutSeconds`, `maxRows`, and `qualityPercent` have clearer semantics than a generic `value` field. Never let callers send unit strings like `"2G"`, `"15ms"`, or `"20%"` if the tool's parser has suffix syntax not covered by the contract.

## 8. Literal Text: One Argument Can Still Be a Language

A `needle` argument in `grep` can be a regex or literal depending on flags. An `expression` argument in another tool can be a script or template.

To provide "literal string search", use fixed mode:

```python
needle = payload["needle"]
if not isinstance(needle, str) or not (1 <= len(needle) <= 80):
    raise ValueError("Invalid needle")

if any(c in needle for c in ("\r", "\n", "\x00")):
    raise ValueError("needle must be a single-line string")

argv += ["-F", "-e", needle]
```

In GNU grep, `-F` selects fixed-string matching; `-e` marks the next argument as the pattern, allowing strings like `--help` or `-n` to be handled in the data position.

**Why reject newlines?** In `grep`, a newline inside a pattern can separate multiple patterns. If the contract allows only a single-line string, this must be checked. That is **validation per `grep`'s semantics**, not a universal rule banning newlines across all CLIs.

If the application genuinely needs user-written regexes, design a dedicated feature: constrain grammar, pattern size, viewable data, CPU cost, and timeout. `shell=False` does not automatically make a malicious regex harmless.

## 9. Resource IDs and File Paths: Map Instead of Accepting Raw Filenames

Users usually only need to pick a report by a **business key**:

```python
from pathlib import Path

REPORT_PATHS = {
    "daily": Path("/srv/app/reports/daily.log"),
    "weekly": Path("/srv/app/reports/weekly.log"),
}

def select_report(report_key: object, principal) -> Path:
    if not isinstance(report_key, str):
        raise ValueError("report must be a string")
    path = REPORT_PATHS.get(report_key)
    if path is None:
        raise ValueError("Invalid report type")
    if not principal.can_read_report(report_key):
        raise PermissionError("Not authorized to view report")
    return path
```

Compared to accepting raw paths, this mapping:

- Blocks `../../private` values and out-of-scope absolute paths.
- Prevents accidentally putting a dash-prefixed filename into an option position.
- Preserves the ability to change filesystem layout without changing the API.
- Creates a clear point to enforce **per-resource authorization**.

**Limitation:** a mapped path can still be a symlink modified by someone with write access. Directory ownership, permissions, mount policies, symlinks, and **time-of-check/time-of-use** races must be protected separately. A fixed CWD is not a filesystem sandbox.

## 10. The `--` Marker and Distinguishing Options from Data

Many POSIX/GNU tools accept `--` to end the option list:

```text
grep -F -e "--status" -- /srv/app/reports/daily.log
```

In the illustrative command:

- `--status` after `-e` is the **pattern**.
- `--` prevents subsequent arguments from being treated by `grep` as options.
- The file path is chosen by the server, never taken directly from requests.

However, **`--` is not a universal anti-injection mechanism**:

1. Not every CLI supports `--`.
2. Subcommands may have separate option parsers.
3. Many tools still interpret positional arguments as paths, URLs, scripts, expressions, or configurations.
4. An argument like `@params.txt` can be a **response file** in some tools.
5. Option and operand ordering can alter behavior across tools.

If you do not know precisely where the target CLI supports `--`, never assume a casually placed `--` protects every argument.

## 11. Response Files, Configs, Plugins, and Embedded Expressions

Some programs interpret an `@file` argument as a request to read an extra **response file** containing additional options. Others have flags like `--config`, `--plugin`, `--script`, `--template`, or `--output`.

When untrusted input controls those arguments, the program may:

- Read a configuration file replaceable by a user.
- Load plugins/scripts from unapproved locations.
- Change output paths or overwrite files.
- Enable resource-intensive modes.
- Use a different proxy, credential file, or network endpoint.
- Pass data to a second interpreter.

Do not let clients send raw paths to configs or scripts if the feature only needs selecting `profile=standard`. Map profiles to **fixed deployment-managed configs**.

**Not every program supports `@file`**, and identically named options can mean different things. Defense must rest on **documentation and testing of the exact executable**, not generalized blacklists.

## 12. Executable, CWD, and Environment Must Also Belong to the Server

Even when arguments are controlled, a command can still launch the wrong program or read a different file if the execution context is untrusted.

| Component | Control |
| --- | --- |
| Executable | Absolute path to deployed binary protected from write access |
| CWD | Server-selected directory, absolute or controlled allocated job directory |
| PATH | Never resolve binaries from client-determined paths |
| HOME/config | Control where the tool looks for configs and plugins |
| Temp dir | Isolated directory with proper permissions and cleanup |
| OS user/token | Least read/write privileges |
| Output | Byte limits, stderr/exit-code handling, no sensitive info disclosure |
| Time/resources | Timeouts, CPU/RAM quotas, process/concurrency limits |

Never use `os.chdir` in a multi-request web server to "temporarily set CWD": changing CWD of the **entire process** causes races across requests. Pass `cwd` **per child process** through the process-creation API.

Note that a tool may automatically open config files relative to CWD, HOME, or plugin paths; fixing the executable does not mean fixing **every source controlling behavior**.

## 13. Python: Complete Builder with Type Allowlisting

Illustrative example for literal string searching in reports. Assumes deployment on a GNU grep-compatible environment.

```python
from pathlib import Path
import subprocess

GREP = "/usr/bin/grep"
REPORTS = {
    "daily": Path("/srv/app/reports/daily.log"),
    "weekly": Path("/srv/app/reports/weekly.log"),
}

def build_search_argv(payload: object, principal) -> list[str]:
    expected = {"report", "needle", "caseSensitive", "maxLines"}
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("Body does not match schema")

    report = payload["report"]
    needle = payload["needle"]
    case_sensitive = payload["caseSensitive"]
    max_lines = payload["maxLines"]

    if not isinstance(report, str) or report not in REPORTS:
        raise ValueError("Invalid report")
    if not isinstance(needle, str) or not (1 <= len(needle) <= 80):
        raise ValueError("Invalid search term")
    if any(c in needle for c in ("\r", "\n", "\x00")):
        raise ValueError("Search term must be on a single line")
    if type(case_sensitive) is not bool:
        raise ValueError("caseSensitive must be a boolean")
    if type(max_lines) is not int or not (1 <= max_lines <= 20):
        raise ValueError("maxLines must be from 1 to 20")

    if not principal.can_read_report(report):
        raise PermissionError("Not authorized to view report")

    args = [GREP, "-F", "-m", str(max_lines)]
    if not case_sensitive:
        args.append("-i")
    args.extend(["-e", needle, "--", str(REPORTS[report])])
    return args

def search_report(payload: object, principal) -> list[str]:
    argv = build_search_argv(payload, principal)

    result = subprocess.run(
        argv,
        shell=False,
        cwd="/srv/app/reports",
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=3,
        check=False,
    )

    if result.returncode == 1:
        return []  # GNU grep: no matching lines.
    if result.returncode != 0:
        raise RuntimeError("Unable to process report")

    return result.stdout.splitlines()
```

**Testably invariant properties:**

- No `command`, `flags`, `cwd`, `env`, or raw argv in the API contract.
- `report` is an enum and checked for authorization before spawning.
- `needle` is a single-line literal string; `-F` and `-e` are server-chosen.
- `caseSensitive` only decides adding `-i`; `maxLines` is an integer 1–20.
- File path, executable, CWD, and environment are not request-decided.
- `shell=False` prevents a shell from directly interpreting the entire argv.

**Important limitation:** `-m 20` limits the **number of matching lines**, not **output byte size**; a single line can be huge. `capture_output=True` gathers output into RAM. Production needs file/line size limits or stream/pipe readers with a **byte cap** and cleanup on timeout. Filesystem permissions must also be protected so symlinks cannot swap files after path resolution.

If the feature is simply reading files and searching literally, consider using the language's file/string APIs instead of an external process: **eliminating the CLI interpreter is usually safer than trying to guard an unnecessary surface**.

## 14. Node.js: `spawn` with `Map`, Booleans, and Literal Strings

```javascript
import { spawn } from "node:child_process";

const REPORTS = new Map([
  ["daily", "/srv/app/reports/daily.log"],
  ["weekly", "/srv/app/reports/weekly.log"]
]);

function buildArgs(input, principal) {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Invalid body type");
  }

  const keys = Object.keys(input).sort().join(",");
  if (keys !== "caseSensitive,maxLines,needle,report") {
    throw new Error("Body does not match schema");
  }

  if (
    typeof input.report !== "string" ||
    !REPORTS.has(input.report) ||
    typeof input.needle !== "string" ||
    input.needle.length < 1 ||
    input.needle.length > 80 ||
    /[\r\n\u0000]/.test(input.needle) ||
    typeof input.caseSensitive !== "boolean" ||
    !Number.isInteger(input.maxLines) ||
    input.maxLines < 1 ||
    input.maxLines > 20
  ) {
    throw new Error("Invalid input");
  }

  if (!principal.canReadReport(input.report)) {
    throw new Error("Unauthorized");
  }

  const args = ["-F", "-m", String(input.maxLines)];
  if (!input.caseSensitive) args.push("-i");
  args.push("-e", input.needle, "--", REPORTS.get(input.report));
  return args;
}

function spawnSearch(input, principal) {
  return spawn("/usr/bin/grep", buildArgs(input, principal), {
    cwd: "/srv/app/reports",
    shell: false,
    env: { PATH: "/usr/bin:/bin", LANG: "C" },
    stdio: ["ignore", "pipe", "pipe"],
    timeout: 3000
  });
}
```

`Map` restricts report choices to explicit keys, avoiding many surprises when doing plain-object lookups with untrusted keys.

This snippet focuses on **building argv**, and does not include `error`/`close` handlers, grep exit-code classification, total stdout/stderr byte limits, or killing the child/process tree on timeout. Those must be added before production use.

## 15. Java: Typed DTOs and `ProcessBuilder`

Instead of letting clients send `List<String> args`, parse requests into a DTO:

```java
public record SearchRequest(
    String report,
    String needle,
    Boolean caseSensitive,
    Integer maxLines
) {}
```

Builder:

```java
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class SearchCommand {
    private static final Map<String, String> REPORTS = Map.of(
        "daily", "/srv/app/reports/daily.log",
        "weekly", "/srv/app/reports/weekly.log"
    );

    public static ProcessBuilder build(
            SearchRequest req, ReportPermissions permissions) {
        if (req == null || req.report() == null ||
                req.needle() == null || req.caseSensitive() == null ||
                req.maxLines() == null) {
            throw new IllegalArgumentException("Missing input");
        }

        String path = REPORTS.get(req.report());
        String needle = req.needle();

        if (path == null ||
                needle.isEmpty() || needle.length() > 80 ||
                needle.indexOf('\r') >= 0 ||
                needle.indexOf('\n') >= 0 ||
                needle.indexOf('\0') >= 0 ||
                req.maxLines() < 1 || req.maxLines() > 20) {
            throw new IllegalArgumentException("Invalid input");
        }

        if (!permissions.canRead(req.report())) {
            throw new SecurityException("Unauthorized");
        }

        List<String> args = new ArrayList<>();
        args.add("/usr/bin/grep");
        args.add("-F");
        args.add("-m");
        args.add(Integer.toString(req.maxLines()));
        if (!req.caseSensitive()) args.add("-i");
        args.add("-e");
        args.add(needle);
        args.add("--");
        args.add(path);

        ProcessBuilder pb = new ProcessBuilder(args);
        pb.directory(new File("/srv/app/reports"));
        return pb;
    }
}
```

`ReportPermissions` is an illustrative interface that must be implemented by the application. The code only constructs `ProcessBuilder`; the execution layer must manage timeouts, environment, output streams, exit status, and cleanup.

**Do not use** `new ProcessBuilder("sh", "-c", rawCommandWithInput)` in a feature that only needs string searching or report exporting. Nor should you mistakenly assume `ProcessBuilder` blocks option injection on its own: safety rests on the **builder contract and target tool's parser**.

## 16. Go: Typed Structs and `exec.CommandContext`

```go
package reportsearch

import (
    "context"
    "errors"
    "os/exec"
    "strconv"
    "strings"
    "time"
)

type Request struct {
    Report        string
    Needle        string
    CaseSensitive bool
    MaxLines      int
}

func BuildArgs(req Request) ([]string, error) {
    files := map[string]string{
        "daily":  "/srv/app/reports/daily.log",
        "weekly": "/srv/app/reports/weekly.log",
    }

    filename, ok := files[req.Report]
    if !ok || len(req.Needle) < 1 || len(req.Needle) > 80 ||
        strings.ContainsAny(req.Needle, "\r\n\x00") ||
        req.MaxLines < 1 || req.MaxLines > 20 {
        return nil, errors.New("invalid input")
    }

    // Authorization must be verified in the calling layer before running.
    args := []string{"-F", "-m", strconv.Itoa(req.MaxLines)}
    if !req.CaseSensitive {
        args = append(args, "-i")
    }
    args = append(args, "-e", req.Needle, "--", filename)
    return args, nil
}

func RunSearch(ctx context.Context, req Request) ([]byte, error) {
    args, err := BuildArgs(req)
    if err != nil {
        return nil, err
    }

    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(ctx, "/usr/bin/grep", args...)
    cmd.Dir = "/srv/app/reports"
    cmd.Env = []string{"PATH=/usr/bin:/bin", "LANG=C"}
    return cmd.Output()
}
```

This is illustrative code focused on building argv; a real application must treat grep exit code 1 as "no matches", apply a byte cap instead of unbounded output buffering, and check principal permissions. `exec.CommandContext` does not invoke a shell to interpret requests, yet the tool still applies its option rules.

## 17. URLs and Network Targets: One Argument Can Still Cause SSRF

A data-fetching tool may take a URL in argv. If the client controls the URL freely, the tool can reach unauthorized hosts, protocols, redirects, or resources, even though the URL sits in **one** argument.

Preferred:

```text
destinationKey=partnerA
        ↓
server maps to approved HTTPS URL/host
        ↓
tool is invoked with that destination
```

If business logic allows entering URLs, validate through a URL parser and egress policy: scheme, host, port, DNS/address resolution, redirects, internal networks, timeouts, response size, and credential handling. Regexes like `startsWith("https://")` are insufficient as an SSRF policy.

These are two distinct layers: **allowlist argument type** constrains CLI syntax; **SSRF defense** constrains **where a URL argument is allowed to reach**.

## 18. Arguments of Type Script, Regex, Query, or Template

A program may offer:

```text
tool --expression EXPR
tool --script SCRIPT
tool --template TEMPLATE
```

Values `EXPR`, `SCRIPT`, or `TEMPLATE` may be interpreted by a **second interpreter**. A single argv element cannot split into new shell tokens, yet it can still be **a complete program** in the tool's grammar.

Controls:

1. Do not expose raw expression/script features if business logic only needs a fixed action.
2. Select queries, templates, or scripts from a **server-managed allowlist**.
3. If parameters are needed inside expressions, use the engine's variable-binding API or typed builder.
4. Restrict file/network permissions, accessible data, CPU/memory/time, and side effects.
5. For features truly allowing code execution, design dedicated sandboxing and authorization.

Do not take grep's `-e` and assume `-e` on another program also means "literal pattern". **Identical flag names do not guarantee identical semantics.**

## 19. File Paths, Symlinks, and Limits of Working Directories

Even a mapped file path needs protection:

- Can the directory containing the file be modified by other users?
- Could a symlink point outside the permitted data region?
- Is there a race between `resolve()` validation and when the tool opens the file?
- Does the tool automatically load configs/plugins from CWD or HOME?
- Does the OS account hold read permissions for more sensitive data than required?
- Can an output file be overwritten by another job or tenant?

A fixed `cwd` only defines the **base for relative paths**. It does not block absolute paths or `..` if the tool has permissions and allows them. Nor is it a filesystem sandbox.

For sensitive files, issue **resource IDs**, verify permissions beforehand, protect directories and process identity; consider filesystem isolation or descriptor-relative opening APIs if the threat model demands strong symlink protection. A single `Path.resolve()` does not guarantee the file won't be swapped between check and use.

## 20. Unit Tests: Verifying Server-Constructed argv

Assuming `build_search_argv` from section 13 is defined:

```python
import pytest

class AllowedPrincipal:
    def can_read_report(self, report):
        return report in {"daily", "weekly"}

class DeniedPrincipal:
    def can_read_report(self, report):
        return False

def valid_input(**changes):
    payload = {
        "report": "daily",
        "needle": "hello",
        "caseSensitive": True,
        "maxLines": 20,
    }
    payload.update(changes)
    return payload

def test_argv_has_fixed_structure():
    argv = build_search_argv(
        valid_input(needle="--help", caseSensitive=False, maxLines=3),
        AllowedPrincipal(),
    )
    assert argv[:4] == ["/usr/bin/grep", "-F", "-m", "3"]
    assert "-i" in argv
    assert argv[-4:] == [
        "-e", "--help", "--", "/srv/app/reports/daily.log"
    ]

@pytest.mark.parametrize("bad", [
    "a\nb",
    "a\rb",
    "a\x00b",
    "",
    "x" * 81,
    {"$ne": None},
])
def test_invalid_needle_rejected(bad):
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(needle=bad),
            AllowedPrincipal(),
        )

def test_report_must_be_allowlisted():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(report="../../private"),
            AllowedPrincipal(),
        )

def test_boolean_type_is_strict():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(caseSensitive="false"),
            AllowedPrincipal(),
        )

def test_integer_range_is_strict():
    with pytest.raises(ValueError):
        build_search_argv(
            valid_input(maxLines=999999),
            AllowedPrincipal(),
        )

def test_no_command_for_unauthorized_resource():
    with pytest.raises(PermissionError):
        build_search_argv(valid_input(), DeniedPrincipal())
```

These tests verify the **builder contract**; they do not by themselves prove GNU grep actually interprets options as expected or that files cannot be swapped. Integration tests with the real tool and authorized filesystem are required.

## 21. Integration Tests: Observing Target Program Behavior

A test running on a production-compatible environment should verify:

1. Exact executable version and deployed path.
2. `--`, `-e`, `-m`, `-F`, and `-i` are supported by the tool with expected meanings.
3. Patterns starting with `-` or containing spaces remain literal data.
4. Newlines/NUL are rejected before spawn; Unicode inputs are handled per designed encoding.
5. Only approved files are read; cross-tenant files cannot be selected.
6. Symlinks or writable directories cannot make the tool open out-of-policy resources.
7. No client-chosen configs, response files, or plugins.
8. Exit code 1 ("no match" in GNU grep) is distinguished from real tool errors.
9. Process timeouts, huge outputs, and spawn failures do not hang the system.
10. Responses/logs do not expose raw argv containing sensitive data or internal stderr.

**Do not treat a mock of `subprocess.run` as final proof.** Mocks test the application-layer contract, whereas integration tests verify the **real CLI parser** and filesystem permission boundaries.

### Recommended Input Matrix

| Input | Expected result |
| --- | --- |
| `report=daily` | Picks right file and checks permissions |
| `report=../secret` | Rejected before spawn |
| `needle=--help` | Does not trigger help; used as pattern |
| `needle=-n` | Does not create an extra option |
| `needle=a;b` | Does not create a new shell command |
| `needle=a\|b` | Does not create a pipeline |
| `needle=a b` | Does not split into multiple argv elements |
| `needle` with newline | Rejected per single-line contract |
| `needle` with NUL | Rejected |
| `caseSensitive="false"` | Rejected for wrong type |
| `maxLines=-1` | Rejected |
| `maxLines="20 --flag"` | Rejected for wrong type |
| Raw `args` in request | Rejected as disallowed by schema |
| File with external symlink | Does not read out-of-scope file |
| Client-sent CWD/ENV | Unused; rejected by strict schema |
| Concurrent jobs | No mixing of paths, outputs, or cross-tenant data |
| Tool produces huge stderr | Byte cap and error boundary enforced |
| Missing executable | System error classified safely |

## 22. Second-Order Injection: argv from Stored Data

Data may be accepted and saved in a database/queue before a worker reuses it:

```text
HTTP receives saved report settings
           ↓
Database stores JSON
           ↓
Background worker loads settings
           ↓
Concatenates settings fields into raw arguments
           ↓
CLI receives out-of-contract options
```

The vulnerability happens upon **later reuse** (second-order injection), not necessarily when the data was saved.

Requirements:

- Store enums, booleans, integers, and resource IDs; **never store raw command lines** for normal tasks.
- The worker must revalidate schema, tenant permissions, and bounds before building argv.
- Job schema versions need clear migrations or version handling.
- Never trust content from files, webhooks, AI tools, or databases merely because another system produced it.
- Write regression tests for the flow **create job → store → worker executes → download output → cleanup**.

A guide document or email containing `--config=...` remains merely **content**, never a request permitted to alter CLI structure when an AI tool or worker consumes that data.

## 23. Error Handling, Logging, and Resource Controls

Child tools can output **stderr containing absolute paths, configs, tokens, commands, queries, stack traces, or user data**. Never return raw stderr to clients.

```json
{
  "error": {
    "code": "REPORT_PROCESSING_FAILED",
    "message": "Unable to process report.",
    "requestId": "req-32c4"
  }
}
```

In logs, prefer event codes, actions, request/job IDs, exit categories, and metrics. Do not log full argv by default: arguments can contain private info, access tokens, or internal paths. Observability requires redaction, access controls, and retention policies.

Resource controls include:

- Timeouts and OS-appropriate process/process-tree termination.
- Stdout/stderr byte caps; not only line-count limits.
- CPU/RAM/disk quotas, child process caps, and concurrent request limits.
- Dedicated CWD/job directories with strict permissions, validated output files, and cleanup.
- Minimal network egress if the tool does not need network calls.
- Reduced OS privileges and keeping config/script files out of user-writable locations.

**Short runtime does not prove logical safety**: an unintended option can succeed very quickly and modify/write improper data.

## 24. Comprehensive Scenario: Multi-Tenant Report Conversion System

A service lets users export reports in PDF or CSV format.

### Public Contract

```json
{
  "reportId": "report-481",
  "format": "pdf",
  "includeSummary": true
}
```

### Safe Workflow

1. Authenticate principal, validate `reportId`, and check tenant read permissions.
2. `format` is enum `pdf` or `csv`; `includeSummary` is a boolean.
3. Backend looks up metadata and fetches source from storage **per permissions**, never taking raw paths.
4. Server creates a controlled per-job working directory.
5. Conversion executable is taken from a deployed list via absolute path.
6. Map `format` and `includeSummary` to fixed tool-supported options.
7. Supply server-generated input and output paths, passing separate argv without a shell.
8. Restrict OS identity, file permissions, timeout, network, memory, and output size.
9. Verify the output file, never return raw stderr, and clean up job data afterward.
10. Regression-test out-of-enum inputs, raw flags, cross-tenant files, symlinks, and concurrent jobs.

```mermaid
flowchart LR
    A[Client: reportId / format / bool] --> B[Schema + Authorization]
    B --> C[Map argument types]
    C --> D[Fixed executable + argv]
    D --> E[Job directory + limited identity]
    E --> F[Validate output + cleanup]
    F --> G[Return authorized result]
```

If an AI assistant invokes the report export tool, the tool schema should accept **`reportId`, `format`, and `includeSummary`**, not `command`, `cwd`, `env`, or raw `args`. Tool code must verify permissions before executing; user text or external documents must never pick privileged options.

## 25. Misconceptions to Avoid

| Misconception | More accurate truth |
| --- | --- |
| "`shell=False` blocks all injection." | The target program still parses argv and its own languages. |
| "A single argv element cannot be dangerous." | It can be an option, script, URL, config path, or response file. |
| "Blocking `;`, `\|`, and `&&` is enough." | Mostly addresses shell syntax, does not replace CLI policy. |
| "Banning all strings starting with `-` is safe." | Can break valid data and misses other syntax like `@file`. |
| "`--` ends options everywhere." | Depends on the tool, position, and subcommand. |
| "`-e` means the same thing in every tool." | Each program defines its own options. |
| "Mapping options is enough even if clients pick file paths." | Path traversal, symlinks, and authorization remain. |
| "CWD is a filesystem sandbox." | CWD is only the base for relative paths, does not block `..` or absolute paths. |
| "Parsing an integer is enough, no bounds needed." | Valid yet huge numbers can cause load or alter behavior. |
| "Saving commands in a database and reusing them is trustworthy." | Second-order injection still occurs when workers execute them. |
| "The tool didn't error so there's no problem." | An unauthorized option can succeed cleanly. |
| "Shell escaping protects regex/scripts in arguments." | Each parser has its own grammar and privileges. |
| "Timeout is the only resource limit needed." | Also need output bytes, memory, disk, process tree, and concurrency limits. |

## 26. Pre-Deployment Review Checklist

- [ ] Can a library API eliminate the need for an external process?
- [ ] Does the API accept only **typed business intent**, never raw command/argv/flags?
- [ ] Does every parameter have an explicit type: enum, boolean, integer, ID, literal text, URL?
- [ ] Are choices mapped to **server-controlled fixed options and subcommands**?
- [ ] Are integers parsed, bounded, and serialized from typed values?
- [ ] Is literal text validated against the tool's language, not just shell characters?
- [ ] Were exact meanings of `-e`, `--`, `@file`, and positional args verified on the real tool?
- [ ] Is the executable invoked by absolute path and non-replaceable by users?
- [ ] Is the shell avoided when unneeded, with arguments passed as separate argv elements?
- [ ] Do resource IDs/files/URLs have allowlists, authorization, and path/network destination bounds?
- [ ] Are CWD, environment, and config/plugin directories server-controlled?
- [ ] Are symlinks, TOCTOU, OS privileges, and per-tenant file isolation addressed?
- [ ] Are timeouts, byte caps, quotas, cleanup, and safe error handling in place?
- [ ] Do builder tests assert invalid inputs are rejected **before spawn**?
- [ ] Do integration tests use a production-compatible executable version and OS?
- [ ] Do saved configs, queue jobs, and AI tools revalidate before execution?
- [ ] Do logs/telemetry avoid exposing argv, stderr, and secrets?

## 27. Key Takeaways

**Allowlist argument type** is the practice of letting untrusted data become only **values of an allowed type**, never creating extra **options, subcommands, file paths, scripts, or execution behaviors**. Replace raw argv with an API contract of **enums, booleans, integers, resource IDs, and bounded text**; the server maps these choices to server-owned argv.

Combine **absolute executables**, **non-shell argv**, **access permissions**, **trusted working directories and environments**, **resource limits**, and **testing against the target tool's real parser**. `--`, `-e`, and escaping techniques only carry meaning under **a program's specific grammar**.

**Most important invariant:** Clients may request an **allowed business function**, yet must never decide the **control syntax of a child program or its privilege scope**.
