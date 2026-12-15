# Type Checking and Extracting Components in a Single Match

A record pattern lets you test whether a value belongs to a record type while extracting the record's components into variables for immediate use. Instead of checking the type, casting, and calling each accessor one by one, you describe the structure to match directly in a single pattern.

In Java 21, Record Patterns are a standard feature under JEP 440. They can be used in `instanceof` expressions and combined with pattern matching for `switch` without enabling preview features. This lesson focuses on the standardized Java 21 syntax.

## From Type Checking to Component Extraction

Suppose you have a record representing coordinates:

```java
record Point(int x, int y) { }
```

If you only need to check the type and keep the whole object, a type pattern is enough:

```java
static void describe(Object value) {
    if (value instanceof Point point) {
        System.out.println(point.x() + ", " + point.y());
    }
}
```

If you need both components, a record pattern performs the type check and extracts the components in the same expression:

```java
static void describe(Object value) {
    if (value instanceof Point(int x, int y)) {
        System.out.println("x = " + x + ", y = " + y);
    }
}
```

With `Point(int x, int y)`, Java performs the following steps:

1. Check whether `value` is an instance of `Point`.
2. Call the accessor for the first component and match the result against the pattern `int x`.
3. Call the accessor for the second component and match the result against the pattern `int y`.
4. Only when the entire pattern matches are the variables `x` and `y` initialized and available in the `if` branch.

The component list must follow the exact declaration order in the record. Given `record Point(int x, int y)`, `Point(int x, int y)` is in the right order; a record pattern does not select components by name and does not allow swapping the positions of two components.

| Syntax | Result |
|---|---|
| `value instanceof Point p` | Checks the type and holds the object in variable `p` |
| `value instanceof Point(int x, int y)` | Checks the type, calls accessors, and extracts both components into `x` and `y` |
| `value instanceof Point(var x, var y)` | Same behavior, while letting the compiler infer the type of each variable |

A record pattern applies only to record classes. For an ordinary class not declared as a record, you cannot use the `SomeClass(...)` syntax to extract its fields or properties.

## Component Types and `var`

The type in each pattern position must be compatible with the corresponding component type. You can write explicit types to make the data clear:

```java
record Employee(String name, int level, boolean active) { }

static void printEmployee(Object value) {
    if (value instanceof Employee(String name, int level, boolean active)) {
        System.out.println(name + " - level " + level);
        System.out.println("Active: " + active);
    }
}
```

Or use `var` so the compiler infers the types from the record declaration:

```java
static void printEmployee(Object value) {
    if (value instanceof Employee(var name, var level, var active)) {
        // name has type String, level has type int, active has type boolean
        System.out.println(name + " - level " + level);
    }
}
```

`var` in a component pattern does not discard type information. It takes the component type declared in the record, so the compiler still performs type checking when the variables are used.

A record pattern must include one pattern for each component in exact order. If you do not need a component's value, you can name a variable such as `var ignored` and leave it unused. This syntax still extracts and matches the component; Java 21 does not have a stable `_` wildcard to omit a component in a record pattern.

## Extracting Data from Nested Records

A component of a record can be another record. You can place a record pattern inside another record pattern to drill down into the data structure without writing multiple type checks and accessor calls.

```java
record Address(String city, String district) { }
record Customer(String name, Address address) { }

static void printCustomer(Object value) {
    if (value instanceof Customer(
            String name,
            Address(var city, var district))) {
        System.out.println("Customer: " + name);
        System.out.println("Address: " + district + ", " + city);
    }
}
```

The pattern `Customer(...)` checks the outer object. The `address` component is then tested and extracted with `Address(...)`. If all levels match, the variables `name`, `city`, and `district` can be used directly inside the `if` branch.

You can combine record patterns with type patterns at each level. For example, suppose the `SearchResult` record has an `Object value` component and should only be processed when that component is a `Customer`:

```java
record SearchResult(String source, Object value) { }

static void inspect(Object input) {
    if (input instanceof SearchResult(
            var source,
            Customer(String name, var address))) {
        System.out.println("Source: " + source);
        System.out.println("Customer: " + name);
        System.out.println("Address value: " + address);
    }
}
```

In this example, the `Customer(...)` pattern both checks whether the `value` component is a `Customer` and extracts the components of `Customer`.

## Record Patterns with Generic Records

Record patterns support records with type parameters. You can specify the type arguments explicitly or let the compiler infer them from the static type of the tested expression.

```java
record Box<T>(T value) { }

static void printTextBox(Box<String> box) {
    if (box instanceof Box<String>(String text)) {
        System.out.println(text.toUpperCase());
    }
}
```

Because `box` has type `Box<String>`, the compiler can also infer the type argument and the component type:

```java
static void printTextBox(Box<String> box) {
    if (box instanceof Box(var text)) {
        // text is inferred as String
        System.out.println(text.toUpperCase());
    }
}
```

Type inference also applies to nested record patterns. However, the pattern must still satisfy Java's type compatibility rules. You cannot use a specific parameterized type if the check would require an unchecked conversion. For instance, given a raw-type variable `Box`, you cannot safely assert that its component is a `String` merely by writing `Box<String>(String text)`.

## Using Record Patterns in `switch`

Java 21 finalized pattern matching for `switch` under JEP 441. As a result, each branch can test a record type and extract its corresponding components.

```java
record Point(int x, int y) { }

static String classify(Object value) {
    return switch (value) {
        case Point(int x, int y) when x == 0 && y == 0 -> "origin";
        case Point(int x, int y) when x == y -> "diagonal";
        case Point(int x, int y) -> "point";
        case null -> "null";
        default -> "other value";
    };
}
```

Each `case Point(...)` branch both confirms the record type and extracts its components. The `when` clause is a pattern guard in `switch`; it runs only after the record pattern matches. In an `if` statement, you can combine a pattern with the `&&` operator to check a similar condition:

```java
if (value instanceof Point(int x, int y) && x == y) {
    System.out.println("Point lies on the diagonal y = x");
}
```

Place specific branches before general branches. For example, `case Point(var x, var y)` matches every non-null `Point`, so placing it before a narrower `Point(...)` branch causes the compiler to report the later branch as unreachable. A guarded pattern such as `when x == y` matches only when the condition is true, so a general `Point(...)` branch can be placed after it to handle the remaining cases.

## Scope of Pattern Variables

Variables declared in a record pattern can only be used where the compiler determines that the pattern has matched. In an `if` statement, they are in scope inside the success branch and on the right-hand side of `&&` when the left-hand side has confirmed the pattern.

```java
static int sumIfPoint(Object value) {
    if (!(value instanceof Point(int x, int y))) {
        return 0;
    }

    // The non-matching branch returned, so x and y are initialized here.
    return x + y;
}
```

In a `switch`, the variables of a record pattern are in scope only within the guard and the body of the corresponding branch. You cannot use `x`, `y`, or another branch's component variables inside a different `case` branch.

## Handling `null`

A top-level record pattern does not match `null`:

```java
Object value = null;

if (value instanceof Point(int x, int y)) {
    // Does not run when value is null.
}
```

With `switch`, if the selector is `null`, a `case null` branch is needed to handle it. The `default` branch does not automatically match `null`; if `case null` is omitted, switching on a null value throws `NullPointerException`.

For reference-type components, pay attention to null at each level. `var` can accept a null value, whereas a nested record pattern does not match a null component. For example:

```java
record Customer(String name, Address address) { }

static void inspectAddress(Object value) {
    if (value instanceof Customer(String name, var address)) {
        if (address == null) {
            System.out.println(name + " has no address yet");
        } else if (address instanceof Address(var city, var district)) {
            System.out.println(district + ", " + city);
        }
    }
}
```

In `Customer(String name, var address)`, `var address` also accepts the case where the component is null. This style is useful when an application allows optional components. Conversely, `Customer(String name, Address(var city, var district))` requires the `address` component to be a non-null `Address` for the nested pattern to match.

A type pattern that uses the exact declared type of the component or a compatible supertype can be an unconditional pattern and will still match when the component's value is null. If a narrower type than the component's declared type is used, a null value cannot pass that type check. Therefore, do not assume that every component in a record pattern is non-null by default; identify which components may be null and check accordingly.

## Key Points to Remember in Practice

| Situation | Behavior |
|---|---|
| Outer value is not the named record type | Pattern does not match |
| Outer value is `null` | Record pattern does not match |
| A component does not match its corresponding pattern | Entire record pattern does not match |
| Nested component tested by a record pattern has value `null` | Nested pattern does not match |
| All patterns at every level match | Pattern variables are initialized |
| Record accessor throws an exception when invoked | Matching terminates with `MatchException`, preserving the original exception as cause |

A record pattern extracts components through the corresponding accessor methods, in the order the components are declared. If a record defines an explicit accessor, that accessor's logic is still executed during matching. Therefore, accessors should return stable component data and avoid side effects; do not rely on record patterns to bypass accessor logic.

A record pattern also does not create a copy of the record and does not mutate the original object. Pattern variables simply receive the values returned by the accessors for subsequent processing.

A few notes on syntax and versions:

- Record Patterns were finalized in Java 21; compiling Java 21 source code does not require `--enable-preview`.
- Pattern matching for `switch` is also a standard feature starting in Java 21; guards use the `when` keyword.
- Java 21 requires a pattern for each component in exact order. If a value is unused, give it a name such as `var ignored`.
- Do not use a record pattern in the header of an enhanced `for` loop such as `for (Point(int x, int y) : points)`: that syntax is not part of the Record Patterns feature standardized in Java 21.

## Complete Example

The following example combines `instanceof`, nested record patterns, generic record patterns, and pattern matching in `switch`:

```java
public class RecordPatternDemo {
    record Point(int x, int y) { }
    record Address(String city, String district) { }
    record Customer(String name, Address address) { }
    record Box<T>(T value) { }

    static void printPoint(Object value) {
        if (value instanceof Point(int x, int y)) {
            System.out.printf("Point(%d, %d)%n", x, y);
        }
    }

    static void printCustomer(Object value) {
        if (value instanceof Customer(
                String name,
                Address(var city, var district))) {
            System.out.println(name + " lives in " + district + ", " + city);
        }
    }

    static void printBox(Box<String> box) {
        if (box instanceof Box(var text)) {
            System.out.println(text.toUpperCase());
        }
    }

    static String describe(Object value) {
        return switch (value) {
            case Point(int x, int y) when x == 0 && y == 0 -> "Origin";
            case Point(int x, int y) when x == y -> "Diagonal point";
            case Point(int x, int y) -> "Point: " + x + ", " + y;
            case Customer(String name, var address) -> "Customer: " + name;
            case null -> "No value";
            default -> "Unsupported value";
        };
    }

    public static void main(String[] args) {
        printPoint(new Point(3, 4));
        printCustomer(new Customer(
                "An", new Address("Đà Nẵng", "Hải Châu")));
        printBox(new Box<>("Java 21"));

        System.out.println(describe(new Point(0, 0)));
        System.out.println(describe(null));
    }
}
```

You can compile with JDK 21 using:

```bash
javac --release 21 RecordPatternDemo.java
java RecordPatternDemo
```

No preview flags are needed. When adding this to a Maven or Gradle project, set the target release to 21 and make sure the compiler uses a JDK that supports Java 21.

## Official References

- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [Oracle Java SE 21 — Java Language Changes](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html)
- [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [Java Language Specification, Java SE 21 — Patterns (Section 14.30)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30)
