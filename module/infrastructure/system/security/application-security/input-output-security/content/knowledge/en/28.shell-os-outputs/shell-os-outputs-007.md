# Testing Metacharacters, Whitespace, and Null Bytes

This lesson falls within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **Outputs for Shell and Operating System** chapter. This scope designs controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls defend against injection, XSS, unsafe file handling, and data leaks through logs, APIs, and shells.

Applications often pass untrusted data to operating system programs to convert files, create archives, process images, invoke search tools, or run background tasks. Special characters (metacharacters), whitespace, and NUL bytes can expose flaws at the boundaries between data strings, shell parsers, argument parsers, and filesystem APIs. A string validated at input can still cause issues if later concatenated into a shell command, decoded a second time, or used as a filename.

The goal of testing is to prove that data preserves its intended boundaries and meaning: values are passed as separate arguments, do not spawn additional commands, are not split or altered outside contract, paths do not escape permitted areas, and NUL characters are rejected before reaching APIs that do not support them. **Test how the application transmits and uses data, not merely a list of forbidden characters.**

## 1. Three Categories of Data to Test

### Metacharacters

A metacharacter is a character carrying syntactic meaning in a parser or interpreter. Its meaning depends on the target parser:

| Category | Examples | Why Test It |
|---|---|---|
| POSIX shell command control | `;`, `&`, `|`, `&&`, `||` | Can separate or chain commands when data enters a shell string |
| POSIX shell substitution | `$()`, backtick character (`U+0060`), `$VAR` | Can perform command substitution or variable expansion in a shell context |
| Redirects and globs | `>`, `<`, `*`, `?`, `[...]` | Can redirect I/O or expand patterns |
| Quotes and escapes | `'`, `"`, `\` | Can alter token boundaries if quoting is wrong |
| Windows CMD | `&`, `|`, `<`, `>`, `^`, `%`, `!`, `(`, `)` | Carry special meaning in the Windows command interpreter depending on mode and expansion |
| PowerShell | `;`, `|`, `&`, `$`, `()`, `{}`, quotes, and backticks | Can create pipelines, expressions, or variable expansions in PowerShell |

No single set of metacharacters applies across every operating system and shell. The same character can be ordinary data in an argument yet carry syntactic meaning when parsed by a shell.

### Whitespace

Whitespace is not limited to ASCII spaces. Test cases should include:

- One or more consecutive spaces.
- Leading and trailing spaces.
- Horizontal and vertical tabs.
- CR, LF, and CRLF.
- Form feeds and whitespace control characters.
- Unicode whitespace such as non-breaking space and em space.
- Whitespace percent-encoded in URLs or decoded from input.

Whitespace can be used by a shell to split tokens; it can also be trimmed, normalized, or inconsistently transformed by the application. Valid filenames or business values may contain spaces, so do not automatically strip all whitespace without an explicit data contract.

### Null Bytes

NUL is the byte with value `0`, commonly represented in strings as `\0` or `\x00`. In many filesystem and process APIs, NUL is disallowed inside pathnames or arguments. Some native libraries use NUL-terminated strings; if the application layer lets values containing NUL pass through, the native layer may see only the substring before NUL while upper layers see the entire string.

Input representations to test:

- Literal NUL in a string after decoding.
- JSON escape `\u0000`.
- URL percent encoding `%00`.
- Double-encoded values, such as `%2500`, to detect repeated decoding.
- NUL at the beginning, middle, and end of values.

NUL must be handled per contract immediately after the appropriate decode/canonicalize step and before calling filesystem or process APIs. Do not rely on the final runtime throwing an error; reject explicitly and return a controlled validation error.

## 2. Identify Data Boundaries and Target Parsers

Before writing tests, map the data flow:

~~~mermaid
flowchart TD
  A[HTTP / JSON / Upload] --> B[Decode exactly once]
  B --> C[Canonicalize and validate]
  C --> D[Select fixed executable]
  D --> E[Argument array, shell disabled]
  E --> F[OS process]
  F --> G[stdout / stderr]
  G --> H[Bound, classify, and encode on display]
  C --> I[Filesystem API]
  I --> J[Path within permitted area]
~~~

Document which parser each step uses:

| Step | Parser or Boundary | Test Question |
|---|---|---|
| HTTP/JSON | URL decoder, JSON parser | What value do `%00` or `\u0000` decode into? |
| Canonicalization | Unicode, paths, encoding | Is there double decoding, trimming, or inconsistent normalization? |
| Process launch | Runtime API and OS process creation | Are the executable and individual arguments passed separately? |
| Command interpreter | POSIX shell, CMD, or PowerShell | Does the application actually invoke a shell? |
| Target program | Tool's argument parser | Is an argument starting with `-` interpreted as an option? |
| Filesystem | Path API and filesystem | Are there traversals, separators, symlinks, or NUL? |
| Process output | `stdout`/`stderr` and logger/UI | Is output bounded and treated as untrusted data? |

One test only proves one parser layer. For example, testing that a validator accepts metacharacter strings does not prove the process wrapper fails to concatenate them into a shell command. Test where data is validated, where commands are built, and where output is consumed.

## 3. Prefer Process APIs with Separated Executables and Arguments

The primary control is avoiding command strings assembled by the application from data. Use a process launch API taking a fixed executable and a separate argument list, with the shell disabled:

~~~js
import { spawn } from "node:child_process";

function runConverter(inputPath, jobDirectory) {
  return spawn(
    "/usr/local/bin/converter",
    ["--input", inputPath, "--format", "pdf"],
    {
      shell: false,
      cwd: jobDirectory,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );
}
~~~

The executable, option names, working directory, and environment in this example are all application-controlled. `inputPath` is a discrete argument. When `shell` is disabled, characters such as semicolons or pipes in the argument are not interpreted by a shell because no shell participates in execution.

This does not eliminate all risks:

- The target program can still interpret values starting with a hyphen as options.
- The executable or its libraries may have input-handling bugs.
- A path can still point outside permitted areas.
- `stdout`/`stderr` can still contain user-controlled data.
- On Windows, the runtime and target program must still agree on command-line serialization and parsing.

Never replace the executable with a string taken from the request. Never use `exec`, `sh -c`, `bash -c`, `cmd.exe /c`, or PowerShell with input-concatenated command strings. If business logic does not require shell features, never enable a shell merely for convenience.

## 4. Test Argument Boundaries with Mocks or Harmless Helpers

Do not use side-effecting commands to test metacharacters. Test wrappers with a mock process runner to verify the executable, argument array, and options:

~~~js
function buildInvocation(inputPath) {
  return {
    executable: "/usr/local/bin/converter",
    args: ["--input", inputPath, "--format", "pdf"],
    options: { shell: false }
  };
}

const testValue = "report; $(marker) & final.pdf";
const invocation = buildInvocation(testValue);

assert.equal(invocation.executable, "/usr/local/bin/converter");
assert.deepEqual(invocation.args, [
  "--input",
  testValue,
  "--format",
  "pdf"
]);
assert.equal(invocation.options.shell, false);
~~~

Mocks prove the wrapper constructs the right structure, yet do not verify how the runtime and OS pass arguments. For integration tests, place a harmless helper executable in the test directory that simply prints its argument list as JSON without executing them. Pass test values through the helper and compare each argument byte-for-byte or code-point-for-code-point against expectations.

Expected outcome when input is an argument:

- The helper receives exactly one value at the corresponding argument position.
- Metacharacters remain literal data characters within that value.
- No extra arguments appear outside the defined list.
- No secondary processes, marker files, or unexpected filesystem changes occur.
- No environment variables or globs expand unexpectedly.

Run the helper using a fixed executable, inside an isolated sandbox, under an unprivileged user, with restricted networking, timeouts, and quotas. Tests never need to create destructive commands or run user-supplied strings as shell scripts.

## 5. Metacharacter Matrix

Build a test corpus per parser/platform. Each case should have a stable ID for reporting:

| Case | Illustrative Test Value | What to Confirm |
|---|---|---|
| POSIX separator | `alpha;beta` | Remains a single argument, no second command |
| POSIX background | `alpha & beta` | Does not spawn a background process |
| POSIX pipe | `alpha \| beta` | Does not create a pipeline |
| Command substitution syntax | `alpha$(marker)` | Does not execute substitution |
| Backtick | `alpha<U+0060>marker<U+0060>` | Does not execute substitution |
| Variable syntax | `alpha$HOME` | Does not expand environment variables |
| Redirection | `alpha>output` | Does not create or write unintended files |
| Glob | `alpha*` or `file?.txt` | Does not expand into a file list |
| Quote | `alpha' beta"` | Argument boundaries remain unchanged |
| Windows CMD | `alpha&beta`, `alpha^beta`, `alpha%TEMP%` | Not interpreted by CMD when no shell is invoked |
| PowerShell | `alpha;beta`, `alpha$(marker)` | Does not create statements/subexpressions |

Values containing command-like tokens in the table are solely harmless test data when passed to mocks or an argument-dumping helper. Never execute them through a shell in real environments. When testing legacy code that uses a shell, run in an isolated environment with a helper that only logs arguments and has no access to real data.

Do not conclude safety from a single case. Test each metacharacter individually, combined with whitespace, quotes, Unicode, and at the start/end of strings. Parsers can behave differently when characters appear inside quotes or adjacent to escape characters.

## 6. Whitespace and Argument Boundary Matrix

Whitespace tests must prove the application does not accidentally split a single value into multiple arguments or alter values in ways affecting paths and business logic.

| Case | Value | What to Confirm |
|---|---|---|
| Internal space | `annual report.pdf` | Remains one argument |
| Multiple spaces | `annual   report.pdf` | Not collapsed if contract requires preservation |
| Leading space | ` report.pdf` | Validated per name/path rules; not silently trimmed |
| Trailing space | `report .pdf ` | Deliberately handles filesystem differences |
| Tab | `annual<TAB>report.pdf` | Not split when using `argv`; rejected if invalid for field |
| LF/CRLF | String with newline | Does not forge logs or split commands in shell contexts |
| Non-breaking space | U+00A0 | Not confused with ASCII space if contract distinguishes them |
| Em space | U+2003 | Consistent canonicalization/validation |
| Mixed whitespace | Space + tab + Unicode | No discrepancy between validation and usage |

Do not apply `trim()` or replace all whitespace with spaces for every field. For display names, whitespace may be valid; for filenames, policies may reject control characters; for command arguments, values are passed separately so internal spaces do not need shell quoting. Decisions must align with the field contract and target OS.

If normalizing Unicode, specify the normalization form explicitly and apply the same rule before validation, storage, comparison, and usage. Never normalize once during checking and then use a different original string. Note that normalization does not render metacharacters harmless if data subsequently enters a shell string.

## 7. Null Bytes and Single-Decode Testing

NUL can arrive in multiple forms. For instance, a JSON body can contain the escape sequence `\u0000`; a URL can contain `%00`; a decoding layer can turn these into literal NUL bytes inside strings.

Test steps:

1. Send a literal NUL inside a value constructed in the test harness.
2. Send JSON with `\u0000` escape and confirm the parser produces a value containing NUL.
3. Send URL component `%00` and confirm decoding at the proper layer.
4. Send `%2500` to check whether the system accidentally decodes a second time.
5. Place NUL at the start, middle, and end of strings.
6. Confirm the validator rejects it before calling process APIs or filesystem APIs.
7. Confirm the returned error is a stable validation error, not a native error or crash.

Never strip NUL and keep using the remainder if doing so alters the input's meaning. For example, turning `safe.txt\0unexpected` into `safe.txt` can create a discrepancy between validation and native layers. By default, reject values containing NUL when the field does not allow it.

Do not URL-decode multiple times. Every boundary must have explicit rules on whether data is encoded or decoded. After decoding, validate the final canonical form; when forwarding, never decode again in another helper. If an API receives bytes instead of strings, check for NUL at the byte level before converting to other types.

## 8. Paths and Filenames: Test Against the Target Filesystem

Whitespace, metacharacters, and NUL also affect file paths. Beyond shell testing, test path APIs directly:

- `/` and `\\` separators, absolute paths, and relative paths.
- `.` and `..` segments, repeated separators, and post-canonicalization paths.
- Symlinks or junctions if attackers can create them in the workspace.
- Filenames starting with `-`, which the target program could interpret as options.
- Literal NUL or NUL after URL/JSON decoding.
- Long names, Unicode normalization, and control characters.

Platform differences:

| Platform | Notable Rules |
|---|---|
| POSIX filesystem | NUL and `/` are invalid within a single path component; many other characters can be valid |
| Windows filesystem | Disallows NUL, control characters, and characters like `<`, `>`, `:`, `"`, `/`, `\\`, `|`, `?`, `*`; also enforces reserved device names and trailing dots/spaces |
| Windows command line | Runtime serializes `argv` into a command line; target programs parse according to their own conventions, requiring integration tests with the actual runtime and executable |

Do not apply Windows filename rules to POSIX or vice versa. Validate paths using platform APIs, canonicalize according to the target filesystem, and constrain paths within application-owned directories. When using user-derived filenames as arguments, still protect option parsing in the target program.

## 9. Argument Injection Can Still Occur Without a Shell

Disabling the shell stops shell metacharacters from being interpreted, but the target program still has its own parser. For example, if a value passed as an input argument starts with a hyphen, the tool can interpret it as an option instead of a filename.

Controls:

- Keep executables and option names fixed.
- Place options and values in separate arguments per tool documentation.
- If supported by the tool, place the end-of-options marker before positional filenames.
- Never assume all programs support an end-of-options marker; check documentation and test directly.
- For mode/format/sort choices, map input enums to fixed options.
- Use verified absolute paths inside an isolated job directory when appropriate.
- Restrict process privileges and keep secrets off command lines where they can appear in process listings.

Python example:

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/bin/converter",
        "--input",
        validated_input_path,
        "--format",
        "pdf",
    ],
    shell=False,
    check=True,
    timeout=15,
    cwd=job_directory,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
)
~~~

`validated_input_path` and `job_directory` must be application-controlled; never pass unverified paths directly. Bound `stdout`/`stderr` size in production via streams or appropriate mechanisms rather than holding unbounded output in memory. `shell=False` does not replace option allowlists, path validation, or least privilege.

## 10. Do Not Use a Metacharacter Blacklist as the Sole Defense

Blacklists attempting to strip `;`, `&`, quotes, or whitespace usually fail because:

- Different parsers have different metacharacters.
- Characters can be encoded, normalized, or decoded after filtering.
- The same value can have multiple representations.
- Valid data may legitimately contain punctuation or whitespace.
- A value free of metacharacters can still be interpreted as an option by the target program.
- Flaws can reside in command assembly, path handling, or output rendering rather than input.

Instead:

1. Define the data type and valid contract.
2. Canonicalize exactly once per known parser/encoding.
3. Validate type, domain, length, control characters, and paths per business rules.
4. Invoke processes using fixed executables and argument arrays with the shell disabled.
5. Verify option parsing, path containment, and filesystem permissions.
6. Treat `stdout`/`stderr` as untrusted data downstream.

If a shell is unavoidable for a specific feature, no single quoting function applies to POSIX shells, CMD, and PowerShell. Use exact escaping mechanisms for the target shell and exact grammar position, restrict to fixed command templates, and still prefer replacing with non-shell APIs.

## 11. Testing stdout, stderr, and Log Output

Child process output is not automatically trustworthy. Tools can echo filenames, metadata, file contents, or user-controlled strings. Output can contain ANSI escapes, CR/LF, or massive data.

Test:

- Cap bytes read from `stdout` and `stderr`; stop or terminate the process when exceeding quotas.
- Bound execution duration and output wait time.
- Never log full raw output if it may contain sensitive content.
- Strip or escape control characters when displaying in log viewers/terminals.
- Never insert `stdout`/`stderr` directly into HTML; use text rendering or context-appropriate encoders.
- Classify exit codes per the tool's contract; never send raw `stderr` to clients.
- Confirm child processes and descendants are reaped on timeout/cancellation per runtime/OS capabilities.

Public error messages should use stable error codes and correlation IDs. Internal logs can record executable ID, operation, exit code, duration, byte counts, and timeout status without storing sensitive content.

## 12. Designing the Regression Test Suite

Build a corpus with IDs, parser categories, inputs, and expected results. For example:

| ID | Category | Input | Expected Outcome |
|---|---|---|---|
| META-01 | POSIX separator | `alpha;beta` | One argument, no secondary command |
| META-02 | POSIX pipe | `alpha \| beta` | One argument, no pipeline created |
| META-03 | Substitution syntax | `alpha$(marker)` | No substitution executed |
| META-04 | Windows CMD | `alpha&beta` | Not passed through CMD |
| SPACE-01 | Internal space | `annual report.pdf` | Preserved as one argument |
| SPACE-02 | Tab/newline | Values with tab or LF | Boundary preserved or rejected per schema; no command split |
| SPACE-03 | Unicode whitespace | U+00A0, U+2003 | Consistent canonicalization and validation |
| NUL-01 | JSON NUL | `\u0000` | Rejected before OS API |
| NUL-02 | URL NUL | `%00` | Decoded exactly once then rejected |
| NUL-03 | Double encoding | `%2500` | Not repeatedly decoded outside contract |
| PATH-01 | Option-like filename | Value starting with a hyphen | Not interpreted as an unintended option |
| PATH-02 | Traversal | `..` component | Cannot escape permitted root |
| OUT-01 | Process stderr | Contains CR/LF and control chars | Logged safely, no forged records |
| OUT-02 | Large output | Exceeds byte quota | Controlled stop, no memory/disk exhaustion |

Run the corpus on each supported platform and runtime. Record OS, runtime, shell (if any), executable, and locale versions for reproducibility. Re-run the regression suite when upgrading process libraries or conversion tools.

## 13. Example Test with an argv-Recording Helper

A test helper should only read `argv` and print JSON without interpreting strings as commands. Tests can check:

~~~js
const cases = [
  "annual report.pdf",
  "alpha;beta",
  "alpha & beta",
  "alpha$(marker)",
  "name with\ttab",
  "leading and trailing ",
  "unicode\u00a0space"
];

for (const value of cases) {
  const received = await runArgvEchoHelper(["--value", value]);
  assert.deepEqual(received, ["--value", value]);
}
~~~

`runArgvEchoHelper` is a test helper that invokes a fixed executable using a process API with the shell disabled and returns the JSON `argv` received by the helper. In NUL tests, do not invoke the helper; the validator must reject before process launch. Confirm via a spy that zero process invocations occur when NUL is present.

Integration tests should run inside a test temporary directory, under an unprivileged user, with timeouts and output limits. Never use production data, allow network access, or let helpers write outside the sandbox.

## 14. Review Checklist

- [ ] Identified the target parser for each input: URL/JSON decoder, shell, argument parser, or filesystem.
- [ ] No input concatenated into command strings or passed to a shell unnecessarily.
- [ ] Executables, option names, working directories, and environments are application-controlled.
- [ ] Process API takes a separate argument array with shell disabled.
- [ ] Tested metacharacters for POSIX, CMD, and PowerShell if corresponding platforms are supported.
- [ ] ASCII whitespace, control whitespace, and Unicode whitespace tested against contract.
- [ ] Literal NUL, JSON NUL, `%00`, and double encoding rejected at the proper layer.
- [ ] Decoded/canonicalized exactly once; final form validated before use.
- [ ] Filenames/paths validated against the target filesystem and confined to permitted areas.
- [ ] Arguments starting with hyphens cannot alter unintended options.
- [ ] `stdout`/`stderr` have quotas, timeouts, log redaction, and appropriate output encoding.
- [ ] Tests use mocks/harmless helpers and sandboxes, never running destructive payloads.
- [ ] Regression suite runs across all supported OSes/runtimes/executables.

## Conclusion

Metacharacters, whitespace, and null bytes expose defects at the boundaries between inputs, shells, argument parsers, and filesystems. Test each category against actual parsers and platforms, ensuring whitespace does not accidentally split arguments, metacharacters are never interpreted by a shell, NUL is rejected before OS APIs, and paths stay within permitted areas. Use fixed executables, argument arrays, and disabled shells; verify option injection and `stdout`/`stderr` separately. Mocks and harmless `argv`-recording helpers are sufficient to prove data boundaries without executing impactful payloads. Character blacklists cannot replace proper process API design and end-to-end regression testing.
