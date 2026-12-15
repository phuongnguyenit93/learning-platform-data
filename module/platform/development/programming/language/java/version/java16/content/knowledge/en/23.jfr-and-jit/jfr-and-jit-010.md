# Using CompileCommand=help on the Target JVM to Verify JIT Configuration

HotSpot provides **-XX:CompileCommand=help** to list syntax, compiler commands, and JIT options that can be applied on a per-method basis. This is a useful starting point when checking a CompileCommand configuration, especially since JDK 16 when option names and value types became strictly validated.

However, two tasks must be distinguished: looking up what a JVM build supports, and inspecting the configuration loaded into a running process. **CompileCommand=help** runs when launching a new JVM; it does not attach to a target process. To inspect a real process, combine **jcmd VM.command_line**, any CompileCommand file if present, startup messages, and compilation data. This lesson walks through that workflow to avoid confusing valid syntax, loaded configuration, and actual JIT behavior.

## 1. What Does CompileCommand=help Verify?

CompileCommand is a HotSpot JVM-specific mechanism for applying compiler directives to methods matching a method pattern. Commonly used commands include:

| Command | Purpose |
| --- | --- |
| **exclude** | Exclude methods matching the pattern from JIT compilation |
| **compileonly** | Allow compilation only for specified methods |
| **inline** | Request attempting to inline the method |
| **dontinline** | Prevent inlining the method |
| **print** | Print assembly code after the method is compiled, if a suitable disassembler is available |
| **log** | Restrict compilation logging by method |
| **break** | Pause at the start of compiling a method during JVM debugging |
| **option** | Legacy compatibility syntax to assign a compiler option to a method pattern |
| **help** | Print CompileCommand usage and the list of options |
| **quiet** | Suppress echoing of read CompileCommands |

Starting in JDK 16, per-method compiler options became regular commands with the syntax:

~~~text
-XX:CompileCommand=<option-name>,<method-pattern>,<value>
~~~

The JVM validates the option name, automatically infers the data type, and reports errors when the name does not exist or the value is invalid. The legacy syntax with the **option** command remains supported for compatibility; name, type, and value in the legacy syntax are also checked for consistency.

**CompileCommand=help** helps answer:

- Which commands does this JVM support?
- Which compiler options can be used per method?
- How should method patterns and values be written?
- Which value type is needed for an option?

This command does not directly answer:

- Which CompileCommands was a production process launched with?
- What contents were read from an external command file?
- Does a method pattern actually match a loaded method?
- Has a method been JIT-compiled or inlined?

To answer the latter questions, inspect the running process and compilation logs.

## 2. Running help with the Application's Exact JDK

Run the command:

~~~bash
java -XX:CompileCommand=help -version
~~~

This invokes the Java launcher to start a new JVM using the **java** executable on PATH. The JVM prints CompileCommand help; depending on the runtime, version output may also appear due to **-version**.

To be certain you are querying the right runtime, check first:

~~~bash
java -version
where java
~~~

On Linux or macOS:

~~~bash
java -version
which java
~~~

If the application runs with a specific JDK, invoke that JDK's executable directly rather than relying on PATH.

PowerShell:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" -XX:CompileCommand=help -version
~~~

Linux or macOS:

~~~bash
"$JAVA_HOME/bin/java" -XX:CompileCommand=help -version
~~~

Compare the displayed version with the target JVM's version. Sharing a command name does not guarantee every HotSpot build or distribution has the exact same option list. A compiler option can be added, changed, or removed between versions.

## 3. Reading the Output of CompileCommand=help

The help output can be fairly long. Look for these information groups:

1. General CompileCommand syntax.
2. Commands such as **exclude**, **inline**, **dontinline**, **compileonly**, and **print**.
3. Per-method option syntax.
4. Options and value types recognized by the current JVM.
5. Notes on method patterns, wildcards, and method signatures.

Option names in the list are the exact names to use. Do not guess names based on other JVM flags; compiler options tied to CompileCommand can differ from global VM flags.

For example, a boolean option written in the new syntax:

~~~bash
java -XX:CompileCommand=BlockLayoutByFrequency,java/lang/StringBuffer.append,true -version
~~~

Where:

- **BlockLayoutByFrequency** is the compiler option name.
- **java/lang/StringBuffer.append** is the method pattern.
- **true** is the boolean value.

This example illustrates syntax introduced in the JDK 16 Release Notes. A specific option may no longer exist in another JDK; verify the help list on the exact runtime you will use.

### Checking a specific option name

When validating an intended configuration, compare the name and value type against the help output. If an option is not listed, do not assume the JVM still supports it.

For a test configuration, you can launch a short-lived JVM using the exact runtime and pass the option to test:

~~~bash
java -XX:CompileCommand=<option-name>,com/example/OrderService.calculate,<value> -version
~~~

Replace placeholders with the actual option and value from help. If the option name does not exist or the value has the wrong type, the JVM will report the corresponding error.

This test command verifies the new JVM's parser. It does not prove the method pattern matches a real class, nor does it prove the method was compiled in the workload.

## 4. Do Not Confuse CompileCommand=help with jcmd help

Both commands contain the word **help**, yet they serve two different mechanisms:

| Command | Target queried | Content returned |
| --- | --- | --- |
| **java -XX:CompileCommand=help -version** | New JVM launched by the current executable | CompileCommand syntax and list of JIT commands/options |
| **jcmd <pid> help** | Running JVM with the specified PID | List of diagnostic commands supported by the process |
| **jcmd <pid> help Compiler.codelist** | Running JVM with the specified PID | Syntax and description of the Compiler.codelist diagnostic command |

There is no **jcmd <pid> CompileCommand=help** command. CompileCommand is a HotSpot startup option, not a diagnostic command callable directly via jcmd.

This is critical when inspecting production: running help on a new JVM cannot prove the configuration of an already-launched process.

## 5. Identifying the Right Target JVM with jcmd

First, list the JVMs visible to the tool:

~~~bash
jcmd -l
~~~

Illustrative output:

~~~text
18420 com.example.OrderApplication
20116 org.apache.catalina.startup.Bootstrap
~~~

Select the PID of the application to inspect. Then verify the version:

~~~bash
jcmd 18420 VM.version
~~~

View the command line used to launch the process:

~~~bash
jcmd 18420 VM.command_line
~~~

**VM.command_line** prints the command line used to start that exact JVM. Look for relevant parts:

- **-XX:CompileCommand=...**
- **-XX:CompileCommandFile=...**
- **-XX:CompileCommand=quiet**
- Other JVM options that may affect JIT.

You can check current VM flags:

~~~bash
jcmd 18420 VM.flags -all
~~~

Note that **VM.flags** primarily lists VM flags and their current values. CompileCommand is a set of per-method directives; do not expect every CompileCommand entry to appear as a VM flag in this output.

## 6. Checking CompileCommandFile and .hotspot_compiler

CompileCommand can be passed directly on the command line or read from a file.

The option:

~~~text
-XX:CompileCommandFile=<path>
~~~

specifies a file containing commands for the JIT. If no explicit file is specified, HotSpot may read **.hotspot_compiler** by default.

According to the processing order described in Java documentation:

1. The JVM reads CompileCommands passed on the command line.
2. Then the JIT compiler reads commands from **.hotspot_compiler** or the file specified by **CompileCommandFile**.

Therefore, when **VM.command_line** contains **CompileCommandFile**, open that exact file and inspect every line. If there is no file option, check the working directory of the process to determine whether a **.hotspot_compiler** file exists.

Example command file:

~~~text
exclude com/example/OrderService calculate
dontinline com/example/OrderMapper map
print com/example/PriceEngine compute
~~~

Each line represents a command with its class and method pattern. Inspect the actual file read by the process, not merely a file with the same name in the current project directory.

### Watch out for options injected at startup

In some environments, the JVM receives additional options via environment variables or launch scripts, such as **JDK_JAVA_OPTIONS** and **JAVA_TOOL_OPTIONS**. Inspect the service or container environment where the JVM was launched if the command line does not explain the observed configuration.

Do not inspect only your current terminal: a user shell's environment variables can differ from those of a Windows Service, systemd service, container, or process launched by a process manager.

## 7. Understanding CompileCommand Echo Messages at JVM Startup

HotSpot typically prints the CompileCommands it reads. For example, a line may look like:

~~~text
CompilerOracle: exclude com/example/OrderService.calculate
~~~

This message is evidence that the JVM read the command and method pattern. However, it does not prove the method was loaded, invoked enough times, or that a compilation occurred.

If the configuration includes:

~~~bash
-XX:CompileCommand=quiet
~~~

HotSpot will not print the read commands. Consequently, the absence of echo lines does not mean there are no CompileCommands. Check **VM.command_line**, command files, and the startup environment.

The message prefix may vary across JVM versions. Inspect the command content and method pattern rather than relying strictly on the prefix name.

## 8. Checking Actual Compilation Behavior

After verifying startup configuration, verify what the JVM actually does with the method.

### Viewing the list of compiled methods

Use the diagnostic command:

~~~bash
jcmd 18420 Compiler.codelist
~~~

**Compiler.codelist** lists compiled methods currently residing in the code cache at query time. It is useful for checking whether a method appears in the compilation list.

You can inspect the compilation queue:

~~~bash
jcmd 18420 Compiler.queue
~~~

The queue reflects only methods waiting to be compiled; it is not a list of all loaded CompileCommands.

Diagnostic commands can vary across JVM versions. Before using them, check on the target process itself:

~~~bash
jcmd 18420 help
jcmd 18420 help Compiler.codelist
jcmd 18420 help Compiler.queue
~~~

### Recording a compilation log when detailed checks are needed

For a controlled investigation run, you can enable:

~~~bash
java -XX:+PrintCompilation -jar app.jar
~~~

**PrintCompilation** prints information when methods are compiled. It helps correlate method names and compilation timing with the workload.

If a more detailed log file is needed:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=hotspot.xml -jar app.jar
~~~

Compilation logs can be used to analyze JIT-related decisions and events. This setting must be prepared at JVM startup; you cannot arbitrarily enable every diagnostic option on an already-running process.

Use logging in test environments or bounded profiling sessions, as data volume and overhead depend on the workload.

## 9. Distinguishing Compiler Directives from CompileCommand

HotSpot also has the **Compiler Control** mechanism using JSON directives files. This is a different mechanism from CompileCommand.

You can view active directives on a JVM with:

~~~bash
jcmd 18420 Compiler.directives_print
~~~

The output shows the directive stack. It is not a full listing of CompileCommands read from the command line or **.hotspot_compiler**.

| Mechanism | How configured | How inspected |
| --- | --- | --- |
| **CompileCommand** | **-XX:CompileCommand** or **CompileCommandFile** | **VM.command_line**, command file, startup echo, and compilation log |
| **Compiler Directives** | **-XX:CompilerDirectivesFile** or diagnostic command | **Compiler.directives_print** |

Do not use **Compiler.directives_print** as a substitute for **CompileCommand=help** or **VM.command_line**. Both mechanisms can affect the JIT, yet they are managed and inspected differently.

## 10. Workflow to Verify JIT Configuration on a Target JVM

You can follow this workflow when verifying a CompileCommand configuration:

1. Identify the exact JDK path used by the service.
2. Run **java -version** and **java -XX:CompileCommand=help -version** with that exact executable.
3. Cross-check command names, options, and value types against the help output.
4. Use **jcmd -l** or the PID from your process manager to locate the target JVM.
5. Run **jcmd <pid> VM.version** to confirm the process version.
6. Run **jcmd <pid> VM.command_line** to view startup options.
7. Check **CompileCommandFile**, **.hotspot_compiler**, and service environment variables if applicable.
8. Read CompileCommand echo messages if present; note that **quiet** suppresses them.
9. Use **Compiler.codelist**, **Compiler.queue**, **PrintCompilation**, or **LogCompilation** to check compilation behavior matching your question.
10. If the process uses Compiler Directives, inspect them separately with **Compiler.directives_print**.
11. Record the JDK, PID, command line, configuration files, and inspection timestamp for reproducibility.

## 11. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Help does not list desired option | Calling the wrong JDK or option is absent in that build | Use the service's exact executable and re-check version |
| **jcmd -l** does not show process | Different user, host, or PID namespace; JVM running in a separate container | Run jcmd on the same host/container with the right user |
| **VM.command_line** lacks CompileCommand | Configuration came from a file or environment variable; or command not passed at startup | Check CompileCommandFile, .hotspot_compiler, and service environment |
| No command echo seen | **quiet** was enabled or output was redirected | Inspect command line, configuration files, and startup logs |
| Method missing from Compiler.codelist | Not called hot enough, pattern mismatch, excluded from compilation, or code unloaded | Check workload, pattern, compilation logs, and query timing |
| Directives print lacks desired rule | Configuration uses CompileCommand instead of Compiler Directives, or directives file not loaded | Check the corresponding mechanism and file |
| Valid configuration but performance unchanged | Method not invoked, option had no effect per hypothesis, or benefit negligible | Re-measure with a representative workload and inspect compilation logs |

## 12. Notes When Inspecting in Production

- **jcmd** must run on the same machine as the target JVM and typically requires the same effective user/group that launched the JVM.
- In containers, a PID viewed from the host may differ from the PID inside the container; run tools in the right PID namespace when needed.
- **Compiler.codelist** has Medium impact per JDK 16 documentation; avoid polling it continuously on latency-sensitive applications.
- **PrintCompilation** and **LogCompilation** must be enabled before JVM launch; test in staging first.
- Help output only shows runtime capabilities; it does not verify active configuration in another process.
- CompileCommand is HotSpot-specific; other JVMs may not support it.
- Option names and compiler capabilities change across versions; do not copy JIT configs between JDKs without verifying.

## 13. Conclusion

**-XX:CompileCommand=help** is the way to look up commands and compiler options supported by a HotSpot build. Since JDK 16, option name validation and value type inference make misconfigurations easier to spot.

To verify a target JVM, use **jcmd VM.version** and **VM.command_line**, inspect **CompileCommandFile** or **.hotspot_compiler**, and cross-check startup messages and compilation logs. **Compiler.codelist** lets you inspect compiled methods; **Compiler.directives_print** applies only to Compiler Directives. Properly distinguishing these data sources verifies both configuration and JIT behavior without mistaking help output from a new JVM for the state of a production process.

## References

- [Consolidated JDK 16 Release Notes — Improved CompileCommand Flag](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [The java Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [The jcmd Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Commands for Working with Directive Files — Java SE 17](https://docs.oracle.com/en/java/javase/17/vm/commands-work-directive-files.html)
- [Notes on Debugging HotSpot's JIT Compilation](https://jornvernee.github.io/hotspot/jit/2023/08/18/debugging-jit.html)
