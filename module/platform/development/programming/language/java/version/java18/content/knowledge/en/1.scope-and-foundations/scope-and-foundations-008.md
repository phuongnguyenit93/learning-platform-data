# Structuring Minimal Examples With Inputs, Expected Outcomes, Exceptions, and Environment Information

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Present a reproducible and verifiable Java example: inputs, working directory, execution command, stdout, stderr, exit code, expected exceptions, and environment details. Apply this structure to default UTF-8, Simple Web Server, Javadoc snippets, the resolver SPI, reflection, and `MethodHandle` on modern JDKs.

## 1. A Technical Example Needs Enough Data to Be Reproducible

A short code snippet is not necessarily a verifiable example. Readers also need to know:

- Which JDK/compiler/runtime is used?
- From which working directory is the run command invoked?
- What are the exact inputs, encoding, and any network or filesystem dependencies?
- What output must appear on stdout?
- Are any messages expected on stderr?
- With what exit code must the process terminate?
- If an error occurs, which exception is expected and does it appear directly or wrapped?
- Which results are stable by contract, and which depend on OS, locale, DNS, vendor, or JDK version?

A good minimal example answers these questions without forcing readers to guess the environment.

### 1.1. Distinguishing Code Samples, Smoke Tests, and Regression Tests

| Type | Purpose | Required contents |
|---|---|---|
| Code sample | Illustrate an API or concept | Short code, sample input, illustrative output, preconditions |
| Smoke test | Confirm the environment and basic feature work | Run command, environment conditions, pass/fail outcomes, exit code |
| Regression test | Prevent a known bug from returning | Fixed fixtures, automated assertions, expected behavior, how to run in CI |
| Diagnostic example | Collect info to classify an issue | Version, vendor, OS, locale, charset, modules, configuration |

A code sample can become a smoke test by adding commands and expected outputs. A smoke test can become a regression test once inputs and assertions are fixed, automated, and maintained alongside the project.

There is no need to turn every short illustration into a complex test harness. Provide enough facts so others understand **what conditions produced the result**.

### 1.2. Minimal Structure to Include

A technical example can be organized in this order:

1. **Purpose:** What is being checked?
2. **Preconditions:** Minimum JDK, modules, permissions, OS, or connectivity needed.
3. **Files and layout:** Filenames, fixture contents, working directory.
4. **Inputs:** Arguments, stdin, files, HTTP requests, DNS names, or config data.
5. **Commands:** Exact compile and run commands, noting `--release` if relevant.
6. **Expected outcome:** stdout, stderr, exit code, and resource state.
7. **Exceptions:** Exception type, cause, wrapper, and when it occurs.
8. **Environment:** Compiler/runtime version, vendor, OS/architecture, locale, charset, and modules.
9. **Limits:** Which parts can vary and must not be turned into rigid assertions.

This structure works equally well for a few-line snippet and for a JDK-change verification exercise.

## 2. Separating Inputs, Outputs, and Environmental Conditions

### 2.1. Inputs Must Be Concrete and Reproducible

Do not vaguely say "enter any string" if the example tests Unicode handling. Supply exact strings, encodings, files, or requests.

| Input type | What to record |
|---|---|
| Command-line arguments | Values, order, quoting if spaces exist |
| stdin | Content, encoding, line endings if significant |
| Files | Relative path, contents, encoding, newline/BOM if relevant |
| HTTP | Method, URL, required headers, body, and server address |
| DNS | Hostname, resolver/network context, and that results may vary |
| Reflection/MethodHandle | Class, method, signature, lookup context, and access rights |
| Modules | Module path, module name, `requires`, needed service providers |

For sensitive inputs, use synthetic fixtures. Never include passwords, tokens, customer data, or internal hostnames in public examples.

### 2.2. The Working Directory Is Part of the Example

Relative paths are resolved from the current working directory. For example:

~~~text
example/
├── src/
│   └── NormalizeInput.java
├── input/
│   └── sample.txt
└── out/
~~~

If the command is:

~~~shell
java -cp out NormalizeInput "  Java 18  "
~~~

then readers need to know the command runs from `example/` and that `out/` already holds compiled class files. Running from the parent directory changes all relative paths.

Record it explicitly:

~~~text
Working directory: example/
Compile output: out/
Input file: input/sample.txt
~~~

Do not require machine-specific absolute paths from the author's workstation such as `C:\Users\...` or `/home/alice/...`. Absolute paths are only needed when diagnosing a concrete machine environment.

### 2.3. Separating Stable Outputs From Environment-Dependent Outputs

| Result | Should you exact-match? | Reason |
|---|---|---|
| String printed by program from fixed input | Yes | Inputs and logic are deterministic |
| `Charset.defaultCharset()` on JDK 18+ default config | Can assert `UTF-8`, but note any overrides | JEP 400 changed default charset; runtime options can still affect it |
| IP addresses returned by DNS | Usually no | DNS, caching, IPv4/IPv6, and networking vary |
| Full stack trace | No | File paths, line numbers, and formatting vary |
| Exception type and cause per API contract | Yes | Usually the exact behavior under test |
| HTTP headers such as `Date` | No | Value changes with time |
| HTTP status and body of a fixed fixture | Yes | Deterministic when server and fixture are controlled |
| Execution time | Never use as a functional assertion | Depends on hardware, load, JIT, and environment |

A good example does not require character-for-character identical output across every OS. It must clearly state what must match and what is purely observational.

## 3. Recording the Environment Before Running

Java 18 changes studied on modern JDKs can depend on runtime and modules. At minimum, record:

| Attribute | Why it is needed |
|---|---|
| `java --version` | Identifies JVM launcher and build |
| `javac --version` | Identifies compiler |
| `javadoc --version` | Identifies standard doclet/documentation tool |
| `jwebserver --version` | Identifies Simple Web Server tool |
| `java.vendor` | Distinguishes distributors |
| `java.runtime.version` | Records runtime patch/build |
| `java.home` | Identifies actual runtime home |
| `os.name`, `os.version`, `os.arch` | Diagnoses OS/architecture differences |
| Default locale | May affect formatting and text data |
| `Charset.defaultCharset()` | Verifies actual default charset |
| Relevant modules | Detects runtime images missing modules |

### 3.1. Basic Information-Gathering Commands

On Linux/macOS:

~~~shell
java --version
javac --version
javadoc --version
jwebserver --version
java -XshowSettings:properties -version
java --list-modules
~~~

On Windows PowerShell:

~~~powershell
java --version
javac --version
javadoc --version
jwebserver --version
java -XshowSettings:properties -version
java --list-modules
~~~

If the environment lacks `jwebserver`, record that finding along with the runtime type in use; do not jump to concluding the JDK is broken. A custom runtime image may intentionally omit `jdk.httpserver`.

### 3.2. A Program Recording Environment Details From Inside the JVM

You can include a small helper class in examples:

~~~java
import java.nio.charset.Charset;
import java.util.Locale;

public final class EnvironmentInfo {
    public static void main(String[] args) {
        print("java.version");
        print("java.runtime.version");
        print("java.vendor");
        print("java.home");
        print("os.name");
        print("os.version");
        print("os.arch");
        print("file.encoding");
        print("native.encoding");

        System.out.println("defaultCharset="
                + Charset.defaultCharset().name());
        System.out.println("locale=" + Locale.getDefault());
    }

    private static void print(String key) {
        System.out.println(key + "="
                + System.getProperty(key, "<not available>"));
    }
}
~~~

Compile and run with the chosen JDK:

~~~shell
javac -encoding UTF-8 --release 18 -d out src/EnvironmentInfo.java
java -cp out EnvironmentInfo
~~~

`file.encoding` and `native.encoding` are useful diagnostic data, yet `Charset.defaultCharset()` is the API to call when asking for the JVM's default charset. Do not rely on internal property values as a contract in place of the specified API.

Output includes paths and machine details. When sharing logs externally, scrub usernames, private paths, hostnames, and sensitive data if unneeded for diagnosis.

### 3.3. Recording Compiler and Runtime Separately

An example may be compiled by JDK 27 with `--release 18`, then executed on JDK 25. Record all three values:

~~~text
Compiler: javac 27.x
Compile target/API baseline: --release 18
Runtime: OpenJDK 25.x
Vendor: ...
OS/architecture: ...
~~~

`--release 18` constrains source, class files, and platform APIs at compile time; it does not emulate a Java 18 JVM. Tests for default charset, resolver, reflection, and modules must record the actual runtime.

## 4. Minimal Example: Inputs, Outputs, and Exit Codes

A small program can explicitly define both success and failure paths. The example below expects exactly one argument, strips leading/trailing whitespace, and rejects blank strings.

File `src/NormalizeInput.java`:

~~~java
public final class NormalizeInput {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("ERROR: expected exactly one argument");
            System.exit(2);
            return;
        }

        String value = args[0].strip();
        if (value.isEmpty()) {
            System.err.println("ERROR: input must not be blank");
            System.exit(3);
            return;
        }

        System.out.println(value);
    }
}
~~~

Compile:

~~~shell
javac --release 18 -encoding UTF-8 -d out src/NormalizeInput.java
~~~

### 4.1. Success Case

Input:

~~~shell
java -cp out NormalizeInput "  Java 18  "
~~~

Expected result:

~~~text
stdout:
Java 18

stderr:
(empty)

exit code:
0
~~~

### 4.2. Missing Argument Case

~~~shell
java -cp out NormalizeInput
~~~

Expected result:

~~~text
stdout:
(empty)

stderr:
ERROR: expected exactly one argument

exit code:
2
~~~

### 4.3. Whitespace-Only Input Case

~~~shell
java -cp out NormalizeInput "   "
~~~

Expected result:

~~~text
stdout:
(empty)

stderr:
ERROR: input must not be blank

exit code:
3
~~~

Exit codes `2` and `3` here are conventions defined by the application itself. When an example uses `System.exit`, document exit codes clearly so scripts/CI can check them. For uncaught exceptions, check that the process exits non-zero and record the exception type; avoid depending on full stack traces since file paths and line numbers can change.

On PowerShell, check the exit code after running Java via `$LASTEXITCODE`. On Bash/Zsh, check `$?`.

## 5. Verifying UTF-8 by Default Without Confusing File and Terminal Encodings

JEP 400 sets UTF-8 as Java's default charset starting in JDK 18 under default configuration. When writing examples, distinguish:

1. Source file encoding when the compiler reads source code.
2. Data file encoding when reading/writing files.
3. JVM default charset.
4. Console/terminal encoding when displaying stdout/stderr.

These four values may be related, yet they are not identical.

### 5.1. Example Recording the Default Charset

File `src/DefaultCharsetCheck.java`:

~~~java
import java.nio.charset.Charset;

public final class DefaultCharsetCheck {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset().name());
    }
}
~~~

Compile and run:

~~~shell
javac --release 18 -encoding UTF-8 -d out src/DefaultCharsetCheck.java
java -cp out DefaultCharsetCheck
~~~

Expected output on JDK 18+ under default configuration:

~~~text
UTF-8
~~~

If output differs, record the runtime version and JVM options. A compatibility option or custom configuration may be active. Never infer runtime charset solely from compiler version.

### 5.2. File UTF-8 Example With Explicit Encoding

File `src/Utf8FileCheck.java`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public final class Utf8FileCheck {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("sample.txt");
        String value = "é";

        Files.writeString(file, value, StandardCharsets.UTF_8);
        String loaded = Files.readString(file, StandardCharsets.UTF_8);

        if (!value.equals(loaded)) {
            throw new AssertionError("UTF-8 round-trip failed");
        }

        byte[] bytes = Files.readAllBytes(file);
        System.out.println(HexFormat.of().formatHex(bytes));
    }
}
~~~

Compile and run from the example directory:

~~~shell
javac --release 18 -encoding UTF-8 -d out src/Utf8FileCheck.java
java -cp out Utf8FileCheck
~~~

Expected output:

~~~text
c3a9
~~~

`c3a9` is the UTF-8 byte sequence for the character `é`. This example tests explicitly specified encoding in file APIs; it **does not** prove every API using the default charset or the console uses the same encoding.

### 5.3. Noting Differences Between Default Charset and Console

If `Charset.defaultCharset()` prints `UTF-8` yet Vietnamese looks garbled in the terminal, inspect console settings, fonts, shell encoding, and output redirection. Do not change file round-trip assertions simply because the terminal displays characters poorly.

For data exchanged across files, HTTP, databases, or message queues, prefer explicitly specifying the charset/protocol. The default charset is helpful environment context, not an excuse to omit encoding from data contracts.

## 6. Verifying Exceptions: Reflection and MethodHandle

JEP 416 changed the JDK 18 core reflection implementation to use method handles. When writing examples, separate `Method.invoke`'s public contract from how the runtime executes internally.

### 6.1. Reflection: Target Method Exception Is Wrapped

File `src/ReflectionExceptionCheck.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class ReflectionExceptionCheck {
    public static void fail() {
        throw new IllegalStateException("target failed");
    }

    public static void main(String[] args) throws Exception {
        Method method = ReflectionExceptionCheck.class
                .getMethod("fail");

        try {
            method.invoke(null);
        } catch (InvocationTargetException exception) {
            Throwable cause = exception.getCause();
            System.out.println(cause.getClass().getSimpleName());
            System.out.println(cause.getMessage());
        }
    }
}
~~~

Compile and run:

~~~shell
javac --release 18 -d out src/ReflectionExceptionCheck.java
java -cp out ReflectionExceptionCheck
~~~

Expected output:

~~~text
IllegalStateException
target failed
~~~

Points to verify:

- `Method.invoke` throws `InvocationTargetException` when the target method throws an exception.
- The root cause is in `getCause()`.
- `IllegalAccessException` or `IllegalArgumentException` may be thrown directly in their respective failure cases; they are not exceptions thrown by the target method.
- To test target exceptions, inspect the cause and specific exception type.

Do not write tests asserting full stack trace strings. Assert wrapper type, cause type, and message only if the message is part of the application contract.

### 6.2. MethodHandle: Target Exception Propagates Directly

File `src/MethodHandleExceptionCheck.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class MethodHandleExceptionCheck {
    public static void fail() {
        throw new IllegalStateException("target failed");
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
                MethodHandleExceptionCheck.class,
                "fail",
                MethodType.methodType(void.class));

        try {
            handle.invokeExact();
        } catch (IllegalStateException exception) {
            System.out.println(exception.getClass().getSimpleName());
            System.out.println(exception.getMessage());
        }
    }
}
~~~

Compile and run:

~~~shell
javac --release 18 -d out src/MethodHandleExceptionCheck.java
java -cp out MethodHandleExceptionCheck
~~~

Expected output:

~~~text
IllegalStateException
target failed
~~~

In this example, `invokeExact()` invokes a method of method type `()void`, so the call site must match the declared type exactly. Changing the signature, return type, or argument types to mismatch causes `WrongMethodTypeException`. That is distinct from exceptions thrown by the target method.

### 6.3. State Clearly What Is Being Verified

| Question | Reflection | MethodHandle |
|---|---|---|
| Which API is invoked? | `Method.invoke` | `MethodHandle.invokeExact` |
| Target throws `IllegalStateException` | Wrapped in `InvocationTargetException` | Propagates `IllegalStateException` directly |
| Access permission error | May throw `IllegalAccessException` | Depends on lookup/access check when locating handle |
| Mismatched call-site signature | Reflection argument/conversion rules | May throw `WrongMethodTypeException` with `invokeExact` |
| Can you infer how the JDK optimized it? | No | No |

This verifies API contracts and observable exceptions. It does not measure performance, prove the JDK uses a specific internal call chain, or make `MethodHandle` a new Java 18 API.

## 7. Verifying Name Resolution: Do Not Hard-Code DNS Addresses

JEP 418 introduces an SPI allowing replacement of `InetAddress`'s address-resolution mechanism. A basic example can verify that name resolution works:

File `src/ResolveHost.java`:

~~~java
import java.net.InetAddress;

public final class ResolveHost {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: ResolveHost <hostname>");
            System.exit(2);
            return;
        }

        InetAddress[] addresses = InetAddress.getAllByName(args[0]);
        for (InetAddress address : addresses) {
            System.out.println(address.getHostAddress());
        }
    }
}
~~~

Compile:

~~~shell
javac --release 18 -d out src/ResolveHost.java
~~~

Run with a public hostname allowed by your environment's network policy:

~~~shell
java -cp out ResolveHost example.com
~~~

### 7.1. What Output Should Be Expected?

A successful result prints one or more IP addresses. Do not put a fixed IP address into expected output because DNS can return multiple addresses and vary across time, location, resolver, cache, IPv4/IPv6 policies, and domain infrastructure.

A good test record logs:

~~~text
Input hostname: example.com
Expected: DNS lookup succeeds in the configured test environment
Observed: one or more resolved addresses
Environment: JDK vendor/version, OS, DNS/network context
Exact IP assertion: not used
~~~

When an environment is offline or proxies/internal DNS block external domain lookups, failure does not prove a Java API bug. Classify it as an environment/connectivity issue until proven otherwise.

### 7.2. This Test Does Not Prove a Custom SPI Provider Was Used

`InetAddress.getAllByName` tests the name-resolution path through the active resolver. It does not prove the application registered a custom `InetAddressResolverProvider`.

To test a JEP 418 provider:

1. Create a provider implementing `InetAddressResolverProvider`/`InetAddressResolver` per the API.
2. Register it via the proper service mechanism (module `provides` or service config).
3. Package the provider and its dependencies on the module path/classpath per design.
4. Launch a fresh JVM with a controlled config so resolver selection runs from scratch.
5. Use a test hostname managed by the provider and record the exact result the provider returns.
6. Inspect provider logs/diagnostics to confirm the request traversed the intended implementation.

Do not rely on unspecified provider ordering. If multiple providers exist, selection order may be implementation-dependent; test design should control packaged providers and launch environment.

## 8. Verifying Simple Web Server: Request, Status, and Body

JEP 408 adds Simple Web Server for development, testing, and debugging. A minimal example should fix the root directory, bind address, port, and file to serve.

Structure:

~~~text
web-example/
├── public/
│   └── index.html
└── README.md
~~~

Contents of `public/index.html`:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="UTF-8">
  <title>Java 18 example</title>
  <body>Simple Web Server OK</body>
</html>
~~~

From `web-example/`, run:

~~~shell
jwebserver -b 127.0.0.1 -p 8000 -d public
~~~

From a second terminal:

~~~shell
curl -i http://127.0.0.1:8000/index.html
~~~

Things to verify:

- HTTP status is `200`.
- Response body contains `Simple Web Server OK`.
- The server binds only loopback `127.0.0.1` as instructed.
- Stop the server with `Ctrl+C`.

You can check HEAD:

~~~shell
curl -I http://127.0.0.1:8000/index.html
~~~

If checking a missing path:

~~~shell
curl -i http://127.0.0.1:8000/missing.html
~~~

Expect an appropriate HTTP error response for a missing resource. Do not exact-match volatile headers like `Date`, since timestamp headers change. You can match status and body/response traits specified by the tool documentation.

### 8.1. Preconditions and Limits to Record

`jwebserver` is a JDK tool belonging to module `jdk.httpserver`. When running in a custom runtime image, the module may not be packaged. Record tool version, module presence, command line, and root directory.

Simple Web Server serves static files over HTTP/1.1, supporting GET and HEAD. It provides neither HTTPS/HTTP/2 nor production web server capabilities. Do not use a loopback example to conclude other machines on the network can reach the server.

## 9. Verifying Javadoc Snippets: Distinguish Rendering From Execution

JEP 413 added code snippet support to Javadoc's standard doclet. Example:

File `src/SnippetExample.java`:

~~~java
/**
 * Normalizes a string.
 *
 * {@snippet lang="java" :
 *     String value = "  Java 18  ".strip();
 *     System.out.println(value); // Java 18
 * }
 */
public final class SnippetExample {
    private SnippetExample() {}

    public static String normalize(String input) {
        return input.strip();
    }
}
~~~

Generate Javadoc:

~~~shell
javadoc -encoding UTF-8 -d docs src/SnippetExample.java
~~~

Check the HTML page in `docs/`:

- The snippet renders inside the description.
- Language is recognized as Java.
- Code contents display properly.
- Unicode characters (if any) render accurately in HTML.

**Do not conclude the snippet was compiled or executed.** Javadoc's standard doclet processes and formats docs; it does not replace the project's compiler/test suite. If an example has important assertions or outputs, maintain a separate source/test file and run it.

In the record, note `javadoc` version, standard doclet (or custom doclet name/version if used), command line, and output path. Do not infer the doclet solely from `java`'s version.

## 10. Specifying Expected Outputs and Exceptions by Contract

### 10.1. Record Output by Stream

A process has at least two output streams that should be separated:

- **stdout:** normal output that scripts or readers process.
- **stderr:** diagnostics, input errors, or out-of-band messages.
- **Exit code:** process success/failure status.

Example expected-results table:

| Case | stdout | stderr | Exit code |
|---|---|---|---|
| Valid input | Normalized string | Empty | 0 |
| Missing argument | Empty | Usage message | 2 |
| Empty after strip | Empty | Input blank message | 3 |
| DNS succeeds | One or more IPs | Empty | 0 |
| DNS fails | Possibly empty | Stack trace or diagnostic | Non-zero |

For DNS, specific exceptions and outputs depend on the environment; assert only what the example commits to. For programs defining custom exit codes, you can assert exact codes.

### 10.2. Describe Exceptions by Origin

When documenting an exception, answer:

1. Did the exception originate from the called API, application code, or launcher/JVM?
2. Is it a checked exception or unchecked exception?
3. Is it wrapped in another exception?
4. What does `getCause()` or `getTargetException()` contain?
5. Does the exception occur at lookup time, invocation time, or runtime class linkage?
6. Which environmental conditions can trigger it?

Example:

| API/scenario | Error result to document |
|---|---|
| `Method.invoke` — target throws | `InvocationTargetException`, inspect cause |
| `Method.invoke` — invalid access rights | `IllegalAccessException` per API conditions |
| `MethodHandle.invokeExact` — call-site type mismatch | `WrongMethodTypeException` |
| DNS fails to resolve | `UnknownHostException`; record hostname and network context |
| JVM does not support class file | `UnsupportedClassVersionError` at class loading |
| Runtime lacks module | Module resolution or class visibility error depending on launch config |

Do not simply write "throws exception" while omitting concrete types and causes. Do not ask readers to exact-match full stack traces when the goal is verifying the exception contract.

### 10.3. Do Not Use Error Messages as a Contract Unless Guaranteed by the API

Exception messages can differ across vendors, versions, locales, or call sites. Prefer asserting:

- Exception type.
- Cause and cause type.
- Application-defined status or error codes.
- A message substring only when documentation/application explicitly promises that text.

For example, `UnknownHostException` signals a failed name lookup; its message text may include the hostname or implementation details. If a test simply checks DNS failure, assert the exception type and input hostname rather than the exact message string.

## 11. Reusable Example Profile Template

You can use the template below in READMEs, API docs, or issues:

~~~text
# Example ID:
Title:
Purpose:
Related Java/JDK feature:
Scope (Java SE API / JDK API / tool / runtime behavior):

## Requirements
Minimum JDK:
Compiler version/vendor:
Runtime version/vendor:
Required modules:
OS / architecture:
Locale / charset:
Network / filesystem / permissions:

## Files
Working directory:
Source files:
Input fixtures:
Expected output files:

## Input
Command-line arguments:
stdin:
Files and encoding:
HTTP/DNS input:
Other configuration:

## Commands
Compile command:
Run command:
Tool command:
Working directory:

## Expected result
stdout:
stderr:
Exit code:
Created/modified resources:

## Expected exceptions
Exception type:
Cause / wrapper:
Trigger condition:
When it occurs:

## Environment evidence
java --version:
javac --version:
javadoc --version:
jwebserver --version:
java.vendor:
java.runtime.version:
java.home:
Charset.defaultCharset():
Relevant modules:

## Variability
Stable assertions:
Environment-dependent observations:
What is deliberately not asserted:

## Cleanup
Temporary files:
Server/process to stop:
~~~

Not every field applies to every example. Write "not applicable" or omit irrelevant fields; never invent fake values. A DNS example needs network context, whereas a simple `strip()` exercise does not need the HTTP server module.

## 12. Organizing Examples in a Project Directory

With multiple Java 18-related examples, keep each example self-contained and descriptively named. For example:

~~~text
java18-examples/
├── README.md
├── env/
│   └── EnvironmentInfo.java
├── charset/
│   ├── DefaultCharsetCheck.java
│   └── Utf8FileCheck.java
├── reflection/
│   ├── ReflectionExceptionCheck.java
│   └── MethodHandleExceptionCheck.java
├── resolver/
│   └── ResolveHost.java
├── webserver/
│   └── public/
│       └── index.html
└── javadoc/
    └── SnippetExample.java
~~~

Each directory can include a short README describing:

- Purpose of the example.
- Required JDK/tools/modules.
- Compile/run commands.
- Inputs and expected outputs.
- Expected exceptions or environmental errors.
- Limits of conclusions.

Do not share one output directory across multiple compiler releases if stale `.class` files could cause confusion. Clean or use separate output directories before each build to avoid running leftover `.class` files from an earlier compilation.

## 13. Automating Checks While Keeping Examples Readable

### 13.1. Running Compile and Execution in a Script

Bash example:

~~~shell
set -eu

rm -rf out
mkdir -p out

javac --release 18 -encoding UTF-8 -d out src/NormalizeInput.java

actual="$(java -cp out NormalizeInput "  Java 18  ")"
expected="Java 18"

if [ "$actual" != "$expected" ]; then
  printf 'Expected: <%s>\nActual: <%s>\n' "$expected" "$actual" >&2
  exit 1
fi
~~~

In real scripts, account for Windows and shell differences; `rm -rf` only suits POSIX environments. Do not run this script verbatim in PowerShell.

### 13.2. Checking stderr and Exit Codes

An example with custom exit codes can be verified in the shell:

~~~shell
set +e
java -cp out NormalizeInput >stdout.txt 2>stderr.txt
status=$?
set -e

test "$status" -eq 2
test ! -s stdout.txt
grep -F "ERROR: expected exactly one argument" stderr.txt
~~~

This deliberately invokes the program with no arguments. `set +e` disables immediate exit only while capturing the non-zero status; re-enable `set -e` immediately afterward.

On PowerShell:

~~~powershell
java -cp out NormalizeInput 1> stdout.txt 2> stderr.txt
$exitCode = $LASTEXITCODE

if ($exitCode -ne 2) {
    throw "Expected exit code 2, got $exitCode"
}
~~~

To match file contents, use `Get-Content -Raw` and check stdout/stderr per your test's newline rules. Do not assume output files share identical line endings across all operating systems.

### 13.3. Logging Test Results Alongside Environment Details

A failing test without version/runtime context is often hard to reproduce. CI should print JDK information before running:

~~~shell
java --version
javac --version
java -XshowSettings:properties -version
~~~

For tool-related lessons, also print `javadoc --version`, `jwebserver --version`, and relevant module lists. Log only needed properties; avoid dumping full environment variables that may contain secrets.

## 14. Example Design Summary for Each Java 18 Topic

| Topic | Inputs to record | Stable outcomes to assert | Conditions to record |
|---|---|---|---|
| JEP 400 — UTF-8 default | Runtime options, file bytes, Unicode content | `Charset.defaultCharset()`; round-trip with explicit UTF-8 | JDK/runtime version, `file.encoding`, locale, terminal |
| JEP 408 — Simple Web Server | Root directory, request path, HTTP method | Status, fixture file body, bind address | JDK tool version, `jdk.httpserver`, port, cwd |
| JEP 413 — Javadoc snippets | Source comment, doclet, and command | Snippet appears in HTML | `javadoc` version, standard/custom doclet, encoding |
| JEP 418 — Resolver SPI | Hostname or provider fixture | Lookup success/error type; provider logs when testing SPI | DNS/network, module/service config, cache, fresh JVM |
| JEP 416 — Core reflection | Method, signature, access rights, target behavior | `Method.invoke` wrapper/cause; `MethodHandle` result | JDK runtime, module access, lookup context |

### 14.1. UTF-8: Test Default and Explicit Encoding Separately

A test querying the default charset must print `Charset.defaultCharset()` and record JVM options. A file/protocol test should specify an explicit charset and fixed byte fixtures. Do not use an explicit UTF-8 round-trip to draw conclusions about the JVM's default charset.

### 14.2. Simple Web Server: Test Loopback With a Fixed Fixture

Create an HTML file with fixed content, bind `127.0.0.1`, pick a known port, send GET/HEAD, and verify status/body. If the port is occupied, record that as an environmental precondition failure or pick a different port via your test mechanism. Do not compare timestamp headers.

### 14.3. Javadoc Snippets: Separate HTML Tests From Code Tests

Verify Javadoc renders the snippet; compile/run the code snippet via a separate source/test file. The two steps verify two distinct behaviors.

### 14.4. Resolver SPI: Control Providers and Avoid Fixed IPs

Normal DNS tests and custom provider tests are separate cases. When testing a provider, launch a fresh JVM with controlled service config. Do not assert provider order or a fixed Internet IP address unless guaranteed by contract.

### 14.5. Reflection: Assert Wrapper and Cause

For `Method.invoke`, assert `InvocationTargetException` and its cause. For `MethodHandle`, assert the direct target exception and call-site type. Do not infer performance or internal optimization strategies from a functional example.

## 15. Review Checklist Before Sharing an Example

- [ ] Purpose and scope are stated in one sentence.
- [ ] JDK/compiler/runtime names are recorded separately when they differ.
- [ ] Required modules, permissions, or tools are documented.
- [ ] Inputs are reproducible and contain no sensitive data.
- [ ] Working directory and relative paths are specified.
- [ ] Full compile/run commands are included, including `--release`/encoding where relevant.
- [ ] stdout, stderr, and exit code are described separately.
- [ ] Exceptions specify type, cause/wrapper, and trigger condition.
- [ ] Outputs that vary with DNS, OS, locale, time, or vendor are marked.
- [ ] Implementation details are not treated as API contracts.
- [ ] Javadoc snippets are not claimed to run tests automatically.
- [ ] End-of-support JDK 18 is not used as the default environment; examples run on modern updated JDKs.
- [ ] Cleanup steps for temp files and servers/processes are documented.

## 16. Practice Exercises

### Exercise 1 — Write a Profile for a Simple Input Example

Use `NormalizeInput.java`. Write a profile containing command, cwd, arguments, stdout, stderr, and exit code for all three cases: valid, missing argument, and blank string.

**Passing criteria:** Another person can re-run and verify both success and failure cases without asking for missing inputs.

### Exercise 2 — Separate Four Types of Encoding

Create a UTF-8 file containing `é`, run `Utf8FileCheck`, and record the default charset and terminal encoding separately.

**Passing criteria:** Explain why a passing UTF-8 file round-trip does not automatically prove the console renders properly or that every API uses the default charset.

### Exercise 3 — Record Reflection Exceptions

Run `ReflectionExceptionCheck` and `MethodHandleExceptionCheck`. Record observed exception types, wrapper/cause, method signatures, and runtime version.

**Passing criteria:** Distinguish `InvocationTargetException` from the target exception thrown directly by `MethodHandle`.

### Exercise 4 — Create a Scoped DNS Profile

Run `ResolveHost` with an accessible hostname. Record hostname, resolver/network context, one or more results, and error types if any.

**Passing criteria:** Do not hard-code a specific IP; explain why this test does not yet prove a custom SPI provider is registered.

### Exercise 5 — Verify Javadoc and Simple Web Server

Generate Javadoc from `SnippetExample.java`, check the snippet in HTML; then serve the docs directory via `jwebserver` on loopback and send GET/HEAD requests.

**Passing criteria:** Separate snippet render verification from code compilation/testing, and assert only stable HTTP status/body properties.

## 17. Official Documentation

1. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of the default charset change and compatibility notes.
2. [The Charset API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): contract of `defaultCharset()` and standard charsets.
3. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): goals and limits of the static server.
4. [The jwebserver Tool — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): bind address, port, directory, and HTTP behavior.
5. [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet capabilities of the standard doclet.
6. [Javadoc Documentation Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): syntax and processing of documentation comments.
7. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver provider SPI.
8. [The InetAddressResolverProvider API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider selection contract.
9. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): reflection implementation change in JDK 18.
10. [The Method API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `invoke` contract and `InvocationTargetException`.
11. [The MethodHandle API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invoke`, `invokeExact`, and signature-polymorphic calls.
12. [The javac Tool — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, encoding, and compile options.

**Required outcome:** Every Java example can be re-run with the documented inputs, commands, outputs, exceptions, and environment. Readers know which assertions rest on API contracts, which observations depend on runtime or environment, and which limits remain unverified. Writing examples this way keeps Java 18 exercises valuable when run on modern JDKs.
