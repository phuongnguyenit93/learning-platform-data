# Capstone Exercise: Illustrating Control-Flow Pointcuts or Inter-Type Declarations

## 1. Exercise objectives

In **Aspect-Oriented Programming (AOP)**, not every cross-cutting rule can be selected solely by class name or method signature. Some scenarios require **the same method to receive advice only when executing within a specific control flow**. Others require extending the contract of an existing type without editing that type's source file directly.

This exercise explores two distinct capabilities:

1. **Control-flow pointcuts:** illustrating `cflow` and `cflowbelow`, combining dynamic call-stack conditions with static `execution` pointcuts.
2. **Inter-type declarations (ITD):** using an aspect to declare an additional method and an interface implementation for another class, then proving the woven classfile reflects those changes.

Distinguish immediately: **`cflow` is a dynamic pointcut**, whereas **ITD is a type-structure declaration applied at weaving time**, not another kind of pointcut. Both techniques can coexist in one AOP system while solving separate requirements.

The example uses **Java 17+ and the standalone AspectJ compiler/weaver** to demonstrate foundational and advanced AOP capabilities. Other AOP mechanisms may not support `cflow`, member introduction, or `declare parents`. Therefore, distinguish **AOP design ideas** from **a specific weaver's syntax and capabilities**.

After this lesson, you should be able to explain why advice runs on internal calls yet not on standalone calls; why `Invoice` exposes a new method and interface in the woven artifact; and how to write tests catching overmatching, missing weaving, or stale bytecode runs.

## 2. Business scenario and acceptance criteria

A simple application has two requirements:

**Requirement A – observing inventory during checkout.** `Inventory.read(String)` can be invoked from many places. Only when called along the synchronous execution path inside `OrderService.checkout()` should advice print `FLOW: inventory read inside checkout`. When `Inventory.read` is called directly outside checkout, it must **not** print that line. Preserve business results and execution order.

**Requirement B – extending capabilities of the invoice class.** Initially, `Invoice` has only data and `amount()`; it declares neither `label()` nor `implements Billable` in source. Another aspect must:

- Declare `Invoice implements Billable`.
- Add `String label()` returning `INVOICE:<amount>`.
- Allow application code to invoke `invoice.label()` and evaluate `invoice instanceof Billable` after successful compilation/weaving.

### Expected outcome matrix

| Operation | Selected point / modification | Required result |
|---|---|---|
| `OrderService.checkout()` calls `Inventory.read("inside")` | `execution(Inventory.read)` inside `cflow(checkout)` | One `FLOW: ...` line before `INVENTORY:inside` |
| `new Inventory().read("outside")` | Same method, yet **outside** checkout | Only `INVENTORY:outside`, no `FLOW` line |
| Construct `new Invoice(42)` | Class woven with new interface and method | Instantiates and reads amount normally |
| `invoice.label()` | Method declared via ITD | Prints `INVOICE:42` |
| `invoice instanceof Billable` | Type relationship added via `declare parents` | `true` |
| Run unwoven Java classes | Missing bytecode/type modifications | Fails full exercise contract |

The most important aspect of the exercise is **testing excluded cases**, not merely checking that an advice line appears once.

## 3. Background: static pointcuts, dynamic pointcuts, and ITD

### 3.1. What can be determined at weave time?

`execution(void demo.flow.Inventory.read(String))` identifies a method execution with a specific signature. The weaver locates matching method execution join points directly from input code. This is **static structural filtering**.

Conversely, the same `Inventory.read` method may execute inside or outside checkout. That condition depends on the **current execution path**. `cflow(execution(void demo.flow.OrderService.checkout()))` holds only while execution is within the dynamic control flow rooted at the described execution join point. The weaver inserts tracking code, while runtime checks determine whether a given call falls within scope.

Example:

```text
main
 ├─ OrderService.checkout()          <-- cflow scope starts
 │   ├─ validate()
 │   └─ Inventory.read("inside")    <-- matches cflow condition
 │       └─ return
 │   └─ return                      <-- cflow scope ends
 └─ Inventory.read("outside")        <-- outside cflow
```

**Conjunction requirement:** for advice to run, a method must both match `execution(Inventory.read)` **and** lie within `cflow(checkout)`. Using `cflow` alone without constraining `execution` can trigger advice on numerous join points throughout the entire control branch.

### 3.2. Difference between `cflow` and `cflowbelow`

In AspectJ semantics:

- `cflow(P)` selects join points in the dynamic control flow originating at a join point matching `P`, **including the originating join point itself**.
- `cflowbelow(P)` selects join points **strictly below** that originating join point, **excluding the originating join point**.

If `P` is `execution(void OrderService.checkout())`, advice targeting `checkout()` execution itself behaves differently under `cflow(P)` vs. `cflowbelow(P)`. However, when advice already targets `Inventory.read(String)` execution called **inside** checkout, both match that internal call identically in typical cases.

Saying “`cflowbelow` excludes all direct calls inside the root method” is wrong: it excludes only **the originating join point `P`**, not executions occurring beneath it.

### 3.3. What is ITD?

An inter-type declaration (also called *introduction* in some AOP models) lets an aspect declare members or type relationships for another class. Typical AspectJ examples include:

- Declaring additional methods or fields on another type.
- Using `declare parents` to declare that a type implements an interface or enters a supported inheritance relationship.

After compile-time weaving, the affected class's bytecode contains those added members and interfaces. This differs fundamentally from proxies: **ITD alters the classfile structure seen by the JVM**, whereas a runtime interceptor only routes calls without adding real members to the original class.

Not all structural edits are valid. Visibility rules, conflicts with existing methods, type hierarchies, weaver constraints, and binary compatibility must all be considered.

## 4. Java 17+ project layout

A project demonstrating both techniques, keeping each aspect separate for clarity:

```text
aop-control-type-lab/
├── src/
│   └── demo/
│       ├── Main.java
│       ├── flow/
│       │   ├── Inventory.java
│       │   └── OrderService.java
│       ├── structure/
│       │   ├── Billable.java
│       │   └── Invoice.java
│       └── aspect/
│           ├── FlowTrace.aj
│           └── InvoiceExtension.aj
└── tools/
    ├── aspectjtools-1.9.24.jar
    └── aspectjrt-1.9.24.jar
```

The `.java` files use Java 17 syntax; `.aj` files use AspectJ syntax and are compiled with `ajc`, **not plain `javac`**. Because `Main.java` calls a member declared solely via ITD, `Main.java`, `Invoice.java`, and the aspect must be built together through an ITD-aware compile/weave pipeline.

## 5. Part A: selecting join points via control flow

### 5.1. Inventory business code

Create `src/demo/flow/Inventory.java`:

```java
package demo.flow;

public final class Inventory {
    public void read(String sku) {
        System.out.println("INVENTORY:" + sku);
    }
}
```

This class **knows nothing** about checkout conditions. Regardless of caller, it always prints the same business line. AOP's role is to add contextual tracing cleanly.

### 5.2. Checkout business code

Create `src/demo/flow/OrderService.java`:

```java
package demo.flow;

public final class OrderService {
    private final Inventory inventory = new Inventory();

    public void checkout() {
        System.out.println("CHECKOUT START");
        inventory.read("inside");
        System.out.println("CHECKOUT END");
    }
}
```

Once `checkout()` enters execution, it invokes `Inventory.read` before checkout returns. That is the join point the trace must identify.

### 5.3. Control-flow aspect using `cflow`

Create `src/demo/aspect/FlowTrace.aj`:

```java
package demo.aspect;

public aspect FlowTrace {
    pointcut duringCheckout():
        cflow(execution(void demo.flow.OrderService.checkout()));

    before():
        execution(void demo.flow.Inventory.read(java.lang.String))
        && duringCheckout() {
        System.out.println("FLOW: inventory read inside checkout");
    }
}
```

Analysis:

1. `execution(void demo.flow.OrderService.checkout())` defines the **control-flow root**.
2. `cflow(...)` captures the runtime context originating at that execution, including nested methods invoked along the active call path.
3. `execution(void demo.flow.Inventory.read(java.lang.String))` restricts advice targets to the inventory method.
4. `&&` requires **both** conditions to hold.
5. `before()` prints the trace line prior to `Inventory.read` executing.

Result: `Inventory.read` executes normally in both places, yet **only the call inside checkout** receives the extra trace line.

Avoid writing `execution(* *(..)) && cflow(...)` here: that would match helpers, getters, and unintended methods along the flow.

### 5.4. When should `cflow` be replaced with `cflowbelow`?

When selecting **every join point below** a root execution while **excluding the root execution itself**, write:

```java
// Illustrative pointcut snippet inside an aspect:
pointcut nestedCheckoutFlow():
    cflowbelow(execution(void demo.flow.OrderService.checkout()));
```

This is a **pointcut fragment**, not a standalone Java program. Combined with `execution(Inventory.read(String))` in the example, the inside-checkout result remains identical. If advice targets `checkout` itself, the two options yield different join point sets. Verify semantics on nested and recursive calls before choosing.

## 6. Part B: adding type-structure contracts via ITD

### 6.1. Interface to introduce

Create `src/demo/structure/Billable.java`:

```java
package demo.structure;

public interface Billable {
}
```

Here the interface stays a **marker interface** to keep focus on type-relationship modification. In real applications, interfaces often declare methods; the woven class must then satisfy every required method or rely on valid implementations.

### 6.2. Original class unaware of the aspect

Create `src/demo/structure/Invoice.java`:

```java
package demo.structure;

public final class Invoice {
    private final int amount;

    public Invoice(int amount) {
        this.amount = amount;
    }

    public int amount() {
        return amount;
    }
}
```

Check the source directly: `Invoice` **has no `label()` method** and **does not implement `Billable`**. This is intentional so we can prove structural extension performed by the aspect.

### 6.3. Aspect declaring the interface and method

Create `src/demo/aspect/InvoiceExtension.aj`:

```java
package demo.aspect;

public aspect InvoiceExtension {
    declare parents:
        demo.structure.Invoice implements demo.structure.Billable;

    public String demo.structure.Invoice.label() {
        return "INVOICE:" + amount();
    }
}
```

Explanation:

- `declare parents` asserts `Invoice implements Billable` at weave time.
- `public String demo.structure.Invoice.label()` is an **inter-type method declaration**: a new `label()` method is declared on `Invoice` even though `Invoice.java` lacks it.
- The ITD body calls the already-`public` `amount()` method rather than reaching directly into `private amount`.
- Both declarations alter **the type contract** at compile/weave time; they are not `before` or `after` advice and do not depend on being inside `cflow`.

When extending type structures, consider API compatibility, member name collisions, and inheritance hierarchies. For example, if `Invoice`'s author later adds a `label()` method with the same signature, conflicts must be resolved per compiler/weaver rules; never assume both methods coexist independently.

### 6.4. Consequences for class consumers

With the **woven** artifact, code can call `invoice.label()` and evaluate `instanceof Billable`. However, if another module compiles solely against **unwoven** `Invoice.class`, a plain Java compiler cannot deduce ITDs from `Invoice.java`. Thus when ITDs become public API, builds must supply **woven classes** or proper signature metadata to consumers, and runtime JVMs must load that exact woven artifact.

This is a major difference from purely behavioral advice: a public ITD directly impacts consumer **compile-time and binary compatibility**.

## 7. Main program and expected stdout

Create `src/demo/Main.java`:

```java
package demo;

import demo.flow.Inventory;
import demo.flow.OrderService;
import demo.structure.Billable;
import demo.structure.Invoice;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        OrderService service = new OrderService();
        service.checkout();

        new Inventory().read("outside");

        Invoice invoice = new Invoice(42);
        System.out.println(invoice.label());
        System.out.println("BILLABLE:" + (invoice instanceof Billable));
    }
}
```

When compiled and woven together with both aspects, **application stdout** is:

```text
CHECKOUT START
FLOW: inventory read inside checkout
INVENTORY:inside
CHECKOUT END
INVENTORY:outside
INVOICE:42
BILLABLE:true
```

**Line-by-line explanation:**

1. `CHECKOUT START` prints before checkout calls `Inventory`.
2. `FLOW: ...` appears **once** because `Inventory.read("inside")` executes within checkout's dynamic control flow.
3. `INVENTORY:inside` is the original business output; `CHECKOUT END` shows checkout completed uninterrupted.
4. `INVENTORY:outside` prints with **no** second `FLOW: ...` line, despite executing **the exact same `Inventory.read` method**.
5. `INVOICE:42` proves the ITD-introduced `label()` method was called.
6. `BILLABLE:true` proves the interface relationship was woven into the type.

The last two lines do **not** mean `Invoice` is wrapped in a proxy or inside checkout's call stack; they result from class-structure transformation.

## 8. Compiling/weaving and running with Java 17+

Example commands use a **POSIX/bash** terminal inside `aop-control-type-lab`. You need JDK 17+ and an AspectJ compiler targeting Java 17. This example picks **AspectJ 1.9.24** with matching compiler and runtime versions.

### 8.1. Preparing tools

```bash
mkdir -p tools build/woven

curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjtools/1.9.24/aspectjtools-1.9.24.jar \
  -o tools/aspectjtools-1.9.24.jar

curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjrt/1.9.24/aspectjrt-1.9.24.jar \
  -o tools/aspectjrt-1.9.24.jar
```

**Clean-build note:** the commands below assume `build/woven` contains no bytecode from prior builds. In pipelines, clean **only this lab's** output directory before an independent compile so stale classes do not leak in; leave unrelated projects untouched.

### 8.2. Single-pass compile-time weaving

```bash
java -cp tools/aspectjtools-1.9.24.jar \
  org.aspectj.tools.ajc.Main \
  -17 -encoding UTF-8 \
  -classpath tools/aspectjrt-1.9.24.jar \
  -showWeaveInfo \
  -d build/woven \
  src/demo/flow/Inventory.java \
  src/demo/flow/OrderService.java \
  src/demo/structure/Billable.java \
  src/demo/structure/Invoice.java \
  src/demo/aspect/FlowTrace.aj \
  src/demo/aspect/InvoiceExtension.aj \
  src/demo/Main.java
```

`java -cp ... org.aspectj.tools.ajc.Main` invokes the AspectJ compiler. `-17` targets Java 17 source/bytecode, `-d` sets the output directory for **woven classes**, and `-showWeaveInfo` prints applied join points and declarations. Log formatting and line counts vary across compiler versions, so never assert against hardcoded weave report wording.

The compiler must see `InvoiceExtension.aj` when compiling `Main.java`, which calls `Invoice.label()`. Running `javac src/demo/Main.java` alone on unwoven sources is **not equivalent** and will fail to resolve the introduced method.

### 8.3. Running the program

```bash
java -cp "build/woven:tools/aspectjrt-1.9.24.jar" demo.Main
```

Stdout must match section 7. On Windows, replace `:` with `;` as the classpath separator per platform JVM conventions.

### 8.4. Packaging and inspecting the woven artifact

```bash
jar --create \
  --file build/control-type-woven.jar \
  -C build/woven .

jar --list --file build/control-type-woven.jar

javap -classpath build/control-type-woven.jar \
  -p demo.structure.Invoice
```

Checks to perform:

- The JAR contains `demo/flow/Inventory.class`, `demo/flow/OrderService.class`, `demo/structure/Invoice.class`, `demo/structure/Billable.class`, `demo/Main.class`, and the aspect classes.
- `javap -p` on woven `Invoice` shows `label()` and `implements Billable` consistent with compilation output (signature formatting may vary).
- Disassembling `Inventory.read` also confirms woven advice logic; for dynamic pointcuts, the compiler may emit runtime test helpers. Helper names are implementation details, not long-term contracts.
- Re-run **the final JAR itself** to catch cases where unwoven classes were accidentally packaged:

```bash
java -cp "build/control-type-woven.jar:tools/aspectjrt-1.9.24.jar" \
  demo.Main
```

Output must match section 7. The example JAR **does not embed** `aspectjrt`; deployments must distribute the runtime dependency or build an appropriate self-contained package.

## 9. Positive and negative testing for `cflow`

### 9.1. The essential test pair

- **Positive case:** `Inventory.read("inside")` runs during checkout → emits one `FLOW` line.
- **Negative case:** `Inventory.read("outside")` runs outside checkout → emits zero `FLOW` lines.

Testing merely “the program prints `FLOW`” would let `execution(void Inventory.read(String))` without `cflow` pass. Verify **which** call was intercepted, not merely a count of at least one.

Shell script testing standalone output:

```bash
actual=$(java -cp \
  "build/control-type-woven.jar:tools/aspectjrt-1.9.24.jar" \
  demo.Main)

expected=$(printf '%s\n' \
  'CHECKOUT START' \
  'FLOW: inventory read inside checkout' \
  'INVENTORY:inside' \
  'CHECKOUT END' \
  'INVENTORY:outside' \
  'INVOICE:42' \
  'BILLABLE:true')

test "$actual" = "$expected"
```

`test` returns non-zero if advice is missing, extra logging fires outside checkout, or ITD output fails. This tests **a single-threaded program with deterministic stdout**. In production, multi-threaded logs interleave: assert via per-request event/correlation IDs rather than assuming global log ordering.

### 9.2. Scope-expanding variants

**Variant 1 – checkout calls through a helper.** Add a synchronous helper invoked from checkout, which then calls `Inventory.read`. `read` still lies within checkout's dynamic control flow and must be traced. This proves `cflow` matches more than direct callers.

**Variant 2 – handing off to another thread.** If checkout spawns async work executing later or on another thread, never assume checkout's dynamic control flow propagates there automatically. In standard AspectJ, `cflow` tracks the active call flow on the current execution thread and does not automatically carry business context across async boundaries. Tracing across threads/tasks requires explicit context propagation designed and tested separately.

**Variant 3 – nested or recursive calls.** When checkout runs nested or recursively, `cflow` scope can span multiple active levels; analyze whether a `read` belongs to active scopes. Never assume one `read` always has a single checkout root.

**Variant 4 – adding dynamic argument conditions.** To trace only a specific SKU, combine argument binding per tool capabilities. Measure added runtime check cost and handle `null` or argument runtime types carefully.

### 9.3. Runtime cost of `cflow`

Pure signature/type conditions filter many join points at weave time. `cflow` must maintain and check control-flow scope state at runtime; exact helper code and overhead depend on the weaver. On very hot paths, tracing every read can add substantial allocations, log I/O, and latency. Measure under representative workloads and tighten static pointcut bounds as much as possible; never attach `cflow` across all executions application-wide needlessly.

## 10. Testing type structure after ITD

### 10.1. Why is an `instanceof` test necessary?

Checking only the string `INVOICE:42` could be satisfied by an external utility method or formatter without proving `Invoice` itself was extended. This exercise requires **two independent proofs**:

1. An `Invoice` instance directly exposes `label()` after compile/weave.
2. That instance satisfies `instanceof Billable` because `declare parents` took effect.

`javap` provides supporting proof in the classfile, yet runtime behavior still needs testing.

### 10.2. Counter-proof experiments

Educational checks performed on separate builds:

- **Remove the ITD method `label()`:** `Main.java` calling `label()` should fail to compile without equivalent changes, confirming consumers depend on the woven structural addition.
- **Remove `declare parents`:** `label()` may still exist while `implements Billable` fails the contract; compilation of `instanceof` can vary with type checkers and build setup, so test on woven artifacts rather than assuming one rigid compiler error.
- **Compile consumers against unwoven classes:** plain Java compilers do not automatically see members declared only in `.aj`. Ensure proper outputs and build order.
- **Add a colliding method signature to `Invoice` source:** forces conflict resolution per weaver rules; two conflicting implementations must never be silently “merged”.

### 10.3. Maintainability

ITD lets you add type-contract concerns without modifying many source classes. However, it makes the runtime API **differ** from reading the original source type alone. Therefore:

- Document public members introduced via aspects.
- Ensure IDEs, compilers, tests, and consumers use matching build metadata and classpaths.
- Avoid altering third-party class structures uncontrollably.
- Check binary compatibility and name collisions across dependency upgrades.
- Avoid using ITDs to hide vital type relationships that make code hard to trace for readers.

## 11. Distinguishing `cflow` from easily confused concepts

| Concept | Primary condition | Common mistake |
|---|---|---|
| `execution(P)` | Method/constructor execution or matching join point matching signature/type | Thinking it knows the caller or current business request |
| `call(P)` | Matching call site | Confusing with target execution when caller is unwoven |
| `within(TypePattern)` | Lexical type enclosing the join point | Thinking package/type equals business call stack |
| `withincode(Signature)` | Lexical code body enclosing the join point | Confusing with all nested runtime calls |
| `cflow(P)` | Dynamic control flow rooted at P, including root join point | Thinking it considers only direct callers |
| `cflowbelow(P)` | Dynamic control flow **below** P, excluding root | Thinking it excludes all join points inside the root method |
| `args(...)` | Runtime argument conditions/bindings when supported | Equating with declared parameter signature |
| **ITD** | Adds members/type contracts at weave time | Calling it a dynamic pointcut |

Specifically, `within(OrderService)` selects join points lexically **inside `OrderService`'s code**. It does not select `Inventory.read` executing inside `Inventory` merely because `OrderService.checkout` called it. `cflow` is what expresses the call-stack context the example demands.

## 12. Common pitfalls in this exercise

**Pitfall 1 – omitting the `Inventory` execution condition.** Writing advice on `cflow(checkout)` alone matches huge numbers of join points along the checkout path. **Fix:** combine `execution(Inventory.read) && cflow(checkout)`.

**Pitfall 2 – using `within(OrderService)` instead of `cflow(checkout)`.** `within` is lexical, not a runtime call stack. **Fix:** identify runtime context needs and pick the matching designator.

**Pitfall 3 – believing `cflowbelow` skips `read` called directly inside `checkout`.** `cflowbelow` excludes only the root join point, not executions beneath it. **Fix:** draw the call tree and locate the pointcut root.

**Pitfall 4 – spawning async calls and expecting `cflow` to follow.** Separate threads/tasks do not automatically inherit the original thread's dynamic control flow. **Fix:** build explicit context propagation and test task execution timing.

**Pitfall 5 – thinking ITD is just a utility method.** External utilities never add real methods or interfaces onto `Invoice`. **Fix:** test `Invoice.label()` and `instanceof Billable` on the woven class.

**Pitfall 6 – compiling `Main.java` with `javac` against raw classes and expecting `label()`.** Plain Java sees only the original API. **Fix:** use AspectJ-aware compilation or place woven artifacts on the compile classpath.

**Pitfall 7 – packaging unwoven classes by mistake.** Build logs look fine yet runtime lacks advice/ITDs because the plain JAR ran. **Fix:** package directly from the woven output directory and test that exact JAR.

**Pitfall 8 – omitting runtime dependencies.** Woven bytecode may require `aspectjrt` or matching helpers. **Fix:** distribute and verify dependencies via actual execution commands.

**Pitfall 9 – failing to test outside checkout.** Overmatching advice still passes if you only look for one `FLOW` line. **Fix:** add negative cases asserting zero traces outside checkout.

**Pitfall 10 – expecting weaving to redefine arbitrary type relationships inside a running JVM.** Structural introductions face compiler/weaver limits and class-definition timing constraints. **Fix:** pick a weaving strategy supporting required structural changes and verify bytecode and runtime.

## 13. Extended exercises

### Exercise A – using `cflowbelow` and explaining the difference

Write a pointcut `insideCheckoutBelow()` using `cflowbelow(execution(void OrderService.checkout()))`. Perform two observations:

- Advice targeting **`checkout` execution itself**: how do `cflow` and `cflowbelow` differ?
- Advice targeting **`Inventory.read` execution beneath checkout**: what stays the same?

A passing solution explains root join point vs. child layers accurately rather than stating only a boolean.

### Exercise B – adding a nested helper

Move `Inventory.read("inside")` into `OrderHelper.load` called by `checkout`. `FlowTrace` needs no knowledge of the helper's name yet must still trace `read` during checkout. Add a negative test calling `OrderHelper.load` outside checkout to verify no trace occurs. This highlights the advantage of **dynamic context** over matching specific caller names.

### Exercise C – adding an interface with a method

Upgrade `Billable` from a marker to a behavioral contract:

```java
package demo.structure;

public interface Billable {
    String label();
}
```

Keep the ITD method `Invoice.label()` and `declare parents`. Recompile and verify that `Billable billable = invoice;` can invoke `billable.label()` after weaving. If the interface requires another unprovided method, the compiler/weaver reports an error; demonstrate full interface compliance.

### Exercise D – controlling timing and logging

Add duration-measuring advice on a defined join point using proper benchmarking practices (warmup, multiple measurement rounds, representative workload) and avoiding heavy logging inside hot loops. Measure both `cflow` overhead and logging I/O; never cite a single `System.nanoTime()` reading as speed proof.

### Exercise E – multi-module build organization

Module A builds woven `Invoice.class`; module B invokes `label()`. Try compiling module B against the **plain JAR** and then against the **woven JAR**. Explain the compile-time visibility and runtime classpath differences. Next, examine having two `Invoice.class` copies on the classpath; identify which one the class loader loads.

## 14. Grading rubric and checklist

| Category | Weight | Evidence |
|---|---:|---|
| Understanding `cflow` / `cflowbelow` | 20% | Accurately explains call stack and root join point |
| Accurate pointcut selection | 20% | Traces `read("inside")`, skips `read("outside")` |
| Structural ITD accuracy | 20% | `Invoice.label()` and `instanceof Billable` work |
| Build / weaving | 15% | JDK 17+, `ajc`, weave info, and final runnable artifact |
| Positive / negative tests | 15% | Assertions for both included and excluded cases |
| Risk analysis | 10% | Covers threading, runtime overhead, classpath, ITD conflicts |

Before finishing, verify:

- [ ] Distinguished **dynamic control-flow pointcut** from **static type introduction**.
- [ ] Built `Main` with the proper compiler/weaver and ran the woven classes.
- [ ] `Inventory.read` has one call inside checkout and one outside checkout.
- [ ] `FLOW` appears once, right before `INVENTORY:inside`.
- [ ] No extra `FLOW` line prints before `INVENTORY:outside`.
- [ ] `label()` is absent from `Invoice` source yet present in the woven artifact.
- [ ] `implements Billable` is real and evaluates `true` at runtime.
- [ ] Reviewed stdout, weave report, disassembly, and final JAR.
- [ ] Did not assume `cflow` propagates automatically across arbitrary threads/tasks.
- [ ] Considered API compatibility and dependency impacts of ITD.

**Key takeaway:** `cflow` expresses **“in which execution context a behavior is occurring”**; ITD expresses **“which additional contracts or members a type gains after weaving”**. They combine smoothly in AOP yet require testing at different layers: **runtime call paths** for dynamic pointcuts and **classfile/API structure** for inter-type declarations.