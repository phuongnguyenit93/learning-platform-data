# Distinguishing Compiler Optimizations from Java Specification Guarantees

*Parent topic: Compilation and Verification — Java 10. This standalone Knowledge lesson explains the boundary between **semantics guaranteed by the Java Language Specification (JLS), Java Virtual Machine Specification (JVMS), Java Memory Model (JMM), and Java SE APIs** versus **optimizations that `javac` or HotSpot/JIT may choose**. Java examples compile with `--release 17` and run on JDK 17+, using currently applicable knowledge. The `javap` and binary compatibility experiments were verified on OpenJDK 21.*

## 1. The Short Rule

**The specification decides what is valid; the implementation decides how to execute it.**

Separate three questions:

1. **What does the Java source mean?** For example, `Integer.MAX_VALUE + 1` yields `-2147483648` per `int` rules; operands with side effects are evaluated in the order mandated by the JLS.
2. **What bytecode does `javac` emit?** It may fold constants, inline `static final` constants, emit `invokedynamic` for string concatenation, or choose specific JVM instructions. That reflects the chosen compiler/version.
3. **How does the JVM execute it?** HotSpot may use an interpreter, tiered JIT, inlining, speculative optimizations, escape analysis, and deoptimization. Execution strategies never become Java SE language contracts.

A claim like "I saw `javap` print `ldc`, so every Java compiler must emit `ldc`" is **out of scope**. A claim like "The program must preserve side effects and exceptions per JLS even when optimized" is the right reasoning.

### 1.1. Opening Example

```java
int answer = 40 + 2;
System.out.println(answer);
```

The result is `42`. In a given `javac` build, the expression can become a constant in the class file. Another compiler might choose a different bytecode representation within class-file semantics. HotSpot JIT might lower that bytecode to different machine code. **The crucial contract is that `answer` holds the right value**, not that the CPU executes a literal physical add instruction.

Still, a **compile-time constant expression** is not merely the name of an arbitrary optimization: the JLS defines this expression set and grants it special semantics, including string interning, narrowing conversions, class initialization, and binary compatibility.

## 2. Learning Objectives

After completing this lesson, you will:

1. Distinguish JLS, JVMS, JMM, and API contracts from `javac`/HotSpot implementation details.
2. Understand source → compiler → class file → verifier/linker → interpreter/JIT → native execution.
3. Use `javap -c -p` and `javap -verbose` within their proper observation scope.
4. Understand constant expressions, `static final` constant variables, and the consequence of inlining constants into client binaries.
5. Run an experiment updating a library without rebuilding the client to observe stale compile-time constant values.
6. Distinguish `String` concatenation semantics from modern `invokedynamic` code generation.
7. Explain evaluation order, exceptions, integer overflow, null checks, and short-circuiting.
8. Know `final` is not a "directive forcing JIT inlining."
9. Understand the JIT may inline, devirtualize, eliminate unobservable allocations, or deoptimize, without guaranteeing it always will.
10. Understand how the JMM constrains reordering and the role of `volatile`/happens-before.
11. Understand always-strict floating point since Java 17 per JEP 306, disallowing arbitrary FP reassociation.
12. Distinguish Java 10 `var` as static type inference, not a runtime optimization.
13. Use `javac --release 17` accurately without confusing class-file version with performance.
14. Design unit tests and microbenchmarks around observable behavior rather than instruction counts.
15. Avoid legacy advice or obsolete tuning flags no longer needed in modern JDKs.

## 3. Levels of Guarantees

| Level | What It Governs or Describes | Example |
| --- | --- | --- |
| **JLS** | Source meaning, expression evaluation, types, exceptions, class initialization | `int` overflow, operand order, constant expressions |
| **JVMS** | Class-file format, bytecode instruction behavior, verification, loading/linking | Class-file major version, JVM operand stack |
| **JMM — JLS §17** | Valid multithreaded executions, visibility/ordering, synchronization | `volatile` synchronizes-with, monitor unlock/lock |
| **Java SE API** | Contracts of specific methods and classes | `Math.addExact`, `String.equals`, `Thread.join` |
| **`javac` implementation** | How the compiler translates source to bytecode | Folding literals, emitting `invokedynamic`, placing locals |
| **HotSpot/JIT implementation** | How the runtime executes bytecode efficiently | Inlining, escape analysis, register allocation, deoptimization |

**JLS/JVMS/APIs do not mandate fixed runtime execution times.** Conversely, the JIT is free to transform machine code as long as observable behavior never violates the rules.

### 3.1. Reading Statements Correctly

- "`100 / divisor` throws `ArithmeticException` when `divisor==0`": **semantic contract**.
- "`javac` placed `constant=42` in the constant pool": **observation of compiler output**.
- "HotSpot inlines `sum` once it becomes hot": **profile-based conjecture or observation**; not promised for every run.
- "`volatile` guarantees visibility within a valid happens-before chain": **JMM contract**.
- "Every String `+` creates a `StringBuilder`": **false** for modern compilers.
- "Every `new` performs a physical heap allocation a profiler will always observe": **not guaranteed** due to optimization.

## 4. Pipeline and Tool Boundaries

```text
  Java source (.java)
         |
         v
  javac / source compiler
  - parsing, name/type checking, overload resolution
  - constant-expression semantics and definite assignment
  - bytecode generation choices
         |
         v
  Class file (.class)
  - constant pool, methods, fields, attributes
         |
         v
  JVM load / link / verify / initialize
         |
         v
  Interpreter and/or JIT runtime
  - profiling, inlining, speculative optimizations
  - deoptimization when assumptions no longer hold
         |
         v
  CPU/native execution
         |
         v
  Behavior must obey Java language/VM/API contracts
```

`javac` emits class files **before** the app runs. `javap` inspects class-file structure and bytecode. HotSpot can **compile and re-optimize** at runtime. Never read `javap -c` and claim those are the CPU instructions executed after JIT compilation.

**A JVM can execute Java correctly without a JIT.** For instance, HotSpot `-Xint` runs purely interpreted for diagnostics. Runtime optimizations are implementation choices, not prerequisites for valid Java semantics.

### 4.1. Why the Keyword "Observable" Matters

An optimizer may reorder instructions or eliminate computations **provided all required observable behavior remains compliant**. What must be preserved includes return results, exceptions, I/O side effects, observable identity, synchronization, class initialization, API contracts, and JMM execution rules.

Do not phrase this as "the optimizer can do anything as long as stdout matches one run." Matching stdout for a single input is **not enough**, since different inputs, exception paths, and concurrency behaviors are also part of semantics.

## 5. Guaranteed: `int` Overflow

Java `int` is 32 bits wide with deterministic integer arithmetic. Overflow wraps around in two's-complement 32-bit representation:

```java
System.out.println(Integer.MAX_VALUE + 1);
```

Stdout:

```text
-2147483648
```

This is a **Java language guarantee**, not "an accidental compiler outcome." `javac` can fold the expression because `Integer.MAX_VALUE` is a constant variable, and the JIT can fold too, yet both must preserve the exact result.

When business logic needs to **detect** overflow instead of wrapping, use `Math.addExact`:

```java
try {
    int result = Math.addExact(Integer.MAX_VALUE, 1);
    System.out.println(result);
} catch (ArithmeticException ex) {
    System.out.println("overflow detected");
}
```

This snippet belongs inside a method. `Math.addExact` is contracted to throw `ArithmeticException` on overflow; the JIT's ability to inline this method **does not permit skipping the overflow check**.

### 5.1. Integer Division by Zero

`int divisor=0; int result=100/divisor;` throws `ArithmeticException`. Whether the CPU has a divide instruction or the JVM checks via a trap/branch, compliant code preserves exception behavior per the JLS.

Do not treat `100 / 0` as a constant expression yielding a valid value; integer division by zero cannot complete normally. In the runnable demo below, division uses a variable so the runtime exception is clearly observed.

## 6. Guaranteed: Evaluation Order and Side Effects

JLS §15.7 specifies operand and argument evaluation order in the relevant constructs, including **left-to-right** evaluation.

```java
static int calls;

static int step(String name) {
    System.out.print(name);
    return ++calls;
}

// Inside main or another method:
int result = step("L") + step("R");
System.out.println(":result=" + result);
```

Output:

```text
LR:result=3
```

`step("L")` runs first, printing `L` and incrementing `calls` to 1; `step("R")` runs second, printing `R` and incrementing `calls` to 2; sum is 3. The JIT must never flip this to `RL` if doing so changes observable side effects.

### 6.1. Short-Circuiting Has Its Own Semantics

```java
boolean x = false && expensiveOrSideEffecting();
boolean y = true || expensiveOrSideEffecting();
```

This is a snippet only; `expensiveOrSideEffecting()` returning `boolean` must be declared to compile. In both expressions, the right-hand operand **must not be evaluated** under `&&`/`||` rules. The compiler may emit branches or fold to a constant, yet it cannot trigger side effects from a method that must not be called.

**Do not confuse** these with boolean `&` and `|`: they do not share `&&`/`||` short-circuit semantics.

### 6.2. Exception Order Matters Too

If evaluating the left side throws an exception, the right side must not be evaluated per the JLS. An optimizer cannot hoist side effects from the right side ahead of a left-side exception and claim semantics are unchanged.

For maintainable code, avoid packing multiple side-effecting operations into a single expression even though the JLS defines the order.

## 7. Constant Expressions Are JLS-Defined, Not Just a Compiler Trick

JLS **§15.29 in Java 17** (section numbers in older JLS editions may vary) defines **constant expressions** over primitive or `String` types built from literals, allowed operators, and constant variables.

```java
final int answer = 40 + 2;
String word = "Ja" + "va";
boolean same = word == "Java";
```

Here `"Ja"+"va"` is a compile-time constant `String` expression and is interned, so `same` is `true`. **Do not** generalize this to mean every runtime `String` concatenation produces the same object reference as a literal. In ordinary code, use `equals` to compare string contents.

### 7.1. What Is a Constant Variable?

A `constant variable` is a `final` variable of **primitive type or `String`** initialized with a constant expression (JLS `4.12.4`):

```java
public static final int VERSION = 7;
public static final String LABEL = "v" + "1";
```

Whereas:

```java
public static final int RUNTIME =
        Integer.parseInt("7");
```

is **not** a constant variable despite being `final`, because its initializer invokes a method and is not a JLS compile-time constant expression.

Distinguish:

- **Spec guarantee:** constant variables have dedicated rules for initialization, value inlining, and binary compatibility.
- **Optimization choice:** the JIT may optimize other method calls or expressions at runtime when safe, yet that never turns `Integer.parseInt("7")` into a JLS compile-time constant expression.

## 8. Binary Compatibility Lab: Old Client Still Sees Constant 7

Create **`BuildConstants.java`**, first version:

```java
public final class BuildConstants {
    public static final int VERSION = 7;

    public static final int RUNTIME =
            Integer.parseInt("7");

    static {
        System.out.println("apiInitialized");
    }
}
```

Create **`UseConstants.java`**:

```java
public final class UseConstants {
    public static void main(String[] args) {
        System.out.println(
                "constant=" + BuildConstants.VERSION);
        System.out.println(
                "runtime=" + BuildConstants.RUNTIME);
    }
}
```

In a test directory containing both source files:

```bash
mkdir api app
javac --release 17 -d api BuildConstants.java
javac --release 17 -cp api -d app UseConstants.java
java -cp "app:api" UseConstants
```

On Windows, the classpath separator is `;`, so change `"app:api"` to `"app;api"`.

Verified output:

```text
constant=7
apiInitialized
runtime=7
```

**Explanation:** referencing `BuildConstants.VERSION` alone does not trigger initialization of `BuildConstants`, because it is a static constant variable and `UseConstants` compiled with its value inlined. Accessing `BuildConstants.RUNTIME` (not a constant variable) triggers initialization; the static initializer prints `apiInitialized`.

### 8.1. Recompile Only the Library, Without Rebuilding the Client

Update **`BuildConstants.java`** to:

```java
public final class BuildConstants {
    public static final int VERSION = 9;

    public static final int RUNTIME =
            Integer.parseInt("9");

    static {
        System.out.println("apiInitialized");
    }
}
```

Run **only**:

```bash
javac --release 17 -d api BuildConstants.java
java -cp "app:api" UseConstants
```

Actual output:

```text
constant=7
apiInitialized
runtime=9
```

The old client still prints `7` for the constant even though the new `BuildConstants.class` dependency declares `VERSION=9`. This follows directly from **JLS §13.4.9**: compile-time constant variables may be inlined into pre-existing binaries. Swapping the dependency JAR does not make an already-compiled client pick up the new constant value.

`RUNTIME` is read at runtime and therefore sees `9` in the new class. Still, `RUNTIME` is **not a hot-reload configuration variable**; it remains a `final` field initialized once when the class initializes.

**API design lesson:** never expose a primitive/`String` `public static final` constant if its value may change across releases without all consumer binaries recompiling simultaneously. Use versioned accessor methods/configs with clear lifecycles, or require rebuilding clients.

### 8.2. Class Initialization Differs from Class Loading

JLS §12.4.1 specifies class/interface initialization triggers. Referencing a static **constant variable** does not trigger class initialization, yet do not infer from a single line of source that the runtime will never load/link the class for other reasons. Avoid confusing "static initializer did not run" with "no class metadata exists in the JVM."

## 9. What Does `javap` Reveal in the Constant Example?

Command:

```bash
javap -c -classpath "app:api" UseConstants
```

On the tested compiler, representative instructions are:

```text
ldc           // String constant=7
getstatic     // Field BuildConstants.RUNTIME:I
invokedynamic // string concatenation with runtime field value
```

This is an **explanatory summary**, not verbatim offsets and constant-pool indices. The key point is that `constant=7` is embedded in the client binary, whereas `RUNTIME` uses a field read (`getstatic`). Seeing `invokedynamic` for string concatenation is a modern `javac` codegen choice.

If another compiler picks different valid instructions, JLS binary compatibility does not change. **JLS §13.4.9** remains the authoritative source of semantics.

## 10. Comprehensive Runnable Java 17+ Program

Create **`SpecVsOptimizerDemo.java`**:

```java
public final class SpecVsOptimizerDemo {
    static int calls;
    static volatile boolean ready;
    static int publishedData;

    static int step(String name) {
        System.out.print(name);
        return ++calls;
    }

    static String greeting(String name, int index) {
        return "Hello " + name + " #" + index;
    }

    static int arithmetic(int value) {
        return value * 2 + 1;
    }

    public static void main(String[] args)
            throws InterruptedException {
        final int constant = 40 + 2;
        System.out.println("constant=" + constant);
        System.out.println("sameString="
                + ("Ja" + "va" == "Java"));
        System.out.println("overflow="
                + (Integer.MAX_VALUE + 1));

        int result = step("L") + step("R");
        System.out.println(":result=" + result);

        int divisor = 0;
        try {
            int ignored = 100 / divisor;
            System.out.println("not-reached=" + ignored);
        } catch (ArithmeticException ex) {
            System.out.println(
                    "divByZero=ArithmeticException");
        }

        System.out.println(
                "greeting=" + greeting("Lan", 3));
        System.out.println(
                "arithmetic=" + arithmetic(20));

        Thread reader = new Thread(() -> {
            while (!ready) {
                Thread.onSpinWait();
            }
            System.out.println(
                    "volatilePublished=" + publishedData);
        });

        reader.start();
        publishedData = 42;
        ready = true;
        reader.join();
    }
}
```

Compile and run:

```bash
javac --release 17 SpecVsOptimizerDemo.java
java SpecVsOptimizerDemo
```

Output verified on OpenJDK 21:

```text
constant=42
sameString=true
overflow=-2147483648
LR:result=3
divByZero=ArithmeticException
greeting=Hello Lan #3
arithmetic=41
volatilePublished=42
```

### 10.1. Line-by-Line Explanation

| Line | Semantic Basis |
| --- | --- |
| `constant=42` | Constant expression `40+2` evaluates to 42 |
| `sameString=true` | Constant `String` expressions are interned |
| `overflow=-2147483648` | `int` overflow rule |
| `LR:result=3` | Left-to-right evaluation and side effects |
| `divByZero=ArithmeticException` | `int` division with zero divisor |
| `greeting=Hello Lan #3` | String conversion/concatenation in order |
| `arithmetic=41` | `20*2+1` integer arithmetic |
| `volatilePublished=42` | `volatile` read/write + program order establishing happens-before |

**Liveness note:** `Thread.onSpinWait()` sets no scheduler deadline; this demo illustrates visibility/ordering and ran cleanly. In real applications, prefer `CountDownLatch`, `CompletableFuture`, or primitives with proper cancellation/timeouts over unbounded busy loops.

### 10.2. Never Claim This Program Always Uses One JIT Strategy

`arithmetic` may or may not be inlined; the code is valid either way. Evaluation order of side effects, arithmetic outcomes, exceptions, and visibility are invariants that cannot be broken regardless of machine instructions chosen at runtime.

## 11. Inspecting the Program's Class File with `javap`

```bash
javap -c -p SpecVsOptimizerDemo
javap -verbose SpecVsOptimizerDemo
```

Options:

- `-c`: disassembles methods into JVM bytecode.
- `-p`: includes private members.
- `-verbose`: prints class-file version, constant pool, methods, and attributes.

When compiled with `javac --release 17` on JDK 21, `javap -verbose` reported **major version 61**, matching target Java 17.

Test inspection also showed:

- Strings built from constant expressions may be merged into a single `ldc` containing `"constant=42"`.
- `greeting` uses `invokedynamic` for dynamic string concatenation.
- `arithmetic(int)` contains `imul` and `iadd` in the class file.
- Integer division contains `idiv`.
- The two `step` calls appear in the expected order.

These observations reflect **bytecode emitted by one compiler version**, not a claim that the JIT executes native code in the exact same sequence or instruction count. Changing compiler or JVM builds can legitimately alter codegen.

### 11.1. What Can `javap` Not Do?

It cannot prove:

1. A method is guaranteed to be inlined at runtime.
2. The JVM allocates exactly one heap object per `new` bytecode.
3. The CPU executes one native instruction per `iadd` bytecode.
4. `invokedynamic` takes a fixed number of nanoseconds.
5. The JIT has or has not deoptimized under a workload.
6. Every Java compiler emits identical class files.

To analyze runtime optimizations, use a profiler, JFR, or JIT diagnostics suitable for your JDK/version — yet those measurements still **never become JLS contracts**.

## 12. String Concatenation: Fixed Semantics, Flexible Implementation

In Java source:

```java
static String greeting(String name, int index) {
    return "Hello " + name + " #" + index;
}
```

The JLS defines string concatenation semantics and part ordering; it does not require `javac` to emit `StringBuilder`. Since **JDK 9**, JEP 280 (*Indify String Concatenation*) introduced `invokedynamic`-based code generation for many concatenation expressions. Java 10 and modern JDKs continue using this technique.

In the tested class file, the corresponding instruction looks like:

```text
invokedynamic // makeConcatWithConstants:(String,int)String
```

This is a simplified illustration of one instruction, not verbatim `javap` output with offsets and constant-pool indices.

### 12.1. Semantics That Must Hold

- Operands with side effects are evaluated in JLS order.
- The resulting string contains the exact characters of concatenated parts.
- `null` in string conversion formats as `"null"`.
- Constant `String` expressions are interned.
- Runtime non-constant concatenations must preserve valid observations of the resulting `String`, including identity if actually observed; the JVM may avoid materializing intermediate objects when behavior is unchanged.

### 12.2. Promises Not to Make

- "Every `+` always emits `StringBuilder` in bytecode."
- "Every string concatenation allocates exactly two objects."
- "`invokedynamic` is always faster than writing `StringBuilder` manually."
- "String concatenation was already optimized by `javac`, so the JIT cannot optimize it further."
- "Getting the right text allows skipping operand side effects."

Inside large concatenation loops, you may choose `StringBuilder` or other suitable APIs deliberately, but **benchmark and profile the real application**. Never pick a technique merely because `javap` showed `invokedynamic`.

## 13. JIT Inlining, Devirtualization, and Deoptimization

Example:

```java
static int square(int value) {
    return value * value;
}
```

This must sit inside a class; the JVM can inline this method at call sites if runtime conditions allow. The JIT can use call-type profiles to devirtualize, inline, constant-propagate, or recompile methods across tiers. Still, **there is no Java SE rule that every method shorter than N bytecodes must be inlined**.

### 13.1. Does `final` Force Inlining?

No. `final` on a method prevents overriding under the Java contract; it does not promise inlining or faster execution. `static` is not an order to the JIT either. JLS §13.4.22 further highlights binary-compatibility rules around embedding method bodies into callers at compile time.

### 13.2. Speculation Cannot Alter Semantics

HotSpot can optimize aggressively when a profile indicates a call site sees only one class. If another class later arrives, the runtime **deoptimizes** back to a safe execution path. What must remain invariant are results, exceptions, and side effects per contract.

It is invalid to say "since the JIT saw inputs were usually non-zero, it may return a random number when `divisor=0`." Optimizations are legal only when preserving semantics across all observable cases.

### 13.3. JIT Is Not a Compile-Time `javac` Option

`javac --release 17` does not enable or disable C1/C2/Graal as a Java source contract. Runtime JIT depends on JVM implementation, flags, and workload. The same class file running on Java 17, 21, or 25 can be profiled and optimized differently while still honoring the specification.

## 14. Escape Analysis: `new` Is Not Necessarily an Observable Physical Allocation

Consider this Java 17+ snippet:

```java
record Point(int x, int y) {}

static int addCoordinates(int a, int b) {
    Point point = new Point(a, b);
    return point.x() + point.y();
}
```

This snippet belongs inside a class, not as a standalone runnable file. When the JVM proves `point` does not escape scope and no identity observation needs protection, HotSpot can use **escape analysis and scalar replacement** to replace object accesses with scalars or avoid physical heap allocation.

**Distinguish:**

- Source `new` defines object-creation semantics and constructor invocation.
- A VM may optimize away object materialization if all valid observable behavior stays unchanged.
- Constructor side effects, object identity, or observed locks must be preserved per contract.
- `new` does not guarantee a profiler will see one heap allocation per method call.
- There is no guarantee HotSpot performs escape analysis on every run.
- GC allocation profiles can vary across JDK releases while source semantics stay identical.

### 14.1. Dead-Code Elimination Has Boundaries Too

Snippet:

```java
for (int i = 0; i < 1_000_000; i++) {
    int result = i * 2;
}
```

`result` is unused and the computation has no observable side effects. An optimizer may eliminate much or all of it. **Never** conclude "multiplication takes 0 ns in real applications" from timing this loop.

Conversely, an optimizer cannot delete I/O, exceptions, synchronization, mutations, or other side effects required by actual semantics. Optimization is never license to change results.

## 15. JMM: Compilers and CPUs May Reorder, But Never Across Happens-Before

In multithreaded programs, reasoning from one thread's source order and assuming other threads instantly see every write is insufficient. The **Java Memory Model**, JLS §17, defines which executions are legal.

### 15.1. Publication Example with `volatile`

From the program in section 10:

```java
static volatile boolean ready;
static int publishedData;

// Writer, in order:
publishedData = 42;
ready = true;

// Reader:
while (!ready) {
    Thread.onSpinWait();
}
System.out.println(publishedData);
```

These are **two fragments running on two different threads**, not sequential statements in one method. When the reader observes `true` written by the writer to `volatile ready`, that write and read establish a **synchronizes-with** edge, hence happens-before. Because the writer wrote `publishedData=42` before `ready=true`, once the reader sees `ready==true` (with no other writer in the demo) it must observe `publishedData==42`.

Therefore `volatilePublished=42` is not a "lucky quirk of HotSpot JIT"; it is grounded in the **JMM**.

### 15.2. `volatile` Does Not Make Compound Operations Atomic

If two threads run `count++` on `volatile int count`, lost updates can occur because incrementing involves read/compute/write. Use `AtomicInteger.incrementAndGet` or proper synchronization when atomic increments are required.

Do not assume "`volatile` disables all JIT optimization" — the JVM may still optimize valid parts as long as `volatile` ordering and visibility are respected.

### 15.3. Data Races Are Not Fixed by `-Xint`

If `ready` were non-volatile with no other synchronization, the spinning reader might never observe the write as expected; the program would not be properly synchronized. Running under `-Xint` and seeing it pass once **proves nothing** about synchronization correctness.

Never use `Thread.sleep` for visibility guarantees. Use `volatile`, `synchronized`, `java.util.concurrent`, or mechanisms with explicit happens-before contracts.

### 15.4. `final` and Publication

Java `final` fields carry special initialization semantics (JLS §17.5), yet `final` does not make an entire mutable object graph thread-safe. If a `final` reference points to a mutable collection, that collection still needs thread safety or synchronization when shared and mutated across threads.

### 15.5. No Absolute Scheduling Deadlines

The JMM governs visibility and allowed executions; it does not guarantee an OS schedules a thread within 1 ms or that a spin loop finishes by a deadline. `Thread.onSpinWait` is merely a hint. Production code needs timeouts, cancellation, or proper blocking primitives.

## 16. Floating Point: Java 17+ Always-Strict and No Arbitrary Reassociation

Starting in **JDK 17**, JEP 306 restored **always-strict floating-point** semantics, so `strictfp` is no longer needed as a new requirement to "enable accuracy" in Java 17+.

An algebraic identity valid over ideal real numbers can be **wrong for floating-point** due to rounding:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c);
System.out.println(a + (b + c));
```

Verified output:

```text
1.0
0.0
```

Consequently, an optimizer cannot arbitrarily rewrite `(a+b)+c` into `a+(b+c)` if doing so alters observable results under Java contracts. `NaN`, Infinity, signed zero, and rounding must also be preserved accurately.

### 16.1. Fused Multiply-Add Is Not Automatically Identical to Separate Ops

`Math.fma(a,b,c)` has a fused multiply-add contract; `a*b+c` can round differently. A JIT cannot silently emit a fused instruction if doing so alters specified results on inputs where they differ.

**Never** bring the ideal math assumption "addition is always associative" into Java FP optimization or benchmarks. Changing operation order can change output, making it a semantic concern, not merely performance.

## 17. Java 10 `var` Is Compile-Time Type Inference, Not a Runtime Optimizer

Java 10 introduced **local-variable type inference**:

```java
var name = "Lan"; // String type
var count = 10;   // int type
int next = count + 1;
```

`var` does not make variables dynamically typed. `count = "text";` fails compilation because `count` has type `int`. There is no performance contract saying "`var` runs faster" than an explicit declaration of the exact same type.

Runtime optimizations depend on actual types and execution profiles, not on whether `var` was used — `var` is not a JIT flag. **Never confuse** compiler type inference with escape analysis, method inlining, or dynamic typing.

## 18. `javac --release 17`: Target Semantics/API, Not JIT Control

To compile the example:

```bash
javac --release 17 SpecVsOptimizerDemo.java
java SpecVsOptimizerDemo
javap -verbose SpecVsOptimizerDemo
```

`--release 17` selects the source/target rules and **public API surface of release 17** supported by the compiler. It is generally safer than `-target 17` alone when a newer compiler includes APIs absent from Java 17.

- The example's class file has **major version 61**.
- That does **not** mean a Java 17 class file runs on Java 10 (max supported class versions differ).
- That does **not** prove third-party dependencies or native libraries are JDK 17-compatible.
- That does **not** force HotSpot JIT to apply any specific optimization.
- Source code can produce identical results across multiple JDKs even when bytecode or JIT optimizations differ.

### 18.1. Avoid the "C++ `javac -O3` = Faster" Mental Model

There is no portable Java SE contract where "`javac -O3` speeds up programs by N%." `javac` primarily checks Java source and emits class files; major performance optimizations happen in the JVM runtime.

Compiler- or JVM-specific flags can help debugging, yet they are not **JLS requirements**. Do not copy legacy compiler/JVM flags from old Java 10 guides without checking them against your current JDK.

## 19. How to Test the Boundary Properly

### 19.1. Test Observable Semantics

Verify:

- `int` overflow values and `Math.addExact` behavior.
- Side-effect order across operands and arguments.
- `ArithmeticException` on integer division by zero when executed.
- `String` contents and constant `String` interning where JLS requires it.
- Class initialization outcomes for constant vs. non-constant static fields.
- Binary compatibility outcomes when changing a library constant.
- Happens-before, visibility, and atomicity using proper synchronization.
- Boundary cases, exceptions, and object identities actually needed by the application.

**Never** test only one run "under C2/JIT" and claim semantics always hold. Rely on the specification for guarantees, and use tests to catch code or implementation regressions.

### 19.2. Comparing Interpreter vs. Default Mode When Investigating

On HotSpot supporting `-Xint`:

```bash
java -Xint SpecVsOptimizerDemo
java SpecVsOptimizerDemo
```

Compare results and exceptions; never use elapsed time between the two modes as a production optimization benchmark. `-Xint` forces the VM into interpreted execution; it **does not** undo constant inlining already emitted by `javac` into the class file. If outcomes differ, investigate JMM/data races, native code, or runtime bugs before assuming an optimization "was allowed" to alter business behavior.

### 19.3. Do Not Write Tests Against Bytecode Shape

Out-of-scope assertions include:

- "`javac` always emits exactly one `invokedynamic` per String concatenation."
- "All methods ≤ 35 bytecodes will be JIT-inlined."
- "`-Xint` reloads constants already inlined from a dependency."
- "Counting `new` in `javap` equals heap allocations."
- "Using `var` must reduce memory by 20%."
- "`Thread.sleep(10)` makes every other thread see shared fields."
- "`Math.fma` and `a*b+c` always produce identical bit patterns."

Test **meaningful observable behavior** so compilers and runtimes remain free to change implementations within the spec.

### 19.4. Microbenchmarks Avoiding Dead-Code Elimination

A flawed benchmark example:

```java
for (int i = 0; i < 1_000_000; i++) {
    int result = i * 2; // result is unused
}
```

An optimizer can discard most or all of the computation because it affects no observable result. A tiny elapsed time **does not mean Java multiplication is "free" in real programs**.

When evaluating optimizations, use **JMH** with warm-up, forks, representative state/inputs, and output consumption (e.g., `Blackhole`). For server applications, run end-to-end benchmarks and profilers, recording JDK vendor/build, CPU, GC, JVM flags, and load for reproducibility.

### 19.5. Concurrency Tests Do Not Replace the JMM

A test passing a million times helps find bugs yet does not prove every valid execution passes, because schedulers and timings are not exhaustively covered. Under a data race, toggling JIT can change reproducibility. Fix concurrency by designing proper happens-before edges, not by hoping the scheduler picks one interleaving.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Java spec requires the exact bytecode I see in `javap`." | Spec defines semantics/JVMS; compilers may pick other codegen |
| "`javap` shows JIT CPU instructions." | It reads class files, not native compiled code |
| "`int` overflow depends on CPU." | Java specifies deterministic integer arithmetic |
| "JIT can swap left/right side effects." | Cannot alter observable evaluation order |
| "`final` always means compile-time constant." | Must be primitive/`String` with a constant-expression initializer |
| "Updating a public constant in a JAR updates old client binaries automatically." | Old binaries may keep the inlined value; see JLS §13.4.9 |
| "Reading a static constant always triggers the class initializer." | No; constant variables follow separate rules |
| "String `+` concatenation always compiles to `StringBuilder`." | JDK 9+ `javac` often uses `invokedynamic` |
| "A `final` method forces JIT inlining." | `final` prevents overriding; it is not an optimizer directive |
| "`new` always equals one `malloc`." | Escape analysis/scalar replacement may eliminate materialization |
| "JIT can drop exceptions to go faster." | Exception behavior must be preserved per semantics |
| "All FP additions are associative." | Rounding makes `(a+b)+c` differ from `a+(b+c)` |
| "Java 17 needs `strictfp` for strict FP." | JDK 17+ is always-strict per JEP 306 |
| "Compilers/JIT cannot reorder any memory operations." | JMM permits transformations within allowed executions |
| "JIT can return arbitrary values from shared memory." | JMM enforces happens-before and causality constraints |
| "`volatile count++` is atomic." | No; requires atomics or synchronization |
| "`Thread.sleep` provides visibility guarantees." | Not a publication mechanism |
| "`var` boosts Java 10 performance." | `var` only infers static types |
| "`--release 17` makes classes run on Java 10." | Target Java 17 is not backward-compatible to JVM 10 |
| "`-Xint` disables `javac` constant folding too." | Compiled class files stay unchanged |
| "Benchmarking an unused result shows true speed." | Subject to dead-code elimination |
| "No inline in logs means spec violation." | Inlining is an implementation choice |
| "Passing on one JDK = every Java 17 JVM runs identically fast." | Correctness contract differs from performance observation |

## 21. Exercises with Answers

### Exercise 1 — Overflow Addition

What does `Integer.MAX_VALUE+1` return? Does it depend on HotSpot using JIT?

**Answer:** `-2147483648`; independent of implementation optimization for any compliant JVM.

### Exercise 2 — Constants and Bytecode

`javap` shows literal `42` instead of `40+2`. Can you assert every compiler must emit `ldc`?

**Answer:** No; compiler output shape is an implementation choice, whereas values and behavior are specified.

### Exercise 3 — Side Effects

Could `step("L")+step("R")` legally print `RL` instead of `LR` at runtime?

**Answer:** No, because that alters the observable evaluation order of the source.

### Exercise 4 — String Constants

What does `"Ja"+"va" == "Java"` evaluate to?

**Answer:** `true`, because compile-time `String` constant expressions are interned; do not generalize to all runtime concatenations.

### Exercise 5 — Final Yet Not Constant

Is `static final int R = Integer.parseInt("7")` a JLS constant variable?

**Answer:** No; the initializer contains a method call.

### Exercise 6 — Dependency Update

A client compiled against `VERSION=7`, then the library rebuilt with `VERSION=9` without rebuilding the client. In the demo, what does the client print?

**Answer:** `constant=7`; this is a binary-compatibility consequence of constant variables, not a JIT bug.

### Exercise 7 — Class Initializer

Does reading only a static constant variable of a class with a static initializer force the initializer to run?

**Answer:** No. Reading a runtime field that is not a constant variable can trigger initialization.

### Exercise 8 — `StringBuilder`

Does the JLS require compilers to always emit `new StringBuilder` for string concatenation?

**Answer:** No. Modern `javac` commonly uses `invokedynamic`.

### Exercise 9 — `final` Methods

Does a `final` method force HotSpot to inline it?

**Answer:** No; `final` prevents overriding, while inlining is a runtime decision.

### Exercise 10 — Object Allocation

Must every `new Point(...)` inside a method returning the sum of its two fields be an observable physical allocation in a profiler?

**Answer:** No. Escape analysis and scalar replacement may eliminate it while preserving observable behavior.

### Exercise 11 — Division Exception

Can the JIT let `int x=100/0` return `0` without throwing an exception to speed up execution?

**Answer:** No. Exception behavior must be preserved whenever division by zero executes per semantics.

### Exercise 12 — Volatile Publication

A writer sets `data=42` then `ready=true` with `ready` volatile; a reader sees `true` then reads `data`. What guarantees visibility?

**Answer:** `volatile` synchronizes-with / happens-before per the JMM.

### Exercise 13 — Atomicity

Does `volatile int count` with `count++` prevent lost updates?

**Answer:** No. Compound increment is not atomic; use `AtomicInteger` or locking.

### Exercise 14 — Floating Point

Why is `(1e16 + -1e16) + 1.0` equal to `1.0`, while `1e16 + (-1e16 + 1.0)` is `0.0`?

**Answer:** Floating-point rounding; reassociation changes results and is not permitted indiscriminately.

### Exercise 15 — Java 10 `var`

Is `var n=10; n="text";` valid due to dynamic typing?

**Answer:** No. `n` has static type `int` inferred by the compiler.

### Exercise 16 — Class-File Version

What major version does `javac --release 17` emit? Can it run on Java 10?

**Answer:** Major 61; it cannot run by default on Java 10.

### Exercise 17 — Interpreter

Does `-Xint` make a `static final VERSION` inlined into a client automatically pick up a new JAR's value?

**Answer:** No. `-Xint` only changes the JVM's execution mode.

### Exercise 18 — Benchmarks

Why can a loop assigning `int result=i*2;` without using `result` yield meaningless benchmarks?

**Answer:** The optimizer can eliminate unobservable computations. Use JMH / return values / `Blackhole` appropriately.

### Exercise 19 — Exceptions and JIT

If a method is inlined, may the JVM skip throwing `ArithmeticException` on a zero-division path?

**Answer:** No. The JIT must preserve error/exception behavior per contract.

### Exercise 20 — Passing Tests

Does a program running cleanly on HotSpot JDK 21 guarantee every Java 17 JVM runs it at the same speed?

**Answer:** No. The spec guarantees semantics, not a fixed JIT strategy or performance.

## 22. Checklist for Compiling, Reviewing, and Optimizing

1. **Are you talking about source semantics, bytecode, or native runtime code?**
2. Did you cite the exact JLS/JVMS/JMM/API contract for any "guaranteed" claim?
3. Did you distinguish `javac` compile time from JIT runtime?
4. Did you use `javap` for its true purpose rather than mistaking it for JIT disassembly?
5. Did you check JLS §15.29 for constant expressions?
6. Did you distinguish `final` from constant variables?
7. Did you account for public constant inlining when upgrading dependencies?
8. Do you understand class initialization is not triggered solely by accessing static constants?
9. Did you check integer overflow and `Math.addExact` contracts?
10. Did you preserve side effects and evaluation order?
11. Did you check short-circuit and exception paths?
12. Did you use `String.equals` for content comparison rather than misusing `==`?
13. Did you avoid claiming string concatenation always uses `StringBuilder`?
14. Do you recognize `invokedynamic` as a codegen implementation detail?
15. Did you avoid asserting JIT method inlining?
16. Did you treat escape analysis / allocation elimination as optional?
17. Did you preserve identity, constructor side effects, and observable exceptions?
18. Did you design synchronization properly per JMM/happens-before?
19. Did you avoid misusing `volatile` for atomic read-modify-write operations?
20. Did you avoid using `sleep` to establish visibility?
21. Do you know FP is always-strict since Java 17+?
22. Did you avoid FP reassociation that changes rounding?
23. Did you pass `--release 17` matching the real target?
24. Did you check third-party API/binary compatibility separately?
25. Do you understand `var` is not a runtime optimizer?
26. Did you separate functional tests from benchmarks?
27. Did you consume benchmark outputs to prevent DCE?
28. Did you use warm-up/forks and record JDK/CPU/flags when measuring?
29. Did you avoid treating legacy/undocumented optimizer flags as Java SE contracts?
30. Did you check authoritative JLS/JVMS docs and exact JDK versions when deciding?

## 23. Summary

**JLS/JVMS/JMM/Java SE APIs are the source of semantic guarantees; `javac` and the JIT only choose compliant implementations.** `int` overflow arithmetic, evaluation order, exceptions, and happens-before are not optimization tricks; conversely, `ldc`, `invokedynamic`, inlining, escape analysis, and deoptimization are not mandatory commitments of every Java implementation.

The **`static final` constant variable** case is especially important: the JLS mandates compile-time constant behavior, so a pre-built client can keep seeing an old value even after a library is swapped. Testing confirmed `VERSION=7 → 9` in the library while the old client still printed `7`, whereas the non-constant field printed `9`. That is an API/binary-compatibility design rule, not a HotSpot flaw.

In modern Java, use `javac --release 17`, `javap`, JLS/JMM verification, unit tests for observable behavior, and profilers/JMH for performance studies. **Never turn a single bytecode shape, JIT log, or benchmark run into a "specification guarantee."**

### Official Documentation

- [Java Language Specification SE 17 — §15 Expressions, §15.7 evaluation order, §15.29 constant expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html)
- [Java Language Specification SE 17 — §17 Threads and Locks / JMM](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html)
- [Java Language Specification SE 17 — §13 Binary Compatibility, §13.4.9 constants](https://docs.oracle.com/javase/specs/jls/se17/html/jls-13.html)
- [Java Language Specification SE 17 — §12 Execution and Initialization](https://docs.oracle.com/javase/specs/jls/se17/html/jls-12.html)
- [Java Language Specification SE 17 — §4 Variables and Constant Variables](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html)
- [Java Virtual Machine Specification SE 17 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html)
- [Oracle Java SE 17 — javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
- [Oracle Java SE 17 — javap Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html)
- [JEP 280 — Indify String Concatenation](https://openjdk.org/jeps/280)
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286)
- [JEP 306 — Restore Always-Strict Floating-Point Semantics](https://openjdk.org/jeps/306)
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh)
