# CompileCommand Syntax with Option Name and Type Validation Since Java 16

**CompileCommand** is a HotSpot JVM-specific mechanism for applying JIT compiler directives to methods matching a method pattern. Starting in JDK 16, the syntax for passing compiler options was improved: option names are validated, value types are inferred automatically by the JVM, and clearer errors are reported when a name or value is invalid.

This change helps prevent mistyping an option name without realizing the command was silently ignored. The new syntax remains supported in modern JDKs; the old syntax is also retained for compatibility and now undergoes consistency checks. This lesson explains how to write commands, choose method patterns, read errors, and use CompileCommand in a controlled manner when analyzing JIT behavior.

## 1. What Is CompileCommand Used For?

The JIT compiler compiles methods executed frequently enough into machine code to speed up the application. **CompileCommand** lets operators instruct HotSpot to apply specific compiler behaviors to designated methods.

For example, you can instruct the JVM not to compile a method:

~~~bash
java -XX:CompileCommand=exclude,java/lang/String.indexOf -jar app.jar
~~~

This command tells HotSpot to exclude **java.lang.String.indexOf()** from JIT compilation. This is a syntax example to illustrate the mechanism, not a recommendation to exclude a standard library method from JIT in real applications.

Some common CompileCommands:

| Command | Meaning |
| --- | --- |
| **exclude** | Do not compile methods matching the pattern |
| **compileonly** | Compile only methods matching the pattern; other methods are excluded from compilation |
| **inline** | Request attempting to inline the method |
| **dontinline** | Prevent inlining the method |
| **print** | Print assembly code after the method is compiled, if supported by the environment |
| **log** | Restrict compilation logging by method |
| **break** | Set a breakpoint for JVM/compiler debugging |
| **help** | Print usage instructions and the option list |
| **quiet** | Suppress CompileCommand echo messages |

These commands affect how HotSpot compiles methods. They do not change Java logic and are not part of the Java language API. CompileCommand is also specific to HotSpot; do not assume other JVMs support the same syntax or behavior.

## 2. Problems with Option Syntax Before JDK 16

Before JDK 16, per-method compiler options were typically passed through the **option** subcommand in the form:

~~~text
-XX:CompileCommand=option,<method pattern>,<option name>,<value type>,<value>
~~~

Illustrative example enabling the boolean option **BlockLayoutByFrequency** for **StringBuffer.append()**:

~~~bash
java -XX:CompileCommand=option,java/lang/StringBuffer.append,BlockLayoutByFrequency,bool,true -version
~~~

The old syntax required users to supply both the option name and the value type. Before the JDK 16 change, option names in this group were not thoroughly validated. If a name was misspelled, the command could be ignored without making the cause obvious to the user.

Example of a misspelled name:

~~~bash
java -XX:CompileCommand=option,java/lang/StringBuffer.append,BlockLayoutByFrequence,bool,true -version
~~~

Here **BlockLayoutByFrequence** is misspelled. The issue is not the method pattern or the boolean type, but the compiler option name. JDK 16 improved validation to catch this kind of mistake.

## 3. New Syntax Since JDK 16

Starting in JDK 16, a compiler option can be written directly like a regular CompileCommand:

~~~text
-XX:CompileCommand=<option name>,<method pattern>,<value>
~~~

The option name is placed in the first position after the equals sign. The JVM looks up this name, determines the corresponding value type, and validates the passed value.

Example equivalent to the legacy command above:

~~~bash
java -XX:CompileCommand=BlockLayoutByFrequency,java/lang/StringBuffer.append,true -version
~~~

The command can be read in three parts:

1. **BlockLayoutByFrequency** is the compiler option name.
2. **java/lang/StringBuffer.append** is the method pattern to which the option applies.
3. **true** is the value; the JVM knows this option has a boolean type.

The key change is that users no longer need to write the **bool** part in the new syntax. The JVM infers the type from the option definition and validates the value against that type.

### Comparing the two forms

| Item | Old syntax | New syntax since JDK 16 |
| --- | --- | --- |
| Option name | Present | Present |
| Method pattern | Present | Present |
| Value type declaration | User must write it | Inferred automatically by JVM |
| Option name validation | Added | Present |
| Value type and value validation | Added for old syntax | Present |
| Recommendation for new configs | Use only for legacy config compatibility | Preferred |

The old syntax remains supported for compatibility. JDK 16 added consistency checks across option name, declared type, and value; therefore, do not assume all legacy configurations were removed.

## 4. How Does the JVM Validate Names and Value Types?

There are two major error categories this change helps catch.

### Nonexistent option name

Example:

~~~bash
java -XX:CompileCommand=BlockLayoutByFrequence,java/lang/StringBuffer.append,true -version
~~~

If the option name does not exist in the running JVM, HotSpot emits an error message stating the command or option is unrecognized. Users can correct the name based on the option list provided by the JVM.

### Type mismatch for value

Suppose **BlockLayoutByFrequency** is a boolean option. Passing a non-boolean string:

~~~bash
java -XX:CompileCommand=BlockLayoutByFrequency,java/lang/StringBuffer.append,enabled -version
~~~

The JVM can detect that the value does not match the option's defined type and emit an error message. This helps distinguish option name errors from value type or format errors.

### Case-insensitive command names

According to the JDK 16 release notes, command names are handled case-insensitively. However, you should maintain the exact casing listed by the JVM so configurations remain readable and maintainable.

For instance, do not rely on arbitrary casing instead of looking up the option name. Obtain the name from **CompileCommand=help** on the exact runtime in use.

## 5. Listing Valid Options with CompileCommand=help

There is no need to guess option names or data types. JDK 16 added a way to list available options:

~~~bash
java -XX:CompileCommand=help -version
~~~

The help output shows the commands and options recognized by the current JVM. When verifying an option, check:

- Exact option name.
- Whether the option exists in the running JVM build.
- Value type required by the option.
- Whether the option depends on a specific compiler.
- Command syntax supported by the runtime.

The list may vary across JDK versions, builds, and HotSpot configurations. An option present in one JDK does not necessarily exist or have the same effect in another. Therefore, **CompileCommand=help** on the deployment runtime is the primary reference to check.

## 6. Method Patterns Determine Which Methods Are Targeted

CompileCommand needs a method pattern to define its scope of impact. The common form is the fully qualified class name together with the method name.

Slash-separated form:

~~~bash
-XX:CompileCommand=exclude,java/lang/String.indexOf
~~~

The **Class::method** form is also supported:

~~~bash
-XX:CompileCommand=exclude,java.lang.String::indexOf
~~~

If no method signature is specified, the command may apply to all overloads with the same name in classes matching the pattern. When you need to restrict to a specific overload, you can supply the method descriptor in class-file format.

Example targeting only the overload taking a String and returning int:

~~~bash
java "-XX:CompileCommand=exclude,java/lang/String.indexOf,(Ljava/lang/String;)I" -version
~~~

In a shell, wrap the entire argument in double quotes because the descriptor contains a semicolon. Without quoting, the shell may interpret the semicolon as a command terminator.

Wildcards **\*** can be used in class patterns and method patterns:

~~~bash
-XX:CompileCommand=dontinline,*.parse
~~~

This example targets methods named **parse** in classes matching the pattern. Wildcards broaden the scope of impact; inspect the pattern carefully before applying it to a real application.

Commas and dots can also serve as separators in place of spaces in CompileCommand syntax. Even so, comma separation as in the examples above is usually easier to read and copy.

## 7. Common CompileCommand Examples

### Tracking compilation of a method

~~~bash
java -XX:CompileCommand=print,com/example/OrderService.calculate -jar app.jar
~~~

The **print** command requests printing assembly code after the method is compiled. Display capability depends on the platform, compiler, and corresponding disassembler library. This is an advanced diagnostic action, not a routine check for every application.

### Preventing inlining of a method

~~~bash
java -XX:CompileCommand=dontinline,com/example/OrderService.calculate -jar app.jar
~~~

This command prevents the JIT from inlining methods matching the pattern. It can be useful in an experiment with a specific hypothesis about inlining, though it may also degrade performance due to higher call overhead or altered optimization decisions.

### Restricting compilation to a group of methods

~~~bash
java -XX:CompileCommand=compileonly,com/example/OrderService.calculate -jar app.jar
~~~

**compileonly** has a wide impact: other methods may be excluded from compilation. Do not use this command as a general production setting. It is better suited for compiler testing or controlled diagnostics.

The examples above illustrate command syntax and effects. In real usage, verify that the command matches the intended method and measure behavior after applying it.

## 8. Verifying Whether the JVM Accepted the Command

HotSpot typically prints CompileCommand information to output when processing commands. For example, with the **exclude** command, you may see a line like:

~~~text
CompilerOracle: exclude java/lang/String.indexOf
~~~

This message confirms that the JVM read the command and method pattern. However, it does not prove that the method was compiled or that a specific performance change occurred. To check JIT behavior, additionally use compilation logs, JFR, or appropriate diagnostic tools.

You can use **quiet** to suppress printing of read commands:

~~~bash
java -XX:CompileCommand=quiet -XX:CompileCommand=exclude,java/lang/String.indexOf -version
~~~

Place **quiet** before the commands you want to suppress to control output cleanly. While validating configurations, keep the default messages enabled so you can see what the JVM received.

## 9. CompileCommand and Compiler Directives

CompileCommand is a concise way to pass directives via the command line or a command file. For more complex compiler configurations, HotSpot also provides **Compiler Control** and compiler directives files.

Compiler directives allow describing multiple attributes applied by method pattern in a JSON file. They are suitable when maintaining a structured set of compiler policies managed as a dedicated configuration. CompileCommand remains useful for simple commands, quick experiments, and compatibility with existing diagnostic workflows.

Do not convert every CompileCommand into directives unnecessarily. Choose the mechanism suited to the number of methods, configuration complexity, and how your operations team manages the JVM.

## 10. What CompileCommand Does Not Guarantee

Option name and type validation helps catch syntax mistakes, but does not guarantee a command will make the application faster.

Distinguish clearly:

- A **valid option name** does not mean the option applies to every compiler or every architecture.
- A **valid method pattern** does not guarantee the class and method are actually loaded or compiled in the workload.
- **Command acceptance** does not mean the JIT is forced to emit machine code with a particular optimization outcome.
- **Inline or exclude** can alter other optimization decisions, leading to results opposite to expectations.
- **CompileCommand is HotSpot-specific**, not a Java SE standard applicable to every JVM.

If the goal is to improve performance, start with JFR or a profiler to identify hot methods, build a representative benchmark, and test CompileCommand only when you have a clear hypothesis. Compare before and after under identical conditions while monitoring throughput, latency, CPU, and GC.

## 11. Safe Workflow for Using CompileCommand

1. Identify the method or compiler option to investigate from profiling data.
2. Run **-XX:CompileCommand=help** on the exact JDK to confirm the option name and type.
3. Write a sufficiently narrow method pattern, adding a descriptor if overloads must be distinguished.
4. Use the new syntax **option name, method pattern, value** for new configurations.
5. Run the application in a test environment and inspect parser messages.
6. Verify the method matched and compilation behavior changed as expected.
7. Re-measure with an equivalent workload; do not conclude from a single run.
8. Record the JDK version, command, workload, and results for reproducibility.
9. Keep the configuration only if measured benefits are consistent and do not regress other code paths.

## 12. Conclusion

JDK 16 improved CompileCommand by turning compiler options into explicitly named commands, validating option names, and automatically inferring value types. When a name does not exist or a value mismatches its type, the JVM can provide useful error messages instead of silently ignoring invalid configurations.

The new syntax takes the form **-XX:CompileCommand=<option name>,<method pattern>,<value>**. The older syntax with the **option** command remains supported and is also checked for consistency. Use **-XX:CompileCommand=help** to look up options for your exact runtime, write clearly scoped method patterns, and apply JIT directives only after profiling data and confirming measurements.

## References

- [Consolidated JDK 16 Release Notes — Improved CompileCommand Flag](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [The java Command — Java SE 16, Advanced JIT Compiler Options](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [The java Command — Java SE 26, CompileCommand](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java Virtual Machine Guide — Compiler Control and CompileCommand](https://docs.oracle.com/en/java/javase/16/vm/java-virtual-machine-guide.pdf)
