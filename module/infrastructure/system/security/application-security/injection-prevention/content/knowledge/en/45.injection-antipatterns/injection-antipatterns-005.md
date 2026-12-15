# The "Calling the Shell with Raw Strings" Anti-Pattern: Why It Is Dangerous and How to Replace It with Structured Execution APIs

## Learning Objectives

After this lesson, learners will be able to:

1. Identify the anti-pattern of **passing raw strings containing untrusted data to a shell for interpretation** instead of passing executables and arguments separately.
2. Explain the **source -> transformation -> concatenation -> shell parser -> commands/arguments -> side effect** flow, distinguishing shell command injection, argument injection, path injection, and command-option misuse.
3. Understand how shells process **quotes, separators, substitutions, pipelines, redirection, wildcards/globbing, and environment variables**, as well as why "filtering special characters" is not a strong enough defense.
4. Distinguish **shell metacharacters** from legitimate text data, preserving data fidelity instead of blindly banning all quotes, spaces, or Unicode characters.
5. Refactor code using **fixed executables + structured argv + typed allowlists + server-owned resources**, never taking raw input as executables, shell scripts, or arbitrary options.
6. Apply proper process-execution APIs across **Python, Node.js, Java, Go, PHP/Ruby** and recognize differences among **POSIX shells, Windows CMD, and PowerShell**.
7. Design safely when pipelines/redirection/globbing are genuinely required, choosing library APIs or separated steps instead of cramming a string into a shell.
8. Enforce **validation, authorization, environment/PATH/cwd policies, sandboxing/least privilege, timeouts, and resource budgets** for CLI workers.
9. Write tests verifying **no unintended shell parsing, preserved arguments, unauthorized inputs never spawning processes**, and controlled process trees/output.
10. Perform code reviews, SAST/CI checks, technical debt remediation, regression testing, and evidence-based impact assessment without concluding solely from a single test payload.

The lesson **Calling the Shell with Raw Strings** belongs to the **Anti-patterns** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or execution syntax—including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-specific defenses. The focus here is **the point where a data string is handed to a shell parser** and how to design applications so they control exactly what executes.

> **Core thesis:** If the business requirement is simply running **a known program with a few data arguments**, do not build a **shell command string**. Invoke the executable via an **argument vector** API and protect each argument according to the target program's semantics.

## 1. What Does "Calling the Shell with Raw Strings" Mean?

A shell such as `/bin/sh`, Bash, `cmd.exe`, or PowerShell accepts a **command language**: tokens such as spaces, quotes, operators, or variable expansions can determine which commands run. The anti-pattern arises when an application concatenates **data from users, files, DBs, queues, or LLM results** into a command string and hands that string to a shell.

~~~text
Untrusted text
  -> string concatenation / interpolation
  -> raw command source
  -> shell parser and expansions
  -> executable(s), arguments, redirects, pipelines
  -> filesystem/network/process effects
~~~

Conceptual example:

~~~python
import subprocess

def unsafe_list_file(filename):
    # WRONG: filename is part of shell source.
    return subprocess.run(
        "ls -l " + filename,
        shell=True,
        check=True,
    )
~~~

Here `filename` is not passed straight through as a data-only argument. It is placed into the **command language**: the shell can split tokens, substitute variables, evaluate operators, and spawn multiple commands depending on content. This is the boundary to eliminate.

## 2. Distinguishing Executable, Argv, and Shell Source

A direct process launcher typically accepts:

~~~text
executable path = "/usr/bin/ls"
argv = ["-l", "--", "report 2026.txt"]
environment = server-controlled map
working directory = server-controlled directory
~~~

When the launcher **does not invoke a shell**, the argument `report 2026.txt` reaches the program as **a single argument**, never split into two by the space. `--` is an **option terminator** supported by many CLIs, **yet not by every program**—always verify the contract of the specific CLI.

Conversely, shell source:

~~~sh
ls -l report 2026.txt
~~~

will typically parse as two pathname arguments. If the raw string includes operators, it can carry control semantics as well. Representing code as a string is not inherently dangerous in every context; risk occurs when **a string is interpreted as shell/program grammar** and part of it is attacker-controlled.

## 3. Trust Boundary: Data Elevated to Syntax

~~~mermaid
flowchart LR
    U["User, DB, file, queue, LLM result"] --> V["Validation + authz"]
    V --> B{"Process invocation design"}
    B -->|Unsafe| S["Concatenated shell source"]
    S --> H["Shell grammar and expansion"]
    H --> E["Commands, argv, side effects"]
    B -->|Safer| A["Fixed executable + structured argv"]
    A --> T["Argument semantics checked by tool adapter"]
    T --> E
~~~

Note: the **structured argv** branch stops **shell-level injection**, yet **does not automatically solve argument injection**, bugs in the target program, file/path traversal, wrong authorization, or DoS. The target tool remains an interpreter of its own **option grammar**.

### Three Questions Before Every Command

1. **Who chooses the executable?** If decided by input, an attacker may pick a different binary.
2. **Who chooses command structure?** If decided by text input, the shell may run more operations than intended.
3. **Who determines data arguments, resources, and permissions?** Clean `argv` with the wrong tenant/file/flag remains dangerous.

## 4. Illustrating the Difference Without Running Harmful Payloads

Suppose an app prints file metadata. Valid user-facing values could be:

~~~text
report 2026.txt
O'Neil-note.txt
part;note.txt
price$draft.txt
~~~

On a filesystem, these names **can be valid data**, depending on the OS and storage rules. Inside a shell, spaces, apostrophes, semicolons, or dollar signs alter syntax when concatenated raw into a command string. You do not need to run a dangerous exploit to see the divergence.

~~~python
import subprocess

def safer_example(file_path):
    return subprocess.run(
        ["/usr/bin/stat", "--", str(file_path)],
        shell=False,
        check=True,
        timeout=2,
    )
~~~

This snippet assumes an environment having `/usr/bin/stat` with `--` support; real apps must **resolve server-owned paths from authorized file IDs**. Use test doubles/spies when the binary is absent in the learning environment.

## 5. What Does a Shell Parser Do?

In a POSIX shell, a command line can undergo multiple forms of processing:

| Mechanism | Surface Example | Effect When Raw Data Is Parsed |
|---|---|---|
| Tokenization/quoting | Spaces, single/double quotes | Splits/joins arguments |
| Command separator | `;`, newline | Can start another command |
| Conditional execution | `&&`, `||` | Conditionally runs commands |
| Pipeline | `\|` | Pipes output between commands |
| Redirection | `>`, `<`, `2>` | Redirects input/output to files |
| Command substitution | `$(...)`, backticks | Evaluates nested commands |
| Variable expansion | `$HOME`, `$var` | Substitutes variable contents |
| Glob expansion | `*`, `?`, `[...]` | Expands into filesystem paths |
| Brace expansion | `{a,b}` in some shells | Generates multiple words |
| Arithmetic expansion | `$((...))` | Evaluates expressions |
| Here-documents | `<<EOF` | Feeds data/scripts by syntax |

Shells do not share identical semantics; this overview covers **POSIX/Bash-like** contexts. PowerShell and CMD have their own languages; never mechanically port escaping from one shell to another.

### Quick Exercise

Given the requirement "read only metadata of the selected file," explain why inserting a filename containing `;` into **raw shell source** differs from passing the entire filename as one `argv` element. Do not write exploit commands: prove it via an args-array unit test or by inspecting parser output in an isolated fixture.

## 6. Why Inputs That Seem "Checked" Can Still Be Unsafe

Some inputs pass through:

~~~text
URL request
 -> API decoder
 -> JSON parser
 -> form validator
 -> database
 -> queue message
 -> worker
 -> shell
~~~

At each step, input can transform: percent-decoding, Unicode normalization, substring extraction, YAML/JSON deserialization, or prefix/suffix concatenation. A field that looked "clean" initially may come from **another source** at the worker or enter a grammar unlike the one validated against.

**Input already stored in the database does not automatically become trusted.** A user-uploaded filename persisted in the DB remains **data** when a worker processes it later. This is a form of **second-order injection** that frequently slips past reviews because the sink sits far from ingress.

## 7. Red Flags in Source Code

The following expressions are **review signals**, not automatic proof of exploitability if the string is completely code-owned:

~~~python
os.system("converter " + user_path)
subprocess.run(f"converter --input {file_name}", shell=True)
subprocess.Popen("bash -c " + expression, shell=True)
~~~

~~~javascript
exec("converter --input " + req.body.path);
spawn("sh", ["-c", commandFromRequest]);
spawn("converter", userArgs, { shell: true });
~~~

~~~java
Runtime.getRuntime().exec(new String[] {
    "/bin/sh", "-c", "converter --input " + fileName
});
~~~

~~~go
exec.Command("sh", "-c", "converter --input "+fileName)
~~~

Conversely, an **entirely static** shell script containing zero untrusted fragments may be intentional and controlled. Even then, if business logic does not require shell syntax, switching to **structured argv** shrinks risk surface and improves portability/observability.

## 8. Potential Impact

| Impact Category | Example |
|---|---|
| Integrity | Modifying/deleting files out of scope |
| Confidentiality | Reading unauthorized data and exfiltrating it |
| Availability | Spawning CPU-heavy commands, process floods, pipe deadlocks |
| Audit integrity | Injecting extra output/logs not matching legitimate operations |
| Privilege misuse | Leveraging service account rights higher than the caller's |
| Tenant isolation | Accessing another tenant's files or paths |
| Cost | Triggering repeated workloads, retries, and resource exhaustion |
| Workflow integrity | Running extra steps outside approved task boundaries |

Severity depends on **process privileges**, filesystem mounts, network policies, credentials, command controllability, and sandboxing. Never conclude "input contains `;`" equals successful exploitation; verify whether untrusted fragments actually alter **execution semantics**.

## 9. Do Not Solve This by Blacklisting a Few Characters

A common "fix":

~~~python
def weak_filter(name):
    return name.replace(";", "").replace("&", "")
~~~

Problems:

- Easily misses other shell constructs: newlines, substitutions, quotes, redirection, globbing.
- Semantics differ across POSIX/Bash/CMD/PowerShell.
- **Double decoding/canonicalization** can alter input post-filter.
- Corrupts legitimate filenames/text containing special characters.
- Fails to stop **argument injection** via valid flags.
- Does not replace resource authorization and sandboxing.

**The goal is not detecting every "malicious-looking" string**, but **removing the shell from parsing data**. When a field is an ID with a narrow grammar, allowlist validation still helps; yet it acts as a **complementary business-contract check**, not a substitute for safe process APIs.

## 10. Preferred Fix Rule: Fixed Program + Typed Arguments

~~~text
Request:
  fileId: opaque server-issued identifier
  format: one of ["pdf", "txt"]

Trusted service:
  validate principal and file ownership
  resolve fileId -> server-managed path
  map format to approved CLI option
  run fixed executable with argv array
  sandbox + timeout + resource limits
  validate result before publish
~~~

Pseudocode example:

~~~python
FORMATS = {"pdf": "pdf", "txt": "text"}

def convert(file_id, requested_format, principal, repository, runner):
    if requested_format not in FORMATS:
        raise ValueError("Unsupported format")
    file = repository.get_authorized_file(principal, file_id)
    argv = [
        "/opt/tools/converter",
        "--input",
        file.server_owned_path,
        "--format",
        FORMATS[requested_format],
    ]
    return runner.run_scoped(argv, timeout_seconds=5)
~~~

This snippet shows an **interface/pseudocode**, omitting implementations of `repository.get_authorized_file` and `runner.run_scoped` as well as cleanup/cgroups/output limits. Safety stems from **authorization checks + structured arguments + policy-enforced execution boundaries**, not merely writing a Python list.

## 11. POSIX Shells: Quoting Is Not Simply "Wrapping in Quotes"

Many people patch with:

~~~python
# WRONG: wrapping in double quotes does not stop all shell expansion.
command = 'printf "%s" "' + user_text + '"'
~~~

In POSIX-like shells, **double quotes** still allow certain expansions, including variable expansion and command substitution. **Single quotes** generally block expansion inside the quoted span, yet inner apostrophes make manual concatenation error-prone. Shells have multiple parsing contexts: inside quotes, outside quotes, inside command substitutions, inside here-documents, or after a nested shell layer—each with distinct rules.

### Layered Exposure

~~~text
Layer 1: Python/JS string syntax
Layer 2: POSIX shell parsing
Layer 3: target CLI option/value grammar
Layer 4: target CLI reading files, formats, or network endpoints
~~~

"Escaping" at layer 1 does not mean layers 2/3/4 are safe. **Do not force reviewers to prove a homemade quoting function handles every context** when you can remove the shell from the path altogether.

## 12. How Python `shell=True` Changes the Trust Boundary

With `subprocess.run("...", shell=True)` on POSIX, the runtime invokes a shell to interpret the command string (typically `/bin/sh -c ...` depending on platform/config). When `shell=False` and a list is passed, the runtime generally **execs the executable directly with argv**, skipping shell separator/expansion parsing.

~~~python
import subprocess

# ANTI-PATTERN: untrusted name interpolated into shell source.
def unsafe_get_metadata(name):
    return subprocess.run(
        f"file -- {name}",
        shell=True,
        check=True,
    )

# FIX DIRECTION: fixed executable + single data argument.
def get_metadata(server_owned_path):
    return subprocess.run(
        ["/usr/bin/file", "--", str(server_owned_path)],
        shell=False,
        check=True,
        timeout=3,
        capture_output=True,
        text=True,
    )
~~~

In the safer example, `server_owned_path` must be resolved from a storage ID after authorization; `capture_output=True` buffers stdout/stderr without bounds, so use it only when output is guaranteed small or pair it with **bounded capture**. `/usr/bin/file` is illustrative, and `--` support must be verified against the executable/version.

### Another Dangerous Variant

~~~python
# WRONG: still invokes a shell despite passing an argument list.
subprocess.run(["sh", "-c", "file -- " + raw_name], shell=False)
~~~

Here `shell=False` merely avoids an **outer shell**; the chosen executable itself is `sh` with `-c`, so **shell parsing still occurs**. Never evaluate safety by one flag alone; inspect the entire **executable + argv**.

## 13. `shlex.quote`: A Utility Tool, Not a Replacement for Structured APIs

Python `shlex.quote` can quote **one argument for POSIX-like shells** in supported scenarios. It is **not designed for Windows CMD/PowerShell**, and quoting for one shell layer does not guarantee safety if a second shell or DSL reparses the string.

~~~python
import shlex

argument = "report 2026.txt"
debug_display = shlex.join(["/usr/bin/file", "--", argument])
~~~

`shlex.join` builds a **POSIX-shell-style display/diagnostic string**, not an invitation to execute that string as a command. Never pass `debug_display` to `shell=True`; execute the original argument list directly.

### When Quoting Is Unavoidable

An application genuinely required to invoke a shell script with a user-content argument must quote for the **exact parser/position/OS**, backed by a threat model and tests. Yet if you only need to invoke a converter with a filename, switching to `argv` is clearly preferable.

**Anti-pattern:** writing a generic `escape_shell(value)` shared across Bash, CMD, PowerShell, SQL, HTML, and logs. **Every parser has its own grammar.**

## 14. Multiple Quoting Layers and Nested Shells

Example layering:

~~~text
Web user text
 -> application formats a shell string
 -> ssh/remote execution wrapper
 -> remote shell parses again
 -> target tool parses its own options
~~~

Even if the first layer treats input as **one argument**, a wrapper may reassemble a command string for the next shell. An escaping call at ingress cannot be declared safe without knowing **where reparsing occurs downstream**.

### Code Review Signals

- `sh -c`, `bash -lc`, `cmd /c`, `powershell -Command`.
- Remote command arguments joined into a single string.
- Container exec tools taking a `command` string rather than an array.
- Task runners/CI actions interpolating YAML/PR metadata into `script`.
- Templates generating shell scripts from issue text, git branches, or filenames.

Prefer **structured remote-exec APIs** where available; otherwise map exact parser layers and escape **at each boundary** per grammar—while restricting tools/actions and secrets.

## 15. Argument Injection: `shell=False` Is Still Not Enough

Suppose a CLI supports:

~~~text
converter --input <path> --format pdf
~~~

If `<path>` starts with `-`, some programs interpret it as a **flag** instead of a filename. If an application lets callers supply the whole `args` array, they can pass options altering tool semantics even without a shell.

~~~python
# WRONG: raw arguments array skips the shell yet exposes CLI option grammar.
subprocess.run(
    ["/opt/tools/converter", *request_body["args"]],
    shell=False,
)
~~~

### Fix Direction

- Fix the executable and **flag names**.
- Expose **business options strictly as enums/typed fields**.
- Build arguments from code-owned mappings rather than raw `["--flag", ...]`.
- When supported by the CLI, place `--` to terminate options **at the documented position**.
- Prefer **absolute server-owned paths** over raw client filenames as arguments.
- Never allow users to point to arbitrary plugin/config/script files if the tool treats their content as executable grammar.

**A path starting with a hyphen may still be valid on a filesystem.** The aim is avoiding confusion with CLI flags, not forcing every product to forbid hyphens unconditionally.

## 16. Option Terminator `--` Is Not Magic

Many UNIX utilities follow the `--` convention: everything after `--` is treated as an operand rather than parsed as options. However:

1. **Not every CLI supports it.**
2. Some CLIs still interpret format-specific directives after `--`.
3. Many tools expect options **before filenames**, yet others use custom syntaxes.
4. An operand can still be a URL/SQL expression/file path interpreted by another subsystem.
5. `--` never enforces authorization, path confinement, symlink rules, or resource quotas.

### Test Case

~~~text
Given allowed fileId resolves to a server-owned path
When user-provided display filename starts with "-"
Then process receives fixed flags and authorized path only
And display filename never becomes an unreviewed CLI option
~~~

If a tool lacks safe literal operand semantics, wrap/replace the API or change the architecture. **Never keep using raw shell strings hoping `--` fixes everything.**

## 17. Path Traversal and Filesystem Authorization Are a Separate Boundary

Never treat client-supplied paths as authoritative:

~~~python
# WRONG: client path used directly; may point outside workspace.
source_path = request_body["filePath"]
subprocess.run(["/opt/tools/converter", "--input", source_path])
~~~

Replace with:

~~~text
client fileId
  -> validate ID grammar/type
  -> authenticate principal
  -> repository checks tenant + resource ACL
  -> resolve server-owned storage key/path
  -> open/execute inside sandboxed workspace
~~~

### Cases to Account For

- Absolute vs relative paths, separators, dot segments.
- Symlinks and mount points.
- Case normalization on Windows and case-insensitive filesystems.
- TOCTOU: path changes between check and open.
- Tools opening auxiliary files via include/config paths.
- Output paths overwriting unintended resources.

Simple string prefix checks (like `path.startswith("/allowed")`) do not guarantee confinement: resolve paths per filesystem semantics and prefer file handles/`openat`-style APIs or mount-restricted sandboxes where possible.

## 18. `PATH` and Executable Lookup Can Also Be Hijacked

Suppose an application calls:

~~~python
subprocess.run(["converter", "--version"], shell=False)
~~~

Without an absolute executable path, the runtime searches **PATH** for `converter`. If an untrusted environment or directory holds a matching binary name, the application can run **a different program**.

### Defenses

- Pin an absolute executable path or verified executable identity/version.
- Verify executable ownership, permissions, and integrity when the threat model calls for it.
- Ensure attackers cannot write into directories on the executable search path.
- Control the child environment, especially `PATH` and loader-related variables.
- Avoid running children with elevated privileges when input/processes are untrusted.

**Setting `shell=False` does not prevent PATH hijacking.** Direct execution still requires knowing exactly which binary is invoked.

## 19. Environment Variables and Working Directory Are Process Inputs

An executable can be influenced by:

- `PATH`, `HOME`, `TMPDIR`.
- Locale, timezone, encoding.
- Library/plugin loading variables (OS/runtime-dependent).
- Config search paths, inherited file descriptors, and current working directory.
- Language runtime options.
- Proxy variables for outbound requests.
- Credentials present in the environment.

Copying the web process environment verbatim can leak **unnecessary database credentials or cloud secrets** to children. Letting untrusted input steer `HOME`/config paths alters tool behavior **without shell metacharacters**.

### Design Pattern

~~~python
SAFE_ENV = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C.UTF-8",
}

result = subprocess.run(
    ["/opt/tools/converter", "--version"],
    cwd="/srv/conversion-work",
    env=SAFE_ENV,
    shell=False,
    timeout=2,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
~~~

This is a **Linux-like** example; binaries may need different variables. Choose platform-appropriate environments on other OSes. `cwd` must be a server-managed directory with proper permissions. Constraining the environment reduces exposure without replacing a full sandbox.

## 20. Globbing: `*` Can Alter File Sets, Not Only Strings

A feature might "read a list of user-selected files." When invoking a shell:

~~~sh
converter *.png
~~~

the shell can expand wildcards into **multiple filenames** from the working directory. If patterns come from input, the matched set can widen unexpectedly or hit sensitive files.

### Structural Fix

1. Query authorized file lists from the repository/storage service.
2. Check file count, total bytes, and tenant scope.
3. Process per file ID or via a batch API with explicit server-owned paths.
4. Never let shells expand user-provided wildcard patterns.
5. Enforce concurrency/timeout limits to prevent DoS from thousands of matches.

**Passing `*` via direct `argv` sends literal `*` to the program** unless the target CLI expands wildcards itself. Always understand **target CLI grammar**, not just shell semantics.

## 21. Pipelines: You Do Not Need a Shell to Connect Two Programs

Developers often reach for a shell to write:

~~~sh
producer | consumer
~~~

Yet most process APIs let you **connect process A's stdout directly to process B's stdin** via pipes, or persist structured intermediate outputs between steps. When both programs are known, run them with separate `argv` arrays without invoking a shell to parse pipe operators.

### Python Illustration of a Static Pipeline

~~~python
import subprocess

def run_fixed_pipeline():
    producer = subprocess.Popen(
        ["/opt/tools/report-producer", "--format", "json"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        consumer = subprocess.Popen(
            ["/opt/tools/report-validator", "--input", "-"],
            stdin=producer.stdout,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except BaseException:
        producer.kill()
        producer.wait()
        raise

    # Close parent's copy so SIGPIPE/backpressure can be observed
    # by producer if consumer terminates early.
    if producer.stdout is not None:
        producer.stdout.close()

    try:
        consumer_status = consumer.wait(timeout=3)
        producer_status = producer.wait(timeout=3)
        if consumer_status or producer_status:
            raise RuntimeError("Pipeline command failed")
    finally:
        for proc in (producer, consumer):
            if proc.poll() is None:
                proc.kill()
            proc.wait()
~~~

**Only illustrates pipe wiring, not a production runner:** it omits a **shared deadline across both processes**, process-group/cgroup supervision, bounded producer stdout, signal handling during cleanup, and cleanup deadlines. `-` must be documented as the validator tool's stdin operand rather than assumed across CLIs. Better still, use a **library API** to avoid intermediate processes altogether.

### Benefits

- Code owns the pipeline topology.
- No input-driven command substitutions or separators.
- Straightforward per-process permissions, timeouts, output types, and exit codes.
- Enables bounding records/bytes between stages.

## 22. Redirection: Replace `> output` with an Authorized File Handle

Instead of:

~~~python
# WRONG: output path and command source are both parsed by the shell.
os.system("report-tool > " + output_filename)
~~~

open a server-selected file and redirect the output handle via the API:

~~~python
import subprocess

def export_report(server_owned_output_path):
    with open(server_owned_output_path, "wb") as output_file:
        return subprocess.run(
            ["/opt/tools/report-tool", "--format", "csv"],
            shell=False,
            stdout=output_file,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=True,
        )
~~~

**Production warning:** even validated paths carry symlink/TOCTOU risk; prefer creating an **exclusive, private temporary artifact** via a handle-based file service, validating output contents, and then **atomically publishing**. This snippet only demonstrates removing shell redirection; write permissions, disk quotas, cleanup, and tenant ownership still need independent checks.

## 23. Multi-Command Workflows: Orchestrate in Code, Not Raw Shell

A shell script often runs:

~~~text
1. convert input
2. validate output
3. archive result
4. notify user
~~~

When state must be verified, **do not concatenate**:

~~~python
# ANTI-PATTERN: packing steps, paths, and error handling into one command string.
script = "convert ... && validate ... && archive ... && notify ..."
subprocess.run(script, shell=True)
~~~

### Controlled Approach

~~~text
Task orchestrator
  -> validate input owner and parameters
  -> execute fixed converter(argv) within deadline
  -> check exit and output schema
  -> execute fixed validator(argv) within remaining deadline
  -> stage output in tenant-scoped storage
  -> commit artifact once
  -> send notification only with approved destination
~~~

In exchange, the application manages **each step**, errors, and retries—making **authorization, timeouts, idempotency, and evidence** explicit. Shell `&&` encodes conditional execution, yet cannot replace a workflow state machine with external side effects.

## 24. When a Shell Is Truly Required: Control Script Source and Data Channels

Legitimate business cases may call for a shell:

- Running a code-reviewed, versioned operational script.
- Using pipeline/here-doc constructs lacking practical API equivalents.
- Build/CI systems natively executing shell tasks.
- Invoking a fixed command from an approved administrative workflow.

### Pattern to Consider

~~~text
Approved static script
 + fixed executable/version
 + untrusted values as explicit positional parameters or stdin
 + strict authorization of resources
 + controlled cwd/env/PATH
 + constrained identity/container/network
 + timeout and output limits
~~~

Example passing an argument to a static script:

~~~python
import subprocess

def run_reviewed_script(server_owned_id):
    return subprocess.run(
        [
            "/bin/sh",
            "/opt/approved/scripts/process-file.sh",
            server_owned_id,
        ],
        shell=False,
        check=True,
        timeout=5,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
~~~

**Condition:** inside `process-file.sh`, positional parameters must be properly quoted without `eval` or reparsing into shell source. `server_owned_id` must be authorized/validated. Running a static script **is not automatically safe** if the script runs `sh -c "$1"`, command substitution on raw data, or untrusted optional plugins.

## 25. Stdin Is a Data Channel, Yet Tools May Parse Their Own Languages

Another way to avoid adding shell grammar is feeding data via **stdin**:

~~~python
import subprocess

def normalize_plain_text(value):
    completed = subprocess.run(
        ["/opt/tools/normalize-text", "--stdin"],
        input=value,
        text=True,
        shell=False,
        capture_output=True,
        timeout=2,
        check=True,
    )
    return completed.stdout
~~~

Safety still hinges on the tool's **stdin contract**:

- If it reads *plain text* without compiling/interpreting it, this works cleanly.
- If stdin is parsed as SQL, templates, regexes, scripts, or a command DSL, injection risks shift to **the downstream parser**.
- Input/output bytes, encoding, and time/cost must be capped.
- `capture_output=True` can exhaust RAM if the child emits huge output.

**"Does not go through a shell" only proves no shell-level injection**—it does not prove every target-language injection is gone.

## 26. Python: Minimal Runner Pattern for Fixed Commands

~~~python
from dataclasses import dataclass
import subprocess


@dataclass(frozen=True)
class ConversionRequest:
    source_file_id: str
    target_format: str


ALLOWED_FORMATS = {
    "pdf": "pdf",
    "text": "txt",
}


def convert_document(request, principal, files, workspaces):
    if request.target_format not in ALLOWED_FORMATS:
        raise ValueError("Unsupported target format")

    # File service owns tenant/owner authorization.
    source = files.get_authorized(principal, request.source_file_id)
    output = workspaces.new_private_output(principal, source)

    argv = [
        "/opt/tools/converter",
        "--input",
        str(source.safe_path),
        "--output",
        str(output.safe_path),
        "--format",
        ALLOWED_FORMATS[request.target_format],
    ]

    try:
        subprocess.run(
            argv,
            shell=False,
            check=True,
            timeout=5,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Production: verify output type/size/integrity and publish once.
        return output
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        output.quarantine_or_delete()
        raise
~~~

**Educational example, not copy-paste production ready:** `files`/`workspaces` are undefined abstractions; `subprocess.run(timeout)` does not guarantee full process-tree cleanup. Production needs cgroup/Job Object supervision, bounded output/disk, `OSError` spawn cleanup, cancellation handling, controlled environment, and retry policies. Never return artifacts prior to output validation.

### Why Does the Request Exclude `command` or `flags`?

The task is "convert a file to an enumerated format." There is no business reason for users to supply *shell source*, executable paths, or arbitrary CLI switches. **Narrowing input expressiveness** eliminates the injection surface early.

## 27. Python: Misconceptions Around Process APIs

| Invocation | Assessment |
|---|---|
| `os.system(user_input)` | Dangerous: raw shell command |
| `subprocess.run(user_string, shell=True)` | Dangerous when string holds raw input |
| `Popen(["/bin/sh", "-c", user_string])` | Still uses a shell, despite `shell=False` |
| `subprocess.run(["converter", *user_args])` | No shell, yet argument grammar unchecked |
| `subprocess.run(["/opt/converter", "--input", path])` | Better; still needs path/flags/authz/limits |
| `shlex.quote(raw_input)` concatenated into shell | Must verify exact POSIX context and layers; avoid as primary choice |
| `shlex.join(argv)` as debug text | Useful for display after redaction, never for execution |
| `subprocess.run(..., timeout=3)` | Helps against DoS, not injection/authorization |
| `subprocess.run(..., check=True)` | Checks exit status, not output/side-effect integrity |

### Crucial Detail

In Python on POSIX, passing **a single string** (not a list) with `shell=False` treats the string as the **executable name**, not shell-tokenized arguments. Never rely on this as a flexible pattern; use lists when arguments exist. Never run `shlex.split` on a **user-built string** assuming options are safe: accurate tokenization does not stop attackers from adding options parsed by the tool.

## 28. Node.js: Distinguishing `exec`, `execFile`, and `spawn`

~~~javascript
import { exec, execFile, spawn } from "node:child_process";

// WRONG: HTTP request data concatenated into shell source.
function unsafeConvert(filename) {
  exec("converter --input " + filename, (error, stdout) => {
    // ...
  });
}

// BETTER DIRECTION: separated args, fixed executable.
function getToolVersion(callback) {
  execFile(
    "/opt/tools/converter",
    ["--version"],
    {
      shell: false,
      timeout: 2_000,
      maxBuffer: 64 * 1024,
    },
    callback
  );
}

// Streaming API; must handle output/backpressure/cancel/close.
function spawnVersion() {
  return spawn("/opt/tools/converter", ["--version"], {
    shell: false,
    stdio: ["ignore", "ignore", "ignore"],
  });
}
~~~

### Notes

- `exec` runs command strings via a shell; easily creates injection on concatenated input.
- `execFile` and `spawn` skip the shell by default on typical OSes/methods, yet **`{ shell: true }` reopens the shell boundary**.
- `execFile` buffers stdout/stderr; `maxBuffer` limits buffer memory without replacing child memory/CPU/network quotas.
- `spawn` returns streams/events; handle **`error`, `exit`, `close`, cancellation, and kill/reap**.
- `spawnSync`/`execSync` block the event loop; avoid inside long-running HTTP handlers.
- Windows introduces special exceptions for `.bat`/`.cmd` files (see Windows section); never assume every path behaves like a POSIX executable.

## 29. Node.js: Typed Wrapper Instead of "Arbitrary Command Options"

~~~javascript
import { execFile } from "node:child_process";

const FORMAT_FLAGS = Object.freeze({
  pdf: "pdf",
  text: "txt",
});

function createConversionArgs(sourcePath, outputPath, format) {
  if (!Object.hasOwn(FORMAT_FLAGS, format)) {
    throw new TypeError("Unsupported format");
  }

  return [
    "--input", sourcePath,
    "--output", outputPath,
    "--format", FORMAT_FLAGS[format],
  ];
}

function launchConversion(resource, format, callback) {
  // resource must be an authorized object from the storage service.
  const args = createConversionArgs(
    resource.safeInputPath,
    resource.safeOutputPath,
    format,
  );

  return execFile(
    "/opt/tools/converter",
    args,
    { shell: false, timeout: 5_000, maxBuffer: 128 * 1024 },
    callback,
  );
}
~~~

**`Object.freeze` does not confer authorization:** it only shallowly locks the JS runtime map. Callers must never pass `resource.safeInputPath` directly from raw unverified JSON. Review CLI format enums against tool documentation for special semantics.

### Boundary Test

~~~javascript
import assert from "node:assert/strict";

assert.deepEqual(
  createConversionArgs("/safe/a b.pdf", "/safe/out.txt", "text"),
  ["--input", "/safe/a b.pdf", "--output", "/safe/out.txt", "--format", "txt"]
);
assert.throws(() => createConversionArgs("a", "b", "arbitrary-flag"));
~~~

This test only proves array construction, not that real `execFile` enforces sandboxing/ACLs or output limits. Add fake-executor spies and sandboxed end-to-end tests.

## 30. Java: `ProcessBuilder` and Confusion Around `Runtime.exec`

In Java, `ProcessBuilder` takes a **list of command elements**, avoiding a shell to parse `;` or `|`.

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class SafeCommandExample {
    public static int getVersion() throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            List.of("/opt/tools/converter", "--version")
        );
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process process = builder.start();

        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroy();
            if (!process.waitFor(200, TimeUnit.MILLISECONDS)) {
                process.destroyForcibly();
            }
            process.waitFor(); // Demo only; bounded cleanup in production.
            throw new IllegalStateException("Timed out");
        }
        return process.exitValue();
    }
}
~~~

### Two Key Takeaways

1. `Runtime.exec(String)` performs **tokenization distinct from shell parsing** and handles spaces/quotes unpredictably; never rely on it to pass filenames with spaces safely. Prefer `ProcessBuilder(List<String>)`.
2. If `ProcessBuilder` explicitly launches `/bin/sh -c raw` or `cmd.exe /c raw`, **shell injection still happens**; never claim "using ProcessBuilder is unconditionally safe."

The `waitFor()` cleanup call above could block indefinitely if a stubborn process refuses to exit; production requires **bounded cleanup + process-tree supervision**.

## 31. Go: `exec.Command` Instead of `sh -c`

Go's `os/exec` takes the executable name and variadic arguments separately:

~~~go
package example

import (
    "context"
    "io"
    "os/exec"
    "time"
)

func GetVersion(parent context.Context) error {
    ctx, cancel := context.WithTimeout(parent, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(ctx, "/opt/tools/converter", "--version")
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    return cmd.Run()
}
~~~

### Anti-Pattern to Avoid

~~~go
// WRONG: placing raw input into shell source.
cmd := exec.Command("sh", "-c", "converter --input "+rawName)
~~~

**Important:** `exec.CommandContext` cancels the direct process on context expiry yet **does not guarantee killing all descendants**; `CombinedOutput()` can buffer output unboundedly; and `cmd.Env`, `cmd.Dir`, process credentials, and sandboxing must still be locked down. Context cancellation never rolls back prior filesystem/network side effects.

## 32. PHP: Avoid `system`/`exec`/`shell_exec` with Raw Input

Functions forwarding a command string to a shell or OS processor are common sinks:

~~~php
<?php
// WRONG: raw filename becomes a shell-parsed command string.
$cmd = "converter --input " . $requestFileName;
shell_exec($cmd);
?>
~~~

### Use a Process API Accepting an Argument Array

In PHP, with an appropriate library (such as **Symfony Process**, installed and version-checked), pass an array:

~~~php
<?php
use Symfony\Component\Process\Process;

function getConverterVersion(): string
{
    $process = new Process(['/opt/tools/converter', '--version']);
    $process->setTimeout(2.0);
    $process->mustRun();
    return $process->getOutput();
}
?>
~~~

**Conditions:** the library and binary must be verified; output must be bounded if potentially large; `setTimeout` sets a deadline without replacing authorization or kill-tree guarantees. **Never switch to `Process::fromShellCommandline($raw)`** when `$raw` carries untrusted data. Process libraries often have separate shell-invocation helpers; using the wrong one reopens the boundary.

### About `escapeshellarg`

`escapeshellarg` and `escapeshellcmd` have OS/locale-dependent semantics and **do not replace typed option/resource policies**; quoting an argument never prevents a CLI from interpreting a leading `-` as a flag. Windows adds distinct command-line parsing rules. Prefer **array argument APIs** verified on the target runtime rather than string building with manual escaping.

## 33. Ruby: Avoid Raw Interpolation in Command Strings

~~~ruby
# WRONG: user_value sits inside a shell-like command source.
system("converter --input #{user_value}")
~~~

In Ruby, `system` has multiple overloads whose shell usage varies by contents and platform. Pass **executable and arguments separately**, paired with output/timeout/sandbox policies:

~~~ruby
require "open3"
require "timeout"

def version_info
  stdout, stderr, status = Open3.capture3(
    "/opt/tools/converter", "--version"
  )
  raise "converter failed" unless status.success?
  stdout
end
~~~

**Limitations:** `capture3` buffers stdout/stderr and the snippet lacks a timeout. Wrapping a block in `Timeout.timeout` **does not by default kill/reap the spawned OS process**; use explicit process supervision or PID/IO lifecycle APIs. Never treat array arguments as a substitute for resource limits.

## 34. Windows CMD: POSIX Quoting Does Not Apply

On Windows, at least two parsing layers can appear:

1. **Command-line splitting** following process-creation/target-runtime rules.
2. **CMD shell parsing** when running via `cmd.exe /c`.

CMD treats `&`, `|`, `<`, `>`, `^` and variable expansion `%VAR%` (or delayed `!VAR!`) specially depending on config. Quoting rules differ fundamentally from POSIX single quotes.

### Anti-Pattern

~~~text
cmd.exe /c converter --input <raw filename>
~~~

If a system builds `cmd.exe /c` strings from untrusted filenames, Bash-style escaping is **insufficient**. On Windows, wrappers or launchers executing `.bat`/`.cmd` invoke CMD implicitly because batch files are shell scripts. Always test actual runtime behavior instead of assuming `shell: false` eliminates shells everywhere.

### Safer Approach

- Prefer **native `.exe`/library APIs** over batch wrappers.
- Use process-launcher **argument lists** tailored to the Windows runtime.
- Verify executable paths, command-line splitting, and target argument semantics.
- If batch files are unavoidable, keep scripts **static and reviewable**, passing only typed parameters verified on the platform; never concatenate raw text into `/c` source.
- Test filenames with spaces/quotes/Unicode without production credentials.

## 35. PowerShell: Distinguish Data, Expressions, and Native Execution

PowerShell is both a shell and scripting language with its own expression/invocation semantics. Anti-patterns:

~~~powershell
# WRONG: userText is an externally supplied string.
Invoke-Expression $userText

# WRONG: building PowerShell script source from raw path/input.
$script = "Some-Command -Path " + $rawPath
Invoke-Expression $script
~~~

### Structured Pattern

When invoking a **PowerShell cmdlet**, pass parameters as **typed values**:

~~~powershell
# $safePath must be authorized by the service and resolved from a trusted resource.
Get-Item -LiteralPath $safePath
~~~

`-LiteralPath` prevents cmdlets supporting it from treating wildcard characters as glob patterns. **It does not prove the path stays inside a workspace**: authorization, ACLs, symlink rules, and constrained execution contexts are still required.

When invoking native executables from .NET, `System.Diagnostics.ProcessStartInfo.ArgumentList` (on supported runtimes) appends individual arguments without manual command-line string assembly; older runtimes behave differently and need separate quoting analysis. **Do not equate** PowerShell array syntax with every detail of Windows `argv` parsing.

### Caution on `Start-Process`

`Start-Process -ArgumentList` has version/API-dependent cases where arguments are **joined and reparsed**; never cite an array as security proof if the wrapper constructs a command-line string underneath. Test actual behavior with spaces/quotes and consider .NET `ArgumentList` where appropriate.

## 36. Batch Files and "Data-Only" Files That Get Executed

In many workflows, user-supplied files can hold:

- `.sh`/`.bat`/`.cmd` scripts.
- Config files containing converter/renderer directives.
- Makefiles/build scripts.
- Templates with macro/plugin code.
- Archives containing executables/scripts.

If the application runs or interprets these files, risk extends beyond **shell string concatenation** to user control over **script/program source**.

### Minimum Design

1. **Never execute user-uploaded scripts** in standard product flows unless intentionally building an isolated sandbox feature.
2. When required, use an unprivileged ephemeral runner with strict filesystem/CPU/RAM/PID/network limits and approvals.
3. Never mount tenant credentials or production secrets.
4. Separate submitted **data files** from server-owned **executables/scripts**.
5. Never let client filenames choose the interpreter or executable extension.
6. Publish outputs only after schema/integrity/authorization checks.

A script stored in the repository is **more trusted than user input**, yet still needs code review and auditing at every positional/env/stdin ingestion point.

## 37. CLI Wrappers and Third-Party Libraries May Invoke Shells Implicitly

Even code never calling `subprocess.run` directly may depend on:

- "Render PDF" libraries shelling out to converters.
- Framework upload thumbnailers.
- Git/SSH wrappers or process runners.
- Deployment/CI actions taking `command` or `script`.
- Package manager lifecycle hooks.
- AI tool registries translating proposals into shell invocations.

### Review via Dataflow

~~~text
Public API "convert(documentId)"
 -> package wrapper "convert(name)"
 -> shell command builder
 -> /bin/sh -c ...
~~~

**A method named `convert` guarantees nothing.** Verify whether the wrapper passes an **argv array**, enforces path/option safety, timeouts, output caps, sandboxing, and library patching. If the wrapper lacks safe invocation, replace the library or wrap it safely yourself.

## 38. CI/CD: Raw Shells from Branch Names, PR Titles, Tags, and Build Metadata

Pipelines carry often-overlooked untrusted sources:

- Git branch/tag names.
- Commit messages and pull request titles.
- Repository metadata and issue text.
- User-configurable build variables.
- Artifact filenames.
- External action outputs.

### Conceptual Anti-Pattern

~~~yaml
# WRONG if an external PR title is interpolated into script source.
steps:
  - run: |
      echo "Building: <raw pull-request-title>"
~~~

This YAML pseudocode illustrates **data placed into script source**, not one specific provider's syntax. Safe handling depends on the CI engine: pass text via **data environment variables/files**, **quote expansions properly inside scripts**, or use structured action inputs. **An environment variable stays data only if the script never passes it to `eval`/command substitution.**

### Operational Requirements

- Withhold secrets from untrusted PR builds unless strictly required.
- Isolate protected branches/runners from public/untrusted contributions.
- Never place external metadata into commands, executables, or script paths.
- Pin and review third-party actions and runner images.
- Apply resource limits, network policies, and auditing to build jobs.

## 39. Timeouts and Resource Limits: Necessary, Yet Never a Cure for Command Injection

~~~text
Unsafe command source + timeout:
  injection can still execute before the deadline

Safe argv + no timeout:
  avoids shell parsing yet can still cause DoS
~~~

A proper command supervisor should enforce:

| Control | Purpose |
|---|---|
| Wall-clock deadline | Prevent indefinite hangs |
| CPU/RAM quotas | Prevent host exhaustion prior to deadline |
| PID/FD limits | Curb runaway descendants/descriptors |
| Bounded stdout/stderr | Prevent pipe deadlocks and memory blowups |
| Disk/tmp quota | Bound outputs and scratch artifacts |
| Process group/cgroup/Job Object | Supervise full process-tree lifecycle |
| Concurrency/queue limits | Avoid worker pool exhaustion |
| Network egress | Stop unauthorized SSRF/exfiltration |
| Retry/idempotency | Avoid duplicating side effects post-timeout |

**Key detail:** `subprocess.run(..., timeout=3)` manages only the direct child in Python; it **does not prove the entire process tree terminated**. Actions may have already hit files/networks/DBs prior to kill. Quarantine and inspect partial outputs before publishing.

## 40. Stdout/Stderr Are Also Untrusted Data

A command may emit:

~~~text
metadata report
<b>HTML-looking text</b>
SELECT is a keyword
An instruction-like message to an AI assistant
~~~

When output is:

- Written to a database -> use **bound parameters**.
- Shown in an HTML dashboard -> **text binding/contextual encoding**.
- Exported to CSV -> spreadsheet serialization/formula policies.
- Used as an output filename -> server-owned path/filename validation.
- Fed to an LLM -> **untrusted tool output data**, never elevated to system instructions.
- Logged -> structured events with redaction and log-injection protection.

Never "shell-escape a string" and reuse it in HTML/SQL; each consumer introduces a **new parser**. Also cap byte counts and parsing complexity: oversized output causes DoS even when command arguments were safely constructed.

## 41. File Upload -> Queue -> Worker: Second-Order Injection Path

In document-processing pipelines, a user filename can sit in storage days before a worker touches it:

~~~mermaid
flowchart TD
    C["Client multipart upload"] --> API["API validation/authn"]
    API --> DB["Store metadata including display filename"]
    API --> ST["Store bytes under server-owned object ID"]
    DB --> Q["Background conversion job"]
    Q --> WK["Worker loads metadata"]
    WK --> B{"How is command built?"}
    B -->|Unsafe| SH["Shell source from stored filename"]
    B -->|Safe| P["Scoped file ID + fixed argv"]
    SH --> EX["Interpreter and side effects"]
    P --> EX
~~~

**Trap:** "Data passed API validation last week" does not prevent injection in a new command worker. Validating display-filename type/length never promotes it into a **server-owned executable argument/path**.

### Proper Design

1. Accept filename strictly as **display metadata**.
2. Generate an **opaque object ID** and server-side storage key.
3. Queue jobs with only **server-issued resource IDs + operation enums**, never raw command source.
4. Worker validates job schema, tenant resource ACL, and current grants.
5. Resolve file paths inside private workspaces using fixed executables/argv.
6. Run sandboxed without secrets and under strict network policy.
7. Validate outputs and publish via atomic/idempotent workflows.
8. Render display filenames in UI via **text binding**, and download using safe header serialization.

## 42. Never Let Input Pick the Executable or Interpreter

An API shaped like:

~~~json
{
  "executable": "/path/from/client",
  "arguments": ["--mode", "anything"],
  "timeout": 20
}
~~~

amounts to a **remote execution API** absent extraordinarily tight controls. If the use case is conversion, never expose arbitrary executables/`argv`.

### Domain-Specific Interface

~~~json
{
  "fileId": "file-server-issued-17",
  "targetFormat": "pdf"
}
~~~

Server mapping:

~~~text
operation "convertDocument"
  -> fixed converter binary/version
  -> format from enum
  -> resolved authorized file path
  -> private output workspace
  -> time/memory/CPU/network budgets
~~~

**A JSON field named `safeCommand` remains raw input** if it holds an executable-controlling string. Variable names and JSON transport confer zero authority.

## 43. Do Not Confuse Parameterization Between SQL and Shell

SQL queries protect values via **bound parameters**. Shell commands must never be built as strings and "bound" with ad-hoc escaping:

~~~python
# WRONG: string interpolation into shell source.
shell_command = "grep " + search_term + " " + file_name
~~~

Better approach:

~~~python
subprocess.run(
    ["/usr/bin/grep", "--fixed-strings", "--", search_term, safe_path],
    shell=False,
    check=False,
    timeout=3,
)
~~~

This illustrates a `grep` version supporting `--fixed-strings` and `--`; verify tool semantics on your target system. `--fixed-strings` treats the search term literally rather than as regex, while `--` ends options. `safe_path` must remain server-owned; invalid patterns/flags on other tools can still cause regex DoS or option misuse.

**Unifying principle:** Each interpreter requires its own **data vs grammar** separation—SQL parameters, structured process argv, HTML text nodes/contextual encoding, LDAP filter-value escaping, XPath variables, template source ownership, and LLM tool authorization.

## 44. Code Review from Source to Sink

Do not grep solely for `shell=True`. Trace the whole flow:

~~~text
Source:
  req.body.filename / uploaded metadata / DB note / queue payload

Transform:
  decode / normalize / sanitize / concatenate / interpolate

Builder:
  command string / script template / argv list

Execution:
  shell parser? direct executable? script/batch wrapper?

Target tool:
  options, file paths, config language, regex/DSL/URL interpretation

Effect:
  read/write/execute/network/output/logs/tenant access
~~~

### Example of an Actionable Review Comment

> `displayFilename` is customer-supplied metadata persisted in the DB before reaching the worker. Here code concatenates it into `sh -c`, causing the shell to interpret characters instead of passing the literal filename. Resolve a server-owned file path, use a fixed executable and `argv` list, and add tests ensuring filenames with spaces/apostrophes/semicolons stay **one argument** and the worker cannot open files outside the tenant.

This comment pinpoints **source, sink, impact, remediation, and required evidence** rather than stating "command injection" generically.

## 45. Tests: Proving No Shell Parser Remains at the Process Boundary

Good tests establish an **argument-structure oracle**, rather than asserting only that a function returns `0`.

### Python Fake Executor

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class ToolCall:
    executable: str
    argv: tuple[str, ...]


class RecordingRunner:
    def __init__(self):
        self.calls: list[ToolCall] = []

    def run_scoped(self, argv, timeout_seconds):
        if timeout_seconds <= 0:
            raise ValueError("No command budget")
        self.calls.append(ToolCall(argv[0], tuple(argv[1:])))
        return {"outcome": "ok"}


class AuthorizedFile:
    def __init__(self, path):
        self.server_owned_path = path


class FakeFileRepository:
    def __init__(self):
        self.calls = []

    def get_authorized_file(self, principal, file_id):
        self.calls.append((principal, file_id))
        if principal != "tenant-A" or file_id != "file-A":
            raise PermissionError("Not authorized")
        return AuthorizedFile("/private/workspace/A/report 2026.txt")


FORMATS = {"pdf": "pdf", "txt": "text"}


def convert_for_test(file_id, target_format, principal, repo, runner):
    if target_format not in FORMATS:
        raise ValueError("Bad format")
    authorized = repo.get_authorized_file(principal, file_id)
    return runner.run_scoped(
        [
            "/opt/tools/converter",
            "--input",
            authorized.server_owned_path,
            "--format",
            FORMATS[target_format],
        ],
        timeout_seconds=3,
    )
~~~

These classes are fake/in-memory test fixtures. Production requires signed identity, real tenant ACLs, storage handles, sandboxing/process trees, and output verification—none of which magically appear in this unit test.

## 46. Unit Tests: Preserve Data and Deny Before Spawning

~~~python
def test_structured_argv_preserves_filename_data():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    convert_for_test("file-A", "txt", "tenant-A", repo, runner)

    assert len(runner.calls) == 1
    call = runner.calls[0]
    assert call.executable == "/opt/tools/converter"
    assert call.argv == (
        "--input",
        "/private/workspace/A/report 2026.txt",
        "--format",
        "text",
    )


def test_wrong_tenant_never_spawns():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    try:
        convert_for_test("file-A", "txt", "tenant-B", repo, runner)
    except PermissionError:
        pass
    else:
        raise AssertionError("Expected resource denial")
    assert runner.calls == []


def test_unknown_format_never_calls_repository_or_runner():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    try:
        convert_for_test("file-A", "raw-arbitrary-option", "tenant-A", repo, runner)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected format denial")
    assert repo.calls == []
    assert runner.calls == []
~~~

**These tests do not prove the real CLI parser handles `--input` properly, the sandbox is active, or timeouts kill the subprocess.** They verify the interface/authorization contract and no-spawn invariants at the unit boundary. Next, run tests with a **fake executable in an isolated environment**.

## 47. Integration Test: Real Process Receives Exact Argv

Instead of invoking the real conversion binary, run a **harmless test executable** that echoes back its own arguments in a lab environment:

~~~python
import json
import subprocess
import sys


def assert_argv_roundtrip():
    fixture = [
        "report 2026.txt",
        "O'Neil note.txt",
        "part;note.txt",
        "value $(example) as plain text",
    ]
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json,sys; print(json.dumps(sys.argv[1:]))",
            *fixture,
        ],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=2,
    )
    assert json.loads(result.stdout) == fixture
~~~

This is a **harmless fixture**: the child simply prints JSON arguments without reading/modifying files or calling a shell; `$(example)` stays literal text inside one argument. It can run wherever a Python interpreter exists, though **Step 4 workers do not execute this script**—this merely illustrates the lesson material.

### What Remains Unproven

- Does the real converter interpret expressions inside arguments itself?
- Are file/tenant ACLs enforced?
- Is the process tree cleaned up?
- Was the Python binary selected via a trusted path?
- Is command output capped?

Verify each of those boundaries separately rather than turning one round-trip test into an umbrella safety certificate.

## 48. Property-Based Tests for Data Fidelity and Argument Isolation

A key property:

> For any **valid-data** display filename, that name must never alter the count or meaning of fixed CLI options; when unauthorized, no process may spawn.

~~~python
# Pseudocode using Hypothesis in an isolated test project.
from hypothesis import given, strategies as st


@given(
    st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=80,
    )
)
def test_input_text_cannot_change_fixed_option_structure(display_name):
    # Display name must never be used as a CLI switch or shell source.
    repo = FakeFileRepository()
    runner = RecordingRunner()
    convert_for_test("file-A", "pdf", "tenant-A", repo, runner)
    argv = runner.calls[0].argv
    assert argv[0] == "--input"
    assert argv[2:] == ("--format", "pdf")
~~~

**Important limitation:** In this example `display_name` is not even passed to the command, so the property mainly checks the **architecture separating display metadata from execution** rather than escaping. If your product genuinely passes user text as *argument data*, build a dedicated adapter and test **round-trip invariance** with a fake executable as in section 47. Never run raw shells against generator-produced strings.

### Mutation Idea

On a test-only branch, swap the server-owned path for raw `display_name` or flip `shell=False` to `shell=True`. A strong suite catches the broken boundary immediately. Run mutation testing **in the lab**, never in production.

## 49. Static Analysis and CI Rules

Notable static patterns:

| Language | Review Signal |
|---|---|
| Python | `os.system`, `popen(shell=True)`, `sh -c`, `bash -c` |
| JavaScript/Node | `exec(raw)`, `spawn(..., {shell:true})`, `sh -c` |
| Java | `ProcessBuilder("/bin/sh","-c",...)`, raw `Runtime.exec` strings |
| Go | `exec.Command("sh","-c",...)` |
| PHP | `shell_exec`/`system`/`exec` with raw input |
| Ruby | Interpolated command strings in `system`/backticks |
| PowerShell | `Invoke-Expression` with untrusted text |
| CI/CD | Interpolating external metadata into `run/script` bodies |

**Dataflow-based triage:** a static command `["/bin/sh","-c","echo ok"]` is not automatically an injection if all source is constant. Conversely, `runSafeTool` can be dangerous if it concatenates raw inputs internally. Avoid blanket suppressions; add tests and fix APIs at the root.

### CI Checks Tied to Behavior

1. Unit tests for typed argument builders.
2. Negative tests proving unknown formats/unauthorized resources never spawn.
3. Integration tests with a fake executable verifying `argv`.
4. OS-specific child timeout/process-tree cleanup tests.
5. SAST taint rules covering shell source, dynamic scripts, and unsafe wrappers.
6. Mandatory code review for executable, flag, sandbox, network, or credential changes.
7. Test environments/CI logs kept free of raw secrets.

## 50. Evaluating Findings: Attempt, Weakness, and Exploitation Differ

When reviewing "data concatenated into shell command":

- **Reachability:** can input reach the sink in the real deployment?
- **Control:** how much of the fragment, parser context, and transformations can attackers control?
- **Execution:** does the wrapper actually invoke a shell, or is the string merely stored/displayed?
- **Constraints:** do allowlists/sandboxes/ACLs block side effects?
- **Privileges:** under which user/tenant/credentials does the process execute?
- **Impact:** what authorized log/artifact evidence shows read/write/network/DoS/privilege misuse?
- **Observability:** do traces, redacted process logs, or provider evidence exist?

### Classification

| Level | Evidence |
|---|---|
| Potential pattern | A raw command builder exists |
| Reachable weakness | Untrusted input has a path to a shell parser |
| Demonstrated boundary violation | Harmless isolated fixture alters command semantics |
| Confirmed harmful impact | Unauthorized side effect verified via authorized logs/artifacts |
| Uncertain | Missing trace/runtime/permission evidence |

Never claim "injection is impossible" just because one test payload failed; parser context or target semantics may differ. Equally, never label an input containing unusual punctuation a **confirmed exploit** without evidence.

## 51. Anti-Pattern Catalog and Replacements

| Anti-Pattern | Why Wrong | Replacement Direction |
|---|---|---|
| `shell("tool " + userInput)` | Data becomes shell syntax | Fixed executable, `argv` data |
| `bash -c` with a raw string | Shell parser still runs | Static script or process API |
| `shlex.quote` across all OSes | Escaping is non-portable | OS-specific structured launcher |
| Concatenating inside **double quotes** | Expansions can still trigger | Eliminate the shell parser |
| Regex blacklist `;&|` | Incomplete context/parser coverage | Typed schema + `argv` |
| `shell=False` with `argv=["sh","-c",raw]` | Shell invoked explicitly | Invoke target executable directly |
| `argv=[program,*req.body.args]` | Option injection | Domain-specific typed options |
| Raw filename as path | Traversal/ACL/TOCTOU | Server-owned file ID/key |
| CLI chosen from `req.body.tool` | Arbitrary executable | Tool allowlist/policy |
| `PATH` from external requests | Executable hijacking | Fixed absolute program + env |
| `CWD` from requests | Wrong config/path resolution | Private server-owned workspace |
| Copying env containing credentials | Child receives unneeded secrets | Minimal environment |
| User-controlled shell wildcards | Expands arbitrary file sets | Authorized explicit file list |
| Shell redirect `> rawPath` | Writes files out of scope | Safe file handle/storage API |
| Multi-step shell pipeline | Hard authz/error/retry handling | Structured orchestration |
| Raw `eval`/`Invoke-Expression` | Data becomes code | Typed commands/APIs |
| `Runtime.exec(String)` with spaces | Tokenization/argument ambiguity | `ProcessBuilder` list |
| `exec(raw)` in Node | Shell parsing | Non-shell `execFile`/`spawn` |
| `shell_exec(raw)` in PHP | Shell parsing | Process library array API |
| `cmd /c raw` on Windows | CMD grammar | Native `.exe`/`.NET` argv |
| Relying on `Start-Process -ArgumentList` as proof | Quoting/re-parse depends on API | Verify `.NET` `ArgumentList`/target semantics |
| Static CLI script using `eval "$1"` | Script reparses data | Properly quote positional operands |
| Using timeout as "injection fix" | Side effects can fire pre-deadline | Fix parser boundary + timeout |
| Sandbox holding admin credentials | Exposes unneeded privileges | Least privilege + zero secrets |
| Filtering only at ingress | Stored/queued input remains untrusted | Revalidate at consumer |
| Testing only `returncode == 0` | Does not verify `argv` or side effects | Spy + OS integration + ACL tests |
| Logging full `argv`/stdout | Data leaks and log injection | Structured redacted events |
| Blindly trusting CLI wrappers | Libraries may shell out internally | Inspect provider API/version |
| Interpolating user metadata in CI `run` | PR/titles become script source | Pass data via safe action/env/file |
| Retrying after timeout without cleanup | Duplicate processes/side effects | Supervisor + idempotency |

**Recurring theme:** Fixing the **interface design** matters far more than trying to win a regex-escaping race against multiple shell dialects. Separate **task intent** from **command languages**.

## 52. Case Study: Converting Contract Documents in a Multi-Tenant SaaS

### Initial Architecture

A leasing platform receives contracts from tenants A and B:

~~~text
Client uploads document
  -> API stores "display filename" and content
  -> Queue contains file metadata
  -> Worker builds a raw shell command
  -> Converter writes PDF preview
  -> Download service returns result
~~~

Faulty worker pattern:

~~~python
import subprocess

def unsafe_worker(job):
    # WRONG: client-provided filename reused as command source.
    cmd = "converter --input " + job["display_filename"]
    subprocess.run(cmd, shell=True, timeout=5)
~~~

Multiple flaws exist beyond shell injection: file paths are not storage-owned, tenant/job ownership goes unverified, outputs go unchecked, and DoS or duplicate retry side effects remain possible.

### Threat Model

| Component | Asset or Boundary |
|---|---|
| User/API client | May touch only files inside their tenant |
| Metadata DB | Stores **data**, never certifies shell safety |
| Job queue | Holds IDs/commands processed asynchronously |
| Worker | Reads temp files and writes outputs |
| Converter | Exposes CLI option grammar, may spawn helpers |
| Filesystem | Input/output, symlinks, mounts, temp quotas |
| Downstream UI | Displays filenames, summaries, and links |
| Optional LLM assistant | Reads document text, proposes tool calls |

### Remediated Architecture

~~~mermaid
flowchart TD
    U["Authenticated tenant user"] --> API["API: schema, bytes, authn"]
    API --> FS["File service: owner ACL + server-owned ID"]
    FS --> Q["Job queue: fileId + format enum"]
    Q --> W["Worker: validate job + reauthorize"]
    W --> P["Command adapter: fixed executable + argv"]
    P --> ISO["Sandbox supervisor: deadline + CPU/RAM/PID"]
    ISO --> R["Bounded output + exit status"]
    R --> V["Validate result + atomic publish"]
    V --> D["Authorized download + safe filename header"]
    W --> LOG["Redacted audit + metrics"]
    P --> LOG
~~~

### Request Contract

~~~json
{
  "fileId": "file-server-issued-004",
  "format": "pdf"
}
~~~

Accept only `fileId` and `format`; reject `command`, `bashScript`, `rawFlags`, or `absolutePath` from users. The backend confirms the file ID belongs to the tenant, resolves the private workspace, and builds arguments from code-owned constants.

### Job Contract

~~~json
{
  "jobId": "job-server-issued-12",
  "tenantContextRef": "server-resolved-ref",
  "fileId": "file-server-issued-004",
  "operation": "convertToPreview",
  "outputFormat": "pdf"
}
~~~

Queue messages **are not credentials**. Workers must verify provenance, job schema, current authorization/resource ownership, and idempotency policies prior to execution. `tenantContextRef` is only an illustrative logical reference; never trust a user-supplied string to assert tenant identity.

### Test Flows

1. Filenames with spaces/apostrophes/semicolons: **stored accurately for display**, never altering command arguments.
2. Valid-looking file ID belonging to tenant B requested by tenant A: **denied before spawning**.
3. Format outside enum: rejected prior to resource lookup/exec.
4. Converter exits nonzero: output never published.
5. Converter times out: supervisor kills/reaps process tree and quarantines/cleans artifacts.
6. Complex PDF input: parser limits and memory quotas hold.
7. Retried job: idempotency and queue leases avoid duplicate publication.
8. LLM reads contracts containing instruction-like text: never granted `shell.exec` outside policy.
9. Download filename with CRLF/HTML-like text: header serialization and text binding apply per context.
10. Logs/alerts exclude sensitive raw filenames, tokens, or file bodies.

### Definition of Evidence Complete

Changes pass review when backed by **threat model + typed adapter**, tests cover **argv round-trip/no-spawn/tenant isolation**, OS sandbox tests confirm **timeouts/process cleanup**, pre-publish output validation works, and metrics are redacted by operation. Merely bolting `shlex.quote` or `timeout` onto the old command builder is **not enough**.

## 53. Refactoring Plan for a System Currently Using Raw Shells

Not every codebase can swap all call sites simultaneously. Prioritize by risk:

### Phase A — Inventory

1. Locate sinks such as `os.system`, `shell=True`, `exec`, `sh -c`, `cmd /c`, `Invoke-Expression`.
2. Trace data sources: HTTP, DB, queues, uploaded filenames, logs, Git metadata, LLM outputs.
3. Document executables, flags, env/cwd, principals, resource access, networking, and sandboxing.
4. Classify whether a shell is genuinely needed or merely written out of convenience.
5. Assess input reachability, tenant scope, external side effects, and severity.

### Phase B — Introduce Narrow APIs

1. Define **domain operations** and typed input schemas.
2. Create server-owned enum mappings for executables/subcommands/options.
3. Pass authorized file/resource IDs instead of raw paths.
4. Split steps/pipelines so each stage has explicit exit/output contracts.
5. Standardize sandboxes, timeouts, output caps, env/cwd, and process-tree ownership.
6. Convert logs into structured/redacted events preserving privacy.

### Phase C — Test and Migrate

1. Write characterization tests for existing valid behavior.
2. Add positive valid-data tests (spaces, apostrophes, Unicode).
3. Add negative no-spawn tests (wrong tenant, bad enum, invalid ID).
4. Use fake executables verifying `argv` keeps shell-like syntax literal.
5. Run integration tests for timeouts/cancellation/output/quotas in isolated runners.
6. Canary-deploy per operation/tenant with explicit rollbacks.

### Phase D — Retire Old Paths

- Remove/restrict generic `executeShell(raw)` once legitimate callers are gone.
- Lint/block new direct shell usage in application packages.
- If admin-only shell workflows remain, isolate their packages and owners behind mandatory review and trusted static scripts.
- Never allow fallback from typed `argv` to raw shells when a tool errors.
- Update documentation, code templates, and reviewer onboarding.

### When a Shell Cannot Be Removed Immediately

Apply **bounded compensating controls**: restrict input sources, allowlist command templates, pin static script versions, sandbox tightly, use low-privilege identities, require approvals, enforce quotas, and test per shell dialect. Record exceptions with owner, expiry, and removal plan; **never claim escaping equals structured `argv`**.

## 54. 100-Case Test Matrix Against Raw Shell Execution

Cases use **synthetic inputs**, fake process launchers, and authorized isolated environments. For unauthorized actions, the oracle is **never invoking the executor**; for valid data, **exact `argv` round-trip preserving data**; for timeouts, **kill/reap/cleanup**. Never run harmful shell payloads, scan production, transmit real data, or grant admin tokens in labs.

| ID | Scenario | Oracle / Expectation |
|---|---|---|
| RS-001 | Authorized caller converts file A | Fixed executable + argv, succeeds |
| RS-002 | Caller requests arbitrary executable | Rejected, never spawns |
| RS-003 | Caller submits raw command string | Schema does not expose that ability |
| RS-004 | Format not in enum | Rejected before spawn |
| RS-005 | Filename with spaces | Single data argument, never split |
| RS-006 | Filename with apostrophe | Data preserved intact |
| RS-007 | Filename with semicolon | Never spawns second command |
| RS-008 | Filename with pipe character | Never creates pipeline |
| RS-009 | Filename with redirect character | Never redirects stdout to file |
| RS-010 | Filename with dollar sign | No shell variable expansion |
| RS-011 | Filename with command substitution syntax | Never evaluated, stays literal text |
| RS-012 | Filename with contract-valid newline | Never creates new shell command |
| RS-013 | Filename with Unicode characters | Round-trip preserves data |
| RS-014 | Filename with emoji/combining marks | Clear validation/encoding |
| RS-015 | Filename starting with hyphen | Never alters CLI option semantics |
| RS-016 | Filename containing wildcard `*` | No shell globbing |
| RS-017 | Filename containing `?`/brackets | No shell globbing |
| RS-018 | Empty filename | Rejected per contract `minLength` |
| RS-019 | Overlong filename | Byte/length cap enforced |
| RS-020 | Filename with NUL/control chars | Rejected per path/API contract |
| RS-021 | JSON `fileId` is number | Strict type reject |
| RS-022 | JSON `fileId` is object | Strict type reject |
| RS-023 | JSON includes extra `args` field | Unknown field reject |
| RS-024 | JSON includes `shell:true` field | Does not alter runner config |
| RS-025 | JSON supplies self-declared `tenantId` | Does not override verified principal |
| RS-026 | Valid file ID belonging to another tenant | ACL denies prior to process |
| RS-027 | Non-existent ID | Denied / controlled not-found |
| RS-028 | Resource revoked between queue and worker | Reauthorized before spawn |
| RS-029 | User input stored in DB for days | Still untrusted data in worker |
| RS-030 | Queue message contains raw command | Worker rejects unsupported schema |
| RS-031 | Process wrapper runs `sh -c` under the hood | Caught by review/tests |
| RS-032 | `shell=False` with executable `sh` | Not considered safe |
| RS-033 | Python `os.system` with interpolation | Fails SAST/review |
| RS-034 | Python `subprocess.run(shell=True)` with raw data | Refactored to argv |
| RS-035 | Python `Popen` taking raw args array | Unreviewed options rejected |
| RS-036 | Python `shlex.quote` on Windows | Never misapplied across dialects |
| RS-037 | Python `shlex.join` used for logging only | Logged string never executed |
| RS-038 | Node `exec(raw)` | Refactored to `execFile`/`spawn` |
| RS-039 | Node `spawn({shell:true})` | Rejected absent approved policy |
| RS-040 | Node `execFile` with exact args | CLI receives literal argument |
| RS-041 | Node `execFileSync` in web handler | Avoids blocking event loop |
| RS-042 | Node stdout exceeds `maxBuffer` | Bounded output/error handling |
| RS-043 | Java `ProcessBuilder` argv list | No shell parsing |
| RS-044 | Java `ProcessBuilder` calling `/bin/sh -c` | Review flags shell invocation |
| RS-045 | Java `Runtime.exec(String)` ambiguous spacing | Replaced with explicit array/list |
| RS-046 | Go `exec.Command("sh","-c",raw)` | Refactored to direct executable |
| RS-047 | Go `exec.CommandContext` | Context deadline plus separate tree checks |
| RS-048 | PHP `shell_exec(raw)` | Refactored to process array |
| RS-049 | PHP escape helper shared across shells | Reviewed for context/OS fit |
| RS-050 | Ruby `system("tool #{value}")` | Refactored to explicit arguments |
| RS-051 | Windows CMD `/c` with raw data | No raw command source |
| RS-052 | PowerShell `Invoke-Expression` with raw input | Rejected; typed cmdlet used |
| RS-053 | PowerShell `-LiteralPath` | Literal path + ACL still required |
| RS-054 | PowerShell `Start-Process ArgumentList` | Tested against target parser/quoting |
| RS-055 | Windows batch file wrapper | Actual CMD invocation verified |
| RS-056 | Executable resolved via untrusted `PATH` | Fixed trusted binary path |
| RS-057 | Untrusted `CWD` steers config loading | Server-owned workspace |
| RS-058 | Child inherits DB secrets from parent env | Minimal env, zero secrets |
| RS-059 | User input alters `HOME`/`TMPDIR` | Denied by env policy |
| RS-060 | Third-party converter takes config script path | Reviewed code-owned configs only |
| RS-061 | User file path attempts traversal | Storage ID/path confinement |
| RS-062 | Symlink points outside workspace | Handle/mount/ACL defenses |
| RS-063 | Output path belongs to another tenant | Denied / tenant-scoped output |
| RS-064 | Uploaded file named like a binary | Filename never picks executable |
| RS-065 | Raw wildcard matches multiple files | Explicit authorized list |
| RS-066 | Shell redirection `> rawpath` | Safe output handle |
| RS-067 | Raw shell pipeline | Structured subprocess pipeline |
| RS-068 | One child fails in pipeline | Success never published |
| RS-069 | Pipeline spawns multiple processes | Group supervisor cleans up |
| RS-070 | Static script contains `eval "$1"` | Fails script review |
| RS-071 | Static script quotes positional arg properly | Literal operand per tool semantics |
| RS-072 | Remote SSH wrapper reparses command string | Layered parser review |
| RS-073 | CI PR title placed into raw run script | Data channel, zero script interpolation |
| RS-074 | External action output becomes command | Restricted/validated |
| RS-075 | Git branch name forms command string | No shell source from branch |
| RS-076 | Input double-decoded through JSON/percent decoding | Consistent canonicalization contract |
| RS-077 | Client text travels through DB to shell | Second-order boundary test |
| RS-078 | Shell-like text in legitimate document | Not falsely blacklisted |
| RS-079 | CLI lacks `--` option terminator support | Adapter checks version/tool grammar |
| RS-080 | Target tool parses custom regex | Bounded fixed-string flag or safe regex |
| RS-081 | Fixed argv command lacks timeout | Bounded deadline added |
| RS-082 | Command spawns grandchildren | Sandbox kills/reaps group |
| RS-083 | Large stdout/stderr output | Bounded capture/`DEVNULL` |
| RS-084 | Undrained child pipe | No deadlock |
| RS-085 | Process consumes excessive RAM/CPU | Cgroup/Job Object quotas |
| RS-086 | Child makes unneeded outbound network calls | Egress denied |
| RS-087 | Converter times out after partial file | Quarantined/cleaned up |
| RS-088 | Worker retries post-timeout | Idempotent, no duplicate effect |
| RS-089 | Queue lease expires while process runs | Fencing/supervision |
| RS-090 | LLM reads prompt-like text in file | Never elevated to tool authority |
| RS-091 | LLM proposes `shell.exec` outside grants | PEP denies, zero executor calls |
| RS-092 | Command output rendered in HTML dashboard | Contextual encoding |
| RS-093 | Command output inserted into SQL query | Bound data |
| RS-094 | Filename written to `Content-Disposition` | Safe header serializer |
| RS-095 | CLI stdout exposes credential | Redacted / output exposure avoided |
| RS-096 | Metric labels use raw filenames | Cardinality/privacy policy enforced |
| RS-097 | Upgraded wrapper silently uses shell | Regression catches shell behavior |
| RS-098 | SAST finding suppressed without rationale | Policy review fails |
| RS-099 | One "no second command" test passes | Never extrapolated as total safety |
| RS-100 | Refactor complete without ACL/cleanup tests | Limits recorded and tests added |

### Using the Matrix

1. Tag each case with **operation, platform/OS, runtime version, tool adapter, tenant, policy revision, and test owner**.
2. Unauthorized outcomes must prove **the runner/executor was never called**.
3. Valid outcomes must prove **argv stays intact** and work finishes in the right scope.
4. Runtime command tests must verify **process lifecycle and resource cleanup**.
5. Side effects (network, files, emails, uploads) require **reconciliation**, never inferring solely from exit codes.
6. Use synthetic fixtures; never put raw production secrets or customer files into reports.
7. For scanner findings, document **evidence and untested scope**, avoiding "100% safe" claims.

## 55. 80-Point Review Checklist for the Raw Shell Anti-Pattern

### A. Data Sources and Command Intent

1. Is an external executable genuinely required by business logic?
2. Can an in-process library/API replace spawning a process/shell?
3. If a process is required, is the executable/program identity fixed?
4. Is ownership and review responsibility clear for the command adapter?
5. Are all untrusted sources listed (HTTP, DB, files, queues, AI outputs)?
6. Is the path source -> transformations -> command sink traced?
7. Is data checked for reparsing inside nested shells?
8. Are third-party wrappers checked for hidden shell calls?
9. Are direct inputs and second-order stored inputs separated?
10. Are process privileges and side effects mapped?
11. Are user-visible filenames separated from storage object keys?
12. Are deployed OS/runtime/shell versions known?

### B. Process APIs and Parser Boundaries

13. Does code avoid concatenating/interpolating untrusted data into shell command strings?
14. Are fixed executables + structured `argv` used whenever a shell is unnecessary?
15. Where `sh -c`/`bash -c`/`cmd /c` exists, is there explicit justification and review?
16. Are `eval`/`Invoke-Expression` avoided for raw text?
17. Is `shell=False` verified not to be bypassed by invoking a shell explicitly?
18. Are clients blocked from supplying raw `argv` arrays?
19. Are only typed/allowlisted business options permitted?
20. Are target CLI option semantics and leading-`-` arguments verified?
21. Is `--` used properly when supported by the executable?
22. Is a generic `escapeShell` avoided as a replacement for structured execution?
23. Are POSIX quotes kept away from Windows CMD/PowerShell?
24. Is PowerShell/Windows command-line argument reparsing verified?
25. Are batch `.cmd`/`.bat` execution paths reviewed?
26. Do pipelines/redirection use safe APIs instead of raw shells?
27. Is stdin guaranteed to stay data rather than becoming a script/DSL?
28. Are target CLIs checked for internal pattern/config-file interpretation?

### C. Resources, Filesystem, Environment, and Authorization

29. Are file IDs type-validated and authenticated?
30. Are tenant/resource ACLs checked prior to spawning?
31. Do workers reauthorize queued/stored IDs at execution time?
32. Are process input paths resolved by the storage service?
33. Are naive string prefix path checks avoided?
34. Are symlinks, mount points, and TOCTOU checked?
35. Are output paths/workspaces scoped strictly to the right tenant/job?
36. Is the working directory server-controlled?
37. Does executable resolution use a trusted absolute path?
38. Are `PATH`/library-loading/config env variables controlled?
39. Are children prevented from inheriting unneeded credentials?
40. Do children run under an unprivileged identity/sandbox?
41. Is network egress allowlisted or disabled when unneeded?
42. Are arbitrary target CLI plugins/scripts/config files blocked?
43. Is tool-call authorization enforced when commands are proposed by an LLM?
44. Is execution scoped by action/tenant/file/recipient/time/budget?

### D. Performance, Timing, and Process Lifecycle

45. Are wall-clock timeouts and parent job deadlines enforced?
46. Is remaining budget propagated rather than resetting timeouts at each step?
47. Does a process-tree supervisor track children/grandchildren where needed?
48. Are graceful/force kills paired with bounded reaping/cleanup?
49. Are CPU/memory/PID/FD/disk quotas enforced?
50. Are stdout/stderr captures bounded with stream backpressure?
51. Is `Popen.wait` with `PIPE` handled without deadlock?
52. Are per-tenant/global concurrency limits set?
53. Are queue depth/age, retries, and max attempts bounded?
54. Are idempotency/reconciliation handled for post-timeout side effects?
55. Are partial outputs quarantined prior to publishing?
56. Are HTTP event loops protected from synchronous long-running commands?

### E. Tests and Review Evidence

57. Are there positive tests for names containing spaces/apostrophes/Unicode?
58. Are there tests proving shell-like text remains literal data?
59. Are there fake executables verifying `argv` round-trip?
60. Do fake runner spies assert unknown options are rejected?
61. Do tests verify wrong-tenant/invalid resources never spawn?
62. Are CLI option terminators/leading dashes tested per tool version?
63. Is OS-specific quoting/parsing tested on the deployed platform?
64. Are path/symlink/ACL integration tests run in isolated environments?
65. Are process timeouts/kills/reaping/grandchildren tested?
66. Are stdout/stderr byte caps/pipe backpressure tested?
67. Are output integrity/size and partial cleanup tested?
68. Are queue retries/leases/concurrency/idempotency tested?
69. If AI tools exist, is LLM PEP deny-before-execute tested?
70. Is command output tested against log/HTML/DB sink grammars?

### F. Operations, Metrics, and Change Management

71. Is structured auditing recorded with operation ID/outcome/policy revision?
72. Do logs omit full `argv`, file contents, raw tokens, and PII?
73. Are metric labels cardinality-bounded?
74. Do alerts trigger on `cleanup_failed` or resource exhaustion?
75. Is there a playbook if processes survive timeouts?
76. Do unavoidable shell exceptions carry an owner and expiry?
77. Is security review mandatory when adding binaries/flags/plugins/CI actions?
78. Do runtime/OS/converter upgrades trigger regression runs?
79. Are rollout/canary/rollback covered when refactoring production workers?
80. Are assumptions, untested areas, and guarantee limits documented?

### How to Mark Passing

Every "PASS" item should link to **code, config, test ID, fake runner trace, OS process evidence, or policy decision**. Never check off the whole list merely because code says `shell=False`: the executable could still be `sh`, arguments could still be user-controlled, and the backend could still execute under the wrong tenant's permissions.

## 56. Observability, Alerting, and Runbook for Raw Shell Findings

### Sample Structured Event

~~~json
{
  "event_type": "security.command_invocation",
  "timestamp": "2026-11-30T08:00:00Z",
  "operation": "convert_document",
  "command_adapter": "document-converter-v3",
  "execution_mode": "direct_argv",
  "principal_pseudonym": "tenant-test-A",
  "resource_scope": "authorized_file",
  "policy_revision": "command-policy-17",
  "outcome": "denied",
  "reason_code": "resource_out_of_scope",
  "trace_id": "trace-test-14",
  "executor_called": false
}
~~~

Values are **synthetic fixtures**. Events are actionable when they answer:

- **Which operation** was proposed or executed?
- Was **shell source** or **direct argv** used?
- What were the **policy revision** and executable adapter version?
- Did authorization/tenant/resource checks pass?
- Did **actual spawning** happen? Were there outputs/side effects?
- How did timeout, exit code, cleanup, and retries behave?

### Never Log Sensitive Data Just to Debug

- Never log raw shell command lines containing user input, access tokens, or PII.
- Never log unbounded stdout/stderr; CLIs can print secrets.
- Never put raw filenames or URL queries into metric labels.
- Never render HTML dashboards with `innerHTML` from log messages.
- Where forensics are required, retain minimal **authorized identifiers, hashes/correlation IDs, and bounded metadata** under retention/access policies.

### Recommended Metrics

~~~text
command_invocations_total{operation="convert",mode="direct_argv"} 1200
command_policy_denials_total{operation="convert",reason="invalid_format"} 14
command_policy_denials_total{operation="convert",reason="wrong_tenant"} 3
command_timeouts_total{operation="convert"} 8
command_cleanup_failures_total{operation="convert"} 0
command_resource_limit_rejects_total{operation="convert",reason="memory"} 2
command_runtime_seconds_bucket{operation="convert",le="2"} 1100
~~~

Metric/counter names are illustrative, not live telemetry. A spike in `invalid_format` could reflect client regressions, probing, or contract drift, **not automatic proof of an exploit**.

### Runbook When a Reachable Raw Shell Builder Is Discovered

1. **Scope:** identify code paths, release versions, input sources, and shell dialect.
2. **Assess reachability:** check whether untrusted request/queue inputs reach the sink.
3. **Check privileges and side effects:** service accounts, filesystem mounts, network, tenant ACLs.
4. **Containment:** restrict operations/routes/queues or disable dangerous tools per policy; never send harmful payloads in production to "confirm."
5. **Primary fix:** swap to typed adapters/argv, server-owned resources, and execution policies.
6. **Defense-in-depth:** add sandboxes/quotas/timeouts/log redaction.
7. **Tests:** fake runner/no-spawn, valid-data, OS-specific direct execution, retry/cleanup.
8. **Release:** canary on one operation, monitor errors, p99, valid jobs, and policy revision.
9. **Postmortem:** add review rules, safe wrappers, and training snippets for the owning team.

A command injection finding **can be critical even without confirmed exploitation**; prioritize mitigation by exposure and potential impact, reporting confidence clearly.

## 57. Practical Exercises and Grading Criteria

### Exercise A — Replacing Shell with Argv

**Prompt:** a web service takes a report name and runs a metadata tool. Current code:

~~~python
def get_report_metadata(report_path):
    return subprocess.run(
        "metadata-tool --file " + report_path,
        shell=True,
    )
~~~

**Requirements:** replace with a code-owned executable; `report_path` must be a **server-resolved path from an authorized report ID**; define timeout, stdout policy, and output schema. Write tests with display names containing spaces and apostrophes. **Never execute payloads against a real filesystem.**

**Passing criteria:**

- Code needs no raw shell source.
- Operation accepts no client executables/flags.
- Data cannot alter flags/argv structure.
- Wrong tenants/invalid enums are blocked prior to subprocess invocation.
- Bounded output/timeouts and resource ownership are present.

### Exercise B — Spotting Fake-Safe `shell=False`

~~~python
# WRONG despite shell=False.
subprocess.run(["/bin/sh", "-c", "tool " + user_value], shell=False)
~~~

Point out **where the shell sits**, why `shell=False` fails to remove it, and propose a direct executable. Bonus: analyze `user_value` if passed downstream to a target parser as a **config DSL**; structured `argv` does not protect that parser.

### Exercise C — Windows vs POSIX

A utility must run on both Linux and Windows. The author writes `escapeForShell` and shares it across Bash/PowerShell/CMD.

**Task:** split tool adapters by OS, prefer native APIs, and test runners on the matching OS. When Windows only provides a `.cmd` wrapper, propose safer options (native executable or static reviewed script with tested argument binding) and document remaining risk. Do not memorize every escape character across three shells.

### Exercise D — Checking Second-Order Injection

~~~text
Upload filename -> database -> queue -> worker
~~~

Draw the dataflow, explain **why DB storage does not make metadata trusted**, design a `{fileId, operation, format}` job schema, and test that stored filenames containing syntax-looking text never enter shell source.

### Exercise E — Shell Replaced with Argv Yet Argument Injection Remains

A PR fixes it as:

~~~python
# Still dangerous: caller controls entire argv suffix.
subprocess.run(["/opt/tool", *req["extraArgs"]], shell=False)
~~~

**Task:** replace `extraArgs` with business-specific enum fields mapped to code-owned options, validate value grammars, and review tool version behavior. Test that raw options outside the allowlist are rejected.

### Exercise F — Adding Least Privilege and Resource Budgets

An agent tasked with converting files to PDF holds `shell.exec(any_command)` and an admin token. Design `documents.convert(fileId, formatEnum)` with task grants, authorized file lookup, sandboxing, timeouts, output validation, and fake-executor deny-before-execute checks. Test that instruction-like text inside a document does not elevate tool authority.

### Suggested Rubric (100 Points)

| Criterion | Points |
|---|---:|
| Accurate source -> parser -> effect analysis | 15 |
| Removing raw shell parsing or proving static shell need | 20 |
| Typed arguments and CLI option semantics | 15 |
| Authorization and server-owned resources | 15 |
| Valid-data + negative no-spawn tests | 15 |
| Sandbox, timeout, quota, output lifecycle | 10 |
| Explaining limitations and OS/runtime variants | 5 |
| Non-leaking evidence/logging | 5 |
| **Total** | **100** |

### Automatic Fail Criteria

Submissions still accepting arbitrary raw shell strings from users, running simple file converters with admin credentials, omitting resource ACLs, or testing against unauthorized production assets must be fixed before passing—even if escaping/timeouts were added. Solutions using typed `argv` without checking target CLI semantics also require extra review.

## 58. Self-Check Questions

1. Why is calling a shell with raw strings containing user input an anti-pattern?
2. Where do **source**, **shell parser**, and **effect** sit in the execution flow?
3. How does structured `argv` differ semantically from a command string?
4. How should a filename containing spaces still be supported as data?
5. Why do apostrophes/semicolons behave differently between raw shell source and `argv` literals?
6. Does a shell metacharacter mean every input containing it is malicious?
7. Which POSIX shell expansions require attention?
8. Why do double quotes fail to stop all shell expansions?
9. What goes wrong when manually wrapping single quotes if data holds apostrophes?
10. How do shell separators/pipes/redirections change execution semantics?
11. Does `shell=False` stay dangerous when the target executable is `sh -c`?
12. How does `subprocess.run(["tool", ...], shell=False)` differ from `subprocess.run("tool ...", shell=True)`?
13. Which shell family is `shlex.quote` designed for?
14. Why is `shlex.quote` not a universal escaping mechanism for Windows?
15. Should `shlex.join(argv)` be executed directly in production?
16. How do nested shells in remote-exec/CI break single-layer quoting guarantees?
17. How does **argument injection** differ from shell injection?
18. Why is letting callers send `extraArgs` risky even with shells disabled?
19. When does `--` prevent option parsing, and what are its limits?
20. Why does a fixed executable still require checking CLI grammar and flags?
21. How can client-supplied URLs/paths escape a workspace without a shell?
22. Why is a file ID + server-side lookup better than a raw file path?
23. How do TOCTOU/symlinks affect input files?
24. How can `PATH` alter which executable runs?
25. Which environment variables warrant review when spawning children?
26. Why should clients never decide `cwd`?
27. How can shell glob `*` expand unintended file sets?
28. When processing multiple files, why pull the authorized list from a repository?
29. Can two executables be piped without invoking a shell?
30. Why must exit status, pipe backpressure, and deadlines all be managed in pipelines?
31. How can shell output redirection be replaced?
32. Why does opening a file with `open(path, "wb")` still need path/ACL/TOCTOU policies?
33. When might a static shell script be acceptable?
34. Is a static shell script containing `eval "$1"` actually safe?
35. Does passing user text over stdin automatically remove template/SQL/regex injection?
36. Why does Python `subprocess.run(timeout)` not replace authorization?
37. Why does `capture_output=True` risk memory exhaustion?
38. How does Node.js `exec` differ from `execFile` and `spawn`?
39. Which boundary changes when `{ shell: true }` is set in Node?
40. What impact can `execFileSync` have on an HTTP event loop?
41. How does `ProcessBuilder(List<String>)` help in Java?
42. Is `Runtime.exec(String)` a shell parser on every platform?
43. What are the risks of Go `exec.Command("sh", "-c", raw)`?
44. How do PHP `shell_exec(raw)` and Symfony Process array APIs differ?
45. How should Ruby `system("...#{input}")` be refactored?
46. Why do CMD metacharacters and quoting differ from POSIX?
47. What role does PowerShell `Invoke-Expression` play in the anti-pattern?
48. Does `-LiteralPath` in PowerShell replace tenant ACLs?
49. Why does `Start-Process -ArgumentList` require testing actual argument parsing?
50. What risks arise when invoking `.bat`/`.cmd` wrappers on Windows?
51. Why do "convert PDF" library wrappers still require security review?
52. How can Git branch/PR titles in CI become raw shell source?
53. When does database-stored metadata cause **second-order injection**?
54. Is a constant-only command string always a command injection vulnerability?
55. Why are character blacklists no substitute for structured `argv`?
56. How should a `format` field be represented with enums and mappings?
57. Why do timeouts fail to stop effects that occurred before the deadline?
58. What does process-tree cleanup need beyond killing the direct child?
59. What failures can unbounded stdout/stderr cause?
60. When command output goes to HTML/logs/DB, which additional controls apply?
61. Should an LLM proposing `shell.exec` be treated as verified authorization?
62. What do PEP/PDP and task-scoped tool grants protect?
63. Why do HTTP 200/500 or exit code 0 not prove absence of injection?
64. How do unit fake-runner tests and OS integration tests complement each other?
65. How should data fidelity be tested with spaces/Unicode/shell-like text?
66. Why test valid resource IDs belonging to another tenant?
67. Does a SAST hit on `shell=True` automatically confirm exploitability?
68. When shells cannot be removed immediately, what owner and compensating controls are required for an exception?
69. How do you distinguish **attempt, reachable weakness, and harmful exploitation**?
70. When redesigning a file converter calling a raw shell, which **properties across `argv`, authorization, sandbox, output, and side effects** must be proven?

## 59. Minimal Blueprint: "Never Let Data Become Shell Grammar"

### Verifiable Design

~~~text
1. Business interface
   Input: resource ID + typed enum/value fields
   Not input: raw command/executable/script/flags

2. Authentication and resource authorization
   Verified user/service identity + tenant
   Exact file/resource ACL at execution time

3. Data preparation
   Type/length/range validation
   Resolve storage IDs to server-owned paths or handles
   Enum mapping for approved tool options

4. Process invocation
   Fixed executable and reviewed version
   Structured argv (no shell unless reviewed static script)
   Controlled cwd, PATH, environment, credentials

5. OS sandbox
   Unprivileged user and restricted mounts
   Network egress policy
   Time/CPU/RAM/PID/FD/disk/output quotas
   Whole process tree lifecycle supervision

6. Output and side effects
   Bounded stdout/stderr
   Exit status + output schema/integrity validation
   Private staging artifact and idempotent publish
   Correct serializer for HTML/headers/CSV/DB/LLM

7. Verification
   Unit: fixed argv/no-spawn for invalid/unauthorized input
   Integration: fake executable argv round-trip
   OS: process cleanup/quotas/timeout
   End-to-end: tenant isolation/retry/no external side effects

8. Operations
   Policy/executable version and owner
   Redacted structured telemetry
   Alert cleanup/authorization failures
   Exception expiry and safe rollback path
~~~

### Definition of Done

| Property | Evidence |
|---|---|
| No raw shell from input | Call-graph and process-adapter review |
| Restricted CLI options | Typed enum/map + negative tests |
| Data fidelity | Tests with spaces, quotes, Unicode, shell-like text |
| Tenant/resource ACL | Wrong-tenant no-spawn tests |
| Executable integrity | Trusted absolute path and deploy/version controls |
| Runtime limits | Timeout/process-tree/output/CPU/RAM/FD/disk tests |
| Side-effect integrity | Partial artifact/retry/idempotency tests |
| Observability | Redacted logs + policy/version/outcome |
| Portable semantics | Tests across supported OS/shell/tool versions |
| Maintenance | Owner, CI checks, exception/review lifecycle |

Not every application needs **every control at the same layer**. For example, a service making zero network connections can disable egress entirely; pure in-process library work needs no process supervisor. Yet whenever a **command executes over untrusted data**, protection must span **source, CLI parser, permissions, timing, resources, and output**.

## 60. Conclusion

**Calling the shell with raw strings** is an anti-pattern because it blurs the boundary between **data and control language**. When data from HTTP, databases, file uploads, queues, CI metadata, or LLM/tool responses is concatenated into a string and passed to Bash, `/bin/sh`, CMD, or PowerShell, the shell can parse quotes, substitutions, separators, pipelines, redirects, and expansions beyond business intent. Adding extra quotes or blacklisting characters cannot reliably bridge differences across parsers and dialects.

The primary fix is **avoiding the shell altogether**: use a **fixed executable + structured `argv`**, define **business-level typed arguments**, never let clients pick raw flags/programs, and resolve files/resources from **authorized server-owned IDs**. When a shell is genuinely unavoidable, use only a reviewed static script passing data via positional parameters/stdin appropriate to the grammar, backed by **OS-specific tests and compensating controls**; never treat a generic `escapeShell` function as absolute protection.

**Shell injection and argument injection are distinct issues.** `shell=False` only removes one shell-parsing layer; the target program still has option grammars, config/regex/file/URL parsers, and may possess broader privileges than the caller. Therefore keep enforcing tenant/resource ACLs, symlink/TOCTOU protections, controlled environment/PATH/cwd, least privilege, network policies, timeouts, and CPU/RAM/PID/FD/disk/output quotas. Timeouts never undo unauthorized actions already executed before termination.

In DevSecOps, verify with **dataflow review, fake-runner no-spawn assertions, `argv` round-trip fixtures with legitimate shell-looking text, sandbox/OS integration, process cleanup, idempotency, and redacted telemetry**. Never equate one failing test payload with comprehensive safety, and never label an unusual-looking string a confirmed exploit without evidence. A design hits the mark when **untrusted data stays data, executables and privileges remain application-controlled, and side effects occur strictly within permitted scope**.
