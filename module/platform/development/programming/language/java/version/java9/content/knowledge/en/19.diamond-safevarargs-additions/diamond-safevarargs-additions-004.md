# @SafeVarargs on Private Instance Methods

## 1. Purpose of @SafeVarargs

Java supports a variable number of arguments via the varargs (`...`) syntax. For example:

```java
void print(String... values) {
    // values is used as a String array.
}
```

When calling `print("Java", "Generics")`, the compiler creates or passes an array so the method receives the elements. With a regular parameter type like `String...`, the element type can be checked at runtime. With a non-reifiable generic type like `List<String>...`, the `String` information is erased due to type erasure; the array type at runtime is only `List[]`.

This creates the risk of *heap pollution*: a reference declared with a parameterized type, such as `List<String>`, ends up pointing to an object whose elements do not conform to `String`. The compiler warns when a method declares varargs with a non-reifiable element type because the method might handle the array in an unsafe way.

`@SafeVarargs` is the author's assertion that the method or constructor body performs no operations that could cause heap pollution through the varargs parameter. The annotation expresses that commitment and suppresses unchecked warnings related to varargs usage when the commitment holds.

## 2. Why does Java 9 allow it on private instance methods?

Starting from Java 9, `@SafeVarargs` is permitted on:

- Constructors with a varargs parameter.
- `static` methods with a varargs parameter.
- `final` instance methods with a varargs parameter.
- `private` instance methods with a varargs parameter.

Before Java 9, private instance methods were not among the methods allowed to use this annotation. Java 9 expanded the rule because a private method cannot be overridden by subclasses. Therefore, the author controls the entire implementation of the helper method and is directly responsible for how it uses the varargs array.

A public or protected instance method that wants to use `@SafeVarargs` must be `final`; an instance method that is neither private nor final is not allowed to use this annotation. The annotation applies only to a constructor or method that actually declares a varargs parameter. Placing it on a method without `...` is a compile-time error.

Keep in mind that permission to use the annotation does not by itself make the method safe. Java 9 only allows the author to make this assertion on a private instance method.

## 3. Example of a valid and safe private instance method

The following example declares `printGroups` as a `private` instance method, without needing `static` or `final`. The method accepts multiple lists of strings, only reads each list, and prints the contents. It does not modify, store, or return the varargs array.

```java
import java.util.List;

public class SafeVarargsPrivateDemo {
    @SafeVarargs
    private void printGroups(List<String>... groups) {
        for (List<String> group : groups) {
            System.out.println(String.join(", ", group));
        }
    }

    public static void main(String[] args) {
        SafeVarargsPrivateDemo demo = new SafeVarargsPrivateDemo();
        demo.printGroups(
                List.of("Java", "Generics"),
                List.of("Varargs")
        );
    }
}
```

Save the source code in the file `SafeVarargsPrivateDemo.java`. Compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all SafeVarargsPrivateDemo.java
java SafeVarargsPrivateDemo
```

Output:

```text
Java, Generics
Varargs
```

The compile command above was verified with `--release 17 -Xlint:all`; the example compiles without warnings. The method only iterates over the array and reads values as `List<String>`, so it does not mutate array components or let the array escape.

## 4. Conditions for the commitment to actually hold

Before adding `@SafeVarargs`, examine how the method uses the varargs array itself. With a non-reifiable generic parameter, a typically safe implementation reads each element and invokes operations appropriate for the element type without exposing the array.

Behaviors to avoid include:

- Assigning the varargs array to `Object[]` and writing a value with an incompatible generic type into it.
- Returning the varargs array directly to the caller.
- Storing the array in a field, collection, or longer-lived object so other code can modify it.
- Passing the array to another method that might replace elements with wrongly typed values.
- Casting the array to a wider type in order to write unsafe data.

Distinguish reading elements from operating on the array itself. For instance, iterating `for (List<String> group : groups)` and processing each `group` is appropriate when the method neither leaks nor mutates the array. Conversely, modifying the array can break type assumptions that calling code relies on.

## 5. Example of a false commitment that can cause heap pollution

The snippet below is intentionally unsafe. The method returns the varargs array itself, allowing the array to be mutated by external code:

```java
@SafeVarargs
private List<String>[] expose(List<String>... values) {
    return values; // Unsafe: exposes the varargs array.
}
```

If the caller passes an existing `List<String>[]` array, the method returns the same array object. Because the array's actual element type has been erased to `List`, external code can write a `List<Integer>` through an `Object[]` view:

```java
@SuppressWarnings("unchecked")
List<String>[] values =
        (List<String>[]) new List<?>[] { List.of("safe") };

List<String>[] leaked = demo.expose(values);
Object[] writable = leaked;
writable[0] = List.of(42);

String text = leaked[0].get(0); // ClassCastException
```

When reading the element as a `String`, the JVM must cast the value retrieved from the list. The actual value is an `Integer`, so the operation throws a `ClassCastException`. This is the consequence of heap pollution.

When compiling a method that intentionally exposes the array like above with `-Xlint:all`, `javac` may emit a `[varargs]` warning right at the return of the parameter. This warning indicates that the body performs a dangerous operation even though the method is annotated with `@SafeVarargs`. Fix the design so the array is not exposed; do not use the annotation to mask a broken implementation.

## 6. How is @SafeVarargs different from @SuppressWarnings?

`@SafeVarargs` expresses a specific commitment about the safety of the varargs parameter. It tells the compiler that the author has inspected the body and ensured there are no heap-pollution operations through that parameter.

`@SuppressWarnings("unchecked")` merely asks the compiler to hide a category of unchecked warnings within the annotated scope. It does not document a varargs safety contract and does not turn an unsafe operation into a safe one.

Therefore:

- Use `@SafeVarargs` when the method has varargs, the element type is non-reifiable, and the author can prove the body is safe.
- Do not add the annotation merely to clear the warnings pane.
- If the compiler still reports `[varargs]` on an operation inside the body, inspect that operation and eliminate the risk instead of ignoring the warning.

## 7. Checklist when reviewing a private @SafeVarargs method

1. Does the method declare a varargs parameter using `...`?
2. Is the code compiled with Java 9 or later so private instance methods are permitted to use the annotation?
3. Is the method actually `private`, `static`, or `final` as required by the applicability rules?
4. Is the element type non-reifiable, making varargs warnings relevant?
5. Does the body only read and process elements, or does it mutate, cast, store, or return the array?
6. Can the array escape or be passed to code that might modify its elements?
7. When running `javac -Xlint:all`, are there any remaining `[varargs]` warnings to address?

`@SafeVarargs` on private instance methods is a capability added in Java 9 so helper method authors can explicitly declare a safety commitment for generic varargs. Use it only after verifying how the array is read, modified, and shared; the annotation records the author's responsibility rather than replacing type safety assurance.