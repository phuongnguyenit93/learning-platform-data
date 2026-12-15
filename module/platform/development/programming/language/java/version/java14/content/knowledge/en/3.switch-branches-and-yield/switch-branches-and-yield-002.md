# Statement Blocks After Arrows (`->`) and the `yield` Statement in `switch` Expressions (Java 14+)

> Goal: know when to use a single expression after `->`, when a block `{ ... }` is needed, and how to use `yield` to produce a `switch` expression's value after executing multiple statements. The content focuses on syntax standardized since Java 14 that still applies in modern Java; examples run on JDK 17 or later.

## 1. Why Are Blocks Needed After Arrows?

`switch` can be used as an **expression** to produce a value and assign it to a variable, pass it to a function, or return it from a method. With a `case ... ->` branch, Java executes only the right-hand side of the matching branch; there is no automatic fall-through to the next `case`.

The right-hand side of a `case ... ->` rule has three main forms:

| Form | Syntax | When to use in a `switch` expression |
|---|---|---|
| **Direct expression** | `case "A" -> 10;` | The expression's result is the branch value; no `yield` needed |
| **Statement block** | `case "B" -> { int x = 5; yield x * 2; }` | Multiple steps are needed: variable declarations, calculations, conditionals, logging, etc., then producing a value with `yield` |
| **Throwing an exception** | `default -> throw new IllegalArgumentException("...");` | No valid value can be returned, so the branch terminates with an exception |

Illustrative example placed **inside a method** with a `String` variable `mode`:

```java
String result = switch (mode) {
    case "BASIC" -> "basic";
    case "CUSTOM" -> {
        int units = 2;
        String label = "custom-" + units;
        yield label;
    }
    default -> throw new IllegalArgumentException("Unknown mode: " + mode);
};
```

In `BASIC`, a single expression `"basic"` is enough. In `CUSTOM`, statements inside `{}` prepare intermediate variables; `yield label;` returns `"custom-2"` for **the entire switch expression**. In `default`, no dummy result is returned for an unsupported mode.

**Important distinction:** `case -> { ... }` can also be used in a **switch statement** purely to execute statements, whereas a `switch` **expression** must produce a value or throw an exception along every execution path. A statement block may finish normally; an expression block cannot reach `}` without yielding a value or throwing an error.

## 2. How Does `yield` Work?

The syntax is `yield expression;`, such as `yield total;`, `yield base + tax;`, `yield "UNKNOWN";`. Execution proceeds in order:

1. The `switch` selector expression is evaluated, and Java selects a matching `case`.
2. For a `-> { ... }` branch, the program runs the statements inside the block from top to bottom; it may declare local variables, check conditions, or throw exceptions.
3. Upon reaching `yield expr;`, Java evaluates `expr`. If successful, the value is delivered to **the innermost enclosing switch expression**, the branch ends, and the `switch` produces that value.
4. The enclosing statement (such as `int cost = switch (...) { ... };` or `return switch (...) { ... };`) continues with its normal semantics. If evaluating the expression in `yield` throws an exception, that exception propagates instead of producing a value.

`yield` is **not** a mechanism for pausing execution, a generator, or `Thread.yield()`. It is a control-flow statement dedicated to producing a value from a `switch` expression.

Example requiring conditional logic inside a block (snippet placed inside a method with `member` and `plan`):

```java
int price = switch (plan) {
    case "FREE" -> 0;
    case "PRO" -> {
        int standardPrice = 200;
        if (member) {
            yield standardPrice - 20;
        }
        yield standardPrice;
    }
    default -> throw new IllegalArgumentException("Unknown plan: " + plan);
};
```

- `plan = "PRO"` and `member = true`: result is `180`; the `yield standardPrice;` statement below **does not run**.
- `plan = "PRO"` and `member = false`: skips the `if`, result is `200`.
- Every valid path in the `PRO` branch hits a `yield`, so no path finishes the block without producing a value.

## 3. Control-Flow Rules and Variable Scope

**(a) Every path through the block must terminate appropriately.** In a `switch` expression, a `case -> { ... }` block cannot finish normally without `yield` or `throw`. You can use two `if/else` branches that both `yield`, or use a single shared `yield` after computing the result. When input is invalid, `throw` is a valid termination.

```java
case "EXPRESS" -> {
    if (items > 4) {
        throw new IllegalArgumentException("Too many items");
    }
    int cost = 40 + items * 10;
    yield cost;
}
```

**(b) `yield` differs from `return` and `break`.** `yield value;` makes the `switch` expression produce a value. `return value;` returns from the enclosing method or lambda; `return` cannot be placed directly inside a `switch` expression body in place of `yield`. `break` does not produce a value for a `switch` expression. Do not use `break value;` syntax to return a value: that is not valid standard Java 14+ syntax.

**(c) Blocks `{}` restrict variable scope.** Variables declared inside a `case -> { ... }` branch exist only within that block; other branches cannot access them. Two branches may use the same local variable name without conflict because each branch has its own scope.

**(d) The value type must be compatible.** If `switch` is used as `int cost = switch (...) { ... };`, the selected results must be compatible with type `int`. `yield "hello";` cannot substitute for a numeric value. `yield` also cannot take a `void`-typed expression; to print a message and then return a result, write two separate statements.

**(e) `yield` targets the innermost enclosing switch expression.** When nesting multiple switch expressions, a `yield` inside the inner switch returns a value to the inner switch; another `yield` is required to produce a value from the outer switch block. `yield` cannot jump out of an enclosing method body or nested lambda.

Example of a **syntactically standalone illustrative method**, which can be added to a Java class:

```java
static int nestedValue(int category, int level) {
    return switch (category) {
        case 1 -> {
            int inner = switch (level) {
                case 0 -> 2;
                default -> {
                    yield 4; // Returns to the level switch.
                }
            };
            yield inner * 10; // Returns to the category switch.
        }
        default -> 0;
    };
}
```

`nestedValue(1, 0)` returns `20`; `nestedValue(1, 3)` returns `40`. Each `yield` affects the exact switch expression that immediately encloses it.

## 4. Complete Program: Computing Fees with Blocks and `yield`

Create the file `ArrowYieldDemo.java` (the file name must match the public class name):

```java
public class ArrowYieldDemo {
    enum Stage { NEW, VERIFIED }

    static int fee(String service, int items, boolean member) {
        if (service == null) {
            throw new IllegalArgumentException("service is required");
        }
        if (items <= 0) {
            throw new IllegalArgumentException("items must be positive");
        }

        return switch (service) {
            case "PICKUP" -> 0; // Direct expression, no yield needed.

            case "STANDARD" -> {
                int baseFee = 20;
                int itemFee = items * 5;
                yield baseFee + itemFee;
            }

            case "EXPRESS" -> {
                if (items > 4) {
                    throw new IllegalArgumentException(
                        "EXPRESS supports at most 4 items");
                }
                int price = 40 + items * 10;
                if (member) {
                    yield price - 15;
                }
                yield price;
            }

            default -> throw new IllegalArgumentException(
                "Unsupported service: " + service);
        };
    }

    static String stageLabel(Stage stage) {
        if (stage == null) {
            throw new IllegalArgumentException("stage is required");
        }
        return switch (stage) {
            case NEW -> "new";
            case VERIFIED -> {
                String prefix = "state";
                yield prefix + "-verified";
            }
        };
    }

    public static void main(String[] args) {
        System.out.println("PICKUP=" + fee("PICKUP", 2, false));
        System.out.println("STANDARD=" + fee("STANDARD", 2, false));
        System.out.println("EXPRESS(member)=" + fee("EXPRESS", 2, true));
        System.out.println("EXPRESS(guest)=" + fee("EXPRESS", 2, false));
        System.out.println("STAGE=" + stageLabel(Stage.VERIFIED));

        try {
            fee("EXPRESS", 5, false);
        } catch (IllegalArgumentException ex) {
            System.out.println("EXPRESS(5): " + ex.getMessage());
        }

        try {
            fee("SAME_DAY", 1, false);
        } catch (IllegalArgumentException ex) {
            System.out.println("SAME_DAY: " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17+ (also uses the standard switch expression syntax stabilized since Java 14):

```bash
javac -encoding UTF-8 ArrowYieldDemo.java
java ArrowYieldDemo
```

**Exact stdout:**

```text
PICKUP=0
STANDARD=30
EXPRESS(member)=45
EXPRESS(guest)=60
STAGE=state-verified
EXPRESS(5): EXPRESS supports at most 4 items
SAME_DAY: Unsupported service: SAME_DAY
```

Output explanation:

- `PICKUP`: direct-expression branch produces `0`.
- `STANDARD`: block declares two local variables, then executes `yield 20 + 2 * 5`, yielding `30`.
- `EXPRESS` with 2 items: base price `40 + 2 * 10 = 60`. Members take `yield 60 - 15`, which is `45`; guests fall through past the `if` to `yield 60`.
- `EXPRESS` with 5 items: `throw` occurs before `yield`; the expression produces no result and the exception is caught at the call site.
- `Stage` is an `enum` and both constants `NEW` and `VERIFIED` have branches, so the `switch` expression is exhaustive over the enum without `default`. When a new enum constant is added and recompiled, the compiler will require handling the new constant.
- `SAME_DAY` matches no branch, so `default -> throw` rejects the unsupported code.

## 5. Common Compile Errors and How to Fix Them

The snippets below **intentionally fail to compile**; they only illustrate errors and should not be merged into the program in section 4.

### Error 1: a block has a path that finishes without `yield`

```java
int result = switch (mode) {
    case "A" -> {
        int value = 10;
        System.out.println(value);
        // Missing yield: execution can reach the closing } of the block.
    }
    default -> 0;
};
```

Fix by adding `yield value;` after `System.out.println(value);`. If an `if` branch has `yield` while the other branch has no `yield`, `throw`, or path to a shared `yield`, that is also an error.

### Error 2: using `return` or `break` to produce a value

```java
int result = switch (mode) {
    case "A" -> {
        return 10; // Invalid: return directly inside a switch expression.
    }
    default -> 0;
};
```

Change `return 10;` to `yield 10;`. If you want the whole method to return the value, write `return switch (mode) { ... };` **outside** the branches, as in the program in section 4. `break;` cannot replace `yield 10;`.

### Error 3: `yield`ing an expression that returns `void`

```java
int result = switch (mode) {
    case "A" -> {
        yield System.out.println("A"); // Invalid: println returns void.
    }
    default -> 0;
};
```

You must separate side effects from the result:

```java
int result = switch (mode) {
    case "A" -> {
        System.out.println("A");
        yield 10;
    }
    default -> 0;
};
```

### Error 4: `yield` type incompatible with the context

```java
int result = switch (mode) {
    case "A" -> {
        yield "ten"; // Invalid: cannot produce a String for an int result.
    }
    default -> 0;
};
```

Replace `"ten"` with an appropriate `int` value, or change the target type if the problem's contract genuinely requires a `String`.

### Error 5: using `yield` without a switch expression to receive the value

```java
switch (mode) { // This is a switch statement.
    case "A" -> {
        yield 1; // Invalid: no switch expression to receive yield.
    }
    default -> {
        System.out.println("Other");
    }
}
```

If you only want to perform actions, remove `yield` and keep the switch statement. If you want a value, change it to `int value = switch (mode) { ... };` with value-producing branches. `yield` cannot stand outside a switch expression.

## 6. Exhaustiveness Checks, `null`, and Error Policy

- A `switch` **expression** must cover all possible selector values. For `String`, `default` is normally required; for an `enum` where all constants are listed, omitting `default` lets the compiler warn/error when the enum grows.
- `default` is not responsible for automatically handling `null` in Java 14/JDK 17 usage. If a `null` reference selector enters a `switch`, a `NullPointerException` is normally thrown; that is why the example explicitly checks `service == null` before switching. Java 21+ provides `case null` syntax for supported switches; use it only when the target JDK level allows it.
- A `throw` branch is not a failed `yield`: it is a valid choice when there is no value to return. However, the exception type must match the API contract; invalid input data typically suits `IllegalArgumentException`.
- `yield null;` can be valid for certain reference types when permitted by the target type context, but it forces downstream code to handle `null`; do so only if the result contract calls for it.
- Do not add `default -> 0` or `yield 0` merely to make code compile when `0` has no business meaning. You can `throw` to surface abnormal states and avoid producing a fake success value.
- `case X ->` does not fall through, so no `break` is needed to prevent fall-through; avoid mixing the mindset of `switch` statements using `:` labels with `switch` expressions.

## 7. Pre-Use Self-Check Table

| Situation | What to check |
|---|---|
| Branch has only a single computation | Can it be written directly as `case X -> expression;` without a block/`yield`? |
| Branch has multiple statements/temp variables | Did you use `{ ... yield value; }` with clear local scope? |
| Branch has `if`, `try`, or early conditions | Does every path `yield` a value or end with `throw`? |
| Branch must reject input | Does it throw an appropriate exception rather than returning a dummy value? |
| Expression assigned to `int`, `String`, domain type, etc. | Are the values produced in all branches compatible with the target type? |
| Using an `enum` | Are all constants handled individually; should `default` be avoided to catch new constants? |
| Reference input can be `null` | Is the `null`-handling policy clear for the target JDK version? |
| Program tested by running | Have you tested normal values, member condition, `throw` branches, `default`, `null`, and types? |

## Official References

- Oracle Dev.java, *Branching with Switch Expressions*: https://dev.java/learn/branching-with-switch-expressions/
- Oracle, *Switch Expressions* (Java 14): https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html
- Current Java Language Specification, `yield` statement section: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.21
- Current Java Language Specification, `switch` expression section: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.28