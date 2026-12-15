# Writing `void main()` and Choosing Valid `main` Signatures in Java 24

## 1. Objectives and Feature Status

In traditional Java, a program typically starts with `public static void main(String[] args)` inside an explicit class. **Java 24** expands how entry points can be written: the `main` method can be an **instance method** (without `static`), can take no parameters, and does not need to be declared `public`. At the same time, a **simple source file** can contain `void main()` directly at the file level without writing an enclosing `class`.

This is **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)** in Java 24, designed for learning Java, writing short programs, prototypes, and small utilities. Within the `JAVA_VERSION_JAVA24` module, this feature is part of exploring the new JDK alongside Stream Gatherers, the Class-File API, virtual threads, AOT, and post-quantum cryptography; each feature group has its own standardization status.

> **Status as of November 2026:** The `void main()` syntax and compact source files are **not obsolete**. They became a **permanent feature in Java 25** under **JEP 512 — Compact Source Files and Instance Main Methods**, with a few adjustments to the I/O API. When **targeting Java 24**, you still must enable preview on JDK 24 itself; when **targeting Java 25 or later**, preview is no longer needed for this finalized feature. Java 24 is an older **non-LTS** release; for long-lived projects, choose a supported JDK (such as JDK 25 LTS) and test compatibility.

| Aspect | Java 24 | Java 25 and later |
| --- | --- | --- |
| Official name | **Simple Source Files and Instance Main Methods** | **Compact Source Files and Instance Main Methods** |
| Status | JEP 495, **Fourth Preview** | JEP 512, **permanent** since Java 25 |
| Instance `void main()`, `void main(String[] args)` | Available with preview enabled | Available directly |
| `main` written outside an explicit `class` | Available with preview enabled; compiler generates implicit class | Available directly; continues to use implicit class |
| Simplified I/O | `java.io.IO`, methods such as `println(...)` implicitly static-imported in simple source files | `java.lang.IO`; use `IO.println(...)` or an explicit static import, methods are **no longer** auto-imported |
| Recommendation for examples run across JDKs | `System.out.println(...)` | `System.out.println(...)` |

## 2. Understanding `main`, `class`, and Simple Source Files Correctly

### Classic Form Remains Valid

```java
public class HelloClassic {
    public static void main(String[] args) {
        System.out.println("Chào từ main cổ điển!");
    }
}
```

This remains the right choice for traditional codebases, tools that must support older JDKs, or projects with strict entry-point conventions. **Java 24 does not remove this style**. For the snippet above, no preview flag is needed because no preview feature is used.

### New Form in Java 24: A File with Only `void main()`

Create the file **`HelloSimple.java`**:

```java
void main() {
    System.out.println("Chào từ Java 24!");
}
```

Here:

- `void` is the required return type for a launchable `main` method.
- `main()` takes no parameters; unlike `main(String[] args)`, it does not need to accept command-line arguments.
- There is no `static`, so it is an **instance method**; the launcher creates an instance of the class before calling `main()`.
- There is no `class HelloSimple { ... }` wrapper, yet Java **still uses a class**. The compiler generates an **implicitly declared class** for the source file.
- The implicit class belongs to the **unnamed package**, is `final`, has a no-argument constructor, and cannot be referenced directly by name in Java source code.

Do not confuse this with a standalone "top-level function" as in other languages: in Java, this `main` is still a method of a class.

### Running `HelloSimple.java` with JDK 24

Check the compiler and runtime:

```shell
java -version
javac -version
```

Both commands must use **JDK 24** for the following preview examples. **Method A: run directly from the source file** (source-file mode, compiled in memory):

```shell
java --enable-preview --source 24 HelloSimple.java
```

Output:

```text
Chào từ Java 24!
```

**Method B: compile then run**:

```shell
javac --enable-preview --release 24 HelloSimple.java
java --enable-preview HelloSimple
```

`--enable-preview` enables preview language features. `--release 24`/`--source 24` sets the language/API version during compilation, while `java --enable-preview` enables execution of preview bytecode. For `.java` files, the source-execution command on JDK 24 can be shortened to `java --enable-preview HelloSimple.java`, since the launcher infers the current source release. In this guide, `--source 24` is written explicitly to help learners distinguish the two execution modes.

**Do not use JDK 25/26 to compile "Java 24 preview" by passing `--enable-preview --release 24`:** the compiler only enables preview features for the **current JDK version**. If using JDK 25 or later, compile using that version's language and APIs.

### Same Example on Standardized Java 25

On **JDK 25**, keep the exact same content in `HelloSimple.java`, and run it simply:

```shell
java HelloSimple.java
```

Or:

```shell
javac HelloSimple.java
java HelloSimple
```

The JDK 25 commands omit `--enable-preview` **because this specific feature has been finalized**, which does not imply that other preview features in JDK 25 are standardized.

## 3. Launchable `main` Signatures Allowed in Java 24

To be selected as a **launchable main method**, a method must simultaneously satisfy:

1. Exact name `main` and **return type `void`**.
2. Either **0 parameters** or **1 parameter of type `String[]`** (can be written `String...` using varargs syntax).
3. Access level is `public`, `protected`, or **package-private** (no access modifier); **`private` is not allowed**.
4. Can be **`static` or instance**. An instance method can only run if the launcher can instantiate the object using an accessible no-argument constructor.

All combinations below are valid entry-point signatures in **Java 24 with preview enabled**. Each row is **a separate method**, not meant to be declared all together in the same class.

| Signature | Kind | Valid as entry point? |
| --- | --- | --- |
| `public static void main(String[] args)` | Static, accepts arguments | Yes; also the classic form |
| `public static void main(String... args)` | Static, varargs | Yes; equivalent to `String[]` parameter |
| `static void main(String[] args)` | Static, package-private | Yes |
| `protected static void main()` | Static, no parameters | Yes |
| `public static void main()` | Static, no parameters | Yes |
| `public void main(String[] args)` | Instance, accepts arguments | Yes |
| `protected void main(String... args)` | Instance, varargs | Yes |
| `void main(String[] args)` | Instance, package-private | Yes |
| `public void main()` | Instance, no parameters | Yes |
| `protected void main()` | Instance, no parameters | Yes |
| `void main()` | Instance, package-private | Yes |
| `private void main()` | Instance, private | **No** |
| `private static void main(String[] args)` | Static, private | **No** |
| `int main()` | Wrong return type | **No** |
| `void main(String name)` | Wrong parameter type | **No** |
| `void main(Object[] values)` | Wrong parameter type | **No** |

**Remember:** `String... args` and `String[] args` have the same method signature at the parameter-type level, so you **cannot** declare both as overloads in the same class. The parameter name `args` can be replaced with another name, such as `arguments`; `throws Exception` is also allowed in a `main` declaration.

### Example of Instance `main` Inside an Explicit Class

Create **`Greeting.java`**:

```java
class Greeting {
    private final String message = "Xin chào!";

    void main(String[] args) {
        String who = args.length > 0 ? args[0] : "Java 24";
        System.out.println(message + " " + who);
    }
}
```

Run with **JDK 24**:

```shell
javac --enable-preview --release 24 Greeting.java
java --enable-preview Greeting "Lập trình viên"
```

Output:

```text
Xin chào! Lập trình viên
```

This case **has a `class` declaration**; the expanded part is the `void main(String[] args)` signature without `public static`. Do not conflate "instance main" with "simple source file": they can be used independently.

## 4. When Multiple `main` Methods Exist, Which One Does Java Call?

In Java 24, the launch method selection rule **prioritizes parameter count/type**:

1. If a `main(String[] args)` (or `main(String... args)`) candidate is found, **select that method**.
2. If no candidate accepting `String[]` exists, look for a **no-argument** `main()`.
3. If no valid candidate exists, the launcher reports an error.
4. When the selected method is `static`, invoke it directly; when it is an instance method, instantiate the object and then invoke the method.

**There is no rule to "always prefer static over instance".** The method accepting `String[]` is selected even if the other `main()` method is `static`.

For example, **`MainPriority.java`**:

```java
static void main() {
    System.out.println("main() không tham số");
}

void main(String[] args) {
    System.out.println("main(String[]): " + args.length + " đối số");
}
```

Run with JDK 24:

```shell
java --enable-preview --source 24 MainPriority.java one two
```

Output:

```text
main(String[]): 2 đối số
```

The launcher does not call `static void main()` in the example above, because the candidate with a `String[]` parameter takes precedence. When writing lessons for beginners, **declare only one `main`** so the intent is clear.

### Instance `main` Requires an Accessible No-Argument Constructor

With a **simple source file**, the compiler automatically generates the implicit class along with a no-argument constructor, so the usual `void main()` case works out of the box. With an **explicit class**, an instance `main` must be able to use a **no-argument** constructor with `public`, `protected`, or package-private access.

Example **`BadConstructor.java`**:

```java
class BadConstructor {
    BadConstructor(String value) {
        System.out.println(value);
    }

    void main() {
        System.out.println("Không khởi chạy được bằng instance main.");
    }
}
```

This code can compile, but the launcher cannot invoke `main()` because the class **only has a constructor taking `String`**. Fix it by adding a suitable no-argument constructor, or use `static main` if no object state is needed:

```java
class GoodConstructor {
    GoodConstructor() {
    }

    void main() {
        System.out.println("Khởi chạy thành công.");
    }
}
```

## 5. What Else Can a Simple Source File Contain?

Besides `main`, a simple source file can declare **fields, methods, and nested classes/types**; all belong to the implicit class, not standalone global declarations.

Create **`CounterDemo.java`**:

```java
int counter = 0;

void add(int amount) {
    counter += amount;
}

void main(String[] args) {
    int step = args.length == 0 ? 1 : Integer.parseInt(args[0]);
    add(step);
    add(step);
    System.out.println("counter = " + counter);
}
```

```shell
java --enable-preview --source 24 CounterDemo.java 3
```

Output: `counter = 6`. The implicit class holds state `counter` and method `add(...)`; the instance `main` accesses these members directly.

Some limits to remember:

- A compact/simple file must have a **valid launchable method**; it cannot contain only fields or arbitrary methods without `main`.
- Do not declare `package ...;` in a simple source file; the implicit class belongs to the unnamed package.
- You cannot explicitly declare a constructor using the implicit class name or call `new HelloSimple()` in Java code, because the implicit class name cannot be referenced directly from source code.
- As the application grows, you can move the member declarations into an **explicit `class`** (keeping `import` statements outside the class) to clarify the API, namespace, module structure, and testability.

## 6. Enabling Preview Properly in IDEs and Build Tools

If a lesson requires **specifically Java 24**, you must align the **compiler**, **language level**, and **runtime**:

| Environment | Minimum configuration to verify |
| --- | --- |
| **IntelliJ IDEA** | Project/Module SDK uses **JDK 24**; language level **24 (Preview)**; add `--enable-preview` to Run/Debug VM options if the IDE does not add it automatically; sync build config if using Maven/Gradle. |
| **Eclipse IDE** | Select JDK 24 in Installed JREs/JRE System Library, Java compiler compliance **24**, and enable preview features; Run Configuration uses JDK 24 with `--enable-preview`. |
| **Visual Studio Code** | Java extension and project runtime must recognize JDK 24; if running `java` directly in terminal, use the commands in Section 2; if using Run/Debug, configure JVM preview in the appropriate launch configuration and check compiler options. |
| **Maven/Gradle** | Configure JDK 24, source/release **24**, and pass `--enable-preview` for both **compile** and **run/test**; do not enable it only on the application VM. |

Example illustrating the core compiler and runtime options:

```text
Compiler: javac --enable-preview --release 24 ...
Runtime:  java  --enable-preview ...
```

For Java 25 LTS or newer supported JDKs, use **normal** mode for `void main()` and compact source files. Do not enable preview across the board just to run a feature that is already finalized; preview is only for other JEPs that genuinely require it.

## 7. Common Errors and Verification

| Symptom | Explanation | Solution |
| --- | --- | --- |
| File-level `void main()` reports syntax error on JDK 24 | Preview is not enabled or IDE compiler uses a different JDK | Verify `javac -version`, enable `--enable-preview --release 24`, and align language level. |
| `Preview features are not enabled` | `--enable-preview` is missing at compile time or run time | Enable **both sides**; Run Configuration may differ from terminal. |
| `Main method not found` or equivalent message | `main` signature is `private`, wrong return/parameter type, or no candidate exists | Check the signature table in Section 3; use a valid `void main()` or `void main(String[] args)`. |
| Instance `main` fails to launch despite valid signature | No accessible no-argument constructor | Add a suitable no-argument constructor or change `main` to `static`. |
| Both `main()` and `main(String[])` exist, but execution differs from expectations | Selection rule prioritizes the method taking `String[]` | Keep one entry point or follow the selection order in Section 4. |
| `println("...")` runs on Java 24 but fails on Java 25 | Implicit static import of `java.io.IO` in preview is gone in JEP 512 | Use `System.out.println(...)` for multi-version code, or `IO.println(...)` with `java.lang.IO` on JDK 25+. |
| `java --enable-preview` on a newer JDK won't run preview bytecode compiled by JDK 24 | Preview bytecode is only compatible with the Java version that compiled it | Recompile source on the target JDK; check JEP 512 changes and retest. |
| Running Java 24 code on JDK 23/older JDK | Compiler/runtime does not support Java 24 version or preview features | Install JDK 24 to test the preview, or move source to a currently supported version. |

**Quick self-check exercise:** Create three separate files: (1) only `void main()`, (2) an explicit class with `void main(String[] args)`, (3) a class with both `static void main()` and `void main(String[])`. Run them on JDK 24 with `--enable-preview` and predict which method gets called; then verify via output. Repeat on JDK 25 with non-preview commands to see that the feature is standardized.

## 8. When to Choose Which Form?

- **`void main()` in a compact/simple source file:** well suited for exercises, Java 24 API demos, single-file utilities, and quick test programs; use `System.out.println` if you need compatibility when upgrading from Java 24 to Java 25+.
- **`void main(String[] args)`:** choose when you want command-line arguments without the `public static` boilerplate; the class can be explicit or implicit.
- **`public static void main(String[] args)`:** still appropriate for projects that must run on older JDKs, existing framework/tool configurations, or team conventions.
- **Large, long-lived applications:** declare explicit class/module structures, set the JDK and `--release` level in the build tool, pick a supported JDK, and run tests on the target runtime.

## Official Documentation

1. [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): feature scope in Java 24.
2. [Oracle Java 24 — Simple Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): implicit classes, `main` invocation, and automatic imports.
3. [Oracle JLS 24 — Simple Source Files and Instance main Methods (Fourth Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html): definition of **candidate main** and selection order in `12.1.4`.
4. [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) and [The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): how to enable preview in compile, runtime, and source-file modes.
5. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) and [Oracle Java 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): permanent feature starting in Java 25, differences in `java.lang.IO`.
