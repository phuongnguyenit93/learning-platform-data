# Shebang on Supported Operating Systems (Java 11+)

## 1. What Is a Shebang and How Does It Relate to Java 11?

A **shebang** is the first line starting with `#!` in a text-based executable file on operating systems that support this mechanism, common on Linux, macOS, and Unix-like systems. The OS reads that line to determine **which interpreter/program to run the file with** when a user directly invokes `./script-name`.

Starting in **Java 11**, JEP 330 (*Launch Single-File Source-Code Programs*) added support for integrating the Java launcher into this mechanism: a file containing Java source code can be executed like a script via its file path, such as `./greet`, **without calling `javac` beforehand**. This capability remains supported in modern Java.

Example of the first line of the file:

~~~text
#!/usr/bin/java --source 11
~~~

Where:

- `#!`: the shebang marker must sit at the **start of the very first line**.
- `/usr/bin/java`: an absolute path to a Java launcher **actually present on the machine**; this is just an example, not a universal path across all machines.
- `--source 11`: instructs Java to run in **source-file** mode at the Java 11 language/API level. The installed version must support this source level.

**Distinguishing the two roles:** the operating system uses the shebang to decide to invoke `java`; the Java launcher then reads the source code, skips the shebang line according to source-file mode rules, compiles in memory, and runs the program. A shebang **is not Java syntax**, nor does Java **become a Bash interpreter**.

## 2. Prerequisites to Run

To directly run `./greet` as in the example below, all of the following conditions must be met:

1. **An OS that supports shebang**, such as Linux/macOS/Unix-like; Windows normally lacks an equivalent `#!` mechanism when invoking `.\greet` from Command Prompt or PowerShell.
2. **JDK/Java launcher version 11 or later** with `--source` and the chosen source level still supported by that JDK version.
3. The first line genuinely starts with the two characters `#!`, pointing to an executable Java launcher. There must be no blank lines, BOM (byte order mark), or other characters before `#!`.
4. **The file name containing the shebang does not end in `.java`**. You can use a name without an extension like `greet`. This rule is critical because Java only ignores the shebang line when the file is launched as a script **without the `.java` extension**.
5. The file has execute permission on Unix-like systems via `chmod +x`, resides on a filesystem permitting execution, and is invoked by an explicit path, e.g., `./greet`.
6. The file is saved with a compatible text encoding; for scripts on Unix, use **UTF-8 without BOM and LF line endings** to avoid interpreter lookup errors.

You can check the available Java launcher with:

~~~bash
command -v java
java --version
~~~

If `command -v java` returns `/usr/bin/java`, the example below works as written. If it returns another path, replace `/usr/bin/java` on the shebang line with the **exact absolute path** to an executable launcher on your machine, and verify the Java version. On some machines, `java` is a symlink to a JDK directory, and the shebang only needs to point to a valid executable path.

## 3. Complete Example: Running the `greet` File as a Unix Command

Create **one file named literally `greet` (without a `.java` extension)** with the following content:

~~~java
#!/usr/bin/java --source 11
public class Greet {
    public static void main(String[] args) {
        String name = args.length == 0 ? "guest" : args[0];
        System.out.println("Hello, " + name + "!");
    }
}
~~~

Note when copying the example: `#!/usr/bin/java --source 11` must be the **very first line of the file**. The Markdown block uses `java` syntax highlighting for readability, but the `#!` line is valid **only in the shebang context of source-file mode**, not as normal Java code.

In a Linux/macOS terminal, from the directory containing the file:

~~~bash
chmod +x greet
./greet Minh
./greet
./greet "Ngoc Anh"
~~~

Corresponding expected output:

~~~text
Hello, Minh!
Hello, guest!
Hello, Ngoc Anh!
~~~

**Step-by-step explanation:**

1. `chmod +x greet` grants execute permission to the file.
2. When running `./greet Minh`, the operating system detects `#!` and invokes the Java launcher specified on the first line; `greet` is the input source file and `Minh` is the program argument.
3. `--source 11` directs the Java launcher into source-file mode even though the file name has no `.java` extension.
4. The Java launcher skips the shebang line, processes/compiles the Java source code in memory, and calls `public static void main(String[] args)` on the `Greet` class.
5. `args[0]` receives `Minh`, `"Ngoc Anh"`, or no element depending on the invocation. The ternary operator `args.length == 0 ? "guest" : args[0]` prevents out-of-bounds access when no argument is passed.

The **class name `Greet` does not have to match the script file name `greet`** in source-file mode. The file may omit an extension; what matters is that the selected launch class has a valid `main` method. For Java 11 code as shown, `public static void main(String[] args)` remains the clear, compatible choice.

This example **has been verified with `java --source 11` on a file without a `.java` extension**: the two cases with `Minh` and with no arguments print `Hello, Minh!` and `Hello, guest!` respectively. The `chmod` step and `./greet` invocation apply only on Unix-like OSes that support shebang.

## 4. Why Must You Specify `--source` and Omit `.java`?

When running a normal `Hello.java` file, the Java launcher automatically detects source-file mode from the extension:

~~~bash
java Hello.java
~~~

With a script named `greet`, there is no `.java` to trigger that mode. Hence `--source <N>` is required before the file name:

~~~bash
java --source 11 greet Minh
~~~

That command **invokes the Java launcher directly** for testing or diagnostics without requiring Unix to interpret the shebang. Java recognizes a file name not ending in `.java`, and if its first line starts with `#!`, it **skips that first line** during compilation.

Conversely, the following is **invalid**:

~~~text
File name: greet.java
Line 1:    #!/usr/bin/java --source 11
~~~

Because the file ends with `.java`, Java treats its content as ordinary Java source code. The `#!` line then causes a syntax error (such as `illegal character: '#'`). **Changing permissions with `chmod +x` alone will not fix this error.** To use a shebang, rename the file to `greet`; to use `greet.java`, remove the shebang line and run `java greet.java` with an appropriate class.

Comparison table:

| File | First Line | How to Run | Verdict |
| --- | --- | --- | --- |
| `greet` | `#!/usr/bin/java --source 11` | `chmod +x greet` then `./greet` | Valid on Unix-like OSes with Java at that path |
| `greet` | `#!/usr/bin/java --source 11` | `java --source 11 greet` | Valid when invoking launcher directly |
| `Greet.java` | `public class Greet { ... }` | `java Greet.java` | Valid: source-file mode, no shebang |
| `greet.java` | `#!/usr/bin/java --source 11` | `./greet.java` or `java greet.java` | Invalid: Java does not skip shebang in `.java` files |
| `greet` | Normal Java code, no shebang | `./greet` | Invalid: OS does not know to use Java; use `java --source 11 greet` |

The table above assumes valid Java code inside and a JDK supporting `--source 11`.

## 5. Understanding the Launch Flow: No Separate `javac` Step

~~~text
User: ./greet Minh
            |
            v
Unix-like OS reads #! line of file greet
            |
            v
Invokes Java launcher: /usr/bin/java --source 11 greet Minh
            |
            v
Java launcher reads file greet, skips shebang
            |
            v
Compiles source code into memory and loads class
            |
            v
Runs Greet.main(new String[] { "Minh" })
            |
            v
stdout: Hello, Minh!
~~~

The diagram illustrates the **logical flow** of launching; how the OS packages shebang arguments is platform-dependent, and the Java launcher processes the supported syntax. Do not conclude from the diagram that Bash or the kernel compiles Java itself.

This mechanism is especially handy for small scripts and internal utilities because you do not need to manually produce `.class` or `.jar` files. **No `Greet.class` file is created on disk solely by running in source-file mode**; the launcher compiles and loads the source at runtime. On subsequent runs, the source still has to be processed; this is not an optimal packaging mechanism for large applications.

If compilation fails, execution of `main` never starts, messages are printed to stderr, and the launcher returns a non-zero exit code. If an error occurs inside `main`, that is a normal Java runtime error, not a shebang failure itself.

## 6. Choosing the Right Java When Installation Paths Differ

**Simple, predictable approach:** use the absolute path to the Java launcher in the shebang. The path below is purely illustrative and must be replaced with your actual installation path:

~~~text
#!/opt/jdk-21/bin/java --source 11
~~~

Here JDK 21 can run Java 11-compatible source code as long as that source level is supported. Before deploying, verify `/opt/jdk-21/bin/java` exists and is executable.

On some Unix systems whose `env` command supports the `-S` argument-splitting option, you can also use:

~~~text
#!/usr/bin/env -S java --source 11
~~~

This looks up `java` via the `PATH` environment variable instead of hardcoding a JDK path. **Use this only when the OS's `/usr/bin/env` genuinely supports `-S`**, and when `PATH` in the launch environment selects the intended Java version. Some systems or `env` implementations lack this option.

Do not casually replace it with:

~~~text
#!/usr/bin/env java --source 11
~~~

The OS may pass the entire string `java --source 11` as **one single argument** to `env`, causing `env` to fail to find the command. Shebang syntax does not split arguments identically to a shell; use an absolute Java path or `env -S` once support is confirmed.

**Practical rule:** When documentation, scripts, and target machines share a controlled environment, a shebang with an absolute Java path is usually easiest to test and debug. When a script must run across diverse machines, clearly document requirements for `env -S`, `PATH`, and JDK version instead of assuming all Unix systems behave alike.

## 7. Passing Arguments and Using in Tasks

Arguments placed **after the script file name** enter the `String[] args` array of `main`.

~~~bash
./greet Minh
./greet "Ngoc Anh"
./greet
~~~

Double quotes in the second command tell the shell to pass `Ngoc Anh` as **a single argument** (including the space); the quotes do not become part of the data inside `args[0]`. With no arguments, `args.length == 0`.

When invoking the Java launcher directly, the same rule holds:

~~~bash
java --source 11 greet Minh
~~~

`--source 11` is a **Java launcher option**. `greet` is the **source file name**. `Minh` is the **argument sent to the program**. Placing `Minh` before `greet`, or `--source` after the script name, will not match the intended positions.

Use this pattern for small scripts like reading parameters, checking data, printing summaries, or automating simple tasks. If you need multi-component programs, repeatable builds, automated testing/packaging, and distribution, use a proper project/build-tool structure. Within the scope of this lesson, only **one source file as the entry point** is needed; newer JDKs extended some source-launch capabilities without altering the core Java 11 shebang mechanism.

## 8. Common Errors and Fixes

| Typical Symptom/Error | Possible Cause | Resolution |
| --- | --- | --- |
| `Permission denied` on `./greet` | Execute permission not set or filesystem forbids execution | `chmod +x greet`; check permissions and mount options |
| `No such file or directory` / `bad interpreter` | Java path in shebang does not exist or is not executable | Run `command -v java`; update `#!` line with the real path |
| `bad interpreter ... ^M` | File uses CRLF line endings where LF is required | Convert line endings to LF and save |
| `illegal character: '#'` | Shebang line fed to compiler as Java code, usually due to `.java` suffix | Drop `.java` from the shebang file; or remove the shebang if keeping `.java` |
| `env: ... No such file or directory` | `env` did not split `java --source ...` or `PATH` is wrong | Use an absolute path or `env -S` where supported |
| `Unrecognized option` / `invalid source release` | Running JDK does not support the specified option/source level | Check `java --version` and `java --help`; pick a supported JDK/source level |
| Java reports missing/invalid `main` method | Entry class lacks a valid entry point for the chosen Java level | For Java 11, define `public static void main(String[] args)` in the launch class |
| `No such file` when typing `greet` | Current directory is not on `PATH` | Invoke `./greet` or a path to the script |
| Script works via `java --source 11 greet` but fails via `./greet` | Java part is valid; issue is shebang, permissions, or OS | Check exact first line, interpreter path, LF line endings, and execute bit |

Different operating systems may show different messages for the same root cause. Use this pair of commands to separate **OS-layer** failures from **Java-launcher-layer** failures:

~~~bash
java --source 11 greet Minh
./greet Minh
~~~

If the first succeeds and the second fails, prioritize checking `#!`, absolute path, execute permissions, LF line endings, and OS shebang support.

### Things to Avoid

- **Do not put the shebang on line 2** or precede it with a BOM or whitespace. The OS may fail to recognize the script.
- **Do not put Bash commands in the Java source body**. Aside from the specially handled `#!` line, the rest must be valid Java code.
- **Do not name a shebang file `.java`** expecting Java to skip the `#!` line automatically.
- **Do not confuse `--source 11` with "using JDK 11 itself"**. It chooses the language/API level supported by the active JDK; the path to `java` determines which launcher/runtime runs.
- **Do not assume every future JDK will support `--source 11` forever**. Supported legacy source levels may change across JDK releases; verify the tools on your machine.
- **Do not assume Windows natively runs `./greet` via shebang**. On Windows, the primary workflow is calling the Java launcher explicitly when using source-file mode.

## 9. When to Use It and Final Checklist

Java shebang scripts fit well when turning a short Java program into a familiar command-line tool on Unix-like systems, especially when the team already uses Java and machines have a JDK installed. To keep things maintainable, always document the Java version, launcher path, or `env -S` policy.

**Pre-run checklist:**

1. Script file is named `greet`, **not** `greet.java`.
2. First two bytes are `#!`, with no BOM; first line specifies the Java launcher and `--source N`.
3. The actual JDK supports the chosen source version `N`.
4. File contains valid Java source with an appropriate entry point (Java 11: `public static void main(String[] args)`).
5. On Unix-like OSes: execute bit enabled, LF line endings, valid launcher path.
6. Run via `./greet`, pass arguments after it, verify stdout and exit code.
7. On failure, test `java --source 11 greet` to isolate Java errors from shebang errors.

**Key takeaway:** Java 11 does not turn Java into a shell language. The shebang lets **the OS pick the Java launcher**; `--source` lets **Java run a source file as a script**. Together, they give the experience of running `./script-name` on supported OSes and remain practical on modern JDKs.

## References

- [JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330): specification of the feature introduced in Java 11, including shebang and source-file mode.
- [OpenJDK/Dev.java — Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/): current guide and example of running a source file as a shebang script.
- [Oracle Java Command Reference, Java SE 25 — Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs): source-file mode, `--source`, launch class selection, and argument passing.
- [JetBrains IntelliJ IDEA — Run shebang scripts](https://www.jetbrains.com/help/idea/shebang-scripts.html): shebang layout, file requirements, and execute permissions on Linux/macOS.

This lesson uses only currently supported principles: Java 11+ source-file mode, OS shebang support where applicable, argument passing, and practical troubleshooting.