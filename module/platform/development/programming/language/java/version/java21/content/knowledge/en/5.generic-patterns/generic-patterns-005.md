# Type erasure limits and matching requiring unchecked conversion

In Java 21, pattern matching can test types and bind variables directly inside `instanceof` or `switch` `case` labels. However, generics are implemented with **type erasure**: type argument information such as `String` or `Integer` is not fully retained for the JVM to check at runtime. Therefore, not every generic type can be used directly as the target type of a pattern.

The practical rule is: a pattern must be safely checkable based on the expression's static type and the runtime information that still exists. If you try to match a parameterized type whose check would require an unchecked narrowing conversion, the compiler rejects that pattern. Typically, you use a wildcard pattern to establish the general type, and then inspect each element before treating it as a concrete type.

These rules apply to standard Java 21; the examples in this article do not require enabling preview.

## 1. Why does type erasure limit generic patterns?

Consider two variables:

```java
List<String> names = new ArrayList<>();
List<Integer> scores = new ArrayList<>();
```

At the source-type level, `List<String>` and `List<Integer>` are distinct. After compilation, however, both use the same runtime type `List`. The JVM cannot ask an arbitrary object whether it was created as a `List<String>` or a `List<Integer>` simply by inspecting the object's class.

The following example is invalid:

```java
static void inspect(Object value) {
    // COMPILE-TIME ERROR: cannot check the String type argument at runtime.
    if (value instanceof List<String> strings) {
        System.out.println(strings.size());
    }
}
```

`instanceof` can check whether the object is a `List`, but it cannot verify that all elements in the list are `String`. Accepting this pattern would create a false sense of safety: a list containing `Integer` values would still pass the `List` class check, and could later throw a `ClassCastException` when the program reads an element and uses it as a `String`.

Type erasure does not mean the compiler forgets all type arguments. The compiler still uses them to verify compatibility, infer types, and prevent many bugs at compile time. The limitation lies in directly inspecting the type arguments of an existing object at runtime.

## 2. Reifiable types and types that cannot be fully checked at runtime

A *reifiable* type is a type whose necessary type-checking information can still be fully represented at runtime. Common forms include:

| Type | Reifiable? | Can be checked from `Object` with a pattern? |
|---|---|---|
| `String` | Yes | Yes |
| `List<?>` | Yes | Yes |
| `Map<?, ?>` | Yes | Yes |
| `List<String>` | No | No, requires checking an erased type argument |
| `List<? extends Number>` | No | No, bounded wildcards do not make a type reifiable |
| `List` (raw type) | Yes | Syntactically yes, but loses type safety and should be avoided in new code |

The unbounded wildcard `?` states that the program accepts a list with an unknown element type. The JVM only needs to check whether the object is a `List`; it does not need to determine the element type. Thus, `List<?>` is the appropriate choice to safely identify any list.

```java
static void inspect(Object value) {
    if (value instanceof List<?> elements) {
        System.out.println("Element count: " + elements.size());

        for (Object element : elements) {
            System.out.println(element);
        }
    }
}
```

Inside the `if` body, `elements` has type `List<?>`. When reading an element, the most general safe type is `Object`, because the actual element type is unknown. You cannot add an arbitrary `String` to a `List<?>`, since the actual list could be a `List<Integer>` or another type.

## 3. Patterns are allowed when the static type proves the narrowing is safe

Not every pattern with type arguments is forbidden. Java allows patterns with non-reifiable parameterized types if the expression's static type provides enough information that the narrowing does not require an unchecked conversion.

For example:

```java
static void inspect(Collection<String> source) {
    if (source instanceof ArrayList<String> names) {
        // names has type ArrayList<String>.
        // Elements can be used as String based on the known static type.
        for (String name : names) {
            System.out.println(name.toUpperCase());
        }
    }
}
```

The expression `source` already has static type `Collection<String>`. If it is an `ArrayList`, the target type's `String` type argument is compatible with the generic information already present on the source type. At runtime, the actual class is still checked to be `ArrayList`; the soundness of the type argument relies on Java's type system and the assumption that the code has not introduced heap pollution.

Conversely, with `Collection<?>`, the compiler does not know that the elements are `String`:

```java
static void inspect(Collection<?> source) {
    // COMPILE-TIME ERROR: requires an unchecked narrowing conversion.
    if (source instanceof ArrayList<String> names) {
        System.out.println(names.get(0).toUpperCase());
    }
}
```

The source type only guarantees that this is a `Collection` with unknown elements. Narrowing to `ArrayList<String>` would additionally assume the elements are `String`, which the runtime cannot verify and the static type does not prove.

You can remember two cases:

- `Collection<String>` to `ArrayList<String>`: can be safely checked if the class narrowing is appropriate.
- `Collection<?>` to `ArrayList<String>`: requires an assumption about the type argument, so the pattern is rejected.

A pattern must also satisfy Java's other type compatibility rules. Not needing an unchecked conversion is a necessary condition, not a guarantee that every source type and pattern type are compatible.

## 4. Using wildcard patterns for safe inspection

When the input has type `Object` or an unknown generic type, check the verifiable structural part first:

```java
static void inspect(Object value) {
    if (value instanceof List<?> elements) {
        for (Object element : elements) {
            if (element instanceof String text) {
                System.out.println("Name: " + text.toUpperCase());
            } else {
                System.out.println("Non-String element: " + element);
            }
        }
    } else {
        System.out.println("Value is not a List");
    }
}
```

Here, Java performs two independent checks:

1. `value instanceof List<?> elements` checks that the object is a list.
2. `element instanceof String text` checks whether each element is a `String`.

Element checking works because each element is retrieved as `Object`, and `String` is a type that can be checked directly at runtime. There is no need to cast the entire list to `List<String>`.

### Creating a new `List<String>` after validation

If a method needs to return a list whose element type is guaranteed to be `String`, check each element and build the result list:

```java
static List<String> copyStrings(Object value) {
    if (!(value instanceof List<?> elements)) {
        throw new IllegalArgumentException("Expected a List");
    }

    List<String> result = new ArrayList<>(elements.size());

    for (Object element : elements) {
        if (!(element instanceof String text)) {
            throw new IllegalArgumentException("Every element must be a String");
        }

        result.add(text);
    }

    return List.copyOf(result);
}
```

This method accepts any `List`, but returns only when every element is a `String`. `null` elements are also rejected because `null instanceof String` evaluates to `false`; `List.copyOf` also does not accept null elements. If the business logic allows null, define clearly how null should be kept or handled and choose an appropriate list construction method.

The returned list is a copy. This establishes a clear boundary between unvalidated input data and output data typed as `List<String>`.

## 5. Generic record patterns face the same limitation

Record patterns deconstruct a record's components, but they do not remove the type erasure limitation of the overall record type.

```java
interface Payload<T> {}
record Box<T>(T value) implements Payload<T> {}

static void inspect(Payload<String> payload) {
    if (payload instanceof Box<String>(var text)) {
        System.out.println(text.toUpperCase());
    }
}
```

In this example, the static type `Payload<String>` provides the type argument information. The pattern narrows to `Box<String>` and deconstructs the `value` component. The class narrowing can be checked without assuming an unknown type argument.

If the input only has type `Object`, you cannot use the `Box<String>` pattern to verify the `String` argument:

```java
static void inspect(Object value) {
    // COMPILE-TIME ERROR: runtime cannot verify the String type argument.
    if (value instanceof Box<String>(var text)) {
        System.out.println(text.toUpperCase());
    }
}
```

For an input with an unknown type argument, use a wildcard:

```java
static void inspect(Object value) {
    if (value instanceof Box<?>(var item)) {
        // item has an unknown type matching Box<?>.
        System.out.println(item);
    }
}
```

If you need to confirm that the component is a `String`, check the component after deconstructing:

```java
static void inspectTextBox(Object value) {
    if (value instanceof Box<?>(var item)
            && item instanceof String text) {
        System.out.println(text.toUpperCase());
    }
}
```

This separates two questions: whether the object is a `Box`, and whether the inner value is a `String`. The second question is answered by a component check that can be verified at runtime.

## 6. The same rules apply to patterns in `switch`

Pattern matching in Java 21's `switch` must also obey generic limits. The following example uses a wildcard so it can be checked safely:

```java
static String describe(Object value) {
    return switch (value) {
        case List<?> elements -> "List with " + elements.size() + " elements";
        case String text -> "String: " + text;
        case null -> "null";
        default -> "Other type";
    };
}
```

You cannot change `List<?>` to `List<String>` in the example above to ask `switch` to distinguish lists containing strings. The selector has type `Object`, and runtime only preserves the `List` class, not the `String` type argument.

If the selector already has a concrete generic type, a safe narrowing pattern can use that information, similar to the `Collection<String>` example in an earlier section. Separate `switch` rules for type compatibility, dominance, and exhaustiveness still apply.

## 7. Unchecked conversion, unchecked cast, and raw types

These concepts are related but should not be conflated:

| Concept | Meaning |
|---|---|
| Type erasure | The generics implementation mechanism that removes most type argument information from runtime types |
| Reifiable type | A type that can be fully represented and checked at runtime |
| Unchecked conversion | A conversion where the compiler cannot fully verify type safety, commonly encountered when converting from a raw type to a parameterized type |
| Unchecked cast / unchecked narrowing conversion | A narrowing cast to a parameterized type whose type arguments cannot be fully verified at runtime |
| Raw type | Using a generic name without its type arguments, such as `List` instead of `List<String>` |

Pattern matching is not a way to legitimize an unchecked cast. If a pattern requires assuming that an `Object` is actually a `List<String>`, the compiler cannot verify that assumption and rejects it.

Avoid using raw types to bypass errors:

```java
List raw = new ArrayList();
raw.add(42);

// Raw types bypass compile-time type parameter checks.
```

Raw types exist mainly for compatibility with legacy Java code. When writing new code, use `List<?>` if the element type is unknown, or `List<String>` when the element type is known. Using raw types can cause heap pollution and delay errors until elements are read.

## 8. Why should you avoid an unchecked cast after a pattern match?

A risky style is checking `List<?>` and then casting directly:

```java
if (value instanceof List<?> elements) {
    @SuppressWarnings("unchecked")
    List<String> names = (List<String>) elements;

    System.out.println(names.get(0).toUpperCase());
}
```

The pattern only proves that `value` is a `List`. It does not prove that the elements are `String`. The `@SuppressWarnings("unchecked")` annotation only hides the compiler warning; it adds no runtime check and does not make the cast safe. If the list contains integers, an error can occur when an element is read as a `String`.

Consider an unchecked cast only when there is a trustworthy external guarantee that the compiler cannot express, such as an internal API with a clear type contract. In that case, minimize the scope of the cast, document the basis for the guarantee, and maintain appropriate tests. For untrusted input data, validate each element as shown in section 4.

## 9. How to read compilation errors

| Message or scenario | Cause | Resolution |
|---|---|---|
| `Object cannot be safely cast to List<String>` | Target type is not reifiable and source type does not prove the `String` argument | Use `List<?>`, then check each element |
| Pattern `ArrayList<String>` is invalid for `Collection<?>` | Narrowing requires an unchecked narrowing conversion | Keep the wildcard or validate elements before building a concretely typed list |
| Cannot call `String`-specific methods on an element | Elements of `List<?>` are only known as `Object` or an unknown capture type | Use `instanceof String text` before calling `String` methods |
| Unchecked warning when casting after a pattern | Pattern only confirms the container type, not its type arguments | Avoid direct casts; copy and validate each element |
| Code compiles but throws `ClassCastException` when reading elements | Data suffered from heap pollution or an unsafe unchecked cast | Trace raw types, unchecked casts, and data boundaries that skipped validation |

When encountering an error, ask two questions: can the JVM check the target class at runtime, and does the expression's static type contain enough information to prove the generic argument? If the second answer is no and the pattern needs a concrete argument, switch to a wildcard pattern and validate the component data.

## 10. Checklist when writing generic patterns

- Determine the expression's static type before choosing the pattern type.
- Use reifiable types such as `List<?>` when checking a generic object from `Object`.
- Use concrete parameterized patterns only when the narrowing is proven safe by the static type and requires no unchecked conversion.
- Do not expect `instanceof` or `switch` to distinguish `List<String>` from `List<Integer>` at runtime.
- For generic data of unknown type, read elements as `Object` and validate with a concrete pattern such as `instanceof String text`.
- Create a concretely typed copy after validation if the API needs to return `List<String>`.
- Avoid raw types and unchecked casts; do not treat `@SuppressWarnings` as data validation.
- For generic records, distinguish between checking the record class and checking component types.

Type erasure limits what patterns can verify at runtime. Java 21 still permits patterns with concrete generic types when the static type proves the narrowing is safe; when type argument information is insufficient, combining wildcard patterns with per-component checks provides a clear and safe approach.
