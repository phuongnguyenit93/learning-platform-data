# Checking Same-Named Types, Overloads, Generics, Inheritance, and Aliases

## Learning Objectives

In static analysis, a bug-finding rule may work accurately on simple examples yet report wrongly when a project uses **two classes with the same name**, **overloaded methods**, **generic types**, **inheritance/overriding**, or **multiple references pointing to the same object** (*aliases*). These cases are very common in Java, where the same method-name string alone does not identify a call, a declared type is not necessarily the runtime type, and copying a collection does not necessarily copy its elements.

This lesson belongs to the **Rule Design and Testing** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is to know how to design a bug pattern with **clear semantics**, translate it into checks on AST/symbols or bytecode/dataflow, and then use counterexample test cases to evaluate false positives/false negatives before deploying the rule to IDE, build, or CI.

After this lesson, you will be able to:

1. Distinguish **simple names**, **fully qualified type names**, and **symbol identities** when classes/methods share names.
2. Resolve **overloads** by parameter types at compile time, distinguishing them from **overrides/dynamic dispatch** at runtime.
3. Explain how **type erasure**, raw types, wildcards, generic bounds, and bridge methods affect rule authoring.
4. Use concepts of **points-to, alias, escape, and heap read/write** to detect returning or storing mutable references directly.
5. Design an illustrative rule checking for **exposed `byte[]` arrays** with valid, invalid, and inconclusive cases.
6. Build a fixture matrix of positive, negative, boundary, and metamorphic tests; verify the rule across refactors and compiler/classpath changes.
7. Report detector limitations explicitly so “no findings” is not confused with “proven safe.”

## 1. Running Problem: Do Not Expose an Object’s Mutable State

We will develop a pedagogical rule named **EXPOSE_MUTABLE_BYTES**. This is a **name invented for this lesson**, not a bug pattern ID guaranteed to exist in SpotBugs, Error Prone, or any specific tool.

**Sample policy:** for application classes marked as needing data encapsulation, detect paths that can:

- **OUT — outbound:** a method directly or indirectly returns **the very `byte[]` array belonging to internal state** to the caller; or
- **IN — inbound:** a constructor/method retains a **caller-supplied `byte[]` reference** in an internal field without making a copy.

Both cases share the same risk: outsiders hold an alias to mutable memory inside the object. This rule does **not** attempt to prove deep immutability for every Java type, does not automatically evaluate all ownership designs, and does not treat every array getter as a bug.

### 1.1. Clear Positive Example

File `LeakyBuffer.java`:

```java
package example.rulelab;

import java.util.Objects;

public final class LeakyBuffer {
    private final byte[] data;

    public LeakyBuffer(byte[] input) {
        this.data = Objects.requireNonNull(input, "input");
        // IN: field retains the exact reference passed by the caller.
    }

    public byte[] bytes() {
        return data;
        // OUT: directly returns the internal array reference.
    }
}
```

Although the field has the `private final` modifier, **only the field reference cannot be reassigned**, while individual array elements remain mutable:

```java
byte[] original = {10, 20};
LeakyBuffer box = new LeakyBuffer(original);

original[0] = 99;           // Mutates the array inside box via input alias.
box.bytes()[1] = 77;        // Mutates the array inside box via output alias.

System.out.println(box.bytes()[0]); // 99
System.out.println(box.bytes()[1]); // 77
```

Here there are two paths breaking encapsulation, corresponding to the **IN** and **OUT** sub-rules. Fixing only the getter without fixing the constructor still allows holders of `original` to mutate internal state.

### 1.2. Negative Example to Recognize

File `DefensiveBuffer.java`:

```java
package example.rulelab;

import java.util.Objects;

public final class DefensiveBuffer {
    private final byte[] data;

    public DefensiveBuffer(byte[] input) {
        this.data = Objects.requireNonNull(input, "input").clone();
    }

    public byte[] bytes() {
        return data.clone();
    }
}
```

For a **one-dimensional array of primitive `byte` elements**, `clone()` creates a new array with identical element values without sharing identity. Callers mutating `input` or the returned array cannot mutate internal `data` through those two paths.

**Conclusion scope:** this is strictly a `byte[]` array aliasing problem. For object arrays or multi-dimensional arrays, `clone()` is usually **shallow** and does not deep-copy nested objects/elements; evaluation must differ.

### 1.3. Categorizing Rule Results

| Outcome | Specific Meaning |
| --- | --- |
| **Finding OUT** | Feasible path exists returning an alias of the internal array outward |
| **Finding IN** | Feasible path exists storing a mutable input alias into a field |
| **No finding within proven scope** | Analyzer examined relevant paths and found no escape under a sufficiently strong model |
| **Unknown / inconclusive** | Insufficient information on helpers, aliases, dispatch, scope, or analysis budget |
| **Not analyzed** | Target/rule did not run; must not be equated with safety |

The rule can be designed **conservatively**: when unable to prove a helper makes a copy, report “possible exposure” or `UNKNOWN` per policy. Disclose this explicitly, because conservatism affects false positives and triage workload.

## 2. Why Matching by Name String Is Insufficient

A flawed rule implementation often starts as:

```text
if (class.simpleName == "BufferBox" &&
    method.name == "bytes"):
    report()
```

That snippet does not know:

- Which package `BufferBox` resides in?
- Which overload of `bytes` it is?
- Which class owns that method, whether it is inherited or overridden?
- Whether it returns a copy or the same reference?
- Whether it is called along a feasible runtime path?

**Simple names are presentation metadata, not strong enough identities for semantic reasoning.**

### 2.1. Simple Name, Fully Qualified Name, and Symbol

Suppose a project has two separate files:

```java
// File: example/domain/Record.java
package example.domain;

public final class Record {
    private final byte[] payload;

    public Record(byte[] payload) {
        this.payload = payload;
    }

    public byte[] payload() {
        return payload;
    }
}
```

```java
// File: example/vendor/Record.java
package example.vendor;

public final class Record {
    private final byte[] payload;

    public Record(byte[] payload) {
        this.payload = payload.clone();
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Both have **simple name `Record`** and method `payload()`, yet carry different meanings:

| Qualified Type | IN Status | OUT Status |
| --- | --- | --- |
| `example.domain.Record` | Stores input directly | Returns field directly |
| `example.vendor.Record` | Clones in constructor | Clones in getter |

If the rule applies to both classes, expected results: the first class yields findings, the second class yields no findings for the two defined alias paths. If policy only targets `example.domain`, **scope by fully qualified name or symbol/package**, never just searching for `Record`.

### 2.2. Java Lacks Arbitrary Import Alias Syntax

In a file wanting to use both `Record`s, fully qualified names can be written:

```java
package example.test;

final class CompareRecords {
    static int combinedLength(
            example.domain.Record a,
            example.vendor.Record b) {
        return a.payload().length + b.payload().length;
    }
}
```

Rule authors should access **resolved type symbols** or binary type identities. Never assume two calls to `payload()` share the same target just because the source text looks identical.

Additional note: **different class loaders can load two classes with the same binary name** as two distinct runtime classes. Most traditional Java analyses assume a single classpath/toolchain namespace; multi-class-loader or dynamically loaded plugin scenarios should be documented as separate assumptions or limitations.

### 2.3. Nested Classes and Type Name Collisions

```java
package example.scope;

final class Outer {
    static final class Record {
        byte[] bytes() {
            return new byte[] {1, 2};
        }
    }
}
```

Source name looks like `Outer.Record` while binary name typically looks like `Outer$Record`; do not conflate a nested class with top-level `example.domain.Record`. When reading bytecode, handle **binary names** properly rather than splitting strings arbitrarily at the last dot.

### 2.4. Variable Name Collisions: Local Shadowing Field

```java
final class ShadowedField {
    private final byte[] data = {1, 2};

    byte[] copy() {
        byte[] data = this.data.clone();
        return data;
    }

    byte[] leak() {
        byte[] data = this.data;
        return data;
    }
}
```

Both methods have `return data`. Yet `data` in `copy()` is a local pointing to a **new array**, while in `leak()` it is a local pointing to the **field’s array**.

A rule matching only token `return data` or seeing `data` match a field name will **false positive on `copy()`** or misunderstand origin. **Symbol resolution + dataflow/points-to** is needed.

## 3. Overloads: Same Name, Multiple Methods with Different Signatures

In Java, **overloading** allows methods in the same class to share a name while differing in **parameter type lists** (including count/order/types); they cannot differ solely in return type.

### 3.1. Overloads with Different Alias Outcomes

```java
package example.rulelab;

import java.nio.charset.Charset;

public final class OverloadBuffer {
    private final byte[] data;

    public OverloadBuffer(byte[] input) {
        data = input.clone();
    }

    public byte[] bytes() {
        return data;                 // OUT: leak.
    }

    public byte[] bytes(boolean copy) {
        return copy ? data.clone() : data;
        // copy=false: leak; copy=true: no OUT leak.
    }

    public String bytes(Charset charset) {
        return new String(data, charset);
        // Returns String instead of mutable array.
    }
}
```

A checker using only the name `bytes` conflates all three methods. A checker using only **return type** is still insufficient: both `bytes()` and `bytes(boolean)` return `byte[]`, yet their leak conditions differ.

| Overload | Return Type | OUT Path |
| --- | --- | --- |
| `bytes()` | `byte[]` | Always returns field alias |
| `bytes(boolean)` | `byte[]` | Leaks when parameter `copy=false` |
| `bytes(Charset)` | `String` | Does not return a `byte[]` alias via return value |

**Do not assert that `bytes(Charset)` has no bugs of any other kind.** It simply does not violate the defined OUT policy by returning a `byte[]` alias.

### 3.2. Overload Resolution Is a Compile-Time Decision

```java
final class OverloadResolution {
    static byte[] view(Object value) {
        return new byte[] {0};  // New array, does not alias input.
    }

    static byte[] view(byte[] value) {
        return value;           // Returns input alias.
    }

    static byte[] demo(byte[] data) {
        Object asObject = data;

        byte[] a = view(data);      // Selects view(byte[]).
        byte[] b = view(asObject);  // Selects view(Object).
        return a;                  // Alias of data.
    }
}
```

**The expression type at the call site** decides the matching overload. `asObject` has runtime value `byte[]` yet compile-time type `Object`, so the compiler picks `view(Object)`.

Note that `demo` creates `b` unused; this illustrates overload selection, not a recommendation to leave unused variables in production code.

### 3.3. What Must a Matcher Compare?

A method identity usually requires:

```text
owner type / binary class
method name
parameter descriptor, including order and array dimensions
static versus instance / invocation kind
resolved target / possible dynamic targets
return descriptor and generic metadata when relevant
```

In JVM bytecode, **method descriptors also contain the return type**, yet **Java’s overloading rules forbid two methods in source with the same name and parameter list differing only in return type**. Do not use the presence of return descriptors in class files to infer Java source overloading on return types.

### 3.4. Autoboxing, Widening, and Varargs

```java
final class SelectOverload {
    static String pick(long number) {
        return "long";
    }

    static String pick(Integer number) {
        return "Integer";
    }

    static String pick(int... numbers) {
        return "varargs";
    }

    static String demo() {
        return pick(1);  // Picks pick(long) via primitive widening.
    }
}
```

In Java overload resolution, methods applicable via primitive widening can be selected before options requiring boxing or varargs, following call resolution phases. Matchers must rely on **resolved method symbols / bytecode invocations**, rather than guessing from name strings and runtime types.

### 3.5. Overloading Is Not Overriding

```java
class BasePrinter {
    String display(Object input) {
        return "base-object";
    }
}

class ChildPrinter extends BasePrinter {
    String display(String input) {
        return "child-string";
    }
}
```

`ChildPrinter.display(String)` is an **overload**, not an override of `BasePrinter.display(Object)`. Calling `display(Object)` on a `ChildPrinter` receiver can still execute the base class implementation. If a checker assumes a same-named method in a subclass always overrides the base method, the rule picks the wrong target.

## 4. Generics: Type Arguments Matter Yet Can Be Erased

Java generics support source-level type checking; upon compilation, most type argument information undergoes **erasure** from method descriptors and runtime representations. Therefore, AST analyzers and bytecode analyzers may have different amounts of generic information.

### 4.1. Raw Types and Generic Types Are Not Equivalent

```java
import java.util.List;

final class GenericExamples {
    static int firstLength(List<String> names) {
        return names.get(0).length();
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    static List<String> unsafeCast(List input) {
        return input;
    }
}
```

`unsafeCast` accepts raw `List` and treats it as `List<String>`, potentially placing an `Integer` where callers expect `String`. Suppression only silences compiler diagnostics; **it does not fix runtime**.

A static rule may need value origins, generic type bounds, and unchecked conversions, not just `List` in the descriptor.

### 4.2. Two Generic Overloads with Identical Erasure Are Invalid

**The following example intentionally does not compile:**

```java
// Compile-error example; do not place both methods in a runnable Java fixture.
void consume(java.util.List<String> values) {}
void consume(java.util.List<Integer> values) {}
// Name clash: both methods have the same erasure.
```

Both parameter lists erase to `List`. Hence these are **not** two valid overloads merely because type arguments differ. When designing a test harness, classify fixtures into **valid Java** for running detectors and **invalid Java** for testing compiler/diagnostics, rather than mixing them and blaming the analyzer for failing to produce bytecode.

### 4.3. Generic Containers and Element Aliases

```java
import java.util.List;

final class GenericContainer<T> {
    private final List<T> values;

    GenericContainer(List<T> values) {
        this.values = List.copyOf(values);
    }

    List<T> values() {
        return values; // Does not return a mutable list structure.
    }
}
```

If `T=String`, `String` itself is immutable. Yet if `T=byte[]`:

```java
byte[] original = {1, 2};
GenericContainer<byte[]> box =
        new GenericContainer<>(List.of(original));
box.values().get(0)[0] = 9; // Mutates the byte[] element via alias.
```

**`List.copyOf` makes a structural copy of the list without deep-copying elements.** Therefore, outcomes differ by **ownership granularity**:

| Property Under Check | Conclusion |
| --- | --- |
| Can the caller add/remove elements via `values()`? | No, the list does not support mutators |
| Can the caller mutate a `byte[]` element? | Yes, the `byte[]` array remains mutable and aliased |
| Is returning `List<T>` always a leak? | No; depends on T, creation/ownership, and contracts |
| Does `List.copyOf` deep-copy `byte[]`? | No |

If our rule only detects **directly returning `byte[]` from a field**, it may **intentionally ignore** this nested alias case. Detecting **deep representation exposure** requires a different, costlier rule/model whose scope must be clearly documented.

### 4.4. Generic Wrappers Can Hide Array Runtime Types

```java
final class GenericHolder<T> {
    private final T value;

    GenericHolder(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

With `GenericHolder<byte[]>`, `get()` returns a potentially mutable array reference. With `GenericHolder<String>`, the string is immutable.

An analyzer seeing only bytecode method `get()Ljava/lang/Object;` lacks enough information to decide whether it is `byte[]` at all callers. It can:

- Use generic `Signature` metadata when present.
- Inspect type instantiations and casts at call sites.
- Use points-to/heap models to know which objects are stored.
- Or return `UNKNOWN` if runtime type cannot be proven.

**Never hard-code every `T` as mutable and report on every generic getter**; that easily creates false positives.

### 4.5. Wildcards, Bounds, and Type Variance

```java
import java.util.List;

static int totalLength(List<? extends CharSequence> values) {
    int total = 0;
    for (CharSequence value : values) {
        total += value.length();
    }
    return total;
}
```

`? extends CharSequence` allows reading elements as `CharSequence`, yet **does not** guarantee every element is `String` or immutable; `StringBuilder` also implements `CharSequence` and is mutable.

A rule identifying “immutable object” merely because the generic upper bound is `CharSequence` would be wrong. Distinguish **upper-bound type info** from **concrete allocation types and ownership**.

## 5. Bridge Methods and Synthetic Bytecode

The Java compiler can generate **bridge methods** to preserve polymorphism after type erasure or covariant returns. This is a special situation for bytecode analysis tools.

### 5.1. Valid Example

```java
class Cell<T> {
    T value() {
        return null;
    }
}

final class ByteCell extends Cell<byte[]> {
    private final byte[] data = {1, 2};

    @Override
    byte[] value() {
        return data; // Returns field alias.
    }
}
```

After erasure, the declaration in `Cell<T>` has a return descriptor of `Object`, whereas overriding `ByteCell.value()` returns `byte[]`. The compiler can emit a synthetic bridge method in `ByteCell` delegating from the `Object`-returning descriptor to the `byte[]`-returning implementation.

A naive bytecode detector might:

- Report **two findings** for the same array exposure: one on the implementation and one on the bridge.
- Miss the implementation because it only searches descriptor `()Ljava/lang/Object;` or only `()[B`.
- Pair the bridge with an unrelated method in the class hierarchy.

### 5.2. Proper Handling

1. Distinguish **source-declared methods** from **compiler-generated bridge/synthetic methods**.
2. Use `ACC_BRIDGE`, `ACC_SYNTHETIC`, or corresponding metadata when available.
3. Track which method a bridge delegates to.
4. **Deduplicate findings by behavior/source origin** without erasing real error paths.
5. Verify whether polymorphic calls through `Cell<byte[]>` reach the `ByteCell` implementation.

Illustrative command for learners to inspect on their own:

```sh
javap -c -p -v ByteCell
```

Not every generic method generates a bridge; bridge emission depends on override relationships and compiler bytecode generation. **This lesson does not execute `javap` or compile fixtures**, as the current step is Knowledge authoring rather than Content QA.

## 6. Inheritance: Overriding, Hiding, and Dynamic Dispatch

**Overloads** are chosen by compile-time types and parameter lists. **Overrides** allow an instance method implementation to be chosen by the runtime class of the receiver.

### 6.1. Base Class Leaks, Subclass Override Makes a Copy

```java
class BaseBuffer {
    protected final byte[] data;

    BaseBuffer(byte[] input) {
        data = input.clone();
    }

    byte[] bytes() {
        return data;             // OUT in BaseBuffer.
    }
}

final class SafeChildBuffer extends BaseBuffer {
    SafeChildBuffer(byte[] input) {
        super(input);
    }

    @Override
    byte[] bytes() {
        return super.bytes().clone();
    }
}
```

The following two calls behave differently:

```java
BaseBuffer base = new BaseBuffer(new byte[] {1});
BaseBuffer childAsBase = new SafeChildBuffer(new byte[] {1});

byte[] exposed = base.bytes();        // BaseBuffer.bytes: field alias.
byte[] copied = childAsBase.bytes();  // SafeChildBuffer.bytes: clone.
```

**Conclusions by method target:**

- `BaseBuffer.bytes` has a path returning a field alias.
- `SafeChildBuffer.bytes` returns a fresh array in this code.
- At a call site with receiver declared as `BaseBuffer` where runtime types may span multiple subtypes, consider **the set of feasible dynamic targets**.

If an analyzer looks only at declared type `BaseBuffer`, it may report a false positive at a call site where the receiver is definitely `SafeChildBuffer`. If it looks only at `SafeChildBuffer` while runtime can also be `BaseBuffer`, it may miss a leak path.

### 6.2. Which Method Does `super` Call?

In `SafeChildBuffer.bytes()`, `super.bytes()` **calls the base class implementation** and then `clone()`s the result. Calling `super` does not dispatch back down to subclass overrides.

Rule model needed:

```text
BaseBuffer.bytes():
    return alias field data

SafeChildBuffer.bytes():
    temp := BaseBuffer.bytes() via super
    return clone(temp)
    => return fresh byte[]
```

Do not conclude “method is safe because it calls a safe method” or “method is unsafe because it calls an unsafe method”: **track the returned value after the call and before escape**.

### 6.3. `static` Methods Are Hiding, Not Overriding

```java
class ParentUtility {
    static String label() {
        return "parent";
    }
}

class ChildUtility extends ParentUtility {
    static String label() {
        return "child";
    }
}
```

A `static` method in a subclass **hides** the base method; it does not participate in virtual dispatch like instance overrides. Analyzers must not use the runtime type of a receiver to pick a `static` target via override logic. Similarly, `private` methods are not overridden under standard virtual dispatch rules.

### 6.4. Interface Default Methods and Multiple Implementations

```java
interface BytesProvider {
    byte[] bytes();
}

final class FreshProvider implements BytesProvider {
    public byte[] bytes() {
        return new byte[] {1, 2};
    }
}

final class SharedProvider implements BytesProvider {
    private final byte[] data = {1, 2};

    public byte[] bytes() {
        return data;
    }
}
```

With `BytesProvider provider`, the target set may include multiple implementations. If the receiver comes from dependency injection or `ServiceLoader`, the call graph needs to reflect genuinely feasible classes under configuration; reflection/plugins can cause missing or extra targets.

**Reporting at implementation vs. reporting at call site are two different decisions.** A source-level rule can report directly at `SharedProvider.bytes()` without proving a specific caller. A call-site-level rule wanting to know risk within an entry point must check reachability and dispatch.

## 7. Aliases: One Object, Multiple Reference Names

A program can have multiple variables pointing to the same array:

```java
byte[] first = {1, 2};
byte[] second = first;
second[0] = 9;

System.out.println(first[0]); // 9
```

No new array is created after `second = first`; both variables point to one heap object.

### 7.1. Heap Graph and Points-To

Suppose the array allocation site in `LeakyBuffer` is `ℓ1`:

```text
caller.input ─┐
              ├──> ℓ1 : byte[]{10,20}
box.data ─────┤
              │
getter.result ┘
```

The **points-to set** of an expression is the set of abstract heap locations it may point to:

```text
Pt(caller.input)   = {ℓ1}
Pt(box.data)       = {ℓ1}
Pt(getter.result)  = {ℓ1}
```

A criterion that **can** warn on OUT:

```text
Exists feasible path:
    Pt(returnValue) ∩ Pt(internalMutableField) ≠ ∅
    AND returned alias is accessible to an external caller
```

This is an abstract criterion. **A non-empty intersection of two points-to sets is a “may alias” signal**, not proof by itself of a concrete execution if the analysis merges states too broadly. The rule can report “possible exposure” or require additional path feasibility to reduce false positives.

### 7.2. Passing Aliases Through Locals and Helpers

```java
final class AliasThroughLocal {
    private final byte[] data = {1, 2};

    byte[] unsafe() {
        byte[] local = data;
        return local;
    }

    byte[] safe() {
        byte[] local = data.clone();
        return local;
    }
}
```

A rule looking only for AST pattern `return this.data` will **miss `unsafe()`**. Dataflow linking `local` to the field is needed.

Adding helpers:

```java
final class ByteHelpers {
    static byte[] identity(byte[] input) {
        return input;
    }

    static byte[] duplicate(byte[] input) {
        return input.clone();
    }
}

final class AliasThroughCall {
    private final byte[] data = {1, 2};

    byte[] unsafe() {
        return ByteHelpers.identity(data);
    }

    byte[] safe() {
        return ByteHelpers.duplicate(data);
    }
}
```

The rule needs interprocedural summaries:

```text
identity(x): returns alias(x)
duplicate(x): returns fresh copy of x
```

If a helper lacks source/bytecode or a summary, do not automatically assume it “always returns a copy.” You can choose a conservative warning, `UNKNOWN`, or another policy, provided it is consistent and tested.

### 7.3. Branches and Joins Can Make Aliasing “Possible”

```java
final class ConditionalAlias {
    private final byte[] data = {1, 2};

    byte[] bytes(boolean defensive) {
        return defensive ? data.clone() : data;
    }
}
```

| Condition | Return Value | OUT Assessment |
| --- | --- | --- |
| `defensive=true` | Fresh clone | No leak |
| `defensive=false` | Original field reference | Leak |

If the analyzer merges both branches, it may keep:

```text
Pt(return) = {freshAllocation, internalData}
```

This suffices to emit a **possible exposure** warning when the boolean input is unconstrained. Yet at a call site where `defensive` is always true, losing the caller constraint can cause a false positive **for that call site**, even though the method still has a dangerous path when called with false.

**Specify whether the rule reports “the method can leak” or “this call site definitely/possibly leaks.”** The two goals use different evaluation criteria.

### 7.4. Strong Updates, Weak Updates, and Aliases

Example:

```java
byte[] first = {1};
byte[] second = first;
first = new byte[] {2};
```

After reassigning `first`, `second` still points to the old array. Reassigning a **local reference** does not mutate the old array; whereas `second[0]=7` mutates the contents of the array `second` points to.

Heap analysis can use:

- **Strong update** when knowing exactly which single location is modified, replacing old facts for that location.
- **Weak update** when unsure which location is modified, conservatively merging old and new states.

An alias rule must not infer that `first=new byte[]{2}` automatically makes `second` point to the new array. That confusion causes false negatives or false positives in escape analysis.

### 7.5. Wrappers Are Not Always Copies

```java
import java.nio.ByteBuffer;

final class ByteBufferView {
    private final byte[] data = {1, 2};

    ByteBuffer view() {
        return ByteBuffer.wrap(data);
    }
}
```

`ByteBuffer.wrap(data)` creates a buffer whose **backing array is `data` itself**. Callers can write into the buffer and alter the internal array (when the buffer is writable).

If the rule expands to catch **aliases through views**, it must have a summary for `ByteBuffer.wrap`. A rule checking only return type `byte[]` will miss this form.

**Do not infer that `asReadOnlyBuffer()` creates an independent snapshot**: a read-only view forbids writing through that view, yet may still reflect mutations made through other aliases to the backing storage. Distinguish **write permission via a reference** from **shared state**.

## 8. Multi-Dimensional Arrays and Shallow Copies

Consider:

```java
final class MatrixHolder {
    private final byte[][] rows;

    MatrixHolder(byte[][] input) {
        rows = input.clone();
    }

    byte[][] rows() {
        return rows.clone();
    }
}
```

For `byte[][]`, `clone()` in both places only copies the **outer array**, keeping aliases to each inner `byte[]`.

```java
byte[][] source = { {1, 2} };
MatrixHolder box = new MatrixHolder(source);

source[0][0] = 8;        // Inner array is shared.
System.out.println(box.rows()[0][0]); // 8

box.rows()[0][1] = 7;   // Can mutate box's inner array.
```

If the rule is specialized for one-dimensional `byte[]` and **does not consider nested arrays**, do not claim `MatrixHolder` is safe just because `clone` is present. If extending the rule to deep exposure, distinguish array dimensions and each allocation/alias level.

A simple deep copy for a two-dimensional array might be:

```java
static byte[][] deepCopy(byte[][] source) {
    byte[][] copy = new byte[source.length][];
    for (int i = 0; i < source.length; i++) {
        copy[i] = source[i].clone();
    }
    return copy;
}
```

This example assumes `source` and each row `source[i]` are non-null. If the contract permits null rows, handle that case separately. Soundness of a **deep-copy summary** must rest on actual preconditions, not be inferred from the method name `deepCopy`.

## 9. From Semantics to Detector Implementation

Before writing rule code, lock down the **detection contract**:

```text
Rule name: EXPOSE_MUTABLE_BYTES (illustrative)

Target:
    Application classes within the selected scope.

OUT:
    Method has a feasible path returning a reference to the mutable
    byte[] held in an internal field or reachable mutable state.

IN:
    Constructor/method has a feasible path storing a caller-controlled
    byte[] reference into an internal field without copying or valid
    ownership transfer.

Safe exemplars:
    byte[].clone(), Arrays.copyOf(...) with appropriate length,
    fresh byte[] constructed without retaining mutable aliases.

Unknown:
    External helper/dispatch/heap model has insufficient information.
```

**Rule limits must be declared**: direct 1D `byte[]` only or also containers/generics/ByteBuffer; whether callbacks and reflection are considered; whether ownership transfer via annotations/contracts is accepted; and whether the rule reports **possible** or **proven** exposure.

### 9.1. Conceptual Implementation Model

```mermaid
flowchart TD
    S["Parse source / load bytecode"] --> T["Resolve type symbols and method descriptors"]
    T --> M["Identify candidate fields, parameters, returns"]
    M --> C["Build CFG and call/heap summaries"]
    C --> P["Track points-to + path conditions"]
    P --> D{"May alias escape across boundary?"}
    D -- "Yes" --> F["Finding with rule ID, location, trace"]
    D -- "No, sufficient proof" --> N["No finding for this rule"]
    D -- "Unknown / budget exhausted" --> U["Unknown or conservative possible finding"]
```

Not every analyzer has this exact pipeline. An AST checker may recognize simple patterns without building a points-to graph; a bytecode analyzer may require CFGs and interprocedural summaries. **Detector capabilities must match the coverage published in documentation.**

### 9.2. Symbol-Focused Pseudocode, Not Name-Focused

```text
for each candidate class C in actualAnalysisTargets:
    determine type identity: package/binary name/symbol
    for each method M with resolved signature:
        if M is compiler-generated bridge:
            map to its delegated source implementation when possible

        CFG := buildControlFlow(M)
        state := analyzeReferencesAndHeap(CFG, summaries, callTargets)

        for each return statement or return instruction R:
            if mayReturnAliasOfMutableInternalByteArray(state, R):
                report OUT with origin, path, call chain, confidence

        for each field store W:
            if mayStoreExternalByteArrayAlias(state, W):
                report IN with origin, path, field, confidence

        if state is incomplete or unknown:
            record completeness limitation explicitly
```

This pseudocode **is not executable code**. It illustrates that the rule needs to answer questions about value origin, not just match strings `getBytes` or `return data`.

### 9.3. Designing Intermediate Data

A simple abstract value might carry:

```text
AbstractReference {
    staticTypeSymbol
    possibleRuntimeTypes
    pointsToLocations
    ownership: INTERNAL | EXTERNAL | FRESH | UNKNOWN
    mutability: MUTABLE | IMMUTABLE | UNKNOWN
    pathCondition
}
```

State sets can be joined across branches. If `pointsToLocations` contains both internal and fresh allocations, the OUT rule can report **possible escape** while recording the triggering condition for reviewer verification.

This definition is a suggested model; in real systems, *may-alias* vs. *must-alias*, field/context sensitivity, lifetime, heap effects, and computational cost must be weighed.

### 9.4. Dataflow and Interprocedural Summaries

Example:

```text
ByteHelpers.identity(arg0):
    returnAliases = {arg0}
    writes = none

ByteHelpers.duplicate(arg0):
    returnAliases = {freshAllocation}
    reads = {arg0 contents}
    writes = none
```

After refactoring a helper, **old summaries may become invalid**. If the analyzer uses an incremental cache, dependent callers must be invalidated along the dependency graph. Never retain a safe conclusion just because the caller source did not change.

## 10. Analyzing the Same Finding from Source vs. Bytecode

A source-based rule has symbol tables/ASTs; a bytecode-based rule sees instructions, class names, method descriptors, and metadata retained after compilation.

### 10.1. What Source-Based Checkers Must Verify

| Source Construct | Data Needed | Risk Using Text Only |
| --- | --- | --- |
| `Record` colliding simple name | Resolved fully qualified type | Mixing classes from different packages |
| `return data` | Local/field symbol + reaching definitions | Confusing local copy with field alias |
| `bytes(...)` overload | Resolved method symbol | Applying rule to wrong overload |
| `List<T>` | Instantiated type, bounds, conversions | Treating every T as immutable or mutable |
| `@Override`/hierarchy | Override relationships + dynamic targets | Attributing subclass method wrongly |
| Helper call | Summary and side effects | Treating unknown call as a copy |

### 10.2. What Bytecode-Based Checkers Must Verify

| Bytecode Situation | Data Needed | Common Pitfalls |
| --- | --- | --- |
| Two `Record`s | Internal/binary class names | Comparing by simple name |
| Overloads | Method name + descriptor + invocation kind | Confusing `bytes()` and `bytes(Z)` |
| Generic erasure | Signature metadata + callsite types/heap | Missing `T=byte[]` |
| Bridge/synthetic | Access flags, delegate relation | Duplicate findings |
| Overrides | Class hierarchy + possible receiver types | Missing dynamic call targets |
| Aliases | Reference load/store, heap/points-to | Confusing `clone` with identity |
| Source mapping | Line number / source metadata | Pinning issue to wrong line from stale build |

An `areturn` instruction in bytecode only shows the method returns **a reference**, not whether that reference is **fresh** or an alias. Instructions creating/assigning/passing the value up to return must be tracked.

### 10.3. Descriptor Names to Understand

The JVM uses compact descriptors:

```text
I                int
Z                boolean
[B               byte[]
Ljava/lang/String; String
Ljava/lang/Object; Object

bytes() returns byte[]:
    ()[B

bytes(boolean) returns byte[]:
    (Z)[B

bytes(Charset) returns String:
    (Ljava/nio/charset/Charset;)Ljava/lang/String;
```

Generic type arguments generally do not appear in descriptors such as `List<String>` or `List<byte[]>`; extra information may reside in the `Signature` attribute or be inferred from call sites. Bytecode matchers must understand **what descriptors show and what they omit**.

## 11. Rule Test Matrix: Negative Controls Are Mandatory

A rule cannot be evaluated solely by creating one example where it emits a finding. Check **false positives**, **false negatives**, boundary cases, and repeatability across refactors.

### 11.1. Core Matrix

| ID | Case | Expected Result | Reason |
| --- | --- | --- | --- |
| P01 | Constructor retains `byte[] input` directly | Finding **IN** | Caller still holds mutable alias |
| P02 | Getter returns `this.data` | Finding **OUT** | Returns field reference |
| N01 | Constructor uses `input.clone()` | No IN | Field holds fresh array |
| N02 | Getter uses `data.clone()` | No OUT | Returns fresh array |
| P03 | Local `temp=data; return temp` | OUT | Alias via local |
| N03 | Local `temp=data.clone(); return temp` | No OUT | Local points to fresh array |
| P04 | `identity(data)` | OUT | Summary returns alias |
| N04 | `duplicate(data)` | No OUT | Summary returns copy |
| P05 | `condition ? data : data.clone()` | Possible OUT | Path exists returning field |
| N05 | Method returns `new byte[]{...}` | No OUT | Fresh array |
| P06 | Method returns `Object` yet value is `data` | OUT if policy tracks runtime aliases | Return type does not rule out leak |
| P07 | `ByteBuffer.wrap(data)` | Finding if rule covers mutable views | Shared backing array |
| P08 | Generic `Holder<byte[]>` returns field | Finding if rule covers generic objects | Concrete type has mutable array |
| N06 | Generic `Holder<String>` | No `byte[]` finding | String is not `byte[]` |
| P09 | Base method returns field | OUT | Return alias path exists |
| N07 | Child override returns `super.bytes().clone()` | No OUT at child implementation | Fresh copy |
| P10 | `byte[][]` clones only outer array | Deep-exposure finding if rule extends | Inner arrays still aliased |
| N08 | Same-named class in different package copies safely | No finding | Type identity must distinguish |

**Not every row belongs in a minimal rule version’s scope.** When choosing a narrow scope, mark out-of-scope rows as **NOT_SUPPORTED**, never silently calling them passing tests. Rows saying “if rule covers” are optional extensions depending on design goals.

### 11.2. Pairwise Matrix Across Axes

Testing the full Cartesian product is unnecessary if combinations explode, yet at least cover key intersections:

| Axis A | Axis B | Key Case |
| --- | --- | --- |
| Same simple name | Different package | One class leaks, one class safe |
| Overload | Different parameters | Same name, different alias outcomes |
| Overload | Boxing/widening | Resolved target differs from text guess |
| Generics | `byte[]` vs `String` | Mutable array vs immutable String |
| Generics | Bridge method | No duplicate findings |
| Inheritance | Base leaks/child safe | Dynamic dispatch and overriding |
| Alias | Local shadowing | Same variable name, different heap origin |
| Alias | Helper summary | Identity vs defensive copy |
| Alias | CFG branches | May-alias with path condition |
| Copy | `byte[]` vs `byte[][]` | Shallow copy vs deep copy |

**Pairwise testing** reduces fixture counts when axes have many values, yet does not guarantee catching bugs triggered only when 3–4 factors interact simultaneously. Retain critical combined cases aligned with the rule’s threat model and real codebase.

## 12. Executable Java Fixtures to Prove Aliasing

To verify runtime behavior, use `LeakyBuffer` and `DefensiveBuffer` from Section 1. Both classes share a similar API for comparison, differing in copy policy.

JUnit 5 example:

```java
package example.rulelab;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ByteArrayExposureTest {
    @Test
    void leakyConstructorRetainsExternalAlias() {
        byte[] input = {1, 2};
        LeakyBuffer box = new LeakyBuffer(input);
        input[0] = 8;
        assertEquals(8, box.bytes()[0]);
    }

    @Test
    void leakyGetterExposesInternalArray() {
        LeakyBuffer box = new LeakyBuffer(new byte[] {1, 2});
        byte[] exposed = box.bytes();
        exposed[1] = 7;
        assertEquals(7, box.bytes()[1]);
    }

    @Test
    void defensiveConstructorIsolatedFromInput() {
        byte[] input = {1, 2};
        DefensiveBuffer box = new DefensiveBuffer(input);
        input[0] = 8;
        assertArrayEquals(new byte[] {1, 2}, box.bytes());
    }

    @Test
    void defensiveGetterDoesNotShareArray() {
        DefensiveBuffer box = new DefensiveBuffer(new byte[] {1, 2});
        byte[] result = box.bytes();
        result[1] = 7;
        assertArrayEquals(new byte[] {1, 2}, box.bytes());
    }
}
```

**The four runtime tests above verify aliasing in concrete examples; they do not prove the static detector found the bug.** Run the analyzer on the same fixtures and inspect **rule IDs and finding locations**.

### 12.1. Testing Non-Equivalent Overloads

```java
package example.rulelab;

import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class OverloadBufferTest {
    @Test
    void zeroArgumentMethodExposesAlias() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});
        byte[] live = box.bytes();
        live[0] = 67;
        assertEquals(67, box.bytes()[0]);
    }

    @Test
    void conditionalOverloadIsSafeOnlyForTrue() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});

        byte[] safe = box.bytes(true);
        safe[0] = 70;
        assertEquals(65, box.bytes()[0]);

        byte[] unsafe = box.bytes(false);
        unsafe[0] = 90;
        assertEquals(90, box.bytes()[0]);
    }

    @Test
    void charsetOverloadReturnsStringNotByteArray() {
        OverloadBuffer box = new OverloadBuffer(new byte[] {65, 66});
        assertEquals("AB", box.bytes(StandardCharsets.US_ASCII));
    }
}
```

When running the rule:

- `OverloadBuffer.bytes()` must be accurately recognized as the zero-argument method.
- `bytes(boolean)` requires branch analysis support if the rule claims path sensitivity.
- `bytes(Charset)` **must not** be flagged OUT merely for sharing the name.

### 12.2. Inheritance Tests Must Account for Receiver Identity

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class InheritanceAliasTest {
    @Test
    void baseReturnsLiveArray() {
        BaseBuffer box = new BaseBuffer(new byte[] {1});
        byte[] exposed = box.bytes();
        exposed[0] = 9;
        assertEquals(9, box.bytes()[0]);
    }

    @Test
    void childOverrideReturnsCopyEvenViaBaseReference() {
        BaseBuffer box = new SafeChildBuffer(new byte[] {1});
        byte[] copied = box.bytes();
        copied[0] = 9;
        assertEquals(1, box.bytes()[0]);
    }
}
```

Because overriding applies to instance methods, `box.bytes()` on a receiver with runtime type `SafeChildBuffer` dispatches to the override, even though `box` is declared with type `BaseBuffer`.

## 13. Testing the Rule Itself: Oracles, Expected Findings, and Harnesses

Runtime JUnit only proves specific executions. Testing a **static analysis rule** requires an oracle for **expected findings**.

### 13.1. Fixture Structure

```text
rule-tests/
  positive/
    InboundAlias.java
    OutboundAlias.java
    LocalAlias.java
    OverloadAlias.java
    BridgeAlias.java
  negative/
    DefensiveCopies.java
    ShadowedLocalCopy.java
    SafeOverload.java
    SafeOverride.java
    SameSimpleNameDifferentPackage.java
  boundary/
    GenericByteArray.java
    NestedByteArrays.java
    DynamicImplementation.java
    UnknownExternalHelper.java
  expected/
    findings-by-rule-and-location.txt
```

**This is a proposed structure for learners**, not files created in the current workspace. A Knowledge lesson only writes content into the assigned Markdown and YAML files; do not create fixture folders or run build steps.

### 13.2. Matching Expected Findings Precisely

Illustrative oracle format example:

```text
IN  example.rulelab.LeakyBuffer.<init>(byte[])  field:data
OUT example.rulelab.LeakyBuffer.bytes()         return
OUT example.rulelab.OverloadBuffer.bytes()      return
OUT example.rulelab.OverloadBuffer.bytes(boolean) when copy=false
```

A useful test harness:

1. Compiles **valid** fixtures with the exact pinned JDK/toolchain.
2. Verifies compiled class files are **analysis targets** of the rule.
3. Runs the analyzer with exact version, ruleset, classpath, and filters.
4. Collects **raw findings** before baselines/quality gates hide any.
5. Normalizes identities by rule ID, owner/method signature, location, and trace if present.
6. Compares the finding set against the oracle — **all expected findings present and no unexpected findings**.
7. For `UNKNOWN`, records state/target explicitly rather than defaulting to PASS.
8. Saves a regression for every bug fixed in matchers/points-to/call graphs.

### 13.3. Why Checking Only Warning Counts Is Weak

```text
Expected: {IN@constructor, OUT@getBytes}
Actual:   {IN@constructor, OUT@otherMethod}

Count: 2 == 2
Yet the finding sets are NOT equivalent.
```

Comparison must rely on **rule identity and semantic location**, not just counts. Across refactors, line numbers may shift; use class/method signatures and sufficiently stable source anchors while reviewing changes a fingerprint may not capture cleanly.

## 14. Metamorphic Testing for Rules

When writing an oracle for every program is hard, you can check relationships between two code versions. This is **metamorphic testing**.

| Transformation | Expected If Semantics Preserved | Checker Bug Risk Exposed |
| --- | --- | --- |
| Rename local `data` to `copy` | Finding unchanged | Matcher relies on variable name |
| Rename package/class simple name within equivalent policy scope | Finding unchanged for general alias rule | Matcher hard-codes simple name |
| Add `bytes(Charset)` overload returning String | `bytes()` finding unchanged; new method not reported | Overloads merged wrongly |
| Change direct return to `temp=data; return temp` | Still OUT | Only checks AST direct return |
| Change to `return data.clone()` | OUT disappears | Points-to fails to model clone |
| Change static type of reference to base while runtime child fixed | Call-site dispatch result preserved | Equates static type with runtime target |
| Add generic wrapper while keeping `byte[]` alias | Finding preserved if rule supports wrappers | Type erasure drops information |
| Recompile yielding new bridge method | One leak path produces one semantic finding | Duplicate report on synthetic method |

**Renaming packages is not a semantics-preserving transformation for every rule**: if policy intentionally restricts by package or reflection/config depends on names, expectations must be adjusted. Metamorphic tests must explicitly record **invariance conditions** before concluding a rule is wrong.

### 14.1. Mutation Testing for Negative Controls

A small mutation can turn a safe case unsafe:

```diff
 public byte[] bytes() {
-    return data.clone();
+    return data;
 }
```

The OUT rule should flip from **no finding** to **finding** while keeping configuration/scope fixed. The reverse mutation should remove the finding.

However, if a detector lacks interprocedural flow support, mutating `return duplicate(data)` → `return identity(data)` might not change its output. In that case document the **limitation** or extend the analyzer; never claim interprocedural properties were successfully verified.

## 15. Matrix of False Positives, False Negatives, and UNKNOWN

| Rule Deficiency | Potential False Positive | Potential False Negative |
| --- | --- | --- |
| Matches only class simple name | Reports same-named class in another package | Misses differently named class with identical risk |
| Matches only method name | Reports safe overload | Misses unsafe overload with different parameters |
| Lacks generic instantiation | Treats `Holder<String>` as mutable array | Misses `Holder<byte[]>` returning alias |
| Does not handle bridges | Reports one behavior twice | Misses real implementation or call via bridge |
| Lacks class hierarchy | Reports base leak even when receiver is definitely safe child | Misses unsafe override that can be called |
| Looks only at `return field` | Falsely flags shadowed local sharing field name | Misses alias via locals/helpers |
| Confuses clone with alias | Reports 1D array copy as leak | Misses shallow-copy leak of nested arrays |
| Lacks heap/side effects | Reports based on impossible state | Misses setter/alias path leaking mutable data |
| Uses only source diff | Reports unrelated old findings | Misses unchanged callers depending on changed callee |
| Suppression or disabled rule | Can make reports hard to compare | Hides new findings without evidence |

Not every situation causes FP/FN in every rule. The table shows **possible failure modes**, and each bug needs a concrete fixture to reproduce.

### 15.1. Triaging a False Positive from Overloading

Suppose a report attaches OUT to `OverloadBuffer.bytes(Charset)`. Process:

1. Check **rule ID and source location**.
2. Inspect **method descriptor**: `(Charset)String`, not `()byte[]`.
3. Trace return: `new String(data,charset)`, returns a String object.
4. Confirm OUT rule is defined for direct `byte[]` aliases and no array return path exists.
5. If detector matched name `bytes` and ignored return type and body, fix matcher/dataflow.
6. Add a negative regression for this overload.

That is a counterproof **under the defined rule semantics**, not a claim the method has no other kinds of bugs.

### 15.2. Triaging a False Negative from an Alias Helper

If `AliasThroughCall.unsafe()` is not reported:

1. Verify class and method are within analysis targets.
2. Check whether the tool resolved `ByteHelpers.identity(byte[])` accurately.
3. Inspect the helper’s summary: return aliases input.
4. Trace `Pt(data)` to `Pt(return)` across the call site.
5. Check worklist/timeouts/unknowns and suppressions.
6. If the detector claims support for such calls yet lacks a finding, add a regression and fix summary/invalidation.

If the detector **does not claim** support for non-inlined helpers, record this as a **coverage limitation** before attributing an implementation bug.

## 16. Checking Results Across Multiple Java Build Configurations

### 16.1. Source/AST and Bytecode Do Not Provide Identical Information

- AST analyzers can use resolved generic symbols and source declarations, yet require an accurate compiler model and sufficient module classpath.
- Bytecode analyzers can rely on JVM descriptors, `Signature` metadata, bridge methods, and class hierarchies.
- Having source alone without fully built dependencies can leave symbols unresolved.
- Having stale bytecode alone can make reports mismatch fresh source even though the analyzer ran normally.

When upgrading JDKs or plugins, compare fixtures across supported configurations because compiler-generated structures and tool handling may differ.

### 16.2. Do Not Run “One Green Build” and Consider the Rule Tested

A rule test run in CI should record:

```text
Commit / compiled artifact digest:
JDK vendor / version:
Analyzer + rule version:
Source-based or bytecode-based mode:
Targets / classpath:
Enabled rule IDs and filters:
Fixture compile results:
Expected positive / negative findings:
Actual raw findings:
Unknown / skipped / timeout:
Completion status:
Suppression and baseline effects:
```

**Do not record 0 for a field the tool did not report.** Without method-level telemetry, record `NOT_REPORTED` and the limit of proof.

### 16.3. Automating with Gradle or Maven

Learners can integrate a plugin/checker test task into their respective pipelines; exact setup depends on which API the rule targets. For a compiler plugin rule, verify compiler invocation; for a bytecode detector, compile fixtures first and ensure classes are analysis targets.

General steps:

```text
Compile valid Java fixtures
    ↓
Run target analyzer/rule on the compiled or source inputs
    ↓
Collect raw findings and completion evidence
    ↓
Compare with expected positive + negative oracle
    ↓
Fail test on missing/unexpected/unknown results per policy
    ↓
Publish machine-readable report
```

There is no **single** Gradle/Maven command fitting every custom rule implementation. Use the actual API/plugin documentation and version to write the task rather than copying a fake non-runnable command.

## 17. Pitfalls to Remember When Optimizing a Rule

| Optimization/Assumption | Potential Benefit | Risk to Check |
| --- | --- | --- |
| Only inspect return type `byte[]` | Fewer candidate methods | Misses `Object` or generic returns holding `byte[]` |
| Only scan public getters | Fewer methods | Misses protected/package-private escapes via callers |
| Skip analyzing helpers | Faster | Misses identity/aliasing through callees |
| Merge objects by type | Fewer heap nodes | Loses precision, FPs from overly wide points-to |
| Use coarse call graph | Covers more virtual targets | FPs from unloadable implementations |
| Pick only one virtual target | Fast | FNs from new subclasses/DI/plugins |
| Skip synthetic methods | Fewer duplicate findings | Must still forward properly to source implementation |
| Cache summaries | Less computation | Stale after helper/hierarchy/rule changes |
| Limit path budget | Stable runtime | Must report UNKNOWN or conservative policy |

**Speedups are only meaningful if they preserve the published detection contract.** Never redefine “safe” merely to make a rule run faster or reduce finding counts.

## 18. End-to-End Design and Testing Workflow

**Step 1 — Write the exact property.** For example, “do not return/live-store aliases of internal `byte[]` across public boundaries” and clarify whether IN/OUT applies to private helpers.

**Step 2 — Define scope.** Analyze direct `byte[]` only or also nested arrays, generic containers, ByteBuffer, and ownership annotations?

**Step 3 — Choose semantic facts.** AST symbols, method descriptors, generic signatures, class hierarchies, points-to, CFG, and interprocedural summaries.

**Step 4 — Build positive and negative fixtures.** Start with `LeakyBuffer`/`DefensiveBuffer`, keeping sources and expected findings in an independent test harness.

**Step 5 — Add confusing cases.** Colliding class names, shadowed locals, overloads, static/virtual targets, generic erasure, bridges, subclass overrides, helpers, and alias branches.

**Step 6 — Match raw finding identities.** Do not compare counts alone; require exact rule ID, method signature, and alias origin path.

**Step 7 — Verify runtime behavior when needed.** JUnit helps prove a genuine alias path, yet does not replace static rule tests.

**Step 8 — Measure false positives/false negatives.** Evaluate strictly against published rule scope; record unknowns and model limits separately.

**Step 9 — Verify incremental behavior.** Change a helper from `duplicate` to `identity`, ensuring dependent callers are invalidated if the analyzer caches.

**Step 10 — Integrate into CI with a completeness gate.** If the rule was disabled, classes un-scanned, task timed out, or reports filtered, never declare testing passed.

**Step 11 — Evaluate real reports.** Start reviews from symbols, call targets, points-to, path conditions, and policies; suppress only with evidence, narrow scope, and specific justification.

**Step 12 — Maintain the regression suite.** Every new FP/FN becomes a fixture; when upgrading compilers/analyzers, re-run oracles on class files of the current revision.

## 19. Self-Check Exercises

**Question 1.** Why are two classes both named `Record` not necessarily the same type?

**Answer:** Package, nesting/binary name, and symbol identity can differ. A rule must resolve actual types rather than comparing simple names.

**Question 2.** Does `@SuppressWarnings` make `List<String>` safe if a raw list containing an `Integer` is used?

**Answer:** No. It only suppresses compiler diagnostics; runtime can still hit `ClassCastException` when callers retrieve elements expecting `String`.

**Question 3.** Are `consume(List<String>)` and `consume(List<Integer>)` valid overloads?

**Answer:** No. Both share erasure `consume(List)` and cause a name clash in Java source.

**Question 4.** Given overloads `view(Object)` and `view(byte[])`, which method does `Object x = new byte[2]; view(x);` choose?

**Answer:** `view(Object)`, because overload resolution uses the static type of expression `x`.

**Question 5.** Why is `return data` insufficient to conclude a field alias is returned?

**Answer:** `data` may be a local shadowing the field, and the local may point to a copy. Resolved symbols, reaching definitions, and points-to are needed.

**Question 6.** Does `private final byte[] data` prevent mutating elements?

**Answer:** Not yet. The `final` modifier prevents reassigning the field reference, not mutating array contents.

**Question 7.** When `ChildPrinter` declares `display(String)` and `BasePrinter` has `display(Object)`, is that an override or an overload?

**Answer:** Overload. The parameter type lists differ, so it does not override the same signature.

**Question 8.** When a variable declared as `BaseBuffer` points to a `SafeChildBuffer` instance, which implementation does instance call `bytes()` run?

**Answer:** Under dynamic dispatch, it runs the override `SafeChildBuffer.bytes()`.

**Question 9.** Why can bridge methods cause bytecode rules to double-report?

**Answer:** The compiler can emit a synthetic/bridge method delegating to the source implementation; if a detector treats both as two independent bugs, one escape path is reported twice.

**Question 10.** Does `List.copyOf(List<byte[]>)` stop callers from mutating individual element arrays?

**Answer:** No. It creates a structurally unmodifiable list through the API without deep-copying inner arrays.

**Question 11.** Does cloning `byte[][]` copy the inner `byte[]` rows?

**Answer:** No. `clone()` at the outer array level is a shallow copy, so inner arrays can still be shared.

**Question 12.** Does `ByteBuffer.wrap(data)` create an independent copy of `data`?

**Answer:** No. It creates a view backed by the same array; a writable buffer can mutate the array.

**Question 13.** What information does the OUT rule need to detect `return identity(data)`?

**Answer:** A summary or body analysis of `identity` proving the return value aliases the parameter, plus dataflow connecting the parameter to the internal field.

**Question 14.** Is a finding on a method named `bytes` enough to know which overload has the bug?

**Answer:** Not yet. Owner symbol, parameter descriptor, call target, and return path/alias are needed.

**Question 15.** Why does a unit test showing `LeakyBuffer` can be mutated externally not yet prove the static checker works?

**Answer:** Unit tests execute a few inputs; you must run the analyzer and compare raw finding IDs/locations against the expected oracle.

**Question 16.** After refactoring `return data` to `return data.clone()`, how should the OUT oracle change?

**Answer:** The OUT finding on that method should disappear if that is the only path and the tool models `byte[]` clone semantics accurately.

**Question 17.** If a detector skips generic wrappers, can `Holder<byte[]>` be called “safe”?

**Answer:** No. Report unsupported scope or UNKNOWN; absence of findings because the detector did not inspect it is not proof of safety.

**Question 18.** Why can adding a new subtype change call-site-level rule outcomes even when caller source does not change?

**Answer:** The set of dynamic targets for virtual calls changes; the new implementation may return an alias or have different side effects, requiring caller summaries and findings to be recomputed.

**Question 19.** In a test harness, why are `expected 2 findings` and `actual 2 findings` insufficient to PASS?

**Answer:** The two sets may contain different identities/locations. Compare exact rule, owner, signature, trace, and scope.

**Question 20.** If the analyzer times out on a method yet reports no findings, what is the right status?

**Answer:** Partial/UNKNOWN or incomplete per tool, never “proven bug-free.” Verify rule/target completion.

## Key Takeaways

- **Types and methods must be identified by symbol/signature**, not just name strings: colliding simple names, local shadows, and overloads easily cause rules to mismatch.
- **Generic erasure and bridge methods** make bytecode differ from source; matchers must handle descriptors, generic metadata, and compiler-generated methods without double-reporting.
- **Overloads are chosen at compile time; overrides/dynamic dispatch depend on runtime receivers.** Confusing the two produces wrong call targets.
- **Aliasing is a relationship between references and heap objects**: `final` does not make arrays immutable, shallow copies do not ensure deep isolation, and helpers/branches can preserve or sever aliases.
- **Rule tests must include positive, negative, boundary, metamorphic, and regression cases**, comparing raw finding identities and preserving scope/rules/completion across IDE, build, and CI.
- **No findings is meaningful only within the supported and actually executed scope**; for unknown, timeout, or missing models, report limitations instead of asserting safety.
