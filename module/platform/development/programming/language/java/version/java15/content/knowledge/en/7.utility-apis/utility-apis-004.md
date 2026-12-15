# Custom CharSequence Implementations and Default Method Conflicts in Java 15+

## 1. Why Does This Topic Matter?

`CharSequence` (package `java.lang`) describes **a readable sequence of characters** through `length()`, `charAt(int)`, `subSequence(int, int)`, and `toString()`. APIs that read text can accept `CharSequence` instead of forcing arguments to be `String`. Familiar classes such as `String` and `StringBuilder` implement this interface.

**Change introduced in Java 15:** `CharSequence` gained a **default method**:

~~~java
default boolean isEmpty() {
    return length() == 0;
}
~~~

This is an official method that remains present in current Java releases. A class implementing `CharSequence` can use `isEmpty()` **without writing the method itself**. However, if that class simultaneously implements another interface that also defines `default boolean isEmpty()` without an appropriate inheritance relationship, Java cannot automatically pick one of the two methods. In that case, the developer must resolve the conflict explicitly.

This lesson focuses on writing a contract-compliant `CharSequence` implementation, how Java resolves default methods, conflict scenarios when upgrading to Java 15+, and fixes verified on Java 17.

## 2. Minimum Contract of CharSequence

To create a class `TextSlice implements CharSequence`, you must implement the abstract members:

| Member | Meaning and contract |
| --- | --- |
| `int length()` | Number of **UTF-16 code units** (`char`) in the sequence, not necessarily the number of Unicode code points. |
| `char charAt(int index)` | Returns the `char` at the 0-based index; indices outside `[0, length())` must be rejected. |
| `CharSequence subSequence(int start, int end)` | Returns the character sequence from `start` **inclusive** to `end` **exclusive**. Condition: `0 <= start <= end <= length()`. |
| `String toString()` | Returns a `String` containing the exact characters in the same order as the current sequence. |

Since Java 15, the available **default** methods include:

- `isEmpty()` — defaults to returning `length() == 0`.
- `chars()` — returns an `IntStream` of individual UTF-16 `char` values (the element count normally equals `length()`).
- `codePoints()` — returns an `IntStream` of Unicode code points; valid surrogate pairs are combined into a single code point.

`chars()` and `codePoints()` existed prior to Java 15 and remain supported. The new addition tied to Java 15 is **`isEmpty()` on the `CharSequence` interface**, allowing `someCharSequence.isEmpty()` to be called through the interface type.

### isEmpty Differs from isBlank

`isEmpty()` only checks whether length equals 0; it **does not check for whitespace-only sequences**:

~~~java
CharSequence spaces = "   ";
System.out.println(spaces.isEmpty()); // false
System.out.println("   ".isBlank());  // true
~~~

`isBlank()` in the second line is a method on `String`. If a variable has type `CharSequence`, `isBlank()` is not automatically available. Only use `toString().isBlank()` when it aligns with the characteristics of the object and the goals of the program.

## 3. Custom Implementation Example and Proactively Resolving Conflicts

Suppose another library has an interface `OtherEmpty` that also defines `default boolean isEmpty()`. To make the conflict clear, the example makes that method return `false`. That is an illustrative value, not a rule for every other interface.

A class that wants to implement **both `CharSequence` and `OtherEmpty`** must override `isEmpty()` to state explicitly which behavior is used. Here we choose the `CharSequence` contract.

~~~java
import java.util.Objects;

public class CharSequenceConflictDemo {
    interface OtherEmpty {
        default boolean isEmpty() {
            return false;
        }
    }

    static final class TextSlice implements CharSequence, OtherEmpty {
        private final String value;

        TextSlice(String value) {
            this.value = Objects.requireNonNull(value);
        }

        @Override
        public int length() {
            return value.length();
        }

        @Override
        public char charAt(int index) {
            return value.charAt(index);
        }

        @Override
        public CharSequence subSequence(int start, int end) {
            return new TextSlice(value.substring(start, end));
        }

        @Override
        public String toString() {
            return value;
        }

        @Override
        public boolean isEmpty() {
            return CharSequence.super.isEmpty();
        }
    }

    public static void main(String[] args) {
        TextSlice empty = new TextSlice("");
        TextSlice letters = new TextSlice("abc");
        String emoji = new String(Character.toChars(0x1F642));
        TextSlice unicode = new TextSlice("A" + emoji);

        System.out.println("empty=" + empty.isEmpty());
        System.out.println("letters=" + letters.isEmpty());
        System.out.println("sub=" + letters.subSequence(1, 3));
        System.out.println("charAt=" + letters.charAt(0));
        System.out.println("utf16=" + unicode.length());
        System.out.println("chars=" + unicode.chars().count());
        System.out.println("codePoints=" + unicode.codePoints().count());
        System.out.println("equals=" + "abc".equals(letters));
        System.out.println("contentEquals=" + "abc".contentEquals(letters));
        System.out.println("otherDefault=" + new OtherEmpty() {}.isEmpty());
    }
}
~~~

The filename must be **`CharSequenceConflictDemo.java`** because the `public` class has the same name. Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 CharSequenceConflictDemo.java
java CharSequenceConflictDemo
~~~

**Exact stdout output** (compiled and run successfully at Java 17 language level):

~~~text
empty=true
letters=false
sub=bc
charAt=a
utf16=3
chars=3
codePoints=2
equals=false
contentEquals=true
otherDefault=false
~~~

Key takeaways:

- `TextSlice("")` returns `true` because the selected method is `CharSequence.super.isEmpty()` and `length()` equals 0.
- `TextSlice("abc")` returns `false`. `subSequence(1, 3)` extracts `"bc"` and `charAt(0)` extracts `'a'`.
- A sequence containing `'A'` plus a non-BMP Unicode code point has `length() == 3` (one `char` for A and two `char` units for the surrogate pair), whereas `codePoints().count() == 2`.
- `"abc".equals(letters)` returns `false` because `String.equals` does not evaluate a custom object as an equivalent `String`. `"abc".contentEquals(letters)` returns `true` because it compares character content.
- `OtherEmpty` on its own returns `false`; when combined with `CharSequence` in `TextSlice`, **the class's override method** determines the result.

The implementation relies on an immutable `String`, guards against `null` arguments via `Objects.requireNonNull`, and delegates bounds checking to `String.charAt` / `String.substring`. This is a simple pattern for keeping the `CharSequence` contract consistent.

## 4. Why Do Default Method Conflicts Happen?

Consider the following **intentionally non-compilable example**. It is solely for observing the cause; do not place it inside the runnable program file from Section 3:

~~~java
interface OtherEmpty {
    default boolean isEmpty() {
        return false;
    }
}

interface Conflicted extends CharSequence, OtherEmpty {
}
~~~

Since Java 15, both `CharSequence` and `OtherEmpty` have a **default method with the same signature `boolean isEmpty()`**. Neither interface **inherits from the other**, so neither method is obviously more specific. According to the Java Language Specification, an interface inheriting two default methods with override-equivalent signatures like this is a **compile-time error**.

With `javac --release 17`, the main diagnostic message reads roughly:

~~~text
interface Conflicted inherits unrelated defaults for isEmpty() from types CharSequence and OtherEmpty
~~~

Line/file names and caret positions in the message depend on code layout; the core error is **unrelated defaults for isEmpty()**. This is a compile-time rule, not a case where Java randomly chooses a default at runtime.

Similarly, a **class** declaring `implements CharSequence, OtherEmpty` without providing conflict resolution cannot become a valid concrete class merely by implementing `length()`, `charAt()`, `subSequence()`, and `toString()`.

### Impact Scope When Moving to Java 15+

Before Java 15, `CharSequence` did not declare `isEmpty()`. A system with another interface providing a default `isEmpty()` would not encounter this conflict. When **recompiling source code** against Java 15 or newer, the exact same inheritance declaration can become conflicted because the standard interface now includes a new default method.

Not every class that `implements CharSequence` breaks upon upgrading. Problems arise only in inheritance hierarchies where methods share the same signature and cannot be resolved by Java's rules. A class that already has an appropriate and clearly selected `public boolean isEmpty()` avoids the conflict.

## 5. Three Proper Ways to Resolve the Conflict

### 5.1. Override `isEmpty` in the Implementing Class

In `TextSlice implements CharSequence, OtherEmpty`, explicitly choose one of two approaches:

~~~java
@Override
public boolean isEmpty() {
    return CharSequence.super.isEmpty();
}
~~~

Or:

~~~java
@Override
public boolean isEmpty() {
    return length() == 0;
}
~~~

Both approaches express the same meaning under the current `CharSequence` contract. With `CharSequence.super.isEmpty()`, `CharSequence` must be an **appropriate direct superinterface** at the call site; if the inheritance structure does not allow that form, `return length() == 0` is simple and explicit. Do not use `OtherEmpty.super.isEmpty()` unless business requirements genuinely demand that interface's behavior.

Do not write `return isEmpty();` inside the override itself: it infinitely calls itself, causing a `StackOverflowError` at runtime.

### 5.2. Resolve Directly at a Subinterface

If an interface needs to combine both sources of behavior, it can redefine `isEmpty()` to resolve the conflict for all implementing classes:

~~~java
interface OtherEmpty {
    default boolean isEmpty() {
        return false;
    }
}

interface ResolvedSequence extends CharSequence, OtherEmpty {
    @Override
    default boolean isEmpty() {
        return CharSequence.super.isEmpty();
    }
}
~~~

This example is an **interface declaration**, not a standalone program with `main`. Concrete classes `implements ResolvedSequence` must still implement the four abstract methods of `CharSequence`. The default `isEmpty()` implementation is already resolved at `ResolvedSequence`.

### 5.3. Rename the Method When Meanings Differ

If `OtherEmpty.isEmpty()` checks **the state of a cache or a collection of items**, while `CharSequence.isEmpty()` checks **text length**, the name collision obscures two distinct concepts. Rename the domain method to a richer name, such as `isCacheEmpty()` or `hasElements()`, if you have control over that API. Then there is no signature conflict and readers do not have to guess what "empty" refers to.

Do not alter `CharSequence.isEmpty()`'s contract to return something contrary to `length() == 0` just to get past a compilation error. The compiler may accept the override, but callers using the object as a `CharSequence` will receive inconsistent results.

## 6. Method Resolution Rules: Not Every Case Conflicts

Java applies inheritance and overriding rules rather than merely counting same-named methods.

| Scenario | How Java determines the method |
| --- | --- |
| Implements only `CharSequence`, no `isEmpty()` override | Uses default `CharSequence.isEmpty()`. |
| Class itself declares `public boolean isEmpty()` | The **class's** method takes precedence; must maintain a proper contract. |
| A superclass has a valid instance method `public boolean isEmpty()` | Concrete class method takes precedence over interface defaults. |
| A subinterface overrides the default `isEmpty()` from `CharSequence` | The **more specific** interface's method may be selected by inheritance hierarchy. |
| Two unrelated interfaces provide default `isEmpty()` with the same signature | Must declare an explicit override to resolve; otherwise, compile-time error. |

Two practical rules of thumb when reading inheritance hierarchies:

1. **Class wins:** a concrete instance method on a class takes precedence over an interface default method.
2. **More specific interface wins:** if one default method overrides another default along an inheritance chain, the more specific method takes precedence.

These rules do **not** allow an arbitrary interface to "win" just by appearing earlier in the `implements` list. Reordering `implements OtherEmpty, CharSequence` does not fix two independent default methods with the same signature.

When two independent interfaces share a method signature, write an explicit override to state the choice clearly; this is also the right place to verify the business contract and avoid silent behavioral changes.

## 7. Pitfalls When Implementing a Custom CharSequence

### 7.1. `length` and `charAt` Work on UTF-16 Code Units

`CharSequence` does not guarantee that every character a user sees corresponds to a single `char`. Non-BMP characters can occupy two code units; Unicode character clusters can be even more complex. Therefore:

- `length()` counts UTF-16 units.
- `charAt()` returns individual `char` values, which may be half of a surrogate pair.
- `chars()` iterates over code units.
- `codePoints()` combines valid surrogate pairs and returns Unicode code points.

The Java example in Section 3 yields `utf16=3`, `chars=3`, `codePoints=2` for data containing `A` and code point `U+1F642`. Do not treat `length()` or `chars().count()` as a count of user-perceived characters.

### 7.2. `subSequence` Must Honor Indices and Content

For `subSequence(start, end)`, `start` is inclusive and `end` is exclusive. Valid input satisfies `0 <= start <= end <= length()`. The result must have length `end - start` and contain the exact corresponding characters.

In `TextSlice`, `value.substring(start, end)` handles this check, and `new TextSlice(...)` wraps it in the custom type. A class backed by a buffer or custom offset indices must guarantee equivalent behavior.

### 7.3. `toString`, `equals`, and Content Comparison

The `toString()` contract requires returning a `String` representation containing the exact character sequence; do not fall back to `Object.toString()`'s class-name-and-hash format if it does not carry the text content.

However, `CharSequence` **does not mandate a shared content-based `equals()/hashCode()`** across all implementations. For instance, `"abc".equals(new TextSlice("abc"))` is `false`, whereas `"abc".contentEquals(new TextSlice("abc"))` is `true`. When comparing content with a string, use an API with the appropriate contract; if a custom class defines value equality, it must define `equals` and `hashCode` consistently.

### 7.4. Do Not Assume CharSequence Is Immutable

`CharSequence` does not require every implementation to be immutable or thread-safe. `String` is immutable, whereas buffer types such as `StringBuilder` can mutate. Therefore, a custom implementation must clearly decide whether to store a copy, hold a reference to a buffer, or compute over a view. Modifying underlying data while iterating with `chars()` / `codePoints()` can produce inconsistent results; do not assume those streams are snapshots of prior content.

## 8. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
| --- | --- | --- |
| `inherits unrelated defaults for isEmpty()` at compile time | Two defaults with the same signature from independent interfaces | Add an `isEmpty()` override on the class/subinterface, choosing behavior matching the contract. |
| `CharSequence.super.isEmpty()` fails to compile | Interface is not a valid direct superinterface, or call is in the wrong context | Check `implements/extends` relationships; alternatively return `length() == 0`. |
| `isEmpty()` returns `true` for a space-only string | Confusing empty with blank; possibly an override violating the contract | For `CharSequence`, empty is `length() == 0`; to check blankness, use an appropriate `String` API. |
| `subSequence(1, 3)` returns wrong characters | Using an inclusive end index instead of exclusive | Implement the `[start, end)` range and validate bounds. |
| `charAt()` splits an emoji character in two | A Unicode code point can take two `char` units | Use `codePoints()` when working with Unicode code points. |
| Calling `equals` between a `String` and a custom class returns `false` despite identical text | `equals` is not a general contract on `CharSequence` | Use `String.contentEquals(CharSequence)` when comparing content. |
| A new interface default method breaks compilation of old code | Name/signature collides with an existing default from another interface | Review combined interfaces, add explicit overrides, and compile on the target JDK. |
| Trying to reorder `implements` to resolve a conflict | Declaration order does not decide which default wins | Choose the method via an override; use `InterfaceName.super.method()` when valid. |

## 9. Comprehension Check Exercises

1. A `CharSequence` has `length() == 0`. Without an override, what does `isEmpty()` return? **`true`**.
2. If another interface defines `default boolean isEmpty()`, is `class X implements CharSequence, OtherEmpty` valid without conflict resolution? **No**, if both defaults are independent and share the same signature.
3. To preserve `CharSequence`'s emptiness behavior in a class directly implementing both interfaces, what do you write? **`@Override public boolean isEmpty() { return CharSequence.super.isEmpty(); }`** or `return length() == 0;`.
4. Do `"abc".equals(custom)` and `"abc".contentEquals(custom)` necessarily yield the same result? **No**. `contentEquals` compares characters; `equals` depends on the type's contract.
5. For a `CharSequence` containing one ASCII letter and one non-BMP code point, what is `length()` typically? **3 UTF-16 code units**; `codePoints().count()` equals **2**.

## 10. Current Standard Documentation

- [Java SE 26 — CharSequence API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html): `length`, `charAt`, `subSequence`, `toString`, and defaults `chars`, `codePoints`, `isEmpty` (`Since: 15`).
- [Java Language Specification — `9.4.1.3, Inheriting Methods with Override-Equivalent Signatures`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.4.1.3): cases where interfaces inherit methods with matching signatures.
- [Java Language Specification — `8.4.8, Inheritance, Overriding, and Hiding`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.4.8): class method precedence and overriding rules.
- [dev.java — Overriding and Hiding Methods](https://dev.java/learn/inheritance/overriding/): practical explanation of interface default methods and conflicts.

All content and examples here use **syntax, APIs, and inheritance rules still applicable in modern Java**, focusing on the Java 15 milestone when `CharSequence.isEmpty()` became an official default method.
