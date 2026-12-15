# Reviewing record as a foundation for using Record Patterns

In Java 21, `record` is a class kind designed to represent data according to a declared structure. Record Patterns leverage that exact structure to check whether a value belongs to the desired record type, while extracting its data components into variables. Therefore, before using Record Patterns, it is necessary to understand how records are declared, how constructors and accessors work, and the limitations of records in data modeling.

Records were introduced into Java as a standard feature in Java 16. **Record Patterns are a standard feature in Java 21**, usable in `instanceof` expressions and `switch` without enabling preview mode. This article uses the finalized Java 21 syntax and focuses on practices that remain appropriate today.

## 1. What is a record?

A record is a special kind of class used to describe data using a list of components (record components). From that concise declaration, the compiler automatically generates basic members such as storage fields, the canonical constructor, accessors, `equals()`, `hashCode()`, and `toString()`.

Example:

```java
public record Product(String code, String name, int price) {
}
```

The declaration above describes a `Product` with three components: `code`, `name`, and `price`. When instantiating an object:

```java
Product product = new Product("P-100", "Keyboard", 850_000);

System.out.println(product.code());
System.out.println(product.name());
System.out.println(product.price());
```

The methods `code()`, `name()`, and `price()` are automatically generated accessors. Accessor names match the component names, without the `get` prefix from the JavaBeans convention. The canonical constructor receives values in the exact order in which the components are declared.

If no validation or additional processing is needed, a record can consist of just a single-line declaration. This is a clear representation for data whose object identity is determined primarily by its component values.

## 2. What Java generates for a record

Given the declaration:

```java
public record Point(int x, int y) {
}
```

The compiler generates members equivalent in usage to the following:

| Member | Role |
|---|---|
| Fields `private final int x`, `private final int y` | Store the values of the record components |
| Constructor `Point(int x, int y)` | Initialize the record from input values |
| `int x()` and `int y()` | Return the value of each component |
| `equals(Object)` | Compare based on the record components |
| `hashCode()` | Compute a hash code based on the record components |
| `toString()` | Produce a string representing the record name and its components |

This is a description of the behavior specified by the language, not source code that the developer needs to write manually. Component fields are `private final`; external code accesses values through the accessors.

Example of comparison:

```java
Point first = new Point(3, 5);
Point second = new Point(3, 5);

System.out.println(first.equals(second)); // true
System.out.println(first);                // Point[x=3, y=5]
```

Two distinct objects can still be equal according to `equals()` if their corresponding components are equal. This is useful when a record represents coordinates, a time range, configuration, or a structured data value.

## 3. Constructors and data validation

A record has a canonical constructor whose parameter list matches the order and types of the record components. You can let the compiler generate the constructor automatically or declare it yourself to control initialization.

### Compact constructor

A compact constructor lets you validate or normalize parameters without rewriting the parameter list and field assignments:

```java
import java.util.Objects;

public record Customer(String name, int age) {
    public Customer {
        Objects.requireNonNull(name, "name must not be null");
        name = name.strip();

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name must not be empty");
        }
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

In a compact constructor, `name` and `age` are implicit parameters. You can validate or reassign parameters to normalize values. After the constructor body finishes normally, Java automatically assigns the final parameter values to the corresponding fields. Therefore, do not write `this.name = name` or `this.age = age` inside a compact constructor.

If you need to write out the parameter list explicitly and assign fields yourself, you can declare a full canonical constructor:

```java
public record Range(int start, int end) {
    public Range(int start, int end) {
        if (start > end) {
            throw new IllegalArgumentException("start must not exceed end");
        }
        this.start = start;
        this.end = end;
    }
}
```

Both declaration styles serve the same purpose: ensuring every created record instance satisfies the defined data invariants.

## 4. Are records immutable?

Records have `final` component fields, so after an object is initialized, the reference or primitive values stored in those fields cannot be replaced. However, this **does not mean deep immutability**.

Example:

```java
import java.util.List;

public record Team(String name, List<String> members) {
}
```

The `members` field cannot be reassigned to another list through the reference inside the record after initialization. However, if the original list is mutable, the contents of the list can still change:

```java
var names = new java.util.ArrayList<>(List.of("An", "Binh"));
Team team = new Team("Platform", names);

names.add("Chi");
System.out.println(team.members()); // [An, Binh, Chi]
```

If the data model needs to protect the list from external modification, an unmodifiable copy can be created in the compact constructor:

```java
import java.util.List;
import java.util.Objects;

public record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name);
        members = List.copyOf(members);
    }
}
```

`List.copyOf` creates an unmodifiable list and decouples the list structure from the input source. If the elements inside are mutable objects, copying the list still does not automatically create a deep copy of each element. You must further design the component types if deep immutability is required.

Record Patterns read values through the record's accessors. Therefore, data components should be designed to be meaningful and have stable accessor behavior; a record should not be treated as a guarantee that the entire internal object graph is immutable.

## 5. What kinds of data are records suited for?

Records are well suited when the data structure is well-defined and the values of the components are what matter most when comparing objects. Some common use cases:

- Coordinate values, time ranges, numeric intervals, or units of measurement.
- Input and output data of a business operation.
- Query results or intermediate data with a clear structure.
- Configuration information created once and passed through multiple processing layers.
- Nested components within a larger data model.

Example:

```java
public record Address(String city, String country) {
}

public record Employee(String id, String name, Address address) {
}
```

`Employee` contains another record, `Address`. This nested structure is useful when using Record Patterns to extract employee and address information within the same pattern expression.

Records are not the default choice for every class. If an object needs to change state over its lifecycle, needs to inherit from another base class, or has an identity and lifecycle independent of its values, a regular class is usually more appropriate. A record is always a `final` class, extends `java.lang.Record` directly, and cannot extend another class; however, a record can implement interfaces and declare methods.

A record can declare instance methods, static methods, static fields, and additional constructors. A record cannot declare extra instance fields beyond its record components. If a record is declared inside another class, it is implicitly `static`.

## 6. How do Record Patterns work in Java 21?

A Record Pattern lets you test a record object and deconstruct its components into pattern variables. Instead of checking the type, casting, and then calling each accessor, you can describe the structure to match directly in the pattern.

Example with `Point`:

```java
public record Point(int x, int y) {
}

static String describe(Object value) {
    if (value instanceof Point(int x, int y)) {
        return "x=" + x + ", y=" + y;
    }
    return "Not a point";
}
```

In the expression `value instanceof Point(int x, int y)`:

1. Java checks whether the value is a matching `Point`.
2. If it matches, the component accessors are invoked to obtain `x` and `y`.
3. The extracted values are assigned to the pattern variables `x` and `y` within the scope of the matching branch.

The types of the pattern variables are inferred from the record component types. In the example above, `x` and `y` have type `int`. The variable names in the pattern are chosen by the author; they do not have to match the record component names.

A Record Pattern does not create a new record object and does not compare the entire object with `equals()`. It checks the record type and then extracts the component values to continue matching subpatterns.

## 7. Using Record Patterns in switch

Java 21 allows using Record Patterns in `switch` case labels. You can combine a record pattern with a `when` guard to check additional conditions on the pattern variables.

```java
public record Customer(String name, int age) {
}

static String classify(Object value) {
    return switch (value) {
        case null -> "No customer";
        case Customer(String name, int age) when age >= 18 ->
            name + " is an adult";
        case Customer(String name, int age) ->
            name + " is under 18";
        default -> "Unsupported value";
    };
}
```

Case labels are evaluated in order. The guarded case is placed before the more general case so that adult objects are handled in the proper branch. `case null` explicitly handles a `null` value; without this label, switching on a `null` selector throws `NullPointerException`.

In `instanceof`, a `null` value does not match a record pattern. For nullable data, `null` must be handled separately before using deconstructed values.

## 8. Deconstructing nested records

A record component can itself be a record. Record Patterns allow nesting patterns to access multi-level structures in a single expression.

```java
public record Address(String city, String country) {
}

public record Employee(String id, String name, Address address) {
}

static String describe(Object value) {
    if (value instanceof Employee(
            String id,
            String name,
            Address(String city, String country))) {
        return name + " (" + id + ") works in " + city + ", " + country;
    }
    return "Not an employee";
}
```

The outer pattern checks `Employee`, while the inner nested pattern checks and deconstructs `Address`. If `address` is `null`, the nested record pattern does not match and the `if` branch is not executed. This deconstruction style expresses the data structure directly at the point of processing, which is especially helpful for query results or data models with multiple nested components.

You can use `var` in component positions so the compiler infers the types:

```java
if (value instanceof Employee(var id, var name, var address)) {
    System.out.println(name + " - " + address);
}
```

When you need to show a deep structure clearly or want explicit type control at each level, you can write the types explicitly as in the previous example. Choose the style that makes it easiest for readers to understand what data is being extracted.

## 9. Key points when designing records for Record Patterns

Record Patterns work most effectively when records have a clear data structure, meaningful component names, and accessors that return values consistent with the published model. When designing, pay attention to:

1. **Choose meaningful components:** include in a record only the values that genuinely describe its data state.
2. **Use clear component names:** good names make patterns like `Employee(var id, var name, Address(var city, var country))` easy to read.
3. **Protect invariants:** use compact constructors to validate or normalize inputs; copy collections when needed to prevent external structural mutation.
4. **Understand shallow immutability:** `final` protects the component reference, not automatically the mutable object being referenced.
5. **Handle null intentionally:** especially with nested records or input data that is not fully guaranteed.
6. **Keep accessors stable:** Record Patterns retrieve data through accessors, so customized accessors must preserve the component's intended semantics.
7. **Choose the right type:** use records for structured data and regular classes for objects that require mutable state, class inheritance, or distinct identity.

## 10. Summary

Records provide a concise way to declare data with `final` components, a canonical constructor, accessors, and automatically generated basic methods. Compact constructors help enforce data validity invariants, while methods and interfaces allow records to participate in application design like other Java types within the scope supported by records.

In Java 21, Record Patterns use the record structure to check types and extract components into pattern variables. They can be used with `instanceof`, `switch`, `when` guards, and nested records. Understanding records, accessors, constructors, `null`, and shallow immutability helps you design data models that are readable, safe, and well suited for Record Patterns.

## References

- [JEP 395: Records](https://openjdk.org/jeps/395) — specification for the records feature finalized in Java 16.
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — Record Patterns finalized in Java 21.
- [Java Language Specification, Java SE 21 — Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10) — language rules for record classes.
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30) — pattern syntax and semantics in Java 21.
