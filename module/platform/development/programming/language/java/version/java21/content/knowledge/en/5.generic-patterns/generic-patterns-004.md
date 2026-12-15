# Type inference with var in nested record patterns

In Java 21, the `var` keyword can appear in a component pattern position so the compiler infers the type of the declared variable. When a record has generic type parameters or contains another generic record, the compiler can also infer the record pattern's type arguments from the static type of the tested expression.

As a result, a multi-level nested pattern can stay concise while keeping concrete types for every component variable. For example, if an expression has type Box<Box<String>>, the pattern Box(Box(var text)) gives the variable text the type String.

## 1. var in component patterns

Consider a non-generic record:

~~~java
record Point(double x, double y) {}
~~~

When using explicit types, the pattern can be written as:

~~~java
if (value instanceof Point(double x, double y)) {
    double distance = Math.hypot(x, y);
}
~~~

Because the types of both components are already declared as double, you can let the compiler infer them:

~~~java
if (value instanceof Point(var x, var y)) {
    // x and y both have type double
    double distance = Math.hypot(x, y);
}
~~~

`var` here is a component pattern type inferred at compile time. It does not turn the pattern variable into a dynamically typed variable, nor does it read the type from the runtime value via reflection. The type is inferred from the corresponding record component type once the record pattern's type has been determined.

## 2. Inferring generic record type parameters

Declare a simple generic record:

~~~java
record Box<T>(T value) {}
~~~

Suppose a method receives a Box<String>:

~~~java
static void printBox(Box<String> box) {
    if (box instanceof Box(var text)) {
        // text has type String
        System.out.println(text.toUpperCase());
    }
}
~~~

The compiler infers the pattern Box(var text) as Box<String>(String text). The static type Box<String> of the expression box provides the information to infer the type parameter T as String; from there, the component type T and the type of text are also String.

You can write explicit types if you want to express them more clearly:

~~~java
if (box instanceof Box<String>(String text)) {
    System.out.println(text.toUpperCase());
}
~~~

Both forms express the same match in this example. The form using var reduces repetition when the component type is already clear from the record declaration and the type of the expression under test.

## 3. Recursive inference in nested record patterns

Inference continues across multiple levels of generic records. With the same Box<T> declaration, consider a method receiving a Box<Box<String>>:

~~~java
static void printNestedBox(Box<Box<String>> box) {
    if (box instanceof Box(Box(var text))) {
        // text has type String
        System.out.println(text.toUpperCase());
    }
}
~~~

The compiler infers the pattern structure level by level:

| Position | Inferred type |
|---|---|
| Outermost record pattern | Box<Box<String>> |
| Outer record component | Box<String> |
| Inner record pattern | Box<String> |
| Inner record component | String |
| Pattern variable text | String |

You can read the pattern from outside in: the outer record holds a Box<String>, and the inner record holds a String. Therefore, var text receives the type String without needing to repeat type parameters at each level.

## 4. Type inference across components with different structures

The following example combines a string component with a component that is a generic record:

~~~java
record Pair<A, B>(A first, B second) {}
record Response<T>(String requestId, T body) {}

static void handle(Response<Pair<String, Integer>> response) {
    if (response instanceof Response(
            var requestId,
            Pair(var label, var quantity))) {
        // requestId has type String
        // label has type String
        // quantity has type Integer
        String message = requestId + ": " + label + " x " + quantity;
        System.out.println(message);
    }
}
~~~

Inference proceeds from the static type Response<Pair<String, Integer>>:

1. The outer record pattern is inferred as Response<Pair<String, Integer>>.
2. The first component has type String, so requestId has type String.
3. The second component has type Pair<String, Integer>, so the nested pattern is inferred accordingly.
4. The two components of Pair have types String and Integer respectively, so label and quantity receive those corresponding types.

The example shows how var is helpful when data structures have multiple generic layers: each variable's type remains accurate according to the component declarations, even though the pattern does not repeat the type parameters.

## 5. Using in instanceof and switch

Java 21 supports type argument inference for generic record patterns in contexts that accept patterns, including instanceof expressions, switch statements, and switch expressions.

With instanceof, the variable type is inferred from the static type of the expression being tested:

~~~java
static void inspect(Box<String> box) {
    if (box instanceof Box(var value)) {
        String upper = value.toUpperCase();
        System.out.println(upper);
    }
}
~~~

In a switch expression, the selector type also provides the information for inference:

~~~java
static String uppercase(Box<String> box) {
    return switch (box) {
        case null -> "(null)";
        case Box(var value) -> value.toUpperCase();
    };
}
~~~

In the `case Box(var value)` branch, the pattern is inferred as Box<String>, so value has type String. The `case null` branch handles null values explicitly; record patterns do not match null.

## 6. Where do inferred types come from?

When reading a generic record pattern, distinguish two steps:

1. **Determining the record pattern type:** the compiler infers or verifies the record's type parameters based on the static type of the matched expression and the relevant type constraints.
2. **Determining the component pattern types:** once the record type is determined, the component types are taken from the record declaration with the corresponding generic parameters substituted. `var` receives that component type.

For example, with Box<String>, the parameter T is determined to be String, so the value component also has type String. With Box<Box<String>>, this process continues recursively so the innermost component has type String.

This is compile-time type inference. Java cannot read an object's actual generic arguments at runtime to decide pattern variable types; generic information is erased via type erasure. Therefore, static types and the safety checks of the match remain decisive.

If the static type of an expression does not provide enough clarity for code readers, you can explicitly write the type arguments in the record pattern to make intent clear. Using var reduces repetition, but it should not make generic structures harder to understand.

## 7. Limitations and common mistakes

### Do not confuse var with the runtime type of the object

`var` in Box(var value) does not ask the JVM to determine the object's generic type at runtime. The type of value is inferred during compilation from the record pattern type and the component type.

### Cannot demand an unsafe generic conversion

A parameterized record pattern is valid only when the corresponding type check does not require an unchecked conversion. For example, you cannot directly test a variable of type Object with the pattern Box<String>(var value), because the JVM cannot verify the String type argument after type erasure. If the input only has type Object, you can test for the record first and then test the component:

~~~java
static void inspect(Object value) {
    if (value instanceof Box<?> box
            && box.value() instanceof String text) {
        System.out.println(text.toUpperCase());
    }
}
~~~

When an API already knows the data is Box<String>, preserve that generic type in declarations and method signatures so the compiler has enough information for inference.

### Check component order carefully

Component patterns match in the order declared in the record. With Pair<A, B>(A first, B second), the pattern Pair(var first, var second) infers the two types in the order A, then B. Swapping the two patterns swaps which component each variable receives.

### Nested record patterns must match the actual structure

With Box<Box<String>>, the pattern Box(Box(var text)) requires the outer component to be a Box and the inner component to also match the record pattern. If the nested component is null, the nested pattern does not match and the corresponding body does not execute.

### Do not use patterns as a replacement for general null checks

`instanceof` with a record pattern does not match null. In `switch`, if the selector can be null, handle that case explicitly when application logic requires it.

## 8. Compiler configuration and practice

Record patterns and type inference for generic record patterns are standard language features in Java 21, requiring no preview flags. You can compile the example code with JDK 21 using:

~~~shell
javac --release 21 Example.java
java Example
~~~

When practicing, try changing the declared type of the input variable from Box<String> to Box<Box<String>>, then observe how nested patterns infer the component variable types. You can also write a version with explicit type arguments to compare readability and confirm the types inferred by the compiler.

References:

- [Oracle Java 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
