# Detecting OS Command Execution from Input Data

## Lesson Objectives

Java and Spring applications sometimes need to invoke external programs for network diagnostics, document conversion, file compression, or launching system tasks. If application code passes data from an HTTP request, message queue, or untrusted source into a command execution call without proper controls, an attacker may influence the executed command or arguments. This is one of the key contexts where **SAST (Static Application Security Testing)** is needed to trace code before deployment.

This lesson belongs to the **SAST Java and Spring** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is identifying data paths from entry points to process-execution APIs, reading and verifying findings from **Semgrep** or **CodeQL**, distinguishing true alerts from false positives, and integrating checks into CI/CD. When runtime behavior cross-checking is needed, DAST testing with **OWASP ZAP** can be combined in an authorized environment.

After this lesson, you will be able to:

- Recognize untrusted data sources in Spring MVC/REST and asynchronous processing components.
- Distinguish launching a process directly from asking a **shell** to interpret a command string.
- Identify sources, data propagation paths, and sinks in command injection patterns.
- Read Semgrep rule examples and understand the role of CodeQL data-flow queries.
- Verify alerts based on execution paths, protective controls, and real-world impact.
- Choose safer remediations: dedicated Java APIs, fixed executables, argument lists, and allowlists.
- Write regression tests, track scan results, and handle findings in CI/CD.

## 1. What Is Command Injection?

**OS command injection** occurs when untrusted data can alter the meaning of a command executed by the operating system or a command interpreter. The most common case is code concatenating an input string into a command and passing that string to a shell such as **sh -c**, **bash -c**, or **cmd.exe /c**.

For example, a service intends to run a DNS lookup for a user-chosen hostname. If the program constructs a shell command by directly concatenating the hostname string, characters with special meaning to the shell may cause the program to process additional unintended operations. The privileges of the Java process then determine potential impact: reading files, making network calls, accessing secrets, or modifying data.

Not every process invocation is a vulnerability. A fixed command chosen by the system, running with restricted privileges and using no untrusted input, carries a different risk profile than a command built from HTTP parameters.

**Distinguishing two classes of issues:**

| Issue | Description | Context Example |
| --- | --- | --- |
| **Shell command injection** | Data becomes part of the syntax interpreted by a shell | Concatenating a hostname into a string passed to sh -c |
| **Argument/option injection** | Data becomes a program argument but is interpreted by the program as a flag or unintended action | Passing a value starting with a hyphen to a CLI with many options |
| **Abuse of functionality without injection** | Code invokes the intended program but lets users trigger arbitrary sensitive operations | Admin endpoint allowing launch of out-of-scope tasks |

Passing arguments as a separate array removes one layer of shell interpretation, but **does not automatically eliminate option injection, authorization flaws, or functional abuse**. Risk conditions must be evaluated against the executable and execution context.

## 2. Finding Paths from Input to OS Commands

Data-flow SAST analysis generally relies on three core concepts:

1. **Source:** where data can be determined externally.
2. **Propagation:** steps where data is assigned, concatenated, formatted, or passed through functions.
3. **Sink:** the sensitive API or operation consuming that data.

### 2.1. Common Sources in Spring

| Source | Example | Things to Remember |
| --- | --- | --- |
| URL parameter | Parameter annotated with **@RequestParam** | Client-controlled unless restricted by appropriate rules |
| Path variable | **@PathVariable** | URLs can carry data affecting a command |
| HTTP header or cookie | **@RequestHeader**, HttpServletRequest | Internal headers can also be spoofed if the gateway does not validate them |
| JSON/form body | **@RequestBody**, DTO, multipart | DTO validation does not inherently protect a shell |
| Servlet API access | request.getParameter(), request.getHeader() | Data must be traced across controller and service |
| Message queue, webhook, job | Payload or event from external source | Cannot be trusted by default merely because it runs outside an HTTP controller |
| Database, files, and cache | Values read from storage | Data may have been tainted in an earlier request (*second-order injection*) |

**@Validated**, **@Valid**, length constraints, or data types help restrict input, yet do not guarantee safety for every context. For example, a string valid under a permissive format can still contain shell control characters if used directly in a command string.

### 2.2. Sinks to Watch in Java

| Sink / Call Pattern | Automatically Runs a Shell? | Risks to Check |
| --- | --- | --- |
| **Runtime.getRuntime().exec(String)** | **Not by default**; Java splits the string into tokens to invoke a process | Input controls program or arguments; dangerous if executable is a shell or option-parsing CLI |
| **Runtime.getRuntime().exec(String[])** | Does not invoke a shell itself; array explicitly specifies executable/arguments | Input may control executable name or options; may explicitly invoke a shell |
| **new ProcessBuilder(...).start()** | Does not invoke a shell itself; runs the configured executable | If command is sh/bash/cmd and contains input, the shell interprets it; also check CLI arguments |
| **ProcessBuilder.command(...)** | Sets or modifies the command list before starting | Data may be appended after creating the builder; trace the entire chain of operations |
| Wrapper libraries invoking external processes | Depends on library | May hide Runtime/ProcessBuilder internally |

This is a common point of misinterpretation when reading scanner outputs: **Runtime.exec(String) is not equivalent to automatically running sh -c**. Seeing data concatenated into a string passed to Runtime.exec is not enough by itself to conclude shell metacharacters are executed. However, **argument injection**, unauthorized executable selection, or other risks may still exist.

### 2.3. Data Flow Diagram

~~~mermaid
flowchart LR
    A["HTTP request / queue / stored data"] --> B["Controller or message handler"]
    B --> C["Service / helper / String.format / concatenation"]
    C --> D{"Context-appropriate control?"}
    D -->|Missing or insufficient| E["Runtime.exec / ProcessBuilder / wrapper"]
    D -->|Accurate and complete| F["Constrained path"]
    E --> G{"Invokes shell or sensitive CLI?"}
    G -->|Yes| H["Finding requiring triage"]
    G -->|Unclear| I["Verify actual API and arguments"]
~~~

Sometimes source and sink live in different layers: the Controller only receives the parameter, the Service builds the command, and a Helper calls ProcessBuilder. Therefore, reading a single line of code rarely suffices to determine risk.

## 3. Vulnerable Spring REST Controller Example

Consider a DNS diagnostic endpoint in a test system. The following code **intentionally contains an insecure design for illustration; do not deploy to production**.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import java.io.IOException;

@RestController
@RequestMapping("/diagnostics")
class UnsafeDnsController {

    @GetMapping("/lookup")
    String lookup(HttpServletRequest request) throws IOException {
        // SOURCE: client-supplied parameter
        String host = request.getParameter("host");

        // PROPAGATION: concatenate input into command syntax
        String command = "nslookup " + host;

        // SINK: invoke shell; shell interprets command content
        new ProcessBuilder("sh", "-c", command).start();
        return "started";
    }
}
~~~

In this snippet:

1. **Source:** request.getParameter("host") brings HTTP data into Java.
2. **Propagation:** the concatenation operator creates the command variable.
3. **Sink:** new ProcessBuilder("sh", "-c", command).start() specifies a shell and passes the command string to the -c argument.
4. **Protective measures:** no hostname validation, allowlist, or privilege limits exist before the sink.
5. **Impact:** if the endpoint is reachable and commands run under service privileges, external data can influence what the shell executes.

For example, input with a command separator such as a hostname followed by **; echo audit-marker** can cause the shell to interpret another command besides the DNS lookup. This is only a benign illustration to understand **interpretation boundaries**, not a reason to test payloads against unauthorized systems.

A variant using Spring binding instead of the Servlet API must also be considered:

~~~java
@GetMapping("/lookup2")
String lookup2(@RequestParam String host) throws IOException {
    String command = "nslookup " + host;
    new ProcessBuilder("sh", "-c", command).start();
    return "started";
}
~~~

For SAST, these two cases have **syntactically different data sources**: the first calls getParameter, whereas the second directly receives a variable bound by Spring via @RequestParam. A rule modeling only getParameter can **miss** the Spring binding case unless corresponding sources are added.

### Risk Can Still Exist Without a Shell

~~~java
String host = request.getParameter("host");
new ProcessBuilder("/usr/bin/some-tool", host).start();
~~~

A separate argument array prevents a shell from interpreting special characters, but if **some-tool** supports dangerous options and host is allowed to start with an option-control character, input can still alter program behavior. Moreover, letting a public API invoke a system utility can introduce resource abuse risks. You must understand how the program parses arguments before concluding safety.

## 4. Signals to Look For During Java Code Review

Look for calls to **Runtime.exec**, **ProcessBuilder**, **ProcessBuilder.command**, and helper classes wrapping those APIs. Trace backward to input sources and invocation conditions.

| Signal | Preliminary Risk | Verification Question |
| --- | --- | --- |
| new ProcessBuilder("sh", "-c", userValue) | High if userValue is untrusted | Is there a path from HTTP/body/queue to that variable? |
| new ProcessBuilder("cmd.exe", "/c", command) | Windows shell interprets string | Where does command originate and is it constrained? |
| Runtime.exec(new String[]{"sh", "-c", command}) | Similar to explicit shell invocation | Is there proper validation? Is mixing input with command avoided? |
| Runtime.exec(commandString) | Not through a shell by default | What is the actual program? Is there executable/option selection risk? |
| ProcessBuilder("/usr/bin/tool", userArg) | Not through a shell | Can userArg become a dangerous CLI flag or out-of-scope path? |
| ProcessBuilder inside a service/utility | Easy to lose track of source | Which controller calls it? Are there multiple inputs or consumers? |
| Code calling a shell with a fixed string | May violate hardening policy | Is the string ever modified by user data? What are execution privileges? |

Indirect calls via Java reflection, plugins, external libraries, or generated code can cause SAST misses. Keyword searching for function names should never constitute the entirety of a security review.

## 5. Detecting with Semgrep: Structural Rules and Data-Flow Rules

**Semgrep** can locate dangerous syntax patterns and, in supported features/languages, analyze untrusted data flows. Start with structural rules to pinpoint shell invocations, then use taint analysis and review to distinguish risk levels.

### 5.1. Structural Rule: Finding Explicit Shell Invocations

Illustrative YAML example:

~~~yaml
rules:
  - id: demo.java.processbuilder-shell-invocation
    languages: [java]
    severity: WARNING
    message: >-
      Detected ProcessBuilder invoking a shell with -c.
      Check the command data source; avoid concatenating untrusted input
      and prefer Java APIs or an argument list without a shell.
    pattern-either:
      - pattern: new ProcessBuilder("sh", "-c", ...)
      - pattern: new ProcessBuilder("bash", "-c", ...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: Improper Neutralization of Special Elements used in an OS Command"
~~~

This rule may alert even on completely fixed commands because it only checks **how ProcessBuilder is called**. That is intentional rule behavior: identifying code paths for review. It does not prove client-controlled data is present. Severity and confidence are illustrative choices to calibrate against your codebase and team policy.

Cases it can miss: **Runtime.exec**, shell executables stored in variables, aliases/wrappers, command setup via the command() method, or other platform syntaxes. Document those limitations in the rule's documentation.

### 5.2. Illustrative Taint Rule: Source → Sink

The example below focuses on the **Servlet request.getParameter(...)** source and sinks passing a string as a shell command:

~~~yaml
rules:
  - id: demo.java.servlet-param-to-shell
    languages: [java]
    mode: taint
    severity: ERROR
    message: >-
      Data from request.getParameter may flow into a shell command.
      Verify the data path, validation, and reachability of the call.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: new ProcessBuilder("sh", "-c", $COMMAND)
      - pattern: new ProcessBuilder("bash", "-c", $COMMAND)
    metadata:
      category: security
      cwe: ["CWE-78"]
~~~

Meaning: the engine attempts to track data returned by getParameter through assignments/concatenations into the command argument passed to the shell. The rule uses a broad source pattern: **any call named getParameter** matching the shape may be treated as a source, not just HttpServletRequest. In real projects, constrain types and add precise sources/sinks to reduce false alerts and misses.

**Important limitation:** This rule **does not model parameters annotated with @RequestParam, @PathVariable, @RequestBody**, many propagation paths, or application-specific wrappers. Nor does it model valid sanitizers. Thus it is a learning example for reading rule structure, not a complete command injection control. Test rules and check your Semgrep version before using them as a CI blocking gate.

### 5.3. Distinguishing Pattern Matches from Vulnerabilities

| Source Code | Structural Rule | Sample Taint Rule | Interpretation |
| --- | --- | --- | --- |
| ProcessBuilder("sh", "-c", "echo ready") | Yes | No, if no untrusted source exists | Fixed command; policy review is still useful |
| ProcessBuilder("sh", "-c", "nslookup " + request.getParameter("host")) | Yes | Likely yes | Source to shell sink, prioritize verification |
| ProcessBuilder("sh", "-c", "nslookup " + host) with @RequestParam | Yes | Possibly no | Sample taint rule does not model Spring binding |
| ProcessBuilder("/usr/bin/nslookup", host) | No | No with sample sink | Not guaranteed safe; must still check argument/option injection |
| Runtime.exec(new String[]{"sh", "-c", command}) | No | No with written rules | Blind spot requiring additional rules |

The objective is to **understand detection logic**, not treat the output of two illustrative rules as an absolute standard for every project.

## 6. Detecting with CodeQL: Path and Context Analysis

**CodeQL** uses a database extracted from source code and libraries alongside QL queries to find risky conditions. For this topic, SAST practitioners should run Java security queries related to **command injection** included in the query suite matching the project's CodeQL version, then inspect the data-flow paths provided by the tool.

Typical workflow:

1. Verify the repository, commit, Java modules, and how the CodeQL database is built (extraction/build mode depends on language and version).
2. Select a Java security query suite with appropriate scope; confirm the queries actually executed.
3. Inspect the **source**, **dataflow** steps, **sink**, and code locations in SARIF/reports.
4. Cross-reference the Spring framework constructs used: controller parameters, DTOs, HTTP clients, services, queue handlers.
5. Check whether the dataflow path is feasible in runtime configuration, relevant authentication/authorization controls, and whether input can affect the command.
6. Add evidence or tests to verify; never conclude solely from severity labels.

A dataflow path from **@RequestParam** to **ProcessBuilder** carries different weight than simply noticing a class calls ProcessBuilder. Still, a SAST data path remains a **model of the code** and may lack knowledge of runtime configuration, out-of-band validation, or custom wrappers. Read the report and source code; do not assume the tool has proved every exploitation condition.

### What Can SAST Miss?

- Parameters from newer frameworks or custom project annotations not yet modeled by rules.
- Sources passing through wrapper classes, mappers, DTOs, or queues that the engine cannot trace.
- Executable/command names loaded from runtime configuration or plugins.
- Dynamically loaded code or sources not built/extracted into the database.
- Flaws depending on the shell, OS, environment variables, or deployment configuration.

When a finding is significant yet SAST lacks sufficient evidence, supplement with **code review, unit tests, controlled integration tests**, and DAST in an authorized environment. That is how static and dynamic testing complement each other to meet DevSecOps goals.

## 7. How to Triage a Command Injection Alert

Suppose a report has the following fields:

~~~text
Tool      : Semgrep / CodeQL
Rule      : java-command-injection (illustrative)
File      : src/main/java/example/DiagnosticsService.java
Source    : input from request
Sink      : ProcessBuilder ... start()
Severity  : High (illustrative value)
Commit    : abc123
~~~

Verify each assumption before picking a status:

| Step | Action Needed | Decision Question |
| --- | --- | --- |
| **1. Confirm scan target** | Check commit, branch, module, rule version, and build | Does the finding belong to current code? |
| **2. Confirm source** | Locate controller, binding, or upstream data source | Can a client/external party determine the data? |
| **3. Confirm propagation** | Trace through services, helpers, StringBuilder, String.format | Does data remain intact or alter the command? |
| **4. Confirm sink** | Inspect Runtime.exec, ProcessBuilder, actual shell/CLI | Is a shell explicitly invoked? |
| **5. Inspect defenses** | Check allowlists, argument modeling, authorization policies | Does the control protect the right sink type and all paths? |
| **6. Assess reachability** | Inspect endpoint mappings, authz, network, execution path | Under what conditions can an attacker reach it? |
| **7. Assess impact** | Inspect OS process user, container, secrets, filesystem, network | If command/arguments are controlled, what is the real consequence? |
| **8. Retest** | Fix code, add tests, and re-run the same rule | Is the root cause gone, or was the scanner just silenced? |

**Prioritization** should factor in exploitability, whether the endpoint is public, authentication requirements, process privileges, accessible secrets, and business impact. Tool-reported severity is merely a starting point.

### Triage Scenarios: Three Different Conclusions

**Scenario A — Real risk:** Spring takes a public parameter, concatenates it into a string passed to sh -c, with no valid restriction. This requires urgent remediation based on exposure and process privileges.

**Scenario B — Pattern match without proving injection:** ProcessBuilder only runs sh -c with a fixed command in an internal job. The structural rule accurately flags a shell call, yet there is no untrusted data flow. You can lower priority, switch APIs to reduce risk, or accurately record this as a shell-usage policy finding rather than confirmed command injection.

**Scenario C — Unclear:** A wrapper reads a string from the database and invokes a CLI, but who writes to the database is unknown. The proper status is **Needs information**, continuing to trace whether the input could have been tainted by an earlier process.

**False positives** require concrete rationale and evidence matching the rule's definition. For a rule that only flags shell invocation, a fixed shell call is still a **true match** even without an injection vulnerability. Never label something a false positive just to avoid handling it; if a rule named "command injection" has overly broad conditions, adjust the rule's targeting and message.

## 8. Best Remediation: Avoid Calling OS Commands

If the goal is an operation already supported by Java or a trusted library, use the corresponding API. This removes the command-interpretation layer and is usually easier to test.

| Need | Alternative to Consider |
| --- | --- |
| DNS lookup | **java.net.InetAddress**, appropriate DNS client library |
| Create, read, list files | **java.nio.file.Files** and **Path** |
| ZIP compress/extract | **java.util.zip** or appropriate ZIP library |
| Send HTTP requests | **java.net.http.HttpClient** or managed HTTP client |
| Image/document processing | Vetted safe library instead of calling a CLI through a shell |
| Run application tasks | Service API, job queue, or library instead of OS commands |

### Fixing the DNS Example with Java APIs

Instead of accepting an arbitrary hostname and concatenating it into a command, the following example only accepts hostnames from an **approved** set and resolves via Java APIs. This functionality still requires appropriate authentication, authorization, and rate limiting.

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SafeDnsController {
    private static final Set<String> APPROVED_HOSTS = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    @GetMapping("/diagnostics/dns")
    ResponseEntity<List<String>> lookup(@RequestParam String host)
            throws UnknownHostException {
        if (!APPROVED_HOSTS.contains(host)) {
            return ResponseEntity.badRequest().build();
        }

        List<String> addresses = Arrays.stream(InetAddress.getAllByName(host))
            .map(InetAddress::getHostAddress)
            .toList(); // Java 16+

        return ResponseEntity.ok(addresses);
    }
}
~~~

**Explanation:** there is no Runtime.exec or ProcessBuilder; the host is taken strictly from an allowlist and passed to Java's DNS API. The hostnames in the example are hypothetical. In a real system, restrict admin endpoint access, enforce timeouts/caching/rate limits, consider sensitivity of DNS results, and verify operational constraints. Even without command injection, permitting arbitrary DNS lookups can cause **SSRF/DNS probing** or information disclosure if uncontrolled.

Using **InetAddress** eliminates the path to a shell, but does not prove every security aspect of the feature is handled. Permissions, inputs, environment, and data access rights still require review.

## 9. When Invoking an External Program Is Unavoidable

Some systems must call a vendor-supported CLI tool. In that case, design around these principles:

1. **Fix the executable path** to an installed, controlled binary; never let the client pick the program name.
2. **Do not invoke a shell** unless there is an evaluated, unavoidable technical requirement.
3. **Pass each argument separately** using ProcessBuilder(List<String>) or varargs; never join into a shell string.
4. **Constrain data with business-meaningful allowlists** (e.g., permitted hostnames, operation enum), rather than relying solely on escaping.
5. **Understand CLI options:** data looking like a flag can change behavior; use **--** end-of-options markers when supported or tighten input constraints.
6. **Run with least privilege:** OS user, container, filesystem, network, and environment without unneeded secrets.
7. **Set timeouts and reclaim processes**; never spawn unbounded processes.
8. **Handle stdout/stderr safely:** avoid deadlocks from full pipes, and do not log secrets or sensitive responses.
9. **Limit concurrency and resources** so one API cannot spawn bursts of processes and exhaust the system.
10. **Do not treat generic validation as a shell sanitizer:** escaping rules differ across sh, bash, cmd.exe, PowerShell, and individual CLIs.

### ProcessBuilder Example with a Controlled Argument List

The example below assumes the application runs on an OS where **/usr/bin/nslookup** exists and that path has been verified in the environment. This snippet is not a universal solution for every OS or CLI.

~~~java
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.TimeUnit;

final class ApprovedDnsProcess {
    private static final Set<String> HOSTS = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    static int lookup(String host) throws IOException, InterruptedException {
        if (!HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host is not approved");
        }

        Process process = new ProcessBuilder("/usr/bin/nslookup", host)
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD)
            .start();

        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Diagnostic timeout");
        }
        return process.exitValue();
    }
}
~~~

Here the executable is fixed; host comes from an allowlist; arguments are passed separately, **not through sh -c**; stdout/stderr are discarded to prevent full pipes, and a timeout is enforced. **ProcessBuilder.Redirect.DISCARD** requires Java 9 or later. In real applications, still enforce concurrent process limits, OS privileges, handling of incomplete kills, output control, and proper runtime testing.

**Do not replace these controls with merely "filtering `;` characters."** A CLI can be dangerous through options, encoding, newlines, or data decoding even without semicolons. Use business-meaningful allowlists and avoid shells.

## 10. Writing Regression Tests Before Closing a Finding

A proper fix must prove both that **valid behavior still works** and that **unauthorized data does not reach a dangerous sink**.

### 10.1. Unit Tests for Input Policy

You can isolate the hostname allowance check into a simple function for independent testing without invoking an OS program:

~~~java
import java.util.Set;

final class HostPolicy {
    private static final Set<String> ALLOWED = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    static String requireApproved(String host) {
        if (!ALLOWED.contains(host)) {
            throw new IllegalArgumentException("Unapproved host");
        }
        return host;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class HostPolicyTest {
    @Test
    void acceptsConfiguredHost() {
        assertEquals(
            "staging-api.internal.example",
            HostPolicy.requireApproved("staging-api.internal.example")
        );
    }

    @Test
    void rejectsUnapprovedValues() {
        assertThrows(IllegalArgumentException.class,
            () -> HostPolicy.requireApproved("other.example"));
        assertThrows(IllegalArgumentException.class,
            () -> HostPolicy.requireApproved("staging-api.internal.example; echo test"));
    }
}
~~~

These illustrative tests **do not execute payloads**; they only verify the policy rejects out-of-list inputs. If the application must spawn a process, add tests via a mockable interface to verify **argv**, executable path, timeout, and absence of a shell; run integration tests in an isolated environment with restricted privileges.

### 10.2. SAST Testing and Behavioral Testing

| Test Type | Purpose | Expected Evidence |
| --- | --- | --- |
| Semgrep rule tests | Rules match dangerous patterns and ignore valid ones | Positive, negative, and boundary cases |
| Running CodeQL/Semgrep on fixed commit | Verify the data path to dangerous sink is eliminated | Report matching the new commit, no longer showing the same root cause |
| Unit tests | Verify allowlist and out-of-scope data handling | Tests pass, no unintended processes spawned |
| Controlled integration tests | Verify controller/service returns right results, handles timeouts/permissions | Sanitized logs, test environment and accounts |
| DAST/ZAP on authorized staging | Check executing endpoints and runtime discrepancies | Behavioral evidence, scope, and retest results |

If the scanner stops alerting merely because a method was renamed or a file path excluded, **the root cause may not be fixed**. Always re-verify the path from input to dangerous API.

## 11. Integrating Rules into CI/CD and Tracking Results

Detect early on pull requests and run full scans on a schedule or post-merge.

~~~mermaid
flowchart LR
    A["Java/Spring pull request"] --> B["Semgrep: patterns and taint"]
    A --> C["CodeQL: database and dataflow analysis"]
    B --> D["Deduplicate findings by root cause"]
    C --> D
    D --> E["Dev/AppSec verify source → sink"]
    E --> F{"Valid vulnerability?"}
    F -->|Yes| G["Fix, test, review"]
    G --> A
    F -->|No / insufficient data| H["Record rationale, evidence, owner"]
    H --> I["Track exceptions and coverage"]
~~~

| Timing | Task | Responsible Team |
| --- | --- | --- |
| On PR open/update | Run Java/Spring rules, report new findings in changed code | Dev, Platform CI |
| Post-merge or scheduled | Scan full modules, check build gaps and cross-file data paths | Platform, AppSec |
| After High/Critical triage | Prioritize fixes, regression tests, and policy compliance verification | Dev, AppSec |
| When changing frameworks/tools | Review source/sink models, rulesets, and rule tests | AppSec, Java leads |
| Before release | Review confirmed findings, time-bound exceptions, and test coverage | Release owner, risk owner |

Minimum output for a finding should include: **tool, rule version, rule ID, repository/commit, source and sink paths, initial severity, evidence, owner, triage decision, and retest steps**. Never store raw access tokens, cookies, or confidential secrets in CI reports or tickets.

### Block or Only Warn?

A policy may **block PRs when a new confirmed finding has an untrusted data path to a shell sink**, while keeping fixed-shell pattern alerts at review warning level. Policies must specify severity thresholds, verification criteria, code scope, and exception processes. There is no universal threshold for every organization.

Never treat a failed SAST job due to database creation failure, missing permissions, parse errors, or timeouts as a "security pass." Explicitly report **scan incomplete** and which code went unanalyzed.

## 12. Coordinating SAST with Safe DAST Testing

Semgrep and CodeQL can find source → shell sink flows before an application runs. ZAP checks HTTP behavior in a deployed environment. However, **DAST cannot automatically tell whether internal code invoked a shell**; an endpoint returning 200 OK does not prove safety.

When dynamic verification is needed:

- Use only isolated staging/test environments and systems the organization is authorized to test.
- Use non-destructive test data, low-privilege accounts, request budgets, and concurrency limits.
- Avoid triggering destructive commands, modifying real data, or interacting with out-of-scope third-party systems.
- Check input-blocking indicators via safe behavioral tests; cross-check logs with sensitive data redacted and review source code.
- Never rely on a single active scan with zero findings to conclude command injection is fixed.
- If signs of data or system impact appear, halt testing and follow incident response procedures.

DAST verifies live execution paths and exposure, while SAST pinpoints code root causes. Both techniques complement one another when clearly scoped and coverage-tracked.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming Runtime.exec(String) always runs a shell | Wrong exploitation conclusion | Verify executable, how Java tokenizes strings, and whether a shell is explicitly called |
| Assuming ProcessBuilder with argv is always safe | Misses option injection or CLI abuse | Check executable documentation, allowlists, and process privileges |
| Scanning only for the function name exec | Misses ProcessBuilder, wrappers, and cross-layer flows | Combine patterns, dataflow, review, and testing |
| Modeling only getParameter as a source | Misses @RequestParam/@RequestBody and queues | Add Spring and application sources matching the framework |
| Believing @Valid or generic escaping is enough | Input can still affect command syntax | Remove shell, use business allowlists, pass separate arguments |
| Suppressing a finding just because the endpoint requires auth | Hides paths via compromised or low-privilege accounts | Assess authz, privileges, and actual impact |
| Silencing SAST alerts without behavioral tests | Bug persists in wrappers or alternate execution paths | Add regression tests and retest the full flow |
| Ignoring process/container privileges | Underestimates impact | Inspect OS user, filesystem, network, and secret access |

## 14. Analysis Exercise and Solution

Given three hypothetical Java snippets:

~~~java
// A: Request input is concatenated into a shell command.
void a(String hostFromRequest) throws IOException {
    new ProcessBuilder("sh", "-c", "nslookup " + hostFromRequest).start();
}

// B: No shell called, but accepts an uncontrolled argument.
void b(String userArg) throws IOException {
    new ProcessBuilder("/usr/bin/some-tool", userArg).start();
}

// C: Only invokes a program with a fixed argument list.
void c() throws IOException {
    new ProcessBuilder("/usr/bin/id", "-u").start();
}
~~~

**Questions:**

1. Which snippet shows the clearest sign of shell command injection?
2. Which snippet still requires option injection analysis even without a shell?
3. Which snippet has no untrusted input in the example yet could still trigger a structural rule?
4. What additional evidence do you need before confirming risk and closing a ticket?
5. Propose a fix for snippet A if the real goal is a DNS lookup.

**Reference solution:**

| Sample | Assessment | Handling Direction |
| --- | --- | --- |
| **A** | Untrusted data path → shell string; clear command injection risk | Replace with InetAddress or appropriate DNS library; restrict hosts, permissions, and rate |
| **B** | No shell interpretation, but CLI option or unintended action risk remains | Read CLI specification, define allowlist, use end-of-options marker if supported, control executable |
| **C** | No external input in snippet; no data-flow injection observed | May still review process-invocation policy, privileges, and operational impact |

To conclude, you need to know the **origin of hostFromRequest/userArg**, whether the endpoint is reachable, what privileges the program runs under, which values are permitted, whether the build/deploy matches the reviewed code, and whether verification reproduced within an approved scope.

## 15. Pre-Closure Checklist for Findings

- [ ] Verified the exact commit, Java/Spring module, source path, and sink.
- [ ] Distinguished direct process invocation from explicit shell invocation.
- [ ] Considered command injection, argument/option injection, and functional abuse.
- [ ] Confirmed whether input can affect the command in a reachable execution path.
- [ ] Checked validation/allowlists, endpoint permissions, and process privileges.
- [ ] When fixing, prioritized dedicated Java APIs; if a CLI is needed, used a fixed executable and argument list.
- [ ] Implemented timeouts, resource limits, result handling, and safe logging for process calls.
- [ ] Added positive/negative tests, regression tests, and SAST results on the fixed commit.
- [ ] Open findings, false positives, or exceptions record evidence, owner, and review deadline.
- [ ] Did not mark results complete when the scanner failed or missed code coverage.

## Key Takeaway

To detect OS command execution risks in Java/Spring, trace **input data → transformations → process-creation APIs**, check whether the program invokes a **shell**, and assess how much input can alter commands or arguments. Semgrep locates dangerous patterns and configured data flows; CodeQL analyzes source–sink paths over a code database. The best fix is usually eliminating OS command calls in favor of appropriate Java APIs. When a CLI is unavoidable, enforce separate argument lists, allowlists, fixed executables, and least privilege. Always verify SAST findings alongside actual code, regression tests, and CI/CD coverage.
