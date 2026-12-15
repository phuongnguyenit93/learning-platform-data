# Using Record Patterns in `instanceof` Expressions

In Java 21, a **record pattern** lets you test whether a value belongs to an expected record type and extract the record's components directly inside an `instanceof` expression. This style keeps the type check and data deconstruction in one place, reducing intermediate variables and separate accessor calls.

Record patterns are a standard feature in Java 21, so they can be used with a standard Java 21 compiler configuration without enabling preview features. The following content focuses on `instanceof`, from simple records to nested records and `null` handling.

## 1. What Problem Do Record Patterns Solve?

Suppose an application has a record representing coordinates:

```java
record Point(int x, int y) {}
```

With conventional type checking, the program needs to test the object, keep a record reference, and then read each component:

```java
if (value instanceof Point point) {
    int x = point.x();
    int y = point.y();
    System.out.println("x=" + x + ", y=" + y);
}
```

A record pattern lets you write the structure to match directly:

```java
if (value instanceof Point(int x, int y)) {
    System.out.println("x=" + x + ", y=" + y);
}
```

In this example, `Point(int x, int y)` both tests whether the value is a matching `Point` and creates two pattern variables `x` and `y` containing the corresponding component values. If the pattern matches, these variables are usable inside the `if` body.

## 2. Syntax and How It Works

General structure:

```java
expression instanceof RecordType(componentPattern1, componentPattern2, ...)
```

Where:

- `expression` is the value to test, usually having a broad reference type such as `Object` or an interface.
- `RecordType` must be a record type.
- The component patterns appear in the exact declaration order of the components in the record header.
- The number of component patterns must equal the number of components in the record.
- Each component pattern can be a type pattern, a `var` pattern, or a nested record pattern.

Example:

```java
record User(String username, int age) {}

static void inspect(Object value) {
    if (value instanceof User(String username, int age)) {
        System.out.println(username + " is " + age + " years old");
    }
}
```

`User` declares two components in the order `username`, `age`, so the pattern must also list them in that order. The pattern does not use component names to find positions; position in the list determines which component is deconstructed.

During evaluation, Java determines whether the value is compatible with the record type, then retrieves the component values via their corresponding accessors and tests each component pattern. If any component pattern does not match, the entire record pattern does not match. The record's accessors are invoked during deconstruction; if the record defines a custom accessor, that accessor's logic is also executed.

A record pattern only deconstructs an existing value. It does not create a new record, does not invoke a constructor, and does not compare components against fixed constant values.

## 3. Using `instanceof` with Simple Records

Create `RecordPatternDemo.java`:

```java
record Point(int x, int y) {}

public class RecordPatternDemo {
    static String describe(Object value) {
        if (value instanceof Point(int x, int y)) {
            return "Point(" + x + ", " + y + ")";
        }

        return "Value is not a Point";
    }

    public static void main(String[] args) {
        Object first = new Point(3, 4);
        Object second = "Java 21";

        System.out.println(describe(first));
        System.out.println(describe(second));
    }
}
```

Compile and run with JDK 21:

```shell
javac --release 21 RecordPatternDemo.java
java RecordPatternDemo
```

Output:

```text
Point(3, 4)
Value is not a Point
```

On the first call, the value is a `Point`, so the pattern matches and the program extracts `x = 3`, `y = 4`. On the second call, the value is a string, so the `instanceof` expression returns `false` and the program takes the remaining branch.

If you want the compiler to infer component types from the record declaration, you can use `var`:

```java
if (value instanceof Point(var x, var y)) {
    System.out.println(x + y);
}
```

With `Point`, the inferred type of `x` and `y` is `int`. Use explicit types like `int x` when you want to show the data type clearly at the point of use; use `var` when component types are already clear from the record and you want to keep the pattern concise.

## 4. Scope of Pattern Variables

Variables declared in a record pattern follow the flow-scoping rules of pattern matching. They can only be used at locations where the compiler determines that the pattern has matched.

For example, you can use the components immediately in a subsequent condition of the `&&` operator:

```java
if (value instanceof Point(int x, int y) && x >= 0 && y >= 0) {
    System.out.println("Point is in the first quadrant or on an axis");
}
```

The expressions checking `x` and `y` are evaluated only after the record pattern matches, so both variables hold valid values at that point.

You can also use a negated condition to exit early:

```java
static int manhattanDistance(Object value) {
    if (!(value instanceof Point(int x, int y))) {
        throw new IllegalArgumentException("Expected Point");
    }

    // After the throw branch, execution continues only when the pattern matched.
    return Math.abs(x) + Math.abs(y);
}
```

After the `if` statement, the compiler knows that every remaining execution path has passed the `instanceof` check; therefore, `x` and `y` can be used in the rest of the method.

A pattern variable cannot be used in a place where the pattern might not have matched. For instance, do not place a use of `x` in a conditional branch that could execute when the `instanceof` expression evaluates to `false`.

## 5. Deconstructing Nested Records

A record pattern can nest another record pattern to drill into nested data structures. This is useful when one record contains another record.

```java
record Address(String city, String country) {}
record Person(String name, Address address) {}

static String describePerson(Object value) {
    if (value instanceof Person(
            String name,
            Address(var city, var country))) {
        return name + " lives in " + city + ", " + country;
    }

    return "Not a Person with a matching Address";
}
```

The outer pattern tests `Person` and extracts its two components. The nested pattern `Address(var city, var country)` continues by checking whether the `address` component is a matching `Address` and then extracting `city` and `country`.

Component patterns are tested from left to right. If `value` is not a `Person`, or if the `address` component does not match the `Address(...)` record pattern, the entire `instanceof` expression returns `false` and the `if` body does not run.

You can nest multiple levels if the data structure requires it, though you should keep patterns readable. For overly deep structures or many optional components, splitting into separate checks often makes error handling and missing values clearer.

## 6. Handling `null` in Record Patterns

`instanceof` does not match `null`. Therefore, if the tested variable is `null`, the record pattern returns `false` and no pattern variables are brought into scope.

```java
Object value = null;

if (value instanceof Point(int x, int y)) {
    // Does not run when value is null.
}
```

For reference components, distinguish between a type pattern and a `var` pattern:

- A type pattern like `String name` matches only when the component holds a value compatible with `String`; a `null` component does not match if the pattern is narrower, whereas an unconditional type pattern matches `null`.
- A `var` pattern accepts the component value without requiring an additional type check, even when the value is `null`.
- A nested record pattern does not match if the component to be deconstructed is `null`.

Suppose a person's address may not have been provided. You can capture the component with `var` and then check for null separately:

```java
record Address(String city, String country) {}
record Person(String name, Address address) {}

static String describePerson(Object value) {
    if (value instanceof Person(var name, var address)) {
        if (address == null) {
            return name + " has not provided an address";
        }

        return name + " lives in " + address.city();
    }

    return "Not a Person";
}
```

Here, `var address` has the inferred type `Address` and can still receive `null`. After checking for null, the program can safely call the accessor. If `Address(var city, var country)` were used directly in the nested pattern, the case `address == null` would cause the entire pattern not to match.

For nullable components, choose a style that clearly expresses your intent: use nested deconstruction when the component is expected to be present; use `var` and check separately when the component is optional.

## 7. Comparing Type Patterns and Record Patterns

Both styles are valid in Java 21 but serve different needs:

| Style | Result on Match | When to Use |
|---|---|---|
| `value instanceof Point point` | Produces variable `point` referencing the entire record | Need to pass the record to another method or use multiple accessors in different places |
| `value instanceof Point(int x, int y)` | Provides component variables `x` and `y` directly | Only need specific components in the current branch |
| `value instanceof Person(var name, Address(var city, var country))` | Deconstructs both the outer and nested records | Need to process data inside nested record structures |

Record patterns do not make traditional type patterns obsolete. Choose the style based on the data you need. If you need to keep the whole object, bind a record variable; if you need the components for immediate processing, a record pattern clarifies the expected structure.

## 8. Common Errors and How to Fix Them

| Issue | Cause | Solution |
|---|---|---|
| Does not compile when using a record pattern | Using a compiler older than Java 21 or targeting a release lower than 21 | Check `javac --version` and configure the release level to 21 |
| Component pattern count mismatch | The pattern lists fewer or more components than the record header | Check the order and count of components in the record declaration |
| Wrong component type | Type pattern is incompatible with the declared component type | Use the exact type or `var` so the compiler infers it |
| `if` body does not run even though object is a record | A component pattern did not match, or the tested value is `null` | Inspect the types and values of each component; pay attention to nested record patterns |
| Pattern variable not recognized | Variable used outside its flow-scoping range | Use the variable only in branches where the compiler guarantees the pattern has matched |
| Nested record fails to match when component is missing | Component uses a nested record pattern while its actual value is `null` | Capture the component with `var`, check for null, and then deconstruct further |

Another error is using a record pattern on an ordinary class that happens to have record-like getters. A record pattern requires the tested type to be a record; an ordinary class does not become a record simply by having similar accessor methods.

In Java 21 code without preview enabled, do not use `_` as an unnamed pattern to ignore a component. If you need to receive a component without using its value, give it a suitable variable name, such as `var ignoredValue`. Unnamed patterns and variables are not yet a finalized feature in Java 21.

## 9. Checklist When Using Record Patterns with `instanceof`

- The type used in the record pattern is actually a record.
- The number and order of component patterns match the record declaration.
- Each component's pattern type is compatible with its corresponding component type.
- Pattern variables are used only within the scope where the pattern is guaranteed to have matched.
- Handling for `null` input values or reference components has been decided.
- For nested records, deconstruct directly only when the nested component is expected to have a value.
- Record accessors do not contain unexpected side effects because they are invoked during deconstruction.
- The project compiles targeting Java 21; record patterns do not need preview options.

Record patterns in `instanceof` let a program check a type and extract record data in a single expression. When combining type patterns, `var` patterns, and nested record patterns appropriately, Java 21 code can clearly express data structures while keeping null checks and variable scope easy to follow.
