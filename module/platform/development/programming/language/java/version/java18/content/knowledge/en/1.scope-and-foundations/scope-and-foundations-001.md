# Durable Changes from Java 18: UTF-8, Simple Web Server, Javadoc Snippets, Resolver SPI, and Reflection

> **Chapter:** Scope and Foundations  
> **Scope:** Changes introduced in JDK 18 that remain valuable on modern JDKs; verify behavior using the API contract rather than relying on implementation details of a single JDK release.

## 1. Context and Learning Outcomes

Java 18 is a non-long-term-support (non-LTS) release, yet several of its changes have become a stable part of the Java ecosystem. When studying on a modern JDK, it is important to distinguish **the version that introduced a feature** from **the version currently in use**. This lesson focuses on five changes with lasting usefulness:

| JEP in Java 18 | Topic | What remains useful |
|---|---|---|
| [JEP 400](https://openjdk.org/jeps/400) | UTF-8 by Default | Default behavior of many character-conversion APIs and how to control charsets when exchanging data |
| [JEP 408](https://openjdk.org/jeps/408) | Simple Web Server | Spinning up a static HTTP server for local development, testing, and documentation |
| [JEP 413](https://openjdk.org/jeps/413) | Code Snippets in Java API Documentation | Writing readable Javadoc examples that can be backed by tested source code |
| [JEP 418](https://openjdk.org/jeps/418) | Internet-Address Resolution SPI | Replacing or wrapping `InetAddress` name resolution through a provider |
| [JEP 416](https://openjdk.org/jeps/416) | Reimplement Core Reflection with Method Handles | Understanding the reflection contract when the JDK uses `MethodHandle` internally and choosing the right API for the job |

These are changes **officially released** in Java 18, not preview syntax requiring flags. The content below intentionally does not go deep into experiments or mechanisms that no longer have practical value. The examples target JDK 18 or later unless stated otherwise.

After this lesson, you will be able to:

1. Predict and verify the default charset, while reading/writing data with an explicit charset.
2. Start `jwebserver` to serve a static directory on loopback and understand its usage limits.
3. Write `{@snippet}` inline or pull it from an external file in Javadoc.
4. Explain how `InetAddressResolverProvider` works, including fallback and scope of impact.
5. Distinguish `Method.invoke` from `MethodHandle.invokeExact` regarding parameter types, access rights, and errors.

## 2. UTF-8 by Default: JEP 400

### 2.1. Why Was This Change Needed?

Before Java 18, the JVM's default charset typically depended on the operating system and locale configuration. The same `new String(bytes)` snippet could produce different results across two machines if no charset was specified. Starting in JDK 18, **the default charset for Java SE APIs that use the default charset is normally UTF-8**, unless JVM configuration requests a supported compatibility behavior.

Direct verification example:

~~~java
import java.nio.charset.Charset;

public class CharsetCheck {
    public static void main(String[] args) {
        System.out.println("default = " + Charset.defaultCharset());
        System.out.println("file.encoding = " + System.getProperty("file.encoding"));
        System.out.println("native.encoding = " + System.getProperty("native.encoding"));
    }
}
~~~

In a default JDK 18+ configuration, `Charset.defaultCharset()` returns `UTF-8`. `native.encoding` describes the native environment's charset detected by the JDK; it **may differ** from UTF-8. This property is for observing the environment, not a toggle switch that takes effect when calling `System.setProperty`.

Some APIs are affected when **no charset is passed**:

- `new String(byte[])`, `String.getBytes()`.
- `new InputStreamReader(input)`, `new OutputStreamWriter(output)`.
- `FileReader` and `FileWriter` when using overloads that do not specify a charset.
- Other text-reading/writing APIs whose contract uses the default charset.

Read each API's contract before assuming: for example, `Files.readString(path)` and `Files.newBufferedReader(path)` already specified UTF-8 for their no-charset overloads; JEP 400 does not alter that existing specification.

### 2.2. Durable Rule: Encoding Must Be Part of the Data Contract

A CSV file sent to another system, an HTTP payload, or I/O data must explicitly specify its encoding. You should not rely on the current machine using UTF-8, because input data may be produced at a different time or on a different system.

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class Utf8File {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("greeting.txt");
        String original = "Xin chào, Hà Nội 👋";

        Files.writeString(file, original, StandardCharsets.UTF_8);
        String restored = Files.readString(file, StandardCharsets.UTF_8);

        if (!original.equals(restored)) {
            throw new AssertionError("Data was altered");
        }
        System.out.println(restored);
    }
}
~~~

In this example, encoding is a visible part of the read/write interface. If you must read legacy data in a different charset, use that exact charset—for instance, `Charset.forName("windows-1258")` **only when you know for sure that the input format actually uses that encoding**; do not guess from the language of the content.

Distinguish carefully:

| Case | What to understand |
|---|---|
| `Charset.defaultCharset()` | Normally UTF-8 on JDK 18+ |
| `StandardCharsets.UTF_8` | Fixed UTF-8 value, independent of the default charset |
| `System.out`, `System.err`, and the console | Terminal encoding may follow its own rules; do not infer it with certainty solely from `Charset.defaultCharset()` |
| `Properties.load(InputStream)` | Has its own ISO-8859-1 contract; not changed to UTF-8 by JEP 400 |
| Data from the network or external libraries | Follows the protocol or the specific API contract; not automatically "converted to UTF-8" |
| File paths and file names | A separate OS/filesystem concern, not identical to the default charset for reading file contents |

### 2.3. Verifying When Upgrading Legacy Applications

On JDK 18+, the two values documented by the JDK for the startup flag `file.encoding` are `UTF-8` and `COMPAT`:

~~~shell
java -Dfile.encoding=UTF-8 CharsetCheck
java -Dfile.encoding=COMPAT CharsetCheck
~~~

`COMPAT` reproduces the environment-dependent default charset selection from JDK 17 and earlier. Use it to **investigate and migrate legacy systems**, not as a new dependency in your application. Set the property at JVM startup; do not expect calling `System.setProperty("file.encoding", ...)` at runtime to consistently change API behavior.

For Java source code saved in UTF-8, you can declare the encoding explicitly to the compiler:

~~~shell
javac -encoding UTF-8 CharsetCheck.java
java CharsetCheck
~~~

**Practical example:** A legacy CSV import system receives files generated by a Windows tool. After a JDK upgrade, accented characters become corrupted. Identify the source file's charset from the exporting system, write a test with Vietnamese data, and then specify the charset explicitly at the read boundary. Do not fix this by changing the JVM-wide default charset, as doing so can affect other data streams.

## 3. Simple Web Server: JEP 408

### 3.1. Starting a Static Server in Seconds

`jwebserver` is a tool bundled with the JDK to serve **static files** in a directory. It is suitable when you want to quickly open HTML documentation, inspect CSS/JavaScript assets, or spin up a static endpoint for testing.

Assume a `public/` directory already exists and contains `index.html`:

~~~text
project/
└── public/
    ├── index.html
    └── style.css
~~~

Inside `project/`, run:

~~~shell
jwebserver -d public -p 8000 -b 127.0.0.1
~~~

Then visit `http://127.0.0.1:8000/` or check with:

~~~shell
curl -i http://127.0.0.1:8000/index.html
~~~

By default, when no flags are specified, the server serves the current directory, uses port `8000`, and binds to loopback (`127.0.0.1` or `::1` depending on the environment). Stop it with `Ctrl+C`. Common flags:

| Flag | Effect |
|---|---|
| `-d` / `--directory` | Select the root directory to serve |
| `-p` / `--port` | Select the HTTP port |
| `-b` / `--bind-address` | Select the listening address |
| `-o none\|info\|verbose` | Select the logging level |
| `--help` | Display usage help for the JDK in use |

### 3.2. Proper Scope of the Server

`jwebserver` only serves HTTP/1.1 (HTTPS and HTTP/2 are not supported in this tool) and focuses on `GET` and `HEAD`. It returns file contents, prioritizing an index file for a directory if present, or otherwise displaying a directory listing. Hidden files and symlinks are not listed/served per the tool's contract.

This leads to several practical decisions:

- Demoing a static UI or checking API docs on a personal machine: **appropriate**.
- Deploying a web application requiring authentication, TLS, business routing, load limits, and production operations: **inappropriate**; use a server and architecture designed for that purpose.
- When passing `-b 0.0.0.0`, the server can accept connections from outside the machine: be certain of what is in the shared directory. For local testing, use loopback.

Do not place secrets, sensitive configuration files, or customer data inside the served directory.

### 3.3. Using the Java API to Create a Server

In the `jdk.httpserver` module, there is the class `com.sun.net.httpserver.SimpleFileServer`. This is the API available on modern JDKs when you need programmatic control over the server:

~~~java
import com.sun.net.httpserver.SimpleFileServer;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.file.Path;

public class StaticPreview {
    public static void main(String[] args) {
        var address = new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 8000);
        var root = Path.of("public").toAbsolutePath();

        var server = SimpleFileServer.createFileServer(
                address, root, SimpleFileServer.OutputLevel.INFO);
        server.start();
        System.out.println("Preview: http://127.0.0.1:8000/");
    }
}
~~~

The `public` directory must exist and be readable, and the path passed to the API must be an **absolute path**. If running in a Java project with `module-info.java`, add `requires jdk.httpserver;`. In this example, the process keeps the server running until stopped; when integrating into an application with its own lifecycle, manage `server.stop(delay)` appropriately.

`SimpleFileServer` also provides factories for `HttpHandler` and `Filter`; when you want to build real HTTP endpoints, you can use the `com.sun.net.httpserver` components suited to your needs. Do not infer that `jwebserver` itself becomes a web framework merely because it is extensible at the API level.

## 4. Code Snippets in Javadoc: JEP 413

### 4.1. Writing Maintainable Examples with `{@snippet}`

Previously, multi-line examples in Javadoc often required combining `<pre>` and `{@code}`. Starting in Java 18, the standard doclet understands the `{@snippet}` tag, enabling formatted code presentation and options to highlight, link, or reuse code from external files.

Inline snippet example:

~~~java
/**
 * Normalizes a display label.
 *
 * Example:
 * {@snippet lang="java" :
 *     String label = "  Java 18  ".strip();
 *     System.out.println(label); // Java 18
 * }
 */
public final class Labels {
    private Labels() {}

    public static String normalize(String value) {
        return value.strip();
    }
}
~~~

When running `javadoc` with JDK 18+, the standard doclet renders the example as a code block. Everything after `:` is the snippet body; pay attention to indentation so the output is clear.

**Important:** `javadoc` renders and parses the snippet structure, but **does not automatically compile or test the code**. A nicely rendered example can still have type errors, missing imports, or wrong output if the author does not test it.

### 4.2. Using Code from External Files

For long examples or examples that must compile in a test suite, place the code in a `snippet-files` directory inside the package or point to an external directory with `--snippet-path`.

Example structure:

~~~text
src/
└── demo/
    ├── Labels.java
    └── snippet-files/
        └── LabelExamples.java
~~~

In the Javadoc of `Labels.java`:

~~~java
/**
 * Example excerpted from source code:
 * {@snippet class="LabelExamples" region="strip-label"}
 */
~~~

In `snippet-files/LabelExamples.java`:

~~~java
public class LabelExamples {
    public static void main(String[] args) {
        // @start region="strip-label"
        String label = "  Java 18  ".strip();
        System.out.println(label);
        // @end region="strip-label"
    }
}
~~~

The `strip-label` region is the part that appears in Javadoc. The external source file can be compiled and tested independently to reduce documentation drifting from actual behavior. For non-Java external files, use `file="name.ext"` instead of `class="..."`. `--snippet-path` tells the Javadoc tool where to look for external snippets when they are not in the package's `snippet-files` directory.

Besides selecting a `region`, markup comments support `@highlight`, `@replace`, and `@link` to clarify illustrative intent. Use them only when they help readers understand the API, and inspect the generated HTML Javadoc afterward.

### 4.3. Documentation Contract and Verification

A good Javadoc example should have:

1. Concrete inputs, especially for Unicode, `null`, or exception cases.
2. Output accurate for the target JDK version.
3. Clear imports, initialization preconditions, and access permissions.
4. Separate tests if the snippet demonstrates business rules or critical data processing.

**Practical example:** A library provides a string normalization method. The snippet should be drawn from an example covered by tests comparing results so that an API change does not leave the documentation outdated.

## 5. Internet-Address Resolution SPI: JEP 418

### 5.1. What Is a Resolver?

`InetAddress` supports resolving hostnames to IP addresses and reverse lookups. With JEP 418, Java provides `java.net.spi.InetAddressResolver` and `InetAddressResolverProvider` so programs can register a custom resolver.

Conceptual flow:

~~~text
Application calls InetAddress.getByName("demo.test")
             |
             v
       JVM-wide Resolver
             |
      +------+------+
      |             |
  Provider?        None
      |             |
 Resolver created  Built-in
 by provider       resolver
      |
  IP or UnknownHostException
~~~

A JVM process uses **one system-wide resolver** selected by the provider mechanism. Providers are located via `ServiceLoader` using the system class loader when the first resolution occurs after the VM has fully initialized. If multiple providers are present, **the order in which they are found is implementation-specific**; do not rely on "provider A always wins." If no provider is found, Java uses the JDK's built-in resolver. If instantiating a provider fails, the error may propagate to the lookup call that triggered initialization.

This is an SPI for **lookup behavior through `InetAddress` within the JVM**, not a mechanism to reconfigure DNS across the entire operating system.

### 5.2. A Minimal Illustrative Provider

The following provider returns loopback for `demo.test` and delegates other names to the built-in resolver. It is intended solely to clarify the SPI contract in tests.

~~~java
package example.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.stream.Stream;

public final class DemoResolverProvider extends InetAddressResolverProvider {
    @Override
    public String name() {
        return "demo-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver builtIn = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy) throws UnknownHostException {
                if ("demo.test".equalsIgnoreCase(host)) {
                    return Stream.of(InetAddress.getByAddress(
                            host, new byte[] {127, 0, 0, 1}));
                }
                return builtIn.lookupByName(host, policy);
            }

            @Override
            public String lookupByAddress(byte[] address)
                    throws UnknownHostException {
                return builtIn.lookupByAddress(address);
            }
        };
    }
}
~~~

To publish the provider in a **named module**, `module-info.java` can declare:

~~~java
module example.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with example.resolver.DemoResolverProvider;
}
~~~

If packaged on the **classpath**, register it with a `META-INF/services/java.net.spi.InetAddressResolverProvider` file containing the fully qualified provider class name, e.g., `example.resolver.DemoResolverProvider`. Declare only the registration mechanism matching how the application is packaged; both are not needed simultaneously.

Application code does not need to know the provider's name:

~~~java
import java.net.InetAddress;

public class ResolverDemo {
    public static void main(String[] args) throws Exception {
        InetAddress address = InetAddress.getByName("demo.test");
        System.out.println(address.getHostAddress()); // 127.0.0.1
    }
}
~~~

The result shown in the comment holds **only when the provider has been packaged and located**, and when the name is not already governed by prior cache or initialization state. If you run the example standalone without installing the provider, `demo.test` may result in `UnknownHostException`. Tests must run in a fresh JVM to control resolver initialization and avoid caching from earlier tests.

### 5.3. Limits to Understand Before Production Use

- `lookupByName` receives a `LookupPolicy` describing IPv4/IPv6 requirements and preference order; a serious custom resolver must honor that policy. The loopback example above intentionally simplifies to a single IPv4 address.
- `lookupByAddress` handles reverse lookups; you cannot implement only name → IP and neglect IP → name.
- `InetAddress` caches both successful and failed lookups; changing a mapping does not guarantee subsequent calls will immediately see the new result.
- When fallback is needed, use `configuration.builtinResolver()`. Do not call `InetAddress.getByName` inside `lookupByName` as a fallback, because it may invoke the custom resolver again and cause recursion.
- The provider affects the entire JVM, so testing, scoping responsibilities, and configuration management must be considered before use.

**Practical example:** An integration test environment wants to map `test.internal` to a fixed IP without depending on external DNS. The SPI can perform that mapping; however, if the goal is merely to override a few hostnames in a test environment, evaluate the JDK's hosts file/resolver configuration options or existing network layer to avoid JVM-wide impact.

## 6. Core Reflection Uses MethodHandle Internally: JEP 416

### 6.1. Execution-Layer Change, Not New Reflection Syntax

JEP 416 reimplements **core reflection** (`java.lang.reflect.Method`, `Constructor`, and `Field`) on top of `java.lang.invoke` method handles. The primary goal is to reduce maintaining multiple execution paths and improve internal consistency within the JDK.

From the application's perspective, familiar reflection APIs remain in use:

~~~java
import java.lang.reflect.Method;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class InvokeComparison {
    public static String greet(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) throws Throwable {
        Method method = InvokeComparison.class.getMethod(
                "greet", String.class);
        String viaReflection = (String) method.invoke(null, "An");

        MethodHandle handle = MethodHandles.lookup().findStatic(
                InvokeComparison.class,
                "greet",
                MethodType.methodType(String.class, String.class));
        String viaHandle = (String) handle.invokeExact("An");

        System.out.println(viaReflection);
        System.out.println(viaHandle);
    }
}
~~~

Both invocation paths in the example print `Xin chào, An`, yet their programming contracts are not identical:

| Criterion | Core reflection | MethodHandle |
|---|---|---|
| Creating the callable object | `Class.getMethod`, `getDeclaredMethod`, and reflective APIs | `MethodHandles.Lookup.findStatic`, `findVirtual`, `unreflect`, ... |
| Argument types on call | `Method.invoke(Object, Object...)`, passes an object array, handles valid conversions | `MethodHandle` has a `MethodType`; `invokeExact` requires an exact signature match |
| Access checks | Core reflection applies access checks when using a member (unless bypassing is permitted) | `Lookup` performs access checks when creating the handle |
| Typical errors | Exceptions from the target method are wrapped in `InvocationTargetException` | Handle calls can propagate target exceptions directly; signature mismatches can cause `WrongMethodTypeException` |
| Use cases | Frameworks needing annotation/member discovery and flexible invocation | Callers with known type structure, binding, or transforming dynamic invocation behavior |

### 6.2. Access Rules Still Obey Modules and Java Language Access

Changing the JDK's internal reflection core **does not make every private field accessible**. For example, under the Java Platform Module System (JPMS):

- `getDeclaredMethod` can find a declared method, but invoking it is still subject to access checks.
- `setAccessible(true)` or `trySetAccessible()` can only bypass access checks under conditions allowed by the API and module configuration.
- For deep reflection from another module, the target package generally needs to be appropriately `opens`; plain `exports` does not grant private access.
- `MethodHandles.privateLookupIn` also checks module conditions and the privileges of the input `Lookup`.

When receiving `IllegalAccessException` or `InaccessibleObjectException`, check the actual permissions of the class/package/module. Do not conclude that JEP 416 broke logic or that `MethodHandle` automatically bypasses encapsulation.

### 6.3. Avoid Inferring Performance From API Names

There is no contractual guarantee that "reflection after Java 18 is always faster than MethodHandle" or vice versa. Performance depends on member kind, how `Method`/`Field` objects are stored, call-site stability, and JIT optimization. Microbenchmark results do not replace measuring under real workloads.

Choose the API based on need:

- Need to list methods, read annotations, and handle dynamic types in a framework: `java.lang.reflect` remains appropriate.
- Need to establish a type-checked call operation reused many times, especially when adapting signatures: consider `MethodHandle` with `MethodType` and handle transformations.
- When using `invokeExact`, pay attention to the **return type at the call site** as well. In the example, the `(String)` cast is part of what lets the JVM determine the exact descriptor.
- Do not use `setAccessible(true)` as a default way to bypass module boundaries.

**Practical example:** A DTO mapping library needs to read metadata and invoke getters. It can continue using reflection to discover members, then consider caching access-checked `MethodHandle`s if call volume is high and benchmarks show it helps. JEP 416 does not force libraries to rewrite.

## 7. Combining the Changes in a Practical Scenario

Suppose a team develops a data-processing library with a documentation website and an integration test suite:

| Need | Applicable tool / contract | How to verify |
|---|---|---|
| Read/write customer data with Vietnamese accents | `StandardCharsets.UTF_8`, JEP 400 | Round-trip tests and multi-byte character data |
| Quickly preview HTML Javadoc or a sample page | `jwebserver`, JEP 408 | Access on `127.0.0.1`, verify `GET`/`HEAD` |
| Present API usage in documentation | `{@snippet}`, JEP 413 | Compile/test external examples, run `javadoc` and inspect HTML |
| Test a mocked internal domain name | Resolver SPI, JEP 418 | Register provider, run a fresh JVM, verify bidirectional lookups and fallback |
| Build a dynamic getter invocation mechanism | Reflection / MethodHandle, JEP 416 | Test access rights, signatures, exceptions; benchmark if optimizing performance |

These tools solve **different problems**. A stable library typically uses explicit UTF-8 when persisting data, Javadoc with testable examples, `jwebserver` during development, and uses the resolver SPI or `MethodHandle` directly only when architectural requirements truly demand it.

## 8. Self-Verification Exercises

### Exercise 1 — Charset at Data Boundaries

Create `CharsetCheck` on the JDK in use. Compare `Charset.defaultCharset()`, `file.encoding`, and `native.encoding`. Then read/write a string containing "Tiếng Việt", "日本語", and an emoji using `StandardCharsets.UTF_8`. Explain why the result remains correct even when `native.encoding` is not UTF-8.

**Passing criteria:** State that the default charset is the rule for APIs using the default, whereas an explicit charset is a machine-independent contract.

### Exercise 2 — Static File Preview

Create `public/index.html`, run `jwebserver -d public -b 127.0.0.1 -p 8000`. Compare `curl -I` (HEAD) with `curl -i` (GET), then try a POST request.

**Passing criteria:** Distinguish supported requests from unsupported ones; explain why testing on loopback is the appropriate choice.

### Exercise 3 — Javadoc with Examples

Write a small API with an inline `{@snippet}`. Move the example to `snippet-files`, delimit the region with `@start region` / `@end region`, compile the example code, and regenerate Javadoc.

**Passing criteria:** Javadoc displays the intended excerpt while the example code is verified independently.

### Exercise 4 — Resolver and Access Rights

Explain why the example provider can return `127.0.0.1` for `demo.test` while other names still resolve normally. Then modify an `invokeExact` call with a mismatched parameter type and predict the error. Try finding a private member in another module and identify the required `opens` permission.

**Passing criteria:** Distinguish provider selection/caching from OS DNS; distinguish `MethodHandle` type errors from JPMS access errors.

## 9. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Java 18 defaults to UTF-8, so all legacy files will be read properly." | Legacy files may use another charset; you must determine the actual encoding. |
| "Changing `file.encoding` at runtime is enough." | Default charset behavior is established by the JVM/implementation; use startup configuration or pass the charset directly. |
| "`jwebserver` is an HTTP server for production." | The tool is designed for testing, development, and debugging static files. |
| "Snippets in Javadoc are automatically tested." | The standard doclet does not compile/run snippets; external verification is required. |
| "The Resolver SPI only affects one `getByName` call." | The selected provider has JVM system-wide scope and is affected by caching and initialization lifecycle. |
| "JEP 416 lets reflection access every private field." | Java and JPMS access checks remain in effect. |
| "MethodHandle is always faster than reflection." | The API contract makes no such guarantee; only measurements in application context are meaningful. |

## 10. Authoritative References for Your Current JDK

Prefer reading the API specification of **the exact JDK version you are running** when a behavioral detail matters to production. The following references show that Java 18's mechanisms remain present on modern JDKs:

1. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) and [Charset (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
2. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408), [jwebserver command guide (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html), [SimpleFileServer API (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html).
3. [JEP 413 — Code Snippets](https://openjdk.org/jeps/413), [Javadoc Snippets Guide (JDK 26)](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html).
4. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418), [InetAddressResolverProvider (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html), [InetAddressResolver (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html).
5. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416), [MethodHandles.Lookup (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html), [AccessibleObject (JDK 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html).

This lesson focuses on **public contracts and how to test them** because those remain durable across JDK upgrades. For version- or vendor-dependent rules, check the API specification again and run controlled tests in your real environment.
