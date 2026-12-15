# Organizing Examples by Classpath and Module Path

> **Lesson scope:** Organizing, compiling, packaging, and running Java examples in JDK 24 and newer environments. Both the **classpath** and **Java Platform Module System (JPMS)** mechanisms remain supported in current JDKs. The examples use `Stream Gatherers`, an API that became **final in Java 24**; execution instructions prioritize **JDK 25 LTS** or a newer supported JDK. Java 24 is a non-LTS release and should not be selected as a new production runtime merely to run these examples.

## 1. Objectives and Organization Principles

After this lesson, learners will be able to:

1. Choose `--class-path` (`-cp`) or `--module-path` (`-p`) appropriately when compiling and running a project.
2. Place `.java`, `module-info.java`, `.class`, and `.jar` files in clear directories without mixing build outputs into source code.
3. Compile and run **the exact same logic** under both models: a non-modular application and a named-module application.
4. Identify mistakes involving paths, `requires`/`exports`, module resolution, and JDK version levels.

Core model to understand:

| Aspect | Classpath | Module path |
|---|---|---|
| Primary unit of organization | Packages and classes | **Named modules**, which still contain packages and classes |
| Declaring dependencies between application code units | No `module-info.java`; runtime searches classes along a list of paths | Uses `module-info.java`, `requires`, and `exports` to declare module relationships |
| Compiled code location | Root directory of the package tree or standard JARs | Compiled module directory (*exploded module*) or modular JARs |
| Compilation options | `javac -d ...`, optionally with `-cp ...` | `javac --module-source-path ... -d ... --module ...`; or compile module-by-module with `-p` |
| Execution options | `java -cp <path> package.Main` | `java -p <path> -m module/package.Main` |
| Encapsulation and control | Application classes live in the **unnamed module** | Named modules; dependencies are resolved and packages are exported per declarations |

**Classpath is not obsolete:** many modern applications, frameworks, and libraries still use it legitimately. **Module path is not automatically better for every project:** it is helpful when you need explicit dependencies between application parts and strong control over public APIs. Pick one consistent model per example to make learning and troubleshooting straightforward.

## 2. Preparing the JDK and Working Directory

Verify the JDK used for both compiler and runtime:

```bash
java -version
javac -version
jar --version
```

**Example version baseline:** all `javac` commands below use `--release 25`, so **JDK 25 or newer is required to compile** and a **Java 25 or newer runtime is required to run**. If you need to test Java 24 execution in a controlled environment, change it to `--release 24` and use JDK 24 or newer; that choice does not waive security update requirements for production. `Gatherers.windowFixed(...)` does not require `--enable-preview` on JDK 24+.

Place two independent examples under an optional practice directory, such as `java-path-examples/`:

```text
java-path-examples/
├── classpath-demo/
│   ├── src/                 # source for the non-modular example
│   └── out/                 # created during compilation
└── module-demo/
    ├── src/                 # source for named modules
    └── out/                 # created during compilation
```

All paths in the `classpath-demo` section are relative to `classpath-demo/`; likewise, `module-demo` paths start from `module-demo/`. On Windows you can use PowerShell; on macOS/Linux use Bash. The Java code and almost all `java`/`javac` arguments are identical across OSes; the **separator between multiple path entries** differs.

## 3. Example A — Classpath Organization

### 3.1. Source Directory Tree

```text
classpath-demo/
├── src/
│   └── com/example/
│       ├── shared/Batcher.java
│       └── cli/Main.java
└── out/
    └── classes/              # created after compilation
```

Directory names under `src` match package names, allowing IDEs, build tools, and CLI tools to agree on one layout. **Never** place `.class` files back inside `src`.

File `src/com/example/shared/Batcher.java`:

```java
package com.example.shared;

import java.util.List;
import java.util.stream.Gatherers;

public final class Batcher {
    private Batcher() {}

    public static List<List<String>> groupPairs(List<String> values) {
        return values.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
    }
}
```

File `src/com/example/cli/Main.java`:

```java
package com.example.cli;

import com.example.shared.Batcher;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        System.out.println(Batcher.groupPairs(List.of("A", "B", "C")));
    }
}
```

`Batcher` uses `Gatherers.windowFixed(2)` to group elements into pairs. Expected output in both models:

```text
[[A, B], [C]]
```

### 3.2. Compiling and Running

**PowerShell (Windows)** — run inside `classpath-demo/`:

```powershell
New-Item -ItemType Directory -Force out/classes | Out-Null
javac --release 25 -d out/classes src/com/example/shared/Batcher.java src/com/example/cli/Main.java
java --class-path out/classes com.example.cli.Main
```

**Bash (macOS/Linux)** — run inside `classpath-demo/`:

```bash
mkdir -p out/classes
javac --release 25 -d out/classes src/com/example/shared/Batcher.java src/com/example/cli/Main.java
java --class-path out/classes com.example.cli.Main
```

After compiling, the output tree looks like:

```text
out/classes/
└── com/example/
    ├── shared/Batcher.class
    └── cli/Main.class
```

`-d out/classes` specifies the **root directory of the package tree**. With `-cp out/classes`, the JVM locates `com.example.cli.Main` at `out/classes/com/example/cli/Main.class`. Mistakenly passing `-cp out/classes/com/example/cli` loses the package root and causes a main class not found error.

### 3.3. Classpath with JAR Libraries

Suppose the packaged application lives at `dist/app.jar` and direct library dependencies are in `libs/`:

```text
classpath-demo/
├── dist/app.jar
└── libs/
    ├── alpha.jar
    └── beta.jar
```

You can create the JAR from this example after compiling with these commands:

```powershell
# PowerShell
New-Item -ItemType Directory -Force dist | Out-Null
jar --create --file dist/app.jar -C out/classes .
java -cp "dist/app.jar;libs/*" com.example.cli.Main
```

```bash
# Bash
mkdir -p dist
jar --create --file dist/app.jar -C out/classes .
java -cp 'dist/app.jar:libs/*' com.example.cli.Main
```

In this pure-JDK example, `libs/` may **not exist** and `app.jar` still suffices to run; `libs/*` illustrates how to declare dependency JARs when an application actually has them. Key rules:

- Windows separates classpath entries with **`;`**, macOS/Linux with **`:`**; the `*` in `libs/*` is a wildcard selecting JARs directly inside that directory, not recursing into subdirectories. Quote the string so the shell does not expand special characters itself.
- Once `-cp` is specified, the current directory is **not automatically included** unless you explicitly list `.`. Provide required library paths at **both compile time and runtime**; if missing at runtime, the program may compile yet fail when loading classes.
- If you want to run `java -jar dist/app.jar`, you must set an appropriate `Main-Class` in the manifest and arrange dependencies per `java -jar` rules. The `java -cp ... package.Main` command above does not require `Main-Class`.

## 4. Example B — Module Path Organization

JPMS uses `module-info.java` files to name modules and declare dependency boundaries. **Packages are still required inside a module**; `module-info.java` adds relationships between groups of packages rather than replacing package structure.

### 4.1. Directory Tree and Module Declarations

```text
module-demo/
├── src/
│   ├── com.example.shared/
│   │   ├── module-info.java
│   │   └── com/example/shared/Batcher.java
│   └── com.example.cli/
│       ├── module-info.java
│       └── com/example/cli/Main.java
└── out/
    └── mods/                 # each module gets a subdirectory after compilation
```

`Batcher.java` and `Main.java` have the **exact same contents** as in the classpath section above; place copies of them at the corresponding locations under `module-demo/src/`. No changes to `package` or `import` are needed.

File `src/com.example.shared/module-info.java`:

```java
module com.example.shared {
    exports com.example.shared;
}
```

File `src/com.example.cli/module-info.java`:

```java
module com.example.cli {
    requires com.example.shared;
}
```

Line-by-line explanation:

- `module com.example.shared`: declares the shared module identifier; module names are separate from package names, even though both use `com.example.shared` here for clarity.
- `exports com.example.shared`: allows other modules to access **public types** in this package (it does not expose `private` or package-private types).
- `requires com.example.shared`: declares that the CLI module needs to read the shared module. Omitting `requires` causes importing `Batcher` from the other module to fail at compile time; omitting `exports` keeps the package inaccessible from the CLI module.
- You do not need `exports com.example.cli` solely for the launcher to invoke `Main` via `-m`.

### 4.2. Compiling Multiple Modules and Running

**PowerShell (Windows)** — run inside `module-demo/`:

```powershell
New-Item -ItemType Directory -Force out/mods | Out-Null
javac --release 25 --module-source-path src -d out/mods --module com.example.shared,com.example.cli
java --module-path out/mods --module com.example.cli/com.example.cli.Main
```

**Bash (macOS/Linux)** — run inside `module-demo/`:

```bash
mkdir -p out/mods
javac --release 25 --module-source-path src -d out/mods --module com.example.shared,com.example.cli
java --module-path out/mods --module com.example.cli/com.example.cli.Main
```

`--module-source-path src` points to the **parent directory containing the source modules**. `--module` on `javac` lists the source modules to compile; `-m`/`--module` on `java` specifies the entry module (and optionally the main class after `/`).

Compiler output:

```text
out/mods/
├── com.example.shared/
│   ├── module-info.class
│   └── com/example/shared/Batcher.class
└── com.example.cli/
    ├── module-info.class
    └── com/example/cli/Main.class
```

Note: for **exploded modules**, `--module-path out/mods` points to the **directory containing the module subdirectories**, not to the `com/example/cli` package directory. Execution output remains `[[A, B], [C]]`.

### 4.3. Packaging Modular JARs

After generating `out/mods`, you can package each module into its own JAR:

```powershell
# PowerShell; run inside module-demo/
New-Item -ItemType Directory -Force dist | Out-Null
jar --create --file dist/shared.jar -C out/mods/com.example.shared .
jar --create --file dist/cli.jar -C out/mods/com.example.cli .
java --module-path dist --module com.example.cli/com.example.cli.Main
jar --describe-module --file dist/shared.jar
```

```bash
# Bash; run inside module-demo/
mkdir -p dist
jar --create --file dist/shared.jar -C out/mods/com.example.shared .
jar --create --file dist/cli.jar -C out/mods/com.example.cli .
java --module-path dist --module com.example.cli/com.example.cli.Main
jar --describe-module --file dist/shared.jar
```

`dist` contains two modular JARs; each JAR contains `module-info.class`. The **module** name when launching is `com.example.cli`, read from the descriptor; the filename `cli.jar` does not replace the module name.

## 5. Mixing Dependencies Between Classpath and Module Path

Larger projects may have libraries on both sides. However, you must know clearly where each library is being loaded:

| Library / application | Where does it go? | What to check |
|---|---|---|
| Application without `module-info.java` | Classpath | All dependent JARs must be declared at both compile time and runtime. |
| Module with `module-info.class` | Module path | Module name, `requires`, package `exports`, and module resolution results. |
| Non-modularized JAR placed on the module path | Becomes an **automatic module** if the JAR fits module path rules | Module name comes from manifest `Automatic-Module-Name` or is derived from the JAR filename; inspect it to avoid unexpected changes. |
| Libraries containing identically named packages | Revisit layout | **Split packages** across named modules can cause module resolution to fail. |
| Frameworks using reflection on internal members | Depends on model; usually needs explicit configuration | In named modules, `exports` governs normal API access; reflective access may require `opens` or matching module flags. |

An explicit named module **cannot simply write `requires` to depend on the unnamed module** containing libraries on the classpath. Automatic modules can help transition JAR libraries onto the module path, though you should not assume every JAR automatically gets a stable module name. For systems migrating incrementally, check how far each library supports JPMS and choose packaging based on actual dependency capabilities.

Example command to inspect how a JAR is treated as a module:

```bash
jar --describe-module --file path/to/library.jar
```

If a classpath application needs to use a **named module outside the set of automatically resolved modules**, merely adding the JAR to `-p` may not suffice; you must declare appropriate roots with `--add-modules` and test the actual setup. This is why maintaining a separate dependency list per example is worthwhile.

## 6. Useful Diagnostic Commands and Common Errors

Commands for the module example, run inside `module-demo/` after compiling:

```bash
# Validate observable modules and detect certain conflicts:
java --module-path out/mods --validate-modules

# Inspect modules selected at launch (diagnostic output is fairly verbose):
java --show-module-resolution --module-path out/mods --module com.example.cli/com.example.cli.Main

# Inspect the descriptor of a compiled module:
java --module-path out/mods --describe-module com.example.cli
```

| Symptom | Typical cause | Resolution |
|---|---|---|
| `Could not find or load main class` | `-cp` does not point to the **package root**, or wrong fully qualified class name | Check `out/classes/com/example/cli/Main.class`; use `-cp out/classes com.example.cli.Main`. |
| `NoClassDefFoundError` | Dependency present at compile time but missing at runtime, or mismatched JAR versions | Compare compile classpath, runtime classpath, and dependency tree. |
| `Module ... not found` | Module missing from module path, or typo in `requires` / `-m` flag | Inspect directories in `out/mods`, descriptors, and `jar --describe-module`. |
| `package ... is not visible` | Module lacks `requires` for the target module or the package is not `exports`-ed | Add the module relation or public API export rather than opening everything as a workaround. |
| `split package` or duplicate module error | Dependencies have conflicting packages or module names | Remove duplicate JARs, reorganize module boundaries, or adjust dependencies. |
| `UnsupportedClassVersionError` | Bytecode compiled targeting a newer JDK than the runtime | Align build and runtime JDKs; set `--release` to the minimum supported runtime version. |
| Framework fails on reflective access | Missing `opens` declaration or module configuration | Open only the specific packages needed by verified frameworks instead of broad unguarded access. |

**Diagnostic order:** verify `java -version`/`javac -version` → inspect output directories → check command line and class/module names → verify all dependencies → check `requires`, `exports`, `opens` → run integration tests on the target deployment JDK. Avoid resolving every issue with flags that bypass JPMS encapsulation checks.

## 7. Bringing This Organization into Real Projects

When using Maven or Gradle, let the **build tool manage the classpath/module path and `target/`/`build/` directories**; manual `javac` commands in this lesson are mainly to make the underlying mechanics visible. An application module usually places `module-info.java` at the root of `src/main/java/`, with packages in subdirectories. For multi-module applications, separate modules into distinct projects/components, each with its own descriptor, and verify the build tool's compile/test/runtime configuration.

Recommended rules for Java 24 and newer JDK exercises:

1. **Give each example its own directory** with exact instructions for JDK version, build/run commands, and expected output.
2. **Separate source, libraries, and output:** `src/`, `libs/` (if needed), and `out/` or tool-managed build folders; never copy compiled output back into source folders.
3. **Keep version boundaries clear:** finalized APIs like `Gatherers` (Java 24+) work under both path models; preview/incubator APIs or version-dependent JVM flags must be verified against the target JDK. Do not add `--enable-preview` by default.
4. **Test on supported JDKs:** this example uses `--release 25` and should run in CI against the minimum Java 25 version plus a newer release if multi-version support is required. Java 24 should be a compatibility test target only when specifically justified.
5. **Choose classpath or module path based on actual modularization needs:** prioritize library compatibility, testability, clear structure, and JDK update policies. Capabilities such as the Class-File API, virtual thread improvements, AOT, or post-quantum cryptographic algorithms depend on **APIs, the runtime, and configuration**—they are not enabled merely by switching `-cp` to `-p`.

### Self-Check Questions

1. Why is `java -cp out/classes/com/example/cli com.example.cli.Main` wrong when the class was compiled to `out/classes/com/example/cli/Main.class`?
2. When module `com.example.cli` imports `com.example.shared.Batcher`, what declarations are required in the **two** `module-info.java` files?
3. If `library.jar` has no `module-info.class`, what differs between placing it on the classpath versus the module path? Why should you inspect its automatic module name?
4. If you compile with `--release 25` and run on JDK 24, what compatibility error can occur? When should `--release 24` be used, and what support-lifecycle considerations apply?

## 8. Official Sources for Cross-Checking When Upgrading JDKs

- [Oracle JDK 27 — `javac` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-cp`, `--module-source-path`, `--module-path`, `--module`, `--release`, and source/module lookup rules.
- [Oracle JDK 27 — `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): classpath, module path, module launcher, `--validate-modules`, `--show-module-resolution`.
- [Oracle JDK 25 — Class `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): `Gatherers` API available since **Java 24**, official `windowFixed` example.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): module structure, readability, exported APIs, and interaction with unnamed/automatic modules.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): verify current support status of non-LTS Java 24, Java 25 LTS, and later releases when making deployment decisions.

**Key takeaway:** **classpath** organizes classes by package root, whereas **module path** organizes code by named modules and their descriptors. Both remain valid mechanisms; directory layout, compile/run paths, bytecode versions, and dependencies must stay consistent for examples to work reliably.
