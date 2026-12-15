# Scope, Variable Naming, and Conditions for Using Variables After Matching

## Objectives

Record Patterns in Java 21 let you test a record's type and extract its components within the same pattern. When a pattern matches, the variables declared in the pattern can be used in code regions where the compiler determines with certainty that matching has occurred.

The key concept to master is that **a pattern variable's scope depends on control flow**. A variable does not automatically exist throughout an entire method or after an `if` statement; it is usable only at locations where logical conditions guarantee the pattern has matched. This article focuses on stable Java 21 syntax, with examples using `instanceof`, boolean expressions, nested record patterns, and `switch`.

## 1. Variables Declared in a Record Pattern

Suppose we have a record:

```java
record Point(int x, int y) {
}
```

You can test an object and extract its two components with a record pattern:

```java
if (value instanceof Point(int x, int y)) {
    System.out.println("x = " + x);
    System.out.println("y = " + y);
}
```

In `Point(int x, int y)`:

- `Point` is the record type to match.
- `x` is the pattern variable receiving the first component's value.
- `y` is the pattern variable receiving the second component's value.
- Component order in the pattern must match the declaration order in the record header.

Variable names in a pattern are chosen by the author; they do not have to match the component names. For example, `Point(int horizontal, int vertical)` still extracts the first and second components in order. Renaming variables does not change the order or meaning of the deconstructed data.

The pattern matches only when the object has a type compatible with `Point` and the inner component patterns also match. When matching succeeds, `x` and `y` are initialized from their corresponding components. If matching fails, no execution path is allowed to use those variables as if they had been initialized.

## 2. Scope in a Successful `if` Branch

With `instanceof`, pattern variables can be used in the `if` branch when the condition is true:

```java
record Point(int x, int y) {
}

public class BasicPatternScope {
    static void printPoint(Object value) {
        if (value instanceof Point(int x, int y)) {
            System.out.println(x + ", " + y);
            int sum = x + y;
            System.out.println("sum = " + sum);
        }

        // x and y are out of scope here.
    }
}
```

The compiler guarantees that the `if` body executes only when `value` matches the record pattern. Therefore, `x` and `y` are definitely assigned inside the block body.

After the `if` block ends, pattern variables are no longer in scope. The following code is invalid:

```java
if (value instanceof Point(int x, int y)) {
    System.out.println(x);
}

System.out.println(y); // error: y is not in scope
```

Do not think of a pattern variable as a variable declared at the top of a method. Its scope is tied to the matching condition and the control flow leading to the usage site.

## 3. Using Variables in `&&` Expressions

With the short-circuit AND operator (`&&`), the right-hand operand is evaluated only when the left-hand operand is `true`. Therefore, if a pattern appears on the left and matches successfully, the pattern's variables can be used on the right-hand side:

```java
record Point(int x, int y) {
}

class PointChecks {
    static boolean isInFirstQuadrant(Object value) {
        return value instanceof Point(int x, int y)
                && x > 0
                && y > 0;
    }
}
```

Control flow guarantees that `x` and `y` are referenced only after the `instanceof` side has returned `true`. These variables can also be used inside the `if` body:

```java
class DiagonalPointCheck {
    static void printIfDiagonal(Object value) {
        if (value instanceof Point(int x, int y) && x == y) {
            System.out.println("Point lies on the line y = x");
            System.out.println("coordinate = " + x);
        }
    }
}
```

If the `instanceof` side returns `false`, Java skips the remaining operands of `&&`, so there is never a situation where `x` or `y` is read before being created.

## 4. Using Variables After a Negated Condition and Early Exit

A common pattern is negating the condition and exiting the current method or block when matching fails:

```java
record Point(int x, int y) {
}

class PointDistance {
    static int manhattanDistanceFromOrigin(Object value) {
        if (!(value instanceof Point(int x, int y))) {
            return -1;
        }

        // At this point, the negated condition was false.
        // That means the record pattern matched.
        return Math.abs(x) + Math.abs(y);
    }
}
```

After the `if` statement, execution can continue only if the `!(...)` condition was `false`. Therefore, the expression `value instanceof Point(int x, int y)` is guaranteed to be `true`, and `x` and `y` are in scope after that statement.

This technique is often called a *guard clause* or check-and-exit-early. It keeps the main processing logic from being nested inside another `if` block while preserving compiler-checked type safety.

An equivalent way to write it is to place the processing inside the `else` branch:

```java
class PointElseDemo {
    static void printCoordinates(Object value) {
        if (!(value instanceof Point(int x, int y))) {
            System.out.println("Not a matching Point");
        } else {
            System.out.println("Sum of coordinates: " + (x + y));
        }
    }
}
```

The `else` branch runs only when the negated expression is `false`, meaning the pattern matched. Variables `x` and `y` are safely usable inside that branch.

## 5. Why Can't Variables Be Used Arbitrarily with the `||` Operator?

The short-circuit OR operator (`||`) evaluates its right-hand side only when its left-hand side is `false`. In the example below, the left-hand side is the matching expression; if it returns `false`, the pattern did not match and the pattern variables are uninitialized. Therefore, those variables cannot be referenced on the right-hand side:

```java
// Invalid:
if (value instanceof Point(int x, int y) || x > 0) {
    System.out.println("...");
}
```

When the left-hand side is `false`, Java would have to evaluate `x > 0`, but at that point `x` has no value from a successful match. The compiler rejects this code.

If your goal is to check the record and then test its components, use `&&`:

```java
if (value instanceof Point(int x, int y) && x > 0) {
    System.out.println("x is positive: " + x);
}
```

The rule is not a blanket ban on `||` in every expression containing a pattern. What must be guaranteed is that at every usage site, all paths reaching that site have succeeded in matching. If the conditional structure does not guarantee this, the pattern variable is not in valid scope.

For example, `||` can be used if the left-hand side is negated. The right-hand side runs only when the negated expression is `false`, meaning the original record pattern matched:

```java
class NegatedPatternOrCheck {
    static boolean isNotPointOrOnXAxis(Object value) {
        return !(value instanceof Point(int x, int y)) || y == 0;
    }
}
```

If `value` is not a `Point`, the left-hand side is `true` and the right-hand side is skipped. If the right-hand side is evaluated, that proves the pattern matched, so `y` has a valid value to use. This example shows why you should analyze the control-flow meaning of the whole expression rather than simply memorizing that `||` can never be used with pattern variables.

## 6. Variable Scope in Nested Record Patterns

Record patterns can be nested to deconstruct record components across multiple levels. For example:

```java
record Point(int x, int y) {
}

record Rectangle(Point topLeft, Point bottomRight) {
}
```

You can extract the coordinates of both points directly in one pattern:

```java
class RectangleBounds {
    static void printBounds(Object value) {
        if (value instanceof Rectangle(
                Point(int leftX, int topY),
                Point(int rightX, int bottomY))) {

            int width = rightX - leftX;
            int height = bottomY - topY;
            System.out.println("width = " + width);
            System.out.println("height = " + height);
        }
    }
}
```

The variables `leftX`, `topY`, `rightX`, and `bottomY` are declared by patterns at the nested component level. All of them can be used in the `if` body because the entire pattern matches only when:

1. `value` matches `Rectangle`.
2. Component `topLeft` matches the record pattern `Point(int leftX, int topY)`.
3. Component `bottomRight` matches the record pattern `Point(int rightX, int bottomY)`.

If any component fails to match, the entire record pattern fails and the `if` body does not run. For example, if `topLeft` is `null`, the nested pattern requiring a `Point` does not match. Consequently, code inside the `if` body never has to deal with partially initialized coordinate variables.

Variable names should describe the role of the data. With multi-level nested patterns, names such as `leftX`, `topY`, `rightX`, and `bottomY` are usually more readable than generic names like `x1`, `y1`, `x2`, `y2` when the domain has clear geometric meaning.

## 7. Scope in `switch` and `when` Guards

Record patterns can be used in `case` labels of a switch. Pattern variables are in scope in the `when` guard and the body of the corresponding switch rule:

```java
record Point(int x, int y) {
}

class PointSwitchExpression {
    static String describe(Object value) {
        return switch (value) {
            case Point(int diagonalX, int diagonalY)
                    when diagonalX == diagonalY -> "Point on the line y = x";
            case Point(int x, int y) -> "Point(" + x + ", " + y + ")";
            case null -> "null";
            default -> "Other value";
        };
    }
}
```

In the first `case` label, `diagonalX` and `diagonalY` have already matched before the guard is evaluated. Therefore, the guard can use them to check the extra condition. If the pattern matches but the guard returns `false`, the switch proceeds to evaluate subsequent `case` labels according to switch rules.

In each switch rule, pattern variables are usable in the expression after `->` or throughout the entire block after `->`:

```java
record Point(int x, int y) {
}

class PointSwitchStatement {
    static void printDescription(Object value) {
        switch (value) {
            case Point(int x, int y) -> {
                int sum = x + y;
                System.out.println("Sum of coordinates: " + sum);
            }
            case null -> System.out.println("No value");
            default -> System.out.println("Not a Point");
        }
    }
}
```

`x` and `y` belong only to the rule with the `Point(int x, int y)` pattern. They cannot be referenced in `case null`, `default`, or after the switch. For a switch on a reference type, if you want to handle `null` explicitly, use a `case null` label; `default` does not substitute for this label.

## 8. Naming and Avoiding Variable Conflicts

A pattern variable is a local variable declared within a pattern. Choose names according to the role of the component and ensure names do not collide with other variables or parameters in overlapping scopes.

Readable example:

```java
record User(String username, int age) {
}

class UserChecks {
    static void printAdult(Object value) {
        if (value instanceof User(String username, int age)
                && age >= 18) {
            System.out.println(username + " is an adult");
        }
    }
}
```

The names `username` and `age` convey data meaning clearly. Even if a record component has a different name, a pattern variable can use its own name as long as the type and component position match.

Do not redeclare the same variable name within an overlapping scope. For example, if a method already has a parameter named `x`, do not also name a component pattern `x` in a scope where Java's variable declaration rules forbid duplicate names. Choose more descriptive names instead, such as `pointX` and `pointY`.

For nested patterns, distinguish variable names from component names. In `Rectangle(Point(int leftX, int topY), Point(int rightX, int bottomY))`, `leftX` and `topY` are variable names declared by the pattern; `topLeft` and `bottomRight` are component names declared in the `Rectangle` record. Position in the pattern, not variable name, determines which component is extracted.

## 9. Common Errors and How to Fix Them

| Error | Cause | How to Fix |
|---|---|---|
| Using a pattern variable after an `if` ends | The variable is only in the scope determined by flow scoping | Move the processing into the success branch or use a guard clause to continue after matching |
| Using a pattern variable on the right-hand side of `||` | The right-hand side can run when the pattern on the left fails | Use `&&` if the right-hand side depends on the deconstructed data |
| Using components of a nested pattern when one level did not match | The entire pattern can fail if a record or nested component does not match | Place the processing in a branch or switch rule where the entire nested pattern matched |
| Confusing variable names with component names | Variable names in a pattern are chosen by the author, while component positions follow the record header | Check the component declaration order and name variables according to data meaning |
| Using one switch rule's variable in another rule | Pattern variables are scoped only to their corresponding rule | Put the processing in the right rule or pass the value out via a result/separate variable with suitable scope |
| Assuming `default` also handles `null` in a switch | For a switch on a reference type, `null` must be handled with `case null` to avoid throwing `NullPointerException` | Add `case null` when the input contract permits null |

When encountering a compilation error related to a pattern variable, read the condition surrounding its usage site. The key question is: has every execution path capable of reaching this line proven that the pattern matched?

## 10. Complete Example

The following example combines `instanceof`, nested record patterns, the `&&` operator, a guard clause, and a pattern switch:

```java
record Point(int x, int y) {
}

record Rectangle(Point topLeft, Point bottomRight) {
}

public class RecordPatternFlowDemo {
    static int area(Object value) {
        if (!(value instanceof Rectangle(
                Point(int leftX, int topY),
                Point(int rightX, int bottomY)))) {
            return 0;
        }

        int width = Math.abs(rightX - leftX);
        int height = Math.abs(bottomY - topY);
        return width * height;
    }

    static boolean isOrigin(Object value) {
        return value instanceof Point(int x, int y)
                && x == 0
                && y == 0;
    }

    static String classify(Object value) {
        return switch (value) {
            case Point(int x, int y) when x == 0 && y == 0 -> "origin";
            case Point(int x, int y) -> "point";
            case Rectangle rectangle -> "rectangle";
            case null -> "null";
            default -> "other";
        };
    }
}
```

In the `area` method, once execution passes the `if` statement, the nested record pattern has definitely matched; therefore, all four coordinate variables can be used in the subsequent calculation. In `isOrigin`, the variables are used only on the right-hand sides of `&&`, where matching has succeeded. In `classify`, each pattern's variables are used only in its corresponding guard or rule.

## Conclusion

In Java 21, the scope of pattern variables is determined by control flow: variables are usable only where the compiler proves the pattern has matched. Leverage the success branch of `if`, the `&&` operator, guard clauses, and switch rules to use deconstructed data safely. With nested record patterns, the entire pattern must match before component variables can be used. Name variables after the role of the data and always remember that component order in a pattern must match the declaration order in the record.
