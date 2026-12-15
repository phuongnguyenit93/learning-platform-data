# Positive and Compile-Negative Testing for `var` Cases

## 1. Lesson Focus: Verifying Java Rules, Not Only Looking at Passing Examples

Since **Java 10**, **JEP 286 — Local-Variable Type Inference** allows writing:

~~~java
var count = 10;
var title = "Java";
var numbers = java.util.List.of(1, 2, 3);
~~~

Here `var` does not mean the variable is dynamically typed. **`javac` infers the local variable's static type from its initializer**, and every subsequent use or assignment is still checked just as when writing explicit types.

Example:

~~~java
var value = 10;  // type int
value = 20;      // Valid
value = "ten";   // Compile error: String cannot be assigned to int
~~~

Under **"Compilation and Verification"**, the topic **"Positive and Compile-Negative Testing for `var` Cases"** requires distinguishing clearly:

- **Positive compile test:** a **valid** Java program/snippet must be **accepted** by the compiler. When it has `main`, you can also verify stdout and runtime behavior.
- **Negative compile test:** a Java snippet **intentionally violating the JLS** must be **rejected** by the compiler and emit an **ERROR** diagnostic. Being rejected as expected counts as a **PASS for the negative case**.
- **Compiler/tooling failure:** failing to launch `javac`, wrong classpath, unsupported `--release`, or lacking permission to write output are **test infrastructure failures**, not proof that the Java code violated a language rule.
- **Runtime test:** applies only to compiled sources; you cannot "run" a fixture designed to fail compilation.

This lesson prioritizes knowledge **still valid in Java 17/21/25/26**, clearly stating what belongs to Java 10 and what was added in Java 11. All examples work on modern JDKs; the lab suite was tested on **OpenJDK 24.0.2**.

### Target Outcomes

1. Explain that `var` is a **restricted type name**, not dynamic typing, and does not forbid all identifiers named `var`.
2. List the exact permitted locations for local `var`: blocks, basic `for`, enhanced `for`, and try-with-resources.
3. Write positive tests for primitives, `String`, `List`, generics, arrays, `final var`, and loops.
4. Write negative tests for untyped `null`, missing initializers, multiple declarators, bare array initializers, bracket pairs, and self-references.
5. Prove `var` is **not** valid as a field type, return type, ordinary method parameter, or catch parameter.
6. Distinguish lambda `var` added in **Java 11 (JEP 323)** from local `var` in **Java 10 (JEP 286)**.
7. Understand target typing for lambdas and method references, avoiding `var f = () -> ...`.
8. Verify the generic type inferred for `var list = new ArrayList<>()`.
9. Use `javac --release` to test exact version boundaries.
10. Run a Java 17+ harness using **`javax.tools.JavaCompiler`** and `DiagnosticCollector` across **18 positive and 18 negative cases**.
11. Assert compiler outcomes and diagnostics rather than hardcoding English error strings from a single JDK.
12. Isolate compile-fail fixtures from the main source set in CI.

## 2. When Is `var` Typed?

In:

~~~java
var number = 42;
var name = "Java";
var labels = java.util.List.of("A", "B");
~~~

the static types are `int`, `String`, and `List<String>`, respectively. The compiler inspects only the **initializer's type**, without analyzing subsequent assignments to pick a wider type.

~~~java
var amount = 1;      // int
amount = 2;          // OK
amount = 3.14;       // ERROR
~~~

If a variable must hold different `Number` values, declare the appropriate type:

~~~java
Number amount = 1;
amount = 3.14;       // OK
~~~

**`var` cannot replace `Object` everywhere.** An initializer's type may be a generic type, intersection type, anonymous class type, or other inferred type per the JLS; strict type-safety constraints still apply.

### 2.1. `var` Is a Restricted Type Name

`var` is a **restricted type name** in Java, not an ordinary keyword forbidden everywhere. That means both statements below are valid in local-variable positions:

~~~java
int var = 5;
var var = 10;
~~~

On the second line, the first `var` requests type inference and the second is the variable's identifier. This syntax is **valid, though discouraged** for readability. Therefore, a negative test claiming "naming a variable `var` fails compilation" is wrong about modern Java.

However, declaring a class or interface named with the restricted type name `var` is prohibited under type-naming rules. Always check the exact **syntactic position** rather than judging by the character sequence alone.

### 2.2. Local Type Inference Is Not a Keyword Permitted Everywhere

~~~java
class Example {
    var field = 1;                   // ERROR: field
    var result() { return 1; }       // ERROR: method return type
    void process(var parameter) {}   // ERROR: ordinary method parameter
}
~~~

When designing APIs, write explicit types for fields, parameters, and return types:

~~~java
class Example {
    private int field = 1;

    int result() {
        return field;
    }

    void process(int parameter) {
        field = parameter;
    }
}
~~~

Java 11's allowance of `var` in **lambda parameters** is a **distinct** rule from ordinary method parameters; do not generalize lambda parameter inference to regular methods.

## 3. Matrix of Positive Cases

| Case | Position / Meaning | Valid Source | Evidence to Check |
| --- | --- | --- | --- |
| P01 | Integer local | `var x = 42;` | Compiler infers `int`. |
| P02 | String local | `var text = "Java";` | Compiler infers `String`. |
| P03 | Generic `List` | `var xs = List.of("A", "B");` | `xs.get(0)` used as `String`. |
| P04 | Classic `for` | `for (var i = 0; i < 3; i++)` | Local inferred as `int`. |
| P05 | Enhanced `for` | `for (var s : List.of("A"))` | Element type `String`. |
| P06 | Try-with-resources | `try (var r = new StringReader("x"))` | `r` is an `AutoCloseable` resource. |
| P07 | `final var` | `final var n = 5;` | Infers `int` and forbids reassignment. |
| P08 | Typed array creation | `var arr = new int[]{1,2};` | Infers `int[]`. |
| P09 | Lambda `var` with target | `Function<String,Integer> f=(var s)->s.length();` | Valid since Java 11. |
| P10 | Multiple lambda `var`s | `BiFunction<...> f=(var a,var b)->a+b;` | No mixing parameter styles. |
| P11 | `var` as variable name | `var var = 10;` | Syntactically valid. |
| P12 | Explicit generic | `var xs=new ArrayList<String>();` | `ArrayList<String>`. |
| P13 | Diamond without generic target | `var xs=new ArrayList<>();` | `ArrayList<Object>` here; `get` returns `Object`. |
| P14 | Typed `null` cast | `var s=(String)null;` | Infers `String`; value may be `null`. |
| P15 | Targeted method reference | `Function<String,Integer> f=String::length;` | Valid. |
| P16 | Casted method reference | `var f=(Function<String,Integer>)String::length;` | Valid. |
| P17 | `--release 10` | `var x=1;` | Local `var` from Java 10. |
| P18 | `--release 9` control | `int x=1;` | Source valid even before Java 10. |

Do not accept a positive case merely because it "reported no syntax error"; when proving **the inferred type**, add a type-checked assignment:

~~~java
var strings = java.util.List.of("A", "B");
String first = strings.get(0); // verifies inferred type

var numbers = java.util.List.of(1, 2);
Integer firstNumber = numbers.get(0);
~~~

These two assignments force the compiler to verify the generic types, proving far more than simply compiling `var strings = ...`.

### 3.1. Basic `for` and Enhanced `for` Follow Different Rules

~~~java
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}

for (var s : java.util.List.of("A", "B")) {
    System.out.println(s);
}
~~~

In basic `for`, `var i = 0` is a local declaration with an initializer. In enhanced `for`, the loop variable receives elements from an array or `Iterable` on each pass, so you do not write `= ...` after `var s`. The JLS defines dedicated inference rules for enhanced `for`.

**Do not** take the rule "a local `var` without an initializer fails" and falsely conclude `for (var x : values)` is invalid.

### 3.2. Try-With-Resources

~~~java
try (var reader = new java.io.StringReader("x")) {
    System.out.println((char) reader.read());
}
~~~

The inferred type is `StringReader`, which implements `AutoCloseable`. Java closes the resource per try-with-resources.

By contrast, the following must be rejected:

~~~java
try (var count = 42) {
    System.out.println(count);
}
~~~

`int` is not `AutoCloseable`. This shows **a validly typed initializer is not enough** for a resource declaration; the resource position constraint must also hold.

### 3.3. `final var`

~~~java
final var list = new java.util.ArrayList<String>();
list.add("A"); // OK: mutating object
// list = new java.util.ArrayList<>(); // ERROR: final variable
~~~

`final` forbids reassigning the reference, not mutating the `ArrayList` instance.

## 4. Matrix of Mandatory Negative Cases

Each snippet below is **intentionally invalid**. In the lab in section 8, each case is compiled **separately** with expected outcome `REJECTED`.

| Case | Invalid Source | Violated Rule |
| --- | --- | --- |
| N01 | `var x;` | Local `var` missing initializer. |
| N02 | `var x = null;` | `null` lacks a suitable type for inference. |
| N03 | `var a=1,b=2;` | Multiple variable declarators with `var`. |
| N04 | `var a={1,2};` | Bare array initializer without explicit array type. |
| N05 | `var a[]=new int[2];` | Brackets on variable name forbidden with `var`. |
| N06 | `var a=a;` | Self-reference to variable inside its initializer. |
| N07 | `static var x=1;` | Cannot use `var` as a field type. |
| N08 | `static var make(){return 1;}` | Cannot use `var` as a return type. |
| N09 | `void f(var x){}` | Cannot use `var` for ordinary method parameters. |
| N10 | `var f=()->1;` | Lambda requires a target functional interface type. |
| N11 | `var f=String::length;` | Method reference requires a target type. |
| N12 | `(var a, String b)->a+b` | Cannot mix `var` with explicit types in one lambda parameter list. |
| N13 | `var xs=new ArrayList<>(); String x=xs.get(0);` | Diamond infers `Object`, cannot assign to `String`. |
| N14 | `catch(var e){}` | `var` is invalid for catch parameters. |
| N15 | `var x=1; x="text";` | `x` infers `int`, not dynamic. |
| N16 | `Function<String,Integer> f=var s->s.length();` | Lambda `var` requires parentheses `(var s)`. |
| N17 | `var x=1;` with `--release 9` | Java 9 lacks local-variable inference. |
| N18 | `Function<String,Integer> f=(var s)->s.length();` with `--release 10` | Lambda `var` appeared in Java 11. |

### 4.1. Constraints in JLS 14.4

For a local declaration using `var`, the current JLS requires:

- A single **variable declarator**.
- An initializer, except in specially specified positions such as enhanced `for`.
- No additional `[]` brackets on the declarator ID.
- No direct array initializer `{...}`.
- No self-reference to the variable being declared inside its initializer.
- The initializer's type must not be the **null type**, nor a poly expression lacking a target type such as an untyped lambda or method reference.

Corrected examples:

~~~java
// Wrong: var a = 1, b = 2;
var a = 1;
var b = 2;

// Wrong: var arr = {1,2};
var arr = new int[] { 1, 2 };

// Wrong: var x = null;
String x = null;
var y = (String) null; // compiles, though still risky for NPE on use
~~~

**Caution:** `var y=(String)null` is a positive compile test, yet `y.length()` throws `NullPointerException` at runtime. Compile-time type checks do not replace runtime safety tests.

### 4.2. Do Not Attach Array Brackets to `var`

~~~java
var[] a = new int[2];   // ERROR
var a[] = new int[2];   // ERROR
var a = new int[2];     // OK, infers int[]
var a = new int[]{1,2}; // OK, infers int[]
~~~

`var` stands for the **entire inferred type**, not an "element type" to which `[]` can be appended manually.

### 4.3. Lambdas and Method References Need a Target Type

~~~java
var f = () -> 42;                // ERROR
var g = String::length;         // ERROR

java.util.function.Supplier<Integer> f2 = () -> 42; // OK

java.util.function.Function<String, Integer> g2 =
        String::length;         // OK

var g3 =
        (java.util.function.Function<String, Integer>)
        String::length;         // OK
~~~

`JavaCompiler` cannot infer a unique functional interface solely from a lambda or method reference initializing a local `var`, because many interfaces could match. Once a target type is supplied, the compiler checks the signature properly.

### 4.4. Generic Types Do Not Change Retroactively from Later Usage

~~~java
var xs = new java.util.ArrayList<>();
xs.add("hello");

Object a = xs.get(0); // OK
String b = xs.get(0); // ERROR in this case
~~~

Here `var xs = new ArrayList<>()` lacks a `String` generic target type. The compiler infers `ArrayList<Object>`, so `get` returns `Object`. Calling `add("hello")` afterward **does not retroactively revise** the inferred generic type.

Two clear fixes:

~~~java
var xs1 = new java.util.ArrayList<String>();
String a = xs1.get(0);

java.util.List<String> xs2 = new java.util.ArrayList<>();
String b = xs2.get(0);
~~~

Both `get(0)` lines would throw `IndexOutOfBoundsException` if run on an empty list, yet they **compile cleanly**. Distinguish **compile-time type contracts** from runtime logic.

## 5. Distinguishing Java 10 and Java 11 with Negative/Positive Tests

**Java 10 — JEP 286:** local `var`.

**Java 11 — JEP 323:** allows `var` as **lambda formal parameter types** when a target functional interface exists; every parameter of the same lambda must use consistent syntax without mixing `var` with explicit or implicit parameters.

Valid in Java 11+:

~~~java
java.util.function.Function<String, Integer> length =
        (var text) -> text.length();

java.util.function.BiFunction<String, String, String> join =
        (var left, var right) -> left + right;
~~~

Invalid:

~~~java
java.util.function.BiFunction<String, String, String> bad1 =
        (var left, String right) -> left + right;

java.util.function.BiFunction<String, String, String> bad2 =
        (var left, right) -> left + right;

java.util.function.Function<String, Integer> bad3 =
        var text -> text.length();
~~~

Common pitfall:

~~~java
var f = (var text) -> text.length(); // still ERROR
~~~

`var` on lambda parameters **does not eliminate** the need for a target type on the **overall lambda expression**.

### 5.1. `--release` Proves Version Boundaries

On a JDK whose `javac` supports all corresponding releases:

~~~bash
javac --release 9 Example.java
javac --release 10 Example.java
javac --release 17 Example.java
~~~

If `Example.java` uses local `var`, release 9 must reject it; release 10 and release 17 accept it when the rest of the code is compatible.

If source uses `(var s)->...`, release 10 rejects it while release 17 accepts it.

**Do not conclude the compiler is buggy because "Java 24 supports `var` so Java 9 source must allow it too."** `--release` enforces the language/API compatibility contract of the requested release; running a newer compiler does not raise the project's source rules.

For newer JDKs with different supported `--release` sets, check `javac --help`. The lab below was verified specifically for **9, 10, and 17 on JDK 24.0.2**.

## 6. Standalone Positive Program: `VarPositive.java`

Create the file:

~~~java
import java.io.StringReader;
import java.util.List;
import java.util.function.BiFunction;
import java.util.function.Function;

public class VarPositive {
    public static void main(String[] args) throws Exception {
        var number = 10;
        var title = "Java";
        var values = List.of(1, 2, 3);
        var sum = 0;

        for (var value : values) {
            sum += value;
        }

        for (var i = 0; i < 2; i++) {
            sum += i;
        }

        try (var reader = new StringReader("Z")) {
            System.out.println("reader=" + (char) reader.read());
        }

        Function<String, Integer> length =
                (var text) -> text.length();

        BiFunction<Integer, Integer, Integer> add =
                (var a, var b) -> a + b;

        final var phrase = title + "-" + number;
        var array = new int[] { 4, 5 };
        int var = array[0];

        System.out.println("phrase=" + phrase);
        System.out.println("sum=" + sum);
        System.out.println("length=" + length.apply("abc"));
        System.out.println("add=" + add.apply(var, array[1]));
        System.out.println("typeSafety=" +
                (values.get(0) instanceof Integer));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 VarPositive.java
java VarPositive
~~~

**Stdout verified on JDK 24.0.2 with source release 17:**

~~~text
reader=Z
phrase=Java-10
sum=7
length=3
add=9
typeSafety=true
~~~

Why does it work?

- `reader=Z`: `StringReader.read()` returns the code point of `Z`, cast to `char`.
- `phrase=Java-10`: concatenates `"Java"` with integer `10`.
- `sum=7`: enhanced `for` sums `1+2+3=6`, basic `for` adds `0+1=1`.
- `length=3`: lambda targets `Function<String,Integer>`, `"abc".length()` equals 3.
- `add=9`: variable `var` holds `4`, `array[1]` holds `5`.
- `typeSafety=true`: first element of `List.of(1,2,3)` is an `Integer` at runtime; do not substitute `instanceof` for compiler type tests.

**Note:** This source uses `var` in lambda parameters, requiring source level **11+**; therefore it uses `--release 17` instead of `--release 10`. For Java 10, write `text -> text.length()` with an explicit target type.

## 7. Manual Negative Case: Verifying Exit Code and Diagnostics

Create **`BadNull.java`**:

~~~java
public class BadNull {
    public static void main(String[] args) {
        var x = null;
    }
}
~~~

Run:

~~~bash
javac --release 17 BadNull.java
~~~

Expected outcome: the compiler rejects the source because `var` cannot infer a type from `null` and returns a **non-zero exit code**. Do not run `java BadNull` as a runtime test; the source is designed not to compile.

**Do not assert a verbatim stderr string** like `cannot infer type for local variable` across all JDKs. Wording and error locations vary by compiler version, locale, vendor, and diagnostic formatting.

For shell commands in CI, verify that:

- The `javac` process actually ran.
- `--release` is right.
- Exit code is **non-zero** for intentionally invalid source.
- At least one diagnostic of kind **ERROR** was reported.
- The failure actually pertains to the fixture, not a missing file or broken classpath.

A negative fixture rejected because **the file was not found** proves nothing about `var` rules.

## 8. Automated 36-Case Compilation Test Suite Using `JavaCompiler`

**This is a standalone Java 17+ program compiled and run on JDK 24.0.2.**

Design highlights:

- Each case generates its own separate class source rather than touching existing `.java` files in the project.
- `SimpleJavaFileObject` supplies source from a `String`.
- `JavaCompiler.getTask` compiles one source with its specific `--release`.
- `DiagnosticCollector` confirms an `ERROR` diagnostic is present whenever compilation fails.
- Positive cases must compile; negative cases must be rejected. Only then does a case PASS.
- Generated `.class` files go into a temporary system directory and are cleaned up afterward.
- Does not rely on exact wording of any single `javac` build's error message.

Create **`VarCompileContractLab.java`**:

~~~java
import java.net.URI;
import java.nio.file.*;
import java.util.*;
import javax.tools.*;

public class VarCompileContractLab {
    record Case(String name, boolean shouldCompile,
                int release, String members) {}

    static class Source extends SimpleJavaFileObject {
        final String code;

        Source(String name, String code) {
            super(URI.create("string:///" + name + ".java"), Kind.SOURCE);
            this.code = code;
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return code;
        }
    }

    static boolean compiles(JavaCompiler compiler, Case c,
                            String className, Path dir) throws Exception {
        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager manager =
                compiler.getStandardFileManager(diagnostics, Locale.ROOT, null)) {
            var code = "class " + className + " { " + c.members() + " }";
            var sources = List.of(new Source(className, code));
            var options = List.of("--release",
                    Integer.toString(c.release()),
                    "-proc:none", "-d", dir.toString());

            boolean ok = Boolean.TRUE.equals(
                    compiler.getTask(null, manager, diagnostics,
                            options, null, sources).call());

            if (!ok && diagnostics.getDiagnostics().stream()
                    .noneMatch(d -> d.getKind() == Diagnostic.Kind.ERROR)) {
                throw new AssertionError("No ERROR diagnostic for " + c.name());
            }
            return ok;
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Run on a JDK, not a runtime without javac");
        }

        List<Case> tests = List.of(
            new Case("P01_local_int", true, 17,
                "static void f() { var x = 42; int y = x; }"),
            new Case("P02_local_string", true, 17,
                "static void f() { var text = \"Java\"; String s = text; }"),
            new Case("P03_list_inferred", true, 17,
                "static void f() { var xs = java.util.List.of(\"A\", \"B\"); String s = xs.get(0); }"),
            new Case("P04_basic_for", true, 17,
                "static void f() { for (var i = 0; i < 3; i++) { } }"),
            new Case("P05_enhanced_for", true, 17,
                "static void f() { for (var s : java.util.List.of(\"A\")) { String value = s; } }"),
            new Case("P06_try_resource", true, 17,
                "static void f() throws Exception { try (var reader = new java.io.StringReader(\"x\")) { reader.read(); } }"),
            new Case("P07_final_var", true, 17,
                "static void f() { final var count = 5; int x = count; }"),
            new Case("P08_array_creation", true, 17,
                "static void f() { var arr = new int[] { 1, 2 }; int n = arr[0]; }"),
            new Case("P09_lambda_var_java11plus", true, 17,
                "static void f() { java.util.function.Function<String,Integer> f = (var s) -> s.length(); }"),
            new Case("P10_lambda_two_var", true, 17,
                "static void f() { java.util.function.BiFunction<String,String,String> f = (var a, var b) -> a + b; }"),
            new Case("P11_identifier_named_var", true, 17,
                "static void f() { var var = 10; int n = var; }"),
            new Case("P12_explicit_generic", true, 17,
                "static void f() { var xs = new java.util.ArrayList<String>(); xs.add(\"X\"); String s = xs.get(0); }"),
            new Case("P13_diamond_object", true, 17,
                "static void f() { var xs = new java.util.ArrayList<>(); xs.add(\"X\"); Object s = xs.get(0); }"),
            new Case("P14_casted_null", true, 17,
                "static void f() { var s = (String) null; String x = s; }"),
            new Case("P15_typed_method_reference", true, 17,
                "static void f() { java.util.function.Function<String,Integer> f = String::length; }"),
            new Case("P16_method_ref_cast", true, 17,
                "static void f() { var f = (java.util.function.Function<String,Integer>) String::length; }"),

            new Case("N01_missing_initializer", false, 17,
                "static void f() { var x; }"),
            new Case("N02_null_type", false, 17,
                "static void f() { var x = null; }"),
            new Case("N03_multiple_declarators", false, 17,
                "static void f() { var a = 1, b = 2; }"),
            new Case("N04_array_initializer", false, 17,
                "static void f() { var a = { 1, 2 }; }"),
            new Case("N05_array_brackets", false, 17,
                "static void f() { var a[] = new int[2]; }"),
            new Case("N06_self_reference", false, 17,
                "static void f() { var a = a; }"),
            new Case("N07_field_type", false, 17,
                "static var x = 1;"),
            new Case("N08_method_return_type", false, 17,
                "static var make() { return 1; }"),
            new Case("N09_method_parameter", false, 17,
                "static void f(var x) { }"),
            new Case("N10_lambda_no_target", false, 17,
                "static void f() { var f = () -> 1; }"),
            new Case("N11_method_ref_no_target", false, 17,
                "static void f() { var f = String::length; }"),
            new Case("N12_mixed_lambda_types", false, 17,
                "static void f() { java.util.function.BiFunction<String,String,String> f = (var a, String b) -> a + b; }"),
            new Case("N13_diamond_wrong_assignment", false, 17,
                "static void f() { var xs = new java.util.ArrayList<>(); String s = xs.get(0); }"),
            new Case("N14_catch_parameter", false, 17,
                "static void f() { try { throw new Exception(); } catch (var e) { } }"),
            new Case("N15_inferred_type_not_dynamic", false, 17,
                "static void f() { var x = 1; x = \"text\"; }"),
            new Case("N16_lambda_var_without_parens", false, 17,
                "static void f() { java.util.function.Function<String,Integer> f = var s -> s.length(); }"),
            new Case("N17_java9_no_var", false, 9,
                "static void f() { var x = 1; }"),
            new Case("N18_java10_no_var_lambda", false, 10,
                "static void f() { java.util.function.Function<String,Integer> f = (var s) -> s.length(); }"),
            new Case("P17_java10_var", true, 10,
                "static void f() { var x = 1; int y = x; }"),
            new Case("P18_release9_explicit", true, 9,
                "static void f() { int x = 1; }")
        );

        Path tmp = Files.createTempDirectory("var-compile-contract-");
        int passed = 0;
        try {
            int index = 0;
            for (Case c : tests) {
                boolean actual = compiles(
                        compiler, c, "Fixture" + (++index), tmp);
                boolean pass = actual == c.shouldCompile();

                System.out.printf("%s %s (release=%d, actual=%s)%n",
                        pass ? "PASS" : "FAIL",
                        c.name(), c.release(),
                        actual ? "COMPILED" : "REJECTED");

                if (!pass) {
                    throw new AssertionError(
                            "Unexpected compilation result: " + c.name());
                }
                passed++;
            }
        } finally {
            try (var paths = Files.list(tmp)) {
                for (var file : paths.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(tmp);
        }

        System.out.println("summary=" + passed + "/" +
                tests.size() + " expectations matched");
    }
}
~~~

### 8.1. Compile and Run the Harness

~~~bash
javac -encoding UTF-8 --release 17 VarCompileContractLab.java
java VarCompileContractLab
~~~

**Verified output on JDK 24.0.2:**

~~~text
PASS P01_local_int (release=17, actual=COMPILED)
PASS P02_local_string (release=17, actual=COMPILED)
PASS P03_list_inferred (release=17, actual=COMPILED)
PASS P04_basic_for (release=17, actual=COMPILED)
PASS P05_enhanced_for (release=17, actual=COMPILED)
PASS P06_try_resource (release=17, actual=COMPILED)
PASS P07_final_var (release=17, actual=COMPILED)
PASS P08_array_creation (release=17, actual=COMPILED)
PASS P09_lambda_var_java11plus (release=17, actual=COMPILED)
PASS P10_lambda_two_var (release=17, actual=COMPILED)
PASS P11_identifier_named_var (release=17, actual=COMPILED)
PASS P12_explicit_generic (release=17, actual=COMPILED)
PASS P13_diamond_object (release=17, actual=COMPILED)
PASS P14_casted_null (release=17, actual=COMPILED)
PASS P15_typed_method_reference (release=17, actual=COMPILED)
PASS P16_method_ref_cast (release=17, actual=COMPILED)
PASS N01_missing_initializer (release=17, actual=REJECTED)
PASS N02_null_type (release=17, actual=REJECTED)
PASS N03_multiple_declarators (release=17, actual=REJECTED)
PASS N04_array_initializer (release=17, actual=REJECTED)
PASS N05_array_brackets (release=17, actual=REJECTED)
PASS N06_self_reference (release=17, actual=REJECTED)
PASS N07_field_type (release=17, actual=REJECTED)
PASS N08_method_return_type (release=17, actual=REJECTED)
PASS N09_method_parameter (release=17, actual=REJECTED)
PASS N10_lambda_no_target (release=17, actual=REJECTED)
PASS N11_method_ref_no_target (release=17, actual=REJECTED)
PASS N12_mixed_lambda_types (release=17, actual=REJECTED)
PASS N13_diamond_wrong_assignment (release=17, actual=REJECTED)
PASS N14_catch_parameter (release=17, actual=REJECTED)
PASS N15_inferred_type_not_dynamic (release=17, actual=REJECTED)
PASS N16_lambda_var_without_parens (release=17, actual=REJECTED)
PASS N17_java9_no_var (release=9, actual=REJECTED)
PASS N18_java10_no_var_lambda (release=10, actual=REJECTED)
PASS P17_java10_var (release=10, actual=COMPILED)
PASS P18_release9_explicit (release=9, actual=COMPILED)
summary=36/36 expectations matched
~~~

**Read the output accurately:** `PASS N02_null_type (actual=REJECTED)` means the compiler rejected `var x=null;` as expected, so **the test PASSED**. It does not mean the JVM "compiled the negative case."

### 8.2. Why Use `DiagnosticCollector`?

Merely checking `compiler.getTask(...).call() == false` is only a first step. The harness also verifies that a rejected compilation produced **`Diagnostic.Kind.ERROR`**. That lowers the risk of miscounting a test-runner runtime error as "the compiler rejected the source."

For stricter CI pipelines:

- Verify temporary directories can be created and the compiler is present in the JDK.
- Verify the exact JDK vendor/build and `--release`.
- Log diagnostic codes and line numbers so you can tell when a fixture failed for **a reason other than the `var` rule** under test.
- If pinning a specific `javac` build, you may assert that compiler's diagnostic code; do not treat it as a stable Java SE API across vendors.
- Maintain positive controls so you never mistake "every source fails to compile" for "the negative tests passed."
- Separate compiler-test fixtures from production code.

### 8.3. Why Does the Harness Use In-Memory Sources?

`SimpleJavaFileObject` supplies source as a `CharSequence`. Each test fragment is wrapped in its own class `Fixture1`, `Fixture2`, ...:

~~~java
var code = "class " + className + " { " + c.members() + " }";
~~~

Each snippet compiles independently without writing 36 `.java` files to disk. Benefits:

- A syntax error in a negative case never breaks running the remaining cases.
- No invalid Java source pollutes `src/main/java`.
- No custom packages or extra classpath needed, since fixtures use only JDK built-in APIs.
- Distinct `Fixture` names prevent class-name collisions.
- Test outcomes reflect the exact compiler result.

**Requirement:** Must run on a **JDK with a system Java compiler**; if `ToolProvider.getSystemJavaCompiler()` returns `null`, the test suite should fail as an environment error, not count it as a negative compilation PASS.

## 9. Contrasting Inferred Types with Runtime Errors

A compiler test verifies **types and source legality**, not exception-free runtime behavior.

Example:

~~~java
var s = (String) null; // Compiles
// s.length();        // Runtime NullPointerException
~~~

Or:

~~~java
var xs = new java.util.ArrayList<String>();
String first = xs.get(0); // Compiles, yet runtime may throw IndexOutOfBoundsException
~~~

Therefore, a practical test suite separates:

1. **Compile positive** — code is accepted.
2. **Compile negative** — code is rejected for violating a rule.
3. **Runtime unit tests** — logic behaves properly under concrete conditions.
4. **Static analysis / style review** — does `var` improve readability?
5. **Cross-release compiler tests** — code matches the target Java runtime/release.

### 9.1. Numeric Inference

~~~java
var ratioInt = 1 / 2;      // int with value 0
var ratioDouble = 1.0 / 2; // double with value 0.5
~~~

`var` does not alter integer division semantics. When testing inference on numeric expressions, inspect the **expression type and operators**, not what the author hoped for.

### 9.2. Anonymous Class Types and Non-Denotable Types

The JLS allows inferring certain types that are awkward to write explicitly, such as:

~~~java
var helper = new Object() {
    String hello() { return "Hello"; }
};
String s = helper.hello();
~~~

`var` can retain the inferred anonymous class type. This is an advanced scenario; in business code, expose clean APIs and avoid stuffing heavy logic into anonymous classes just because the compiler allows it.

### 9.3. Boundary of Style Guidelines

~~~java
var customer = service.findCustomerById(id);
~~~

This statement compiles, yet may lack clarity if the method name does not make the type obvious. In code reviews, explicit types can be preferred where clarity matters.

**Never classify merely unreadable code as a compile-negative test.** That is a **style/maintainability rule**, distinct from JLS legality.

## 10. Matrix by Source Release

| Snippet | Java 9 | Java 10 | Java 17 | Meaning |
| --- | --- | --- | --- | --- |
| `int x=1;` | Accepted | Accepted | Accepted | Control. |
| `var x=1;` | Rejected | Accepted | Accepted | JEP 286 from Java 10. |
| `Function<String,Integer> f=s->s.length();` | Accepted | Accepted | Accepted | Implicit lambda parameters from Java 8. |
| `Function<String,Integer> f=(var s)->s.length();` | Rejected | Rejected | Accepted | JEP 323 from Java 11. |
| `var f=()->1;` | Rejected | Rejected | Rejected | Missing target type. |
| `var x=null;` | Rejected | Rejected | Rejected | In Java 9 `var` didn't exist; in Java 10+ null type is disallowed. |

The "Rejected" column does not mean the **same diagnostic** across all releases. Java 9 does not recognize `var` as type inference, whereas Java 17 recognizes `var` yet rejects the `null` initializer. When asserting exact errors, specify the rule scope and compiler configuration.

## 11. Operating in CI/CD and Build Tools

### 11.1. Maven and Gradle

In real projects:

- Place **valid code** in standard production/test source sets with the exact compiler `release`.
- Keep **intentionally invalid code** in isolated fixtures or in-memory source tests so `compileJava` / `maven-compiler-plugin` does not fail up front.
- Run the harness via a test task that exits **non-zero** if any expectation fails.
- Pin the JDK toolchain in CI to control source compatibility and diagnostic behavior.
- Run both compile-negative and runtime-positive tests before merging when type-inference rules are critical.

No complex framework is needed to test a handful of rules. The pure Java SE harness in section 8 already captures the full verification logic.

### 11.2. Do Not Hardcode Error Messages

If a negative test asserts verbatim:

~~~text
error: cannot infer type for local variable x
~~~

it may break on another JDK that enforces the rule properly yet uses different phrasing, adds paths/lines/columns, or uses another locale.

A better check for this lesson is:

~~~text
Expected: REJECTED
Actual:   REJECTED
Diagnostic.Kind.ERROR exists: true
Result: PASS
~~~

If you need to test a specific diagnostic code, pin the exact `javac` version/vendor and document the test condition. That tests **compiler implementation**, not a general language contract.

### 11.3. One Negative Fixture Should Test One Rule

Avoid packing **5 errors** into one source and merely checking "compilation failed." The compiler might fail on an unrelated error instead of the rule you meant to test.

For instance, to test `var x=null`, do not also reference a nonexistent package, undeclared method, or unimported type. The lesson harness uses self-contained snippets isolating each rule cleanly.

### 11.4. Never Omit Positive Controls

If a compiler unexpectedly stops supporting `--release 9`, both release-9 cases would fail because of the option. Having `P18_release9_explicit` **compile cleanly** catches that environment error rather than letting `N17` falsely claim it proved a Java 9 rule.

Similarly, `P17_java10_var` proves the compiler accepts `var` at source 10, complementing `N18_java10_no_var_lambda`.

## 12. Common Misunderstandings

| Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| `var` turns Java into dynamic typing. | Type is inferred statically from initializer. | Test incompatible reassignment. |
| `var x;` is allowed like `int x;`. | `var` needs an initializer to infer a type. | Supply initializer or explicit type. |
| `var x=null` infers `Object`. | Null type is insufficient for inference. | `String x=null` or typed cast. |
| `var x={1,2}` creates `int[]`. | Bare array initializers are invalid here. | `new int[]{1,2}`. |
| `var x[]=...` is valid. | Bracket pairs are forbidden on declarator. | `var x=new int[2]`. |
| `var a=1,b=2` is valid. | Multiple declarators are forbidden. | Split declarations. |
| `var a=a` infers via self-reference. | JLS forbids self-reference in initializer. | Initialize independently. |
| `var` works for fields and return types. | Outside local inference scope. | Use explicit types. |
| `var` works in ordinary method params. | Only lambda formal params added in Java 11. | Explicit method parameter types. |
| Java 10 permits `(var s)->...`. | JEP 323 arrived in Java 11. | Check source release. |
| `var f=()->...` infers a default target type. | Lambdas require a functional interface target. | `Function<T,R> f=...`. |
| You can mix `var a, String b` in a lambda. | Mixing parameter forms is forbidden. | Use all `var` or all explicit types. |
| `ArrayList<>` with `var` uses later `add("x")` to infer `String`. | Inference ignores later assignments/usages. | `new ArrayList<String>()` or explicit target. |
| `var var=10` fails because "`var` is a keyword". | It is a restricted type name, allowing this identifier. | Test accurately; prefer clear names. |
| Any compile failure counts as negative PASS. | May be toolchain/classpath/I/O error. | Check diagnostics + positive controls. |
| Negative tests can run as Java programs. | Invalid source cannot execute. | Test with `javac` or `JavaCompiler`. |
| Passing runtime stdout proves another negative case rejected. | The two test types are independent. | Test both separately. |
| Every JDK emits the exact same error text. | Diagnostic text/version/locale varies. | Assert status/kind; pin compiler if testing codes. |
| JDK 24 compiler allows Java 24 features under `--release 9`. | `--release` enforces target source/API level. | Use exact target. |
| `var` always makes code cleaner. | Can obscure important types. | Review readability. |

## 13. Exercises and Answers

### Exercise 1 — Missing Initializer

~~~java
var x;
~~~

**Answer:** Negative; local `var` normally requires an initializer.

### Exercise 2 — Bare `null` vs. Casted `null`

~~~java
var a = null;
var b = (String) null;
~~~

**Answer:** The first line fails to compile; the second compiles and `b` infers `String`, though dereferencing it still throws `NullPointerException`.

### Exercise 3 — Arrays

~~~java
var values = {1, 2, 3};
~~~

**Answer:** Negative; fix to `var values = new int[]{1,2,3};`.

### Exercise 4 — Enhanced `for`

~~~java
for (var n : java.util.List.of(1,2)) {
    System.out.println(n);
}
~~~

**Answer:** Positive Java 10+, inferred from the `Iterable` element type.

### Exercise 5 — Field

~~~java
class X { var value = 5; }
~~~

**Answer:** Negative, because fields require explicit type declarations.

### Exercise 6 — Lambda Parameters

~~~java
java.util.function.Function<String,Integer> f =
        (var s) -> s.length();
~~~

**Answer:** Positive in Java 11+, negative under `--release 10`.

### Exercise 7 — Lambda Without Target

~~~java
var add = (a, b) -> a + b;
~~~

**Answer:** Negative; requires a target functional interface type, such as `BiFunction<Integer,Integer,Integer>`.

### Exercise 8 — Diamond

~~~java
var xs = new java.util.ArrayList<>();
String first = xs.get(0);
~~~

**Answer:** Negative, because `get` returns `Object` in this case.

### Exercise 9 — Changing Type on Reassignment

~~~java
var number = 10;
number = "ten";
~~~

**Answer:** Negative; `number` is `int`.

### Exercise 10 — Release 9

Why does `javac --release 9` reject `var x=1;` when `javac` is JDK 24?

**Answer:** Source language level is constrained to Java 9; LVTI appeared in Java 10.

### Exercise 11 — Identifier `var`

~~~java
var var = 10;
~~~

**Answer:** Positive in Java 10+ in a local position. Unclear variable names are not recommended.

### Exercise 12 — Catch

~~~java
try { throw new Exception(); }
catch (var e) { }
~~~

**Answer:** Negative; `var` is invalid for catch parameters.

### Exercise 13 — Method Reference

~~~java
var f = String::length;
~~~

**Answer:** Negative; requires target type `Function<String,Integer>`.

### Exercise 14 — `final var`

~~~java
final var n = 1;
n = 2;
~~~

**Answer:** Negative due to violating `final`, not because `final var` is invalid.

### Exercise 15 — Compiler Tool Failure

A negative fixture fails because `--release` is unsupported by the compiler. Does it count as PASS?

**Answer:** No. That is a toolchain failure. Use a positive control on the same release and a compatible JDK.

### Exercise 16 — Warnings

The compiler prints a warning yet returns compilation success. Did the negative test pass?

**Answer:** No. Warnings are not `ERROR` diagnostics, and the source compiled cleanly. Check compilation status and diagnostic kinds.

### Exercise 17 — Resource Type

~~~java
try (var n = 1) { }
~~~

**Answer:** Negative, because `int` does not implement `AutoCloseable`.

### Exercise 18 — CI

How do you include `var x=null` in CI without breaking normal Java compilation?

**Answer:** Keep the fixture outside source roots, run a separate `JavaCompiler`/test task, and assert compilation is `REJECTED`; never place invalid source in `src/main/java`.

## 14. QA Checklist

- [ ] Verified the module's exact Java source level.
- [ ] Distinguished Java 10 JEP 286 from Java 11 JEP 323.
- [ ] Included positive tests for local `var`, basic/enhanced `for`, arrays, generics, and `final var`.
- [ ] Included positive tests for lambda `var` at source level 11+.
- [ ] Included negative tests for missing initializer, null type, and multiple declarators.
- [ ] Included negative tests for array initializer, declarator brackets, and self-reference.
- [ ] Included negative tests for field, method return, ordinary method parameter, and catch parameter.
- [ ] Included negative tests for untargeted lambda, untargeted method reference, and mixed parameter types.
- [ ] Verified diamond inference and reassignment type mismatch.
- [ ] Included version-boundary tests for source 9 / source 10 / source 17.
- [ ] Included positive controls for each sensitive release.
- [ ] Checked actual compiler result with `JavaCompiler`/`javac`.
- [ ] Confirmed negative cases fail with at least one `ERROR` diagnostic.
- [ ] Did not rely on verbatim error text that varies across locales/vendors.
- [ ] Kept negative fixtures out of production compile roots.
- [ ] Used stdout/runtime assertions for runnable positive examples.
- [ ] Remembered `var` does not make Java's type system dynamic.
- [ ] Did not equate compilation pass with runtime null safety.
- [ ] Separated compiler tooling issues, source syntax, and type inference.
- [ ] Used current JDK version knowledge rather than outdated Java examples.
- [ ] Maintained readability when using `var` rather than forcing it everywhere.

## 15. Still-Applicable Official Documentation

1. [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` mechanism from Java 10.
2. [Oracle Java SE 25 — JLS 14.4 Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): single declarator, initializer, array initializer, self-reference, null type, and compiler inference.
3. [Oracle Java SE 25 — JLS 14.14 For Statements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14): basic `for` and enhanced `for`.
4. [Oracle Java SE 25 — JLS 14.20.3 try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3): resource declarations and `AutoCloseable`.
5. [OpenJDK JEP 323 — Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): lambda `var` from Java 11.
6. [Oracle Java SE 25 — JLS 15.27 Lambda Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27): functional-interface target typing and parameter syntax.
7. [Oracle Java SE 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): current guidance on `var` and restricted type names.
8. [Oracle Java SE 25 — JavaCompiler](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/JavaCompiler.html): compilation tasks in Java.
9. [Oracle Java SE 25 — DiagnosticCollector](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/DiagnosticCollector.html): collecting compiler diagnostics.
10. [Oracle Java SE 25 — SimpleJavaFileObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/SimpleJavaFileObject.html): in-memory Java sources.
11. [Oracle Java SE 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` and compiler options.
12. [OpenJDK JEP 286 FAQ](https://cr.openjdk.org/~briangoetz/jep-286/lvti-faq.html): type inference from initializers rather than subsequent assignments.

**Conclusion:** To perform **positive and compile-negative testing for `var`**, you must verify **both ACCEPTED and REJECTED** cases under JLS rules matching the **source release**. `var` is compile-time static type inference for local variables introduced in Java 10, not dynamic typing; `var` in lambda parameters was added only in Java 11. The Java 17+ suite in this lesson was verified with **36/36 expectations** on OpenJDK 24.0.2 alongside a deterministic runtime positive example. In CI, assert meaningful compiler outcomes and diagnostics rather than grepping error strings or waiting for runtime failures, and always keep intentionally invalid code out of the main source set.
