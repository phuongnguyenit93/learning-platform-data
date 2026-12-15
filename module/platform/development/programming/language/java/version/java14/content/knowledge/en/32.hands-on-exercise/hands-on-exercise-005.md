# Refactoring Type Checks with `instanceof` Pattern Matching — Hands-On Practice

> **Module Java 14 · Hands-On Practice.** This lesson guides refactoring legacy Java code `if (value instanceof Type) { Type x = (Type) value; ... }` to a **type pattern** `if (value instanceof Type x) { ... }`, while preserving application behavior. **Version milestone to distinguish:** pattern matching for `instanceof` was introduced as a **preview in Java 14**, continued in preview in Java 15, and became **standard in Java 16 (JEP 394)**. Because module guidelines require using only still-applicable knowledge, all runnable code in this lesson uses **standard Java 17+ syntax**, compiled with `javac --release 17`, **without `--enable-preview` and without reproducing Java 14 preview syntax**.

## 1. Practice Objectives

After this lesson, you will be able to:

1. Identify repetitive `instanceof` + cast pairs and replace them with **`instanceof Type variable`**.
2. Explain that a pattern match combines **type test, safe conversion, and pattern variable assignment** in a single test.
3. Preserve business logic when refactoring: check ordering, `null`, non-matching cases, exceptions, short-circuiting, and expression evaluation count.
4. Properly use **flow scoping** of a pattern variable in `if` branches, `&&` chains, `!` negations, and guard clauses.
5. Know why `if (x instanceof String s || s.isEmpty())` **does not compile**, whereas a negated condition with `||` can be valid.
6. Refactor multi-type checks, `List<?>` collections, `equals(Object)` overrides, and a realistic message classifier.
7. Write **before/after** behavioral tests covering normal, empty, wrong-type, and `null` inputs.
8. Avoid compile-time errors: testing a type pattern already guaranteed by the static type, non-reifiable generics, and out-of-scope variable usage.
9. Understand feature scope: **type patterns for `instanceof`** differ from **record patterns** and **pattern matching for `switch`** standardized later.
10. Know when not to replace an entire system with many `instanceof` branches, opting instead for **polymorphism**, sealed hierarchies, or pattern switches where appropriate.

## 2. Context and Versions — Using Only Current Syntax

| Version | Relevant status | Meaning for practicing today |
| --- | --- | --- |
| Java 14 | `instanceof` type patterns **preview** (JEP 305) | Historical milestone of this module; **do not use Java 14 `--enable-preview` to learn current syntax**. |
| Java 15 | Second preview (JEP 375) | Not the recommended target for this lesson. |
| **Java 16** | **Standard feature** (JEP 394) | `instanceof Type variable` works without preview; pattern variables are no longer implicitly `final`. |
| Java 17 | Language with standard type patterns; common LTS release | **Target of standalone examples**, `javac --release 17`. |
| Java 21 | Pattern matching for `switch` and record patterns standard (JEP 441/440) | Useful for other problems, **not needed to refactor `instanceof` in this lesson**. |
| JDK 25 | Current language docs continue describing `instanceof` type patterns | Can be referenced for API/JLS, while examples use the **subset already standard in Java 17**. |

Both classic `instanceof` and type-pattern `instanceof` **remain valid**. "Legacy code" in this lesson merely means **verbose style requiring manual casting, prone to check/cast mismatch**, not that Java prohibits traditional `instanceof Type`.

### Three-step vs. one-step example

Before:

~~~java
if (candidate instanceof String) {
    String text = (String) candidate;
    System.out.println(text.length());
}
~~~

After:

~~~java
if (candidate instanceof String text) {
    System.out.println(text.length());
}
~~~

This is a **code snippet**, assuming `candidate` has type `Object` or an appropriate reference type. In the refactored version:

- `String` is the **type** being tested.
- `text` is the **pattern variable** of type `String`.
- If the target is a non-null `String`, the test succeeds and `text` is assigned the checked object.
- If it does not match, the branch does not execute and `text` is not in scope where the pattern is not guaranteed to have matched.
- No manual cast is needed, as the compiler already has proof of `text`'s type.

There is no "magic conversion" from `Integer` to string: `candidate instanceof String text` only tests **runtime type relationship**; it does not call `toString()` or parse to create a new string.

## 3. Step-by-Step Safe Refactoring Workflow

A reliable migration is more than find-and-replace on tokens:

1. **Document the contract before editing:** can input be `null`? Which subtypes are currently accepted? Does `if/else if` ordering matter?
2. **Locate matching type pairs:** `if (x instanceof T) { T value = (T) x; ... }`. Verify that `x` in both places is truly **the same value/expression**.
3. **Choose role-descriptive pattern variable names:** `text`, `order`, `items`, `amount`; avoid arbitrary `o`/`t` in business code.
4. **Replace one branch first:** `if (x instanceof T value)`, remove the old declaration/cast, and do not change business logic.
5. **Move secondary conditions carefully:** combine with `&&` when scope guarantees safety; do not alter side-effecting expressions or evaluation order.
6. **Check flow scoping:** pattern variables are only valid where the compiler proves a match occurred; handle `return` guards properly.
7. **Check generics:** use reifiable patterns like `List<?>`, never `List<String>` to test type parameters erased by type erasure.
8. **Compare before/after results** across a full test set including `null`, non-matching types, empty collections, and boundary conditions.
9. **Compile and run tests on the minimum supported JDK** of the product, not just on a machine running the newest JDK.
10. **Review the diff:** remove redundant casts without accidentally changing exceptions, branch ordering, logging, return values, or call counts.

**Goal:** improve clarity and type safety, **not assuming automatic performance gains**. Only benchmarks/profilers can prove runtime differences on a specific workload.

## 4. Main Hands-On Exercise — Classifying Payloads Before/After Refactoring

Suppose a service receives an `Object` payload: a text string, an integer, a heterogeneous list, `null`, or an unsupported type. Current contract:

- Non-blank `String`: return `text:` plus `strip()`ped text.
- `Integer >= 0`: return `count:` plus the integer.
- `List<?>`: return `list:N:nonBlank=M`, counting elements that are non-blank `String`s.
- `null`: return `null`.
- All other cases: `unsupported:` plus the runtime class simple name.

This is a good exercise for **refactoring only casts** without changing any policy. Specifically, whitespace-only strings and negative `Integer`s fall through to fallback; **that is the contract under test**, not a pattern feature.

### Standalone Example 1 — Two Versions, Automatically Comparing Results

Create **`PayloadRefactorDemo.java`**:

~~~java
import java.util.List;

public class PayloadRefactorDemo {
    static String before(Object payload) {
        if (payload instanceof String) {
            String text = (String) payload;
            if (!text.isBlank()) {
                return "text:" + text.strip();
            }
        }

        if (payload instanceof Integer) {
            Integer number = (Integer) payload;
            if (number >= 0) {
                return "count:" + number;
            }
        }

        if (payload instanceof List<?>) {
            List<?> items = (List<?>) payload;
            int count = 0;
            for (Object item : items) {
                if (item instanceof String) {
                    String text = (String) item;
                    if (!text.isBlank()) {
                        count++;
                    }
                }
            }
            return "list:" + items.size() + ":nonBlank=" + count;
        }

        if (payload == null) {
            return "null";
        }
        return "unsupported:"
                + payload.getClass().getSimpleName();
    }

    static String after(Object payload) {
        if (payload instanceof String text && !text.isBlank()) {
            return "text:" + text.strip();
        }

        if (payload instanceof Integer number && number >= 0) {
            return "count:" + number;
        }

        if (payload instanceof List<?> items) {
            int count = 0;
            for (Object item : items) {
                if (item instanceof String text && !text.isBlank()) {
                    count++;
                }
            }
            return "list:" + items.size() + ":nonBlank=" + count;
        }

        if (payload == null) {
            return "null";
        }
        return "unsupported:"
                + payload.getClass().getSimpleName();
    }

    public static void main(String[] args) {
        Object[] samples = {
            "  Java  ",
            Integer.valueOf(3),
            List.of("A", 1, " ", " B "),
            null,
            Integer.valueOf(-4)
        };

        for (Object input : samples) {
            String oldResult = before(input);
            String newResult = after(input);
            System.out.println(newResult + " | same="
                    + oldResult.equals(newResult));
        }
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac --release 17 PayloadRefactorDemo.java
java PayloadRefactorDemo
~~~

**Expected stdout, environment-independent:**

~~~text
text:Java | same=true
count:3 | same=true
list:4:nonBlank=2 | same=true
null | same=true
unsupported:Integer | same=true
~~~

### Analyzing Each Change

**String branch:** the old version checked `payload instanceof String`, cast to `String text`, then checked `!text.isBlank()`. The new version combines them into `payload instanceof String text && !text.isBlank()`. `&&` evaluates the right-hand side **only when the left-hand side is true**, so `text` is already assigned before `isBlank()` is called.

**Integer branch:** `number` in the new form has type `Integer`. Comparing `number >= 0` unboxes a guaranteed non-null matched value; the contract matches the old version.

**List branch:** `payload instanceof List<?> items` only proves the payload is a runtime `List`; it **does not verify every element is a String**. The `for` loop still checks each `Object item instanceof String text` before calling `isBlank()`.

**Null:** in both old and new versions, `instanceof` returns `false` for `null`. Neither branch dereferences `null`; execution proceeds to return `"null"`.

**Fallback:** keeps the exact class name and condition order. If you intend to change policy for negative numbers or blank strings, treat that as a **separate business change**, not sneaked into a refactor commit.

### Why shouldn't `if` be arbitrarily changed to `else if`?

In this example, because every successful branch `return`s and the basic types (`String`/`Integer`/`List`) are disjoint, you could use `else if` without changing the result. However, another codebase might allow **multiple branches to process the same object** (e.g., overlapping interfaces) or have side effects. Do not convert every `if` to `else if` without verifying semantics.

### Why doesn't the exercise use `case String text -> ...`?

Pattern switch became standard in Java 21; that is a **separate topic**. The task here is **refactoring type checks using `instanceof` type patterns**, which became standard in Java 16. Keeping the focus on `instanceof` keeps the code runnable on Java 17 without needing source level 21.

## 5. Flow Scoping: Where Is a Pattern Variable in Scope?

Ordinary variables have lexical scope from their declaration; for a pattern variable, the compiler also considers **whether control flow has proved the match succeeded** (*flow scoping*).

~~~java
Object candidate = "hello";

if (candidate instanceof String text) {
    System.out.println(text.length()); // Valid.
} else {
    // text is NOT in scope here.
}
// text is also not unconditionally in scope after the if.
~~~

This is a code snippet. The essence is not that the compiler "casts everywhere", but that `text` can only be used where the match succeeded and the variable is definitely assigned.

### Flow scoping with `&&`

Valid:

~~~java
if (candidate instanceof String text && text.length() > 3) {
    System.out.println(text.toUpperCase());
}
~~~

When the right-hand side of `&&` is evaluated, the left-hand side is definitely true; the pattern variable exists. Do not assume the same for `&` (non-short-circuit AND); use `&&` for this kind of guard.

### Guard clause with negation

Valid and often makes code flatter:

~~~java
static int lengthOrMinusOne(Object input) {
    if (!(input instanceof String text)) {
        return -1;
    }
    return text.length(); // Here the pattern definitely matched.
}
~~~

The method snippet above shows `text` remains usable **after the `if`**, because the non-matching branch terminates with `return`. If the failing branch could fall through normally, the compiler cannot allow using `text` outside the guaranteed scope.

### With `||`: the issue is not the OR operator, but flow conditions

**Invalid, does not compile:**

~~~java
if (candidate instanceof String text || text.isEmpty()) {
    // Error: on the right-hand side, the pattern may not have matched.
}
~~~

`||` evaluates its right-hand side when the left-hand side is **false**, at which point no `text` is assigned. However, negation can create a valid condition:

~~~java
if (!(candidate instanceof String text) || text.isBlank()) {
    return "invalid";
}
return text.strip();
~~~

This is a **method snippet returning `String`**, assuming `candidate` is declared. On the right-hand side of `||` in the negated version, the left-hand side is **false**, meaning `candidate instanceof String text` was **true**, so `text` is valid. After the `if`, every continuing path has a matched `text`. Although valid, for multi-maintainer codebases, two separate guard clauses may be chosen if clearer.

## 6. Standalone Example 2 — Guard Clause, Null, and Scope

Create **`GuardScopeDemo.java`**:

~~~java
import java.util.Locale;

public class GuardScopeDemo {
    static String describe(Object input) {
        if (!(input instanceof String text)) {
            return "not-text";
        }

        String normalized = text.strip();
        if (normalized.isEmpty()) {
            return "blank";
        }
        return "text:" + normalized.toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(describe("  hi  "));
        System.out.println(describe("  "));
        System.out.println(describe(null));
        System.out.println(describe(Integer.valueOf(7)));
    }
}
~~~

Run:

~~~bash
javac --release 17 GuardScopeDemo.java
java GuardScopeDemo
~~~

**Exact stdout:**

~~~text
text:HI
blank
not-text
not-text
~~~

- `null` does not match `String`, so `describe(null)` returns `not-text` without throwing `NullPointerException`.
- Input `"  "` matches type `String`, but is rejected by content validation; **type checking does not replace validation**.
- `normalized` is a regular variable holding the transformed value; `text` retains the matched object. Pattern variables can be reassigned in Java 16+, though doing so in a refactor is not necessarily advisable.

## 7. Standalone Example 3 — Valid `&&` and `||`

Create **`BooleanScopeDemo.java`**:

~~~java
import java.util.Locale;

public class BooleanScopeDemo {
    static String validate(Object input) {
        if (!(input instanceof String text) || text.isBlank()) {
            return "invalid";
        }
        return "ok:" + text.strip();
    }

    static String describe(Object input) {
        if (input instanceof String text && text.length() >= 3) {
            return "long:" + text.toUpperCase(Locale.ROOT);
        }
        if (input instanceof Integer number && number >= 3) {
            return "int:" + number;
        }
        return "other";
    }

    public static void main(String[] args) {
        System.out.println("validate1=" + validate("  hi  "));
        System.out.println("validate2=" + validate(" "));
        System.out.println("validate3=" + validate(null));
        System.out.println("describe1=" + describe("abcd"));
        System.out.println("describe2=" + describe(Integer.valueOf(5)));
        System.out.println("describe3=" + describe("a"));
    }
}
~~~

Run:

~~~bash
javac --release 17 BooleanScopeDemo.java
java BooleanScopeDemo
~~~

**Exact stdout:**

~~~text
validate1=ok:hi
validate2=invalid
validate3=invalid
describe1=long:ABCD
describe2=int:5
describe3=other
~~~

In `validate`, the right-hand side `text.isBlank()` of `||` executes only when **`!(input instanceof String text)` is false**; that is, input matched `String` and `text` is definitely assigned. In `describe`, both `&&` expressions invoke methods on the pattern variable only after a true match.

### Warning about altering logic when combining conditions

Before:

~~~java
if (value instanceof String) {
    String text = (String) value;
    if (text.length() > 3) {
        use(text);
    }
}
~~~

After:

~~~java
if (value instanceof String text && text.length() > 3) {
    use(text);
}
~~~

These are two **code snippets**, assuming `value` and `use` exist. They can be equivalent if there are no hidden side effects and no `else` attached to the inner `if`. If the old code had an `else` handling short `String`s, collapsing into one `if` could drop that branch. **Refactoring must preserve the entire control flow, not just the true branch.**

## 8. The Left-Hand Expression Is Evaluated Only Once

A common bug in manual-cast code happens when a programmer **calls a method again** instead of casting the already-checked value.

**Risk in legacy code:**

~~~java
if (nextValue() instanceof String) {
    String text = (String) nextValue();
    // nextValue() is called a second time!
}
~~~

This is an **intentionally buggy illustrative snippet**. If `nextValue()` reads a queue, increments a counter, fetches another item, or state changes, the second call may return **a different type**, causing `ClassCastException` or wrong data.

**Safe approach with a pattern** (or storing a local snapshot before checking):

~~~java
if (nextValue() instanceof String text) {
    // text is assigned the exact result of the tested invocation.
    System.out.println(text);
}
~~~

### Standalone Example 4 — Verifying Single Evaluation

Create **`SingleEvaluationDemo.java`**:

~~~java
public class SingleEvaluationDemo {
    private static int reads;

    static Object nextValue() {
        reads++;
        return reads == 1 ? "first" : Integer.valueOf(99);
    }

    public static void main(String[] args) {
        if (nextValue() instanceof String text) {
            System.out.println("matched=" + text);
        }
        System.out.println("reads=" + reads);
    }
}
~~~

Run:

~~~bash
javac --release 17 SingleEvaluationDemo.java
java SingleEvaluationDemo
~~~

**Exact stdout:**

~~~text
matched=first
reads=1
~~~

Pattern matching does not "re-evaluate" the expression to cast it. In legacy code, a meaning-preserving solution could also be:

~~~java
Object snapshot = nextValue();
if (snapshot instanceof String) {
    String text = (String) snapshot;
}
~~~

This is a **code snippet**. When refactoring an expression with side effects, ensure the intended behavior is **single read**; do not accidentally introduce another call elsewhere while moving code around.

### Pattern variables do not make objects immutable

`String text` is a `String` reference, whereas with patterns like `List<?> items` or a custom mutable type, you can still mutate the object's internal state through its methods. A pattern variable **does not clone the object**, nor does it provide a deep-copy snapshot or thread safety.

## 9. Generic Collections and Type Erasure

**Invalid:**

~~~java
Object value = java.util.List.of("a", "b");
if (value instanceof java.util.List<String> texts) {
    // Error: List<String> is not reifiable.
}
~~~

This is **code that intentionally fails to compile**. Java generics use **type erasure**; at runtime there is insufficient information to verify every element has type parameter `String` via `instanceof List<String>`.

**Valid:**

~~~java
if (value instanceof java.util.List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text);
        }
    }
}
~~~

This is a **valid code snippet**, with `value` of type `Object`. `List<?>` tests the **raw container runtime type** with a reifiable wildcard; afterward, each element must be checked before using it as a `String`.

### Standalone Example 5 — Iterating a Mixed-Type List

Create **`GenericItemsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class GenericItemsDemo {
    static String stringsIn(Object value) {
        if (!(value instanceof List<?> items)) {
            return "not-list";
        }

        List<String> strings = new ArrayList<>();
        for (Object element : items) {
            if (element instanceof String text) {
                strings.add(text);
            }
        }
        return strings.toString();
    }

    public static void main(String[] args) {
        System.out.println(stringsIn(List.of("A", 7, "B")));
        System.out.println(stringsIn(List.of()));
        System.out.println(stringsIn(null));
    }
}
~~~

Run:

~~~bash
javac --release 17 GenericItemsDemo.java
java GenericItemsDemo
~~~

**Exact stdout:**

~~~text
[A, B]
[]
not-list
~~~

A `List<?>` may contain `Integer`, `null`, `String`, or other objects depending on the implementation; for instance, `List.of(...)` rejects `null`, yet `stringsIn` must still treat external collections as potentially heterogeneous. `instanceof String text` automatically skips `null` elements because the test evaluates to `false`.

**Note:** `List<?>` only verifies the runtime instance implements `List`. If business rules require a list containing only `String`s, **validate all elements** or enforce a type-safe data contract at the boundary rather than merely filtering `String` elements as in the demo.

## 10. Refactoring `equals(Object)` Concisely and Safely

`equals(Object)` is a classic use case because the parameter has type `Object`, and we routinely check its type before comparing fields.

**Before:**

~~~java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Token)) {
        return false;
    }
    Token token = (Token) other;
    return java.util.Objects.equals(value, token.value);
}
~~~

**After:**

~~~java
@Override
public boolean equals(Object other) {
    return this == other
            || (other instanceof Token token
                && java.util.Objects.equals(value, token.value));
}
~~~

These are two method snippets with identical contracts when placed inside a `Token` class having a `String` field `value`. `this == other` handles identity equality; otherwise `instanceof Token token` checks and binds the `Token` variable. `other == null` evaluates to `false` without throwing an exception.

### Standalone Example 6 — `equals` and `hashCode`

Create **`TokenEqualsDemo.java`**:

~~~java
import java.util.Objects;

public class TokenEqualsDemo {
    static final class Token {
        private final String value;

        Token(String value) {
            this.value = value;
        }

        @Override
        public boolean equals(Object other) {
            return this == other
                    || (other instanceof Token token
                    && Objects.equals(value, token.value));
        }

        @Override
        public int hashCode() {
            return Objects.hashCode(value);
        }
    }

    public static void main(String[] args) {
        Token first = new Token("A");
        Token same = new Token("A");
        Token different = new Token("B");

        System.out.println("equal=" + first.equals(same));
        System.out.println("different=" + first.equals(different));
        System.out.println("null=" + first.equals(null));
        System.out.println("self=" + first.equals(first));
        System.out.println("hashEqual="
                + (first.hashCode() == same.hashCode()));
    }
}
~~~

Run:

~~~bash
javac --release 17 TokenEqualsDemo.java
java TokenEqualsDemo
~~~

**Exact stdout:**

~~~text
equal=true
different=false
null=false
self=true
hashEqual=true
~~~

**Important:** refactoring `equals` must not alter equality semantics between classes. With inheritance, `getClass() == other.getClass()` and `instanceof` have different semantics; replacing `getClass` with `instanceof` can break symmetry/transitivity of `equals`. The demo uses **`final class Token`**, so complex subtype risks do not arise. If the original code requires exact runtime class matching, do not casually change that behavior.

When overriding `equals`, you must still obey the `hashCode` contract: equal objects must have equal hash codes. Pattern matching does not generate `hashCode`. If an entity has multiple fields, ensure null-safe equality and matching hashing.

## 11. Type Checking in a Modern Hierarchy

In a well-defined data model, pattern variables let you handle type-specific branches without manual casts. They can be combined with **record** (standard since Java 16) and **sealed interface** (standard since Java 17), both stable features at this lesson's target.

### Standalone Example 7 — Dispatching Events with Type Patterns

Create **`EventRouterDemo.java`**:

~~~java
public class EventRouterDemo {
    sealed interface Event permits TextEvent, CountEvent { }

    record TextEvent(String text) implements Event { }

    record CountEvent(int count) implements Event { }

    static String route(Event event) {
        if (event instanceof TextEvent textEvent) {
            return "text:" + textEvent.text();
        }
        if (event instanceof CountEvent countEvent) {
            return "count:" + countEvent.count();
        }
        return "none";
    }

    public static void main(String[] args) {
        System.out.println(route(new TextEvent("hello")));
        System.out.println(route(new CountEvent(4)));
        System.out.println(route(null));
    }
}
~~~

Run:

~~~bash
javac --release 17 EventRouterDemo.java
java EventRouterDemo
~~~

**Exact stdout:**

~~~text
text:hello
count:4
none
~~~

Even though `TextEvent` and `CountEvent` are **records**, the patterns above are still only **type patterns** (`instanceof TextEvent textEvent`), **not record deconstruction patterns** like `instanceof TextEvent(String text)` standardized in Java 21.

**Limitation:** a sealed hierarchy has a fixed set of subtypes, yet the `if` chain in this example **is not checked by the compiler for exhaustiveness in the same way certain pattern switch expressions are**. The `return "none"` branch still handles `null` or unmatched cases. For large dispatch logic, consider **polymorphism** or Java 21+ pattern switches in a separate design step; do not mix them into a cast-removal refactor.

## 12. Pattern Variables Are No Longer Implicitly `final` — But Should You Reassign Them?

In early previews, pattern variables had stricter limits. When **Java 16** standardized JEP 394, it removed the rule that **"pattern variables are always implicitly final"**. Thus, in Java 17, the example:

~~~java
if (value instanceof String text) {
    text = text.strip();
    System.out.println(text);
}
~~~

is a compilable snippet (assuming `value` has an appropriate reference type). However, when reviewing a refactor, reassigning a pattern variable can blur the line between **the tested value** and **the transformed value**. It is usually cleaner to keep:

~~~java
if (value instanceof String text) {
    String normalized = text.strip();
    System.out.println(normalized);
}
~~~

If a pattern variable is captured by a lambda, Java's **effectively final** rule still applies just as with local variables. A reassigned pattern variable is no longer effectively final; do not rely on outdated descriptions claiming "pattern variables are always final" or claim Java 16 allows mutating them freely inside lambdas.

### How should pattern variables be named?

- Good: `input instanceof Customer customer`, `node instanceof BlockTree block`, `payload instanceof String text`.
- Reconsider: `input instanceof Customer c` in a multi-branch method, as `c` is unclear.
- Avoid names that clash with variables already in scope; the compiler also enforces shadowing and flow-scoping rules.
- Mutually exclusive `if/else if` branches may reuse a pattern variable name when scopes do not overlap, though domain-meaningful names usually improve readability.

## 13. Compile-Time Restrictions to Recognize

### 13.1. Expression whose static type is already a subtype of the pattern type

JEP 394 introduced a compile-time error for pointless type pattern tests where the static type `S` of the expression is already a subtype of the pattern type `T`.

**Invalid in Java 17:**

~~~java
String alreadyString = "hello";
if (alreadyString instanceof String text) {
    System.out.println(text);
}
~~~

This is an **intentionally non-compilable snippet** because testing `String` → `String` with a pattern provides no new type information. If you already have a `String` variable, use it directly:

~~~java
String text = "hello";
System.out.println(text);
~~~

If the input genuinely has a broader type like `Object` or a parent interface, a pattern test makes sense:

~~~java
Object candidate = "hello";
if (candidate instanceof String text) {
    System.out.println(text);
}
~~~

**Do not "fix" the error by casting up to `Object` just to force the compiler to accept a pattern** if the problem needs no type check: that adds dead code and hides a design flaw.

### 13.2. Erased generic type parameters

**Invalid:**

~~~java
Object candidate = java.util.List.of("x");
if (candidate instanceof java.util.List<String> items) {
    // Type parameter String cannot be verified at runtime.
}
~~~

Use `List<?>` and validate each element, or enforce types at the boundary before widening to `Object`.

### 13.3. Using a pattern variable in a branch where it might not have matched

**Invalid:**

~~~java
if (value instanceof String text || text.isEmpty()) {
    // text may not exist on the right-hand side.
}
~~~

**Invalid:**

~~~java
if (value instanceof String text) {
    use(text);
}
use(text); // Not guaranteed that the pattern matched.
~~~

These are **intentionally non-compilable snippets**. Place usages only where the compiler proves `instanceof` succeeded, or use a guard clause that terminates on mismatch.

### 13.4. No `instanceof int n` pattern in Java 17 target

Standard `instanceof` type patterns in Java 17 require reference types. For instance, `Object value = 5` actually holds a boxed `Integer`; check `value instanceof Integer n`. Do not substitute primitive pattern syntax from later JDK proposals/previews; this lesson uses only finalized, stable features.

### 13.5. `instanceof` does not resolve subtype dominance in chains

If input has type `Object`, both `Integer` and `Number` match when the object is actually an `Integer`. Hence:

~~~java
if (value instanceof Number number) {
    // Integer also enters here.
} else if (value instanceof Integer integer) {
    // This branch never executes for Integer.
}
~~~

This is a snippet that can cause a **logical dead branch**. Order conditions from **more specific types** to **more general types** when that matches domain intent, or replace with polymorphism if there are many subtypes.

Do not change branch order inside a "cast-removal-only" refactor if reordering changes results; isolate branch-order optimizations into a separate change with dedicated tests.

## 14. Refactoring Must Preserve Exceptions, Side Effects, and Evaluation Count

A typical safe transformation:

~~~java
Object snapshot = source.read();
if (snapshot instanceof Customer) {
    Customer customer = (Customer) snapshot;
    process(customer);
}
~~~

becomes:

~~~java
Object snapshot = source.read();
if (snapshot instanceof Customer customer) {
    process(customer);
}
~~~

Both snippets assume `source`, `Customer`, and `process` are defined. Both evaluate `source.read()` **once**. However, if you merge and move calls or logging, you may accidentally alter flow.

Do not blindly transform:

~~~java
if (source.read() instanceof Customer) {
    Customer customer = (Customer) source.read();
    process(customer);
}
~~~

into pattern matching and claim behavior is identical **in all cases**: the old code evaluated `source.read()` **twice**, whereas the new version evaluates it once. That is usually a **desirable bug fix**, but it must be documented as a behavior change and tested with side-effecting data sources.

### Factors to compare before/after

| Condition | Risk if changed without verification |
| --- | --- |
| `null` input | Fallback branch or exception behavior changes. |
| Repeatedly called expression | Number of side-effect executions differs. |
| Order among `String`, `CharSequence`, `Object` | Selected branch changes when types overlap. |
| Independent `if` vs. `else if` | An object may/may not be handled by multiple branches. |
| Combining `&&`/`||` | Short-circuiting and scope change. |
| Mutable variables or concurrent access | Snapshot and value at check time differ. |
| Early `return`/`throw` | Control flow paths and observed errors differ. |
| Check and cast on different expressions | Easy to miss bugs or alter exception behavior. |
| Logging/metrics side effects | Log/counter increments may shift. |
| Domain validation | Type match **does not** prove value validity. |

A professional refactor starts with **characterization tests** first, applies mechanical edits, and re-tests; if intentionally fixing behavior, state so clearly in the change description.

## 15. When Should You Avoid Adding Too Many `instanceof` Checks?

Type patterns make existing code shorter and safer, but a 30-branch `instanceof` chain is not necessarily good architecture.

**Consider polymorphism if:**

- Classes sharing an interface provide the same operation, e.g., `Event.handle()`.
- Every new subtype forces edits in many places.
- Processing rules naturally belong to each object.
- Central type-dispatch can be avoided without bloating the interface.

**Consider Java 21+ pattern `switch` if:**

- All cases fit a clear taxonomy (sealed types, records).
- You need to match multiple data shapes with readable case structure and exhaustiveness where applicable.
- The application's minimum Java version is **genuinely >= 21**.
- The problem calls for features already standard in Java 21, not previews.

**Keep `instanceof` type patterns if:**

- Fixing a small method with a few type checks.
- Objects arrive from a generic `Object` or third-party API whose hierarchy you do not control.
- Performing boundary checks such as `equals(Object)` or parser/adapter logic.
- Raising the minimum JDK to 21 is outside project scope.

Do not rewrite everything into visitors or pattern switches merely because new syntax exists: **structural choices should follow domain complexity and contracts**.

## 16. Systematic Regression Testing

### Mandatory test cases when refactoring

| Group | Input | What to compare |
| --- | --- | --- |
| Null | `null` | No unexpected error; proper fallback. |
| Type match | `"Java"` with `String` | Enters right branch, value unchanged. |
| Type mismatch | `Integer.valueOf(1)` with `String` | No cast; proper fallback. |
| Empty/blank | `""`, `"   "` | Do not conflate type check with validation. |
| Generic list | `List.of("A", 1)` | Only `String` elements processed if contract specifies. |
| Empty list | `List.of()` | No error or assumption of a first element. |
| Subtype | `Integer` when a `Number` branch exists | Branch ordering unchanged. |
| Side-effect source | Getter/iterator yielding fresh values | Preserve evaluation count unless intentionally fixing a bug. |
| Exception | Unsupported type/domain error | Preserve error type and business message when required. |
| Equals | Same instance, equal instance, unequal instance, null | Symmetry/reflexivity/hash contract. |
| Concurrent mutation | Input can change between calls | Snapshot/synchronize properly if needed. |

### Self-checking without JUnit

In `PayloadRefactorDemo`, iterating over `Object[] samples` calls `before` and `after` and compares `oldResult.equals(newResult)`. If any sample prints `same=false`, that signals the **refactor cannot be considered behavior-preserving**. In a real CI test, replace printing with assertions that throw `AssertionError` on mismatch.

Example test helper snippet:

~~~java
static void assertSame(Object input) {
    String expected = before(input);
    String actual = after(input);
    if (!java.util.Objects.equals(expected, actual)) {
        throw new AssertionError(
                "Mismatch: expected=" + expected + ", actual=" + actual);
    }
}
~~~

This function is a **snippet** inside the same class containing `before`/`after`. Using `Objects.equals` safely handles cases where an implementation might return `null`; the main demo returns non-null `String`s.

### If the project uses JUnit 5

Testing with `org.junit.jupiter.api.Assertions.assertEquals` can look like:

~~~java
assertEquals(before(sample), after(sample));
~~~

This is a **test snippet** requiring the JUnit Jupiter dependency and separate imports. It is not a standalone program runnable with just `javac`/`java`; the lesson already provides standard-JDK demos that run immediately.

### How to verify compile-time restrictions?

The **intentionally invalid** snippets in the compile-time restrictions section are not placed inside valid demo files. To inspect them, create separate files to observe the compiler errors; do not mistake those expected compiler errors for bugs in the lesson. The classes in the standalone runnable sections **contain no invalid snippets**.

## 17. Advanced Practice Exercises

### Exercise 1 — Replace a check + cast pair

Input:

~~~java
Object input = "abc";
if (input instanceof String) {
    String s = (String) input;
    System.out.println(s.length());
}
~~~

**Solution:**

~~~java
Object input = "abc";
if (input instanceof String s) {
    System.out.println(s.length());
}
~~~

Both print `3`. Pattern variable `s` exists only when matched.

### Exercise 2 — Guard clause

Write a method returning `-1` if input is not a `String`, otherwise returning its length. Use a negated pattern.

**Solution:**

~~~java
static int length(Object input) {
    if (!(input instanceof String s)) {
        return -1;
    }
    return s.length();
}
~~~

### Exercise 3 — Why does `||` below fail?

~~~java
if (input instanceof String s || s.length() > 3) {
    use(s);
}
~~~

**Solution:** The RHS is evaluated when the pattern on the LHS is **false**; variable `s` is unassigned. Fix with `&&` if the intent is "String and longer than 3", or use a negated guard/different logic if policy differs.

### Exercise 4 — Valid `||` scenario

~~~java
if (!(input instanceof String s) || s.isBlank()) {
    return "invalid";
}
return s.strip();
~~~

**Solution:** The RHS runs only when the negation `!(input instanceof String s)` is false, meaning the pattern match succeeded. After the `return` branch, the continuing path is also guaranteed to have matched.

### Exercise 5 — Null

Given `Object input = null;`, what happens with `input instanceof String s`?

**Solution:** `false`, without throwing `NullPointerException` and without assigning `s`. Handle null/unsupported cases per domain rules.

### Exercise 6 — Generic list

Why does `input instanceof List<String> values` fail to compile?

**Solution:** The generic parameter `String` cannot be verified at runtime due to erasure; use `List<?> values` and then validate elements if they must be guaranteed `String`s.

### Exercise 7 — Static type is already `String`

~~~java
String text = "hello";
if (text instanceof String s) {
    System.out.println(s);
}
~~~

**Solution:** Java 17 reports a compile-time error for a redundant type pattern because the operand's static type is already a subtype of the pattern type. Use `text` directly.

### Exercise 8 — A side-effecting getter

~~~java
if (nextValue() instanceof String) {
    String s = (String) nextValue();
}
~~~

**Solution:** Two calls can yield two different values; save a snapshot or use `if (nextValue() instanceof String s)` if the requirement is to check and process **the same single-call result**. Document if changing the call count alters behavior.

### Exercise 9 — `equals` and inheritance

Why shouldn't you blindly replace every `getClass() == other.getClass()` in `equals` with `instanceof`?

**Solution:** For inheritable classes, the two checks have different semantics; substituting `instanceof` can alter equality and violate symmetry/transitivity. Preserve the existing equality policy or redesign with tests.

### Exercise 10 — Choosing refactor vs. redesign

An adapter has 2 `instanceof` branches and redundant casts: pattern matching is appropriate. A class handling 40 subtypes, each with its own business operation: consider polymorphism or Java 21+ pattern switch if the target supports it, rather than merely replacing every cast with pattern variables.

## 18. Commands to Run All Standalone Examples

All seven programs use only APIs and syntax present in **Java 17**. Each `public class` must live in a file with the matching name and contain no intentionally invalid snippets.

~~~bash
javac --release 17 PayloadRefactorDemo.java
java PayloadRefactorDemo

javac --release 17 GuardScopeDemo.java
java GuardScopeDemo

javac --release 17 BooleanScopeDemo.java
java BooleanScopeDemo

javac --release 17 SingleEvaluationDemo.java
java SingleEvaluationDemo

javac --release 17 GenericItemsDemo.java
java GenericItemsDemo

javac --release 17 TokenEqualsDemo.java
java TokenEqualsDemo

javac --release 17 EventRouterDemo.java
java EventRouterDemo
~~~

A newer JDK can be used as long as the compiler supports `--release 17` and the environment provides standard Java SE APIs. `--enable-preview` is not needed. Any discrepancy in output from the tables in this lesson indicates you should check the inputs or modified source; the programs do not depend on timing, randomness, default locale, or network.

### Output checklist

| File | Expected output |
| --- | --- |
| `PayloadRefactorDemo` | 5 lines, all `same=true`. |
| `GuardScopeDemo` | `text:HI`, `blank`, `not-text`, `not-text`. |
| `BooleanScopeDemo` | Verifies negated `||` and `&&` with String/Integer. |
| `SingleEvaluationDemo` | `matched=first`, `reads=1`. |
| `GenericItemsDemo` | `[A, B]`, `[]`, `not-list`. |
| `TokenEqualsDemo` | Correct equality/hashing for a final class. |
| `EventRouterDemo` | `text:hello`, `count:4`, `none`. |

## 19. Code Review Checklist for a Refactoring Pull Request

- [ ] Do the old `instanceof` and cast check **the same target value**?
- [ ] Is the type pattern placed correctly inside the condition?
- [ ] Is the pattern variable name clear and free of scope conflicts?
- [ ] If combining conditions, is `&&` used with proper short-circuiting?
- [ ] If using `!(... instanceof ... ) || ...`, is the flow clearly understood?
- [ ] Are all uses of the pattern variable within scopes where the compiler guarantees a match?
- [ ] Is the check order preserved for overlapping types (subtypes/interfaces)?
- [ ] Are `null`, type mismatch, and blank/invalid domain values preserved?
- [ ] Were `if` statements not accidentally converted to `else if` or `return`s moved?
- [ ] Are side-effecting expressions evaluated only the intended number of times?
- [ ] Is `instanceof List<String>` avoided due to type erasure?
- [ ] Were no redundant pattern checks added when static types are already known?
- [ ] Are `instanceof` type patterns not confused with record patterns or Java 21+ switch patterns?
- [ ] If `equals` was modified, are the `hashCode` and inheritance contracts preserved?
- [ ] Was every demo/test compiled with `javac --release 17` without preview flags?
- [ ] Do before/after tests cover `null`, non-matching types, empty collections, and nested cases?
- [ ] If logic changed beyond removing casts, was it separated into its own commit/test and documented?
- [ ] Is there an architectural reason for keeping type-dispatch instead of polymorphism if there are many subtypes?

## 20. Current Official Documentation

1. [Oracle Java SE 25 — Pattern Matching with `instanceof`](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-instanceof.html): syntax, flow scoping, guard clauses, `&&`, and invalid `||` cases.
2. [Oracle Java SE 17 — Pattern Matching for `instanceof`](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): guide targeting JDK 17 without preview flags.
3. [OpenJDK JEP 394 — Pattern Matching for `instanceof`](https://openjdk.org/jeps/394): standard feature in Java 16, compile-time redundant pattern rules, and pattern variables no longer implicitly `final`.
4. [OpenJDK JEP 305 — Pattern Matching for `instanceof` (Preview)](https://openjdk.org/jeps/305): **historical context only** for Java 14; do not use preview as modern syntax.
5. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms Java 14/15 preview milestones and finalization in Java 16.
6. [JLS Java SE 25 — §6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3): flow scoping/definitely matched, `&&`, `||`, negation, and guard clauses.
7. [JLS Java SE 25 — §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): type comparison vs. pattern matching, behavior with null, and compile-time applicability.
8. [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440) and [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): Java 21 features **distinct** from `instanceof` type patterns, consulted only when redesigning.
9. [Oracle JDK 17 — `List`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html) and [`Objects`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): standard APIs used in the collection and equality examples.

**Takeaway:** refactoring `instanceof` eliminates **redundant checked casts** while letting the compiler restrict variable scope strictly to where the match succeeded. The feature has been standard since Java 16; on Java 17+ no preview flags are needed. Success in this exercise is measured not by fewer lines of code, but by **preserving results, handling `null`/type mismatches, keeping short-circuiting and evaluation counts intact**, and backing the refactor with tests proving consistent before/after behavior.