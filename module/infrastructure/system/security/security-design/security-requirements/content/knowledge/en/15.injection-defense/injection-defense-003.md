# Command injection — Defense specifications when applications invoke external programs

## 1. Security goal: users choose business operations, not commands

A report export service receives a format and document name from a request. The development team concatenates these values into a string to invoke a conversion tool. When input can alter command structure or tool options, the caller can cause the system to perform actions outside authorized business operations.

**Command injection** occurs when externally influenced data is interpreted as a control portion of a command. The risk lies at the boundary between data and instructions, not merely in the presence of a “suspicious” character. CWE describes this issue category in [CWE-78 — OS Command Injection](https://cwe.mitre.org/data/definitions/78.html).

In the security requirements module, the goal must be translated into verifiable conditions:

- Callers can select only business operations and resources they are authorized to use.
- The executable, argument structure, and execution environment are determined by the system.
- Input data does not become a shell script, arbitrary options, or executable configuration.
- Processes hold only the privileges and resources required for a single job.
- Test results demonstrate actual behavior at the launch boundary, not just error-free responses.

This lesson focuses on how to specify and verify these conditions. Tool names, paths, and thresholds in the examples are assumptions of an illustrative system.

## 2. Distinguishing shell injection and argument injection

### 2.1. Shell injection: data passed into a command interpreter

An easily spotted anti-pattern is building a string and handing it to a shell:

```java
// Anti-pattern: userValue becomes part of the shell's command code.
String script = "report-tool --input " + userValue;

new ProcessBuilder("/bin/sh", "-c", script).start();
```

In this case, the shell parses the `script` string. Constructs like command separators, pipes, redirects, or substitutions can take on control meaning rather than data, depending on the shell and context.

Do not phrase defense as “strip semicolons.” A small blocklist does not capture full syntax and cannot handle differences across shells, operating systems, or quoting layers.

For ordinary business functionality, prefer designs that do not build shell scripts from request data. If a tool provides a direct API, evaluate using that API before keeping a command execution boundary.

### 2.2. Argument injection: things can still go wrong without a shell

Suppose the application invokes a binary directly using an argument list. Data is not parsed by a shell, yet the target program still has its own syntax.

If a caller passes a value like `--help` into a position the tool can interpret as an option, behavior can change. Another option might select a configuration file, output location, plugin, protocol, or processing mode outside business scope.

Therefore, “each value is one argument” protects only the argument-splitting boundary. It does not validate that the argument's meaning is permitted. CWE classifies argument boundary issues at [CWE-88 — Argument Injection](https://cwe.mitre.org/data/definitions/88.html).

| Check question | Shell injection | Argument or option injection |
|---|---|---|
| Who interprets the structure? | Shell or interpreter | Target program's parser |
| What can data do? | Alter executed command code | Alter tool options, operands, or mode |
| Is dropping the shell enough? | Removes a critical risk boundary | Not yet; an argument contract is still needed |
| Primary control | Do not build shell code from input | Fixed structure and tool-specific validation |
| Evidence | No shell in launch path outside design | Exact argument count, positions, and permitted semantics |

Command injection can also originate from data stored in a database, filenames, or internal messages. Data not arriving directly from the current request does not make it trusted command structure.

## 3. Reducing process invocations before adding filters

The first design question should be: does the system need to invoke an OS tool at all?

For instance, reading metadata, creating directories, or computing digests can typically be done using appropriate language APIs. Eliminating an external process reduces issues around command lines, inherited environments, and lifecycle management.

That does not mean every internal library is unconditionally safe. Data must still be validated, paths must still be authorized, and content processors may still require isolation. The benefit is removing an unnecessary command-interpretation boundary.

If a specialized binary is needed, the decision to retain it should document:

1. The business capability provided by the tool.
2. Why a suitable API or library is not yet used.
3. The deployed executable and version.
4. Mandatory options and disabled options.
5. Which data the tool reads, writes, or accesses over the network.
6. The owner of tool updates and the command-line contract.

OWASP prefers avoiding OS commands when suitable APIs exist; if invocation is necessary, data boundaries must be maintained and values validated per the tool. Reference [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html).

## 4. Data flow model to be specified

An illustrative report export design:

```text
Request: reportId + format
          |
          v
Authentication and authorization on reportId
          |
          v
Map format into business enum
          |
          v
Create internal job and server-managed paths
          |
          v
Factory builds fixed executable + argv
          |
          v
Launcher with defined environment and budget
          |
          v
Job worker or sandbox
          |
          v
Verify outcome before publishing success
```

Callers do not send `command`, `shell`, `extraArgs`, binary paths, or arbitrary commands. If an API accepts an `extraArgs` string and only checks its length, it lets the caller interfere with execution structure.

Data with differing control authority must be clearly separated:

| Component | Permitted source | Illustrative constraint |
|---|---|---|
| Executable | Trusted deployment artifact | Absolute path, unmodifiable by untrusted workers |
| Option names | Application code | Fixed set, not taken from requests |
| Export format | Enum from business contract | Mapped values only |
| Input path | Resource lookup after permission check | Belongs to the job's data area |
| Output path | Allocated by server | Not chosen by client filename |
| Working directory | Server-created job directory | Private permissions, free of unintended configs |
| Environment | Launcher policy | Required variable set, not arbitrarily copied from requests |
| Input contents | Untrusted data | Handled by tool as data per supported config |

Authorization must happen before creating processing side effects. A syntactically valid UUID does not prove the caller has permission to read a report or write to a job.

## 5. Argument contracts must be based on tool semantics

### 5.1. Do not check metacharacters alone

An argument containing only letters and digits can still select an unauthorized resource. An argument starting with a hyphen can be a valid option yet disallowed by business rules.

Thus, validation must answer “what does this value mean in this position?”:

- If a format, map from an enum.
- If an ID, parse then check permissions on the record.
- If a path, retrieve from the storage layer and enforce containment.
- If a URL, validate permitted destinations under dedicated network requirements.
- If a quantity, validate type and business range.
- If a search pattern or expression, assess whether the tool interprets it as a language.

A value occupying a single element of argv can still contain a subprogram, expression, or configuration if the tool supports that syntax.

### 5.2. End-of-options applies only per tool documentation

Some programs support `--` to mark the end of option parsing. Use this mechanism only when accurate for the tool, version, and argument position.

`--` is not a universal cure. Subsequent operands can still pick an unauthorized network target or out-of-scope file. Some tools also feature their own expansion mechanisms for wildcards, response files, or configuration sources.

Hence the contract must fix operand counts, operand types, and permitted expansion features. Do not insert `--` and skip authorization and content validation.

### 5.3. Do not add shell-style quoting to argument APIs

When using an API that accepts discrete arguments, do not wrap every value in quotes using a shell recipe. Those quotes can become literal data received by the program, or behave unexpectedly on another platform.

Use the target platform's API and contract. Behavior across POSIX, Windows, native executables, and script wrappers can differ; testing must occur in the actual deployment environment.

In particular, calling a script or wrapper does not prove the path is shell-free. You must examine whether that component goes on to concatenate input into a command string.

## 6. Verifiable security requirements set

The following IDs are examples linking risks, components, and evidence in a project.

### CMD-01 — Provide no arbitrary command execution feature

Business APIs must not accept executables, shell scripts, or arbitrary option lists from callers. Operations must be selected from a fixed business set.

**Evidence:** request schema; attempts to send unsupported fields; verification that no fallback branch accepts raw commands.

An administrative system with a genuine code execution feature needs its own authorization model and isolation. Do not treat it as an implicit exception for report export endpoints.

### CMD-02 — Executable and argv structure determined by the system

Every process invocation point must have a trusted executable and defined argument structure. Untrusted data must not choose binaries or generate option names.

**Evidence:** call-site inventory; structure factory; executable and argv values observed at the launcher.

### CMD-03 — Do not place input into interpreter code

Do not concatenate request data or untrusted stored data into strings passed to `sh -c`, `cmd /c`, PowerShell command strings, or equivalent interpreters.

**Evidence:** inspection of actual launch paths, including downstream wrappers and scripts; test doubles confirming structures contain no synthesized command strings.

If a fixed script is required, the data-passing boundary must be documented and it must be proven the script does not concatenate that data into code internally.

### CMD-04 — Validation per argument semantics

Business arguments must be parsed into appropriate types, bounded, and checked for corresponding permissions or scope. Do not rely on character blocklists as sole evidence.

**Evidence:** tests for option-like inputs, unauthorized IDs, out-of-bounds paths, out-of-range numbers, and stored-then-reused data.

### CMD-05 — Controlled environment and working directory

The launcher must enforce policies for environment, working directory, configurations, and tool dependencies. Input must not alter these values or load out-of-design plugins, configs, or helper programs.

**Evidence:** deployment manifest, config file permissions, passed variable set, and tests showing configs are not loaded from caller-writable locations.

### CMD-06 — Workers run with least privilege

Processes must not hold permissions to read secrets, write outside the job area, or access the network beyond defined needs. Account, filesystem, credential, and network permissions must match business requirements.

**Evidence:** runtime configuration and access-denied tests in a controlled environment.

Isolation reduces impact if a tool malfunctions; it does not make command string concatenation safe.

### CMD-07 — Bounded lifecycle and resources

Every job must have appropriate limits on duration, concurrency, input data, output data, and resources. Timeout, cancellation, and child-process cleanup behavior must be defined.

**Evidence:** tests with non-terminating tools, oversized output, full queues, and lingering child processes after cancellation.

### CMD-08 — Failures do not enable weaker execution paths

When a binary is missing, a format is invalid, or a tool fails, the system must not fall back to a shell string concatenated from legacy data. Failures must flow through the defined error policy.

**Evidence:** fault injection for launcher and tool failures; no extra launches outside the contract.

### CMD-09 — Do not publish unverified outputs

Exit codes and outputs must be verified per the tool contract. Partial, timed-out, or failed results must not be marked successful and exposed to download flows.

**Evidence:** job statuses, published outputs, and business side effects after each failure type.

### CMD-10 — Observability does not leak sensitive execution data

Do not log raw command lines, environments, or stdout/stderr when they may contain secrets or business data. Observability events must suffice to correlate jobs and failure reasons using appropriate metadata.

**Evidence:** logs and alerts across success, failure, and timeout scenarios; no leaked credentials or raw payloads.

## 7. Java example: building a structured execution descriptor

Suppose the system has a hypothetical Linux native executable `/opt/acme/bin/report-renderer`. The deployed version has a contract accepting exactly three options: `--input`, `--output`, and `--format`.

This example only constructs the execution descriptor. It does not launch the process and does not yet implement lifecycle management.

**Precondition:** `internalJobId` is a server-issued job ID after resource authorization; the job directory, input, and output are managed by the trusted storage layer. Do not take a caller's ID and assume authorization was already checked.

```java
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

public final class ReportInvocationPolicy {
    private static final String EXECUTABLE =
            "/opt/acme/bin/report-renderer";

    private static final Path JOB_ROOT =
            Path.of("/srv/report-jobs");

    public enum Format {
        PDF("pdf", "result.pdf"),
        TEXT("text", "result.txt");

        private final String toolValue;
        private final String outputName;

        Format(String toolValue, String outputName) {
            this.toolValue = toolValue;
            this.outputName = outputName;
        }

        public static Format fromApi(String value) {
            if (value == null) {
                throw new IllegalArgumentException("FORMAT_REQUIRED");
            }

            return switch (value) {
                case "pdf" -> PDF;
                case "text" -> TEXT;
                default -> throw new IllegalArgumentException(
                        "FORMAT_NOT_ALLOWED");
            };
        }
    }

    public record Invocation(
            List<String> argv,
            Path workingDirectory,
            Map<String, String> environment) {

        public Invocation {
            argv = List.copyOf(argv);
            environment = Map.copyOf(environment);
            Objects.requireNonNull(workingDirectory);
        }
    }

    public static Invocation forAuthorizedJob(
            UUID internalJobId,
            Format format) {

        Objects.requireNonNull(internalJobId);
        Objects.requireNonNull(format);

        Path work = JOB_ROOT.resolve(internalJobId.toString());
        Path input = work.resolve("source.bin");
        Path output = work.resolve(format.outputName);

        List<String> argv = List.of(
                EXECUTABLE,
                "--input", input.toString(),
                "--output", output.toString(),
                "--format", format.toolValue);

        return new Invocation(
                argv,
                work,
                Map.of("LANG", "C", "LC_ALL", "C"));
    }

    public static ProcessBuilder createBuilder(
            Invocation invocation) {

        Objects.requireNonNull(invocation);

        ProcessBuilder builder = new ProcessBuilder(invocation.argv());
        builder.directory(invocation.workingDirectory().toFile());

        builder.environment().clear();
        builder.environment().putAll(invocation.environment());

        // The hypothetical tool writes output to --output.
        // The example does not use stdout/stderr as business data.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        return builder;
    }
}
```

The core point is not the class name `ProcessBuilder`, but the data source and structure:

- The executable is a fixed deployment value.
- Option names are constants in code.
- Format is mapped to an enum, with no `extraArgs`.
- Paths are constructed from an internal root and job UUID, not from display filenames.
- No shell strings are created and callers are not asked for quoting.
- The example environment is constructed from a fixed set for the hypothetical Linux tool.

The `Invocation` record is only an immutable descriptor of an execution request; its public constructor does not prove the creator has execution rights. In a real application, the launcher layer must have appropriate call visibility and accept invocations only from controlled business paths. Do not expose an endpoint that deserializes this record directly from a request.

Clearing the inherited environment is a policy of this example, not a formula to copy verbatim across all OSes or tools. Which environment variables a tool needs must be identified and tested; dependencies resolved via PATH, loaders, libraries, or configs must also be part of the design.

Discarding stdout/stderr is appropriate only when the contract does not use those two streams. If diagnostics are needed, design a bounded capture mechanism and handle sensitive data properly. Do not replace it by dumping all output into logs.

Java documents commands, environments, working directories, and I/O in [ProcessBuilder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html). Correctness of the example must be verified against the actual binary and operating system the application deploys.

## 8. What the argv-building example does not solve

A correct argv structure is not enough to sign off on the entire system.

### 8.1. Trustworthiness of binaries and dependencies

An absolute path prevents choosing an executable purely by name lookup via PATH, but it does not protect if an attacker can replace the binary at that path. Libraries, plugins, configuration files, and helper programs used by the binary must also be controlled.

Artifacts need a trusted deployment source, proper permissions, and a clear update mechanism. A wrapper with a trustworthy name may still unsafely concatenate commands internally.

### 8.2. Permissions over data and paths

An input path passed as a discrete argument can still point to unauthorized data. Command injection defense does not replace path traversal checks, symlink controls, or file read authorization.

Output paths must also be allocated so they do not overwrite other resources. The tool must have appropriate write semantics, and the job directory must be protected from out-of-design modifications.

### 8.3. Internal tool languages or features

A tool might accept templates, expressions, embedded scripts, extended configs, or content referencing external resources. In that case, the interpretation boundary lies deeper than the command line.

You must specify which features are disabled, what content is allowed, and whether sandboxing is required. “Not going through a shell” does not prove a template or document processor cannot execute unintended functions.

### 8.4. Independence between permissions and structure

A caller can request an operation that is completely syntactically valid yet unauthorized. For example, another tenant's report ID can pass a UUID parser without error.

Therefore, argv structure tests and authorization tests must be two separate evidence groups. Both are needed to prove a job executes an authorized business operation.

## 9. Process lifecycle and resource limits

The launcher needs a clear contract instead of simply calling `start()` and waiting indefinitely.

An illustrative policy may stipulate each job processes at most one document, with a deadline, output ceiling, concurrency cap, and resource quota. Numbers must be chosen from system needs and budgets, not a universal timeout value.

Scenarios that must be defined:

1. The tool waits on stdin even though business logic does not supply input via that stream.
2. Stdout or stderr fills its buffer, blocking the process from continuing.
3. The tool spawns child processes that survive after the parent terminates.
4. A job is canceled while writing output.
5. The application restarts with lingering processes or partial files.
6. Multiple valid concurrent requests exhaust worker resources.

Java warns that failing to service process I/O can cause blocking or deadlocks; wait and destroy APIs also carry platform-specific guarantees that must be understood. See [Java Process API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html).

An HTTP-thread timeout does not mean the process has stopped. Requirements must verify actual status, handle partial outputs, and manage child processes. Under threat models needing full job control, OS-level process management or isolation may be needed rather than merely signaling a parent process.

Reading output to completion before checking its size does not protect memory. If capturing output, read with bounds while still draining streams to avoid deadlock. Behavior when exceeding limits must feed into the same cancellation and resource cleanup policy.

## 10. Testing at the launch boundary

### 10.1. Using a test double for the launcher

A test launcher can record the executable, every argv element, working directory, and the set of environment variable names without running the real tool.

Questions evidence must answer:

- Does the executable remain unchanged?
- Are the argument count and order exact?
- Does each business value occupy its exact intended slot?
- Does any shell or concatenated command string appear?
- Can requests add options or alter the working directory?
- Are sensitive variables inherited outside policy?

Do not use `String.join(" ", argv)` as sole evidence. Joining into a display string erases argument boundaries and can make two distinct invocations look identical.

### 10.2. Using a benign probe program in test environments

A project-managed probe can return the argument count and a structured representation of its arguments inside the test environment. This verifies the Java, wrapper, and OS boundary without running destructive actions.

Probes need only dummy data. Do not pass real tokens, credentials, or documents into test outputs just to “inspect the command line.”

### 10.3. Testing with the real tool

Test doubles prove structure construction, but do not prove the binary's parser interprets it properly. Integration cases must run on supported tool versions and operating systems.

If a program treats an argument as a config path or expression, tests must observe that behavior. Do not conclude safety merely because a semicolon was preserved intact in a single argv element.

## 11. Illustrative test matrix

| Scenario group | Test data or condition | Expected outcome |
|---|---|---|
| Valid business operation | Authorized ID, allowed format | One job with contract-compliant invocation |
| Out-of-set format | `custom`, string with spaces or options | Rejected before launch |
| Option-like input | `--help` value in disallowed field | Does not alter tool structure or mode |
| Metacharacters | Dummy string with separators, pipes, newlines | Does not become shell code; invalid fields rejected per contract |
| Unauthorized identifier | Syntactically valid UUID from another tenant | Resource not read or processed |
| Command-structured filename | Name metadata containing special characters | Does not enter command line as control syntax |
| Stored-then-reused data | Name or configuration from old record | Same trust boundary still enforced |
| Wrapper or script | Deployment path with intermediary component | Does not re-concatenate input into command code |
| Unwanted environment | Config, plugin, or search path variables from parent | Does not exceed permitted set |
| Binary or exit code error | Missing tool, processing error | No fallback to shell, no success published |
| Timeout and large output | Probe tool with controlled behavior | Canceled per policy, bounded resources, partial output managed |
| Child processes | Job attempts to spawn child under controlled scenario | No tasks left running beyond allowed lifecycle |
| Input/output paths | Attempted reference outside job area | Rejected or blocked by appropriate controls |
| Error logs | Tool error message containing dummy sensitive data | Full command, environment, or output not leaked |

Test payloads should be chosen to measure behavior without needing dangerous consequences. The goal is proving input cannot escalate privileges or alter execution structure, not attempting impact on real systems.

If data like `--help` is used, ensure that feature is benign in the test tool and do not use its response as sole evidence for all argument injection types.

## 12. Designing acceptance criteria and evidence

A criteria set may include:

1. Complete inventory of process invocation sites in scope, including background jobs and wrappers.
2. Each call site has a business justification, fixed executable, and finalized argv structure.
3. No field allows callers to submit raw commands or arbitrary extra options.
4. Request data is not concatenated into shell or interpreter code.
5. Business parameters are parsed to types and authorized before job creation.
6. Binaries, dependencies, working directories, and environments are controlled via deployment.
7. Runtime executes with defined privileges, resource limits, and network policies.
8. Timeouts, errors, and cancellations do not trigger weaker fallbacks or publish unverified output.
9. Test doubles and integration tests confirm the same structure and execution semantics.
10. Logs, alerts, and test reports do not expose sensitive data.

Evidence should include sanitized invocation structures, probe outputs, job statuses, runtime configurations, and observed side effects.

Do not use “no 500 error” or “response lacks command output” as PASS conditions. Unintended side effects can occur without being reflected in the response. Measure the exact boundaries and resources the requirement protects.

If a wrapper or behavior on Windows has not been verified, explicitly note the evidence limitation rather than extrapolating from Linux results. Command-line differences must be tested on the corresponding deployment platform.

## 13. Insufficient specification patterns

| Phrasing | What is missing | How to clarify |
|---|---|---|
| “Block special characters” | Fails to define parser and semantics | Drop shell, fix argv structure, and validate per parameter |
| “Using ProcessBuilder is safe” | Callers may still pick options or interpreters | Specify executable, argument slots, and data sources |
| “Escape every string” | Quoting is context-dependent; option injection remains | Use structured APIs and tool contract |
| “Already have `--`” | Operands may still be unauthorized | Restrict operands, targets, and tool features |
| “Input from database is trusted” | Data may have been user-created earlier | Track provenance and hold boundary at sink |
| “Running in a container is enough” | Container may have overly broad rights or network | Keep structural defenses and verify isolation config |
| “Using absolute paths” | Binary, config, or dependencies may be writable | Protect artifacts and deployment environment |
| “HTTP timeout handles it” | Process may continue running | Control job lifecycle and child processes |
| “No output means no injection” | Impact may not return in the response | Observe invocation and affected resources |

## 14. Requirement-building exercise

An API receives `documentId`, `format`, and `options`. It looks up the filename in the database, concatenates it into a shell string, and runs a conversion tool. The worker inherits the full application environment and runs under the same account authorized to read service configs.

Write a proposed specification:

1. Remove or replace the `options` field with concrete business choices.
2. Distinguish data from the database from trusted command structure.
3. Specify permitted executable, argv, working directory, and environment.
4. State the authorization check on the document before creating the job.
5. Select permissions and read/write areas the worker genuinely needs.
6. Write criteria for timeouts, tool errors, and partial outputs.
7. Design a benign probe to verify the argument boundary.
8. Identify which tests require the real binary and real deployment platform.
9. Define investigative logging without recording raw commands or secrets.

The output must be evidence-linked requirements, not merely a character-stripping function. A successful design must ensure callers can request only authorized business operations through system-controlled execution structures.

## 15. References

- [CWE-78 — OS Command Injection](https://cwe.mitre.org/data/definitions/78.html): boundary between data and command structure.
- [CWE-88 — Argument Injection](https://cwe.mitre.org/data/definitions/88.html): argument and option boundary.
- [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html): avoiding OS commands when possible and controlling passed data.
- [Java ProcessBuilder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): process creation attributes.
- [Java Process API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): I/O, waiting for termination, and process management.

Command injection defense requires holding the boundary from business API down to the final program interpreting the data. Dropping the shell and separating argv form the foundation; argument contracts, authorization, environments, and end-to-end evidence allow system behavior to be verified.
