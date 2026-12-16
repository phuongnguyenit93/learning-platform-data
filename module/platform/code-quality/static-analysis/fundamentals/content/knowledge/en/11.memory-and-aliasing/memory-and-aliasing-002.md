# Two References Can Point to the Same Object (Aliasing)

In the **Memory and Aliasing** chapter, a core question of Java static analysis is: **can two reference expressions be pointing to the same object in memory?** If the answer is "possibly," a write operation through the first reference can affect a read through the second reference, even when the two variables have completely different names. This relationship is called **aliasing**.

This is foundational knowledge for the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module: to perform data-flow analysis, infer nullness, and detect bugs and security risks in Java source code or bytecode, tools usually must model **references**, **heap objects**, **fields**, **array elements**, and **method call paths**. If aliasing is ignored, a tool may miss data-flow paths (*false negative*); if it assumes too many references point to the same target, it may report spurious warnings (*false positive*).

This lesson explains the concept from concrete Java examples to how static analysis answers the question "**must alias, may alias, or no alias?**". The examples model only the necessary parts of a program; conclusions about code quality and security always depend on Java semantics, control-flow paths, and the scope of the tool's model.

## 1. Distinguishing a Reference Variable from an Object

In Java, a reference-type variable such as `Box` or `StringBuilder` **stores a reference value**, not a copy of the object's contents. Assigning one reference to another variable copies the **reference value**; the two variables can then both point to the same object.

```java
final class Box {
    int value;

    Box(int initialValue) {
        this.value = initialValue;
    }
}

Box a = new Box(10);
Box b = a;              // Copies the reference value
b.value = 25;           // Modifies the object that both a and b point to

System.out.println(a.value); // 25
System.out.println(a == b);  // true
```

Simplified memory diagram:

```mermaid
flowchart LR
    A["Variable a"] --> O["Object O1: Box(value=25)"]
    B["Variable b"] --> O
```

The two variables `a` and `b` are **two distinct locations holding references**, yet they currently hold the same reference value. Both point to `O1`, so updating `b.value` is observed through `a.value`.

**Distinguish the following three operations:**

| Statement | What does it change? | Does it change the object `a` points to? |
| --- | --- | --- |
| `Box b = a;` | Assigns `a`'s reference to variable `b` | No; merely creates another way to reference the same object |
| `b.value = 25;` | Writes to the `value` field of the object pointed to by `b` | **Yes**, if `a` and `b` point to that same object |
| `b = new Box(30);` | Changes the reference value stored in **variable `b`** | **No**; `a`'s old object remains unchanged |

Example of breaking an alias via reassignment:

```java
Box a = new Box(10);
Box b = a;
b = new Box(30);       // b now points to a new object O2
b.value = 40;

System.out.println(a.value); // 10, because a still points to O1
System.out.println(b.value); // 40, because b points to O2
System.out.println(a == b);  // false
```

**Note:** `b = new Box(30)` does not "update the old box" or "create a copy of variable `a`"; it replaces `b`'s reference. Even if object `O1` later has no references pointing to it, it simply becomes a candidate for garbage collection according to JVM reachability rules. Aliasing **does not automatically imply a memory leak**.

## 2. Aliasing Is About Object Identity, Not Content Equality

Two objects can have identical field values and still be **two distinct objects**. In Java, the `==` operator on two references compares **reference values** (same object or both `null`), whereas `equals(...)` is a method call that a class may override to compare content.

```java
StringBuilder first = new StringBuilder("hello");
StringBuilder second = new StringBuilder("hello");
StringBuilder alias = first;

System.out.println(first == second); // false: two distinct objects
System.out.println(first == alias);  // true: same object

first.append("!");
System.out.println(alias.toString());  // hello!
System.out.println(second.toString()); // hello
```

With `StringBuilder`, `equals` is not overridden to compare content like `String`; `equals` should not be used as a general alias check. With `String`, `equals` compares content while `==` compares references, yet **string interning** can cause some strings to share a reference. One should not infer "two strings with equal content definitely alias" or "strings constructed from different expressions definitely do not alias" without checking how the strings are created.

### `null` Is Not a Heap Object

```java
Box a = null;
Box b = null;

System.out.println(a == b); // true
```

Two variables with value `null` are equal, yet **point to no object**. When aliasing is defined as "pointing to the same heap object," this relation **is not called object aliasing**. If an analysis system defines "reference equality" to include `null`, it must state so explicitly; the two concepts have different scopes.

When dereferencing `a.value`, Java throws a `NullPointerException` if `a == null`. This separates the **nullness** problem from the **aliasing** problem: nullness asks whether there is an object to access; aliasing asks whether multiple references can point to a shared object.

## 3. Must Alias, May Alias, and No Alias

Static analysis generally does not know exact runtime values on every path. Therefore, tools can classify the relationship between two references at a **program point**:

- **Must alias:** across all feasible states under consideration, the two references are **non-null and point to the same object**. This is a strong conclusion about object identity within the model's scope.
- **May alias:** there exists **at least one feasible state** where the two references can point to the same object; in other states they may point to different objects. In practice, a conservative analysis often uses "may alias" to mean **the possibility of pointing to the same object has not been ruled out**, rather than providing a runtime counterexample.
- **No alias:** across all feasible states under consideration, the two references **cannot point to the same object**. This requires sufficiently strong evidence regarding identity, lifetime, or paths.

These are typically interpreted for a point in the CFG and for the paths covered by the analyzer. If two variables may be `null`, nullness must be stated separately rather than claiming must-alias simply because they are equal when both are `null`.

### Example of Must Alias at a Program Point

```java
Box left = new Box(1);
Box right = left;

// Here, left and right definitely point to the newly created Box.
right.value = 7;
System.out.println(left.value); // 7
```

At the location before the field assignment, assuming no reference changes or special interference, `left` and `right` are **must-aliases**.

### Example of May Alias After a Branch Merge

```java
static int choose(boolean useFirst) {
    Box first = new Box(1);
    Box second = new Box(2);
    Box selected;

    if (useFirst) {
        selected = first;
    } else {
        selected = second;
    }

    selected.value = 9;
    return first.value;
}
```

If `useFirst == true`, `selected` and `first` point to the first object, and the return value is `9`. If `useFirst == false`, `selected` points to the second object, and `first.value` remains `1`.

State table:

| Path | `selected` points to | `first.value` after write | `selected` and `first` |
| --- | --- | --- | --- |
| `useFirst == true` | `first`'s object `O1` | `9` | Aliased |
| `useFirst == false` | `second`'s object `O2` | `1` | Not aliased |
| Merged branches, `useFirst` unknown | Possibly `O1` or `O2` | Possibly `1` or `9` | **May alias** |

At the merge point, "may alias" cannot be replaced with "must alias." Conversely, if an analyzer is certain that `first` and `second` were created by two distinct successful `new` executions and still hold their respective references, the pair `first`–`second` is **no alias**.

## 4. Points-To Analysis: Representing Objects That Can Be Pointed To

A common approach to alias analysis is **points-to analysis**. For a reference `r`, let:

\[
Pts(r) = \{\text{abstract objects that } r \text{ may point to}\}
\]

Example for `choose`:

```text
Pts(first)    = {O1}
Pts(second)   = {O2}
Pts(selected) = {O1, O2}   // After the merge point of the two branches
```

A practical rule:

\[
Pts(a)\cap Pts(b)=\varnothing
\quad\Rightarrow\quad
\text{no object aliasing under the sound model considered}
\]

Conversely:

\[
Pts(a)\cap Pts(b)\neq\varnothing
\quad\Rightarrow\quad
\text{may alias, or at least aliasing is not ruled out}
\]

**Important condition:** Points-to sets are **approximations**. Two sets sharing an **abstract object** do not necessarily prove there is a runtime state where both references point to the same concrete object. Unless precise path-sensitive/identity evidence exists, set intersection is only grounds for **may alias** in a conservative analysis.

Similarly, `Pts(a) = Pts(b) = {O}` **does not by itself prove must-alias** if `O` represents **multiple runtime objects**. This is an important reason to distinguish real object identity from abstract representations.

### Abstract Objects and Allocation Sites

To keep result sets finite, tools may represent multiple runtime objects by their **allocation site**, such as the AST/bytecode node of a `new Box()` instruction. Consider:

```java
static Box[] makeBoxes(int n) {
    Box[] result = new Box[n];
    for (int i = 0; i < n; i++) {
        result[i] = new Box(i);
    }
    return result;
}
```

The `new Box(i)` statement at **one source location** can execute many times and create multiple concrete objects. If the analyzer groups all of them into a single abstract node `O_loop`, then `result[0]` and `result[1]` (when `n >= 2`) may both have points-to sets containing `O_loop`, even though at runtime they are **two distinct objects**. Concluding must-alias solely from sharing an allocation site would be wrong.

In sufficiently refined analyses, an abstract node may carry **singleton/non-singleton** information, call context, or allocation history. These details help determine when a **strong update** is valid versus when only a **weak update** is allowed.

## 5. Aliasing Changes Heap Write–Read Relationships

In data-flow analysis, an assignment `x = value` writes directly to **local variable `x`**. However, `x.field = value` writes to a **heap location**. If another reference `y` can point to the same object, a read of `y.field` must account for the write through `x`.

```java
final class Profile {
    String displayName;

    Profile(String displayName) {
        this.displayName = displayName;
    }
}

Profile owner = new Profile("Minh");
Profile editor = owner;

editor.displayName = "Lan";
System.out.println(owner.displayName); // Lan
```

The two variable names `owner` and `editor` do not match. An analyzer that links def–use only by local variable names may miss the **new definition of field `displayName`**. It must also track **access paths** such as `owner.displayName` and `editor.displayName` and the possibility that they refer to the same location.

### Writing to a Reference vs. Writing Through a Reference

```java
Profile owner = new Profile("Minh");
Profile editor = owner;

editor = new Profile("Hoa"); // Only changes the reference stored in editor
System.out.println(owner.displayName); // Minh

editor.displayName = "Thảo"; // Writes to editor's new object
System.out.println(owner.displayName); // Still Minh
```

Tools must separate:
- **Local definition:** changing which object `editor` points to.
- **Heap write:** changing `displayName` of the referenced object.
- **Heap read:** `owner.displayName` depends on which object `owner` points to at the time of the read.

Thus, aliasing acts as a bridge between **variable-level data flow** and **memory-level data flow**.

## 6. Strong Update and Weak Update

When a heap write occurs, abstract interpretation must decide whether to **discard old information** for that location.

**Strong update** is when the analyzer is sufficiently certain the write targets **one abstract location representing exact one concrete location**, allowing the old field state to be replaced with the new state.

**Weak update** is when the write only **may** touch one of multiple locations, or an abstract location representing multiple concrete objects. In that case, both the old and new value possibilities must be kept, for instance via a join operation.

### Strong Update Case

```java
Box box = new Box(0);
box.value = 5;
int result = box.value; // 5
```

In this linear snippet, with a model that accurately recognizes the newly created object and no other interfering paths, the write to `box.value` allows inferring `value == 5` at the read point. This is a simple example of a **strong update**.

### Weak Update Case

```java
static int uncertainWrite(boolean chooseFirst) {
    Box first = new Box(0);
    Box second = new Box(0);
    Box target = chooseFirst ? first : second;

    target.value = 7;
    return first.value;
}
```

At the write point, `Pts(target) = {O1, O2}` if `chooseFirst` is unknown. In a **path-insensitive** analysis, one cannot aggressively update both `O1.value` and `O2.value` to `7`, because each execution writes to only **one** object. A suitable approximation may retain:

```text
O1.value ∈ {0, 7}
O2.value ∈ {0, 7}
```

This is a form of **weak update**: each object may still hold 0 or have been written 7. Consequently, `first.value` can be 0 or 7.

If a path-sensitive analysis splits the cases `chooseFirst == true` and `false`, it can perform a strong update **on each path** and then merge states at the end. The covering result remains sound, while intermediate-point information can be more accurate.

**Pitfall:** An abstract object corresponding to one allocation site does not mean it represents a single runtime object, especially in loops or recursion. Therefore, the condition for a strong update is not simply "the points-to set has one element."

## 7. Aliasing with Arrays and Nested Objects

### Two References to the Same Array

```java
int[] input = {3, 5, 7};
int[] output = input;

output[1] = 99;

System.out.println(input[1]); // 99
System.out.println(input == output); // true
```

`input` and `output` are aliases of **one array object**. The statement `output[1] = 99` does not change the reference value of `input`; it changes an **element of the array object**. Array analysis may:
- distinguish elements by index if the index is known with certainty;
- merge multiple indices into an abstract region if the index is unknown;
- track `i == j` relationships to determine whether two accesses can hit the same memory cell.

For example, `a[i] = 1; x = b[j];` depends on **both** whether `a` and `b` point to the same array **and** whether `i == j`. Aliasing of the **array** alone is not enough to assert aliasing of the **two accessed elements**.

### Aliasing Across Multiple Field Levels

```java
final class Address {
    String city;
}

final class Customer {
    Address address;
}

Address shared = new Address();
shared.city = "Hà Nội";

Customer first = new Customer();
Customer second = new Customer();
first.address = shared;
second.address = shared;

second.address.city = "Đà Nẵng";
System.out.println(first.address.city); // Đà Nẵng
```

Here `first` and `second` are **two distinct Customer objects**, but the two fields `first.address` and `second.address` point to the **same Address**. Therefore:
- `first == second` is `false`;
- `first.address == second.address` is `true`;
- writing `second.address.city` affects reading `first.address.city`.

This illustrates why alias analysis does not compare only top-level variables: it must examine **field access paths** and the object graph. A *field-insensitive* model may conflate different fields and cause spurious warnings; a *field-sensitive* model can maintain cleaner boundaries.

## 8. Java Passes Arguments by Value: Aliasing Can Still Occur

Java always passes the **value of an argument** into a parameter, even when that value is a reference. Consequently, a method parameter can alias a reference at the caller; however, **reassigning the parameter** does not reassign the variable at the caller.

```java
static void mutate(Box parameter) {
    parameter.value = 50;
}

static void rebind(Box parameter) {
    parameter = new Box(80); // Only changes local parameter reference
}

Box original = new Box(10);

mutate(original);
System.out.println(original.value); // 50

rebind(original);
System.out.println(original.value); // Still 50
```

In `mutate`, `parameter` and `original` point to the same object, so the field write affects the caller. In `rebind`, parameter variable `parameter` receives a new reference; `original` in the caller **remains unchanged**.

This is a common misconception: "Java is pass-by-reference" is not an accurate description. **Pass-by-value of the reference value** explains both behaviors simultaneously.

### Interprocedural Side Effects

```java
static void normalize(Profile profile) {
    profile.displayName = profile.displayName.trim();
}

Profile user = new Profile("  Lan  ");
normalize(user);
System.out.println(user.displayName); // Lan
```

When analyzing data flow at `println`, the analyzer must know that calling `normalize(user)` can **read and write fields of the object pointed to by `user`**. Treating the method as a "heap-pure" black box risks missing the update and leading to a false negative.

An interprocedural tool can generate a **function summary**: which methods read/write objects reachable from which parameters, whether they may return an alias of a parameter or a fresh object, and what side effects they have. Summary quality affects analysis precision.

## 9. How Does Static Analysis Infer Aliasing?

An analyzer can choose among multiple modeling levels, from fast/coarse to resource-intensive/more precise.

| Analysis approach | What does it distinguish? | Common trade-off |
| --- | --- | --- |
| **Flow-insensitive** | Merges points-to information across the whole method/program scope, paying little attention to statement order | Faster, but may think two variables alias at a point where they have actually separated |
| **Flow-sensitive** | Distinguishes states by CFG point and assignment order | More accurate for reference changes across statements, more resource-intensive |
| **Path-insensitive** | Merges multiple feasible branches via join | May generate alias relationships only feasible along different paths |
| **Path-sensitive** | Keeps branch conditions/constraints separate when needed | Reduces confusion, but path count can grow rapidly |
| **Context-insensitive** | Merges calls to a method across multiple callers | Easily mixes objects from different invocations |
| **Context-sensitive** | Distinguishes some call contexts or receiver objects | More accurate, but requires time and memory budget |
| **Field-insensitive** | May merge different fields of an object | Simpler, but prone to over-expanding alias relations |
| **Field-sensitive** | Distinguishes `obj.a` and `obj.b` | Fewer false warnings on field operations, but more complex |

An engine can combine many of the above choices. No single "alias analysis" label guarantees a tool implements all of them. In Java, reflection, dynamic proxies, method handles, native/JNI, dependency injection, serialization, or missing library bytecode can make some reference relationships hard to know completely.

### Example Where Flow Sensitivity Changes the Conclusion

```java
Box a = new Box(1);
Box b = a;           // Point P: a and b must alias
b = new Box(2);      // Creates a different reference
b.value = 3;         // Point Q: a and b no alias in this snippet
System.out.println(a.value); // 1
```

A **flow-sensitive** analysis tracks `Pts(b)` changing from `a`'s object to the new object. A **flow-insensitive** analysis may merge both objects into `Pts(b)` at all points, and then claim that writing `b.value = 3` **may** affect `a.value`, even though real execution paths disallow it. That is a source of false positives explainable by the model.

### Relationship to the Call Graph

Aliasing and the call graph support each other:
- Knowing which methods a virtual call may reach can require the **dynamic type/receiver object** from points-to.
- Knowing what a reference may point to requires considering the **side effects** of called methods.

Thus tools may need to compute both kinds of information iteratively to a fixed point. Over-approximating one side spreads uncertainty to the other.

## 10. Aliasing and Nullness Bug Detection

Two references pointing to the same object does not mean they always share the same null status after reassignments. Consider:

```java
static int readLength(StringBuilder given) {
    StringBuilder alias = given;
    given = new StringBuilder("ok");
    return alias.length();
}
```

The statement `given = new StringBuilder("ok")` only makes the **local parameter `given`** non-null. `alias` still holds the reference received from the caller; if the caller passed `null`, `alias.length()` will throw a `NullPointerException`.

An alias-aware analyzer must distinguish:
1. `alias = given` copies the reference **at that moment**;
2. after `given = new ...`, the two variables are no longer necessarily equal;
3. knowing "`given` is now non-null" **does not prove** `alias` is non-null.

Conversely:

```java
static int guardedLength(StringBuilder given) {
    StringBuilder alias = given;
    if (alias == null) {
        return 0;
    }
    return given.length();
}
```

Here `given` and `alias` received the same reference and neither was reassigned. If `alias != null` on the remaining path, then `given != null`, so `given.length()` cannot hit an NPE **due to a null receiver**. An analyzer that does not propagate facts across aliases may produce a false warning.

**Note on concurrency:** the examples above use local variables without unusual modifications via shared mutable state. For fields that another thread may update between two reads, conclusions require Java Memory Model rules; evidence about local variables cannot simply be applied directly to all mutable fields.

## 11. Aliasing and Taint Analysis: Source–Sink Paths Can Pass Through Objects

Security analysis tracks information from a **source** (untrusted data) through value propagation to a **sink** (sensitive API). If data is stored into an object's field and later read through another reference, alias analysis helps connect the data-flow path.

Illustrative example in a Java application receiving a value from HTTP:

```java
final class QueryHolder {
    String username;
}

void lookup(HttpServletRequest request, Connection connection)
        throws SQLException {
    QueryHolder first = new QueryHolder();
    QueryHolder second = first; // Same object

    first.username = request.getParameter("user"); // Source
    String sql = "SELECT id FROM users WHERE username = '"
            + second.username + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) { // Sink
        // Read results...
    }
}
```

The snippet illustrates an **unsafe** data flow: the value from the request is written via `first.username`, yet read via `second.username` and concatenated into an SQL string. Ignoring the alias between `first` and `second` can cause the tool to **lose the taint path** and fail to report SQL injection risk.

**Conditions for an accurate conclusion:** one must inspect the actual HTTP entry point, the value passed to the sink, how the SQL statement is built, and parameter binding possibilities. Just because two objects "may alias" does not mean data definitely reaches the sink. A SAST warning may only represent a **possibility** needing further verification.

A fix when the varying value is **data for an SQL parameter**:

```java
String sql = "SELECT id FROM users WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, second.username);
    try (ResultSet rows = statement.executeQuery()) {
        // Read results...
    }
}
```

`PreparedStatement` with placeholders separates **parameter values** from query syntax, provided it is used properly and the driver adheres to the contract. It does not automatically apply to dynamic table/column names, nor does it mean other business checks are unnecessary.

Beyond security, alias analysis also helps find resources closed through one reference and used through another, or mutable objects shared unintentionally. It must be combined with API rules, control flow, and feasibility—aliasing alone cannot be treated as a bug.

## 12. Aliasing, Escape, and Sharing Across Threads

An object **escapes** when a reference to it leaves the analyzed scope, such as being returned, stored in a field, or passed to another component. Escape analysis helps tools infer which objects may be modified externally and which remain local.

```java
final class Registry {
    private final Box shared = new Box(0);

    Box expose() {
        return shared;
    }
}

Registry registry = new Registry();
Box first = registry.expose();
Box second = registry.expose();

first.value = 7;
System.out.println(second.value); // 7
```

In this example, two calls to `expose()` return the same `shared` object. If a tool assumes "each method call creates a new object" merely because they are two distinct calls, it will be wrong.

With multithreading, the same object accessed by multiple threads **can** create conditions for a data race, yet **aliasing alone is insufficient** to conclude a race exists. Conflicting accesses, concurrency possibility, and the absence of proper synchronization relationships are required.

```java
final class Counter {
    int count;
}

Counter counter = new Counter();
Counter alsoCounter = counter;

// If different threads concurrently execute:
// counter.count++;
// alsoCounter.count++;
// then appropriate synchronization or atomic updates are required.
```

`count++` is a read–modify–write operation and does not become atomic merely because two variables reference the same object. Conversely, if all operations are properly synchronized or run on a single thread, aliasing does not mean a race condition occurs.

### Immutable Objects Reduce Shared-Update Risks

`String` is **immutable**. Two variables can alias the same `String` without being able to mutate that object's content via an operation like `append`.

```java
String a = "A";
String b = a;

a = a + "B";               // a receives a reference to a different String
System.out.println(a);     // AB
System.out.println(b);     // A
```

Reassigning `a` does not alter the original `String` to which `b` points. However, **immutability of one object** does not guarantee the entire related object graph is immutable, nor does it automatically eliminate issues like information leaks or improper sharing scope.

## 13. Reading Warnings Related to Aliasing

When a Java analyzer reports "value may be modified unexpectedly" or "untrusted data may reach sink," examine the data story across write–read points:

| Triage question | How to find evidence |
| --- | --- |
| Do the two variables truly point to the same object? | Check assignments, initialization, branches, `==`, points-to, or witness path |
| Is this **must alias** or only **may alias**? | Check if the model merges branches or conflates multiple allocation sites |
| Is the write to a **reference** or to a **field/element**? | Check the left-hand side, access path, and object graph |
| Can the field or index target the same location? | Check field sensitivity, index relations, and array type |
| Can the update be a strong update? | Check whether the abstract object is a singleton or a summary of multiple instances |
| Are there method calls/aliases via parameters or returns? | Check interprocedural summaries and side effects |
| Does the object escape or can another thread modify it? | Check callers, static/shared fields, concurrency, and synchronization |
| Is the path to the bug feasible? | Check the CFG, branch conditions, entry points, framework models, and trace |

### A False Positive from Allocation-Site Merging

Suppose an analyzer merges all objects created in a loop at the same `new` statement into `O_loop`. It might report two distinct array elements as "may alias" even though each iteration genuinely creates a distinct object. The problem does not necessarily lie in the detection rule; it may lie in the **coarseness of the heap abstraction**.

The response is not always to suppress the warning. Determine whether the proposed bug path is **feasible** on real objects, whether a test can reproduce it, and whether the model explains the uncertainty. If there is only a "may alias" warning from an overly broad model, it should be presented as an **unproved risk**, not a definite bug.

### A False Negative from Ignoring Side Effects

An analyzer treats `update(profile)` as a "pure function," yet the method actually changes `profile.name`, and elsewhere the field is read through an alias. Without modeling side effects, the tool may think the field is unchanged and miss nullness/taint bugs. This illustrates why a flawed model can produce **dangerous silence**, not just excess warnings.

**Principle:** Conservative analysis aims to preserve possible behaviors; a "may alias" result indicates something **not yet ruled out**, not proof that the program actually shares the object in a concrete execution.

## 14. Bringing Alias Analysis into IDEs, Builds, and CI

Java static analysis tools operate on various representations: source ASTs, bytecode, CFGs, IR/SSA, and abstract domains. **Alias analysis** may be an internal step inside nullness, resource leak, data race, or taint rules, rather than appearing as a standalone report.

A practical workflow:

1. **In the IDE:** use type/nullness checks, trace definitions and references, and inspect object creation and reference reassignments. For warnings, sketch a `variable → object → field` diagram for small snippets before deciding.
2. **In the build:** use rules suited to source or bytecode and combine them with tests. Tools like PMD, Error Prone, and SpotBugs have different detection scopes and mechanisms; **do not assume** all of them perform deep interprocedural points-to analysis.
3. **In CI:** prioritize new warnings that have a data path from source to sensitive usage, and record tool versions, library models, and analyzed input sets. When tools provide traces, retain the relevant sequence of assignments, aliases, field writes, and field reads.
4. **For critical code:** security analyzers with deep heap/alias models can be used, alongside integration tests when data crosses frameworks, reflection, or dependency injection.
5. **In triage:** distinguish alias types, model depth, and reproducibility. Add confirmed bugs to regression tests; suppress locally with justification only when grounded in evidence.

Data involving proxies, callbacks, reflection, JNI, and frameworks can affect the call graph and points-to results. Therefore, do not conclude a warning is wrong simply because the IDE does not show a direct call path from Java source.

## 15. Self-Check Exercises

**Exercise 1 – Reference Copying and Reassignment**

```java
Box a = new Box(2);
Box b = a;
b.value = 5;
b = new Box(8);
a.value = 10;
```

Determine the final values of `a.value` and `b.value`, and the alias relationship between `a` and `b` at the start and end of the snippet.

**Exercise 2 – May Alias**

```java
Box x = new Box(1);
Box y = new Box(2);
Box p = flag ? x : y;
p.value = 6;
```

If `flag` is unknown, can we assert `x.value == 6`? Which objects does `Pts(p)` contain?

**Exercise 3 – Arrays and Indices**

```java
int[] a = {1, 2};
int[] b = a;
int i = 0;
int j = 1;
b[i] = 9;
int result = a[j];
```

Do `a` and `b` alias? Are the two element accesses at the same location? What is the value of `result`?

**Exercise 4 – Method Parameters**

```java
static void replace(Box input) {
    input.value = 3;
    input = new Box(9);
}

Box item = new Box(0);
replace(item);
```

After the call, what is `item.value`? Why does `input = new Box(9)` not make `item` point to the new object?

**Exercise 5 – Reading a Security Warning**

A request value is written to `a.query`, while an SQL sink reads `b.query`. The analyzer finds that `Pts(a) ∩ Pts(b)` is non-empty. Does this prove SQL injection actually occurs? What additional evidence is needed?

**Exercise 6 – Distinguishing Object Identity**

Two `String` variables satisfy `a.equals(b) == true`. Can we infer `a == b` is always `true`? If both are `null`, can we say they point to the same object?

### Suggested Answers

1. After `b.value = 5`, both `a` and `b` point to the same object with `value == 5`. After `b = new Box(8)`, they separate; at the end, `a.value == 10` and `b.value == 8`. The relationship is initially **must alias**, and at the end **no alias** within the given snippet.
2. No: if `flag == false`, `p` points to `y`, so `x.value` stays 1. `Pts(p)` contains `x`'s object and `y`'s object; this is **may alias** between `p` and `x` when `flag` is unknown.
3. `a` and `b` alias the same array. However, `a[j]` is the element at index 1 whereas `b[i]` is at index 0, so they are **not the same memory cell** in this case. `result == 2`.
4. `item.value == 3`. The field modification through `input` acts on the object `item` points to. The subsequent reassignment of `input` changes only the local parameter variable, because Java **passes reference values by value**.
5. **Not yet.** Points-to intersection indicates possible aliasing under the model; a feasible source–sink path, field types, data state, SQL construction method, API contracts, caller/entry point, and verification where possible are still needed.
6. No. `String.equals` compares content; two distinct String objects can have equal content. Two references that are both `null` are equal under `==`, yet **point to no object**.

**Key takeaway:** **Aliasing is a relationship about object identity**, not variable names or equal contents. Two references can point to the same object; writing through one reference can change data read through another. To perform Java static analysis accurately, one must distinguish **must/may/no alias**, reference reassignment vs. heap updates, same object vs. same field/element, and understand the limits of points-to abstraction. When reading warnings in an IDE, build, or CI, ask *which read–write paths are feasible, what the tool assumed, and what evidence is still missing* before concluding a bug or a false positive.
