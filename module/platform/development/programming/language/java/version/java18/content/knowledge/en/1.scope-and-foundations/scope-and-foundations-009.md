# Classifying Observed Results by API Guarantees, OS Characteristics, and JDK-Specific Behavior

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Know how to distinguish results guaranteed by Java SE/JDK APIs, results dependent on the OS or environment, results belonging to a vendor/JDK implementation, and results intentionally left unspecified by the specification. Apply this classification when verifying default UTF-8, Simple Web Server, Javadoc snippets, the resolver SPI, reflection, and `MethodHandle` on modern JDKs.

## 1. An Observed Result Is Not Automatically a Contract

When running a Java program, we observe outputs, exceptions, element order, execution times, or specific behaviors. Yet seeing a result on your own machine **does not mean every JDK and every OS must produce that same result**.

For example:

- `Charset.defaultCharset()` returning `UTF-8` by default on modern JDKs is behavior described by JEP 400 and the API.
- `InetAddress.getAllByName("example.com")` returning a specific IP list depends on DNS, network, resolver, and timing.
- `Method.invoke()` wrapping a target method's exception in `InvocationTargetException` is an API contract.
- JDK 18 changing core reflection's implementation to use method handles is a JDK implementation detail; applications must not depend on internal classes or specific optimization paths.
- `jwebserver` is a documented JDK tool; its availability depends on the JDK/runtime image in use.

Without classification, a lesson can accidentally turn an incidental output into a mandatory expected result. When run on another vendor, JDK patch, or OS, tests will fail even though the program still conforms to the contract.

This lesson aims to answer four questions before writing an assertion:

1. **What does the specification/API commit to?**
2. **What depends on OS, locale, filesystem, DNS, network, or configuration?**
3. **What is documented specifically for a JDK/tool/vendor?**
4. **What is not specified tightly enough to exact-match?**

## 2. Result Categories to Distinguish

The categories below offer a practical taxonomy for designing examples and tests. One observation can belong to multiple categories at once: the API may guarantee how a result is returned while the environment supplies the concrete data.

### 2.1. Behavior Guaranteed by Java SE / API Contracts

This is behavior specified in the Java Language Specification, Java Virtual Machine Specification, or Java SE API Specification. Any conforming Java SE implementation must honor that contract.

Examples:

- `String.strip()` removes leading and trailing whitespace as defined by the API.
- `Method.invoke()` throws `InvocationTargetException` when the target method throws an exception.
- `MethodHandle.invokeExact()` requires call-site types to match the handle's method type exactly; a mismatch can cause `WrongMethodTypeException`.
- `Files.readString(path, UTF_8)` decodes data using the specified charset.
- `Charset.defaultCharset()` supplies the default charset of the running JVM.

When testing a contract, assert exactly what the API commits to: return type, exception, cause, state, or conversion rule. Do not extrapolate to uncommitted attributes such as ordering, performance, or exact message strings.

### 2.2. Behavior Documented Specifically for a JDK or JDK Tool

Some APIs and tools are published by the JDK yet do not belong to portable Java SE APIs. They have their own documentation and are useful when a project deliberately targets a JDK providing them.

Examples:

- `jdk.httpserver` and `com.sun.net.httpserver` APIs.
- The `jwebserver` tool enhanced with Simple Web Server in Java 18 via JEP 408.
- `javadoc` and the standard doclet supporting `{@snippet}` starting in Java 18 via JEP 413.
- Command-line options of `jwebserver`, `javadoc`, `jlink`, and `jdeps`.

For this group, record the JDK/tool version and read the tool specification or JDK API docs. Do not claim a feature is part of every Java SE implementation if it is provided only by specific JDKs.

### 2.3. Behavior Dependent on the Operating System and Environment

These are results influenced by machine config, OS, user permissions, locale, timezone, filesystem, DNS, network, terminal, or available resources.

Examples:

- IP address of a hostname.
- Path names, separators, case sensitivity, and file permissions.
- `System.lineSeparator()` and file line endings.
- Default locale/timezone.
- Whether a TCP port is currently occupied by another process.
- Whether a file can be created, renamed, or deleted under user permissions.
- Terminal encoding when rendering output.

An API may clearly define how it asks the OS to perform an operation, while the actual outcome still depends on OS state. For instance, `Files.delete(path)` has an exception contract, yet whether deletion succeeds depends on file existence, permissions, and system locks.

### 2.4. Behavior Dependent on Implementation, Vendor, or JDK Build

Some outcomes vary with how a vendor implements the JVM, compiler, garbage collector, JIT, providers, or tools.

Examples:

- Startup time and benchmark runtime.
- JIT optimization strategies, inlining, or object layout.
- Internal details of core reflection after JEP 416.
- Stack trace formatting, source paths, or error messages beyond what the API guarantees.
- Build strings, vendor names, patch numbers, and distribution-specific config choices.

Observing a result once on Temurin, Oracle JDK, Corretto, or another vendor is not enough to assert every JDK must share that detail. If a vendor makes a specific commitment in its docs, note that it is a commitment of that vendor/build.

### 2.5. Behavior Unspecified or Intentionally Left Open

Specifications sometimes omit prescribing a unique order or a single value. In those cases, multiple results can all be valid.

Common examples:

- Iteration order of entries in certain filesystem APIs is not guaranteed.
- Order or set of addresses returned by a resolver can vary by DNS and environment.
- Timestamps, HTTP headers such as `Date`, and execution times vary over time.
- Provider discovery order should not be assumed if the contract makes no commitment.

Do not loosely label every difference as "undefined behavior." Java specifications use distinct terms such as unspecified behavior, implementation-dependent behavior, or explicit API limits. When documentation makes no ordering commitment, say "order is not guaranteed" instead of applying a stronger term.

## 3. Classifying Along Two Axes Instead of a Single Label

An outcome can rest on an API contract while also being shaped by the environment. For example, `InetAddress.getAllByName()` has a contract to return resolved addresses or throw `UnknownHostException`, while the actual addresses come from the resolver and DNS.

Therefore, record two axes:

- **Source of guarantee:** Java SE contract, JDK documented contract, vendor documentation, or no exact commitment.
- **Factor determining the concrete value:** fixed input, runtime option, OS, locale, DNS/network, filesystem, vendor/build, or time.

Example table:

| Observation | Source of guarantee | Factor determining concrete value |
|---|---|---|
| `Method.invoke()` wraps target exception | Java SE API | Exception type thrown by target method |
| `Charset.defaultCharset()` defaults to UTF-8 on JDK 18+ | JEP 400 and Java SE API | Runtime options / compatibility config |
| IP of `example.com` | `InetAddress` contract | DNS, resolver, cache, network, time |
| `jwebserver` serves GET/HEAD | JDK tool specification | JDK/tool present, fixture files, port, OS |
| Javadoc HTML contains snippet | JDK standard doclet | `javadoc` version, doclet, source content |
| File order from directory stream | No general order guaranteed | Filesystem, OS, directory state |
| Execution time of a method | No fixed timing contract | CPU, JIT, GC, machine load, runtime build |

Do not use the label "OS-specific" to ignore the exception contract. For example, `Files.readString()` can throw `IOException` per the API; the specific reason such as file permissions or filesystem state comes from the environment. Both facts should be recorded.

## 4. Finding Authoritative Sources Before Concluding

Not all sources carry equal authority when determining whether a behavior is guaranteed.

### 4.1. Lookup Order for Sources

| Source | Used to determine |
|---|---|
| Java Language Specification (JLS) | Language syntax, semantics, and compile-time rules |
| Java Virtual Machine Specification (JVMS) | Class files, linking, loading, and specified JVM behavior |
| Java SE API Specification | Public contracts of classes, methods, exceptions, thread safety, and side effects |
| JDK API Specification | JDK-specific APIs/tools such as `jdk.httpserver` |
| JDK tool specification | Options, inputs, outputs, and limits of `java`, `javadoc`, `jwebserver`, `jlink` |
| JEP | Context, goals, and design of changes in a release |
| Vendor documentation | Distribution-specific commitments or vendor-specific features |
| Source code/benchmarks/blogs | Useful for understanding implementation, yet do not become portable contracts |

### 4.2. Reading the Right Sections of API Docs

When inspecting a method, do not read only the short summary. Check:

- **Parameters:** which inputs are valid, whether `null` is allowed.
- **Returns:** return value and return conditions.
- **Throws:** exception types and throw conditions.
- **Specified by / Overrides:** contracts inherited from interfaces or superclasses.
- **Since:** which release introduced the API.
- **API Note:** explanatory notes or usage recommendations.
- **Implementation Requirements / Implementation Note:** requirements or notes regarding implementation.
- **Thread safety / synchronization:** when documented.
- **Ordering:** whether any order is guaranteed.

Do not assume a method always returns identical data just because its return type is fixed. A contract may guarantee structure while letting concrete values depend on the environment.

### 4.3. JEPs Explain Origin, Not the Entire Current API Contract

JEPs are great for understanding why a feature was added and the original problem. However, when writing tests for a current method, cross-check the Javadoc of the JDK you are actually using.

For example:

- JEP 400 explains UTF-8 becoming the default charset.
- The `Charset.defaultCharset()` API is where you verify the API contract you call.
- JEP 408 explains Simple Web Server being added to Java 18.
- The `jwebserver` tool specification defines tool options and behavior for a specific JDK.
- JEP 416 explains core reflection being reimplemented with method handles.
- The `Method.invoke()` API remains where you verify the exception wrapper applications may rely on.

## 5. JEP 400 Example: Default UTF-8 and Limits of Conclusions

JEP 400 sets UTF-8 as the default charset on JDK 18 and later under default configuration. This is a major change because previously the default charset depended much more heavily on the environment.

Verification program:

~~~java
import java.nio.charset.Charset;

public final class CharsetObservation {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset().name());
    }
}
~~~

Compile and run on a modern JDK:

~~~shell
javac --release 18 -d out CharsetObservation.java
java -cp out CharsetObservation
~~~

Expected result on JDK 18+ under default config:

~~~text
UTF-8
~~~

### 5.1. Classifying the Results

| Component | Classification | How to record in the lesson |
|---|---|---|
| `Charset.defaultCharset()` returns JVM default charset | Java SE API contract | Can assert returned charset name |
| UTF-8 is default on JDK 18+ by default | JEP 400 / platform behavior | Record runtime release and options |
| Compatibility mode or startup config | Runtime configuration | Record JVM options at launch |
| Terminal displaying accented characters | OS/terminal/font | Do not use as sole proof of JVM charset |

JEP 400 includes a compatibility mode allowing the legacy default charset via `file.encoding=COMPAT` on JDKs supporting that mechanism. If using compatibility mode to reproduce a legacy system, record this option explicitly. Do not change `file.encoding` via `System.setProperty()` mid-run and expect the default charset to reinitialize.

### 5.2. Separating Default Charset From Explicit Encoding

For files, specify the encoding in the API when the data format requires a fixed encoding:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ExplicitUtf8File {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("message.txt");
        Files.writeString(file, "Xin chào", StandardCharsets.UTF_8);

        String value = Files.readString(file, StandardCharsets.UTF_8);
        System.out.println(value);
    }
}
~~~

Output `Xin chào` comes from a deterministic fixture. Passing the round-trip proves the code used explicit UTF-8; it does not prove the terminal, console, or another API also defaults to UTF-8.

### 5.3. Assertions to Avoid

Do not:

- Assert the terminal must render Unicode identically across all environments.
- Use the default charset to format a file whose contract explicitly requires UTF-8.
- Infer compiler encoding from `Charset.defaultCharset()`.
- Claim "all I/O APIs use the default charset." Many APIs accept a charset or follow their own encoding rules.

## 6. JEP 408 Example: Simple Web Server Is Documented JDK Behavior

JEP 408 introduced Simple Web Server in JDK 18. The `jwebserver` tool belongs to `jdk.httpserver`; it is a JDK tool with its own tool specification.

Create fixture:

~~~text
web-example/
└── public/
    └── index.html
~~~

Contents of `public/index.html`:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="UTF-8">
  <body>Simple Web Server OK</body>
</html>
~~~

From `web-example/`, run:

~~~shell
jwebserver -b 127.0.0.1 -p 8000 -d public
~~~

From another terminal:

~~~shell
curl -i http://127.0.0.1:8000/index.html
~~~

### 6.1. Classifying the Results

| Observation | Classification | Appropriate assertion |
|---|---|---|
| `jwebserver` is a tool of module `jdk.httpserver` | JDK documented tool/module | Verify module/tool presence |
| Tool serves static files over HTTP/1.1 and supports GET/HEAD | JDK tool specification | Verify request method and response |
| Fixture file exists, GET request succeeds | Tool behavior + filesystem state | Assert status and file content |
| Port 8000 already in use | OS/process state | Record bind error; do not treat as API bug |
| Response includes `Date` header | Time-dependent value | Do not exact-match |
| Error body for missing path | Tool/runtime version | Assert status if tool docs commit; avoid verbatim error-page matching |

Use loopback `127.0.0.1` for local testing. With a different bind address or firewall, reachability can change. Do not use a loopback test to claim other machines on the network can reach the server.

### 6.2. Do Not Extrapolate to a Production Web Server

Simple Web Server is a tool for serving static files during development, testing, and debugging. The tool specification describes its scope of HTTP/1.1, GET, and HEAD; it is not a full production server offering HTTPS/HTTP/2, authentication, reverse proxying, application routing, or security hardening equivalent to dedicated web platforms.

When a lesson only tests JEP 408, clearly state this purpose and scope. Do not evaluate the tool against capabilities it never promised to deliver.

## 7. JEP 413 Example: Javadoc Snippets Are Rendered, Not Automatically Executed

JEP 413 added snippet syntax to Javadoc's standard doclet. Example:

~~~java
/**
 * Normalizes a string before display.
 *
 * {@snippet lang="java" :
 *     String value = "  Java 18  ".strip();
 *     System.out.println(value); // Java 18
 * }
 */
public final class SnippetDoc {
    public static String normalize(String input) {
        return input.strip();
    }
}
~~~

Generate documentation:

~~~shell
javadoc -encoding UTF-8 -d docs SnippetDoc.java
~~~

Inspect the generated HTML and confirm the snippet renders properly.

### 7.1. Classification

- **Documented:** the standard doclet parses and renders snippets per the JDK's Javadoc specification.
- **Tool-dependent:** depends on the `javadoc` version and doclet actually invoked.
- **Not guaranteed by snippets:** code snippets do not automatically become unit tests or get executed during doc generation.
- **Subject to change:** internal HTML/CSS structure, class names, markup, and styling can vary across doclet versions.

An appropriate test checks that the snippet appears with expected content or checks semantic HTML as needed. Do not snapshot entire HTML files and treat every markup change as an API bug. If the code must compile and run, create separate source/test files and invoke the compiler/test runner.

## 8. JEP 418 Example: Resolver API Has a Contract, DNS Addresses Depend on Environment

JEP 418 introduces an SPI allowing replacement of `InetAddress`'s address-resolution mechanism. Both `InetAddressResolverProvider` and `InetAddressResolver` live in `java.base`.

Standard lookup example:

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

Compile and run:

~~~shell
javac --release 18 -d out ResolveHost.java
java -cp out ResolveHost example.com
~~~

### 8.1. What Is Guaranteed and What Varies?

- The API performs name resolution and returns an array of addresses on success.
- The API can throw `UnknownHostException` when a name cannot be resolved.
- Specific IP addresses can vary by DNS, resolver, cache, network, IPv4/IPv6, and time.
- Address count and ordering should not be hard-coded in tests unless guaranteed by API or environment.
- Differing results between an offline machine and an online machine do not automatically prove a JDK bug.

Test records should log the hostname, JDK/runtime, OS, resolver/network context, and any exceptions. To test application logic, use a controlled resolver/provider test double rather than depending on public Internet DNS.

### 8.2. Testing Custom Providers Separately From Normal DNS

One call to `InetAddress.getAllByName()` does not prove a custom provider was selected. To test the SPI:

1. Build a provider implementing the `InetAddressResolverProvider` API properly.
2. Register the provider via module `provides` or matching service configuration.
3. Package the provider and dependencies on the module path/classpath per your design.
4. Launch a fresh JVM with a controlled test configuration.
5. Query a hostname belonging to the provider's fixture.
6. Check logs or markers emitted by the provider to confirm requests flowed through the intended implementation.

Do not assert provider ordering if the docs do not guarantee that order. Tests should control packaged providers rather than relying on providers that happen to exist on a developer's machine.

## 9. JEP 416 Example: Reflection Contract Differs From Internal Implementation

JEP 416 changed the JDK 18 core reflection implementation to use method handles. This did not alter reflection's public contracts.

Example of a target method throwing an exception:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class ReflectionContract {
    public static void fail() {
        throw new IllegalStateException("target failed");
    }

    public static void main(String[] args) throws Exception {
        Method method = ReflectionContract.class.getMethod("fail");

        try {
            method.invoke(null);
        } catch (InvocationTargetException exception) {
            System.out.println(exception.getCause().getClass().getSimpleName());
            System.out.println(exception.getCause().getMessage());
        }
    }
}
~~~

Expected result:

~~~text
IllegalStateException
target failed
~~~

This is the testable part of the contract:

- `Method.invoke()` wraps exceptions from the target method in `InvocationTargetException`.
- The wrapper's cause is the exception thrown by the target method.
- Other errors such as invalid access rights or arguments may be reported directly per the API contract.

With `MethodHandle`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class MethodHandleContract {
    public static void fail() {
        throw new IllegalStateException("target failed");
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
                MethodHandleContract.class,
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

`MethodHandle` invokes the target method and exceptions from the target propagate directly. With `invokeExact()`, call-site types must match the method type exactly; mismatches can cause `WrongMethodTypeException`.

### 9.1. Classifying Reflection Observations Properly

| Observation | Classification | Should you rely on it? |
|---|---|---|
| `Method.invoke()` wraps target exceptions | Java SE API contract | Yes |
| Cause of `InvocationTargetException` is target exception | Java SE API contract | Yes |
| `invokeExact()` checks exact method type | Java SE API contract | Yes |
| JDK 18 uses `MethodHandle` inside core reflection | JEP/implementation design | Use to understand history; do not rely on internals |
| Internal reflection class names, object layout, call paths | Implementation detail | No |
| Benchmark showing reflection faster/slower than `MethodHandle` | Depends on JDK, CPU, warmup, workload | Use only conditional measurements |

Do not use reflection performance on one JDK to claim all other JDKs perform identically. Do not rely on internal class names or obsolete implementation flags to drive application behavior.

## 10. OS Characteristics Commonly Mistaken for Java Guarantees

### 10.1. Paths and Filesystems

Java provides `Path`, `Files`, and filesystem APIs, yet concrete properties can still depend on the filesystem/OS:

- Case sensitivity in filenames.
- Read/write/execute permissions.
- Symlinks and path resolution.
- File locking and behavior when another process holds a file open.
- Metadata such as owner, permissions, and timestamps.
- Directory traversal order.

For example, `Files.list(directory)` returns a stream of directory entries, yet you should not assume alphabetical order or identical order across runs. If the application needs deterministic order, sort explicitly:

~~~java
try (var entries = Files.list(Path.of("input"))) {
    entries.map(path -> path.getFileName().toString())
            .sorted()
            .forEach(System.out::println);
}
~~~

Here the output order after `sorted()` is governed by application logic. You do not have to assume the filesystem maintains a stable order.

### 10.2. Path Separators and Line Separators

Distinguish:

- `File.separator`: separator within a path, e.g., `/` or `\`.
- `File.pathSeparator`: separator between elements in a classpath/module path, typically `:` or `;`.
- `System.lineSeparator()`: the environment's line separator.

Do not hard-code `\` or `:` if code must run across multiple OSes. When testing multi-line outputs, consider comparing lines or normalizing newlines in fixtures instead of assuming identical line endings.

### 10.3. Locale and Timezone

Default locale and default timezone are environment/runtime properties. The same date can format differently by locale; the same instant can render different local wall-clock times by timezone.

If output must be deterministic:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public final class StableFormatting {
    public static void main(String[] args) {
        var formatter = DateTimeFormatter
                .ofPattern("uuuu-MM-dd HH:mm", Locale.ROOT)
                .withZone(ZoneOffset.UTC);

        System.out.println(formatter.format(Instant.parse(
                "2026-11-27T00:00:00Z")));
    }
}
~~~

Specifying locale and timezone clarifies formatting conditions. If you want to check the machine's default timezone, record it as environment data instead of turning it into a universal expected value.

### 10.4. DNS, Sockets, and Ports

Networking APIs have contracts for operation kinds and exceptions, yet success still depends on:

- DNS resolver and cache.
- Routing, firewalls, proxies, and VPNs.
- IPv4/IPv6 availability.
- Whether a port is already in use.
- Whether a bind address and interface exist.
- Environment permissions or policies.

When testing servers, use loopback and controlled ports. When testing DNS, avoid asserting a fixed Internet IP. When testing bind failures, intentionally occupy the port in a fixture and check the error type per API/tool contract without depending on exact message strings.

## 11. Do Not Turn Details of One JDK Release Into an Application Contract

An application can observe many runtime details, yet not every observable detail is a guaranteed API.

### 11.1. Details Not to Use as Portable Assertions

- Internal implementation class names.
- Full stack trace layouts.
- Exact run times or JIT compilation counts.
- GC ordering, GC timing, or heap byte counts at an arbitrary instant.
- Object memory layout.
- Internal thread names or uncommitted scheduling order.
- Error message wording not specified by the API.
- Provider order or DNS addresses when uncommitted.
- Detailed HTML/CSS markup generated by Javadoc.

If you need to track these values for diagnostics, record them under **Observed diagnostics** along with vendor/version. Do not use them as general pass/fail conditions unless a product has an explicit commitment for a controlled environment.

### 11.2. Do Not Confuse Implementation-Specific With Documented JDK APIs

An API in `jdk.httpserver` is JDK-specific yet publicly documented. Applications deliberately depending on it can rely on the corresponding documentation of their target JDK.

Conversely, an internal class in an implementation package does not become a public API merely because reflection can access it or it is visible in source code. Do not build new examples atop internal APIs or removed legacy flags.

### 11.3. Vendor and Patch Level Are Data Worth Recording

Two runtimes sharing a major version can still differ in vendor or patch. When investigating differences, collect:

~~~shell
java --version
javac --version
java -XshowSettings:properties -version
~~~

Inside a program, you can log:

~~~java
System.out.println(System.getProperty("java.vendor"));
System.out.println(System.getProperty("java.runtime.version"));
System.out.println(System.getProperty("java.home"));
~~~

For tools, record `javadoc --version` and `jwebserver --version` separately. Do not infer tool versions from `java --version` if `PATH` might point to different JDKs.

## 12. Rules for Designing Assertions by Result Type

### 12.1. Exact Assertions

Use when inputs and contracts uniquely determine the result:

- Normalized string from a fixed input.
- Byte output when using an explicit charset.
- Exception wrapper/cause per API.
- Class file major version when compiled with a specific `--release`.
- HTTP status and body of a local fixture per tool contract.

### 12.2. Conditional or Property-Based Assertions

Use when concrete values vary yet a contract invariant must hold:

- DNS success: address array is non-empty, provided the test environment guarantees the hostname resolves.
- `Charset.defaultCharset()` is UTF-8 on JDK 18+ under default config; if compatibility options are active, assert per that config.
- Readable file: assert contents and specified encoding, not unrelated OS metadata.
- Javadoc snippet: verify code text/semantic element appears, without snapshotting the entire HTML file.
- Required module: verify `jdk.httpserver` is in the runtime image and the launch command works.

### 12.3. Record Only, Do Not Use for Pass/Fail

Use for diagnostics or unstable values:

- Specific IPs from Internet DNS.
- Timestamp headers.
- Benchmark durations.
- Full stack traces.
- JDK install paths on a personal machine.
- Internal implementation names.
- File iteration order when the API specifies none.

### 12.4. Negative Tests Must Specify Trigger and Exception

When testing failures, record:

1. Input that triggers the failure.
2. Required environmental conditions.
3. Phase where the error occurs: compile, class loading, lookup, invocation, I/O, or network.
4. Exception type.
5. Cause/wrapper if applicable.
6. Exit code if the process exits.
7. Which parts of the message are guaranteed vs. diagnostic only.

For instance, `Method.invoke()` and `MethodHandle.invokeExact()` both invoke a target method throwing `IllegalStateException`, yet how the exception is observed differs by contract. That difference is worth asserting. Stack trace line numbers are not.

## 13. Observation Classification Table Template

Use the template below when writing lessons or bug reports:

~~~text
Observation ID:
Observed behavior:
Input / fixture:
Command:
Working directory:

Guarantee source:
[ ] Java SE API / JLS / JVMS
[ ] JDK API / JDK tool specification
[ ] Vendor documentation
[ ] No exact guarantee found

Value dependencies:
[ ] Fixed input
[ ] Runtime option / JVM configuration
[ ] OS / filesystem / permissions
[ ] Locale / timezone / terminal
[ ] DNS / network / external service
[ ] JDK vendor / patch / implementation
[ ] Time / scheduling / resource pressure

Expected behavior:
Exact assertion:
Conditional assertion:
Diagnostic only:

Exception:
Cause / wrapper:
Exit code:

Environment:
JDK vendor:
java.runtime.version:
java.home:
Compiler version:
Tool version:
OS / architecture:
Locale / timezone:
Charset:
Relevant modules:

Conclusion:
What is guaranteed:
What may vary:
What is not asserted:
~~~

Multiple items may be checked for a single observation. For example, DNS can carry a Java SE API guarantee regarding return type/exceptions while being network-dependent for concrete IPs.

## 14. Quick Classification Examples for Java 18 Topics

| Topic | Guaranteed or documented part | Environment/implementation-dependent part | Proper way to test |
|---|---|---|---|
| JEP 400 — UTF-8 default | Default charset UTF-8 on JDK 18+ by default; API returns default charset | Compatibility option, terminal, external file encoding | Print `Charset.defaultCharset()`, log runtime options, test explicit UTF-8 separately |
| JEP 408 — Simple Web Server | JDK tool spec documents HTTP/1.1, GET/HEAD, bind, and directory options | Port, file permissions, network, timestamp headers | Use loopback fixture, assert status/body, and record tool version |
| JEP 413 — Javadoc snippets | Standard doclet processes `{@snippet}` | HTML markup/CSS, custom doclets, tool version | Check snippet semantics; compile/run code separately |
| JEP 418 — Resolver SPI | Provider/resolver APIs and `InetAddress` contract | DNS, resolver, IP, cache, provider deployment | Test custom provider in a fresh JVM; do not assert fixed Internet IPs |
| JEP 416 — Reflection | `Method.invoke` wrapper/cause; `MethodHandle` invocation contract | Core reflection implementation and performance | Assert exception type/cause; do not assert internal classes or fixed benchmarks |

This table does not say every observation of a topic belongs to only one category. It shows where to look up contracts and which factors commonly make observed values vary.

## 15. Classification Workflow When Results Differ Between Two Machines

When an example behaves differently on a dev machine vs. CI/production, proceed in order:

1. **Capture inputs:** confirm source, fixtures, arguments, requests, and working directory match.
2. **Record environment:** OS, architecture, locale, timezone, charset, DNS/network, and permissions.
3. **Record toolchain:** `java`, `javac`, `javadoc`, `jwebserver`, vendor, runtime version, and `java.home`.
4. **Check contracts:** look up JLS/JVMS/API docs/tool spec for the exact method or command.
5. **Separate guaranteed behavior:** note preconditions, return types, exceptions, status codes, or outputs promised by documentation.
6. **Separate variable behavior:** IPs, unguaranteed ordering, timestamp headers, filesystem metadata, performance.
7. **Build a minimal test:** remove network/filesystem pieces unless they are the object under test.
8. **Run across the matrix:** OS/JDK/vendors actually supported by the project.
9. **Draw a scoped conclusion:** state whether the difference violates a contract or is another valid outcome.

Do not change expected outputs to match a single machine before checking the source of guarantees. A portable test must reflect published contracts and stated input conditions.

## 16. Practice Exercises

### Exercise 1 — Classify Default Charset

Run `Charset.defaultCharset()` on a modern JDK. Record runtime version, vendor, and JVM options. Try a compatibility configuration if the JDK supports it.

**Passing criteria:** Distinguish default charset under JEP 400 from source file, data file, and terminal encodings.

### Exercise 2 — Classify DNS Results

Run `InetAddress.getAllByName()` with an allowed hostname. Re-run in another network environment or against a controlled test resolver.

**Passing criteria:** Identify the API contract for result/exception types and the environmental factors determining IPs; do not hard-code addresses or ordering.

### Exercise 3 — Classify Reflection and MethodHandle

Invoke the same exception-throwing target method via `Method.invoke()` and `MethodHandle.invokeExact()`.

**Passing criteria:** Assert wrapper/cause and direct exception per contract; do not depend on JEP 416 internals.

### Exercise 4 — Classify Javadoc Snippets

Generate Javadoc with `{@snippet}` on a supported JDK. Compare HTML between two patch/tool versions.

**Passing criteria:** Confirm the snippet renders without claiming the code executed; avoid brittle markup snapshots.

### Exercise 5 — Classify Simple Web Server

Run `jwebserver` on loopback with a fixture file. Test an occupied port and a missing file.

**Passing criteria:** Separate tool-spec behavior from port/process/filesystem state; assert only stable properties.

### Exercise 6 — Write a Bug Report Conclusion

Choose a result that differs between Windows and Linux. Write a conclusion covering: relevant contract, OS trait, environment, stable output to test, and output not to assert.

**Passing criteria:** Evidence-backed, clearly scoped conclusion; do not label a valid platform difference a JDK bug.

## 17. Checklist Before Publishing Observed Results

- [ ] Located the exact Java SE/JDK API or tool specification.
- [ ] Distinguished API contract from JEP/history and implementation details.
- [ ] Recorded JDK vendor, runtime version, patch, and relevant tool versions.
- [ ] Recorded OS, architecture, locale, timezone, and charset if relevant.
- [ ] Recorded DNS/network/filesystem/permissions if the example uses them.
- [ ] Fixed inputs, fixtures, commands, and working directory.
- [ ] Expected outputs assert only what the specification guarantees.
- [ ] No assertions on IPs, timing, stack traces, or unguaranteed ordering.
- [ ] Exceptions described by type, cause/wrapper, and trigger.
- [ ] Separated JDK-specific APIs/tools from Java SE portable APIs.
- [ ] No reliance on internal APIs, old implementation flags, or legacy details.
- [ ] Tested on a modern JDK still supported by its vendor.

## 18. Official Documentation

1. [Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): Java SE API contracts and packages/modules.
2. [Java Language Specification — Java SE 27](https://docs.oracle.com/javase/specs/jls/se27/html/index.html): language rules and specified behaviors.
3. [Java Virtual Machine Specification — Java SE 27](https://docs.oracle.com/javase/specs/jvms/se27/html/index.html): class files, loading, linking, and JVM behavior.
4. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change and compatibility mode.
5. [The Charset API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): contract of `defaultCharset()`.
6. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): goals and scope of Simple Web Server.
7. [The jwebserver Tool — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): documented options and behavior of the tool.
8. [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippets in the standard doclet.
9. [Javadoc Documentation Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): syntax and processing of documentation comments.
10. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver provider SPI.
11. [The InetAddressResolverProvider API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider contract.
12. [The Method API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `invoke()` and `InvocationTargetException`.
13. [The MethodHandle API — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact()` and method type.
14. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): core reflection implementation change in JDK 18.

**Required outcome:** When an example produces different results across two machines or two JDK releases, you can point out which part is an API contract, which depends on OS/environment, which is JDK-documented behavior, and which has no exact guarantee. From there you can write properly scoped expected outputs and assertions, keeping Java 18 lessons valuable on modern JDKs.
