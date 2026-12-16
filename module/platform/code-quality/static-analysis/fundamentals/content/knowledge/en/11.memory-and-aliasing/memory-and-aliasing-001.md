# Reference Variables, Objects, and Memory Locations in the Java Model

## 1. Why Does Static Analysis Need a Memory Model?

Consider this short Java program:

```java
int a = 5;
int b = a;
a = 9;
System.out.println(b); // 5

int[] first = {5};
int[] second = first;
first[0] = 9;
System.out.println(second[0]); // 9
```

In both examples, there is an assignment from one variable to another, but the effect differs:

- For `int`, assignment copies a **primitive value**; changing `a` does not change `b`.
- For `int[]`, assignment copies a **reference value** to an array object. Both variables can be used to access the **same element location**. Therefore, a change through `first[0]` can be observed through `second[0]`.

A static analysis tool that wants to check for `NullPointerException`, unclosed resources, untrusted data, method side effects, or concurrency bugs must know **which variable holds which reference** and **which expressions can access the same data region**.

The lesson **"Reference Variables, Objects, and Memory Locations in the Java Model"** belongs to the **Memory and Aliasing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explores the principles of static analysis for Java source code and bytecode: from control flow, data flow, and abstract interpretation to bug detection and security risk analysis, identifying false positives, and deploying tools in IDEs, builds, and CI. Here, the focus is on the **memory model** that underpins those forms of reasoning.

After this lesson, you will be able to:

1. Distinguish **variable**, **reference value**, **object**, **field**, and **storage location**.
2. Draw the local variable environment and heap for a Java snippet, and update the model after each assignment.
3. Explain that Java **passes arguments by value**, including object references.
4. Distinguish reassigning a reference variable from mutating an object; recognize shallow copying and immutability.
5. Use the concepts of **may-alias**, **must-alias**, and **points-to** to reason about side effects.
6. Understand **strong update** and **weak update** in heap-based data-flow analysis.
7. Connect the reference model to bytecode, nullness/taint/resource warnings, and the limitations of static analysis.

## 2. Terminology: A Variable Is Not an Object

In Java, five concepts must be clearly separated:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Variable** | A named entity for holding a value, with a defined type and scope | `Box left`, `int count` |
| **Value** | The content of a variable or expression at a given point in time | `7`, `true`, `null`, a reference |
| **Reference** | A value used to point to an object or array in the Java model; may be `null` | The value of `left` after `left = new Box(7)` |
| **Object** | An entity created from a class or array, with its own runtime type and state | The object `new Box(7)` |
| **Storage location (location)** | A place that a read or write operation acts upon | Variable `left`, field `box.value`, slot `array[0]` |

Try reading:

```java
Box left = new Box(7);
Box right = left;
```

There are **two variables**, `left` and `right`, but initially only **one `Box` object** created by the `new` statement. Each variable holds a copy of the **reference value pointing to the same object**. No cloning or new object creation occurs in `right = left`.

**A Java reference should not be described as a physical memory address on which a program can perform pointer arithmetic.** Java programmers do not add or subtract references as in C; the JVM may choose different concrete representations for references. In learning diagrams, we use labels like `@O1` to denote **object identity**, without claiming it is a real address.

### Primitive-Type Variables and Reference-Type Variables

```java
int n = 42;            // Primitive value 42
boolean ok = true;     // Primitive value true
String label = "hi";   // Reference value pointing to a String
int[] scores = {1, 2}; // Reference value pointing to an array object
Object nothing = null; // Null reference value, pointing to no object
```

In the language model, primitive values and reference values differ in assignment behavior. However, the claim that "all primitives are always on the stack and all objects are always on the physical heap" is **oversimplified**: primitive fields are also part of an object's state; the JVM/JIT may use registers, optimize allocation, and even eliminate object creation if observable behavior does not change.

## 3. State Model: Variable Environment and Heap

To trace sequential programs, we use the model:

```text
State = (pc, rho, H, S)

pc  : current execution control location
rho : local variable and parameter environment in the current frame
H   : abstract heap storing objects/arrays and their fields/elements
S   : relevant static field state (separated for illustration)
```

Notation:

```text
rho(x) = 3
rho(ref) = @O1

H(@O1).value = 7
H(@A1)[0] = @O1
S(Counter.total) = 5
```

Explanation:

- `rho(x) = 3`: local variable `x` has value 3.
- `rho(ref) = @O1`: local variable `ref` holds a reference to the object denoted `@O1`.
- `H(@O1).value = 7`: the `value` field of that object is 7.
- `H(@A1)[0] = @O1`: the first slot of array `@A1` holds a reference to `@O1`.
- `S(Counter.total) = 5`: the static field belonging to the relevant class has value 5.

This is a **conceptual model**, not a mandatory internal data structure of HotSpot, `javac`, or an analysis tool. In Java, there may be multiple active frames, multiple threads, and more complex class/object state. Separating `S` from `H` is solely to help learners distinguish static fields from instance fields.

### Diagram of Two Variables Pointing to One Object

```text
Frame main (rho)                Heap (H)
┌─────────────────┐            ┌────────────────────┐
│ left  = @O1 ────┼───────────>│ @O1: Box           │
│ right = @O1 ────┼──────┐     │   value = 7        │
└─────────────────┘      └────>│   next  = null     │
                               └────────────────────┘
```

The arrows drawn from two variables to the same box indicate that **they access the same object**. In actual execution, a reference is a value; two variables are not "linked" to each other. When one variable is reassigned, the other **does not automatically change**.

## 4. A Complete Java Program: Tracking Identity and Aliasing

Create the file `MemoryAliasLab.java`:

```java
public final class MemoryAliasLab {
    static final class Box {
        int value;
        Box next;

        Box(int value) {
            this.value = value;
        }
    }

    static void change(Box param) {
        param.value = 77;    // Mutate the referenced object
        param = new Box(-1); // Only reassign the local parameter
    }

    public static void main(String[] args) {
        int count = 10;
        int copied = count;
        count = 20;

        Box first = new Box(10);
        Box second = first;
        second.value = 12;

        Box third = new Box(99);
        first = third;

        Box[] slots = {second, third};
        Box[] alias = slots;
        alias[0].value = 20;
        alias[1] = new Box(50);

        change(second);

        System.out.println("count=" + count + ", copied=" + copied);
        System.out.println("first=" + first.value
            + ", second=" + second.value);
        System.out.println("third=" + third.value
            + ", slots[1]=" + slots[1].value);
        System.out.println("same array=" + (slots == alias));
    }
}
```

Compile and run with the JDK:

```bash
javac MemoryAliasLab.java
java MemoryAliasLab
```

Expected output:

```text
count=20, copied=10
first=99, second=77
third=99, slots[1]=50
same array=true
```

In this example, the values of `first`, `second`, and `third` do not depend on physical addresses or memory deallocation order: they are determined by **reference assignments and field updates**.

### State Trace of Objects

Convention:

- `@O1` = `new Box(10)`.
- `@O2` = `new Box(99)`.
- `@O3` = `new Box(50)`.
- `@O4` = `new Box(-1)`, created in `change`.
- `@A1` = the array `new Box[] {second, third}`.

| After statement | `rho(first)` | `rho(second)` | `rho(third)` | Relevant memory |
| --- | --- | --- | --- | --- |
| `first = new Box(10)` | `@O1` | Undeclared | Undeclared | `@O1.value = 10` |
| `second = first` | `@O1` | `@O1` | Undeclared | No additional `Box` created |
| `second.value = 12` | `@O1` | `@O1` | Undeclared | `@O1.value = 12` |
| `third = new Box(99)` | `@O1` | `@O1` | `@O2` | `@O2.value = 99` |
| `first = third` | `@O2` | `@O1` | `@O2` | Heap unchanged |
| `slots = {second, third}` | `@O2` | `@O1` | `@O2` | `@A1[0]=@O1`, `@A1[1]=@O2` |
| `alias = slots` | `@O2` | `@O1` | `@O2` | Both `alias` and `slots` hold `@A1` |
| `alias[0].value = 20` | `@O2` | `@O1` | `@O2` | `@O1.value = 20` |
| `alias[1] = new Box(50)` | `@O2` | `@O1` | `@O2` | `@A1[1] = @O3`; `@O2` remains 99 |
| `change(second)` returns | `@O2` | `@O1` | `@O2` | `@O1.value = 77` |

The locations in the table represent the state **immediately after the corresponding statement**, omitting frames that have already terminated. Before `change` returns, the parameter `param` initially holds `@O1`; the write `param.value = 77` modifies `@O1`; then `param = new Box(-1)` only makes `param` point to `@O4`, without switching `second` to `@O4`.

### State Transitions and Key Takeaways

```text
Initially:
first ──> @O1 {value:10}

After second = first:
first  ─┐
        v
       @O1 {value:10}
        ^
second ─┘

After second.value = 12:
first  ─┐
        v
       @O1 {value:12}
        ^
second ─┘

After first = third:
first ──> @O2 {value:99} <── third
second ─> @O1 {value:12}
```

**Assigning a reference variable** updates the `rho` mapping. **Writing a field or array element** updates `H`. Distinguishing these two operations is the first step toward accurately reading any warning based on object state mutation.

## 5. Assignment, Identity, and Equality

Java allows assigning a reference to another variable when a compatible type conversion exists:

```java
Object item = new StringBuilder("abc");
StringBuilder builder = (StringBuilder) item;
builder.append("d");
System.out.println(item); // abcd
```

`item` and `builder` reference the **same `StringBuilder`**, so mutating its content through `builder` is visible when using `item`.

Distinguish:

- **Object identity (`==`):** for two references, checks whether they have the same reference value (or are both `null`).
- **Value equality (`equals`):** a method; its meaning depends on how the class implements it. Many classes compare content rather than identity.
- **Static type:** the type known to the compiler for an expression or variable; not necessarily the actual runtime type of the object.

Example:

```java
StringBuilder a = new StringBuilder("same");
StringBuilder b = new StringBuilder("same");
StringBuilder c = a;

System.out.println(a == b); // false: two distinct objects
System.out.println(a == c); // true: same object
```

Note that this example uses `StringBuilder`, without relying on how the JVM shares string literals. For `String`, immutability and interning can mislead learners if they reason solely with `==`; to compare string content, use `equals` when appropriate.

### `null` Is a Reference Value, Not an Object

```java
Box missing = null;
// missing.value = 1; // If executed: NullPointerException
```

`null` has no fields to access. In the heap model, `rho(missing) = null` does not mean "pointing to a null object."

Nullness analysis commonly distinguishes:

```text
NULL       : definitely null
NON_NULL   : definitely non-null
MAYBE_NULL : may be null or non-null
⊥          : no reachable state in the model
```

If `rho(x)` is `MAYBE_NULL`, the tool has reason to warn on a dereference, but has not yet proved that a concrete input causes `x` to equal `null`.

## 6. Storage on the Stack, Heap, and Static Fields: Understanding the Right Abstraction Level

The Java model is commonly illustrated as:

| Data kind | Example | What should be modeled |
| --- | --- | --- |
| Primitive local variable | `int n = 3` | Value of `n` in the frame |
| Reference local variable | `Box box = ...` | Reference that may be `null` or point to an object |
| Primitive instance field | `box.value` | A data slot belonging to the object pointed to by `box` |
| Reference instance field | `box.next` | A slot holding a reference to another object or `null` |
| Array element | `boxes[i]` | The `i`-th slot of the array object |
| Static field | `Store.global` | State belonging to the class, not a specific instance |

**Do not equate these locations with actual RAM addresses.** Stack frames and the heap are appropriate concepts for reasoning about semantics; the JVM may optimize actual storage while preserving observable behavior. An object created in a method does not necessarily exist as an independent physical heap allocation once optimized by the JIT.

### Storage Location as the Target of Assignment

```java
Box box = new Box(1);
Box other = box;

box = new Box(2);   // Write to local variable box
other.value = 3;    // Write to field value of the old object
```

Afterward:

```text
rho(box)       = @O2
rho(other)     = @O1
H(@O1).value   = 3
H(@O2).value   = 2
```

When examining a statement in static analysis, ask: **which location does the left-hand side denote?** For `box = ...`, it is a local variable; for `other.value = ...`, it is a field of an object. The tool must also evaluate the right-hand side, exception possibilities, types, and side effects during expression evaluation.

## 7. Arrays Are Objects: Two Distinct Levels of Aliasing

Suppose:

```java
Box original = new Box(5);
Box[] left = {original};
Box[] right = left;

right[0].value = 8;   // Mutate the Box object
right[0] = new Box(9); // Mutate the array slot
```

These two writes are completely different:

1. `right[0].value = 8`: reads the reference `@O1` from the array element and then writes `H(@O1).value = 8`.
2. `right[0] = new Box(9)`: creates `@O2` and writes `H(@A1)[0] = @O2`. Object `@O1` is not modified by this element assignment alone.

Because `left` and `right` are aliases of array `@A1`, reading `left[0]` after step 2 sees the new object `@O2`. However, the variable `original` still references `@O1`, and `original.value` is 8.

### Shallow Copy

```java
Box[] source = {new Box(4)};
Box[] copy = source.clone();

System.out.println(source == copy);       // false
System.out.println(source[0] == copy[0]); // true

copy[0].value = 11;
System.out.println(source[0].value);      // 11
```

Calling `clone()` on an array creates a **new array object**, but if the elements are references, the **element references are copied**, without automatically cloning the objects inside. Therefore, there may no longer be aliasing at the **array level**, yet aliasing still exists at the **element-object level**.

The same principle generally applies to copying structures containing references such as `new ArrayList<>(oldList)`: creating a new list does not mean creating a deep copy of all elements. Deep copying must be explicitly designed according to the structure and business requirements.

## 8. Java Passes Arguments by Value, Including Objects

A common misconception is that "Java passes objects by reference." More accurately: Java **passes all arguments by value**. When an argument has a reference type, the **reference value** is copied into the parameter variable of the called method.

```java
static void reassign(Box param) {
    param = new Box(100);
}

static void mutate(Box param) {
    param.value = 100;
}

static void example() {
    Box caller = new Box(1);
    reassign(caller);
    System.out.println(caller.value); // 1
    mutate(caller);
    System.out.println(caller.value); // 100
}
```

Frame diagram upon entering `reassign`:

```text
Frame caller: caller -> @O1 {value:1}
Frame callee: param  -> @O1 {value:1}
```

After `param = new Box(100)`, only the parameter in the callee frame holds `@O2`. The variable `caller` still holds `@O1`. With `mutate`, both frames hold the reference `@O1`, and the field write updates `H(@O1).value`, so the caller observes the change.

### Why Does This Matter in Interprocedural Analysis?

The call:

```java
update(account);
int balance = account.balance;
```

can modify `account.balance` even without an `account = ...` statement after the call. To determine the possible values of `balance`, the analyzer needs a **method side-effect model** or must analyze the body of `update`, including the possibility that it modifies the object via a parameter, a static field, or another alias path.

An interprocedural **summary** can state "the method may modify the `balance` field of the object pointed to by its first parameter," instead of re-analyzing the entire method body at every call site.

## 9. `final` Does Not Necessarily Mean an Immutable Object

```java
final Box box = new Box(2);
box.value = 3;  // Valid
// box = new Box(4); // Compile error: reassigning a final variable
```

`final` on a **reference variable** forbids reassigning that variable once validly assigned; it does not automatically lock the object's fields. Distinguish:

- **Final reference:** the reference stored in a variable or field is constrained by `final` rules.
- **Immutable object:** the object's API/state does not allow changing observable properties after creation.
- **Unmodifiable view:** restricts operations through a given interface; does not necessarily prevent modification through another alias to the underlying object.

Example:

```java
final java.util.List<String> names = new java.util.ArrayList<>();
names.add("Lan"); // Valid: final reference, mutable list
```

`String` is a type with immutable content in normal Java usage, whereas `StringBuilder` can mutate its content. When analyzing side effects, immutability cannot be inferred solely from variable names, the `final` modifier, or the fact that a reference has not been reassigned.

## 10. What Is Aliasing? May-Alias, Must-Alias, and No-Alias

**Aliasing** occurs when two reference expressions can access the **same object or memory location**. In a specific execution, two references either point to the same object or do not.

However, static analysis must consider **multiple inputs and paths**:

```java
Box first = new Box(1);
Box second = new Box(2);
Box selected = flag ? first : second;
```

At the next line:

- `selected` **may alias** `first` if `flag` is true.
- `selected` **may alias** `second` if `flag` is false.
- `first` and `second` **do not alias** each other because the two `new` statements create two distinct objects in this execution.
- One cannot say `selected` **must alias** `first` on all paths when `flag` is unknown.

| Relation | How to read it in an analyzed program | Example |
| --- | --- | --- |
| **Must-alias** | All valid states under consideration make both expressions point to the same object/location | `Box b = a;` with no change to either reference before comparison |
| **May-alias** | At least one valid state makes both expressions point to the same object/location | `selected` with `first` |
| **No-alias** | No valid state makes them point to the same object/location | Two distinct objects created via separate `new` expressions and not reassigned as in the example |

**"Failing to prove aliasing" does not mean "having proved no-alias."** A conservative tool typically retains may-alias when information about call paths, reflection, fields, or runtime types is missing.

### Objects vs. Field Locations

Two expressions `a.value` and `b.value` are aliases of the **same field location** if `a` and `b` point to the same instance and the same field `value`. However, two fields `a.left` and `a.right` are **different storage locations** even if the reference values stored in them happen to point to the same other object.

This is the distinction between **aliasing of the base object**, **aliasing of the field location**, and **aliasing of the value stored in the field**.

## 11. Points-To Analysis: Modeling Which Objects References Point To

**Points-to analysis** typically associates each reference variable/expression with a set of abstract objects that it **may** point to:

```text
Pt(first)    = {@O1}
Pt(second)   = {@O2}
Pt(selected) = {@O1, @O2}
```

The labels `@O1` and `@O2` here are **abstract objects**. They may represent a single concrete object or **multiple runtime objects** depending on the abstraction technique. For example, a simple analyzer uses **allocation-site abstraction**: all objects created from the same `new` site may be merged under one label.

From points-to sets:

- If `Pt(x) ∩ Pt(y) = ∅` and the points-to sets are computed **soundly (safely over-approximating)**, **no-alias** can be inferred.
- If the intersection is non-empty, only **may-alias** can be concluded under the model; it does not prove an input actually creates an alias.
- If `Pt(x) = Pt(y) = {@O1}`, that **is not sufficient to conclude must-alias of a single runtime object** if `@O1` is an abstract location that may represent multiple distinct instances; model precision and path information must also be considered.

### Example of Allocation-Site Abstraction in a Loop

```java
java.util.List<Box> boxes = new java.util.ArrayList<>();
for (int i = 0; i < 3; i++) {
    boxes.add(new Box(i)); // Same syntactic "new" site
}
```

At runtime, the loop creates **three distinct Box objects**. However, a points-to analysis that distinguishes objects only by allocation site may merge them into a single abstract object `@AllocBox`. If it assumes "same label means definitely the same object," the analyzer will make false inferences.

More precise analyses can distinguish by context, object sensitivity, loops, or other allocation properties, though cost must be weighed.

## 12. Strong Update and Weak Update on the Heap

A local assignment `x = 4` can usually replace the old value of `x` precisely in the current state. For **object fields**, things are harder if the receiver may point to multiple objects.

Consider:

```java
Box a = new Box(1);
Box b = new Box(2);
Box target = flag ? a : b;
target.value = 10;
```

For concrete inputs:

- If `flag == true`: `a.value` changes to 10, `b.value` remains 2.
- If `flag == false`: `b.value` changes to 10, `a.value` remains 1.

If `Pt(target) = {@O1, @O2}` and the tool does not split paths, it must not treat **both** objects as definitely holding the value 10. Each object is only **possibly** modified.

### Strong Update

If the write is known to affect **exactly one concrete location** across all states under consideration (and sufficient information exists to replace the state stored at that location), the analyzer can discard the old value:

```text
Before: H(@O1).value = {1}
Write:  definitely @O1.value = 10
After:  H'(@O1).value = {10}
```

### Weak Update

If the write **may** affect location `@O1.value` but could also affect another location, the analyzer must retain the possibility of the old value:

```text
Before:
  H(@O1).value = {1}
  H(@O2).value = {2}

Write: target.value = 10, Pt(target) = {@O1, @O2}

After (path-insensitive approximation):
  H'(@O1).value = {1,10}
  H'(@O2).value = {2,10}
```

If an interval domain is used, `{1,10}` may be represented as `[1,10]` and `{2,10}` as `[2,10]`, losing further precision.

**Note:** Even if a points-to set is a singleton, a strong update is not necessarily safe if the abstract object summarizes **multiple runtime objects**. Only perform a strong update when the abstract location being replaced is genuinely proved to correspond to a single cell that is definitely written—not merely upon seeing a single label name.

## 13. Heap-Based Data-Flow Analysis and Branch Conditions

Consider a snippet prone to false reasoning:

```java
static int readAfterChange(Box a, Box b) {
    if (a == null || b == null) {
        return 0;
    }
    a.value = 5;
    return b.value;
}
```

The condition at the start of the method ensures **`a` and `b` are non-null** after the early return, but does not ensure they are **distinct objects**:

- If `a == b`, the return value is 5.
- If `a != b`, the return value is the value of `b.value` before the write (assuming no concurrent interference).

At `return b.value`, accurate analysis must track aliasing relationships. Even a good nullness analysis may lack precision regarding field values if it lacks points-to/call effects.

### CFG, Heap, and Lattice

On the CFG, each node can propagate an abstract state:

```text
IN[n]  = join(OUT[p]) over predecessors p
OUT[n] = Transfer(n, IN[n])
```

This state may contain:

```text
rho#(a) = NON_NULL
rho#(b) = NON_NULL
Pt(a)   = {@O1, @O2}
Pt(b)   = {@O2}
H#(@O2).value = [0,100]
```

The transfer function of `a.value = 5` must update the **heap slots that may be written**. Without knowing precisely that `a` points to a single concrete object, it may need to weak-update `@O2.value`. Subsequently, reading `b.value` must retrieve information from the exact abstract objects in `Pt(b)`.

At a branch merge point, the `join` operation can lose the fact that an alias only exists when a certain condition holds. Thus, a warning may be a **false positive due to abstraction**, though this can only be concluded with evidence of the actual conditions and paths.

## 14. Sources of Uncertainty: Dynamic Dispatch, Exceptions, and Escape

Java objects can travel through many places:

```java
interface Action {
    void apply(Box box);
}

static void run(Action action, Box box) {
    action.apply(box);
    System.out.println(box.value);
}
```

Here `action.apply(box)` may invoke different `Action` implementations. An implementation might:

- Not modify `box`;
- Modify `box.value`;
- Assign `box.next` to another object;
- Throw an exception before `println` executes.

Interprocedural analysis must inspect **possible call targets**, summaries, classpath, and aliasing relationships. One cannot infer solely from the interface type that `box.value` remains unchanged after the call.

### Escape Analysis

**Escape** means an object can be accessed beyond the scope under consideration, for example via a static field, return value, shared structure, or an inadequately modeled call.

```java
static Box global;

static Box makeBox() {
    Box local = new Box(7);
    global = local;       // Object escapes through static field
    return local;        // And caller may also hold a reference
}
```

If an object is proved not to escape the relevant region/method, an optimizer or analyzer can use that information to narrow the scope of possible aliasing. However, **not escaping does not automatically mean no aliasing**: two local variables can still reference the same object.

### Garbage Collection and Reachability

If no suitable reference remains from the JVM's root set to an object, the object may become **eligible for collection**, depending on runtime state. This **does not guarantee** the garbage collector will run immediately or that an object is freed at an exact moment.

```java
Box x = new Box(1);
x = new Box(2);
```

After the second assignment, the `new Box(1)` object may no longer be reachable if no other reference path leads to it. However, an analyzer must not assume "reassigning `x` deletes the old object": the old object **may still be referenced through another alias**. Reference cycles also do not by themselves make two objects uncollectable in a reachability-based GC model.

## 15. How Does Java Bytecode Represent Reads and Writes?

When compiled, Java is lowered into operations on **local variable slots**, the operand stack, and JVM objects. Representative instruction groups include:

| Meaning | Common JVM Opcode |
| --- | --- |
| Load/store reference local variable | `aload` / `astore` |
| Load/store `int` local variable | `iload` / `istore` |
| Create instance | `new`, typically paired with `dup` and `invokespecial` to invoke constructor |
| Read/write instance field | `getfield` / `putfield` |
| Read/write static field | `getstatic` / `putstatic` |
| Read/write reference array element | `aaload` / `aastore` |
| Read/write `int[]` array element | `iaload` / `iastore` |
| Compare two references | `if_acmp...` family |

To inspect the bytecode of the example:

```bash
javac -g MemoryAliasLab.java
javap -c -p -l MemoryAliasLab
```

**Bytecode analysis** does not depend on local variable names that appeared in source: names may be recorded in `LocalVariableTable` when debug metadata is present, but slot loads/stores, field reads/writes, and element operations remain JVM operations. The tool must reconstruct reference flows from opcodes, the operand stack, and the CFG.

A static analyzer running on **AST/source** can directly see the expression `right[0].value` and source symbols; an analyzer running on **bytecode** sees steps loading locals, reading an array element, and then writing a field. Both must still solve the same question: **"which heap location is being read or written?"**

## 16. Impact on Nullness, Resources, and Data Safety

### 16.1. Nullness Through Aliasing

```java
static int lengthOfField(Box a, Box b) {
    if (a == null || b == null) {
        return 0;
    }
    return b.next.value;
}
```

The condition only checks that `a` and `b` are non-null. It **does not check `b.next`**. If `b.next == null`, `b.next.value` will throw a `NullPointerException`. A field-sensitive analyzer must distinguish the state of the **base reference `b`** from the **reference field `b.next`**.

### 16.2. Shared Resources

```java
java.io.InputStream first = source;
java.io.InputStream second = first;
first.close();
int byteValue = second.read(); // May no longer be usable
```

`first` and `second` may point to the **same stream object**. Closing the resource through `first` affects the object, not merely the variable name. `read()` after `close()` depends on the contract of the specific stream type; a rule detecting use-after-close must rely on the API and resource state, not just variable names.

### 16.3. Taint and Mutable Data

```java
static void appendUntrusted(
        StringBuilder target,
        String userInput) {
    target.append(userInput);
}

static String buildMessage(String userInput) {
    StringBuilder message = new StringBuilder("prefix:");
    StringBuilder alias = message;
    appendUntrusted(alias, userInput);
    return message.toString();
}
```

If `userInput` is untrusted data, the content of the `StringBuilder` object may become tainted after the `append` call. `message` observes that change because it aliases `alias`. A security analysis that tracks only variable assignments without tracking **mutable object content and interprocedural side effects** may miss data-flow paths to a sink.

Whether the returned value poses a risk also depends on the **specific sink** and how the data is used (SQL, HTML, system commands, etc.). Taint does not mean every input string automatically causes a vulnerability.

## 17. Notes on Multithreading and the Java Memory Model

The trace tables above assume sequential execution without interference from other threads. In a multithreaded program, multiple threads may hold references to the **same object**:

```java
final class Counter {
    int value;

    void increment() {
        value++; // Read + add + write; not an atomic operation
    }
}
```

If two threads concurrently call `increment()` on the same `Counter` without synchronization, a **data race** and **lost update** can occur. In that case, viewing each thread as a single sequential trace is insufficient; one must consider the Java Memory Model, happens-before relationships, visibility, and execution interleaving.

`volatile` has rules for visibility and access ordering, but does not by itself make `value++` an atomic increment operation. When safe concurrent updates are required, appropriate locks or atomic APIs—such as `AtomicInteger.incrementAndGet()`—can be used.

**Alias analysis** is useful for identifying potential shared access to an object, but **may-alias alone does not prove a data race**: conflicting accesses, concurrency possibility, synchronization order, and feasible paths are also required.

## 18. Trade-Offs in Heap and Alias Analysis

Analyzers can choose among:

| Analysis dimension | More precise when... | Common cost/limitation |
| --- | --- | --- |
| **Flow-sensitive** | Distinguishes references/fields before and after each statement | Must track the CFG and states at many nodes |
| **Flow-insensitive** | Merges assignments across the whole scope without preserving order | Cheaper, but can introduce spurious may-aliases |
| **Context-sensitive** | Distinguishes calls to the same method from different callers/contexts | More summaries/states |
| **Object-sensitive** | Separates certain call contexts based on the receiver object | Must balance depth and budget |
| **Field-sensitive** | Distinguishes `obj.a` and `obj.b` instead of merging the whole object | Larger set of heap locations |
| **Array-sensitive** | Distinguishes certain array elements/indices | Dynamic indices and large arrays are hard to model |
| **Path-sensitive** | Retains alias relationships along branch conditions | Path explosion |

One should not conclude a tool is "poor" merely because it emits a may-alias warning. A **conservative** analysis may intentionally over-report when it lacks sufficient information to rule out a dangerous case; conversely, classpath limits or incomplete call models can cause it to miss bugs.

In large analyses, tools typically use heap abstractions based on allocation sites, contexts, summaries, data-flow fixed points, and widening/merging strategies. Those choices differ across tools, versions, and rule types.

## 19. How to Read Memory-Related Warnings in IDEs, Builds, and CI

When seeing "possible null dereference," "resource closed," "field may be modified," "tainted value," or shared-object warnings, check:

1. **What is the risky usage site?** Which variable, field, or array element is being read or written?
2. **Which reference values reach that site?** Can it be `null`? Which assignment paths and branches reach here?
3. **Who else can alias that location?** Can a parameter, another local variable, a static field, a collection component, or another object reference the same target?
4. **Is there a prior call that mutates the heap?** Inspect the method's implementation/summary, polymorphic call targets, and possible exceptions.
5. **Is there a mismatch between source and scanned bytecode?** Stale bytecode, generated code, JDK, classpath, or annotation processors can alter reports.
6. **Is there evidence to reproduce or exclude it?** Boundary tests, invariants, API contracts, and concrete paths matter more than merely seeing the same variable name.

For example, if the tool says `b.value` "may have changed," while the reviewer sees no `b.value = ...`, look for writes through `a.value` or through a method receiving `a` where `a` **may-aliases** `b`. If both objects are proved unable to alias along the path under review, the warning may be a false positive; however, document the basis for the proof clearly.

| Where used | How to apply | Information to reproduce results |
| --- | --- | --- |
| **IDE** | Inspect call hierarchy, types/symbols, variable usage paths, and warnings after edits | Plugin version, rule, scope of open code |
| **Local build** | Run analysis per the project workflow after compilation when required by the tool | JDK, dependencies, classpath, plugins, configuration |
| **CI** | Store reports with the commit, compare new warnings against baseline | Commit, build artifact, analyzer version, rule set |

SpotBugs typically analyzes Java bytecode; PMD has rules based on source code/AST and type resolution capabilities; Error Prone integrates with compilation. **Do not assume** all rules across tools use the same points-to algorithm or alias sensitivity. When comparing two results, verify versions and actual input artifacts.

Do not mark a warning as a **false positive** solely because there is no assignment statement to the variable of the same name; the **shared object itself** may have been mutated.

## 20. Comprehensive Practice Exercises

### Exercise A — Drawing Frames and the Heap

For `MemoryAliasLab` in section 4:

1. Write down `rho(first)`, `rho(second)`, and `rho(third)` after each assignment.
2. Write down `H(@O1).value` and `H(@O2).value` after `second.value = 12` and after `first = third`.
3. Explain why `first.value` ends up as 99 while `second.value` ends up as 77.
4. Identify the point where `first` and `second` are must-aliases, and the point where they no longer alias.

### Exercise B — Two Levels of Array Aliasing

For `slots` and `alias` in `MemoryAliasLab`:

1. Is `slots == alias` true?
2. After `alias[1] = new Box(50)`, does `third.value` change?
3. If we create `Box[] copied = slots.clone()`, what is the relationship between `slots` and `copied`? What is the relationship between `slots[0]` and `copied[0]`?
4. If we modify `copied[0].value`, can `second.value` change? Explain via object identity.

### Exercise C — Tracing Method Calls

For `reassign` and `mutate` in section 8:

1. Construct the caller frame and callee frame at call time.
2. Mark which assignment modifies a local variable and which modifies the heap.
3. Predict the values before running.
4. Explain why the statement "Java passes references by reference" is misleading.

### Exercise D — Points-To, May-Alias, and Weak Update

Consider:

```java
Box a = new Box(1);
Box b = new Box(2);
Box t = flag ? a : b;
t.value = 7;
```

Write `Pt(t)`, identify the may-alias/must-alias pairs in each branch, and compute the **possible value sets** of `a.value` and `b.value` after the write when `flag` is unknown.

**Cross-check:** `Pt(t) = {@O1,@O2}`; `a.value ∈ {1,7}`, `b.value ∈ {2,7}` if both branches are merged. One must not infer that both `a.value` and `b.value` are definitely 7.

### Exercise E — Null Warnings and Aliasing

For `readAfterChange` in section 13:

1. Prove that after the early return, `a` and `b` are non-null.
2. List the two possibilities `a == b` and `a != b`.
3. Explain the possible outcomes of `return b.value`.
4. State why nullness analysis alone is insufficient to conclude the value read.

### Exercise F — Verifying a Tool Warning

Choose **one warning that actually occurs** in Java project code related to null, resources, aliasing, or object state mutation. Record the tool name, version, rule ID, commit, and file path. Then provide:

| Item | Information to prove |
| --- | --- |
| Read/write target | Specific variable, field, or element |
| Reference relation | Presence or absence of may-alias; points-to assumptions |
| Path | Branches/calls that can reach the risky location |
| Evidence | Reproducing test, API contract, or excluding invariant |
| Conclusion | `true positive`, `false positive`, or `needs investigation` |

If the tool produces no relevant warnings, record the scan output and configuration; **do not fabricate a rule ID or conclude that the tool proved safety**.

### Completion Criteria

| Criterion | Achieved when |
| --- | --- |
| Distinguish location/value | Knows that `rho(x)`, `H(@O).field`, and array elements are distinct entities |
| Correct on reference assignment | Explains why `b = a` does not clone the object |
| Alias model | Can draw two variables referencing the same object and reassigning one variable |
| Java pass-by-value | Separates modifying a parameter from modifying object state |
| Points-to | Can compute sets of abstract objects and understand allocation-site limits |
| Heap update | Distinguishes strong update and weak update |
| Static warnings | Provides path, affected object/location, evidence, and scan configuration |

## 21. Common Misconceptions

1. **"A reference variable contains the entire object."** No: a variable holds a reference value; the object's state resides in the object's data region.
2. **"`b = a` creates a deep copy."** No: it copies the reference value.
3. **"If `a` is reassigned, `b` changes too because the two variables alias."** No: they are two separate variables; only writes to the shared object are observable through both.
4. **"Java passes objects by reference in a way that changes the caller's variable."** Java passes arguments by value; only the shared object can be mutated.
5. **"`final Box` makes all fields of Box immutable."** `final` on a variable forbids reassigning the reference, not mutating the object.
6. **"`clone` on a reference array clones all elements too."** No: it is a shallow copy at the element level.
7. **"Intersecting points-to sets means aliasing is guaranteed."** It is only may-alias, possibly due to model approximation.
8. **"One abstract allocation site always equals one runtime instance."** No: a single `new` site can execute multiple times.
9. **"Writing through one reference affects only that reference name."** False for field writes, array slots, or aliased mutable objects.
10. **"Finding no direct assignment to `b.value` means `b.value` is unchanging."** Method calls or aliases can write to the same location.
11. **"Every Java object definitely exists as a separate RAM heap block."** The JVM can optimize representation as long as observable semantics are preserved.
12. **"May-alias proves a data race."** Insufficient: concurrent accesses and synchronization must also be checked.

## 22. End-of-Lesson Self-Check Questions

1. In `Box a = new Box(1); Box b = a;`, how many local variables are there, how many `Box` objects are created, and where do the references point?
2. After `a = new Box(2)`, is the old object deleted immediately? Where does `b` still point?
3. Distinguish the writes `a = b` and `a.next = b` by the memory location updated.
4. Is `null` an object at address 0? How should it be modeled?
5. Why can `Box[] copy = source.clone()` result in `copy != source` yet `copy[0] == source[0]`?
6. If `Pt(x) = {@O1,@O2}` and `Pt(y) = {@O2}`, can we conclude must-alias or only may-alias? Why?
7. If an abstract object label represents multiple instances, why is a singleton points-to set insufficient for a strong update?
8. Given `target = flag ? a : b; target.value = 10`, write the remaining possible values of `a.value` and `b.value`.
9. Why does changing `param = new Box(9)` in the callee not make the caller reference the new object?
10. Does a check `if (box == null) return` automatically prove `box.next.value` is safe? Why?
11. Why can a bytecode analysis still reason about field writes despite not knowing source variable names?
12. What additional factors are needed to conclude that two threads can have a data race on a commonly referenced object?
13. When an alias-related warning appears in CI but not in the IDE, which configurations and analysis inputs must you compare before concluding?

**Key takeaway:** In Java, a reference variable holds a **value pointing to an object**, not the object itself. **Two variables can alias the same object** even though they are two distinct storage locations; **reassigning a variable** differs from **mutating a field or element on the heap**. Static analysis uses variable environments, abstract heaps, points-to sets, and strong/weak updates to track these effects across the CFG and method calls. Understanding precisely which object can be written is the foundation for reading null, resource, taint, and concurrency warnings in Java projects.
