# Varargs Safety Commitments and Heap Pollution Risks in Java

## Objective

Varargs (variable arity parameters) allow a method to accept a variable number of arguments. When combined with generics, varargs can create an array whose element type cannot be fully checked at runtime. If this array is mutated or exposed outside controlled scope, the program can enter a state of *heap pollution* and throw a **ClassCastException** at a location different from where the error originated.

Java provides the **@SafeVarargs** annotation so a method author can commit that the varargs implementation is safe. This annotation is a commitment about how the code is written; it does not turn a dangerous method into a safe one.

This lesson focuses on syntax and rules that still apply in modern Java, including Java 17+ and the **@SafeVarargs** rule for private instance methods supported since Java 9.

## 1. How does varargs work?

A varargs parameter is declared using an ellipsis:

```java
static void printNames(String... names) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

The varargs parameter must appear last in the parameter list. When calling the method, you can pass zero arguments, one argument, or multiple arguments:

```java
printNames();
printNames("An");
printNames("An", "Bình", "Chi");
```

Under the hood, a varargs parameter is handled as an array. The call **printNames("An", "Bình")** causes the compiler to create or use a **String[]** array to pass into the method. If the caller passes a compatible array directly, the method may receive that exact array; you should not assume each call always creates a fresh copy.

With a reifiable element type such as **String**, the runtime knows the array's actual element type. Special risk arises when the element type is a non-reifiable generic type, such as **List<String>** or a type variable **T**.

## 2. Reifiable and non-reifiable types

Java uses type erasure for generics. Type parameter information such as **String** in **List<String>** is not fully retained so that the runtime can check each element of a collection.

- **Reifiable type**: a type whose information needed for type checking is available at runtime.
- **Non-reifiable type**: a type that has part of its generic information erased or cannot be fully determined at runtime.

Some examples:

| Type | Classification | Reason |
|---|---|---|
| **String** | Reifiable | Concrete class type |
| **String[]** | Reifiable | Array of a reifiable type |
| **int[]** | Reifiable | Array of a primitive type |
| **List<?>** | Reifiable | Type argument is an unbounded wildcard |
| **List<String>** | Non-reifiable | Runtime cannot distinguish the **String** type argument |
| **List<? extends Number>** | Non-reifiable | Wildcard has a bound other than an unbounded wildcard |
| **T** | Non-reifiable | Type variable undergoes type erasure |
| **T[]** | Non-reifiable | Array component depends on a type variable |

For example, the following declaration uses a non-reifiable element type:

```java
static void process(List<String>... groups) {
    // ...
}
```

In source code, the parameter has type **List<String>[]**. However, the element type **List<String>** is non-reifiable. After type erasure, the runtime type of the array has component type **List**, equivalent to **List[]**; the runtime cannot verify that every element inside is truly a **List<String>**.

Consequently, the compiler may warn:

- **Possible heap pollution from parameterized vararg type List<String>** at the method declaration.
- **unchecked generic array creation for varargs parameter** at the method call site.

You can use **javac -Xlint:unchecked** to inspect the related unchecked warnings.

## 3. What is heap pollution?

*Heap pollution* occurs when a variable of a parameterized type refers to an object that does not conform to the type parameter that the source code relies on. For example, a variable is declared as **List<String>** but actually refers to a **List<Integer>**.

This situation can arise when combining:

1. Generic types undergoing type erasure.
2. Varargs creating an array whose runtime component type lacks sufficient generic information.
3. The array being accessed through a broader type such as **Object[]**, or handed to other code that can write incompatible data.
4. The wrongly typed value being read back through a generic variable; the failure typically surfaces only when the runtime performs a cast.

### How the error occurs

Consider the parameter **List<String>... lists**:

- At compile time, source code treats each element as **List<String>**.
- At runtime, the actual array is **List[]**.
- Because Java arrays are covariant, a **List[]** can be assigned to an **Object[]** variable.
- The runtime only checks whether the written object is a **List**. It does not know it must be a **List<String>**.
- If a **List<Integer>** is written into the array, the write can succeed. When reading an element and expecting a **String**, the compiler-inserted cast can fail with **ClassCastException**.

## 4. Complete example: causing heap pollution and observing the error

Create the file **VarargsHeapPollutionDemo.java**:

```java
import java.util.List;

public class VarargsHeapPollutionDemo {
    @SafeVarargs
    static <T> void printAll(T... values) {
        for (T value : values) {
            System.out.println(value);
        }
    }

    static void unsafe(List<String>... lists) {
        Object[] alias = lists;
        alias[0] = List.of(42);

        String first = lists[0].get(0);
        System.out.println(first);
    }

    public static void main(String[] args) {
        printAll("Java", "varargs");

        try {
            unsafe(List.of("safe"));
        } catch (ClassCastException exception) {
            System.out.println("Caught ClassCastException");
        }
    }
}
```

Compile and run on Java 9+:

```bash
javac -Xlint:unchecked VarargsHeapPollutionDemo.java
java VarargsHeapPollutionDemo
```

With **javac 24.0.2**, the compiler emits two unchecked warnings:

- The declaration **unsafe(List<String>... lists)** risks heap pollution from the non-reifiable varargs parameter.
- The call **unsafe(List.of("safe"))** performs an unchecked generic array creation for the varargs parameter.

Stdout when running:

```text
Java
varargs
Caught ClassCastException
```

Explanation:

1. **unsafe(List.of("safe"))** receives a runtime array whose component type is **List**.
2. **Object[] alias = lists** creates another reference to the same array; it does not copy the array.
3. **alias[0] = List.of(42)** is accepted at runtime because **List.of(42)** is a **List** object. The runtime does not check the generic argument **String** or **Integer**.
4. The expression **lists[0].get(0)** is treated by the compiler as returning **String**. When the actual object is an **Integer**, the cast to **String** fails.
5. The exception is caught in **main**, so the program continues and prints the final line.

Heap pollution does not necessarily fail right at the statement that corrupts the data. The failure may appear only later, where the data is read and cast.

## 5. What does @SafeVarargs commit to?

**@SafeVarargs** is a standard Java annotation for varargs constructor or method declarations. It expresses that the author commits that the implementation performs no operations causing heap pollution through the non-reifiable varargs parameter.

The following example is a safe usage: the method only reads each element, processes it, and neither mutates nor exposes the varargs array.

```java
@SafeVarargs
static <T> void printAll(T... values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

### Where the annotation is permitted

**@SafeVarargs** applies only to constructors or methods with a varargs parameter. For methods, the declaration must be one of the following:

- **static**: cannot be overridden via instance method dispatch.
- **final**: subclasses cannot override the method.
- **private**: the method cannot be overridden.

Constructors can also use this annotation because constructors are not overridden methods. Starting from Java 9, private instance methods are allowed to use **@SafeVarargs**; this rule remains in effect in modern Java versions.

Example of a private instance method:

```java
class Logger {
    @SafeVarargs
    private void logAll(String... messages) {
        for (String message : messages) {
            System.out.println(message);
        }
    }
}
```

An instance method that can be overridden and is neither **final** nor **private** cannot be annotated with **@SafeVarargs**. The compiler reports an error if the annotation is used on an ineligible declaration.

### The annotation does not make code safe by itself

**@SafeVarargs** does not:

- Change the runtime array type or restore erased generic information.
- Automatically copy the varargs array.
- Block wrongly typed writes through an alias such as **Object[]**.
- Verify the entire method logic to prove the commitment always holds.
- Prevent **ClassCastException** if the method body still creates heap pollution.

The annotation lets the compiler suppress unchecked warnings related to passing varargs arguments to a declaration committed as safe. If the commitment is false, the program can still encounter runtime failures. Some **-Xlint:varargs** warnings about dangerous operations directly inside the method body may still appear.

## 6. How to write safe varargs methods

When using a non-reifiable element type such as **T** or **List<String>**, tightly control how the varargs array is used.

### Do

- Read each element using the declared generic type.
- Process elements without changing element slots in the varargs array.
- Do not expose a reference to the array to external code.
- If data needs to be stored, create a new collection and copy each element into it.
- Only add **@SafeVarargs** after inspecting the entire method body and the methods called inside it.

### Avoid

- Assigning the varargs array to **Object[]** and writing objects not guaranteed to be compatible with the generic type.
- Using unchecked casts or raw types to insert wrongly typed elements into the array.
- Returning the varargs array directly to the caller.
- Storing the varargs array for use elsewhere where it might be mutated.
- Passing the array to another method without knowing whether that method writes to or exposes the array.
- Adding **@SafeVarargs** just to silence warnings without verifying actual behavior.

In particular, **Arrays.asList(values)** creates a fixed-size list backed by the passed-in array itself. If this list is returned outside, the receiver can still mutate elements and affect the original varargs array. When returning independent data, create an appropriate collection copy instead of exposing the array.

## 7. When should you use List<T> instead of generic varargs?

Varargs is convenient when an API genuinely accepts a small number of arguments, usually passed inline at the call site. However, if the data is inherently a generic collection, a **List<T>** or **Collection<T>** parameter usually expresses intent more clearly and avoids creating a generic varargs array.

Example:

```java
static <T> void processAll(List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

Call:

```java
processAll(List.of("Java", "Generic", "Varargs"));
```

No **@SafeVarargs** annotation is needed because the method has no varargs parameter.

If the API needs convenient call syntax such as **processAll(a, b, c)**, you can keep varargs, but you must verify clearly whether the method is truly safe with the generic array created at the call site.

## 8. Distinguishing @SafeVarargs and @SuppressWarnings

The two annotations serve different purposes:

| Annotation | Meaning |
|---|---|
| **@SafeVarargs** | Commits that the varargs implementation is safe against heap pollution; used on eligible varargs constructors or methods |
| **@SuppressWarnings("unchecked")** | Instructs the compiler not to display unchecked warnings within the annotated scope |

**@SuppressWarnings("unchecked")** only controls warnings. It is not proof that a generic operation is safe and does not change runtime behavior.

You should not replace **@SafeVarargs** with **@SuppressWarnings("unchecked")** merely to clean up compiler output. First identify the cause of the warning and fix the array or data type usage if there is a heap pollution risk.

## 9. Common mistakes and misconceptions

1. **Assuming generic varargs is always safe because the compiler allows the declaration**: the compiler may emit warnings because the runtime cannot fully check the array's generic arguments.
2. **Assuming @SafeVarargs prevents heap pollution**: the annotation is only a commitment and warning-handling mechanism; the implementation code can still be wrong.
3. **Thinking Object[] alias = values creates a copy**: the assignment only creates another reference to the same array.
4. **Thinking writing List<Integer> into List[] must be blocked**: the runtime only sees the component type List, so the write can succeed.
5. **Not understanding why the error appears at the read statement**: casts introduced by generic type erasure can fail after the data was corrupted at an earlier location.
6. **Using @SafeVarargs on an overridable method**: an instance method must be final or private; static methods are also eligible.
7. **Exposing the varargs array via return value or backing collection**: the receiver can modify the array after the method has validated the data.
8. **Using raw types or unchecked casts to dodge warnings**: these operations bypass compile-time type checking and can introduce incompatible data into the array.

## 10. Checklist when writing generic varargs APIs

1. Determine whether the element type is reifiable. If it is **T**, **List<String>**, or a generic type with concrete type arguments, assess the risk first.
2. Determine whether the method receives an array created at the call site or may receive an existing array from the caller.
3. Check whether the method body writes into the array, performs unchecked casts, stores the array, returns the array, or passes it to other code that might mutate it.
4. If the API can be expressed with **List<T>** or **Collection<T>**, consider using a collection.
5. Only add **@SafeVarargs** once you have proven by reading the code that the implementation creates no heap pollution.
6. Compile with **javac -Xlint:unchecked** and inspect warnings at both the declaration and call sites. Then run examples or tests to verify actual behavior.

## Conclusion

Varargs is implemented on top of arrays. When the element type is a non-reifiable generic type, type erasure prevents the runtime from fully verifying the type arguments of individual elements. If the array is modified via an alias or exposed, heap pollution can occur and cause a **ClassCastException** when data is read.

**@SafeVarargs** is an API author's commitment that the varargs parameter is used safely. Only apply the annotation after controlling how the array is read, written, and shared; if the data is a generic collection, **List<T>** or **Collection<T>** is often a clearer choice.