# Pattern Matching in switch

In Java 27, **pattern matching in switch** allows selecting execution branches based on the **actual type and structure of a value**. Instead of testing a series of conditions with **instanceof**, casting, and then accessing data, a program can place **patterns** directly in **case** labels. When a pattern matches, Java creates a type-checked variable ready for immediate use in the corresponding branch.

**Pattern Matching for switch** was standardized via **JEP 441** in Java 21 and remains an official part of Java 27. **Record patterns**, standardized via **JEP 440**, can also be combined in **switch** to extract data from records. The main examples in this lesson use standardized features without needing to enable preview.

> **Java 27 Scope:** Extending pattern matching to primitive types in new positions—such as using **long**, **float**, **double**, or **boolean** as selectors and using top-level primitive patterns—still belongs to **JEP 532 — Fifth Preview** in Java 27. This lesson focuses on official semantics and syntax; preview extensions are not used as default examples.

## 1. Why Pattern Matching in switch?

Suppose an API receives a value that could be a string, an integer, or another kind of object.

Before using pattern switch, one could write **if** branches with **instanceof**:

~~~java
static String describe(Object value) {
    if (value == null) {
        return "No value";
    }

    if (value instanceof String s) {
        return "String: " + s;
    }

    if (value instanceof Integer n) {
        return "Integer: " + n;
    }

    return "Other object";
}
~~~

This style is still valid and appropriate when there are only one or two conditions. When multiple data types need to be handled, **switch** often presents each case more clearly:

~~~java
static String describe(Object value) {
    return switch (value) {
        case null       -> "No value";
        case String s   -> "String: " + s;
        case Integer n  -> "Integer: " + n;
        default         -> "Other object";
    };
}
~~~

The program evaluates the **case** labels in order to find a branch matching the value of **value**. In the **case String s** branch, variable **s** has type **String**. In the **case Integer n** branch, variable **n** has type **Integer**. You do not need to perform an additional explicit cast.

Example results:

| Input Value | Result |
|---|---|
| **"Java 27"** | String: Java 27 |
| **42** | Integer: 42 |
| **null** | No value |
| **true** | Other object |

Pattern switch is especially useful when a program has a clear set of data types, such as messages, events, processing outcomes, or variants of a **sealed hierarchy**.

## 2. Distinguishing switch Statements from switch Expressions

Pattern matching works with both **switch statements** and **switch expressions**. The two forms serve different purposes.

### 2.1. Switch Statement: Performing Actions

A **switch statement** selects a group of statements to execute:

~~~java
static void printValue(Object value) {
    switch (value) {
        case null ->
            System.out.println("No data");

        case String text ->
            System.out.println("Text: " + text);

        case Integer count ->
            System.out.println("Count: " + count);

        default ->
            System.out.println("Other type");
    }
}
~~~

With the arrow **->** syntax, only the selected branch executes, with no automatic *fall-through* to the next branch. When multiple statements are needed, use a block:

~~~java
static void inspect(Object value) {
    switch (value) {
        case String text -> {
            System.out.println("Length: " + text.length());
            System.out.println("Content: " + text);
        }

        case null ->
            System.out.println("No data");

        default ->
            System.out.println("Not a String");
    }
}
~~~

The right-hand side of **->** in a switch statement must be an expression permitted as a statement, a block, or a **throw** statement. Calling a print method, for example, is valid.

### 2.2. Switch Expression: Returning a Value

A **switch expression** computes a result. Each branch must provide a value or terminate by throwing an exception:

~~~java
static int textLength(Object value) {
    return switch (value) {
        case null        -> 0;
        case String text -> text.length();
        case char[] chars -> chars.length;
        default          -> -1;
    };
}
~~~

Key points to remember:

- **return switch (...) { ... };** is an expression returning a value; the semicolon after the closing brace ends the **return** statement.
- Branches can return compatible types to form a common result type for the expression.
- The arrow form does not produce fall-through.

If a branch needs multiple steps before producing a value, use **yield** inside the switch expression block:

~~~java
static String summarize(Object value) {
    return switch (value) {
        case String text -> {
            String normalized = text.strip();
            yield normalized.isEmpty()
                ? "Empty string"
                : "String: " + normalized;
        }

        case Integer number -> "Number: " + number;
        case null -> "No value";
        default -> "Unsupported";
    };
}
~~~

**yield** returns a value for the current **switch expression**. Do not use **break** to return a value from a switch expression.

### 2.3. Quick Comparison

| Criterion | Switch statement | Switch expression |
|---|---|---|
| Purpose | Perform actions | Produce a value |
| Result | No expression value | Has a value and a result type |
| Multi-statement branch | Use a **{ ... }** block | Use a block and **yield** |
| Exhaustiveness | Required when it is an *enhanced switch statement*, e.g. having pattern labels or **case null** | Always required |
| Common use cases | Logging, updating state, invoking handlers | Classification, fee calculation, message formatting, data mapping |

## 3. Type Patterns in case

The most basic form is a **type pattern**:

~~~java
case String text -> ...
~~~

This label serves two roles:

1. Tests whether the runtime value matches the **String** type.
2. If it matches, declares and initializes the variable **text** already typed as **String**.

Example classifying multiple object types:

~~~java
static String classify(Object data) {
    return switch (data) {
        case null -> "Null value";
        case String text -> "Text of length " + text.length() + " characters";
        case Integer count -> "Integer: " + count;
        case Boolean flag -> "Boolean: " + flag;
        case Number number -> "Other number: " + number;
        default -> "Other object";
    };
}
~~~

**case Integer count** must be placed before **case Number number**, because **Integer** is a subclass of **Number**. Ordering rules will be explained in the dominance section.

**Note on the selector:** The value in **switch (data)** is evaluated once before testing labels. With official pattern matching, the selector can be a reference type such as **Object**, **Number**, an interface, a record, or a sealed interface. Extensions of **switch** to certain other primitive types remain preview in Java 27.

### 3.1. Scope of Pattern-Declared Variables

A type pattern's variable is only in scope where Java guarantees the pattern has matched. In the arrow form, that is the body of the **case** branch (and the **when** guard, if present).

~~~java
static void show(Object input) {
    switch (input) {
        case String text -> {
            System.out.println(text.toUpperCase());
        }

        case Integer count -> {
            System.out.println(count + 1);
            // Variable text cannot be used in this branch.
        }

        default -> {
            System.out.println("Other");
            // Variable count from the previous branch cannot be used.
        }
    }
}
~~~

Through scope restriction, Java prevents a program from using a variable when the type check has not succeeded.

### 3.2. Selector Type Must Be Compatible with the Pattern

Not every pattern is valid for every selector. The compiler checks whether the pattern is applicable to the **static type** of the selector expression.

For example, when the selector already has type **String**, testing it with an **Integer** type pattern is invalid:

~~~java
// Error illustration: Integer label is not applicable to String.
static String invalid(String text) {
    return switch (text) {
        case Integer n -> "Number: " + n; // Compilation error
        default -> "String";
    };
}
~~~

When a program truly needs to classify multiple unrelated types, use a selector with an appropriate common type, such as **Object** or a shared interface.

## 4. Guards When Type Conditions Are Not Enough: when

A type pattern only checks the type. In practice, you may also need to check string length, numeric sign, state, or business rules.

Java allows placing **when** after a pattern:

~~~java
static String describeText(Object input) {
    return switch (input) {
        case null -> "Missing data";
        case String text when text.isBlank() ->
            "Empty or whitespace-only string";

        case String text when text.length() <= 8 ->
            "Short string: " + text;

        case String text ->
            "Long string: " + text;

        default ->
            "Not a string";
    };
}
~~~

Processing flow for a guarded label:

1. Check whether the value matches the pattern.
2. Only when the pattern matches, initialize the pattern variables and then evaluate the expression after **when**.
3. If the guard returns **true**, select the branch.
4. If the guard returns **false**, continue checking the next matching **case** label.

The variable **text** can be used in the guard and in the branch body because Java has already confirmed that the value has type **String**.

~~~mermaid
flowchart TD
    A["Evaluate switch selector"] --> B{"Does case pattern match?"}
    B -->|No| F["Check next case"]
    B -->|Yes| C{"Has when?"}
    C -->|No| E["Execute case branch"]
    C -->|Yes| D{"Guard returns true?"}
    D -->|Yes| E
    D -->|No| F
~~~

A guard must have type **boolean** or **Boolean**. If a **Boolean** value to be unboxed is **null**, evaluation can throw **NullPointerException**. Exceptions thrown while evaluating a guard also propagate out of the **switch**.

Write guards concisely, readably, and avoid side effects. For complex logic, extract the condition into a clearly named method:

~~~java
static boolean isValidCode(String text) {
    return !text.isBlank() && text.length() <= 12;
}

static String verify(Object input) {
    return switch (input) {
        case String code when isValidCode(code) -> "Valid code";
        case String code -> "Invalid code";
        case null -> "Missing code";
        default -> "Wrong data type";
    };
}
~~~

If multiple **case** labels match the same type, the label ordering affects the result. Place specific cases before general ones.

## 5. Dominance: Case Ordering and Unreachable Branches

Pattern labels are tested in order. Java checks whether a later label is completely covered by an earlier label, making the later label impossible to select. This is the **dominance** rule.

Incorrect example:

~~~java
static String wrongOrder(Object input) {
    return switch (input) {
        case CharSequence sequence ->
            "Character sequence of length " + sequence.length();

        case String text ->
            "String: " + text; // Compilation error: dominated case

        default -> "Other";
    };
}
~~~

Every **String** object is also a **CharSequence**. Thus the earlier **case CharSequence** already accepts every value that **case String** below it could handle.

Reverse the order so the specific case is handled first:

~~~java
static String correctOrder(Object input) {
    return switch (input) {
        case String text ->
            "String: " + text;

        case CharSequence sequence ->
            "Character sequence of length " + sequence.length();

        case null -> "No data";
        default -> "Other";
    };
}
~~~

Similarly, an unguarded type pattern can dominate related constant labels if placed ahead of them:

~~~java
static String describeInteger(Integer value) {
    return switch (value) {
        case 0 -> "Zero";
        case 1 -> "One";
        case Integer number when number > 1 -> "Greater than one";
        case Integer number -> "Other number";
    };
}
~~~

Here **case Integer number** is placed last, after the specific cases. The compiler has specific dominance rules for guards; do not assume every guard is analyzed to determine whether a label is unreachable. Choose a clear order: **specific constants → guarded patterns → general patterns**.

An unguarded pattern that covers the entire selector type can also act as the final branch equivalent to **default**. Do not declare **default** after a pattern that already covers the entire selector type, as it creates an unreachable label.

## 6. Handling null in Pattern switch

**null** must be handled explicitly. A type pattern such as **case String text** or **case Object object** does not match **null**.

If the selector evaluates to **null** and the switch has no **case null** label, the program throws **NullPointerException**. A standalone **default** label does not handle **null** automatically either.

Explicit handling example:

~~~java
static String stringify(Object input) {
    return switch (input) {
        case null -> "(no data)";
        case String text -> text;
        default -> input.toString();
    };
}
~~~

A **null** value is handled in the first branch; non-**String** values go to **default**.

You can combine **null** with **default** when both need the same handling:

~~~java
static String onlyStrings(Object input) {
    return switch (input) {
        case String text -> "Text: " + text;
        case null, default -> "Not text";
    };
}
~~~

This is a valid label combination. **case null** cannot be arbitrarily combined with a pattern that declares a variable, such as **case null, String text**, because that combination is invalid.

### 6.1. Null in Record Patterns

A record can hold a reference component equal to **null**. When a nested subpattern requires type **String**, a **null** component does not match that subpattern. The program can use another branch to handle the remaining records:

~~~java
record User(String name) {}

static String greeting(Object input) {
    return switch (input) {
        case User(String name) -> "Hello, " + name;
        case User user -> "Unnamed user";
        case null -> "No user";
        default -> "Not a User";
    };
}
~~~

Given **new User(null)**, the **case User(String name)** branch does not match and the **case User user** branch receives the value. This differs from **null** at the selector level, which requires a dedicated **case null**.

## 7. Switch Completeness: Exhaustiveness

A **switch expression** must be *exhaustive*: the compiler must prove that every valid selector value has a handling branch (apart from Java's special handling of **null** as described).

**Enhanced switch statements** must also be exhaustive; for example, a switch statement containing pattern labels or **case null** must cover all cases. This differs from traditional switch statements using only constant labels, which may omit a **default** branch.

Example missing a branch in a switch expression:

~~~java
static String missingCase(Object input) {
    return switch (input) {
        case String text -> "String: " + text;
        case Integer number -> "Number: " + number;
        // Compilation error: other Object types are not covered.
    };
}
~~~

When all possible value types cannot be enumerated, add **default**:

~~~java
static String completeCase(Object input) {
    return switch (input) {
        case String text -> "String: " + text;
        case Integer number -> "Number: " + number;
        case null -> "No value";
        default -> "Other type";
    };
}
~~~

In data models constrained by **sealed types**, exhaustiveness can be achieved without **default**.

### 7.1. Sealed Interfaces and Compile-Time Exhaustiveness Checking

A **sealed interface** specifies the exact types permitted to implement it. The compiler can use this list to verify the branches:

~~~java
sealed interface Message permits TextMessage, ErrorMessage {}

record TextMessage(String content) implements Message {}
record ErrorMessage(int code) implements Message {}

public class MessageDemo {
    static String render(Message message) {
        return switch (message) {
            case TextMessage text ->
                "Content: " + text.content();

            case ErrorMessage error ->
                "Error #" + error.code();
        };
    }

    public static void main(String[] args) {
        System.out.println(render(new TextMessage("Java 27")));
        System.out.println(render(new ErrorMessage(404)));
    }
}
~~~

A **default** branch is not required because only two types are permitted to implement **Message**, and both have corresponding **case** branches. This example illustrates combining **sealed interface**, **record**, and **pattern switch** to handle data variants.

If a new permitted subtype is added to the sealed interface and all code is recompiled, the compiler can require adding a new case. That is the benefit of not using **default** to mask types that the program intends to handle explicitly.

Exhaustiveness does not mean **null** is handled. With **render(null)**, the example above still throws **NullPointerException**, because there is no **case null**.

### 7.2. Switching on an enum

A switch expression covering all constants of an **enum** can also omit **default**:

~~~java
enum Status {
    NEW, PROCESSING, DONE
}

static String label(Status status) {
    return switch (status) {
        case NEW -> "New";
        case PROCESSING -> "Processing";
        case DONE -> "Done";
    };
}
~~~

When an enum constant is added and the code is recompiled, the compiler flags switch expressions that do not yet cover the new constant.

### 7.3. When Does MatchException Occur?

In rare situations involving separate compilation or out-of-sync binaries, a **switch** verified as exhaustive at compile time may encounter a new runtime type with no matching branch. In that case, the JVM can throw **MatchException**.

For example, an application is compiled against two subtypes of a sealed interface and later runs with a newer library version whose subtype hierarchy changed, without recompiling the application. This is why related components should be recompiled and retested when sealed/enum models change.

Do not use **default** merely to hide data-model desynchronization errors. When a set of variants is fixed by design, explicit branches generally help detect changes earlier.

## 8. Record Patterns in switch

A **record pattern** allows testing a record and extracting its components directly within the same **case** label. This feature was standardized in Java 21 and works normally on Java 27.

Consider the record:

~~~java
record Point(int x, int y) {}
~~~

Instead of binding the whole record and calling each accessor:

~~~java
static String pointText(Object input) {
    return switch (input) {
        case Point point ->
            "x=" + point.x() + ", y=" + point.y();

        case null -> "No coordinates";
        default -> "Not a Point";
    };
}
~~~

We can extract the components directly:

~~~java
static String pointText(Object input) {
    return switch (input) {
        case Point(int x, int y) ->
            "x=" + x + ", y=" + y;

        case null -> "No coordinates";
        default -> "Not a Point";
    };
}
~~~

Here **Point(int x, int y)** both checks the record type **Point** and matches and extracts its two **int** components. The variables **x** and **y** are usable in the branch after the arrow.

**Note:** Using **int** as a pattern for a *record component* of type **int** is an official feature of record patterns. This does not mean *top-level primitive patterns* or all primitive selectors have become official features; those extensions remain preview in Java 27.

### 8.1. Nested Record Patterns

If a record contains another record, patterns can be nested:

~~~java
record Point(int x, int y) {}
record Address(String street, Point location) {}

static String showAddress(Object input) {
    return switch (input) {
        case Address(String street, Point(int x, int y))
                when x >= 0 && y >= 0 ->
            street + " at (" + x + ", " + y + ")";

        case Address address ->
            "Address missing complete coordinates";

        case null ->
            "No address";

        default ->
            "Not an Address";
    };
}
~~~

The first branch matches only an **Address** whose **street** is a non-null **String** and whose **location** is a **Point** with components satisfying the guard. If the record contains a null component causing the subpattern not to match, the **case Address address** branch can handle it.

Record patterns are suitable for reading immutable, nested data. If multiple business steps are needed, extract them into methods rather than nesting too many pattern levels in a single label.

## 9. Limitations with Generic Types and Other Types

Pattern switch uses Java's type system and obeys the constraints of generic types, type erasure, and pattern applicability.

### 9.1. Checking List with a Wildcard

For a value with static type **Object**, a **List** can be recognized using a wildcard:

~~~java
static int sizeOf(Object input) {
    return switch (input) {
        case null -> 0;
        case List<?> items -> items.size();
        case String text -> text.length();
        default -> 1;
    };
}
~~~

Do not write **case List<String> items** to check whether an **Object** is a list of strings: Java cannot verify the **String** type argument at runtime that way due to type erasure.

If you need to validate that each element is a String, use **List<?>** and check each element:

~~~java
static boolean isStringList(Object input) {
    if (!(input instanceof List<?> items)) {
        return false;
    }

    for (Object item : items) {
        if (!(item instanceof String)) {
            return false;
        }
    }

    return true;
}
~~~

This is a clear approach when data comes from a source whose element types are unknown.

### 9.2. Primitive Patterns in Java 27 Are Preview

In Java 27, **JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)** remains in preview.

| Case | Status in Java 27 |
|---|---|
| **case String s**, **case Integer n** in a switch on **Object** | Official |
| **case Point(int x, int y)** where **Point** is a record with **int** components | Official |
| **case null**, **when** guards, exhaustiveness checks on sealed types | Official |
| Extending switch to primitive **long**, **float**, **double**, **boolean** selectors | Preview — JEP 532 |
| Top-level primitive patterns per JEP 532 | Preview — JEP 532 |

Preview features may change in future Java releases and require dedicated compile/run options. In regular programs requiring stable source code, prefer the official examples used in this lesson.

## 10. Colon case Syntax and Fall-Through Risks

Java still supports statement groups after **case ... :** labels. With pattern variables, this style requires care because one branch cannot be allowed to fall through into another branch and use an uninitialized pattern variable.

Example with explicit **break**:

~~~java
static void print(Object input) {
    switch (input) {
        case String text:
            System.out.println(text);
            break;

        case Integer number:
            System.out.println(number);
            break;

        case null:
            System.out.println("No data");
            break;

        default:
            System.out.println("Other");
    }
}
~~~

If **break** is omitted between branches with pattern variables, the code may be rejected at compile time because control flow could enter a branch containing an uninitialized variable. For new code, prefer arrow **->** labels to clearly express that each branch is an independent handling path.

### 10.1. Do Not Confuse break, return, and yield

| Keyword | Role |
|---|---|
| **break** | Exits the enclosing switch statement or appropriate loop |
| **return** | Exits the current method |
| **yield** | Supplies a value from a block branch of a switch expression |
| **throw** | Throws an exception; can be used in branches of both statements and expressions |

Example of a branch throwing an exception in a switch expression:

~~~java
static int requirePositive(Object input) {
    return switch (input) {
        case Integer number when number > 0 -> number;
        case Integer number ->
            throw new IllegalArgumentException("Value must be positive: " + number);
        case null ->
            throw new IllegalArgumentException("Missing value");
        default ->
            throw new IllegalArgumentException("Not an Integer");
    };
}
~~~

## 11. Practical Example: Routing Order Processing Requests

A system receives requests to create or cancel an order. Each request is modeled as a **record** implementing a common **sealed interface**. A pattern switch classifies the request, extracts the needed data, and validates conditions.

Complete example, saved in **OrderRouter.java**:

~~~java
public class OrderRouter {

    sealed interface OrderRequest permits Create, Cancel {}

    record Create(String product, int quantity) implements OrderRequest {}

    record Cancel(long orderId) implements OrderRequest {}

    static String handle(OrderRequest request) {
        return switch (request) {
            case null ->
                "Missing request";

            case Create(String product, int quantity)
                    when product != null && !product.isBlank() && quantity > 0 ->
                "Create order: " + quantity + " x " + product;

            case Create create ->
                "Invalid create order request";

            case Cancel(long orderId) when orderId > 0 ->
                "Cancel order #" + orderId;

            case Cancel cancel ->
                "Invalid order ID to cancel";
        };
    }

    public static void main(String[] args) {
        System.out.println(handle(new Create("Java Book", 2)));
        System.out.println(handle(new Create("", 0)));
        System.out.println(handle(new Cancel(101)));
        System.out.println(handle(new Cancel(-1)));
        System.out.println(handle(null));
    }
}
~~~

Run with JDK 27:

~~~bash
javac OrderRouter.java
java OrderRouter
~~~

Output:

~~~text
Create order: 2 x Java Book
Invalid create order request
Cancel order #101
Invalid order ID to cancel
Missing request
~~~

This problem combines several mechanisms:

- **sealed interface OrderRequest** restricts the set of data variants to **Create** and **Cancel**.
- **record Create** and **record Cancel** provide clearly structured data.
- **case Create(String product, int quantity)** and **case Cancel(long orderId)** use record patterns to extract components.
- **when** checks business conditions after the pattern matches.
- **case Create create** and **case Cancel cancel** handle cases where data fails the guard.
- **case null** distinguishes an absent request.
- No **default** is needed because all permitted subtypes are covered by branches.

This is an example of data-shape-based dispatch. If the system adds a new subtype, such as **Update**, the sealed hierarchy must be updated and new handling branches considered upon recompilation.

### 11.1. When Should You Choose Polymorphism Over switch?

Pattern switch fits well when an operation must handle multiple variants of a **shared data model**, especially when the application owns a sealed set of variants.

If each object is responsible for its own behavior and subtypes are frequently added independently, ordinary polymorphic methods on an interface/class may be a better fit. Avoid creating long, duplicated switches scattered across the codebase. You can place the classification operation in a single method for easier testing and maintenance.

## 12. Common Errors and Misconceptions

| Error or Misconception | Consequence or Resolution |
|---|---|
| Placing **case CharSequence** before **case String** | **String** is dominated, causing a compilation error; place specific cases first. |
| Placing **case Integer number** before **case 0** on an applicable selector | The constant **0** can be covered by the pattern; place constants before type patterns. |
| Assuming **default** automatically catches **null** | **null** still leads to **NullPointerException** if there is no **case null**. |
| Combining **case null, String s** | Invalid; handle null separately or combine **case null, default**. |
| Forgetting a branch for other types in a switch expression | Compilation fails because the switch is not exhaustive. |
| Using **case List<String>** for an **Object** | Generic type arguments cannot be verified at runtime; use **List<?>** and validate elements if needed. |
| Using a pattern variable in a different case | The variable is out of scope; only use it in the guard and matching branch. |
| Placing **case String s** before **case String s when ...** | The guarded branch below is dominated; move the guarded branch earlier. |
| Assuming a record pattern always matches when the record has a null component | A subpattern may fail to match; add a fallback branch if data can contain null. |
| Using **:** and allowing control to fall through into another pattern branch | Can cause an error due to an uninitialized pattern variable; prefer **->**. |
| Using **break** to return a value from a switch expression | Inside a switch expression block, use **yield**. |
| Treating **long/double/boolean** selectors as stable features | The corresponding extensions are still preview in Java 27 (JEP 532). |
| Adding **default** to every sealed switch | Can hide subtype additions when you want the compiler to remind you to update branches; only add it intentionally. |

## 13. Key Takeaways

- Pattern matching in **switch** has been an official feature since Java 21 (JEP 441) and remains applicable in Java 27.
- **Type patterns** allow checking types and declaring properly typed variables directly in **case** branches.
- **when** adds a condition; the guard is only evaluated after the pattern matches.
- Cases are evaluated in order; an earlier general label can **dominate** a later specific label and cause a compilation error.
- **case null** handles null values; a standalone **default** does not replace it.
- Switch expressions must always be **exhaustive**; enhanced switch statements with patterns must also be exhaustive.
- **Sealed types** and **enums** allow the compiler to prove exhaustiveness without default in many cases.
- **Record patterns** (JEP 440) can extract components directly, including when records are nested.
- **yield** produces a value from a switch expression block; arrow **->** labels prevent fall-through.
- Primitive pattern extensions and switching on certain primitive selectors remain **JEP 532 Fifth Preview** in Java 27; do not confuse them with the official features.

## References

- [Oracle Java SE 27 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html)
- [Oracle Java SE 27 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html)
- [Oracle Java SE 27 — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html)
- [Java Language Specification, Java SE 27 — §14.11 switch Statements, §14.30 Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html)
- [Java Language Specification, Java SE 27 — §15.28 switch Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html)
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [Oracle Java SE 27 — Java Language Changes by Release (JEP 532 preview status)](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
