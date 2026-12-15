# Running Separate JVM Processes to Independently Compare Startup Charset Configurations

## 1. Why Compare in Separate JVMs?

In the **JAVA_VERSION_JAVA18** module, [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) makes UTF-8 the default charset for many Java APIs starting in JDK 18. A program may need to verify behavior when the JVM starts under the default configuration, when requesting compatibility with the native charset, and when explicitly specifying UTF-8.

The default charset is established during JVM startup. Calling `System.setProperty("file.encoding", ...)` after the program has started is not a supported way to reinitialize `Charset.defaultCharset()` or reconfigure already created APIs. To compare startup configurations, run **each configuration in a fresh JVM process**.

This lesson belongs to the **Encoding Verification** chapter. We will use `ProcessBuilder` to launch multiple child processes from the same program:

- Default JDK 18+ JVM: do not pass `file.encoding`, testing the default UTF-8 value.
- JVM with `-Dfile.encoding=UTF-8`: explicitly specify UTF-8 at startup.
- JVM with `-Dfile.encoding=COMPAT`: request a default charset compatible with the runtime environment's native charset.

Each process prints `file.encoding`, `native.encoding`, `Charset.defaultCharset()`, and sample read/write results. The parent program captures stdout as raw bytes and decodes the ASCII report with an explicit charset so the test itself does not depend on how the terminal renders Vietnamese.

## 2. What Is Configured at JVM Startup?

On JDK 18+:

- Unless another mode is specified, the default charset is `UTF-8`.
- `-Dfile.encoding=COMPAT` asks the JDK to use default charset behavior compatible with the platform's native charset.
- `-Dfile.encoding=UTF-8` explicitly specifies UTF-8.
- `native.encoding` reports the native charset name detected by the runtime. This is environment information; it does not describe the charset of individual files or protocols.
- For JEP 400 configuration purposes, `UTF-8` and `COMPAT` are the two supported values. Passing an arbitrary charset name such as `-Dfile.encoding=windows-1252` is not a supported configuration on JDK 18+.

The actual value of `COMPAT` depends on the platform and environment configuration. On a machine whose native charset is UTF-8, `COMPAT` mode may yield the same result as default UTF-8. The test must print `native.encoding` and `Charset.defaultCharset()` to explain the outcome instead of assuming the two modes always differ.

### 2.1. Why Can't the Default Charset Be Changed Mid-Program?

The following is not a valid test:

```java
System.setProperty("file.encoding", "COMPAT");

// Not guaranteed to change Charset.defaultCharset().
System.out.println(Charset.defaultCharset());
```

APIs and the runtime may have already initialized or cached the default charset before the property was modified. If you need to test both `UTF-8` and `COMPAT`, launch two independent JVMs with the corresponding options.

### 2.2. Parent System Properties Are Not Automatically Propagated to Child Processes

`ProcessBuilder` inherits the parent process's environment, yet does not automatically copy all of the parent JVM's system properties into the child JVM. To set `file.encoding` for a child process, pass `-Dfile.encoding=...` in the command list before the main class name.

The environment variables `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` can inject extra options into a new JVM. To keep the test reproducible, the example below removes those two variables from **the child process's copied environment**. The parent process's environment is left untouched.

## 3. Test Design: Same Source Code, Three Launches

We will create a single class with two modes:

- Normal run: acts as the parent process and launches three child JVMs.
- Run with `--probe`: acts as the child process, inspects its own default charset, and prints the results.

All three child JVMs use the same executable under `java.home`, the same classpath, and the same main class. The only difference in the launch command is the `file.encoding` option.

```text
Parent process
    |
    +-- java CharsetForkLab --probe
    |       No file.encoding passed
    |       -> JDK default
    |
    +-- java -Dfile.encoding=UTF-8 CharsetForkLab --probe
    |       -> Explicit UTF-8
    |
    +-- java -Dfile.encoding=COMPAT CharsetForkLab --probe
            -> Compatible native charset
```

To avoid terminal misinterpretation, the child process emits only an ASCII report: charset names, `U+XXXX` code points, hex bytes, and boolean values. The parent receives stdout bytes via `InputStream.readAllBytes()` and decodes the ASCII content with `StandardCharsets.US_ASCII`.

## 4. Java Program Launching Child JVMs

Save the code below as **CharsetForkLab.java** in UTF-8. It uses `ProcessBuilder`, `Charset.defaultCharset()`, `System.getProperty`, `System.out.charset()`, and `StandardCharsets`; all of these APIs are available on modern JDKs.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;

public final class CharsetForkLab {
    private static final byte[] UTF8_CAFE = {
            0x63, 0x61, 0x66, (byte) 0xC3, (byte) 0xA9
    };

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--probe")) {
            probe();
            return;
        }

        String classPath = System.getProperty("java.class.path");
        if (classPath == null || classPath.isBlank()) {
            throw new IllegalStateException(
                    "This example must be run with a non-empty classpath");
        }

        String os = System.getProperty("os.name").toLowerCase(Locale.ROOT);
        String javaName = os.contains("win") ? "java.exe" : "java";
        Path javaExecutable = Path.of(
                System.getProperty("java.home"), "bin", javaName);

        runProbe(javaExecutable, classPath, "JDK_DEFAULT", null);
        runProbe(javaExecutable, classPath, "EXPLICIT_UTF8", "UTF-8");
        runProbe(javaExecutable, classPath, "COMPAT", "COMPAT");
    }

    private static void runProbe(Path javaExecutable, String classPath,
            String label, String fileEncoding) throws Exception {
        List<String> command = new ArrayList<>();
        command.add(javaExecutable.toString());

        // JVM options must precede the main class name.
        if (fileEncoding != null) {
            command.add("-Dfile.encoding=" + fileEncoding);
        }

        command.add("-cp");
        command.add(classPath);
        command.add(CharsetForkLab.class.getName());
        command.add("--probe");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.redirectErrorStream(true);

        // Remove variables that could inject JVM options into the child process.
        builder.environment().remove("JAVA_TOOL_OPTIONS");
        builder.environment().remove("JDK_JAVA_OPTIONS");

        Process child = builder.start();
        byte[] report;
        try (InputStream input = child.getInputStream()) {
            report = input.readAllBytes();
        }

        int exitCode = child.waitFor();

        writeAsciiLine("===== " + label + " =====");
        // Child report contains only ASCII, so forward raw bytes directly.
        System.out.write(report);
        System.out.flush();

        if (exitCode != 0) {
            throw new IllegalStateException(
                    label + " exited with code " + exitCode);
        }
    }

    private static void probe() throws IOException {
        Charset defaultCharset = Charset.defaultCharset();
        Charset utf8 = StandardCharsets.UTF_8;

        String cafe = "café";
        String decodedWithDefault = new String(UTF8_CAFE);
        String decodedWithUtf8 = new String(UTF8_CAFE, utf8);

        byte[] encodedWithDefault = cafe.getBytes();
        byte[] encodedWithUtf8 = cafe.getBytes(utf8);

        writeAsciiLine("java.version=" + System.getProperty("java.version"));
        writeAsciiLine("file.encoding="
                + System.getProperty("file.encoding"));
        writeAsciiLine("native.encoding="
                + System.getProperty("native.encoding"));
        writeAsciiLine("defaultCharset=" + defaultCharset.name());
        writeAsciiLine("stdoutCharset=" + System.out.charset().name());

        writeAsciiLine("default.decode.utf8.codePoints="
                + codePoints(decodedWithDefault));
        writeAsciiLine("explicit.decode.utf8.codePoints="
                + codePoints(decodedWithUtf8));
        writeAsciiLine("default.decode.matches.explicit="
                + decodedWithDefault.equals(decodedWithUtf8));

        writeAsciiLine("default.encode.cafe.hex="
                + hex(encodedWithDefault));
        writeAsciiLine("explicit.encode.cafe.utf8.hex="
                + hex(encodedWithUtf8));
        writeAsciiLine("default.encode.matches.utf8="
                + Arrays.equals(encodedWithDefault, encodedWithUtf8));
    }

    private static String codePoints(String text) {
        StringBuilder result = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
        });
        return result.toString();
    }

    private static String hex(byte[] bytes) {
        return HexFormat.ofDelimiter(" ").withUpperCase().formatHex(bytes);
    }

    private static void writeAsciiLine(String value) throws IOException {
        System.out.write(value.getBytes(StandardCharsets.US_ASCII));
        System.out.write('\n');
        System.out.flush();
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 CharsetForkLab.java
java CharsetForkLab
```

Example run on Windows PowerShell:

```powershell
javac -encoding UTF-8 CharsetForkLab.java
java CharsetForkLab
```

This example runs from the classpath. If your project uses Java modules, replace the `-cp`/class-name pair with `--module-path` and `-m module/name` accordingly; the rule of passing JVM options before the entry point still holds.

## 5. Reading the Output of Each Process

Each report block starts with a label printed by the parent process:

| Label | Child JVM configuration | Purpose |
| --- | --- | --- |
| `JDK_DEFAULT` | No `-Dfile.encoding` passed | Verifies the JDK 18+ default in the runtime environment. |
| `EXPLICIT_UTF8` | `-Dfile.encoding=UTF-8` | Verifies explicit UTF-8 configuration at startup. |
| `COMPAT` | `-Dfile.encoding=COMPAT` | Verifies default charset compatibility with the native charset. |

Inside each report:

- `file.encoding` shows the configuration value received by the child JVM at startup.
- `native.encoding` shows the native charset detected by the JDK.
- `defaultCharset` is the actual result of `Charset.defaultCharset()` inside the child process itself.
- `stdoutCharset` is the charset of the stdout `PrintStream`. It is printed separately because the console/stream charset is a separate boundary from the default charset used by APIs.
- `default.decode.utf8.codePoints` is the result of `new String(bytes)`, which depends on the default charset.
- `explicit.decode.utf8.codePoints` is the result of `new String(bytes, UTF_8)`, which always decodes the sample bytes as UTF-8.
- `default.encode.cafe.hex` shows the bytes produced by the no-arg `String.getBytes()`.
- `explicit.encode.cafe.utf8.hex` shows the bytes produced by `String.getBytes(UTF_8)`, always `63 61 66 C3 A9`.

If the native charset differs from UTF-8, `COMPAT` mode can produce different `default.decode` or `default.encode` results from the default mode. If the native charset is also UTF-8, both modes can yield identical results. Both outcomes are valid; rely on `native.encoding` and `defaultCharset` to interpret them.

### 5.1. Why Does the Report Use Code Points and Hex?

If the terminal renders `café` as mojibake or replacement characters, looking at the text line alone cannot tell whether the in-JVM string was wrong or the font/terminal misrendered it. Code point representations like `U+0063 U+0061 U+0066 U+00E9` and hex bytes like `63 61 66 C3 A9` contain purely ASCII characters.

The child process emits its report via `System.out.write()` using US-ASCII bytes. The parent forwards the received bytes verbatim rather than decoding with the parent's default charset. This keeps charset configuration comparisons free from conversion noise in the reporting channel.

## 6. What the Test Proves — and What It Does Not Prove

| Result | Valid conclusion |
| --- | --- |
| `defaultCharset=UTF-8` in `JDK_DEFAULT` | Child JVM uses UTF-8 by default per JEP 400. |
| `defaultCharset` in `COMPAT` equals `native.encoding` | Child JVM used compatibility mode matching the native charset. |
| `explicit.decode.utf8.codePoints` identical across all three processes | Explicit UTF-8 APIs preserve decoding behavior regardless of default charset. |
| `explicit.encode.cafe.utf8.hex` identical across all three processes | `getBytes(UTF_8)` produces identical UTF-8 bytes. |
| `default.encode.cafe.hex` differs across processes | Default-charset APIs are affected by startup configuration. |
| `COMPAT` output matches `JDK_DEFAULT` | Native charset may be UTF-8; it does not mean `COMPAT` was ignored. |

This test does not prove that every API uses `Charset.defaultCharset()`. Some APIs have a fixed charset in their contract; for example, `Files.readString(path)` and `Files.writeString(path, text)` use UTF-8 per their specification. Other APIs have console-specific charsets. Always check the documentation of the specific overload.

Nor does the test prove that an existing file is UTF-8. A file's charset must be determined from its format or producer. When data is specified as UTF-8, pass `StandardCharsets.UTF_8` explicitly instead of counting on the default mode.

## 7. Avoiding Skewed Results When Launching Child Processes

### 7.1. Pass Each Argument Separately in ProcessBuilder

Use an argument list as shown in the example. Do not concatenate the entire command into a single shell string and handle spaces/escaping yourself. `ProcessBuilder` passes each element as a separate argument, preserving Java paths or classpaths containing spaces.

### 7.2. Place JVM Options Before the Main Class

Correct command:

```bash
java -Dfile.encoding=COMPAT -cp . CharsetForkLab --probe
```

If `-Dfile.encoding=COMPAT` is placed after `CharsetForkLab`, it becomes an argument to `main(String[] args)` rather than a JVM startup option.

### 7.3. Use the Right Java Executable

The example locates the executable from the parent JVM's `java.home` so child processes run on the same JDK build. If the goal is comparing across JDK versions, pass each JDK's executable path explicitly and print `java.version` in each process.

### 7.4. Do Not Assume System Properties Are Inherited

Child processes do not inherit the parent's `System.setProperty` values. Options must appear on the command line or be configured via JVM environment variables. Removing `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` isolates the three configurations under test; if your build environment requires those variables for agents or monitoring tools, evaluate the impact before stripping them.

### 7.5. Check Exit Codes and Drain Output Completely

Read stdout/stderr until EOF before concluding that the process finished; for example, merge stderr into stdout and read all report bytes. Then inspect `waitFor()` and the exit code. A child process that failed during startup does not count as a successful charset test.

## 8. Variant: Launching Multiple JVMs from a Test Suite

In CI or integration tests, you can extract the probe program into its own class and have the test runner launch each JVM with distinct arguments. Crucially, each configuration must have a genuine **process boundary**:

```text
Test case: default
    -> New JVM, no file.encoding override

Test case: explicit UTF-8
    -> New JVM, -Dfile.encoding=UTF-8

Test case: compatibility
    -> New JVM, -Dfile.encoding=COMPAT
```

Do not have a single test method call `System.setProperty` repeatedly and treat each call as a fresh startup. That merely mutates a system property without reproducing JVM charset initialization.

When testing explicit-charset APIs, running the same test across multiple processes proves contract stability. When testing default-charset APIs, record the active configuration and base assertions on each process's `Charset.defaultCharset()`, rather than hard-coding that `COMPAT` must differ from UTF-8 on every machine.

## 9. Exercises and Completion Criteria

1. Compile `CharsetForkLab` and run the parent program. Confirm all three blocks: `JDK_DEFAULT`, `EXPLICIT_UTF8`, and `COMPAT`.
2. Record `file.encoding`, `native.encoding`, `defaultCharset`, and `stdoutCharset` for each child JVM.
3. Compare `default.decode.utf8.codePoints` with `explicit.decode.utf8.codePoints`; explain the difference if the native charset is not UTF-8.
4. Compare `default.encode.cafe.hex` and `explicit.encode.cafe.utf8.hex`; identify which API depends on the default charset.
5. Run the parent program from a JVM already launched with `-Dfile.encoding=COMPAT`. Confirm that the `JDK_DEFAULT` child JVM still uses its own default startup configuration because parent system properties do not propagate automatically to children.
6. Run in both a native UTF-8 environment and a non-UTF-8 native environment if available. Explain why `COMPAT` results may match or differ from default.
7. Try omitting the removal of `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` in the child environment copy and observe how injected options can affect measurements.

**Completion criteria:** you can spawn multiple independent JVMs from a parent program; pass `-Dfile.encoding` properly at startup; read `file.encoding`, `native.encoding`, and `Charset.defaultCharset()` per process; prove that explicit-charset APIs do not change with default settings; and explain why `COMPAT` depends on the native environment. This verification approach continues to apply on modern JDKs under JEP 400.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default UTF-8, `COMPAT`, and `native.encoding` since Java 18.
- [Java SE ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): spawning processes, passing arguments, and configuring the environment.
- [Java SE Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): reading streams, waiting for processes, and checking exit codes.
- [Java SE Charset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): `defaultCharset()` and runtime default charsets.
- [Java SE PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): `charset()` and output stream encoding.
