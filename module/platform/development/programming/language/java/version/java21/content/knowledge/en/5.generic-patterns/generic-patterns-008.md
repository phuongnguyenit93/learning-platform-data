# Identifying compile-time errors from type inference or incompatible patterns

In Java 21, the compiler validates generic types and patterns based on the expression's static type at compile time. Therefore, an object may hold valid data at runtime, yet the source code still fails to compile if type arguments cannot be inferred consistently, the pattern type cannot be safely checked, or the pattern cannot match the expression's static type.

When encountering errors in Generics and Pattern Matching, determine in sequence: the static type of the expression, the types the compiler infers for generic parameters, the requested pattern type, and whether the check requires an unchecked conversion. These steps help separate type inference errors from pattern compatibility errors.

## 1. Distinguishing compile-time errors from runtime matching outcomes

The compiler checks compatibility before the program runs. For example, if a variable has type `Integer`, the compiler knows `Integer` is a final class and cannot simultaneously be a `String`; the following pattern cannot match any valid value of the variable:

```java
Integer number = 21;

if (number instanceof String text) { // Compile-time error
    System.out.println(text);
}
```

If the value is held in a variable with a more general type such as `Object`, the check can be valid:

```java
Object value = number;

if (value instanceof String text) {
    System.out.println(text);
}
```

The second example compiles because a value with static type `Object` can reference a `String`. With the current value being an `Integer`, the `if` branch does not execute. The compiler only confirms that the check is possible according to the static type; the match outcome depends on the actual object.

For generics, keep in mind that Java uses type erasure. At runtime, the JVM knows an object is a `List`, but does not keep enough information to verify whether it is a `List<String>` or a `List<Integer>`. Therefore, not every generic type that can be written in a variable declaration can be used as a pattern type.

## 2. Generic type inference errors

### Diamond operator lacking target-type context

The diamond operator (`<>`) lets the compiler infer type arguments during object instantiation. If the expression has a target type, the compiler can use that type for inference:

```java
List<String> names = new ArrayList<>();
```

In this example, the target type `List<String>` enables the compiler to infer `ArrayList<String>`. However, when using `var`, the variable type is inferred from the initializer expression itself; there is no target type from the left-hand side to pass into the diamond:

```java
var names = new ArrayList<>(); // ArrayList<Object>

// Cannot assign ArrayList<Object> to List<String>:
// List<String> textNames = names;
```

Declare explicit type arguments when no target type exists:

```java
var names = new ArrayList<String>();
// Or:
List<String> names2 = new ArrayList<>();
```

### Generic factory methods not receiving a target type

Factory methods such as `List.of` and `Collections.emptyList` also infer type arguments from arguments and usage context.

```java
var empty = List.of(); // List<Object>

// Cannot assign List<Object> to List<String>:
// List<String> names = empty;
```

If you want `List<String>`, supply a target type or a type witness (explicit type argument in the method call):

```java
List<String> names = List.of();

var anotherEmpty = List.<String>of();
var alsoEmpty = Collections.<String>emptyList();
```

Do not expect the compiler to infer from an assignment on a subsequent line. The type of a `var` variable is fixed at the initializer expression and does not change based on later usages.

### Arguments producing conflicting type constraints

A generic method may require arguments to share a common type parameter. If the arguments supply incompatible constraints, the compiler cannot find a satisfying type:

```java
static <T> void addTo(T value, List<T> destination) {
    destination.add(value);
}

static void example() {
    // Error: the first argument requires T compatible with String,
    // while List<Integer> requires T to be Integer.
    addTo("Java", List.of(21));
}
```

`List<T>` is invariant (invariant in its type parameter). `List<Integer>` is not a `List<Number>` or `List<Object>`, even though `Integer` is a subtype of `Number` and `Object`.

If the destination needs to allow a supertype of `T`, you can design the parameter with a lower-bounded wildcard:

```java
static <T> void addTo(T value, List<? super T> destination) {
    destination.add(value);
}

static void example() {
    List<Object> values = new ArrayList<>();
    addTo("Java", values); // T is inferred as String
}
```

If the API requires an exact `List<T>`, pass a collection with the exact matching type argument instead of trying to force the compiler to pick a nonexistent common type.

### Lambdas or method references lacking a target type

Lambdas and method references require a functional interface as context so the compiler can determine parameter types and return types. `var` does not provide that target type:

```java
// Invalid: the compiler has no functional interface to infer from.
// var length = (String text) -> text.length();

Function<String, Integer> length = text -> text.length();
var anotherLength = (Function<String, Integer>) String::length;
```

When an error appears on a lambda, declare a functional interface type on the variable or method parameter, or cast the lambda to an appropriate functional interface. Adding parameter types inside the lambda alone does not replace the target type of the lambda expression itself.

## 3. Wildcards and capture conversion

Wildcards represent an unspecified set of types. `List<? extends Number>` allows reading elements as `Number`, but does not allow adding an arbitrary `Integer` because the actual list type could be `List<Double>`:

```java
static double sum(List<? extends Number> values) {
    double total = 0;
    for (Number value : values) {
        total += value.doubleValue();
    }

    // Invalid:
    // values.add(21);

    return total;
}
```

Similarly, after matching `List<?>`, the compiler only knows the element type is an unknown type. You can read elements as `Object`, but you cannot add an arbitrary value:

```java
static void inspect(Object candidate) {
    if (candidate instanceof List<?> values) {
        for (Object value : values) {
            System.out.println(value);
        }

        // Invalid: the element type of values is unknown.
        // values.add("Java");
    }
}
```

This is not a pattern matching error. The pattern successfully matched a valid `List`; the error occurs when manipulating a generic collection whose element type is undetermined. If you need to build a list of strings from untrusted data, check each element and add the verified values to a new list:

```java
static List<String> onlyStrings(Object candidate) {
    List<String> result = new ArrayList<>();

    if (candidate instanceof List<?> values) {
        for (Object value : values) {
            if (value instanceof String text) {
                result.add(text);
            }
        }
    }

    return result;
}
```

## 4. Generic patterns that cannot be safely checked

### Checking generic arguments must rely on a safe static type

`List<String>` is not a reifiable type (a type that can be fully verified at runtime). If the selector only has type `Object`, the compiler cannot confirm the `String` argument after type erasure; converting from `Object` to `List<String>` requires an unchecked conversion, so the pattern is invalid:

```java
Object candidate = List.of("Java", "21");

// Compile-time error: Object cannot be safely cast to List<String>.
// if (candidate instanceof List<String> names) { ... }
```

However, Java 21 does not forbid all type patterns with concrete generic arguments. A pattern is accepted if the selector's static type permits a checked cast conversion to the pattern type without an unchecked conversion. The following example is valid because `List<Integer>` can be checked to see if it is an `ArrayList<Integer>`:

```java
List<Integer> candidate = new ArrayList<>(List.of(21));

if (candidate instanceof ArrayList<Integer> numbers) {
    System.out.println(numbers.getFirst());
}
```

Here the compiler does not need to re-verify the `Integer` argument from an arbitrary `Object`; the static type `List<Integer>` already supplies the generic information, and the check only refines the collection type to `ArrayList<Integer>`.

When the selector is only `Object` or the static type is insufficient to prove a concrete argument, use `List<?>` to check the collection type, then check each element's type:

```java
if (candidate instanceof List<?> values) {
    for (Object value : values) {
        if (value instanceof String text) {
            System.out.println(text.toUpperCase());
        }
    }
}
```

`List<?>` is a reifiable type because all type arguments are unbounded wildcards. The pattern confirms that the object is a `List`, without claiming that all elements are `String`.

The checked cast conversion rule also applies to type patterns in `switch`. With a selector of type `Object`, `case List<String> values` requires an unchecked conversion and is invalid; `case List<?> values` is the safe choice. If the selector already has a concrete generic type, evaluate convertibility from that static type rather than mechanically applying rules meant only for `Object`.

### Distinguishing type patterns from generic record patterns

Record patterns also follow the checked cast conversion rule: concrete type arguments can be used if the matched expression can be converted to that record type without an unchecked conversion. A distinct convenience of record patterns is that the compiler can also infer type arguments and component pattern types from the selector's static type.

```java
record Box<T>(T value) { }

static void printTypedBox(Box<String> box) {
    if (box instanceof Box<String>(String text)) {
        System.out.println(text.toUpperCase());
    }
}
```

This example is valid because the static type of `box` is already `Box<String>`. The compiler has enough type information to verify the conversion without assuming generic arguments at runtime.

Conversely, if the expression only has type `Object`, the compiler cannot confirm that the object is a `Box<String>`:

```java
static void printUnknownBox(Object candidate) {
    // Invalid: Object cannot be safely converted to Box<String>.
    // if (candidate instanceof Box<String>(var value)) { ... }

    if (candidate instanceof Box<?> (String text)) {
        System.out.println(text.toUpperCase());
    }
}
```

`Box<?>` checks the record type without asserting a concrete generic argument. The component pattern `String text` further checks the value returned by the `value()` accessor. Therefore, the branch runs only if the object is a `Box` and the actual component matches `String`.

### Using type inference in record patterns

When the expression's static type already carries generic information, the compiler can infer the record pattern's type arguments and the types of pattern variables:

```java
record Box<T>(T value) { }

static void printBox(Box<String> box) {
    if (box instanceof Box(var text)) {
        // text is inferred as String
        System.out.println(text.toUpperCase());
    }
}
```

With nested records, inference is applied at each level:

```java
record Box<T>(T value) { }

static void printNestedBox(Box<Box<String>> box) {
    if (box instanceof Box(Box(var text))) {
        // text is inferred as String
        System.out.println(text.toUpperCase());
    }
}
```

If the static type does not provide enough information to infer concrete arguments, use an appropriate wildcard and check components with separate patterns. Do not force the compiler to deduce `String` merely because current sample data happens to contain strings.

## 5. Patterns incompatible with the static type

### Two types cannot describe the same object

The compiler rejects a pattern if the static type and pattern type cannot intersect under Java's conversion rules. For example, `Integer` and `String` are two unrelated final classes:

```java
Integer id = 21;

// Compile-time error: Integer cannot be String.
// if (id instanceof String text) { ... }
```

When you need to test the type of a value of unknown origin, hold it in a variable with an appropriate general type such as `Object` or a common interface that the candidate types can implement.

### Patterns that always match any non-null value

Java 21 allows a type pattern whose type is a supertype of the expression's static type, even though the check usually succeeds for all non-null values. This is no longer a compile-time error as it was before Java 21:

```java
String name = "Java";

if (name instanceof Object value) {
    System.out.println(value);
}
```

The pattern above always matches when `name` is non-null and does not match if `name` is null. If the goal is simply a null check, `name != null` expresses intent more clearly; if you only need to use the value as `Object`, you can assign it directly to an `Object` variable.

The same applies to generics:

```java
List<String> names = List.of("Java");

if (names instanceof List<?> values) {
    System.out.println(values.size());
}
```

This pattern is valid in Java 21 because every non-null `List<String>` is a `List<?>`. Note that `values` has type `List<?>`, so the `String` component information of `names` is no longer reflected through the pattern variable. If you do not need a null check or type conversion, use `names` directly.

### Pattern variables exist only in regions where matching is confirmed

A pattern variable can only be used where the compiler confirms the pattern has matched. The `&&` operator allows using the variable on the right-hand side because the right-hand side is evaluated only when the left-hand side is `true`:

```java
static void printStrings(Object candidate) {
    if (candidate instanceof List<?> values && !values.isEmpty()) {
        System.out.println(values.getFirst());
    }
}
```

With a negated check and early return, the pattern variable can also be used after the statement:

```java
static void printList(Object candidate) {
    if (!(candidate instanceof List<?> values)) {
        return;
    }

    System.out.println(values.size());
}
```

Do not use a pattern variable in a branch where the pattern may not have matched, such as on the right-hand side of `||` when the left-hand side is a match check:

```java
// Invalid because the right-hand side may run when the pattern does not match.
// if (candidate instanceof String text || text.isEmpty()) { ... }
```

## 6. Identifying errors in pattern matching for `switch`

Pattern matching for `switch` in Java 21 is a finalized feature. Generic type compatibility rules still apply to type patterns and record patterns. In addition, the compiler checks branch order to detect patterns dominated by an earlier branch.

The following example uses `List<?>`, which is safely checkable:

```java
static String describe(Object value) {
    return switch (value) {
        case List<?> values -> "List with " + values.size() + " elements";
        case null -> "null";
        default -> "Other value";
    };
}
```

With a selector of type `Object`, changing `List<?>` to `List<String>` requires an unchecked conversion and is rejected by the compiler. If a general pattern is placed before a more specific pattern, the specific branch may become dominated and the compiler reports it as unreachable:

```java
static String describeList(Object value) {
    return switch (value) {
        case List<?> values -> "List";
        // Invalid: ArrayList<?> is dominated by List<?> above.
        // case ArrayList<?> values -> "ArrayList";
        default -> "Other";
    };
}
```

Place specific patterns before general patterns. When using `switch` with a nullable selector, add `case null` if null needs to be handled; `default` does not automatically cover this branch.

## 7. Quick diagnostic table

Exact messages may vary across compiler versions, but error categories usually point to these causes:

| Compiler symptom | Cause | Resolution |
|---|---|---|
| `cannot infer type arguments` or `incompatible bounds` | Arguments or target type introduce conflicting generic constraints | Inspect each argument; declare explicit types or adjust API wildcards |
| `incompatible types` when assigning collections | Generic invariance; e.g., `List<Integer>` is not `List<Number>` | Use the matching type argument or `? extends` / `? super` wildcards based on read/write direction |
| Lambda requires a target type | Lambda expression or method reference lacks a functional interface target type | Declare `Function`, `Predicate`, an appropriate interface, or cast the expression |
| `cannot be safely cast` or pattern not applicable | Pattern type requires an unchecked conversion or is incompatible with the selector's static type | Check checked cast conversion; use `List<?>`, `Box<?>` and check components separately when type arguments are unknown |
| Pattern always matches any non-null value | Pattern type is a supertype of the static type; permitted in Java 21 | Decide whether a null check is needed or use the existing variable; do not treat this as a Java 21 compile error |
| Two types cannot be converted or are incompatible | Pattern type and static type cannot both describe the same object | Check type declarations and inheritance/interface relationships; do not cast to mask model errors |
| Pattern is dominated or unreachable | An earlier branch already covers every value the later pattern can receive | Order specific patterns before general patterns |
| Pattern variable cannot be found or is out of scope | Variable used outside the branch/expression where matching is confirmed | Move the operation into the matched branch or use `&&` / negated check with early return |

## 8. Troubleshooting workflow

When the compiler reports an error on a generic or pattern expression, you can follow this sequence:

1. **Read the static type of the expression.** Inspect variable declarations, method return types, and parameter types at the call site. Do not infer types solely from runtime values.
2. **Write out the inferred generic types explicitly.** Temporarily replace `var` with explicit types or add type witnesses like `List.<String>of()` to see what types the compiler expects.
3. **Check invariance and wildcards.** Determine whether the API needs to read data (`? extends T`), write data (`? super T`), or require an exact `T`.
4. **Check reifiability and selector type.** If the selector only has type `Object`, a `List<String>` type pattern needs an unchecked conversion; use `List<?>` and validate each element. If the selector already has a concrete generic type, check whether the conversion to the pattern type is safe.
5. **Check record patterns specifically.** Concrete type arguments are valid only when converting from the selector's static type to the record pattern type does not require an unchecked conversion. When information is insufficient, use wildcards.
6. **Check type relationships and flow scoping.** The pattern may be incompatible, unconditionally true, or the pattern variable may be outside the matched scope.
7. **Recompile with verbose diagnostics.** Use the JDK 21 compiler and read the first error in the chain; later errors may just be cascading consequences.

Example of running the compiler targeting Java 21:

```bash
javac --release 21 -Xdiags:verbose Example.java
```

When errors come from Maven or Gradle, verify that the build uses a Java 21-compatible JDK/compiler and matches the release configuration of the intended deployment environment. Build-tool error output may include extra plugin invocation layers, but type rules are still enforced by the Java compiler.

## 9. Recommended practices

- Use `var` when the initialization type is clear; add explicit types when diamond or factory methods lack sufficient context.
- Do not expect `var` to adopt types from an assignment on a later line.
- Use concrete generic types in declarations and APIs; use wildcards at boundaries handling data of unknown types.
- Do not use raw types or unchecked casts to bypass generic errors. They bypass part of type checking and can push errors to runtime.
- Use `List<?>` or `Box<?>` for runtime type safety checks, then inspect individual components with appropriate patterns.
- Take advantage of record pattern type inference when the selector already has a concrete generic type; if the selector is only `Object`, use wildcards and nested patterns to validate data.
- Place specific pattern branches before general branches in `switch` and handle `null` explicitly.

## Official references

- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [Oracle Java SE 21 — Pattern Matching for the `instanceof` Operator](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-instanceof.html)
- [Oracle Java SE 21 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/21/language/local-variable-type-inference.html)
- [Java Language Specification, Java SE 21 — Reifiable Types (Section 4.7)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.7)
- [Java Language Specification, Java SE 21 — Type Inference (Chapter 18)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-18.html)
- [Java Language Specification, Java SE 21 — Properties of Patterns (Section 14.30.3)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30.3)
- [Java Language Specification, Java SE 21 — The `instanceof` Operator (Section 15.20.2)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.20.2)
- [OpenJDK JEP 394 — Pattern Matching for `instanceof`](https://openjdk.org/jeps/394)
- [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [OpenJDK JEP 441 — Pattern Matching for `switch`](https://openjdk.org/jeps/441)
