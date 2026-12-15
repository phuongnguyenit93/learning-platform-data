# Limits of Denotable Inferred Types in Source Code

Java allows the compiler to infer generic type parameters automatically instead of forcing the author to repeat the same type in multiple places. The diamond operator `<>` is a common example: type parameters are inferred from constructor arguments and the target context, such as the type of the receiving variable.

Inference has limits. Some types that the compiler creates during generic type checking exist only internally and have no Java syntax to name them directly. Java calls a type that can be written in source code a *denotable type*. This limitation becomes especially apparent when combining `<>` with an anonymous class, a capability supported since Java 9.

## 1. Where do inferred types come from?

When encountering `new ArrayList<>()`, the compiler uses available type constraints to determine the parameter `E` of `ArrayList<E>`. Two common sources of information are:

- **Target type context:** the type of the receiving variable, return type, or parameter type into which the expression is passed can help determine the generic parameter.
- **Constructor arguments:** the types of arguments passed to the constructor help infer a matching element type.

For example, the type `String` is inferred from the target type `List<String>`:

```java
List<String> names = new ArrayList<>();
```

In another example, the type `Integer` is inferred from the collection passed to the constructor:

```java
List<Integer> source = List.of(10, 20, 30);
ArrayList<Integer> copy = new ArrayList<>(source);
```

The compiler solves constraints according to the rules of the Java type system. It does not guess the author's intent and cannot invent an arbitrary named type to represent every inference result.

## 2. Denotable types and capture types

A type is *denotable* when it can be expressed using valid type syntax in Java source code. Examples include:

- `String`
- `List<String>`
- `ArrayList<Object>`
- `List<?>`

The wildcard `?` is valid syntax in source code. However, when an expression needs to work with `List<?>`, the compiler often creates an internal **capture variable** to represent the actual type hidden behind the wildcard. Error messages may display names such as `CAP#1` or `CAP#2`.

`CAP#1` is not a type name that a developer can declare or write directly in source code. It represents a specific but unknown type, with bounds determined by the wildcard. Therefore, a capture type is not synonymous with `Object`: a program can read elements of `List<?>` as `Object`, but cannot arbitrarily add an arbitrary `Object` into that list.

Distinguishing these two ideas is essential: `List<?>` is a type that can be written in source code; the capture type that the compiler creates from the wildcard cannot be named like an ordinary type argument.

## 3. Diamond operator with anonymous classes

Starting from Java 9, `<>` can be used when creating an anonymous class, provided the inferred type can be represented in the generic signature of the generated class. The target context can supply a concrete type:

```java
List<String> names = new ArrayList<>() {
    @Override
    public boolean add(String value) {
        return super.add(value.strip());
    }
};

names.add("  Linh  ");
System.out.println(names);
```

Here the target type is `List<String>`, so the inferred superclass type is `ArrayList<String>`. This is a type that can be represented in source code and in the generic signature of the class file. The example uses `String.strip()`, available since Java 11; the ability to use diamond with anonymous classes itself dates from Java 9 and remains supported in modern Java.

With an anonymous class, the compiler must generate a class file for the anonymous class and record the generic type information of the superclass in signature metadata (`Signature` attribute) when needed. Consequently, the inferred type must have a form that can be represented in this signature.

## 4. When inference cannot produce a denotable type

Consider a method returning `List<?>`:

```java
private static List<?> unknownValues() {
    return List.of("Java", 9);
}
```

If diamond is used with an anonymous class as follows, the compiler cannot construct a valid superclass type:

```java
ArrayList<?> copy = new ArrayList<>(unknownValues()) {
};
```

The constructor accepts `List<?>`. To infer the element parameter, the compiler must use a capture type, such as `CAP#1`. The superclass type of the anonymous class would then need to become `ArrayList<CAP#1>`. Because `CAP#1` is an internal capture type that cannot be represented in a generic signature as an ordinary type argument, this expression is rejected at compile time.

The `javac` message may state that the inferred type argument is not allowed in this context because it cannot be represented in the `Signature` attribute. The exact wording and capture name (`CAP#1`, `CAP#2`...) may vary across compiler versions, but the cause remains a non-denotable inferred type.

This is a compile-time limitation. The compiler cannot turn an internal capture type into a valid named parameter type merely to complete the superclass declaration of an anonymous class.

## 5. How to handle it

**Approach 1: Choose an explicit denotable type.** If the program only needs to hold the elements as `Object`, you can specify the type argument explicitly:

```java
ArrayList<Object> copy =
        new ArrayList<Object>(unknownValues()) {
};
```

This is safe because every element in `List<?>` is an object and can be stored in `ArrayList<Object>`. However, choosing `Object` loses specific element type information; only use this when the rest of the program accepts working with `Object`.

**Approach 2: Drop the anonymous class if no extra behavior is needed.** A regular object creation expression does not need to declare a superclass for an anonymous class, so you can keep diamond:

```java
List<?> copy = new ArrayList<>(unknownValues());
```

**Approach 3: Place extra behavior in a named generic class or method.** If you need to extend behavior, design the type parameter on that class or method's API so that the input type, output type, and its bounds are expressed clearly. Choose an appropriate concrete type or upper bound when calling the API.

Do not use raw types or unchecked casts just to make the expression compile. Doing so hides type constraints and can push errors to runtime.

## 6. Common misconceptions

- `List<?>` is a valid type that can be written in source code; the capture type created from the wildcard is the part that cannot be named directly.
- A capture type does not automatically become `Object`. `Object` is the supertype to which every reference type can be assigned, whereas a capture type retains the bounds of the specific wildcard.
- The diamond operator does not bypass type checking. `<>` only asks the compiler to infer type arguments from valid constraints.
- Assigning the result to `List<?>` does not guarantee that every anonymous class creation expression can use a capture type as a superclass argument. An anonymous class also requires a denotable generic signature.
- This limitation does not mean a `List<?>` cannot be copied. For example, `new ArrayList<>(unknownValues())` remains valid without adding an anonymous class as in the case above.

## 7. Checklist when encountering a type inference error

1. Identify which generic type is being inferred and whether the constraints come from the target type or constructor arguments.
2. Read the `CAP#...` part of the error message to recognize that the compiler is using wildcard capture.
3. Check whether the expression creates an anonymous class or needs to emit a generic signature.
4. If an anonymous class is needed, choose an explicit denotable type argument that remains type-safe.
5. If an anonymous class is not needed, remove the anonymous class body to keep a regular object creation expression.
6. Recompile with the project's target Java version; do not use raw types or unchecked casts to mask the error.

Type inference keeps generic code concise, yet it always follows the types that Java can represent and verify. When the inferred result is an unnameable capture type, especially in diamond operator usage with an anonymous class, choose a safe explicit type or change the structure so that the type does not need to be written into a generic signature.