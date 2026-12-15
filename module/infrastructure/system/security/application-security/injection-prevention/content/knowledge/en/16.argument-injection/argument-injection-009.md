# Proper Use of ProcessBuilder: Separating argv and Preventing Argument Injection in Java

## 1. Why Must ProcessBuilder Be Used Properly?

**`java.lang.ProcessBuilder`** is the Java API for launching external programs with a list of command components (executable and arguments), setting the working environment, redirecting I/O streams, and managing the created process. It is a common choice when a Java application needs to invoke OS tools such as document processors, transcoders, metadata readers, or approved administrative utilities.

In the **Argument injection** chapter of the **Injection Prevention** module, two questions must be distinguished:

1. **Is client data parsed by a shell as command syntax?** When calling `ProcessBuilder` directly with an executable and separate argv, there is normally **no intermediate shell**.
2. **Can the target program interpret a client-supplied argv as an option, special path, configuration file, expression, or action?** **Yes, absolutely.** This is the core of **argument/option injection**.

For example, a backend calls a content search program to process a user-entered keyword. Even though Java does not invoke `sh -c`, if the keyword starts with `-` and is placed where the program parses options, it can still be interpreted as a control flag instead of the text to search for.

**Key message:** `ProcessBuilder` helps preserve the boundary between shell and arguments when used properly, yet **does not turn every argument into safe data**. The application must still verify the executable's contract, option allowlists, path validation, access permissions, and resource limits.

This lesson sits in the same injection prevention scope as SQL/NoSQL, LDAP, XPath, templates, XSS, and prompt injection: **an untrusted string can become active syntax if passed to a sink improperly**.

### Learning Objectives

After this lesson, readers can:

- Write `ProcessBuilder` calls properly with an executable/arguments list, without shell strings.
- Distinguish shell injection, argument/option injection, and semantic bugs in the target program.
- Use `--` when **the specific tool supports it**, combined with allowlists for flags and business arguments.
- Configure executable paths, environment, working directory, and input/output data safely.
- Manage timeouts, process termination, process trees, stdout/stderr, and resource limits.
- Design unit/integration tests confirming untrusted values cannot become arbitrary commands or options.

## 2. How Does ProcessBuilder Actually Launch a Program?

Basic usage:

```java
ProcessBuilder pb = new ProcessBuilder(
    "/usr/bin/grep",
    "-F",
    "--",
    "hello world",
    "/srv/app/approved/notes.txt"
);
Process process = pb.start();
```

Conceptually, the command list corresponds to these components:

| Position | Java string | Role to the target program |
| --- | --- | --- |
| 0 | `/usr/bin/grep` | Server-selected executable path. |
| 1 | `-F` | Server-selected flag: literal string search, no regex. |
| 2 | `--` | End-of-options marker in GNU grep, explicitly added by the server. |
| 3 | `hello world` | **One argument**: search string including the space. |
| 4 | `/srv/app/approved/notes.txt` | File path from a server-side allowlist. |

**No shell automatically splits `hello world` into two arguments, processes `;` or `|`, or expands `*`.** However, `grep` still parses arguments according to its own syntax. That is why we deliberately use `-F` and `--` per the **GNU grep on Linux** contract.

Do not write:

```java
// WRONG: a single string containing both command and arguments does not mean
// Java will parse it like a shell.
new ProcessBuilder("/usr/bin/grep -F hello notes.txt");

// VERY DANGEROUS if rawInput comes from the client: explicitly invokes a shell.
new ProcessBuilder(
    "/bin/sh", "-c", "grep -F " + rawInput + " notes.txt"
);
```

In the first example, Java may try to launch an executable named after the entire string, causing an error rather than splitting on spaces. In the latter example, `/bin/sh -c` **is a shell**, so the shell will interpret the string containing input.

### Constructor Forms and Command Lists

```java
// Using varargs, each element is a separate argument.
new ProcessBuilder("/usr/bin/grep", "-F", "--", term, file);

// Or using a structured list.
List<String> argv = List.of("/usr/bin/grep", "-F", "--", term, file);
new ProcessBuilder(argv);
```

`ProcessBuilder.command()` lets you inspect/modify the argument list. Do not share a mutable `ProcessBuilder` across requests or threads: builder configuration is mutable and is not an authorization mechanism. Create a fresh builder from validated values for each task, or use a command-management abstraction that prevents untrusted code from altering the executable or options.

**Platform note:** On Unix, the OS receives separate argv when executing the binary. On Windows, process creation/command-line reading involves differing quoting mechanisms and target-program parsers; Java attempts to quote arguments properly yet cannot guarantee every executable/`.bat`/`cmd.exe` interprets quoting by one rule. Test on the actual production platform and never pass untrusted data into shell/batch parsers.

## 3. How Does Shell Injection Differ from Argument Injection?

```mermaid
flowchart TD
    A["Client input"] --> B{"How does the app invoke the executable?"}
    B -->|"sh -c / cmd /c + string"| C["Shell parser"]
    C --> D["Shell command injection risk"]
    B -->|"ProcessBuilder with separate argv"| E["Program argument parser"]
    E --> F{"Client controls option / DSL / URI?"}
    F -->|"Yes"| G["Argument/option injection risk"]
    F -->|"No: allowlist + data contract"| H["Program receives data as intended"]
    H --> I["Least privilege + timeout + resource limits"]
```

| Bug class | Point where data is misinterpreted | Anti-pattern example |
| --- | --- | --- |
| **Shell injection** | Shell parses input into operators, command substitution, pipelines, redirects... | `sh -c "tool " + userInput` |
| **Argument/option injection** | Target program treats an argument as a flag or action | `tool userSuppliedValue` when value can be parsed as an option |
| **Path/argument misuse** | Program accepts special paths, URIs, globs, or internal conventions | Passing raw path/URL without policy to the tool |
| **DSL injection** | An argument contains the target program's own language | Passing raw queries, scripts, filters, regexes, or templates |
| **Environment/PATH hijack** | Lookup of executable/libraries/runtime settings is controlled | Invoking an unfixed executable or inheriting untrusted environment |
| **Data exposure / resource abuse** | Process can read, write, or process outside permitted scope | Arbitrary file/tenant selection, unbounded stdout, missing timeout |

Separating argv primarily handles the **shell boundary**; it does not protect all sub-languages implemented by the executable. A utility may treat `@file` as a response file, `-` as stdin, `file:` as a local URI, or an argument as a configuration expression; those conventions **depend on each program**.

Therefore, a good security review must inspect the **target executable's documentation/contract**, not stop at checking that the code used `ProcessBuilder`.

## 4. Common Anti-Patterns

### 4.1. Explicitly Invoking a Shell with a String Containing Input

```java
// UNSAFE: rawName comes from an HTTP request.
String cmd = "grep " + rawName + " /srv/app/approved/notes.txt";
new ProcessBuilder("/bin/sh", "-c", cmd).start();
```

Placing data into `sh -c` allows the shell parser to interpret special characters. Replace with separate executable and argv rather than trying to "escape the shell" as a default fix.

### 4.2. Avoiding the Shell Yet Still Taking Options from the Client

```java
// UNSAFE: userTerm can be treated by the program as an option.
new ProcessBuilder(
    "/usr/bin/grep",
    userTerm,
    "/srv/app/approved/notes.txt"
).start();
```

With many CLI tools, a value starting with `-` can be viewed by the parser as an option. Even without a shell, the target program can still change behavior. The protective pattern on GNU grep is using static flags like `-F` and `--` to terminate the option region, then passing the pattern and file.

### 4.3. Letting the Client Choose the Entire Command List

```java
// UNSAFE: caller decides executable and arguments.
List<String> argv = request.getCommands();
new ProcessBuilder(argv).start();
```

This is not merely "insufficient escaping": the API has handed the client authority to **choose which program to run**. Do not support a generic endpoint accepting a command array from requests, even if each string is passed as a separate argv.

### 4.4. Inserting an Option Assumed to Be "Harmless"

```java
// UNSAFE if rawMode can be an arbitrary option/structure.
new ProcessBuilder("/opt/app/bin/converter", rawMode, fixedFile).start();
```

If users are only supposed to pick `fast` or `quality` mode, the backend must map them to **server-defined** options rather than passing `rawMode` verbatim to the executable. A character-valid value can still represent a dangerous mode or an out-of-contract action.

### 4.5. Using `--` as a Universal Solution

`--` is a common convention to end options in many Unix/GNU utilities, **not a universal guarantee for all executables**. Some programs do not support it; some have custom syntax, subcommands, response files, or secondary parsers. Nor does `--` stop a program from treating an argument as a URL, special path, regex, or script.

**To use `--` safely, verify the exact utility and position that accepts it**, and place it only after server-managed options.

## 5. Complete Java Example: Searching a Literal String in an Allowed File

Suppose the application has only two internal documents stored in a server-managed directory. An endpoint lets users search for a **literal string** in an allowed document. This is a **Linux, GNU grep, Java 17** example illustrating `ProcessBuilder` and the option injection boundary. If the business task can be done with pure Java I/O (such as reading small files with `Files`), **prefer not spawning a subprocess**.

Contract:

- `docKey` may only be `terms` or `policy`.
- `needle` must be a string of 1 to 100 Java characters, containing no NUL or control characters; for line searching, newlines are out of contract.
- The file path is chosen from a server registry; the request **carries no raw path**.
- The executable and flags `-F`, `--` are server-fixed.
- Output does not need to be read because the endpoint only answers **present/absent**; exit code `0` means found, `1` means not found, and other codes are errors per the GNU grep contract.
- The child has a timeout, stdin is closed, and stdout/stderr are never returned directly to the client.

```java
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SafeDocumentSearch {
    private static final long MAX_WAIT_SECONDS = 2L;

    private static Path approvedDocument(String key) {
        if ("terms".equals(key)) {
            return Path.of("/srv/app/approved/terms.txt");
        }
        if ("policy".equals(key)) {
            return Path.of("/srv/app/approved/policy.txt");
        }
        throw new IllegalArgumentException("Unknown document");
    }

    private static String validatedNeedle(String raw) {
        if (raw == null || raw.isEmpty() || raw.length() > 100) {
            throw new IllegalArgumentException("Invalid search term");
        }
        for (int i = 0; i < raw.length(); i++) {
            if (Character.isISOControl(raw.charAt(i))) {
                throw new IllegalArgumentException("Control character denied");
            }
        }
        return raw;
    }

    public static boolean containsLiteral(String docKey, String rawNeedle)
            throws IOException, InterruptedException, TimeoutException {
        Path approvedPath = approvedDocument(docKey);
        String needle = validatedNeedle(rawNeedle);

        ProcessBuilder pb = new ProcessBuilder(
            "/usr/bin/grep",
            "-F",                      // fixed-string, not regex
            "--",                      // GNU grep: end of options
            needle,                    // single data argument
            approvedPath.toString()    // server-selected file
        );
        pb.directory(new File("/srv/app"));
        pb.environment().clear();
        pb.environment().put("PATH", "/usr/bin:/bin");
        pb.environment().put("LC_ALL", "C");

        // API returns a boolean so no need to hold output in memory.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process p = pb.start();
        try {
            // Close stdin pipe so the program does not wait for unexpected input.
            p.getOutputStream().close();

            boolean finished = p.waitFor(
                MAX_WAIT_SECONDS, TimeUnit.SECONDS
            );
            if (!finished) {
                throw new TimeoutException("PROCESS_TIMEOUT");
            }

            int status = p.exitValue();
            if (status == 0) return true;
            if (status == 1) return false;
            throw new IOException("SEARCH_TOOL_FAILED");
        } finally {
            // Illustrative cleanup path. Need a supervisor if the tool spawns
            // descendants or a strict whole-task deadline is required.
            if (p.isAlive()) {
                p.destroy();
                if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
                    p.destroyForcibly();
                    if (!p.waitFor(1, TimeUnit.SECONDS)) {
                        throw new IOException("PROCESS_CLEANUP_FAILED");
                    }
                }
            }
        }
    }
}
```

### Why Does This Example Prevent the Injection Path Described?

1. `approvedDocument` is an allowlist by business key. Users do not control the executable name or file path.
2. `validatedNeedle` validates input at runtime, bounds size, and rejects control characters. This is application policy, not a "shell escape" function.
3. `new ProcessBuilder(executable, arg1, ...)` places each component as a separate argument element. There is no `sh -c`, `bash -c`, or `cmd /c`.
4. `-F` switches the pattern to a **literal string** instead of a `grep` regular expression. That is protection at the **target program's context**.
5. `--` (per GNU grep) prevents dash-prefixed strings in subsequent arguments from being interpreted as flags. This protects the **option parser**, which is distinct from avoiding the shell.
6. `pb.environment().clear()` strips unnecessary environment variables. `PATH` and `LC_ALL` are set intentionally; the executable is still invoked by absolute path.
7. `Redirect.DISCARD` is used for stdout/stderr since the function only needs the exit code, avoiding full pipes when no reader exists. Do not use `Redirect.DISCARD` for stdin; after `start()`, the application explicitly closes `p.getOutputStream()`.
8. `waitFor(timeout)` only waits—it **does not automatically terminate the child**. The `finally` block sends a stop request and force-kills if needed. Cleanup logic can be affected by `InterruptedException` or infrastructure failures; production needs an appropriate process supervisor/cleanup policy.

**Limitations of this illustration:** `grep -F` can match across multiple lines and operates according to locale, encoding, file size, or binary file handling. Checking `raw.length()` counts UTF-16 code units, not bytes or Unicode code points. For strict Unicode contracts, add string validity checks and validate the final representation. Files in the registry must have managed permissions to prevent unintended symlinks/hardlinks or file swaps. You must verify **the user is authorized to read the specific document** before calling the function.

## 6. Argument/Option Injection Rules and the Meaning of `--`

A CLI program typically has a grammar like:

```text
executable [options] [--] [operands...]
```

Yet that is only a common pattern, not a mandatory standard for every tool.

### 6.1. Types of Arguments to Inspect

| Input or syntax | Why it needs checking | How to handle |
| --- | --- | --- |
| Argument starting with `-` | Can be treated as an option if the parser has not exited flag mode | Select options on the server; use `--` when supported by the tool |
| `--output`, `--config`, `--exec` | Some options change files, config, or actions | Do not accept raw options from users; map from business enums |
| String after `--` | No longer an option per the tool's convention | Can still be a **dangerous path/URI/DSL** |
| `@response-file` | Some tools read extra arguments from the specified file | Check the tool's contract and forbid/control that syntax as needed |
| Standalone `-` | Can mean stdin/stdout | Allow only if intended and I/O streams are managed |
| Wildcard `*` | Not expanded by a shell if shell is unused, yet **the tool may glob itself** | Depending on the tool, pick literal mode or an allowlist |
| URLs and special schemes | Tool may access network, local files, or auxiliary protocols | Allowlist protocol, host, path, and network policy |
| Regex, filter, expression | One argv can be an entire sub-language | Use literal APIs or the sink's safe compiler/parser |
| Filename with spaces | If argv is split properly, remains one argument | Do not add shell quotes manually; keep as one element |
| NUL or control characters | May be impossible to pass safely via OS argv or break parsers/logs | Reject per input contract |

### 6.2. Why Not Check Solely with a Blacklist?

If you only forbid semicolons or pipes to "prevent injection", you are thinking only of shell syntax while ignoring the real meaning of `--config`, `--output`, `@file`, or DSLs. Conversely, a valid string containing spaces, quotes, or Unicode characters is not necessarily dangerous if passed properly as data and the target program does not evaluate it as code.

**Define the valid data type for each argv position**: filename, URL, operation enum, string literal, integer, filter, or file descriptor. Then validate at each data-receiving slot rather than using one generic `sanitizeCommand(String)` function for every tool.

### 6.3. What If the Tool Does Not Support `--`?

Do not blindly add `--` and assume it is safe. Options include:

- Using a native/library API instead of a CLI.
- Passing data via stdin or a safely created file, if the tool itself supports it and I/O streams are bounded.
- Using operand-only syntax guaranteed by the tool's documentation; avoid letting input sit in option-parsing positions.
- Constraining fields with a strict allowlist, or not implementing features that allow arbitrary input.
- Selecting a different executable with an interface that cleanly separates structure from data.

An argument **does not become safe simply by being last**. Behavior must be verified against the exact CLI version used in deployment.

## 7. ProcessBuilder: Configuring Environment, Paths, and Working Directory

### 7.1. The Executable Must Be Trusted

If calling `new ProcessBuilder("tool", ...)`, the runtime may search for the executable using `PATH`/OS lookup rules. A compromised environment or working directory can cause the application to run the wrong binary.

For critical tools:

- Use a server-configured/packaged **absolute** executable path, such as `/usr/bin/grep`.
- Keep directories containing binaries and dependent libraries writable only by trusted admins/CI.
- Never let clients choose the binary name, script, working directory, or environment variables.
- Restrict OS privileges of the service account; never run tools as root/administrator unnecessarily.
- Track updates and verify tool versions/behavior; valid options can change across releases.

### 7.2. `environment()` Is Not a "Secret Vault"

`ProcessBuilder.environment()` returns a mutable map of the environment to be applied to the child. By default, the child can inherit the parent's variables. If the environment holds secrets or runtime-affecting settings, launching a tool can accidentally leak or be influenced by them.

Pass only the minimal required set of variables. `PATH`, `HOME`, `TMPDIR`, `LANG`/`LC_ALL`, proxy variables, Java/Python loader variables, or shared library settings can alter program behavior. Do not pass caller-chosen environment values without a contract and validation.

**Do not call `environment().clear()` mechanically** if the executable needs system environment variables to work properly (especially on Windows). Identify the required variable set and test in a real environment.

### 7.3. `directory()` Is Not a Sandbox

`pb.directory(new File(...))` sets the process's **working directory**, not a restriction preventing access to other directories. A program with permission to read files outside the working directory can still read them when given an appropriate path.

For user-selected paths:

1. Prefer accepting a **resource ID** and mapping it to a server-verified path.
2. Check access permissions before launching, including tenant/role and file permissions.
3. If paths must be resolved from input, define the allowed root, proper canonicalization, and an explicit symlink policy.
4. Avoid TOCTOU (files swapped between check and use). For untrusted files, you may need to open safely, copy to a service-owned staging directory, or use interfaces supporting file descriptors.
5. Do not treat `startsWith(root.toString())` on raw strings as safe path validation: use Path APIs and account for symlinks, case, and normalization per OS.

## 8. Stdout, Stderr, Stdin, and Hanging Risks

`ProcessBuilder` can read/write standard streams via `Process.getInputStream()` (child's stdout), `Process.getErrorStream()` (child's stderr), and `Process.getOutputStream()` (child's stdin).

A common mistake is:

```java
Process p = new ProcessBuilder("/opt/app/bin/tool", fixedArg).start();
int code = p.waitFor(); // Can hang if the child fills stdout/stderr pipes.
```

If the child continuously writes to stdout or stderr while the parent does not read, OS pipe buffers can fill up, causing the child to **block on write** and never exit. The parent's `waitFor()` will keep waiting.

Appropriate strategy per case:

| Need | Handling |
| --- | --- |
| Need exit code only | `redirectOutput(Redirect.DISCARD)` and `redirectError(Redirect.DISCARD)`; close stdin if unused. |
| Need small output | Read **concurrently** with `waitFor`, cap bytes, and apply deadlines/cleanup. |
| Output may be large | Stream with backpressure and quotas; do not buffer everything in RAM. |
| Want merged stdout/stderr | `redirectErrorStream(true)` as needed, still capping total output. |
| Need to feed input to tool | Write to stdin separately, close when done, cap size and timeout write operations too. |
| Process logging | Store only needed metadata/error categories; never log raw secrets, internal paths, or unfiltered output. |

In Java, `Redirect.DISCARD` sends **output** to be discarded (Java 9+); do not use it as a generic input redirect. If there is no input, close `p.getOutputStream()` so the child sees EOF.

**Do not use `inheritIO()` by default in request-handling services** if tool output can contain customer information or exceed log limits. Explicitly decide where data goes, who can read it, and its quota.

## 9. Timeout, Cancellation, and the Process Tree

`ProcessBuilder.start()` returns a `Process` for the application to manage its lifecycle. A process can run too long, hang on I/O, spawn other processes, or leave partial files. Time and resource limits are **defense in depth** alongside injection prevention.

### 9.1. `waitFor(timeout)` Does Not Automatically Kill the Child

```java
Process p = new ProcessBuilder(
    "/usr/bin/sleep", "10"
).redirectOutput(ProcessBuilder.Redirect.DISCARD)
 .redirectError(ProcessBuilder.Redirect.DISCARD)
 .start();

p.getOutputStream().close();

boolean finished = p.waitFor(1, TimeUnit.SECONDS);
if (!finished) {
    p.destroy(); // Requests termination of the direct child.
    if (!p.waitFor(200, TimeUnit.MILLISECONDS)) {
        p.destroyForcibly();
        p.waitFor(1, TimeUnit.SECONDS);
    }
}
```

This example only illustrates the deadline for the **direct child**. `destroyForcibly()` does not automatically ensure descendant processes are terminated. A descendant may keep holding files, CPU, network, or pipes after the parent exits.

### 9.2. Tracking and Constraining the Process Tree

- On Linux/Unix, use process groups/sessions, supervisors, or cgroups/containers as appropriate. Stopping the root PID does not mean the entire process tree has stopped.
- On Windows, consider Job Objects or a supervisor supporting tree termination. `ProcessHandle.descendants()` can help observe, yet is only a point-in-time snapshot, not complete containment.
- When an HTTP client disconnects or the server shuts down, define a job cancellation policy or offload to a clearly managed background worker.
- Tasks with side effects should use staging and publish outputs only after successful completion; timeouts do not automatically roll back partial work.
- When handling `InterruptedException`, code must propagate or restore interrupt state properly and ensure cleanup paths do not leave running children behind.

### 9.3. Resource Limits Beyond Timeouts

| Limit | Reason |
| --- | --- |
| Wall-clock timeout | Prevents a process from holding a worker slot too long. |
| CPU/memory | Prevents a task from consuming excessive resources **before** timeout. |
| PID/process count | Limits unexpected spawning of descendants. |
| Stdout/stderr bytes | Prevents exhausting RAM, logs, or disk. |
| Input/file size | Prevents processing huge data or costly loops. |
| Concurrency/queue | Prevents concurrent requests from exhausting the host even if each process has a timeout. |
| Filesystem/network scope | Reduces impact if an executable or argument is abused. |
| Retry budget | Prevents creating duplicate tasks after timeouts; handle idempotency. |

Timeouts **are not proof a command is safe**: an unwanted command can cause damage before expiring. The strongest defense remains reducing process privileges/capabilities and keeping input from controlling executables or options.

## 10. Windows, Unix Differences, and Utilities with Custom DSLs

**Unix/Linux:** `ProcessBuilder` typically launches executables with separate argv. No extra quotes are needed around arguments containing spaces when passed as a single `String` element. If you deliberately invoke `sh -c`, `bash -c`, or a script that parses strings itself, you have brought a shell/parser back into the flow.

**Windows:** process creation and command-line parsing differ. Some executables use custom parsers; batch files or `cmd.exe /c` reintroduce shell syntax. Use explicit executables, avoid calling `cmd.exe`/`powershell.exe` from untrusted requests, and test quoting on the exact Java/Windows version and target program.

**Tools with custom DSLs:** such as programs supporting scripts, filter formulas, templates, regexes, or response files. Once argv is separated properly, data can still be interpreted by the **tool's parser**. If business logic only needs literal strings, use literal mode; if structured expressions are required, build ASTs/DSLs via safe APIs or use an approved template registry.

### Use Java Libraries Instead of External Commands When Possible

For certain tasks, native APIs eliminate an entire attack surface:

- Computing SHA-256: `java.security.MessageDigest`.
- Reading/filtering small file contents: `java.nio.file.Files` and bounded Java logic.
- Simple compression/extraction: Java stream APIs, though path traversal/zip bomb policies are still required.
- HTTP handling: `java.net.http.HttpClient` with URL, host, scheme, and DNS/network policy checks.

However, switching to a library does not solve everything automatically: path traversal, XML/JSON/template injection, document access permissions, and resource exhaustion must still be handled in context.

## 11. Testing ProcessBuilder and Argument Injection

Tests should run in an isolated development/QA environment with dummy data, restricted roles, and controlled test executables. **Never test by executing destructive commands or affecting production data.**

### 11.1. Test Matrix

| Scenario | Input or state | Expected result |
| --- | --- | --- |
| Normal search string | `hello world` | Remains **one argv**, not split on spaces. |
| String starting with `-` | `--help` as search data | With GNU grep `-F --`, does not turn into help option. |
| Shell metacharacters | `;`, `\|`, `&`, `$`, quotes | Not parsed by shell; if in contract, handled literally. |
| Regex-like pattern | `a.*b` | `grep -F` matches literal characters, does not treat `.*` as regex. |
| Caller-chosen path | `../../private/config` | No raw path API; invalid docKey rejected. |
| Caller-chosen executable | `command=other-tool` | Cannot affect fixed executable path. |
| Out-of-contract option | `mode=...` outside enum | Rejected, does not become control argv. |
| Response-file syntax | Input like `@config` | Treated only as data if tool/contract permits; does not auto-read response file. |
| NUL/newline/control | String with control chars | Schema rejects before `start()`. |
| Unicode and spaces | Valid Unicode keywords | Does not break argv; actual encoding tested per OS/tool. |
| Filename starting with `-` | Authorized file with option-like name | `--` works per tool contract; does not select option. |
| Out-of-scope file/tenant | Valid `docKey` but caller lacks permission | Authorization denies before running child. |
| Missing executable | Test env intentionally lacks tool | Classify spawn error, never leak internal path to client. |
| Exit code 0 | String present in test file | Returns `true`. |
| Exit code 1 | String absent in test file | Returns `false`, not confused with timeout. |
| Other exit code | File/permission error | Returns controlled error, does not leak stderr. |
| Overdue execution | Valid test child held long | Sends kill, reaps/cleans up per policy. |
| Large output | Test tool produces heavy output | Streams or redirects per quota; no memory exhaustion. |
| Child spawns descendant | Test tool launches sub-process | Observed and handled via group/supervisor as required. |
| Cancelled request | Client disconnect/shutdown | Does not abandon out-of-policy jobs. |
| Concurrent requests | Exceeds max slots | Concurrency limited, prevents DoS. |
| Windows deployment | Executable and args with spaces/Unicode | Verified actual parser/quoting on target platform. |

### 11.2. Unit Testing Command Intent Before Spawning

A testable design pattern separates **building the argv configuration** from **calling `start()`**. For example:

```java
// Unit test pseudocode for command-building helper.
List<String> argv = makeGrepArgs(
    "terms",
    "--help"
);

assertEquals("/usr/bin/grep", argv.get(0));
assertEquals("-F", argv.get(1));
assertEquals("--", argv.get(2));
assertEquals("--help", argv.get(3));
assertEquals(
    "/srv/app/approved/terms.txt",
    argv.get(4)
);

// No shell "-c" string or raw executable from request.
```

`makeGrepArgs` here is a hypothetical helper extracted from `containsLiteral` in a real architecture; the sample above does not declare this method. Unit tests help prove argv structure. Integration tests are still needed against the controlled utility to confirm the **specific executable's argument parser** and behavior on the real OS.

### 11.3. Important Pass Criteria

Do not just assert the API returns `200` or throws no exception. For boundary inputs, verify:

1. Executable path remains fixed.
2. Count, order, and meaning of argv stay within contract.
3. Input does not become an out-of-policy option, script, URI, or path.
4. No shell/batch parser is invoked unintentionally.
5. Process exits and is cleaned up within budget.
6. Unauthorized data is neither read nor written; output does not leak secrets.
7. All errors are classified properly: validation, spawn, nonzero exit, timeout, output limit, cancellation.

## 12. Common Mistakes

- **"ProcessBuilder automatically prevents all injection."** It primarily helps pass commands/argv directly; the target program can still interpret arguments as options or DSLs.
- **"Each component is passed separately, so input validation is unnecessary."** A separate argument can still be `--config`, a file path, a URI, or special syntax.
- **"Using `--` guarantees safety."** Not every tool supports `--`; it does not block secondary parsers or path read permissions.
- **"A regex allowing only letters and digits is enough."** Letters and digits can still represent dangerous business options; validate **meaning** per field.
- **"Wrapping strings in quotes makes it safe."** With separate argv, shell quotes are unnecessary; adding quotes can alter data or break the tool's parser.
- **"With a timeout, invoking a raw shell is fine."** Timeouts do not prevent shell injection and do not limit immediate impact.
- **"`directory()` locks the process inside that folder."** It only sets the current working directory, not a filesystem sandbox.
- **"Once the process exits, the entire process tree has exited."** Descendants can live on or hold pipes/files.
- **"Ignoring stdout causes no problems."** Undrained pipes can hang the child; redirect or read with bounds.
- **"Every Java environment behaves like Linux."** Windows quoting, batch/parser behavior, and signal semantics differ.
- **"Logging the full command line helps debugging."** It can expose secrets, PII, sensitive paths, and caller-controlled data.
- **"Using an absolute executable path is enough."** You still must check file paths, permissions, environment, output, option semantics, and resources.

## 13. Implementation and Code Review Checklist

1. Is an external process truly needed? Can a safer Java/library API satisfy the requirement?
2. Is the executable selected by the server via a trusted path, never taken from untrusted input?
3. Are `new ProcessBuilder(executable, arg1, ...)` or properly typed argv lists used, avoiding `sh -c`, `cmd /c`, and shell strings?
4. For each client-influenced argument, has its meaning in the **tool's parser** been determined?
5. Are options and subcommands mapped from server-defined enums/allowlists?
6. Is `--` placed in the right position for a supporting tool, along with literal mode if the program has regex/DSL support?
7. Are file paths, URLs, resource IDs, working directory, and environment checked for provenance and permissions?
8. Do the app/child run with least privilege, restricted filesystem/network access, and dependencies/binaries managed by trusted parties?
9. Are stdin/stdout/stderr bounded so they cannot hang the child or overflow logs; are handles closed/reclaimed?
10. Are timeouts, cancellation, child reaping confirmation, and platform-specific descendant/process-tree policies in place?
11. Are memory, CPU, PID, concurrent request, queue, output, and temp file limits enforced?
12. Are errors classified and returned safely, with logs carrying request IDs without leaking secrets?
13. Have tests checked metacharacters, dash-prefixed values, Unicode, options/DSLs, path/tenant boundaries, exit codes, timeouts, and Windows/Unix differences?

**Core principle:** **using ProcessBuilder with a fixed executable and separate argv is necessary yet insufficient**. To prevent argument injection, **keep option, command, and structural authority in the server's hands**, validate each value against the target tool's contract, control resources/paths, and handle the complete process lifecycle. A client string must never become a shell command, executable, or option wielding authority beyond the API's purpose.
