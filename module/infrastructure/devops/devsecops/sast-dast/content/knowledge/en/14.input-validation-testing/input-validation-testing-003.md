# Command injection and non-destructive testing boundaries

## Learning objectives

After this lesson, you can:

- Explain **OS command injection (CWE-78)**, distinguishing shell syntax injection from **argument/option injection** and normal data passing to a process.
- Identify **untrusted input sources**, transformation steps, and **process-execution sinks** in Java/Spring, Python, or Node.js.
- Read and verify SAST findings from **Semgrep and CodeQL**: understand what is structurally a dangerous call versus an actual user-controlled data path.
- Design tests that **use only synthetic data and harmless signals**, with defined scope, request caps, roles, duration, observability, and stop criteria.
- Classify DAST results from **OWASP ZAP** and manual tests: confirming evidence, false positives, inconclusive results, and risk of unintended side effects.
- Propose safe remediations by **eliminating the shell where possible, using dedicated APIs, separate argument lists, path checks, and least privilege**, then adding regression tests to CI/CD.

## 1. Command injection in a DevSecOps context

In the **DEVSECOPS_SAST_DAST** module, SAST (Static Application Security Testing) inspects source code and data flows to surface risky locations; DAST (Dynamic Application Security Testing) observes running application behavior over HTTP(S). For command injection, two types of evidence must work together:

1. **SAST:** code accepts client-chosen data, constructs a command string or arguments, and passes them to a process or shell execution API.
2. **Review:** determine whether the data actually enters **command syntax**, whether it is properly constrained, whether the execution path can reach the sink, and what privileges the process holds.
3. **DAST / integration tests:** in an authorized environment, verify whether the application separates data from command syntax and handles harmless test inputs appropriately.

**Command injection** typically occurs when data controllable by a less-trusted actor is concatenated into a command string **interpreted by a shell**, causing part of that data to become operators, redirections, or additional commands. Impact can range from malformed input processing to reading/writing data, arbitrary command execution, or system disruption, depending on process privileges and runtime conditions.

**Key point:** Code invoking an external program does not automatically prove command injection. Actual risk depends on **whether a shell is involved**, whether program arguments can be interpreted as dangerous options, the data source, and existing controls.

### 1.1. A potentially risky data flow

~~~mermaid
flowchart LR
    A[HTTP query / body / header / upload metadata] --> B[Controller]
    B --> C[Service or helper]
    C --> D{How is data handled?}
    D --> E[Concatenated into shell command]
    D --> F[Passed as argument vector]
    E --> G[Shell parses syntax]
    F --> H[Executable receives discrete args]
    G --> I[Process behavior]
    H --> I
~~~

The two branches in the diagram **do not carry the same risk**. Passing an argument list directly generally prevents shell metacharacters in input from being interpreted as a second command; however, if an argument is interpreted by the target program as an option or sensitive path, **argument injection, path traversal, or unsafe business behavior** may still exist.

## 2. Shells, process APIs, and syntax boundaries

### 2.1. When is a shell involved?

On POSIX systems, shells such as `sh`/`bash` have syntax including quotes, command separators, pipelines, redirections, environment variables, and command substitution. On Windows, `cmd.exe` and PowerShell have their own syntax. **Never apply a POSIX escaping rule across all shells or platforms.**

Illustrative snippet in Java/Spring:

~~~java
@GetMapping("/api/preview")
public String preview(@RequestParam String label) throws IOException {
    // INTENTIONALLY UNSAFE: for analysis in a learning environment only.
    String command = "printf 'PREVIEW:%s\n' " + label;
    Process process = new ProcessBuilder("/bin/sh", "-c", command).start();
    return "preview-started";
}
~~~

In the example above, client-supplied `label` becomes part of a **string interpreted by `/bin/sh`**, not merely an isolated data argument. Input containing shell syntax can alter how the program runs. This endpoint also **does not wait for or collect process output**, as it solely illustrates the risk location; do not place this code in a real application.

Contrast that with invoking without a shell:

~~~java
String label = request.getParameter("label");
if (label == null || label.length() > 64) {
    throw new IllegalArgumentException("Invalid label length");
}

// POSIX/Linux demo: executable path and format string are controlled by the server.
ProcessBuilder pb = new ProcessBuilder(
        "/usr/bin/printf", "PREVIEW:%s\n", label);
Process process = pb.start();
~~~

Here `ProcessBuilder` passes the elements as **separate arguments** directly to the `printf` program without invoking `/bin/sh -c`. Special characters in `label` do not become shell operators. Still, the snippet omits timeout handling, stream consumption, exit codes, and OS permissions; a real program needs those—or better yet, **no process spawning at all for work Java can perform natively**.

In this example scenario, the simplest approach is actually:

~~~java
String preview = "PREVIEW:" + label;
~~~

**Top priority: eliminate shell/process invocation** when not required by business logic. Removing the sink reduces attack surface, operational overhead, and testing complexity.

### 2.2. Java-specific considerations

- **`ProcessBuilder("sh", "-c", command)`** or **`ProcessBuilder("cmd.exe", "/c", command)`** explicitly specifies a shell to interpret a string, so the source of `command` must be scrutinized closely.
- **`ProcessBuilder("tool", arg1, arg2)`** passes an argument vector directly. Shell metacharacters in `arg1` do not automatically spawn a second command, though `tool` might interpret the argument as an option, filename, or script.
- Java's **`Runtime.getRuntime().exec(String)`** **does not invoke a shell by default** like an interactive terminal shell. You must not assert that every `;`, `|`, or `$()` inside `exec(String)` is interpreted by a shell. Tokenization rules and how the executable parses arguments still require review.
- If `Runtime.exec` or `ProcessBuilder` **invokes a shell itself** and passes `-c`, `/c`, or `-Command`, the shell interpretation boundary becomes critical.
- Passing a string to an executable via an argument vector **does not guarantee complete safety**: **option injection** may exist, or the executable might invoke a shell internally.

### 2.3. Other runtimes

| Language / API | Common form | Risks to distinguish |
|---|---|---|
| Python `subprocess.run(cmd, shell=True)` | String interpreted by shell | Shell syntax from untrusted data |
| Python `subprocess.run([exe, arg], shell=False)` | Direct argument vector | Still assess option injection and `exe` behavior |
| Node.js `child_process.exec(command)` | Runs command in a shell | String concatenation of input can alter syntax |
| Node.js `child_process.execFile(file, args)` | Usually invokes executable with args | Does not automatically rule out option injection or special config cases |
| Java `ProcessBuilder("/bin/sh", "-c", cmd)` | POSIX shell interprets `cmd` | Command injection risk if `cmd` is influenced by input |
| Java `ProcessBuilder(exe, arg1, ...)` | Passes argument vector | Remaining risk depends on target program |

You cannot conclude a vulnerability exists from an API name alone; you must verify **the data source, how strings are combined, whether a shell is actually used, execution privileges, and reachability**.

## 3. Untrusted input sources and sinks to review

### 3.1. Common sources in web applications

| Source | Example | What to verify |
|---|---|---|
| HTTP query/path | `@RequestParam`, `@PathVariable` | Can the client pick arbitrary values, or does the backend map them to an allowlist? |
| JSON/form body | `@RequestBody`, `request.getParameter` | Can the field be modified via HTTP client independently of the UI? |
| Custom header/cookie | `X-Task-Name`, `Cookie` | Does a trusted component issue or overwrite this field? |
| Multipart upload | `MultipartFile.getOriginalFilename` | Does the client-sent filename reach a shell/tool command? |
| Database | A stored configuration field | Who writes that column? Is there an indirect user source? |
| Webhook/queue | `commandOption` from integration payload | Does the producer forward external data, and what validation occurs? |
| Environment/config | Env vars or config read by jobs | Who can edit them; is there an admin endpoint allowing updates? |

**Indirect sources** are critical: one request might write a report name to the DB, and later a worker reads that name and concatenates it into a command. SAST scanning only the worker may see the DB as the source and fail to connect it to the earlier user request.

### 3.2. Common sinks and sensitive conditions

In Java, inspect locations calling:

~~~text
ProcessBuilder(...)
ProcessBuilder.command(...)
ProcessBuilder.start()
Runtime.getRuntime().exec(...)
Wrappers such as CommandRunner.run(...), ScriptService.execute(...)
Libraries invoking executables or shells indirectly
~~~

Not every call carries identical risk. Record the **executable**, argument vector, shell options, working directory, environment, OS privileges, timeout, input source, and failure behavior.

### 3.3. Command injection vs. argument injection

**Command injection:** an untrusted value becomes **shell command syntax**, leading to operations beyond the intended command.

**Argument/option injection (often distinguished as CWE-88):** data is passed directly without a shell, but the target program treats the client-chosen string as a **control option** instead of data. For example, an executable takes a filename but also accepts flags that change where files are written or execution mode. No shell is needed for this variant.

**Mitigation:** prefer APIs without subprocesses; when an executable must be invoked, fix the executable path and control options, pass an argument list, use **`--`** to mark the end of options **if the program supports it**, allowlist task names/types, and restrict privileges/files/network. Never treat adding `--` as a universal fix for every tool.

## 4. Risk modeling before selecting tests

A command injection finding is meaningful only when you can describe:

1. **Who** can alter the input: anonymous, MEMBER, ADMIN, webhook provider, or another tenant's user?
2. **Where** input enters the program: query, body, filename, DB table, message?
3. **What operation** consumes the input: command string, shell option, file path, isolated argument?
4. **What privileges** the process runs with: restricted service account, container, or broad privileges?
5. **What controls** already exist: allowlist, dedicated API, fixed mapping, no-shell, sandbox, quota?
6. **Reachability conditions**: is the endpoint deployed, and which roles, code branches, and feature flags apply?
7. **Evidence gatherable without harm**: sanitized command logs, fake executor, sandbox response marker, unit/integration tests?

A threat model can be phrased as:

> Authenticated users can supply the `label` parameter. The backend concatenates `label` into a string passed to `/bin/sh -c`. If that execution path is active in staging and lacks other controls, input could alter command syntax. We will verify with harmless fixtures in an isolated sandbox without running write/delete commands or contacting external hosts.

That is a **testable hypothesis**. Conversely, saying "ProcessBuilder exists so the server has RCE" is an unsupported claim.

## 5. Non-destructive verification levels

In this lesson, **by default never attempt to execute extra commands against systems serving real users**. Order options from lowest impact to highest and pick the lowest level sufficient to establish evidence:

| Level | Technique | Evidence obtained | Conditions |
|---|---|---|---|
| 0 | Read source, config, SAST rules, and data paths | Can identify sinks/sources and design flaws | No requests sent to application |
| 1 | Unit test with **fake executor** recording argument vector | Proves whether data enters a shell command string | No real process spawned |
| 2 | Integration test with **stub executable** or mock service | Proves argument passing / execution path | Runs in sandbox with synthetic logs/fixtures |
| 3 | DAST on authorized staging with normal test inputs | Confirms route accepts input, validation, permissions | Capped requests and clear observation |
| 4 | A single harmless marker test in an **isolated lab** | Can verify shell interpreted extra syntax | Only with approval, isolation, and rollback |

**Do not assume suspicion requires jumping to Level 4.** Many defects are adequately confirmed via code review, fake executors, and unit tests. Sending shell syntax strings to an unauthorized endpoint is inappropriate even if the trailing command appears harmless.

### 5.1. Why harmless markers still need boundaries

A marker like **SAFE_CI_MARKER_01** is just a distinguishing string containing no secrets and requiring no external actions. In a fully owned lab, you can craft a **hypothetical command string** where a shell prints the marker to stdout:

~~~text
Normal data input:           demo-label
Lab-only marker test input:  demo-label; printf SAFE_CI_MARKER_01
~~~

The separator and `printf` command here are used solely to **observe the difference between input treated as data and input interpreted by a shell** in an intentionally vulnerable program built for learning. Never send such payloads to production or shared staging without explicit test authorization.

**Prohibited actions during non-destructive testing:** never read secret files, run delete/write/user-creation commands, make external network calls, perform outbound callbacks, alter permissions, launch background processes, run load loops, probe the OS, or scan out-of-scope hosts. Even "reading a file" can expose unauthorized data.

**Absence of a marker does not prove safety.** Output may be filtered, logs may omit stdout, the sink may not run, the shell may use different syntax, or a WAF may block the request. Without positive evidence, the conclusion must be *unverified* or *not reproduced under test conditions*, never automatically a false positive.

## 6. Designing tests with a fake executor — first priority

Instead of invoking a real shell, extract a process-execution interface to inspect the exact command/arguments the application intends to pass.

### 6.1. Java structure example

~~~java
interface CommandRunner {
    int run(List<String> argv) throws Exception;
}

final class FakeRunner implements CommandRunner {
    List<String> observed;

    @Override
    public int run(List<String> argv) {
        observed = List.copyOf(argv);
        return 0;
    }
}

final class PreviewService {
    private final CommandRunner runner;

    PreviewService(CommandRunner runner) {
        this.runner = runner;
    }

    void preview(String label) throws Exception {
        if (label == null || label.length() > 64) {
            throw new IllegalArgumentException("Invalid label");
        }
        runner.run(List.of("/usr/bin/printf", "PREVIEW:%s\n", label));
    }
}
~~~

The fake runner **only records the argument list**; it spawns no processes. Tests can pass a string containing shell characters like `;`, `|`, `&`, `$`, or quotes to prove the input remains inside **a single argument element** and does not become a command string sent to `/bin/sh -c`.

### 6.2. JUnit 5 test for expected behavior

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

class PreviewServiceTest {
    @Test
    void keepsUntrustedLabelAsOneArgument() throws Exception {
        FakeRunner runner = new FakeRunner();
        PreviewService service = new PreviewService(runner);

        String label = "demo; printf SAFE_CI_MARKER_01";
        service.preview(label);

        assertEquals(
                List.of("/usr/bin/printf", "PREVIEW:%s\n", label),
                runner.observed);
    }

    @Test
    void rejectsTooLongInput() {
        FakeRunner runner = new FakeRunner();
        PreviewService service = new PreviewService(runner);

        assertThrows(IllegalArgumentException.class,
                () -> service.preview("X".repeat(65)));
    }
}
~~~

**Interpreting the test accurately:** It proves the code passes an argument vector as designed in `PreviewService`; **it does not prove the OS, executable, framework, or other APIs are completely safe**. If another path calls `/bin/sh -c` or `subprocess` with `shell=True`, it still requires separate checking.

In a real workflow, classes and imports must follow the Java project layout, and tests run in a CI environment configured with JUnit. The example uses Java APIs supporting `List.of`, `List.copyOf`, and `String.repeat` per the corresponding Java version.

## 7. Combining Semgrep and CodeQL to narrow scope

### 7.1. Semgrep: spotting explicit shell invocations

An illustrative syntactic rule:

~~~yaml
rules:
  - id: java-shell-command-string-review
    languages: [java]
    severity: WARNING
    message: >-
      Detected ProcessBuilder invoking a shell with a command string.
      Trace the source of $CMD and determine whether the shell can be removed.
    pattern-either:
      - pattern: new ProcessBuilder("sh", "-c", $CMD)
      - pattern: new ProcessBuilder("/bin/sh", "-c", $CMD)
      - pattern: new ProcessBuilder("bash", "-c", $CMD)
~~~

This rule intentionally covers only **three specific ProcessBuilder constructor forms**. It does not verify that `$CMD` is untrusted, does not match every process invocation syntax, and can miss:

- Executables and flags assigned via variables or configuration.
- `CommandRunner` wrappers, constructor overloads, and `Runtime.exec` calls.
- Commands invoked via third-party libraries or external services.
- Windows shell names or other POSIX shells.
- Shells constructed first and configured later via `ProcessBuilder.command(...)`.

**Value of the rule:** surfaces locations needing review in pull requests. Do not treat every finding as an exploitable vulnerability; a fixed constant command string can also match. For real rules, create positive/negative fixtures and test with the exact Semgrep version in use.

### 7.2. Source-to-sink: when is taint/dataflow needed?

Suppose:

~~~java
@PostMapping("/api/preview")
String preview(@RequestBody PreviewRequest request) {
    return previewService.runPreview(request.label());
}

// In another service:
String runPreview(String label) {
    return shellWrapper.run("printf 'PREVIEW:%s\n' " + label);
}
~~~

A syntactic rule matching only shell calls may miss **the `@RequestBody` source** crossing multiple methods. Taint analysis needs to model:

| Component | Example | Check |
|---|---|---|
| Source | Request body field `label` | Can the client choose `label`? |
| Propagation | Controller → service → wrapper | Can the engine track through records/methods? |
| Sink | Wrapper calling shell `-c` | Does the value enter the command string or only a data argument? |
| Guard | Fixed allowlist/mapping | Does the guard actually block disallowed characters/structures? |
| Runtime | Staging endpoint, role, feature flag | Is the code path callable in the target environment? |

Semgrep provides **taint mode** to model appropriate sources, sinks, and propagators, while CodeQL has dataflow/taint tracking libraries for Java and other languages depending on the toolkit. Interprocedural/cross-file tracking, framework support, stored data, and wrappers vary by engine, license/mode, version, and specific rules or queries. **Never claim every path is covered.**

In particular, distinguish **context-appropriate sanitizers**: a function stripping only `;` does not block all shell syntax; `trim()` does not prevent command injection; a server-defined allowlist of tasks can be stronger than string escaping, yet still requires verification.

### 7.3. Reading findings without being misled by API names

| Finding | What it may prove | What must be verified |
|---|---|---|
| Calls `ProcessBuilder("/bin/sh","-c",x)` | Code passes `x` to a shell | Is `x` user-sourced and unconstrained? |
| `Runtime.exec(String)` with request data | Process invoked with input string | Is there a shell, and what are tokenization and option semantics? |
| `ProcessBuilder(exe, arg)` with argument vector | Input passed as an argument | Can `exe` interpret `arg` as a flag or script? |
| Taint from request to `run()` helper | Path exists per tool's model | What does the helper do, and does data reach a shell at runtime? |
| No shell found in repo | No finding under executed rules | Are there unscanned libraries, native code, wrappers, or modules? |

**False positives** must be judged against the rule's stated purpose: a rule flagging "every `sh -c` call for review" correctly triggers even on fixed commands; however, if it claims "untrusted input can alter shell syntax," you need source and impact evidence.

## 8. DAST with ZAP and verification using harmless inputs

### 8.1. Role of OWASP ZAP

ZAP can observe HTTP requests/responses, login states, redirects, cookies, bodies, and target endpoint behavior. However:

- An HTTP 200/500 does not prove a shell executed arbitrary data.
- A WAF-blocked request does not prove backend logic is safe.
- A response lacking a marker does not disprove a flaw when stdout is not returned.
- Active scan rules can generate many requests/payloads, so **do not enable them indiscriminately on command/process-invoking features**.

For this lesson, **prioritize testing via fake executors and self-controlled lab environments**, using ZAP to observe HTTP flows and authentication rather than as a bulk payload launcher to "prove injection."

### 8.2. Building a non-destructive test matrix

| Case | Input/test path | Expectation | Evidence to save |
|---|---|---|---|
| A — normal value | `label=demo123` | App handles per contract | Request/response and fixture logs |
| B — empty input | Empty `label` | Clear validation, no process spawned if invalid | Status, error schema |
| C — oversized | String longer than published limit | Properly rejected, no prolonged load | Unit assertion and status |
| D — special characters | String containing `;`, `&`, `\|` **as data** | Command structure unchanged in fake executor | Captured `argv` list |
| E — harmless marker | Marker used only in isolated sandbox | Not interpreted as extra command in fixed build | Fixture outcome and controlled process trace |
| F — invalid role | ANON calls privileged API | Does not reach sink without permission | Auth response, route, and role |
| G — simulated process error | Mock runner returns nonzero | App handles error cleanly without leaking secrets | Redacted response |

**The `|` in row D is sample data**, not an instruction to send pipeline commands to a real app. Test **with guidance and prior confirmation**; abuse-detection systems may flag such input, so use dedicated test endpoints/fixtures.

### 8.3. If a lab genuinely needs to demonstrate shell syntax

Execute only on an **isolated test machine/application owned by the team**, explicitly authorized to run an intentionally vulnerable program and easily restorable. Ensure:

- No secrets, real data, sensitive directory mounts, or external credentials exist.
- No outbound network egress; processes run with least privilege and CPU/RAM/time/process limits.
- Test stdout captures markers and automatic stop/reset controls exist.
- Limit to a handful of reviewed inputs—no bulk fuzzing or active scanning.
- Never test write/delete commands, real file reads, network callbacks, loops, or background jobs.

**Confirm injection only** when evidence shows the application interpreted data as an unintended operation in the test environment and confusion from echoed input, logs, caches, or fixtures is ruled out. If a marker appears solely because the app **echoes the input**, command execution is not proven.

### 8.4. Blind testing and ethical limits

Some command injections return no stdout over HTTP. Do not jump immediately to techniques relying on intentional delays, external host connections, or OS modifications for proof. Those tests can increase load, disrupt services, or exceed scope.

Instead:

1. Inspect SAST traces, data flows, and conditions reaching the sink.
2. Use a fake/stub executor with sanitized logs to prove the argument/command string.
3. Place tracing or **owner-approved** test hooks in an isolated environment.
4. If runtime confirmation is unavailable, record **UNCONFIRMED** or **NEEDS_REVIEW** with rationale and owner.

Never treat the absence of an HTTP-visible effect as evidence of "no vulnerability" when the target process has not been observed.

## 9. Preparing scope and stop criteria

### 9.1. Pre-request testing contract

A test plan should include:

| Item | Example |
|---|---|
| Goal | Prove `label` input does not alter shell syntax |
| Environment | Local lab or dedicated staging with fixtures |
| Approving owner | Service team and security owner |
| Origin | `https://preview-staging.example.test` |
| Endpoint/method | `POST /api/preview` on test build |
| Role | `TEST_MEMBER` |
| Data | Synthetic labels, non-sensitive marker |
| Max requests | Small approved count, e.g., no more than 10 cases |
| Rate/concurrency | Single-threaded, low rate |
| Prohibited actions | File write/delete, external network calls, high load, accessing real documents |
| Stop conditions | Unexpected errors, repeated 429/5xx, session loss, owner request |
| Evidence | Request/response, fake `argv`, version, fixture checksum |

Do not treat this checklist as a blanket license to scan arbitrary hosts. **Authorization must tie to the actual system, scope, and impact level**, not merely the phrase "safe command."

### 9.2. Protecting session and account state

When an API requires login, verify the account beforehand via an appropriate read-only identity endpoint. During longer runs, tokens can expire:

- **401 or redirect to `/login`:** verify session before claiming the endpoint was tested.
- **403:** may indicate role, CSRF, policy, or WAF; do not keep retrying to bypass restrictions.
- **200 HTML:** may be a redirected login page rather than an API response.
- **429 or 5xx:** throttle down/stop per budget; do not treat as command injection evidence.

ZAP needs an accurate context/allowlist, reliable logged-in/logged-out indicators, and proper session management per account. Never scan an out-of-scope IdP simply because login redirects there.

### 9.3. Appropriate timeouts and retries

Even a harmless marker should not be tested by repeating requests until an anomalous response appears. Set reasonable timeouts based on baseline behavior plus an overall test deadline. Never retry side-effecting requests unless you know whether the server already executed them.

If `429`/`503` returns a `Retry-After` exceeding the remaining test window, stop and record **BLOCKED_THROTTLED**. If the app loses authentication and cannot recover within approved scope, record **BLOCKED_AUTH**. If logs cannot be retrieved, record **INCONCLUSIVE_EVIDENCE** instead of guessing.

## 10. Priority defenses: eliminate shell, separate arguments, minimize privileges

### 10.1. Order of preference

1. **Remove OS command invocation if a library/API provides equivalent functionality.** For instance, format preview strings in Java instead of `printf`; use a ZIP library instead of shell commands to extract archives.
2. **If an executable must be called:** fix the executable path and control flags, pass a separate argument list via `ProcessBuilder`, and bypass the shell.
3. **Map input to a business allowlist.** For example, let the client choose `taskId` from `EXPORT_PDF`/`EXPORT_CSV`, and have the server construct the corresponding arguments; never accept arbitrary command lines.
4. **Validate input by context:** length, enum, character set, path, resource ID, object/tenant permissions, and filesystem boundaries.
5. **Harden execution:** least-privilege process user, dedicated working directory, controlled environment, timeout, output size limits, CPU/RAM, network, and error handling.
6. **Regression tests:** use fake executors and isolated integration sandboxes to prove data cannot become shell syntax.

**Escaping/quoting should not be the primary control.** Different shells have different rules; bugs across multiple quoting/encoding layers make the approach error-prone. If business logic truly requires a shell, treat it as a sensitive design and invoke only fixed scripts/tasks with strictly controlled arguments—never arbitrary user-concatenated strings.

### 10.2. Proper ProcessBuilder usage does not eliminate validation

Illustrative example handling a search term via `grep` on POSIX/Linux:

~~~java
String term = request.getParameter("term");
if (term == null || term.length() > 80) {
    throw new IllegalArgumentException("Invalid term");
}

Path fixedFile = Path.of("/srv/app/fixtures/demo.txt");

// grep, -F, and -- are server-selected values.
ProcessBuilder pb = new ProcessBuilder(
        "/usr/bin/grep", "-F", "--", term, fixedFile.toString());
Process process = pb.start();
~~~

In this illustration:

- **No `sh -c`**; `term` is an isolated argument.
- **`-F`** tells `grep` to treat `term` as a fixed string rather than a regex.
- **`--`** marks the end of options **when supported by `grep`**; it keeps `term` from being parsed as a flag.
- `fixedFile` is server-selected; users cannot arbitrarily change the path in this snippet.

This example is **not production-complete**: it needs timeouts, stdout/stderr draining to avoid deadlocks, exit-code checking, file access permissions, output size limits, and environment control. If business logic only needs text search, direct Java APIs can remove the executable dependency altogether.

### 10.3. Defense in depth

| Layer | Control | Role |
|---|---|---|
| Design | Do not invoke shell from requests | Eliminates primary risk source |
| Input handling | Task/argument allowlists, strict type parsing | Narrows values controllable by users |
| Execution | Argument vector, fixed executable, option terminator if supported | Prevents shell interpretation and option injection |
| Privileges | Non-root, no sensitive secrets/volumes | Limits blast radius if a flaw persists |
| Runtime | Timeout, CPU/RAM quota, process limit, egress control | Reduces resource exhaustion and unintended execution risks |
| Observability | Safe logs, telemetry, behavioral alerts | Supports detection and investigation |
| Testing | Source-to-sink SAST, fake executor, scoped DAST | Detects regressions and proves boundaries |

Containers or sandboxes **do not fix command injection**; they are a containment layer when flaws occur. Verify real process privileges and filesystem permissions rather than assuming containers always run unprivileged or without egress.

## 11. Triaging results: confirmed, false positive, and insufficient evidence

### 11.1. Triage matrix

| Observation | Reasonable interpretation | Next step |
|---|---|---|
| SAST spots `ProcessBuilder("sh","-c",cmd)` | Shell sink requiring review | Trace `cmd` source and guards; do not conclude injection yet |
| `cmd` is a fixed server-defined literal | Likely FP for a user-controlled injection rule | Document evidence, inspect config and builder paths |
| HTTP input concatenated into command string | Concerning source-to-shell path | Review scope and verify with fixtures/mocks, fix design |
| Fake executor sees input as one `argv` element | No shell interpolation on that test path | Check option semantics and other code paths |
| Marker appears only in HTML echoing input | Does not prove shell executed marker | Separate output sources from runner results |
| Isolated lab logs process executing unintended command | Strong evidence of injection in lab | Correlate source/version/impact, fix, and retest |
| DAST hits 403/429/timeout | Could be auth, quota, or network issue | Do not assume injection or safety |
| No marker seen, missing process logs | Insufficient evidence to conclude | Keep `INCONCLUSIVE`, add test hooks/fake executor |

### 11.2. False positives differ from "not reproduced"

A rule looking for **all `sh -c` calls** accurately reports even fixed commands; if policy requires reviewing those calls, it is not a false positive for that **policy rule**. However, if a finding asserts a user can alter shell syntax, source and dataflow evidence are required.

**"Not reproduced"** may happen because:

- The client lacked permission to call the endpoint.
- A WAF/proxy blocked the request before the backend.
- Input was normalized, though another path might still carry untrusted data.
- A branch only executes when a feature flag or state condition holds.
- Shell output is not returned over HTTP, hiding the marker.
- The scanner followed a login redirect and misread the response.

Only close as a false positive with **evidence disproving the rule's actual claim**, not merely because a payload produced no visible effect in staging.

### 11.3. Sample verification record

~~~yaml
finding_id: SAST-CMD-EXAMPLE-01
module: DEVSECOPS_SAST_DAST
source_revision: "<COMMIT_SHA>"
environment: isolated-lab
rule_id: java-shell-command-string-review
entry_point: "POST /api/preview"
actor: TEST_MEMBER
source:
  field: "label"
  controlled_by: "test HTTP client"
sink:
  api: "ProcessBuilder(\"/bin/sh\", \"-c\", command)"
  role: "isolated low-privilege process"
evidence:
  source_review: "Input appended to command string"
  fake_executor: "Captured command string without executing"
  runtime: "Only approved inert fixture; no external systems"
classification: "REQUIRES_FIX"
recommended_fix: "Remove shell; use server-owned operation and argv"
limits: "Evidence does not establish production exploitability"
owner: "team-preview"
~~~

This is an **example record**, not a real report. Real reports must record code paths, commits, roles, redacted request/response evidence, permission conditions, and unverified points. Never store credentials, stdout with sensitive data, or command lines containing secrets in CI artifacts.

## 12. Integrating command injection verification into CI/CD

### 12.1. Recommended verification layers

~~~mermaid
flowchart TD
    A[Pull request] --> B[SAST Semgrep / CodeQL]
    B --> C[Review source-to-shell and controls]
    C --> D[Unit tests with fake executor]
    D --> E[Integration tests in isolated sandbox]
    E --> F[Deploy staging with synthetic data]
    F --> G[DAST constrained by scope, role, rate]
    G --> H[Triage findings and check coverage]
    H --> I[Release gate per policy]
~~~

In real pipelines, separate **rules detecting shell structures** from **rules tracing HTTP taint into shells**. Both are valuable, yet have different success criteria and false-positive profiles.

### 12.2. Positive and negative fixtures for rules

| Case | Code/behavior | Expectation |
|---|---|---|
| Positive on syntax | `ProcessBuilder("/bin/sh", "-c", command)` | Shell review rule triggers |
| Positive on dataflow | Request field concatenated into command string | Appropriate taint rule triggers if modeled |
| Negative on shell rule | `ProcessBuilder("/usr/bin/printf", "%s", label)` | Rule matching only `sh -c` stays silent |
| Negative on user source | `sh -c` with fixed literal command | Policy rule may flag; user-source injection rule should distinguish |
| Wrapper via helper | User input → service → shell wrapper | Verify interprocedural analysis limits |
| Option injection | User input in separate arg parsed as flag by tool | Shell-only rules may miss; test separately |

**Re-run fixtures whenever rules change**, rather than relying solely on valid YAML syntax. Use a labeled dataset to measure precision/recall within tested scope; do not extrapolate fixture accuracy to the whole repository.

### 12.3. Gate conditions must reflect evidence

For new changes concatenating HTTP input into a shell command without proper controls, teams can enforce merge-blocking policies once rules and scope are validated. For unclear sources or legacy code findings, follow triage, baselining, and ownership processes; never disable whole rules just to "turn CI green."

DAST should run only against **approved requests and environments**, with low rates, reasonable timeouts, and no impactful payloads. If tests fail to reach endpoints due to lost auth or `429`, report **BLOCKED_AUTH/BLOCKED_THROTTLED**, never PASS.

### 12.4. Do not turn DAST into load testing or out-of-scope exploitation

Some techniques for proving command injection cause slow requests, high CPU processes, or outbound network calls. Those techniques **do not belong in default non-destructive testing** in this lesson. Security DAST requires clear boundaries; load testing, chaos testing, and red-teaming follow separate authorization processes. Never raise concurrency or loop endlessly to force signals to appear.

## 13. Practical exercise: evaluating a preview endpoint

**Scenario:** A Spring app in a private lab exposes `POST /api/preview` accepting `label`. The lab holds no real data, processes run unprivileged, and network egress is blocked. The team may test only harmless strings or fake executors; file writes/deletes, external calls, and load spikes are prohibited.

### Task A — Read the vulnerable code

~~~java
@PostMapping("/api/preview")
public void preview(@RequestBody PreviewRequest request)
        throws IOException {
    String command =
            "printf 'PREVIEW:%s\n' " + request.label();
    new ProcessBuilder("/bin/sh", "-c", command).start();
}
~~~

Identify the **source**, transformations, **sink**, role of `-c`, and why this is a **command injection candidate**. Distinguish what the source code shows from what must be verified at runtime.

### Task B — Write a shell-free fix

Propose a solution:

- Prefer building the preview string directly in Java.
- If an executable is needed in the lab, use a fixed argument list separating `label` into its own argument.
- Add length limits, business allowlists if appropriate, deadlines, process privileges, and output controls.
- Assess whether option injection or path handling risks remain.

### Task C — Design safe tests

Create at least five cases:

1. Valid label like `demo123`.
2. Empty label.
3. Label exceeding length limit.
4. Label containing shell metacharacters tested **solely as data** in a fake executor.
5. A harmless marker test case **strictly inside an authorized lab**, if syntax interpretation truly must be proven.

For each case, document **goal, input, observation steps, expectation, test authorization, and stop criteria**. Never use production data or externally impactful payloads.

### Task D — Interpret ambiguous results

| Observation in lab | What may you conclude? |
|---|---|
| 200 and response echoes `label` | ? |
| 403 from gateway | ? |
| 500 and no command logs | ? |
| Fake executor records `["printf", "%s", label]` | ? |
| Marker appears in logs from **test process** outside echoed input | ? |

### Task E — Draft an SAST/DAST/CI plan

Specify which Semgrep rule helps find shell invocations, which source/sink CodeQL/taint should connect, what fake executors should assert, and when to stop DAST. Explain how cases blocked by session loss or timeouts appear in coverage reporting.

### Answer hints

1. **A:** Source is `request.label()`; `command` is concatenated via `+`; sink is `ProcessBuilder` running `/bin/sh -c`. The shell can interpret syntax contributed by input; verify the endpoint actually reaches the sink and which actors can send input per policy.
2. **B:** If only building a preview, Java string processing is best. If a tool is required, fix the executable, pass an isolated argument vector, validate, drop privileges, and control timeouts/output.
3. **C:** Prioritize fake executors, synthetic inputs, and small case counts. Use lab markers only with approval, isolation, and meaningful logs; never escalate to write/delete commands or external connections.
4. **D:** Echoing does not prove execution; 403 only shows a blocking layer in test context; 500 indicates no root cause; isolated `argv` evidences the test call path; a marker from the process outside input echo can be stronger evidence, yet still requires checking setup and build version.
5. **E:** Syntax and taint rules serve different goals; CI tests should assert sinks never receive shell commands from input, separate blocked/inconclusive outcomes from passed, and verify roles and scope.

**Passing criteria:** The submission distinguishes shell injection from argument injection, avoids claiming `ProcessBuilder`/`Runtime.exec` always invoke a shell, defines a non-destructive test plan with stop criteria, and provides clear triage evidence.

## 14. Checklist before closing a command injection finding

- [ ] Identified accurate source, controlling actor, role, and data path to sink.
- [ ] Distinguished **shell command string** from **argument vector** and target program.
- [ ] Checked wrappers, intermediate libraries, runtime paths, and feature flags.
- [ ] Reviewed allowlists/validations/sanitizers **specifically for the shell or tool context**.
- [ ] Did not equate string escaping, `trim()`, length checks, or single-character blocklists with complete safety.
- [ ] Prioritized removing the shell, choosing dedicated APIs, or isolating `argv` with a fixed executable.
- [ ] Assessed option injection, path traversal, filesystem privileges, environment, and egress.
- [ ] Built fake/stub executor or unit tests with harmless data prior to DAST.
- [ ] If runtime testing is needed, ensured isolated environment, owner consent, and clear scope.
- [ ] Used no payloads that write/delete files, read secrets, make external callbacks, loop load, or spawn background processes.
- [ ] Bounded request counts, concurrency, duration, timeouts, retries, and stop criteria.
- [ ] Verified session, role, real backend response, and ruled out login redirects/WAF interference.
- [ ] Distinguished echoed markers from evidence that a process genuinely executed unintended actions.
- [ ] Marked cases lacking sufficient evidence as `INCONCLUSIVE`/`BLOCKED` rather than closing as false positive.
- [ ] Fixes and regression tests tie clearly to commit, rule version, and fixture data.
- [ ] Redacted tokens, secrets, personal data, and sensitive output from reports.

## Summary

**Command injection** is the defect of placing untrusted data where the system **interprets command syntax**, typically by concatenating request input into strings passed to a shell. **Spawning a process does not automatically mean invoking a shell**: distinguish shell command strings from argument vectors and also check option injection. In DevSecOps, Semgrep/CodeQL locate source-to-sink paths, fake executors and isolated integration tests verify behavior without impact, and ZAP observes HTTP behavior in authorized environments. Never use write/delete, secret-reading, outbound network, or load-generating tests to gather evidence when the goal is **non-destructive testing**. Conclusions are trustworthy only with a clear hypothesis, confirmed authorization, impact controls, synthetic data, evidence distinct from input echo, and regression tests enforced in CI/CD.
