# Reject Leading Dash: Rejecting Arguments Starting with a Dash to Limit Argument Injection

## 1. Problem: A Filename Can Be Interpreted as a Command Option

In command-line tools (CLIs), an ASCII dash `-` at the **start of an argument** typically marks an **option/flag**, such as `-v`, `-o`, or `--help`. When an application forwards external data as CLI arguments, a value meant to be a **filename**, **search string**, or **identifier** can be interpreted by the target program as a **behavior-altering directive**.

**Argument injection**—or more specifically in this scenario, **option injection**—occurs when untrusted input enters a program's argument interface in a way that alters parameter structure or semantics without the application's permission.

For example, an application needs to inspect the contents of a server-selected file:

~~~text
Application intent:
  file-tool FILE

Valid value:
  report.txt

Values to watch out for:
  -v
  --help
  -o
~~~

If `FILE` is forwarded straight from the client, the program may treat values with a leading `-` as **control options** rather than filenames. Exact behavior depends on the **CLI's own argv parser**: some programs accept them as flags; some require a value for the flag; some treat them as files; some reject them.

**Reject leading dash** means **rejecting a value intended as a pure data argument if its first character is an ASCII dash `-`**, when the business contract does not need such values. For example: a service requires uploaded filenames not to start with `-`.

This lesson belongs to the **Argument injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection classes where untrusted data is interpreted as commands, queries, or execution syntax across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. At the CLI interface, the central question is: **is an argument playing a data role or being promoted by the target program into an option?**

> **Reject leading dash is a useful validation policy for appropriate fields, not a universal fix for all command injection.** Combine it with fixed executables, separate argv, documented option delimiters, resource authorization, and execution environment limits.

### After This Lesson, You Will Be Able To

1. Distinguish **shell injection**, **argument injection**, and **option injection**.
2. Explain why `shell=False` is insufficient to stop a CLI from treating an argument as a flag.
3. Choose appropriate times to **reject leading dash**, rather than arbitrarily banning all data containing `-`.
4. Use `--`, server-managed paths, or library APIs to reduce risk.
5. Write properly typed validation functions with correct normalization ordering and without mutating filenames.
6. Test cases such as `-x`, `--help`, `-`, strings with spaces, Unicode, paths, and multi-layer option parsers.

## 2. How Do Shell Injection and Argument Injection Differ?

A command can pass through two distinct parsers:

~~~mermaid
flowchart TD
    A["Untrusted source<br/>request, CSV, webhook, AI"] --> B["Input contract + authorization"]
    B --> C["Application launches process"]
    C --> D{"Uses shell?"}
    D -->|Yes| E["Shell parser<br/>quotes, redirects, pipeline"]
    D -->|No| F["Target program receives argv"]
    E --> F
    F --> G["CLI option/argument parser"]
    G --> H["File, network, data operations"]
    I["Reject leading dash<br/>when contract fits"] -. "controls operand" .-> G
    J["-- marker or library API<br/>per docs"] -. "reduces risk" .-> G
    K["Sandbox + least privilege"] -. "limits impact" .-> H
~~~

- **Shell injection**: data is interpreted by the shell as command syntax, potentially affecting command substitution, redirects, or control operators.
- **Argument/option injection**: a shell may **not be involved**, yet the **target program** interprets a data token as an unintended option or subcommand.
- **Secondary-parser injection**: the target program may accept an expression, script, URL, config, or response file in an argument; defense must then match the **secondary parser's grammar**, not just leading-`-` rules.

Python example:

~~~python
import subprocess

# Separates arguments and bypasses shell.
subprocess.run(
    ["/usr/bin/example-tool", user_filename],
    shell=False,
    check=True,
)
~~~

This snippet avoids having the application **construct a shell command string**. Yet if `user_filename` begins with `--option`, the outcome depends on `example-tool`'s parser. `shell=False` does not turn all arguments into literal file operands.

This is also why **merely checking whether code uses `shell=True` is insufficient** when reviewing an endpoint invoking external tools.

## 3. Where Does a Dash Actually Matter?

The "reject leading dash" policy checks the **first character of a value the application intends to use as an operand**.

| Value | Starts with ASCII `-`? | How should it be handled? |
| --- | --- | --- |
| `report.txt` | No | Potentially valid if schema and permissions pass |
| `-report.txt` | Yes | Reject if filename policy forbids leading dashes |
| `--help` | Yes | Reject if the field is a filename or pure data code |
| `-` | Yes | Reject or handle specially; many CLIs use `-` for stdin/stdout |
| `report-2026.txt` | No | Middle dashes usually do not trigger this policy |
| `report - draft.txt` | No | Not a "leading dash", still needs filename/path policy |
| ` -report.txt` | First character is whitespace | Can become a leading dash **after trimming**; normalization must be defined |
| `−report.txt` | No — first character is Unicode minus, distinct from ASCII hyphen-minus | May need Unicode policy if downstream normalizes |
| `/srv/uploads/-report.txt` | Does not start with `-` across the **full path** | May be a valid file path; evaluate operand per CLI and path policy |

**Two easy mistakes:**

1. Strings containing `-` **in the middle** do not automatically become options. For example, order code `ORD-2026` can be completely valid.
2. An absolute path starts with `/` on POSIX, yet its *basename* can start with `-`. Filename validation rules and how the CLI interprets the entire path are two separate checks.

A CLI can allow a dash-prefixed filename if passed in a `--`-protected position or as a suitable path. Thus, **reject leading dash is an input-contract choice**, not a mandatory requirement for every application.

## 4. Why Can a CLI Treat an Operand as an Option?

Most command-line programs receive an argument array (*argv*) and use internal logic to interpret each token.

Model example:

~~~text
argv[0] = "/usr/bin/tool"
argv[1] = "--output"
argv[2] = "/srv/jobs/result.txt"
argv[3] = "input.txt"
~~~

`--output` was deliberately specified by the developer to control the tool. `input.txt` is a data operand. Yet if the sender controls `argv[3]` and passes `--another-mode`, the parser may treat it as another option depending on how the parser works.

Common variations:

- **Short options** starting with a single `-`, e.g., `-v`.
- **Long options** starting with `--`, e.g., `--verbose`.
- **Bundled options** like `-abc` that can split into multiple flags.
- **Options taking values** like `-o FILE` or `--output=FILE` that can change write targets.
- **Single value `-`** meaning stdin or stdout in many utilities.
- **Response files** or other prefixes (e.g., `@file`) triggering loading additional arguments.
- **Subcommands** introducing a second-level parser with its own `--`/option rules.

This shows an argument **does not become safe merely by being passed in an array**; you must also know the **program's contract**.

## 5. When Should Reject Leading Dash Be Applied?

This policy fits when **business logic has no reason to accept names/values starting with ASCII `-`**.

Examples:

- User-entered display filenames must follow a simple naming format without a leading `-`.
- Internal export/import codes use only letters, digits, underscores, and non-leading hyphens.
- A legacy CLI only accepts operands in a way that can treat dash-prefixed names as options, and no safer API exists.
- A service processes a legacy filename format whose published contract forbids leading dashes.

A sound design **returns a clear validation error**, never silently stripping `-` and mutating data.

Example filename inputs:

~~~text
Allowed under an illustrative policy:
  payroll-2026.csv
  report_final.txt

Disallowed under that policy:
  -payroll.csv
  --help
  -
~~~

Policies may differ if users work with **source code, technical documents, search strings, or arbitrary valid POSIX filenames**. For free-form text, blocking every leading `-` causes false positives; in those cases, protect via **argv and `--` per CLI**, or process via libraries instead of imposing arbitrary data limits.

### 5.1. Do Not Confuse Validation with Escaping

- **Validation (reject):** reject values outside the set accepted by the application.
- **Escaping/encoding:** represent a value within a syntax context without altering its data role.
- **Binding/API structure:** pass values separately from control structure when the API supports it.
- **Authorization:** verify which resources the caller is permitted to access.

Reject leading dash is **validation**. It **does not replace** proper argv passing, option delimiters, file permissions, sandboxing, or parser-safe APIs.

## 6. Python: Writing Validators Without Mutating Data

Suppose an upload API lets users set a **display filename** under a restricted policy, and this data is also shown in an admin panel. The following function illustrates rejecting ASCII leading dashes in the filename field.

~~~python
def validate_upload_basename(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Filename must be a string")

    # Do not auto-trim: submitted name must already match contract.
    if not (1 <= len(value) <= 128):
        raise ValueError("Invalid filename length")

    # Applies to basename only; never accept full paths from clients.
    if value in {".", ".."}:
        raise ValueError("Reserved filename")

    # Reject both POSIX and Windows separators.
    if "/" in value or "\\" in value or "\x00" in value:
        raise ValueError("Expected a basename, not a path")

    if value.startswith("-"):
        raise ValueError("Filename may not start with '-'")

    # Product example rejects leading/trailing whitespace.
    if value != value.strip():
        raise ValueError("Leading/trailing whitespace is not allowed")

    return value
~~~

**Key points:**

1. Enforce strict type checks; reject objects/arrays/null and never coerce arbitrarily with `str(value)`.
2. Bound size before processing.
3. Prevent clients from sending paths with `/` or `\` if the API expects only a basename.
4. Use `value.startswith("-")` to check specifically the **leading ASCII character**, without accidentally rejecting `report-2026.txt`.
5. Never call `lstrip("-")` to "fix" names; doing so can make two different names **collide**, break signatures/hashes, or cause overwrites.
6. Distinguish display names from **real storage paths**: this validator is not authorization and does not ensure safe file storage.

Behavior tests:

~~~python
import pytest

@pytest.mark.parametrize("name", [
    "-report.csv",
    "--help",
    "-",
    "-o",
])
def test_reject_leading_dash(name):
    with pytest.raises(ValueError):
        validate_upload_basename(name)

@pytest.mark.parametrize("name", [
    "report-2026.csv",
    "draft_01.txt",
    "Nguyen-Van-A.txt",
])
def test_accept_normal_basename(name):
    assert validate_upload_basename(name) == name

def test_reject_embedded_path():
    with pytest.raises(ValueError):
        validate_upload_basename("../report.csv")
~~~

These tests only verify the **function's contract**. Preventing real-world option injection also requires checking the **CLI, argument positions, separators, and binary version** used in production.

## 7. Order of Normalization and Validation Determines the Outcome

A field `" -report.csv"` starts with whitespace, not `-`. If the system **trims** before invoking the CLI, the final value becomes `"-report.csv"` and can enter the parser as an option.

Two reasonable strategies exist, yet you must be **consistent**:

**Strategy A — Never modify names:** require clients to submit names without leading/trailing whitespace; reject if invalid. The function in section 6 demonstrates this.

**Strategy B — Intentional normalization:** if the product must trim, trim **once before validation**, check leading dash on the value that **will actually be stored/used**, and pass that exact value to the sink.

~~~python
def normalize_and_validate_label(raw: object) -> str:
    if type(raw) is not str:
        raise ValueError("Expected text")

    normalized = raw.strip()

    if not (1 <= len(normalized) <= 64):
        raise ValueError("Invalid length")

    if normalized.startswith("-"):
        raise ValueError("Leading dash is not allowed")

    return normalized
~~~

**Never** validate old input and then let another layer decode/trim/normalize and use the altered value. In particular, Unicode normalization, URL decoding, or token splitting in an adapter layer can make the final data differ from what was validated.

### 7.1. Unicode Minus Differs from ASCII Hyphen-Minus

Strings with `−` (Unicode minus) or `－` (fullwidth hyphen-minus) do not start with ASCII `-` under `startswith("-")`. In many standard CLIs, those characters are **not treated as ASCII option prefixes**. However, if the application or a library applies compatibility normalization such as NFKC before passing arguments, some similar characters can turn into `-`.

Therefore:

- Determine the **final representation** the CLI receives.
- Normalize before validating if the application contract requires normalization.
- Do not assume every minus-looking character is an option prefix for every CLI.
- If business logic needs ASCII slugs, use an **explicit format allowlist** instead of an endless Unicode denylist.
- Test Unicode and encodings on the actual runtime/OS.

### 7.2. Never Automatically Strip Dashes

~~~python
# DO NOT silently alter data:
safe_name = user_name.lstrip("-")
~~~

Two names `"-invoice.csv"` and `"invoice.csv"` can collapse into one name, causing **collisions**, integrity loss, wrong cache keys, or overwrites. Reject per contract and return an error so the user picks another name, or use a **server-generated internal storage name**.

## 8. The `--` Marker: Protecting Operands per CLI Syntax

Many Unix programs support the `--` **end-of-options delimiter**. Arguments **after** it are treated as operands rather than options per the utility's contract.

Example with **GNU grep** on Linux:

~~~text
grep -F -- PATTERN FILE
~~~

In this pattern:

- `-F` is a server-intended flag: search literal strings rather than regular expressions.
- `--` tells GNU grep to stop parsing options in subsequent positions.
- `PATTERN` and `FILE` are operands; if `PATTERN` starts with `-`, it does not turn into a grep option.

Python example:

~~~python
from pathlib import Path
import subprocess

GREP_BIN = "/usr/bin/grep"  # Deployment-controlled path.

def search_fixed_string(term: str, server_file_path: Path):
    if type(term) is not str or not (1 <= len(term) <= 100):
        raise ValueError("Invalid term")

    completed = subprocess.run(
        [GREP_BIN, "-F", "--", term, str(server_file_path)],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )

    if completed.returncode == 1:
        return []  # grep: no matching lines.
    if completed.returncode != 0:
        raise RuntimeError("Search tool failed")

    # Simple example: production must cap stdout volume.
    return completed.stdout.splitlines()
~~~

Here there is **no need to reject dash-prefixed terms** if the product wants to support searching for them and GNU grep is invoked under the right contract. At the same time, `server_file_path` must come from an authorization-verified resource. This illustrates why **reject leading dash should not become a blanket ban on every dash**.

**Warnings:**

- Not every CLI supports `--`.
- Some CLIs have multi-layer parsers for **subcommands**; misplaced `--` may lack the expected effect.
- If an argument before `--` was built from input, a later delimiter does not fix that bug.
- Some utilities assign special meaning to operand `-` or accept expressions/scripts in other positions, even after option parsing ends.
- Whenever changing tools, versions, or OSes, re-verify `--` behavior against documentation and real tests.

## 9. Absolute Paths, `./`, and Names Starting with a Dash

On POSIX systems, if a utility takes a file path, a relative name like `-report.txt` can be misread by the option parser. An explicitly prefixed path like `./-report.txt` does not start with `-` and is treated by many utilities as a path operand.

However:

1. `./` **does not replace permission checks or path bounds**.
2. The `./` prefix is relative to the **current working directory**; if `cwd` is untrusted, the file may not be what you expect.
3. On Windows, path/executable/parser rules differ from POSIX.
4. Some CLIs have special syntax for file operands that breaks normal rules.
5. An absolute path `/srv/uploads/-report.txt` may satisfy POSIX-style option parsers even when the basename contains `-`; permissions and file contents must still be controlled.
6. Manual path concatenation or prepending prefixes to "fix" client data can mask path traversal bugs.

**Better option for web apps:** let clients send an **asset ID**, have the server look up the tenant/owner's file, obtain the managed storage path, and pass it in argv per the CLI contract. When leading dashes must be banned in **display filenames**, that is a display-name policy, not necessarily a storage-path requirement.

## 10. Do Not Rely Solely on Dashes

Reject leading dash helps prevent some inputs from becoming **option tokens**, yet does not address all injection paths.

| Remaining bug | Scenario example | Needed defense |
| --- | --- | --- |
| **Shell injection** | Concatenating validated name into `sh -c` | Avoid shell; direct argv/API |
| **Subcommand injection** | Client picks `operation` as subcommand name | Server-controlled enum/mapping |
| **Response-file parsing** | CLI uses `@` prefix to read an argument file | Never let input control response files |
| **Expression injection** | An operand is a query, template, or script | Parser-safe API, AST, or fixed syntax |
| **Option value misuse** | Value after a flag is used as output path | Control path purpose and permissions |
| **Path traversal** | Filename contains `../` | Asset authorization, path/handle-safe APIs |
| **Binary hijack** | Executable name resolved via writable `PATH` | Fixed executable, trusted directory permissions |
| **Resource exhaustion** | Large input makes CLI run too long | Timeouts, output caps, quotas, rate limits |
| **Authorization bypass** | Valid syntax yet belongs to another tenant | Object-level permission checks |
| **Output injection** | CLI returns text with HTML or AI directives | Output encoding and downstream sink checks |

An input `"report.txt"` **does not start with `-`** yet can still reference an unauthorized file. An input `"--help"` may be rejected by filename policy, yet the application remains dangerous if it lets clients swap the executable.

**Security must be evaluated from the real execution chain**, not from a single regex.

## 11. Deciding Where to Apply Leading-Dash Checks

Apply checks only to fields **intended as operand data**, never a global function across all text.

Report API example:

~~~json
{
  "report_id": "rpt_123",
  "output_name": "report-2026.pdf",
  "format": "pdf"
}
~~~

A sound design:

- `report_id` is validated against an ID schema, then verified for tenant/owner; never accept raw paths from clients.
- `output_name` is a display name with a specific policy: may forbid leading dash, slashes, NUL, and leading/trailing whitespace.
- `format` is an enum with finite values.
- The CLI is invoked with a fixed binary and server-built flags; clients cannot send `argv` or `command`.
- The actual output path is **server-generated** in authorized storage.
- If only PDF generation is needed, prefer a PDF library over shell/CLI when requirements allow.

A policy that only bans leading dashes while still allowing `output_name` to be an absolute path, special device name, or separator-containing name is unsuitable for this API. Checking `-` must sit inside **type-specific validation**, not isolated from context.

## 12. Node.js: Separate Validation and Non-Shell `execFile`

In Node.js, `exec` takes a command string to run via a shell; `execFile` and `spawn` normally execute programs directly when `shell` is not enabled.

Basename validator example:

~~~javascript
function validateBasename(value) {
  if (typeof value !== "string" ||
      value.length < 1 ||
      value.length > 128) {
    throw new Error("Invalid filename");
  }

  if (value === "." || value === ".." ||
      value.includes("/") || value.includes("\\") ||
      value.includes("\u0000")) {
    throw new Error("Expected a basename");
  }

  if (value.startsWith("-")) {
    throw new Error("Leading dash is not allowed");
  }

  if (value.trim() !== value) {
    throw new Error("Whitespace at ends is not allowed");
  }

  return value;
}
~~~

If you already have a **server-selected absolute path** for the file and the CLI supports `--`, you can invoke directly:

~~~javascript
const { execFile } = require("node:child_process");

function inspectFile(serverPath, onDone) {
  execFile(
    "/usr/bin/file",
    ["--", serverPath],
    {
      shell: false,
      timeout: 5000,
      maxBuffer: 128 * 1024,
    },
    onDone
  );
}
~~~

This example assumes the **GNU/Unix `file` utility** with matching option contract on the deployment OS; verify `--` in the actual version. If you only need MIME type, consider a vetted parser library and do not let `file` output unconditionally dictate content permissions/types.

`maxBuffer` bounds data collected via the API callback; you must still check exit status, resource limits, stderr handling, and untrusted file data. On Windows, `.cmd/.bat` batch scripts can trigger the command processor through different mechanisms; do not infer every `shell: false` case behaves like Linux.

### 12.1. Do Not Build Options from Input

~~~javascript
// STRUCTURALLY UNSAFE: caller picks option.
const args = [req.body.option, serverPath];

// BETTER: pick feature from enum, argv uses server literals.
const SUPPORTED_MODES = {
  brief: ["--brief"],
  detailed: ["--details"],
};
const modeArgs = SUPPORTED_MODES[req.body.mode];
if (!modeArgs) throw new Error("Unsupported mode");
const args = [...modeArgs, "--", serverPath];
~~~

This is a **hypothetical structural pattern**: use only if the real tool supports `--brief`, `--details`, and `--` per documentation. Rejecting leading dashes in `serverPath` does not protect an `option` field that the client is already permitted to control directly.

## 13. Java `ProcessBuilder` and Go `os/exec`

**Java**:

~~~java
import java.util.List;

public final class SafeOperand {
    public static String requireBasename(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Invalid filename");
        }
        if (name.startsWith("-") || name.equals(".") || name.equals("..")
                || name.contains("/") || name.contains("\\")) {
            throw new IllegalArgumentException("Invalid basename");
        }
        return name;
    }

    public static Process startKnownTool(String serverSelectedPath)
            throws java.io.IOException {
        return new ProcessBuilder(List.of(
            "/usr/bin/file", "--", serverSelectedPath
        )).start();
    }
}
~~~

**Go**:

~~~go
package example

import (
    "context"
    "errors"
    "os/exec"
    "strings"
)

func RequireBasename(name string) (string, error) {
    if name == "" || len(name) > 128 ||
        name == "." || name == ".." ||
        strings.HasPrefix(name, "-") ||
        strings.ContainsAny(name, "/\\") {
        return "", errors.New("invalid basename")
    }
    return name, nil
}

func Inspect(ctx context.Context, serverPath string) error {
    cmd := exec.CommandContext(
        ctx, "/usr/bin/file", "--", serverPath,
    )
    return cmd.Run()
}
~~~

The examples emphasize:

- Validation applies to **values of the right type and contract**, not every string.
- Program path and argv structure are server-controlled.
- `--` is used solely because the illustrated utility supports it; read actual documentation before applying.
- `ProcessBuilder` and `exec.CommandContext` do not automatically verify permissions on `serverSelectedPath`.
- Abbreviated snippets do not implement timeouts, process output handling, quotas, or sandboxing; production must add them.
- In Java, `List.of` requires a compatible Java runtime; in Go, `len(name)` counts UTF-8 bytes, so check the right byte/character units per contract if Unicode is allowed.

The crucial point is not choosing a particular language, but **never giving input the power to decide the target program's options**.

## 14. Case Study: File Conversion Service via CLI

A system accepts files from multiple tenants. When a user requests a preview, the backend invokes a file conversion tool.

### 14.1. Unsafe Design

~~~python
# Unsafe: client input used directly as filename.
display_name = request_data["filename"]

subprocess.run(
    ["/opt/tools/converter", display_name],
    shell=False,
    check=True,
)
~~~

Even without a shell, the target program may interpret `display_name` as an option if it starts with `-`. Additionally, the client could pick an unauthorized path or file contents could trigger parser bugs.

### 14.2. Fix at the Input Boundary

If the contract requires a simple basename:

~~~python
display_name = validate_upload_basename(
    request_data["filename"]
)
~~~

This causes `"--help"` or `"-o"` to be rejected upfront and gives the product a clear naming policy.

**Yet still insufficient for deployment:** the application should not rely on `display_name` to open files. A real file must be identified by an asset ID and looked up with authorization:

~~~python
def convert_authorized_asset(actor, asset_id, storage, runner):
    # These two interfaces represent hypothetical business code.
    asset = storage.find_authorized_asset(actor, asset_id)

    input_path = asset.server_managed_path
    output_path = storage.new_private_output_path(actor)

    return runner.convert(
        input_path=input_path,
        output_path=output_path,
    )
~~~

`runner.convert` should use a library API or direct process with a fixed binary, option allowlist, internal paths, and resource policies. Never let `display_name` become an OS command, `cwd`, or output path.

### 14.3. Practical Constraints of the Converter

If the tool does not support `--`, consider:

- Passing a **server-managed absolute path** and verifying the parser treats it as a path.
- Using a library API instead of that tool.
- Writing an adapter using a stdin/file-descriptor interface if supported by the utility.
- Never letting clients send raw filenames or flags.
- Running inside a sandbox with minimal filesystem privileges.

**Do not fix invalid names with `lstrip("-")`**, as that loses name semantics, can cause collisions, and makes audits harder to reconcile.

## 15. Testing Reject Leading Dash: Both Policy and Real Behavior

Good tests must distinguish:

- **Validation unit tests:** invalid values are rejected before reaching the utility.
- **Invocation unit tests:** executable, argv, and `shell` options preserve server-decided structure.
- **Integration tests:** use the exact utility/version/OS in an isolated environment to confirm no unintended flags take effect.
- **Authorization tests:** same filename on another tenant's asset cannot be accessed.
- **Resource tests:** utility cannot run endlessly, overflow stdout/stderr, or wield overly broad privileges.

### 15.1. Test Matrix

| Input or condition | Expected evaluation |
| --- | --- |
| `-x` | Rejected if the operand field has a reject-leading-dash policy |
| `--help` | Rejected under the same policy |
| `-` | Rejected unless the contract explicitly designs stdin/stdout semantics |
| `name-2026.txt` | Not rejected **merely because** it contains `-` in the middle |
| `" -x"` | Cannot pass validation and get trimmed later; handled consistently |
| `"－x"` fullwidth | Check normalization/encoding before deciding |
| `"../file.txt"` | Rejected on basename fields; do not check only leading dash |
| `"dir/-file.txt"` | Rejected if input is allowed to be a basename only |
| Filename with spaces, Unicode | Rejected only if the corresponding contract specifies |
| Empty / null / object name | Rejected per schema |
| `--` in option delimiter position | Used only when the utility supports it properly |
| CLI does not support `--` | Must not rely on a fake delimiter |
| CLI has subcommands | Controls placed at the exact parser/subcommand |
| Input has `@` prefix | Do not confuse rejecting leading dash with blocking response-file semantics |
| Client-supplied program path | Rejected; server picks binary |
| Client-supplied raw flags | Rejected / strictly constrained via enums |
| Asset ID of another tenant | Cannot be opened even with a valid filename |
| Hanging utility / large output | Timeout, output cap, and cleanup take effect |

### 15.2. Mock Test for Passing argv

Suppose the handler has already verified file permissions and chosen an internal path:

~~~python
import subprocess

def call_inspector(server_path: str):
    return subprocess.run(
        ["/usr/bin/file", "--", server_path],
        shell=False,
        check=True,
        timeout=5,
    )
~~~

Test:

~~~python
from unittest.mock import patch

def test_inspector_has_fixed_argv():
    path = "/srv/uploads/-report.txt"

    with patch("subprocess.run") as mocked:
        call_inspector(path)

    args, kwargs = mocked.call_args
    assert args[0] == ["/usr/bin/file", "--", path]
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5
~~~

This test does not run the real command; it proves the **Python function builds the right argv**. To ensure the utility understands `--` and path operands, integration tests on the **exact deployed binary and version** are required.

### 15.3. Tests Should Observe More Than Exit Codes

A CLI can return exit code 0 even after performing an unintended action. Integration tests should therefore check:

1. **The actual executable run** matches the pinned path.
2. **argv** keeps a data operand in the right position.
3. **Whether the program triggered any out-of-allowlist options**.
4. **Input/output files** match the authorized asset and tenant.
5. **stdout/stderr** are bounded without leaking sensitive data or unencoded HTML.
6. **Timeouts, quotas, and sandboxes** stop processes exceeding limits.

In safe tests, use dummy data, harmless paths, and process sandboxes; destructive commands are never needed to prove policies.

## 16. Common Implementation Mistakes

**"Rejecting dashes in any position."** Too broad. `report-2026.txt` is not an option merely because it has `-` in the middle. Define policy accurately per field and context.

**"Starting with whitespace is safe."** False if another layer trims before calling the CLI. Always validate on the **final representation** used.

**"Adding `--` guarantees total safety."** No. The utility might not support it, it may be misplaced, sub-parsers may exist, or operands may have special syntax.

**"`shell=False` eliminates option injection."** No. It avoids the default shell parser, yet the target program still parses argv.

**"Since leading dashes are banned, clients can pick the binary."** No. Selecting programs, flags, and subcommands is a separate privilege boundary.

**"Using absolute paths removes the need for tenant checks."** False. A path is a resource locator, not proof of the actor's permission.

**"Stripping leading `-` is safer than rejecting."** Causes collisions, mutates data, and creates database-filesystem mismatches. Returning an error or using a server-decided storage name is better.

**"Every Unicode dash equals ASCII hyphen-minus."** No. CLIs normally inspect specific bytes/characters; normalization and encoding must be understood. When the contract permits only ASCII slugs, use an explicit allowlist.

**"Names already in the database are trusted."** Data could have come from file imports or past clients. When reused as argv in a new sink, reapply appropriate policies and authorization.

**"Testing one CLI means every other CLI behaves the same."** No. Every program has its own parser; version, OS, and subcommands can alter argument semantics.

## 17. Code Review Checklist

1. Which fields from requests, files, webhooks, DB, or AI become **CLI operands**?
2. Is the field **data**, a filename, path, option, command, or expression for another parser?
3. Does the contract truly need to forbid ASCII leading dashes? Could it break valid data?
4. If forbidden, is an exact check like `startswith("-")` applied on the **final value**?
5. Is there any normalization/decoding/trimming after validation? Were Unicode and separators tested?
6. Does it reject invalid input instead of calling `lstrip("-")` or mutating data?
7. Are shell command strings avoided in favor of fixed binaries and argv arrays?
8. Does the target program support `--`, and is the delimiter at the right parser/position?
9. If the CLI lacks `--`, is there a path adapter/API or alternative library?
10. Can any source of flags, subcommands, expressions, response files, or configs be controlled by users?
11. Is the filename solely a **basename**? Do real assets/paths come from the server and get authorized by tenant?
12. Are `PATH`, `cwd`, `env`, executable version, symlinks, and filesystem permissions controlled?
13. Are timeouts, output caps, sandboxing, least privilege, and concurrency limits enforced?
14. Do validation/invocation unit tests and real-CLI integration tests cover both positive and negative cases?
15. Are tool outputs/logs treated as untrusted data at downstream HTML, SQL, and AI sinks?

## 18. Practice Exercises

### Exercise 1 — Contextual Reject Leading Dash

An API accepts only simple upload filenames. Users submit `-annual.csv`, `annual-2026.csv`, `--help`, and `" -annual.csv"`.

**Task:** design a consistent accept/reject policy without stripping characters that alter the name. Explain where trimming and Unicode normalization sit relative to validation.

### Exercise 2 — Why Is argv Insufficient?

Code:

~~~python
subprocess.run(["/opt/tools/validator", user_filename], shell=False)
~~~

**Question:** why is this not yet a complete safe design? State the difference between shell injection and parser option injection; propose how to check filenames, binaries, file permissions, and option delimiters per documentation.

### Exercise 3 — `--` and Valid Data

A text search tool on Linux uses GNU grep and must allow users to search for strings starting with `-`.

**Task:** explain why `grep -F -- PATTERN FILE` fits better than rejecting every dash-containing pattern. When is banning leading dashes still needed for filenames?

### Exercise 4 — Filenames and Real Paths

A system stores a user-entered `display_name`, while real files reside in multi-tenant storage.

**Task:** design an API taking only `asset_id` when processing files, checking actor permissions, and passing server-selected paths to the CLI. State how to prevent display names from turning into options or arbitrary paths.

### Exercise 5 — Secondary Parsers

A CLI accepts an argument that does not start with `-`, yet its content is a **template expression** evaluated by the program.

**Question:** does reject leading dash solve the risk? Which interpreters/sinks must be distinguished, and where should validation/binding be placed?

## 19. Summary

**Reject leading dash** is a simple yet useful rule to reduce **argument/option injection** when a data field (such as a basename or internal code) **does not need and is not permitted to start with ASCII `-`**. It prevents values like `--help` or `-o` from passing through an API as "ordinary" operands under a defined contract.

It is **one validation layer**, not a replacement for process invocation structure. Reliable defense requires **avoiding shells when unneeded, picking fixed executables, passing separate argv, using `--` per CLI documentation, controlling options/subcommands, picking files from authorized assets, controlling PATH/cwd/env, and running with least privilege, timeouts, and sandboxing**. For applications that must preserve names or text starting with `-`, use safe data-passing mechanisms rather than blocking them by mistake.

The overarching principle of the injection prevention module remains intact: **untrusted data must never become control syntax**. In a CLI that may be an option, in SQL a query fragment, in LDAP/XPath a filter expression, in HTML/templates markup or scripts, and in AI agents directives for tools. Each sink requires its own data/syntax separation mechanism and corresponding authorization checks.
