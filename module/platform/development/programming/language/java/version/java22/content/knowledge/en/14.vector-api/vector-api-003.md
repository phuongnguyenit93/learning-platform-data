# Enabling the jdk.incubator.vector Module with --add-modules

For a program using the Vector API and running on the classpath, the module must be added at both compile time and runtime:

```shell
javac --add-modules jdk.incubator.vector -d out VectorModuleDemo.java
java --add-modules jdk.incubator.vector -cp out VectorModuleDemo
```

Both flags have the same text, yet they affect two independent steps: `javac` needs to see the API to compile; the JVM needs to resolve the module to load and run the related classes. Successful compilation does not embed launcher options into `.class` files.

## 1. Why Does the Module Need to Be Added?

The Vector API belongs to the **`jdk.incubator.vector`** module. This module provides the API for expressing vector computations so the runtime can map them to appropriate SIMD instructions. Both [JDK 22](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html) documentation record this module as incubating.

This lesson retains the Java 22 usage practices that remain applicable in modern Java: explicitly specifying module dependencies, keeping compile and run environments aligned, and distinguishing incubator from preview. The API portions of the examples are cross-checked against JDK 27; do not infer that all APIs or compiled class files are compatible across JDK releases.

When a program does not declare a `module-info.java`, code running on the classpath belongs to the unnamed module. To use the Vector API in this scenario, add `jdk.incubator.vector` to the set of root modules to resolve with:

```text
--add-modules jdk.incubator.vector
```

The equals-sign syntax is also valid:

```text
--add-modules=jdk.incubator.vector
```

This is a module-system option. It does not download a library over the network and does not install additional components into the JDK. Adding root modules is described in the [`javac` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

## 2. Check the JDK Before Editing Code

First, determine the version of the tools you are using:

```shell
java --version
javac --version
```

In PowerShell, you can check the paths of both commands:

```powershell
Get-Command java, javac | Select-Object Name, Source
```

If `javac` belongs to one JDK while `java` belongs to another, a seemingly correct configuration can still fail. In an IDE or CI environment, the project JDK, compiler, and runtime process may also be selected independently.

Next, check whether the module exists in the runtime you are invoking:

```shell
java --describe-module jdk.incubator.vector
```

Or filter the module list in PowerShell:

```powershell
java --list-modules | Select-String -SimpleMatch 'jdk.incubator.vector'
```

Look for `jdk.incubator.vector`; the accompanying version string depends on the installed JDK build. Module listing and description options are explained in the [`java` command documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

If a stripped-down runtime or the distribution in use does not contain that module, `--add-modules` will not create it. Choose a JDK/runtime that includes the required component. Do not copy internal classes from another JDK onto the classpath as a substitute for selecting the proper runtime.

## 3. Minimal Example to Verify Compilation and Execution

Create `VectorModuleDemo.java` with the following contents:

```java
import jdk.incubator.vector.IntVector;

public class VectorModuleDemo {
    public static void main(String[] args) {
        IntVector values = IntVector.broadcast(IntVector.SPECIES_PREFERRED, 7);
        IntVector result = values.add(5);

        System.out.println("module=" + IntVector.class.getModule().getName());
        System.out.println("ketQua=" + result.lane(0));
    }
}
```

The example creates a vector with value 7 in every lane, adds 5 to each lane, and reads the first lane. The `broadcast`, `add`, and `lane` operations belong to [`IntVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).

From the directory containing the source file, compile:

```shell
javac --add-modules jdk.incubator.vector -d out VectorModuleDemo.java
```

Then run:

```shell
java --add-modules jdk.incubator.vector -cp out VectorModuleDemo
```

Expected application output:

```text
module=jdk.incubator.vector
ketQua=12
```

These two lines confirm that the program references a class from the correct module and can execute the computation. This is a configuration verification example; its runtime does not demonstrate SIMD performance gains.

`SPECIES_PREFERRED` helps avoid hardcoding a vector width unsuitable for the current machine. Vector code generation depends on the runtime, hardware, and operation; see [Vector API performance notes](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

### An Incubator Warning Does Not Mean Compilation Failed

When compiling or running, you may see a warning about using an incubating module. For instance, a runtime message often looks like:

```text
WARNING: Using incubator modules: jdk.incubator.vector
```

The wording or formatting may vary across tool versions. This message reminds you that the API status is not yet officially finalized; it does not mean the computation is wrong or the module was not added.

If your build uses a policy treating warnings as errors, address that configuration separately from module resolution. `javac` has an `incubating` warning category, described in the [compiler options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

## 4. Import, Classpath, and add-modules Have Different Roles

The line of code:

```java
import jdk.incubator.vector.IntVector;
```

allows writing the short name `IntVector` in the source file. It is not a directive instructing the launcher to add the module.

In the run command:

```shell
java --add-modules jdk.incubator.vector -cp out VectorModuleDemo
```

the parts work together as follows:

| Part | Role in the example |
| --- | --- |
| `--add-modules jdk.incubator.vector` | Adds the Vector API module to the set to resolve |
| `-cp out` | Locates compiled application classes in `out` |
| `VectorModuleDemo` | Selects the class containing the entry point |
| `import ...IntVector` | Allows using the short class name in source code |

Writing the fully qualified name `jdk.incubator.vector.IntVector` instead of an import still requires module configuration. A fully qualified class name does not perform the job of `--add-modules`.

Also, do not pass a class name after this flag:

```text
--add-modules jdk.incubator.vector.IntVector
```

The valid value is the **module name** `jdk.incubator.vector`, not a class name or file path.

### Place the Flag Before the Class Name or Source File

Correct:

```shell
java --add-modules jdk.incubator.vector -cp out VectorModuleDemo
```

Common mistake:

```shell
java -cp out VectorModuleDemo --add-modules jdk.incubator.vector
```

In the second command, everything after the class name is passed as arguments to `main(String[] args)`. It does not configure modules for the JVM. In an IDE, likewise, place the option in **VM options**, not in **program arguments**.

## 5. Incubator Is Not Preview

`jdk.incubator.vector` is an incubator module. The example in this lesson only needs `--add-modules`; `--enable-preview` is not required to use these Vector API operations.

| Mechanism | Typical opt-in method | Key point |
| --- | --- | --- |
| Incubator module | Resolve the module with `--add-modules` or an appropriate module dependency | API can still change before stabilization |
| Preview feature | Enable `--enable-preview` and configure the matching release | A separate flag; does not replace resolving the Vector API module |

For instance, adding only `--enable-preview` without adding `jdk.incubator.vector` on the classpath will not fix a missing-module error.

If the same program actually uses another preview feature, configure the two mechanisms independently according to the chosen JDK. Do not blindly pass preview flags for every non-final feature. This distinction is also noted in [JetBrains' Java 27 guide](https://blog.jetbrains.com/idea/2026/09/java-27-in-intellij-idea/).

## 6. Running Source Files Directly or Packaging as a JAR

### Running a Single Source File

With the same `VectorModuleDemo.java` without a module descriptor, you can use source-file mode:

```shell
java --add-modules jdk.incubator.vector VectorModuleDemo.java
```

The launcher applies the module flag to both source compilation and execution. A separate `javac` command is not needed in this mode. How source-file mode handles options is described in the [`java` documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

Keeping the source file in a separate practice directory helps distinguish this example from projects with `module-info.java`. Once you choose to compile into `out`, continue using the `java -cp out` command from the previous section to avoid mixing up the two execution modes.

### Running a JAR on the Classpath

After compiling the example into `out`, create a JAR with a main class:

```shell
jar --create --file vector-demo.jar --main-class VectorModuleDemo -C out .
```

Run:

```shell
java --add-modules jdk.incubator.vector -jar vector-demo.jar
```

`jar` packages the application classes and records the entry point via `--main-class`; see the [`jar` command documentation](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html). In this example, the JAR does not contain a copy of the Vector API and does not remember the `--add-modules` flag from compilation.

JVM options continue to go before `-jar`. Arguments after the JAR name are passed to the program, so putting `--add-modules` at the end of the command will not enable the module for that run.

## 7. If the Project Has a module-info.java

For a named JPMS application, declare the dependency explicitly using `requires`. Practice directory layout:

```text
src/
└── learning.vector.demo/
    ├── module-info.java
    └── com/
        └── example/
            └── vector/
                └── VectorModuleDemo.java
```

Contents of `src/learning.vector.demo/module-info.java`:

```java
module learning.vector.demo {
    requires jdk.incubator.vector;
}
```

Contents of `src/learning.vector.demo/com/example/vector/VectorModuleDemo.java`:

```java
package com.example.vector;

import jdk.incubator.vector.IntVector;

public class VectorModuleDemo {
    public static void main(String[] args) {
        IntVector values = IntVector.broadcast(IntVector.SPECIES_PREFERRED, 7);
        System.out.println(values.add(5).lane(0));
    }
}
```

From the directory containing `src`, compile and run:

```shell
javac -d mods --module-source-path src -m learning.vector.demo
java --module-path mods -m learning.vector.demo/com.example.vector.VectorModuleDemo
```

Expected application output is `12`, aside from any incubator warning.

With this structure, the module descriptor requires `jdk.incubator.vector`, so module resolution follows that dependency. You do not need to repeat `--add-modules jdk.incubator.vector` just to bring a dependency already declared via `requires` into the module graph. Dependency and readability rules are specified in [JLS §7.7.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.7.1).

Conversely, adding `--add-modules` alone does not automatically grant readability to every named module in an application. For modules using the Vector API directly, keep the `requires jdk.incubator.vector;` declaration so the dependency is explicit in code.

Do not place the name `jdk.incubator.vector` into `--module-path` as though it were a directory path. In the example, `--module-path mods` points to the location of the application module; the Vector API module is found within the JDK being used.

## 8. Aligning IDE, Build, and Test Configurations

Compiler configuration and runtime process configuration are two separate places to check:

| Execution point | What to configure for a classpath application? |
| --- | --- |
| Project compiler | Pass `--add-modules jdk.incubator.vector` to `javac` |
| Application launch command | Pass the corresponding flag in JVM options |
| JVM running tests or benchmarks | Add the module for that specific process |
| Additional Java processes spawned by build tools | Check the actual JVM arguments passed by the tool |

With Maven or Gradle, do not treat the presence of the flag on the compiler as proof that the test-running JVM also has it. You must configure the specific tasks/plugins that spawn each process. In an IDE, select the right JDK and separate compiler options from VM options.

If the project is a named module with `requires`, prefer keeping that dependency in the module descriptor. Then check whether the application or tests actually run on the module path or fall back to the classpath, as execution mode changes module resolution.

If an example runs in the terminal but the IDE reports `IntVector` as missing, check the IDE's JDK and compiler arguments before editing imports. If a test passes locally but fails in CI, check both the toolchain and the launch command in CI.

## 9. Diagnosing by Message and Phase

Exact messages vary across versions, but they can be grouped:

| Symptom | Likely item to inspect | Resolution |
| --- | --- | --- |
| Compiler reports package does not exist or is not visible | Module not added or compiler uses a JDK without the module | Check `javac --version` and compiler flags |
| `NoClassDefFoundError` related to `jdk/incubator/vector/IntVector` | Runtime lacks the module in the resolved graph | Check JVM options and actual runtime |
| `Module jdk.incubator.vector not found` | Runtime lacks the module or name is misspelled | Run `--describe-module` on the exact runtime |
| Named module reports it cannot read the Vector API module | Missing dependency declaration | Add `requires` in the consuming component's module descriptor |
| Warning about using an incubator module | Module is in incubating status | Distinguish warnings from errors and review build policies |
| Runs in IDE, fails in test runner | Two processes have different configurations | Compare JDK and JVM arguments of each process |

To inspect module resolution when running the classpath example, use:

```shell
java --show-module-resolution --add-modules jdk.incubator.vector -cp out VectorModuleDemo
```

Look for `jdk.incubator.vector` among the resolved modules. The application itself should still run and produce the expected output. This is a configuration inspection tool, not a performance benchmark of vector operations.

When checking version compatibility, do not treat `--release 22` as loading JDK 22's Vector API into a newer JDK. For incubator APIs, choose an explicit target toolchain and consult the documentation for that exact version rather than assuming a source-version flag provides historical incubator APIs.

## 10. Applying This to Upcoming Practice Lessons

For a standalone practice class, start with the two commands at the beginning of this lesson and keep the compiler and runtime on the same toolchain. When switching to a JAR, keep the flag on the launch step. When switching to a named module, put the dependency into `module-info.java` using `requires` and run on the module path.

Once this small example prints the right module name and result, the environment is ready for learning operations like loading data, lane-wise computation, and handling trailing array elements. Getting module configuration right ensures those exercises start from a clear baseline; SIMD optimization capability must still be evaluated per algorithm and execution environment.
