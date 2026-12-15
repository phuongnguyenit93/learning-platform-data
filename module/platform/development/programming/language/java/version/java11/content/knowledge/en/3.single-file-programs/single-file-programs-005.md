# Specifying the Classpath for Required Dependencies When Running Single-File Programs (Java 11+)

## 1. Why Does a Single-File Program Still Need a Classpath?

Since **Java 11**, you can run a `.java` source file directly with the `java` launcher:

```bash
java App.java
```

Java automatically compiles the required source code and runs the program; for simple examples, you do not need to run `javac App.java` and `java App` separately. This mechanism is commonly called **source-file mode** (JEP 330).

However, a single `App.java` file can still call **dependencies** outside the JDK, such as a JSON library or a helper class packaged as a JAR. In that case, Java needs to know where to find the compiled dependency classes. The **classpath** is the list of directories, `.jar`, or `.zip` files that Java searches for classes; it does not automatically download libraries from the Internet.

For example, if `App.java` writes `import demo.util.Greeting;` and `Greeting` resides only in `lib/greeting.jar`, running `java App.java` will fail due to the missing dependency. The direct way to declare it is:

```bash
java --class-path lib/greeting.jar App.java
```

You can replace `--class-path` with `-cp` or `-classpath`. In source-file mode, the classpath option is used **both when compiling the source and when running the program**. Place it **before the source file name**.

This lesson focuses on declaring precompiled dependencies in JARs or `.class` directories; this technique remains valid in modern Java releases.

## 2. Basic Syntax

```text
java [JVM options] --class-path <classpath-entries> App.java [program arguments]
java -cp <classpath-entries> App.java [program arguments]
```

Examples:

```bash
# A specific JAR
java -cp lib/greeting.jar App.java

# All JARs directly inside the lib directory
java -cp "lib/*" App.java

# Source file receiving a name argument from the command line
java -cp lib/greeting.jar App.java Alice
```

Distinguishing the parts:

- **`java`**: the program launcher on an appropriate JDK/JRE.
- **`-cp` / `--class-path`**: sets where to locate dependency classes.
- **`lib/greeting.jar`**: an existing JAR file; Java does not create or download the JAR when given this path.
- **`App.java`**: the main program source file, triggering source-file mode in the launcher.
- **`Alice`**: an argument passed to `main(String[] args)`, not part of the classpath.

Note: `java App.java -cp lib/greeting.jar` **does not achieve the intended effect**; placed after `App.java`, the strings `-cp` and the path go into `args` instead of configuring the classpath.

## 3. Complete Runnable Example: Creating a Dependency JAR and Calling It from One Source File

This example uses a small `Greeting` class to simulate an external library. In real applications, you normally **already have** the JAR file from the library you want to use; the JAR creation step below is just so the exercise runs standalone without downloading dependencies over the network.

Create a practice directory with two source files:

```text
demo/
├── App.java
├── src/
│   └── demo/
│       └── util/
│           └── Greeting.java
├── classes/             # Output directory, created in the next step
└── lib/                 # Holds the dependency JAR
```

**File `src/demo/util/Greeting.java`** — auxiliary library source code:

```java
package demo.util;

public class Greeting {
    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

**File `App.java`** — single-file program to run directly:

```java
import demo.util.Greeting;

public class App {
    public static void main(String[] args) {
        String who = args.length == 0 ? "Java 11" : args[0];
        System.out.println(Greeting.greet(who));
    }
}
```

In this example, `App.java` is the **launched source file**; `Greeting.java` is used once to **create the dependency JAR**. Once packaged, `App.java` can run against that JAR without precompiling `App.java` to `App.class`.

### Step 1 — Create Output Directories and Package the Library

Open a terminal in the `demo/` directory (already containing the two source files above). On **macOS/Linux**:

```bash
mkdir -p classes lib
javac --release 11 -d classes src/demo/util/Greeting.java
jar --create --file lib/greeting.jar -C classes .
```

On **Windows PowerShell**:

```powershell
New-Item -ItemType Directory -Force classes, lib | Out-Null
javac --release 11 -d classes src/demo/util/Greeting.java
jar --create --file lib/greeting.jar -C classes .
```

- `javac --release 11` compiles the auxiliary class targeting Java 11, suitable for JDK 11 and later.
- `-d classes` places `Greeting.class` under `classes/demo/util/` following the package structure.
- `jar --create --file ... -C classes .` packages the class files into `lib/greeting.jar`.

You can inspect the JAR contents:

```bash
jar --list --file lib/greeting.jar
```

The listing must include `demo/util/Greeting.class`.

### Step 2 — Run `App.java` Directly with the Classpath Declared

```bash
java --source 11 --class-path lib/greeting.jar App.java
```

**Output:**

```text
Hello, Java 11!
```

In this command, `--source 11` selects the Java 11 language/API level for the implicit compilation (you can omit it when running `.java` on a suitable JDK without needing to pin a specific level). The command runs on the installed JDK; it does not emit an `App.class` for distribution.

Try the shorthand syntax and a program argument:

```bash
java -cp "lib/*" App.java Alice
```

**Output:**

```text
Hello, Alice!
```

`"lib/*"` works because `greeting.jar` sits **directly inside** the `lib` directory. It puts all JARs directly in that directory onto the classpath, but **does not search recursively** into subdirectories.

### Step 3 — Try a Dependency as a `.class` Directory

Packaging as a JAR is not strictly required. After `javac -d classes`, you can run:

```bash
java -cp classes App.java Bob
```

**Output:**

```text
Hello, Bob!
```

The classpath must point to the **package root directory** (`classes`); do not point specifically to `classes/demo/util`, because Java looks up `demo/util/Greeting.class` relative to that root.

## 4. Multiple Dependencies and OS-Specific Separators

A classpath can contain multiple entries: JAR files, `.class` directories, and directory JAR wildcards.

**macOS/Linux** uses a colon `:` between entries:

```bash
java -cp "lib/*:classes" App.java
```

**Windows (PowerShell or CMD)** uses a semicolon `;`:

```powershell
java -cp "lib/*;classes" App.java
```

This syntax is for when libraries live in `lib/` and your own compiled classes live in `classes/`. If paths contain spaces, enclose the entire classpath string in quotes.

Three details to remember:

1. The `lib/*` wildcard matches only `.jar`/`.JAR` files directly inside `lib`. It does not add subdirectories and does not pick up loose `.class` files outside JARs.
2. When specifying `-cp`, you **replace** the default application classpath / `CLASSPATH` value. If you also need classes in the current directory, explicitly include `.` as an entry, such as `-cp ".:lib/*"` on macOS/Linux or `-cp ".;lib/*"` on Windows.
3. Relative paths in the classpath are resolved from the **working directory where the command is run**. If you hit a missing-library error, check which directory your terminal is in and the actual JAR path.

For simple programs, passing `-cp` right on the command line is usually clearer and more reproducible than relying on the `CLASSPATH` environment variable.

## 5. Identifying Which Dependencies Are Actually Needed

When reading Java source code, distinguish:

- **JDK classes**: `java.lang.String`, `java.util.List`, `java.nio.file.Files`, etc., belong to the Java runtime; ordinarily no extra JAR is needed on the classpath.
- **External non-JDK libraries**: classes from Jackson, Commons Lang, or your own library in a JAR; you must provide the right dependency and declare its path when running manually.
- **Transitive dependencies**: library A uses classes from library B; adding only A may be insufficient if B must also be present at runtime. `-cp` does not download or automatically resolve transitive dependencies.

For example, if a library's required JARs all sit together in `lib`, a concise invocation is:

```bash
java -cp "lib/*" App.java
```

However, wildcards **do not check for version conflicts** and do not guarantee JAR ordering when duplicate class names exist. For applications with many dependencies or long-lived build workflows, using Maven/Gradle to **manage dependencies and run the app** is more appropriate; the single-file source launcher is meant for lessons, scripts, and small experiments.

## 6. Common Errors and Fixes

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `package demo.util does not exist` or `cannot find symbol` when running `App.java` | Compiler cannot see dependency classes | Verify `lib/greeting.jar` exists and re-run with `-cp lib/greeting.jar` **before** `App.java` |
| `NoClassDefFoundError` at runtime | Missing required class at runtime, possibly a transitive dependency | Check required JARs and versions on the classpath |
| `ClassNotFoundException` when app dynamically loads a class by name | Wrong class name or class lookup path | Check package/class name, JAR contents, and the app's classloading mechanism |
| `UnsupportedClassVersionError` | Class in JAR was compiled for a newer Java than the running JVM | Check `java -version`, library version, and required bytecode level |
| Running `java App.java -cp ...` still reports missing class | `-cp` is after the source file, becoming a program argument | Move `-cp ...` before `App.java` |
| `lib/*` does not find JARs in a subdirectory | Wildcard does not search recursively | Place needed JARs directly in `lib/` or list explicit paths |

Quick verification commands:

```bash
java -version
javac -version
jar --list --file lib/greeting.jar
```

On Windows you can check the working directory with `Get-Location` in PowerShell; on macOS/Linux use `pwd`. Use `jar --list` to verify the exact package of the class, then align the root path on the classpath.

## 7. Limitations and Misconceptions to Avoid

**Classpath is not a dependency downloader.** Writing `-cp "lib/*"` does not make Java download libraries from Maven Central; the JARs must already exist on disk. The classpath also does not resolve dependency version conflicts.

**Classpath differs from module path.** `--class-path` is for the traditional classpath mechanism. If your program requires **named modules** and the Java Platform Module System, look specifically at `--module-path` and module-related options. Do not blindly replace `--module-path` with `-cp` when relying on module rules.

**Source-file mode is not a full build command.** The JDK compiles source code at launch time, but does not handle application packaging, library version management, or custom build steps. Annotation processing during compilation in the source-file launcher is disabled; a library relying on annotation processors to generate code cannot be fully supported just by adding its JAR to `-cp`.

**Do not confuse feature scope across versions:** Java 11 introduced direct execution of a single source-code program (JEP 330). Starting in **JDK 22**, the launcher was extended to automatically locate and compile dependent source files matching the package layout (JEP 458). Therefore, you should not state that *all modern Java only ever compiles a single source file*. In both cases, **declaring precompiled JARs/classes via the classpath remains valid and necessary whenever the application uses external dependencies**.

## 8. Self-Check Exercises

1. Re-run `java -cp lib/greeting.jar App.java` and verify it prints `Hello, Java 11!`.
2. Run `java -cp "lib/*" App.java Minh` and explain why it prints `Hello, Minh!`.
3. Temporarily omit `-cp`, run again, and observe the class-lookup error; then restore `-cp`.
4. Use `jar --list --file lib/greeting.jar` to find `demo/util/Greeting.class`, then explain why the valid classpath entry is `lib/greeting.jar` or `classes`.

## 9. Key Takeaways

For Java 11+ single-file programs, declare JAR dependencies with `java -cp path/to/library.jar App.java` or `java --class-path "lib/*" App.java`. When multiple entries are needed, join them with `:` on macOS/Linux or `;` on Windows. The classpath must point to the exact JAR or the **root** directory containing the package tree, JVM options must precede `App.java`, and all required dependencies must already exist. The examples run on modern JDKs using a specific JAR, a wildcard, and a classes directory.

### References

- [OpenJDK JEP 330 — Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330)
- [Oracle Java Launcher — `java`, `--class-path`, and source-file mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Dev.java — Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
- [OpenJDK JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)