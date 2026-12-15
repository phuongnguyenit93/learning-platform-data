# Patterns with generics and limitations due to type erasure

## 1. Why do generics require a separate way of checking?

Pattern matching for `instanceof` allows checking a type and declaring a variable in the same expression. For ordinary types, we can write:

~~~java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
~~~

However, with generics, you cannot assume that all type arguments still exist for the JVM to inspect at runtime. Java uses *type erasure*: the compiler checks generics in source code, then erases or replaces type argument information according to language rules when generating bytecode.

Therefore, starting in Java 16, an `instanceof` type pattern must use a runtime-checkable type (*reifiable type*). This rule still applies in modern Java.

## 2. Using `List<?>` to check a list

When you only know a value may be a list but do not yet know the element type, use the `List<?>` pattern:

~~~java
import java.util.List;

class GenericPatternInspection {
    static void inspect(Object value) {
        if (value instanceof List<?> items) {
            System.out.println("Element count: " + items.size());
        }
    }
}
~~~

The pattern `List<?> items` confirms that the object is a `List`. The question mark means the element type is not yet specifically known. The variable `items` has static type `List<?>`.

When reading elements, the resulting static type is `Object`:

~~~java
if (value instanceof List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
~~~

The compiler does not allow using an element as a `String` merely because the current list appears to hold strings. You must check each element before calling methods specific to that type:

~~~java
if (value instanceof List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text.toUpperCase());
        }
    }
}
~~~

Inside the loop, the pattern `String text` verifies each element. Non-string elements and `null` elements do not enter this branch.

## 3. Why can't `List<String>` be used in a type pattern?

The following snippet does not compile:

~~~java
import java.util.List;

class InvalidGenericPattern {
    static void inspect(Object value) {
        // Compile-time error: List<String> is not a reifiable type.
        // if (value instanceof List<String> names) {
        //     System.out.println(names.get(0));
        // }
    }
}
~~~

At runtime, the JVM can determine that the object is a `List`, but it cannot confirm that the object is a `List<String>` rather than a `List<Integer>`. The type argument information `String` has been erased by type erasure.

Use `List<?>` to check the list, then confirm the element type:

~~~java
import java.util.List;

class InspectStringElements {
    static void inspect(Object value) {
        if (value instanceof List<?> items) {
            for (Object item : items) {
                if (item instanceof String text) {
                    System.out.println(text);
                }
            }
        }
    }
}
~~~

Key point: `List<?>` does not assert that the list contains only strings. It only states that this is a list with an unknown element type.

## 4. Reifiable types and permitted generic types

A *reifiable* type is a type whose information needed for type checking can still be determined at runtime. With generics, common forms usable in type patterns include:

- Class or interface types without type parameters, such as `String`, `Number`, `List`.
- Parameterized types where all type arguments are unbounded wildcards, such as `List<?>` or `Map<?, ?>`.
- Raw types such as `List`. Raw types still exist for compatibility with legacy Java code, but wildcards should be preferred to preserve type safety.
- Arrays with reifiable element types, such as `String[]`, `int[]`, or `List<?>[]`.

Parameterized types with bounded wildcards are not reifiable:

~~~java
import java.util.List;

class BoundedWildcardPattern {
    static void inspect(Object value) {
        // Invalid: List<? extends Number> is not reifiable.
        // if (value instanceof List<? extends Number> numbers) { ... }

        // Valid: unbounded wildcard.
        if (value instanceof List<?> items) {
            System.out.println(items.size());
        }
    }
}
~~~

`List<? extends Number>` describes a more specific set of element types, yet runtime does not retain enough information to check that bound through an `Object`. Use `List<?>` in the pattern and then check each element if you need to confirm they are numbers.

### 4.1. A type variable is also not a reifiable pattern type

A type parameter such as `T` is resolved at compile time and erased by type erasure. Therefore, you cannot directly use a type variable as a pattern type:

~~~java
class TypeVariablePatternDemo {
    static <T> boolean containsString(T value) {
        return value instanceof String text;
    }

    // Invalid: T is not a reifiable type.
    // static <T> boolean matchesT(Object value) {
    //     return value instanceof T item;
    // }
}
~~~

The `containsString` method is valid because it checks a concrete runtime-identifiable type, `String`. Conversely, the JVM cannot check what type `T` is at runtime. If you need to confirm a class chosen by the caller, you can pass `Class<T>` and use `isInstance`; this only checks classes representable by a `Class` object, not generic type arguments such as `List<String>`.

## 5. Type erasure: what remains at runtime?

Example:

~~~java
import java.util.ArrayList;
import java.util.List;

class TypeErasureDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        List<Integer> scores = new ArrayList<>();

        System.out.println(names.getClass() == scores.getClass()); // true
    }
}
~~~

The two variables have different generic types in source code, yet both create objects whose runtime class is `ArrayList`. The JVM does not have two separate runtime classes `ArrayList<String>` and `ArrayList<Integer>`.

The compiler still uses generic information to enforce type safety at compile time. When needed, it inserts appropriate casts where values are read. However, type argument information does not become a condition for `instanceof` to check an object at runtime.

The following example therefore cannot be used to confirm the element type:

~~~java
import java.util.ArrayList;
import java.util.List;

class ReadUnknownList {
    static void inspect() {
        Object value = new ArrayList<Integer>();

        if (value instanceof List<?> items) {
            // Only know this is a List; cannot conclude List<Integer>.
            Object first = items.isEmpty() ? null : items.get(0);
            System.out.println(first);
        }
    }
}
~~~

## 6. `List<?>` preserves type safety when elements are unknown

When using `List<?>`, you can read elements as `Object`, but you cannot add an arbitrary value such as a string to the list:

~~~java
import java.util.List;

class UnknownElementType {
    static void inspect(List<?> items) {
        Object first = items.isEmpty() ? null : items.get(0);

        // Compile-time error: the actual element type is unknown.
        // items.add("Java");
    }
}
~~~

This is a type-protection mechanism. If the actual list is a `List<Integer>`, allowing a `String` to be added would break the type assumptions of callers using that list.

Do not confuse `List<?>` with `List<Object>`:

~~~java
import java.util.List;

class WildcardVsObjectList {
    static void acceptAnyList(List<?> values) {
        System.out.println(values.size());
    }

    static void acceptObjectList(List<Object> values) {
        System.out.println(values.size());
    }

    static void demo() {
        List<String> names = List.of("An", "Bình");

        acceptAnyList(names); // Valid
        // acceptObjectList(names); // Invalid
    }
}
~~~

Generics in Java are *invariant*: `List<String>` is not a subtype of `List<Object>`. However, `List<String>` can be passed to a `List<?>` parameter because the wildcard accepts a list with an unknown element type.

## 7. Validating each element and creating a `List<String>` safely

If the application needs a verified list of strings, create a new list from the checked elements. Do not cast the entire `List<?>` to `List<String>`:

~~~java
import java.util.ArrayList;
import java.util.List;

class GenericInputValidator {
    static List<String> requireStrings(Object value) {
        if (!(value instanceof List<?> items)) {
            throw new IllegalArgumentException("Value must be a list");
        }

        List<String> result = new ArrayList<>();

        for (Object item : items) {
            if (!(item instanceof String text)) {
                throw new IllegalArgumentException(
                        "Every element must be a non-null string");
            }
            result.add(text);
        }

        return List.copyOf(result);
    }

    static List<String> onlyStrings(Object value) {
        if (!(value instanceof List<?> items)) {
            return List.of();
        }

        List<String> result = new ArrayList<>();
        for (Object item : items) {
            if (item instanceof String text) {
                result.add(text);
            }
        }
        return List.copyOf(result);
    }
}
~~~

The two methods in `GenericInputValidator` illustrate two different policies:

- `requireStrings` confirms the value is a list, checks each element with `instanceof String text`, and throws an error if any element has the wrong type or is `null`.
- `onlyStrings` keeps only elements matching `String`, skipping wrong-type and `null` elements.

Both create a new `List<String>` and return an unmodifiable copy using `List.copyOf`. This API has existed since Java 10 and continues to be supported in modern Java. The new list also avoids depending on an external list that might continue to be mutated after validation.

## 8. When should you use wildcards vs. per-element checks?

| Need | Approach |
| --- | --- |
| Only need to know a value is a list | `value instanceof List<?> items` |
| Only need to iterate and read elements | Iterate `List<?>` with element variable of type `Object` |
| Need to handle string elements specifically | Check each element with `item instanceof String text` |
| Need to confirm every element is a string | Iterate, check, and reject if any element has the wrong type |
| Need a validated list of strings | Create a new `List<String>` from the checked elements |
| Want to check `List<String>` directly at runtime | Cannot rely on a type pattern because type arguments are erased |

Do not use raw types or unchecked casts to bypass the limits of type erasure. Those approaches can defer type errors until the point where elements are used, where bugs are harder to track down. Using `List<?>` and validating elements keeps data boundaries clear and preserves compiler type checking.

**Remember:** Generic type arguments are not fully preserved at runtime. Therefore, patterns should check `List<?>` to confirm the list structure, then check each element individually when a concrete type is needed. This is compatible with type erasure while remaining type-safe in modern Java.
