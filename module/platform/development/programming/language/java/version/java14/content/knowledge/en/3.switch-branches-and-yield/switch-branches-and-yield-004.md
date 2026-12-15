# Colon Labels in Switch Expressions (Java 14+)

In modern Java, `switch` can be a **statement** (`switch statement`) or an **expression** (`switch expression`). A `switch` expression computes and returns **a value** to assign to a variable, pass as an argument, or return from a method. Beyond the arrow syntax `case ... ->`, `switch` expressions still support **colon labels** (`case ...:`). With this form, statements execute in groups (`switch-labeled statement group`) and use **`yield`** to supply the result value.

The colon form was standardized alongside `switch expression` in **Java 14** and remains valid in newer Java versions. However, it supports **fall-through** (execution continuing into the next `case` label), so control flow must be read carefully. When branches are independent, the `->` form is usually clearer and less error-prone.

## 1. Structure of `case ...:` Labels in a Switch Expression

General pattern:

~~~java
String result = switch (value) {
    case 0:
        yield "ZERO";
    case 1:
    case 2:
        yield "SMALL";
    default:
        yield "OTHER";
};
~~~

This is an **illustrative code snippet** in a context that already has an `int value` variable. Key parts:

- `switch (value)`: evaluates the branch selector expression (`selector`) once to find a matching label.
- `case 0:`, `case 1:`, `case 2:`, `default:`: labels starting with `case` or `default` and ending with a colon `:`.
- Statements under the label: the body to execute when entering that group.
- `yield expression;`: evaluates `expression`, supplies the value to the **innermost enclosing `switch` expression**, and terminates that `switch` expression.
- `;` after `}`: terminates the assignment `String result = switch (...) {...};` according to variable declaration syntax.

With `value = 0`, the result is `"ZERO"`; with `1` or `2`, the result is `"SMALL"`; other numbers yield `"OTHER"`. Both `case 1:` and `case 2:` lead to the same `yield` statement. This is how branches are **grouped** by placing labels consecutively.

In switch blocks using colon labels, you can also group constants on a single label: `case 1, 2:`. Both `case 1: case 2:` and `case 1, 2:` share a single body, though the comma-separated form usually expresses the grouping intent more clearly.

## 2. `yield` Returns a Value, While Colons Control Fall-Through

The `yield` statement has the syntax:

~~~java
yield expression;
~~~

For a `switch` expression, when `yield expression;` executes, Java evaluates `expression` and uses the result as the value of the entire `switch` expression. Execution does not fall through to the next label after a `yield` completes successfully.

**Distinguishing three common constructs:**

| Syntax | Primary role |
|---|---|
| `yield x;` | Returns value `x` from a **switch expression** and exits the switch expression. |
| `break;` | Exits a **switch statement**. Do not use `break;` to return a value from a switch expression. |
| `return x;` | Returns a value from a **method** (or enclosing lambda). Does not replace `yield` inside a switch expression. |

You can use `throw` instead of `yield` on an exceptional branch: that branch throws an exception, so there is no normal result value.

**Note:** `yield` is not an API or library method; it is a Java language control-flow construct for switch expressions. Calling `yield(10)` as if it were a method to output a value is a misunderstanding.

## 3. Fall-Through: The Core Distinction of Colon Labels

With `case ...:` labels, once execution starts at a label, if it has not yet encountered an appropriate terminating/exit statement (such as `yield` or `throw`), control flow can **continue into the next label** without re-checking that next label's condition.

Consider the following snippet, placed where `int n` is in scope:

~~~java
String result = switch (n) {
    case 1:
        System.out.println("Entered case 1");
    case 2:
        yield "SMALL";
    default:
        yield "OTHER";
};
~~~

- If `n == 1`: prints `Entered case 1`, then **falls through** into the code under `case 2:` and executes `yield "SMALL"`. The switch result is `"SMALL"`.
- If `n == 2`: starts directly at `case 2:`, **does not print** `Entered case 1`, and the result is `"SMALL"`.
- If `n == 9`: enters `default:` and the result is `"OTHER"`.

This example shows how colons can lead to hard-to-spot behavior if you forget fall-through. If you do **not intentionally** perform extra work specific to `case 1`, group the branches more simply:

~~~java
String result = switch (n) {
    case 1, 2:
        yield "SMALL";
    default:
        yield "OTHER";
};
~~~

This is also an **illustrative code snippet**; both examples are placed inside a method with a variable `n`. When each branch should be completely independent, the `->` syntax is usually clearer.

### Why Can't `yield` Be Omitted at the End?

A `switch` expression must supply a value (or complete abruptly with an exception) on every reachable execution path. Fall-through **does not generate a value by itself**. If a path reaches the end of the switch block without an appropriate `yield` or `throw`, the compiler reports an error; there is no auto-generated default value.

## 4. Complete, Runnable Java 17+ Example

Create a file named **`ColonSwitchDemo.java`**:

~~~java
public class ColonSwitchDemo {

    static String classify(int number) {
        return switch (number) {
            case 0:
                yield "ZERO";
            case 1:
            case 2:
                yield "SMALL";
            case 3: {
                String label = "THREE";
                yield label;
            }
            default:
                throw new IllegalArgumentException("Unsupported: " + number);
        };
    }

    public static void main(String[] args) {
        int[] numbers = {0, 1, 2, 3};

        for (int number : numbers) {
            System.out.println(number + " -> " + classify(number));
        }
    }
}
~~~

Open a terminal in the folder containing the file and run with JDK 17 or newer:

~~~bash
javac --release 17 ColonSwitchDemo.java
java ColonSwitchDemo
~~~

**Exact standard output:**

~~~text
0 -> ZERO
1 -> SMALL
2 -> SMALL
3 -> THREE
~~~

Path-by-path explanation:

1. `0` matches `case 0:` and executes `yield "ZERO"`.
2. `1` matches `case 1:`; because this label has no statements, execution continues into `case 2:` and executes `yield "SMALL"`.
3. `2` matches `case 2:` directly, also producing `"SMALL"`.
4. `3` matches `case 3:`; the `{ ... }` block creates the local variable `label` and then executes `yield label`.
5. Values outside `0` to `3` enter `default:` and are rejected with `IllegalArgumentException`. The loop in `main` does not pass such values, so the program prints the exact four lines above.

`return switch (number) {...};` is a natural pattern: the **method** returns the value computed by the **switch expression**. Inside each branch, `yield` returns to the `switch` expression; then the outer `return` returns from the method.

Running `javac` produces `ColonSwitchDemo.class` in the current directory (the code declares no package). Running `java ColonSwitchDemo` uses the class name without the `.class` extension. No preview flag is needed because switch expressions have been a standard feature since Java 14.

## 5. Comparing Colon and Arrow Forms in Switch Expressions

The following two variants produce **the same result** when `n` is an `int`:

**Colon-label variant:**

~~~java
String category = switch (n) {
    case 0:
        yield "ZERO";
    case 1, 2:
        yield "SMALL";
    default:
        yield "OTHER";
};
~~~

**Arrow-label variant:**

~~~java
String category = switch (n) {
    case 0 -> "ZERO";
    case 1, 2 -> "SMALL";
    default -> "OTHER";
};
~~~

| Aspect | `case L:` | `case L ->` |
|---|---|---|
| Construct name | Labeled statement group (`statement group`) | Switch rule (`switch rule`) |
| Fall-through | **Can occur** if control has not hit `yield`/`throw` | **Never** transfers control to the next branch |
| How values are returned | Uses `yield expression;` | Can write an expression directly after `->`; if multiple statements are needed, use a block and `yield` |
| Grouping multiple labels | `case 1: case 2:` or `case 1, 2:` | `case 1, 2 -> ...;` |
| When to use | Reading/maintaining code with statement groups; intentional fall-through across labels | Independent branches; usually easier to read and avoids accidental fall-through |

If an arrow branch needs multiple statements, `yield` is **still useful**, inside a block:

~~~java
int length = switch (n) {
    case 0 -> 0;
    default -> {
        String text = Integer.toString(n);
        yield text.length();
    }
};
~~~

Do not mix `case L:` and `case L ->` inside **the same switch block**. Choose one label style consistently for the entire block.

The colon form is not a deprecated or removed feature; the primary difference is the **control-flow model**. In new code that does not require fall-through, prefer arrows because they make each branch boundary explicit.

## 6. Mandatory Rules for a Switch Expression

### 6.1. Must Cover All Possible Values

A switch expression must be **exhaustive**: every valid value of the selector must have an applicable branch. For `int` or `String` in typical examples, use `default` to cover unlisted values.

~~~java
int points = switch (level) {
    case 1:
        yield 10;
    case 2:
        yield 20;
    default:
        yield 0;
};
~~~

The snippet above assumes `int level` already exists. Omitting `default` while handling only `1` and `2` leaves the switch expression non-exhaustive over `int` and fails to compile.

**The `enum` case:** If **all constants** of the enum type are listed, the compiler determines the expression is exhaustive without `default`. When a new enum constant is added, recompile and review the branches handling that enum.

### 6.2. Every Path Must Produce a Result or Throw an Exception

In colon-labeled groups, every path reaching the end of the switch expression must have a `yield` or an appropriate abrupt completion such as `throw`; a branch may also fall through to the next label to reach the following group's `yield`. Execution must not flow off the end of the block without a result.

The following example is **invalid** because `default` can complete normally:

~~~java
// Intentionally invalid code; does not compile.
int result = switch (n) {
    case 1:
        yield 10;
    default:
        System.out.println("Other");
};
~~~

The fix is to replace the final print line with `yield 0;` or, if printing is still desired, add `yield 0;` after the print statement.

### 6.3. Result Value Types Must Be Compatible

Values from `yield` must be compatible with the switch expression's result type and its usage context. You cannot assign a switch expression to an `int` if a branch yields a string that does not convert to `int`:

~~~java
// Intentionally invalid code; does not compile.
int result = switch (n) {
    case 1:
        yield 10;
    default:
        yield "unknown";
};
~~~

If all branches share one intended value type, keep types consistent to prevent errors and reduce ambiguity.

### 6.4. `default` Does Not Automatically Handle `null`

In Java 14–17, a reference selector such as `String` or an enum receiving `null` normally throws `NullPointerException`, even when the switch has a `default`. Support for writing `case null` was added with pattern matching for switch in newer Java releases (standard since Java 21), which is **not Java 14/17 syntax**. If code must run on Java 17, check for `null` before the switch.

This is a **syntax-version** difference and does not invalidate colon labels or `yield`.

## 7. Variable Scope and Statement Groups After Colon Labels

Statements inside a `case ...:` switch block share the same lexical scope. Thus two labels do not automatically create separate scopes like `{ ... }` blocks. If multiple branches need local variables with the same name, use explicit blocks:

~~~java
String detail = switch (mode) {
    case 1: {
        String text = "READ";
        yield text;
    }
    case 2: {
        String text = "WRITE";
        yield text;
    }
    default:
        yield "UNKNOWN";
};
~~~

This is an illustrative snippet with `int mode`. The `{ ... }` braces restrict the scope of `text` so it is not redeclared in the same switch block. Even with a block, you still use `yield` to return a value from the switch expression. A `{ ... }` block **does not automatically produce a value** like an expression.

When there are many complex branches, extract business logic into clearly named methods and call them from the switch instead of putting too many statements and shared variables in one label group.

## 8. Common Mistakes and Fixes

| Error or pitfall | Why it happens | How to fix |
|---|---|---|
| Using `break;` to return a value from a switch expression | `break` does not supply a value to a switch expression | Use `yield value;` with colon labels |
| Forgetting `yield` on a path reaching the end of the block | A switch expression cannot complete normally without a value | Add an appropriate `yield` or `throw`; ensure every path is handled |
| Writing statements under `case 1:` without ending before `case 2:` | Can cause unintended fall-through | Group shared constants via `case 1, 2:`, add `yield` in the right place, or switch to `->` |
| Writing `case 1 -> 10;` alongside `case 2: yield 20;` | Cannot mix both label forms in one switch block | Use all `:` labels or all `->` labels |
| Missing `default` when switching on `int` without covering all values | Switch expression must be exhaustive | Add `default` for remaining values |
| One branch yields `String`, another yields `int` when `int` is expected | Does not satisfy expected result type | Ensure every `yield` value is compatible with the target type |
| Declaring two variables with the same name across branches in shared scope | `case ...:` labels do not create separate scopes automatically | Use `{ ... }` blocks per group or distinct variable names |
| Assuming `default` catches `null` on Java 17 | `default` does not handle a `null` selector automatically | Check `null` before the switch when supporting Java 17 |
| Using `yield` inside a regular switch statement | `yield` applies to switch expressions, not returning results from switch statements | Convert to a switch expression or use appropriate statement constructs |

### Specific Invalid Example with `break`

~~~java
// Intentionally invalid code; does not compile.
int result = switch (n) {
    case 1:
        break;
    default:
        yield 0;
};
~~~

There is no `break 10;` syntax to return a value from a switch expression in Java 14+; use `yield 10;`. In a regular switch statement, `break;` remains the valid tool to exit the switch statement.

## 9. When Should Colon Labels Be Used?

Choose `case L:` labels in a switch expression when:

- Reading or maintaining code that uses **statement groups** with multiple labels.
- Expressing clearly that multiple labels enter the same block of work and `yield`.
- Intentionally controlling fall-through, after verifying every path and making the intent clear through readable code organization.

Choose `case L ->` for independent branches, especially when each branch returns a simple value. For complex operations, you can still use `-> { ... yield ...; }` to keep branch boundaries clear while containing multiple statements.

Whichever style you choose, check: **the selector value**, **the selected label**, **the statements that actually execute**, **where execution ends with `yield`/`throw`**, and **the result type**.

## 10. Self-Check

**Question 1.** With `n = 1`, what does the following snippet produce?

~~~java
String label = switch (n) {
    case 1:
    case 2:
        yield "A";
    default:
        yield "B";
};
~~~

**Answer:** `"A"`. The `case 1:` label has no statements, so execution falls through to `yield "A";` under `case 2:`.

**Question 2.** Does this snippet need `yield`?

~~~java
String label = switch (n) {
    case 1 -> "A";
    default -> "B";
};
~~~

**Answer:** No. An arrow rule with an expression on the right-hand side uses that expression's value directly. `yield` is only needed for colon-labeled statement groups or `-> { ... }` blocks that must return a result.

**Question 3.** If `n = 1` in the fall-through example in section 3, does the statement printing `Entered case 1` execute?  
**Answer:** Yes. Execution starts at `case 1:`, prints one line, and then falls through to `yield "SMALL"` under `case 2:`.

**Question 4.** Can `break;` replace `yield "A";` to end a switch expression returning `String`?  
**Answer:** No. `break;` does not produce a value for a switch expression. Use `yield "A";` or the corresponding arrow-branch syntax.

**Question 5.** In `ColonSwitchDemo.java`, why can `case 3` use the variable `label` without affecting other branches?  
**Answer:** The body after `case 3:` is wrapped in a `{ ... }` block with its own scope; the local variable `label` exists only inside that block.

## References

- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): design and standardization of switch expressions in Java 14.
- [Oracle Java Language Updates — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): describes `case L:`, `yield`, fall-through, exhaustiveness, and arrow forms in modern Java.

**Remember:** With colon labels, `case` picks **where execution starts**, while `yield` determines **the value the switch expression returns**. Between those two points, control can flow across another label; understanding this is the key to writing and reading switch expressions accurately.