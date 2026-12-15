# Running Compact Source Files and Distinguishing Them from JEP 458 Multi-File Source Execution

## 1. Distinguishing Source Syntax from Launch Mechanism

In the **Compact Source Files** chapter of module `JAVA_VERSION_JAVA22`, the goal is to understand changes from the Java 22 era that remain useful when working with modern Java. When you see the command `java App.java`, ask two separate questions:

- **Which syntax is the file written in?** Does it have an explicit class declaration, or does it use a compact source file with `main` outside a class declaration?
- **How is the program launched?** Does the launcher compile the source to run immediately, or load previously compiled bytecode?

Compact source files reduce boilerplate when writing small programs. JEP 458's multi-file source-code execution mechanism helps the launcher locate and compile dependent source files. Both capabilities can be combined in the same program. [Oracle: compact source files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Dev.java: running programs from source code](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/).

## 2. Choosing the Right Version Milestones

| Capability | In Java 22 | Stable Baseline Used in This Lesson |
| --- | --- | --- |
| Directly running a single `.java` file | Already existed before Java 22 | Continue using |
| Automatically finding and compiling dependent sources under JEP 458 | Official feature since Java 22 | Java 22 and later |
| Implicitly declared classes and instance `main` of JEP 463 | Second preview | Use the official form of JEP 512 from Java 25 |

The name **compact source files** is the official name starting in Java 25. Because the requirement is to learn only knowledge that still applies, the main examples use Java 25 and later; Java 22 preview options appear only to explain how to run properly on that specific release. `public static void main(String[] args)` remains valid and useful. [Oracle: language features by release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).

Check the JDK your terminal is using:

```powershell
java --version
javac --version
```

If an IDE runs the code but the terminal reports an error, compare the JDK and language level of both environments before changing the code.

## 3. Running a Compact Source File

Create `Greeting.java`:

```java
void main(String[] args) {
    String name = args.length == 0 ? "ban" : args[0];
    System.out.println("Xin chao, " + name);
}
```

With JDK 25 or later, run in the directory containing the file:

```powershell
java Greeting.java Lan
```

Expected output:

```text
Xin chao, Lan
```

This is a compact source file because the method is written outside an explicit class declaration. The compiler still creates an implicit class containing the method; the program still runs on the JVM. Using `System.out.println` in the example keeps the same code snippet when comparing against Java 22. [Oracle: compact source files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).

On **JDK 22 specifically**, preview must be enabled:

```powershell
java --enable-preview --source 22 Greeting.java Lan
```

Do not use this command to ask newer JDKs to reproduce old previews. A preview is tied to its JDK release; when moving to a modern JDK, use the finalized language form. [Oracle: Java 22 preview features](https://docs.oracle.com/en/java/javase/22/language/preview-language-and-vm-features.html).

### Source-File Mode Still Includes a Compilation Step

With `java Greeting.java`, the launcher compiles the source in memory and then executes it. You do not need to run `javac` separately, and you do not receive `.class` files saved to disk for distribution. When using a path with spaces, wrap the path in quotes:

```powershell
java "H:\Java demos\Greeting.java" Lan
```

The path to the source file does not automatically change the program's working directory. [Oracle: source-file mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs).

### A Compact Source File Can Also Be Compiled Ahead of Time

On JDK 25 and later, you can choose the two-step workflow:

```powershell
javac Greeting.java
java Greeting Lan
```

In this approach, `javac` creates `Greeting.class`; the second command loads the compiled class. The commands `java Greeting.java Lan` and `java Greeting Lan` represent two different launch mechanisms. [Oracle: running compact source files](https://docs.oracle.com/en/java/javase/26/language/compact-source-files-instance-main-methods.html).

## 4. How Does the Launcher Select `main`?

In its official form from Java 25, a candidate `main` method returns `void`, does not have `private` access, and takes either `String[]` or no parameters. The method may be `static` or an instance method. If both valid parameter forms exist, the launcher prioritizes the form accepting `String[]`, even when no arguments are passed. [JLS 25, §12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4).

Standalone example `EntryChoice.java`:

```java
void main() {
    System.out.println("Khong tham so");
}

void main(String[] args) {
    System.out.println("So doi so: " + args.length);
}
```

```powershell
java EntryChoice.java
```

Expected output:

```text
So doi so: 0
```

If an instance `main` is selected, the launcher creates an object and then calls that method. A compact source file has a default no-argument constructor. When only one entry point is needed, declare a single `main` so readers do not have to analyze method selection rules. [Oracle: compact source file launch protocol](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html).

## 5. What Does JEP 458 Extend?

Starting from Java 22, the source launcher can find, compile, and load dependent source files according to package structure. This capability also works with programs that declare ordinary classes and `public static void main(String[] args)`; compact source syntax is not required. [Dev.java: multi-file source-code programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/).

| Question | Compact Source Files and Instance `main` | JEP 458 |
| --- | --- | --- |
| Primary impact | How source code is written and entry point is declared | How the launcher locates and runs dependent sources |
| Must omit class declaration? | May omit when using a compact source file | No |
| Must have multiple files? | No | Extension only comes into play when additional sources are needed |
| Can they be combined? | Compact file serves as the entry point | Launcher finds referenced helper classes |

The table above distinguishes the two concepts for reading examples: **compact source** describes the form of the code; **multi-file** describes the program organization handled by the launcher.

## 6. Combined Example: Compact File Calling a Class in a Package

Suppose there is a `demo` directory containing two files, with no precompiled bytecode and no module declaration:

```text
demo/
├── App.java
└── shop/
    └── pricing/
        └── PriceCalculator.java
```

Contents of `App.java`:

```java
import shop.pricing.PriceCalculator;

void main(String[] args) {
    int quantity = args.length == 0 ? 1 : Integer.parseInt(args[0]);
    long total = PriceCalculator.total(quantity);
    System.out.println("Tong tien: " + total + " VND");
}
```

Contents of `shop/pricing/PriceCalculator.java`:

```java
package shop.pricing;

public final class PriceCalculator {
    public static long total(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
        return 120_000L * quantity;
    }
}
```

From the `demo` directory, on JDK 25 or later:

```powershell
java App.java 3
```

Expected output:

```text
Tong tien: 360000 VND
```

Here, `App.java` demonstrates compact source syntax. Locating `shop/pricing/PriceCalculator.java` from the reference to `shop.pricing.PriceCalculator` demonstrates the launcher's multi-file capability. How packages map to directories is described in the [Java 22 launcher guide](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs).

Still using these two files, on **JDK 22**:

```powershell
java --enable-preview --source 22 App.java 3
```

The preview flag is needed for the compact source part of JEP 463. JEP 458 itself is already official in Java 22. The preview scope of JEP 463 is stated in the [Java 22 language guide](https://docs.oracle.com/en/java/javase/22/language/implicitly-declared-classes-and-instance-main-methods.html).

## 7. JEP 458 Also Runs Entry Points with Explicit Classes

Keep `PriceCalculator.java` and add `shop/cli/Main.java`:

```text
demo/
├── App.java
└── shop/
    ├── cli/
    │   └── Main.java
    └── pricing/
        └── PriceCalculator.java
```

Contents of the new file:

```java
package shop.cli;

import shop.pricing.PriceCalculator;

public class Main {
    public static void main(String[] args) {
        int quantity = args.length == 0 ? 1 : Integer.parseInt(args[0]);
        System.out.println("Tong tien: " + PriceCalculator.total(quantity) + " VND");
    }
}
```

From `demo`, using JDK 22 or later:

```powershell
java shop/cli/Main.java 3
```

The output is still `Tong tien: 360000 VND`. No preview flag is needed: this entry point uses already-stable syntax, and the multi-file launcher has been available since Java 22. Having `App.java` alongside it does not turn it into a second entry point for this run.

### How Is the Source Root Directory Deduced?

With the path `demo/shop/cli/Main.java` and the declaration `package shop.cli`, the launcher deduces the source root as `demo`. From there, it can locate `shop.pricing.PriceCalculator` at `demo/shop/pricing/PriceCalculator.java`. [Oracle: source root rules](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs).

In the compact file example, `App.java` does not declare a package, so the directory containing it is the source root for the illustrated structure. Therefore, place helper classes under their matching package directories beneath this directory.

Do not think of the launcher as a tool that scans and builds every file in a repository. With the directory tree above, the command specifies one launch file, and required sources are located via dependencies and the source root. This is a consequence of source-lookup rules, not configuring a Maven or Gradle project.

## 8. Arguments After the File Name Belong to the Program

Command structure:

```text
java [launcher options] <launch source file> [program arguments]
```

In `java App.java 3`, the value `3` is `args[0]`. Options such as `--class-path` must appear before the launch file. [Oracle: java command syntax](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#synopsis).

An easily misunderstood example, reusing `Greeting.java`:

```powershell
java Greeting.java Extra.java
```

The expected output is `Xin chao, Extra.java`: the string `Extra.java` is used by the program as the recipient's name. This command does not tell the launcher to compile two launch files. From the argument rule, it also follows that:

```powershell
java App.java shop/pricing/PriceCalculator.java
```

will cause the pricing example to try parsing the path string as a quantity and throw a `NumberFormatException`.

## 9. Dependent Sources and Precompiled Libraries

The source launcher can use JAR libraries supplied via the classpath. The example assumes the program uses APIs in two JARs already on disk, run from the directory containing `App.java` and `lib`:

```powershell
java --class-path "lib/library-a.jar;lib/library-b.jar" App.java 3
```

Windows uses `;` to separate classpath entries; Linux and macOS use `:`. The JARs must be prepared beforehand. Putting JARs on the classpath allows locating bytecode, whereas `import` only serves name referencing in source code. [Oracle: classpath option](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#standard-options-for-java), [JLS 25, §7.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5).

If the pricing tool needs a spreadsheet-reading library, adding an `import` will not automatically download that library. When managing versions and dependencies becomes part of the problem, move the project into Maven or Gradle.

## 10. Limitations to Know When Scaling a Program

### Compact Files Are Suitable as Entry Points

The implicit class of a compact file resides in the unnamed package, must have a candidate `main`, and cannot directly declare constructors. Helper methods in the file remain members of that class. When an entry point needs a package, switch to an explicit class like `shop.cli.Main`. [JLS 25, §8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8).

Therefore, do not extract `PriceCalculator.total` into a file with only top-level methods outside a class and expect to use it like a library. Keep helper classes clearly named with appropriate APIs.

### Source Execution Does Not Provide a Full Build Pipeline

Source-file mode disables annotation processing and does not provide a mechanism to pass all compiler options such as `-processor` or `-Werror`. [Oracle: source-file mode limitations](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs).

For applications that need code generation via annotation processors, automated test runs, JAR packaging, or building deployment artifacts, set up a corresponding build pipeline. Source execution is convenient for learning, trying APIs, and small tools; deployment artifacts should be built and verified separately.

## 11. Diagnosing by Symptom

| Symptom in the Examples | Check and Resolution |
| --- | --- |
| JDK 22 rejects `void main` outside a class | Use JDK 22 specifically with the preview flags in section 3, or move the example to JDK 25 or later |
| Cannot find `shop.pricing.PriceCalculator` | Verify the package declaration, the `shop/pricing/PriceCalculator.java` path, and the source root in section 7 |
| Added extra file names to the command and still get errors | Remove those file names from the arguments; let the launcher find sources via type references |
| `java Greeting` cannot find the class | Compile beforehand with `javac Greeting.java`, or use `java Greeting.java` to run from source |
| IDE runs it but terminal fails | Compare the JDK, classpath, and working directory |
| Code depends on generated classes but source execution fails | Use a build pipeline that includes the required code-generation step |

The steps above apply directly to the examples in this lesson; specific error messages may vary between JDKs.

## 12. Choosing How to Run Based on Your Needs

| Need | Choice |
| --- | --- |
| Quickly test an algorithm in a single file on JDK 25 or later | Write a compact source file, run `java FileName.java` |
| Split an exercise into a few packaged classes | Use proper package source layout and Java 22+ multi-file launcher |
| Want a short entry point while still separating logic | Combine a compact file with explicit helper classes |
| Need to inspect bytecode output before running | Use `javac`, then run the compiled class |
| Need dependency management, testing, code generation, and packaging | Use the project's build pipeline |

To verify for yourself that you have distinguished the two capabilities, explain the command `java App.java 3` using three points: what syntax `App.java` uses, where the helper class is located, and what value is passed to `main`. In the pricing example, the answers are respectively: a compact source file, the package-matching path under root `demo`, and the string `"3"`.
