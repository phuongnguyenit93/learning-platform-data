# Scope of Pattern Variables in Guards, Branches, and Blocks

In a Java 21 pattern switch, a pattern variable can only be used in locations where the compiler guarantees the pattern has matched. That scope includes the `when` guard and the body of the corresponding `case` branch. A pattern variable does not automatically become usable after the branch finishes or after the entire `switch` statement.

This rule applies to both `switch` expressions and `switch` statements. Java 21 standardized pattern matching for `switch` via [JEP 441](https://openjdk.org/jeps/441), so the `case ... when ...` syntax and the scope rules below can be used in Java 21 source code without enabling preview.

## 1. Pattern variables declared in a `case` label

A `case` label can declare pattern variables using a type pattern or a record pattern. When the selector value matches the pattern, the variable is initialized and can be used in the guard (if present) as well as the body of that branch.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case String text -> "String: " + text.toUpperCase();
        case Integer number -> "Integer: " + number;
        default -> "Other type";
    };
}
```

In the `case String text` branch, the variable `text` has type `String` and is usable in the expression to the right of `->`. Likewise, `number` is in scope only inside the corresponding `Integer` branch. You cannot reference `text` or `number` after the `};` ending the switch expression.

For a switch rule with a block, the pattern variable is usable throughout the block and any nested sub-blocks:

```java
static void printValue(Object value) {
    switch (value) {
        case null -> System.out.println("null");
        case String text -> {
            int length = text.length();
            System.out.println(text.toUpperCase());
            System.out.println("Length: " + length);
        }
        case Integer number -> {
            System.out.println(number.intValue());
        }
        default -> System.out.println("Unsupported value");
    }
}
```

The variable `text` is guaranteed to have matched when the rule's block begins executing. The local variable `length` is declared inside the block, so its scope is limited to that block; `text` remains the pattern variable of the `case` label and can be used inside nested blocks within it.

## 2. Scope of pattern variables in a `when` guard

A guard is a boolean expression placed after the pattern in a `case` label. Java evaluates the guard only after the selector value has matched the pattern. Therefore, the pattern variables declared by the pattern are already initialized and can be used directly in the guard.

```java
static String classify(String value) {
    return switch (value) {
        case String text when !text.isBlank() && text.length() >= 5 ->
            "Long text: " + text;
        case String text -> "Other string";
        case null -> "No value";
    };
}
```

In the guard `!text.isBlank() && text.length() >= 5`, `text` comes from the `String text` pattern. The guard is evaluated only if the selector is a `String`. If the guard returns `false`, the body of the first branch does not run and Java moves on to evaluate the next `case` label. The pattern variable `text` from the first label is not carried over to the second label; the second label declares its own separate pattern variable also named `text`.

A guard must have type `boolean` or `Boolean`. Any local variable, parameter, or exception parameter used by the guard that is not declared inside the guard itself must be `final` or effectively final. Consequently, if a `case` label's pattern variable is used in the guard, do not reassign that variable inside the guard.

### Pattern variables declared right inside a guard

A guard can itself contain another pattern. If a pattern variable is declared inside a guard and the guard evaluates to `true`, that variable is introduced into the body of the `case` branch:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case Object candidate when candidate instanceof String text
                && !text.isBlank() -> "Text: " + text.toUpperCase();
        default -> "Not a non-blank string";
    };
}
```

`candidate` is declared by the `case` label's pattern and is in scope within the guard. The variable `text` is declared by `instanceof String text` inside the guard. Because of the `&&` operator, `text` is guaranteed to have matched when evaluating `!text.isBlank()`. If the entire guard is `true`, `text` is also guaranteed to have matched in the branch body, so the expression `"Text: " + text.toUpperCase()` is valid.

A variable declared inside a guard is in scope only along control-flow paths where its pattern has matched. For instance, in the expression `candidate instanceof String text && text.length() > 0`, the variable `text` is in scope on the right-hand side of `&&` and inside the branch body if the guard succeeds. You cannot use `text` in another branch when the guard fails.

## 3. Scope in switch rules using `->`

Java 21 allows switch blocks to use switch rules with `->`. In this form, a pattern variable is guaranteed to have matched specifically in the body attached to the label: an expression, a block, or a `throw` statement.

```java
static int sizeOf(Object value) {
    return switch (value) {
        case String text -> text.length();
        case java.util.List<?> items -> items.size();
        case null -> 0;
        default -> -1;
    };
}
```

Here, `text` is used only in the expression of the `String` rule; `items` is used only in the expression of the `List<?>` rule. Because the two rules are independent, they can declare the same variable name even if the pattern types differ:

```java
static void print(Object value) {
    switch (value) {
        case null -> System.out.println("null");
        case String item -> System.out.println(item.toUpperCase());
        case Integer item -> System.out.println(item + 1);
        default -> System.out.println("Other");
    }
}
```

The two `item` variables belong to two different `case` labels and there is no point where both are in scope at once. Thus, reusing a variable name across separate switch rules is valid and often makes code easier to read.

You cannot use a pattern variable after the switch as a substitute for a branch result. If you need to retain a value, return it from a switch expression or assign the result to an outer variable:

```java
static String normalized(Object value) {
    String result = switch (value) {
        case String text -> text.trim().toLowerCase();
        case null -> "";
        default -> value.toString();
    };

    // result is in scope outside the switch; text is not.
    return result;
}
```

## 4. Scope in switch labeled statement groups using `:`

A switch block can also use `case` labels with `:`. In that case, the statements from the current label up to the next label form a switch labeled statement group. A pattern variable declared by a label is in scope across all statements belonging to that corresponding group.

```java
static void print(Object value) {
    switch (value) {
        case String text:
            System.out.println(text.toUpperCase());
            System.out.println(text.length());
            break;
        case Integer number:
            System.out.println(number + 1);
            break;
        default:
            System.out.println("Other");
    }
}
```

In the first group, `text` is in scope in both `println` statements. `break` ends the group so control flow does not fall through into the `case Integer number` label.

When a switch block uses `:` and a `case` label declares a pattern variable, Java enforces two important constraints to guarantee the variable is always properly initialized:

- The statement immediately preceding a pattern `case` label in a switch block must not be able to complete normally. Otherwise, control flow could fall through into the group without matching the pattern and without initializing the variable.
- A statement group declaring a pattern variable must not have multiple switch labels applying to that same group. If multiple labels led to the same group, there would be no guarantee which label's pattern variable was initialized.

The following example is invalid because the `case String text` group can complete normally and fall through into the next group:

```java
static void invalidFallThrough(Object value) {
    switch (value) {
        case String text:
            System.out.println(text);
            // Missing break, throw, or other abrupt completion.
        case Integer number: // Compile-time error
            System.out.println(number + 1);
            break;
        default:
            break;
    }
}
```

The following example is also invalid because two labels lead to the same statement group while each label declares a different pattern variable:

```java
static void invalidSharedGroup(Object value) {
    switch (value) {
        case String text:
        case Integer number: // Compile-time error
            System.out.println(number);
            break;
        default:
            break;
    }
}
```

If multiple pattern branches share common processing, use `->` switch rules and call a shared method, or write separate branches and terminate each group appropriately with `break`, `return`, or `throw`. Do not rely on fall-through to share a pattern variable.

## 5. Flow scoping inside a branch body

A pattern variable from a `case` label is in scope inside the branch body, but patterns nested inside `if`, `while`, or boolean expressions still follow standard flow-scoping rules. A variable declared by `instanceof` is usable only at locations where the compiler knows the check succeeded.

```java
record User(String name, boolean active) {}

static void handle(Object value) {
    switch (value) {
        case null -> System.out.println("null");
        case User user -> {
            Object detail = user;

            if (detail instanceof User current && current.active()) {
                System.out.println("Active user: " + current.name());
            }

            // current is no longer in scope here.
            System.out.println("Handled: " + user.name());
        }
        default -> System.out.println("Not a user");
    }
}
```

`user` is declared at the `case` label, so it is in scope throughout the rule's block. `current` is declared inside the `instanceof` expression; it is in scope on the right-hand side of `&&` and inside the `if` branch, but is not in scope in the statement after the `if`.

You can use flow-scoping rules to exit early and continue using a pattern variable after an `if`:

```java
static void printName(Object detail) {
    if (!(detail instanceof User user)) {
        return;
    }

    // Can reach here only if the pattern matched.
    System.out.println(user.name());
}
```

This is the general flow-scoping rule for pattern variables, not a special scope unique to switch. It is useful when processing data inside a switch rule and wanting to avoid multiple levels of nested `if` statements.

## 6. Name collisions, shadowing, and scope limits

You can reuse pattern variable names across independent `case` labels, but you cannot declare a new variable with the same name as a local variable or parameter already in scope at that point.

```java
static void invalidShadowing(Object value) {
    String text = "outer";

    switch (value) {
        case String text -> System.out.println(text); // Compile-time error
        default -> System.out.println(text);
    }
}
```

The local variable `text` is already in scope within the switch block. The pattern variable `text` cannot be declared to shadow that local variable. Choose a different name, such as `case String matchedText -> ...`.

A pattern variable also cannot be declared repeatedly with the same name within the same pattern structure. With a record pattern, each component pattern needs its own distinct name if declaring variables:

```java
record Pair(String first, String second) {}

static void inspect(Object value) {
    switch (value) {
        case Pair(String first, String second) ->
            System.out.println(first + " / " + second);
        default -> System.out.println("Not a pair");
    }
}
```

If you need to compare whether two components are equal, perform the comparison in a guard or the branch body. Pattern variables are names for component values; variable names are not constraints forcing two components to be equal.

## 7. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Using a variable from one `case` in another branch | Each label has its own pattern variable scope. | Extract shared processing into a method or compute the result in each branch. |
| Using a pattern variable after the switch | The variable is in scope only in the guard and body of its corresponding branch. | Return a result from a switch expression or assign to an outer variable. |
| Guard cannot access a pattern variable | No pattern was declared in the label or the variable name is misspelled. | Declare the variable directly in the `case` pattern, e.g., `case String text when text.length() > 3`. |
| Using a variable declared in a guard inside another branch | A guard variable is introduced only when the guard succeeds and belongs only to that branch. | Declare a suitable pattern in the other label or re-check the value in that branch. |
| Compiler error when using `:` with a pattern variable | There may be fall-through from a prior group or multiple labels leading to a group declaring a variable. | End the prior group with `break`, `return`, or `throw`; separate labels with variables into distinct groups. |
| Selector is `null` even though the switch has `default` | The `default` label does not match `null`. | Add `case null` if null values must be handled; otherwise, a null selector causes the switch to throw `NullPointerException`. |
| Pattern variable shares a name with a parameter or local variable | Shadowing rules prohibit declaring a new variable within the scope of an existing name in use. | Rename the pattern variable to avoid the conflict. |
| Using an `instanceof` variable after an `if` | Control flow does not guarantee the pattern matched at that location. | Use the variable inside the `if` branch, or invert the condition and `return`/`throw` when the pattern does not match. |

## 8. How to verify scope before writing a switch

When a switch branch contains multiple patterns and guards, check in the following order:

1. Identify which patterns declare variables and note each variable's exact name and type.
2. For a `when` guard, identify which variables come from the label's pattern and which are declared inside the guard.
3. Use a variable only in the guard or body where Java guarantees the pattern has matched.
4. For `->` switch rules, treat the expression, block, or `throw` statement after the arrow as that label's body.
5. For `:` switch labeled statement groups, ensure there is no fall-through into a pattern label and do not combine multiple labels into a group that declares pattern variables.
6. Check for name collisions with local variables, parameters, and other patterns in the same scope.
7. If data must be retained after the switch, return a result from a switch expression or use an outer local variable of a compatible type.

## 9. Official references

- [Java Language Specification, Java SE 21 — §6.3.1.6 `switch` Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.3.1.6): scope of pattern variables in switch expressions.
- [Java Language Specification, Java SE 21 — §6.3.2.6 `switch` Statements](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.3.2.6): scope in switch rules and switch labeled statement groups.
- [Java Language Specification, Java SE 21 — §6.3.3 Scope for Pattern Variables in `case` Labels](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.3.3): variables declared in patterns or guards and related scopes.
- [Java Language Specification, Java SE 21 — §6.4 Shadowing](https://docs.oracle.com/javase/specs/jls/se21/html/jls-6.html#jls-6.4): restrictions on duplicate declarations and shadowing.
- [Java Language Specification, Java SE 21 — §14.11.1 Switch Blocks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1): switch rules, labeled statement groups, guards, fall-through, and related compile-time errors.
- [Oracle Java 21 — Pattern Matching for `switch`](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): examples of `when` guards, pattern labels, and organizing switch branches.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): specification of pattern matching for switch finalized in Java 21.
