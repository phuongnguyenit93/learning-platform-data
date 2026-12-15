# Type Patterns for Classes, Interfaces, Records, and Arrays

## Objectives

In Java 21, pattern matching for `switch` became a stable language feature and does not require enabling preview to use. A `case` label can use a **type pattern** to test the runtime type of the selector value and bind that value to a variable of a concrete type. This style handles multiple data types without chains of `instanceof`, manual casts, and nested `if` branches.

Type patterns work with class types, interface types, record types, and array types. Each kind has points to note regarding inheritance relationships, the possibility of an object matching multiple patterns, generics, `case` label ordering, and `null` handling.

## 1. Basic syntax of a type pattern in switch

The general syntax of a type pattern label is:

```java
case Type variable -> expression;
```

`Type` is the reference type to check, and `variable` is the pattern variable that receives the selector value upon a successful match. Example:

```java
class BasicTypeSwitch {
    static String describe(Object value) {
        return switch (value) {
            case String text -> "String: " + text;
            case Number number -> "Number: " + number;
            case null -> "No value";
            default -> "Other data type";
        };
    }
}
```

When `value` is a `String`, the label `case String text` matches and the variable `text` has static type `String`. When the value is an object of `Number` such as `Integer` or `Double`, the label `case Number number` matches and the variable `number` has static type `Number`.

Once a label matches, the switch executes the corresponding rule. With a switch expression, each branch usually returns a value using `->`; with a switch statement, a branch can execute one or more statements. A pattern variable can only be used in the guard and body of the rule that declared it.

## 2. Type patterns for classes

A type pattern with a class matches when the object has a runtime type compatible with the specified class. Inheritance relationships are taken into account: an instance of a subclass also matches a pattern of its superclass.

```java
class ClassPatternExample {
    static String describe(Object value) {
        return switch (value) {
            case Integer integer -> "Integer: " + integer;
            case Number number -> "A numeric type: " + number;
            case String text -> "Text: " + text;
            default -> "Other object";
        };
    }
}
```

`Integer` is a subclass of `Number`, so an `Integer` object can match both patterns. The `Integer` label is placed before `Number` to handle the specific case first. If `case Number number` were placed before `case Integer integer`, the compiler would report an error on the later `Integer` label because every `Integer` already matches `Number`.

The pattern variable has the exact static type written in the pattern. In the example, `integer` has type `Integer`, while `number` has type `Number`. Methods declared on those types can be called without further casting.

## 3. Type patterns for interfaces

An interface is also a reference type and can be used directly in a type pattern. The pattern matches objects whose runtime class implements that interface:

```java
class InterfacePatternExample {
    static String describe(Object value) {
        return switch (value) {
            case CharSequence text -> "Text length: " + text.length();
            case Runnable task -> "A runnable task";
            default -> "Not among supported types";
        };
    }
}
```

`String`, `StringBuilder`, and many other types implement `CharSequence`, so all of them can match `case CharSequence text`. The variable `text` is viewed through the interface contract; code in the rule can call `length()` and other methods declared in `CharSequence`.

### An object can implement multiple interfaces

A class can implement multiple interfaces that have no inheritance relationship with one another. Therefore, an object can sometimes match multiple interface type patterns:

```java
import java.io.Serializable;

class OverlappingInterfacePatterns {
    static String classify(Object value) {
        return switch (value) {
            case Serializable serializable -> "Serializable";
            case Comparable<?> comparable -> "Comparable";
            default -> "Neither of the two interfaces above";
        };
    }
}
```

`String` implements both `Serializable` and `Comparable<String>`. The two interfaces in the example do not have a parent-child relationship, so the compiler cannot conclude that one pattern always covers the other. If an object matches both, the label appearing first is chosen. Order them according to the behavior the application wants to prioritize.

### Generic interfaces and reifiable types

Because Java generics use type erasure, a program cannot directly check all type parameters at runtime. Thus, a type pattern must use a reifiable type. For instance, `List<?>` is valid, whereas `List<String>` is not a reifiable type and cannot be used as an ordinary type pattern:

```java
import java.util.List;

class GenericInterfacePattern {
    static String describe(Object value) {
        return switch (value) {
            case List<?> items -> "Element count: " + items.size();
            default -> "Not a List";
        };
    }
}
```

`List<?>` only asserts that the object is a `List` with an unknown element type. If business logic needs to confirm that all elements are `String`, check each element after matching, or convert the data through an explicit validation step. Do not assume `List<?>` proves the list contains only `String` elements.

## 4. Type patterns for records

A record is a kind of class, so a type pattern can be used to receive the entire record object into a variable:

```java
record Point(int x, int y) {
}

class RecordTypePatternExample {
    static String describe(Object value) {
        return switch (value) {
            case Point point -> "Point(" + point.x() + ", " + point.y() + ")";
            default -> "Not a Point";
        };
    }
}
```

In `case Point point`, the compiler only checks that the value is a compatible `Point` and assigns the full reference to the variable `point`. To read components, the code calls accessors such as `point.x()` and `point.y()`.

If you want to extract components right inside the `case` label, you can use a **record pattern**:

```java
class RecordPatternInSwitchExample {
    static String describe(Object value) {
        return switch (value) {
            case Point(int x, int y) -> "Coordinates: " + x + ", " + y;
            default -> "Not a Point";
        };
    }
}
```

The two approaches serve different purposes:

| Syntax | Matching result |
|---|---|
| `case Point point` | Receives the entire record object via variable `point` |
| `case Point(int x, int y)` | Deconstructs the record and extracts components into `x`, `y` |

Record patterns can nest additional patterns for components. For example, `case Rectangle(Point(int x1, int y1), Point(int x2, int y2))` checks both the outer record and the nested records. If you only need to handle the record as a whole object, the type pattern `Point point` is often simpler and easier to read.

## 5. Type patterns for arrays

Arrays in Java are objects, so array types can be used in type patterns. The pattern checks the runtime type of the array and binds the entire array to a variable:

```java
import java.util.Arrays;

class ArrayTypePatternExample {
    static String describe(Object value) {
        return switch (value) {
            case String[] strings -> "String array: " + Arrays.toString(strings);
            case int[] numbers -> "int array: " + Arrays.toString(numbers);
            case Object[] objects -> "Reference array: " + Arrays.toString(objects);
            case null -> "No array";
            default -> "Not among supported array types";
        };
    }
}
```

The patterns in the example mean:

- `String[] strings` matches an array whose runtime type is `String[]`.
- `int[] numbers` matches a primitive `int[]` array.
- `Object[] objects` matches an array with a reference element type compatible with `Object`.

### Relationship between `String[]`, `Object[]`, and primitive arrays

Reference arrays are covariant: `String[]` is a subtype of `Object[]`. Therefore, `Object[]` can match a `String[]` array object. In the example, `String[]` is placed before `Object[]` to preserve dedicated handling for strings; if the order were reversed, the later `String[]` pattern would be covered by `Object[]`.

Primitive arrays such as `int[]` are not subtypes of `Object[]`, even though every array itself is an object and can be assigned to an `Object` variable. Thus, `int[]` needs its own pattern if you want to work directly with `int` elements.

An array pattern only checks the runtime type of the entire array and binds the array reference to a variable. It is **not an array destructuring pattern** and does not automatically extract individual elements the way a record pattern extracts components. After matching, elements can be accessed by index, loops, or utilities in `java.util.Arrays`.

For example, a variable declared with type `Object[]` can still refer to a `String[]` array:

```java
Object[] values = new String[] {"Java", "21"};

if (values instanceof String[] strings) {
    System.out.println(strings[0]); // Java
}
```

Conversely, if `values` refers to an array created with runtime type `Object[]`, the fact that its current elements are all strings does not make that array match `String[]`.

## 6. `case` label ordering and dominance rules

In a pattern switch, the order of labels is crucial. A broader pattern can cover a narrower pattern. If an earlier label is guaranteed to match every value that a later label could match, the later label is **dominated** and the compiler rejects the switch.

Valid example:

```java
class DominanceExample {
    static String describe(Object value) {
        return switch (value) {
            case null -> "null";
            case Integer integer -> "Integer: " + integer;
            case Number number -> "Number: " + number;
            case String text -> "String: " + text;
            case Object object -> "Object: " + object;
        };
    }
}
```

`Integer` is placed before `Number`, because every `Integer` is a `Number`. `Object` comes last because every non-null value is an object and can match `Object`.

Invalid example due to a broad pattern appearing first:

```java
// Invalid: Integer is covered by the preceding Number.
case Number number -> "Number";
case Integer integer -> "Integer";
```

Similarly, `case CharSequence text` placed before `case String value` causes the later `String` pattern to be dominated because `String` implements `CharSequence`.

With interfaces that have no subtype relationship, the compiler may not detect that they both match a specific class. In that case, label order determines which rule is selected. Consider both type relationships and the actual classes in the data domain to order labels intentionally.

### Using a `when` guard to branch within the same type

If you need to distinguish values of the same type, you can use a `when` guard:

```java
class GuardedTypePatternExample {
    static String classify(Object value) {
        return switch (value) {
            case String text when text.isBlank() -> "Empty or whitespace-only string";
            case String text -> "Non-blank string: " + text;
            default -> "Other type";
        };
    }
}
```

The guard is evaluated after the type pattern matches, so the variable `text` can be used in the `when` expression. If the guard returns `false`, the switch continues evaluating the next label. Hence, the guarded pattern above does not cover every `String`; the subsequent `case String text` label can still be used.

## 7. Handling `null` in pattern switch

Type patterns do not match `null`. If the selector can be `null`, handle it explicitly using `case null`:

```java
class NullPatternSwitchExample {
    static String describe(Object value) {
        return switch (value) {
            case null -> "Null value";
            case String text -> "String: " + text;
            case Object object -> "Other object: " + object;
        };
    }
}
```

`default` does not automatically substitute for `case null`. If the selector is `null` and the switch has no null-handling label, executing the switch throws `NullPointerException`, even when the switch has `default` or a broad type pattern. This differs from a non-null value failing to match any specific pattern.

With switch expressions, ensure all valid business cases are handled. Use `case null` when null is a state that needs to be represented; if null is disallowed input, proactively check and reject it before the switch.

## 8. Summary of pattern selection by data kind

| Data kind | Example pattern | Key point to remember |
|---|---|---|
| Class | `case Number number` | Instances of a subclass also match the superclass |
| Interface | `case CharSequence text` | Any class implementing the interface can match |
| Generic interface | `case List<?> items` | Use reifiable types; specific generic arguments cannot be checked after type erasure |
| Record as a class | `case Point point` | Binds the entire record to a variable |
| Record deconstruction | `case Point(int x, int y)` | Extracts components directly using a record pattern |
| Reference array | `case String[] strings` | Reference arrays are covariant; watch subtype relationship with `Object[]` |
| Primitive array | `case int[] numbers` | Each primitive array type needs its own pattern; does not match `Object[]` |

Pattern switch in Java 21 works with reference types. An array such as `int[]` is a reference type and can use a type pattern, whereas `int` is a primitive type and is not a type pattern to match an `Object` selector.

## 9. Checklist when writing type patterns in switch

Before finalizing a pattern switch, verify:

1. Does the selector have a reference type, and are all pattern types compatible with the selector type?
2. For classes, are specific subtypes placed before general supertypes?
3. For interfaces, does any class in the data domain implement multiple checked interfaces at once, and is the priority order clear?
4. For generics, is the pattern type reifiable, and do elements need validation after matching?
5. For records, do you need to bind the entire record or deconstruct components with a record pattern?
6. For arrays, have you distinguished reference arrays from primitive arrays and placed `String[]` before `Object[]` where needed?
7. Do guarded patterns appear before unguarded patterns of the same type?
8. If the selector can be null, does the switch have `case null` or a prior null check?

## Conclusion

Type patterns in Java 21 pattern switch can test classes, interfaces, records, and arrays while binding the matched value to a variable with a clear static type. When designing a switch, consider subtype relationships to avoid dominance, watch for overlapping interfaces, use reifiable generic types, distinguish record type patterns from record pattern deconstruction, and remember that array patterns only bind the whole array. Handle `null` explicitly when inputs may be null so the switch accurately reflects the data contract.
