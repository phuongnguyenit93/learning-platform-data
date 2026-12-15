# Testing `var` Expressions with JShell on a Suitable JDK — Java 10

**Category:** Compilation and Verification.  
**Main topic:** Using **JShell** to experiment with local-variable type inference (`var`), inspect the compiler-inferred types, catch invalid cases, and compare against compiling real Java 10 source files.

**`var` was introduced in Java 10 under JEP 286 (*Local-Variable Type Inference*)**. It is a **reserved type name** usable in local variable declarations with suitable initializers; it is not a dynamic data type, does not convert types dynamically at runtime, and cannot replace every type position. **JShell** is the interactive *Read–Evaluate–Print Loop* tool introduced in **JDK 9**, able to accept individual Java snippets, immediately compile/evaluate them, and display what type each variable received. To test **Java 10 semantics** specifically on a newer JDK, pass **`-C--release=10`** to JShell when that compiler still supports release 10.

**Special Note — only currently applicable knowledge:** This workflow remains valid on modern JDKs. Installing an out-of-support JDK 10 for production use is not recommended. Commands and examples here were verified on **Zulu/OpenJDK 24.0.2** with Java compiler target 10; accordingly, this document states clearly what is proven by **Java 10 compiler mode**, without claiming the executing JVM itself is Java 10.

**Key takeaway:** `var count = 10` infers **`int`**, not `Object` or a mutable runtime type. Entering `count = "hello"` afterward is rejected by the compiler. JShell does allow re-entering `var count = "hello"` to *replace a variable snippet*; that is **REPL redefinition**, not a Java variable dynamically changing type.

## 1. Which JDK Should You Use and Why?

Run in the terminal you plan to study in:

~~~bash
java -version
javac -version
jshell --version
~~~

Use a **vendor-supported, updated JDK** and ensure `java`, `javac`, and `jshell` all point to the same installation. A minimal JRE or runtime image may lack `jshell` or `javac`; that is not a flaw in `var` syntax.

| Environment | Result to Remember |
| --- | --- |
| **JDK 9** | JShell exists, yet Java language level 9 **does not support `var` from JEP 286** |
| **JDK 10** | Supports `var` directly in JShell; historical release milestone |
| **JDK 11+** | Local `var` remains valid; adds newer syntax and APIs |
| **Newer JDK + `jshell -C--release=10`** | Tells JShell's compiler to enforce **Java 10 semantics/source/APIs** if the JDK still supports that release |
| **`javac --release 10`** | Used on **`.java` files** to verify Java 10 source/API and target bytecode |
| **JVM running JShell on a newer JDK** | Remains the currently running JDK, **does not become a Java 10 runtime** |

Current `jshell` documentation defines `-C` as passing compiler options. To launch:

~~~bash
jshell --feedback verbose -C--release=10
~~~

`--feedback verbose` simply makes the tool explain variable/expression creation more clearly; it does not alter type rules. `-C--release=10` is what sets the compiler target.

**Syntax note:** For JShell use **`-C--release=10`**; for `javac` use **`--release 10`**. These are not interchangeable forms of the same command, and launcher options cannot be typed at the `jshell>` prompt.

If you encounter `release version 10 not supported`, inspect `javac --help` and `jshell --help` and select a JDK with a matching compiler target. Do not simply drop the option and claim the lesson was still verified at source level Java 10.

## 2. How Does JShell Work with "Snippets"?

Inside a JShell session, you can enter **expressions, statements, variable declarations, methods, classes, and imports** without writing a `public static void main`.

For example, at the JShell prompt:

~~~java
var count = 42;
var name = "Linh";
var ratio = 1.5;
~~~

Then enter the **JShell command**:

~~~text
/vars
~~~

Key type information shown by `/vars`:

~~~text
int count = 42
String name = "Linh"
double ratio = 1.5
~~~

These are the **inferred static types**:

- `42` is `int`, so `count` is `int`.
- `"Linh"` is `String`, so `name` is `String`.
- `1.5` is a `double` literal, so `ratio` is `double`.

`var` **does not box values into `Object` by default**, nor does it implicitly box `int` into `Integer`. To inspect a boxed runtime class in a demo expression, you can cast via `Object`:

~~~java
System.out.println(((Object) count).getClass().getSimpleName());
~~~

Stdout:

~~~text
Integer
~~~

That proves only that casting `int` to `Object` triggers boxing to an `Integer` reference. **It does not change `count`'s static type**, which remains `int`.

### Related JShell Commands

~~~text
/vars
/list
/list -all
/methods
/types
/imports
/reset
/exit
~~~

Lines starting with `/` are **JShell commands**, not Java code. `/vars` lists **name/type/value** of active variables; `/list` shows source and snippet IDs; `/list -all` also includes rejected/replaced snippets. `/reset` drops user-entered snippets and re-initializes the session per startup configuration; `/exit` quits.

### Do Not Rely on `$1` IDs

If you enter a bare expression:

~~~java
2 + 3
~~~

JShell creates a **scratch variable** such as `$1` or another index. Indices depend on snippet order and session state, making them unsuitable as assertions in automated exercises. When deterministic stdout is desired, write:

~~~java
System.out.println("result=" + (2 + 3));
~~~

Output:

~~~text
result=5
~~~

## 3. `var` Infers from the Right-Hand Expression

Examples you can test interactively:

~~~java
var size = 100;
var title = "Java 10";
var words = java.util.List.of("An", "Binh");
var count = words.size();
/vars
~~~

Key inferred types shown:

~~~text
int size = 100
String title = "Java 10"
List<String> words = [An, Binh]
int count = 2
~~~

Equivalent static declarations in a Java program:

~~~java
int size = 100;
String title = "Java 10";
java.util.List<String> words = java.util.List.of("An", "Binh");
int count = words.size();
~~~

**Takeaway:** `var` does not "search for the best common type across later statements." The compiler picks the type **immediately at initialization** from the right-hand expression. Subsequent assignments and method calls must conform to that chosen type.

### The Compiler Checks Static Type, Not Runtime Class Guesses

~~~java
Object obj = "hello";
var same = obj;
~~~

Here `same` has static type **`Object`**, because the initializer is `obj`, which was declared as `Object`. Even though the runtime value is a `String`, the compiler rejects `same.length()`. An explicit type or cast is needed.

Conversely:

~~~java
var text = "hello";
System.out.println(text.length());
~~~

Stdout:

~~~text
5
~~~

The compiler knows `text` is `String`. That is the advantage when the initializer clarifies the value's type.

## 4. Testing Generic Type Inference and the Diamond Operator

In JShell:

~~~java
var strings = java.util.List.of("a", "b");
var typed = new java.util.ArrayList<String>();
var inferred = new java.util.ArrayList<>();
/vars
~~~

Notable types:

~~~text
List<String> strings = [a, b]
ArrayList<String> typed = []
ArrayList<Object> inferred = []
~~~

**Why does `inferred` infer `ArrayList<Object>`?** With `new ArrayList<>()`, there is no generic target type written on the left-hand side, so the diamond operator resolves to `Object` here. `var` takes that initializer's type as-is. It **does not guess that you intend to add `String`s later**.

If you want a list of strings:

~~~java
var typedNames = new java.util.ArrayList<String>();
java.util.List<String> asList = new java.util.ArrayList<>();
~~~

The second form also lets you expose the interface contract `List` rather than the concrete `ArrayList` implementation.

**JShell observation:** In actual testing, `var inferredObject = new ArrayList<>()` appeared in `/vars` as `ArrayList<Object>`. Checking only `inferredObject.getClass()` would hide the generic argument due to **type erasure**.

### An Unmodifiable Collection Is Not Caused by `var`

~~~java
var items = java.util.List.of("x", "y");
~~~

`List.of` returns an **unmodifiable list** per the `List.of` API contract (Java 9+). Calling `items.add("z")` compiles because the type is `List<String>`, then throws `UnsupportedOperationException` at runtime. `var` is not what made the list immutable.

## 5. Complete JShell Script — Valid `var` Examples

To reproduce the experiment easily, create **`var-lab.jsh`** with this exact content. This is a **JShell script** containing snippets and JShell commands, not a Java class file with `main`.

~~~java
import java.util.*;

var number = 10;
var label = "Java 10";
var names = List.of("An", "Binh");
var set = new HashSet<String>();
set.add("alpha");

var inferredObject = new ArrayList<>();
inferredObject.add("text");
var numbers = new int[]{1, 2, 3};
var twice = (java.util.function.IntUnaryOperator) (x -> x * 2);

System.out.println("number-is-Integer=" +
        (((Object) number) instanceof Integer));
System.out.println("names-count=" + names.size());
System.out.println("set-has-alpha=" + set.contains("alpha"));
System.out.println("diamond-element-object=" +
        (inferredObject.get(0) instanceof Object));
System.out.println("array-sum=" +
        java.util.Arrays.stream(numbers).sum());
System.out.println("twice(7)=" + twice.applyAsInt(7));

int total = 0;
for (var n : numbers) total += n;
System.out.println("foreach-sum=" + total);

try (var reader = new java.io.StringReader("ok")) {
    System.out.println("reader-first=" + (char) reader.read());
}

/vars
/list
/exit
~~~

Run from the directory containing the file:

~~~bash
jshell --feedback normal -C--release=10 var-lab.jsh
~~~

**Eight `System.out.println` lines verified on JShell 24.0.2 with target Java 10:**

~~~text
number-is-Integer=true
names-count=2
set-has-alpha=true
diamond-element-object=true
array-sum=6
twice(7)=14
foreach-sum=6
reader-first=o
~~~

Besides those eight lines, `/vars` and `/list` **also print additional output**. Under `/vars`, types include:

~~~text
int number = 10
String label = "Java 10"
List<String> names = [An, Binh]
HashSet<String> set = [alpha]
ArrayList<Object> inferredObject = [text]
int[] numbers = int[3] { 1, 2, 3 }
IntUnaryOperator twice = ...
int total = 6
~~~

The `...` on the `twice` line represents an **unstable lambda object representation across runs**, not literal text. JShell also creates `$N` IDs for `set.add(...)` and `inferredObject.add(...)`; **do not hardcode scratch IDs or lambda identity strings** when matching output.

### Quick Verification Breakdown

- `number-is-Integer=true`: casting `int number` to `Object` boxes it to `Integer`.
- `names-count=2`: `List.of` contains the two strings.
- `set-has-alpha=true`: `HashSet<String>` contains the inserted element.
- `diamond-element-object=true`: the inserted element is a non-null `Object`; verify the **variable's generic type** via `/vars`, not from this line alone.
- `array-sum=6` and `foreach-sum=6`: two ways of summing `1, 2, 3`.
- `twice(7)=14`: lambda takes target type `IntUnaryOperator` and doubles `7`.
- `reader-first=o`: `StringReader` reads first character `'o'`; try-with-resources closes the reader automatically.

**Learning characteristic of JShell:** a script consists of independent snippets without wrapping everything in one method. When moving code into `.java` files, variable scope and class/method structure follow standard Java rules.

## 6. Valid Positions for `var` in Java 10

| Declaration Position | Example | Java 10 |
| --- | --- | --- |
| Local variable in method/block | `var count = 3;` | **Yes** |
| `for` initializer | `for (var i = 0; i < 3; i++) ...` | **Yes** |
| Enhanced `for` | `for (var name : names) ...` | **Yes** |
| Try-with-resources | `try (var in = new StringReader("a")) {...}` | **Yes** |
| Local `final` | `final var price = 100;` | **Yes** |
| Missing initializer | `var number;` | **No** |
| Class field | `class C { var x = 3; }` | **No** |
| Method return type | `var read() {...}` | **No** |
| Method parameter | `void f(var x) {...}` | **No** |
| Multiple variables in one declaration | `var a = 1, b = 2;` | **No** |
| `var` in lambda parameters | `(var a, var b) -> ...` | **Not in Java 10**; added in Java 11 |

**Note:** JShell allows `var x=1` as a **top-level variable snippet**. That does not grant permission to use `var` as a field inside a regular Java class. For example, `class C { var x=1; }` is rejected inside JShell with a Java 10 compiler.

### Using `var` in Enhanced For and Try-With-Resources

~~~java
var numbers = new int[]{2, 4, 6};
int sum = 0;
for (var n : numbers) sum += n;
System.out.println("sum=" + sum);
~~~

Stdout:

~~~text
sum=12
~~~

Reader example:

~~~java
try (var reader = new java.io.StringReader("AB")) {
    System.out.println("first=" + (char) reader.read());
}
~~~

Stdout:

~~~text
first=A
~~~

`StringReader` is inferred from `new StringReader(...)`. Try-with-resources closes the resource automatically because `reader` is `AutoCloseable`, **not because of `var` itself**.

### `final var` Does Not Make an Object Immutable

~~~java
final var names = new java.util.ArrayList<String>();
names.add("one"); // Valid
~~~

The `names` variable itself cannot be reassigned, yet the list object remains mutable. Do not confuse a **`final` reference** with an immutable collection.

## 7. Rejected Expressions — Testing in JShell

Create **`invalid-vars.jsh`**. The top lines are **intentionally invalid** to practice reading compiler diagnostics:

~~~java
var nothing = null;
var notInitialized;
var fn = x -> x + 1;
var methodRef = String::trim;
var values = {1, 2, 3};
var a = 1, b = 2;
class InvalidField { var property = 1; }
int invalidParameter(var n) { return n; }
java.util.function.BinaryOperator<String> glue =
        (var a, var b) -> a + b;

var cleanArray = new int[]{1, 2, 3};
System.out.println("good-array-length=" + cleanArray.length);

var goodOp = (java.util.function.IntUnaryOperator) (n -> n + 1);
System.out.println("good-lambda=" + goodOp.applyAsInt(4));

/vars
/exit
~~~

Run:

~~~bash
jshell --feedback normal -C--release=10 invalid-vars.jsh
~~~

**Negative cases verified on JShell 24.0.2:**

| Invalid Snippet | Cause | Fix |
| --- | --- | --- |
| `var nothing = null` | `null` provides no inferable type here | `String nothing = null` or `var nothing = (String) null` |
| `var notInitialized;` | `var` requires an initializer | Provide an initializer expression |
| `var fn = x -> x + 1` | Lambda needs a **target functional interface** | Use `IntUnaryOperator fn = ...` or cast to target type |
| `var methodRef = String::trim` | Method reference needs a target type | Use `Function<String,String> ref = String::trim` |
| `var values = {1,2,3}` | Bare array initializer needs type context | `var values = new int[]{1,2,3}` |
| `var a = 1, b = 2` | `var` disallows compound declarations | Split into two declarations |
| `class InvalidField { var property=1; }` | Fields cannot use `var` | Write explicit type, e.g., `int property` |
| `int invalidParameter(var n)` | Method parameters cannot use `var` | Write explicit parameter type |
| `BinaryOperator<String> glue=(var a,var b)->...` | Java 10 lacks `var` in lambda parameters | Write `(a,b)->...` or use Java 11+ source level if permitted |

The valid lines below still run, and the two `System.out.println` lines print:

~~~text
good-array-length=3
good-lambda=5
~~~

**Important:** JShell **continues executing subsequent snippets after a compiler error**. In testing, this file still causes `jshell` to exit with code **0** even though multiple snippets were rejected. Never treat a script's exit code alone as proof that all `var` expressions succeeded.

### Why Does Casting Make the Lambda Valid?

Invalid:

~~~java
var adder = x -> x + 1;
~~~

Valid because it has a **target type**:

~~~java
var adder = (java.util.function.IntUnaryOperator)
        (x -> x + 1);
~~~

In real code, it is usually clearer to write directly:

~~~java
java.util.function.IntUnaryOperator adder = x -> x + 1;
~~~

**Principle:** lambda expressions and method references are **poly expressions** — they require a target type context to be interpreted, so you cannot write a bare `var` expecting the compiler to pick an arbitrary functional interface.

## 8. Distinguishing Java 10 `var` from Java 11 Lambda Parameters

**JEP 286** (Java 10) applies to local variables. **JEP 323** (Java 11) allows `var` in formal parameters of implicitly typed lambdas:

~~~java
java.util.function.BinaryOperator<String> concat =
        (var left, var right) -> left + right;
~~~

This snippet is **not Java 10**. Under JDK 24 JShell with `-C--release=10`, the compiler rejects it with a diagnostic like:

~~~text
var syntax in implicit lambdas are not supported in -source 10
~~~

That **does not mean** Java 10 rejects:

~~~java
var concat = (java.util.function.BinaryOperator<String>)
        (left, right) -> left + right;
~~~

In the second example, `var` is **local-variable type inference**, while the lambda parameters omit `var`; the cast supplies the target type. Never teach JDK 11+ syntax as Java 10 simply because a default modern JShell accepts it.

## 9. Distinguishing Java 10 APIs from Newer JDK APIs: `String.isBlank()`

`String.isBlank()` was added in **Java 11**. The following is invalid when targeting Java 10:

~~~java
var newer = " ".isBlank();
~~~

Create **`release-api.jsh`**:

~~~java
var newer = " ".isBlank();
System.out.println("after-api-test=true");
/exit
~~~

Run two **separate** sessions:

~~~bash
jshell --feedback normal -C--release=10 release-api.jsh
jshell --feedback normal release-api.jsh
~~~

**Results verified on JDK 24.0.2:**

- **Session with `-C--release=10`:** the compiler **rejects** `isBlank()` with a diagnostic like `cannot find symbol: method isBlank()`.
- **Default JDK 24 JShell session:** the snippet is **accepted**, because the API exists in JDK 24.
- **Both sessions** still print `after-api-test=true` and exit with code **0**; JShell still runs the subsequent `println` even when the prior snippet failed.

**Conclusion:** `-C--release=10` enforces **source/API level** when supported by the compiler; it does not spin up a Java 10 JVM. If an actual application must support a specific runtime, add matching runtime tests.

## 10. Is `var` Dynamic Typing? Testing Reassignment vs. Redefinition

In JShell:

~~~java
var value = 10;
value = "text";
~~~

The second command is rejected: **`String` cannot be assigned to `int`**. `value`'s type was fixed by the compiler at its initial declaration.

Now enter **a new declaration**:

~~~java
var value = "text";
System.out.println("after-redefinition=" + value.toUpperCase());
~~~

Verified stdout:

~~~text
after-redefinition=TEXT
~~~

`/vars` now shows `String value = "text"`. This is **JShell's snippet redefinition feature**; inside a Java method, you cannot redeclare a local variable with the same name in the same scope this way. Do not mistake this for dynamic typing.

In the same experiment, run:

~~~java
var maybe = (String) null;
System.out.println("cast-null=" + (maybe == null));
~~~

Stdout:

~~~text
cast-null=true
~~~

`var maybe = null;` is rejected, whereas **`(String)null` has type `String`**, making the second case valid. When comparing runs, inspect `/list -all` to view rejected or replaced snippets.

## 11. Compiling Real Java 10 Code, Not Just JShell

A complete program avoids confusion caused by JShell-specific top-level scope and redefinition. Create **`Java10VarDemo.java`**:

~~~java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntUnaryOperator;

public class Java10VarDemo {
    static String run() throws Exception {
        var number = 10;
        var names = List.of("An", "Binh");
        var values = new ArrayList<String>();
        values.add("text");

        var loose = new ArrayList<>();
        loose.add("anything");

        int result = 0;
        for (var n : new int[]{1, 2, 3}) result += n;
        for (var index = 0; index < 2; index++) result += index;
        try (var reader = new StringReader("ok")) {
            result += reader.read();
        }
        var handler = (IntUnaryOperator) (x -> x * 2);

        return "number=" + number
                + ";names=" + names.size()
                + ";typedLength=" + values.get(0).length()
                + ";inferredObject=" + (loose.get(0) instanceof Object)
                + ";sum=" + result
                + ";handler=" + handler.applyAsInt(7);
    }

    public static void main(String[] args) throws Exception {
        System.out.println(run());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 Java10VarDemo.java
java Java10VarDemo
~~~

**Exact stdout verified on JDK 24:**

~~~text
number=10;names=2;typedLength=4;inferredObject=true;sum=118;handler=14
~~~

**Arithmetic breakdown:** enhanced for sums `1+2+3=6`, basic `for` adds `0+1=1`, and `StringReader.read()` returns character code `'o' = 111`. Total `6+1+111=118`. `handler.applyAsInt(7)=14`. `List.of` has 2 elements, `"text"` has length 4.

**Why this cross-check helps:** JShell lets you iterate rapidly on snippets, while `javac --release 10` on a real source file confirms the code **genuinely complies with Java 10 syntax and APIs** without leaning on REPL variable redefinition. Runtime execution still uses the JVM invoked by `java`.

## 12. Automated Verification with `jdk.jshell` Instead of Only Reading Stdout

To let a pipeline verify programmatically whether **a snippet is valid or rejected**, the JDK provides module **`jdk.jshell`**. `JShell.eval(String)` returns `SnippetEvent` instances, letting you inspect `Snippet.Status.VALID`, `REJECTED`, diagnostics, and the variable's type via `VarSnippet.typeName()`.

Create **`JsApiContractTest.java`**:

~~~java
import java.util.List;
import jdk.jshell.JShell;
import jdk.jshell.Snippet;
import jdk.jshell.SnippetEvent;
import jdk.jshell.VarSnippet;

public class JsApiContractTest {
    static SnippetEvent one(JShell shell, String source) {
        List<SnippetEvent> events = shell.eval(source);
        if (events.size() != 1) {
            throw new AssertionError(
                    "Unexpected events for " + source);
        }
        return events.get(0);
    }

    static void expectType(JShell shell, String source,
                           String expectedType) {
        SnippetEvent event = one(shell, source);
        if (event.status() != Snippet.Status.VALID
                || !(event.snippet() instanceof VarSnippet)) {
            throw new AssertionError(
                    "Expected valid variable: " + source);
        }

        String actual = ((VarSnippet) event.snippet()).typeName();
        if (!expectedType.equals(actual)) {
            throw new AssertionError(expectedType + " != " + actual);
        }
    }

    static void expectRejected(JShell shell, String source) {
        SnippetEvent event = one(shell, source);
        if (event.status() != Snippet.Status.REJECTED
                || shell.diagnostics(event.snippet()).count() == 0) {
            throw new AssertionError(
                    "Expected rejected: " + source);
        }
    }

    public static void main(String[] args) {
        try (JShell shell = JShell.builder()
                .compilerOptions("--release", "10").build()) {
            expectType(shell, "var count = 10;", "int");
            expectType(shell, "var text = \"Java 10\";", "String");
            expectType(shell,
                    "var list = new java.util.ArrayList<>();",
                    "java.util.ArrayList<Object>");

            expectRejected(shell, "var unknown = null;");
            expectRejected(shell,
                    "var newer = \" \".isBlank();");
            expectRejected(shell,
                    "java.util.function.BinaryOperator<String> f = "
                    + "(var a, var b) -> a + b;");

            System.out.println("valid-snippets=3");
            System.out.println("rejected-snippets=3");
            System.out.println("java10-checks=PASS");
        }
    }
}
~~~

Commands (on a JDK with module `jdk.jshell` and compiler target 10):

~~~bash
javac --release 10 JsApiContractTest.java
java JsApiContractTest
~~~

**Verified stdout:**

~~~text
valid-snippets=3
rejected-snippets=3
java10-checks=PASS
~~~

The program **throws `AssertionError` if any status or type mismatches**, serving as a real check rather than trusting a JShell script's exit code 0. `JShell.Builder.compilerOptions("--release","10")` sets the snippet compiler's target; `VarSnippet.typeName()` checks the inferred types `int`, `String`, and `java.util.ArrayList<Object>`.

**Display nuance:** In an interactive script with `import java.util.*`, `/vars` may display `ArrayList<Object>`. In the API test, the snippet uses the qualified name `java.util.ArrayList<>`, so `typeName()` returns `java.util.ArrayList<Object>`. Compare the underlying type rather than UI shorthand formatting.

**The `jdk.jshell` API is for JDK tooling**, not a prerequisite to use `var` in application code. Any `javac` supporting Java 10+ handles `var` when compiling normal source files.

## 13. Crucial QA Rule: JShell Can "Exit 0" Even When Snippets Fail

Create a script file:

~~~java
var invalid = null;
System.out.println("after-error=true");
/exit
~~~

If fed into `jshell -C--release=10`:

1. JShell prints a diagnostic because `var invalid = null` is invalid.
2. JShell **still continues** and runs `System.out.println`, printing `after-error=true`.
3. A normal `/exit` terminates the tool with **exit code 0**, despite a failed snippet.

This behavior was verified on JShell 24.0.2. Consequently, a CI check like "run JShell and see `$LASTEXITCODE == 0`, so PASS" is **insufficient**. Prefer:

- **Manual inspection:** `/vars`, `/list -all`, reading compiler errors.
- **Automated type checks:** `JShell`/`SnippetEvent.status`/`VarSnippet.typeName` APIs as in `JsApiContractTest`.
- **`.java` applications:** `javac --release 10` and project unit/integration tests.
- **Avoid hardcoding dynamic text:** `$N` IDs, lambda object hashes/addresses, or JDK-specific diagnostic prose.

JShell is an **interactive REPL for experimentation**, not designed to make every rejected snippet in a file force a non-zero process exit code.

## 14. JShell Commands Worth Knowing

| Command | Purpose | When to Use |
| --- | --- | --- |
| `/help` or `/help intro` | Help | Look up exact version syntax |
| `/vars` | Active variables, types, and values | **Check `var` inferred types** |
| `/vars -all` | Includes overwritten/inactive variables | Inspect redefinition history |
| `/list` | Lists active snippets with source/ID | See what ran |
| `/list -all` | Includes rejected, overwritten, dropped snippets | **Diagnose errors** |
| `/imports` | Active imports | Diagnose missing-import type errors |
| `/methods` | Declared methods | Inspect signatures |
| `/types` | Classes/interfaces/enums | Inspect type snippets |
| `/drop var-name` | Drops a snippet by name/ID | Retry independently |
| `/reset` | Clears user snippets and reloads configured startup | Start a clean test |
| `/open var-lab.jsh` | Runs a script file inside the session | Reload example suites |
| `/save my-snippets.jsh` | Saves active snippets | Share experiments |
| `/set feedback verbose` | Changes feedback verbosity | See detailed feedback while learning |
| `/exit` | Exits | Does not imply all prior snippets succeeded |

**`/reset` caveat:** It discards user-declared variables and snippets, yet startup imports or environment settings may reload. In testing, after `var sessionValue=123` and `/reset`, `/vars` no longer listed `sessionValue`.

### JShell Scripts and Classpath

To test with an external dependency JAR, run:

~~~bash
jshell --class-path libs/example.jar -C--release=10
~~~

The JAR path above is **purely a syntax example**; no such file is needed to run the `var` exercises. With a real JAR, verify its bytecode/API compatibility too; a snippet compiling under `--release 10` **does not guarantee** the external library runs on a Java 10 JVM.

Default JShell startup typically imports `java.util.*`, yet `var-lab.jsh` still writes `import java.util.*;` explicitly for reproducibility. With `--no-startup`, default imports are omitted, so import explicitly or use fully qualified class names.

## 15. When Should You Use `var` in Production Code?

**Use when the type is clear from the initializer:** `var count=10`, `var file=Path.of(...)` (note `Path.of` is Java 11+, **do not use in code targeting Java 10**), `var names=List.of(...)`, or `var user=new User(...)` when the class name is obvious.

**Prefer explicit types** when the type is an **important part of the API contract** or the initializer obscures intent:

~~~java
java.util.List<String> items = new java.util.ArrayList<>();
~~~

Versus:

~~~java
var items = new java.util.ArrayList<String>();
~~~

Both hold `String` elements, yet the first programs to the **`List<String>`** interface. Choosing an explicit type keeps implementation swaps flexible; do not force `var` everywhere.

### Misconceptions to Avoid

- "`var` turns Java into dynamically typed JavaScript." **False** — Java remains statically typed.
- "`var x = null` is valid because `null` is an object." **False** — lacks a type to infer.
- "`var` infers generic types from later `add()` calls." **False** — inference happens at declaration.
- "`new ArrayList<>()` always infers `ArrayList<String>`." **False** — without context it can infer `ArrayList<Object>`.
- "Working in JDK 24 JShell proves Java 10 syntax/API support." **False** — verify with compiler release target and source docs.
- "`var` works for fields, method parameters, and return types." **False** — Java 10 local-variable syntax has strict scope.
- "`var` in lambda parameters is Java 10." **False** — Java 11 JEP 323.
- "`var` lowers runtime overhead because types are omitted." **False** — the compiler still resolves static types.
- "JShell allows redefinition, so variables change type at runtime." **False** — the REPL replaces snippets.
- "`jshell` exit code 0 means every snippet was valid." **False** — check diagnostics and snippet status.
- "`getClass()` reads full generic types of any `var`." **False** — type erasure removes runtime generic type arguments.
- "`final var` makes objects immutable." **False** — constrains variable reassignment, not object mutation.

### Suggested Practice Habit

Test an expression → inspect `/vars` → observe compile errors on invalid variants → move into a `.java` file → run `javac --release 10` → check unit test outputs. Use `var` when it makes code **easier to read**, not to show off new syntax.

## 16. Troubleshooting Common Issues

| Symptom | Why It Happens | Fix |
| --- | --- | --- |
| `jshell` not found | Minimal runtime image/JRE or wrong `PATH` | Pick a full JDK with JShell; check `JAVA_HOME/bin` |
| JDK 9 JShell rejects `var` | JEP 286 started in Java 10 | Use JDK 10+ |
| `-C--release=10` reports unsupported | Compiler JDK no longer supports that target | Check `jshell --help`/`javac --help`; pick a supporting JDK |
| Error typing `-C--release=10` inside JShell | That is a launcher option | Exit and pass it on the command line |
| `var x;` fails | Missing initializer | Assign an initial value or write an explicit type |
| `var nothing=null` fails | Cannot infer type from bare `null` | Cast or write explicit type |
| Lambda/method ref fails with `var` | Missing target type | Supply a concrete functional interface |
| Bare array initializer fails | Needs array type context | Use `new int[]{...}` |
| `var` in class field rejected | Outside JEP 286 scope | Write explicit type |
| Lambda params `var` fails on Java 10 target | Java 11 feature | Omit `var` in lambda parameters |
| `String.isBlank` rejected | Java 11 API, not Java 10 | Use a Java 10 API or intentionally update target |
| `/vars` shows unexpected type | Generic inference or snippet redefinition | Inspect initializer and `/list -all` |
| `/vars` missing newly typed variable | Snippet had compiler error or `/reset`/`/drop` ran | Check diagnostics and state |
| `$1` output shifts between runs | Session-dependent scratch IDs | Print fixed labels via `System.out.println` |
| Lambda shows different name/address | Unstable runtime representation | Verify type and functional behavior |
| `jshell` script errors yet exits 0 | REPL keeps running after errors | Use API snippet status and test assertions |
| JShell passes, project compile fails | Script and `.java` files have different scope/imports/target | Compile real source with `--release` |
| `List.of` fails to mutate | Unmodifiable list per API | Use a mutable collection when needed; don't blame `var` |

## 17. Self-Check Questions

1. Which Java release introduced JShell?
2. Which release and JEP introduced `var` for local variables?
3. Does `var n=10` infer `int` or `Integer`?
4. What type does `var word="hi"` infer?
5. What generic type does `var names=List.of("A","B")` typically have?
6. What can `var names=new ArrayList<>()` infer without context?
7. Is `var x=null` valid? Why is `var x=(String)null` valid?
8. Why can't `var action = s -> s.length()` infer a functional interface?
9. Is `var values={1,2}` valid? What replaces it?
10. Is `var` valid in enhanced `for` and try-with-resources?
11. Can `var` be used for instance fields or return types in Java 10?
12. Was `var` in lambda parameters supported in Java 10 or 11?
13. Does JShell allowing `var value=1` then `var value="x"` mean Java is dynamically typed?
14. How does `/vars` differ from `/list`?
15. After `/reset`, do user-created variables remain?
16. Does `-C--release=10` turn a JDK 24 runtime into Java 10?
17. Why does a Java 10 compiler reject `String.isBlank()` even when the newer runtime includes it?
18. Should a JShell script that prints a compiler error yet exits 0 be marked QA PASS?
19. Which API lets you assert `Snippet.Status.REJECTED` and `VarSnippet.typeName()`?
20. When should explicit types be preferred over `var`?

**Answers:**

1. **Java 9**.
2. **Java 10, JEP 286**.
3. **`int`**.
4. **`String`**.
5. **`List<String>`**.
6. Can infer **`ArrayList<Object>`**.
7. Bare `null` lacks type info; `(String)null` supplies type `String`.
8. Lambdas require a target functional interface.
9. No; use `new int[]{1,2}`.
10. Yes.
11. No.
12. **Java 11, JEP 323**.
13. No; JShell **redefines the snippet**, rather than mutating an existing variable's static type.
14. `/vars` prints names/types/values; `/list` prints source snippets/IDs.
15. No; user snippets are reset.
16. No; it constrains only compilation level where supported by the compiler.
17. Because `String.isBlank` was introduced in Java 11.
18. No; check compiler diagnostics or snippet statuses.
19. `jdk.jshell.JShell` / `SnippetEvent` / `VarSnippet`.
20. When public contracts or type clarity matter and the initializer does not make the type obvious.

## 18. Lesson QA Completion Checklist

- [ ] Confirmed the exact JDK via `java -version`, `javac -version`, `jshell --version`.
- [ ] Distinguished Java 9 JShell from Java 10 `var`.
- [ ] On a newer JDK, used `-C--release=10` when restricting syntax/APIs to Java 10.
- [ ] Did not claim compiler target 10 is a Java 10 runtime.
- [ ] Checked `/vars` to verify types inferred from initializers.
- [ ] Tested primitive `int`, reference `String`, and generic `List<String>`.
- [ ] Observed how diamond `new ArrayList<>()` can infer `ArrayList<Object>`.
- [ ] Tested `var` in `for`, enhanced `for`, and try-with-resources.
- [ ] Tested negative cases: missing initializer, `null`, untargeted lambda/method ref, bare array initializer.
- [ ] Confirmed `var` cannot be used for fields, method parameters, or return types.
- [ ] Distinguished Java 11 lambda parameter `var` from Java 10 local `var`.
- [ ] Distinguished incompatible reassignment from JShell snippet redefinition.
- [ ] Verified Java 10 API boundaries via the `String.isBlank` negative test.
- [ ] Compiled and ran `Java10VarDemo.java` with `javac --release 10`.
- [ ] Ran `JsApiContractTest.java` and verified `VALID`/`REJECTED` programmatically.
- [ ] Did not rely on a JShell script file's exit code alone as PASS.
- [ ] Avoided hardcoding `$N` scratch IDs or object identities.
- [ ] Did not confuse `var` with dynamic typing or performance optimization.
- [ ] Ran experiments on a supported JDK with Java 10-compatible code.

## 19. Current Sources and Feature Origin References

- **OpenJDK — JEP 286, Local-Variable Type Inference (Java 10):** https://openjdk.org/jeps/286
- **OpenJDK — JEP 323, Local-Variable Syntax for Lambda Parameters (Java 11):** https://openjdk.org/jeps/323
- **Oracle Java SE 17 — Local Variable Type Inference, rules still applicable:** https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html
- **Oracle Java SE 25 — `jshell` command (`-C--release=<N>`, `/vars`, `/list`, `/reset`):** https://docs.oracle.com/en/java/javase/25/docs/specs/man/jshell.html
- **Oracle Java SE 10 — `jshell` (historical milestone, commands still common):** https://docs.oracle.com/javase/10/tools/jshell.htm
- **Oracle Java SE 25 — JShell User Guide:** https://docs.oracle.com/en/java/javase/25/jshell/index.html
- **Oracle Java SE 26 — JShell Commands:** https://docs.oracle.com/en/java/javase/26/jshell/commands.html
- **Oracle Java SE 25 — `jdk.jshell.JShell` API:** https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jshell/jdk/jshell/JShell.html
- **Oracle Java SE 25 — `VarSnippet` and `SnippetEvent`:** https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jshell/jdk/jshell/VarSnippet.html
- **Oracle Java SE 25 — `javac --release`:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html
- **Oracle Java SE 11 — language changes, distinguishing JEP 286 and JEP 323:** https://docs.oracle.com/en/java/javase/11/language/java-language-changes-release.html

**Conclusion:** You can **experiment with `var` under Java 10 rules right inside JShell** on a suitable JDK using `jshell -C--release=10`, then inspect **`/vars`** to see the **static type inferred** from each initializer. Invalid forms such as `var x=null`, untargeted lambdas, or `var` fields are rejected by the compiler. JShell supports **snippet redefinition**, not dynamic typing. When moving to real projects, compile with **`javac --release 10`** and run unit tests. For automated checks, rely on **`SnippetEvent.status()`** or real build checks — **never** treat a JShell script's exit code `0` as proof that every snippet succeeded.
