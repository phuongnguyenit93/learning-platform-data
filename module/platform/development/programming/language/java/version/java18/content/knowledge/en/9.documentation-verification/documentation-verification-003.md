# Compiling External Examples with `javac` to Catch Bad Imports, Types, and API Calls

## 1. Why Do External Snippets Still Need Compilation?

Starting in **Java 18**, JEP 413 introduced the Javadoc **`{@snippet}`** tag, which remains supported on modern JDKs. With an **external snippet**, you write the code in a separate file and reference the file or a named **region** from the API comment. This approach makes it easy to maintain the same example for both documentation and testing.

An important distinction: **the `javadoc` Standard Doclet neither compiles nor runs snippet code**. Javadoc processes tag syntax, resolves files/regions, applies markup, and generates HTML. A piece of code can be embedded in documentation even if it has Java type errors or calls a removed method. Therefore, the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module adds a verification step using **`javac` directly on the external snippet file**.

Three categories of errors caught early:

| Error category | Example | Common diagnostic |
| --- | --- | --- |
| Import / type name | Using `BigDecimal` while forgetting `import java.math.BigDecimal;`. | `cannot find symbol`. |
| Type mismatch | Passing a `String` to a parameter expecting `BigDecimal`. | `incompatible types`. |
| Invalid API call | Calling a non-existent method or using the wrong signature. | `cannot find symbol`, `method ... cannot be applied`. |

The goal of this lesson is to organize **a complete Java example class**, compile it against the API under development, learn how to read each error type, and integrate the check into CI. The material uses only features that remain valuable on modern JDKs, without relying on legacy or preview APIs.

## 2. Source Structure and Sample API

Use the following structure relative to the `demo/` project directory:

```text
demo/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── invoice/
                        ├── InvoiceCalculator.java
                        └── snippet-files/
                            └── InvoiceExample.java
```

`InvoiceCalculator.java` is the API file containing Javadoc comments. `InvoiceExample.java` holds the example to extract and will be compiled as ordinary Java source. The `snippet-files` directory has special meaning to Javadoc, yet **is not a Java package component**. Both files declare the same `package com.example.invoice;`.

Create `src/main/java/com/example/invoice/InvoiceCalculator.java`:

```java
package com.example.invoice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

/**
 * Computes invoice amounts.
 */
public final class InvoiceCalculator {
    private InvoiceCalculator() {
    }

    /**
     * Computes the total amount including tax, rounded to two decimal places.
     *
     * <p>Example:</p>
     * {@snippet class=InvoiceExample region=calculate}
     *
     * @param subtotal pre-tax amount, non-negative and non-null
     * @param taxRate tax rate in decimal form, non-negative and non-null
     * @return total amount including tax, rounded to two decimal places
     * @throws NullPointerException if either parameter is null
     * @throws IllegalArgumentException if either parameter is negative
     */
    public static BigDecimal totalWithTax(
            BigDecimal subtotal, BigDecimal taxRate) {
        Objects.requireNonNull(subtotal, "subtotal");
        Objects.requireNonNull(taxRate, "taxRate");
        if (subtotal.signum() < 0 || taxRate.signum() < 0) {
            throw new IllegalArgumentException("Values must not be negative");
        }
        return subtotal
                .multiply(BigDecimal.ONE.add(taxRate))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

The API signature:

```java
public static BigDecimal totalWithTax(
        BigDecimal subtotal, BigDecimal taxRate)
```

It requires **two `BigDecimal` arguments**, returns **`BigDecimal`**, and is declared `static`. `javac` can verify type compatibility, names, and accessibility. Correctness of the returned value is verified only by running the code or tests.

## 3. Compilable External Snippet Class

Create `src/main/java/com/example/invoice/snippet-files/InvoiceExample.java`:

```java
package com.example.invoice;

import java.math.BigDecimal;

/**
 * Executable example for InvoiceCalculator documentation.
 */
public final class InvoiceExample {
    private InvoiceExample() {
    }

    public static void main(String[] args) {
        // @start region=calculate
        BigDecimal subtotal = new BigDecimal("125.00");
        BigDecimal taxRate = new BigDecimal("0.08");
        BigDecimal total = InvoiceCalculator.totalWithTax(subtotal, taxRate);

        if (total.compareTo(new BigDecimal("135.00")) != 0) {
            throw new AssertionError("Unexpected total: " + total);
        }
        System.out.println(total);
        // @end region=calculate
    }
}
```

To `javac`, `// @start` and `// @end` are ordinary comments. To Javadoc, they define the excerpt extracted by:

```java
{@snippet class=InvoiceExample region=calculate}
```

Lines outside the region (including `package`, `import`, class declaration, and `main`) do not appear in the displayed snippet, yet **remain required when compiling the example class**. That is why extracting a few statements by themselves and running `javac` usually falls short: an excerpt is not necessarily a standalone Java compilation unit.

The example uses `new BigDecimal("0.08")` instead of `new BigDecimal(0.08)` to avoid introducing `double` representation inaccuracy into monetary calculations. `compareTo` checks numeric value without requiring identical scale as `equals` does. With an amount of 125.00 and a rate of 0.08, the expected output is **135.00**.

## 4. Compiling Both the API and the External File

### 4.1. Commands for POSIX Shells

Run in the `demo/` directory with **JDK 18 or later**:

```bash
javac -version
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/invoice/InvoiceCalculator.java \
  src/main/java/com/example/invoice/snippet-files/InvoiceExample.java
```

If successful, `javac` produces:

```text
build/classes/com/example/invoice/InvoiceCalculator.class
build/classes/com/example/invoice/InvoiceExample.class
```

### 4.2. Equivalent Commands on Windows PowerShell

```powershell
javac -version
New-Item -ItemType Directory -Force -Path build\classes | Out-Null
javac --release 18 -encoding UTF-8 -d build\classes src\main\java\com\example\invoice\InvoiceCalculator.java src\main\java\com\example\invoice\snippet-files\InvoiceExample.java
if ($LASTEXITCODE -ne 0) {
    throw "Example compilation failed"
}
```

The PowerShell snippet intentionally puts the whole `javac` command on one line for easy copying. On success, the tool usually prints no message; the result is **exit code 0**. On a compilation error, `javac` prints a diagnostic containing file, line, and cause, and returns a non-zero exit code.

### 4.3. Explanation of Options

| Element | Role |
| --- | --- |
| `--release 18` | Checks target Java SE 18 language, class file, and API compatibility. Choose a release supported by the current JDK. |
| `-encoding UTF-8` | Specifies source encoding to avoid encoding differences across machines. |
| `-d build/classes` | Specifies the output directory, organizing classes by Java package. |
| Both `.java` paths | Ensures `javac` processes both the API class and the example class. |
| Exit code 0 / non-zero | Reliable signal for CI to know whether the compile step passed or failed. |

If the library only uses APIs up to Java 18, `--release 18` is a useful compatibility check. If newer APIs are used, choose the appropriate release level. Running modern JDK's `javac` with default settings alone does not prove Java 18 compatibility.

## 5. Reproducing Three Error Types Caught by the Compiler

The experiments below all start from `InvoiceExample.java` in Section 3. **Change only the requested lines, re-run the exact `javac` command from Section 4, and restore the file to its original state** before moving to the next experiment. Detailed diagnostics may vary across JDK versions.

### 5.1. Import Error: Type Name Not Recognized

In the example file, delete:

```java
import java.math.BigDecimal;
```

while keeping:

```java
BigDecimal subtotal = new BigDecimal("125.00");
```

**Expected:** `javac` reports `cannot find symbol` wherever `BigDecimal` is used. Java automatically finds types in the current package and `java.lang`, but does not automatically import `java.math`.

Part of a typical diagnostic:

```text
error: cannot find symbol
        BigDecimal subtotal = new BigDecimal("125.00");
        ^
  symbol:   class BigDecimal
```

**Fix:** add back `import java.math.BigDecimal;` or use the fully qualified name `java.math.BigDecimal`. If misspelled as `import java.math.BigDecimall;`, `javac` can report an error right on the import declaration.

For classes from third-party libraries, distinguish **missing import** from **missing dependency on the classpath**. Adding an import does not make a library appear. When you encounter `package ... does not exist`, check the package name and the path to the JAR or module containing the class.

### 5.2. Type Error: Passing a String Instead of a Decimal

Restore the import, then replace the `subtotal` declaration and call with:

```java
String subtotal = "125.00";
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal total = InvoiceCalculator.totalWithTax(subtotal, taxRate);
```

**Expected:** the compiler rejects the call because `totalWithTax` expects `BigDecimal` for its first parameter, whereas `subtotal` is `String`. The message may read `incompatible types: String cannot be converted to BigDecimal` or explain that the actual arguments do not match the signature.

The string `"125.00"` looks numeric yet has type `String`. Fix it by constructing an object of the expected type:

```java
BigDecimal subtotal = new BigDecimal("125.00");
BigDecimal total = InvoiceCalculator.totalWithTax(subtotal, taxRate);
```

Another case of the same nature is assigning the return value to the wrong type:

```java
int total = InvoiceCalculator.totalWithTax(subtotal, taxRate);
```

Here the `BigDecimal` return type is incompatible with `int`. Type errors can occur in **input variables, passed arguments, intermediate expressions, or receiving variables**.

### 5.3. API Call Error: Method Not Present in Contract

Restore the properly typed declarations and change:

```java
BigDecimal total = InvoiceCalculator.calculateTotal(subtotal, taxRate);
```

**Expected:** `javac` reports it cannot find method `calculateTotal(BigDecimal, BigDecimal)`. The provided API only exposes `totalWithTax(BigDecimal, BigDecimal)`.

Fix to:

```java
BigDecimal total = InvoiceCalculator.totalWithTax(subtotal, taxRate);
```

When an API evolves, renaming a method, changing parameter order or types, removing an overload, changing visibility, or turning a `static` method into an instance method can all break older examples. Including the example file in `javac` surfaces these mismatches at build time.

### 5.4. How to Read Compiler Diagnostics

| Representative message | Area to inspect |
| --- | --- |
| `cannot find symbol: class ...` | Imports, class name spelling, package, dependencies. |
| `package ... does not exist` | Package name, classpath/module path, JAR containing the type. |
| `incompatible types` | Argument type, target variable type, or mismatched expression. |
| `cannot find symbol: method ...` | Method name, signature, and compiled API version. |
| `method ... cannot be applied to given types` | Argument count/types do not match existing overloads. |
| `non-static method ... cannot be referenced from a static context` | Calling an instance method using `static` syntax. |

Always inspect the **file path, line number, caret position, required type, and actual type**. One initial error can trigger cascading errors; for instance, a missing `BigDecimal` causes subsequent lines to fail name resolution. Fix the root error first and recompile.

## 6. Compiling the Example File Separately from the API via Classpath

For small projects, compiling both files together is simple and less error-prone. Library projects may compile the API first and then compile examples to check compatibility against the freshly built API classes.

Example on Bash:

```bash
mkdir -p build/api-classes build/example-classes

javac --release 18 -encoding UTF-8 -d build/api-classes \
  src/main/java/com/example/invoice/InvoiceCalculator.java

javac --release 18 -encoding UTF-8 \
  -cp build/api-classes -d build/example-classes \
  src/main/java/com/example/invoice/snippet-files/InvoiceExample.java

java -cp "build/api-classes:build/example-classes" \
  com.example.invoice.InvoiceExample
```

On Windows, classpath entries are separated by **semicolons `;`**, for example:

```powershell
java -cp "build\api-classes;build\example-classes" com.example.invoice.InvoiceExample
```

`-cp` (or `--class-path`) tells `javac` and `java` where to find classes and dependency JARs on the regular classpath. Without `build/api-classes` in the second compile step, the compiler cannot locate `InvoiceCalculator`.

Mistakes to avoid:

1. **Compiling only the API file:** `javac ... InvoiceCalculator.java` succeeding does not prove `InvoiceExample.java` is valid if the example file was never processed.
2. **Pointing classpath to an older API:** when examples are checked against a JAR from before an API edit, the build produces misleading results. Always compile against the same source revision or commit.
3. **Assuming an import supplies a dependency:** `import com.vendor.Library;` does not produce a JAR. You must declare the actual dependency to the compiler.
4. **Expecting build tools to compile `snippet-files` automatically:** some tools do not treat this hyphenated directory as an ordinary Java source tree. Configure a dedicated source set or compile task for example files.
5. **Using classpath unconditionally for modular projects:** if the project uses `module-info.java` and JPMS, configure `--module-path` and module sources according to your layout.

`javac` can locate additional source files via source path in certain configurations. For API documentation, prefer **explicitly listing example files or verifying which sources the build actually processed**, so no snippet is silently skipped.

## 7. After Compiling: Running Code and Generating Javadoc

Run the example class (after using the combined compile command in Section 4):

```bash
java -cp build/classes com.example.invoice.InvoiceExample
```

Expected output:

```text
135.00
```

If the API returns an incorrect amount while keeping the same signature, `javac` will not catch it. `AssertionError` ensures the execution step fails when the sample input produces an unexpected result. To verify the broader contract, add unit tests for null, negative numbers, boundary values, and rounding rules.

Next, generate Javadoc:

```bash
javadoc -d build/docs \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/com/example/invoice/InvoiceCalculator.java
```

Open `build/docs/com/example/invoice/InvoiceCalculator.html` and confirm that `totalWithTax` renders **the exact `calculate` region**. Javadoc markers must not appear as sample code; `package`, `import`, and `main` declarations outside the region must not be pulled in.

| Step | Verifies well | Does not automatically verify |
| --- | --- | --- |
| `javac` with API + snippet file | Java syntax, imports, types, signatures, and visibility. | Correct runtime behavior and proper region display. |
| `java` or unit tests | Behavior on the tested cases. | Whether the documentation region exists. |
| `javadoc` | Snippet tags, files, regions, markup, and doclet-checked doc issues. | Whether external classes compile or run correctly. |
| HTML inspection | Published output shows the intended excerpt without missing or extra lines. | API behavior across all inputs. |

`-Xdoclint:all -Werror` increases documentation build strictness but **does not add compilation of external snippets**.

## 8. Applying the Workflow in CI

```mermaid
flowchart TD
    A["Edit API or external snippet"] --> B["javac: compile API + snippets"]
    B --> C{"Compilation succeeded?"}
    C -- "No" --> D["Fix imports, types, calls, dependencies"]
    C -- "Yes" --> E["java / tests: verify behavior"]
    E --> F{"Results right?"}
    F -- "No" --> G["Fix logic or expectations"]
    F -- "Yes" --> H["javadoc: check tags and regions"]
    H --> I{"Docs generated cleanly?"}
    I -- "No" --> J["Fix paths, markers, or Javadoc"]
    I -- "Yes" --> K["Review HTML and accept change"]
    D --> B
    G --> E
    J --> H
```

On a POSIX shell, a minimal CI command sequence:

```bash
set -eu
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/invoice/InvoiceCalculator.java \
  src/main/java/com/example/invoice/snippet-files/InvoiceExample.java

java -cp build/classes com.example.invoice.InvoiceExample

javadoc -d build/docs -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/com/example/invoice/InvoiceCalculator.java
```

`set -e` stops the script if any command returns a non-zero exit code; `set -u` flags references to unset shell variables. In real CI, pin the JDK version, ensure API and snippet sources come from **the same commit**, avoid stale class files from prior builds, and save logs to distinguish compile, runtime, and documentation errors clearly.

### Practice Questions

1. Delete the `BigDecimal` import and compile. Which type name fails to resolve? Which line does the error report?
2. Change `subtotal` to a `String` containing `"125.00"`. Explain why `javac` rejects it even though the string holds valid numeric text.
3. Change the call to `InvoiceCalculator.calculateTotal(...)`. How do you check the exact signature of the API?
4. Remove `InvoiceExample.java` from the `javac` command, then deliberately break an import in the example. Why does compiling the API alone fail to catch it?
5. Compile the snippet with `-cp` pointing to a directory lacking `InvoiceCalculator.class`. Distinguish this error from a wrong method name error.
6. Keep all types and calls intact, yet change the tax formula to return an incorrect amount. Which step catches an error that compilation alone misses?

## 9. Official References

- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): snippet feature introduced in Java 18.
- [Oracle Javadoc Guide — Snippets (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): external snippets, `snippet-files`, named regions, and *Testing Snippets*.
- [The javac Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `-encoding`, `-d`, `-cp`, source path, and compilation configuration.
- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): formal rules for `{@snippet}`.

**Remember:** An external snippet can render cleanly in Javadoc while still having wrong imports, wrong types, or invalid API calls. To verify those, you must **compile the example file itself** with `javac` against the API under development; then verify behavior by executing the code and verify the documentation with `javadoc`.
