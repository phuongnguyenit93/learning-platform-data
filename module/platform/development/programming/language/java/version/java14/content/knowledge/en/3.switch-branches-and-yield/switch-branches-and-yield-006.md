# Variable Scope per `switch` Branch Block and `yield` (Java 14+)

## 1. Understanding "Variable Scope" in `switch` Branches

The **scope** of a local variable is the region of source code where the variable name can be validly used. For a variable declared inside a **block `{ ... }`**, scope typically begins at its declaration and ends at the closing `}` of that block.

In Java 14 and later, arrow-style `switch` branches can be written as:

```java
case A -> expression;
case B -> {
    // Statements of branch B.
}
case C -> throw new IllegalArgumentException();
```

This is a **syntax illustration**, not a standalone program. Key distinctions:

- **`case B -> { ... }` creates a separate statement block.** A local variable declared inside this block is valid only for the remainder of the block; once in another `case` or outside the `switch`, it is no longer accessible.
- **`case A -> expression;` has no branch block `{ ... }` for declaring intermediate variables.** If you need multiple variable declarations, conditionals, or logging, use the `case A -> { ... }` form.
- **`yield value;` returns the *value* of a branch for the entire `switch expression`.** It does not export the branch's local variable outside its declared scope.
- **`case X:` using colons does not automatically create a new scope per `case` label.** To isolate variables per branch in colon syntax, you must explicitly add `{ ... }`.

The `->` syntax works for both **switch statements** (performing actions) and **switch expressions** (producing values). Variable scope depends on **the block in which the variable is declared**, not on whether the `switch` produces a value.

## 2. Runnable Java 14+ Example: Same Variable Name Across Independent Branches

Create the file **`BranchScopeDemo.java`** with the complete code:

```java
public class BranchScopeDemo {
    enum Plan { BASIC, PRO, ENTERPRISE }

    // Switch expression: each branch has its own block and yields a value.
    static int calculateFee(Plan plan, int users) {
        if (users <= 0) {
            throw new IllegalArgumentException("users must be positive");
        }

        return switch (plan) {
            case BASIC -> {
                int unitPrice = 10;
                int subtotal = unitPrice * users;
                yield subtotal;
            }
            case PRO -> {
                int unitPrice = 18;
                int subtotal = unitPrice * users;
                int discount = users >= 5 ? 10 : 0;
                yield subtotal - discount;
            }
            case ENTERPRISE -> {
                int unitPrice = 25;
                int subtotal = unitPrice * users;
                int discount = users >= 10 ? 30 : 0;
                yield subtotal - discount;
            }
        };
    }

    // Switch statement: branches perform actions.
    static void showPlan(Plan plan) {
        switch (plan) {
            case BASIC -> {
                String label = "BASIC plan";
                System.out.println(label);
            }
            case PRO -> {
                String label = "PRO plan";
                System.out.println(label);
            }
            case ENTERPRISE -> {
                String label = "ENTERPRISE plan";
                System.out.println(label);
            }
        }
    }

    // Colon syntax: still supported; use {} to create separate scopes.
    static void showColonCase(int code) {
        switch (code) {
            case 1: {
                int value = 100;
                System.out.println("Colon 1: " + value);
                break;
            }
            case 2: {
                int value = 200;
                System.out.println("Colon 2: " + value);
                break;
            }
            default:
                System.out.println("Colon other");
        }
    }

    public static void main(String[] args) {
        System.out.println("BASIC: " + calculateFee(Plan.BASIC, 3));
        System.out.println("PRO: " + calculateFee(Plan.PRO, 5));
        System.out.println("ENTERPRISE: " + calculateFee(Plan.ENTERPRISE, 10));
        showPlan(Plan.PRO);
        showColonCase(2);
    }
}
```

Compile and run on JDK 14 or later (no preview features needed):

```bash
javac -encoding UTF-8 BranchScopeDemo.java
java BranchScopeDemo
```

Exact output:

```text
BASIC: 30
PRO: 80
ENTERPRISE: 220
PRO plan
Colon 2: 200
```

**Why are declarations with the same name valid?**

- In `calculateFee`, `unitPrice` and `subtotal` are declared sequentially inside three **different** `case ... -> { ... }` blocks. Each variable lives only from its declaration to the closing `}` of its respective branch. The three declarations do not conflict.
- `discount` exists only in the `PRO` and `ENTERPRISE` branches; `BASIC` cannot access `discount`.
- `yield subtotal;` or `yield subtotal - discount;` passes an **`int` value** out of the `switch expression`. After `yield`, the name `subtotal` still does not exist in other branches or in code after `switch`.
- In `showPlan`, the statement branches also declare `String label` in turn. They are valid because each declaration resides in its own block, even though the statement does not use `yield`.
- In `showColonCase`, `case 1: { ... }` and `case 2: { ... }` explicitly include curly braces, so both can use the name `value`. `break` exits the switch statement to prevent falling through to the next branch.

**Takeaway from the example:** to reuse local variable names across independent branches, use **one block per branch**. Sharing a name does not make the variables or values across branches refer to the same variable.

## 3. `yield` Outputs a Value, Not a Variable's Scope

Consider a snippet inside a method with a `plan` variable of type `Plan`:

```java
int fee = switch (plan) {
    case BASIC -> {
        int localFee = 10;
        yield localFee;
    }
    case PRO -> 18;
    case ENTERPRISE -> 25;
};

// Valid: fee was declared in the scope outside switch.
System.out.println(fee);

// Invalid if uncommented:
// System.out.println(localFee);
// error: cannot find symbol - localFee is inside the case BASIC block.
```

In the `BASIC` branch, `yield localFee;` reads the current **value** of `localFee` and completes the `switch expression` with that value. The variable `localFee` does not "follow" the value onto the next line. The outer variable receiving the result is **`fee`**, declared outside the `case` block.

The same holds for `yield` in blocks with side effects:

```java
// Placed inside a method taking int users and boolean member.
int price = switch (users) {
    case 1 -> {
        int base = 100;
        int finalPrice = base;
        if (member) {
            int discount = 20;
            finalPrice -= discount;
        }
        // 'discount' is already out of scope at the closing } of if.
        yield finalPrice;
    }
    default -> 80 * users;
};
```

Here there are **nested levels of scope**: the `case 1` block contains `base` and `finalPrice`; the inner `if (member)` block contains `discount`. After `if` ends, `discount` goes out of scope; `finalPrice` remains in scope within the branch block for `yield`. Once `switch` finishes, only the outer `price` variable holds the computed value.

### You Cannot Use `yield` in a Switch Statement to "Export a Variable"

`yield` is for **switch expressions**, where the whole construct must produce a value. For statements that only perform actions, run statements inside the block:

```java
// Placed inside a method with a plan variable of type Plan.
switch (plan) {
    case BASIC -> {
        String message = "Basic plan";
        System.out.println(message);
    }
    case PRO, ENTERPRISE -> System.out.println("Advanced plan");
}
```

`message` is scoped only to the `BASIC` branch. `println` performs a side effect; a statement has no value to `yield`.

## 4. Why Can `case:` Cause Variable Name Collisions?

This syntax is **still valid and supported in modern Java**:

```java
switch (code) {
    case 1:
        int amount = 100;
        System.out.println(amount);
        break;
    case 2:
        // Invalid if declared with the same name in the switch block:
        // int amount = 200;
        System.out.println("Case 2");
        break;
    default:
        System.out.println("Other");
}
```

Without `{ ... }` wrapping **each branch individually**, `case 1:` and `case 2:` do not create two separate local blocks. The `int amount` declaration in the first branch lives in the scope of the **shared switch block**, so redeclaring `int amount` in the same scope causes a compile error along the lines of "variable amount is already defined".

**Proper fix** if you still need `case:` syntax:

```java
switch (code) {
    case 1: {
        int amount = 100;
        System.out.println(amount);
        break;
    }
    case 2: {
        int amount = 200;
        System.out.println(amount);
        break;
    }
    default:
        System.out.println("Other");
}
```

Each pair of `{ }` braces creates a separate scope. **Note:** `{ }` **does not replace `break`** in `case:` syntax. Without `break` (or another appropriate control-transfer statement), execution can still *fall through* into the following statements. Meanwhile, `case ... ->` has no fall-through between branches.

Another difference: under **definite assignment** rules, the compiler must also prove a variable is assigned before being read. Declaring a variable under a `case:` label does not guarantee every path into `switch` executes that declaration and assignment. Do not rely on a `case` label "separating lines" to infer variable validity; use separate blocks and declare variables where actually needed.

## 5. Outer Variables, Inner Variables, and Shadowing Rules

### Variables Outside `switch` Can Be Read or Updated From Branches

The following snippet goes inside a method with `plan` of type `Plan`:

```java
int fee;
switch (plan) {
    case BASIC -> fee = 10;
    case PRO -> fee = 18;
    case ENTERPRISE -> fee = 25;
    default -> throw new IllegalStateException("Invalid plan");
}
System.out.println(fee);
```

`fee` is declared in the **scope outside switch**, so branches can assign to it and subsequent lines can read it. Here `default` makes the assignment paths clear to the compiler if the set of cases changes later. To **compute a single value**, the more concise expression form is usually:

```java
int fee = switch (plan) {
    case BASIC -> 10;
    case PRO -> 18;
    case ENTERPRISE -> 25;
};
```

Both are modern, valid options. They differ in code structure: the statement performs assignments on an outer variable; the expression directly produces the result to initialize the variable.

### You Cannot Redeclare an Outer Local Variable Still in Scope

The following snippet is an **invalid example that does not compile**:

```java
int fee = 5;
switch (plan) {
    case BASIC -> {
        int fee = 10; // Error: local variable fee is already defined.
        System.out.println(fee);
    }
    default -> System.out.println("Other");
}
```

Even inside a nested block, Java forbids declaring a local variable with the same name as an enclosing local variable still in scope. **Reusing names across separate non-nested branch blocks** (such as `subtotal` in the three branches of the main example) is valid; **redeclaring an outer local variable** is not.

If you need both values, use distinct names, such as `baseFee` outside and `branchFee` inside the branch.

### Grouping Multiple Labels on One Branch Shares One Scope

```java
int multiplier = switch (plan) {
    case BASIC -> 1;
    case PRO, ENTERPRISE -> {
        int factor = 2;
        yield factor;
    }
};
```

`PRO` and `ENTERPRISE` enter **one** `{ ... }` block, so `factor` is a local variable of that block when the branch runs. It cannot be accessed from the `BASIC` branch or from outside the `switch`.

## 6. Common Mistakes When Determining Scope

| Misconception / error | Reality | How to avoid |
| --- | --- | --- |
| "Every `case:` label creates a new scope" | Labels do not create blocks; variables in a switch block can collide | Use `case X: { ... break; }` or `case X -> { ... }` |
| "`yield local;` exports the `local` variable outside" | `yield` only supplies the **value** as the switch expression result | Capture the result in an outer variable: `var result = switch (...) { ... };` |
| "With `->`, you can declare variables freely right after the arrow" | The right-hand side of `->` is an expression, block, or `throw` depending on context; `int x = ...;` is not a valid expression | Open a block `-> { int x = ...; yield x; }` if the switch expression needs multiple steps |
| "Closing `}` in a colon branch stops fall-through" | A block only isolates scope; it does not terminate a switch statement | Include `break` when using `case:` without wanting fall-through |
| "A variable declared inside `if` is still usable at the end of the `case` block" | The variable exists only inside that `if` block | Declare it before `if` if needed afterward |
| "Different branches cannot use the same variable name" | Allowed when declared in **separate non-nested blocks** | Use one block per branch and give variables purposeful names |
| "A branch block may shadow a method's local variable" | Java forbids redeclaring a local variable already in scope in an enclosing block | Choose a different name for the branch variable |
| "A switch expression can have a block that ends without producing a value" | A branch must produce a value via expression/`yield`, or end with an exception | Check every path through `if`, `else`, and `yield` |

### Checklist When Reading or Writing a New Branch

1. Determine whether the `switch` is a **statement** or an **expression**. If it must return a value, check whether the branch has an appropriate `yield`/expression/`throw`.
2. Identify the exact `{ ... }` pair enclosing a variable declaration. A bare `case:` label is **not** a pair of braces.
3. Check whether a variable is used **outside its block** or redeclared from an enclosing scope.
4. When using `case:` in a statement, check `break` and fall-through risk.
5. For outer variables read after a switch statement, verify **definite assignment** along all possible paths.
6. When multiple labels share one branch (`case A, B ->`), remember they share **one block**, not two separate blocks.

## 7. Notes When Learning on Newer Java Versions

The block and local-variable rules in the examples above **still apply to modern Java**. Starting in **Java 21**, `switch` also officially supports pattern matching, such as `case String text -> ...`. The pattern variable `text` is scoped only to the branch (and guard, if present) where the pattern matches; it cannot be used in another `case` branch. This is an added feature of Java 21+ and **must not** be substituted when compiling examples targeting Java 14. Even with patterns added, the core principle remains unchanged: read variable names only within the scope permitted by the language, while `yield` delivers the value of the switch expression.

### Official Documentation

- [Oracle — Java 14: Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html): `case ->`, branch blocks, `yield`.
- [OpenJDK — JEP 361: Switch Expressions](https://openjdk.org/jeps/361): design and standardization since Java 14.
- [Oracle — Java SE 26: Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): current syntax for statements and expressions.
- [Oracle — Java SE 25: Pattern Matching with switch](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html): pattern variable scope in newer Java releases.