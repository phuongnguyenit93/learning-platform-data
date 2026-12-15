# Compiler Control and Method-Level Compilation Directives

Compiler Control is a HotSpot mechanism that allows applying JIT options on a per-method basis. Instead of changing a global flag that affects the entire application, you can write directives instructing the compiler to handle a specific group of methods in a particular way: exclude methods from compilation, adjust inlining, restrict compilation logging, or enable diagnostic information.

This feature was introduced in JDK 9 via JEP 165 and remains available in current HotSpot releases. Compiler Control is useful when investigating JIT behavior, creating repeatable compiler tests, and trying a scoped workaround for a problematic method. It is a HotSpot-specific mechanism, not a standard Java API that every JVM must implement.

## 1. Why control compilation per method?

HotSpot monitors program activity and decides when to compile methods. With tiered compilation, code may pass through the interpreter and the C1/C2 compilation tiers before reaching an appropriate level of optimization. This decision is based on JVM profiles and heuristics.

Normally, you should let the JVM optimize automatically. However, when diagnosing a method or testing a hypothesis, changing global flags can affect many unrelated methods. Compiler Control allows scoping:

- Excluding a single method from JIT to compare interpreter behavior against compiled code.
- Preventing or attempting inlining of a method in a specific context.
- Enabling compilation logs or inlining info only for the method under investigation.
- Testing compiler options separately for C1 or C2.
- Adding or removing directives while the JVM is running using diagnostic commands.

Directives affect HotSpot's compilation decisions. They do not change Java logic, business results, or method contracts. If `Exclude: true` is set, the method still executes, but HotSpot does not compile that method under the corresponding directive and may execute it via the interpreter.

## 2. Compiler Control, C1, and C2

HotSpot can use multiple compilation tiers. In the default tiered compilation mode, C1 generally produces code faster with varying levels of profiling; C2 performs deeper optimizations once a method becomes sufficiently hot. Exact details of which tiers are used also depend on runtime configuration and platform.

A directive can have three option sections:

| Section | Scope |
|---|---|
| `c1` | Applies only to the C1 compiler |
| `c2` | Applies only to the C2 compiler |
| Common block | Common options, placed directly inside the directive outside `c1` and `c2` |

Example:

```json
{
  "match": "com/example/Service.process",
  "c1": {
    "Exclude": true
  },
  "c2": {
    "PrintInlining": true
  },
  "Log": true
}
```

In this example, methods matching the pattern are excluded from C1, C2 enables inlining information, and `Log` is a common option. Options must be supported by the respective compiler; a C2-only option must be placed inside the `c2` block.

Not every JVM build provides all diagnostic options. Some options require diagnostic flags or debug builds. Always check the documentation for the exact runtime being used.

## 3. Creating a directive file

Compiler directives are stored in a file with a JSON-like structure. A file can contain multiple directive blocks in an array. Each block has `match` to select methods and options controlling compilation.

Example file `compiler-directives.json`:

```json
[
  {
    "match": "com/example/Service.process",
    "c2": {
      "Exclude": true
    }
  },
  {
    "match": "com/example/Parser.*",
    "c1": {
      "PrintInlining": true
    },
    "c2": {
      "PrintInlining": true
    }
  }
]
```

Key points to remember:

- `match` accepts one or more method patterns.
- A directive block can contain C1, C2, and common options.
- Multiple blocks can exist in the same file.
- Block order matters: matching directives nearer the top of the file have higher priority.
- The directive file is validated upon loading. If syntax or directives are invalid, the JVM may report an error and fail to start the application.

HotSpot accepts minor extensions beyond strict JSON, such as unquoted property names and trailing commas. In projects, use standard JSON with quoted property names and strings so files can be easily validated with standard JSON tools.

## 4. Method patterns: selecting the right method

Method patterns determine which code receives the directive. Common syntax:

```text
package/class.method(parameter_list)
```

Examples:

| Pattern | Match scope |
|---|---|
| `java/lang/String.indexOf()` | The `indexOf` method of `java.lang.String` |
| `Main.hotMethod` | The `hotMethod` method of class `Main` |
| `com/example/Service.*` | Methods in class `Service` |
| `com/example/*.*` | Classes/methods matching that package pattern |
| `*.*` | All methods |

The `*` character is a wildcard. The broader the pattern, the more methods may be affected; therefore, prefer specific patterns.

If the parameter signature is omitted, the pattern may match multiple overloads with the same name. When you need to distinguish overloads, specify the signature in JVM method descriptor format. For example, method `long calculate(int)` has descriptor `(I)J`; the full pattern can be written `Main.calculate(I)J`.

Do not confuse method patterns with regular expressions. The `*` wildcard is interpreted according to HotSpot's method matching rules, not general regex syntax.

## 5. Common options

Directive options may vary across compilers and JVM versions. Common options include:

| Option | Effect |
|---|---|
| `Enable` | Enables/disables matching and applying the directive |
| `Exclude` | Excludes the method from compilation |
| `Log` | Restricts compilation logging to the method when corresponding logging is enabled |
| `PrintInlining` | Prints information on which methods were or were not inlined |
| `PrintCompilation` | Prints method compilation events |
| `PrintNMethods` | Prints information about generated nmethods |
| `PrintAssembly` | Prints assembly after compilation if the environment has an appropriate disassembler |
| `BackgroundCompilation` | Chooses background or foreground compilation |
| `DisableIntrinsic` | Disables specified intrinsics for matching methods |
| `inline` | Specifies method patterns to attempt to inline or prevent from inlining |

Some options such as `MaxNodeLimit`, `Vectorize`, or `BlockLayoutByFrequency` have compiler-specific scopes. Do not copy an option from an old article and assume it remains valid on every JDK. Check the JVM Guide and the option list of the current runtime before using.

### Controlling inlining

Inlining replaces a method call with the method body at the call site when the compiler decides it is beneficial. In a directive, `inline` takes method patterns with prefixes:

- `+` requests attempting to inline methods matching the pattern.
- `-` requests not inlining methods matching the pattern.

Example:

```json
{
  "match": "com/example/Service.process",
  "c2": {
    "inline": [
      "-com/example/Service.normalize"
    ]
  }
}
```

This is a directive to the compiler within the context of method `Service.process`. Requesting inlining does not guarantee the compiler will always perform it; IR size limits, method characteristics, and optimization constraints can still prevent it.

## 6. Loading directives at JVM startup

The `-XX:CompilerDirectivesFile` option loads a directive file onto the stack when the JVM starts. This is a diagnostic option, so diagnostic options must be unlocked first:

```bash
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:CompilerDirectivesFile=compiler-directives.json \
  -cp out Main
```

To print the directive stack at startup:

```bash
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:+CompilerDirectivesPrint \
  -XX:CompilerDirectivesFile=compiler-directives.json \
  -cp out Main
```

Specify a single directive file on the command line; that file may contain multiple blocks. If the file has syntax errors or invalid directives, the JVM reports an error during startup. Because these are HotSpot options, other JVMs may not recognize these flags.

## 7. Managing directives while the JVM is running

HotSpot supports adding, removing, and viewing directives in a running process using `jcmd`. First find the PID:

```bash
jcmd
```

Then you can use the diagnostic commands:

```bash
jcmd <pid> Compiler.directives_print
jcmd <pid> Compiler.directives_add compiler-directives.json
jcmd <pid> Compiler.directives_remove
jcmd <pid> Compiler.directives_clear
```

| Command | Effect |
|---|---|
| `Compiler.directives_print` | Prints the current directive stack |
| `Compiler.directives_add file` | Adds directives from the file onto the stack |
| `Compiler.directives_remove` | Removes the single directive at the top of the stack |
| `Compiler.directives_clear` | Clears directives added via this mechanism from the stack |

`directives_remove` removes one directive from the top, not an entire file. `directives_clear` removes directives added via this mechanism; the JVM's default directive remains. If the file contains errors, the add command reports an error and does not add a partial configuration.

Modifying the stack changes policy for subsequent compilation decisions. Do not assume that a new directive automatically patches machine code currently being executed by threads. When testing runtime changes, monitor new compilations and method states with diagnostic tools.

## 8. Precedence order and how directives are applied

A method can match multiple directives. HotSpot uses the highest-priority matching directive on the stack. Within the same file, blocks earlier in the array have higher priority than blocks later on. The default directive sits at the bottom of the stack and matches every method.

When `Enable: false` is used, the directive is hidden and no longer used for matching. This option can be useful when multiple blocks have overlapping configurations and their scope of application needs to be reorganized.

Compiler Control can be used alongside `CompileCommand` and legacy JVM flags for compatibility. When configurations conflict, the precedence order is:

1. Compiler Control directives.
2. `CompileCommand`.
3. Relevant command-line flags.
4. Default values.

If multiple blocks contain the same option, check the order and scope of `c1`, `c2`, and common blocks. Avoid placing the same option in multiple places without a clear reason; duplicate configurations can make it hard for readers to tell which value takes effect.

## 9. CompileCommand: a simpler control mechanism

`CompileCommand` is a HotSpot mechanism that predates Compiler Control. It remains supported for backward compatibility and is handy for a few simple commands on the command line.

Example excluding a method from compilation:

```bash
java -XX:CompileCommand=exclude,Main.hotMethod -cp out Main
```

Some commonly used commands:

- `exclude`: excludes a method from compilation.
- `dontinline`: prevents inlining a method.
- `inline`: attempts to inline a method.
- `compileonly`: allows only specified methods to be compiled.
- `print`: prints assembly after compilation if supported by the environment.
- `log`: controls which methods are included in the compilation log.

You can pass multiple `-XX:CompileCommand` options or put commands in a file and specify it with `-XX:CompileCommandFile`. If you need multiple rules, C1/C2 differentiation, or runtime directive management, Compiler Control provides better structure and control. Do not mix the two mechanisms without understanding their precedence.

## 10. Java 17 example: excluding a method from JIT with a directive

The following example calls `hotMethod` many times to give HotSpot an opportunity to compile it. The directive applies specifically to this method and excludes it from both C1 and C2. The computed result remains the same; the observable change appears in the compilation log.

**Main.java**

```java
public class Main {
    static long hotMethod(int seed) {
        long value = seed;
        for (int i = 0; i < 100; i++) {
            value = value * 31 + i;
        }
        return value;
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int i = 0; i < 100_000; i++) {
            checksum += hotMethod(i);
        }
        System.out.println("checksum=" + checksum);
    }
}
```

**compiler-directives.json**

```json
[
  {
    "match": "Main.hotMethod",
    "c1": {
      "Exclude": true
    },
    "c2": {
      "Exclude": true
    }
  }
]
```

Compile:

```bash
javac --release 17 -Xlint:all -d out Main.java
```

Run without directives:

```bash
java -XX:+PrintCompilation -cp out Main
```

On HotSpot, the compilation log will contain lines for `Main::hotMethod` once the method reaches the compilation threshold. Sequence numbers, compilation levels, and timing may vary by runtime and load.

Run with directives:

```bash
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:CompilerDirectivesFile=compiler-directives.json \
  -XX:+CompilerDirectivesPrint \
  -XX:+PrintCompilation \
  -cp out Main
```

In the diagnostic log, you should see the directive `Main.hotMethod` with `Exclude:true` in C1 and C2, along with a message that HotSpot excluded the method from compilation. There are no longer successful compilation entries for `Main::hotMethod` in the controlled run.

Program output line:

```text
checksum=4175259435833549296
```

The checksum is identical across both runs because the directive controls how HotSpot compiles the method, not the Java computation. `PrintCompilation` lines and directive information are diagnostic logs; sequence numbers and details depend on the JVM version.

This example was compiled with `javac --release 17 -Xlint:all` and run on OpenJDK 24.0.2. Both the default run and the run with the directive produced the same checksum; the default run compiled `Main::hotMethod`, whereas the run with the directive showed the method excluded from compilation at levels C1 and C2.

## 11. Measuring and verifying effectiveness

A successfully loaded directive does not guarantee improved performance. Verify both that the directive was applied and its impact on the application:

- Use `-XX:+CompilerDirectivesPrint` or `jcmd Compiler.directives_print` to inspect the directive stack.
- Use `-XX:+PrintCompilation` to observe compilation events.
- Use `PrintInlining` to view inline decisions in matching compilations.
- Use `-XX:+LogCompilation` when a detailed compilation log file is needed; `Log` in a directive can limit which methods are logged.
- Use JFR, a profiler, or JMH to measure CPU, latency, throughput, and allocation on a representative workload.
- Compare using the same data, same JVM, same GC configuration, and same warm-up conditions.

Do not evaluate a change from a single execution timing. JIT is affected by warm-up, profiles, tiered compilation, system load, and the code cache. A method excluded from compilation may run much slower; preventing inlining can increase call overhead; forcing inlining can bloat code and cause negative effects.

`PrintAssembly` requires a disassembler library compatible with the platform and JVM build. If the runtime lacks that library, do not assume the flag will provide assembly. Use profiling and logging tools appropriate to the actual environment.

## 12. Risks and common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using overly broad patterns | Many methods have JIT decisions altered unexpectedly | Use narrow patterns and specific signatures |
| Forgetting `UnlockDiagnosticVMOptions` | JVM rejects diagnostic options or directive files | Place `-XX:+UnlockDiagnosticVMOptions` before directive flags |
| Invalid directive JSON syntax | JVM reports an error on load and may fail to start | Validate JSON and test on the exact target JDK |
| Placing a C2 option in the common block | Option may have no effect on the intended compiler | Place the option inside `c1` or `c2` appropriately |
| Treating `Exclude` as disabling a method | Causes misunderstanding of program behavior | The method still runs; the directive only controls compilation |
| Forcing inlining arbitrarily | Code bloat, longer compile times, or degraded performance | Test only on measured and verified methods |
| Thinking a new directive patches already compiled code immediately | Misreading results when testing runtime updates | Observe subsequent compilations and actual code states |
| Concluding performance from a single run | Results are noisy due to warm-up and load | Benchmark with repetitions, warm-up, and representative workloads |
| Using HotSpot flags on another JVM | Flags may not exist or have different meanings | Verify JVM vendor and implementation |

Do not use Compiler Control as a manual optimizer for the entire application. Start from a profile, identify the problematic method, try the smallest possible directive, measure the impact, and remove the directive if no longer needed. Directives used for diagnostics or workarounds should have a clear rationale, scope, and removal condition.

## 13. Compiler Control usage checklist

- Is the running JVM a HotSpot/OpenJDK build compatible with the flags used?
- Does the method pattern select the exact class, method, and overload?
- Does the directive place options in the right scope—common, C1, or C2?
- Is the directive file syntactically valid and loaded via `CompilerDirectivesFile`?
- Is `UnlockDiagnosticVMOptions` placed before the diagnostic flags?
- Do block order and the directive stack establish the intended precedence?
- Have you verified via `CompilerDirectivesPrint`, `PrintCompilation`, or `jcmd`?
- Are application results preserved after changing compilation policy?
- Has performance been measured using representative workloads and benchmarks?
- Are the directive's purpose and removal plan documented for when it is no longer needed?

Compiler Control enables HotSpot to apply JIT compilation policies per method via directive files or runtime diagnostic commands. `match` selects methods; `c1`, `c2`, and common blocks define option scopes; directive order determines which rule takes precedence. Use Compiler Control for diagnostics or controlled experiments, inspect compilation logs, and measure realistic workloads before keeping a directive in a long-running environment.

## References

- [JEP 165: Compiler Control – Oracle JDK 9 What's New](https://docs.oracle.com/javase/9/whatsnew/)
- [Java Virtual Machine Guide, Release 25 – Compiler Control](https://docs.oracle.com/en/java/javase/25/vm/java-virtual-machine-guide.pdf)
- [The java Command, JDK 26 – CompileCommand and CompilerDirectivesFile](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
